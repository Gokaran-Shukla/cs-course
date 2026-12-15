---
title: "From Python to C"
minutes: 60
objectives:
  - "Explain why C is still used, and how compiling a program differs from interpreting it"
  - "Write, compile and run a small C program with gcc, and read its errors and warnings"
  - "Declare variables with static types and print them with the right printf format"
  - "Translate a short Python function into C, including a prototype and a main function"
---

Here is a loop you could write in your sleep. In Python, adding up `i % 7` for every `i`
from 1 to 100 million took 7.4 seconds on the machine used to write this lesson. The same
loop written in C, compiled with no optimisation at all, took 0.24 seconds: thirty times
faster. Now a second experiment. Adding up the numbers from 1 to 100,000 in Python prints
`5000050000`. The obvious C version prints `705082704`. Same loop, wrong answer, no error
message. Both surprises have the same cause: C hands you the machine almost directly, with
its speed **and** its limits. This module teaches you to work at that level, starting with
how a C program is written, compiled and run.

## Why learn C?

**C** is a small, compiled, statically typed language created by Dennis Ritchie at Bell Labs
in the early 1970s to write the Unix operating system. Fifty years on it is still
everywhere that speed, size or direct control of hardware matters:

* The Linux, Windows and macOS kernels are written mostly in C.
* **CPython**, the Python you have been using, is a C program. Every `list.append` you have
  ever called ran C code.
* NumPy's fast loops, SQLite, Git, the Redis database and the firmware in washing
  machines, cars and pacemakers are C.

You may never write a kernel, but learning C changes how you see every other language. In
Python, memory is invisible: you make a list and it simply exists. In C you will see that
memory is a long row of numbered bytes, that a variable is a few of those bytes, and that
every convenience Python gives you (growing lists, strings that know their length,
`IndexError` instead of silent corruption) is code someone wrote in C. That is what the
title of this module means: C sits just one thin layer above the machine.

:::note Getting a C compiler
On Linux, install the `gcc` package (on Debian or Ubuntu, `build-essential`). On macOS, run
`xcode-select --install`; it gives you `clang`, which also answers to the name `gcc`. On
Windows, use WSL (the Windows Subsystem for Linux) and install `gcc` inside it. C cannot run
in your browser the way Python does on these pages, so every C example in this module was
compiled and run with GCC 13 on 64-bit Linux, and the output shown is the real output. The
Python blocks you *can* run are models of the C ideas.
:::

## Your first C program

Here is the traditional first program in C. Put it in a file called `hello.c`:

```c
#include <stdio.h>

int main(void)
{
    printf("Hello, world!\n");
    return 0;
}
```

Every line matters:

| Line | Meaning |
|---|---|
| `#include <stdio.h>` | Paste in the declarations of the standard input/output library, which includes `printf`. Lines starting with `#` are handled by the **preprocessor** before compilation proper. |
| `int main(void)` | Define a function called `main` that takes no arguments (`void`) and returns an `int`. Every C program starts running at `main`. |
| `{ ... }` | Braces mark the **body** of the function. C uses braces, not indentation, to group statements. Indent anyway, for humans. |
| `printf("Hello, world!\n");` | Call `printf` ("print formatted"). Unlike Python's `print`, it adds no newline by itself, so we write `\n`. The statement ends with a **semicolon**. |
| `return 0;` | Leave `main` and hand 0 back to the operating system, which by convention means "success". |

Now turn it into a program you can run. That takes two commands in a terminal:

```text
$ gcc -Wall -Wextra -std=c17 -o hello hello.c
$ ./hello
Hello, world!
```

The first command runs the **compiler**, `gcc`, which reads `hello.c` and writes a new file,
`hello`, containing machine code for your processor. The flags are worth learning now:

* `-Wall -Wextra` turn on most **warnings**: messages about code that is legal but probably
  wrong. Always use them.
* `-std=c17` asks for the 2017 edition of the C standard.
* `-o hello` names the output file (without it you get `a.out`).

The second command runs the program. Notice that `gcc` printed nothing: in the Unix
tradition, silence means success.

## Compiled versus interpreted

