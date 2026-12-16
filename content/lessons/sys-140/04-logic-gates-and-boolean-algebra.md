---
title: "Logic gates and Boolean algebra"
minutes: 60
objectives:
  - "Describe the basic gates (NOT, AND, OR, NAND, NOR, XOR) by truth table and as Python expressions on bits"
  - "Use the laws of Boolean algebra, including De Morgan's laws, to rewrite and simplify expressions"
  - "Turn any truth table into a sum-of-products circuit, which proves that AND, OR and NOT can build anything"
  - "Minimise small functions with Karnaugh maps and check the result by testing every input"
  - "Show that NAND on its own can build every circuit, and measure a circuit by gate count and depth"
---

The first three lessons showed you what the bits mean: whole numbers, negative numbers,
fractions. But *something* has to do the arithmetic. Inside your processor there are
billions of transistors, and a transistor is nothing more than a switch that is either on
or off. How can a pile of on/off switches add two numbers, compare them or decide which
instruction runs next? In 1937 a 21-year-old student, Claude Shannon, answered this in his
master's thesis: circuits of switches obey exactly the algebra of true and false that
George Boole had invented in 1854, so any logical rule you can write down can be built as
a circuit. The computer that landed Apollo 11 on the Moon was made from thousands of copies
of one tiny circuit, a three-input NOR gate, and nothing else. By the end of this lesson you
will know why one kind of gate is enough, and how to design and simplify a circuit for any
rule you can put in a table.

## From switches to gates

A **transistor** in a digital chip acts as a voltage-controlled switch. A wire carries one
of two voltage ranges, read as **0** (low, near 0 volts) and **1** (high, near the supply
voltage). Anything in between is forbidden, and every circuit is designed to push a slightly
wrong voltage back to a clean 0 or 1. That margin for error, called the **noise margin**,
is the reason digital electronics is so reliable: small disturbances simply vanish.

A handful of transistors wired together make a **logic gate**: a circuit with one or more
input wires and one output wire, whose output is a fixed function of its inputs. We describe
a gate by its **truth table**, which lists the output for every combination of inputs.

