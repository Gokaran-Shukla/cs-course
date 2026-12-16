---
title: "Number systems"
minutes: 60
objectives:
  - "Explain positional notation in any base and evaluate a numeral with Horner's method"
  - "Convert whole numbers and fractions between decimal, binary, octal and hexadecimal, by hand and in Python"
  - "Use shifts and masks to pack and unpack fields inside a binary number"
  - "Explain why some decimal fractions, such as 0.1, have no finite binary form"
  - "Read bytes in memory in big-endian and little-endian order"
---

A network engineer writes `192.168.1.37/24`. A web designer writes `#1E90FF`. A Linux
administrator types `chmod 755`. A crash report says the program died at address
`0x7ffd5e3c`. Four different people, four different notations, and every one of them is
the same thing underneath: a whole number written so that its **bits** are easy to see.
In this lesson you will learn to move freely between decimal, binary, octal and
hexadecimal, to pull individual fields out of a number with two operators, and to see
why your computer cannot store the number 0.1 exactly. You met binary and hex briefly in
*How computers work*; now you will understand them well enough to build hardware with them.

## Positional notation in any base

The numeral `345` is a shorthand. Each digit is multiplied by a power of ten that depends
on its **position**, and the results are added:

$$345 = 3 \times 10^2 + 4 \times 10^1 + 5 \times 10^0.$$

Nothing about this is special to ten. Pick any whole number $b \ge 2$, called the
**base** or **radix**, and use the digits $0, 1, \dots, b-1$. A numeral with digits
$d_{n-1} d_{n-2} \dots d_1 d_0$ then means

$$\text{value} = \sum_{i=0}^{n-1} d_i \, b^{i}.$$

The rightmost digit $d_0$ is the **least significant digit**, because it is worth the
least; the leftmost is the **most significant**. In base 2 the digits are called **bits**,
and we speak of the **least significant bit** (LSB) and **most significant bit** (MSB).

The four bases that matter in computing are:

| Base | Name | Digits | Python literal | Python to text | Typical use |
|---:|---|---|---|---|---|
| 2 | binary | `0 1` | `0b101101` | `bin(45)` | what the hardware stores |
| 8 | octal | `0`–`7` | `0o55` | `oct(45)` | Unix file permissions |
| 10 | decimal | `0`–`9` | `45` | `str(45)` | people |
| 16 | hexadecimal | `0`–`9`, `A`–`F` | `0x2D` | `hex(45)` | memory addresses, colours, bytes |

Python's built-in `int(text, base)` reads a numeral in any base from 2 to 36 (it uses the
letters `A` to `Z` for digit values 10 to 35):

```python run
print(int("101101", 2), int("55", 8), int("2D", 16), int("1B", 36))
print(bin(45), oct(45), hex(45))
print(f"{45:b}  {45:o}  {45:x}  {45:X}  {45:08b}")   # format codes, no prefix
```

The last line shows **format codes**: `b`, `o`, `x` and `X` give binary, octal and
lower- or upper-case hex without the `0b`/`0o`/`0x` prefix, and `08b` pads to 8 binary
digits with leading zeros. You will use `08b` and friends constantly, because hardware
always works with a fixed number of bits.

### Evaluating a numeral fast: Horner's method

Summing $d_i b^i$ needs powers. There is a neater way. Rewrite $345$ as

$$345 = ((3) \times 10 + 4) \times 10 + 5.$$

Read the digits from left to right, keeping a running value: multiply by the base, add
the next digit. This is **Horner's method**, and it needs no powers at all, only one
multiplication and one addition per digit. It is how `int()` works inside.

```python run
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def from_base(text, base):
    value = 0
    for ch in text.upper():
        d = DIGITS.index(ch)
        if d >= base:
            raise ValueError(f"digit {ch!r} is not allowed in base {base}")
        value = value * base + d          # Horner: shift left one place, add the digit
        print(f"  read {ch}: value = {value}")
    return value

print(from_base("2D", 16))
print(from_base("101101", 2))
```

