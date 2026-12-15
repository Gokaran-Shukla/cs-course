---
title: "Undefined behaviour and how to avoid it"
minutes: 80
objectives:
  - "Distinguish undefined, unspecified and implementation-defined behaviour, with examples of each"
  - "Explain how optimising compilers assume undefined behaviour never happens, and predict the surprising results"
  - "Recognise the common kinds of undefined behaviour: overflow, bad shifts, out-of-bounds, null and dangling pointers, uninitialised reads, aliasing and unsequenced updates"
  - "Detect undefined behaviour with warnings, UBSan, AddressSanitizer and static analysis"
  - "Write arithmetic and memory code that cannot trigger it, such as overflow checks done before the operation"
---

A programmer wants to know whether adding 1 to an `int` will overflow, so they write the
obvious test: `return x + 1 < x;`. On a two's complement machine, `INT_MAX + 1` wraps around
to `INT_MIN`, which is less than `INT_MAX`, so the test should return 1. Compiled with GCC,
it returns 0 for every input, including `INT_MAX`. The compiler did not make a mistake. It
read the C standard more carefully than the programmer did: signed overflow is **undefined
behaviour**, so the compiler may assume it never happens, and if `x + 1` never overflows then
`x + 1 < x` is always false. This lesson explains what undefined behaviour is, why C has so
much of it, how compilers exploit it, and the habits and tools that keep it out of your
programs. It is the most important safety lesson in the module.

## Three kinds of "it depends"

The C standard describes what a correct program does. In some places it deliberately leaves
the answer open, in three different ways:

| Kind | Meaning | Examples |
|---|---|---|
| **Implementation-defined** | each compiler and platform picks a behaviour and must document it | `sizeof(int)`; whether `char` is signed; right-shifting a negative number |
| **Unspecified** | one of several allowed behaviours happens, and it need not be documented or consistent | the order in which function arguments are evaluated |
| **Undefined behaviour (UB)** | the standard imposes **no requirements at all** on the whole program | signed overflow, out-of-bounds access, dereferencing `NULL`, using freed memory, reading an uninitialised variable |

The first two are ordinary portability concerns: your code may behave differently on another
machine, but it behaves sensibly. Undefined behaviour is different in kind. Once a program
executes an operation with undefined behaviour, nothing about it is guaranteed: not the
result of that operation, not the code after it, and (because the compiler reasons about the
whole program) sometimes not even the code *before* it. Old compiler folklore says UB may
make "demons fly out of your nose". In practice the effects are quieter and nastier: a check
that silently disappears, a loop that never ends, a crash only at `-O2`, a security hole.

Why would a language do this on purpose? C was designed to run efficiently on very different
machines. Some processors trapped on overflow, some wrapped, some used ones' complement; some
crash on misaligned reads, some do not. Rather than force every machine to emulate one
behaviour, which would cost extra instructions on every addition and every memory access, C
says "a correct program never does this". That bargain is still why C is fast: the compiler
can keep `int` loop counters in 64-bit registers, vectorise loops and skip redundant checks,
because it may assume the program has no UB.

## How the optimiser uses undefined behaviour

An optimiser applies transformations that are valid **for every execution without UB**. It
never "detects" UB and then does something malicious; it simply never considers those
executions. The results can still be startling.

:::example The overflow check that vanished
**Problem.** Explain the opening puzzle and write a check that works.

```c
#include <stdio.h>
#include <limits.h>

/* Intended: "would adding 1 to x overflow?" */
int will_overflow(int x)
{
    return x + 1 < x;
}

int main(void)
{
    printf("will_overflow(5)       = %d\n", will_overflow(5));
    printf("will_overflow(INT_MAX) = %d\n", will_overflow(INT_MAX));
    return 0;
}
```

```text
will_overflow(5)       = 0
will_overflow(INT_MAX) = 0
```

**Plan.** Look at the machine code the compiler produced, then rewrite the test so that it
never performs an operation that could overflow.

**Solution.**

1. `gcc -O2 -S` shows the whole function:

```text
will_overflow:
	xorl	%eax, %eax          # eax = 0
	ret                         # return 0
```

   The comparison is gone. GCC reasoned: for mathematical integers $x + 1 < x$ is false, and
   for C `int`s the only case where it might differ is overflow, which a correct program
   never does. So the answer is always 0. GCC 13 made the same simplification even at `-O0`.

2. UBSan confirms that the call with `INT_MAX` was undefined:

```text
$ gcc -std=c11 -O0 -g -fsanitize=undefined -o oc overflow_check.c && ./oc
overflow_check.c:7:14: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'
```

3. The fix: test the operands *before* adding, using only operations that cannot overflow.
   `x + 1` overflows exactly when `x == INT_MAX`; in general `a + b` overflows when `b > 0`
   and `a > INT_MAX - b`, or `b < 0` and `a < INT_MIN - b`:

```c
#include <stdbool.h>
#include <limits.h>

/* Portable C11: test BEFORE doing the operation. */
bool add_ok(int a, int b)
{
    if (b > 0) {
        return a <= INT_MAX - b;
    } else {
        return a >= INT_MIN - b;
    }
}
```

