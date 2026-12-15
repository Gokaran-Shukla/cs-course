---
title: "Probability spaces and counting"
minutes: 80
objectives:
  - "Model a random experiment as a sample space, events and a probability function"
  - "Derive the complement rule, the union bound and inclusion-exclusion from the three axioms"
  - "Compute probabilities with equally likely outcomes using the product rule, permutations and combinations"
  - "Use the complement trick on 'at least one' problems such as the birthday problem"
  - "Check any probability you compute with a seeded Monte Carlo simulation"
---

A class has 23 students. What is the chance that two of them share a birthday? Most people
guess something small, perhaps 6% (23 out of 365). The true answer is just over 50%. The same
calculation tells a programmer how soon a hash table or a random ID generator will produce its
first **collision**: with 64-bit random IDs you can expect a repeat after about five billion of
them, not after $2^{64}$. To get answers like these right, and to know *why* intuition fails,
you need a precise language for chance. This lesson builds it from three axioms and a toolbox
of counting rules, and shows you how to check every answer with a few lines of simulation.

## Experiments, sample spaces and events

A **random experiment** is any process whose result you cannot predict for certain: rolling a
die, dealing a hand of cards, timing a network request, choosing a random pivot in quicksort.

* The **sample space** $\Omega$ (capital omega) is the set of all possible outcomes.
* An **outcome** $\omega \in \Omega$ is one complete result of the experiment.
* An **event** is a subset $A \subseteq \Omega$: a set of outcomes. We say "$A$ happens" when
  the actual outcome lies in $A$.

For one roll of a die, $\Omega = \{1, 2, 3, 4, 5, 6\}$ and "the roll is even" is the event
$A = \{2, 4, 6\}$. For two rolls, an outcome is an ordered pair, so $\Omega$ has
$6 \times 6 = 36$ elements, from $(1,1)$ to $(6,6)$.

Because events are sets, everything you learnt about sets in math-120 now speaks about chance:

| Set notation | Read as an event |
|---|---|
| $A \cup B$ | $A$ or $B$ (or both) happens |
| $A \cap B$ | both $A$ and $B$ happen |
| $A^c = \Omega \setminus A$ | $A$ does **not** happen (the **complement**) |
| $A \subseteq B$ | whenever $A$ happens, $B$ happens |
| $A \cap B = \varnothing$ | $A$ and $B$ cannot both happen: they are **disjoint** (mutually exclusive) |

Python's sets make this concrete:

```python run
from itertools import product

omega = set(product(range(1, 7), repeat=2))      # all 36 ordered pairs of two dice
A = {w for w in omega if w[0] + w[1] == 7}       # the sum is 7
B = {w for w in omega if w[0] == 6}              # the first die shows 6

print("size of omega:", len(omega))
print("A =", sorted(A))
print("A and B:", A & B)
print("A or B has", len(A | B), "outcomes")
print("not A has", len(omega - A), "outcomes")
```

## The three axioms of probability

A **probability function** $P$ assigns to each event $A$ a number $P(A)$. In 1933 Andrey
Kolmogorov showed that all of probability theory follows from three rules, the
**axioms of probability**:

1. $P(A) \ge 0$ for every event $A$.
2. $P(\Omega) = 1$: something certainly happens.
3. If $A_1, A_2, \dots$ are pairwise disjoint, then $P(A_1 \cup A_2 \cup \cdots) = P(A_1) + P(A_2) + \cdots$.

A sample space together with its events and a probability function satisfying these rules is
called a **probability space**. The axioms say nothing about *which* numbers to assign. That is
a modelling choice (a fair die, a biased coin, a network that drops 2% of packets). What the
axioms give you is a set of consequences that hold for *every* model.

:::theorem Consequences of the axioms
For any events $A$ and $B$:

* **Complement rule:** $P(A^c) = 1 - P(A)$.
* **Monotonicity:** if $A \subseteq B$ then $P(A) \le P(B)$; in particular $0 \le P(A) \le 1$.
* **Inclusion-exclusion:** $P(A \cup B) = P(A) + P(B) - P(A \cap B)$.
* **Union bound:** $P(A \cup B) \le P(A) + P(B)$, and likewise for any finite number of events.
:::