When you run a Python program, the **interpreter** reads your source code each time and
carries it out step by step. A **compiler** works differently: it translates the whole
source file *once*, ahead of time, into an **executable** file of machine instructions.
After that the source is not needed; the executable runs directly on the processor.

```text
 Python:   hello.py ──► python (interpreter) ──► output          (every run)

 C:        hello.c ──► gcc (compiler) ──► hello (machine code)   (once)
                                          hello ──► output       (every run)
```

This is the main reason for the thirty-times speed-up in the opening. The interpreter
spends most of its time deciding what each line means; compiled code just does it.

It also changes *when* you find mistakes. A compiler checks the whole program before
anything runs, and refuses to produce an executable if it finds an **error**. Here is
`hello` with one missing semicolon after `int x = 5`:

```c
#include <stdio.h>

int main(void)
{
    int x = 5
    printf("%d\n", x);
    return 0;
}
```

```text
err.c: In function 'main':
err.c:6:5: error: expected ',' or ';' before 'printf'
    6 |     printf("%d\n", x);
      |     ^~~~~~
err.c:5:9: warning: unused variable 'x' [-Wunused-variable]
    5 |     int x = 5
      |         ^
```

Read it like a Python traceback, but from the top: file `err.c`, line 6, column 5. The
compiler only noticed the missing `;` when it reached the *next* line, so the real
mistake is often on the line just before the one reported. The warning about `x` is
a side effect of the same mistake: fix the first error, recompile, and the others often
vanish.

A **warning** is different: the program compiles, but the compiler thinks you made a
mistake. Take warnings seriously. This program compiles and runs:

```c
#include <stdio.h>

int main(void)
{
    double ratio = 0.75;
    printf("ratio = %d\n", ratio);
    return 0;
}
```

```text
warn.c: In function 'main':
warn.c:6:22: warning: format '%d' expects argument of type 'int', but argument 2 has type 'double' [-Wformat=]
    6 |     printf("ratio = %d\n", ratio);
      |                     ~^     ~~~~~
      |                      |     |
      |                      int   double
      |                     %f
ratio = 1555930360
```

Run it again and it printed `ratio = -1327538248`. The value is garbage, different every
time, because `printf` looked for an integer in a place where no integer was put. Python
would have raised an exception; C prints nonsense and carries on. The compiler warned you,
and even suggested the fix, `%f`.

## Static types: every variable has a fixed type

In Python a name can refer to anything, and the type belongs to the *value*:
`x = 5` then `x = "five"` is fine. C is **statically typed**: you **declare** each variable
with a type before you use it, and that type never changes.

```c
int count = 7;          /* a whole number, usually 4 bytes */
double price = 2.5;     /* a floating-point number, 8 bytes */
char grade = 'A';       /* one character, 1 byte (single quotes!) */
char name[] = "Ada";    /* a string: an array of chars (lesson 4) */
```

A **declaration** tells the compiler the variable's name and type, so it can reserve the
right number of bytes and check every use. Text between `/*` and `*/` (or after `//`) is a
comment.

The type also decides what operators do. Here is a program that prints each variable and
does some division:

```c
#include <stdio.h>

int main(void)
{
    int count = 7;
    double price = 2.5;
    char grade = 'A';
    char name[] = "Ada";

    printf("count=%d price=%f grade=%c name=%s\n", count, price, grade, name);
    printf("price to 2 places: %.2f\n", price);
    printf("7 / 2   = %d\n", count / 2);
    printf("7 / 2.0 = %f\n", count / 2.0);
    count = 3.99;          /* a double squeezed into an int */
    printf("count is now %d\n", count);
    return 0;
}
```

```text
count=7 price=2.500000 grade=A name=Ada
price to 2 places: 2.50
7 / 2   = 3
7 / 2.0 = 3.500000
count is now 3
```

Three things to notice:

1. `printf` needs a **format specifier** for each value: `%d` for `int`, `%f` for `double`,
   `%c` for a `char`, `%s` for a string, and `%%` for a literal percent sign. `%.2f` means
   "two digits after the point"; `%5d` means "at least 5 characters wide".
2. `/` between two `int`s is **integer division**: `7 / 2` is `3`, not `3.5`. If either
   side is a `double`, you get floating-point division.