4. GCC and Clang also provide `__builtin_add_overflow(a, b, &sum)`, which computes the
   wrapped sum and returns whether it overflowed, using the processor's overflow flag. (C23
   standardises the same idea as `ckd_add` in `<stdckdint.h>`.) Both checks agree:

```text
 2000000000 +  200000000: add_ok=0  builtin overflow=1
         -5 +          7: add_ok=1  builtin overflow=0  sum=2
-2147483648 +         -1: add_ok=0  builtin overflow=1
 2147483647 +          0: add_ok=1  builtin overflow=0  sum=2147483647
```

**Check.** `INT_MAX - b` cannot overflow when `b > 0`, and `INT_MIN - b` cannot overflow when
`b <= 0`, so `add_ok` itself is free of UB; UBSan stays silent when it runs. Compiling with
`-fwrapv` (which tells GCC that signed arithmetic wraps) also makes the original test return 1
for `INT_MAX`, but that turns a portable bug into a non-portable dependency on one flag. Fix
the code instead.
:::

The same reasoning breaks loops. This loop doubles `i` until it "goes negative":

```c
#include <stdio.h>

int main(void)
{
    int steps = 0;
    for (int i = 1; i > 0; i *= 2) {     /* stop when i "goes negative" */
        steps++;
        if (steps > 100) {               /* safety net so the demo ends */
            printf("gave up after 100 steps\n");
            return 1;
        }
    }
    printf("steps = %d\n", steps);
    return 0;
}
```

```text
$ gcc -std=c11 -O0 -o loop loop.c && ./loop
steps = 31
$ gcc -std=c11 -O2 -o loop loop.c && ./loop
gave up after 100 steps
```

At `-O0` the multiplication wrapped to `INT_MIN` after 31 doublings and the loop ended. At
`-O2`, GCC reasoned that a positive `int` doubled is still positive (overflow cannot happen),
so `i > 0` is always true: it deleted the test and made the loop infinite. Without the safety
net the program would never finish.

**Null checks** can vanish the same way. Here the pointer is dereferenced first and checked
afterwards:

```c
#include <stddef.h>

int first_or_minus_one(const int *p)
{
    int v = *p;              /* dereference first ... */
    if (p == NULL) {         /* ... check afterwards: too late */
        return -1;
    }
    return v;
}
```

At `-O0` the machine code contains the comparison with 0. At `-O2` the whole function is:

```text
first_or_minus_one:
	movl	(%rdi), %eax        # return *p
	ret
```

Since `*p` was already evaluated, `p` cannot have been `NULL` in any execution without UB, so
the check is dead code. This exact pattern caused a real security hole in the Linux kernel in
2009, in code where address 0 could be mapped and the dereference did not crash; the kernel is
now compiled with `-fno-delete-null-pointer-checks`. The lesson for you is simpler: check
pointers *before* using them.

**Strict aliasing.** The compiler may assume that pointers to different types (other than
`char` types) do not point at the same memory. Here `i` and `f` are made to point at the
same 4 bytes:

```c
#include <stdio.h>

int store_and_load(int *i, float *f)
{
    *i = 1;
    *f = 0.0f;               /* if f and i point to the same bytes, *i is now 0 */
    return *i;
}

int main(void)
{
    int x;
    printf("%d\n", store_and_load(&x, (float *)&x));
    return 0;
}
```

```text
$ gcc -std=c11 -O0 -o alias alias.c && ./alias
0
$ gcc -std=c11 -O2 -o alias alias.c && ./alias
1
```

