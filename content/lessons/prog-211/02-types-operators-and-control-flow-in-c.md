---
title: "Types, operators and control flow in C"
minutes: 70
objectives:
  - "Choose integer and floating-point types by size and range, using `<stdint.h>` when the size matters"
  - "Predict the result of mixing signed and unsigned values, casts and integer promotion"
  - "Use C's arithmetic, comparison, logical and bitwise operators, including `%`, `++` and shifts"
  - "Write `if`, `while`, `do`-`while`, `for` and `switch` statements, and avoid their classic traps"
---

This C program asks a simple question: is -1 less than the length of the string `"hello"`?

```c
int n = -1;
const char *s = "hello";
if (n < strlen(s)) {
    printf("-1 is less than 5\n");
} else {
    printf("-1 is NOT less than 5 ?!\n");
}
```

It prints `-1 is NOT less than 5 ?!`. Nothing is broken: the compiler did exactly what the C
standard says. `strlen` returns an *unsigned* number, and when C compares a signed number with
an unsigned one it converts the signed one first, turning -1 into 18,446,744,073,709,551,615.
In Python, numbers are just numbers. In C, every value has a type with a fixed size and a
rule for how it mixes with other types. This lesson teaches you those rules, the operators
that work on them, and the control-flow statements that tie a program together.

## Integer types and their sizes

C has several integer types that differ only in how many bytes they use. The C standard
sets only minimum sizes, so the exact sizes depend on the machine. The `sizeof` operator
tells you the size of any type in bytes. On 64-bit Linux:

```c
printf("char      %zu byte(s)\n", sizeof(char));
printf("short     %zu\n", sizeof(short));
printf("int       %zu\n", sizeof(int));
printf("long      %zu\n", sizeof(long));
printf("long long %zu\n", sizeof(long long));
printf("float     %zu\n", sizeof(float));
printf("double    %zu\n", sizeof(double));
printf("int32_t   %zu, int64_t %zu\n", sizeof(int32_t), sizeof(int64_t));
printf("INT_MIN = %d, INT_MAX = %d\n", INT_MIN, INT_MAX);
printf("UINT_MAX = %u\n", UINT_MAX);
printf("CHAR_MIN = %d, CHAR_MAX = %d\n", CHAR_MIN, CHAR_MAX);
```

```text
char      1 byte(s)
short     2
int       4
long      8
long long 8
float     4
double    8
int32_t   4, int64_t 8
INT_MIN = -2147483648, INT_MAX = 2147483647
UINT_MAX = 4294967295
CHAR_MIN = -128, CHAR_MAX = 127
```

(`%zu` is the format for a `size_t`, the unsigned type `sizeof` returns. The constants come
from `<limits.h>`; `int32_t` comes from `<stdint.h>`.)

Each integer type comes in two flavours. A **signed** type holds negative and positive
numbers; an **unsigned** type holds only zero and positive numbers but reaches twice as
high. With $n$ bits:

| | smallest | largest |
|---|---|---|
| unsigned | $0$ | $2^n - 1$ |
| signed | $-2^{n-1}$ | $2^{n-1} - 1$ |

Signed numbers are stored in **two's complement**: the top bit counts as $-2^{n-1}$ instead of
$+2^{n-1}$. So in 8 bits, `11111111` is 255 read as unsigned but $-128 + 127 = -1$ read as
signed. Since C23 two's complement is required; in practice every machine you will meet
already uses it.

You can compute these ranges, and check the sizes, from Python. The `struct` module packs
values into bytes exactly as C lays them out, and `calcsize` reports C's sizes:

```python run
import struct
for code, name in [("b", "signed char"), ("h", "short"), ("i", "int"),
                   ("l", "long"), ("q", "long long"), ("f", "float"), ("d", "double")]:
    print("%-12s %d bytes" % (name, struct.calcsize(code)))

for bits in (8, 16, 32, 64):
    print("%2d bits: unsigned 0..%d, signed %d..%d"
          % (bits, 2**bits - 1, -2**(bits - 1), 2**(bits - 1) - 1))
```

(`struct.calcsize("l")` follows the machine running the code: in your browser it may say 4,
because WebAssembly is a 32-bit platform. That is exactly the portability problem the next
paragraph solves.)