"Multiply by the base" means "shift every digit one place to the left". In binary,
multiplying by 2 appends a 0 on the right, just as multiplying by 10 does in decimal.
Hold on to that idea; it returns as the shift operator `<<`.

## Converting to a base: repeated division

To write a number $N$ in base $b$, run Horner's method backwards. The last digit $d_0$ is
the remainder when you divide $N$ by $b$, because every other term in the sum is a multiple
of $b$. Dividing by $b$ (and dropping the remainder) then shifts all the digits one place to
the right, so the next remainder is $d_1$, and so on until nothing is left. In Python the
two halves of each step are `N % b` and `N // b`, or both at once with `divmod(N, b)`.

```python run
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def to_base(n, base):
    if n == 0:
        return "0"
    out = ""
    while n > 0:
        n, d = divmod(n, base)
        out = DIGITS[d] + out         # each new digit goes on the LEFT
    return out

for b in (2, 8, 16, 36):
    print(b, to_base(2026, b))
print(int(to_base(2026, 7), 7))        # round trip through base 7
```

### How many digits does a number need?

With $n$ digits in base $b$ you can write $b^n$ different numerals, the values $0$ to
$b^n - 1$. So a number $N > 0$ needs $\lfloor \log_b N \rfloor + 1$ digits. In binary,
Python's `int.bit_length()` gives that count exactly (and avoids the rounding errors that
`math.log2` can suffer for huge numbers):

```python run
for n in (1, 255, 256, 1000, 2**63 - 1):
    print(f"{n:>20}  needs {n.bit_length():>2} bits")
```

Two consequences you should know by heart: 8 bits hold 0 to 255, and 32 bits hold 0 to
4,294,967,295 (about four billion). That is why the old Internet Protocol (IPv4), with
32-bit addresses, ran out of addresses: there are fewer than one per person on Earth.

## Octal and hex: binary in groups

Converting between binary and decimal takes arithmetic. Converting between binary and hex
takes none, because $16 = 2^4$: each hex digit stands for **exactly** four bits. Likewise
$8 = 2^3$, so each octal digit is exactly three bits. To convert, group the bits from the
**right**, padding the leftmost group with zeros:

```text
binary      1 0111 1110 1010        group in fours from the right
padded   0001 0111 1110 1010
hex         1    7    E    A     =  0x17EA

binary     1 011 111 101 010        group in threes from the right
padded   001 011 111 101 010
octal      1   3   7   5   2     =  0o13752
```

A group of four bits is called a **nibble** (half a byte), so a byte is always exactly two
hex digits. That is the whole reason hex is popular: `0xFF` is obviously "one byte, all
ones", whereas `255` hides it.

```python run
n = 0b1011111101010
print(hex(n), oct(n), n)
# hex digit by hex digit, showing the 4 bits behind each one
for ch in f"{n:X}":
    print(ch, format(int(ch, 16), "04b"))
```

:::example Reading Unix permissions in octal
**Problem.** `chmod 755 script.sh` sets a file's permissions. What does 755 mean, and what
is it in binary?

**Plan.** Unix stores nine permission bits: read, write, execute (`rwx`) for the owner, then
for the group, then for everyone else. Three bits per class is exactly one octal digit per
class, which is why permissions are written in octal.

**Solution.**

1. Split 755 into its octal digits: 7, 5, 5.
2. Each digit is three bits: 7 = `111`, 5 = `101`, 5 = `101`.
3. Read each group as `rwx`: `111` = `rwx`, `101` = `r-x`, `101` = `r-x`.
4. So the owner may read, write and execute; group and others may read and execute.

```python run
mode = 0o755
bits = f"{mode:09b}"
print(mode, bits)
letters = "".join(c if b == "1" else "-" for b, c in zip(bits, "rwxrwxrwx"))
print(letters)
```