3. Assigning `3.99` to an `int` silently drops the fraction. The compiler accepted it
   without a word, even with `-Wall -Wextra`. (The extra flag `-Wconversion` would have
   warned you.)

Python's old `%` formatting operator copies C's `printf` rules almost exactly, so you can
try format specifiers right here:

```python run
# Python's % operator uses the same format language as C's printf.
count, price, grade, name = 7, 2.5, "A", "Ada"
print("count=%d price=%f grade=%c name=%s" % (count, price, grade, name))
print("price to 2 places: %.2f" % price)
print("[%5d] [%-5d] [%05d]" % (42, 42, 42))     # width, left-align, zero-pad
print("[%8.3f] [%-8s] [%3s]" % (3.14159, "hi", "toolong"))
print("100%% sure")
```

The `[toolong]` in the output shows that a width is a *minimum*: `%3s` never cuts a
longer string.

:::example Why does the C sum go wrong?
**Problem.** The opening said that adding 1 to 100,000 in C printed `705082704`. Find out
why, and fix it.

**Plan.** Look at the program, check what an `int` can hold, and model the arithmetic in
Python.

**Solution.**

1. The program keeps the running total in an `int`:

```c
#include <stdio.h>

int main(void)
{
    int n = 100000;
    int total = 0;
    for (int i = 1; i <= n; i++) {
        total = total + i;
    }
    printf("total = %d\n", total);
    return 0;
}
```

```text
total = 705082704
```

2. On almost every modern machine an `int` is 32 bits, so it can hold whole numbers from
   $-2^{31} = -2{,}147{,}483{,}648$ to $2^{31} - 1 = 2{,}147{,}483{,}647$. The true answer,
   $100000 \times 100001 / 2 = 5{,}000{,}050{,}000$, does not fit. This is **integer
   overflow**.
3. What the hardware actually does is keep only the lowest 32 bits of each result. We can
   model that in Python, whose integers never overflow:

```python run
def wrap_int32(x):
    """Keep the low 32 bits of x and read them as a signed 32-bit int."""
    x &= 0xFFFFFFFF                 # keep 32 bits
    return x - 2**32 if x >= 2**31 else x

total = 0
for i in range(1, 100001):
    total = wrap_int32(total + i)
print("C-style int total:", total)
print("true total:       ", sum(range(1, 100001)))
```

4. The fix is a wider type. `long long` is at least 64 bits, enough for about $9.2 \times
   10^{18}$. Change the declaration to `long long total = 0;` and the format to `%lld`:

```text
total = 5000050000
```

**Check.** The model prints the same wrong number as the C program, and the 64-bit version
matches Python. One warning for later: for *signed* types like `int`, overflow is not
merely "wraps around"; the C standard calls it **undefined behaviour**, which means the
compiler is allowed to assume it never happens. Lesson 8 shows how that can bite.
:::

## Functions, prototypes and main

A C function names the type it returns and the type of each parameter:

```c
long long factorial(int n)
{
    long long result = 1;
    for (int k = 2; k <= n; k++) {
        result *= k;
    }
    return result;
}
```

Compare it with Python:

```python
def factorial(n):
    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
```

The `for` loop has three parts in parentheses, separated by semicolons: an
**initialisation** (`int k = 2`), a **condition** checked before each pass (`k <= n`), and an
**update** done after each pass (`k++`, which adds 1 to `k`). Lesson 2 covers it fully.

A function that returns nothing has return type `void`. A function with no parameters says
so with `(void)`.

The C compiler reads your file once, from top to bottom, and wants to know about a
function *before* you call it. Either define the function above its first use, or write a
**prototype**: the first line of the function followed by a semicolon. It is a promise that
the full definition comes later (or in another file, as you will see in lesson 7).

:::example Translating a Python function into C
**Problem.** Translate `factorial` into a complete C program that prints $0!, 5!, 10!, 15!$
and $20!$, with `main` at the top of the file.

**Plan.** `main` calls `factorial` before its definition, so we need a prototype. $20! \approx
2.4 \times 10^{18}$ is too big for a 32-bit `int`, so the result type is `long long`,
printed with `%lld`.

**Solution.**

1. Include `stdio.h` for `printf`.
2. Write the prototype `long long factorial(int n);`.
3. In `main`, loop `n` from 0 to 20 in steps of 5, printing with a width of 2 so the
   output lines up.
