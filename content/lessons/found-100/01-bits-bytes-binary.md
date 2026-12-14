---
title: "Bits, bytes and binary"
minutes: 45
objectives:
  - "Explain what a bit is and why computers store everything with just two states"
  - "Count how many different patterns a given number of bits can make"
  - "Convert whole numbers between decimal and binary, by hand and with Python"
  - "Use bytes, kilobytes, megabytes and gigabytes correctly, and tell bits from bytes"
  - "Read hexadecimal as a shorthand for binary"
---

Your phone says it has 128 GB of storage. A photo takes about 3 MB, a song about 4 MB,
and your internet plan promises "100 Mbps". What exactly are these numbers counting?
The surprising answer is that every photo, song, message and app on every computer in
the world is, deep down, one enormously long row of tiny switches, each either **off**
or **on**. This lesson shows you how a row of on/off switches can stand for any number at
all, and gives you the vocabulary (bits, bytes, binary, hex) that the rest of computer
science is built on.

:::note You don't need to know any programming yet
This module has small grey boxes of Python code with a green **Run** button. You do not
need to understand the code: just press **Run** and read what it prints. Each one is
explained in plain words. In the next module, *Your first programs in Python*, you'll
learn to write code like this yourself.
:::

## Why two states? Switches, not dials

Inside a computer chip are billions of microscopic electronic switches called
**transistors**. A modern phone or laptop processor has tens of billions of them, each
far smaller than a bacterium. A transistor lets electricity through or blocks it, a bit
like a tap that is either open or shut.

Engineers could, in principle, use many levels of voltage: 0 volts means 0, 0.1 volts
means 1, 0.2 volts means 2, and so on, like a dimmer switch. They don't, because
electricity is **noisy**. Wires pick up interference, components heat up, voltages
drift a little. With ten closely spaced levels, a small wobble turns a 3 into a 4.
With only two levels, *low* and *high*, far apart, a wobble almost never fools anyone:

```text
 voltage
   high ┤ ███████           ████████   ← anything up here counts as 1
        │
        │      (a big safe gap: noise can't jump it)
        │
   low  ┤        ██████████            ← anything down here counts as 0
        └──────────────────────────────▶ time
```

So every piece of information in a computer is stored with things that have exactly two
states: a transistor on or off, a tiny region of a disk magnetised north or south, a
spot on a DVD that reflects light or doesn't, a pulse of light in a fibre that is there
or isn't.

:::definition Bit
A **bit** (short for *binary digit*) is the smallest unit of information: a single choice
between two possibilities. We write the two possibilities as **0** and **1**. They could
just as well be called off/on, false/true, no/yes or low/high.
:::

One bit on its own can't say much: yes or no, light on or light off. The power comes
from putting many bits side by side.

## How many patterns can bits make?

Suppose you send signals to a friend with lamps in a window. With **one** lamp you have 2
patterns: off, on. With **two** lamps you have 4:

| Lamp 1 | Lamp 2 | Pattern |
|:---:|:---:|:---:|
| off | off | `00` |
| off | on | `01` |
| on | off | `10` |
| on | on | `11` |

Add a third lamp, and each of those 4 patterns can now come with the third lamp off *or*
on, so you get 8. Every extra bit **doubles** the number of patterns. With $n$ bits you
get

$$ \underbrace{2 \times 2 \times \cdots \times 2}_{n \text{ times}} = 2^n \text{ patterns.} $$

Python can do this arithmetic for us. In Python, `**` means "to the power of", so `2 ** 8`
means $2^8$. Press **Run**:

```python run
print("1 bit can make", 2 ** 1, "patterns")
print("2 bits can make", 2 ** 2, "patterns")
print("3 bits can make", 2 ** 3, "patterns")
print("8 bits can make", 2 ** 8, "patterns")
print("16 bits can make", 2 ** 16, "patterns")
print("32 bits can make", 2 ** 32, "patterns")
print("64 bits can make", 2 ** 64, "patterns")
```

Notice how fast this grows. Eight bits give 256 patterns, enough for every letter,
digit and punctuation mark on an English keyboard. Thirty-two bits give over 4 billion.
Sixty-four bits give about 18 quintillion: if you counted one number per nanosecond, it
would take you over 500 years to count through them all.

This doubling is why computer sizes are so often powers of two: 256, 1024, 65,536 and so on.

## Binary: counting with only 0 and 1