**Check.** `ls -l` would show `-rwxr-xr-x` for this file, which matches. The decimal value,
493, means nothing to a person; the octal form tells you everything at a glance.
:::

## Fields inside a number: shifts and masks

Hardware constantly packs several small numbers into one bigger one: three colour channels
in a 24-bit colour, a 6-bit opcode and some register numbers in a 32-bit instruction, a
network part and a host part in an IP address. Two kinds of operator take these apart and
put them together.

A **shift** moves every bit left or right. `x << k` shifts left by $k$ places, filling with
zeros on the right; that is multiplication by $2^k$. `x >> k` shifts right, dropping the $k$
lowest bits; for non-negative `x` that is `x // 2**k`.

A **mask** is a number whose 1 bits mark the positions you care about. The **bitwise
operators** work on each bit position independently:

| Operator | Name | Bit rule | Typical use |
|---|---|---|---|
| `a & b` | AND | 1 only if both bits are 1 | keep only the masked bits (**clear** the others) |
| `a | b` | OR | 1 if either bit is 1 | **set** bits |
| `a ^ b` | XOR | 1 if the bits differ | **toggle** (flip) bits |
| `~a` | NOT | flips every bit | (careful in Python: see lesson 2) |

The two idioms you need are:

* **Extract** a field of `w` bits starting at bit `k`: `(x >> k) & ((1 << w) - 1)`.
  The shift brings the field down to bit 0; the mask `(1 << w) - 1` is `w` ones, and keeps
  only the field.
* **Insert** it: `x | (field << k)`, after clearing that slot if it might hold old bits.

```python run
colour = 0x1E90FF                      # "dodger blue": RR=1E, GG=90, BB=FF
r = (colour >> 16) & 0xFF
g = (colour >> 8) & 0xFF
b = colour & 0xFF
print("r, g, b =", r, g, b)

# pack it back together
packed = (r << 16) | (g << 8) | b
print(hex(packed), packed == colour)

# make it darker: halve each channel, using shifts on the channels
darker = ((r >> 1) << 16) | ((g >> 1) << 8) | (b >> 1)
print(f"#{darker:06X}")
```

:::example Is this machine on my network?
**Problem.** Your laptop has IP address `192.168.1.37` with the prefix `/24`. A printer has
address `192.168.1.200`. Are they on the same local network?

**Plan.** An IPv4 address is a 32-bit number written as four bytes in decimal. The prefix
`/24` says the top 24 bits are the **network part** and the remaining 8 bits name the host.
Two addresses are on the same network when their network parts are equal, that is, when
they agree after masking with 24 ones followed by 8 zeros.

**Solution.**

1. Turn each dotted address into one number with Horner's method in base 256.
2. Build the mask: 32 ones shifted so that only the top 24 survive,
   `(0xFFFFFFFF << (32 - 24)) & 0xFFFFFFFF`, which is `0xFFFFFF00`.
3. AND each address with the mask and compare.

```python run
def ip_to_int(text):
    value = 0
    for part in text.split("."):
        value = value * 256 + int(part)          # Horner in base 256
    return value

def int_to_ip(n):
    return ".".join(str((n >> shift) & 0xFF) for shift in (24, 16, 8, 0))

prefix = 24
mask = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
laptop, printer = ip_to_int("192.168.1.37"), ip_to_int("192.168.1.200")
print(f"mask    {mask:032b}  {int_to_ip(mask)}")
print(f"laptop  {laptop:032b}")
print(f"printer {printer:032b}")
print("network:", int_to_ip(laptop & mask), int_to_ip(printer & mask))
print("same network?", laptop & mask == printer & mask)
```

**Check.** The first three bytes, 192, 168 and 1, are equal, and with `/24` those are
exactly the network part. So yes: same network. With `/26` they would not be, because
37 is in the block 0 to 63 and 200 is in 192 to 255; change `prefix` to 26 and run it.
:::

## Fractions in another base

