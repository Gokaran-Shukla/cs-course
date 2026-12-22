---
title: "Memory-safety vulnerabilities"
minutes: 85
objectives:
  - "Distinguish spatial from temporal memory-safety errors and name the main bug classes in each"
  - "Draw a stack frame and explain how a buffer overflow can change local variables and the return address"
  - "Explain out-of-bounds reads, use-after-free, double free and integer-overflow allocation bugs, using small Python models of memory"
  - "Fix each class of bug with bounds checks, checked arithmetic and safer interfaces, and explain why memory-safe languages remove whole classes"
---

In November 1988 a program written by a graduate student spread across the young internet
and brought thousands of machines to a crawl. One of its tricks was to send the `fingerd`
service, which answered questions like "who is logged in?", a request longer than the
512-byte buffer that `fingerd` read it into with the C function `gets`. The extra bytes
overwrote the function's return address, and the machine ran code the worm supplied. That
was the Morris worm. In 2014 a single missing length check in the OpenSSL library, the
"Heartbleed" bug, let anyone on the internet read up to 64 kilobytes of a server's memory
per request, including private keys and passwords. Decades apart, the same root cause: a
program written in a language that does not check memory accesses touched memory it did not
own. Engineering teams at Microsoft and on the Chromium browser have each reported that about
70 per cent of their serious security bugs are memory-safety bugs. This lesson shows what
those bugs are, using models you can run and poke, and how to fix each one.

## What memory safety means

In prog-211 you met **undefined behaviour**: operations such as writing past the end of an
array, after which the C standard promises nothing. A security engineer looks at the same
operations and asks a sharper question: *what can an attacker make the program do* once it
has happened? Usually, a great deal.

A program is **memory safe** if every memory access it makes stays inside an object it is
allowed to access, during that object's lifetime. The two halves give two families of bug:

| Family | Meaning | Bug classes |
|---|---|---|
| **Spatial** errors | access outside the bounds of an object | buffer overflow (write), out-of-bounds read, off-by-one |
| **Temporal** errors | access to an object outside its lifetime | use-after-free, double free, use of a dangling pointer to a returned stack frame, uninitialised read |

Python, Java, Go and Rust (outside `unsafe` blocks) are **memory-safe languages**: a list
index out of range raises an exception, and memory is freed only when nothing can refer to
it. C and C++ trade that safety for speed and control, and the trade has a security price.
Huge amounts of the world's critical code (operating system kernels, browsers, network
services, embedded devices) are still written in them, which is why this lesson matters.

Throughout, we model memory as a Python `bytearray`: a row of numbered bytes, just like the
real thing, but where *we* decide what happens when a write goes too far. Note that Python
refuses to write past the end of a `bytearray` (it raises `IndexError`); real memory does not
refuse, so our models give each object neighbours to trample.

## The stack frame and the classic overflow

When a C function is called, it gets a **stack frame**: a block of memory on the call stack
holding its local variables, plus bookkeeping that lets it return to its caller. On common
64-bit and 32-bit platforms the frame includes:

* the **return address**: where the processor should continue when the function returns;
* the **saved frame pointer**: the caller's frame base, restored on return;
* the function's **local variables**, including arrays.

The stack grows towards *lower* addresses, but arrays are filled towards *higher* addresses.
So a local buffer sits *below* the saved frame pointer and return address, and writing past
its end walks upward into them:

```text
 higher addresses
 +----------------------------+
 | return address   (4 bytes) |  offset 24   <- where `ret` jumps to
 +----------------------------+
 | saved frame ptr  (4 bytes) |  offset 20
 +----------------------------+
 | int authenticated          |  offset 16
 +----------------------------+
 | char buffer[16]            |  offsets 0..15, filled upwards --->
 +----------------------------+
 lower addresses
```

Here is the C function we will study. It copies the caller's password into a 16-byte buffer
with `strcpy`, which copies bytes until (and including) the terminating NUL byte and never
checks the destination's size:

```c
#include <stdio.h>
#include <string.h>

int check(const char *password)
{
    int authenticated = 0;
    char buffer[16];
    strcpy(buffer, password);            /* BUG: no bounds check */
    if (strcmp(buffer, "letmein") == 0)
        authenticated = 1;
    return authenticated;
}

int main(int argc, char **argv)
{
    puts(check(argv[1]) ? "Access granted" : "Access denied");
    return 0;
}
```