We have patterns. How do we turn them into **numbers**? With the same trick you already
use every day, *place value*.

In our everyday **decimal** system (base 10) there are ten digits, 0 to 9, and each
position is worth ten times the one to its right. The number 345 means:

```text
   3        4        5
 hundreds  tens     ones
 (10²)     (10¹)    (10⁰)

 3×100  +  4×10  +  5×1  =  345
```

**Binary** (base 2) works exactly the same way, except there are only two digits, 0 and 1,
and each position is worth **two** times the one to its right:

```text
 position value:  128   64   32   16    8    4    2    1
                  (2⁷) (2⁶) (2⁵) (2⁴) (2³) (2²) (2¹) (2⁰)
 binary digits:     0    0    0    0    1    1    0    1

 8 + 4 + 1 = 13
```

So binary `1101` means one 8, one 4, no 2, one 1: $8 + 4 + 1 = 13$. To read a binary
number, write the place values above the digits and **add up the place values that have a 1
under them**.

Counting in binary looks like this. Watch how each column "rolls over", exactly like a car's
odometer, except that it rolls over after 1 instead of after 9:

| Decimal | Binary | | Decimal | Binary |
|---:|---:|---|---:|---:|
| 0 | `0` | | 8 | `1000` |
| 1 | `1` | | 9 | `1001` |
| 2 | `10` | | 10 | `1010` |
| 3 | `11` | | 11 | `1011` |
| 4 | `100` | | 12 | `1100` |
| 5 | `101` | | 13 | `1101` |
| 6 | `110` | | 14 | `1110` |
| 7 | `111` | | 15 | `1111` |

Python can convert for you. `bin(13)` gives the binary form of 13 (Python puts `0b` in
front to show "this is binary"), and `int("1101", 2)` reads the text `1101` as a base-2
number:

```python run
print(bin(13))           # decimal 13 written in binary
print(bin(255))
print(int("1101", 2))    # binary 1101 read as a number
print(int("11111111", 2))
print(0b101)             # you can also type binary directly with 0b
```

:::tip Say it right
Read binary digit by digit: `101` is "one zero one", not "one hundred and one". Saying
"one hundred and one" muddles it with decimal 101.
:::

### Decimal to binary by hand: keep halving

To go the other way, from decimal to binary, divide by 2 again and again and write down the
**remainders**. Then read the remainders from the **bottom up**. Here is 13:

```text
 13 ÷ 2 = 6  remainder 1   ← this is the 1s digit (rightmost)
  6 ÷ 2 = 3  remainder 0
  3 ÷ 2 = 1  remainder 1
  1 ÷ 2 = 0  remainder 1   ← this is the leftmost digit
                             read upwards:  1101
```

Why does this work? Dividing by 2 and taking the remainder asks "is this number odd?",
which is exactly whether the 1s place is 1. Halving then shifts every digit one place to
the right, so the next remainder gives the next digit.

The little program below does the halving for you and prints every step. Just run it; you
will understand every line of it after the next module. Try changing `n = 13` to another
number and run it again.

```python run
n = 13
print("Converting", n, "to binary:")
digits = ""
while n > 0:
    print(f"  {n:>4} ÷ 2 = {n // 2:<4} remainder {n % 2}")
    digits = str(n % 2) + digits   # put the new digit on the LEFT
    n = n // 2
print("Read the remainders upwards:", digits)
```

:::example Converting 45 to binary, two ways
**Problem.** Write 45 in binary, and check the answer.

**Plan.** Method 1: repeated halving. Method 2: "greedy" subtraction of place values.
Then check by converting back.

**Solution (halving).**

1. 45 ÷ 2 = 22 remainder **1**
2. 22 ÷ 2 = 11 remainder **0**
3. 11 ÷ 2 = 5 remainder **1**
4. 5 ÷ 2 = 2 remainder **1**
5. 2 ÷ 2 = 1 remainder **0**
6. 1 ÷ 2 = 0 remainder **1**

Reading the remainders upwards: `101101`.

**Solution (greedy).** Take the biggest place value that fits, subtract, repeat.

1. The place values are 1, 2, 4, 8, 16, 32, 64… The biggest that fits in 45 is 32. Remainder 45 − 32 = 13.
2. 16 doesn't fit in 13 (write 0). 8 fits: 13 − 8 = 5.
3. 4 fits: 5 − 4 = 1. 2 doesn't fit (0). 1 fits: 1 − 1 = 0.
4. So we used 32, 8, 4 and 1: positions 32 16 8 4 2 1 get digits 1 0 1 1 0 1, giving `101101`.

