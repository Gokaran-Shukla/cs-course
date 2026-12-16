---
title: "Floating point"
minutes: 70
objectives:
  - "Decode and encode IEEE 754 binary32 and binary64 numbers: sign, biased exponent and fraction"
  - "Explain zeros, subnormals, infinities and NaN, and when each appears"
  - "Use machine epsilon and the ulp to reason about the precision of a result"
  - "Explain why `0.1 + 0.2 != 0.3`, and avoid cancellation, absorption and unsafe comparisons"
  - "Choose between binary64, binary32, half precision, bfloat16 and decimal types for a task"
---

Ask Python whether `0.1 + 0.2 == 0.3` and it says `False`. Add `0.1` to itself ten times in
a loop and you get `0.9999999999999999`. Add 1 to $10^{16}$ and nothing happens at all.
These are not bugs; they are the documented, guaranteed behaviour of the **IEEE 754**
standard, which nearly every processor, GPU and programming language follows. In 1991, during
the Gulf War, a Patriot missile battery in Dhahran failed to intercept an incoming Scud missile, and
28 soldiers died; the US Government Accountability Office traced the failure to the way the
system's software stored one tenth of a second. In this lesson you will take floating-point
numbers apart bit by bit, so that these behaviours become predictable instead of mysterious,
and you will learn the handful of habits that keep numerical code honest.

## Scientific notation in base 2

To store both $6.02 \times 10^{23}$ and $1.6 \times 10^{-19}$ in a fixed number of bits, you
cannot use a fixed position for the point. Scientists solved this long ago with scientific
notation: a few significant digits and a power of ten saying where the point goes. A
**floating-point number** does the same in base 2:

$$x = (-1)^s \times 1.f \times 2^{e}.$$

Every non-zero binary number can be **normalised** so that it starts with `1.`, just as every
non-zero decimal can be written with one non-zero digit before the point. For example
$6.25 = 110.01_2 = 1.1001_2 \times 2^2$. The digits after the point, $f$, are the
**fraction** (the whole $1.f$ is the **significand**, sometimes called the mantissa), and $e$
is the **exponent**. The point "floats" to wherever the exponent puts it.

Because the leading digit of a normalised binary number is always 1, there is no need to
store it. IEEE 754 stores only $s$, $e$ and $f$, in three fields:

| Format | Common name | Total | Sign | Exponent | Fraction | Precision (bits) | Decimal digits |
|---|---|---:|---:|---:|---:|---:|---:|
| binary16 | half | 16 | 1 | 5 | 10 | 11 | about 3 |
| bfloat16 | "brain float" | 16 | 1 | 8 | 7 | 8 | about 2 |
| binary32 | `float` in C, `float32` | 32 | 1 | 8 | 23 | 24 | about 7 |
| binary64 | `double` in C, Python's `float` | 64 | 1 | 11 | 52 | 53 | about 16 |

The **precision** counts the hidden leading 1 too. bfloat16 is not part of IEEE 754 itself
but follows the same rules; it is a binary32 with the fraction cut short, popular for training
neural networks.

```text
binary32:   s  eeeeeeee  fffffffffffffffffffffff
            1     8               23 bits
```

### The biased exponent

The exponent must be positive or negative. Instead of two's complement, IEEE 754 stores
$e + \text{bias}$, an unsigned number, where the **bias** is $2^{k-1} - 1$ for a $k$-bit
field: 127 for binary32, 1023 for binary64. A biased exponent has a lovely side effect:
for positive floats, comparing the bit patterns as unsigned integers gives the same order as
comparing the numbers. Sorting hardware for integers sorts floats too.

:::example Encoding −6.25 as a binary32 by hand
**Problem.** Find the 32 bits that store $-6.25$ as a binary32.

**Plan.** Normalise to $\pm 1.f \times 2^e$, then fill the three fields.

**Solution.**

1. **Sign:** negative, so $s = 1$.
2. **Binary:** $6 = 110_2$ and $0.25 = 0.01_2$, so $6.25 = 110.01_2$.
3. **Normalise:** move the point two places left: $1.1001_2 \times 2^2$. So $e = 2$ and
   $f = 1001$ followed by zeros.
4. **Biased exponent:** $2 + 127 = 129 = 10000001_2$.
5. **Fraction field:** `1001` padded to 23 bits: `10010000000000000000000`.
6. **Assemble:** `1 10000001 10010000000000000000000`, which in hex is `0xC0C80000`.

