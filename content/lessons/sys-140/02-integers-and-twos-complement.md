---
title: "Integers and two's complement"
minutes: 60
objectives:
  - "Explain fixed-width unsigned arithmetic as arithmetic modulo $2^n$"
  - "Read and write negative numbers in two's complement, and say why it beat sign-magnitude and ones' complement"
  - "Negate and subtract using only inversion and addition"
  - "Detect unsigned carry and signed overflow, and explain real bugs they caused"
  - "Sign-extend, truncate and shift signed values, and predict how languages round division"
---

Type `2**31 + 1` into Python and you get `2147483649`, as you would expect. Do the same
sum with 32-bit integers in C, Java or numpy and you get `-2147483647`: a large positive
number plus one has become a large *negative* number. Python is not innocent either: it
says `~5` is `-6`, and `-7 // 2` is `-4` while C says `-3`. None of this is a bug in the
language. It all follows from one idea, **two's complement**, the way essentially every
processor made since the 1970s stores negative whole numbers. On 4 June 1996 the first
Ariane 5 rocket destroyed itself about forty seconds after launch because a velocity value
did not fit in a 16-bit signed integer. By the end of this lesson you will know exactly
what that means.

## Fixed-width integers count round a circle

Hardware integers have a fixed number of bits, $n$: 8, 16, 32 or 64. Read as an
**unsigned** integer, an $n$-bit pattern means the ordinary binary value from lesson 1, so
the range is $0$ to $2^n - 1$. When a result needs more bits, the extra high bits are
simply lost. Keeping only the low $n$ bits of a number is the same as taking its remainder
modulo $2^n$, so

> **Unsigned $n$-bit arithmetic is arithmetic modulo $2^n$.**

Picture the values on a clock face with $2^n$ positions. Adding 1 moves one step clockwise;
from the top value, $2^n - 1$, the next step lands on 0. This wrap-around is called
**overflow** (or *wrap*).

```text
                 0000 (0)
       1111 (15)          0001 (1)
   1110 (14)                  0010 (2)
  1101 (13)    a 4-bit wheel:   0011 (3)
  1100 (12)    16 positions,    0100 (4)
  1011 (11)    +1 = one step    0101 (5)
   1010 (10)   clockwise      0110 (6)
       1001 (9)           0111 (7)
                 1000 (8)
         15 + 1 wraps round to 0
```

Python's own integers never overflow (they grow as big as memory allows), so to imitate
hardware you keep the low $n$ bits yourself with a mask. numpy's fixed-width types do the
wrapping for you, as C does:

```python run
import numpy as np

def wrap(x, bits):
    return x & ((1 << bits) - 1)          # keep only the low `bits` bits

print(wrap(255 + 1, 8), wrap(200 + 100, 8), wrap(3 - 5, 8))
a = np.array([255, 200, 3], dtype=np.uint8)
print(a + np.array([1, 100, 0], dtype=np.uint8))       # wraps like hardware
print(a[2:] - np.array([5], dtype=np.uint8))           # 3 - 5 in uint8
```

Look at the last line: in 8 bits, $3 - 5$ is 254. On the wheel, going back 5 steps from 3
passes 0 and lands on 254. And $254 + 2 = 256 \equiv 0$, so 254 behaves exactly like
$-2$ in every sum. That observation is the whole of two's complement.

## Three ways to store a negative number

Engineers have tried three schemes for signed integers. Here are all 16 patterns of 4 bits
under each:

| Pattern | Unsigned | Sign-magnitude | Ones' complement | Two's complement |
|---|---:|---:|---:|---:|
| `0000` | 0 | +0 | +0 | 0 |
| `0001` | 1 | 1 | 1 | 1 |
| `0010` | 2 | 2 | 2 | 2 |
| `0011` | 3 | 3 | 3 | 3 |
| `0100` | 4 | 4 | 4 | 4 |
| `0101` | 5 | 5 | 5 | 5 |
| `0110` | 6 | 6 | 6 | 6 |
| `0111` | 7 | 7 | 7 | 7 |
| `1000` | 8 | −0 | −7 | **−8** |
| `1001` | 9 | −1 | −6 | −7 |
| `1010` | 10 | −2 | −5 | −6 |
| `1011` | 11 | −3 | −4 | −5 |
| `1100` | 12 | −4 | −3 | −4 |
| `1101` | 13 | −5 | −2 | −3 |
| `1110` | 14 | −6 | −1 | −2 |
| `1111` | 15 | −7 | −0 | −1 |

