---
title: "Pointers and addresses"
minutes: 75
objectives:
  - "Describe memory as numbered bytes and a variable as a few of those bytes at an address"
  - "Use `&` to take an address and `*` to read and write through a pointer"
  - "Write functions that change their caller's variables, or return several results, through pointer parameters"
  - "Explain pointer arithmetic, `NULL`, pointers to pointers and `const` with pointers"
  - "Recognise dangling pointers and null dereferences before they crash a program"
---

In Python you can write a function that changes a list you pass to it, but no function can
change an integer you pass to it: `def bump(n): n += 1` does nothing to the caller's
variable. C has the same rule (every argument is a copy), yet C's standard library has
`scanf`, which reads a number from the keyboard *into your variable*, and `strtol`, which
returns a number and also tells you where it stopped reading. How can a function reach
into its caller's variables? The answer is the most important idea in C, and the one that
explains most of its power and most of its bugs: the **pointer**.

## Memory is a row of numbered bytes

To a C program, memory is one enormous array of **bytes** (8 bits each), numbered from 0
upwards. The number of a byte is its **address**. A variable is simply a few consecutive
bytes at some address: an `int` takes 4, a `double` 8, a `char` 1.

```text
 address:   ...  1000  1001  1002  1003  1004  1005 ...
           ┌─────┬─────┬─────┬─────┬─────┬─────┬─────┐
 memory:   │ ... │  2A │  00 │  00 │  00 │ ... │ ... │
           └─────┴─────┴─────┴─────┴─────┴─────┴─────┘
                 └────── int x = 42 ─────┘
```

The value 42 is `0x2A`. On x86 and ARM machines, the **least significant byte comes first**,
at the lowest address. This byte order is called **little-endian**.

A **pointer** is a variable whose value is an address. Two operators connect them:

* `&x` ("address of x") gives the address of the variable `x`.
* `*p` ("the thing p points to") follows the address stored in `p`. Reading or writing `*p`
  is called **dereferencing** `p`.

A pointer's type says what kind of value lives at the address: an `int *` points at an
`int`, a `double *` at a `double`. Here is a pointer in action:

```c
#include <stdio.h>

int main(void)
{
    int x = 42;
    int *p = &x;          /* p holds the address of x */

    printf("x  = %d\n", x);
    printf("&x = %p\n", (void *)&x);
    printf("p  = %p\n", (void *)p);
    printf("*p = %d\n", *p);
    printf("sizeof x = %zu, sizeof p = %zu\n", sizeof x, sizeof p);

    *p = 99;              /* write through the pointer */
    printf("after *p = 99, x = %d\n", x);
    return 0;
}
```

```text
x  = 42
&x = 0x7ffe27cc861c
p  = 0x7ffe27cc861c
*p = 42
sizeof x = 4, sizeof p = 8
after *p = 99, x = 99
```

`%p` prints an address in hexadecimal. Run the program again and the address changes (the
next run gave `0x7ffcf80b098c`), because the operating system places the program's memory
at a random spot each time, a security feature called **address space layout
randomisation**. The *relationships* between addresses stay the same. On a 64-bit machine
every pointer is 8 bytes, whatever it points to.

Notice the two meanings of `*`. In a declaration, `int *p` says "p is a pointer to int".
In an expression, `*p` follows the pointer. Writing `*p = 99` changed `x`, because `p`
holds `x`'s address: they are two routes to the same 4 bytes.

We can build a working model of this in Python. A `bytearray` is a row of bytes, an address
is an index into it, and the `struct` module converts between numbers and their bytes
exactly as C does (`"<i"` means "little-endian 4-byte int"):

```python run
import struct

mem = bytearray(32)                  # 32 bytes of "RAM", all zero

def store_int(addr, value):
    struct.pack_into("<i", mem, addr, value)

def load_int(addr):
    return struct.unpack_from("<i", mem, addr)[0]

X = 8                                # pretend the compiler put x at address 8
store_int(X, 0x12345678)             # int x = 0x12345678;
p = X                                # int *p = &x;   (a pointer is just a number)
print("bytes of x:", mem[X:X + 4].hex(" "), "  (little-endian: lowest byte first)")
print("*p =", hex(load_int(p)))
store_int(p, 99)                     # *p = 99;
print("x  =", load_int(X))
print("whole memory:", mem.hex(" "))
```

The real C program agrees about the byte order:

```c
int x = 0x12345678;
unsigned char *b = (unsigned char *)&x;
for (int i = 0; i < 4; i++) {
    printf("byte %d at %p: 0x%02X\n", i, (void *)(b + i), b[i]);
}
```

```text
byte 0 at 0x7fff35c0b5a8: 0x78
byte 1 at 0x7fff35c0b5a9: 0x56
byte 2 at 0x7fff35c0b5aa: 0x34
byte 3 at 0x7fff35c0b5ab: 0x12
```

Looking at any object as raw bytes through an `unsigned char *` is always allowed in C, and
it is how functions such as `memcpy` work.

## Pointers as function parameters

C passes every argument **by value**: the function gets a copy. To let a function change
the caller's variable, pass the variable's *address*; the function then writes through the
pointer. The classic example is swapping two variables:

```c
#include <stdio.h>

void swap_values(int a, int b)       /* gets copies */
{
    int tmp = a;
    a = b;
    b = tmp;
}

void swap(int *a, int *b)            /* gets addresses */
{
    int tmp = *a;
    *a = *b;
    *b = tmp;
}

int main(void)
{
    int x = 1, y = 2;
    swap_values(x, y);
    printf("after swap_values: x=%d y=%d\n", x, y);
    swap(&x, &y);
    printf("after swap:        x=%d y=%d\n", x, y);
    return 0;
}
```

```text
after swap_values: x=1 y=2
after swap:        x=2 y=1
```

`swap_values` swapped its own copies, which vanished when it returned. `swap` received the
two addresses, and `*a = *b` copied the value at one address to the other. The pointer
itself is still passed by value (the function gets a copy of the address), but a copy of
an address leads to the same place.

This is how `scanf("%d", &n)` stores a number in `n`: you hand it the address. It also
gives C a way to return several results: the return value reports success or failure, and
the results go out through **output parameters**.

:::example Returning two results through pointers
**Problem.** Write `divmod(a, b, q, r)`, which computes both the quotient and the remainder
of `a / b`, and reports an error instead of crashing when `b` is 0.

**Plan.** Return an `int` status code (0 for success, -1 for failure, a common C
convention), and write the two results through the pointers `q` and `r`. The caller
passes the addresses of its own variables.

**Solution.**

1. Check `b` first and return -1 without touching the outputs.
2. Otherwise store `a / b` at `*q` and `a % b` at `*r`, and return 0.
3. In `main`, declare `quot` and `rem`, pass `&quot` and `&rem`, and test the status.

```c
#include <stdio.h>

/* Returns 0 on success, -1 if b is zero. Results go through q and r. */
int divmod(int a, int b, int *q, int *r)
{
    if (b == 0) {
        return -1;
    }
    *q = a / b;
    *r = a % b;
    return 0;
}

int main(void)
{
    int quot, rem;
    if (divmod(17, 5, &quot, &rem) == 0) {
        printf("17 = 5 * %d + %d\n", quot, rem);
    }
    if (divmod(1, 0, &quot, &rem) != 0) {
        printf("cannot divide by zero\n");
    }
    return 0;
}
```

```text
17 = 5 * 3 + 2
cannot divide by zero
```

**Check.** $5 \times 3 + 2 = 17$. In Python you would return a tuple `(q, r)` and raise an
exception for division by zero; C has neither tuples nor exceptions, so status codes and
output parameters are the everyday substitute. You will see this pattern throughout the
C standard library and POSIX.
:::

## NULL and the dangers of following a bad address

A pointer that points nowhere should hold **`NULL`**, a special null pointer value (address
0 on all mainstream machines). Dereferencing `NULL` is an error. On a desktop operating
system the first page of memory is deliberately left unmapped, so the processor traps and
the operating system kills the program with a **segmentation fault**:

```c
int *p = NULL;
printf("about to dereference NULL...\n");
fflush(stdout);
printf("%d\n", *p);
```

```text
$ ./null
about to dereference NULL...
Segmentation fault
```

(The shell reports the crash, and the program's exit status is 139, which is 128 plus
signal number 11, SIGSEGV. Some shells add "(core dumped)".) A crash is actually the lucky
outcome: it tells you exactly that something is wrong. The `fflush(stdout)` forces the
first line out before the crash; without it, buffered output can be lost, which makes
crashes look as if they happened earlier than they did.