```python run
import struct
bits = struct.unpack(">I", struct.pack(">f", -6.25))[0]     # the 32 bits as an integer
print(hex(bits))
b = f"{bits:032b}"
print(b[0], b[1:9], b[9:])
s, e, f = bits >> 31, (bits >> 23) & 0xFF, bits & 0x7FFFFF
print("sign", s, " exponent", e, "-> e =", e - 127, " fraction", f)
print("value:", (-1)**s * (1 + f / 2**23) * 2**(e - 127))
```

**Check.** `struct` agrees, and decoding the fields with the formula gives back $-6.25$.
:::

The trick in that code is worth remembering: `struct.pack(">f", x)` turns a float into its 4
bytes, and `struct.unpack(">I", ...)` reads those same bytes as an unsigned integer. The
binary64 versions are `"d"` and `"Q"`. numpy does the same with `.view`:
`np.float32(x).view(np.uint32)`.

## The whole number line: zeros, subnormals, infinities, NaN

The exponent field's all-zeros and all-ones values are reserved for special cases. For
binary32 (field values 0 to 255):

| Exponent field | Fraction | Meaning | Value |
|---|---|---|---|
| 1 to 254 | anything | **normal** number | $(-1)^s \times 1.f \times 2^{E - 127}$ |
| 0 | 0 | **zero**, $+0$ or $-0$ | $0$ |
| 0 | not 0 | **subnormal** number | $(-1)^s \times 0.f \times 2^{-126}$ |
| 255 | 0 | **infinity**, $+\infty$ or $-\infty$ | $\pm\infty$ |
| 255 | not 0 | **NaN**, "not a number" | none |

* **Signed zeros.** $+0$ and $-0$ compare equal, but they keep the sign of a result that
  underflowed: `-1e-200 * 1e-200` is `-0.0`, and `1 / -inf` is `-0.0`.
* **Subnormals** (also called denormals) fill the gap between 0 and the smallest normal
  number. They drop the hidden 1, so precision fades gradually as numbers approach zero,
  instead of jumping straight from $2^{-126}$ to 0. This **gradual underflow** guarantees that
  `x - y == 0` only when `x == y`.
* **Infinities** appear on overflow (`1e308 * 10`) and in limits (`1 / 0.0` gives `inf` in
  numpy; Python itself raises `ZeroDivisionError` instead).
* **NaN** is the result of a question with no answer: `inf - inf`, `0 * inf`, `0 / 0` in
  numpy, `sqrt(-1)`. A NaN is **not equal to anything, including itself**, which is the
  standard way to test for one: `x != x`, or better `math.isnan(x)`.

```python run
import math, struct
import numpy as np

def show(x):
    b = f"{struct.unpack('>Q', struct.pack('>d', x))[0]:064b}"
    print(f"{x!r:>24}  {b[0]} {b[1:12]} {b[12:24]}...")

for x in (1.0, -0.0, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
          math.inf, math.nan):
    show(x)

print("1e308 * 10   =", 1e308 * 10)
print("inf - inf    =", math.inf - math.inf)
print("nan == nan   ?", math.nan == math.nan)
print(np.array([1.0, -1.0, 0.0]) / 0.0)        # numpy follows IEEE 754: inf, -inf, nan
```

(numpy prints a warning about the division; the values are still the IEEE 754 answers.)

## Precision: how far apart are the floats?

A float's significand has a fixed number of bits, so between consecutive powers of two there
are exactly $2^{52}$ binary64 values, evenly spaced. The gap between a float and the next one
up is called one **ulp** (*unit in the last place*). Between 1 and 2 the gap is
$2^{-52} \approx 2.2 \times 10^{-16}$; between 2 and 4 it doubles; between $2^{52}$ and
$2^{53}$ it is exactly 1; above $2^{53}$ it is 2, so **not every integer above $2^{53}$ is a
float**. The floats are dense near zero and sparse far away, but the *relative* spacing is
always about the same.

```text
binary64 values near 1, 2, 4 (gaps not to scale):
  |    |    |    |    |    |  |  |  |  |  |  |  |  |  |  |  |  |
  1  1+ε  1+2ε ...           2   2+2ε  2+4ε ...  4   4+4ε ...
       gap ε = 2⁻⁵²             gap 2ε               gap 4ε
```

:::definition Machine epsilon
**Machine epsilon** $\varepsilon$ is the gap between 1 and the next float: $2^{-52}$ for
binary64 and $2^{-23}$ for binary32. With round-to-nearest, every arithmetic result is
within a relative error of $u = \varepsilon / 2$ (the **unit roundoff**) of the exact answer:

$$\text{fl}(a \circ b) = (a \circ b)(1 + \delta), \qquad |\delta| \le u.$$
:::

That bound is the heart of IEEE 754: each single operation (`+`, `-`, `*`, `/`, `sqrt`) is
**correctly rounded**, as if computed exactly and then rounded once. The trouble comes from
chains of operations, where small errors can grow.