* **Sign-magnitude** uses the top bit as a minus sign and the rest as the size. It is how
  we write numbers on paper, but it has two zeros, and adding a negative number needs
  different circuitry from adding a positive one.
* **Ones' complement** negates a number by flipping every bit. Still two zeros, and an
  addition needs an extra "end-around carry" step. (It survives in one famous place, the
  Internet checksum, which you will compute in an exercise.)
* **Two's complement** gives the top bit a *negative* weight. It has one zero, and signed
  addition is exactly unsigned addition: the same circuit, the same bits.

:::definition Two's complement
An $n$-bit pattern $b_{n-1} b_{n-2} \dots b_0$ in **two's complement** has the value

$$-b_{n-1}\,2^{n-1} + \sum_{i=0}^{n-2} b_i\, 2^i.$$

Equivalently: read it as unsigned, and if the result is $2^{n-1}$ or more, subtract $2^n$.
The range is $-2^{n-1}$ to $2^{n-1} - 1$. The top bit is called the **sign bit**: it is 1
exactly for negative values.
:::

Both readings say the same thing. In 8 bits the top bit is worth $-128$ instead of $+128$,
a difference of 256, so every pattern with the top bit set is worth 256 less than its
unsigned reading. On the wheel, the right half keeps its values and the left half is
relabelled $-8$ to $-1$ (in 4 bits): the numbers just past 0 going anticlockwise are the
negatives, which is exactly where "going back from 0" should lead.

```python run
def to_signed(pattern, bits):
    """Read an n-bit pattern as two's complement."""
    if pattern >= 1 << (bits - 1):        # sign bit set
        return pattern - (1 << bits)
    return pattern

def to_pattern(value, bits):
    """The n-bit pattern of a signed value: just wrap it."""
    return value & ((1 << bits) - 1)

for v in (5, -1, -20, -128, 127):
    p = to_pattern(v, 8)
    print(f"{v:>5} -> {p:08b} (unsigned {p:>3}) -> back to {to_signed(p, 8)}")
```

Notice how simple `to_pattern` is: to store $-20$ in 8 bits you take $-20 \bmod 256 = 236$.
Python's `&` on a negative number behaves as if the number had infinitely many 1s on the
left, so `-20 & 0xFF` gives the right 8 bits directly.

:::example Decoding a byte from a sensor
**Problem.** A temperature sensor sends the byte `0xEC`, documented as "signed 8-bit,
degrees Celsius". What is the temperature?

**Plan.** Write the byte in binary, then apply the definition two ways to check.

**Solution.**

1. `0xEC` is `1110 1100`. The sign bit is 1, so the value is negative.
2. *Weights:* $-128 + 64 + 32 + 8 + 4 = -20$.
3. *Subtract $2^n$:* unsigned value $14 \times 16 + 12 = 236$; $236 - 256 = -20$.
4. *Invert and add one* (next section): flipping `11101100` gives `00010011` = 19, plus 1 is
   20, so the original was $-20$.

```python run
import struct
raw = bytes([0xEC])
print(struct.unpack("b", raw)[0])          # 'b' = signed char
print(int.from_bytes(raw, "big", signed=True))
print(struct.unpack("B", raw)[0])          # 'B' = unsigned char: the other reading
```

**Check.** All three methods and Python's own decoders agree: $-20\,^\circ$C. If you had
read it as unsigned you would report 236 °C, a fire.
:::

## Negation and subtraction for free

In two's complement, **to negate a number, invert every bit and add one.** Why? Inverting
every bit of $x$ gives $\bar{x}$, and $x + \bar{x}$ is all ones, which is $2^n - 1$. So

$$\bar{x} + 1 = 2^n - x \equiv -x \pmod{2^n}.$$