:::proof
$A$ and $A^c$ are disjoint and their union is $\Omega$, so axioms 3 and 2 give
$P(A) + P(A^c) = 1$. For monotonicity, write $B = A \cup (B \setminus A)$, a disjoint union,
so $P(B) = P(A) + P(B \setminus A) \ge P(A)$ by axiom 1. For inclusion-exclusion, split
$A \cup B$ into the disjoint pieces $A$ and $B \setminus A$, and split $B$ into the disjoint
pieces $A \cap B$ and $B \setminus A$. Then $P(A \cup B) = P(A) + P(B \setminus A)$ and
$P(B \setminus A) = P(B) - P(A \cap B)$. The union bound follows because $P(A \cap B) \ge 0$.
:::

The union bound looks crude, but computer scientists use it constantly: "each of $n$ servers
fails with probability at most $p$, so the chance that *any* fails is at most $np$", with no
assumption at all about how the failures are related.

## Equally likely outcomes: probability as counting

When $\Omega$ is finite and every outcome is equally likely (a fair die, a well-shuffled deck,
a uniformly random password), the axioms force

$$
P(A) = \frac{|A|}{|\Omega|} = \frac{\text{number of outcomes in } A}{\text{total number of outcomes}}.
$$

This is the **naive definition of probability**. It turns probability into counting. With the
sets from the first code block:

```python run
from itertools import product
from fractions import Fraction

omega = list(product(range(1, 7), repeat=2))

def P(event):
    """Probability of an event (a test on outcomes) when all outcomes are equally likely."""
    return Fraction(sum(1 for w in omega if event(w)), len(omega))

for s in range(2, 13):
    print(f"P(sum = {s:2d}) = {P(lambda w: w[0] + w[1] == s)}")
print("P(at least one 6) =", P(lambda w: 6 in w))
```

`Fraction` keeps the answers exact, which is useful when you want to compare with a formula.
Notice that the sums 2 to 12 are **not** equally likely, even though the 36 ordered pairs are.
Choosing a sample space whose outcomes really are equally likely is half the battle.

:::warning The naive definition needs equally likely outcomes
"Either it rains tomorrow or it doesn't, so the chance is 1/2" is the classic misuse. The rule
$|A|/|\Omega|$ is valid only when each outcome is equally likely. If you treated the 11 possible
sums of two dice as equally likely, you would say $P(\text{sum} = 7) = 1/11$ instead of the
correct $6/36 = 1/6$.
:::

## Counting tools

For a deck of 52 cards you cannot list every outcome by hand, so you need counting rules. You
met them in discrete mathematics; here is the summary you will use throughout this module.

**The product rule.** If an experiment has $k$ stages, with $n_1$ choices at the first, $n_2$
at the second, and so on (the number of choices at each stage not depending on earlier
choices), the number of outcomes is $n_1 n_2 \cdots n_k$.

Choosing $k$ items from $n$ distinct items gives four cases:

| | order matters | order does not matter |
|---|---|---|
| **with replacement** | $n^k$ | $\binom{n+k-1}{k}$ |
| **without replacement** | $n(n-1)\cdots(n-k+1) = \dfrac{n!}{(n-k)!}$ | $\dbinom{n}{k} = \dfrac{n!}{k!\,(n-k)!}$ |

The number $\binom{n}{k}$, read "$n$ choose $k$", is a **binomial coefficient**: the number of
$k$-element subsets of an $n$-element set. An ordered selection without replacement is a
**permutation** (`math.perm` in Python) and an unordered one is a **combination**
(`math.comb`).

```python run
import math

print("5-card hands from 52 cards:", math.comb(52, 5))
print("ordered podiums (gold, silver, bronze) from 8 runners:", math.perm(8, 3))
print("4-digit PINs:", 10**4)
print("ways to put 3 identical balls in 5 boxes:", math.comb(5 + 3 - 1, 3))
```

The bottom-right entry of the table is the one you will use most, because a poker hand, a
committee or a random subset of a dataset is unordered. The trick when counting a complicated
event is to build each outcome by a **sequence of choices**, so that every outcome is produced
exactly once, and multiply.

