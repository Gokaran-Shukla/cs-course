---
title: "Combinational circuits: adders and multiplexers"
minutes: 65
objectives:
  - "Build half adders, full adders and an n-bit ripple-carry adder from gates, and extend it to subtract and set flags"
  - "Measure a circuit's delay by its critical path, and explain why ripple carry is slow"
  - "Explain carry-lookahead and parallel-prefix adders, and why they add in logarithmic time"
  - "Build multiplexers and decoders, and use a multiplexer as a lookup table for any function"
  - "Combine adders and multiplexers into the core of an ALU"
---

Your laptop adds two 64-bit numbers in a fraction of a nanosecond, as one small step among
billions per second. Lesson 4 gave you gates; lesson 2 told you that subtraction is just
addition with inverted bits. So build an adder the way you add on paper, column by column
from the right, passing the carry left. It works, but if you count how long the carry takes
to travel from bit 0 to bit 63 you find that this adder would be far too slow for a modern
processor. The trick that fixes it, computing all 64 carries at once in a handful of steps,
is one of the loveliest ideas in hardware, and it is the same idea as the parallel "prefix
sum" you will meet in algorithms courses. This lesson builds the adder, makes it fast, and
then adds the other workhorse of every chip, the multiplexer, which chooses between values
and can even pretend to be any circuit at all.

## Combinational circuits and how we model them

A **combinational circuit** is a network of gates with no loops: every output is a function
of the inputs *at this moment* only. Give it the same inputs and it always gives the same
outputs; it has no memory. (Circuits with memory are the subject of lesson 6.) Because there
are no loops, the gates form a directed acyclic graph, and a signal entering at an input
passes through each gate at most once on its way to an output.

We model a circuit as a Python function that takes and returns bits (0 or 1). A group of wires
carrying one number is a **bus**, and we store it as a list of bits **least significant bit
first**, so `bits[i]` is worth $2^i$. That matches how hardware numbers its wires, but it
means a list reads "backwards" when printed, so we provide helpers:

```python run
def to_bits(x, n):
    """The n-bit pattern of x as a list, least significant bit first."""
    return [(x >> i) & 1 for i in range(n)]

def from_bits(bits):
    return sum(b << i for i, b in enumerate(bits))

def show(bits):
    """Print a bus the way humans write numbers, most significant bit first."""
    return "".join(str(b) for b in reversed(bits))

x = to_bits(6, 4)
print(x, "is stored LSB first; written normally it is", show(x), "=", from_bits(x))
```

## Half adders and full adders

Adding two one-bit numbers gives a two-bit answer: $1 + 1 = 10_2$. A **half adder** takes bits
$A$ and $B$ and outputs a **sum** bit $S$ and a **carry** bit $C$:

| A | B | C | S |
|---|---|---|---|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 0 |

The columns are old friends: $S = A \oplus B$ and $C = AB$. One XOR and one AND.

A column in the middle of a long addition has *three* bits to add: $A$, $B$ and the carry
coming in from the column to its right, $C_{in}$. The circuit that does this is a **full
adder**. Its sum is 1 when an odd number of the three inputs are 1, and its carry out is 1
when at least two are 1:

$$S = A \oplus B \oplus C_{in}, \qquad C_{out} = AB + C_{in}(A \oplus B).$$

The carry out is the majority function from lesson 4's worked example. Written this way it
reuses the $A \oplus B$ that the sum needs anyway, and it shows that a full adder is two half
adders plus an OR: the first adds $A$ and $B$, the second adds the carry in, and at most one
of them can produce a carry.

```python run
from itertools import product

def half_adder(a, b):
    return a ^ b, a & b                  # (sum, carry)

def full_adder(a, b, cin):
    p = a ^ b                            # "propagate": exactly one of a, b is 1
    g = a & b                            # "generate":  both are 1
    s = p ^ cin
    cout = g | (p & cin)
    return s, cout

print(" a b cin | cout s | check")
for a, b, c in product((0, 1), repeat=3):
    s, cout = full_adder(a, b, c)
    print(f" {a} {b}  {c}  |   {cout}  {s} | {a}+{b}+{c} = {2 * cout + s}")
```

The names in the comments matter later. The column **generates** a carry if $A$ and $B$ are
both 1 (a carry comes out whatever comes in), and **propagates** a carry if exactly one of
them is 1 (a carry comes out exactly when one comes in).

## The ripple-carry adder, and subtraction for free

Chain $n$ full adders, each one's carry out feeding the next one's carry in, and you have an
$n$-bit **ripple-carry adder**: the carry "ripples" from right to left, exactly as in
pencil-and-paper addition.

```text
     a3 b3        a2 b2        a1 b1        a0 b0
      │  │         │  │         │  │         │  │
    ┌─▼──▼─┐ c3  ┌─▼──▼─┐ c2  ┌─▼──▼─┐ c1  ┌─▼──▼─┐
c4 ◄┤  FA  ├◄────┤  FA  ├◄────┤  FA  ├◄────┤  FA  ├◄── c0 (carry in)
    └──┬───┘     └──┬───┘     └──┬───┘     └──┬───┘
       s3           s2           s1           s0
```

```python run
def to_bits(x, n):   return [(x >> i) & 1 for i in range(n)]
def from_bits(bits): return sum(b << i for i, b in enumerate(bits))
def show(bits):      return "".join(map(str, reversed(bits)))

def full_adder(a, b, cin):
    p = a ^ b
    return p ^ cin, (a & b) | (p & cin)

def ripple_add(a, b, cin=0):
    s, c = [], cin
    for ai, bi in zip(a, b):
        si, c = full_adder(ai, bi, c)
        s.append(si)
    return s, c                          # sum bits and the final carry out

for x, y in [(6, 7), (9, 9), (15, 1)]:
    s, c = ripple_add(to_bits(x, 4), to_bits(y, 4))
    print(f"{x:2} + {y:2}: sum bits {show(s)}, carry out {c}  ->  {from_bits(s) + 16 * c}")
```

