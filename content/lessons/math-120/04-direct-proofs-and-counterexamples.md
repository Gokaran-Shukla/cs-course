---
title: "Direct proofs and counterexamples"
minutes: 70
objectives:
  - "State precise definitions of even, odd, divides and rational, and use them as the starting point of a proof"
  - "Write a direct proof of an implication, including proofs by cases and proofs about divisibility"
  - "Prove an existence statement by exhibiting a witness"
  - "Disprove a universal statement with a counterexample, and search for one with Python"
  - "Test a conjecture numerically before trying to prove it"
---

In 1919 the mathematician George Pólya made a conjecture about how many whole numbers have an
odd versus an even number of prime factors. People checked it by hand, then by computer, for
every number up to the hundreds of millions, and it held every time. Then in 1980 Minoru Tanaka
showed it fails at $906{,}150{,}257$. Another statement, about the greatest common divisor of
$n^{17} + 9$ and $(n+1)^{17} + 9$, holds for every $n$ anyone could ever test on a computer, and
first fails at a number with 52 digits. So how do mathematicians become *certain* that
something holds for **every** whole number, when no computer can check them all? They write a
**proof**. This lesson teaches you to write the simplest and most common kind, the direct proof,
and its partner: knocking down a false claim with a single counterexample.

## What a proof is

A **proof** is a sequence of statements, each of which is an assumption, a definition, an
already-established fact, or follows logically from earlier statements, ending with the claim
you wanted. A statement that has been proved is a **theorem**. A small theorem proved mainly to
help prove a bigger one is a **lemma**; an easy consequence of a theorem is a **corollary**. A
statement believed but not yet proved is a **conjecture**.

A proof must convince a sceptical, careful reader, not just you. That reader will accept:

* the **definitions** of the words in the statement,
* standard facts of algebra (you may add, multiply, expand brackets, and so on),
* facts proved earlier,
* rules of logic, such as *modus ponens*: from $p$ and $p \to q$, conclude $q$.

And nothing else: no "it is obvious", no "it works for all the examples I tried".

Proofs and computers are partners, not rivals. A computer search is the fastest way to *find out
whether a claim is plausible*, to find counterexamples, and to catch an algebra slip. A proof is
how you *know*. Throughout this lesson you will do both: test first, then prove.

## Definitions are where proofs start

You cannot prove anything about "even numbers" until you have said exactly what one is. Here are
the definitions used in this lesson. All variables are integers unless stated.

:::definition Even, odd, divides, rational
* $n$ is **even** if $n = 2k$ for some integer $k$.
* $n$ is **odd** if $n = 2k + 1$ for some integer $k$.
* $a$ **divides** $b$, written $a \mid b$, if $b = ak$ for some integer $k$. We also say $b$ is
  a **multiple** of $a$, or $a$ is a **divisor** (factor) of $b$.
* A real number $x$ is **rational** if $x = \frac{p}{q}$ for some integers $p, q$ with $q \ne 0$.
  Otherwise it is **irrational**.
* An integer $p \ge 2$ is **prime** if its only positive divisors are $1$ and $p$; an integer
  $n \ge 2$ that is not prime is **composite**.
:::

Each definition is an "exists" statement in disguise: "$n$ is even" means
$\exists k \in \mathbb{Z}\; (n = 2k)$. To *use* such a fact in a proof, you name the witness:
"since $n$ is even, write $n = 2k$ for some integer $k$". To *prove* such a fact, you produce
the witness: "$n = 2(\ldots)$ and $(\ldots)$ is an integer, so $n$ is even".

We will take two facts as known (they are proved in a number theory course): every integer is
**either even or odd, and not both**; and sums, differences and products of integers are
integers.

Note that $a \mid b$ is a *statement* (true or false), while $a / b$ is a *number*:
$3 \mid 12$ is true, $12 / 3 = 4$. In Python, $a \mid b$ for $a \ne 0$ is `b % a == 0`.

```python run
def is_even(n): return n % 2 == 0
def divides(a, b): return b % a == 0      # a | b, for a != 0

print("3 | 12:", divides(3, 12), "  12 | 3:", divides(12, 3))
print("-4 | 8:", divides(-4, 8), "  5 | 0:", divides(5, 0))   # 0 = 5 * 0
print("-7 is odd:", not is_even(-7))   # -7 = 2 * (-4) + 1
```