That is the reason for the name: $-x$ is stored as the complement of $x$ with respect to
$2^n$, "two to the $n$". Subtraction then needs no new circuit at all:

$$a - b = a + (-b) = a + \bar{b} + 1.$$

A processor subtracts by inverting $b$ on its way into the ordinary adder and feeding a 1
into the adder's carry input. You will build exactly this circuit in lesson 5.

Python's `~` operator is bitwise NOT. Since a Python integer acts as if it had infinitely
many sign bits, `~x` is $-x - 1$ for every `x`. That explains `~5 == -6`, and it is why
lesson 1 used `0xFFFFFFFF ^ mask` instead of `~mask` to flip 32 bits.

```python run
bits = 8
M = (1 << bits) - 1
for x in (5, 20, 1, 0, 127, 128):
    neg = ((x ^ M) + 1) & M               # invert all 8 bits, add one, wrap
    print(f"x={x:>3} {x:08b}  invert {x ^ M:08b}  +1 -> {neg:08b} = {neg - 256 if neg & 128 else neg}")
print("~5 in Python:", ~5)
a, b = 13, 100
print("13 - 100 via adder:", ((a + (b ^ M) + 1) & M), "pattern; as signed:",
      ((a + (b ^ M) + 1) & M) - 256)
```

Two rows deserve a second look. Negating 0 gives 0 (the carry out of the top is
discarded), so there is only one zero. Negating 128, the pattern `10000000`, which as a
signed byte is $-128$, gives `10000000` again: **the most negative number is its own
negative.** The range is lopsided, $-128$ to $127$, because zero takes one of the
non-negative slots. So `abs(INT_MIN)` overflows in C, and in numpy:

```python run
import numpy as np
x = np.array([-128, -127, 0, 127], dtype=np.int8)
print(-x)                                  # -(-128) is still -128 in 8 bits
print(np.abs(x))
```

## Overflow: carry is not the same as overflow

An adder for $n$-bit patterns produces $n$ result bits and one extra **carry out** of the
top. The same addition can be read as unsigned or as signed, and each reading has its own
way of going wrong:

* **Unsigned overflow** happens when the true sum is $2^n$ or more. That is exactly when
  the carry out is 1. Processors record it in a **carry flag** (C).
* **Signed overflow** happens when the true sum is outside $-2^{n-1}..2^{n-1}-1$. That can
  only happen when both operands have the **same sign** and the result's sign differs:
  two positives giving a "negative", or two negatives giving a "non-negative". Processors
  record it in an **overflow flag** (V).

Adding numbers of opposite signs can never overflow, because the result lies between them.

| 8-bit sum | Patterns | Result | Unsigned reading | Signed reading | C | V |
|---|---|---|---|---|---|---|
| 100 + 50 | `01100100 + 00110010` | `10010110` | 150, fine | −106, **wrong** | 0 | 1 |
| 200 + 100 | `11001000 + 01100100` | `00101100` | 44, **wrong** | −56 + 100 = 44, fine | 1 | 0 |
| −1 + −1 | `11111111 + 11111111` | `11111110` | 254, **wrong** | −2, fine | 1 | 0 |
| −128 + −1 | `10000000 + 11111111` | `01111111` | 127, **wrong** | 127, **wrong** | 1 | 1 |

The adder does not know which reading you intend. It sets both flags, and the program
(or the compiler, which knows the types) looks at the one that matters.

```python run
def add_flags(a, b, bits=8):
    """Add two n-bit patterns; return (result, carry, overflow)."""
    M = (1 << bits) - 1
    total = a + b
    result = total & M
    carry = total >> bits                          # 1 if the sum needed n+1 bits
    sign = 1 << (bits - 1)
    overflow = int((a & sign) == (b & sign) and (result & sign) != (a & sign))
    return result, carry, overflow

for a, b in ((100, 50), (200, 100), (0xFF, 0xFF), (0x80, 0xFF), (5, 0xFE)):
    r, c, v = add_flags(a, b)
    print(f"{a:08b} + {b:08b} = {r:08b}  C={c} V={v}")
```