Built with protections turned off, on a compiler that happens to place `authenticated` just
above `buffer`, it behaves like this:

```text
$ ./check letmein
Access granted
$ ./check guess
Access denied
$ ./check AAAAAAAAAAAAAAAAA
Access granted
```

Seventeen `A`s are not the password, yet access is granted. Let's see why, in a model of
the frame (32-bit, little-endian, the layout drawn above):

```python run
import struct

LAYOUT = [("buffer", 0, 16), ("authenticated", 16, 4),
          ("saved frame ptr", 20, 4), ("return address", 24, 4)]
CODE = {0x08048500: "main (normal return)", 0x08048666: "grant_admin"}

def new_frame():
    frame = bytearray(28 + 8)            # 8 extra bytes stand for the caller's frame
    struct.pack_into("<I", frame, 20, 0x7FFE0100)
    struct.pack_into("<I", frame, 24, 0x08048500)
    return frame

def strcpy(mem, dest, src):
    """C's strcpy: copy src and its NUL terminator. No bounds check at all."""
    for i, byte in enumerate(src + b"\0"):
        mem[dest + i] = byte

def check(password):
    frame = new_frame()
    struct.pack_into("<i", frame, 16, 0)              # int authenticated = 0;
    strcpy(frame, 0, password)                        # strcpy(buffer, password);
    if frame[0:8] == b"letmein\0":                    # strcmp(buffer, "letmein") == 0
        struct.pack_into("<i", frame, 16, 1)
    return struct.unpack_from("<i", frame, 16)[0], frame

def show(frame):
    for name, off, size in LAYOUT:
        print(f"   {name:<16} {frame[off:off+size].hex(' ')}")
    ret = struct.unpack_from("<I", frame, 24)[0]
    print("   returns to:", CODE.get(ret, f"{ret:#010x} -> segmentation fault"))

for pw in [b"letmein", b"guess", b"A" * 17]:
    auth, frame = check(pw)
    print(pw, "->", "granted" if auth else "denied")
    show(frame)
```

With 17 `A`s, `strcpy` writes 16 `A`s into the buffer, the 17th `A` (byte `0x41`) into the
lowest byte of `authenticated`, and the NUL into the next byte. `authenticated` is now
`0x41 = 65`, which is non-zero, so C treats it as true. The program did exactly what the code
says; the code just does not say what the programmer meant.

Keep writing and you reach the saved frame pointer and then the **return address**. When
`check` returns, the processor jumps to whatever address is stored there. An attacker who
controls those four bytes controls where the program goes next. In our model the program
contains a function `grant_admin` at address `0x08048666`; a long enough input whose last
four bytes are that address, in little-endian order, would make `check` "return" into it:

```python run
import struct

CODE = {0x08048500: "main (normal return)", 0x08048666: "grant_admin"}

def strcpy(mem, dest, src):
    for i, byte in enumerate(src + b"\0"):
        mem[dest + i] = byte

def returns_to(password):
    frame = bytearray(36)
    struct.pack_into("<I", frame, 24, 0x08048500)
    strcpy(frame, 0, password)
    ret = struct.unpack_from("<I", frame, 24)[0]
    return CODE.get(ret, f"{ret:#010x}: segmentation fault (no code there)")

print(returns_to(b"short"))
print(returns_to(b"B" * 28))                       # garbage address: a crash
print(returns_to(b"B" * 24 + struct.pack("<I", 0x08048666)))
```

Three outcomes, three lessons. A short input is harmless. A long random input usually
**crashes** the program, because the return address now points at nothing: a crash is
already a denial-of-service vulnerability. A carefully chosen input **hijacks control flow**.
In the 1990s attackers put their own machine code in the buffer and pointed the return
address at it; lesson 3 explains the mitigations that make each step of that far harder
today, and why attackers moved on to reusing code already in the program.

:::note The models are simplified
Real compilers choose their own frame layout, and modern ones deliberately place arrays
*above* scalar variables so an overflow cannot reach them (lesson 3). Real addresses are 64
bits and randomised. The models keep the essential mechanism and nothing else, which is
what makes them safe to experiment with.
:::

:::example How long must the input be?
**Problem.** For the frame above, what is the shortest input that changes
`authenticated`, and the shortest that changes any byte of the return address? Then fix the
function.