`5 | 0` is true, because $0 = 5 \cdot 0$; every integer divides 0. And $-7$ is odd because
$-7 = 2(-4) + 1$: the definition works for negative numbers too, with a negative $k$.

## Direct proof

Most theorems have the form "for all $x$, if $P(x)$ then $Q(x)$". A **direct proof** follows the
shape of the statement:

:::important The template for a direct proof of $\forall x\, (P(x) \to Q(x))$
1. **Let** $x$ be arbitrary. (Then whatever you prove holds for every $x$.)
2. **Assume** $P(x)$. (By lesson 1, if $P(x)$ is false the implication is vacuously true, so
   only this case needs work.)
3. **Unpack** $P(x)$ using definitions: introduce the witnesses it promises.
4. **Work** forwards with algebra and known facts, keeping your goal $Q(x)$ in sight.
5. **Repack** your result into the definition of $Q(x)$: exhibit the witness it needs.
6. **Conclude**: "therefore $Q(x)$", and mark the end with $\blacksquare$ (or "QED").
:::

A good habit is to do step 5 on scrap paper *first*: write what $Q(x)$ means by definition, so
you know what shape the algebra must end in.

:::example If $n$ is odd, then $n^2$ is odd
**Problem.** Prove that the square of every odd integer is odd.

**Plan.** First test the claim (it costs ten seconds). Then: assume $n$ odd, write $n = 2k + 1$,
square it, and arrange the result as $2(\text{integer}) + 1$.

**Solution.**

```python run
print(all((n * n) % 2 == 1 for n in range(-1001, 1002, 2)))   # every odd n from -1001 to 1001
```

No counterexample among a thousand odd numbers. Now the proof.

1. Let $n$ be an arbitrary integer, and assume $n$ is odd.
2. By the definition of odd, $n = 2k + 1$ for some integer $k$.
3. Then $n^2 = (2k + 1)^2 = 4k^2 + 4k + 1 = 2(2k^2 + 2k) + 1$.
4. Let $m = 2k^2 + 2k$. Since $k$ is an integer, so is $m$.
5. So $n^2 = 2m + 1$ with $m$ an integer: by definition, $n^2$ is odd. $\blacksquare$

**Check.** The key move was step 3, where we *wanted* to see "$2 \times (\text{something}) + 1$"
and factored accordingly. Try $n = 7$: $k = 3$, $m = 2 \cdot 9 + 6 = 24$, and $2 \cdot 24 + 1 = 49 = 7^2$.
:::

The same pattern proves many facts. Here is one written as a mathematician would write it, in
prose rather than numbered steps:

:::theorem
The sum of two odd integers is even.
:::

:::proof
Let $m$ and $n$ be odd integers. Then $m = 2a + 1$ and $n = 2b + 1$ for some integers $a$ and
$b$. (Note the **different** letters: $m$ and $n$ need not be the same number, so their witnesses
need not be the same either.) Adding, $m + n = 2a + 2b + 2 = 2(a + b + 1)$. Since $a + b + 1$ is an
integer, $m + n$ is even. $\blacksquare$
:::

## Proofs about divisibility

Divisibility proofs follow the same template: unpack each "$a \mid b$" into "$b = ak$", work,
repack.

:::example Divisibility is transitive
**Problem.** Prove that for all integers $a, b, c$: if $a \mid b$ and $b \mid c$, then $a \mid c$.

**Plan.** Unpack both hypotheses into equations with two (different) integer witnesses,
substitute one into the other, and repack as $c = a \cdot (\text{integer})$.

**Solution.**

```python run
import itertools
R = [x for x in range(-30, 31) if x != 0]
ok = all(c % a == 0
         for a, b, c in itertools.product(R, R, range(-60, 61))
         if b % a == 0 and c % b == 0)
print("no counterexample in the tested range:", ok)
```

1. Let $a, b, c$ be integers with $a \mid b$ and $b \mid c$.
2. By definition, $b = ak$ for some integer $k$, and $c = b\ell$ for some integer $\ell$.
3. Substitute the first equation into the second: $c = (ak)\ell = a(k\ell)$.
4. $k\ell$ is an integer, so by definition $a \mid c$. $\blacksquare$

**Check.** With $a = 3$, $b = 12$, $c = 60$: $k = 4$, $\ell = 5$ and $60 = 3 \cdot 20$. Again the
witnesses got different letters; writing $b = ak$ and $c = bk$ would wrongly force both ratios to
be equal.
:::