**Check.** $32 + 8 + 4 + 1 = 45$. And Python agrees:

```python run
print(bin(45))
print(int("101101", 2))
```
:::

## Bytes, and kilobytes to terabytes

Single bits are too small to be convenient, so computers group them. A group of 8 bits is a
**byte**. One byte has $2^8 = 256$ patterns, so it can store a whole number from 0 to 255,
or one English character (next lesson). The byte is the basic unit in which memory and files
are measured.

:::definition Byte
A **byte** is 8 bits. Its 256 patterns run from `00000000` (0) to `11111111` (255).
Half a byte, 4 bits, is sometimes called a **nibble**.
:::

For bigger amounts we use prefixes. Here is the trap: there are two systems in use.

| Prefix | Decimal meaning (SI) | Binary meaning (IEC) | Typical example |
|---|---|---|---|
| kilo (kB) | 1,000 bytes | kibi (KiB) = 1,024 bytes | a short text email |
| mega (MB) | 1,000,000 bytes | mebi (MiB) = 1,048,576 bytes | a phone photo: 2 to 5 MB |
| giga (GB) | 10⁹ bytes | gibi (GiB) = 2³⁰ ≈ 1.074 × 10⁹ | a film in HD: 2 to 8 GB |
| tera (TB) | 10¹² bytes | tebi (TiB) = 2⁴⁰ ≈ 1.1 × 10¹² | a laptop's whole drive: 0.5 to 2 TB |

Drive makers use the decimal meaning (1 TB = 10¹² bytes). Some operating systems, notably
Windows, measure in the binary units but label them "GB". That is why a brand-new "1 TB"
drive shows up as about "931 GB": nothing is missing, it's the same number of bytes counted
in bigger units.

```python run
drive_bytes = 10 ** 12            # "1 TB" as the box means it
gib = 2 ** 30                     # one gibibyte
print("Bytes on a 1 TB drive:", drive_bytes)
print("In GiB (what Windows calls 'GB'):", round(drive_bytes / gib, 1))
```

### Bits versus bytes: the internet-speed trap

Network speeds are measured in **bits per second**, written with a small **b**: Mbps or Mb/s
means megabits per second. File sizes are measured in **bytes**, with a capital **B**: MB.
Since a byte is 8 bits, a "100 Mbps" connection moves at most $100 \div 8 = 12.5$ megabytes
per second.

:::example How long will the download take?
**Problem.** A game update is 1.5 GB. Your internet connection is 100 Mbps. At best, how long
will the download take?

**Plan.** Put both numbers in the same unit (bits), then divide size by speed.

**Solution.**

1. Size in bytes: 1.5 GB = 1.5 × 10⁹ bytes (decimal units, as networks and stores use).
2. Size in bits: × 8 = 1.2 × 10¹⁰ bits.
3. Speed: 100 Mbps = 100 × 10⁶ = 10⁸ bits per second.
4. Time = bits ÷ bits per second = 1.2 × 10¹⁰ ÷ 10⁸ = 120 seconds, i.e. **2 minutes**.

```python run
size_bits = 1.5e9 * 8      # 1.5 GB in bits (1.5e9 means 1.5 × 10⁹)
speed = 100e6              # 100 megabits per second
print("Seconds:", size_bits / speed)
print("Minutes:", size_bits / speed / 60)
```

**Check.** 12.5 MB per second × 120 seconds = 1,500 MB = 1.5 GB. Correct. In practice it
takes a bit longer, because some of the connection carries addressing and error-checking
information, not just your file, and the server or Wi-Fi may be slower than your plan.
:::

## Hexadecimal: binary's shorthand

Long rows of 0s and 1s are hard for humans to read: was it `1101011010` or `1101101010`?
Programmers use **hexadecimal** ("hex", base 16) as a compact way to write binary.
Hex needs 16 digits, so after 0 to 9 it borrows the letters A to F:

| Hex | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | A | B | C | D | E | F |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Decimal | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 |
| Binary | 0000 | 0001 | 0010 | 0011 | 0100 | 0101 | 0110 | 0111 | 1000 | 1001 | 1010 | 1011 | 1100 | 1101 | 1110 | 1111 |