**Plan.** Count bytes, remembering that `strcpy` writes `len(input) + 1` bytes because of the
NUL terminator. Byte $i$ of the input lands at offset $i$.

**Solution.**

1. A string of length $n$ writes offsets $0 \ldots n$ (the NUL goes at offset $n$).
2. `authenticated` starts at offset 16. A 16-character input writes its NUL at offset 16,
   which sets that byte to 0. Since `authenticated` was already 0, nothing visibly changes,
   but memory *was* corrupted. A 17-character input puts a non-zero byte there: **17** is the
   shortest input that grants access.
3. The return address starts at offset 24, so a 24-character input already overwrites its
   lowest byte with the NUL. **24** characters corrupt the return address.
4. The fix is to bound the copy by the destination's size and reject input that does not
   fit:

```c
int check(const char *password)
{
    char buffer[16];
    if (strlen(password) >= sizeof buffer)    /* need room for the NUL */
        return 0;
    strcpy(buffer, password);                 /* now provably in bounds */
    return strcmp(buffer, "letmein") == 0;
}
```

**Check.** Run the model with lengths 16, 17, 23 and 24 and watch which bytes change; in the
fixed version every input of 16 or more characters is rejected before any copy happens.
(Better still: there is no need to copy the password at all. Compare `password` directly.)
:::

## Out-of-bounds reads: Heartbleed

Overflows write; their quieter sibling **reads** past the end of an object. Nothing crashes,
nothing looks wrong, and secrets flow out. Heartbleed is the famous example. The TLS
"heartbeat" extension lets one side send a message saying, in effect, "here are 5 bytes,
`HELLO`, please send them back", so it can check the connection is alive. The request
carries a 2-byte **length field** and the payload. The vulnerable code trusted the length
field instead of checking it against the number of bytes actually received:

```c
/* simplified from the vulnerable code */
n2s(p, payload);                    /* read the claimed length from the message */
pl = p;                             /* pointer to the payload bytes             */
...
memcpy(bp, pl, payload);            /* copy `payload` bytes into the reply      */
```

If an attacker claims 64,000 bytes but sends only 5, `memcpy` copies the 5 real bytes and then
63,995 bytes of whatever lies next to them in memory. Here it is in a model:

```python run
# The server's memory: the request buffer, then other data that happens to be nearby.
memory = bytearray(64)
memory[16:40] = b"session=alice:7f3a9c21e5"      # another user's session cookie
memory[40:60] = b"KEY:9b1d0c5e77aa42ff"          # part of a private key

def heartbeat(request):
    claimed = int.from_bytes(request[0:2], "big")    # length field, attacker-controlled
    payload = request[2:]
    memory[0:len(payload)] = payload                # store the payload at address 0
    return bytes(memory[0:claimed])                 # BUG: trusts the claimed length

honest = (5).to_bytes(2, "big") + b"HELLO"
print(heartbeat(honest))
lying = (60).to_bytes(2, "big") + b"HELLO"
print(heartbeat(lying))
```

The honest request gets `HELLO` back. The lying one gets someone else's session cookie and
part of a key. The fix, as in the real patch, is one comparison: if the claimed length
disagrees with the bytes received, silently discard the message. The general rule is
**never trust a length, count or offset that comes from input; check it against the real
size of the data**.

:::example Fixing the heartbeat
**Problem.** Write `heartbeat_fixed(request)` that returns the payload only when the length
field matches, and `None` otherwise (including requests too short to contain a length).

**Plan.** Validate first, act second. Check the request has at least 2 bytes, read the
claimed length, compare it with `len(payload)`.

**Solution.**

```python run
memory = bytearray(64)
memory[16:40] = b"session=alice:7f3a9c21e5"

def heartbeat_fixed(request):
    if len(request) < 2:
        return None                                 # malformed: discard
    claimed = int.from_bytes(request[0:2], "big")
    payload = request[2:]
    if claimed != len(payload):
        return None                                 # lying or corrupt: discard
    memory[0:len(payload)] = payload
    return bytes(memory[0:claimed])

for req in [(5).to_bytes(2, "big") + b"HELLO",
            (60).to_bytes(2, "big") + b"HELLO",
            b"\x00"]:
    print(req[:8], "->", heartbeat_fixed(req))
```