Positional notation continues to the right of the point with negative powers:

$$0.101_2 = 1 \times 2^{-1} + 0 \times 2^{-2} + 1 \times 2^{-3} = 0.5 + 0.125 = 0.625.$$

To convert a fraction $0 \le f < 1$ *to* base $b$, run the division method in reverse:
**multiply** by $b$. The whole-number part of $f \times b$ is the first digit after the
point; keep the fractional part and repeat.

```text
0.625 × 2 = 1.25   → digit 1, keep 0.25
0.25  × 2 = 0.5    → digit 0, keep 0.5
0.5   × 2 = 1.0    → digit 1, keep 0      stop: 0.625 = 0.101 in binary
```

Now try 0.1:

```text
0.1 × 2 = 0.2  → 0        0.6 × 2 = 1.2  → 1
0.2 × 2 = 0.4  → 0        0.2 × 2 = 0.4  → 0    ← 0.2 again!
0.4 × 2 = 0.8  → 0        ...
0.8 × 2 = 1.6  → 1
```

The remainder 0.2 has come back, so the digits from then on repeat for ever:
$0.1_{10} = 0.0\overline{0011}_2 = 0.000110011001100\ldots_2$. No finite number of bits can
store one tenth exactly. This is not a flaw of computers; it is arithmetic. In decimal,
$1/3 = 0.333\ldots$ never ends because 3 does not divide any power of 10. In binary, a
fraction $p/q$ in lowest terms ends only when $q$ is a power of 2, and $10 = 2 \times 5$
contains a 5. Lesson 3 shows the visible result: `0.1 + 0.2 == 0.3` is `False`.

To do the conversion without any rounding errors of its own, the code below uses Python's
`Fraction` type, which stores exact rationals. It also remembers each remainder it has seen,
so it can detect the moment the digits start repeating.

```python run
from fractions import Fraction

def frac_digits(f, base=2, max_digits=40):
    f = Fraction(f)
    digits, seen = [], {}
    while f != 0 and f not in seen and len(digits) < max_digits:
        seen[f] = len(digits)            # remember where this remainder first appeared
        f *= base
        d = int(f)                       # whole part is the next digit
        digits.append(str(d))
        f -= d
    if f == 0:
        return "0." + "".join(digits)
    start = seen.get(f)
    if start is None:
        return "0." + "".join(digits) + "..."
    return "0." + "".join(digits[:start]) + "(" + "".join(digits[start:]) + ")"

print(frac_digits(Fraction(5, 8)))       # 0.625
print(frac_digits(Fraction(1, 10)))      # 0.1
print(frac_digits(Fraction(1, 3)))
print(frac_digits(Fraction(1, 10), 16))  # one tenth in hex
```

The brackets mark the repeating block: one tenth is `0.0(0011)` in binary and `0.1(9)` in
hex, that is $0.1999\ldots_{16}$.

## Bytes in memory: endianness

Memory is a long row of bytes, each with its own **address**. A 32-bit number occupies four
consecutive bytes, which raises a question that has no "right" answer: which byte goes at
the lowest address?

* **Big-endian**: the most significant byte first, as we write numbers. Used by network
  protocols ("network byte order").
* **Little-endian**: the least significant byte first. Used by x86 and by default on ARM and
  RISC-V, so it is what your laptop and phone do.

The names come from *Gulliver's Travels*, where two nations go to war over which end of a
boiled egg to crack. Python's `int.to_bytes` and `int.from_bytes` take the order as an
argument, and `struct` packs numbers exactly as C would lay them out:

```python run
import struct

n = 2026                                   # 0x000007EA
print(n.to_bytes(4, "big").hex(" "))       # 00 00 07 ea
print(n.to_bytes(4, "little").hex(" "))    # ea 07 00 00
print(struct.pack("<I", n).hex(" "), struct.pack(">I", n).hex(" "))
# reading little-endian bytes with the wrong order gives nonsense
data = bytes([0xEA, 0x07, 0x00, 0x00])
print(int.from_bytes(data, "little"), int.from_bytes(data, "big"))
```

