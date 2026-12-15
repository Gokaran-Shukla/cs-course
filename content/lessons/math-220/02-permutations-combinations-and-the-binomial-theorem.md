---
title: "Permutations, combinations and the binomial theorem"
minutes: 90
objectives:
  - "Count arrangements with $n!$ and $P(n, k)$, and selections with $\\binom{n}{k}$, and decide which one a problem needs"
  - "Prove identities such as Pascal's rule with combinatorial (double-counting) proofs"
  - "State, prove and use the binomial theorem"
  - "Count selections and arrangements with repetition: stars and bars, and multinomial coefficients"
---

A lottery draws 6 numbers from 1 to 49. You win the jackpot if your 6 numbers are the ones drawn,
in any order. What are your chances? A computer scientist meets the same question in other
clothes: how many ways can a hash table of 49 slots receive 6 keys without collision, how many
subsets of 6 features can a model try, how many paths does a robot have across a grid? All of them
are about choosing $k$ things from $n$, and the answer is one of the most useful numbers in
mathematics, the binomial coefficient $\binom{n}{k}$. By the end of this lesson you will compute it,
prove things about it by counting in two ways, and see why it appears when you expand $(x + y)^n$.

## Permutations: arrangements in order

A **permutation** of a set of $n$ objects is an arrangement of all of them in a row, in some order.
By the product rule (lesson 1) there are $n$ choices for the first position, $n - 1$ for the
second, and so on, so there are

$$n! = n (n-1) (n-2) \cdots 2 \cdot 1$$

permutations. By convention $0! = 1$: there is exactly one way to arrange nothing (the empty
arrangement), and this convention makes every formula below work at the edges.

Often you arrange only some of the objects. A **$k$-permutation** of $n$ objects is an ordered
sequence of $k$ different objects chosen from the $n$. There are

$$P(n, k) = n(n-1)\cdots(n-k+1) = \frac{n!}{(n-k)!}$$

of them: the falling factorial $n^{\underline{k}}$ from lesson 1. Gold, silver and bronze among 8
runners can be awarded in $P(8, 3) = 8 \cdot 7 \cdot 6 = 336$ ways.

Factorials grow astonishingly fast. $10! = 3{,}628{,}800$, and $52!$, the number of orders of a
pack of cards, has 68 digits: every well-shuffled pack is almost certainly in an order that has
never existed before. This is why any algorithm that tries "all orderings" (the travelling
salesman by brute force, for example) is hopeless beyond about a dozen items.

```python run
import math
from itertools import permutations

print("permutations of 'abc':", ["".join(p) for p in permutations("abc")])
print("P(8, 3) =", math.perm(8, 3), "=", len(list(permutations(range(8), 3))))
for n in [5, 10, 15, 20, 52]:
    print(f"{n:2}! = {math.factorial(n):,}")
# Stirling's approximation n! ~ sqrt(2 pi n) (n/e)^n is excellent already for small n
n = 20
print("Stirling for 20!:", f"{math.sqrt(2 * math.pi * n) * (n / math.e) ** n:,.0f}")
```

## Combinations: choosing without order

A **$k$-combination** of a set is a subset of $k$ of its elements: order does not matter. The
number of $k$-element subsets of an $n$-element set is written $\binom{n}{k}$, read "$n$ choose $k$",
and called a **binomial coefficient**.

To count them, use the division rule. Map each $k$-permutation (an ordered list of $k$ distinct
elements) to the set of its elements. Each $k$-subset is the image of exactly $k!$ permutations (its
elements in every possible order), so the map is $k!$-to-1 and

$$\binom{n}{k} = \frac{P(n, k)}{k!} = \frac{n!}{k!\,(n - k)!}.$$

For example, $\binom{5}{2} = \frac{5 \cdot 4}{2} = 10$: the handshake count from lesson 1 is
$\binom{n}{2}$. Two facts follow at once:

* $\binom{n}{0} = \binom{n}{n} = 1$ (one empty subset, one full subset), and $\binom{n}{k} = 0$ if
  $k > n$ or $k < 0$.