When the exact size matters (file formats, network protocols, hardware registers, hashing),
use the **fixed-width types** from `<stdint.h>`: `int8_t`, `uint8_t`, `int16_t`, `uint16_t`,
`int32_t`, `uint32_t`, `int64_t`, `uint64_t`. For sizes and counts of things in memory,
use `size_t`. Use plain `int` for ordinary small numbers, and `double` (not `float`) for
real numbers unless you have millions of them.

One oddity: whether plain `char` is signed or unsigned is up to the platform. It is signed
on x86 Linux, as `CHAR_MIN = -128` shows, but unsigned on ARM Linux. Use `char` for text,
and `signed char` or `unsigned char` (or `int8_t`, `uint8_t`) for small numbers.

## Conversions: casts, promotion and the signed/unsigned trap

C converts between number types constantly, often without telling you. Three rules cover
almost everything.

**1. Converting to an unsigned type wraps around.** The result is the original value modulo
$2^n$. This is fully defined by the standard.

**2. Converting an out-of-range value to a signed type** is **implementation-defined**: the
compiler must document what it does. GCC keeps the low bits and reads them as two's
complement. Converting a floating-point value to an integer **truncates** toward zero.

```c
unsigned int u = -1;
printf("u = %u\n", u);
printf("-1 < 0u is %d\n", -1 < 0u);
printf("-1 < 0  is %d\n", -1 < 0);

unsigned char small = 300;
signed char tiny = 200;
printf("small = %d, tiny = %d\n", small, tiny);

char c = 'A';
printf("'A' + 2 = %d = %c\n", c + 2, c + 2);
printf("%d %d\n", (int)3.99, (int)-3.99);
```

```text
conv.c:10:27: warning: unsigned conversion from 'int' to 'unsigned char' changes value from '300' to '44' [-Woverflow]
u = 4294967295
-1 < 0u is 0
-1 < 0  is 1
small = 44, tiny = -56
'A' + 2 = 67 = C
3 -3
```

`(int)3.99` is a **cast**: an explicit conversion, written as the target type in
parentheses. A `char` is just a small integer holding a character code (65 for `'A'`), so
`c + 2` is 67, which `%c` prints as `C`.

**3. The usual arithmetic conversions.** Before an operator such as `+`, `<` or `==` works on
two values, C converts them to a common type:

* First, **integer promotion**: anything smaller than `int` (`char`, `short`, and their
  unsigned versions) becomes `int`.
* Then, if the two types still differ, the "smaller" one is converted to the "larger" one.
  When one is signed and the other unsigned of the same size, **the signed one becomes
  unsigned**.

That last rule is the trap from the opening. In `-1 < 0u` the `u` makes `0` an
`unsigned int`, so `-1` is converted to `unsigned int`, giving 4,294,967,295, which is not
less than 0. With `strlen`, which returns a 64-bit `size_t`, -1 becomes $2^{64} - 1$. GCC
warns about this with `-Wextra`:

```text
sc.c:8:11: warning: comparison of integer expressions of different signedness: 'int' and 'size_t' {aka 'long unsigned int'} [-Wsign-compare]
```

Here is a Python model of rules 1 and 2 that reproduces every number above:

```python run
def convert(x, bits, signed):
    """What C (GCC) stores when x is converted to an integer type of this size."""
    x &= (1 << bits) - 1                    # keep the low bits (rule 1: modulo 2**bits)
    if signed and x >= 1 << (bits - 1):     # top bit set: read as two's complement
        x -= 1 << bits
    return x

print("unsigned int u = -1  ->", convert(-1, 32, False))
print("unsigned char = 300  ->", convert(300, 8, False))
print("signed char = 200    ->", convert(200, 8, True))
print("-1 < 0u              ->", int(convert(-1, 32, False) < 0))
print("(int)3.99, (int)-3.99 ->", int(3.99), int(-3.99))   # Python's int() also truncates
```

## Operators

Most operators look like Python's, but a few behave differently.

**Arithmetic.** `+ - * /` as before, with `/` on integers truncating toward zero. `%` gives
the remainder, and its sign follows the left operand, so that `(a / b) * b + a % b == a`
always holds. Python's `%` follows the right operand instead.