Lesson 2 showed that $a - b = a + \overline{b} + 1$ in two's complement. The circuit version is
a small change: put an XOR gate on each $b$ wire, controlled by a signal $SUB$. Since
$b \oplus 0 = b$ and $b \oplus 1 = \overline{b}$, the XORs pass $b$ unchanged when $SUB = 0$
and invert it when $SUB = 1$. Feed $SUB$ into the carry in as well, and that supplies the
"+1". One circuit now adds and subtracts.

It is also cheap to produce the **status flags** that processors record after every
arithmetic operation, which lesson 2 defined:

* **C** (carry) is the final carry out, $c_n$: unsigned overflow (or "no borrow" after a
  subtraction).
* **V** (overflow) is signed overflow. In hardware it is simply $V = c_n \oplus c_{n-1}$:
  signed overflow happened exactly when the carry into the sign bit differs from the carry
  out of it.
* **Z** (zero) is 1 when every result bit is 0: a NOR of all the sum bits.
* **N** (negative) is the sign bit of the result, $s_{n-1}$.

:::example Tracing an addition through the adder
**Problem.** Trace $0110 + 0111$ (6 + 7) through a 4-bit ripple-carry adder. Give every carry,
the result and the four flags, and say what the result means unsigned and signed.

**Plan.** Work column by column from bit 0, applying $s = a \oplus b \oplus c$ and
$c_{out} = $ majority$(a, b, c)$.

1. Bit 0: $a_0 = 0, b_0 = 1, c_0 = 0$. One input is 1: $s_0 = 1$, $c_1 = 0$.
2. Bit 1: $a_1 = 1, b_1 = 1, c_1 = 0$. Two are 1: $s_1 = 0$, $c_2 = 1$.
3. Bit 2: $a_2 = 1, b_2 = 1, c_2 = 1$. Three are 1: $s_2 = 1$, $c_3 = 1$.
4. Bit 3: $a_3 = 0, b_3 = 0, c_3 = 1$. One is 1: $s_3 = 1$, $c_4 = 0$.
5. **Result** $1101$. Flags: $C = c_4 = 0$; $V = c_4 \oplus c_3 = 0 \oplus 1 = 1$; $Z = 0$;
   $N = s_3 = 1$.

**Meaning.** Unsigned, $1101 = 13 = 6 + 7$ and $C = 0$ confirms it fitted. Signed, $1101$ is
$-3$, which is wrong, and $V = 1$ says so: $6 + 7 = 13$ is outside the 4-bit signed range
$-8$ to $7$. The same bits, two different verdicts, exactly as lesson 2 predicted.

**Check** with code that also does subtraction:

```python run
def to_bits(x, n):   return [(x >> i) & 1 for i in range(n)]
def from_bits(bits): return sum(b << i for i, b in enumerate(bits))
def show(bits):      return "".join(map(str, reversed(bits)))

def add_sub(a, b, sub):
    """Adder-subtractor with flags. a, b are LSB-first bit lists of equal length."""
    c = sub                               # carry in = SUB supplies the +1
    s, carries = [], [c]
    for ai, bi in zip(a, b):
        bi ^= sub                         # XOR gate on each b wire
        p = ai ^ bi
        s.append(p ^ c)
        c = (ai & bi) | (p & c)
        carries.append(c)
    flags = {"C": carries[-1], "V": carries[-1] ^ carries[-2],
             "Z": int(not any(s)), "N": s[-1]}
    return s, flags

s, f = add_sub(to_bits(6, 4), to_bits(7, 4), 0)
print("6 + 7 =", show(s), f)
s, f = add_sub(to_bits(3, 4), to_bits(5, 4), 1)
print("3 - 5 =", show(s), f, "(1110 is -2 signed; C = 0 means a borrow)")
s, f = add_sub(to_bits(5, 4), to_bits(5, 4), 1)
print("5 - 5 =", show(s), f)
```
:::

## How long does addition take?

A gate does not respond instantly. After its inputs change, its output settles a short time
later, the gate's **propagation delay**. The delay of a whole combinational circuit is set by
its slowest path from any input to any output, the **critical path**. In a ripple-carry adder
the critical path is obvious: the carry must pass through every column in turn.

We can measure it with a small trick. Instead of a bare bit, let each signal be a pair
*(value, time it settles)*. Inputs settle at time 0, and a gate's output settles one unit
after its *latest* input. This is **static timing analysis** in miniature: the tool that
tells chip designers how fast their circuit can run.

```python run
def inp(v):    return (v, 0)
def AND(x, y): return (x[0] & y[0], max(x[1], y[1]) + 1)
def OR(x, y):  return (x[0] | y[0], max(x[1], y[1]) + 1)
def XOR(x, y): return (x[0] ^ y[0], max(x[1], y[1]) + 1)

def ripple_timed(n):
    a = [inp(1)] * n
    b = [inp(0)] * n
    c = inp(0)
    latest = 0
    for i in range(n):
        p, g = XOR(a[i], b[i]), AND(a[i], b[i])
        s = XOR(p, c)
        c = OR(g, AND(p, c))
        latest = max(latest, s[1], c[1])
    return latest

for n in (4, 8, 16, 32, 64):
    print(f"{n:2}-bit ripple-carry adder settles after {ripple_timed(n):3} gate delays")
```

The delay is $2n + 1$ gate delays: two per column for the carry (an AND then an OR), plus one
for the first XOR. **Linear in $n$**. For a 64-bit adder that is 129 gate delays, far too long
to fit in one cycle of a fast processor.