Here is the magic: since $16 = 2^4$, **one hex digit is exactly four bits**. So a byte is
always exactly two hex digits. To convert, split the binary into groups of four from the
right and replace each group:

```text
 binary:   1101 0110        1111 1111
 hex:        D    6           F    F
           = 0xD6 = 214      = 0xFF = 255
```

You have probably seen hex already in colour codes on websites: `#FF8800` is three bytes,
`FF` red, `88` green, `00` blue, an orange. Python writes hex with `0x` in front:

```python run
print(hex(255))          # 255 in hex
print(hex(214))
print(int("D6", 16))     # read D6 as base 16
print(0xFF, 0x88, 0x00)  # the three bytes of the colour #FF8800
print(bin(0xD6))         # hex straight to binary
```

## What happens when you run out of bits

A byte can count from 0 to 255. What is 255 + 1 in a byte? In binary, `11111111 + 1` should
be `100000000`, which has **nine** digits. A byte has room for only eight, so the leading 1
falls off the end and the byte holds `00000000`: zero. Like a car odometer at 999,999 rolling
over to 000,000, the count **wraps around**. This is called **overflow**.

```python run
value = 255
value = (value + 1) % 256     # % 256 keeps only what fits in one byte
print("255 + 1 in one byte gives", value)
print("250 + 10 in one byte gives", (250 + 10) % 256)
```

Overflow has caused famous bugs. The arcade game *Pac-Man* (1980) stored the level number in
one byte; on level 256 the counter overflowed and half the screen filled with garbage, a
"kill screen" no one could finish. In 2014 the video *Gangnam Style* passed 2,147,483,647
views, the largest number a signed 32-bit counter can hold, and YouTube had to switch its view
counters to 64 bits. Choosing how many bits to use is a real engineering decision.

:::warning Common mistakes
1. **Reading binary as decimal.** `10` in binary is two, not ten. When it could be
   ambiguous, write `0b10` or $10_2$.
2. **Reading the halving remainders top-down.** The *first* remainder is the *rightmost*
   digit. Reading top-down gives the number backwards (13 would come out as `1011` = 11).
3. **Mixing up b and B.** Mbps (megabits) ÷ 8 = MB/s (megabytes). A "1 Gbps" line delivers at
   most about 125 MB/s.
4. **Forgetting that $n$ bits give $2^n$ patterns but the largest number is $2^n - 1$**, because
   one pattern is used for zero. A byte holds 256 values: 0 to 255, not 0 to 256.
5. **Thinking the "missing" space on a drive was stolen.** 1 TB = 10¹² bytes ≈ 931 GiB.
   Same bytes, different unit.
:::

:::quiz Quick check
- q: "What decimal number is the binary number `10010`?"
  options: ["`18`", "`10010`", "`9`", "`36`"]
  answer: A
  solution: |
    1. Write place values over the digits, right to left: 1, 2, 4, 8, 16.
    2. The digits `1 0 0 1 0` sit under 16, 8, 4, 2, 1.
    3. Add the place values that have a 1: 16 + 2 = **18**.
    4. B reads it as decimal; C is what you get reading the digits backwards (`01001`); D is double the answer (one place too far left).
- q: "How many different patterns can 5 bits make?"
  options: ["`5`", "`10`", "`25`", "`32`"]
  answer: D
  solution: |
    1. Each bit doubles the number of patterns.
    2. So 5 bits give $2^5 = 2 \times 2 \times 2 \times 2 \times 2 = 32$.
    3. A counts bits, not patterns; B is 5 × 2 (adding, not doubling); C is $5^2$, the wrong way round.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["A byte is 8 bits", "One hex digit stands for exactly 4 bits", "A 100 Mbps connection can download 100 MB per second", "The largest number one byte can hold is 255"]
  answer: [A, B, D]
  solution: |
    1. A is the definition of a byte: true.
    2. B: 16 = 2⁴, so one hex digit matches 4 bits: true.
    3. C is false: Mbps is mega**bits**; 100 ÷ 8 = 12.5 MB per second at most.
    4. D: 8 bits give 256 patterns, 0 to 255, so the largest is 255: true.
- q: "What is `0x1F` in decimal?"
  options: ["`31`", "`115`", "`16`", "`25`"]
  answer: A
  solution: |
    1. Hex place values are 16 and 1.
    2. `1` sixteen plus `F` = 15 ones gives 16 + 15 = **31**.
    3. B glues "1" and "15" together as if they were decimal digits; C counts the 1 as sixteen but forgets to add the F; D treats F as 9, as if it were a decimal digit.