**Increment and decrement.** `i++` and `++i` both add 1 to `i`. The difference is the value
of the expression: `i++` gives the old value, `++i` the new one. **Compound assignment**
(`+=`, `-=`, `*=`, `/=`, `%=`, and the bitwise ones) works as in Python.

**Comparison and logic.** `<`, `==`, `!=` and friends give the `int` 1 for true and 0 for
false. In a condition, any non-zero value counts as true. `&&` and `||` **short-circuit**
like Python's `and` and `or`, but always give 0 or 1. `!` is "not".

**Bitwise operators** work on the individual bits of integers: `&` (and), `|` (or), `^`
(exclusive or), `~` (flip every bit), `<<` (shift left) and `>>` (shift right). Shifting
left by $k$ multiplies by $2^k$; shifting right divides by $2^k$. Prefer unsigned types for
bit work: shifting a negative number, or shifting by the type's width or more, causes
trouble you will meet in lesson 8.

```c
printf("%d %d %d %d\n", 7 % 3, -7 % 3, 7 % -3, -7 / 3);

int i = 5;
int a = i++;     /* a gets 5, then i becomes 6 */
int b = ++i;     /* i becomes 7, then b gets 7 */
printf("a=%d b=%d i=%d\n", a, b, i);

unsigned int x = 0xF0, y = 0x3C;
printf("x & y = 0x%X\n", x & y);
printf("x | y = 0x%X\n", x | y);
printf("x ^ y = 0x%X\n", x ^ y);
printf("~x    = 0x%X\n", ~x);
printf("1 << 10 = %d, x >> 4 = 0x%X\n", 1 << 10, x >> 4);

int t = 3;
t += 4; t *= 2; t -= 1; t /= 3;
printf("t = %d\n", t);
printf("5 > 3 is %d, 5 < 3 is %d, !7 is %d, 2 && 0 is %d\n", 5 > 3, 5 < 3, !7, 2 && 0);
```

```text
1 -1 1 -2
a=5 b=7 i=7
x & y = 0x30
x | y = 0xFC
x ^ y = 0xCC
~x    = 0xFFFFFF0F
1 << 10 = 1024, x >> 4 = 0xF
t = 4
5 > 3 is 1, 5 < 3 is 0, !7 is 0, 2 && 0 is 0
```

Python's integers have no fixed width, so `~0xF0` there is `-241`. To model 32-bit unsigned
arithmetic, mask every result with `& 0xFFFFFFFF`:

```python run
M32 = 0xFFFFFFFF
x, y = 0xF0, 0x3C
print(hex(x & y), hex(x | y), hex(x ^ y))
print("Python ~x:", ~x, "   C's 32-bit ~x:", hex(~x & M32))
print("(1 << 40) in 32 bits:", (1 << 40) & M32, "- the bits fall off the top")
print("binary of 0xCC:", format(0xCC, "08b"))
```

:::example Permission flags with bitwise operators
**Problem.** Unix file permissions store "read", "write" and "execute" as three bits of one
number (4, 2 and 1). Write C code that turns individual permissions on, off and over, and
prints them as `rwx`.

**Plan.** Give each permission its own bit. Then:
`p | FLAG` turns a bit on, `p & ~FLAG` turns it off, `p ^ FLAG` toggles it, and `p & FLAG`
is non-zero exactly when the bit is on.

**Solution.**

1. Name the bits with an `enum` (a list of named integer constants): `READ = 1 << 2`
   is 4, `WRITE = 1 << 1` is 2, `EXEC = 1 << 0` is 1.
2. Print each letter with the **conditional operator** `cond ? a : b`, C's version of
   Python's `a if cond else b`.
3. Apply each operation and print.

```c
#include <stdio.h>

enum { READ = 1 << 2, WRITE = 1 << 1, EXEC = 1 << 0 };   /* 4, 2, 1 */

void show(unsigned int p)
{
    printf("%c%c%c (%u)\n",
           (p & READ)  ? 'r' : '-',
           (p & WRITE) ? 'w' : '-',
           (p & EXEC)  ? 'x' : '-', p);
}

int main(void)
{
    unsigned int p = READ | WRITE;   /* rw- */
    show(p);
    p |= EXEC;                       /* turn execute on */
    show(p);
    p &= ~WRITE;                     /* turn write off */
    show(p);
    p ^= READ;                       /* toggle read */
    show(p);
    if (p & EXEC) {
        printf("still executable\n");
    }
    return 0;
}
```