:::example A full house
**Problem.** You are dealt 5 cards from a well-shuffled 52-card deck. What is the probability
of a **full house**: three cards of one rank and two of another (for example three kings and
two 7s)?

**Plan.** Every 5-card subset is equally likely, so $|\Omega| = \binom{52}{5}$. Build a full
house by a sequence of choices and use the product rule.

**Solution.**

1. Choose the rank of the triple: 13 ways.
2. Choose 3 of the 4 suits of that rank: $\binom{4}{3} = 4$ ways.
3. Choose the rank of the pair, different from the triple's: 12 ways.
4. Choose 2 of its 4 suits: $\binom{4}{2} = 6$ ways.
5. So $|A| = 13 \cdot 4 \cdot 12 \cdot 6 = 3744$ and
   $P(\text{full house}) = 3744 / 2\,598\,960 \approx 0.00144$, about 1 hand in 694.

**Check.** Steps 1 and 3 are ordered on purpose: "kings full of 7s" and "7s full of kings" are
different hands, so the ranks play different roles and $13 \times 12$ is right. (Writing
$\binom{13}{2}$ there would undercount by a factor 2.) A brute-force count over all 2.6 million
hands confirms it:

```python run
import math
from itertools import combinations
from collections import Counter

deck = [(rank, suit) for rank in range(13) for suit in range(4)]
full_houses = 0
for hand in combinations(deck, 5):
    counts = sorted(Counter(r for r, s in hand).values())
    if counts == [2, 3]:
        full_houses += 1
print("full houses:", full_houses)
print("probability:", full_houses / math.comb(52, 5))
```
:::

## "At least one": the complement trick and the birthday problem

Events of the form "at least one ..." are usually messy to count directly, because "at least
one" splits into "exactly one, or exactly two, or ...". Their complement, "none", is often a
single clean product. So compute $P(\text{none})$ and use $P(\text{at least one}) = 1 - P(\text{none})$.

:::example The birthday problem
**Problem.** Ignore leap years and assume each of the 365 birthdays is equally likely and
independent of the others. In a group of $n$ people, what is the probability that at least two
share a birthday? How large must $n$ be for this to exceed $1/2$?

**Plan.** An outcome is the ordered list of $n$ birthdays, so $|\Omega| = 365^n$ by the product
rule, all equally likely. Count the complement: lists with **all birthdays different**.

**Solution.**

1. The first person can have any of 365 days, the second any of the remaining 364, the third
   363, and so on. So the number of lists with no repeat is
   $365 \cdot 364 \cdots (365 - n + 1)$, an ordered selection without replacement.
2. Hence

   $$
   P(\text{no shared birthday}) = \frac{365 \cdot 364 \cdots (365-n+1)}{365^n} = \prod_{k=0}^{n-1} \left(1 - \frac{k}{365}\right).
   $$

3. And $P(\text{shared birthday}) = 1 - \prod_{k=0}^{n-1} (1 - k/365)$.

```python run
def p_shared(n, days=365):
    p_none = 1.0
    for k in range(n):
        p_none *= (days - k) / days
    return 1 - p_none

for n in (10, 20, 23, 30, 50, 70):
    print(f"n = {n:2d}: P(shared) = {p_shared(n):.4f}")

n = 1
while p_shared(n) < 0.5:
    n += 1
print("smallest n with P > 1/2:", n)
```

**Check.** With $n = 23$ the probability is $0.5073$. It is so large because what matters is
the number of **pairs** of people, $\binom{23}{2} = 253$, and each pair has a $1/365$ chance of
matching. Using $1 - x \approx e^{-x}$ for small $x$ gives the handy approximation
$P(\text{shared}) \approx 1 - e^{-n(n-1)/(2N)}$ for $N$ equally likely values, which is about
$0.50$ for $n = 23$, $N = 365$.
:::

The same approximation is the "birthday bound" of hashing and cryptography: with $N$ possible
hash values, a collision becomes likely after roughly $\sqrt{N}$ items. For $N = 2^{64}$ that is
about $\sqrt{2 \ln 2}\cdot 2^{32} \approx 5 \times 10^9$, which is why 64-bit random IDs are not
safe for very large systems and why secure hash functions use at least 256 bits.