```python run
import math
import numpy as np

print("eps64 =", np.finfo(np.float64).eps, " eps32 =", np.finfo(np.float32).eps)
print("ulp(1) =", math.ulp(1.0), " ulp(1e16) =", math.ulp(1e16), " ulp(1e300) =", math.ulp(1e300))
print("next float after 1.0:", math.nextafter(1.0, 2.0))
print("2**53 + 1 as a float:", float(2**53 + 1), "(the +1 is lost)")
print("1e16 + 1 == 1e16 ?", 1e16 + 1 == 1e16)
print("float32 can't hold 16777217:", np.float32(16777217))
```

So binary64 stores every integer up to $2^{53} = 9{,}007{,}199{,}254{,}740{,}992$ exactly,
which is why JavaScript (whose numbers are binary64) has `Number.MAX_SAFE_INTEGER`
$= 2^{53} - 1$. A binary32 gives up at $2^{24} = 16{,}777{,}216$: if you count past that in a
`float32`, adding 1 changes nothing.

## Rounding, and why 0.1 + 0.2 is not 0.3

When an exact result falls between two floats, IEEE 754's default mode, **round to nearest,
ties to even**, picks the nearer one, and on an exact tie the one whose last bit is 0.
(Ties-to-even avoids the slow upward drift that "round half up" causes in long sums.)

Lesson 1 showed that $0.1 = 0.0\overline{0011}_2$ never ends, so the literal `0.1` is rounded
to the nearest binary64. The same happens to `0.2` and `0.3`. Python's `Decimal` and
`Fraction` can show the exact value a float holds:

```python run
from decimal import Decimal
from fractions import Fraction
for x in (0.1, 0.2, 0.3, 0.1 + 0.2):
    print(f"{x!r:<22} is exactly {Decimal(x)}")
print(Fraction(0.1))
print((0.1).hex())                 # hex significand and power of 2: exact and readable
```

:::example Tracing 0.1 + 0.2
**Problem.** Explain, using exact values, why `0.1 + 0.2` prints `0.30000000000000004`
while `0.3` prints `0.3`.

**Plan.** Find the exact stored values, add them exactly, round the sum to binary64, and
compare with the float nearest to 0.3.

**Solution.**

1. `0.1` is stored as $0.1 + 5.55 \times 10^{-18}$ (a little high) and `0.2` as
   $0.2 + 1.11 \times 10^{-17}$ (also a little high).
2. Their exact sum is $0.3 + 1.67 \times 10^{-17}$.
3. Near 0.3 (which lies between $2^{-2}$ and $2^{-1}$), floats are $2^{-54} \approx 5.55
   \times 10^{-17}$ apart. The float nearest to 0.3 is $0.3 - 1.11 \times 10^{-17}$; the next
   one up is $0.3 + 4.44 \times 10^{-17}$.
4. The exact sum, $0.3 + 1.67 \times 10^{-17}$, is $2.78 \times 10^{-17}$ from each of them:
   an exact tie. Ties go to the even significand, which here is the upper one.
5. So the computed sum is one ulp above the float called `0.3`. Python prints the shortest
   decimal that identifies each float uniquely: `0.3` for one, `0.30000000000000004` for the
   other.

```python run
from fractions import Fraction
a, b = Fraction(0.1), Fraction(0.2)
exact = a + b
lo, hi = Fraction(0.3), Fraction(0.1 + 0.2)
print("gap between the two floats:", float(hi - lo))
print("exact sum - lower float   :", float(exact - lo))
print("upper float - exact sum   :", float(hi - exact))
print("bits of the significands  :", (0.3).hex(), (0.1 + 0.2).hex())
```

**Check.** The two distances are equal, confirming the tie, and the hex forms show the lower
float ends in an odd digit (`...333`) and the upper in an even one (`...334`), so ties-to-even
picks the upper. Nothing went wrong: every step was rounded correctly. The lesson is that
`0.1`, `0.2` and `0.3` were never exactly one, two and three tenths in the first place.
:::

### The Patriot clock

The Patriot battery's clock counted time in tenths of a second as an integer, and software
multiplied the count by $1/10$ to get seconds. It stored $1/10$ in fixed point, chopped to 23
bits after the binary point: an error of about $9.5 \times 10^{-8}$ per tick. After the
battery had run for 100 hours ($3.6$ million ticks), the computed time was off by about
$0.34$ seconds. A Scud travels at about 1,700 metres per second, so the radar looked more
than half a kilometre away from the missile and lost it.