A very useful relative: if $a \mid b$ and $a \mid c$, then $a$ divides every combination
$bx + cy$ with integers $x, y$. (You will prove it in the exercises.) For instance, if $d$
divides both $91$ and $65$ then $d$ divides $91 - 65 = 26$ and $65 - 2 \cdot 26 = 13$. This idea
powers Euclid's algorithm for greatest common divisors, which you will meet in the number theory
module.

## Proof by cases, and proving "there exists"

Sometimes no single algebraic argument covers every $x$, but you can split the possibilities into
a few **cases** that together cover everything, and prove the claim in each. Since every integer
is even or odd, "case 1: $n$ even; case 2: $n$ odd" is a complete split.

:::example A square leaves remainder 0 or 1 when divided by 4
**Problem.** Prove that for every integer $n$, $n^2$ leaves remainder 0 or 1 when divided by 4.
(Equivalently, $n^2 = 4q$ or $n^2 = 4q + 1$ for some integer $q$.)

**Plan.** Let Python show the pattern, then split into the even and odd cases.

**Solution.**

```python run
print("remainders of n^2 mod 4:", sorted({(n * n) % 4 for n in range(-500, 501)}))
```

1. **Case 1: $n$ even.** Write $n = 2k$. Then $n^2 = 4k^2 = 4q$ with $q = k^2$, an integer:
   remainder 0.
2. **Case 2: $n$ odd.** Write $n = 2k + 1$. Then $n^2 = 4k^2 + 4k + 1 = 4(k^2 + k) + 1 = 4q + 1$
   with $q = k^2 + k$: remainder 1.
3. Every integer is even or odd, so the cases cover all $n$. $\blacksquare$

**Check.** A nice consequence: a number of the form $4q + 3$, like $3, 7, 11, 1003$, is never a
perfect square, and never a sum of two squares either (try the four cases yourself: $0+0$, $0+1$,
$1+0$, $1+1$ leave remainders $0, 1, 1, 2$, never 3).
:::

### Existence proofs

To prove $\exists x\, P(x)$, the most convincing method is to **exhibit a witness** and check it:
a **constructive proof**. A computer search is a perfectly good way to *find* the witness; the
proof is then just the check.

*Claim*: some positive integer can be written as a sum of two positive cubes in two different
ways. *Proof*: $1729 = 1^3 + 12^3 = 9^3 + 10^3$. $\blacksquare$ (This is the "taxicab number" made
famous by the mathematicians G. H. Hardy and Srinivasa Ramanujan.) Here is the search that finds
it:

```python run
from collections import defaultdict
ways = defaultdict(list)
for a in range(1, 20):
    for b in range(a, 20):
        ways[a**3 + b**3].append((a, b))
smallest = min(n for n, w in ways.items() if len(w) >= 2)
print(smallest, ways[smallest])
```

## Counterexamples: one is enough

To show "$\forall x\, P(x)$" is **false**, you prove its negation $\exists x\, \neg P(x)$ (lesson 2):
exhibit a single $x$ for which $P(x)$ fails. That $x$ is a **counterexample**, and one is enough:
no amount of agreeing examples can rescue a universal claim with a counterexample.

For a claim of the form "$\forall x\, (P(x) \to Q(x))$", a counterexample must satisfy the
hypothesis **and** violate the conclusion: $P(x) \land \neg Q(x)$. An $x$ that fails the hypothesis
is not a counterexample; it says nothing.

Computers are superb counterexample hunters. A small general tool:

```python run
def first_counterexample(claim, candidates):
    """Return the first x in candidates for which claim(x) is False, or None."""
    for x in candidates:
        if not claim(x):
            return x
    return None

print(first_counterexample(lambda x: x * x >= x, [3, 1, 0.5, 2]))     # 0.5: 0.25 < 0.5
print(first_counterexample(lambda n: n * n + n + 41 > 0, range(1000)))  # None: no counterexample found
```

:::example Are all Mersenne numbers with prime exponent prime?
**Problem.** $2^2 - 1 = 3$, $2^3 - 1 = 7$, $2^5 - 1 = 31$, $2^7 - 1 = 127$ are all prime. Claim: if
$p$ is prime, then $2^p - 1$ is prime. Prove or disprove.

**Plan.** The pattern looks convincing, which is exactly when you should search before trying
to prove. A counterexample must have $p$ prime (hypothesis true) and $2^p - 1$ composite
(conclusion false).