4. Put the definition after `main`.

```c
#include <stdio.h>

long long factorial(int n);     /* prototype: promise the function exists */

int main(void)
{
    for (int n = 0; n <= 20; n += 5) {
        printf("%2d! = %lld\n", n, factorial(n));
    }
    return 0;
}

long long factorial(int n)
{
    long long result = 1;
    for (int k = 2; k <= n; k++) {
        result *= k;
    }
    return result;
}
```

```text
 0! = 1
 5! = 120
10! = 3628800
15! = 1307674368000
20! = 2432902008176640000
```

**Check.** Python agrees, and it shows where the 64-bit limit bites next:

```python run
import math
for n in range(0, 21, 5):
    print("%2d! = %d" % (n, math.factorial(n)))
print("21! =", math.factorial(21), "> 2**63 - 1 =", 2**63 - 1)
```

So $20!$ is the largest factorial a `long long` can hold. Python's integers grow as needed;
C's never do.
:::

## A translation table

Most of what you know carries over. This table covers the everyday differences; the
following lessons fill in the details.

| Python | C | Note |
|---|---|---|
| `x = 5` | `int x = 5;` | declare once, with a type |
| `# comment` | `// comment` or `/* comment */` | |
| `print(x)` | `printf("%d\n", x);` | you supply the format and the newline |
| `if x > 0:` + indent | `if (x > 0) { ... }` | parentheses and braces |
| `elif` | `else if` | |
| `and`, `or`, `not` | `&&`, `\|\|`, `!` | |
| `True`, `False` | `1`, `0` (any non-zero is true) | `<stdbool.h>` gives `bool`, `true`, `false` |
| `for i in range(n):` | `for (int i = 0; i < n; i++)` | |
| `7 // 2` | `7 / 2` (both `int`) | C truncates toward zero; Python floors |
| `2 ** 10` | `pow(2, 10)` from `<math.h>` (a `double`), or `1 << 10` | there is no `**` |
| `def f(x):` | `int f(int x) { ... }` | return and parameter types |
| `None` | `NULL` (for pointers only) | lesson 3 |
| `len(s)` | `strlen(s)` | lesson 4 |
| list that grows | array of fixed size, or `malloc` | lessons 4 and 5 |

:::warning Common mistakes when moving from Python to C
1. **Forgetting semicolons.** Every statement ends with `;`. The error is reported on the
   *next* line. A missing `;` can cause a cascade of a dozen errors; fix the first one and
   recompile.
2. **Forgetting `\n`.** `printf("hi")` leaves the cursor at the end of the line, and the next
   output joins on.
3. **Wrong format specifier.** `%d` with a `double`, or `%f` with an `int`, prints garbage.
   Compile with `-Wall` and the compiler catches these.
4. **Integer division by accident.** `5 / 9` is `0`. Write `5.0 / 9.0` when you want a
   fraction.
5. **Single versus double quotes.** `'A'` is one `char` (a small number, 65); `"A"` is a
   string. They are not interchangeable as in Python.
6. **Ignoring warnings.** A warning-free compile with `-Wall -Wextra` is the minimum
   standard. Many teams add `-Werror`, which turns every warning into an error.
7. **Running the source file.** `./hello.c` does not work; you run the compiled `./hello`,
   and you must recompile after every change.
:::

:::quiz Quick check
- q: "What does `printf(\"%d\\n\", 7 / 2);` print in C?"
  options: ["`3.5`", "`3`", "`4`", "`3.000000`"]
  answer: B
  solution: |
    1. Both `7` and `2` are `int`s, so `/` is integer division.
    2. Integer division discards the fraction: 3.5 becomes **3**.
    3. A would need a `double` operand; C (rounding up) never happens with `/`; D is what `%f` prints for a `double`, but this is `%d` with an `int`.
- q: "You compile a program and `gcc` reports `error: expected ';' before 'return'` on line 12. Where is the mistake most likely to be?"
  options: ["On line 12, in the word `return`", "At the end of line 11, or the last statement before line 12", "In the `#include` line", "Nowhere: it is only a warning"]
  answer: B
  solution: |
    1. The compiler notices that a statement did not end only when it meets the next token, `return`.
    2. So the missing semicolon is at the end of the statement *before* line 12: **B**.
    3. A is where the error is reported, not where it was made; C would give a different message; D is wrong because it says `error`, and no executable is produced.