| Gate | Algebra | Python on bits | Output is 1 when |
|---|---|---|---|
| NOT | $\overline{A}$ | `1 - a` | the input is 0 |
| AND | $A \cdot B$ or $AB$ | `a & b` | both inputs are 1 |
| OR | $A + B$ | <code>a &#124; b</code> | at least one input is 1 |
| NAND | $\overline{AB}$ | `1 - (a & b)` | not both inputs are 1 |
| NOR | $\overline{A + B}$ | <code>1 - (a &#124; b)</code> | both inputs are 0 |
| XOR | $A \oplus B$ | `a ^ b` | the inputs differ |
| XNOR | $\overline{A \oplus B}$ | `1 - (a ^ b)` | the inputs are equal |

Notice that $+$ here means OR, not addition: in Boolean algebra $1 + 1 = 1$. Some books write
NOT as a prime, $A'$, or as $\neg A$; they all mean the same.

We will model every circuit in Python with **bits**, the integers 0 and 1. Never use `~a` for
NOT: as lesson 2 showed, Python's `~1` is `-2`, not `0`. Use `1 - a` or `a ^ 1`.

```python run
from itertools import product

def NOT(a):     return 1 - a
def AND(a, b):  return a & b
def OR(a, b):   return a | b
def NAND(a, b): return 1 - (a & b)
def NOR(a, b):  return 1 - (a | b)
def XOR(a, b):  return a ^ b
def XNOR(a, b): return 1 - (a ^ b)

gates = [AND, OR, NAND, NOR, XOR, XNOR]
print(" A B | " + " ".join(f"{g.__name__:>4}" for g in gates))
for a, b in product((0, 1), repeat=2):          # (0,0), (0,1), (1,0), (1,1)
    print(f" {a} {b} | " + " ".join(f"{g(a, b):>4}" for g in gates))
```

A gate with $n$ inputs has $2^n$ rows in its truth table, and each row's output can be 0 or
1 independently, so there are $2^{2^n}$ different **Boolean functions** of $n$ inputs: 4 of
one input, 16 of two, 256 of three and over four billion of five. The named gates above are
just six of the sixteen two-input functions. The surprise of this lesson is that you never
need more than one of them.

Real gates are drawn with standard symbols in circuit diagrams. In this course we draw small
circuits as boxes joined by wires, inputs on the left and output on the right:

```text
 A ──┐
     AND ──┐
 B ──┘     │
           OR ─── F        F = A·B + C̄
 C ── NOT ─┘
```

## Boolean algebra

**Boolean algebra** is the algebra of the values 0 and 1 with the operations AND ($\cdot$), OR
($+$) and NOT (overbar). NOT binds tightest, then AND, then OR, exactly like minus signs,
multiplication and addition, so $A + \overline{B}C$ means $A + ((\overline{B}) \cdot C)$.

The laws below let you rewrite an expression into a simpler one that computes the same
function. Each comes in a pair: swap AND with OR and 0 with 1 and you get the other half.
This is the **principle of duality**, and it halves what you need to remember.

| Law | AND form | OR form |
|---|---|---|
| Identity | $A \cdot 1 = A$ | $A + 0 = A$ |
| Null (domination) | $A \cdot 0 = 0$ | $A + 1 = 1$ |
| Idempotent | $A \cdot A = A$ | $A + A = A$ |
| Complement | $A \cdot \overline{A} = 0$ | $A + \overline{A} = 1$ |
| Involution | $\overline{\overline{A}} = A$ | |
| Commutative | $AB = BA$ | $A + B = B + A$ |
| Associative | $(AB)C = A(BC)$ | $(A+B)+C = A+(B+C)$ |
| Distributive | $A(B + C) = AB + AC$ | $A + BC = (A + B)(A + C)$ |
| Absorption | $A(A + B) = A$ | $A + AB = A$ |
| **De Morgan** | $\overline{AB} = \overline{A} + \overline{B}$ | $\overline{A + B} = \overline{A}\,\overline{B}$ |

Two of these have no counterpart in ordinary arithmetic. OR distributes over AND
($A + BC = (A+B)(A+C)$), and absorption lets a term swallow a longer term that contains it.
**De Morgan's laws** are the ones you will use most: to push a NOT inside a bracket, negate
each part *and* swap AND with OR.

How do you know a law is true? Because each variable is only 0 or 1, you can simply try every
combination. A proof by checking every case is called **proof by perfect induction**, and a
computer does it in an instant:

```python run
from itertools import product

def NOT(a): return 1 - a

laws = {
    "De Morgan (AND)": (lambda a, b, c: NOT(a & b),        lambda a, b, c: NOT(a) | NOT(b)),
    "De Morgan (OR)":  (lambda a, b, c: NOT(a | b),        lambda a, b, c: NOT(a) & NOT(b)),
    "OR over AND":     (lambda a, b, c: a | (b & c),       lambda a, b, c: (a | b) & (a | c)),
    "Absorption":      (lambda a, b, c: a | (a & b),       lambda a, b, c: a),
    "Combining":       (lambda a, b, c: (a & b) | (a & NOT(b)), lambda a, b, c: a),
    "Consensus":       (lambda a, b, c: (a & b) | (NOT(a) & c) | (b & c),
                        lambda a, b, c: (a & b) | (NOT(a) & c)),
    "WRONG De Morgan": (lambda a, b, c: NOT(a & b),        lambda a, b, c: NOT(a) & NOT(b)),
}

for name, (lhs, rhs) in laws.items():
    bad = [bits for bits in product((0, 1), repeat=3) if lhs(*bits) != rhs(*bits)]
    print(f"{name:16} {'holds' if not bad else 'FAILS at ' + str(bad[0])}")
```

The "combining" law, $AB + A\overline{B} = A$, deserves a name because everything in the
Karnaugh-map section rests on it: two product terms that differ only in one variable, once
plain and once negated, merge into one shorter term. The **consensus** law says the term
$BC$ in $AB + \overline{A}C + BC$ is redundant: whenever $B = C = 1$, either $A$ is 1 (and
$AB$ is 1) or $A$ is 0 (and $\overline{A}C$ is 1).

You use De Morgan every time you negate a condition in code. "Not (x positive and y
positive)" is "x not positive *or* y not positive":

```python run
for x, y in [(3, 4), (3, -4), (-3, 4), (-3, -4), (0, 5)]:
    original = not (x > 0 and y > 0)
    rewritten = x <= 0 or y <= 0          # De Morgan: negate each part, swap and/or
    print(x, y, original, rewritten)
```

## From truth table to circuit

Suppose someone hands you a truth table and asks for a circuit. There is a recipe that always
works. A **minterm** is an AND of all the input variables, each either plain or negated, that
is 1 in exactly one row of the table. For inputs $A, B, C$ the row $A=1, B=0, C=1$ has minterm
$A\overline{B}C$. Rows are numbered by reading the inputs as a binary number, so this is
minterm 5, written $m_5$.

The **canonical sum of products (SOP)** of a function is the OR of the minterms of every row
where the output is 1. It is 1 exactly on those rows, so it *is* the function. We write it
compactly as $F = \sum m(\ldots)$, listing the row numbers.

This little recipe proves something big: since every truth table has an SOP, **AND, OR and NOT
together can build every Boolean function**. A set of gates with that property is called
**functionally complete**.

The dual recipe also works. A **maxterm** is an OR of all the variables that is 0 in exactly
one row, and the **product of sums (POS)** is the AND of the maxterms of the rows where the
output is 0. SOP is the usual choice when the function has few 1s, POS when it has few 0s.

```python run
from itertools import product

def canonical_sop(f, names):
    """Return the canonical sum of products of f as a string, primes for NOT."""
    terms = []
    for bits in product((0, 1), repeat=len(names)):
        if f(*bits):
            terms.append("".join(n if b else n + "'" for n, b in zip(names, bits)))
    return " + ".join(terms) if terms else "0"

print("XOR:     ", canonical_sop(lambda a, b: a ^ b, "AB"))
print("NAND:    ", canonical_sop(lambda a, b: 1 - (a & b), "AB"))
print("majority:", canonical_sop(lambda a, b, c: int(a + b + c >= 2), "ABC"))
```