The cure starts from the generate and propagate signals. For column $i$, let
$g_i = a_i b_i$ and $p_i = a_i \oplus b_i$. Then
$c_{i+1} = g_i + p_i c_i$. Unrolling this rule a few steps,

$$c_2 = g_1 + p_1 g_0 + p_1 p_0 c_0, \qquad
  c_3 = g_2 + p_2 g_1 + p_2 p_1 g_0 + p_2 p_1 p_0 c_0,$$

and so on. In words: there is a carry into column 3 if column 2 generates one, or column 2
propagates one that column 1 generated, or columns 2 and 1 propagate one that column 0
generated, and so on. Every $g$ and $p$ is ready after one gate delay, so each carry is a
two-level AND-OR of them: a **carry-lookahead adder**. The catch is the size of those gates.
$c_{64}$ would need an OR of 65 terms, some of them ANDs of 64 signals, and real gates cannot
have that many inputs.

The way out is to combine in pairs. Describe a block of consecutive columns by a pair
$(G, P)$: $G = 1$ if the block generates a carry out by itself, $P = 1$ if it passes an
incoming carry straight through. Two adjacent blocks, high part $(G_h, P_h)$ and low part
$(G_l, P_l)$, combine into one block:

$$(G_h, P_h) \circ (G_l, P_l) = (G_h + P_h G_l,\; P_h P_l).$$

This operator $\circ$ is **associative**, so the carry into every column, which is the
combination of all the blocks below it, is a **prefix** computation, like running totals.
Associativity means you can bracket it any way you like, in particular as a balanced tree:
combine neighbours at distance 1, then 2, then 4, and after $\lceil \log_2 n \rceil$ levels
every column knows its carry. This is the **Kogge–Stone** parallel-prefix adder (Kogge and
Stone, 1973). Each level costs two gate delays (an AND then an OR).

```python run
def inp(v):    return (v, 0)
def AND(x, y): return (x[0] & y[0], max(x[1], y[1]) + 1)
def OR(x, y):  return (x[0] | y[0], max(x[1], y[1]) + 1)
def XOR(x, y): return (x[0] ^ y[0], max(x[1], y[1]) + 1)

def to_bits(x, n): return [(x >> i) & 1 for i in range(n)]

def prefix_add_timed(x, y, n):
    a = [inp(v) for v in to_bits(x, n)]
    b = [inp(v) for v in to_bits(y, n)]
    p = [XOR(ai, bi) for ai, bi in zip(a, b)]
    g = [AND(ai, bi) for ai, bi in zip(a, b)]
    G, P, d = g[:], p[:], 1
    while d < n:                          # one level of the tree per doubling of d
        G, P = ([G[i] if i < d else OR(G[i], AND(P[i], G[i - d])) for i in range(n)],
                [P[i] if i < d else AND(P[i], P[i - d]) for i in range(n)])
        d *= 2
    carries = [inp(0)] + G[:-1]           # G[i] is the carry out of column i
    s = [XOR(p[i], carries[i]) for i in range(n)]
    value = sum(si[0] << i for i, si in enumerate(s)) + (G[-1][0] << n)
    return value, max([si[1] for si in s] + [G[-1][1]])

import random
random.seed(1)
for n in (4, 8, 16, 32, 64):
    x, y = random.getrandbits(n), random.getrandbits(n)
    value, t = prefix_add_timed(x, y, n)
    assert value == x + y
    print(f"{n:2}-bit prefix adder: correct, settles after {t:2} gate delays (ripple: {2*n+1})")
```

From 129 gate delays down to 13 for 64 bits: **logarithmic** instead of linear. You pay in
gates and wires (about $n \log_2 n$ combining cells rather than $n$), which is why designers
also use variants such as the Brent–Kung adder (1982), which uses fewer cells for a few more
levels. Every fast processor uses some parallel-prefix adder, and the same prefix idea
reappears in parallel algorithms for running sums on graphics processors.

:::example Can it run at 2 GHz?
**Problem.** Suppose each gate in a new chip has a delay of 25 picoseconds
(1 ps = $10^{-12}$ s), and the adder must finish within one clock cycle. What is the highest
clock frequency allowed by a 64-bit ripple-carry adder, and by a 64-bit Kogge–Stone adder?
(Real gates differ in delay, and a cycle must also fit other work, so treat this as an
estimate.)

**Plan.** Delay = (gate delays on the critical path) $\times$ 25 ps. The fastest clock has
period equal to that delay, and frequency is one over the period.

1. Ripple: $2 \times 64 + 1 = 129$ gate delays, $129 \times 25 = 3225$ ps $\approx 3.2$ ns.
   Frequency $\le 1 / (3.225 \times 10^{-9}\ \text{s}) \approx 310$ MHz.
2. Kogge–Stone: $2 \log_2 64 + 1 = 13$ gate delays, $13 \times 25 = 325$ ps.
   Frequency $\le 1 / (325 \times 10^{-12}\ \text{s}) \approx 3.1$ GHz.
3. **Answer.** Only the prefix adder allows 2 GHz (a period of 500 ps); the ripple adder
   would limit the whole chip to about 310 MHz.

**Check.** The ratio of the two frequencies, $3225 / 325 \approx 9.9$, equals the ratio of
the gate-delay counts $129 / 13$, as it must, since the gate delay cancels.
:::

## Multiplexers and decoders

Adders compute; the other half of a processor's job is *choosing*: which register to read,
which result to keep, which instruction comes next. The basic choosing circuit is the
**multiplexer** (mux). A 2-to-1 mux has two data inputs $a$ and $b$, a **select** input $s$,
and outputs $a$ when $s = 0$ and $b$ when $s = 1$:

$$y = \overline{s}\,a + s\,b.$$

