---
title: "Mitigations: ASLR, stack canaries, NX and CFI"
minutes: 80
objectives:
  - "Break a memory-corruption attack into steps and say which step each mitigation targets"
  - "Explain how stack canaries, non-executable memory (NX), address-space layout randomisation (ASLR) and control-flow integrity (CFI) work, using runnable models"
  - "Calculate the work an attacker needs against randomisation, with and without re-randomisation"
  - "Describe the known limits of each mitigation and why defence in depth and memory-safe languages are still needed"
---

There are billions of lines of C and C++ in the software you used today, and the previous
lesson showed that some of them certainly contain memory-safety bugs. Rewriting all of it
is not possible this decade. So since the late 1990s, compiler writers, operating-system
developers and chip designers have taken a different approach: accept that bugs exist, and
make them much harder to *exploit*. A buffer overflow that would have handed an attacker the
machine in 1996 today usually ends in a clean crash with a message like
`*** stack smashing detected ***`. This lesson explains the four mitigations that achieved
that, what each one actually stops, and where each one runs out.

## The anatomy of a memory-corruption attack

Lesson 2's return-address overwrite needed several things to go right for the attacker. Each
is a separate step, and each mitigation in this lesson breaks one of them:

| Step | The attacker needs to... | Mitigation that targets it |
|---|---|---|
| 1. Corrupt | write out of bounds or after free | bounds checks, safe languages, sanitizers (lesson 2) |
| 2. Hijack | overwrite a **code pointer** (return address, function pointer) without being noticed | **stack canaries**, **shadow stacks** |
| 3. Locate | know the address of the code or data they want to use | **ASLR** |
| 4. Execute | make the processor run instructions of their choosing | **NX / W^X** |
| 5. Redirect anywhere | send control to an arbitrary place | **CFI** |

The idea is **defence in depth** (lesson 1) applied inside one process: an attacker must now
defeat several independent mechanisms with one bug, and many bugs are simply not powerful
enough to do so.

You can see which mitigations a compiled program has with a tool such as `checksec` (from the
pwntools project) or by reading compiler flags. A typical hardened build on Linux looks like:

```text
$ gcc -O2 -fstack-protector-strong -D_FORTIFY_SOURCE=2 -fPIE -pie \
      -Wl,-z,relro,-z,now -Wl,-z,noexecstack -fcf-protection=full app.c -o app
$ checksec --file=app
RELRO           STACK CANARY      NX            PIE             FORTIFY
Full RELRO      Canary found      NX enabled    PIE enabled     Yes
```

Most Linux distributions now turn many of these on by default.

## Stack canaries

The coal miners' canary died before the miners did, warning them of gas. A **stack canary**
(also called a **stack cookie** or **stack protector**) is a secret value the compiler places
between a function's local buffers and its saved frame pointer and return address. The
function's **prologue** (its first instructions) stores the canary; its **epilogue** (just
before returning) checks it is unchanged. A contiguous overflow that reaches the return
address must first trample the canary, so the check fails and the program aborts *before*
the corrupted return address is ever used.

```text
 higher addresses
 | return address   |
 | saved frame ptr  |
 | CANARY           |   <- checked just before `ret`
 | char buffer[16]  |   <- overflow runs upward into the canary first
 | int authenticated|   <- scalars moved BELOW arrays by the compiler
 lower addresses
```

Two details make it work well:

1. **The value is random**, chosen once at program start, so the attacker cannot simply
   write the right value back. On 64-bit Linux the canary is 8 bytes.
2. **One byte is zero.** glibc's canary has a NUL as its lowest byte (a **terminator
   canary**). String functions like `strcpy` stop at a NUL, so an attacker overflowing through
   `strcpy` cannot write the canary's NUL byte *and then keep going*.

GCC's `-fstack-protector-strong` also **reorders locals** so that arrays sit above scalar
variables: an overflow can no longer reach `authenticated` from lesson 2. Here is the
protected frame as a model (32-bit, so a 4-byte canary):