**Solution.**

```python run
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

for p in range(2, 14):
    if is_prime(p):
        m = 2**p - 1
        factor = next((d for d in range(2, int(m**0.5) + 1) if m % d == 0), None)
        print(f"p = {p:2}: 2^p - 1 = {m:5}", "prime" if factor is None else f"= {factor} * {m // factor}")
```

1. The search shows $p = 11$: $2^{11} - 1 = 2047 = 23 \times 89$.
2. $11$ is prime, so the hypothesis holds, and $2047$ is composite, so the conclusion fails.
3. Hence the claim is **false**. $\blacksquare$

**Check.** $23 \times 89 = 2047$ by hand: $23 \times 90 = 2070$, minus $23$ is $2047$. Note the
disproof needed *no* theory, just one checked number. (Primes of the form $2^p - 1$ are called
**Mersenne primes**; the largest known primes are of this form, found by a volunteer computing
project, GIMPS.)
:::

## Writing proofs other people can read

A proof is a piece of writing. These habits make yours clear and correct:

* **Say what you are proving and how.** "We prove the contrapositive", "We split into two cases".
* **Introduce every variable** with its type: "let $n$ be an integer", "for some integer $k$".
* **Use full sentences.** Symbols are abbreviations for words; "$\Rightarrow$" scattered between
  equations hides the logic. "So", "hence", "since", "by definition" tell the reader *why*.
* **Never reuse a letter** for two things that may differ.
* **Do not assume what you are proving.** Starting from the conclusion and reaching "$0 = 0$" proves
  nothing (a false claim can also lead to a true statement: from $1 = -1$, squaring gives $1 = 1$).
  If you discovered the proof by working backwards, rewrite it forwards.
* **Mark the end** with $\blacksquare$.

:::warning Common mistakes
1. **Proof by example.** "$3 + 5 = 8$ is even, so the sum of two odds is even" proves one case.
   For a $\forall$ claim you must handle an *arbitrary* element.
2. **Reusing a witness.** Writing $m = 2k + 1$ and $n = 2k + 1$ secretly assumes $m = n$.
   Use $k$ and $\ell$ (or $a$ and $b$).
3. **Circular reasoning**: assuming the conclusion, or something equivalent to it, along the way.
4. **Working backwards and stopping.** Reducing the goal to a true statement only works if every
   step can be reversed; write the final proof forwards.
5. **Wrong counterexample**: an example that fails the *hypothesis* does not refute
   "if $P$ then $Q$". It must satisfy $P$ and fail $Q$.
6. **Forgetting to show the witness is an integer.** "$n^2 = 2m + 1$" only shows $n^2$ is odd once
   you say $m$ is an integer.
7. **Confusing $a \mid b$ with $a / b$.** The first is a true/false statement, the second a number.
:::

:::quiz Quick check
- q: |
    To prove "for every integer $n$, if $n$ is even then $n^3$ is even" directly, how should the proof begin?
  options:
    - '"Let $n = 4$. Then $n^3 = 64$, which is even."'
    - '"Let $n$ be an even integer, so $n = 2k$ for some integer $k$."'
    - '"Assume $n^3$ is even."'
    - '"Assume $n$ is odd."'
  answer: B
  solution: |
    1. A direct proof of $\forall n\, (P(n) \to Q(n))$ takes an arbitrary $n$, assumes $P(n)$ and unpacks it.
    2. Here $P(n)$ is "$n$ is even", which unpacks to $n = 2k$: option **B**. (Then $n^3 = 8k^3 = 2(4k^3)$.)
    3. A checks one example only. C assumes the conclusion (circular). D assumes the negation of the hypothesis, which is the wrong case: an implication with a false hypothesis needs no proof.
- q: |
    Which of these are valid counterexamples to "for every integer $n$, if $n$ is even then $n/2$ is even"? Select all that apply.
  type: multi
  options: ["$n = 6$", "$n = 3$", "$n = 4$", "$n = -2$"]
  answer: [A, D]
  solution: |
    1. A counterexample must make the hypothesis true ($n$ even) and the conclusion false ($n/2$ odd).
    2. A: 6 is even and $6/2 = 3$ is odd. Valid.
    3. B: 3 is odd, so the hypothesis fails; it says nothing about the claim.
    4. C: 4 is even but $4/2 = 2$ is even, so the conclusion holds: not a counterexample.
    5. D: $-2$ is even and $-2/2 = -1$ is odd ($-1 = 2(-1) + 1$). Valid.
    6. The correct set is **A and D**. One of them alone would already disprove the claim.