Bigger multiplexers are trees of small ones. A 4-to-1 mux has data inputs $d_0..d_3$ and a
two-bit select $s_1 s_0$; it outputs $d_k$ where $k = 2s_1 + s_0$. Build it from three 2-to-1
muxes: two choose with $s_0$ inside each pair, and a third chooses between their results with
$s_1$. A $2^k$-to-1 mux takes $2^k - 1$ two-input muxes arranged in $k$ levels.

```text
 d0 ──┐
      MUX ──┐
 d1 ──┘ s0  │
            MUX ─── y        y = d[2*s1 + s0]
 d2 ──┐ s1  │
      MUX ──┘
 d3 ──┘ s0
```

Running the other way, a **demultiplexer** sends one input to one of several outputs, and a
**decoder** turns a $k$-bit number into $2^k$ output lines of which exactly one is 1 (a
**one-hot** code): line $j$ is the minterm $m_j$ of the select bits. Decoders pick which
memory row or which register is being written. An **encoder** does the reverse, and a
**priority encoder** reports the highest-numbered input that is 1, which is how a processor
decides which of several pending interrupts to handle first.

```python run
from itertools import product

def mux2(a, b, s):
    return ((1 - s) & a) | (s & b)

def mux4(d, s1, s0):
    return mux2(mux2(d[0], d[1], s0), mux2(d[2], d[3], s0), s1)

def decoder(sel):
    """sel: LSB-first list of k bits -> list of 2**k one-hot lines."""
    k = len(sel)
    lines = []
    for j in range(2 ** k):
        line = 1
        for i in range(k):                 # AND of the k select bits, each plain or negated
            line &= sel[i] if (j >> i) & 1 else 1 - sel[i]
        lines.append(line)
    return lines

print("mux4 picks:", [mux4([1, 0, 1, 1], s1, s0) for s1, s0 in product((0, 1), repeat=2)])
for sel in ([0, 0], [1, 0], [0, 1], [1, 1]):
    print("decoder", "".join(map(str, reversed(sel))), "->", decoder(sel))
```

Here is the surprise: **a multiplexer can compute any function**. Wire the truth table of
$f(x, y, z)$ to the eight data inputs of an 8-to-1 mux as constants, put $x, y, z$ on the
select lines, and the mux outputs the table entry for that row, which is $f(x, y, z)$. Used
like this, a mux is a **lookup table** (LUT). This is exactly how an **FPGA** (field-programmable
gate array) works: a chip full of small LUTs, typically with 4 to 6 inputs, whose table
contents and connections are loaded when it powers up, so the same chip can become any
digital circuit.

:::example A lookup table that is a majority voter
**Problem.** Implement lesson 4's majority function $M(x, y, z)$ with nothing but 2-to-1
multiplexers and the constants 0 and 1. Then do it again with fewer multiplexers by putting a
variable on the data inputs.

**Plan.** First, the plain LUT: an 8-to-1 mux tree with the truth table as data. Second,
**Shannon expansion**: $f = \overline{x}\, f(0, y, z) + x\, f(1, y, z)$, which is exactly a
2-to-1 mux on $x$ choosing between two smaller functions.

1. **Plain LUT.** The truth table of majority, rows 0 to 7, is $0,0,0,1,0,1,1,1$. An 8-to-1
   mux needs $7$ two-input muxes in three levels; the select lines are $x$ (most significant),
   $y$, $z$.
2. **Expand on $x$.** If $x = 0$, majority needs both others: $M(0, y, z) = yz$. If $x = 1$,
   it needs at least one: $M(1, y, z) = y + z$.
3. **Expand again on $y$**, with $z$ as a data input. $yz$ is "if $y$ then $z$ else 0":
   `mux2(0, z, y)`. $y + z$ is "if $y$ then 1 else $z$": `mux2(z, 1, y)`.
4. **Result.** $M = $ `mux2(mux2(0, z, y), mux2(z, 1, y), x)`: three multiplexers instead of
   seven.

**Check** both against the definition:

```python run
from itertools import product

def mux2(a, b, s):
    return ((1 - s) & a) | (s & b)

def mux8(d, x, y, z):                     # x is the most significant select bit
    lo = mux2(mux2(d[0], d[1], z), mux2(d[2], d[3], z), y)
    hi = mux2(mux2(d[4], d[5], z), mux2(d[6], d[7], z), y)
    return mux2(lo, hi, x)

table = [0, 0, 0, 1, 0, 1, 1, 1]
for x, y, z in product((0, 1), repeat=3):
    want = int(x + y + z >= 2)
    assert mux8(table, x, y, z) == want
    assert mux2(mux2(0, z, y), mux2(z, 1, y), x) == want
print("LUT (7 muxes) and Shannon form (3 muxes) both compute majority")
```
:::

## Towards an ALU

An **arithmetic logic unit** (ALU) is the combinational heart of a processor: given two
operands and an operation code, it produces a result and flags. The simplest design computes
every candidate result in parallel (an AND of the buses, an OR, a sum, a difference) and
then uses a multiplexer, driven by the operation code, to pick one. Wasteful? Gates are cheap,
time is not: doing everything at once and choosing is faster than deciding first.