```text
rw- (6)
rwx (7)
r-x (5)
--x (1)
still executable
```

**Check.** In binary: `110` (6), then `| 001` gives `111` (7), `& ~010` clears the middle
bit giving `101` (5), and `^ 100` flips the top bit giving `001` (1). This is how the
`chmod 755` command works: each digit is three permission bits.
:::

## Control flow

C's control statements will feel familiar, with parentheses around conditions and braces
around bodies.

* `if (cond) { ... } else if (cond) { ... } else { ... }`
* `while (cond) { ... }` tests before each pass.
* `do { ... } while (cond);` tests **after** each pass, so the body always runs at least
  once. Python has no equivalent.
* `for (init; cond; update) { ... }` is shorthand for `init; while (cond) { ...; update; }`.
* `break` leaves the innermost loop; `continue` skips to the next pass (in a `for`, the
  update still runs).
* `switch (value) { case 1: ... break; default: ... }` jumps to the `case` label matching an
  integer value. Execution then **falls through** into the following cases until a `break`.

Braces are optional when a body is a single statement, but always writing them avoids a
whole class of bugs.

```c
/* while: halve until small */
int n = 100;
while (n > 10) {
    n /= 2;
}
printf("n = %d\n", n);

/* do-while: the body always runs at least once */
int k = 50;
do {
    printf("k = %d\n", k);
    k++;
} while (k < 3);

/* for with continue and break */
for (int i = 1; i <= 10; i++) {
    if (i % 2 == 0) continue;   /* skip even numbers */
    if (i > 7) break;           /* stop after 7 */
    printf("%d ", i);
}
printf("\n");

/* switch with fall-through */
for (int day = 1; day <= 7; day += 3) {
    switch (day) {
    case 6:
    case 7:
        printf("%d: weekend\n", day);
        break;
    case 1:
        printf("%d: start of the week\n", day);
        /* no break: falls through! */
    default:
        printf("%d: weekday\n", day);
    }
}
```

```text
control.c:35:13: warning: this statement may fall through [-Wimplicit-fallthrough=]
n = 6
k = 50
1 3 5 7 
1: start of the week
1: weekday
4: weekday
7: weekend
```

Day 1 printed two lines because `case 1` has no `break`. Fall-through is useful for sharing
code (as `case 6: case 7:` do), but when it is accidental it is a bug, which is why
`-Wextra` warns about it. When you mean it, say so with a comment or, in C23, the
`[[fallthrough]];` attribute.

:::example Reversing the digits of a number
**Problem.** Write `reverse_digits(n)`, which turns 1234 into 4321, and works for negative
numbers (-305 becomes -503).

**Plan.** Peel off the last digit with `n % 10`, append it to the result with
`result * 10 + digit`, and drop it from `n` with `n /= 10`, until `n` is 0. Because C's `/`
and `%` truncate toward zero, a negative `n` produces negative digits, so the sign takes
care of itself.

**Solution.**

```c
#include <stdio.h>

int reverse_digits(int n)
{
    int result = 0;
    while (n != 0) {
        result = result * 10 + n % 10;
        n /= 10;
    }
    return result;
}

int main(void)
{
    int tests[] = {1234, 1200, 7, -305, 0};
    for (int i = 0; i < 5; i++) {
        printf("%6d -> %d\n", tests[i], reverse_digits(tests[i]));
    }
    return 0;
}
```

```text
  1234 -> 4321
  1200 -> 21
     7 -> 7
  -305 -> -503
     0 -> 0
```

**Check.** Trace -305: `-305 % 10` is -5, so `result` is -5 and `n` becomes -30. Then
`-30 % 10` is 0, `result` is -50, `n` is -3. Then -3 gives `result` -503 and `n` 0. Done.
In Python, `-305 % 10` is 5 and `-305 // 10` is -31, so a direct translation would loop
forever, because `n` never reaches 0: `-1 // 10` is still -1. Same symbols, different
rules.
:::