At `-O2`, GCC assumed a `float` store cannot change an `int`, so it returned the 1 it had just
stored without reading memory again. Accessing an object through a pointer to an incompatible
type is UB. When you need to reinterpret bytes (as lesson 3 did with a `float`'s bits), copy
them with `memcpy`, which is always allowed, or read them through `unsigned char *`:

```c
uint32_t float_bits(float f)
{
    uint32_t u;
    memcpy(&u, &f, sizeof u);      /* copy the bytes: always allowed */
    return u;
}
```

That costs nothing: at `-O2` GCC compiles the whole function to one instruction,
`movd %xmm0, %eax`.

## A catalogue of undefined behaviour

The C standard lists around two hundred kinds of UB. These are the ones that cause most real
bugs:

| Undefined behaviour | Example | Caught by |
|---|---|---|
| Signed integer overflow | `INT_MAX + 1`, `(lo + hi) / 2` with large values | UBSan |
| Division by zero; `INT_MIN / -1` and `INT_MIN % -1` | `x / 0` | UBSan (the hardware often traps) |
| Shift by a negative amount or by at least the type's width | `1 << 32` for a 32-bit `int` | UBSan |
| Left shift of a negative value, or into the sign bit | `-1 << 1`, `1 << 31` | UBSan |
| Out-of-bounds array access or pointer arithmetic | `a[4]` in `int a[4]` | ASan, UBSan (some cases), Valgrind |
| Dereferencing a null, dangling or misaligned pointer | `*p` after `free(p)` | ASan, Valgrind, UBSan (null, alignment) |
| Reading an uninitialised local variable | `int r; return r;` | warnings at `-O2`, Valgrind, MemorySanitizer (Clang) |
| Modifying a string literal | `char *s = "hi"; s[0] = 'H';` | usually crashes: literals are read-only |
| Strict-aliasing violation | `*(int *)&some_float` | `-Wstrict-aliasing` (partly) |
| Unsequenced modifications | `i = i++ + 1;`, `f(j++, j++)` | `-Wsequence-point` |
| Data race between threads | two threads writing one variable unsynchronised | ThreadSanitizer |
| Falling off the end of a non-`void` function whose value is used | `int f(void) { }` | `-Wreturn-type` |

Many of these "work" on your machine, which is precisely the danger. This program runs every
arithmetic case in one go, compiled with UBSan:

```c
#include <stdio.h>
#include <limits.h>

int main(int argc, char **argv)
{
    (void)argv;
    setvbuf(stdout, NULL, _IONBF, 0);          /* unbuffered: see every line */
    int big = INT_MAX, k = 32, neg = -1;
    int a[4] = {1, 2, 3, 4};
    int idx = argc + 3;                        /* 4 when run with no arguments */

    printf("INT_MAX + 1   = %d\n", big + 1);
    printf("1 << 32       = %d\n", 1 << k);
    printf("-1 << 1       = %d\n", neg << 1);
    printf("a[4]          = %d\n", a[idx]);
    printf("INT_MIN / -1  = %d\n", INT_MIN / neg);
    return 0;
}
```

```text
$ gcc -std=c11 -Wall -Wextra -O0 -g -fsanitize=undefined -o ubsan ubsan.c && ./ubsan
ubsan.c:12:5: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'
INT_MAX + 1   = -2147483648
ubsan.c:13:38: runtime error: shift exponent 32 is too large for 32-bit type 'int'
1 << 32       = 1
ubsan.c:14:40: runtime error: left shift of negative value -1
-1 << 1       = -2
ubsan.c:15:37: runtime error: index 4 out of bounds for type 'int [4]'
ubsan.c:15:5: runtime error: load of address 0x7fff33137670 with insufficient space for an object of type 'int'
...
a[4]          = 856913680
ubsan.c:16:44: runtime error: division of -2147483648 by -1 cannot be represented in type 'int'
Floating point exception
```

(Variables are used instead of constants so that the compiler cannot fold the expressions
away at compile time. `setvbuf` makes the output unbuffered, so lines are not lost in the
crash.) Every line is a lesson:

* `INT_MAX + 1` printed `INT_MIN`: the hardware wrapped. It is still UB, as the loop above
  showed.
* `1 << 32` printed **1**, not 0: x86 shift instructions use only the low 5 bits of the
  count, so a shift by 32 is a shift by 0. Other processors give 0. Hence UB.
* `a[4]` read whatever lay beyond the array on the stack.
* `INT_MIN / -1` would be $2^{31}$, which does not fit, and on x86 the `idiv` instruction
  **traps**: the program was killed by SIGFPE (exit status 136, which is 128 + 8), even under
  UBSan, and even without it. "Floating point exception" is the historical name for any
  arithmetic trap.

**Unsequenced modifications** deserve a word. C does not fix the order in which the parts of
an expression are evaluated, and modifying a variable twice, or modifying and reading it,
without a **sequence point** in between (such as the end of a statement, `&&`, `||`, `,` or a
function call) is UB. Two compilers disagree on the same source:

```c
int j = 1;
printf("%d %d\n", j++, j++);
```

```text
GCC 13:   2 1
Clang 18: 1 2
```

Both warned (`-Wsequence-point` and `-Wunsequenced`). The fix is to write one side effect per
statement.

## Finding undefined behaviour

No tool finds all UB, so combine them:

1. **Warnings.** `-Wall -Wextra` catch many cases at compile time. Some warnings need the
   optimiser's analysis: GCC warned that `result` "is used uninitialized" in a function with
   a missing `else` only when compiling at `-O2`, not at `-O0`. Build at both levels.
2. **UndefinedBehaviorSanitizer** (`-fsanitize=undefined`): run-time checks for arithmetic,
   shifts, null and misaligned pointers, bounds of arrays with known size, and more. Add
   `-fno-sanitize-recover=all` to stop at the first error, which is what you want in tests.
3. **AddressSanitizer** (`-fsanitize=address`) for memory errors, and **Valgrind** for heap
   errors and uninitialised reads (lessons 5 and 7).
4. **Static analysis** examines code without running it. GCC's `-fanalyzer` follows paths
   through a function:

```c
char *copy(const char *s)
{
    char *out = malloc(strlen(s) + 1);
    strcpy(out, s);                  /* what if malloc returned NULL? */
    return out;
}
```

```text
analyze.c:7:5: warning: use of possibly-NULL 'out' where non-null expected [CWE-690] [-Wanalyzer-possible-null-argument]
```

   (CWE-690 is its number in MITRE's Common Weakness Enumeration, a catalogue of security
   weaknesses.) Clang's static analyser (`scan-build`) and tools such as cppcheck work
   similarly.
5. **Testing at several optimisation levels and with two compilers.** A program whose output
   changes between `-O0` and `-O2`, or between GCC and Clang, almost certainly has UB.

Sanitizers only check the paths your tests actually run, so they are as good as your tests.
That is why the project asks for tests and a clean sanitizer and Valgrind run together.

## Writing code that avoids it

Most UB is avoided by a handful of habits:

* **Check before you compute.** Test operands against limits before an operation that could
  overflow (`add_ok`), or use `__builtin_*_overflow`. Check divisors for 0 and for the
  `INT_MIN / -1` case.
* **Use unsigned types for bits and for sizes.** Unsigned arithmetic is defined to wrap
  modulo $2^n$, and shifts of unsigned values are defined for counts below the width. Use
  `size_t` for sizes and indices, `uint32_t` for bit patterns.
* **Check indices and pointers before use.** Validate an index against the length; test a
  pointer for `NULL` *before* dereferencing it; set freed pointers to `NULL`.
* **Initialise every variable** when you declare it.
* **Copy bytes with `memcpy`** to reinterpret one type as another.
* **One side effect per statement.**
* **Reach for a wider type** when you can: compute in `long long` (at least 64 bits) and check
  the range before narrowing to `int`.

:::example The binary search that broke after nine years
**Problem.** In 2006 Joshua Bloch reported that the binary search in Java's standard library,
and the one in Jon Bentley's book *Programming Pearls*, contained a bug that had gone
unnoticed for years. The midpoint was computed as `(lo + hi) / 2`. Show the bug in C and fix
it.

**Plan.** `lo` and `hi` are valid indices, so each is below `INT_MAX`, but their *sum* need not
be. Choose two large indices and compare the two formulas under UBSan.

**Solution.**

```c
#include <stdio.h>

int mid_bad(int lo, int hi)  { return (lo + hi) / 2; }
int mid_good(int lo, int hi) { return lo + (hi - lo) / 2; }

int main(void)
{
    int lo = 1500000000, hi = 2000000000;
    printf("mid_bad  = %d\n", mid_bad(lo, hi));
    printf("mid_good = %d\n", mid_good(lo, hi));
    return 0;
}
```

```text
mid.c:3:43: runtime error: signed integer overflow: 1500000000 + 2000000000 cannot be represented in type 'int'
mid_bad  = -397483648
mid_good = 1750000000
```

1. $1.5 \times 10^9 + 2 \times 10^9 = 3.5 \times 10^9 > 2^{31} - 1$, so the sum overflows. On
   this machine it wrapped to a negative number, and the "midpoint" became a negative index:
   in a real search, an out-of-bounds read.
2. `lo + (hi - lo) / 2` never overflows when `0 <= lo <= hi`: `hi - lo` is at most `hi`, and
   `lo + (hi - lo) / 2` is at most `hi`.
3. With `size_t` indices the sum cannot be UB (unsigned wraps), but it still gives a wrong
   answer for huge arrays, so the same rewrite is right there too.

**Check.** $1500000000 + 250000000 = 1750000000$, halfway between the two. The bug needs an
array of more than $2^{30}$ elements (a billion), which was unusual when the code was written
and common by 2006: UB can lie dormant until the data grows.
:::

:::warning Common mistakes with undefined behaviour
1. **"It works on my machine, so it's fine."** UB often produces the "expected" result until
   you change the optimisation level, the compiler or the input. Working output is not
   evidence of correctness.
2. **Checking for overflow after it happened.** `if (a + b < a)` for signed `a, b` is itself
   UB and may be deleted. Check the operands before the operation.
3. **Dereferencing, then checking for `NULL`.** The check can be removed. Check first.
4. **Assuming `int` wraps like the hardware.** Only unsigned types wrap by definition.
5. **Shifting by the type's width** (`x << 32` for a 32-bit type) or shifting negative values.
   Use unsigned types and keep counts in `0 .. width-1`.
6. **Type-punning through pointer casts** (`*(uint32_t *)&f`). Use `memcpy`.
7. **Two side effects on one variable in one expression** (`a[i] = i++;`). Split it.
8. **Relying on `-fwrapv` or `-fno-strict-aliasing` as a fix.** They are safety nets for old
   code, not a licence: the code stays non-portable C.
:::

:::quiz Quick check
- q: "Which of these have undefined behaviour in C (with 32-bit `int`)? Select all that apply."
  type: multi
  options: ["`INT_MAX + 1`", "`UINT_MAX + 1u`", "`1 << 31`", "`-7 / 2`", "`int x; printf(\"%d\", x);`"]
  answer: [A, C, E]
  solution: |
    1. A: signed overflow is UB.
    2. B: unsigned arithmetic wraps modulo $2^{32}$ by definition, giving 0. Defined.
    3. C: shifting 1 into the sign bit of a signed `int` is UB (the result 2147483648 does not fit). `1u << 31` would be fine.
    4. D: defined since C99: division truncates toward zero, giving -3.
    5. E: reading an uninitialised local variable is UB.
- q: "`if (p == NULL) return;` comes *after* `int v = *p;`. At `-O2`, what may GCC do with the check?"
  options: ["Move it before the dereference", "Delete it, because a dereferenced pointer cannot be NULL in a program without UB", "Turn it into a run-time error message", "Nothing; compilers never remove checks"]
  answer: B
  solution: |
    1. Once `*p` has been evaluated, any execution in which `p` was NULL already had UB.
    2. The optimiser only preserves the behaviour of executions without UB, in all of which `p != NULL`, so the check is dead code and may be deleted: **B**.
    3. Compilers do not insert diagnostics (C) unless you ask for a sanitizer, and they do not reorder code to rescue a bug (A).
- q: "Which is a correct, UB-free way to test whether `a + b` overflows for `int a, b` with `b > 0`?"
  options: ["`a + b < a`", "`a > INT_MAX - b`", "`(long)a + b > INT_MAX` on every platform", "`a + b > INT_MAX`"]
  answer: B
  solution: |
    1. A and D perform the possibly-overflowing addition first, which is the UB we want to avoid; D is also always false for an `int` result.
    2. C relies on `long` being wider than `int`, which is false on 64-bit Windows, where both are 32 bits.
    3. B compares before adding; `INT_MAX - b` cannot overflow when `b > 0`: **B**.
- q: "Why did `1 << k` with `k = 32` print 1 on x86?"
  options: ["Because the C standard defines it as 1", "Because x86 shift instructions use only the low 5 bits of the count, so it shifted by 0", "Because the compiler detected the error and returned 1", "Because `int` is 64 bits on x86"]
  answer: B
  solution: |
    1. The C standard leaves a shift by the width or more undefined, so the compiler simply emits the processor's shift instruction.
    2. x86's `shl` masks the count to 5 bits for 32-bit operands: $32 \bmod 32 = 0$, so `1 << 0 = 1`: **B**.
    3. Other processors give 0, which is exactly why the standard does not choose. A is false, C is not what compilers do, and `int` is 32 bits on x86-64 (D).
:::

## Exercises

:::exercise [easy] Checked 32-bit arithmetic
Python integers never overflow, so we can model C's `int` by computing exactly and then
checking the range. Write `add_i32(a, b)`, `sub_i32(a, b)` and `mul_i32(a, b)`, each returning
the result if it fits in a 32-bit signed integer and `None` if the C operation would overflow
(UB).

```python starter
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def add_i32(a, b):
    pass

def sub_i32(a, b):
    pass

def mul_i32(a, b):
    pass
```

```python tests
INT_MIN, INT_MAX = -2**31, 2**31 - 1
assert add_i32(2, 3) == 5
assert add_i32(INT_MAX, 1) is None
assert add_i32(INT_MIN, -1) is None
assert add_i32(INT_MAX, INT_MIN) == -1
assert sub_i32(0, INT_MIN) is None, "-INT_MIN does not fit"
assert sub_i32(-1, INT_MIN) == INT_MAX
assert mul_i32(65536, 32768) is None, "2**31 does not fit"
assert mul_i32(-65536, 32768) == INT_MIN
assert mul_i32(INT_MIN, -1) is None
assert mul_i32(46341, 46341) is None and mul_i32(46340, 46340) == 2147395600
```

:::solution
```python
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def _fit(x):
    return x if INT_MIN <= x <= INT_MAX else None

def add_i32(a, b):
    return _fit(a + b)

def sub_i32(a, b):
    return _fit(a - b)

def mul_i32(a, b):
    return _fit(a * b)
```
Two's complement is lopsided: $-2^{31}$ fits but $+2^{31}$ does not, which is why negating
`INT_MIN`, subtracting it from 0 and multiplying it by -1 all overflow, while
`-65536 * 32768` $= -2^{31}$ is fine. In C you cannot compute first and check afterwards,
because the computation itself is the UB; that is why the next exercises check before
computing, and why C programmers use `__builtin_mul_overflow` or a wider type.
:::
:::

:::exercise [easy] Defined or not?
For each fragment (with 32-bit `int`, `int x = 5;` and `unsigned u = 5;` declared), say
whether it is **defined**, **implementation-defined**, **unspecified** or **undefined**, and why.

1. `u - 10`
2. `x - 10`
3. `-8 >> 1`
4. `x << 31`
5. `printf("%d %d", f(), g());` where `f` and `g` both print something
6. `char *s = "abc"; s[0] = 'A';`
7. `int a[3]; int *p = a + 3;`
8. `int a[3]; int *p = a + 4;`

:::solution
1. **Defined**: unsigned arithmetic wraps modulo $2^{32}$, giving 4294967291.
2. **Defined**: -5 fits in an `int`; nothing overflows.
3. **Implementation-defined**: right-shifting a negative value is left to the platform. GCC
   documents an arithmetic shift (copies of the sign bit move in), giving -4.
4. **Undefined**: $5 \times 2^{31}$ does not fit in an `int` (shifting into or past the sign
   bit is UB for signed types).
5. **Unspecified**: the order in which `f()` and `g()` are called is not fixed, so their
   output may appear in either order. It is not UB, because each call is a separate function
   call with sequence points of its own.
6. **Undefined**: string literals may not be modified (on Linux it crashes with a segmentation
   fault, because literals are in read-only memory).
7. **Defined**: a pointer one past the end of an array may be formed and compared (but not
   dereferenced).
8. **Undefined**: pointer arithmetic beyond one past the end is UB, even if `p` is never
   dereferenced.
:::
:::

:::exercise [medium] C's division and shifts, checked
Model C's rules for signed 32-bit division and left shift. Write:

* `div_i32(a, b)` and `rem_i32(a, b)`: C's `/` (truncating toward zero) and `%` (with
  `a == (a / b) * b + a % b`). Raise `ValueError("UB: ...")` if `b == 0` or if the quotient
  overflows (`INT_MIN / -1`; C11 makes `INT_MIN % -1` undefined too).