Endianness only affects how *bytes* are ordered in memory or in a file. The bits inside a
byte, and the value of a number in a register, are the same on every machine. It matters
when you read a file format or a network packet byte by byte: get it wrong and 2026 reads
as 3,926,327,296.

:::warning Common mistakes
1. **Grouping hex or octal digits from the left.** `0b10110` is `0x16` (`1 0110`), not `0xB0`.
   Always group from the right, the least significant end, and pad on the left.
2. **Forgetting fixed widths.** `bin(5)` is `'0b101'`, not `'00000101'`. When a value lives in
   a byte, show it with `f"{x:08b}"`, or you will misread where the bits are.
3. **Mixing up `&` and `and`, `|` and `or`.** `6 and 3` is `3` (the logical "and" returns an
   operand); `6 & 3` is `2` (bitwise AND of `110` and `011`). Use the symbols for bits.
4. **Operator precedence with shifts.** In Python `x >> 8 & 0xFF` happens to work, because
   shifts bind tighter than `&`, but `1 << k - 1` means `1 << (k - 1)`, because `-` binds
   tighter than `<<`. Write the brackets you mean.
5. **Converting fractions with floating point.** Repeatedly multiplying a `float` by 2 seems to
   "terminate" for 0.1, because the float already holds a rounded value. Use `Fraction` when
   you need the exact expansion.
6. **Reading little-endian dumps backwards.** In a memory dump of a little-endian machine,
   `ea 07 00 00` is `0x000007EA`. Reverse the bytes, not the hex digits.
:::

:::quiz Quick check
- q: "What is `0x2F` in binary?"
  options: ["`101111`", "`11110010`", "`111101`", "`100111`"]
  answer: A
  solution: |
    1. Convert each hex digit to four bits: `2` is `0010`, `F` is `1111`.
    2. Put them side by side: `0010 1111`, and drop the leading zeros: `101111`.
    3. Check: 32 + 8 + 4 + 2 + 1 = 47 = 2 × 16 + 15. So **A**.
    4. B swaps the two nibbles (that is `0xF2`); C is `0x3D` = 61 and D is `0x27` = 39, both slips in converting single digits.
- q: "Which expression extracts bits 4 to 7 (a 4-bit field whose lowest bit is bit 4) of `x` as a number from 0 to 15?"
  options: ["`(x >> 4) & 0xF`", "`x & 0xF0`", "`(x & 0xF) >> 4`", "`x >> 4`"]
  answer: A
  solution: |
    1. Shift right by 4 so the field's lowest bit lands at bit 0.
    2. Mask with `0xF` (four ones) to throw away everything above it. That is **A**.
    3. B keeps the right bits but leaves them in place, so the value is 16 times too big.
    4. C masks first, keeping bits 0 to 3, then shifts them away: always 0.
    5. D keeps the field but also everything above bit 7.
- q: "Which of these fractions have a finite (terminating) binary expansion? Select all that apply."
  type: multi
  options: ["`0.75`", "`0.1`", "`3/16`", "`1/3`"]
  answer: [A, C]
  solution: |
    1. A fraction in lowest terms terminates in binary exactly when its denominator is a power of 2.
    2. A: 0.75 = 3/4, denominator 4 = 2²: terminates (`0.11`).
    3. B: 0.1 = 1/10, and 10 has a factor 5: repeats (`0.0(0011)`).
    4. C: 3/16, denominator 2⁴: terminates (`0.0011`).
    5. D: 1/3, denominator 3: repeats (`0.(01)`). So **A and C**.
- q: "A little-endian machine stores the 32-bit number `0x12345678` at address 100. Which byte is at address 100?"
  options: ["`0x78`", "`0x12`", "`0x87`", "`0x21`"]
  answer: A
  solution: |
    1. Little-endian puts the least significant byte at the lowest address.
    2. The least significant byte of `0x12345678` is `0x78`. So **A**.
    3. B is what a big-endian machine stores there. C and D reverse hex digits inside a byte, which endianness never does.