:::example The binary search bug that hid for nine years
**Problem.** A textbook binary search computes the midpoint as `mid = (low + high) / 2`
with 32-bit signed integers. In 2006 Joshua Bloch reported that the binary search in
Java's standard library, which used this line, failed on very large arrays. Why, and what
is the fix?

**Plan.** Find when `low + high` exceeds the largest 32-bit signed value,
$2^{31} - 1 = 2{,}147{,}483{,}647$, and simulate the wrap.

**Solution.**

1. `low` and `high` are valid indices, so each is below the array length. Their sum can
   still exceed $2^{31} - 1$ once the array has more than about $2^{30}$ (roughly a billion)
   elements.
2. Then the sum wraps to a negative number, the "midpoint" is negative, and indexing the
   array fails.
3. The fix is to compute the distance first, which never overflows:
   `mid = low + (high - low) / 2`.

```python run
import numpy as np
low = np.array([1_500_000_000], dtype=np.int32)
high = np.array([1_600_000_000], dtype=np.int32)
print("naive mid:", (low + high) // 2)            # wraps negative
print("safe mid: ", low + (high - low) // 2)
print("true mid: ", (1_500_000_000 + 1_600_000_000) // 2)
```

**Check.** $1.5 \times 10^9 + 1.6 \times 10^9 = 3.1 \times 10^9 > 2^{31}$, so the 32-bit sum
wraps to $3.1 \times 10^9 - 2^{32} \approx -1.19 \times 10^9$, and half of it is the negative
"midpoint" printed. The safe form gives 1,550,000,000, the true midpoint. The bug survived
for years because nobody tested arrays that large; it was in many textbooks too.
:::

The Ariane 5 failure had the same root. Flight software reused from Ariane 4 converted a
64-bit floating-point value related to horizontal velocity into a 16-bit signed integer,
whose largest value is 32,767. Ariane 5 flew faster than Ariane 4 ever had, the value did
not fit, the conversion raised an error that was not handled, and both inertial reference
computers shut down.

## Changing width, shifting and dividing

**Sign extension.** To widen a signed value from $n$ to $m$ bits without changing it,
copy the sign bit into all the new high positions. $-20$ in 8 bits is `11101100`; in 16
bits it is `11111111 11101100`. Padding with zeros instead (**zero extension**) is right
for unsigned values but would turn $-20$ into $236$.

**Truncation** goes the other way: keep the low $m$ bits. The value survives only if it
fits; otherwise you get the wrapped value, as in the Ariane conversion.

**Shifts.** A left shift by $k$ multiplies by $2^k$ (modulo $2^n$) for signed and unsigned
values alike. Right shifts come in two kinds:

* a **logical** right shift fills the vacated top bits with 0, which divides an unsigned
  value by $2^k$;
* an **arithmetic** right shift fills them with copies of the sign bit, which divides a
  signed value by $2^k$, rounding **down** (towards $-\infty$).

In C, `>>` on unsigned types is logical; on signed types it is arithmetic on every common
compiler. Java has both: `>>` and `>>>`. Python's `>>` on its unbounded integers is always
arithmetic, so `-7 >> 1` is `-4`.

**Division.** Integer division must round somehow when the answer is not whole. Python's
`//` rounds towards $-\infty$ (**floor division**), consistent with `>>`, and its `%` takes
the sign of the divisor. C (since C99), C++, Java and Rust round towards zero
(**truncation**), and their `%` takes the sign of the dividend. Both obey the same law,
$a = q \cdot b + r$; they just choose a different $q$ when $a$ and $b$ have opposite signs.

| | `-7 / 2` | `-7 % 2` | `7 / -2` | `7 % -2` |
|---|---:|---:|---:|---:|
| Python (`//`, `%`): floor | −4 | 1 | −4 | −1 |
| C, Java, Rust: truncate | −3 | −1 | −3 | 1 |

```python run
def sign_extend(pattern, from_bits, to_bits):
    sign = 1 << (from_bits - 1)
    if pattern & sign:
        pattern |= ((1 << to_bits) - 1) ^ ((1 << from_bits) - 1)   # set the new high bits
    return pattern

p = -20 & 0xFF
print(f"8-bit  {p:08b}")
print(f"16-bit {sign_extend(p, 8, 16):016b}  (sign-extended)")
print(f"16-bit {p:016b}  (zero-extended, now means {p})")
print("Python:", -7 // 2, -7 % 2, "   C-style:", int(-7 / 2), -7 - int(-7 / 2) * 2)
```