* `shl_i32(x, n)`: C's `x << n` for signed `x`. Raise `ValueError("UB: ...")` if `n < 0`,
  `n >= 32`, `x < 0`, or the result does not fit in an `int`.

```python starter
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def div_i32(a, b):
    pass

def rem_i32(a, b):
    pass

def shl_i32(x, n):
    pass
```

```python tests
INT_MIN, INT_MAX = -2**31, 2**31 - 1
def ub(f, *args):
    try:
        f(*args)
    except ValueError as e:
        return str(e).startswith("UB")
    return False

assert div_i32(7, 2) == 3 and div_i32(-7, 2) == -3 and div_i32(7, -2) == -3
assert rem_i32(-7, 2) == -1 and rem_i32(7, -2) == 1
for a in (-9, -7, 0, 5, 13):
    for b in (-4, -3, 2, 5):
        assert div_i32(a, b) * b + rem_i32(a, b) == a
assert ub(div_i32, 1, 0) and ub(rem_i32, 1, 0)
assert ub(div_i32, INT_MIN, -1) and ub(rem_i32, INT_MIN, -1)
assert div_i32(INT_MIN, 1) == INT_MIN
assert shl_i32(1, 30) == 2**30
assert ub(shl_i32, 1, 31), "1 << 31 does not fit in int"
assert ub(shl_i32, 1, 32) and ub(shl_i32, 1, -1) and ub(shl_i32, -1, 1)
assert shl_i32(3, 4) == 48 and shl_i32(0, 31) == 0
```