The canonical form is correct but rarely small. Making it small is where the algebra earns its
keep, as the next example shows.

:::example A majority voter for a spacecraft computer
**Problem.** Spacecraft computers must survive radiation that can flip a bit at any moment.
The Saturn V rocket's guidance computer used **triple modular redundancy**: three copies of
each circuit compute the same bit, and a voter outputs whatever at least two of them say, so
one faulty copy is outvoted. Design the voter $F(A, B, C)$ with as few gates as possible.

**Plan.** Write the truth table, read off the canonical SOP, simplify it with the laws, and
check the simplified form against the table.

1. **Truth table.** $F = 1$ when at least two inputs are 1: rows 011, 101, 110 and 111, that
   is $F = \sum m(3, 5, 6, 7)$.
2. **Canonical SOP.**
   $F = \overline{A}BC + A\overline{B}C + AB\overline{C} + ABC.$
   That is four 3-input ANDs, three NOTs and a 4-input OR.
3. **Simplify.** The term $ABC$ is adjacent (differs in one variable) to each of the other
   three. The idempotent law lets us copy it, $ABC = ABC + ABC + ABC$, so each copy can pair
   with a different neighbour:
   $$F = (\overline{A}BC + ABC) + (A\overline{B}C + ABC) + (AB\overline{C} + ABC).$$
4. **Combine** each pair with $XY + \overline{X}Y = Y$:
   $\overline{A}BC + ABC = BC$, then $AC$, then $AB$. So
   $$F = AB + AC + BC.$$
5. **Cost.** Three 2-input ANDs and one 3-input OR, and no NOTs at all.

**Check.** Compare the simplified form with the definition on all eight rows:

```python run
from itertools import product
for a, b, c in product((0, 1), repeat=3):
    want = int(a + b + c >= 2)
    got = (a & b) | (a & c) | (b & c)
    assert got == want, (a, b, c)
print("AB + AC + BC equals majority on all 8 inputs")
```
:::

## Karnaugh maps: simplification you can see

Algebraic simplification works, but it is easy to miss a step. A **Karnaugh map**
(K-map), invented by Maurice Karnaugh in 1953, lays the truth table out as a grid so that the
combining law becomes visible: cells that are next to each other differ in exactly one
variable.

The trick is the order of the row and column labels: 00, 01, 11, 10. This is a **Gray code**,
a sequence in which neighbours differ in one bit, and it also wraps round (10 and 00 differ in
one bit), so the left and right edges are neighbours, and so are the top and bottom. Here is
the majority function, with $A$ down the side and $BC$ across the top:

```text
            BC
        00  01  11  10
      ┌───┬───┬───┬───┐
 A  0 │ 0 │ 0 │ 1 │ 0 │        groups:  [BC]  column 11, both rows
      ├───┼───┼───┼───┤                 [AC]  row 1, columns 01-11
    1 │ 0 │ 1 │ 1 │ 1 │                 [AB]  row 1, columns 11-10
      └───┴───┴───┴───┘
```

To read a minimal SOP from a K-map:

1. Circle groups of 1s. Each group must be a rectangle whose size is a power of two (1, 2, 4,
   8, ...), and may wrap round the edges.
2. Make each group as **large** as possible, and use as **few** groups as possible to cover
   every 1. Groups may overlap.
3. Each group becomes one product term containing only the variables that stay **constant**
   across the group. A group of $2^k$ cells eliminates $k$ variables.

Some vocabulary makes this precise. An **implicant** of $F$ is a product term that is 1 only
where $F$ is 1 (a rectangle of 1s). A **prime implicant** is one that cannot be enlarged (a
maximal rectangle). An **essential prime implicant** is a prime implicant that covers some 1
that no other prime covers, so every minimal answer must use it. In the majority map, all
three groups are essential.

Sometimes certain input rows can never happen, or you do not care about their output; for
example a decimal digit stored in 4 bits never uses the patterns 1010 to 1111. These rows are
**don't cares**, marked X, and you may treat each one as 0 or 1, whichever makes the groups
bigger.

:::example A four-variable map
**Problem.** Simplify $F(A, B, C, D) = \sum m(0, 2, 5, 7, 8, 10, 13, 15)$.

**Plan.** Draw the 4 by 4 map with $AB$ down the side and $CD$ across the top, both in Gray
order, place the 1s, and look for the largest groups. The minterm number is
$8A + 4B + 2C + D$.

1. **Fill the map.** Row $AB = 00$ holds $m_0, m_1, m_3, m_2$ in column order 00, 01, 11, 10,
   so it reads 1 0 0 1. Doing the same for each row:
   ```text
              CD
          00  01  11  10
    AB 00  1   0   0   1
       01  0   1   1   0
       11  0   1   1   0
       10  1   0   0   1
   ```
2. **The centre.** The four 1s in the middle form a 2 by 2 square. Across it $B = 1$ and
   $D = 1$ stay fixed while $A$ and $C$ change, so the term is $BD$.