:::

## Exercises

:::exercise [easy] Write a number in any base
Write `to_base(n, base)` that returns the numeral for the whole number `n >= 0` in `base`
(2 to 36), as an upper-case string with no prefix. `to_base(0, b)` is `"0"`. Do not use
`bin`, `oct`, `hex` or `format`.

```python starter
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def to_base(n, base):
    # repeated division: the remainders are the digits, last digit first
    pass
```

```python tests
assert to_base(0, 2) == "0", "zero is a special case"
assert to_base(45, 2) == "101101"
assert to_base(45, 16) == "2D"
assert to_base(255, 16) == "FF"
assert to_base(2026, 36) == "1KA"
for n in range(0, 2000, 37):
    for b in (2, 3, 8, 16, 36):
        assert int(to_base(n, b), b) == n, f"to_base({n}, {b}) does not convert back"
```

:::solution
```python
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def to_base(n, base):
    if n == 0:
        return "0"
    out = ""
    while n > 0:
        n, d = divmod(n, base)
        out = DIGITS[d] + out
    return out
```
`n % base` is the last digit, because every other term of $\sum d_i b^i$ is a multiple of
the base; `n // base` then shifts the remaining digits right. Each new digit is more
significant than the last, so it is added on the left. Zero needs its own case because the
loop would never run and return an empty string.
:::
:::

:::exercise [easy] Read a number in any base
Write `from_base(text, base)` that returns the value of the numeral `text` (digits `0`–`9`,
then letters, upper or lower case) using Horner's method. Raise `ValueError` if a digit is
not allowed in that base. Do not call `int(text, base)`.

```python starter
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def from_base(text, base):
    pass
```

```python tests
assert from_base("101101", 2) == 45
assert from_base("2d", 16) == 45
assert from_base("FF", 16) == 255
assert from_base("755", 8) == 493
assert from_base("0", 7) == 0
try:
    from_base("129", 8)
    assert False, "9 is not an octal digit: expected ValueError"
except ValueError:
    pass
for n in range(0, 5000, 61):
    assert from_base(format(n, "x"), 16) == n
```

:::solution
```python
DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

def from_base(text, base):
    value = 0
    for ch in text.upper():
        d = DIGITS.index(ch)
        if d >= base:
            raise ValueError(f"{ch!r} is not a digit in base {base}")
        value = value * base + d
    return value
```
Each step multiplies the value so far by the base, which moves every digit read so far one
place to the left, then adds the new digit in the units place. After the last digit every
digit has been multiplied by exactly the right power of the base. (`DIGITS.index` also
raises `ValueError` for characters that are not digits at all, such as `"!"`.)
:::
:::

:::exercise [medium] Binary to hex without arithmetic
Write `bin_to_hex(bits)` that converts a string of `0`s and `1`s to an upper-case hex
string **by grouping**: pad on the left to a multiple of 4, then map each group of four
with a lookup table. Keep leading zero digits that come from the input length, so
`bin_to_hex("00001111")` is `"0F"`. You may build the table with a loop, but do not
convert the whole string to an integer.

```python starter
def bin_to_hex(bits):
    pass
```

```python tests
assert bin_to_hex("1111") == "F"
assert bin_to_hex("00001111") == "0F"
assert bin_to_hex("1011111101010") == "17EA", "pad on the LEFT, group from the right"
assert bin_to_hex("1") == "1"
assert bin_to_hex("10000000000000000") == "10000"
```

:::hint
`(-len(bits)) % 4` is how many zeros to add on the left. A dictionary from each
4-character string (`"0000"`, `"0001"`, ...) to its hex digit makes the mapping a lookup.
:::