:::

## Exercises

These exercises use a simple pattern. Each has a line like `answer = None`. Replace `None`
with your answer (a number, or text in quotes when the question says so) and press
**Run tests**. You don't need to know any more Python than that.

:::exercise [easy] Binary to decimal
What is the binary number `10110` in decimal? Work it out by hand first.

```python starter
answer = None   # replace None with a number, e.g. answer = 7
```
```python tests
assert answer is not None, "Replace None with your answer."
assert isinstance(answer, int), "Give a whole number, without quotes."
assert answer == int("10110", 2), "Not quite. Write the place values 16 8 4 2 1 above the digits and add those with a 1 under them."
print("Correct!")
```

:::solution
```python
answer = 22
```
1. Place values for five digits, left to right: 16, 8, 4, 2, 1.
2. Digits: 1, 0, 1, 1, 0.
3. Add the place values with a 1: 16 + 4 + 2 = **22**.
:::
:::

:::exercise [easy] How many values?
A traffic sensor stores its readings with 4 bits. How many different readings can it
record? And what is the largest number it can store (counting from 0)? Answer the first
question in `answer`, the second in `largest`.

```python starter
answer = None
largest = None
```
```python tests
assert answer is not None and largest is not None, "Fill in both values."
assert answer == 2 ** 4, "With n bits there are 2 to the power n patterns."
assert largest == 2 ** 4 - 1, "One pattern is used for 0, so the largest is one less than the number of patterns."
print("Correct!")
```

:::solution
```python
answer = 16
largest = 15
```
4 bits make $2^4 = 16$ patterns. They stand for 0, 1, …, 15, so the largest is 15
(`1111` = 8 + 4 + 2 + 1). The "one less" happens because zero takes up one of the patterns.
:::
:::

:::exercise [medium] Decimal to binary
Write 200 in binary, as **text in quotes** with no `0b`, for example `answer = "101"`.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer in quotes."
assert isinstance(answer, str), "Put the binary digits in quotes, like \"101\"."
assert set(answer) <= {"0", "1"}, "Binary digits are only 0 and 1 (and leave out 0b)."
assert int(answer, 2) == 200, "That binary number is " + str(int(answer, 2)) + ", not 200. Try repeated halving."
print("Correct!")
```

:::hint
Greedy method: the biggest place value that fits in 200 is 128. 200 − 128 = 72. What's next?
:::

:::solution
```python
answer = "11001000"
```
Greedy: 200 − 128 = 72; 72 − 64 = 8; 32 and 16 don't fit; 8 − 8 = 0; 4, 2, 1 don't fit.
We used 128, 64 and 8, so under 128 64 32 16 8 4 2 1 the digits are 1 1 0 0 1 0 0 0.

Halving gives the same: 200→100 r0, 100→50 r0, 50→25 r0, 25→12 r1, 12→6 r0, 6→3 r0,
3→1 r1, 1→0 r1. Reading upwards: `11001000`. It needs all 8 bits, so 200 fits in one byte.
:::
:::

:::exercise [medium] Streaming a film
A film is 4.5 GB (decimal gigabytes). Your connection runs at 50 Mbps. Ignoring overheads,
how many **minutes** does the download take? Give the number in `answer`.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer."
expected = 4.5e9 * 8 / 50e6 / 60
assert abs(answer - expected) < 0.5, "Not quite. Convert GB to bits (×10⁹, ×8), divide by bits per second, then by 60."
print("Correct!")
```

:::hint
4.5 GB = 4.5 × 10⁹ bytes. Multiply by 8 to get bits. 50 Mbps = 50 × 10⁶ bits per second.
:::

:::solution
```python
answer = 12
```
1. Bits: 4.5 × 10⁹ × 8 = 3.6 × 10¹⁰ bits.
2. Seconds: 3.6 × 10¹⁰ ÷ (5 × 10⁷) = 720 s.
3. Minutes: 720 ÷ 60 = **12 minutes**.

The most common wrong answer is 1.5 minutes, from forgetting the ×8 (treating Mbps as MB/s).
:::
:::

:::exercise [hard] A number for every person
There are about 8.2 billion people on Earth. What is the **smallest** number of bits that
gives every person a different pattern? Put it in `answer`.