:::hint
Python's `//` floors, so compute the quotient from absolute values and fix the sign, as in
lesson 1's `c_div`. For the shift, compute `x * 2**n` exactly and check that it is at most
`INT_MAX`.
:::

:::solution
```python
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def div_i32(a, b):
    if b == 0:
        raise ValueError("UB: division by zero")
    if a == INT_MIN and b == -1:
        raise ValueError("UB: INT_MIN / -1 overflows")
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q

def rem_i32(a, b):
    q = div_i32(a, b)               # raises for the same UB cases
    return a - q * b

def shl_i32(x, n):
    if n < 0 or n >= 32:
        raise ValueError("UB: shift count out of range")
    if x < 0:
        raise ValueError("UB: left shift of a negative value")
    r = x * 2**n
    if r > INT_MAX:
        raise ValueError("UB: result of shift does not fit")
    return r
```
These are exactly the conditions UBSan checks with `-fsanitize=undefined`. The remainder of
`INT_MIN % -1` is mathematically 0, but C11 declares it undefined because on x86 the same
`idiv` instruction computes both quotient and remainder and traps on the overflowing quotient.
A real C function would perform these checks *before* the operation, exactly as `div_i32`
does before dividing.
:::
:::

:::exercise [medium] Why the loop never ended
Explain, step by step, why `for (int i = 1; i > 0; i *= 2)` ran 31 times at `-O0` but
forever at `-O2`. Then rewrite it two ways so that it counts the number of powers of two that
fit in an `int`, with no undefined behaviour, at any optimisation level.