:::warning Common mistakes
1. **Reading a signed byte as unsigned, or the other way round.** The bits do not say which
   they are. `0xEC` is 236 or −20 depending on the type you chose. Bugs appear when one
   part of a program writes signed and another reads unsigned.
2. **Thinking the carry flag means signed overflow.** $-1 + -1$ sets the carry but is a
   perfectly correct signed sum. Signed overflow is the V rule: same-sign inputs,
   different-sign result.
3. **Forgetting that the range is lopsided.** $-(-128)$ does not fit in 8 bits, and neither
   does `abs` of the most negative value. Code that negates "to make it positive" breaks on
   exactly one input.
4. **Using `~x` in Python to flip "all the bits".** A Python integer has no fixed width, so
   `~x` is $-x - 1$. To flip $n$ bits use `x ^ ((1 << n) - 1)`.
5. **Zero-extending a signed value.** Widening $-20$ with zeros gives 236. Widen signed
   values with sign extension.
6. **Porting division between languages.** `-7 // 2` in Python is not `-7 / 2` in C. Code
   that computes indices or "round down" with negative numbers can silently change meaning.
:::

:::quiz Quick check
- q: "What is the 8-bit two's complement value of the pattern `11111011`?"
  options: ["`-5`", "`251`", "`-123`", "`-4`"]
  answer: A
  solution: |
    1. The sign bit is 1, so the value is negative.
    2. As unsigned the pattern is 251; subtract 256 to get **−5**.
    3. Check by negating: invert to `00000100` = 4, add 1: 5. So the original is −5.
    4. B is the unsigned reading; C is the sign-magnitude reading (sign 1, magnitude 123); D forgets the "+1" (it is the ones' complement reading).
- q: "In 8-bit arithmetic, which sums set the signed overflow flag V? Select all that apply."
  type: multi
  options: ["`100 + 50`", "`-100 + -50`", "`100 + -50`", "`-1 + -1`"]
  answer: [A, B]
  solution: |
    1. The signed range is −128 to 127, and overflow is possible only when both inputs have the same sign.
    2. A: 150 > 127, two positives give a negative pattern: overflow.
    3. B: −150 < −128, two negatives give a non-negative pattern: overflow.
    4. C: opposite signs, result 50, never overflows.
    5. D: −2 is in range; this sets the carry flag (unsigned 255 + 255) but not V. So **A and B**.
- q: "Which is the 16-bit sign extension of the 8-bit pattern `10010110`?"
  options: ["`1111111110010110`", "`0000000010010110`", "`1001011000000000`", "`1001011010010110`"]
  answer: A
  solution: |
    1. The sign bit of `10010110` is 1, so the value (−106) is negative.
    2. Sign extension copies the sign bit into the 8 new high bits: `11111111 10010110`. That is **A**.
    3. B is zero extension, which would change the value to +150. C is a left shift by 8, which multiplies by 256. D just repeats the byte.
- q: "What does Python print for `print(-9 // 4, -9 % 4)`?"
  options: ["`-3 3`", "`-2 -1`", "`-2 1`", "`-3 -3`"]
  answer: A
  solution: |
    1. `//` is floor division: −9 / 4 = −2.25, rounded towards −∞ is **−3**.
    2. `%` satisfies a = q·b + r: −9 = (−3)(4) + r, so r = 3. The remainder has the sign of the divisor, 4.
    3. So **A**. B is C's truncating answer; C and D mix the two conventions and break the law a = q·b + r.
:::

## Exercises

:::exercise [easy] Read a signed pattern
Write `to_signed(pattern, bits)` that returns the two's complement value of an unsigned
`bits`-bit pattern (an integer from 0 to $2^{bits} - 1$).

```python starter
def to_signed(pattern, bits):
    pass
```

```python tests
assert to_signed(0b11111011, 8) == -5
assert to_signed(0x7F, 8) == 127
assert to_signed(0x80, 8) == -128
assert to_signed(0, 8) == 0
assert to_signed(0xFFFF, 16) == -1
assert to_signed(0b1000, 4) == -8
assert to_signed(0x7FFFFFFF, 32) == 2**31 - 1
```

:::solution
```python
def to_signed(pattern, bits):
    if pattern & (1 << (bits - 1)):
        return pattern - (1 << bits)
    return pattern
```
The sign bit has weight $-2^{n-1}$ instead of $+2^{n-1}$, a difference of $2^n$. So when it
is set, the signed value is the unsigned value minus $2^n$; otherwise the two readings agree.
:::
:::

:::exercise [easy] Write a signed value as bits
Write `to_bits(value, bits)` that returns the two's complement pattern of `value` as a
string of exactly `bits` characters. Raise `ValueError` if the value does not fit in the
signed range.

```python starter
def to_bits(value, bits):
    pass
```

```python tests
assert to_bits(-20, 8) == "11101100"
assert to_bits(5, 8) == "00000101"
assert to_bits(-1, 4) == "1111"
assert to_bits(-8, 4) == "1000"
assert to_bits(7, 4) == "0111"
for bad in (8, -9):
    try:
        to_bits(bad, 4)
        assert False, f"{bad} does not fit in 4 signed bits"
    except ValueError:
        pass
```

:::solution
```python
def to_bits(value, bits):
    lo, hi = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    if not lo <= value <= hi:
        raise ValueError(f"{value} is outside {lo}..{hi}")
    return format(value & ((1 << bits) - 1), f"0{bits}b")
```
Storing a value in $n$ bits is reducing it modulo $2^n$, which `& mask` does (Python treats
negative numbers as having infinitely many leading 1s, so the mask picks out exactly the
right low bits). The range check comes first, because wrapping would otherwise hide the
error, which is precisely the Ariane 5 failure.
:::
:::

:::exercise [medium] An adder with flags
Write `add_flags(a, b, bits)` for two unsigned patterns `a`, `b` of width `bits`. Return a
tuple `(result, c, v)`: the wrapped `bits`-bit result, the carry flag (1 when the unsigned
sum does not fit) and the overflow flag (1 when the signed sum does not fit). Then use it to
write `sub_flags(a, b, bits)`, which computes `a - b` as `a + (~b) + 1` within `bits` bits
and returns the same triple, where `v` is signed overflow of the subtraction.

```python starter
def add_flags(a, b, bits=8):
    pass

def sub_flags(a, b, bits=8):
    pass
```

```python tests
assert add_flags(100, 50) == (150, 0, 1)
assert add_flags(200, 100) == (44, 1, 0)
assert add_flags(0xFF, 0xFF) == (0xFE, 1, 0)
assert add_flags(0x80, 0xFF) == (0x7F, 1, 1)
assert add_flags(0x7, 0x1, 4) == (0x8, 0, 1)
assert sub_flags(5, 3) == (2, 1, 0), "no borrow means carry = 1 in this scheme"
assert sub_flags(3, 5)[0] == 0xFE
assert sub_flags(0x80, 1)[2] == 1, "-128 - 1 overflows"
assert sub_flags(0, 0x80)[2] == 1, "0 - (-128) overflows"
# exhaustive check of V against the definition for 4 bits
for a in range(16):
    for b in range(16):
        sa = a - 16 if a & 8 else a
        sb = b - 16 if b & 8 else b
        assert add_flags(a, b, 4)[2] == int(not -8 <= sa + sb <= 7)
        assert sub_flags(a, b, 4)[2] == int(not -8 <= sa - sb <= 7)
```

:::hint
For subtraction, invert `b` within `bits` bits (`b ^ mask`) and add 1, but add all three
numbers in one go (`a + nb + 1`) so the carry is computed from the full sum. For the V
flag, compare sign bits of the two numbers actually fed to the adder.
:::

:::solution
```python
def add3(a, b, cin, bits):
    M = (1 << bits) - 1
    total = a + b + cin
    result = total & M
    s = 1 << (bits - 1)
    v = int((a & s) == (b & s) and (result & s) != (a & s))
    return result, total >> bits, v

def add_flags(a, b, bits=8):
    return add3(a, b, 0, bits)

def sub_flags(a, b, bits=8):
    M = (1 << bits) - 1
    return add3(a, b ^ M, 1, bits)
```
The carry is whatever spills past bit $n-1$, so `total >> bits`. Signed overflow happens only
when the two adder inputs have the same sign bit and the result's sign bit differs. For
subtraction the adder's inputs are `a` and `~b`, so the same rule applied to those inputs is
correct, including the tricky case `0 - (-128)`, where `~b` is `0x7F` and the carry-in
pushes the sum past 127. On ARM and most processors the carry after subtraction means
"no borrow", which is why `5 - 3` reports `c = 1`. (x86 inverts it into a borrow flag.)
:::
:::

:::exercise [medium] Sign extension
Write `sign_extend(pattern, from_bits, to_bits)` returning the `to_bits`-bit pattern with
the same signed value as the `from_bits`-bit `pattern`. Use bit operations only (no
`if value < 0` on a converted number). Bonus thought: there is a famous two-operation trick,
`((p ^ s) - s) & mask` with `s = 1 << (from_bits - 1)`; check that it works.

```python starter
def sign_extend(pattern, from_bits, to_bits):
    pass
```

```python tests
assert sign_extend(0b11101100, 8, 16) == 0b1111111111101100
assert sign_extend(0b01101100, 8, 16) == 0b0000000001101100
assert sign_extend(0b1000, 4, 8) == 0b11111000
assert sign_extend(0b1, 1, 4) == 0b1111, "a 1-bit signed field holds 0 or -1"
for p in range(256):
    v = p - 256 if p & 128 else p
    assert sign_extend(p, 8, 32) == v & 0xFFFFFFFF
```

:::hint
If the sign bit is set, OR in a block of ones covering bits `from_bits` to `to_bits - 1`.
That block is `((1 << to_bits) - 1) ^ ((1 << from_bits) - 1)`.
:::

:::solution
```python
def sign_extend(pattern, from_bits, to_bits):
    s = 1 << (from_bits - 1)
    mask = (1 << to_bits) - 1
    return ((pattern ^ s) - s) & mask
```
XOR with `s` flips the sign bit, turning the signed range $-2^{n-1}..2^{n-1}-1$ into the
unsigned range $0..2^n-1$ shifted by $2^{n-1}$; subtracting `s` shifts it back, now as a
true Python integer with the right sign. Masking to `to_bits` bits then writes that value in
the wider width. Check by cases: if the sign bit was 0, XOR adds `s` and the subtraction
removes it; if it was 1, XOR removes `s` (value $p - s$) and subtracting `s` gives
$p - 2^n$, the signed value. The OR-a-block method from the hint is equally correct and
mirrors what hardware does: wire the sign bit to every new high bit.
:::
:::

:::exercise [hard] C-style division
C, Java and Rust divide integers rounding towards zero. Write `c_div(a, b)` and `c_mod(a, b)`
that reproduce that behaviour for any integers with `b != 0`, using Python's `//` and `%`
(not floats: `int(a / b)` loses precision for huge numbers). They must satisfy
`a == c_div(a, b) * b + c_mod(a, b)`, and `c_mod` must have the sign of `a` (or be 0).

```python starter
def c_div(a, b):
    pass

def c_mod(a, b):
    pass
```

```python tests
assert (c_div(-7, 2), c_mod(-7, 2)) == (-3, -1)
assert (c_div(7, -2), c_mod(7, -2)) == (-3, 1)
assert (c_div(-7, -2), c_mod(-7, -2)) == (3, -1)
assert (c_div(7, 2), c_mod(7, 2)) == (3, 1)
assert c_div(-6, 3) == -2 and c_mod(-6, 3) == 0
big = 10**30 + 1
assert c_div(-big, 3) == -(big // 3), "must work beyond float precision"
for a in range(-20, 21):
    for b in (-7, -3, -1, 1, 2, 5):
        q, r = c_div(a, b), c_mod(a, b)
        assert a == q * b + r
        assert abs(r) < abs(b)
        assert r == 0 or (r > 0) == (a > 0)
```

:::hint
Divide the absolute values with `//` (no rounding difference for non-negative numbers),
then give the quotient the right sign: negative exactly when `a` and `b` have opposite
signs. Get the remainder from the law $r = a - qb$.
:::

:::solution
```python
def c_div(a, b):
    q = abs(a) // abs(b)
    return -q if (a < 0) != (b < 0) else q

def c_mod(a, b):
    return a - c_div(a, b) * b
```
For non-negative numbers, floor and truncation agree, so dividing the absolute values gives
the size of the truncated quotient. Its sign is negative exactly when the signs of `a` and
`b` differ. Defining the remainder through $a = qb + r$ guarantees the law holds, and since
$|q| = \lfloor |a|/|b| \rfloor$, the remainder is smaller than $|b|$ and points the same way
as `a`. Floor and truncation differ only when the exact quotient is negative and not whole,
which is exactly when Python and C disagree.
:::
:::

:::exercise [hard] The Internet checksum
Every IPv4 header carries a 16-bit checksum (RFC 1071) built with **ones' complement**
addition: add 16-bit words, and whenever a carry comes out of bit 15, add it back in at
bit 0 (the **end-around carry**). The checksum is the bitwise NOT (within 16 bits) of that
sum. Write `checksum(data)` for a `bytes` object: pair bytes into big-endian 16-bit words,
padding an odd final byte with a zero byte, and return the checksum as an integer.

```python starter
def checksum(data):
    pass
```

```python tests
assert checksum(bytes.fromhex("0001f203f4f5f6f7")) == 0x220D, "the RFC 1071 example"
assert checksum(b"") == 0xFFFF
assert checksum(bytes([0xFF, 0xFF])) == 0x0000
assert checksum(bytes([0x01])) == 0xFEFF, "odd length: pad with a zero byte"
hdr = bytes.fromhex("450000730000400040110000c0a80001c0a800c7")
c = checksum(hdr)
assert c == 0xB861, "a real IPv4 header with its checksum field zeroed"
fixed = hdr[:10] + c.to_bytes(2, "big") + hdr[12:]
assert checksum(fixed) == 0, "a header with a correct checksum sums to all ones"
```

:::hint
Keep a running sum; after each addition fold the carry back: `s = (s & 0xFFFF) + (s >> 16)`.
The word from bytes `hi, lo` is `(hi << 8) | lo`. The final answer is `s ^ 0xFFFF`.
:::

:::solution
```python
def checksum(data):
    if len(data) % 2:
        data = data + b"\x00"
    s = 0
    for i in range(0, len(data), 2):
        s += (data[i] << 8) | data[i + 1]
        s = (s & 0xFFFF) + (s >> 16)        # end-around carry
    return s ^ 0xFFFF
```
In ones' complement, $2^{16}$ is congruent to 1 (because all-ones is "minus zero"), so a
carry worth $2^{16}$ is added back as 1. Folding after every addition keeps the sum within 17
bits. A receiver adds every word *including* the checksum: the sum is then all ones, whose
complement is 0, so "checksum of the whole header is zero" means "no error detected". The
scheme was chosen because ones' complement addition gives the same answer on big- and
little-endian machines up to a byte swap, and is cheap in software.
:::
:::

:::summary
- An $n$-bit **unsigned** integer holds $0..2^n - 1$, and its arithmetic is arithmetic **modulo $2^n$**: results wrap round like an odometer.
- In **two's complement** the top bit has weight $-2^{n-1}$: range $-2^{n-1}..2^{n-1} - 1$, one zero, and the most negative value is its own negative.
- **Negate** by inverting every bit and adding 1; **subtract** with the same adder, $a - b = a + \bar b + 1$. Signed and unsigned addition are the same circuit.
- The **carry flag** signals unsigned overflow; the **overflow flag** signals signed overflow, which needs same-sign inputs and a different-sign result.
- Widen signed values by **sign extension**; narrowing **truncates** and may wrap. Arithmetic right shift divides signed values by $2^k$, rounding down.
- Python's `//` rounds towards $-\infty$ and its `~x` is $-x - 1$; C, Java and Rust divide rounding towards zero.
:::