Worse are pointers that hold an address that *was* valid. A **dangling pointer** points
at memory whose lifetime has ended. The commonest way to make one is to return the
address of a local variable. Local variables live in the function's **stack frame**, which
is reclaimed when the function returns and reused by the next call:

```c
int *make_counter(void)
{
    int count = 0;
    return &count;          /* count dies when the function returns */
}
```

```text
dangle.c:6:12: warning: function returns address of local variable [-Wreturn-local-addr]
```

GCC is so sure this is a mistake that it compiles the `return` as `return NULL`, and the
program printed `(nil)`. Other compilers return the real, dead address, and a later read
quietly returns whatever the next function call put there. Lesson 5 shows the right way to
create something that outlives a function: allocate it on the **heap** with `malloc`.

Rules that prevent most pointer crashes:

1. Initialise every pointer, to a valid address or to `NULL`.
2. Check for `NULL` before dereferencing a pointer that might be null.
3. Never return or keep the address of a local variable after its function returns.

## Pointer arithmetic

Adding an integer to a pointer moves it by that many *elements*, not bytes. If `p` is an
`int *`, then `p + 1` is the address 4 bytes further on, because that is where the next
`int` would be. For a `char *` it is 1 byte further, for a `double *` 8. Subtracting two
pointers into the same array gives the number of elements between them.

```c
int a[4] = {10, 20, 30, 40};
int *p = &a[0];
char *c = (char *)&a[0];
double d[2];
double *q = &d[0];

printf("p   = %p   p+1 = %p\n", (void *)p, (void *)(p + 1));
printf("c   = %p   c+1 = %p\n", (void *)c, (void *)(c + 1));
printf("q   = %p   q+1 = %p\n", (void *)q, (void *)(q + 1));
printf("*(p+2) = %d\n", *(p + 2));
printf("(p+3) - p = %td elements\n", (p + 3) - p);
```

```text
p   = 0x7ffe0a40d440   p+1 = 0x7ffe0a40d444
c   = 0x7ffe0a40d440   c+1 = 0x7ffe0a40d441
q   = 0x7ffe0a40d450   q+1 = 0x7ffe0a40d458
*(p+2) = 30
(p+3) - p = 3 elements
```

In general, for a pointer `p` to type `T`,

$$ \text{address}(p + i) = \text{address}(p) + i \times \texttt{sizeof(T)}. $$

This rule is the whole secret of C arrays, which lesson 4 explores: `a[i]` is defined to mean
`*(a + i)`. In the Python model a pointer is an index, so pointer arithmetic is
multiplication and addition:

```python run
import struct

mem = bytearray(64)
A = 16                                   # int a[4] lives at address 16
for i, v in enumerate([10, 20, 30, 40]):
    struct.pack_into("<i", mem, A + 4 * i, v)

SIZEOF_INT = 4
def ptr_add(p, i, size):                 # p + i for a pointer to a type of this size
    return p + i * size

p = A
for i in range(4):
    addr = ptr_add(p, i, SIZEOF_INT)
    print("p + %d = %d, *(p + %d) = %d" % (i, addr, i, struct.unpack_from("<i", mem, addr)[0]))

end = ptr_add(p, 3, SIZEOF_INT)
print("(p+3) - p =", (end - p) // SIZEOF_INT, "elements")
```

Pointer arithmetic is only valid within one array (plus the address one past its end).
Stepping outside it, or comparing pointers into different objects, is undefined behaviour;
lesson 8 explains what that means.

## Pointers to pointers, and const

A pointer is itself a variable stored in memory, so it has an address too, and you can
point at it. An `int **` is a pointer to a pointer to an `int`. You need one when a function
must change *which thing* a caller's pointer points at.

:::example Changing where a pointer points
**Problem.** Write `point_at_larger(pp, a, b)`, which makes the caller's pointer point at
whichever of two `int`s is larger.

**Plan.** The caller's pointer is a variable we must change, so (as with `swap`) we need its
address: an `int **`. Writing `*pp = a` changes the caller's pointer. Following two levels,
`**pp`, reaches the `int` itself.

**Solution.**

```c
#include <stdio.h>

/* Make *pp point at whichever of a, b holds the larger value. */
void point_at_larger(int **pp, int *a, int *b)
{
    *pp = (*a >= *b) ? a : b;
}

int main(void)
{
    int x = 3, y = 8;
    int *best = NULL;
    int **pp = &best;

    point_at_larger(pp, &x, &y);
    printf("best points at %s, value %d\n", best == &x ? "x" : "y", *best);
    **pp = 0;                       /* through two levels: sets y to 0 */
    printf("x=%d y=%d\n", x, y);
    point_at_larger(&best, &x, &y);
    printf("best points at %s, value %d\n", best == &x ? "x" : "y", *best);
    return 0;
}
```