3. **The corners.** Because the map wraps round both ways, the four corners are neighbours and
   form a square too. There $B = 0$ and $D = 0$, giving $\overline{B}\,\overline{D}$.
4. **Result.** $F = BD + \overline{B}\,\overline{D}$, which is just $B$ XNOR $D$. Eight
   4-literal minterms became one gate, and $A$ and $C$ turn out not to matter at all.

**Check.** Compare with the minterm list on all 16 inputs, and ask the computer-algebra
package SymPy, which has a minimiser built in:

```python run
from itertools import product
from sympy import symbols
from sympy.logic import SOPform

ms = {0, 2, 5, 7, 8, 10, 13, 15}
for a, b, c, d in product((0, 1), repeat=4):
    m = 8 * a + 4 * b + 2 * c + d
    assert (1 - (b ^ d)) == int(m in ms)
print("B XNOR D matches all 16 rows")

A, B, C, D = symbols("A B C D")
rows = [[(m >> k) & 1 for k in (3, 2, 1, 0)] for m in sorted(ms)]
print("SymPy's minimal SOP:", SOPform([A, B, C, D], rows))
```
:::

Karnaugh maps are practical up to four variables, and with care five or six. Beyond that,
computers take over. The **Quine–McCluskey** method finds all prime implicants by
systematically applying the combining law (you will write it in an exercise), and industrial
tools use fast heuristics such as the Espresso minimiser from Berkeley. Finding the truly
smallest circuit is a hard computational problem in general, so real tools settle for very
good rather than perfect.

## One gate to build them all

AND, OR and NOT are functionally complete. Remarkably, **NAND on its own** is too, and so is
**NOR**. A gate that is functionally complete by itself is called **universal**. With NAND:

* $\overline{A} = \overline{A \cdot A}$, so NOT is a NAND with both inputs tied together.
* $AB = \overline{\overline{AB}}$, so AND is a NAND followed by a NOT.
* $A + B = \overline{\overline{A} \cdot \overline{B}}$ by De Morgan, so OR is a NAND of two
  NOTs.

Since NAND builds NOT, AND and OR, and those build everything, NAND builds everything. This
matters in practice. In the CMOS technology of every modern chip, a NAND gate takes 4
transistors while an AND takes 6 (it is a NAND plus a NOT), so designers and synthesis tools
think in NANDs and NORs. It is also the starting point of the book *The Elements of Computing
Systems* by Nisan and Schocken (the "Nand to Tetris" course), which builds an entire computer
from a single NAND gate, and of this module's project.

Two numbers measure a circuit. Its **gate count** estimates chip area and power. Its **depth**,
the largest number of gates on any path from an input to the output, estimates its delay,
because each gate takes a little time (its **propagation delay**, tens of picoseconds today)
to respond. A circuit with depth 3 settles in about three gate delays.

```python run
from itertools import product

count = 0
def nand(a, b):
    global count
    count += 1
    return 1 - (a & b)

def not_(a):    return nand(a, a)
def and_(a, b): return not_(nand(a, b))
def or_(a, b):  return nand(not_(a), not_(b))
def xor_(a, b):
    t = nand(a, b)                         # shared by both halves
    return nand(nand(a, t), nand(b, t))    # 4 NANDs, depth 3

for name, g, ref in [("AND", and_, lambda a, b: a & b),
                     ("OR", or_, lambda a, b: a | b),
                     ("XOR", xor_, lambda a, b: a ^ b)]:
    ok = all(g(a, b) == ref(a, b) for a, b in product((0, 1), repeat=2))
    count = 0
    g(1, 0)
    print(f"{name}: correct={ok}, NAND gates used={count}")
```

The XOR is worth studying. The obvious route, $A\overline{B} + \overline{A}B$ with each gate
replaced by its NAND version, needs many more than 4 NANDs; sharing the middle NAND $t$ is
the kind of trick that clever designers, and synthesis tools, look for.

In industry, circuits are not drawn gate by gate but written in a **hardware description
language** (HDL) such as Verilog or VHDL, and a **synthesis** tool turns the description into
an optimised network of gates for a particular chip. Verilog does not run in your browser,
but it is short enough to read already:

```verilog
// The majority voter in Verilog. & | ~ ^ are AND, OR, NOT, XOR on wires.
module majority(input wire a, input wire b, input wire c, output wire y);
  assign y = (a & b) | (a & c) | (b & c);
endmodule
```

:::warning Common mistakes
1. **Reading $+$ as addition.** In Boolean algebra $1 + 1 = 1$. If you need "exactly one",
   you want XOR, not OR: OR is 1 when *both* inputs are 1.
2. **Half a De Morgan.** $\overline{AB}$ is $\overline{A} + \overline{B}$, not
   $\overline{A}\,\overline{B}$. Negate each part **and** swap AND with OR. Spot it by
   testing $A = 1, B = 0$: the two sides disagree.
3. **Using Python's `~` for NOT on bits.** `~1` is `-2`, and `-2 & 1` is 0 by luck while
   `~0 | 0` is `-1`. Use `1 - a` or `a ^ 1` for single bits.