```python run
from fractions import Fraction
stored = Fraction(int(Fraction(1, 10) * 2**23), 2**23)   # 1/10 chopped to 23 bits
err = Fraction(1, 10) - stored
ticks = 100 * 3600 * 10
print("error per tick:", float(err))
print("error after 100 hours:", float(err * ticks), "seconds")
print("distance at 1700 m/s:", float(err * ticks) * 1700, "metres")
```

## Living with rounding error

Rounding a single operation is harmless. Three patterns make errors large.

**Unsafe equality.** After any computation, test closeness, not equality. Use a *relative*
tolerance, because the size of rounding errors scales with the size of the numbers, plus an
*absolute* one if values near zero matter: `math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)`.
numpy has `np.isclose` and `np.allclose`.

**Absorption.** Adding a small number to a large one can lose the small one entirely, as with
$10^{16} + 1$. Summing many small numbers onto a large running total loses them one by one.
Remedies: add small numbers first, or use **compensated summation**, which keeps the lost
low-order bits in a separate variable (Kahan's algorithm, an exercise below). `math.fsum`
returns the correctly rounded sum. Since Python 3.12, the built-in `sum` of floats also uses
compensated summation, so the demonstrations here use an explicit loop.

**Catastrophic cancellation.** Subtracting two nearly equal numbers cancels their leading
digits, leaving only the rounding errors they already carried. The subtraction itself is
exact; the damage is that the inputs' tiny relative errors become huge relative errors in a
tiny result. The cure is usually algebra: rewrite the formula so the subtraction disappears.

```python run
import math

total = 0.0
for _ in range(10):
    total += 0.1                       # a plain loop: the rounding errors pile up
print("loop sum:", total, "  fsum:", math.fsum([0.1] * 10))
print("equal to 1.0?", total == 1.0, "  close?", math.isclose(total, 1.0))

big = 1e16
for _ in range(1000):
    big += 1.0                         # each +1 is absorbed: 1 is half an ulp here
print("1e16 + 1000 ones:", big, "  fsum:", math.fsum([1e16] + [1.0] * 1000))
```

:::example Rescuing a formula from cancellation
**Problem.** For small $x$, $f(x) = \dfrac{1 - \cos x}{x^2}$ is very close to $1/2$. Evaluate
it at $x = 10^{-8}$.

**Plan.** Try the formula directly, diagnose the cancellation, then rewrite it.

**Solution.**

1. At $x = 10^{-8}$, $\cos x = 1 - 5 \times 10^{-17} + \ldots$, which is closer to 1 than
   half an ulp ($1.1 \times 10^{-16}$), so `math.cos(1e-8)` returns exactly `1.0`.
2. $1 - 1 = 0$, and $f$ comes out as $0$, a 100% error.
3. Use the identity $1 - \cos x = 2\sin^2(x/2)$:
   $f(x) = \dfrac{2\sin^2(x/2)}{x^2}$. No subtraction of nearly equal numbers remains.

```python run
import math
for x in (1e-1, 1e-4, 1e-8):
    naive = (1 - math.cos(x)) / x**2
    stable = 2 * math.sin(x / 2)**2 / x**2
    print(f"x={x:g}  naive={naive:.17f}  stable={stable:.17f}")
```

**Check.** At $x = 0.1$ the two agree to about 15 digits, as expected when nothing cancels.
At $10^{-4}$ the naive version has already lost about half its digits; at $10^{-8}$ it
returns 0, while the stable version gives $0.5$. The same rewriting idea gives the stable
quadratic formula, `log1p` and `expm1` in the `math` module, and much of numerical analysis.
:::

### Which format should you use?

* **binary64** is the default for science and general code: about 16 significant digits.
* **binary32** halves memory and is faster on GPUs; about 7 digits. Fine for graphics,
  audio and many simulations, risky for long sums.
* **binary16** and **bfloat16** are used in machine learning, where weights tolerate noise
  and memory bandwidth is the bottleneck. bfloat16 keeps binary32's range (8 exponent bits)
  but only about 2 decimal digits.
* **Money** should never be in binary floating point, because amounts like 0.10 are not
  representable. Use integers (count cents) or decimal arithmetic, such as Python's
  `decimal.Decimal`, which follows the decimal formats of IEEE 754-2008.

:::warning Common mistakes
1. **Comparing floats with `==`.** After arithmetic, use `math.isclose` with a tolerance
   suited to the problem. (Comparing with `==` is fine for values that were assigned, not
   computed, and for checking exact zeros you produced on purpose.)
2. **Using only an absolute tolerance.** `abs(a - b) < 1e-9` is far too strict for numbers
   near $10^{10}$ (their ulp is about $2 \times 10^{-6}$) and far too loose near $10^{-12}$.
3. **Believing the printed digits.** `print(0.1)` shows `0.1` because Python prints the
   shortest decimal that rounds back to the same float, not the exact stored value. Use
   `Decimal(x)` or `x.hex()` to see what is really there.
4. **Forgetting the hidden bit and the bias.** The value is $1.f \times 2^{E - 127}$, not
   $f \times 2^{E}$. And subnormals use $0.f \times 2^{-126}$: the exponent is $1 - 127$, not
   $0 - 127$.
5. **Testing for NaN with `x == math.nan`.** It is always `False`. Use `math.isnan(x)`.
6. **Storing large integer IDs in floats** (in JSON with JavaScript, or a float column in a
   spreadsheet). Above $2^{53}$ they silently change.
:::

:::quiz Quick check
- q: "Which binary32 bit pattern (hex) stores `1.0`?"
  options: ["`0x3F800000`", "`0x00000001`", "`0x40000000`", "`0x7F800000`"]
  answer: A
  solution: |
    1. $1.0 = 1.0 \times 2^0$, so the sign is 0, the fraction is all zeros, and $e = 0$.
    2. The biased exponent is $0 + 127 = 127 = 01111111_2$.
    3. The bits are `0 01111111 000...0`, which is `0011 1111 1000 0000 ...` = **`0x3F800000`**.
    4. B is the smallest subnormal ($2^{-149}$); C has biased exponent 128, i.e. $2.0$; D is $+\infty$ (exponent all ones, fraction 0).
- q: "Which of these expressions are `True` in Python? Select all that apply."
  type: multi
  options: ["`1e16 + 1 == 1e16`", "`0.1 + 0.2 == 0.3`", "`float(2**53) + 1 == float(2**53)`", "`math.nan == math.nan`"]
  answer: [A, C]
  solution: |
    1. A: near $10^{16}$ the float spacing is 2, so adding 1 is an exact tie and rounds back to $10^{16}$ (ties to even): **True**.
    2. B: the sum is one ulp above the float nearest 0.3: False.
    3. C: above $2^{53}$ the spacing is 2, and $2^{53} + 1$ is a tie that rounds to the even neighbour $2^{53}$: **True**.
    4. D: NaN is unequal to everything, itself included: False. So **A and C**.
- q: "What is machine epsilon for binary64?"
  options: ["$2^{-52}$", "$2^{-53}$", "$2^{-1022}$", "$2^{-1074}$"]
  answer: A
  solution: |
    1. Machine epsilon is the gap between 1 and the next float.
    2. 1 has exponent 0 and 52 fraction bits, so the last fraction bit is worth $2^{-52}$: **A**.
    3. B is the unit roundoff $u = \varepsilon/2$, the maximum relative rounding error. C is the smallest normal number and D the smallest subnormal; both measure range near zero, not precision.
- q: 'For small $x$, which way of computing $\sqrt{x^2 + 1} - 1$ avoids catastrophic cancellation?'
  options: ["`x*x / (math.sqrt(x*x + 1) + 1)`", "`math.sqrt(x*x + 1) - 1`", "`math.sqrt(x*x + 1 - 1)`", "`(math.sqrt(x*x + 1) - 1) * 1.0`"]
  answer: A
  solution: |
    1. For small $x$, $\sqrt{x^2+1}$ is very close to 1, so subtracting 1 cancels almost all the digits.
    2. Multiply and divide by the conjugate: $(\sqrt{x^2+1} - 1)(\sqrt{x^2+1} + 1) = x^2$, so the expression equals $x^2 / (\sqrt{x^2+1} + 1)$, which only adds positive numbers: **A**.
    3. B is the naive form. C is a different expression ($|x|$) and also loses $x^2$ to absorption. D multiplies the damaged result by 1, which changes nothing.
:::

## Exercises

:::exercise [easy] Show the bits
Write `bits64(x)` that returns the 64 bits of the binary64 float `x` as a string of the
form `"s eeeeeeeeeee ffff...f"`: the sign bit, a space, the 11 exponent bits, a space,
the 52 fraction bits.

```python starter
import struct

def bits64(x):
    pass
```

```python tests
assert bits64(1.0) == "0 01111111111 " + "0" * 52
assert bits64(-2.0) == "1 10000000000 " + "0" * 52
assert bits64(0.1).endswith("1010"), "0.1's fraction ends ...1010 after rounding"
assert bits64(float("inf")) == "0 11111111111 " + "0" * 52
assert bits64(5e-324) == "0 00000000000 " + "0" * 51 + "1"
assert len(bits64(3.14)) == 66
```

:::solution
```python
import struct

def bits64(x):
    n = struct.unpack(">Q", struct.pack(">d", x))[0]
    b = f"{n:064b}"
    return f"{b[0]} {b[1:12]} {b[12:]}"
```
`struct.pack(">d", x)` produces the float's 8 bytes; unpacking them as `">Q"` (unsigned
64-bit, the same byte order) reinterprets the same bits as an integer, which `064b` writes
with all leading zeros. Slicing at 1 and 12 separates the 1 sign bit and 11 exponent bits
from the 52 fraction bits.
:::
:::