```python run
import os, struct

# Protected layout: authenticated 0..3, buffer 4..19, canary 20..23, saved fp 24..27, ret 28..31
CANARY = b"\x00" + os.urandom(3)            # terminator canary: lowest byte is NUL
while b"A" in CANARY:                         # (so our all-"A" test inputs never match it by luck)
    CANARY = b"\x00" + os.urandom(3)

def strcpy(mem, dest, src):
    for i, byte in enumerate(src + b"\0"):
        mem[dest + i] = byte

def check(password):
    frame = bytearray(40)
    frame[20:24] = CANARY                                   # prologue stores the canary
    struct.pack_into("<I", frame, 28, 0x08048500)           # return address into main
    strcpy(frame, 4, password)
    auth = 1 if frame[4:12] == b"letmein\0" else 0
    if frame[20:24] != CANARY:                              # epilogue checks it
        return "*** stack smashing detected ***: terminated"
    return "granted" if auth else "denied"

for pw in [b"letmein", b"A" * 15, b"A" * 16, b"A" * 17, b"A" * 30]:
    print(f"{len(pw):>2} chars -> {check(pw)}")
```

Notice the 16-character input passes: `strcpy` writes its terminating NUL onto the canary's
first byte, which *was* already NUL. That is the terminator canary doing its job: the only
byte a string copy can write "for free" is a zero, and the canary already has one there.
Anything longer changes a random byte and is caught.

:::example Can the attacker guess the canary?
**Problem.** A 64-bit glibc canary has one fixed NUL byte and 7 random bytes. (a) What is the
chance of guessing it in one try? (b) A network server handles each connection in a
`fork`ed child process. The child inherits the parent's memory, including the canary. A wrong
canary kills only that child, and the attacker can overflow *one byte at a time*, seeing
whether the child crashes. How many tries does it take, at most, to learn the canary?

**Plan.** (a) counts all possible values. (b) uses the crash as an oracle for each byte
separately.

**Solution.**

```python run
random_bits = 7 * 8
print("one guess succeeds with probability 1 /", 2 ** random_bits)

# Byte-at-a-time against an unchanging canary: each byte has 256 possibilities,
# and a crash / no-crash answer tells the attacker when a byte is right.
print("worst case, byte by byte:", 7 * 256, "tries")
```

1. Guessing all 56 random bits at once succeeds with probability $2^{-56}$: hopeless.
2. But if the canary never changes and a wrong guess only costs one child process, the
   attacker can overwrite just the first unknown byte, try all 256 values, and keep the one
   that does not crash. Then the next byte. At most $7 \times 256 = 1792$ tries.
3. Lesson: a secret that is checked many times without changing leaks one bit of
   information per check. This is exactly why a forking server that never re-executes (and
   so never re-randomises its canary and layout) is a weaker target. The defence is to
   re-randomise in each child, or to re-execute the program, and to monitor for floods of
   crashing children.

**Check.** $2^{56} \approx 7.2 \times 10^{16}$ against $1792$: the oracle turns an
exponential search into a linear one.
:::

Canaries have other well-known limits:

* They protect **return addresses**, not other data. An overflow that changes a local
  function pointer or a `bool is_admin` *below* the canary is not detected.
* They detect **contiguous** overwrites. A bug like `buf[i] = x` with an attacker-chosen `i`
  can jump straight over the canary.