4. **Precedence surprises.** In Python, `^`, `&` and `|` bind tighter than comparisons, so
   `a ^ b == c` means `(a ^ b) == c`, but in C it means `a ^ (b == c)`. Arithmetic binds
   tighter still: `1 + 2 ^ 3` is `(1 + 2) ^ 3`, which is 0. Put brackets round bitwise expressions.
5. **K-map labels in binary order.** Labelling columns 00, 01, 10, 11 breaks adjacency: 01
   and 10 sit side by side but differ in two bits. Always use 00, 01, 11, 10.
6. **K-map groups of 3 or 6, or groups that are not rectangles.** Only rectangles of 1, 2, 4,
   8 ... cells eliminate variables. And remember that groups may wrap round the edges, which
   beginners often miss (the corners in the four-variable example).
7. **Stopping at "correct".** A circuit read off the canonical SOP is right but usually much
   too big. Always ask whether the combining, absorption or consensus law can shrink it.
:::

:::quiz Quick check
- q: "Which expression is equal to $\\overline{A \\cdot B}$ for all inputs?"
  options: ["$\\overline{A} \\cdot \\overline{B}$", "$\\overline{A} + \\overline{B}$", "$A + B$", "$\\overline{A + B}$"]
  answer: B
  solution: |
    1. De Morgan's law: negate each part and swap AND for OR, so $\overline{AB} = \overline{A} + \overline{B}$: **B**.
    2. Check one row: $A = 1, B = 0$ gives $AB = 0$, so the left side is 1. B gives $0 + 1 = 1$. Correct.
    3. A gives $0 \cdot 1 = 0$: wrong (it is NOR, the half-De-Morgan mistake). C is OR, which is 1 at $A = B = 1$ where NAND is 0. D is NOR, which is 0 at $A = 1, B = 0$.
- q: "Simplify $A + \\overline{A}B$."
  options: ["$A$", "$B$", "$A + B$", "$AB$"]
  answer: C
  solution: |
    1. Use OR over AND: $A + \overline{A}B = (A + \overline{A})(A + B)$.
    2. $A + \overline{A} = 1$, so this is $1 \cdot (A + B) = A + B$: **C**.
    3. Check: if $A = 1$ both sides are 1; if $A = 0$ the left side is $B$ and so is $A + B$.
    4. A fails at $A = 0, B = 1$ (gives 0, should be 1). B fails at $A = 1, B = 0$. D fails at $A = 1, B = 0$.
- q: "Which single gate types are universal, that is, can build every Boolean function on their own? Select all that apply."
  type: multi
  options: ["NAND", "NOR", "AND", "XOR"]
  answer: [A, B]
  solution: |
    1. NAND: NOT is NAND(a, a), AND is NOT of NAND, OR is NAND of two NOTs. Universal.
    2. NOR is the dual: NOT is NOR(a, a), OR is NOT of NOR, AND is NOR of two NOTs. Universal.
    3. AND cannot make NOT: any circuit of ANDs outputs 0 when all inputs are 0 and never turns a 0 into a 1 when inputs rise. Not universal.
    4. XOR cannot make AND: any XOR circuit computes a parity (a sum mod 2) of its inputs, and AND is not a parity. Not universal.
    5. So **A and B**.
- q: "How many different Boolean functions of 3 inputs are there?"
  options: ["8", "64", "256", "512"]
  answer: C
  solution: |
    1. A function of 3 inputs has $2^3 = 8$ rows in its truth table.
    2. Each row's output is 0 or 1 independently, so there are $2^8 = 256$ functions: **C**.
    3. 8 counts the rows, not the functions. 64 and 512 come from multiplying instead of raising 2 to the number of rows.
- q: "Why are the columns of a Karnaugh map labelled 00, 01, 11, 10 rather than 00, 01, 10, 11?"
  options: ["So that neighbouring cells differ in exactly one variable", "Because 11 is larger than 10", "To make the minterm numbers increase along each row", "It is only a convention with no effect on grouping"]
  answer: A
  solution: |
    1. Grouping relies on the combining law $XY + X\overline{Y} = X$, which applies only to terms differing in one variable.
    2. Gray order 00, 01, 11, 10 makes every pair of neighbours (and the wrap-round pair 10, 00) differ in one bit: **A**.
    3. B is false (the order is not by size). C is false: in Gray order the minterm numbers do *not* increase (row 00 reads $m_0, m_1, m_3, m_2$). D is false: binary order would put 01 next to 10, which differ in two bits, and groups would give wrong answers.
:::

## Exercises

:::exercise [easy] Print a truth table as a list
Write `truth_table(f, n)` that returns the list of outputs of the $n$-input function `f`
for every input row, in counting order (row 0 is all zeros, the last row all ones, with the
first argument as the most significant bit).

```python starter
from itertools import product

def truth_table(f, n):
    # your code here
    pass
```

```python tests
assert truth_table(lambda a, b: a & b, 2) == [0, 0, 0, 1]
assert truth_table(lambda a, b: a ^ b, 2) == [0, 1, 1, 0]
assert truth_table(lambda a: 1 - a, 1) == [1, 0]
maj = lambda a, b, c: int(a + b + c >= 2)
assert truth_table(maj, 3) == [0, 0, 0, 1, 0, 1, 1, 1], "majority is m(3, 5, 6, 7)"
assert truth_table(lambda a, b, c: a, 3) == [0, 0, 0, 0, 1, 1, 1, 1], "first argument is the MSB"
```