1. Requests shorter than the length field are rejected before any field is read.
2. A mismatch between the claimed and actual length is rejected.
3. Only then is memory touched, and only within the bytes actually received.

**Check.** The honest request still works; the lying request returns `None` and leaks
nothing; the one-byte request does not crash.
:::

## Temporal errors: use-after-free and double free

`malloc` and `free` (prog-211, lesson 5) recycle memory: when you free a block, a later
`malloc` of a similar size may return *the same address*. A **dangling pointer** is a pointer
that still holds the address of a freed block. Using it is a **use-after-free**, and the
danger is that the block may by then belong to a different object, possibly one the attacker
controls the contents of.

Here is a toy allocator with the same "most recently freed block is reused first" behaviour
as many real ones:

```python run
class ToyHeap:
    def __init__(self, blocks=4, block_size=16):
        self.mem = bytearray(blocks * block_size)
        self.size = block_size
        self.free_list = [i * block_size for i in reversed(range(blocks))]

    def malloc(self):
        return self.free_list.pop()          # reuse the most recently freed block

    def free(self, addr):
        self.free_list.append(addr)          # no checks, like a fast real allocator

    def write(self, addr, data):
        self.mem[addr:addr + len(data)] = data

    def read(self, addr, n):
        return bytes(self.mem[addr:addr + n])

heap = ToyHeap()
alice = heap.malloc()
heap.write(alice, b"user=alice;adm=0")
print("alice's session at", alice, heap.read(alice, 16))

heap.free(alice)              # alice logs out... but the server keeps the pointer
bob = heap.malloc()           # bob logs in and gets the recycled block
heap.write(bob, b"user=bob;adm=0..")
print("bob's session at  ", bob)

print("reading via alice's dangling pointer:", heap.read(alice, 16))
heap.write(alice + 9, b"adm=1")             # a write through the dangling pointer...
print("bob's session now: ", heap.read(bob, 16))
```