:::warning Common mistakes
1. **`=` instead of `==`.** `if (balance = 0)` *assigns* 0 and then tests it, which is
   false, and the balance is gone. GCC says `suggest parentheses around assignment used as
   truth value`. Never ignore that warning.
2. **Counting down with an unsigned variable.** `for (unsigned int i = 3; i >= 0; i--)`
   never ends: after 0, `i--` wraps to 4,294,967,295. GCC warns `comparison of unsigned
   expression in '>= 0' is always true`. Use a signed type, or write `for (unsigned i = 4;
   i-- > 0; )`.
3. **Mixing signed and unsigned in a comparison**, especially with `strlen` and `sizeof`
   results. Cast deliberately, or keep sizes in `size_t` throughout.
4. **Precedence of bitwise operators.** `x & 1 == 0` means `x & (1 == 0)`, which is always
   0. GCC warns `suggest parentheses around comparison in operand of '&'`. Write
   `(x & 1) == 0`.
5. **A forgotten `break` in a `switch`.** The next case's code runs too.
6. **A missing pair of braces.** Writing two statements under an `if` without braces puts
   only the first inside the `if`, whatever the indentation says.
7. **Using Python's `%` and `//` rules.** In C, `-7 % 3` is -1 and `-7 / 3` is -2.
:::

:::quiz Quick check
- q: "In C, with 32-bit `int`, what is the value of `-1 < 1u`?"
  options: ["`1`", "`0`", "`-1`", "A compile error"]
  answer: B
  solution: |
    1. `1u` is an `unsigned int`; `-1` is an `int` of the same size.
    2. The usual arithmetic conversions turn the signed operand into `unsigned int`: -1 becomes 4,294,967,295.
    3. 4,294,967,295 < 1 is false, so the result is **0**.
    4. A is the mathematically expected answer, which is the trap; C cannot be the result of a comparison; D is wrong because this is legal C (at most a warning).
- q: "What does this print? `int i = 3; int j = i++ + 10; printf(\"%d %d\\n\", i, j);`"
  options: ["`3 13`", "`4 13`", "`4 14`", "`3 14`"]
  answer: B
  solution: |
    1. `i++` gives the *old* value of `i`, 3, and then increments `i` to 4.
    2. So `j = 3 + 10 = 13`, and `i` is 4.
    3. The output is **4 13**. C would be right for `++i`; A forgets the increment; D mixes both errors.
- q: "Which of these loops run their body at least once? Select all that apply."
  type: multi
  options: ["`int k = 10; do { k++; } while (k < 5);`", "`int k = 10; while (k < 5) { k++; }`", "`for (int k = 10; k < 5; k++) { }`", "`int k = 0; while (1) { if (++k > 3) break; }`"]
  answer: [A, D]
  solution: |
    1. A: a `do`-`while` runs the body before testing, so it runs once even though `10 < 5` is false.
    2. B: the condition is false at the start, so the body never runs.
    3. C: a `for` loop tests its condition first, like `while`, so it never runs either.
    4. D: `while (1)` is always true; the body runs four times before `break`.
- q: "What is `0xF0 ^ 0xFF` in C?"
  options: ["`0xFF`", "`0xF0`", "`0x0F`", "`0x00`"]
  answer: C
  solution: |
    1. `^` gives a 1 where the two bits differ.
    2. Top four bits: `1111` versus `1111`, all the same, so `0000`.
    3. Bottom four bits: `0000` versus `1111`, all different, so `1111`.
    4. The result is `0000 1111` = **0x0F**. XOR with all-ones flips bits, which is why A and B are wrong; D would need identical operands.
:::

## Exercises

:::exercise [easy] Squeezing into a byte
Write `to_uint8(x)` and `to_int8(x)`, returning the value GCC stores when the integer `x` is
converted to `unsigned char` and to `signed char` respectively.

```python starter
def to_uint8(x):
    pass

def to_int8(x):
    pass
```