:::solution
```python
from itertools import product

def truth_table(f, n):
    return [f(*bits) for bits in product((0, 1), repeat=n)]
```
`product((0, 1), repeat=n)` yields the rows in counting order with the first position
changing slowest, which is exactly binary counting with the first argument as the most
significant bit. `f(*bits)` unpacks each tuple into separate arguments.
:::
:::

:::exercise [easy] Prove laws by perfect induction
Write `equivalent(f, g, n)` that returns `True` if the $n$-input functions `f` and `g` give
the same output on every input, and `False` otherwise. The tests use it to check several of
the laws from this lesson, and one law that is false.

```python starter
from itertools import product

def equivalent(f, g, n):
    # your code here
    pass
```

```python tests
NOT = lambda a: 1 - a
assert equivalent(lambda a, b: NOT(a | b), lambda a, b: NOT(a) & NOT(b), 2), "De Morgan"
assert not equivalent(lambda a, b: NOT(a | b), lambda a, b: NOT(a) | NOT(b), 2), "half De Morgan is false"
assert equivalent(lambda a, b, c: a | (b & c), lambda a, b, c: (a | b) & (a | c), 3), "OR over AND"
assert equivalent(lambda a, b: a & (a | b), lambda a, b: a, 2), "absorption"
assert not equivalent(lambda a, b, c: a & (b | c), lambda a, b, c: (a & b) | c, 3)
assert equivalent(lambda a, b, c, d: (a ^ b) ^ (c ^ d), lambda a, b, c, d: a ^ (b ^ (c ^ d)), 4)
assert equivalent(lambda a, b, c, d: 1 - (b ^ d),
                  lambda a, b, c, d: int((8*a + 4*b + 2*c + d) in {0, 2, 5, 7, 8, 10, 13, 15}), 4)
```

:::solution
```python
from itertools import product

def equivalent(f, g, n):
    return all(f(*bits) == g(*bits) for bits in product((0, 1), repeat=n))
```
Two Boolean functions are equal exactly when they agree on all $2^n$ inputs, and with only
$2^n$ cases we can check them all: proof by perfect induction. `all` stops at the first
disagreement. This brute force is perfectly fine up to about 20 inputs (a million rows);
beyond that, tools use SAT solvers or binary decision diagrams instead.
:::
:::

:::exercise [medium] Gray code for Karnaugh maps
Write `gray(n)` that returns the $n$-bit **reflected Gray code** as a list of $2^n$ integers:
start with `[0, 1]` for $n = 1$; to go from $n - 1$ to $n$ bits, take the list, follow it by
its reverse, and set the new top bit in the second half. Neighbouring entries, including the
last and the first, must differ in exactly one bit.

```python starter
def gray(n):
    # your code here
    pass
```

```python tests
assert gray(1) == [0, 1]
assert gray(2) == [0, 1, 3, 2], "the K-map order 00, 01, 11, 10"
assert gray(3) == [0, 1, 3, 2, 6, 7, 5, 4]
for n in range(1, 9):
    g = gray(n)
    assert len(g) == 2 ** n and sorted(g) == list(range(2 ** n)), f"gray({n}) must list every n-bit number once"
    for i in range(len(g)):
        diff = g[i] ^ g[(i + 1) % len(g)]
        assert diff and diff & (diff - 1) == 0, f"gray({n}): entries {i} and {i+1} differ in more than one bit"
```

:::hint
The recursive description translates directly: `prev = gray(n - 1)`, then
`prev + [x | (1 << (n - 1)) for x in reversed(prev)]`. There is also a one-line formula:
the $i$-th Gray code is `i ^ (i >> 1)`.
:::

:::solution
```python
def gray(n):
    if n == 1:
        return [0, 1]
    prev = gray(n - 1)
    top = 1 << (n - 1)
    return prev + [x | top for x in reversed(prev)]
```
Within each half, neighbours differ in one bit because `prev` already has that property
(reversing keeps it, and adding the same top bit to both does not change their difference).
At the seam, the last entry of the first half and the first of the second half are the same
number from `prev` with and without the top bit, so they differ in exactly that bit. The
same is true of the wrap-round pair: the first entry 0 and the last entry, which is
`prev[0] | top = top`. Equivalently, `[i ^ (i >> 1) for i in range(2 ** n)]` gives the same
list. Gray codes are also used in rotary position sensors, where reading two bits that change
at slightly different moments must never produce a wildly wrong value.
:::
:::

:::exercise [medium] Everything from NAND
Using **only** calls to the given `nand` function (no `&`, `|`, `^`, `not` or arithmetic),
write `not_`, `and_`, `or_` and `xor_`. The tests count your NAND gates: `not_` must use 1,
`and_` 2, `or_` 3 and `xor_` exactly 4.

```python starter
def nand(a, b):
    return 1 - (a & b)

def not_(a):
    pass

def and_(a, b):
    pass

def or_(a, b):
    pass

def xor_(a, b):
    pass
```