## Checking answers by simulation

A **Monte Carlo simulation** estimates a probability by running the experiment many times on a
computer and counting how often the event happens. It is the best habit you can form in this
module: whenever you derive a formula, simulate it. If the two disagree, one of them is wrong.

NumPy's random number **generator** produces the randomness. Always create it with a
**seed**, a fixed starting number, so that the "random" results are the same every time you
run the code. That makes your work reproducible and your bugs repeatable.

```python run
import numpy as np

rng = np.random.default_rng(2026)          # seeded: same output on every run
trials, n = 100_000, 23

birthdays = rng.integers(0, 365, size=(trials, n))   # one row per simulated class
sorted_b = np.sort(birthdays, axis=1)
has_repeat = (np.diff(sorted_b, axis=1) == 0).any(axis=1)

print("simulated P(shared) for n = 23:", has_repeat.mean())
print("exact value:                    0.5073")
```

Sorting each row puts equal birthdays next to each other, so a zero difference between
neighbours means a repeat. The estimate lands within about $0.003$ of the exact answer. In
lesson 5 you will see exactly how close a simulation with $m$ trials should be: the typical
error shrinks like $1/\sqrt{m}$.

:::aside Inclusion-exclusion for many events
For three events, $P(A \cup B \cup C) = P(A) + P(B) + P(C) - P(A\cap B) - P(A \cap C) - P(B \cap C) + P(A \cap B \cap C)$,
and in general you add the single events, subtract the pairs, add the triples, and so on. A
famous application is the **matching problem**: $n$ letters are put at random into $n$
addressed envelopes. Let $A_i$ be "letter $i$ is in its own envelope". Any $k$ particular
letters are all correct with probability $(n-k)!/n!$, and there are $\binom{n}{k}$ ways to pick
them, so the $k$-th term of inclusion-exclusion is $\binom{n}{k}(n-k)!/n! = 1/k!$. Hence

$$
P(\text{no letter is correct}) = \sum_{k=0}^{n} \frac{(-1)^k}{k!} \;\longrightarrow\; \frac{1}{e} \approx 0.3679,
$$

almost independent of $n$. You will prove this in an exercise.
:::

:::warning Common mistakes
1. **Treating unequal outcomes as equal.** Check that your sample space's outcomes really are
   equally likely before using $|A|/|\Omega|$. Ordered pairs of dice are; sums are not.
2. **Mixing ordered and unordered counts.** If $|\Omega|$ counts unordered hands, $|A|$ must
   count unordered hands too. Dividing an ordered count by an unordered one gives nonsense
   (sometimes a "probability" above 1, which is a gift: it tells you something is wrong).
3. **Double counting.** "Choose an ace, then choose 4 more cards" counts a hand with two aces
   twice. Build each outcome by a sequence of choices that produces it **exactly once**, or
   use the complement.
4. **Adding probabilities of events that overlap.** $P(A \cup B) = P(A) + P(B)$ only for
   disjoint events. Otherwise subtract $P(A \cap B)$.
5. **Unseeded simulations.** A simulation without a seed gives a different number every run,
   so you cannot tell whether a change in the output came from your edit or from chance.
:::

:::quiz Quick check
- q: "Two fair dice are rolled. What is $P(\\text{sum} = 8)$?"
  options: ['$1/11$', '$5/36$', '$1/6$', '$4/36$']
  answer: B
  solution: |
    1. The 36 ordered pairs are equally likely.
    2. The pairs with sum 8 are (2,6), (3,5), (4,4), (5,3), (6,2): 5 of them.
    3. So the probability is **5/36**. Option A wrongly treats the 11 sums as equally likely; D forgets that (2,6) and (6,2) are different outcomes, or forgets (4,4).
- q: "Which statements follow from the axioms for any events $A$, $B$? Select all that apply."
  type: multi
  options: ['$P(A^c) = 1 - P(A)$', '$P(A \cup B) = P(A) + P(B)$', '$P(A \cup B) \le P(A) + P(B)$', '$P(A \cap B) = P(A)P(B)$']
  answer: [A, C]
  solution: |
    1. A is the complement rule, proved from axioms 2 and 3.
    2. B holds only when $A$ and $B$ are disjoint; in general you must subtract $P(A \cap B)$.
    3. C is the union bound, true because $P(A \cap B) \ge 0$.
    4. D is the definition of independence (lesson 2), which is a special property, not a consequence of the axioms.