* **Symmetry**: $\binom{n}{k} = \binom{n}{n-k}$. The formula shows it, but a bijection *explains*
  it: choosing which $k$ elements to take is the same as choosing which $n - k$ to leave out. The map
  $A \mapsto S \setminus A$ is a bijection from $k$-subsets to $(n-k)$-subsets.

To decide between permutations and combinations, ask one question: **if I list the same objects
in a different order, is it a different outcome?** Yes: permutations. No: combinations.

```python run
import math
from itertools import combinations

print("2-subsets of {a,b,c,d,e}:", ["".join(c) for c in combinations("abcde", 2)])
print("C(5, 2) =", math.comb(5, 2))
print("lottery: C(49, 6) =", f"{math.comb(49, 6):,}")
print("symmetry: C(49, 43) =", f"{math.comb(49, 43):,}")
```

:::example The lottery
**Problem.** In a 6-from-49 lottery, what is the probability of the jackpot, and of matching
exactly 3 of the 6 numbers drawn?

**Plan.** Every 6-subset is equally likely to be drawn, so a probability is (favourable subsets) /
(all subsets). For "exactly 3", build a favourable ticket by two independent choices: which 3 of
the 6 winning numbers it contains, and which 3 of the 43 losing numbers.

**Solution.**

1. All tickets: $\binom{49}{6} = 13{,}983{,}816$. The jackpot is one of them: probability
   $1 / 13{,}983{,}816$.
2. Exactly 3 matches: choose the 3 winning numbers, $\binom{6}{3} = 20$ ways; then the other 3 from the
   43 non-winning numbers, $\binom{43}{3} = 12{,}341$ ways. Product rule: $20 \cdot 12{,}341 = 246{,}820$.
3. Probability: $246{,}820 / 13{,}983{,}816 \approx 0.0177$, about 1 in 57.

```python run
from math import comb
from fractions import Fraction

total = comb(49, 6)
for m in range(7):
    ways = comb(6, m) * comb(43, 6 - m)
    print(f"exactly {m} matches: {ways:>10,} tickets, probability {float(Fraction(ways, total)):.8f}")
print("the counts add up to all tickets:", sum(comb(6, m) * comb(43, 6 - m) for m in range(7)) == total)
```

**Check.** The seven cases "exactly $m$ matches" are disjoint and cover every ticket, so their counts
must add to $\binom{49}{6}$, and the program confirms they do. (That sum is an instance of
**Vandermonde's identity**, $\sum_m \binom{a}{m}\binom{b}{k-m} = \binom{a+b}{k}$, which you can now
prove by the same argument.)
:::

## Pascal's triangle and combinatorial proofs

Write the binomial coefficients in rows, row $n$ holding $\binom{n}{0}, \dots, \binom{n}{n}$:

```text
n = 0:            1
n = 1:          1   1
n = 2:        1   2   1
n = 3:      1   3   3   1
n = 4:    1   4   6   4   1
n = 5:  1   5  10  10   5   1
```

Each entry is the sum of the two above it. That is **Pascal's rule**:

:::theorem Pascal's rule
For $n \ge 1$ and $1 \le k \le n - 1$ (in fact for all integers $k$, with the convention that
out-of-range coefficients are 0),

$$\binom{n}{k} = \binom{n-1}{k-1} + \binom{n-1}{k}.$$

:::

:::proof
Let $S = \{1, \dots, n\}$. Split the $k$-subsets of $S$ into two disjoint groups by asking whether
they contain the element $n$.

* Those that **contain** $n$: the other $k - 1$ elements are chosen from $\{1, \dots, n-1\}$, in
  $\binom{n-1}{k-1}$ ways.
* Those that **do not contain** $n$: all $k$ elements come from $\{1, \dots, n-1\}$, in
  $\binom{n-1}{k}$ ways.

By the sum rule, the total $\binom{n}{k}$ is the sum. $\blacksquare$
:::

This is a **combinatorial proof**: instead of manipulating factorials, you show that both sides
count the same set, one side counting it directly and the other counting it in pieces. Such proofs
are usually shorter than algebra and they *explain* why an identity holds. The recipe:

1. Find a set of objects that the left side obviously counts.
2. Count the same set a different way and get the right side.
3. Conclude the two sides are equal (they count the same thing). This is also called
   **double counting**.