:::solution
```python
TABLE = {format(i, "04b"): "0123456789ABCDEF"[i] for i in range(16)}

def bin_to_hex(bits):
    bits = "0" * ((-len(bits)) % 4) + bits
    return "".join(TABLE[bits[i:i + 4]] for i in range(0, len(bits), 4))
```
Because $16 = 2^4$, each hex digit corresponds to exactly one 4-bit group, and no group
affects any other. That is why the conversion is pure table lookup, with no carries and no
division. Padding must go on the left (the most significant end), so that the groups line
up with the place values $2^0..2^3$, $2^4..2^7$, and so on.
:::
:::

:::exercise [medium] RGB565 colours
Small screens often store a colour in 16 bits as **RGB565**: 5 bits of red in bits 15–11,
6 bits of green in bits 10–5, 5 bits of blue in bits 4–0. Write `pack565(r, g, b)`, taking
8-bit channels (0–255) and keeping only the top 5, 6 and 5 bits of each, and
`unpack565(c)`, which returns the three fields as they are stored (r and b from 0 to 31,
g from 0 to 63).

```python starter
def pack565(r, g, b):
    pass

def unpack565(c):
    pass
```

```python tests
assert pack565(255, 255, 255) == 0xFFFF
assert pack565(0, 0, 0) == 0
assert pack565(255, 0, 0) == 0xF800, "red lives in the top 5 bits"
assert pack565(0, 255, 0) == 0x07E0
assert pack565(0, 0, 255) == 0x001F
assert unpack565(0xF800) == (31, 0, 0)
assert unpack565(pack565(0x1E, 0x90, 0xFF)) == (0x1E >> 3, 0x90 >> 2, 0xFF >> 3)
```

:::hint
"The top 5 bits of an 8-bit value" is `r >> 3`. Then shift each field to its position:
red by 11, green by 5. To unpack, shift down and mask with 5 or 6 ones: `0x1F`, `0x3F`.
:::

:::solution
```python
def pack565(r, g, b):
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)

def unpack565(c):
    return (c >> 11) & 0x1F, (c >> 5) & 0x3F, c & 0x1F
```
Shifting right by 3 keeps the 5 most significant bits of the channel, which is the best
5-bit approximation of it (dropping low bits loses the least information). Shifting left
puts each field in its slot, and since the slots do not overlap, OR combines them without
interference. Unpacking reverses each step: shift the field down to bit 0, then mask off
everything above it. Green gets the extra bit because human eyes are most sensitive to
green.
:::
:::

:::exercise [hard] Exact fraction expansion with repeats
Write `expand(p, q, base)` for `0 <= p < q`, returning the exact expansion of $p/q$ in
`base`: `"0.101"` when it ends, or the repeating part in brackets, as in `"0.0(0011)"` for
1/10 in base 2. Use only integer arithmetic: keep the **remainder** `p` (always less than
`q`), and at each step compute the next digit and remainder with `divmod(p * base, q)`.

```python starter
def expand(p, q, base=2):
    pass
```

```python tests
assert expand(5, 8, 2) == "0.101"
assert expand(1, 10, 2) == "0.0(0011)"
assert expand(1, 3, 10) == "0.(3)"
assert expand(1, 6, 10) == "0.1(6)"
assert expand(1, 7, 10) == "0.(142857)"
assert expand(1, 10, 16) == "0.1(9)"
assert expand(0, 5, 2) == "0.0"
assert expand(3, 16, 2) == "0.0011"
```

:::hint
The state of the long division is just the remainder, and there are fewer than `q`
possible remainders, so it must eventually repeat or reach 0. Store each remainder's
position in a dictionary *before* you produce the digit from it. When a remainder comes
back, the digits produced since its first appearance are the repeating block.
:::