- q: "How many 5-card hands contain exactly 2 aces?"
  options: ['$\binom{4}{2}\binom{48}{3}$', '$\binom{4}{2}\binom{50}{3}$', '$4 \cdot 3 \cdot \binom{48}{3}$', '$\binom{52}{2}\binom{48}{3}$']
  answer: A
  solution: |
    1. Choose which 2 of the 4 aces: $\binom{4}{2} = 6$ ways.
    2. Choose the other 3 cards from the 48 non-aces (so that there are not more aces): $\binom{48}{3}$ ways.
    3. Multiply: **A**, which equals 103,776. B allows more aces among the other cards; C counts the aces in order, so each hand twice; D chooses the "aces" from the whole deck.
- q: "Using the complement, what is the probability of at least one head in 5 fair coin tosses?"
  options: ['$5/32$', '$1/2$', '$31/32$', '$5/2$']
  answer: C
  solution: |
    1. The complement of "at least one head" is "no heads": all 5 tosses are tails.
    2. $P(\text{no heads}) = (1/2)^5 = 1/32$.
    3. So $P(\text{at least one head}) = 1 - 1/32 = $ **31/32**. A counts "exactly one head"; D adds $1/2$ five times, which ignores overlaps and exceeds 1.
:::

## Exercises

:::exercise [easy] Sums of two dice
Write `prob_sum(s)` that returns, as an exact `Fraction`, the probability that two fair dice
add up to `s`. It should return `Fraction(0)` for impossible sums.

```python starter
from fractions import Fraction
from itertools import product

def prob_sum(s):
    # count the ordered pairs (a, b) with a + b == s
    pass
```

```python tests
from fractions import Fraction
assert prob_sum(7) == Fraction(1, 6), "P(sum = 7) should be 1/6"
assert prob_sum(2) == Fraction(1, 36), "only (1, 1) gives 2"
assert prob_sum(12) == Fraction(1, 36)
assert prob_sum(13) == 0 and prob_sum(1) == 0, "impossible sums have probability 0"
assert sum(prob_sum(s) for s in range(2, 13)) == 1, "the probabilities must add up to 1"
```

:::solution
```python
from fractions import Fraction
from itertools import product

def prob_sum(s):
    hits = sum(1 for a, b in product(range(1, 7), repeat=2) if a + b == s)
    return Fraction(hits, 36)
```
The 36 ordered pairs are equally likely, so the probability is the number of pairs with the
right sum over 36. The last test is axiom 2 in disguise: the events "sum = $s$" for
$s = 2, \dots, 12$ are disjoint and cover $\Omega$.
:::
:::

:::exercise [easy] The Chevalier de Méré's bet
In the 1650s the gambler Antoine Gombaud (the Chevalier de Méré) asked Pascal why betting on
"at least one 6 in 4 rolls of a die" made money. Write `at_least_one_six(n)`, the probability
of at least one 6 in `n` rolls of a fair die, and `smallest_n()`, the smallest `n` for which it
exceeds $1/2$.

```python starter
def at_least_one_six(n):
    pass

def smallest_n():
    pass
```

```python tests
assert abs(at_least_one_six(1) - 1/6) < 1e-12
assert abs(at_least_one_six(4) - 0.5177469135802468) < 1e-9, "use the complement: 1 - (5/6)**n"
assert smallest_n() == 4
```

:::solution
```python
def at_least_one_six(n):
    return 1 - (5 / 6) ** n

def smallest_n():
    n = 1
    while at_least_one_six(n) <= 0.5:
        n += 1
    return n
```
"No 6 in $n$ rolls" means each roll is one of 5 faces, so it has $5^n$ of the $6^n$ equally
likely outcomes: probability $(5/6)^n$. The complement gives $1 - (5/6)^n$, which is $0.4213$
for $n = 3$ and $0.5177$ for $n = 4$. De Méré's second bet, at least one double 6 in 24 rolls
of two dice, has probability $1 - (35/36)^{24} \approx 0.4914$ and lost him money.
:::
:::