:::exercise [easy] Split into fields
Write `fields32(x)` returning a tuple `(sign, exponent, fraction)` of the three **raw
field values** (integers) of `x` stored as a binary32. For example, `fields32(-6.25)` is
`(1, 129, 0x480000)`.

```python starter
import struct

def fields32(x):
    pass
```

```python tests
assert fields32(-6.25) == (1, 129, 0x480000)
assert fields32(1.0) == (0, 127, 0)
assert fields32(0.0) == (0, 0, 0)
assert fields32(-0.0) == (1, 0, 0), "negative zero keeps its sign bit"
assert fields32(0.1) == (0, 123, 0x4CCCCD)
assert fields32(float("inf")) == (0, 255, 0)
```

:::solution
```python
import struct

def fields32(x):
    n = struct.unpack(">I", struct.pack(">f", x))[0]
    return n >> 31, (n >> 23) & 0xFF, n & 0x7FFFFF
```
This is lesson 1's field extraction: shift the field to bit 0, then mask it to its width
(8 ones = `0xFF`, 23 ones = `0x7FFFFF`). For 0.1: $0.1 = 1.6 \times 2^{-4}$, so the biased
exponent is $-4 + 127 = 123$, and the fraction field holds $0.6 \times 2^{23}$ rounded to an
integer, $5033164.8 \to 5033165 = $ `0x4CCCCD`. The final round-up is why `float32(0.1)` is
slightly more than 0.1.
:::
:::