```text
best points at y, value 8
x=3 y=0
best points at x, value 3
```

**Check.** Draw it. `pp` holds the address of `best`; `best` holds the address of `y`; so
`**pp` is `y`, and setting it to 0 makes `x` the larger. Comparing `best == &x` compares
addresses, not values.

```text
  pp ──► best ──► y
 (int**) (int*)  (int)
```
:::

**`const` with pointers.** `const` promises that something will not be changed through this
name, and the compiler enforces the promise. Where you put it matters:

* `const int *p`: a pointer to a constant `int`. You may move `p`, but not change `*p`.
* `int *const q`: a constant pointer. You may change `*q`, but not make `q` point elsewhere.

```c
int x = 1, y = 2;
const int *p = &x;     /* pointer to const int: can't change *p */
int *const q = &x;     /* const pointer: can't change q */
p = &y;                /* fine */
*q = 5;                /* fine */
*p = 7;                /* error */
q = &y;                /* error */
```

```text
constp.c:10:8: error: assignment of read-only location '*p'
constp.c:11:7: error: assignment of read-only variable 'q'
```

Read declarations from right to left: `const int *p` is "p is a pointer to an int that is
const". Use `const T *` for every pointer parameter that a function only reads; it documents
your intent and lets the compiler catch mistakes. `strlen(const char *s)` is declared that
way.

:::warning Common mistakes with pointers
1. **Dereferencing an uninitialised pointer.** `int *p; *p = 5;` writes to a random
   address. Initialise pointers when you declare them.
2. **Forgetting `&`.** `scanf("%d", n)` passes the *value* of `n` as if it were an address.
   GCC's `-Wformat` warns; the program would crash or corrupt memory.
3. **Confusing `p` and `*p`.** `p = 5` sets the address (a compile warning about making a
   pointer from an integer); `*p = 5` sets the value it points at.
4. **One star for two pointers.** `int *p, q;` declares a pointer `p` and an *int* `q`. The
   star binds to the name. Write `int *p, *q;` or one declaration per line.
5. **Returning the address of a local variable.** The memory is reclaimed when the function
   returns. GCC warns with `-Wreturn-local-addr`.
6. **Pointer arithmetic in bytes.** `p + 4` on an `int *` moves 16 bytes, not 4.
7. **Not checking for `NULL`** before dereferencing a pointer returned by a function that
   can fail (such as `malloc` or `fopen`).
:::

:::quiz Quick check
- q: "After `int a = 5; int *p = &a; *p = *p * 2;`, what is `a`?"
  options: ["`5`", "`10`", "The address of `a` times 2", "A compile error"]
  answer: B
  solution: |
    1. `p` holds the address of `a`, so `*p` *is* `a`.
    2. `*p * 2` reads `a` (5) and doubles it: 10.
    3. `*p = 10` writes 10 into `a`. So `a` is **10**.
    4. C would be `p * 2`, which is not even legal; A forgets that writing through `p` changes `a`.
- q: "On a 64-bit machine, `double *q` holds the address 1000. What address is `q + 3`?"
  options: ["1003", "1012", "1024", "1006"]
  answer: C
  solution: |
    1. Pointer arithmetic counts elements: `q + 3` is three `double`s further on.
    2. A `double` is 8 bytes, so the address grows by $3 \times 8 = 24$.
    3. $1000 + 24 =$ **1024**. A treats it as bytes; B uses 4-byte elements; D uses 2.
- q: "Which declarations or statements are errors, given `int x; const int *p = &x; int *const q = &x;`? Select all that apply."
  type: multi
  options: ["`p = NULL;`", "`*p = 3;`", "`*q = 3;`", "`q = NULL;`"]
  answer: [B, D]
  solution: |
    1. `p` is a pointer to const int: the pointer can move (A is fine) but `*p` cannot be written (B is an error).
    2. `q` is a const pointer to int: the value it points at can change (C is fine) but `q` itself cannot (D is an error).