A read through the dangling pointer leaks Bob's data; a write through it changes Bob's
privileges. In real programs the freed object often contains **function pointers** (for
example a C++ object's table of virtual methods), and if an attacker can arrange for their
own data to occupy the recycled block, calling a method through the dangling pointer jumps
wherever they choose. Use-after-free bugs are among the most exploited bugs in web browsers
for exactly this reason.

A **double free** frees the same block twice. In our toy allocator the block then appears on
the free list twice, so two later `malloc` calls return the *same* address to two different
owners:

```python run
free_list = [32, 16, 0]

def malloc():
    return free_list.pop()

def free(addr):
    free_list.append(addr)

a = malloc()
free(a)
free(a)                       # BUG: double free
x = malloc()
y = malloc()
print("x =", x, " y =", y, " same block?", x == y)
```

Two objects now overlap: every write to one silently changes the other. Real allocators add
some consistency checks (glibc aborts with `free(): double free detected` in simple cases),
but such checks are best-effort, not a guarantee.

The defences are about **ownership**: be clear which piece of code owns each allocation and
is responsible for freeing it, set pointers to `NULL` right after `free` so a second use
crashes predictably instead of silently reusing memory, and use tools (AddressSanitizer,
Valgrind) that detect these bugs during testing. Languages like Rust make ownership part of
the type system, so that a use-after-free is a *compile-time* error.

## Integer overflow, format strings and friends

Many memory bugs start as **arithmetic** bugs. A classic pattern: a program reads a count `n`
from a file, allocates room for `n` items, then copies `n` items in.

```c
uint32_t n = read_u32(file);                 /* attacker-controlled count     */
item_t *items = malloc(n * sizeof(item_t));  /* 32-bit multiplication can wrap */
for (uint32_t i = 0; i < n; i++)
    items[i] = read_item(file);              /* writes far past the allocation */
```

If the multiplication is done in 32-bit arithmetic and `n * sizeof(item_t)` exceeds
$2^{32} - 1$, it wraps around to a small number. The allocation is tiny, the loop is huge,
and the result is a heap overflow. A model shows the wrap:

```python run
MASK32 = 0xFFFFFFFF
item_size = 16
for n in [10, 1_000_000, 0x10000001]:
    wrapped = (n * item_size) & MASK32          # what 32-bit hardware computes
    print(f"n = {n:>10}: true bytes {n * item_size:>12}, allocated {wrapped:>10}")
```

With `n = 0x10000001`, the true size is 4,294,967,312 bytes but the allocation is just 16:
room for one item, followed by a loop that writes 268 million of them. The fix is to check
*before* multiplying: if `n > SIZE_MAX / sizeof(item_t)`, refuse. C's `calloc(n, size)` does
this check for you, and GCC and Clang offer `__builtin_mul_overflow`.

Two more classes complete the picture:

| Bug | What goes wrong | Fix |
|---|---|---|
| **Off-by-one** | `for (i = 0; i <= n; i++)` writes one element too many; a single overwritten byte can be enough to exploit | loop to `< n`; remember the NUL in strings |
| **Format string** | `printf(user_input)` lets the input supply `%x` (read stack values) or `%n` (*write* to memory) | always `printf("%s", user_input)`; compile with `-Wformat-security` |
| **Uninitialised read** | a variable or freshly allocated buffer is used before being set, leaking old data | initialise; use `calloc`; enable `-Wall` and MemorySanitizer |
| **Type confusion** | an object is used as if it were a different type, so fields are misread | tagged unions checked on every use; safer casts |

:::warning Common mistakes
1. **Forgetting the terminator.** A 16-byte buffer holds a string of at most 15 characters.
   `strlen(s) < sizeof buf` is the correct check, not `<=`.
2. **Thinking "no crash" means "no bug".** Out-of-bounds reads and small overwrites often
   leave the program running normally. Only checks or sanitizers reveal them.
3. **Trusting lengths from input.** Every length, count and offset that came from outside
   (a packet, a file, a request) must be validated against the real buffer size.
4. **Checking after the arithmetic.** `if (n * size > LIMIT)` is useless when `n * size` has
   already wrapped. Check `n > LIMIT / size` instead.
5. **Assuming `free` makes the pointer safe.** The pointer still holds the old address. Set
   it to `NULL`, and make sure no *other* copies of it survive.
6. **Believing "unsafe" functions are the only problem.** Replacing `strcpy` by `strncpy` can
   introduce new bugs (`strncpy` does not always NUL-terminate). Use functions whose contract
   you have read, such as `snprintf`, and still check the result for truncation.
:::

:::quiz Quick check
- q: "A function has `char name[8];` and calls `strcpy(name, input)`. What is the longest input that is safe?"
  options: ["6 characters", "7 characters", "8 characters", "9 characters"]
  answer: B
  solution: |
    1. `strcpy` writes the characters *plus* a terminating NUL byte.
    2. With 8 bytes available, at most 7 characters fit, leaving the 8th byte for the NUL.
    3. An 8-character input writes 9 bytes, one past the end (C); 9 characters is worse (D). A is safe but not the longest.
- q: "Which of these are temporal memory-safety errors? Select all that apply."
  type: multi
  options: ["Use-after-free", "Reading `a[10]` from an array of 10 elements", "Double free", "Returning a pointer to a local variable and using it after the function returns"]
  answer: [A, C, D]
  solution: |
    1. Temporal errors use an object outside its *lifetime*.
    2. A uses a freed heap object: temporal.
    3. B reads outside the object's *bounds* while it is alive: spatial (an off-by-one).
    4. C frees an object whose lifetime has already ended: temporal.
    5. D uses a stack object after its frame is gone: temporal.
- q: "Why was Heartbleed especially dangerous even though it never crashed the server?"
  options: ["It deleted files on the server", "It silently returned adjacent memory, which could contain keys and passwords, and left no obvious trace", "It let the attacker run code through the return address", "It only affected servers with weak passwords"]
  answer: B
  solution: |
    1. Heartbleed was an out-of-bounds **read**: the reply included memory beyond the payload.
    2. Reads do not corrupt anything, so the server kept working and normal logs showed nothing unusual.
    3. A and C describe writes or control-flow hijacks, which Heartbleed did not do; D is irrelevant, since the leaked memory could hold anything, including strong keys.
- q: "With 32-bit unsigned arithmetic, `n = 0x40000000` and `size = 8`. What does `n * size` evaluate to?"
  options: ["`0x200000000`", "`0`", "`0x40000008`", "It raises an error"]
  answer: B
  solution: |
    1. The true product is $2^{30} \times 2^3 = 2^{33}$, which is `0x200000000`.
    2. 32-bit unsigned arithmetic keeps only the low 32 bits, i.e. the value modulo $2^{32}$.
    3. $2^{33} \bmod 2^{32} = 0$, so the result is **0**: `malloc(0)` followed by a huge loop. A is the mathematical answer that the hardware cannot hold; C adds instead of multiplying; unsigned overflow in C never raises an error (D).
:::

## Exercises

:::exercise [easy] What does the copy clobber?
Use the frame layout from this lesson: `buffer` at offsets 0 to 15, `authenticated` 16 to
19, `saved frame ptr` 20 to 23, `return address` 24 to 27. Write `clobbered(n)` returning
the list of variable names (in layout order) that have at least one byte written by
`strcpy(buffer, s)` when `len(s) == n`. Remember the NUL terminator.

```python starter
LAYOUT = [("buffer", 0, 16), ("authenticated", 16, 4),
          ("saved frame ptr", 20, 4), ("return address", 24, 4)]

def clobbered(n):
    pass
```

```python tests
assert clobbered(0) == ["buffer"], clobbered(0)
assert clobbered(15) == ["buffer"], "15 chars + NUL = 16 bytes: still fits"
assert clobbered(16) == ["buffer", "authenticated"], "the NUL lands at offset 16"
assert clobbered(23) == ["buffer", "authenticated", "saved frame ptr"], clobbered(23)
assert clobbered(24) == ["buffer", "authenticated", "saved frame ptr", "return address"], clobbered(24)
```

:::solution
```python
LAYOUT = [("buffer", 0, 16), ("authenticated", 16, 4),
          ("saved frame ptr", 20, 4), ("return address", 24, 4)]

def clobbered(n):
    last = n                         # bytes 0..n are written (n chars, then NUL)
    return [name for name, off, size in LAYOUT if off <= last]
```
`strcpy` writes offsets 0 to `n` inclusive. A variable is touched if its first offset is at
most `n`. The off-by-one hidden in the NUL terminator is why a 16-character string already
corrupts `authenticated`, even though "16 characters into a 16-byte buffer" sounds fine.
:::
:::

:::exercise [easy] Spatial or temporal?
Classify each bug as `"spatial"` or `"temporal"`.

1. `"heartbleed"`: copying more bytes than the request contained.
2. `"uaf"`: calling a method on an object after it was deleted.
3. `"off_by_one"`: `for (i = 0; i <= n; i++) a[i] = 0;` on an array of `n` elements.
4. `"double_free"`: freeing the same pointer in two error-handling paths.
5. `"stack_return"`: `char *f(void) { char s[8]; ...; return s; }` and using the result.

```python starter
answers = {"heartbleed": "", "uaf": "", "off_by_one": "", "double_free": "", "stack_return": ""}
```

```python tests
assert answers["heartbleed"] == "spatial"
assert answers["uaf"] == "temporal"
assert answers["off_by_one"] == "spatial"
assert answers["double_free"] == "temporal"
assert answers["stack_return"] == "temporal", "the array's lifetime ends when f returns"
```

:::solution
```python
answers = {"heartbleed": "spatial", "uaf": "temporal", "off_by_one": "spatial",
           "double_free": "temporal", "stack_return": "temporal"}
```
Spatial bugs go outside an object's bounds while it exists (Heartbleed, off-by-one).
Temporal bugs use an object outside its lifetime: after `free` (use-after-free, double free)
or after its stack frame has been popped (returning the address of a local array).
:::
:::

:::exercise [medium] A bounded copy
Write `safe_copy(mem, dest, cap, src)`, a safe replacement for `strcpy` in our byte model:
copy at most `cap - 1` bytes of `src` into `mem` starting at `dest`, always write a NUL
terminator (when `cap > 0`), never touch `mem[dest + cap]` or beyond, and return `len(src)`
so the caller can detect truncation (truncated exactly when the return value is `>= cap`).
This is the contract of the BSD function `strlcpy`.

```python starter
def safe_copy(mem, dest, cap, src):
    pass
```

```python tests
mem = bytearray(b"\xee" * 24)
r = safe_copy(mem, 0, 16, b"A" * 30)
assert r == 30 and r >= 16, "return the full source length"
assert mem[0:15] == b"A" * 15 and mem[15] == 0, "15 bytes then NUL"
assert mem[16:] == b"\xee" * 8, "bytes at dest + cap and beyond must be untouched"
mem2 = bytearray(b"\xee" * 24)
assert safe_copy(mem2, 4, 16, b"hi") == 2
assert mem2[4:7] == b"hi\x00" and mem2[0:4] == b"\xee" * 4 and mem2[7] == 0xee
mem3 = bytearray(b"\xee" * 4)
assert safe_copy(mem3, 0, 0, b"abc") == 3 and mem3 == bytearray(b"\xee" * 4), "cap 0 writes nothing"
```

:::hint
Compute `n = min(len(src), cap - 1)`, copy that many bytes with a slice assignment, then put
the NUL at `dest + n`. Handle `cap == 0` first.
:::

:::solution
```python
def safe_copy(mem, dest, cap, src):
    if cap > 0:
        n = min(len(src), cap - 1)
        mem[dest:dest + n] = src[:n]
        mem[dest + n] = 0
    return len(src)
```
Returning the *source* length rather than the number copied lets the caller write
`if safe_copy(...) >= cap: reject()`; silent truncation is itself a bug (imagine a truncated
file path or user name that now names something else), so callers should check it.
:::
:::

:::exercise [medium] Parse, then trust
A server receives records of the form `[type: 1 byte][length: 2 bytes big-endian][payload]`.
Write `parse_record(data)` returning `(type, payload)`, or raising `ValueError` if the input is
shorter than 3 bytes, if the declared length exceeds the bytes available, or if there are
extra bytes after the payload.

```python starter
def parse_record(data):
    pass
```

```python tests
assert parse_record(b"\x01\x00\x03abc") == (1, b"abc")
assert parse_record(b"\x02\x00\x00") == (2, b"")
for bad in [b"", b"\x01\x00", b"\x01\x00\x05abc", b"\x01\x00\x01ab"]:
    try:
        parse_record(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad!r} should be rejected")
```

:::hint
Check the header length first, then read the length field with `int.from_bytes`, then
compare it with `len(data) - 3`.
:::

:::solution
```python
def parse_record(data):
    if len(data) < 3:
        raise ValueError("record too short for its header")
    rtype = data[0]
    length = int.from_bytes(data[1:3], "big")
    if length != len(data) - 3:
        raise ValueError(f"declared length {length} but {len(data) - 3} bytes present")
    return rtype, data[3:3 + length]
```
Every field is validated before it is used, and the declared length must equal the real
one exactly: too large is Heartbleed; too small means trailing bytes that some other
component might interpret differently (a source of "parser differential" bugs).
:::
:::

:::exercise [hard] Checked allocation sizes
Model 32-bit `size_t`. Write `checked_mul(a, b)` returning `a * b` if it fits in 32 unsigned
bits and raising `OverflowError` otherwise, and `array_alloc_size(n, item_size, header=8)`
returning the total bytes for a header plus `n` items, raising `OverflowError` if *any* step
overflows. Do not compute the full product and compare it afterwards: check with division
first, as you would have to in C.

```python starter
SIZE_MAX = 2**32 - 1

def checked_mul(a, b):
    pass

def array_alloc_size(n, item_size, header=8):
    pass
```

```python tests
assert checked_mul(1000, 16) == 16000
assert checked_mul(0, 2**31) == 0
assert checked_mul(2**16, 2**16 - 1) == 2**32 - 2**16
for a, b in [(2**16, 2**16), (0x10000001, 16), (2**32 - 1, 2)]:
    try:
        checked_mul(a, b)
    except OverflowError:
        pass
    else:
        raise AssertionError(f"{a} * {b} should overflow")
assert array_alloc_size(10, 16) == 168
try:
    array_alloc_size((2**32 - 8) // 4 + 1, 4)   # product fits, but + header overflows
except OverflowError:
    pass
else:
    raise AssertionError("the header addition must be checked too")
```

:::hint
`a * b` overflows exactly when `b != 0 and a > SIZE_MAX // b`. For the addition, `x + h`
overflows exactly when `x > SIZE_MAX - h`.
:::

:::solution
```python
SIZE_MAX = 2**32 - 1

def checked_mul(a, b):
    if b != 0 and a > SIZE_MAX // b:
        raise OverflowError(f"{a} * {b} does not fit in 32 bits")
    return a * b

def array_alloc_size(n, item_size, header=8):
    body = checked_mul(n, item_size)
    if body > SIZE_MAX - header:
        raise OverflowError("header + body does not fit in 32 bits")
    return body + header
```
In C you cannot "compute it and see", because the wrapped result is all you get. Dividing
first keeps every intermediate value in range. The second test catches the common half-fix:
checking the multiplication but forgetting the header addition.
:::
:::

:::exercise [hard] Catching use-after-free with generations
One way to make dangling pointers harmless is to hand out **handles** instead of raw
addresses: a handle is `(slot, generation)`. Each slot remembers its current generation;
`free` increments it, so old handles no longer match.

Write a class `SafeHeap(nslots)` with methods `alloc()` returning a handle, `free(handle)`,
`write(handle, value)` and `read(handle)`. Raise `UseAfterFree` when a stale handle is used
for `read`, `write` or `free` (freeing twice is therefore detected too), and `MemoryError`
when no slot is free. Freed slots are reused, most recently freed first.

```python starter
class UseAfterFree(Exception):
    pass

class SafeHeap:
    def __init__(self, nslots):
        pass
```

```python tests
h = SafeHeap(2)
a = h.alloc(); h.write(a, "alice")
assert h.read(a) == "alice"
h.free(a)
b = h.alloc(); h.write(b, "bob")
assert b[0] == a[0], "the slot should be reused"
for action in (lambda: h.read(a), lambda: h.write(a, "x"), lambda: h.free(a)):
    try:
        action()
    except UseAfterFree:
        pass
    else:
        raise AssertionError("stale handle must be rejected")
assert h.read(b) == "bob", "bob's data must be unharmed"
c = h.alloc()
try:
    h.alloc()
except MemoryError:
    pass
else:
    raise AssertionError("heap of 2 slots is full")
```

:::hint
Keep three lists: `values`, `gens` (current generation per slot) and a `live` flag per slot,
plus a free list used as a stack. A handle is valid when its slot is live and its
generation equals `gens[slot]`.
:::

:::solution
```python
class UseAfterFree(Exception):
    pass

class SafeHeap:
    def __init__(self, nslots):
        self.values = [None] * nslots
        self.gens = [0] * nslots
        self.live = [False] * nslots
        self.free_list = list(reversed(range(nslots)))

    def alloc(self):
        if not self.free_list:
            raise MemoryError("heap full")
        slot = self.free_list.pop()
        self.live[slot] = True
        return (slot, self.gens[slot])

    def _check(self, handle):
        slot, gen = handle
        if not self.live[slot] or self.gens[slot] != gen:
            raise UseAfterFree(f"stale handle {handle}")
        return slot

    def free(self, handle):
        slot = self._check(handle)
        self.live[slot] = False
        self.gens[slot] += 1
        self.values[slot] = None
        self.free_list.append(slot)

    def write(self, handle, value):
        self.values[self._check(handle)] = value

    def read(self, handle):
        return self.values[self._check(handle)]
```
Alice's handle `(0, 0)` stops working the moment slot 0's generation becomes 1, even though
Bob's object now lives in the same slot. This is the idea behind "generational indices" used
in game engines and some Rust libraries, and a cousin of the hardware **memory tagging**
you will meet in lesson 3: a small tag stored with both the pointer and the memory, checked
on every access.
:::
:::

:::summary
- A program is **memory safe** when every access stays within the bounds (**spatial**) and lifetime (**temporal**) of an object it may use. C and C++ do not enforce this; Python, Java, Go and safe Rust do.
- A **stack buffer overflow** writes past a local array into neighbouring locals, the saved frame pointer and the **return address**; controlling the return address means controlling where the program goes next.
- **Out-of-bounds reads** (Heartbleed) leak secrets silently. Never trust a length or offset from input; validate it against the real size.
- **Use-after-free** and **double free** let two owners share one block; an attacker who controls the new occupant can change data or code pointers. Clear ownership, nulling pointers and sanitizers help; Rust's ownership rules prevent them at compile time.
- **Integer overflow** in size calculations creates undersized buffers. Check before multiplying or adding; use `calloc` or checked-arithmetic builtins.
- Format strings, off-by-one errors, uninitialised reads and type confusion complete the family. Bounded interfaces, compiler warnings, AddressSanitizer in testing and memory-safe languages are the main remedies.
:::