:::exercise [medium] Count the floats in between
For **positive** finite binary64 numbers, the bit patterns read as unsigned integers are in
the same order as the values, and consecutive floats have consecutive patterns. Use this to
write `floats_between(a, b)`, the number of steps from float `a` up to float `b`
(for `0 < a <= b`), and `next_up(x)`, the next float above a positive finite `x`.

```python starter
import struct

def as_int(x):
    return struct.unpack(">q", struct.pack(">d", x))[0]

def from_int(n):
    return struct.unpack(">d", struct.pack(">q", n))[0]

def floats_between(a, b):
    pass

def next_up(x):
    pass
```

```python tests
import math
assert floats_between(1.0, 2.0) == 2**52, "2^52 steps from one power of two to the next"
assert floats_between(1.0, 1.0) == 0
assert floats_between(2.0, 4.0) == 2**52
assert floats_between(0.3, 0.1 + 0.2) == 1, "0.1 + 0.2 is exactly one float above 0.3"
assert next_up(1.0) == 1.0 + 2**-52
assert next_up(5e-324) == 1e-323
for x in (0.1, 1.0, 3.5e10, 1e300):
    assert next_up(x) == math.nextafter(x, math.inf)
```

:::hint
For positive floats the sign bit is 0, so the patterns read as signed 64-bit integers are
non-negative and ordered. `floats_between` is a subtraction of two patterns; `next_up` adds
1 to a pattern.
:::

:::solution
```python
import struct

def as_int(x):
    return struct.unpack(">q", struct.pack(">d", x))[0]

def from_int(n):
    return struct.unpack(">d", struct.pack(">q", n))[0]

def floats_between(a, b):
    return as_int(b) - as_int(a)

def next_up(x):
    return from_int(as_int(x) + 1)
```
Within one binade (between consecutive powers of two) the exponent field is fixed and the
fraction counts up by one per float. When the fraction overflows from all ones to all zeros,
the carry runs into the exponent field and increments it, which is exactly the next binade.
So the patterns of positive floats count up continuously, subnormals included. This is the
design reason for a *biased* exponent placed *above* the fraction. (Negative floats are
sign-magnitude, so their patterns run backwards; that needs a special case.)
:::
:::

:::exercise [medium] Decode a binary32 without struct
Write `decode32(n)` that turns a 32-bit pattern `n` into the value it stores, using only
integer operations and the rules in the table of special cases: normal numbers, signed zeros,
subnormals, infinities and NaN (return `math.nan` for any NaN). Return a Python `float`.

```python starter
import math

def decode32(n):
    pass
```