```python tests
from itertools import product
calls = 0
def nand(a, b):
    global calls
    calls += 1
    return 1 - (a & b)

for name, g, ref, budget in [("and_", and_, lambda a, b: a & b, 2),
                             ("or_", or_, lambda a, b: a | b, 3),
                             ("xor_", xor_, lambda a, b: a ^ b, 4)]:
    for a, b in product((0, 1), repeat=2):
        calls = 0
        assert g(a, b) == ref(a, b), f"{name}({a}, {b}) is wrong"
        assert calls == budget, f"{name} used {calls} NAND gates; it should use {budget}"
for a in (0, 1):
    calls = 0
    assert not_(a) == 1 - a
    assert calls == 1, "not_ should be a single NAND"
```

:::hint
NOT is a NAND with both inputs the same. For OR, apply De Morgan:
$A + B = \overline{\overline{A}\cdot\overline{B}}$. For XOR, compute `t = nand(a, b)` once,
then combine `nand(a, t)` and `nand(b, t)` with a final NAND. Why does `nand(a, t)` equal
$A\overline{B}$ negated? Try the four cases.
:::

:::solution
```python
def nand(a, b):
    return 1 - (a & b)

def not_(a):
    return nand(a, a)

def and_(a, b):
    t = nand(a, b)
    return nand(t, t)

def or_(a, b):
    return nand(nand(a, a), nand(b, b))

def xor_(a, b):
    t = nand(a, b)
    return nand(nand(a, t), nand(b, t))
```
`and_` inverts the NAND by feeding it to a NAND with both inputs tied, 2 gates. `or_` is
De Morgan, 3 gates. For `xor_`: $t = \overline{AB}$, and
$\text{nand}(A, t) = \overline{A\,\overline{AB}} = \overline{A(\overline{A} + \overline{B})}
= \overline{A\overline{B}}$. Likewise $\text{nand}(B, t) = \overline{\overline{A}B}$. The final
NAND of these two is, by De Morgan, $A\overline{B} + \overline{A}B$, which is XOR. Note that
`and_` computes `nand(a, b)` once and reuses it: calling `not_(nand(a, b))` would also be
2 gates, but `nand(nand(a, b), nand(a, b))` would be 3, because each call is a separate
physical gate.
:::
:::

:::exercise [hard] Prime implicants by Quine–McCluskey
Write `prime_implicants(minterms, n)` that returns the **set of all prime implicants** of the
$n$-variable function that is 1 exactly on `minterms`. Write each implicant as a string of
length $n$ over `'0'`, `'1'` and `'-'`, most significant variable first, where `'-'` marks an
eliminated variable. For example the majority function has primes `{'-11', '1-1', '11-'}`
($BC$, $AC$, $AB$).

Quine–McCluskey method: start with the minterms written as bit strings. Repeatedly combine
any two terms that differ in exactly one position where both have a `0` or `1` (and have
their `-` in the same places), replacing that position by `-`. A term that never combined
with anything in its round is prime. Stop when no new terms appear.

```python starter
def prime_implicants(minterms, n):
    # your code here
    pass
```

```python tests
assert prime_implicants([3, 5, 6, 7], 3) == {"-11", "1-1", "11-"}
assert prime_implicants([0, 2, 5, 7, 8, 10, 13, 15], 4) == {"-0-0", "-1-1"}
assert prime_implicants([0, 1, 2, 5, 6, 7], 3) == {"00-", "0-0", "-01", "-10", "1-1", "11-"}, "the cyclic function"
assert prime_implicants(list(range(8)), 3) == {"---"}, "the constant 1"
assert prime_implicants([], 3) == set()
assert prime_implicants([6], 3) == {"110"}

# compare with a brute-force definition on random 4-variable functions
import random
from itertools import product
def covers(cube, m, n):
    bits = format(m, f"0{n}b")
    return all(c == "-" or c == b for c, b in zip(cube, bits))
def brute(ms, n):
    S = set(ms)
    cubes = ["".join(t) for t in product("01-", repeat=n)]
    imps = {c for c in cubes if all(m in S for m in range(2 ** n) if covers(c, m, n))
            and any(covers(c, m, n) for m in range(2 ** n))}
    def bigger(c):
        return [c[:i] + "-" + c[i+1:] for i in range(n) if c[i] != "-"]
    return {c for c in imps if not any(b in imps for b in bigger(c))}
random.seed(140)
for _ in range(60):
    ms = [m for m in range(16) if random.random() < 0.5]
    assert prime_implicants(ms, 4) == brute(ms, 4), f"wrong primes for minterms {ms}"
```

:::hint
Represent terms as strings and keep a `set` of the current round's terms. For every pair,
count the positions where they differ; combine only if there is exactly one such position and
neither string has `'-'` there (equal `-` positions then follow automatically, since all other
positions are equal). Mark both terms as "used". Terms not used go into the answer; the
combined terms form the next round. Using sets removes the duplicates that arise when the
same bigger term is made from two different pairs.
:::