- q: "Which statements about compiling C are true? Select all that apply."
  type: multi
  options: ["The compiler checks the whole file before anything runs", "After compiling, the program runs without needing the `.c` file", "A program that compiles with warnings cannot be run", "You must recompile after editing the source"]
  answer: [A, B, D]
  solution: |
    1. A is true: syntax and type errors are found before any code runs.
    2. B is true: the executable holds machine code; the source is no longer needed to run it.
    3. C is false: warnings do not stop compilation, which is exactly why ignoring them is dangerous.
    4. D is true: the executable is a snapshot of the source at compile time.
- q: "In C, what is printed by `int x = 3.99; printf(\"%d\\n\", x * 2);`?"
  options: ["`7.98`", "`8`", "`6`", "A compile error"]
  answer: C
  solution: |
    1. Assigning `3.99` to an `int` drops the fraction (it truncates), so `x` is 3.
    2. `x * 2` is 6, printed with `%d`: **6**.
    3. A and B assume `x` kept its fraction or was rounded; D is wrong because the conversion is legal C (only `-Wconversion` warns about it).
:::

## Exercises

:::exercise [easy] Format like printf
A C program prints a row of a stock report with

```c
printf("%-8s|%4d|%8.2f", name, qty, price);
```

Write a Python function `format_row(name, qty, price)` that returns exactly the string this
`printf` call would print. Use Python's `%` operator, which follows the same rules.

```python starter
def format_row(name, qty, price):
    # return the string printf would print
    pass
```

```python tests
assert format_row("bolts", 12, 0.5) == "bolts   |  12|    0.50", repr(format_row("bolts", 12, 0.5))
assert format_row("washers", 1500, 12.3456) == "washers |1500|   12.35"
assert format_row("x", 7, 1234.5) == "x       |   7| 1234.50"
assert format_row("a-very-long-name", 3, 2) == "a-very-long-name|   3|    2.00", "a width never truncates"
```

:::solution
```python
def format_row(name, qty, price):
    return "%-8s|%4d|%8.2f" % (name, qty, price)
```
`%-8s` pads the name on the right to 8 characters (the `-` means left-align); `%4d` pads the
integer on the left to 4; `%8.2f` rounds to 2 decimals and pads to 8 characters in total.
A width is a minimum, so a longer name is printed in full and pushes the rest along.
:::
:::

:::exercise [easy] Find the bugs
This program should print `total is 10`. It has two mistakes, which together make `gcc`
print four errors and two warnings. Find both, and explain why one missing character caused
so many messages.

```c
int main(void)
{
    int total = 0
    for (int i = 0; i < 5; i++) {
        total += i;
    }
    printf("total is %d\n", total);
    return 0;
}
```

:::solution
1. Line 3 is missing its semicolon. The compiler reads `int total = 0 for (...` as one
   broken declaration, so it reports `expected ',' or ';' before 'for'`, and then, having
   lost track, complains that `i` is undeclared and that the `for` loop's parts are
   malformed. All four errors come from this one character.
2. There is no `#include <stdio.h>`, so `printf` has not been declared. GCC warns
   `implicit declaration of function 'printf'` and even suggests the missing include.

Fixed:

```c
#include <stdio.h>

int main(void)
{
    int total = 0;
    for (int i = 0; i < 5; i++) {
        total += i;
    }
    printf("total is %d\n", total);
    return 0;
}
```

The lesson: fix the **first** error, recompile, and look again. Later errors are often
consequences of earlier ones.
:::
:::

:::exercise [medium] C's integer division
C's `/` on integers **truncates toward zero**: `7 / 2` is 3 and `-7 / 2` is -3. Python's `//`
**floors** (rounds toward minus infinity): `-7 // 2` is -4. Write `c_div(a, b)` that returns
what C computes for `a / b` on `int`s, using only integer operations (no floats, which lose
precision for large numbers). Then write `celsius_c(f)`, which returns what the C expression
`(f - 32) * 5 / 9` gives.