- q: "Why does `void inc(int n) { n++; }` not change the caller's variable?"
  options: ["`n++` is not allowed on parameters", "C passes arguments by value, so `n` is a copy", "The function should return `void *`", "It does change it; the caller must print it with `%p`"]
  answer: B
  solution: |
    1. Every C argument is copied into the parameter when the function is called.
    2. `n++` increments the copy, which disappears when the function returns: **B**.
    3. The fix is `void inc(int *n) { (*n)++; }` called as `inc(&x)`. A, C and D describe rules that do not exist.
:::

## Exercises

:::exercise [easy] Loading and storing by hand
Without the `struct` module, write `store_i32(mem, addr, value)`, which writes a 32-bit
signed integer into the `bytearray` `mem` at `addr` in little-endian order, and
`load_i32(mem, addr)`, which reads it back. Use shifts, masks and two's complement as in
lesson 2.

```python starter
def store_i32(mem, addr, value):
    pass

def load_i32(mem, addr):
    pass
```

```python tests
m = bytearray(16)
store_i32(m, 4, 0x12345678)
assert m[4:8] == bytes([0x78, 0x56, 0x34, 0x12]), "lowest byte goes first"
assert load_i32(m, 4) == 0x12345678
store_i32(m, 8, -1)
assert m[8:12] == b"\xff\xff\xff\xff"
assert load_i32(m, 8) == -1
store_i32(m, 0, -2**31)
assert load_i32(m, 0) == -2**31
store_i32(m, 12, 42)
assert load_i32(m, 12) == 42 and m[0:4] == bytes([0, 0, 0, 0x80])
```

:::solution
```python
def store_i32(mem, addr, value):
    value &= 0xFFFFFFFF                    # two's complement bit pattern
    for i in range(4):
        mem[addr + i] = (value >> (8 * i)) & 0xFF

def load_i32(mem, addr):
    value = 0
    for i in range(4):
        value |= mem[addr + i] << (8 * i)
    return value - 2**32 if value >= 2**31 else value
```
Little-endian puts byte $i$ (bits $8i$ to $8i+7$) at address `addr + i`. Masking with
`0xFFFFFFFF` first turns a negative number into its two's complement pattern, so -1 becomes
four `0xFF` bytes. Loading reverses the process and reinterprets a set top bit as negative.
This is exactly what `struct.pack_into("<i", ...)` and the processor's load and store
instructions do.
:::
:::

:::exercise [easy] Trace the pointers
Without running it, work out what this program prints. Draw a box for each variable and an
arrow for each pointer, and update the drawing line by line.

```c
#include <stdio.h>

void bump(int *p, int n)
{
    *p += n;
    n = 0;
    p = NULL;
}

int main(void)
{
    int a = 10, b = 20;
    int *p = &a;
    int *q = p;
    *q = 15;
    p = &b;
    *p = *q + 1;
    bump(q, 5);
    printf("a=%d b=%d\n", a, b);
    printf("%d\n", p == q);
    printf("%d\n", *p == *q + 1);
    return 0;
}
```

:::solution
The real output is:

```text
a=20 b=16
0
0
```

1. `p` and `q` both point at `a`. `*q = 15` sets `a` to 15.
2. `p = &b` moves `p`; `q` still points at `a`. `*p = *q + 1` sets `b` to 15 + 1 = 16.
3. `bump(q, 5)` receives a copy of `q` (the address of `a`) and a copy of 5. `*p += n` adds 5
   to `a`, making 20. Setting its own copies `n` and `p` to 0 and `NULL` has no effect on
   `main`.
4. `p == q` compares addresses: `&b` versus `&a`, not equal, so 0.
5. `*p == *q + 1` is `16 == 21`, false, so 0.
:::
:::

:::exercise [medium] Following a chain of pointers
In this model, memory is a `bytearray`, `int`s are 4 bytes and pointers are 8 bytes, both
little-endian, and the null pointer is 0. Write `deref(mem, addr, levels)`: `addr` is the
address of a variable of type `int` followed by `levels` stars (so `levels == 2` means `addr`
holds an `int **`). Follow the pointers and return the `int` at the end. If any pointer on
the way is `NULL`, raise `ValueError("NULL dereference")`.

```python starter
import struct

def deref(mem, addr, levels):
    pass
```