* An **information leak** (lesson 2's out-of-bounds reads) can reveal the canary, after
  which it can be written back unchanged.
* They do nothing for the heap.

## Non-executable memory: NX and W^X

The original 1990s attack put machine code (called **shellcode**, because it typically
started a command shell) into the overflowing buffer and pointed the return address at it.
That only works if the processor is willing to execute bytes that live on the stack.

Memory is managed in **pages** (typically 4 KiB), and each page has permission bits:
**R**ead, **W**rite, e**X**ecute. Since the mid-2000s, processors have had a hardware
**NX bit** (no-execute; AMD calls it NX, Intel XD, Arm XN) and operating systems mark the
stack and heap as non-executable. Windows calls this **Data Execution Prevention (DEP)**. The
general policy is **W^X** ("write XOR execute"): no page is ever both writable and executable.
Code pages are readable and executable but not writable; data pages are readable and
writable but not executable.

```python run
PAGES = {                      # page base -> permissions
    0x08048000: "r-x",         # program code
    0x0804a000: "rw-",         # global data
    0xbffff000: "rw-",         # the stack
}
PAGE = 0x1000

def perms(addr):
    return PAGES.get(addr & ~(PAGE - 1), "---")

def jump(addr):
    p = perms(addr)
    if "x" not in p:
        return f"jump to {addr:#x}: page fault, page is {p} (not executable)"
    return f"jump to {addr:#x}: executing"

print(jump(0x08048666))        # into real code: allowed
print(jump(0xbffff7a0))        # into the stack, where injected bytes would sit: blocked
print(jump(0x13370000))        # into unmapped memory
```

NX killed code *injection*. Attackers responded with code *reuse*: instead of supplying new
instructions, point the hijacked return address at instructions that already exist in
executable pages. The simplest form, **return-to-libc**, "returns" into a library function
such as one that runs a command. The general form, **return-oriented programming (ROP)**,
described by Hovav Shacham in 2007, chains many short existing instruction sequences that
each end in a `ret`, so that each `ret` pops the address of the next fragment from the
attacker-written stack. Large programs contain enough such fragments to compute anything.

So NX is necessary but not sufficient. Code reuse needs the attacker to know *where* the
existing code is, which is what the next mitigation hides.

:::note Just-in-time compilers and W^X
JavaScript engines and other **JIT compilers** generate machine code at run time, so they
need memory that is written and then executed. W^X-respecting JITs write code into a
writable page, then switch that page to read-and-execute (with the `mprotect` system call)
before running it, never holding both rights at once. You will model this in an exercise.
:::

## Address-space layout randomisation (ASLR)

Before randomisation, every copy of a program loaded its code, libraries, stack and heap at
the same addresses on every run, so an address found on the attacker's own machine worked on
every victim's. **Address-space layout randomisation (ASLR)** loads each region at a random
offset each time the program starts. Linux added it in 2005, Windows Vista in 2007.

For the program's own code to move, it must be compiled as a **position-independent
executable (PIE)** (`-fPIE -pie`); otherwise only the libraries, stack and heap move, and the
main program's code remains a fixed, reusable target.

ASLR's strength is its **entropy**: the number of random bits in the offset. If a region's
base has $k$ random bits, a blind guess is right with probability $2^{-k}$. How long the
attacker needs depends on whether a failed guess **re-randomises** the layout:

* **Re-randomised** after each failure (the crashed program is restarted fresh): every guess
  is an independent trial with success probability $p = 2^{-k}$, so the number of tries is
  geometrically distributed with mean $1/p = 2^k$.
* **Not re-randomised** (for instance a forking server whose children share the parent's
  layout): the attacker can try each possible offset once, without repetition. The expected
  number of tries is $(2^k + 1)/2$, and at most $2^k$.

```python run
import random

def tries_until_hit(bits, rerandomise, rng):
    n = 2 ** bits
    if rerandomise:
        count = 1
        while rng.randrange(n) != 0:      # a fresh layout each time; attacker guesses 0
            count += 1
        return count
    secret = rng.randrange(n)            # one layout for ever; attacker tries 0, 1, 2, ...
    return secret + 1

rng = random.Random(1)
bits = 8
for rerand in (True, False):
    trials = [tries_until_hit(bits, rerand, rng) for _ in range(20_000)]
    theory = 2 ** bits if rerand else (2 ** bits + 1) / 2
    print(f"re-randomise={rerand!s:<5}  simulated mean {sum(trials)/len(trials):7.1f}   theory {theory}")
```

:::example Is 16 bits enough?
**Problem.** In 2004, Hovav Shacham and colleagues showed (in *On the Effectiveness of
Address-Space Randomization*) that 32-bit Linux ASLR, which randomised library positions
with about 16 bits, could be defeated by brute force against a forking web server in a few
minutes. On x86-64 Linux, library positions typically have 28 random bits. If an attacker can
make 1,000 attempts per second, how long does each case take on average, with and without
re-randomisation?

**Plan.** Expected tries from the formulas above, divided by the rate.

**Solution.**

```python run
rate = 1000                                  # attempts per second
for bits in (16, 28):
    rerand = 2 ** bits / rate                 # seconds, re-randomised
    fixed = (2 ** bits + 1) / 2 / rate        # seconds, fixed layout
    print(f"{bits} bits: fixed layout {fixed:12,.0f} s  ({fixed/3600:7.1f} h);"
          f"  re-randomised {rerand:12,.0f} s  ({rerand/3600:7.1f} h)")
```

1. 16 bits: about 33 seconds on average with a fixed layout, a minute with re-randomisation.
   Brute force is trivial.
2. 28 bits: about 37 hours (fixed) to 75 hours (re-randomised), at a thousand crashes per
   second. Each failed guess usually crashes a process, so the attack is also extremely
   noisy, and a monitoring system or a rate limit on restarts stops it long before then.
3. So 64-bit ASLR turns brute force from trivial into impractical, and turns a silent attack
   into a loud one.

**Check.** $2^{16} = 65{,}536$ tries at 1,000 per second is 65.5 s; half that is about 33 s.
$2^{28} \approx 2.7 \times 10^8$ tries is about $2.7 \times 10^5$ s, or 75 hours.
:::

ASLR's main weakness is that it is defeated *completely* by a single **information leak**.
All code in a library moves together, so learning one address (a leaked return address on
the stack, a function pointer in a heap object) reveals the position of everything in that
library. This is why real exploit chains so often combine two bugs: an out-of-bounds read
to learn the layout, and an out-of-bounds write to use it. It is also why lesson 2's "small,
harmless" read bugs are not harmless.

## Control-flow integrity (CFI)

The mitigations so far try to stop a code pointer being overwritten, or to hide where
useful code is. **Control-flow integrity (CFI)**, proposed by Martín Abadi and colleagues in
2005, takes a different approach: work out at compile time where each indirect jump, call and
return in the program is *allowed* to go, and check at run time that every transfer follows
those rules. Even if an attacker corrupts a code pointer, they can only send control to a
place the program could legitimately have gone.

Transfers come in two directions:

* **Forward edges**: indirect calls and jumps through function pointers or C++ virtual
  methods. A common rule is that an indirect call may target only functions whose **type
  signature** matches the call site. Clang's `-fsanitize=cfi`, Microsoft's Control Flow Guard
  and Intel's **Indirect Branch Tracking** (which requires each legal target to begin with a
  special `ENDBR64` instruction) are forward-edge CFI.