```python starter
def c_div(a, b):
    pass

def celsius_c(f):
    pass
```

```python tests
assert c_div(7, 2) == 3
assert c_div(-7, 2) == -3, "C truncates toward zero"
assert c_div(7, -2) == -3
assert c_div(-7, -2) == 3
assert c_div(6, 3) == 2 and c_div(-6, 3) == -2
assert c_div(10**30 + 1, -3) == -((10**30 + 1) // 3), "use integers, not floats"
assert celsius_c(212) == 100
assert celsius_c(0) == -17, "-160 / 9 is -17 in C, not -18"
assert celsius_c(100) == 37
assert celsius_c(-40) == -40
```

:::hint
Divide the absolute values with `//` (for non-negative numbers flooring and truncating
agree), then put the sign back: negative exactly when `a` and `b` have opposite signs.
:::

:::solution
```python
def c_div(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q

def celsius_c(f):
    return c_div((f - 32) * 5, 9)
```
For non-negative numbers, flooring and truncating give the same answer, so we divide the
absolute values and then fix the sign: the quotient is negative exactly when one operand is
negative. `(f - 32) * 5 / 9` is evaluated left to right, so the multiplication happens first
and only one division truncates. For 0 °F that is `-160 / 9`, which C gives as -17 (the true
value is -17.8). Converting `a / b` to float would fail the big-number test, because a
`float` has only 53 bits of precision.
:::
:::

:::exercise [medium] Predict the output
Without running anything, write down exactly what this program prints. Then check your
answer against the solution and explain each line.

```c
#include <stdio.h>

int main(void)
{
    int a = 17, b = 5;
    double avg = (a + b) / 2;
    int third = 10 / 3 * 3;
    printf("%d %d\n", a / b, a % b);
    printf("%.1f\n", avg);
    printf("%d\n", third);
    printf("%.2f\n", (a + b) / 2.0);
    return 0;
}
```

:::hint
For each division, ask: are *both* operands integers? The type of the variable the result
is stored in does not matter; only the operands do.
:::

:::solution
The real output:

```text
3 2
11.0
9
11.00
```

1. `17 / 5` is 3 (integer division) and `17 % 5` is the remainder, 2.
2. `(a + b) / 2` is `22 / 2`, done in integers, giving 11. Only *then* is 11 stored in the
   `double`, as 11.0. Had `a + b` been odd, the half would already have been lost.
3. `10 / 3 * 3` is evaluated left to right: `10 / 3` is 3, then `3 * 3` is 9, not 10.
4. `(a + b) / 2.0` has a `double` operand, so the division is done in floating point:
   11.00.
:::
:::

:::exercise [hard] When does the C sum overflow?
Using the `wrap_int32` idea from the worked example, write `c_sum_to(n)`, which returns what
the C program in the worked example prints for a given `n` (on a machine that wraps), and
`first_overflow()`, which returns the smallest `n` for which `c_sum_to(n)` differs from the
true sum $n(n+1)/2$. Make `first_overflow` fast: think rather than test every `n` with a
loop of loops.

```python starter
def wrap_int32(x):
    x &= 0xFFFFFFFF
    return x - 2**32 if x >= 2**31 else x

def c_sum_to(n):
    pass

def first_overflow():
    pass
```

```python tests
assert c_sum_to(10) == 55
assert c_sum_to(100000) == 705082704, c_sum_to(100000)
n = first_overflow()
assert c_sum_to(n) != n * (n + 1) // 2, "the sum at first_overflow() should be wrong"
assert c_sum_to(n - 1) == (n - 1) * n // 2, "the sum just before should still be right"
assert n == 65536
```

:::hint
Wrapping after each addition gives the same final answer as wrapping once at the end
(arithmetic modulo $2^{32}$ does not care when you reduce), so `c_sum_to(n)` is simply
`wrap_int32(n * (n + 1) // 2)` as long as no intermediate value goes wrong. The first
overflow is the first `n` with $n(n+1)/2 > 2^{31} - 1$.
:::