```python tests
import math, struct, random
def ref(n):
    return struct.unpack(">f", struct.pack(">I", n))[0]
assert decode32(0x3F800000) == 1.0
assert decode32(0xC0C80000) == -6.25
assert decode32(0x00000001) == 2.0**-149, "smallest subnormal"
assert decode32(0x7F800000) == math.inf
assert decode32(0xFF800000) == -math.inf
assert math.isnan(decode32(0x7FC00000))
assert math.copysign(1, decode32(0x80000000)) == -1, "negative zero"
random.seed(1)
for _ in range(2000):
    n = random.getrandbits(32)
    r = ref(n)
    d = decode32(n)
    assert (math.isnan(r) and math.isnan(d)) or d == r, hex(n)
```

:::hint
Extract `s`, `e`, `f` as in the previous exercise. Then branch on `e`: 255 means infinity
or NaN; 0 means zero or subnormal, value $f \times 2^{-149}$ (that is $0.f \times 2^{-126}$);
otherwise the value is $(2^{23} + f) \times 2^{e - 150}$. Apply the sign last, with
`-value` so that $-0.0$ comes out right. `math.ldexp(m, k)` computes $m \times 2^k$ exactly.
:::

:::solution
```python
import math

def decode32(n):
    s, e, f = n >> 31, (n >> 23) & 0xFF, n & 0x7FFFFF
    if e == 255:
        value = math.inf if f == 0 else math.nan
    elif e == 0:
        value = math.ldexp(f, -149)                # 0.f x 2^-126 = f x 2^-149
    else:
        value = math.ldexp((1 << 23) | f, e - 150) # 1.f x 2^(e-127) = (2^23 + f) x 2^(e-150)
    return -value if s else value
```
Writing the significand as a whole number, $1.f = (2^{23} + f) / 2^{23}$, keeps everything
exact: an integer of 24 bits times a power of two always fits in a binary64, so `ldexp`
introduces no rounding. Subnormals have no hidden 1 and use the fixed exponent $1 - 127 =
-126$, so their value is $f \times 2^{-126-23}$. The sign is applied by negation, which for a
zero produces $-0.0$, matching the stored sign bit.
:::
:::

:::exercise [hard] Round to half precision
Write `to_half_bits(x)` that returns the 16-bit binary16 pattern (1 sign, 5 exponent bits with
bias 15, 10 fraction bits) of the **correctly rounded** value of a finite Python float `x`,
using round to nearest, ties to even. Values too big for binary16 become infinity
(`0x7C00` with the sign); tiny values become subnormals or zero. Work with exact `Fraction`
arithmetic; numpy's `float16` is used only by the tests.

```python starter
from fractions import Fraction
import math

def to_half_bits(x):
    pass
```

```python tests
import numpy as np, random
def ref(x):
    return int(np.array([x], dtype=np.float64).astype(np.float16).view(np.uint16)[0])
assert to_half_bits(1.0) == 0x3C00
assert to_half_bits(-2.0) == 0xC000
assert to_half_bits(0.1) == 0x2E66
assert to_half_bits(65504.0) == 0x7BFF, "largest finite half"
assert to_half_bits(1e6) == 0x7C00
assert to_half_bits(2.0**-24) == 0x0001, "smallest subnormal"
assert to_half_bits(1 + 2**-11) == 0x3C00, "a tie: rounds to even"
assert to_half_bits(1 + 3 * 2**-11) == 0x3C02, "a tie: rounds to even (up this time)"
assert to_half_bits(-0.0) == 0x8000
random.seed(7)
tests = [random.uniform(-70000, 70000) for _ in range(500)]
tests += [random.uniform(-1, 1) * 2.0**random.randint(-30, 5) for _ in range(1500)]
with np.errstate(over="ignore"):
    for x in tests:
        assert to_half_bits(x) == ref(x), (x, hex(to_half_bits(x)), hex(ref(x)))
```

:::hint
Handle the sign first and work with $a = |x|$. For a normal result, find the exponent $e$
with $2^e \le a < 2^{e+1}$ (`math.frexp` gives it, off by one). The significand in units of
the last place is $m = a / 2^{e-10}$, a number in $[1024, 2048)$; `round()` of a `Fraction`
rounds ties to even. If $m$ rounds up to 2048, bump the exponent. If $e < -14$ the result is
subnormal: $m = a / 2^{-24}$, rounded, and the pattern is just $m$ (a rounded-up 1024 is
then automatically the smallest normal).
:::