:::solution
```python
def prime_implicants(minterms, n):
    current = {format(m, f"0{n}b") for m in minterms}
    primes = set()
    while current:
        used = set()
        nxt = set()
        terms = sorted(current)
        for i, s in enumerate(terms):
            for t in terms[i + 1:]:
                diff = [k for k in range(n) if s[k] != t[k]]
                if len(diff) == 1 and s[diff[0]] != "-" and t[diff[0]] != "-":
                    k = diff[0]
                    nxt.add(s[:k] + "-" + s[k + 1:])
                    used.add(s)
                    used.add(t)
        primes |= current - used
        current = nxt
    return primes
```
Each round applies the combining law $XY + X\overline{Y} = X$ to every pair of adjacent terms
at once: two terms that agree everywhere except one variable merge into a term without that
variable. A term that cannot merge with any other is not contained in a larger implicant, so
it is prime. A larger implicant would contain a combinable pair one step smaller, which is
why checking only pairs is enough. The rounds stop because each one makes terms with one
more `-`. This finds the primes; choosing the fewest primes that cover all minterms is a
second step (a set-cover problem), which for the cyclic function above has two equally good
answers.
:::
:::

:::exercise [hard] Which gates are universal?
A two-input gate is given by its truth table, a tuple `(g00, g01, g10, g11)` of its outputs
on inputs (0,0), (0,1), (1,0), (1,1). Write `is_universal(table)` that returns `True` if
circuits made only of that gate (no constant inputs) can compute every Boolean function.

Method: represent a function of two variables $x, y$ as the 4-tuple of its outputs on the four
input rows, so $x$ is `(0, 0, 1, 1)` and $y$ is `(0, 1, 0, 1)`. Starting from $\{x, y\}$,
keep applying the gate row by row to every pair of functions you have (in both orders) until
nothing new appears. The gate is universal exactly when you reach all 16 functions: then you
have NOT and AND, which build everything.

```python starter
def is_universal(table):
    # your code here
    pass
```

```python tests
NAND = (1, 1, 1, 0); NOR = (1, 0, 0, 0)
AND = (0, 0, 0, 1); OR = (0, 1, 1, 1); XOR = (0, 1, 1, 0); XNOR = (1, 0, 0, 1)
assert is_universal(NAND) is True
assert is_universal(NOR) is True
for g in (AND, OR, XOR, XNOR):
    assert is_universal(g) is False, f"{g} is not universal"
assert is_universal((0, 0, 1, 0)) is False, "A AND NOT B cannot make NOT without a constant 1"
from itertools import product
universal = [t for t in product((0, 1), repeat=4) if is_universal(t)]
assert sorted(universal) == sorted([NAND, NOR]), f"exactly NAND and NOR are universal, got {universal}"
```

:::hint
Keep a set `have`. In a loop, build `new = {apply(f, g) for f in have for g in have}` where
`apply(f, g)` is the tuple `tuple(table[2 * f[i] + g[i]] for i in range(4))`, and stop when
`new <= have`. Then compare `len(have)` with 16.
:::

:::solution
```python
def is_universal(table):
    x, y = (0, 0, 1, 1), (0, 1, 0, 1)
    have = {x, y}
    while True:
        new = {tuple(table[2 * f[i] + g[i]] for i in range(4))
               for f in have for g in have}
        if new <= have:
            break
        have |= new
    return len(have) == 16
```
A circuit built from the gate computes, on each of the four input rows, the gate applied to
the values of two smaller circuits on that row, which is exactly what `apply` does. The loop
computes the **closure**: every function some circuit can make. Getting all 16 two-input
functions includes NOT and AND, which (with variables for any other inputs) build every
function of any size; and if the gate is universal, it can in particular make all 16. Only
NAND and NOR pass. This matches Emil Post's 1941 theorem, which says a set of gates is
complete exactly when it escapes five special families: gates that preserve 0, preserve 1,
are monotone, are linear (XOR-like) or are self-dual. NAND and NOR are the only two-input
gates in none of them.
:::
:::

:::summary
- A **logic gate** computes a fixed Boolean function of its input bits; a **truth table**
  lists its output for every input. There are $2^{2^n}$ functions of $n$ inputs.
- **Boolean algebra** rewrites expressions using laws in dual pairs. The most useful are
  **De Morgan's laws** ($\overline{AB} = \overline{A} + \overline{B}$ and its dual), the
  **combining** law $AB + A\overline{B} = A$, absorption and consensus. Any law can be proved
  by checking every input.
- Every truth table equals its **canonical sum of products**, the OR of its **minterms**, so
  AND, OR and NOT are **functionally complete**.
- **Karnaugh maps** order rows and columns in **Gray code** so neighbours differ in one
  variable; the largest power-of-two rectangles of 1s (including wrap-round and **don't
  cares**) give a minimal SOP. Computers use Quine–McCluskey and heuristics instead.
- **NAND** and **NOR** are each **universal**: NOT, AND, OR and XOR (4 NANDs) can all be built
  from them.
- Circuits are judged by **gate count** (area, power) and **depth** (delay), and in practice
  written in an HDL such as Verilog and turned into gates by **synthesis**.
:::