- q: |
    A student writes: "Let $m, n$ be odd. Then $m = 2k + 1$ and $n = 2k + 1$, so $m + n = 4k + 2 = 2(2k + 1)$, which is even." What is wrong?
  options:
    - 'Nothing; the proof is correct'
    - 'It uses the same $k$ for both numbers, so it only covers $m = n$'
    - 'The sum of two odd numbers is odd'
    - 'It should use proof by contradiction'
  answer: B
  solution: |
    1. Using one letter $k$ for both forces $m = n$, so the argument only proves that $n + n$ is even.
    2. The fix is to write $n = 2\ell + 1$ with a new letter: then $m + n = 2(k + \ell + 1)$. So the answer is **B**.
    3. A is wrong because of that gap. C is false (e.g. $3 + 5 = 8$). D: a direct proof is the natural method here.
- q: |
    Which statement correctly uses the definition: $7 \mid 91$ means...
  options:
    - '$91 / 7$'
    - '$7 = 91k$ for some integer $k$'
    - '$91 = 7k$ for some integer $k$'
    - '$91 \bmod 7 = 7$'
  answer: C
  solution: |
    1. $a \mid b$ means $b = ak$ for some integer $k$; here $a = 7$, $b = 91$.
    2. So $7 \mid 91$ means $91 = 7k$ for some integer $k$ (true with $k = 13$): **C**.
    3. A is a number, not a statement. B has the roles reversed. D is wrong: the remainder is 0, never 7.
:::

## Exercises

:::exercise [easy] Two evens make a multiple of 4
Prove that the product of two even integers is divisible by 4.

:::hint
Write the two numbers with *different* witnesses, $m = 2a$ and $n = 2b$.
:::

:::solution
Let $m$ and $n$ be even integers. Then $m = 2a$ and $n = 2b$ for some integers $a, b$. So
$mn = (2a)(2b) = 4(ab)$. Since $ab$ is an integer, $4 \mid mn$ by the definition of divides.
$\blacksquare$
:::
:::

:::exercise [easy] Even plus odd
Prove that if $m$ is even and $n$ is odd, then $m + n$ is odd.

:::solution
Let $m$ be even and $n$ odd. Then $m = 2a$ and $n = 2b + 1$ for some integers $a, b$. So
$m + n = 2a + 2b + 1 = 2(a + b) + 1$. Since $a + b$ is an integer, $m + n$ is odd by definition.
$\blacksquare$
:::
:::

:::exercise [easy] A counterexample hunter
Write `first_counterexample(claim, candidates)` that returns the first value `x` in `candidates`
for which `claim(x)` is `False`, or `None` if there is none. Then use it (outside the function)
to refute "every number of the form $n^2 - n + 11$ with $n \ge 1$ is prime".

```python starter
def first_counterexample(claim, candidates):
    pass

def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

print(first_counterexample(lambda n: is_prime(n * n - n + 11), range(1, 100)))
```
```python tests
assert first_counterexample(lambda x: x < 5, [1, 2, 7, 3]) == 7
assert first_counterexample(lambda x: x < 5, [1, 2, 3]) is None
assert first_counterexample(lambda x: True, []) is None, "no candidates, no counterexample"
assert first_counterexample(lambda n: is_prime(n * n - n + 11), range(1, 100)) == 11, "11*11 - 11 + 11 = 121 = 11^2"
print("All tests passed")
```

:::solution
```python
def first_counterexample(claim, candidates):
    for x in candidates:
        if not claim(x):
            return x
    return None

def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))
```
The loop is a search for a witness to $\exists x\, \neg \text{claim}(x)$, the negation of the
universal claim. It returns at the first success, so it reports the *smallest* counterexample in
the order given. For $n^2 - n + 11$ it returns $n = 11$: $121 - 11 + 11 = 121 = 11^2$. As with
Euler's polynomial in lesson 2, you could predict it: at $n = 11$ the expression is
$11(11 - 1) + 11 = 11 \cdot 11$.
:::
:::

:::exercise [medium] $n^2 + n$ is always even
Prove that $n^2 + n$ is even for every integer $n$, in two ways: (a) by cases on the parity of
$n$; (b) without cases, by factoring.

