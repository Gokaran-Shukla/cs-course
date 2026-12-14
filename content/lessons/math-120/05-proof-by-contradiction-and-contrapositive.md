---
title: "Proof by contradiction and contrapositive"
minutes: 70
objectives:
  - "Prove an implication by proving its contrapositive"
  - "Structure a proof by contradiction and say exactly what is being assumed"
  - "Prove that the square root of 2 is irrational and that there are infinitely many primes"
  - "Choose between direct proof, contrapositive and contradiction for a given statement"
---

Is $\sqrt2$ a fraction? Your calculator shows $1.4142135623730951$, which *is* a fraction
($14142135623730951 / 10^{16}$), but only an approximation. Perhaps some cleverer fraction, with a
denominator in the billions, hits $\sqrt2$ exactly? A computer could search denominators up to a
billion, or a trillion, and find nothing, and still not have answered the question, because there
are infinitely many denominators to try. Around 2,400 years ago, Greek mathematicians settled it
for every denominator at once with a short, beautiful argument: they assumed $\sqrt2$ *is* a
fraction and showed that this leads to nonsense. That argument, **proof by contradiction**, and
its gentler cousin, **proof by contrapositive**, are the subject of this lesson. With them you will
also prove one of the oldest theorems in mathematics: there is no largest prime.

## Proof by contrapositive

In lesson 1 you saw that an implication and its contrapositive are logically equivalent:
$$p \to q \;\equiv\; \neg q \to \neg p.$$
So to prove "if $P$ then $Q$", you may instead prove "if not $Q$ then not $P$". This is a
**proof by contrapositive**. It helps whenever $\neg Q$ gives you something concrete to work with
and $P$ does not.

:::important The template for a proof by contrapositive of $\forall x\, (P(x) \to Q(x))$
1. Say what you are doing: "We prove the contrapositive."
2. Let $x$ be arbitrary and **assume $\neg Q(x)$**.
3. Work directly (as in lesson 4) to reach **$\neg P(x)$**.
4. Conclude: "so $\neg Q(x) \to \neg P(x)$, and hence $P(x) \to Q(x)$." $\blacksquare$
:::

:::example If $n^2$ is even, then $n$ is even
**Problem.** Prove that for every integer $n$, if $n^2$ is even then $n$ is even.

**Plan.** A direct proof would start "$n^2 = 2k$" and then need to take a square root, which
leads nowhere: $n = \sqrt{2k}$ tells us nothing about parity. The contrapositive is "if $n$ is
odd then $n^2$ is odd", which starts from something we can unpack: $n = 2k + 1$.

**Solution.**

```python run
# test: among n in a big range, every n with n^2 even is itself even
print(all(n % 2 == 0 for n in range(-1000, 1001) if (n * n) % 2 == 0))
```

1. We prove the contrapositive: if $n$ is not even, then $n^2$ is not even. Since every integer is
   even or odd but not both, "not even" means "odd".