* **Backward edges**: returns. The precise rule is "return to the instruction after the call
  that got you here". A **shadow stack** enforces it: every `call` pushes the return address
  onto both the normal stack and a separate, protected shadow stack; every `ret` compares the
  two and faults if they differ. Intel's **CET** (Control-flow Enforcement Technology) does this
  in hardware, and Arm's **Pointer Authentication** (PAC) achieves a similar effect by putting
  a cryptographic signature into unused high bits of the return address.

```python run
class ControlFlowViolation(Exception):
    pass

class CPU:
    def __init__(self):
        self.stack = []          # ordinary stack: writable by buggy code
        self.shadow = []         # shadow stack: hardware-protected, not writable by data writes

    def call(self, return_to):
        self.stack.append(return_to)
        self.shadow.append(return_to)

    def ret(self):
        addr = self.stack.pop()
        expected = self.shadow.pop()
        if addr != expected:
            raise ControlFlowViolation(f"return to {addr:#x}, expected {expected:#x}")
        return addr

cpu = CPU()
cpu.call(0x08048500)
print("normal return to", hex(cpu.ret()))

cpu.call(0x08048500)
cpu.stack[-1] = 0x08048666       # a buffer overflow overwrites the return address
try:
    cpu.ret()
except ControlFlowViolation as e:
    print("blocked:", e)
```

CFI's weakness is **precision**. A coarse policy ("any indirect call may target any function
entry") still leaves hundreds of legal targets, and research has shown such policies can be
bypassed with code reuse built only from legal targets. Finer policies (matching types) cut
the target sets down but cost more and need the whole program to be compiled with the same
rules. Shadow stacks, by contrast, are precise for returns, which is why hardware support for
them has spread quickly.

## The whole picture, and what lies beyond

