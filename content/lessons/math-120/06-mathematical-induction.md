---
title: "Mathematical induction"
minutes: 75
objectives:
  - "State the principle of mathematical induction and explain why it proves a statement for infinitely many n"
  - "Write induction proofs of formulas for sums, inequalities and divisibility facts"
  - "Use strong induction, with the right number of base cases, for statements such as prime factorisation and Fibonacci bounds"
  - "Verify an induction claim for many values in Python before proving it, and connect induction to recursive code"
  - "Spot the common errors that make an induction 'proof' invalid"
---

Add up the first $n$ whole numbers: $1 + 2 + \dots + n$. For $n = 100$ you get 5050, and the young
Carl Friedrich Gauss is said to have spotted the shortcut $\frac{n(n+1)}{2}$ in seconds. Python can
confirm the formula for every $n$ up to a million in a moment. But a million is not "every". There
are infinitely many $n$, and no loop finishes them. Yet the formula *is* true for all of them, and
there is a way to prove it with a few lines of algebra. The trick is to stop checking values one at
a time and instead prove two things: the formula holds for $n = 1$, and **whenever** it holds for
some $n$, it also holds for $n + 1$. Like a line of dominoes, the first one falls, and each falling
domino knocks over the next, so they all fall. This is **mathematical induction**, the most important
proof technique in computer science, because loops, recursion and data structures are all built by
"one more step".

## The principle of induction

:::theorem The principle of mathematical induction
Let $P(n)$ be a statement about the integer $n$, and let $b$ be an integer. Suppose

1. **Base case**: $P(b)$ is true, and
2. **Inductive step**: for every $n \ge b$, if $P(n)$ is true then $P(n + 1)$ is true.

Then $P(n)$ is true for every integer $n \ge b$.
:::

In symbols: $\big(P(b) \land \forall n \ge b\; (P(n) \to P(n+1))\big) \to \forall n \ge b\; P(n)$.

Why does this work? The base case gives $P(b)$. The inductive step with $n = b$ gives
$P(b) \to P(b + 1)$, so $P(b+1)$. With $n = b + 1$ it gives $P(b+2)$, and so on. Any particular
$n$, however large, is reached after finitely many steps. Two proofs cover infinitely many cases.

In the inductive step, the assumption "$P(n)$ is true" is called the **inductive hypothesis**
(IH). You are not assuming what you want to prove: you are proving the *implication*
$P(n) \to P(n+1)$, and as lesson 4 taught, a direct proof of an implication starts by assuming its
hypothesis.

:::important The template for a proof by induction
1. **Statement.** Write $P(n)$ explicitly, and say for which $n$ you claim it.
2. **Base case.** Check $P(b)$ directly.
3. **Inductive step.** Let $n \ge b$ be arbitrary and **assume $P(n)$** (the IH). Write down
   $P(n+1)$, the goal. Find $P(n)$ inside $P(n+1)$, use the IH, and finish.
4. **Conclusion.** "By induction, $P(n)$ holds for all $n \ge b$." $\blacksquare$
:::

Before proving anything, check the claim numerically. It costs seconds and catches false claims
and typos in formulas:

```python run
def P(n):
    return sum(range(1, n + 1)) == n * (n + 1) // 2

print("checked n = 1..2000:", all(P(n) for n in range(1, 2001)))
print("n = 100:", sum(range(1, 101)), "and the formula gives", 100 * 101 // 2)
```

## Sums

:::example The sum of the first $n$ integers
**Problem.** Prove that for every integer $n \ge 1$,
$$1 + 2 + \dots + n = \frac{n(n+1)}{2}.$$

**Plan.** $P(n)$ is the equation itself. In the inductive step, the sum up to $n+1$ is the sum up
to $n$ plus the new term $n + 1$; replace the first part using the IH.

**Solution.**

1. **Statement.** $P(n)$: $\;1 + 2 + \dots + n = \frac{n(n+1)}{2}$.
2. **Base case** $n = 1$: the left side is $1$; the right side is $\frac{1 \cdot 2}{2} = 1$. Equal.
3. **Inductive step.** Let $n \ge 1$ and assume $P(n)$. We must show
   $1 + 2 + \dots + n + (n+1) = \frac{(n+1)(n+2)}{2}$.
   $$\begin{aligned}
   1 + 2 + \dots + n + (n+1) &= \frac{n(n+1)}{2} + (n+1) && \text{by the IH} \\
   &= \frac{n(n+1) + 2(n+1)}{2} \\
   &= \frac{(n+1)(n+2)}{2}. && \text{factor out } (n+1)
   \end{aligned}$$
   This is $P(n+1)$.