:::solution
```python
def wrap_int32(x):
    x &= 0xFFFFFFFF
    return x - 2**32 if x >= 2**31 else x

def c_sum_to(n):
    return wrap_int32(n * (n + 1) // 2)

def first_overflow():
    n = 1
    while n * (n + 1) // 2 <= 2**31 - 1:
        n += 1
    return n
```
Addition modulo $2^{32}$ gives the same result whether you reduce after every step or once
at the end, so the closed form, wrapped once, equals the loop's answer. The running total
grows with `n`, so the first wrong answer appears at the first `n` whose true sum exceeds
`INT_MAX` $= 2^{31} - 1$. Since $n(n+1)/2 \approx n^2/2$, that is near $\sqrt{2^{32}} =
65536$, and checking gives exactly 65536 (its sum is 2,147,516,416). The loop in
`first_overflow` runs 65,536 times, which is instant. A cleverer version would start at
`int((2**32) ** 0.5) - 2`.
:::
:::

:::exercise [hard] A tiny printf
Write `mini_printf(fmt, *args)` that returns the string C's `printf` would print, supporting
`%d` (an integer), `%s` (a string), `%c` (a one-character string), `%%` (a percent sign), and
`%.Nf` for a single digit `N` (a float with `N` decimals). Do not use Python's `%` operator on
the whole format string: walk through it character by character, the way the C library
does. You may use `format(x, ".2f")` for the floating-point part.

```python starter
def mini_printf(fmt, *args):
    pass
```

```python tests
assert mini_printf("Hello, world!") == "Hello, world!"
assert mini_printf("%d + %d = %d", 2, 3, 5) == "2 + 3 = 5"
assert mini_printf("%s scored %d%%", "Ada", 97) == "Ada scored 97%"
assert mini_printf("[%c]", "x") == "[x]"
assert mini_printf("pi is about %.2f", 3.14159) == "pi is about 3.14"
assert mini_printf("%.0f|%.3f", 2.5, 1.0) == "2|1.000", mini_printf("%.0f|%.3f", 2.5, 1.0)
assert mini_printf("%d%s", -4, "!") == "-4!"
assert mini_printf("100%%") == "100%"
```

:::hint
Keep an index `i` into `fmt` and an index `k` into `args`. Copy ordinary characters to the
output. On `%`, look at the next character to decide what to do, consume one argument if
needed, and move `i` past the whole specifier (two characters, or four for `%.Nf`).
:::

:::solution
```python
def mini_printf(fmt, *args):
    out = []
    i = k = 0
    while i < len(fmt):
        ch = fmt[i]
        if ch != "%":
            out.append(ch)
            i += 1
            continue
        spec = fmt[i + 1]
        if spec == "%":
            out.append("%")
            i += 2
        elif spec in "dsc":
            out.append(str(args[k]))
            k += 1
            i += 2
        elif spec == ".":                       # %.Nf
            digits = int(fmt[i + 2])
            out.append(format(args[k], "." + str(digits) + "f"))
            k += 1
            i += 4
        else:
            raise ValueError("unsupported specifier %" + spec)
    return "".join(out)
```
This is the same loop the C library runs: copy plain characters, and on `%` read a small
specifier that says how to convert the next argument. Note that the real `printf` has no idea
how many arguments you passed or what types they are; it trusts the format string. That is
why a wrong specifier prints garbage and why the compiler's `-Wformat` check is so valuable.
`%.0f` of 2.5 gives `2` because 2.5 is exactly halfway, and both C's library and Python
round an exact half to the even neighbour when printing.
:::
:::

:::summary
- **C** is a small compiled, statically typed language that sits just above the machine; kernels, CPython, databases and embedded systems are written in it.
- A **compiler** (`gcc -Wall -Wextra -std=c17 -o prog prog.c`) translates the whole file into machine code before it runs; errors stop compilation, **warnings** do not, and both deserve attention.
- Every C program starts at `int main(void)`; statements end in `;`, blocks use `{ }`, and `#include <stdio.h>` makes `printf` available.
- Every variable is **declared** with a fixed type such as `int`, `double` or `char`; `printf` needs a matching format specifier (`%d`, `%f`, `%c`, `%s`).
- Integer division truncates (`7 / 2` is 3), converting a `double` to an `int` drops the fraction, and an `int` holds only 32 bits, so big results **overflow**.
- Functions declare their return and parameter types; a **prototype** lets you call a function before its definition.
:::