```python tests
assert to_uint8(300) == 44
assert to_uint8(-1) == 255
assert to_uint8(255) == 255 and to_uint8(256) == 0
assert to_int8(200) == -56
assert to_int8(127) == 127 and to_int8(128) == -128
assert to_int8(-1) == -1 and to_int8(-129) == 127
assert to_int8(1000) == -24
```

:::solution
```python
def to_uint8(x):
    return x & 0xFF

def to_int8(x):
    x &= 0xFF
    return x - 256 if x >= 128 else x
```
Both keep the low 8 bits (that is, take the value modulo 256). The unsigned version reads
them as 0 to 255. The signed version reads them as two's complement: if the top bit (worth
128) is set, the bit pattern stands for the value minus 256. In Python, `-1 & 0xFF` is 255
because Python's negative integers behave as if they had infinitely many leading 1 bits.
:::
:::

:::exercise [easy] C's remainder
Write `c_mod(a, b)` returning what C gives for `a % b` on `int`s. C defines `%` so that
`(a / b) * b + a % b == a`, where `/` truncates toward zero. Use only integer operations.

```python starter
def c_mod(a, b):
    pass
```

```python tests
assert c_mod(7, 3) == 1
assert c_mod(-7, 3) == -1, "in C the sign follows the left operand"
assert c_mod(7, -3) == 1
assert c_mod(-7, -3) == -1
assert c_mod(-305, 10) == -5
assert c_mod(6, 3) == 0 and c_mod(-6, 3) == 0
```

:::hint
First write a truncating division `c_div` (lesson 1), then rearrange the identity:
`a % b == a - (a / b) * b`.
:::

:::solution
```python
def c_div(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q

def c_mod(a, b):
    return a - c_div(a, b) * b
```
The identity `(a / b) * b + a % b == a` fixes the remainder once the quotient is chosen.
Because C rounds the quotient toward zero, the remainder takes the sign of `a` (or is 0).
Python rounds its quotient down, which gives its `%` the sign of `b`. A quick shortcut is
`math.fmod(a, b)` for small numbers, but it works in floating point.
:::
:::

:::exercise [medium] Signed meets unsigned
Write `lt_int_unsigned(a, u)` returning 1 or 0: the result of the C expression `a < u`,
where `a` is an `int` and `u` is an `unsigned int`, both 32 bits. Then write
`lt_int_size_t(a, n)` for the comparison of an `int` with a 64-bit `size_t` (as in the
`strlen` example).

```python starter
def lt_int_unsigned(a, u):
    pass

def lt_int_size_t(a, n):
    pass
```

```python tests
assert lt_int_unsigned(3, 5) == 1
assert lt_int_unsigned(-1, 0) == 0
assert lt_int_unsigned(-1, 4294967295) == 0, "-1 becomes 4294967295, which is not < itself"
assert lt_int_unsigned(-2, 4294967295) == 1
assert lt_int_unsigned(5, 3) == 0
assert lt_int_size_t(-1, 5) == 0, "the strlen trap"
assert lt_int_size_t(4, 5) == 1
assert lt_int_size_t(-5, 2**64 - 1) == 1
```

:::hint
Both operands end up unsigned of the larger width. Convert `a` with a mask of 32 or 64 ones,
then compare.
:::

:::solution
```python
def lt_int_unsigned(a, u):
    return int((a & 0xFFFFFFFF) < u)

def lt_int_size_t(a, n):
    return int((a & 0xFFFFFFFFFFFFFFFF) < n)
```
The usual arithmetic conversions convert the `int` to the unsigned type before comparing.
Converting to an unsigned type is reduction modulo $2^n$, which for a Python integer is the
same as masking with $n$ one-bits. A negative `a` therefore becomes a huge number, and the
comparison is almost always false. The safe C habit is to check `a < 0` first, or to keep
both values unsigned from the start.
:::
:::

:::exercise [medium] Follow the fall-through
Write `switch_output(level)` returning the list of lines this C code prints for a given
`int level` (`puts` prints a string and a newline).

```c
switch (level) {
case 3:
    puts("gold");
case 2:
    puts("silver");
    break;
case 1:
    puts("bronze");
default:
    puts("thanks");
}
```

```python starter
def switch_output(level):
    pass
```