4. **Conclusion.** By induction, $P(n)$ holds for every $n \ge 1$. $\blacksquare$

**Check.** The final line has exactly the form of the formula with $n$ replaced by $n+1$, which is
the target to aim for. Writing the target down *before* the algebra tells you to factor out
$(n+1)$ rather than expand everything.
:::

The same pattern proves many sums. In sigma notation, $\sum_{i=1}^{n} a_i$ means
$a_1 + a_2 + \dots + a_n$, and the key fact in every inductive step is
$$\sum_{i=1}^{n+1} a_i = \Big(\sum_{i=1}^{n} a_i\Big) + a_{n+1}.$$

**Geometric sum.** For $n \ge 0$, $\;2^0 + 2^1 + \dots + 2^n = 2^{n+1} - 1$. (In binary,
$111\ldots1$ with $n+1$ ones is one less than $1000\ldots0$; that is why a $k$-bit unsigned integer
holds at most $2^k - 1$.)

* *Base* $n = 0$: $2^0 = 1 = 2^1 - 1$.
* *Step*: assume $\sum_{i=0}^{n} 2^i = 2^{n+1} - 1$. Then
  $\sum_{i=0}^{n+1} 2^i = (2^{n+1} - 1) + 2^{n+1} = 2 \cdot 2^{n+1} - 1 = 2^{n+2} - 1$. $\blacksquare$

```python run
for name, lhs, rhs, start in [
    ("1 + ... + n = n(n+1)/2",   lambda n: sum(range(1, n + 1)),             lambda n: n * (n + 1) // 2, 1),
    ("2^0 + ... + 2^n = 2^(n+1)-1", lambda n: sum(2**i for i in range(n + 1)), lambda n: 2**(n + 1) - 1,  0),
    ("1 + 3 + ... + (2n-1) = n^2", lambda n: sum(range(1, 2 * n, 2)),        lambda n: n * n,            1),
]:
    print(f"{name:32}", all(lhs(n) == rhs(n) for n in range(start, 500)))
```

## Inequalities and divisibility

Induction is not only for equations. For an **inequality**, the inductive step usually needs an
extra estimate. And the base case need not be $n = 1$: it is wherever the claim starts being true.

:::example $2^n > n^2$ for large enough $n$
**Problem.** For which $n$ is $2^n > n^2$? Find out numerically, then prove it from that point on.

**Plan.** Let Python list where it holds. Then induct from the right base case. In the step,
$2^{n+1} = 2 \cdot 2^n > 2n^2$ by the IH, so we need $2n^2 \ge (n+1)^2$.

**Solution.**

```python run
for n in range(0, 12):
    print(n, 2**n, n**2, "holds" if 2**n > n**2 else "fails")
```

It holds for $n = 0, 1$, fails for $n = 2, 3, 4$, and holds from $n = 5$ on. Claim: $2^n > n^2$ for
all $n \ge 5$.

1. **Base case** $n = 5$: $2^5 = 32 > 25 = 5^2$.
2. **Inductive step.** Let $n \ge 5$ and assume $2^n > n^2$. Then
   $$2^{n+1} = 2 \cdot 2^n > 2n^2 = n^2 + n^2.$$
3. Since $n \ge 5$, we have $n^2 \ge 5n = 2n + 3n > 2n + 1$. So
   $$n^2 + n^2 > n^2 + 2n + 1 = (n+1)^2.$$
4. Combining, $2^{n+1} > (n+1)^2$, which is $P(n+1)$.
5. By induction, $2^n > n^2$ for every $n \ge 5$. $\blacksquare$

**Check.** Step 3 used $n \ge 5$ (indeed $n \ge 3$ would do). If you tried base case $n = 1$, the
step would need $n^2 > 2n + 1$ at $n = 1$, which is false: the proof itself tells you why the claim
fails at $n = 2$. Base case and step must fit together.
:::

:::example A divisibility pattern
**Problem.** Prove that $3 \mid 4^n - 1$ for every $n \ge 0$.

**Plan.** In the step, relate $4^{n+1} - 1$ to $4^n - 1$: write $4^{n+1} = 4 \cdot 4^n$ and make
$4^n - 1$ appear.

**Solution.**

```python run
print([(4**n - 1) // 3 for n in range(8)], all((4**n - 1) % 3 == 0 for n in range(300)))
```