:::solution
```python
def expand(p, q, base=2):
    if p == 0:
        return "0.0"
    digits, seen = [], {}
    while p != 0 and p not in seen:
        seen[p] = len(digits)
        d, p = divmod(p * base, q)
        digits.append("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[d])
    if p == 0:
        return "0." + "".join(digits)
    start = seen[p]
    return "0." + "".join(digits[:start]) + "(" + "".join(digits[start:]) + ")"
```
Multiplying the remainder by the base and dividing by `q` is long division: the quotient
is the next digit and the remainder carries on. Everything that happens next depends only
on the current remainder, so once a remainder repeats, the digits repeat from that point
for ever. There are at most `q - 1` non-zero remainders, so the loop always stops; this is
the pigeonhole principle, and it proves that every rational number has an expansion that
either ends or repeats in every base.
:::
:::

:::exercise [hard] Network and broadcast addresses
Write `network(addr, prefix)` that returns a pair of dotted strings `(net, broadcast)`
for an IPv4 address and a prefix length from 0 to 32: the network address has every host
bit cleared, the broadcast address has every host bit set. For example,
`network("172.16.77.200", 19)` is `("172.16.64.0", "172.16.95.255")`. Use shifts and masks;
do not use the `ipaddress` module.

```python starter
def network(addr, prefix):
    pass
```

```python tests
assert network("192.168.1.37", 24) == ("192.168.1.0", "192.168.1.255")
assert network("172.16.77.200", 19) == ("172.16.64.0", "172.16.95.255")
assert network("10.20.30.40", 20) == ("10.20.16.0", "10.20.31.255")
assert network("10.20.30.40", 32) == ("10.20.30.40", "10.20.30.40")
assert network("10.20.30.40", 0) == ("0.0.0.0", "255.255.255.255")
```

:::hint
Host mask: `(1 << (32 - prefix)) - 1` (the low bits). Network mask: the host mask flipped
within 32 bits, `0xFFFFFFFF ^ hostmask`. Then `addr & netmask` and `addr | hostmask`.
:::

:::solution
```python
def network(addr, prefix):
    value = 0
    for part in addr.split("."):
        value = (value << 8) | int(part)
    hostmask = (1 << (32 - prefix)) - 1
    netmask = 0xFFFFFFFF ^ hostmask
    def dotted(n):
        return ".".join(str((n >> s) & 0xFF) for s in (24, 16, 8, 0))
    return dotted(value & netmask), dotted(value | hostmask)
```
`value << 8 | part` is Horner's method in base 256, written with a shift. The host bits
are the low `32 - prefix` bits, so `(1 << k) - 1` (k ones) is the host mask; XOR with 32
ones flips it into the network mask without Python's `~`, which would give a negative
number (lesson 2 explains why). AND with the network mask clears the host bits; OR with the
host mask sets them. In `172.16.77.200/19`, the third byte 77 is `01001101`; its top 3
bits `010` belong to the network, so the network's third byte is `01000000` = 64 and the
broadcast's is `01011111` = 95.
:::
:::

:::summary
- In base $b$, a numeral means $\sum d_i b^i$. **Horner's method** evaluates it left to right: multiply by the base, add the digit.
- Convert *to* a base by **repeated division** (remainders give digits, least significant first); convert fractions by **repeated multiplication** (whole parts give digits, most significant first).
- $n$ digits in base $b$ hold $b^n$ values, $0$ to $b^n - 1$; `int.bit_length()` counts bits.
- Hex digits are exactly 4 bits and octal digits exactly 3 bits, so those conversions are **grouping from the right**, with no arithmetic.
- **Shifts** multiply or divide by powers of 2; **masks** with `&`, `|`, `^` keep, set and toggle bits. Extract a field with `(x >> k) & ((1 << w) - 1)`.
- A fraction $p/q$ in lowest terms has a finite binary expansion only if $q$ is a power of 2, so $0.1 = 0.0\overline{0011}_2$ cannot be stored exactly.
- **Endianness** is the order of a multi-byte number's bytes in memory: big-endian puts the most significant byte first, little-endian (x86, ARM, RISC-V) the least.
:::