:::exercise [medium] Birthdays on other planets
Write `p_shared(n, days)` for the probability that among `n` people at least two share a
birthday when a year has `days` equally likely days, and `half_point(days)` for the smallest `n`
with `p_shared(n, days) >= 0.5`. Remember that if `n > days` a repeat is certain.

```python starter
def p_shared(n, days):
    pass

def half_point(days):
    pass
```

```python tests
assert abs(p_shared(23, 365) - 0.5072972343239854) < 1e-9
assert p_shared(1, 365) == 0
assert p_shared(366, 365) == 1, "pigeonhole: 366 people must share"
assert half_point(365) == 23
assert half_point(687) == 32, "a Martian year has about 687 days"
assert half_point(2) == 2
```

:::hint
Multiply the probabilities $(days - k)/days$ for $k = 0, \dots, n-1$. If $n > days$ one of the
factors is 0, which automatically gives probability 1.
:::

:::solution
```python
def p_shared(n, days):
    p_none = 1.0
    for k in range(n):
        p_none *= (days - k) / days
    return 1 - p_none

def half_point(days):
    n = 1
    while p_shared(n, days) < 0.5:
        n += 1
    return n
```
The product counts ordered lists of distinct birthdays over all lists. When $n > days$ the
factor with $k = days$ is $0$, so the pigeonhole principle is built in. Setting the
approximation $1 - e^{-n(n-1)/(2\,days)}$ equal to $1/2$ gives $n(n-1) = 2\ln 2 \cdot days$, so
$n \approx \tfrac12 + \sqrt{2 \ln 2 \cdot days}$, roughly $1.18\sqrt{days}$. For 365 days that is
$23.0$ and for 687 it is $31.4$, matching the exact answers 23 and 32.
:::
:::

:::exercise [medium] Two pair
In poker, **two pair** means two cards of one rank, two cards of another rank and a fifth card
of a third rank (for example 9, 9, 4, 4, K). Write `two_pair()` that returns the probability as
an exact `Fraction`, using counting, not brute force.

```python starter
from fractions import Fraction
from math import comb

def two_pair():
    pass
```

```python tests
from fractions import Fraction
assert two_pair() == Fraction(123552, 2598960), "expected 123552 two-pair hands out of C(52,5)"
```

:::hint
The two pairs play the **same** role (unlike the triple and pair of a full house), so choose
their ranks together with $\binom{13}{2}$. Then choose suits for each pair, then the rank and
suit of the fifth card, which must avoid both pair ranks.
:::

:::solution
```python
from fractions import Fraction
from math import comb

def two_pair():
    ranks_of_pairs = comb(13, 2)          # which two ranks are paired
    suits = comb(4, 2) ** 2               # suits for each pair
    kicker = 11 * 4                       # fifth card: one of 11 other ranks, any suit
    return Fraction(ranks_of_pairs * suits * kicker, comb(52, 5))
```
$\binom{13}{2} \cdot 6^2 \cdot 44 = 78 \cdot 36 \cdot 44 = 123\,552$, so the probability is about
$0.0475$. A common wrong answer uses $13 \times 12$ for the pair ranks, which counts "9s and 4s"
and "4s and 9s" as different hands and doubles the count. Another uses $\binom{48}{1}$ for the
kicker, which lets the fifth card complete a full house.
:::
:::

:::exercise [hard] The matching problem
`n` letters are placed in `n` envelopes uniformly at random. Write `p_no_match(n)` that returns
the exact probability (a `Fraction`) that **no** letter is in its own envelope, using the
inclusion-exclusion formula from the aside. Then write `brute(n)` that computes the same
probability by checking all permutations with `itertools.permutations`, so the tests can
compare the two.

```python starter
from fractions import Fraction
from math import factorial
from itertools import permutations

def p_no_match(n):
    pass

def brute(n):
    pass
```

```python tests
from fractions import Fraction
from math import e
for n in range(1, 8):
    assert p_no_match(n) == brute(n), f"formula and brute force disagree for n = {n}"
assert p_no_match(3) == Fraction(1, 3)
assert abs(float(p_no_match(20)) - 1 / e) < 1e-15, "the limit is 1/e"
```