1. **Base case** $n = 0$: $4^0 - 1 = 0 = 3 \cdot 0$, so $3 \mid 0$.
2. **Inductive step.** Let $n \ge 0$ and assume $3 \mid 4^n - 1$, say $4^n - 1 = 3k$ for an integer $k$.
3. Then $4^{n+1} - 1 = 4 \cdot 4^n - 1 = 4(4^n - 1) + 4 - 1 = 4 \cdot 3k + 3 = 3(4k + 1)$.
4. Since $4k + 1$ is an integer, $3 \mid 4^{n+1} - 1$.
5. By induction, $3 \mid 4^n - 1$ for all $n \ge 0$. $\blacksquare$

**Check.** The trick in step 3, "add and subtract to make the IH appear", is the standard move
for divisibility by induction. (There is also a direct proof: $4 = 3 + 1$, so $4^n$ leaves remainder 1
on division by 3. Several proofs of one fact is normal and healthy.)
:::

## Strong induction

Sometimes $P(n+1)$ does not follow from $P(n)$ alone but from some *earlier* case, or several.
**Strong induction** lets you assume *all* earlier cases.

:::theorem The principle of strong induction
Suppose that $P(b)$ is true and that for every $n \ge b$,
$$\big(P(b) \land P(b+1) \land \dots \land P(n)\big) \to P(n+1).$$
Then $P(n)$ holds for every $n \ge b$.
:::