```python tests
assert switch_output(3) == ["gold", "silver"]
assert switch_output(2) == ["silver"]
assert switch_output(1) == ["bronze", "thanks"]
assert switch_output(0) == ["thanks"]
assert switch_output(99) == ["thanks"]
assert switch_output(-3) == ["thanks"]
```

:::hint
Model the switch as a list of `(label, line, has_break)` entries in source order. Find the
entry whose label matches (or the `default`), then collect lines from there until an entry
with a `break`.
:::

:::solution
```python
def switch_output(level):
    code = [(3, "gold", False), (2, "silver", True),
            (1, "bronze", False), ("default", "thanks", False)]
    labels = [lab for lab, _, _ in code]
    start = labels.index(level) if level in labels else labels.index("default")
    out = []
    for _, line, has_break in code[start:]:
        out.append(line)
        if has_break:
            break
    return out
```
A `switch` is a computed jump to a label; the labels do not separate the code. Execution
continues downward through later labels until a `break` or the closing brace. So 3 prints
"gold" and falls into "silver", where the `break` stops it; 1 falls from "bronze" into the
`default`. A simple `if`/`elif` chain would also pass the tests, but the label-and-jump
model is how the compiler really thinks about it.
:::
:::

:::exercise [hard] Bit tricks on 32-bit words
Treat every value as a C `uint32_t`. Write:

* `popcount32(x)`: the number of 1 bits, using a loop with `&`, `>>` (not `bin().count`);
* `is_power_of_two(x)`: `True` when exactly one bit is set, in one expression using the
  famous trick `x & (x - 1)`;
* `rotl32(x, k)`: rotate left by `k` (0 to 31) places, so bits pushed off the top come back
  at the bottom.

```python starter
M32 = 0xFFFFFFFF

def popcount32(x):
    pass

def is_power_of_two(x):
    pass

def rotl32(x, k):
    pass
```

```python tests
assert popcount32(0) == 0 and popcount32(0xF0) == 4
assert popcount32(0xFFFFFFFF) == 32
assert popcount32(-1 & 0xFFFFFFFF) == 32
assert is_power_of_two(1) and is_power_of_two(1024) and is_power_of_two(2**31)
assert not is_power_of_two(0), "0 has no bits set"
assert not is_power_of_two(6) and not is_power_of_two(0xFFFFFFFF)
assert rotl32(1, 4) == 16
assert rotl32(0x80000001, 1) == 0x00000003
assert rotl32(0x12345678, 8) == 0x34567812
assert rotl32(0xDEADBEEF, 0) == 0xDEADBEEF
```

:::hint
`x & (x - 1)` clears the lowest set bit, so it is 0 exactly when at most one bit was set;
handle 0 separately. For the rotation, the bits that fall off the top are `x >> (32 - k)`;
combine them with `(x << k)` masked to 32 bits. Watch out for `k == 0`: in C, shifting a
32-bit value by 32 is undefined behaviour, so a real C version must avoid it too.
:::

:::solution
```python
M32 = 0xFFFFFFFF

def popcount32(x):
    x &= M32
    count = 0
    while x:
        count += x & 1
        x >>= 1
    return count

def is_power_of_two(x):
    x &= M32
    return x != 0 and (x & (x - 1)) == 0

def rotl32(x, k):
    x &= M32
    k %= 32
    if k == 0:
        return x
    return ((x << k) | (x >> (32 - k))) & M32
```
`popcount32` inspects the lowest bit and shifts right until nothing is left. In
`is_power_of_two`, subtracting 1 turns the lowest 1 bit into 0 and every 0 below it into 1,
so `x & (x - 1)` removes exactly the lowest set bit; the result is zero only if that was the
only bit. The rotation ORs the shifted-up value with the bits that fell off the top. The
special case for `k == 0` mirrors C, where `x >> 32` on a 32-bit type is undefined; the C
idiom is `(x << k) | (x >> ((32 - k) & 31))`, which GCC compiles to a single rotate
instruction.
:::
:::

:::exercise [hard] The usual arithmetic conversions
Write `common_type(t1, t2)` returning the type C converts both operands to, for the types
`"char"`, `"unsigned char"`, `"short"`, `"unsigned short"`, `"int"`, `"unsigned int"`,
`"long"` and `"unsigned long"`, with the 64-bit Linux sizes (1, 1, 2, 2, 4, 4, 8, 8 bytes).
The rules, in order:

1. Promote each operand: any type of rank lower than `int` becomes `"int"`.
2. If the types are now equal, that is the answer.
3. If both are signed, or both unsigned, the one of higher rank wins (ranks: char < short <
   int < long).
4. Otherwise, if the unsigned type's rank is at least the signed type's, the unsigned type
   wins.
5. Otherwise, if the signed type can represent every value of the unsigned type (it has
   more bits), the signed type wins.
6. Otherwise, both become the unsigned version of the signed type.

```python starter
def common_type(t1, t2):
    pass
```

```python tests
assert common_type("char", "char") == "int", "even char + char is done in int"
assert common_type("short", "unsigned char") == "int"
assert common_type("int", "unsigned int") == "unsigned int"
assert common_type("unsigned int", "long") == "long"
assert common_type("long", "unsigned long") == "unsigned long"
assert common_type("int", "unsigned long") == "unsigned long"
assert common_type("unsigned short", "unsigned int") == "unsigned int"
assert common_type("int", "long") == "long"
assert common_type("unsigned char", "unsigned short") == "int"
assert common_type("long", "int") == "long"
```

:::hint
Store, for each type, its rank, its number of bits and whether it is signed. Write a
`promote` helper first. For rule 6, the unsigned version of `"long"` is
`"unsigned long"`.
:::

:::solution
```python
INFO = {  # name: (rank, bits, signed)
    "char": (1, 8, True), "unsigned char": (1, 8, False),
    "short": (2, 16, True), "unsigned short": (2, 16, False),
    "int": (3, 32, True), "unsigned int": (3, 32, False),
    "long": (4, 64, True), "unsigned long": (4, 64, False),
}

def promote(t):
    return "int" if INFO[t][0] < 3 else t

def common_type(t1, t2):
    t1, t2 = promote(t1), promote(t2)
    if t1 == t2:
        return t1
    r1, b1, s1 = INFO[t1]
    r2, b2, s2 = INFO[t2]
    if s1 == s2:
        return t1 if r1 > r2 else t2
    sig, uns = (t1, t2) if s1 else (t2, t1)
    if INFO[uns][0] >= INFO[sig][0]:
        return uns
    if INFO[sig][1] > INFO[uns][1]:
        return sig
    return "unsigned " + sig
```
Promotion explains why `char + char` is computed in `int` (so `'A' + 2` is the `int` 67).
Rule 4 is the trap from the lesson: `int` meets `unsigned int` of the same rank, so the
unsigned type wins and -1 becomes huge. Rule 5 is why `unsigned int` with `long` is
harmless on 64-bit Linux: a 64-bit `long` holds every 32-bit unsigned value. On Windows,
where `long` is 32 bits, the same pair goes to rule 6 and becomes `unsigned long`, one more
reason to prefer the `<stdint.h>` types when it matters.
:::
:::

:::summary
- Integer types differ in size: on 64-bit Linux `char`, `short`, `int`, `long` are 1, 2, 4 and 8 bytes. Use `sizeof` to check, and `<stdint.h>` types such as `uint32_t` when the exact size matters.
- **Unsigned** types hold $0$ to $2^n-1$ and wrap around modulo $2^n$; **signed** types use **two's complement** and hold $-2^{n-1}$ to $2^{n-1}-1$.
- C converts silently: small types are **promoted** to `int`, and when signed meets unsigned of the same size the signed value becomes unsigned, so `-1 < 0u` is false.
- `/` and `%` on integers truncate toward zero; `%` takes the sign of its left operand. `i++` yields the old value, `++i` the new one.
- Comparisons give 1 or 0, any non-zero value is true, `&&` and `||` short-circuit. Bitwise `& | ^ ~ << >>` act on individual bits; parenthesise them in comparisons.
- `do`-`while` always runs once; `switch` cases fall through without `break`.
- Compile with `-Wall -Wextra`: they catch `=` for `==`, unsigned countdowns, sign comparisons, precedence slips and accidental fall-through.
:::