:::hint
`brute`: count the permutations `p` of `range(n)` with `p[i] != i` for every `i`, and divide by
`n!`. `p_no_match`: the sum of $(-1)^k / k!$ for $k = 0, \dots, n$, using `Fraction(1, factorial(k))`.
:::

:::solution
```python
from fractions import Fraction
from math import factorial
from itertools import permutations

def p_no_match(n):
    return sum(Fraction((-1) ** k, factorial(k)) for k in range(n + 1))

def brute(n):
    good = sum(1 for p in permutations(range(n)) if all(p[i] != i for i in range(n)))
    return Fraction(good, factorial(n))
```
By inclusion-exclusion, $P(\text{at least one match}) = \sum_{k=1}^{n} (-1)^{k+1} \binom{n}{k}\frac{(n-k)!}{n!} = \sum_{k=1}^n \frac{(-1)^{k+1}}{k!}$,
and the complement gives the formula. A permutation with no fixed point is a **derangement**:
for $n = 3$ only $(1,2,0)$ and $(2,0,1)$ qualify, so $2/6 = 1/3$. The series is the Taylor series
of $e^{-1}$, which converges so fast that $n = 10$ already agrees with $1/e$ to 7 decimal places.
:::
:::

:::exercise [hard] A reproducible simulation
Write `simulate_shared(n, trials, seed)` that estimates the birthday probability for `n` people
(365 days) by simulation with `np.random.default_rng(seed)`. It must return the fraction of
simulated groups with a repeated birthday, and the same seed must always give the same answer.

```python starter
import numpy as np

def simulate_shared(n, trials, seed):
    rng = np.random.default_rng(seed)
    pass
```

```python tests
est = simulate_shared(23, 20000, seed=1)
assert abs(est - 0.5073) < 0.02, f"estimate {est} is too far from 0.5073"
assert simulate_shared(23, 5000, seed=7) == simulate_shared(23, 5000, seed=7), "same seed must give same result"
assert simulate_shared(1, 1000, seed=3) == 0, "one person cannot share"
assert abs(simulate_shared(40, 20000, seed=2) - 0.8912) < 0.02
```

:::hint
Draw a `(trials, n)` array of integers in `[0, 365)`. A row has a repeat exactly when its number
of distinct values is less than `n`; sorting each row and looking for a zero in `np.diff` is a
fast way to test that for every row at once.
:::

:::solution
```python
import numpy as np

def simulate_shared(n, trials, seed):
    rng = np.random.default_rng(seed)
    b = np.sort(rng.integers(0, 365, size=(trials, n)), axis=1)
    if n < 2:
        return 0.0
    return float((np.diff(b, axis=1) == 0).any(axis=1).mean())
```
Each row is one simulated group. After sorting, equal birthdays are neighbours, so a zero in the
row's differences marks a repeat; `.mean()` of a Boolean array is the fraction of `True`s.
With 20,000 trials the estimate typically lies within about $0.0035$ of the truth (lesson 5 will
show why), so the test's tolerance of $0.02$ is generous. The exact value for 40 people is
$0.8912$.
:::
:::

:::summary
- A **probability space** has a sample space $\Omega$ of outcomes, events (subsets of $\Omega$) and a probability function obeying three **axioms**: non-negativity, $P(\Omega) = 1$ and additivity for disjoint events.
- From the axioms: the **complement rule** $P(A^c) = 1 - P(A)$, **inclusion-exclusion** $P(A\cup B) = P(A) + P(B) - P(A \cap B)$ and the **union bound**.
- With finitely many **equally likely** outcomes, $P(A) = |A|/|\Omega|$, so probability becomes counting; check that the outcomes really are equally likely.
- Count with the **product rule**, permutations $n!/(n-k)!$ and combinations $\binom{n}{k}$; build each outcome by a sequence of choices that produces it exactly once.
- For "at least one" events, compute the complement "none". The **birthday problem**: 23 people give a better than even chance of a shared birthday, and $N$ hash values collide after about $\sqrt{N}$ items.
- Check every result with a **seeded Monte Carlo simulation**.
:::