:::hint
What does the optimiser know about `i` after `i = 1` and repeated `i *= 2`, if overflow never
happens? For the rewrite, either stop *before* the doubling that would overflow, or use an
unsigned type, whose wraparound is defined.
:::

:::solution
1. At `-O0`, the code does what the source says, and the hardware's `imul` wraps: after 31
   doublings `i` is $2^{31}$, which wraps to `INT_MIN`, a negative number, so `i > 0` fails.
2. At `-O2`, GCC reasons about the values `i` can take *in executions without UB*. It starts
   at 1 (positive), and a positive number times 2 is positive unless it overflows. Since
   overflow cannot happen in a correct program, `i > 0` is always true. The test is removed
   and the loop becomes infinite. The optimiser did not misbehave: the program had UB on its
   32nd iteration, so no behaviour was guaranteed.
3. Rewrite 1: check before doubling.

```c
int steps = 1;                        /* counting i = 1 */
for (int i = 1; i <= INT_MAX / 2; i *= 2) {
    steps++;                          /* i * 2 still fits */
}
```

4. Rewrite 2: use an unsigned type, whose arithmetic wraps by definition, and stop at the
   sign bit's position:

```c
int steps = 0;
for (unsigned i = 1; i <= INT_MAX; i *= 2u) {
    steps++;
}
```