```python run
def to_bits(x, n):   return [(x >> i) & 1 for i in range(n)]
def from_bits(bits): return sum(b << i for i, b in enumerate(bits))

def add_sub(a, b, sub):
    c, s = sub, []
    for ai, bi in zip(a, b):
        bi ^= sub
        p = ai ^ bi
        s.append(p ^ c)
        c = (ai & bi) | (p & c)
    return s

def mux2_bus(a, b, s):                   # a 2-to-1 mux on every wire of a bus
    return [((1 - s) & ai) | (s & bi) for ai, bi in zip(a, b)]

def alu(a, b, op):                        # op: 2 bits, LSB first
    results = [[x & y for x, y in zip(a, b)],     # 00: AND
               [x | y for x, y in zip(a, b)],     # 01: OR
               add_sub(a, b, 0),                  # 10: ADD
               add_sub(a, b, 1)]                  # 11: SUB
    lo = mux2_bus(results[0], results[1], op[0])
    hi = mux2_bus(results[2], results[3], op[0])
    return mux2_bus(lo, hi, op[1])

a, b = to_bits(12, 4), to_bits(10, 4)
for code, name in [(0, "AND"), (1, "OR"), (2, "ADD"), (3, "SUB")]:
    print(f"12 {name:3} 10 = {from_bits(alu(a, b, to_bits(code, 2))):2}  (4-bit result)")
```

In industry you would describe the same hardware in Verilog. Here is a full adder written
gate by gate, and a 4-bit adder built from four of them; a synthesis tool would happily
replace the second module by a fast prefix adder if you simply wrote `a + b`.

```verilog
module full_adder(input wire a, b, cin, output wire s, cout);
  wire p = a ^ b;
  assign s    = p ^ cin;
  assign cout = (a & b) | (p & cin);
endmodule

module adder4(input wire [3:0] a, b, input wire cin,
              output wire [3:0] s, output wire cout);
  wire c1, c2, c3;
  full_adder fa0(a[0], b[0], cin, s[0], c1);
  full_adder fa1(a[1], b[1], c1,  s[1], c2);
  full_adder fa2(a[2], b[2], c2,  s[2], c3);
  full_adder fa3(a[3], b[3], c3,  s[3], cout);
endmodule
```

The ALU in this module's project is the one from *The Elements of Computing Systems*, which
takes a cleverer route: instead of a mux over many results, six control bits pre-process the
inputs (zero them, invert them) and post-process the output, so one adder and one AND unit
yield eighteen different functions.

:::warning Common mistakes
1. **Mixing up bit order.** Our buses are LSB first, but people write numbers MSB first. A
   list `[0, 1, 1, 0]` is 6, not 6 reversed. Convert with helpers, and test with numbers that
   are not palindromes in binary (6 and 9 are a bad pair: `0110` and `1001`).
2. **Forgetting the carry in.** A full adder has three inputs. A subtractor that inverts $b$
   but leaves $c_0 = 0$ computes $a + \overline{b} = a - b - 1$.
3. **Using C as signed overflow.** C reports unsigned overflow; V $= c_n \oplus c_{n-1}$
   reports signed overflow. $0111 + 0001$ has $C = 0$ but $V = 1$.
4. **Getting the mux select backwards.** By convention $s = 0$ selects the *first* input. In
   a mux tree, the select bit used at the leaves is the *least* significant one.
5. **Counting gates instead of levels for speed.** The delay is the longest path, not the
   number of gates. A prefix adder has more gates than a ripple adder and is still much faster.
6. **Thinking a combinational output is clean the moment inputs change.** Until the critical
   path has settled, outputs can flicker through wrong values, called **glitches**. That is
   harmless only if nobody reads the output before it settles, which is what the clock in
   lesson 6 guarantees.
:::

:::quiz Quick check
- q: "A full adder has inputs $A = 1$, $B = 1$, $C_{in} = 1$. What are its outputs?"
  options: ["$S = 1$, $C_{out} = 1$", "$S = 0$, $C_{out} = 1$", "$S = 1$, $C_{out} = 0$", "$S = 0$, $C_{out} = 0$"]
  answer: A
  solution: |
    1. $1 + 1 + 1 = 3 = 11_2$, so the sum bit is 1 and the carry out is 1: **A**.
    2. By formula: $S = 1 \oplus 1 \oplus 1 = 1$ (an odd number of 1s), and $C_{out}$ is the majority of three 1s, which is 1.
    3. B is a half adder's answer for $1 + 1$, ignoring the carry in. C and D lose the carry.
- q: "A 4-bit adder computes $0111 + 0001$. Which flags are set?"
  options: ["$C = 0$, $V = 1$, $N = 1$", "$C = 1$, $V = 0$, $N = 0$", "$C = 1$, $V = 1$, $N = 1$", "$C = 0$, $V = 0$, $N = 1$"]
  answer: A
  solution: |
    1. The sum is $1000$. Carries: bits 0, 1 and 2 each produce a carry, so $c_3 = 1$, and bit 3 has $0 + 0 + 1$, so $c_4 = 0$.
    2. $C = c_4 = 0$ (unsigned $7 + 1 = 8$ fits in 4 bits).
    3. $V = c_4 \oplus c_3 = 0 \oplus 1 = 1$ (signed $7 + 1 = 8$ does not fit; $1000$ reads as $-8$).
    4. $N = s_3 = 1$. So **A**. B and C claim an unsigned carry that did not happen; D misses the signed overflow.
- q: "Which of these can implement **any** Boolean function of three inputs $x, y, z$, given the constants 0 and 1? Select all that apply."
  type: multi
  options: ["One 8-to-1 multiplexer with $x, y, z$ on its select lines", "One 3-to-8 decoder followed by a single OR gate with up to 8 inputs", "One 4-to-1 multiplexer with $x, y$ on its select lines and each data input chosen from $0, 1, z, \\overline{z}$", "One full adder"]
  answer: [A, B, C]
  solution: |
    1. A: put the 8-row truth table on the data inputs; the mux is a lookup table. Yes.
    2. B: decoder output $j$ is minterm $m_j$; OR together the outputs for the rows where $f = 1$. That is the canonical sum of products. Yes.
    3. C: for each fixed $x, y$, the remaining function of $z$ alone is one of $0$, $1$, $z$ or $\overline{z}$ (there are only four functions of one input), so put that one on data input $2x + y$. Yes, this is Shannon expansion.
    4. D: a full adder computes only its sum (XOR of three) and carry (majority) functions; it cannot make, say, $xyz$. No. So **A, B and C**.