2. Let $n$ be odd: $n = 2k + 1$ for some integer $k$.
3. Then $n^2 = 4k^2 + 4k + 1 = 2(2k^2 + 2k) + 1$, which is odd (this is lesson 4's first example).
4. So "$n$ odd $\to$ $n^2$ odd", and therefore "$n^2$ even $\to$ $n$ even". $\blacksquare$

**Check.** Do not confuse this with the *converse* "if $n$ is even then $n^2$ is even", which is
also true but is a different statement. Together they give: $n$ is even **if and only if** $n^2$
is even. You will need this lemma in a moment.
:::

## Proof by contradiction

A **contradiction** is a statement that cannot be true, such as $R \land \neg R$ ("$x$ is even
and $x$ is odd"), or "$0 = 1$". The idea of **proof by contradiction** (also called *reductio ad
absurdum*, "reduction to absurdity"):

To prove a statement $S$, assume $\neg S$ and deduce a contradiction. Since true assumptions
cannot lead to false conclusions, $\neg S$ must be false, so $S$ is true.

In the language of lesson 1: the formula $(\neg S \to \text{F}) \to S$ is a tautology. Check it:

```python run
from itertools import product
implies = lambda a, b: (not a) or b
F = False
print("(not S -> False) -> S is a tautology:",
      all(implies(implies(not S, F), S) for S in [True, False]))
# And the 'if-then' version: assuming P and not Q leads to a contradiction  =>  P -> Q
print("(P and not Q -> False) -> (P -> Q) is a tautology:",
      all(implies(implies(P and not Q, F), implies(P, Q)) for P, Q in product([True, False], repeat=2)))
```

:::important The template for a proof by contradiction of $S$
1. Say what you are doing: "Suppose, for contradiction, that $\neg S$."
2. **Write $\neg S$ out explicitly and correctly** (use lesson 2's rules if $S$ has quantifiers).
3. Reason from that assumption, using definitions and known facts.
4. Reach a contradiction: some statement and its negation, or an impossibility like $1 < 0$.
5. Conclude: "This contradiction shows that $\neg S$ is false, so $S$ holds." $\blacksquare$

For an implication $P \to Q$, the negation is $P \land \neg Q$, so you **assume both $P$ and
$\neg Q$** and derive a contradiction.
:::

Contradiction is powerful when the statement is "negative" (something is *not* rational, there
is *no* largest element, a solution does *not* exist): the negation is "positive" and hands you an
object to work with.

:::example There is no largest integer
**Problem.** Prove that there is no largest integer.

**Plan.** "No largest integer" is a negative statement; its negation "there *is* a largest
integer" gives us a specific number to examine.

**Solution.**

1. Suppose, for contradiction, that there is a largest integer. Call it $N$. So $n \le N$ for
   every integer $n$.
2. $N + 1$ is an integer, so by step 1, $N + 1 \le N$.
3. Subtracting $N$ from both sides gives $1 \le 0$, which is false.
4. This contradiction shows that no largest integer exists. $\blacksquare$

**Check.** Every step except the assumption was a valid deduction, so the assumption is what
failed. Note that step 2 used the assumption on a cleverly chosen object, $N + 1$. Choosing what
to feed the assumption is the creative part of most contradiction proofs.
:::

## The square root of 2 is irrational

First, the evidence. If $\sqrt2 = p/q$ then $p^2 = 2q^2$. Search every denominator up to 100,000
for an integer $p$ that works, recording the near misses:

```python run
from math import isqrt
exact, best = [], []
for q in range(1, 100_001):
    p = isqrt(2 * q * q)          # largest p with p^2 <= 2q^2
    for cand in (p, p + 1):
        diff = cand * cand - 2 * q * q
        if diff == 0:
            exact.append((cand, q))
        if abs(diff) == 1:
            best.append((cand, q))
print("exact fractions p/q with q <= 100000:", exact)
print("closest possible misses, |p^2 - 2q^2| = 1:", best[:8])
print("99/70 =", 99 / 70, " sqrt(2) =", 2 ** 0.5)
```

The best fractions, like $\frac{99}{70}$ and $\frac{577}{408}$, miss by the smallest amount
possible: $p^2 - 2q^2 = \pm 1$, never $0$. Evidence, but only for $q \le 100{,}000$. Now the proof
for all $q$.

:::theorem
$\sqrt2$ is irrational.
:::

:::proof
Suppose, for contradiction, that $\sqrt2$ is rational. Then $\sqrt2 = \frac{p}{q}$ for some
integers $p, q$ with $q \ne 0$. By cancelling common factors, we may assume the fraction is in
**lowest terms**: $p$ and $q$ have no common factor greater than 1.

1. Squaring, $2 = \frac{p^2}{q^2}$, so $p^2 = 2q^2$.
2. So $p^2$ is even (it is 2 times the integer $q^2$).
3. By the lemma proved above (if $n^2$ is even then $n$ is even), $p$ is even: $p = 2k$ for some
   integer $k$.
4. Substituting, $(2k)^2 = 2q^2$, so $4k^2 = 2q^2$, so $q^2 = 2k^2$.
5. So $q^2$ is even, and by the same lemma $q$ is even.
6. Now $p$ and $q$ are both even, so 2 is a common factor, contradicting lowest terms.

This contradiction shows that $\sqrt2$ is not rational. $\blacksquare$
:::

Three remarks make this proof really yours.

* **Why may we assume lowest terms?** Any fraction can be reduced: divide $p$ and $q$ by their
  greatest common divisor. Reducing does not change the value, so if $\sqrt2$ equals *some*
  fraction, it equals one in lowest terms.
* **Where exactly does $\sqrt 2$ matter?** Try the same proof for $\sqrt4$: $p^2 = 4q^2$ gives $p$
  even, $p = 2k$, then $4k^2 = 4q^2$, so $q^2 = k^2$. Nothing forces $q$ to be even, and no
  contradiction appears. Good: $\sqrt4 = \frac21$ *is* rational. A proof method that "proved"
  something false would be broken; testing your proof on a case where the claim fails is an
  excellent check.
* **Floating point is not maths.** In Python, `(2 ** 0.5) ** 2` prints `2.0000000000000004`.
  Computers store a nearby fraction with a power-of-2 denominator, which is why `0.1 + 0.2 == 0.3`
  is `False`. The theorem explains why no exact binary (or decimal) representation of $\sqrt2$
  can exist.

```python run
from fractions import Fraction
print((2 ** 0.5) ** 2)                 # not exactly 2
print(Fraction(2 ** 0.5))              # the exact fraction the computer actually stores
print(Fraction(2 ** 0.5) ** 2 == 2)    # False, as the theorem guarantees
```

## There are infinitely many primes

Euclid's proof, from his *Elements* (around 300 BC), is perhaps the most famous proof by
contradiction of all. It needs one lemma.

:::theorem Lemma
Every integer $n \ge 2$ has a prime divisor. In fact, its smallest divisor $d \ge 2$ is prime.
:::

:::proof
Let $n \ge 2$, and let $d$ be the smallest integer $\ge 2$ that divides $n$ (there is one, since
$n$ divides itself). Suppose, for contradiction, that $d$ is not prime. Then $d$ has a divisor $e$
with $2 \le e < d$. Since $e \mid d$ and $d \mid n$, transitivity (lesson 4) gives $e \mid n$. So
$e$ is a divisor of $n$ that is $\ge 2$ and smaller than $d$, contradicting the choice of $d$ as
the smallest. Hence $d$ is prime. $\blacksquare$
:::

:::theorem Euclid
There are infinitely many prime numbers.
:::

:::proof
Suppose, for contradiction, that there are only finitely many primes. List them all:
$p_1, p_2, \dots, p_k$. Consider the number
$$N = p_1 p_2 \cdots p_k + 1.$$
Since $N \ge 2 + 1 \ge 2$, the lemma says $N$ has a prime divisor $p$. Because our list contains
every prime, $p = p_i$ for some $i$. Now $p_i$ divides the product $p_1 p_2 \cdots p_k$, and
$p_i \mid N$, so $p_i$ divides their difference: $p_i \mid N - p_1 \cdots p_k = 1$. But no prime
divides 1 (primes are at least 2). This contradiction shows that the list cannot contain every
prime, so there are infinitely many primes. $\blacksquare$
:::

The step "$p_i$ divides their difference" is lesson 4's theorem about combinations: if $a \mid b$
and $a \mid c$ then $a \mid b - c$.

:::example Euclid's numbers are not always prime
**Problem.** A common misreading of Euclid's proof is "$p_1 p_2 \cdots p_k + 1$ is always a new
prime." Test this with the first few primes.

**Plan.** Compute $N_k = 2 \cdot 3 \cdot 5 \cdots p_k + 1$ for $k = 1, 2, \dots$ and factor it.

**Solution.**

```python run
def smallest_prime_factor(n):
    d = 2
    while d * d <= n:
        if n % d == 0:
            return d
        d += 1
    return n            # no divisor up to sqrt(n): n itself is prime

primes = [2, 3, 5, 7, 11, 13, 17]
product = 1
for k, p in enumerate(primes, start=1):
    product *= p
    N = product + 1
    d = smallest_prime_factor(N)
    status = "prime" if d == N else f"= {d} * {N // d}"
    print(f"k = {k}: N = {N:7} {status}")
```

1. $N_1 = 3$, $N_2 = 7$, $N_3 = 31$, $N_4 = 211$, $N_5 = 2311$ are prime.
2. $N_6 = 30031 = 59 \times 509$ is **not** prime.
3. Notice $59$ and $509$ are not among $2, 3, 5, 7, 11, 13$: they are new primes.

**Check.** That is exactly what the proof says: $N$ need not be prime, but its prime factors
cannot be on the list. In the proof, the list was (by the false assumption) *all* the primes, so
there was nowhere for those factors to come from: the contradiction.
:::

## Choosing a method

All three methods prove the same kinds of statement; they differ in what they let you assume.

| Method | To prove $P \to Q$, assume... | ...and reach | Good when |
|---|---|---|---|
| direct | $P$ | $Q$ | $P$ unpacks into something useful |
| contrapositive | $\neg Q$ | $\neg P$ | $\neg Q$ is more concrete than $P$ |
| contradiction | $P$ and $\neg Q$ | any contradiction | the claim is "negative" (no..., not..., infinitely many...) |

A practical order of attack: **try direct first**. If you get stuck because the hypothesis gives
you nothing to grip (like $n^2 = 2k$), **try the contrapositive**. If the statement says something
does *not* exist or is *not* possible, **try contradiction**.

Contradiction is the most flexible (you get two assumptions, $P$ and $\neg Q$) but also the
easiest to abuse. If your "contradiction" proof only ever uses $\neg Q$ to derive $\neg P$, it is
really a contrapositive proof wearing a costume; rewrite it as one, which is clearer.

:::example Rational plus irrational is irrational
**Problem.** Prove: if $r$ is rational and $x$ is irrational, then $r + x$ is irrational.

**Plan.** "Irrational" means "not rational": a negative property with nothing to unpack. So assume
the opposite, that $r + x$ is rational, and get a contradiction.

**Solution.**

1. Let $r$ be rational and $x$ irrational, and suppose, for contradiction, that $r + x$ is rational.
2. Write $r = \frac{a}{b}$ and $r + x = \frac{c}{d}$ with integers $a, b, c, d$ and $b, d \ne 0$.
3. Then $x = (r + x) - r = \frac{c}{d} - \frac{a}{b} = \frac{cb - ad}{db}$.
4. $cb - ad$ and $db$ are integers and $db \ne 0$, so $x$ is rational.
5. This contradicts the hypothesis that $x$ is irrational. Hence $r + x$ is irrational. $\blacksquare$

**Check.** For example, $1 + \sqrt2$ and $\frac12 - \sqrt2$ are irrational. A similar argument shows
that $r \cdot x$ is irrational when $r \ne 0$ (see the exercises). But the sum of two *irrationals*
can be rational: $\sqrt2 + (-\sqrt2) = 0$. Always check which hypotheses a proof really used.
:::

:::warning Common mistakes
1. **Negating the statement wrongly.** The negation of "$P \to Q$" is "$P \land \neg Q$", not
   "$\neg P \to \neg Q$" and not "$P \to \neg Q$". For quantified statements, flip every quantifier.
2. **Confusing contrapositive with converse.** To prove "$n^2$ even $\to$ $n$ even", proving
   "$n$ even $\to$ $n^2$ even" (the converse) proves nothing about the original.
3. **Not saying what you assume.** Begin with "Suppose, for contradiction, that ...". A reader
   who does not know which statement is being refuted cannot follow the proof.
4. **Thinking Euclid's number is prime.** $2 \cdot 3 \cdot 5 \cdot 7 \cdot 11 \cdot 13 + 1 = 30031 = 59 \times 509$.
   The proof only uses that its prime factors are not on the list.
5. **Skipping "lowest terms" or not justifying it.** The $\sqrt2$ proof needs it, and it needs the
   remark that every fraction can be reduced.
6. **A contradiction that comes from a mistake.** If your algebra has an error, you can "derive"
   $0 = 1$ from a true assumption. Check every step, and test the proof on a case where the claim
   is false (like $\sqrt4$): if it still "works" there, it is wrong.
:::

:::quiz Quick check
- q: |
    To prove "if $n^2$ is odd, then $n$ is odd" by contrapositive, what do you assume?
  options:
    - '$n^2$ is odd'
    - '$n$ is even'
    - '$n$ is odd'
    - '$n^2$ is odd and $n$ is even'
  answer: B
  solution: |
    1. The statement is $P \to Q$ with $P$ = "$n^2$ is odd" and $Q$ = "$n$ is odd".
    2. The contrapositive is $\neg Q \to \neg P$: "if $n$ is not odd (even), then $n^2$ is not odd (even)".
    3. So you assume $\neg Q$: $n$ is even, option **B**, and show $n^2$ is even.
    4. A is the direct proof's assumption. C is the conclusion. D is the starting point of a proof by contradiction, not a contrapositive.
- q: |
    In a proof by contradiction of "for every integer $n$, $n^2 \ne 2$", what should you assume?
  options:
    - 'For every integer $n$, $n^2 = 2$'
    - 'There exists an integer $n$ with $n^2 = 2$'
    - 'There exists an integer $n$ with $n^2 \ne 2$'
    - '$n^2 = 2$ implies $n \ne 2$'
  answer: B
  solution: |
    1. A proof by contradiction assumes the negation of the statement.
    2. The negation of $\forall n\, (n^2 \ne 2)$ is $\exists n\, \neg(n^2 \ne 2)$, i.e. $\exists n\, (n^2 = 2)$: **B**.
    3. A changes the predicate but not the quantifier, which is a stronger and different claim. C does not negate the predicate. D is unrelated.
- q: |
    Which statements are true? Select all that apply.
  type: multi
  options:
    - 'An implication is logically equivalent to its contrapositive'
    - 'In the proof that $\sqrt2$ is irrational, we assume $\sqrt2 = p/q$ in lowest terms'
    - 'Euclid''s proof shows that $p_1 p_2 \cdots p_k + 1$ is always prime'
    - 'The sum of two irrational numbers is always irrational'
  answer: [A, B]
  solution: |
    1. A: $p \to q \equiv \neg q \to \neg p$, as the truth table in lesson 1 showed. True.
    2. B: true; the contradiction is that $p$ and $q$ both turn out even.
    3. C: false; $30031 = 59 \times 509$. The proof only needs its prime factors to be new.
    4. D: false; $\sqrt2 + (-\sqrt2) = 0$ is rational.
    5. So the correct set is **A and B**.
- q: |
    If you try to adapt the $\sqrt2$ proof to show that $\sqrt9$ is irrational, where does it break down?
  options:
    - 'You cannot write $\sqrt9 = p/q$'
    - 'At the first step: $p^2 = 9q^2$ tells you nothing about which numbers divide $p$'
    - 'From $p^2 = 9q^2$ you get $3 \mid p$, $p = 3k$, then $q^2 = k^2$, and nothing forces $3 \mid q$'
    - 'It does not break down; $\sqrt9$ is irrational'
  answer: C
  solution: |
    1. Follow the proof: $p^2 = 9q^2$, so $3 \mid p^2$, so $3 \mid p$; write $p = 3k$.
    2. Substitute: $9k^2 = 9q^2$, so $q^2 = k^2$.
    3. Nothing now says $3 \mid q$, so there is no contradiction with lowest terms: option **C**.
    4. That is as it must be, since $\sqrt9 = 3/1$ is rational, so D is false and A is false. B is wrong: $3 \mid p^2$, and the lemma in the exercises below ($3 \mid n^2 \Rightarrow 3 \mid n$) gives $3 \mid p$; the proof breaks later, at $q$.
:::

## Exercises

:::exercise [easy] Contrapositive with real numbers
Prove by contrapositive: for all real numbers $x$ and $y$, if $x + y \ge 2$, then $x \ge 1$ or
$y \ge 1$.

:::hint
The negation of "$x \ge 1$ or $y \ge 1$" is, by De Morgan, "$x < 1$ and $y < 1$".
:::

:::solution
We prove the contrapositive: if not ($x \ge 1$ or $y \ge 1$), then $x + y < 2$.

1. By De Morgan, the hypothesis is: $x < 1$ and $y < 1$.
2. Adding the two inequalities, $x + y < 1 + 1 = 2$.
3. So $x + y < 2$, i.e. not ($x + y \ge 2$). $\blacksquare$

A direct proof is awkward here: knowing only $x + y \ge 2$, you would have to argue about which of
$x, y$ is large. The contrapositive turns an "or" conclusion into an "and" hypothesis, which is far
easier to use.
:::
:::

:::exercise [easy] Set up, do not solve
For each statement, write (a) its contrapositive and (b) the assumption you would make to begin a
proof by contradiction. All variables are integers.

1. If $n^2$ is divisible by 3, then $n$ is divisible by 3.
2. For every integer $n$, $4 \nmid n^2 + 2$.
3. If $ab$ is odd, then $a$ is odd and $b$ is odd.

:::solution
1. (a) If $3 \nmid n$, then $3 \nmid n^2$. (b) Suppose $3 \mid n^2$ and $3 \nmid n$.
2. This is not an implication, so it has no contrapositive as it stands (you could rephrase it as
   "if $n$ is an integer then ..."). (b) Suppose there is an integer $n$ with $4 \mid n^2 + 2$.
3. (a) If $a$ is even or $b$ is even, then $ab$ is even (De Morgan turned "not (odd and odd)" into
   "even or even"). (b) Suppose $ab$ is odd, and $a$ is even or $b$ is even.

In each (b), the assumption is "hypothesis **and** negated conclusion", or for a $\forall$
statement, an $\exists$ with the predicate negated.
:::
:::

:::exercise [easy] Euclid's numbers in code
Write `smallest_prime_factor(n)` for $n \ge 2$ (return `n` itself if `n` is prime) and
`euclid_number(k)` returning $p_1 p_2 \cdots p_k + 1$, where $p_1 = 2, p_2 = 3, \dots$ are the first $k$
primes.

```python starter
def smallest_prime_factor(n):
    pass

def euclid_number(k):
    pass

for k in range(1, 8):
    N = euclid_number(k)
    print(k, N, smallest_prime_factor(N))
```
```python tests
assert smallest_prime_factor(91) == 7
assert smallest_prime_factor(97) == 97, "97 is prime"
assert smallest_prime_factor(2) == 2
assert [euclid_number(k) for k in range(1, 7)] == [3, 7, 31, 211, 2311, 30031]
assert smallest_prime_factor(euclid_number(6)) == 59
assert smallest_prime_factor(euclid_number(7)) == 19, "510511 = 19 * 97 * 277"
print("All tests passed")
```

:::hint
For the smallest factor, try $d = 2, 3, 4, \dots$ while $d^2 \le n$. For Euclid's numbers, generate
primes one at a time: a number $m \ge 2$ is prime exactly when `smallest_prime_factor(m) == m`.
:::

:::solution
```python
def smallest_prime_factor(n):
    d = 2
    while d * d <= n:
        if n % d == 0:
            return d
        d += 1
    return n

def euclid_number(k):
    product, count, m = 1, 0, 2
    while count < k:
        if smallest_prime_factor(m) == m:
            product *= m
            count += 1
        m += 1
    return product + 1
```
1. If $n$ has no divisor $d$ with $2 \le d \le \sqrt n$, then $n$ is prime: a factorisation
   $n = ab$ with $2 \le a \le b$ would need $a^2 \le ab = n$, i.e. $a \le \sqrt n$.
2. The smallest divisor found is prime, by the lemma in this lesson.
3. `euclid_number` collects the first $k$ primes into a product and adds 1. For $k = 7$:
   $510511 = 19 \times 97 \times 277$, three new primes at once.
:::
:::

:::exercise [medium] $\sqrt3$ is irrational
Prove that $\sqrt3$ is irrational. You will need a lemma: if $3 \mid n^2$ then $3 \mid n$. Prove
the lemma too.

:::hint
Prove the lemma by contrapositive: if $3 \nmid n$, then $n = 3k + 1$ or $n = 3k + 2$. Square each
and show the remainder on division by 3 is 1. Then copy the structure of the $\sqrt2$ proof.
:::

:::solution
**Lemma.** If $3 \mid n^2$ then $3 \mid n$.

*Proof by contrapositive.* Suppose $3 \nmid n$. Then $n = 3k + 1$ or $n = 3k + 2$ for some integer $k$.

* If $n = 3k + 1$: $n^2 = 9k^2 + 6k + 1 = 3(3k^2 + 2k) + 1$.
* If $n = 3k + 2$: $n^2 = 9k^2 + 12k + 4 = 3(3k^2 + 4k + 1) + 1$.

Either way $n^2$ leaves remainder 1 on division by 3, so $3 \nmid n^2$. $\blacksquare$

**Theorem.** $\sqrt3$ is irrational.

*Proof.* Suppose, for contradiction, that $\sqrt3 = \frac pq$ with integers $p, q$, $q \ne 0$, in
lowest terms. Then $p^2 = 3q^2$, so $3 \mid p^2$, so $3 \mid p$ by the lemma. Write $p = 3k$.
Then $9k^2 = 3q^2$, so $q^2 = 3k^2$, so $3 \mid q^2$, so $3 \mid q$. Thus 3 divides both $p$ and
$q$, contradicting lowest terms. Hence $\sqrt3$ is irrational. $\blacksquare$
:::
:::

:::exercise [medium] No smallest positive rational
Prove that there is no smallest positive rational number.

:::hint
Suppose $r$ is the smallest positive rational. Find a rational number that is positive and
smaller than $r$.
:::

:::solution
Suppose, for contradiction, that there is a smallest positive rational number $r$. Write
$r = \frac pq$ with integers $p, q$, $q \ne 0$. Consider $s = \frac r2 = \frac{p}{2q}$.

1. $s$ is rational: $p$ and $2q$ are integers and $2q \ne 0$.
2. $s > 0$, because $r > 0$.
3. $s < r$, because $r - s = \frac r2 > 0$.

So $s$ is a positive rational smaller than $r$, contradicting the choice of $r$ as the smallest.
Hence there is no smallest positive rational. $\blacksquare$

The structure matches "no largest integer": assume an extreme object exists, then build a more
extreme one ($N + 1$ there, $r/2$ here).
:::
:::

:::exercise [medium] Hunting for rational square roots
Write `rational_sqrt(n, max_q)` that searches for integers $p \ge 0$ and $1 \le q \le$ `max_q` with
$p^2 = n q^2$, returning the pair `(p, q)` with the smallest such $q$, or `None` if there is none.
Use only integer arithmetic (no floats). Then check which $n$ from 1 to 50 have a rational square
root according to your search.

```python starter
from math import isqrt

def rational_sqrt(n, max_q):
    pass

print([n for n in range(1, 51) if rational_sqrt(n, 1000) is not None])
```
```python tests
assert rational_sqrt(9, 10) == (3, 1)
assert rational_sqrt(2, 5000) is None, "sqrt(2) has no rational form"
assert rational_sqrt(0, 3) == (0, 1)
found = [n for n in range(1, 51) if rational_sqrt(n, 300) is not None]
assert found == [1, 4, 9, 16, 25, 36, 49], f"only perfect squares should appear, got {found}"
print("All tests passed")
```

:::hint
For each $q$, the only candidate is $p = \lfloor\sqrt{nq^2}\rfloor$, which is `isqrt(n * q * q)`;
then check `p * p == n * q * q` exactly.
:::

:::solution
```python
from math import isqrt

def rational_sqrt(n, max_q):
    for q in range(1, max_q + 1):
        p = isqrt(n * q * q)
        if p * p == n * q * q:
            return (p, q)
    return None
```
`isqrt` computes integer square roots exactly, so there is no rounding error, unlike `n ** 0.5`.
The search finds only the perfect squares $1, 4, 9, \dots, 49$, and always with $q = 1$. That
suggests the theorem: **$\sqrt n$ is rational only when $n$ is a perfect square**, which
generalises the $\sqrt2$ and $\sqrt3$ results. (Its proof needs unique prime factorisation, from
the number theory module.) The search is evidence; the theorem is what covers all $q$.
:::
:::

:::exercise [hard] $\log_2 3$ is irrational
Prove that $\log_2 3$ is irrational.

:::hint
Suppose $\log_2 3 = \frac pq$. Since $\log_2 3 > 0$ you may take $p, q$ positive. Rewrite the
equation as $2^{p/q} = 3$, raise both sides to the power $q$, and compare parities.
:::

:::solution
Suppose, for contradiction, that $\log_2 3 = \frac pq$ for integers $p, q$ with $q \ne 0$. Since
$3 > 1$, $\log_2 3 > 0$, so we may take $p > 0$ and $q > 0$ (if both were negative, negate both).

1. By definition of the logarithm, $2^{p/q} = 3$.
2. Raise both sides to the power $q$: $2^p = 3^q$.
3. $p \ge 1$, so $2^p = 2 \cdot 2^{p-1}$ is even.
4. $3^q$ is a product of odd numbers, hence odd (lesson 4: a product of odd numbers is odd).
5. So an even number equals an odd number, which is impossible.

This contradiction shows $\log_2 3$ is irrational. $\blacksquare$

This is why no whole number of octaves equals a whole number of perfect fifths in music
(frequency ratios 2 and 3/2), and why musical tuning always involves compromise.
:::
:::

:::exercise [hard] Pythagorean triples are never all-odd-legged
Prove that if $a, b, c$ are integers with $a^2 + b^2 = c^2$, then $a$ or $b$ is even.

:::hint
Suppose both $a$ and $b$ are odd. Lesson 4 showed that an odd square leaves remainder 1 on division
by 4, and every square leaves remainder 0 or 1. What remainder does $a^2 + b^2$ leave?
:::

:::solution
Suppose, for contradiction, that $a^2 + b^2 = c^2$ with $a$ and $b$ both odd.

1. Write $a = 2j + 1$ and $b = 2k + 1$. Then $a^2 = 4(j^2 + j) + 1$ and $b^2 = 4(k^2 + k) + 1$.
2. So $c^2 = a^2 + b^2 = 4(j^2 + j + k^2 + k) + 2$: $c^2$ leaves remainder 2 on division by 4.
3. But every square leaves remainder 0 or 1 on division by 4 (lesson 4, worked example). Contradiction.

Hence $a$ and $b$ are not both odd: at least one is even. $\blacksquare$

A quick check over all triples with $c \le 200$:

```python
from math import isqrt
triples = [(a, b, isqrt(a*a + b*b)) for a in range(1, 200) for b in range(a, 200)
           if isqrt(a*a + b*b) ** 2 == a*a + b*b]
print(len(triples), all(a % 2 == 0 or b % 2 == 0 for a, b, c in triples))
```
:::
:::

:::exercise [hard] Infinitely many primes of the form $4k + 3$
Prove that there are infinitely many primes that leave remainder 3 on division by 4 (such as
$3, 7, 11, 19, 23$).

:::hint
Copy Euclid. Suppose $q_1, \dots, q_m$ are all such primes and consider $N = 4q_1 q_2 \cdots q_m - 1$.
Two facts help: (i) $N$ is odd, so all its prime factors are odd, hence each leaves remainder 1 or
3 on division by 4; (ii) a product of numbers that each leave remainder 1 also leaves remainder 1.
:::

:::solution
Suppose, for contradiction, that $q_1, q_2, \dots, q_m$ are all the primes of the form $4k + 3$.
Let $N = 4 q_1 q_2 \cdots q_m - 1$. Note $N = 4(q_1 \cdots q_m - 1) + 3$, so $N$ has remainder 3 on
division by 4, and $N \ge 4 \cdot 3 - 1 = 11$.

1. $N$ is odd, so every prime factor of $N$ is odd, and so leaves remainder 1 or 3 on division by 4.
2. If **every** prime factor of $N$ left remainder 1, then $N$, as a product of such numbers, would
   leave remainder 1: indeed $(4a + 1)(4b + 1) = 4(4ab + a + b) + 1$, and repeating this for each
   factor keeps the form $4c + 1$. But $N$ leaves remainder 3. So some prime factor $q$ of $N$ has
   the form $4k + 3$.
3. By our assumption $q = q_i$ for some $i$. Then $q_i \mid 4 q_1 \cdots q_m$ and $q_i \mid N$, so
   $q_i \mid 4q_1 \cdots q_m - N = 1$. Impossible, since $q_i \ge 3$.

This contradiction shows there are infinitely many primes of the form $4k + 3$. $\blacksquare$

The same trick fails for primes of the form $4k + 1$ (a product of $4k + 3$ numbers can be
$4k + 1$, e.g. $3 \times 3 = 9$), though that statement is also true, with a harder proof.
Dirichlet's theorem (1837) says every progression $a, a + d, a + 2d, \dots$ with $\gcd(a, d) = 1$
contains infinitely many primes.

```python
def is_prime(n):
    return n >= 2 and all(n % d for d in range(2, int(n**0.5) + 1))
print([p for p in range(100) if is_prime(p) and p % 4 == 3])
```
:::
:::

:::summary
- **Contrapositive**: to prove $P \to Q$, assume $\neg Q$ and prove $\neg P$. Valid because $P \to Q \equiv \neg Q \to \neg P$.
- **Contradiction**: to prove $S$, assume $\neg S$ and derive something impossible. For $P \to Q$, assume $P \land \neg Q$. Always state the assumption and negate it correctly.
- Lemma: $n^2$ even $\Rightarrow$ $n$ even (by contrapositive). With it, **$\sqrt2$ is irrational**: lowest terms $p/q$ would force both $p$ and $q$ to be even.
- **Euclid**: there are infinitely many primes. If $p_1, \dots, p_k$ were all of them, a prime factor of $p_1 \cdots p_k + 1$ would divide 1. That number need not itself be prime ($30031 = 59 \times 509$).
- Try direct first, contrapositive when $\neg Q$ is more concrete, contradiction for "negative" claims (not rational, no largest, infinitely many).
- Test a proof on a case where the claim is false (like $\sqrt4$); a correct proof must break there.
- Computer searches give evidence and near misses; only a proof covers infinitely many cases.
:::