:::solution
```python
from fractions import Fraction
import math

def to_half_bits(x):
    sign = 0x8000 if math.copysign(1.0, x) < 0 else 0
    a = Fraction(abs(x))
    if a == 0:
        return sign
    e = math.frexp(abs(x))[1] - 1              # 2^e <= a < 2^(e+1)
    if e < -14:                                # subnormal range
        m = round(a / Fraction(2) ** -24)      # ties to even
        return sign | m                        # m == 1024 is the smallest normal: still right
    m = round(a / Fraction(2) ** (e - 10))     # in [1024, 2048]
    if m == 2048:                              # rounding carried into the next binade
        m, e = 1024, e + 1
    if e + 15 >= 31:                           # too big: infinity
        return sign | 0x7C00
    return sign | ((e + 15) << 10) | (m - 1024)
```
The fraction field holds the significand in units of its last place, $2^{e-10}$, minus the
hidden 1 (1024 in those units). Dividing exactly with `Fraction` and rounding once is the
definition of *correct rounding*, and Python's `round` on a `Fraction` breaks ties to the
even integer, which makes the last fraction bit 0. Rounding can carry all the way into the
exponent (1023.9 units becomes 1024 = next power of two), handled by the `m == 2048` case;
the same carry can push the largest exponent to 31, which is infinity. In the subnormal
range every value is a multiple of $2^{-24}$, so the pattern is simply that multiple.
:::
:::

:::exercise [hard] Kahan summation
Write `kahan_sum(xs)` using **Kahan's compensated summation**: alongside the running `total`,
keep a correction `c` holding the low-order bits lost so far. For each `x`: let
`y = x - c`, `t = total + y`, then `c = (t - total) - y` (the part of `y` that did not make it
into `t`), and `total = t`. Do not call `sum` or `math.fsum`.

```python starter
def kahan_sum(xs):
    pass
```

```python tests
import math, random
def naive(xs):
    t = 0.0
    for x in xs:
        t += x
    return t
xs = [1.0] + [1e-16] * 10_000
assert naive(xs) == 1.0, "the naive loop absorbs every 1e-16"
assert abs(kahan_sum(xs) - math.fsum(xs)) < 1e-15
assert kahan_sum([0.1] * 10) == 1.0
random.seed(3)
data = [random.uniform(0, 1) * 10**random.randint(-8, 8) for _ in range(20_000)]
exact = math.fsum(data)
assert abs(kahan_sum(data) - exact) <= abs(naive(data) - exact)
assert abs(kahan_sum(data) - exact) <= 4 * math.ulp(exact)
```

:::hint
Trace one step with `total = 1.0`, `x = 1e-16`, `c = 0`: `t` becomes 1.0, so `t - total`
is 0 and `c` becomes `-1e-16`. On the next step `y = x - c` adds the lost amount back in.
Once enough has built up to change `t`, the algebra moves it out of `c`.
:::

:::solution
```python
def kahan_sum(xs):
    total = 0.0
    c = 0.0
    for x in xs:
        y = x - c            # add back what was lost last time
        t = total + y        # big + small: low bits of y may be lost here
        c = (t - total) - y  # (what was actually added) - (what we meant to add)
        total = t
    return total
```
`t - total` is computed exactly (two nearby floats subtract without error), so it is precisely
the amount that made it into the total. Subtracting `y` leaves minus the amount that was
rounded away, which the next step adds back. The error of Kahan's method is bounded by about
$2u$ times the sum of the absolute values, independent of the number of terms, whereas a naive
loop's error bound grows in proportion to the number of terms. William Kahan, who devised it,
was also the principal architect of IEEE 754 and received the Turing Award in 1989 for that
work. Python 3.12's built-in `sum` uses a close relative, Neumaier's variant.
:::
:::

:::summary
- A floating-point number is $(-1)^s \times 1.f \times 2^e$. IEEE 754 stores the sign, a **biased exponent** and the **fraction**; the leading 1 is hidden. binary64 is 1 + 11 + 52 bits, binary32 1 + 8 + 23.
- Exponent all zeros means **zero** or **subnormal** ($0.f \times 2^{1-\text{bias}}$); all ones means **infinity** or **NaN**. NaN is unequal to itself.
- Floats are spaced one **ulp** apart, a gap that doubles at each power of two. **Machine epsilon** is $2^{-52}$ for binary64; every integer up to $2^{53}$ is exact.
- Each operation is **correctly rounded** (round to nearest, ties to even), with relative error at most $u = \varepsilon/2$.
- `0.1`, `0.2` and `0.3` are not stored exactly, so `0.1 + 0.2 != 0.3`. Compare with `math.isclose`, not `==`.
- Beware **absorption** (big + small), **cancellation** (subtracting nearly equal values: rewrite the formula) and long sums (use `math.fsum` or Kahan summation).
- Use binary64 by default, smaller formats for memory-bound work such as machine learning, and integers or `Decimal` for money.
:::