```python tests
import struct
m = bytearray(64)
struct.pack_into("<i", m, 8, 42)          # int x = 42 at 8
struct.pack_into("<Q", m, 16, 8)          # int *p = &x at 16
struct.pack_into("<Q", m, 24, 16)         # int **pp = &p at 24
struct.pack_into("<Q", m, 32, 24)         # int ***ppp = &pp at 32
assert deref(m, 8, 0) == 42
assert deref(m, 16, 1) == 42
assert deref(m, 24, 2) == 42
assert deref(m, 32, 3) == 42
struct.pack_into("<Q", m, 40, 0)          # int **bad = NULL at 40
try:
    deref(m, 40, 2)
    assert False, "should raise for NULL"
except ValueError as e:
    assert "NULL" in str(e)
```

:::hint
Each level reads an 8-byte address (`"<Q"`) and replaces `addr` with it. After the loop,
read a 4-byte `int` (`"<i"`).
:::

:::solution
```python
import struct

def deref(mem, addr, levels):
    for _ in range(levels):
        addr = struct.unpack_from("<Q", mem, addr)[0]   # follow one pointer
        if addr == 0:
            raise ValueError("NULL dereference")
    return struct.unpack_from("<i", mem, addr)[0]
```
Each `*` means "read the address stored here, then go there". With `levels` stars you read
`levels` addresses and finally the `int`. The null check happens before the next read, just
as a careful C programmer writes `if (p != NULL)` before `*p`. A real machine does not check:
it lets the read of address 0 fault.
:::
:::

:::exercise [medium] Output parameters
Model the C function `int divmod(int a, int b, int *q, int *r)` from the worked example on a
`bytearray`. Write `divmod_c(mem, a, b, q_addr, r_addr)`: if `b` is 0, return -1 and leave
memory unchanged; otherwise store C's quotient and remainder (truncating toward zero) as
4-byte little-endian `int`s at the two addresses and return 0.

```python starter
import struct

def divmod_c(mem, a, b, q_addr, r_addr):
    pass
```

```python tests
import struct
m = bytearray(16)
assert divmod_c(m, 17, 5, 0, 4) == 0
assert struct.unpack_from("<ii", m, 0) == (3, 2)
assert divmod_c(m, -17, 5, 8, 12) == 0
assert struct.unpack_from("<ii", m, 8) == (-3, -2), "C truncates toward zero"
before = bytes(m)
assert divmod_c(m, 1, 0, 0, 4) == -1
assert bytes(m) == before, "memory must not change on failure"
```

:::hint
Reuse `c_div` from lesson 1 for the quotient, and compute the remainder as `a - q * b`.
:::

:::solution
```python
import struct

def divmod_c(mem, a, b, q_addr, r_addr):
    if b == 0:
        return -1
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    struct.pack_into("<i", mem, q_addr, q)      # *q = a / b;
    struct.pack_into("<i", mem, r_addr, a - q * b)  # *r = a % b;
    return 0
```
The status code is the function's return value; the real results travel through the
addresses the caller supplied. Checking `b` before any store means the caller's variables
are untouched on failure, which is the polite convention: a function that fails should not
leave half-written output behind.
:::
:::

:::exercise [hard] Looking at a float's bytes
A C programmer can inspect the bits of a `float` by copying its 4 bytes into a `uint32_t`
(`memcpy(&u, &f, 4)`). Write `float_bits(x)` returning that 32-bit unsigned value, and
`decode(x)` returning a tuple `(sign, exponent, fraction)` of the three IEEE 754 fields: the
top bit, the next 8 bits, and the low 23 bits.

```python starter
import struct

def float_bits(x):
    pass

def decode(x):
    pass
```

```python tests
assert float_bits(1.0) == 0x3F800000
assert float_bits(-2.0) == 0xC0000000
assert float_bits(0.0) == 0
assert float_bits(0.1) == 0x3DCCCCCD, hex(float_bits(0.1))
assert decode(1.0) == (0, 127, 0)
assert decode(-2.0) == (1, 128, 0)
assert decode(0.75) == (0, 126, 0x400000)
s, e, f = decode(6.5)
assert (-1) ** s * (1 + f / 2**23) * 2 ** (e - 127) == 6.5
```

:::hint
`struct.pack("<f", x)` gives the 4 bytes of the `float`; `struct.unpack("<I", ...)` reads the
same bytes back as an unsigned 32-bit integer. Then use `>>` and `&` to cut out the fields.
:::