| Mitigation | Breaks step | Typical cost | Main bypass |
|---|---|---|---|
| Stack canary | hijack via return address | a few instructions per protected function | info leak; non-contiguous write; corrupting other data |
| NX / W^X | execute injected code | almost free (hardware bit) | code reuse (return-to-libc, ROP) |
| ASLR + PIE | locate code and data | small; PIE costs a little on old 32-bit x86 | info leak; low entropy; no re-randomisation |
| CFI (forward) | redirect calls anywhere | a few per cent | imprecise target sets |
| Shadow stack | redirect returns | very small in hardware | corrupting forward edges instead; disabled for legacy code |
| `_FORTIFY_SOURCE` | some overflows in `memcpy`, `strcpy`, `sprintf` | checks where sizes are known at compile time | sizes the compiler cannot see |
| Full RELRO | overwriting the dynamic linker's function-pointer table | slower start-up | other code pointers |

Every row has a bypass, which is why they are layered. The direction of current work is to
remove step 1 altogether:

* **Hardware memory tagging** (Arm's **Memory Tagging Extension**, MTE): every 16-byte
  granule of memory and every pointer carry a 4-bit tag; an access whose tags disagree
  faults. It catches many overflows and use-after-frees probabilistically, in production,
  at modest cost.
* **Capability hardware** (the **CHERI** research architecture, and Arm's Morello prototype):
  pointers become unforgeable capabilities carrying their own bounds and permissions, checked
  by the processor on every access, so spatial safety is enforced in hardware.
* **Memory-safe languages** for new code: several large projects now report that their rate
  of memory-safety vulnerabilities falls steadily as new code is written in Rust or other
  safe languages, even though old C code remains.

:::warning Common mistakes
1. **Treating a mitigation as a fix.** A canary turns a code-execution bug into a crash,
   which is still a denial-of-service bug. Fix the overflow; the mitigation is the safety net.
2. **Forgetting PIE.** ASLR randomises libraries, but a non-PIE main program sits at a fixed
   address and provides plenty of reusable code.
3. **Ignoring information leaks.** One leaked pointer defeats ASLR; one leaked canary defeats
   the stack protector. Out-of-bounds reads are serious bugs.
4. **Assuming NX stops all code execution.** Code reuse needs no injected code at all.
5. **Thinking the stack protector covers everything.** It checks only at function return,
   only for contiguous overflows, and only for the return address region.
6. **Disabling protections to "make the code work".** If a program fails under
   `-fstack-protector` or AddressSanitizer, it has a bug; switching the check off hides it.
:::

:::quiz Quick check
- q: "A stack canary is checked..."
  options: ["every time a local variable is written", "just before the function returns", "when the program starts", "only when the program crashes"]
  answer: B
  solution: |
    1. The prologue stores the canary on entry; the epilogue compares it just before `ret`.
    2. That is enough to stop a corrupted return address being *used*, which happens at `ret`.
    3. Checking every write (A) would be far too slow; that is closer to what sanitizers do. C is when the canary *value* is chosen. D has the order backwards: the check causes the controlled crash.
- q: "Which mitigation was the main motivation for attackers to develop return-oriented programming?"
  options: ["ASLR", "NX / DEP", "Stack canaries", "Full RELRO"]
  answer: B
  solution: |
    1. Return-oriented programming reuses instructions already in executable pages instead of injecting new ones.
    2. That only became necessary once injected code on the stack and heap could no longer run, i.e. once **NX/DEP** marked them non-executable.
    3. ASLR (A) makes ROP harder (the fragments' addresses are unknown) rather than motivating it; canaries (C) and RELRO (D) protect specific pointers.
- q: "A library's base address has 20 random bits and every failed guess restarts the program with a fresh layout. What is the expected number of guesses?"
  options: ["$2^{19}$", "$2^{19} + 0.5$", "$2^{20}$", "20"]
  answer: C
  solution: |
    1. With re-randomisation each guess succeeds independently with probability $p = 2^{-20}$.
    2. The number of trials until the first success is geometric with mean $1/p = 2^{20}$.
    3. $(2^{20}+1)/2 = 2^{19} + 0.5$ (B) is the answer when the layout stays fixed; A is roughly the same; D confuses bits with values.
- q: "Which of these defeat ASLR on their own, without guessing? Select all that apply."
  type: multi
  options: ["An out-of-bounds read that reveals a return address on the stack", "A non-PIE main program whose code is always at the same address", "A stack canary", "A shadow stack"]
  answer: [A, B]
  solution: |
    1. A: a leaked return address reveals where the code it points into was loaded, and everything in that module moves together.
    2. B: if the main program is not position-independent, its code is not randomised, so it offers fixed addresses to reuse.
    3. C and D are other mitigations; they do not reveal any addresses.
:::

## Exercises

:::exercise [easy] Which step does it break?
Map each mitigation to the attack step it primarily breaks, using the words `"hijack"`,
`"locate"`, `"execute"` or `"redirect"` from this lesson's table.

```python starter
answers = {"canary": "", "aslr": "", "nx": "", "cfi": "", "shadow_stack": ""}
```

```python tests
assert answers["canary"] == "hijack"
assert answers["aslr"] == "locate"
assert answers["nx"] == "execute"
assert answers["cfi"] == "redirect"
assert answers["shadow_stack"] in ("hijack", "redirect"), "a shadow stack detects a hijacked return"
```

:::solution
```python
answers = {"canary": "hijack", "aslr": "locate", "nx": "execute",
           "cfi": "redirect", "shadow_stack": "redirect"}
```
Canaries detect the overwrite of the return address (hijack). ASLR hides addresses
(locate). NX refuses to run data (execute). CFI limits where control may go (redirect).
A shadow stack is backward-edge CFI: it can be described as detecting the hijack or limiting
the redirect, and both answers are accepted.
:::
:::

:::exercise [easy] Check the canary
Write `epilogue(frame, offset, canary)` that returns `"ok"` if the bytes of `frame` starting
at `offset` equal `canary` (a `bytes` value), and `"*** stack smashing detected ***"`
otherwise.

```python starter
def epilogue(frame, offset, canary):
    pass
```

```python tests
c = b"\x00\x8f\x21\xd4"
f = bytearray(32); f[20:24] = c
assert epilogue(f, 20, c) == "ok"
f[22] = 0x41
assert epilogue(f, 20, c) == "*** stack smashing detected ***"
g = bytearray(32); g[20:24] = c; g[19] = 0x41
assert epilogue(g, 20, c) == "ok", "a write next to the canary is not detected"
```

:::solution
```python
def epilogue(frame, offset, canary):
    if bytes(frame[offset:offset + len(canary)]) == canary:
        return "ok"
    return "*** stack smashing detected ***"
```
The last test is a reminder of the canary's limit: it only notices writes that change the
canary itself. Anything that stops short of it, or skips over it, goes unnoticed.
:::
:::

:::exercise [medium] Brute-force arithmetic
Write `expected_guesses(bits, rerandomise)` (mean number of guesses to hit a $k$-bit random
offset) and `p_success(bits, attempts, rerandomise)` (probability of at least one hit within
`attempts` guesses). With re-randomisation the guesses are independent; without, the
attacker never repeats a guess.

```python starter
def expected_guesses(bits, rerandomise):
    pass

def p_success(bits, attempts, rerandomise):
    pass
```

```python tests
import math
assert expected_guesses(8, True) == 256
assert expected_guesses(8, False) == 128.5
assert p_success(8, 256, False) == 1.0
assert p_success(8, 128, False) == 0.5
assert math.isclose(p_success(8, 256, True), 1 - (255/256) ** 256)
assert p_success(4, 100, False) == 1.0, "cannot exceed 1"
assert p_success(28, 0, True) == 0.0
```

:::hint
Re-randomised: $1 - (1 - 2^{-k})^{a}$. Fixed layout: each guess eliminates one possibility,
so after $a$ distinct guesses the probability is $\min(1, a / 2^k)$.
:::

:::solution
```python
def expected_guesses(bits, rerandomise):
    n = 2 ** bits
    return n if rerandomise else (n + 1) / 2

def p_success(bits, attempts, rerandomise):
    n = 2 ** bits
    if rerandomise:
        return 1 - (1 - 1 / n) ** attempts
    return min(1.0, attempts / n)
```
After $2^k$ attempts the fixed-layout attacker is certain to have succeeded, while the
re-randomised one has only about $1 - 1/e \approx 63\%$. Re-randomisation roughly doubles the
expected work and removes the guarantee, but it cannot rescue too few bits.
:::
:::

:::exercise [medium] A shadow stack with nested calls
Extend the lesson's shadow stack: write a class `ShadowCPU` with `call(return_to)`,
`ret()` (returns the address, or raises `ControlFlowViolation` on a mismatch), and
`corrupt(depth, value)` that overwrites the ordinary stack entry `depth` places from the top
(`depth=0` is the top), as a buffer overflow would. `ret()` on an empty stack should raise
`IndexError`.

```python starter
class ControlFlowViolation(Exception):
    pass

class ShadowCPU:
    pass
```

```python tests
cpu = ShadowCPU()
cpu.call(0x100); cpu.call(0x200); cpu.call(0x300)
assert cpu.ret() == 0x300
cpu.corrupt(1, 0xdead)          # corrupt the outermost frame's return address
assert cpu.ret() == 0x200
try:
    cpu.ret()
except ControlFlowViolation:
    pass
else:
    raise AssertionError("corrupted return must be caught")
try:
    ShadowCPU().ret()
except IndexError:
    pass
else:
    raise AssertionError("empty stack")
```

:::solution
```python
class ControlFlowViolation(Exception):
    pass

class ShadowCPU:
    def __init__(self):
        self.stack = []
        self.shadow = []

    def call(self, return_to):
        self.stack.append(return_to)
        self.shadow.append(return_to)

    def corrupt(self, depth, value):
        self.stack[-1 - depth] = value

    def ret(self):
        addr = self.stack.pop()
        expected = self.shadow.pop()
        if addr != expected:
            raise ControlFlowViolation(f"{addr:#x} != {expected:#x}")
        return addr
```
The corruption of an outer frame is detected only when *that* frame returns, which is
exactly the moment the bad address would have been used. The real shadow stack lives in
pages that ordinary store instructions cannot write, which is what our separate list models.
:::
:::

:::exercise [hard] Fine-grained versus coarse CFI
A program has functions with type signatures, given as a dict `functions` mapping name to
signature string (e.g. `"int(int)"`). Write `allowed_targets(functions, signature, policy)`
returning the sorted list of functions an indirect call with that signature may reach:
under `policy="coarse"` any function; under `"typed"` only functions with the same
signature. Then write `indirect_call(functions, target, signature, policy)` that returns the
target name if allowed and raises `ControlFlowViolation` otherwise.

```python starter
class ControlFlowViolation(Exception):
    pass

def allowed_targets(functions, signature, policy):
    pass

def indirect_call(functions, target, signature, policy):
    pass
```

```python tests
fns = {"compare_ints": "int(int,int)", "compare_names": "int(int,int)",
       "run_command": "int(char*)", "log_msg": "void(char*)", "free_obj": "void(void*)"}
assert allowed_targets(fns, "int(int,int)", "coarse") == sorted(fns)
assert allowed_targets(fns, "int(int,int)", "typed") == ["compare_ints", "compare_names"]
assert indirect_call(fns, "compare_names", "int(int,int)", "typed") == "compare_names"
assert indirect_call(fns, "run_command", "int(int,int)", "coarse") == "run_command"
try:
    indirect_call(fns, "run_command", "int(int,int)", "typed")
except ControlFlowViolation:
    pass
else:
    raise AssertionError("typed CFI must block a signature mismatch")
try:
    indirect_call(fns, "not_a_function", "int(int,int)", "coarse")
except ControlFlowViolation:
    pass
else:
    raise AssertionError("only function entries are legal targets")
```

:::hint
`allowed_targets` is a filter over `functions.items()`. `indirect_call` checks membership in
that list.
:::

:::solution
```python
class ControlFlowViolation(Exception):
    pass

def allowed_targets(functions, signature, policy):
    if policy == "coarse":
        return sorted(functions)
    if policy == "typed":
        return sorted(name for name, sig in functions.items() if sig == signature)
    raise ValueError(f"unknown policy {policy!r}")

def indirect_call(functions, target, signature, policy):
    if target not in allowed_targets(functions, signature, policy):
        raise ControlFlowViolation(f"{target} not allowed for {signature} under {policy}")
    return target
```
Under the coarse policy, a corrupted comparison-function pointer can still reach
`run_command`, which is exactly the kind of dangerous legal target that code-reuse attacks
look for. The typed policy shrinks the choice to the two comparison functions. Neither policy
can tell *which* of two same-typed functions was intended: CFI limits the damage, it does not
restore the original pointer.
:::
:::

:::exercise [hard] A W^X page manager for a JIT
Write a class `Pages` that tracks permissions for named pages, enforcing W^X:

* `map(page, perms)` creates a page with permissions such as `"rw-"` or `"r-x"`;
* `protect(page, perms)` changes them;
* both raise `PermissionError` if `perms` contains both `w` and `x`;
* `write(page, data)` requires `w`, `execute(page)` requires `x` and returns the stored data;
  otherwise raise `PermissionError`.

Then write `jit_run(pages, page, code)` that follows the safe JIT sequence: map the page
writable, write the code, switch to read-execute, execute it, and return the result.

```python starter
class Pages:
    pass

def jit_run(pages, page, code):
    pass
```

```python tests
p = Pages()
for bad in ("rwx", "-wx"):
    try:
        p.map("x", bad)
    except PermissionError:
        pass
    else:
        raise AssertionError(f"{bad} must be refused")
p.map("stack", "rw-")
p.write("stack", b"\x90\x90")
try:
    p.execute("stack")
except PermissionError:
    pass
else:
    raise AssertionError("the stack is not executable")
assert jit_run(p, "jit1", b"ADD r1, r2") == b"ADD r1, r2"
try:
    p.write("jit1", b"patched")
except PermissionError:
    pass
else:
    raise AssertionError("JIT page must not be writable while executable")
try:
    p.protect("stack", "rwx")
except PermissionError:
    pass
else:
    raise AssertionError("protect must enforce W^X too")
```

:::hint
Store `perms` and `data` per page in dictionaries. Put the W^X check in one helper used by
both `map` and `protect`, so the policy cannot be forgotten in one of them (economy of
mechanism, lesson 1).
:::

:::solution
```python
class Pages:
    def __init__(self):
        self.perms = {}
        self.data = {}

    @staticmethod
    def _check_wx(perms):
        if "w" in perms and "x" in perms:
            raise PermissionError(f"W^X violation: {perms}")

    def map(self, page, perms):
        self._check_wx(perms)
        self.perms[page] = perms
        self.data[page] = b""

    def protect(self, page, perms):
        self._check_wx(perms)
        self.perms[page] = perms

    def write(self, page, data):
        if "w" not in self.perms[page]:
            raise PermissionError(f"{page} is not writable")
        self.data[page] = data

    def execute(self, page):
        if "x" not in self.perms[page]:
            raise PermissionError(f"{page} is not executable")
        return self.data[page]

def jit_run(pages, page, code):
    pages.map(page, "rw-")
    pages.write(page, code)
    pages.protect(page, "r-x")
    return pages.execute(page)
```
At no moment is the JIT page both writable and executable, so a bug that lets an attacker
write into memory can never write into code that will run. Real engines go further, for
example mapping the same physical memory twice (one writable view, one executable view, at
unrelated addresses) so that switching costs no system call.
:::
:::

:::summary
- Memory-corruption attacks proceed in steps (corrupt, hijack, locate, execute, redirect), and each mitigation breaks one step; together they give defence in depth inside a process.
- **Stack canaries** put a random value (with a NUL byte) between buffers and the return address and check it before returning; compilers also move arrays above scalars. Leaks, non-contiguous writes and other targets remain.
- **NX / W^X** makes data pages non-executable, ending code injection; attackers moved to **code reuse** (return-to-libc, **ROP**).
- **ASLR** (with **PIE**) randomises where code and data live; its strength is its entropy, and with $k$ bits an attacker needs about $2^k$ guesses with re-randomisation or $(2^k+1)/2$ without. One **information leak** defeats it.
- **CFI** restricts indirect calls to legal targets (forward edges) and **shadow stacks** check returns (backward edges); hardware support (Intel CET, Arm PAC and BTI) makes them cheap. Precision is the limit.
- Mitigations make exploitation harder; they do not remove bugs. Memory tagging, capability hardware such as CHERI, and memory-safe languages aim at the root cause.
:::