Both give `steps = 31` at `-O0` and `-O2`, with UBSan silent: the powers of two from $2^0$ to
$2^{30}$ fit. In rewrite 2, `i` reaches $2^{31}$, which is a valid `unsigned` value greater
than `INT_MAX`, so the loop ends without ever wrapping.
:::
:::

:::exercise [hard] A tiny UBSan
Write `evaluate(expr)`, which evaluates an expression tree with C's 32-bit `int` semantics and
reports undefined behaviour the way UBSan does. An expression is an `int`, or a tuple
`(op, left, right)` with `op` one of `"+"`, `"-"`, `"*"`, `"/"`, `"%"`, `"<<"`, `">>"`, or
`("neg", operand)`. Evaluate the left operand before the right. Return the value, or raise
`ValueError` whose message starts with `"runtime error: "` and includes one of these phrases:
`"signed integer overflow"`, `"division by zero"`, `"shift exponent"` (count out of range),
`"left shift of negative value"`. For `>>` with a negative left operand, follow GCC
(arithmetic shift, rounding toward minus infinity).

```python starter
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def evaluate(expr):
    pass
```

```python tests
INT_MIN, INT_MAX = -2**31, 2**31 - 1
def err(expr):
    try:
        evaluate(expr)
    except ValueError as e:
        assert str(e).startswith("runtime error: "), str(e)
        return str(e)
    assert False, f"{expr} should be UB"

assert evaluate(("+", 2, ("*", 3, 4))) == 14
assert evaluate(("/", -7, 2)) == -3 and evaluate(("%", -7, 2)) == -1
assert evaluate((">>", -8, 1)) == -4 and evaluate((">>", -1, 31)) == -1
assert evaluate(("neg", INT_MAX)) == -INT_MAX
assert "signed integer overflow" in err(("+", INT_MAX, 1))
assert "signed integer overflow" in err(("neg", INT_MIN))
assert "signed integer overflow" in err(("/", INT_MIN, -1))
assert "signed integer overflow" in err(("*", 65536, 65536))
assert "division by zero" in err(("%", 5, ("-", 3, 3)))
assert "shift exponent" in err(("<<", 1, 32))
assert "shift exponent" in err((">>", 1, -1))
assert "left shift of negative value" in err(("<<", -1, 1))
assert "signed integer overflow" in err(("<<", 1, 31))
assert evaluate(("-", ("<<", 1, 30), ("-", ("<<", 1, 30), INT_MAX))) == INT_MAX
```

:::hint
Recursively evaluate the operands first. Then check the conditions for each operator in this
order: divisor zero, shift count outside `0..31`, negative left operand of `<<`, and finally
compute the exact result with Python integers and check that it lies in
`INT_MIN..INT_MAX`. Python's `>>` on negative numbers already rounds toward minus infinity.
:::

:::solution
```python
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def _ub(msg):
    raise ValueError("runtime error: " + msg)

def evaluate(expr):
    if isinstance(expr, int):
        return expr
    if expr[0] == "neg":
        x = evaluate(expr[1])
        if x == INT_MIN:
            _ub(f"negation of {x} cannot be represented: signed integer overflow")
        return -x
    op, a, b = expr[0], evaluate(expr[1]), evaluate(expr[2])
    if op in ("/", "%"):
        if b == 0:
            _ub("division by zero")
        q = abs(a) // abs(b)
        q = -q if (a < 0) != (b < 0) else q
        if not INT_MIN <= q <= INT_MAX:
            _ub(f"division of {a} by {b}: signed integer overflow")
        return q if op == "/" else a - q * b
    if op in ("<<", ">>"):
        if not 0 <= b < 32:
            _ub(f"shift exponent {b} is out of range for 32-bit type 'int'")
        if op == ">>":
            return a >> b
        if a < 0:
            _ub(f"left shift of negative value {a}")
        r = a << b
    elif op == "+":
        r = a + b
    elif op == "-":
        r = a - b
    elif op == "*":
        r = a * b
    else:
        raise ValueError("unknown operator " + op)
    if not INT_MIN <= r <= INT_MAX:
        _ub(f"{a} {op} {b} cannot be represented in type 'int': signed integer overflow")
    return r
```
This is precisely how UBSan works, except that UBSan's checks are compiled into your program
next to each operation instead of interpreting a tree. Notice that the checks come before the
"real" operation in every case: that is the only safe order in C. The last test shows that
intermediate results matter, not just the final one: `(1 << 30) - ((1 << 30) - INT_MAX)` is
`INT_MAX`, and every intermediate value fits, so it is defined. Reorder it as
`((1 << 30) + INT_MAX) - (1 << 30)` and the first addition overflows, even though the final
answer would be the same.
:::
:::