It is no stronger than ordinary induction (apply ordinary induction to $Q(n)$ = "$P(b), \dots, P(n)$
are all true"), but it is far more convenient. If the step uses the previous **two** cases, as with
Fibonacci numbers, you need **two** base cases, because the step cannot start until two consecutive
values are known.

:::example Every integer $n \ge 2$ is a product of primes
**Problem.** Prove that every integer $n \ge 2$ can be written as a product of one or more primes.

**Plan.** If $n+1$ is prime, it is a product of one prime. If not, $n + 1 = ab$ with smaller
factors $a$ and $b$. These are not $n$, so ordinary induction's IH ($P(n)$ only) is useless; but
strong induction lets us assume $P(a)$ and $P(b)$.

**Solution.** Let $P(n)$ be "$n$ is a product of primes".

1. **Base case** $n = 2$: $2$ is prime, a product of one prime.
2. **Inductive step.** Let $n \ge 2$ and assume $P(k)$ for every $k$ with $2 \le k \le n$.
   Consider $n + 1$.
3. **Case 1: $n+1$ is prime.** Then it is a product of one prime.
4. **Case 2: $n+1$ is composite.** Then $n + 1 = ab$ with integers $2 \le a, b \le n$. (Since
   $a \ge 2$, $b = \frac{n+1}{a} \le \frac{n+1}{2} \le n$, and the same for $a$.)
5. By the strong IH, $a = p_1 \cdots p_r$ and $b = q_1 \cdots q_s$ are products of primes. So
   $n + 1 = p_1 \cdots p_r\, q_1 \cdots q_s$ is a product of primes.
6. By strong induction, every $n \ge 2$ is a product of primes. $\blacksquare$

**Check.** The recursive code below follows the proof line for line: a prime is returned as itself
(case 1), and a composite is split and both halves factorised (case 2). The proof is exactly the
argument that this recursion always terminates with a correct answer.

```python run
def factorise(n):
    """Return a list of primes whose product is n (n >= 2), following the strong induction proof."""
    for a in range(2, int(n**0.5) + 1):
        if n % a == 0:                 # case 2: n = a * b with 2 <= a, b < n
            return factorise(a) + factorise(n // a)
    return [n]                          # case 1: n is prime

for n in [2, 12, 97, 360, 30031, 2**10 * 3**4]:
    print(n, "=", " * ".join(map(str, factorise(n))))
```
:::

The **Fibonacci numbers** are defined by $F_0 = 0$, $F_1 = 1$ and $F_{n} = F_{n-1} + F_{n-2}$ for
$n \ge 2$: $0, 1, 1, 2, 3, 5, 8, 13, 21, \dots$ Because each is built from the previous two, facts
about them are natural targets for strong induction with two base cases.

:::example Fibonacci numbers grow slower than powers of 2
**Problem.** Prove that $F_n < 2^n$ for every $n \ge 0$.

**Plan.** $F_{n+1} = F_n + F_{n-1}$ involves two earlier terms, so assume the claim for both and
use two base cases.

**Solution.**

```python run
F = [0, 1]
while len(F) < 60:
    F.append(F[-1] + F[-2])
print(F[:12])
print("F_n < 2^n for n < 60:", all(F[n] < 2**n for n in range(60)))
print("ratio F_n / 2^n at n = 10, 30, 59:", [round(F[n] / 2**n, 6) for n in (10, 30, 59)])
```

1. **Base cases.** $n = 0$: $F_0 = 0 < 1 = 2^0$. $n = 1$: $F_1 = 1 < 2 = 2^1$.
2. **Inductive step.** Let $n \ge 1$ and assume $F_k < 2^k$ for all $0 \le k \le n$. Then
   $$F_{n+1} = F_n + F_{n-1} < 2^n + 2^{n-1} < 2^n + 2^n = 2^{n+1}.$$
   (Both $n$ and $n - 1$ are between $0$ and $n$, so the strong IH applies to both.)
3. By strong induction, $F_n < 2^n$ for all $n \ge 0$. $\blacksquare$

**Check.** Why two base cases? The step for $n + 1$ uses $n - 1$, which only exists (is $\ge 0$)
when $n \ge 1$. So the step proves $P(2)$ from $P(0), P(1)$, then $P(3)$, and so on; $P(1)$ must be
checked directly. The ratios printed by the code shrink fast: the true growth rate is the golden
ratio $\varphi \approx 1.618$, not 2. The module project asks you to prove sharper facts like this.
:::

## Induction and your programs

Induction is how you prove programs correct. A **recursive function** is correct if it is correct on
its base cases and each recursive call, *assuming the smaller calls return correct answers*, builds a
correct answer. That "assuming" is the inductive hypothesis. You already saw this with `factorise`.

A **loop invariant** is a statement that is true before a loop starts and stays true after each
iteration. Proving it is an induction on the number of iterations: the start is the base case, each
iteration is the inductive step. For example, in

```python run
def total(n):
    s, i = 0, 0
    # invariant: s == 0 + 1 + ... + i  ==  i * (i + 1) // 2
    while i < n:
        i += 1
        s += i
        assert s == i * (i + 1) // 2      # the invariant, checked at run time
    return s

print(total(100), total(0), total(1))
```

the invariant holds before the loop ($s = 0$, $i = 0$), and if it holds before an iteration it holds
after (that is exactly the inductive step of Gauss's formula). When the loop ends, $i = n$, so
$s = \frac{n(n+1)}{2}$. You will use invariants to prove algorithms correct throughout the
algorithms track.

## Common induction mistakes

Induction is mechanical enough that errors hide easily. Here is a famous fake proof.

**Claim (false):** all horses are the same colour. "Proof": let $P(n)$ be "in any set of $n$ horses,
all have the same colour". *Base*: one horse has one colour. *Step*: take $n + 1$ horses. Remove
horse $A$: the remaining $n$ have the same colour by the IH. Put $A$ back and remove horse $B$: again
$n$ horses, the same colour. The horses in the middle belong to both groups, so all $n + 1$ share a
colour.

**The flaw**: "the horses in the middle" do not exist when $n + 1 = 2$. Removing $A$ leaves $\{B\}$,
removing $B$ leaves $\{A\}$, and the two groups do not overlap. So $P(1) \to P(2)$ fails; the step is
not valid for *every* $n \ge 1$, and one broken link breaks the whole chain.

**A missing base case.** "Claim: $n = n + 1$ for all $n$. Step: if $n = n + 1$, add 1 to both sides:
$n + 1 = n + 2$." The step is valid! But there is no $n$ for which it starts, so nothing follows.
Both parts are essential.

:::warning Common mistakes
1. **Skipping or botching the base case.** A valid step with no true starting point proves
   nothing. Check the base case against the actual statement, not a simplified version.
2. **The step must work for every $n \ge b$**, including the smallest. Test your step's argument at
   $n = b$ (this is what kills the horses proof).
3. **Assuming the conclusion.** Writing "assume $P(n)$ for all $n$" assumes the theorem. The IH is
   about one arbitrary $n$ (or, for strong induction, all $k$ up to $n$).
4. **Working backwards from $P(n+1)$** to a true statement, without checking that each step
   reverses. Start from one side of $P(n+1)$ and transform it into the other.
5. **Not using the inductive hypothesis.** If your step never uses the IH, either you did not need
   induction or something is wrong.
6. **Too few base cases in strong induction.** If the step reaches back $k$ cases (like $F_{n-1}$),
   you need $k$ base cases.
7. **Trusting a numerical check as a proof.** Verify for many $n$ first, then prove. Lesson 2's
   $n^2 + n + 41$ worked for 40 values and then failed.
:::

:::quiz Quick check
- q: |
    In a proof by induction that $P(n)$ holds for all $n \ge 1$, what do you assume in the inductive step?
  options:
    - '$P(n)$ is true for all $n \ge 1$'
    - '$P(n)$ is true for one arbitrary $n \ge 1$'
    - '$P(n+1)$ is true'
    - '$P(1)$ is true'
  answer: B
  solution: |
    1. The inductive step proves the implication $P(n) \to P(n+1)$ for an arbitrary $n \ge 1$.
    2. So you assume $P(n)$ for that one arbitrary $n$ (the inductive hypothesis) and prove $P(n+1)$: **B**.
    3. A assumes the theorem itself (circular). C assumes the goal. D is the base case, which is proved, not assumed, and alone is not enough to reach $P(n+1)$.
- q: |
    For which values of $n$ is $2^n > n^2$ **false**? Select all that apply.
  type: multi
  options: ["$n = 1$", "$n = 2$", "$n = 3$", "$n = 4$", "$n = 5$"]
  answer: [B, C, D]
  solution: |
    1. $n = 1$: $2 > 1$, true.
    2. $n = 2$: $4 > 4$ is false (they are equal).
    3. $n = 3$: $8 > 9$ is false.
    4. $n = 4$: $16 > 16$ is false.
    5. $n = 5$: $32 > 25$, true, and the inductive proof shows it stays true from here on.
    6. The false cases are **B, C and D**, which is why that proof starts at $n = 5$.
- q: |
    A strong induction proof about $a_n$ uses $a_{n+1} = a_n + 2a_{n-1}$ in its step. How many base cases does it need?
  options: ["None", "One", "Two", "Three"]
  answer: C
  solution: |
    1. The step reaches back two terms: to prove $P(n+1)$ it uses $P(n)$ and $P(n-1)$.
    2. The first value the step can produce is the one after two known values, so the first two values must be checked directly.
    3. So it needs **two** base cases: **C**. With only one, the step would need a term before the start, which does not exist.
- q: |
    What is wrong with the "all horses are the same colour" proof?
  options:
    - 'The base case $n = 1$ is false'
    - 'The inductive step fails when going from $n = 1$ to $n = 2$, because the two groups of $n$ horses do not overlap'
    - 'Induction cannot be used for statements about sets'
    - 'It should have used strong induction'
  answer: B
  solution: |
    1. The base case is fine: one horse has one colour, so A is wrong.
    2. The step relies on a horse that belongs to both groups. For $n + 1 = 2$, the groups $\{B\}$ and $\{A\}$ share no horse, so the step $P(1) \to P(2)$ fails: **B**.
    3. Induction works perfectly well for statements about sets (C is wrong), and strong induction would not repair a step that fails (D is wrong).
:::

## Exercises

:::exercise [easy] Sum of even numbers
Prove by induction that for every $n \ge 1$: $\;2 + 4 + 6 + \dots + 2n = n(n+1)$.

:::solution
Let $P(n)$ be $2 + 4 + \dots + 2n = n(n+1)$.

* **Base case** $n = 1$: left side $2$, right side $1 \cdot 2 = 2$. Equal.
* **Inductive step.** Let $n \ge 1$ and assume $P(n)$. Then
  $$2 + 4 + \dots + 2n + 2(n+1) = n(n+1) + 2(n+1) = (n+1)(n+2),$$
  using the IH for the first $n$ terms and factoring out $(n+1)$. This is $P(n+1)$.

By induction, $P(n)$ holds for all $n \ge 1$. $\blacksquare$ (Also: it is twice Gauss's sum,
$2 \cdot \frac{n(n+1)}{2}$, a direct proof.)
:::
:::

:::exercise [easy] Sum of odd numbers
Prove by induction that $1 + 3 + 5 + \dots + (2n - 1) = n^2$ for every $n \ge 1$. Then explain the
picture: why does adding the next odd number to a square of dots give the next square?

:::solution
* **Base case** $n = 1$: $1 = 1^2$.
* **Inductive step.** Assume $1 + 3 + \dots + (2n - 1) = n^2$. The next odd number is
  $2(n+1) - 1 = 2n + 1$. So
  $$1 + 3 + \dots + (2n-1) + (2n+1) = n^2 + 2n + 1 = (n+1)^2.$$

By induction the formula holds for all $n \ge 1$. $\blacksquare$

**Picture.** An $n \times n$ square of dots becomes $(n+1) \times (n+1)$ by adding a new row of $n$,
a new column of $n$, and one corner dot: $2n + 1$ dots, the next odd number. The inductive step is
that picture written in algebra.

```text
 n = 3        n = 4
 o o o .      o o o o
 o o o .      o o o o
 o o o .      o o o o
 . . . .      o o o o      the dots marked . are the 2*3 + 1 = 7 new ones
```
:::
:::

:::exercise [easy] Check before you prove
Write `first_mismatch(lhs, rhs, start, stop)` returning the first `n` in `range(start, stop)` with
`lhs(n) != rhs(n)`, or `None` if they agree everywhere. Use it to test the claim
$1^3 + 2^3 + \dots + n^3 = \left(\frac{n(n+1)}{2}\right)^2$, and to expose a wrong formula.

```python starter
def first_mismatch(lhs, rhs, start, stop):
    pass

cubes = lambda n: sum(i**3 for i in range(1, n + 1))
print(first_mismatch(cubes, lambda n: (n * (n + 1) // 2) ** 2, 1, 1000))
```
```python tests
cubes = lambda n: sum(i**3 for i in range(1, n + 1))
assert first_mismatch(cubes, lambda n: (n * (n + 1) // 2) ** 2, 1, 1000) is None, "the cube formula is right"
assert first_mismatch(cubes, lambda n: n**3 * (n + 1) // 2, 1, 100) == 2, "this wrong formula first fails at n = 2"
assert first_mismatch(lambda n: n, lambda n: n, 5, 5) is None, "empty range: nothing to mismatch"
print("All tests passed")
```

:::solution
```python
def first_mismatch(lhs, rhs, start, stop):
    for n in range(start, stop):
        if lhs(n) != rhs(n):
            return n
    return None
```
The function searches for a counterexample to $\forall n\, (\text{lhs}(n) = \text{rhs}(n))$ over a
finite range. `None` for the cube formula is evidence, not proof; the proof is an induction (the
step uses $\left(\frac{n(n+1)}{2}\right)^2 + (n+1)^3 = \frac{(n+1)^2(n^2 + 4n + 4)}{4} = \left(\frac{(n+1)(n+2)}{2}\right)^2$).
The wrong formula $\frac{n^3(n+1)}{2}$ agrees at $n = 1$ (both are 1) but fails at $n = 2$: $9$
versus $12$. A formula that is right at the base case alone can still be wrong.
:::
:::

:::exercise [medium] Sum of squares
Prove that for every $n \ge 1$: $\;1^2 + 2^2 + \dots + n^2 = \dfrac{n(n+1)(2n+1)}{6}$.

:::hint
In the step you need $\frac{n(n+1)(2n+1)}{6} + (n+1)^2 = \frac{(n+1)(n+2)(2n+3)}{6}$. Factor out
$\frac{n+1}{6}$ first, then show the remaining bracket is $(n+2)(2n+3)$.
:::

:::solution
* **Base case** $n = 1$: left $1$, right $\frac{1 \cdot 2 \cdot 3}{6} = 1$.
* **Inductive step.** Assume the formula for $n$. Then
  $$\begin{aligned}
  1^2 + \dots + n^2 + (n+1)^2 &= \frac{n(n+1)(2n+1)}{6} + (n+1)^2 \\
  &= \frac{n+1}{6}\big(n(2n+1) + 6(n+1)\big) \\
  &= \frac{n+1}{6}\big(2n^2 + 7n + 6\big) \\
  &= \frac{(n+1)(n+2)(2n+3)}{6},
  \end{aligned}$$
  since $(n+2)(2n+3) = 2n^2 + 7n + 6$. That is the formula with $n+1$ in place of $n$
  ($2(n+1) + 1 = 2n + 3$).

By induction, the formula holds for all $n \ge 1$. $\blacksquare$
:::
:::

:::exercise [medium] Factorials beat powers of 2
Prove that $n! > 2^n$ for every $n \ge 4$. Why does the proof start at 4?

:::hint
$(n+1)! = (n+1) \cdot n!$. Use the IH on $n!$ and then $n + 1 > 2$.
:::

:::solution
* **Base case** $n = 4$: $4! = 24 > 16 = 2^4$.
* **Inductive step.** Let $n \ge 4$ and assume $n! > 2^n$. Then
  $$(n+1)! = (n+1) \cdot n! > (n+1) \cdot 2^n > 2 \cdot 2^n = 2^{n+1},$$
  using the IH, and then $n + 1 \ge 5 > 2$.

By induction, $n! > 2^n$ for all $n \ge 4$. $\blacksquare$

It starts at 4 because that is the first case where it is true: $1! = 1 < 2$, $2! = 2 < 4$,
$3! = 6 < 8$, $4! = 24 > 16$. The step itself would work from any $n \ge 2$; the base case is what
pins the start. (This fact matters in algorithms: trying all $n!$ orderings is far slower than trying
all $2^n$ subsets.)
:::
:::

:::exercise [medium] Factorisation, recursively
Write `factorise(n)` that returns a **sorted** list of primes whose product is `n`, for any integer
`n >= 2`. Make it recursive, mirroring the strong induction proof: if some `a` with
$2 \le a \le \sqrt n$ divides `n`, factorise `a` and `n // a` and combine; otherwise `n` is prime.

```python starter
def factorise(n):
    pass
```
```python tests
from math import prod
def is_prime(m):
    return m >= 2 and all(m % d for d in range(2, int(m**0.5) + 1))
assert factorise(2) == [2]
assert factorise(360) == [2, 2, 2, 3, 3, 5]
assert factorise(97) == [97]
assert factorise(30031) == [59, 509]
for n in range(2, 2000):
    f = factorise(n)
    assert prod(f) == n, f"product of {f} is not {n}"
    assert all(is_prime(p) for p in f), f"{f} contains a non-prime"
    assert f == sorted(f), "return the primes in increasing order"
print("All tests passed")
```

:::hint
Base case of the recursion: no divisor up to $\sqrt n$ means `n` is prime, so return `[n]`. Use
`sorted(...)` on the combined list.
:::

:::solution
```python
def factorise(n):
    a = 2
    while a * a <= n:
        if n % a == 0:
            return sorted(factorise(a) + factorise(n // a))
        a += 1
    return [n]
```
The correctness argument *is* the strong induction proof:

1. If no $a \le \sqrt n$ divides $n$, then $n$ is prime (lesson 5), and `[n]` is correct: case 1.
2. Otherwise $n = a \cdot (n/a)$ with $2 \le a < n$ and $2 \le n/a < n$. By the strong inductive
   hypothesis (the recursive calls on *smaller* numbers are correct), each call returns primes
   multiplying to its argument, so the combined list multiplies to $n$: case 2.
3. Every recursive call is on a smaller number $\ge 2$, so the recursion must stop: there is no
   infinite descent in the integers $\ge 2$.
:::
:::

:::exercise [hard] Postage stamps
Prove by strong induction that every amount $n \ge 12$ (in cents) can be paid exactly with 4-cent
and 5-cent stamps. Then write `stamps(n)` that returns `(a, b)` with $4a + 5b = n$ and
$a, b \ge 0$, recursively, mirroring your proof.

```python starter
def stamps(n):
    pass
```
```python tests
for n in range(12, 400):
    r = stamps(n)
    assert r is not None, f"no answer for {n}"
    a, b = r
    assert a >= 0 and b >= 0, f"negative stamps for {n}: {r}"
    assert 4 * a + 5 * b == n, f"{r} does not make {n}"
print("stamps(23) =", stamps(23))
print("All tests passed")
```

:::hint
If $n - 4$ can be paid, add one 4-cent stamp. For the step to reach back 4, you need **four**
base cases: 12, 13, 14, 15.
:::

:::solution
**Proof.** Let $P(n)$ be "$n = 4a + 5b$ for some integers $a, b \ge 0$".

* **Base cases.** $12 = 4 \cdot 3$, $13 = 4 \cdot 2 + 5$, $14 = 4 + 5 \cdot 2$, $15 = 5 \cdot 3$.
* **Inductive step.** Let $n \ge 15$ and assume $P(k)$ for all $12 \le k \le n$. Then
  $12 \le n - 3 \le n$, so $P(n - 3)$ holds: $(n + 1) - 4 = n - 3 = 4a + 5b$. Hence
  $n + 1 = 4(a + 1) + 5b$, which is $P(n+1)$.

By strong induction, $P(n)$ holds for all $n \ge 12$. $\blacksquare$ (Four base cases are needed
because the step reaches back four cents: $P(16)$ uses $P(12)$, $P(17)$ uses $P(13)$, and so on.)

```python
def stamps(n):
    base = {12: (3, 0), 13: (2, 1), 14: (1, 2), 15: (0, 3)}
    if n in base:
        return base[n]
    if n < 12:
        return None
    a, b = stamps(n - 4)
    return (a + 1, b)
```
The function is the proof run backwards: to pay $n$, pay $n - 4$ and add a 4-cent stamp, until you
land on a base case. (11 is the largest amount that cannot be paid: try it.)
:::
:::

:::exercise [hard] Find the flaw
Here is a "proof" by strong induction that $2n = 0$ for every integer $n \ge 0$. Find the exact
error.

> *Base case:* $2 \cdot 0 = 0$. *Step:* let $n \ge 0$ and assume $2k = 0$ for all $0 \le k \le n$.
> Write $n + 1 = a + b$ with $a, b$ natural numbers smaller than $n + 1$. By the IH, $2a = 0$ and
> $2b = 0$. So $2(n+1) = 2a + 2b = 0 + 0 = 0$.

:::hint
Try the step for the smallest value, $n = 0$. Can you write $1 = a + b$ with both $a$ and $b$
smaller than 1?
:::

:::solution
The step fails at $n = 0$, i.e. in going from $P(0)$ to $P(1)$. To write $n + 1 = 1$ as $a + b$
with $a, b \in \{0\}$ (natural numbers smaller than 1), we would need $0 + 0 = 1$, impossible. The
only splittings of 1 are $1 + 0$ and $0 + 1$, which use $a = 1$ or $b = 1$, and $P(1)$ is not part
of the IH.

For $n \ge 1$ the split works (take $a = 1$, $b = n$), so the step is valid from $P(1)$ onwards, but
$P(1)$ is never established: the chain breaks at its first link, exactly like the horses. The lesson:
**always test the inductive step at the smallest $n$ it must cover.**
:::
:::

:::exercise [hard] Odd-indexed Fibonacci numbers
With $F_0 = 0$, $F_1 = 1$ and $F_{n} = F_{n-1} + F_{n-2}$, prove that for every $n \ge 1$,
$$F_1 + F_3 + F_5 + \dots + F_{2n-1} = F_{2n}.$$
First check it in Python for $n \le 100$.

:::hint
Ordinary induction suffices. In the step, the new term is $F_{2n+1}$, and you want $F_{2n+2}$. What
does the Fibonacci rule say about $F_{2n} + F_{2n+1}$?
:::

:::solution
```python
F = [0, 1]
while len(F) < 205:
    F.append(F[-1] + F[-2])
print(all(sum(F[2*i - 1] for i in range(1, n + 1)) == F[2*n] for n in range(1, 101)))   # True
```

* **Base case** $n = 1$: the left side is $F_1 = 1$ and the right side is $F_2 = 1$.
* **Inductive step.** Let $n \ge 1$ and assume $F_1 + F_3 + \dots + F_{2n-1} = F_{2n}$. The next term
  on the left is $F_{2(n+1) - 1} = F_{2n+1}$. So
  $$F_1 + F_3 + \dots + F_{2n-1} + F_{2n+1} = F_{2n} + F_{2n+1} = F_{2n+2},$$
  by the IH and then the Fibonacci rule $F_{m} = F_{m-1} + F_{m-2}$ with $m = 2n + 2$. This is the
  claim for $n + 1$.

By induction it holds for all $n \ge 1$. $\blacksquare$ This identity is not one of the project's
five properties; the project page has more Fibonacci facts for you to discover and prove.
:::
:::

:::summary
- **Induction** proves $P(n)$ for all $n \ge b$ from a **base case** $P(b)$ and an **inductive step** $P(n) \to P(n+1)$ for every $n \ge b$. The assumption $P(n)$ in the step is the **inductive hypothesis**.
- In the step, write down the target $P(n+1)$, find $P(n)$ inside it, apply the IH, and finish with algebra. For sums: $\sum_{i=1}^{n+1} a_i = \sum_{i=1}^{n} a_i + a_{n+1}$.
- The base case is wherever the claim starts to hold ($2^n > n^2$ from $n = 5$; $n! > 2^n$ from $n = 4$); the step must be valid for every $n$ from there.
- **Strong induction** assumes $P(b), \dots, P(n)$ to prove $P(n+1)$; it proves every integer $\ge 2$ is a product of primes. If the step reaches back $k$ terms, you need $k$ base cases (two for Fibonacci).
- Recursive functions and loop invariants are proved correct by induction; a recursive program often mirrors its proof.
- Always check numerically first, and check the step at the smallest $n$: that is where fake proofs (all horses the same colour) break.
:::