:::hint
For (b): $n^2 + n = n(n + 1)$, a product of two consecutive integers. Which of them is even?
(Then you are back to cases, but a shorter one. Or use (a)'s result in one line.)
:::

:::solution
**(a) By cases.**

* If $n$ is even, $n = 2k$, and $n^2 + n = 4k^2 + 2k = 2(2k^2 + k)$, even.
* If $n$ is odd, $n = 2k + 1$, and $n^2 + n = (4k^2 + 4k + 1) + (2k + 1) = 4k^2 + 6k + 2 = 2(2k^2 + 3k + 1)$, even.

Every integer is even or odd, so $n^2 + n$ is always even. $\blacksquare$

**(b) By factoring.** $n^2 + n = n(n + 1)$. Of two consecutive integers, one is even: if $n$ is
even, $n = 2k$ and $n(n+1) = 2\big(k(n+1)\big)$; if $n$ is odd, $n + 1 = 2k + 2 = 2(k + 1)$ is even
and $n(n + 1) = 2\big(n(k+1)\big)$. Either way the product is 2 times an integer. $\blacksquare$

Version (b) explains *why* the fact is true (a product of consecutive numbers), which is often
worth more than the algebra of (a). The same idea, with three consecutive numbers, drives the
hard exercise below.
:::
:::

:::exercise [medium] Divisors of combinations
Prove that for all integers $a, b, c, x, y$: if $a \mid b$ and $a \mid c$, then $a \mid (bx + cy)$.
Deduce that if $a \mid b$ and $a \mid c$ then $a \mid (3b - 2c)$.

:::solution
Let $a \mid b$ and $a \mid c$. Then $b = ak$ and $c = a\ell$ for some integers $k, \ell$. So
$$bx + cy = akx + a\ell y = a(kx + \ell y).$$
Since $kx + \ell y$ is an integer, $a \mid bx + cy$. $\blacksquare$

**Deduction.** Take $x = 3$ and $y = -2$. Then $bx + cy = 3b - 2c$, so $a \mid 3b - 2c$. This is
a **corollary**: a special case that follows in one line from the theorem.
:::
:::

:::exercise [medium] Disprove them
Each claim is false. Give a counterexample and explain briefly why it is one.

1. For all real numbers $x$, $x^2 > x$.
2. For all integers $a, b, c$: if $a \mid bc$ then $a \mid b$ or $a \mid c$.
3. The sum of two primes is never prime.
4. For every odd integer $n$, $5 \nmid n^2 + 1$ (that is, 5 does not divide $n^2 + 1$).

:::hint
Each counterexample must satisfy any hypothesis of the claim and break its conclusion. For 4,
try small odd numbers.
:::

:::solution
1. $x = \tfrac12$: $x^2 = \tfrac14$, which is not greater than $\tfrac12$. ($x = 0$ and $x = 1$
   also work, since $x^2 = x$ there.)
2. $a = 4$, $b = 2$, $c = 2$: $bc = 4$, so $4 \mid bc$, but $4 \nmid 2$. The hypothesis holds and
   the conclusion fails. (The claim *is* true when $a$ is prime: that is Euclid's lemma, which
   you will meet in the number theory module.)
3. $2 + 3 = 5$, and $5$ is prime.
4. $n = 3$: $n$ is odd and $n^2 + 1 = 10$, which **is** divisible by 5. (Also $n = 7$: $50$.)

```python
print([n for n in range(1, 30, 2) if (n * n + 1) % 5 == 0])   # [3, 7, 13, 17, 23, 27]
```
:::
:::

:::exercise [hard] Six divides $n^3 - n$
Prove that $6 \mid n^3 - n$ for every integer $n$. First check the claim for $-1000 \le n \le 1000$
in Python.

:::hint
Factor: $n^3 - n = (n - 1)n(n + 1)$, three consecutive integers. Show the product is divisible by
2 and by 3. For 3, split into three cases by the remainder of $n$ on division by 3: $n = 3k$,
$n = 3k + 1$ or $n = 3k + 2$. Finally, if $2 \mid m$ and $3 \mid m$, why does $6 \mid m$?
:::

:::solution
```python
print(all((n**3 - n) % 6 == 0 for n in range(-1000, 1001)))   # True
```

**Proof.** Let $n$ be an integer and $m = n^3 - n = (n - 1)\,n\,(n + 1)$.

1. **Divisible by 2.** $n(n + 1)$ is even (previous exercise), say $n(n+1) = 2j$; then
   $m = 2\,(j(n - 1))$.
2. **Divisible by 3.** Every integer has remainder 0, 1 or 2 on division by 3.
   * If $n = 3k$, then $3 \mid n$, and $m = 3\big(k(n-1)(n+1)\big)$.
   * If $n = 3k + 1$, then $n - 1 = 3k$, and $m = 3\big(k\,n(n+1)\big)$.
   * If $n = 3k + 2$, then $n + 1 = 3(k + 1)$, and $m = 3\big((k+1)(n-1)n\big)$.

   In every case $3 \mid m$.
3. **Divisible by 6.** From step 1, $m = 2j'$ for an integer $j'$. By step 2, $3 \mid 2j'$. Now
   $j' = 3j' - 2j'$; since $3 \mid 3j'$ and $3 \mid 2j'$, the previous exercise gives
   $3 \mid 3j' - 2j' = j'$. So $j' = 3t$ and $m = 2 \cdot 3t = 6t$. $\blacksquare$

Step 3 is a detail beginners often skip with "2 and 3 divide it, so 6 does". That conclusion is
right here, but the reasoning needs care: $4 \mid 12$ and $6 \mid 12$ do not imply $24 \mid 12$.
It works for 2 and 3 because they share no common factor, and the trick $j' = 3j' - 2j'$ is
exactly where that is used.
:::
:::

:::exercise [hard] Goldbach's other conjecture
In 1752 Christian Goldbach conjectured that every odd composite number can be written as a prime
plus twice a square: $9 = 7 + 2 \cdot 1^2$, $15 = 7 + 2 \cdot 2^2$, $21 = 3 + 2 \cdot 3^2$, and so on.
Write `goldbach_other()` returning the **smallest odd composite** that **cannot** be written as
$p + 2k^2$ with $p$ prime and $k \ge 1$.

```python starter
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

def goldbach_other():
    pass
```
```python tests
ans = goldbach_other()
assert ans == 5777, f"expected 5777, got {ans}"
assert not is_prime(ans) and ans % 2 == 1, "the answer must be an odd composite"
print("All tests passed")
```

:::hint
Write a helper `expressible(n)` that returns `any(is_prime(n - 2*k*k) for k in ...)`, with `k`
running while $2k^2 < n$. Then loop over odd $n = 9, 11, 13, \dots$, skipping primes, until one
is not expressible.
:::

:::solution
```python
def is_prime(n):
    return n >= 2 and all(n % d != 0 for d in range(2, int(n**0.5) + 1))

def expressible(n):
    k = 1
    while 2 * k * k < n:
        if is_prime(n - 2 * k * k):
            return True
        k += 1
    return False

def goldbach_other():
    n = 9
    while True:
        if not is_prime(n) and not expressible(n):
            return n
        n += 2
```
1. The claim is $\forall n\, \big( (n \text{ odd} \land n \text{ composite}) \to \exists p\, \exists k\, (\ldots) \big)$.
   A counterexample must be odd and composite (hypothesis true) and not expressible (conclusion false).
2. `expressible` is the inner $\exists$: it tries each $k$ and asks whether the remainder is prime.
3. The outer loop is the search for a counterexample: it returns **5777** $= 53 \times 109$. So
   Goldbach's other conjecture is false, though it held for over 2,000 odd composites. This
   counterexample was found by hand by Moritz Stern and his students in 1856; with Python it
   takes a fraction of a second.
:::
:::

:::summary
- A **proof** is a chain of justified statements from definitions, known facts and assumptions to the claim. Examples and computer checks are evidence, not proof, but they are the right first step.
- Start from **precise definitions**: $n$ even means $n = 2k$; odd means $n = 2k + 1$; $a \mid b$ means $b = ak$ (each for some integer $k$).
- **Direct proof** of $\forall x\, (P(x) \to Q(x))$: let $x$ be arbitrary, assume $P(x)$, unpack definitions, compute, repack into the definition of $Q(x)$.
- **Proof by cases** splits the possibilities (even/odd, remainders mod 3) and proves each.
- **Existence** is proved by exhibiting and checking a witness, which a computer search can find.
- **One counterexample disproves a universal claim**; it must satisfy the hypothesis and break the conclusion. Searching for counterexamples is a job for code.
- Write proofs in sentences, introduce every variable, never reuse a witness's letter, and never assume what you are proving.
:::