:::exercise [hard] Multiplication overflow without a wider type
Some platforms have no integer type wider than the one you are using (think of 64-bit
`long long`, for which there is usually nothing wider). Write `mul_ok(a, b)`, which returns
`True` if `a * b` fits in a 32-bit `int`, using **only** comparisons, C-style truncating
division of operands that cannot overflow, and the constants `INT_MIN` and `INT_MAX`. Do not
compute `a * b`. A helper `cdiv(x, y)` (C's `/`) is provided; never call it with `y == 0` or
with `(INT_MIN, -1)`.

```python starter
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def cdiv(x, y):
    assert y != 0 and not (x == INT_MIN and y == -1), "this division would itself be UB"
    q = abs(x) // abs(y)
    return -q if (x < 0) != (y < 0) else q

def mul_ok(a, b):
    pass
```

```python tests
import itertools, random
INT_MIN, INT_MAX = -2**31, 2**31 - 1
edge = [0, 1, -1, 2, -2, 3, 46340, 46341, -46340, -46341, 65536, -65536, 32768, -32768,
        INT_MAX, INT_MIN, INT_MAX // 2, INT_MIN // 2, INT_MAX // 3, INT_MIN // 3, 1 << 30, -(1 << 30)]
for a, b in itertools.product(edge, repeat=2):
    assert mul_ok(a, b) == (INT_MIN <= a * b <= INT_MAX), (a, b)
rng = random.Random(211)
for _ in range(3000):
    a = rng.randint(INT_MIN, INT_MAX)
    b = rng.choice([rng.randint(-70000, 70000), rng.randint(INT_MIN, INT_MAX)])
    assert mul_ok(a, b) == (INT_MIN <= a * b <= INT_MAX), (a, b)
```

:::hint
Split on the signs. If `a > 0` and `b > 0`, the product fits exactly when `a <= INT_MAX / b`.
If `a > 0` and `b < 0`, it fits when `b >= INT_MIN / a`. If `a < 0` and `b > 0`, when
`a >= INT_MIN / b`. If both are negative, the product is positive: it fits when
`a >= INT_MAX / b`. Zero always fits. Check each division is safe.
:::

:::solution
```python
INT_MIN, INT_MAX = -2**31, 2**31 - 1

def cdiv(x, y):
    assert y != 0 and not (x == INT_MIN and y == -1), "this division would itself be UB"
    q = abs(x) // abs(y)
    return -q if (x < 0) != (y < 0) else q

def mul_ok(a, b):
    if a == 0 or b == 0:
        return True
    if a > 0:
        if b > 0:
            return a <= cdiv(INT_MAX, b)       # product positive
        return b >= cdiv(INT_MIN, a)           # a > 0, b < 0: product negative
    if b > 0:
        return a >= cdiv(INT_MIN, b)           # a < 0, b > 0: product negative
    return a >= cdiv(INT_MAX, b)               # both negative: product positive
```
Why are these exact? For $a, b > 0$, $ab \le M$ if and only if $a \le \lfloor M/b \rfloor$,
and C's truncating division equals the floor for positive numbers. For $a > 0 > b$, the
product is negative, and $ab \ge m$ (with $m = $ `INT_MIN`) if and only if
$b \ge \lceil m/a \rceil$, which is what truncation toward zero gives for a negative
quotient. The mixed case with $a < 0$ is symmetric. For both negative, $ab \le M$ iff
$a \ge M/b$ rounded up toward zero, again exactly C's truncation. None of the divisions can be
UB: the divisor is never 0, and `INT_MIN` is only divided by a *positive* number. This is the
method recommended in the SEI CERT C Coding Standard (rule INT32-C), and it is what you would
write in C for `long long`, where no wider type exists.
:::
:::

:::summary
- **Undefined behaviour** means the standard places no requirements on the program at all. It differs from **implementation-defined** (documented per platform) and **unspecified** (one of several outcomes) behaviour.
- Optimisers assume UB never happens: overflow checks written as `x + 1 < x` vanish, loops become infinite, null checks after a dereference are deleted, and pointers of different types are assumed not to alias.
- Common UB: signed overflow, division by zero and `INT_MIN / -1`, bad shifts, out-of-bounds access, null and dangling pointers, uninitialised reads, modifying string literals, strict-aliasing violations, unsequenced modifications and data races.
- Find it with `-Wall -Wextra` (at `-O0` and `-O2`), `-fsanitize=undefined,address`, Valgrind, `-fanalyzer`, and by testing with different compilers and optimisation levels.
- Avoid it by checking operands *before* operating (or `__builtin_*_overflow`), using unsigned types for bits and sizes, checking pointers and indices first, initialising everything, `memcpy` for type punning and one side effect per statement.
- A program that "works" may still have UB; a clean run under sanitizers on good tests is the evidence that matters.
:::