- q: "How does the delay of an $n$-bit adder grow with $n$?"
  options: ["Ripple-carry: linearly. Parallel-prefix: logarithmically.", "Both linearly, with prefix adders having a smaller constant", "Ripple-carry: logarithmically. Parallel-prefix: constant.", "Both logarithmically"]
  answer: A
  solution: |
    1. In a ripple-carry adder the carry passes through every column in turn, two gate delays each: about $2n$, linear.
    2. A parallel-prefix adder combines (G, P) pairs in a balanced tree, $\lceil \log_2 n \rceil$ levels: logarithmic. So **A**.
    3. B underestimates the prefix adder. C and D are wrong about ripple carry; no adder is constant-time with gates of bounded fan-in, because the top carry depends on all $2n$ input bits.
- q: "How many 2-to-1 multiplexers does a tree-built 8-to-1 multiplexer need?"
  options: ["7", "8", "3", "4"]
  answer: A
  solution: |
    1. The first level pairs up the 8 inputs: 4 muxes. The second level: 2. The third: 1.
    2. $4 + 2 + 1 = 7$ (in general $2^k - 1$): **A**.
    3. 3 is the number of levels (and of select bits), not of muxes. 8 and 4 miscount the tree.
:::

## Exercises

:::exercise [easy] A full adder from half adders
Using only the given `half_adder` and one OR (`|`), write `full_adder(a, b, cin)` returning
`(sum, carry_out)`.

```python starter
def half_adder(a, b):
    return a ^ b, a & b

def full_adder(a, b, cin):
    # your code here: two half adders and an OR
    pass
```

```python tests
from itertools import product
for a, b, c in product((0, 1), repeat=3):
    s, cout = full_adder(a, b, c)
    assert 2 * cout + s == a + b + c, f"full_adder({a}, {b}, {c}) gave ({s}, {cout})"
```

:::solution
```python
def half_adder(a, b):
    return a ^ b, a & b

def full_adder(a, b, cin):
    s1, c1 = half_adder(a, b)
    s, c2 = half_adder(s1, cin)
    return s, c1 | c2
```
The first half adder adds $a$ and $b$; the second adds the carry in to that partial sum.
The carry out is 1 if either stage carried. They can never *both* carry: if $c_1 = 1$ then
$a = b = 1$, so $s_1 = 0$ and the second stage cannot carry. That is why an OR is enough
(an XOR would also work).
:::
:::

:::exercise [easy] A 4-to-1 multiplexer
Using only `mux2`, write `mux4(d0, d1, d2, d3, s1, s0)` that returns $d_k$ with $k = 2s_1 + s_0$.

```python starter
def mux2(a, b, s):
    return ((1 - s) & a) | (s & b)

def mux4(d0, d1, d2, d3, s1, s0):
    # your code here
    pass
```

```python tests
from itertools import product
for d in product((0, 1), repeat=4):
    for s1, s0 in product((0, 1), repeat=2):
        assert mux4(*d, s1, s0) == d[2 * s1 + s0], f"mux4{d} with s1={s1}, s0={s0}"
```

:::solution
```python
def mux2(a, b, s):
    return ((1 - s) & a) | (s & b)

def mux4(d0, d1, d2, d3, s1, s0):
    low = mux2(d0, d1, s0)     # chooses within the pair d0, d1
    high = mux2(d2, d3, s0)    # chooses within the pair d2, d3
    return mux2(low, high, s1)
```
$s_1$ decides which half of the inputs ($d_0, d_1$ or $d_2, d_3$) we want, and $s_0$ decides
which one within the pair. The low select bit goes at the leaves of the tree. Swapping $s_0$
and $s_1$ gives a working mux with the wrong numbering, $k = s_1 + 2s_0$.
:::
:::

:::exercise [medium] A ripple-carry adder
Write `ripple_add(a, b, cin=0)` where `a` and `b` are LSB-first lists of bits of the same
length $n$. Return `(s, cout)`: the $n$ sum bits (LSB first) and the final carry. Use a
full adder in a loop (write your own `full_adder` from gates).

```python starter
def full_adder(a, b, cin):
    pass

def ripple_add(a, b, cin=0):
    pass
```

```python tests
import random
def to_bits(x, n): return [(x >> i) & 1 for i in range(n)]
def from_bits(bits): return sum(b << i for i, b in enumerate(bits))
assert ripple_add([0, 1, 1, 0], [1, 1, 1, 0]) == ([1, 0, 1, 1], 0), "6 + 7 = 13"
assert ripple_add([1, 1, 1, 1], [1, 0, 0, 0]) == ([0, 0, 0, 0], 1), "15 + 1 wraps with carry"
assert ripple_add([1], [1], 1) == ([1], 1)
random.seed(5)
for _ in range(300):
    n = random.randint(1, 16)
    x, y, c = random.getrandbits(n), random.getrandbits(n), random.randint(0, 1)
    s, cout = ripple_add(to_bits(x, n), to_bits(y, n), c)
    assert len(s) == n
    assert from_bits(s) + (cout << n) == x + y + c, f"{x} + {y} + {c} with {n} bits"
```

:::hint
Keep the running carry in a variable `c`, starting at `cin`. In the loop over
`zip(a, b)`, call `full_adder(ai, bi, c)`, append the sum bit and update `c` with the carry
out.
:::