A second example: $\sum_{k=0}^{n} \binom{n}{k} = 2^n$. The right side counts all subsets of an
$n$-set (lesson 1). The left side counts the same subsets grouped by their size $k$. Done.

Pascal's rule is also an algorithm. It computes binomial coefficients with additions only, never
creating the huge factorials, and it is the first example of **dynamic programming** you will meet
in the algorithms track: build a table of small answers, then combine them into bigger ones.

```python run
def pascal(rows):
    triangle = [[1]]
    for n in range(1, rows):
        prev = triangle[-1]
        row = [1] + [prev[k - 1] + prev[k] for k in range(1, n)] + [1]
        triangle.append(row)
    return triangle

for row in pascal(8):
    print(" ".join(f"{x:3}" for x in row).center(40))
print("row sums:", [sum(r) for r in pascal(8)])
```

## The binomial theorem

Why "binomial"? Because these numbers are the coefficients when you expand a power of a binomial
(a sum of two terms).

:::theorem The binomial theorem
For every integer $n \ge 0$ and any numbers $x$ and $y$,

$$(x + y)^n = \sum_{k=0}^{n} \binom{n}{k} x^k y^{n-k}.$$

:::

:::proof
Write $(x+y)^n = (x+y)(x+y)\cdots(x+y)$ with $n$ factors. Multiplying out without collecting terms,
each term of the result comes from choosing, from each factor, either $x$ or $y$, and multiplying
the choices. A choice that takes $x$ from exactly $k$ factors gives $x^k y^{n-k}$. The number of
such choices is the number of ways to pick which $k$ of the $n$ factors supply an $x$: that is
$\binom{n}{k}$. Collecting equal terms gives the formula. $\blacksquare$
:::

For instance $(x+y)^4 = x^4 + 4x^3y + 6x^2y^2 + 4xy^3 + y^4$: row 4 of Pascal's triangle. SymPy, a
library for symbolic algebra, will confirm any expansion you like:

```python run
import sympy as sp

x, y = sp.symbols("x y")
print(sp.expand((x + y)**4))
print(sp.expand((2*x - 3*y)**3))
print(sp.Poly(sp.expand((1 + x)**10), x).all_coeffs()[::-1])   # row 10 of Pascal's triangle
```

Putting particular values into the theorem turns it into identities for free:

| Substitute | Identity | Meaning |
|---|---|---|
| $x = y = 1$ | $\sum_k \binom{n}{k} = 2^n$ | subsets counted by size |
| $x = -1, y = 1$ | $\sum_k (-1)^k \binom{n}{k} = 0$ for $n \ge 1$ | as many even-size subsets as odd (lesson 1's exercise) |
| $x = 2, y = 1$ | $\sum_k \binom{n}{k} 2^k = 3^n$ | strings over $\{0, 1, 2\}$ counted by how many symbols are nonzero |

## Repetition: multisets and anagrams

So far every object could be chosen at most once. Allowing repetition gives two more counts.

**Arrangements with repeated letters.** How many different strings can you make by rearranging the
letters of `BANANA`? If the six letters were all different, $6!$. But swapping the three `A`s among
themselves changes nothing, and neither does swapping the two `N`s. Each distinct word arises from
exactly $3! \cdot 2! \cdot 1!$ arrangements of labelled letters, so by the division rule there are
$\frac{6!}{3!\,2!\,1!} = 60$. In general, a word with $n$ letters in which the distinct letters occur
$n_1, n_2, \dots, n_r$ times has

$$\binom{n}{n_1, n_2, \dots, n_r} = \frac{n!}{n_1!\, n_2! \cdots n_r!}$$

arrangements, a **multinomial coefficient**. When $r = 2$ it is just $\binom{n}{n_1}$: a bit string with
$k$ ones and $n - k$ zeros is fixed by choosing where the ones go.

**Choosing with repetition.** A **multiset** is like a set but elements may occur several times. How
many multisets of size $k$ can you form from $n$ kinds of object? For example, how many ways can a
shop sell you 10 doughnuts if it has 4 flavours (only the number of each flavour matters)?

The trick is called **stars and bars**. Write each order as 10 stars, split into 4 groups by 3
bars: `**|****||****` means 2 of flavour 1, 4 of flavour 2, none of flavour 3, 4 of flavour 4. Every
order is exactly one string of 10 stars and 3 bars, and every such string is an order: a bijection.
A string of length 13 with 3 bars is fixed by choosing the bar positions, so there are
$\binom{13}{3} = 286$ orders. In general:

$$\#\{\text{multisets of size } k \text{ from } n \text{ kinds}\} = \binom{n + k - 1}{k} = \binom{n + k - 1}{n - 1}.$$

Equivalently, this counts the solutions of $x_1 + x_2 + \dots + x_n = k$ in non-negative integers.

The four basic counts fit in one table. Memorise the *questions*, not just the formulas.

| Choose $k$ from $n$ | Order matters | Order does not matter |
|---|---|---|
| **No repetition** | $P(n, k) = \frac{n!}{(n-k)!}$ | $\binom{n}{k}$ |
| **Repetition allowed** | $n^k$ | $\binom{n+k-1}{k}$ |

:::example Doughnuts, with and without a rule
**Problem.** A shop has 4 flavours. In how many ways can you buy 10 doughnuts? How many if you
want at least one of each flavour?

**Plan.** The first question is stars and bars directly. For the second, give one of each flavour
first, then distribute the rest freely: a bijection between "orders with at least one of each" and
"orders of 6 with no restriction".

**Solution.**

1. 10 doughnuts, 4 flavours: $\binom{10 + 4 - 1}{4 - 1} = \binom{13}{3} = 286$.
2. At least one of each: subtract 1 from each $x_i$. With $y_i = x_i - 1 \ge 0$, the equation
   $x_1 + \dots + x_4 = 10$ becomes $y_1 + \dots + y_4 = 6$. That has $\binom{6 + 3}{3} = \binom{9}{3} = 84$
   solutions.

```python run
from itertools import product
from math import comb

free = sum(1 for xs in product(range(11), repeat=4) if sum(xs) == 10)
each = sum(1 for xs in product(range(1, 11), repeat=4) if sum(xs) == 10)
print("brute force:", free, each)
print("formulas:   ", comb(13, 3), comb(9, 3))
```

**Check.** The brute-force count over all 4-tuples agrees with both formulas. Equivalently for the
second answer: place 3 bars in the 9 gaps *between* 10 stars, no two in the same gap, giving
$\binom{9}{3}$ directly.
:::

:::example Grid paths with a roadblock
**Problem.** A robot moves on a grid from $(0, 0)$ to $(6, 4)$, one step right (R) or up (U) at a time.
How many routes are there? How many avoid the broken junction at $(3, 2)$?

**Plan.** A route is a word with 6 R's and 4 U's, so count those. For the second part, count the
routes that pass through $(3, 2)$ with the product rule and subtract (complement rule).

**Solution.**

1. A route is fixed by choosing which 4 of its 10 steps are U: $\binom{10}{4} = 210$.
2. Routes through $(3, 2)$: get there ($3$ R, $2$ U: $\binom{5}{2} = 10$ ways), then continue to
   $(6, 4)$ ($3$ R, $2$ U again: $10$ ways). Product: $100$.
3. Routes avoiding $(3, 2)$: $210 - 100 = 110$.

```python run
from functools import lru_cache

@lru_cache(maxsize=None)
def routes(x, y, blocked=None):
    """Number of R/U routes from (0, 0) to (x, y) that avoid the point `blocked`."""
    if (x, y) == blocked or x < 0 or y < 0:
        return 0
    if x == 0 and y == 0:
        return 1
    return routes(x - 1, y, blocked) + routes(x, y - 1, blocked)

print(routes(6, 4), routes(6, 4, (3, 2)))
```

**Check.** The recursion counts routes by their last step (it came from the left or from below), which
is Pascal's rule in disguise, and it agrees with both answers.
:::

:::warning Common mistakes
1. **Permutation or combination?** Ask "does reordering give a different outcome?" A committee is a
   combination; a committee with a chair and a secretary is not (choose the people, then the roles).
2. **Dividing by $k!$ when the objects are not all distinct.** The division rule needs every outcome to
   be counted exactly $k!$ times. With repeated letters, use the multinomial coefficient instead.
3. **Stars and bars with the wrong numbers.** It is $\binom{n + k - 1}{k}$ with $n$ *kinds* and $k$
   *items*: $n - 1$ bars, not $n$. Check the case $n = 1$: there is exactly one multiset.
4. **Lower bounds handled by subtraction.** "At least one of each" means substitute $y_i = x_i - 1$
   *before* applying stars and bars; do not subtract afterwards.
5. **Overflow and floating point.** `math.factorial(100) / math.factorial(98)` produces a float and
   can lose digits. Use `math.comb`, `math.perm` or integer division `//`. Python integers never
   overflow, but in C or Java a 64-bit integer holds only up to $20!$.
6. **Forgetting $0! = 1$ and $\binom{n}{0} = 1$**, which make the edge cases of every formula work.
:::

:::quiz Quick check
- q: |
    A club of 12 people elects a president, a treasurer and a secretary (three different people). In how many ways?
  options: ["$\\binom{12}{3} = 220$", "$12 \\cdot 11 \\cdot 10 = 1320$", "$12^3 = 1728$", "$3! = 6$"]
  answer: B
  solution: |
    1. The roles are different, so the order of choice matters: this is a 3-permutation of 12 people.
    2. $P(12, 3) = 12 \cdot 11 \cdot 10 = 1320$: **B**.
    3. A counts unordered 3-person committees; each committee can fill the roles in $3! = 6$ ways, and $220 \cdot 6 = 1320$. C allows one person to hold several roles. D only counts role assignments for a fixed trio.
- q: |
    What is the coefficient of $x^2 y^3$ in $(x + y)^5$?
  options: ["5", "10", "20", "32"]
  answer: B
  solution: |
    1. By the binomial theorem the coefficient of $x^k y^{n-k}$ is $\binom{n}{k}$; here $n = 5$, $k = 2$.
    2. $\binom{5}{2} = 10$: **B**.
    3. A is the number of factors. C doubles it. D is $2^5$, the sum of all the coefficients.
- q: |
    How many different strings can be made by rearranging the letters of `LEVEL`?
  options: ["120", "30", "60", "20"]
  answer: B
  solution: |
    1. `LEVEL` has 5 letters: L twice, E twice, V once.
    2. Multinomial coefficient: $\frac{5!}{2!\,2!\,1!} = \frac{120}{4} = 30$: **B**.
    3. A ignores the repeats. C divides by only one $2!$. D is not a natural count here.
- q: |
    Which of these equal $\binom{n}{k}$ for all $0 \le k \le n$, $n \ge 1$? Select all that apply.
  type: multi
  options:
    - '$\binom{n}{n-k}$'
    - '$\binom{n-1}{k-1} + \binom{n-1}{k}$ (with out-of-range coefficients equal to 0)'
    - '$\frac{P(n,k)}{k!}$'
    - '$\frac{n^k}{k!}$'
  answer: [A, B, C]
  solution: |
    1. A is the symmetry identity: choosing $k$ to keep is choosing $n - k$ to leave.
    2. B is Pascal's rule; with the convention, it also holds at $k = 0$ and $k = n$.
    3. C is the division-rule derivation: each $k$-subset corresponds to $k!$ ordered lists.
    4. D counts ordered lists *with* repetition and divides by $k!$, which is wrong: lists with repeated entries are not counted $k!$ times. For $n = 2, k = 2$ it gives 2, but $\binom{2}{2} = 1$.
    5. So **A, B and C**.
- q: |
    How many solutions does $a + b + c = 7$ have in non-negative integers?
  options: ["$\\binom{9}{2} = 36$", "$\\binom{7}{3} = 35$", "$3^7$", "$\\binom{10}{3} = 120$"]
  answer: A
  solution: |
    1. This is stars and bars with $k = 7$ stars and $n = 3$ kinds, so $n - 1 = 2$ bars.
    2. $\binom{7 + 2}{2} = \binom{9}{2} = 36$: **A**.
    3. B chooses 3 of the 7 stars, which is not the bijection. C counts assignments of each of 7 *distinct* items to one of 3 variables. D uses 3 bars instead of 2.
:::

## Exercises

:::exercise [easy] Lattice paths
Write `lattice_paths(m, n)`, the number of routes from $(0, 0)$ to $(m, n)$ using steps right and up.

```python starter
def lattice_paths(m, n):
    pass
```

```python tests
def brute(m, n):
    if m == 0 or n == 0:
        return 1
    return brute(m - 1, n) + brute(m, n - 1)
for m in range(6):
    for n in range(6):
        assert lattice_paths(m, n) == brute(m, n), f"({m}, {n})"
assert lattice_paths(6, 4) == 210
assert lattice_paths(20, 20) == 137846528820
```

:::solution
```python
from math import comb

def lattice_paths(m, n):
    return comb(m + n, m)
```
A route is a word of $m$ R's and $n$ U's. Choosing which $m$ of the $m + n$ positions hold an R
determines the word, so there are $\binom{m+n}{m}$ routes. (The test's recursive `brute` is Pascal's
rule: the last step was R or U.)
:::
:::

:::exercise [easy] Anagrams
Write `anagrams(word)`, the number of different strings that are rearrangements of `word`, using the
multinomial coefficient (not by generating them).

```python starter
def anagrams(word):
    pass
```

```python tests
from itertools import permutations
for w in ["", "a", "ab", "aa", "abc", "banana", "level", "abcabc"]:
    assert anagrams(w) == len(set(permutations(w))), f"word {w!r}"
assert anagrams("mississippi") == 34650
```

:::solution
```python
from math import factorial
from collections import Counter

def anagrams(word):
    result = factorial(len(word))
    for count in Counter(word).values():
        result //= factorial(count)
    return result
```
`Counter` counts how often each letter occurs. Starting from $n!$ arrangements of labelled letters,
each distinct word is produced $n_1!\,n_2!\cdots$ times (permuting equal letters among themselves),
so we divide by each factorial. Integer division `//` is exact at every step: after dividing by
$n_1!\cdots n_j!$ the value is $\binom{n}{n_1, \dots, n_j, r}\cdot r!$, where $r$ counts the letters not yet
divided out, and that is an integer.
:::
:::

:::exercise [medium] Pascal's triangle by addition
Write `pascal_row(n)` returning the list $[\binom{n}{0}, \dots, \binom{n}{n}]$ using **only addition**
(Pascal's rule), with no factorials, `math.comb` or division.

```python starter
def pascal_row(n):
    pass
```

```python tests
from math import comb
for n in range(30):
    assert pascal_row(n) == [comb(n, k) for k in range(n + 1)], f"row {n}"
assert sum(pascal_row(40)) == 2**40
```

:::hint
Keep one row. To get the next, put a 1 at each end and, in between, add neighbouring pairs. Python's
`zip(row, row[1:])` gives the neighbouring pairs.
:::

:::solution
```python
def pascal_row(n):
    row = [1]
    for _ in range(n):
        row = [1] + [a + b for a, b in zip(row, row[1:])] + [1]
    return row
```
Row $m + 1$ has entries $\binom{m+1}{k} = \binom{m}{k-1} + \binom{m}{k}$ for $1 \le k \le m$, which are
the sums of neighbouring pairs of row $m$, plus a 1 at each end. Starting from row 0 = `[1]` and
applying this $n$ times gives row $n$. It uses $O(n^2)$ additions in total and never builds a number
larger than the answer, unlike $n!$.
:::
:::

:::exercise [medium] Stars and bars with lower bounds
Write `count_solutions(total, parts, minimum=0)`: the number of solutions of
$x_1 + \dots + x_{\text{parts}} = \text{total}$ in integers with every $x_i \ge \text{minimum}$.
Assume `parts >= 1`.

```python starter
def count_solutions(total, parts, minimum=0):
    pass
```

```python tests
from itertools import product
for parts in range(1, 4):
    for total in range(0, 9):
        for minimum in range(0, 3):
            brute = sum(1 for xs in product(range(minimum, total + 1), repeat=parts) if sum(xs) == total)
            assert count_solutions(total, parts, minimum) == brute, (total, parts, minimum)
assert count_solutions(10, 4) == 286
assert count_solutions(10, 4, 1) == 84
assert count_solutions(3, 4, 1) == 0, "4 parts of at least 1 cannot sum to 3"
```

:::hint
Substitute $y_i = x_i - \text{minimum}$. What does the total become? If it becomes negative, there
are no solutions.
:::

:::solution
```python
from math import comb

def count_solutions(total, parts, minimum=0):
    rest = total - parts * minimum       # what is left after giving everyone the minimum
    if rest < 0:
        return 0
    return comb(rest + parts - 1, parts - 1)
```
Setting $y_i = x_i - m$ is a bijection between solutions with $x_i \ge m$ and solutions with $y_i \ge 0$
of $y_1 + \dots + y_p = t - pm$. That has $\binom{t - pm + p - 1}{p - 1}$ solutions by stars and bars
($t - pm$ stars, $p - 1$ bars). If $t - pm < 0$ there are none; `math.comb` would return 0 for some
negative cases but raise an error for others, so the explicit check is safer.
:::
:::

:::exercise [medium] Coefficients
Write `coefficient(a, b, n, k)`, the coefficient of $x^k y^{n-k}$ in $(a x + b y)^n$, for integers
$a, b$ and $0 \le k \le n$.

```python starter
def coefficient(a, b, n, k):
    pass
```

```python tests
import sympy as sp
x, y = sp.symbols("x y")
for (a, b, n) in [(1, 1, 5), (2, -3, 5), (-1, 4, 6), (3, 2, 0)]:
    poly = sp.Poly(sp.expand((a * x + b * y) ** n), x, y)
    for k in range(n + 1):
        assert coefficient(a, b, n, k) == poly.coeff_monomial(x**k * y**(n - k)), (a, b, n, k)
assert coefficient(2, -3, 5, 3) == 720
```

:::solution
```python
from math import comb

def coefficient(a, b, n, k):
    return comb(n, k) * a**k * b**(n - k)
```
Apply the binomial theorem to $X = ax$ and $Y = by$: the term with $X^k Y^{n-k}$ is
$\binom{n}{k}(ax)^k(by)^{n-k} = \binom{n}{k} a^k b^{n-k} x^k y^{n-k}$. For $(2x - 3y)^5$ and $k = 3$:
$10 \cdot 8 \cdot 9 = 720$ (the sign is $(-3)^2 > 0$).
:::
:::

:::exercise [hard] Ranking combinations
List the $k$-subsets of $\{0, \dots, n-1\}$ as sorted tuples in lexicographic order, as
`itertools.combinations(range(n), k)` does. Write `rank(c, n)`, the position (from 0) of the sorted
tuple `c` in that list, and `unrank(r, n, k)`, the tuple at position `r`. Both must run without
generating the list. (Ranking lets you store a subset as one number, for example as an array index.)

```python starter
def rank(c, n):
    pass

def unrank(r, n, k):
    pass
```

```python tests
from itertools import combinations
for n in range(0, 8):
    for k in range(0, n + 1):
        for i, c in enumerate(combinations(range(n), k)):
            assert rank(c, n) == i, f"rank of {c} with n = {n}"
            assert unrank(i, n, k) == c, f"unrank({i}, {n}, {k})"
assert rank((45, 46, 47, 48), 49) == 211875, "the last 4-subset of 49 has rank C(49, 4) - 1"
assert unrank(0, 49, 6) == (0, 1, 2, 3, 4, 5)
```

:::hint
For `rank`: at position $i$ the tuple has element $c_i$. Every candidate $y$ that could have been
placed there instead, with previous element $< y < c_i$, starts a block of tuples that all come
earlier. How many tuples are in the block that puts $y$ at position $i$? The remaining $k - 1 - i$
elements are chosen from the $n - 1 - y$ numbers larger than $y$. For `unrank`, walk the same
blocks: skip whole blocks while $r$ is at least their size.
:::

:::solution
```python
from math import comb

def rank(c, n):
    k = len(c)
    r = 0
    prev = -1
    for i, x in enumerate(c):
        for y in range(prev + 1, x):          # smaller choices at position i
            r += comb(n - 1 - y, k - 1 - i)   # tuples that start like that
        prev = x
    return r

def unrank(r, n, k):
    result = []
    y = 0
    for i in range(k):
        while True:
            block = comb(n - 1 - y, k - 1 - i)   # tuples with y at position i
            if r < block:
                break
            r -= block
            y += 1
        result.append(y)
        y += 1
    return tuple(result)
```
Lexicographic order groups the tuples by their first element, then by their second, and so on. All
tuples whose $i$-th element is a smaller $y$ (and that agree with $c$ before position $i$) come before
$c$, and there are $\binom{n-1-y}{k-1-i}$ of them, because the rest of such a tuple is a
$(k-1-i)$-subset of the numbers above $y$. Adding these block sizes is the sum rule. `unrank` reverses
the process greedily. The total number of steps is $O(n)$ evaluations of `comb`, independent of the
huge number of tuples. This numbering is known as the **combinatorial number system**.
:::
:::

:::exercise [hard] A committee with a chair
Give a combinatorial proof that $k \binom{n}{k} = n \binom{n-1}{k-1}$ for $1 \le k \le n$. Then use it
to prove that $\sum_{k=0}^{n} k \binom{n}{k} = n\, 2^{n-1}$ for $n \ge 1$, and check both numerically.

:::hint
Count the ways to choose, from $n$ people, a committee of $k$ people with one of them as chair. Do it
"committee first, then chair", and "chair first, then the rest of the committee". For the sum, apply
the identity to each term.
:::

:::solution
**The identity.** Count pairs (committee $C$, chair $p$) with $|C| = k$ and $p \in C$, from $n$ people.

* Choose the committee ($\binom{n}{k}$ ways), then its chair from its members ($k$ ways):
  $k\binom{n}{k}$.
* Choose the chair from everyone ($n$ ways), then the other $k - 1$ members from the remaining
  $n - 1$ people ($\binom{n-1}{k-1}$ ways): $n\binom{n-1}{k-1}$.

Both count the same set, so they are equal. $\blacksquare$

**The sum.** The $k = 0$ term is 0. For $k \ge 1$ replace $k\binom{n}{k}$ by $n\binom{n-1}{k-1}$:

$$\sum_{k=1}^{n} k\binom{n}{k} = n\sum_{k=1}^{n}\binom{n-1}{k-1} = n\sum_{j=0}^{n-1}\binom{n-1}{j} = n\,2^{n-1},$$

using $\sum_j \binom{n-1}{j} = 2^{n-1}$ (all subsets of an $(n-1)$-set). Combinatorially, both sides
count committees of any size with a chair: choose the chair ($n$ ways), then any subset of the other
$n - 1$ people to join.

```python
from math import comb
print(all(k * comb(n, k) == n * comb(n - 1, k - 1) for n in range(1, 30) for k in range(1, n + 1)))
print(all(sum(k * comb(n, k) for k in range(n + 1)) == n * 2**(n - 1) for n in range(1, 30)))
```
:::
:::

:::summary
- $n!$ counts arrangements of $n$ objects; $P(n, k) = n!/(n-k)!$ counts ordered selections of $k$ different objects; $0! = 1$.
- $\binom{n}{k} = \frac{n!}{k!(n-k)!}$ counts $k$-subsets (the division rule removes the $k!$ orders). Decide by asking whether reordering gives a new outcome.
- **Pascal's rule** $\binom{n}{k} = \binom{n-1}{k-1} + \binom{n-1}{k}$ and symmetry $\binom{n}{k} = \binom{n}{n-k}$ have one-line **combinatorial proofs**: count one set in two ways.
- **Binomial theorem**: $(x+y)^n = \sum_k \binom{n}{k}x^k y^{n-k}$; substituting values gives identities such as $\sum_k \binom{n}{k} = 2^n$.
- With repetition: $n^k$ ordered, $\binom{n+k-1}{k}$ unordered (**stars and bars**); arrangements of a word with repeated letters are counted by the **multinomial coefficient** $n!/(n_1!\cdots n_r!)$.
- Compute with exact integers (`math.comb`, `math.perm`), and check formulas against `itertools` on small cases.
:::