```python starter
answer = None
```
```python tests
assert answer is not None, "Replace None with your answer."
people = 8_200_000_000
assert 2 ** answer >= people, "Too few bits: 2 to the power of your answer is smaller than 8.2 billion."
assert 2 ** (answer - 1) < people, "That works, but a smaller number of bits would also do."
print("Correct!")
```

:::hint
$2^{10} = 1024 \approx$ a thousand, so $2^{30} \approx$ a billion. How many more doublings to
pass 8.2 billion? You can also try values like `2 ** 32` in a Run box.
:::

:::solution
```python
answer = 33
```
1. $2^{30} = 1{,}073{,}741{,}824$, about 1.07 billion.
2. $2^{32} \approx 4.29$ billion: not enough. (This is why the old internet address system,
   IPv4, with 32-bit addresses, ran out of addresses: you'll meet it in lesson 6.)
3. $2^{33} \approx 8.59$ billion: enough. So the answer is **33 bits**.

The general rule: the number of bits needed for $N$ different things is the smallest $n$ with
$2^n \ge N$, written $\lceil \log_2 N \rceil$.
:::
:::

:::exercise [hard] Hex colours
The colour `#2E8B57` ("sea green") is three bytes written in hex: red `2E`, green `8B`,
blue `57`. Convert each byte to decimal, and also write the **green** byte in binary
(8 digits, as text). Use `red`, `green`, `blue` and `green_binary`.

```python starter
red = None
green = None
blue = None
green_binary = None
```
```python tests
assert None not in (red, green, blue, green_binary), "Fill in all four values."
assert red == 0x2E, "Red: 2E means 2 sixteens plus E (14) ones."
assert green == 0x8B, "Green: 8B means 8 sixteens plus B (11) ones."
assert blue == 0x57, "Blue: 57 means 5 sixteens plus 7 ones."
assert green_binary == "10001011", "Each hex digit is 4 bits: 8 is 1000 and B is 1011."
print("Correct!")
```

:::hint
For hex to decimal: first digit × 16 + second digit. For hex to binary: replace each hex digit
by its 4-bit group from the table.
:::

:::solution
```python
red = 46
green = 139
blue = 87
green_binary = "10001011"
```
1. `2E`: 2 × 16 + 14 = 46.
2. `8B`: 8 × 16 + 11 = 139.
3. `57`: 5 × 16 + 7 = 87.
4. Binary of `8B`: 8 → `1000`, B (11) → `1011`, joined: `10001011`. Check: 128 + 8 + 2 + 1 = 139.

The fact that each hex digit maps to exactly 4 bits is the whole reason programmers use hex: you
can convert in your head, group by group, with no arithmetic on the full number.
:::
:::

:::exercise [medium] Explain it to a friend
In two or three sentences, explain to a friend who knows nothing about computers why computers
use binary rather than decimal. Use the word "noise".

:::solution
A model answer: *Computers store information with electronic switches and voltages, and real
electronics are noisy: voltages wobble a little all the time. If a computer used ten voltage
levels for the ten decimal digits, a small wobble could turn one digit into another. With only
two levels far apart, "low" and "high", noise almost never flips one into the other, so two
states are far more reliable, and any number can still be written using just 0s and 1s.*

Good answers mention three things: (1) the physical hardware has two natural states (on/off),
(2) two widely separated states are robust against noise, and (3) nothing is lost, because
binary can represent any number decimal can.
:::
:::

:::summary
- A **bit** is a single 0/1 choice; computers use two states because two widely separated voltage levels are robust against electrical noise.
- $n$ bits make $2^n$ patterns; each extra bit doubles the count. The largest whole number they hold is $2^n - 1$.
- **Binary** is place value with base 2: positions are worth 1, 2, 4, 8, 16, … Convert to decimal by adding the place values under the 1s; convert from decimal by repeated halving (read remainders upwards).
- A **byte** is 8 bits (values 0 to 255). Storage uses bytes (B); network speeds use bits (b), so divide Mbps by 8 to get MB/s.
- kB/MB/GB/TB are powers of 1000; KiB/MiB/GiB/TiB are powers of 1024. This explains the "missing" space on drives.
- **Hexadecimal** (base 16, digits 0 to F) is shorthand for binary: one hex digit = 4 bits, one byte = 2 hex digits.
- When a value needs more bits than are available it **overflows** and wraps around, a real source of bugs.
:::