:::solution
```python
def full_adder(a, b, cin):
    p = a ^ b
    return p ^ cin, (a & b) | (p & cin)

def ripple_add(a, b, cin=0):
    s, c = [], cin
    for ai, bi in zip(a, b):
        si, c = full_adder(ai, bi, c)
        s.append(si)
    return s, c
```
Each iteration is one column of the circuit, and the variable `c` is the wire from one full
adder to the next. Because the list is LSB first, the loop visits the columns right to left,
the direction the carry travels. The test `from_bits(s) + (cout << n) == x + y + c` checks
the whole $n+1$-bit answer, carry included.
:::
:::

:::exercise [medium] Decoders and memory reads
Write `decoder(sel)`, where `sel` is an LSB-first list of $k$ bits, returning a list of $2^k$
bits with a 1 only at position `from_bits(sel)`, built from AND and NOT of the select bits.
Then write `read_word(memory, sel)` where `memory` is a list of $2^k$ words, each an LSB-first
bit list of the same width. Return the selected word using the decoder: each output bit is the
OR over all rows of (decoder line AND that row's bit). Do not index `memory` with a number
computed from `sel`.

```python starter
def decoder(sel):
    pass

def read_word(memory, sel):
    pass
```

```python tests
from itertools import product
assert decoder([]) == [1], "zero select bits: one line, always on"
assert decoder([0]) == [1, 0] and decoder([1]) == [0, 1]
assert decoder([1, 0]) == [0, 1, 0, 0], "LSB first: [1, 0] is 1"
assert decoder([0, 1, 1]) == [0, 0, 0, 0, 0, 0, 1, 0]
for k in range(5):
    for sel in product((0, 1), repeat=k):
        out = decoder(list(sel))
        idx = sum(b << i for i, b in enumerate(sel))
        assert len(out) == 2 ** k and sum(out) == 1 and out[idx] == 1
mem = [[(w >> i) & 1 for i in range(4)] for w in (3, 14, 9, 0, 7, 12, 5, 10)]
for idx in range(8):
    sel = [(idx >> i) & 1 for i in range(3)]
    assert read_word(mem, sel) == mem[idx], f"read_word at address {idx}"
```

:::hint
Line $j$ of the decoder is the minterm $m_j$: start with 1 and AND in, for each select bit
$i$, either `sel[i]` (if bit $i$ of $j$ is 1) or `1 - sel[i]`. For `read_word`, compute the
lines once, then for each bit position $b$ OR together `lines[j] & memory[j][b]` over all $j$.
:::

:::solution
```python
def decoder(sel):
    k = len(sel)
    lines = []
    for j in range(2 ** k):
        line = 1
        for i in range(k):
            line &= sel[i] if (j >> i) & 1 else 1 - sel[i]
        lines.append(line)
    return lines

def read_word(memory, sel):
    lines = decoder(sel)
    width = len(memory[0])
    out = []
    for b in range(width):
        bit = 0
        for j, word in enumerate(memory):
            bit |= lines[j] & word[b]
        out.append(bit)
    return out
```
Every decoder line is an AND of all $k$ select bits, each plain or negated, so exactly one
line (the one whose pattern matches) is 1. In `read_word`, ANDing each row with its line
zeroes every row except the selected one, and the OR collects what is left. This
decoder-plus-AND-OR structure is how a real memory or register file chooses a row; for large
memories, the row decoder drives a "word line" across the chip that connects one row of
storage cells to the output wires.
:::
:::

:::exercise [hard] A barrel shifter from multiplexers
A **barrel shifter** shifts a bus left by any amount in one step. Write
`shift_left(bits, amount)` where `bits` is an LSB-first list of length $n$ (a power of 2) and
`amount` is an LSB-first list of $\log_2 n$ bits. Return the bits shifted left by
`from_bits(amount)` places, with 0s coming in at the bottom and bits falling off the top.
Use **only** calls to the given `mux2` to move bits (the tests count them): stage $k$ uses
bit $k$ of `amount` to choose, for every position, between "stay" and "come from $2^k$
places lower". Exactly $n \log_2 n$ muxes are allowed.

```python starter
def mux2(a, b, s):
    return ((1 - s) & a) | (s & b)

def shift_left(bits, amount):
    pass
```

```python tests
import random
calls = 0
def mux2(a, b, s):
    global calls
    calls += 1
    return ((1 - s) & a) | (s & b)
def to_bits(x, n): return [(x >> i) & 1 for i in range(n)]
def from_bits(bits): return sum(b << i for i, b in enumerate(bits))
assert shift_left([1, 0, 0, 0], [1, 0]) == [0, 1, 0, 0]
assert shift_left([1, 1, 0, 1], [1, 1]) == [0, 0, 0, 1], "shift by 3 keeps only the lowest bit, at the top"
random.seed(9)
for n, k in [(2, 1), (4, 2), (8, 3), (16, 4)]:
    for _ in range(50):
        x, sh = random.getrandbits(n), random.randrange(n)
        calls = 0
        out = shift_left(to_bits(x, n), to_bits(sh, k))
        assert from_bits(out) == (x << sh) % (1 << n), f"{x} << {sh} with {n} bits"
        assert calls == n * k, f"used {calls} muxes for n={n}; a barrel shifter needs n*log2(n) = {n*k}"
```

:::hint
Loop over the stages `k, s in enumerate(amount)` with `d = 1 << k`. Build a new list where
position `i` is `mux2(cur[i], cur[i - d] if i >= d else 0, s)`. After stage $k$ the bus has
been shifted by $2^k$ if and only if bit $k$ of the amount is 1, and shifts add up.
:::

:::solution
```python
def mux2(a, b, s):
    return ((1 - s) & a) | (s & b)

def shift_left(bits, amount):
    cur = list(bits)
    n = len(cur)
    for k, s in enumerate(amount):
        d = 1 << k
        cur = [mux2(cur[i], cur[i - d] if i >= d else 0, s) for i in range(n)]
    return cur
```
Any shift amount $m$ is a sum of distinct powers of two given by its binary digits:
$m = \sum_k a_k 2^k$. Stage $k$ performs a shift by $2^k$ exactly when $a_k = 1$, and
shifting by $2^j$ then by $2^k$ is shifting by $2^j + 2^k$, so after all stages the total
shift is $m$. Each stage is one row of $n$ muxes, so there are $n \log_2 n$ muxes and only
$\log_2 n$ levels of delay, compared with $n$ levels if you shifted one place at a time.
Processors use exactly this structure for their shift instructions.
:::
:::

:::exercise [hard] A Kogge–Stone adder
Write `prefix_add(a, b, cin=0)` for LSB-first bit lists of length $n$. Return
`(s, cout, levels)`: the sum bits, the carry out, and the number of prefix levels used. Use
the generate/propagate method:

1. $g_i = a_i b_i$, $p_i = a_i \oplus b_i$. Fold the carry in into column 0:
   $G_0 = g_0 + p_0\,c_{in}$, and $G_i = g_i$, $P_i = p_i$ otherwise.
2. For $d = 1, 2, 4, \ldots$ while $d < n$, compute a new level from the previous one: for
   $i \ge d$, $G_i \leftarrow G_i + P_i G_{i-d}$ and $P_i \leftarrow P_i P_{i-d}$ (both using the
   *previous* level's values); for $i < d$ keep them.
3. After the last level, $G_i$ is the carry *out of* column $i$. So the carry into column 0 is
   $c_{in}$, into column $i > 0$ it is $G_{i-1}$, $s_i = p_i \oplus c_i$, and the carry out is
   $G_{n-1}$.

```python starter
def prefix_add(a, b, cin=0):
    pass
```

```python tests
import math, random
def to_bits(x, n): return [(x >> i) & 1 for i in range(n)]
def from_bits(bits): return sum(b << i for i, b in enumerate(bits))
assert prefix_add([0, 1, 1, 0], [1, 1, 1, 0]) == ([1, 0, 1, 1], 0, 2), "6 + 7 with 4 bits, 2 levels"
random.seed(73)
for n in range(1, 33):
    for _ in range(40):
        x, y, c = random.getrandbits(n), random.getrandbits(n), random.randint(0, 1)
        s, cout, levels = prefix_add(to_bits(x, n), to_bits(y, n), c)
        assert from_bits(s) + (cout << n) == x + y + c, f"{x} + {y} + {c} with {n} bits"
        assert levels == math.ceil(math.log2(n)), f"n={n} should take {math.ceil(math.log2(n))} levels"
```

:::hint
Copy `G` and `P` into new lists at each level, so that every update reads the old level:
`G2 = [G[i] if i < d else G[i] | (P[i] & G[i - d]) for i in range(n)]`, and similarly for `P`,
then assign both. Count the levels in a variable. For $n = 1$ the loop body never runs and
`levels` is 0.
:::

:::solution
```python
def prefix_add(a, b, cin=0):
    n = len(a)
    g = [x & y for x, y in zip(a, b)]
    p = [x ^ y for x, y in zip(a, b)]
    G, P = g[:], p[:]
    G[0] = g[0] | (p[0] & cin)
    d, levels = 1, 0
    while d < n:
        G, P = ([G[i] if i < d else G[i] | (P[i] & G[i - d]) for i in range(n)],
                [P[i] if i < d else P[i] & P[i - d] for i in range(n)])
        d *= 2
        levels += 1
    carries = [cin] + G[:-1]
    s = [p[i] ^ carries[i] for i in range(n)]
    return s, G[-1], levels
```
After the level with distance $d$, $(G_i, P_i)$ describes the block of up to $2d$ columns
ending at column $i$: $G_i$ says "a carry comes out of column $i$ generated somewhere in that
block (or by the carry in, for blocks that reach column 0)", and $P_i$ says "the whole block
propagates". The combining rule is the associative operator from the lesson,
$(G_h, P_h) \circ (G_l, P_l) = (G_h + P_h G_l, P_h P_l)$, applied to adjacent blocks of equal
size. Block size doubles each level, so after $\lceil \log_2 n \rceil$ levels every block
reaches column 0 and $G_i$ is the true carry out of column $i$. Folding $c_{in}$ into $G_0$
works because column 0 "generates" a carry if $g_0 = 1$ or if it propagates the incoming one.
:::
:::

:::summary
- A **combinational circuit** has no loops and no memory: its outputs depend only on its
  current inputs. We model buses as bit lists, least significant bit first.
- A **half adder** is $S = A \oplus B$, $C = AB$; a **full adder** adds three bits:
  $S = A \oplus B \oplus C_{in}$, $C_{out} = AB + C_{in}(A \oplus B)$ (the majority).
- A **ripple-carry adder** chains full adders; XORing $b$ with $SUB$ and setting $c_0 = SUB$
  makes it subtract. Flags: $C = c_n$, $V = c_n \oplus c_{n-1}$, $Z$ = NOR of the result,
  $N$ = sign bit.
- A circuit's delay is its **critical path**. Ripple carry takes about $2n$ gate delays;
  **carry-lookahead** and **parallel-prefix** adders (Kogge–Stone) combine generate and
  propagate signals with an associative operator in $\lceil \log_2 n \rceil$ levels.
- A **multiplexer** selects one of $2^k$ inputs with $k$ select bits ($2^k - 1$ two-input
  muxes); a **decoder** makes a one-hot line per input pattern. A mux with a truth table on
  its data inputs is a **lookup table**, the building block of FPGAs.
- An **ALU** computes candidate results in parallel and selects one with multiplexers, or
  (in the project's design) pre- and post-processes the inputs of one adder.
:::