:::solution
```python
import struct

def float_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]

def decode(x):
    u = float_bits(x)
    return (u >> 31, (u >> 23) & 0xFF, u & 0x7FFFFF)
```
Packing as `"<f"` and unpacking the same 4 bytes as `"<I"` is the Python version of
`memcpy(&u, &f, 4)`: the bytes do not change, only how we read them. A normal `float` has
the value $(-1)^{s} \times (1 + f/2^{23}) \times 2^{e - 127}$. For 0.75 $= 1.5 \times 2^{-1}$:
$e = 126$ and the fraction is $0.5 \times 2^{23} = $ `0x400000`. 0.1 has no exact binary form,
so its fraction is a rounded repeating pattern ending in `...CCCD`. In C, use `memcpy` for
this, not `*(uint32_t *)&f`, which breaks the strict aliasing rule (lesson 8).
:::
:::

:::exercise [hard] Why returning a local's address fails
Model a call stack. The stack starts at address `top` and grows **downwards**. Write a class
`Stack` with:

* `call(size)`: reserve a frame of `size` bytes, rounded **up** to a multiple of 16 (the
  x86-64 calling convention keeps the stack 16-byte aligned), and return the frame's
  lowest address, the new stack pointer. Raise `MemoryError` if the stack pointer would drop
  below `limit` (a **stack overflow**).
* `ret()`: release the most recent frame.

Then the tests play out the dangling pointer from the lesson: a function stores 42 in its
frame and "returns its address"; the next call reuses the same bytes.

```python starter
import struct

class Stack:
    def __init__(self, mem, top, limit):
        self.mem = mem
        self.sp = top          # stack pointer: lowest address in use
        self.limit = limit
        self.sizes = []        # sizes of the active frames

    def call(self, size):
        pass

    def ret(self):
        pass
```

```python tests
import struct
mem = bytearray(256)
st = Stack(mem, top=256, limit=64)
f = st.call(4)                           # make_counter() starts
assert f == 240, "4 bytes round up to 16"
struct.pack_into("<i", mem, f, 42)        # int count = 42;
dangling = f                              # return &count;
st.ret()                                  # make_counter() returns
assert st.sp == 256
g = st.call(20)                           # another function is called
assert g == 224, "20 bytes round up to 32"
struct.pack_into("<i", mem, g + 16, 7)    # it stores 7 in its own local
assert struct.unpack_from("<i", mem, dangling)[0] == 7, "the dead local now reads 7"
st.ret()
st.call(100); st.call(60)                # 112 + 64 = 176 bytes: sp = 80, still >= 64
try:
    st.call(32)
    assert False, "should overflow"
except MemoryError:
    pass
```

:::hint
Round up with `(size + 15) // 16 * 16`. Keep a list of frame sizes so `ret` knows how much to
give back. Check the limit before changing `sp`.
:::

:::solution
```python
import struct

class Stack:
    def __init__(self, mem, top, limit):
        self.mem = mem
        self.sp = top
        self.limit = limit
        self.sizes = []

    def call(self, size):
        size = (size + 15) // 16 * 16
        if self.sp - size < self.limit:
            raise MemoryError("stack overflow")
        self.sp -= size
        self.sizes.append(size)
        return self.sp

    def ret(self):
        self.sp += self.sizes.pop()
```
A function's locals live in its frame, between the stack pointer and the frame above it.
Returning just moves the stack pointer back up; the bytes are not erased. The next call
moves it down again over the *same* addresses, so the old pointer now reads the new
function's data: here 7 instead of 42. That is why a dangling pointer often seems to work in
small tests and fails mysteriously later. Deep recursion, or a huge local array, exhausts the
fixed-size stack (8 MB by default on Linux), which is a stack overflow.
:::
:::

:::summary
- Memory is a row of numbered bytes; an **address** is a byte's number, and a variable occupies a few consecutive bytes (little-endian on x86 and ARM).
- `&x` gives the address of `x`; a **pointer** stores an address; `*p` **dereferences** it to read or write the value there. Every pointer is 8 bytes on a 64-bit machine.
- C passes arguments **by value**. Pass an address to let a function change the caller's variable or return several results through **output parameters**.
- `NULL` means "points nowhere"; dereferencing it usually crashes with a **segmentation fault**. A **dangling pointer** points at memory whose lifetime has ended, such as a returned local.
- **Pointer arithmetic** counts elements: `p + i` adds `i * sizeof(*p)` bytes; subtracting pointers gives an element count. It is valid only within one array.
- An `int **` points at a pointer, letting a function change where the caller's pointer points. `const int *p` protects the value; `int *const p` protects the pointer.
:::
