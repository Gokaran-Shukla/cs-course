---
title: "Project: Five theorems about the Fibonacci numbers"
---

The Fibonacci numbers $0, 1, 1, 2, 3, 5, 8, 13, 21, 34, \dots$ are full of patterns. Some of the
patterns are theorems; some only look like theorems for a while and then break. In this project
you play both roles a working mathematician plays: the **experimenter**, who uses a computer to
find patterns and hunt for counterexamples, and the **prover**, who turns a pattern into a
certainty that holds for every $n$. Everything you need is in the six lessons of this module.

## What you'll do

You will produce two things:

1. **A short proof document** (a Markdown file, a LaTeX file, or neat handwriting photographed):
   five theorems about the Fibonacci numbers, each stated precisely and proved in full, plus a
   disproof of one tempting false statement.
2. **A Python program**, `fib_check.py`, that checks each of the five theorems for every $n$ up to
   at least $1000$, finds the counterexample to the false statement automatically, and prints a
   clear report.

The proofs give certainty; the program gives evidence and catches mistakes. Neither replaces the
other: a proof with an algebra slip can "prove" something false, and a program that passes for
$n \le 1000$ proves nothing about $n = 1001$.

## Specification

Throughout, $F_0 = 0$, $F_1 = 1$ and $F_n = F_{n-1} + F_{n-2}$ for $n \ge 2$.

**The five theorems.** Prove each of these.

| # | Theorem | For | Suggested method |
|---|---|---|---|
| 1 | $F_0 + F_1 + \dots + F_n = F_{n+2} - 1$ | $n \ge 0$ | induction |
| 2 | $F_1^2 + F_2^2 + \dots + F_n^2 = F_n F_{n+1}$ | $n \ge 1$ | induction |
| 3 | $F_n$ is even **if and only if** $3 \mid n$ | $n \ge 0$ | strong induction, or induction on $k$ for $n = 3k, 3k+1, 3k+2$ |
| 4 | $\gcd(F_n, F_{n+1}) = 1$ (consecutive terms share no factor $> 1$) | $n \ge 0$ | induction, or contradiction plus divisibility |
| 5 | Cassini's identity: $F_{n-1}F_{n+1} - F_n^2 = (-1)^n$ | $n \ge 1$ | induction |

**The trap.** Here is a statement that looks true for the first few cases:

> For every prime $p \ge 3$, the Fibonacci number $F_p$ is prime.

Disprove it with an explicit counterexample, checked by hand (show the factorisation).

**The program** must:

* compute $F_n$ exactly with Python integers (no floating point anywhere: $F_{1000}$ has 209
  digits, and floats only keep about 16),
* contain one function per theorem, each returning `True` or the first $n$ where the claim fails,
* contain a counterexample search for the trap,
* print a report with one line per statement, saying what was checked and the result.

**Your write-up** must, for each theorem: state it with its range of $n$; name the method; give
the base case(s); state the inductive hypothesis (or the assumption for contradiction) in full;
and justify every step in words.

## Leads

**First step.** Before proving anything, look at the numbers. Run the code below, then extend it.
Print $F_n$, $F_n \bmod 2$, the running sum, the running sum of squares, and
$F_{n-1}F_{n+1} - F_n^2$ side by side, and *look*. Every theorem in the table is visible in that
printout.

```python run
def fib_list(N):
    """Return [F_0, F_1, ..., F_N] using exact integers."""
    F = [0, 1]
    while len(F) <= N:
        F.append(F[-1] + F[-2])
    return F[:N + 1]

F = fib_list(15)
running = 0
print(" n   F_n  parity  sum F_0..F_n   F_(n-1)F_(n+1) - F_n^2")
for n in range(1, 14):
    running = sum(F[:n + 1])
    cassini = F[n - 1] * F[n + 1] - F[n] ** 2
    print(f"{n:2} {F[n]:5} {F[n] % 2:5} {running:12} {cassini:16}")
```

**A checking harness.** This pattern turns a claim into a function that either confirms it on a
range or names the first failure. Reuse it for every theorem:

```python run
def check(claim, ns):
    """Return True if claim(n) holds for every n in ns, else the first n where it fails."""
    for n in ns:
        if not claim(n):
            return n
    return True

def fib_list(N):
    F = [0, 1]
    while len(F) <= N:
        F.append(F[-1] + F[-2])
    return F[:N + 1]

F = fib_list(1002)
# a deliberately WRONG version of theorem 1, to see the harness catch it:
print("wrong sum formula:", check(lambda n: sum(F[:n + 1]) == F[n + 1] - 1, range(0, 1000)))
```

The wrong formula fails at $n = 1$: a harness that can say *no* is the only kind worth trusting.
Always test your checker on a broken claim first.

**Tools.** Only plain Python: lists, loops, `math.gcd`, and your `is_prime` from the lessons.
For the write-up, the proof templates in lessons 4 to 6 (direct proof, contrapositive,
contradiction, induction and strong induction).

**Reading.** Lehman, Leighton and Meyer, *Mathematics for Computer Science* (MIT), the chapters on
induction and number theory; Daniel J. Velleman, *How to Prove It*, chapter 6 (induction).
For much more about these numbers: Thomas Koshy, *Fibonacci and Lucas Numbers with Applications*.

## Milestones

:::note Milestone 1: the generator and the evidence
Write `fib_list(N)` and the `check` harness, and confirm all five theorems numerically for
$n \le 1000$ before writing a single proof. Also print $F_p$ for the first ten primes $p \ge 3$ and
factor them with your `smallest_prime_factor` from lesson 5.

:::hint
If any theorem fails your check, the bug is almost certainly an off-by-one error in your indices:
compare `F[n + 2]` with `F[n + 1]`, and `F[1:n + 1]` (which starts at $F_1$) with `F[:n + 1]`
(which starts at $F_0$).
:::
:::

:::note Milestone 2: the two sum identities (theorems 1 and 2)
Prove both by ordinary induction. For each, write the target $P(n+1)$ on scrap paper first.

:::hint
Theorem 1's step: the new term is $F_{n+1}$, and $F_{n+2} - 1 + F_{n+1}$ simplifies with one use
of the Fibonacci rule. Theorem 2's step: the new term is $F_{n+1}^2$; factor $F_{n+1}$ out of
$F_n F_{n+1} + F_{n+1}^2$ and see what is left in the bracket.
:::
:::

:::note Milestone 3: Cassini's identity (theorem 5)
This is the hardest algebra in the project. Prove it by induction on $n$, with base case $n = 1$.

:::hint
In the step you want $F_n F_{n+2} - F_{n+1}^2$. Replace $F_{n+2}$ by $F_{n+1} + F_n$, and replace
one $F_{n+1}$ in $F_{n+1}^2 = F_{n+1} \cdot F_{n+1}$ by $F_n + F_{n-1}$. After expanding, several
terms cancel, and you should see $-(F_{n-1}F_{n+1} - F_n^2)$, which the IH turns into
$-(-1)^n = (-1)^{n+1}$.
:::
:::

:::note Milestone 4: parity and common factors (theorems 3 and 4)
Theorem 3 is an "if and only if", so it needs both directions; the cleanest route is to prove the
three statements "$F_{3k}$ is even, $F_{3k+1}$ is odd, $F_{3k+2}$ is odd" together by induction on
$k$. Theorem 4 can be done by induction or by contradiction.

:::hint
Theorem 3: parity follows lesson 4's rules (odd + odd = even, even + odd = odd). From the three
facts for $k$, derive the three facts for $k + 1$; then explain why they give both directions of
the "iff". Theorem 4: if $d$ divides both $F_n$ and $F_{n+1}$, lesson 4's divisibility result says
$d$ divides $F_{n+1} - F_n = F_{n-1}$. Keep going down. Where does it end?
:::
:::

:::note Milestone 5: the trap and the report
Find the smallest prime $p \ge 3$ for which $F_p$ is composite, factor it, and add the disproof to
your document. Then finish `fib_check.py` so that running it prints a six-line report.

:::hint
The counterexample is less than 20. Its factorisation uses two primes, both larger than 30; your
`smallest_prime_factor` finds them instantly. Remember that a disproof needs only one checked
case, and that it must satisfy the hypothesis ($p$ prime, $p \ge 3$) and break the conclusion.
:::
:::

:::note Milestone 6: read your proofs as a sceptic
Leave your document for a day, then reread every proof as if a classmate wrote it and you are
trying to find a hole. Use the checklist in the next section, and fix what you find.

:::hint
The most common hole in this project is in theorem 3 or 4: a step that uses a fact for $n - 1$
when $n - 1$ is not yet covered by the base cases. Check the step at the smallest $n$ it must
handle.
:::
:::

## How to check your work

**Your proofs.**

* Each base case is checked against the *actual* statement, with numbers substituted.
* The inductive hypothesis is written out in full, and you can point to the exact line where it is
  used. If you cannot, something is wrong.
* The step is valid for the *smallest* $n$ it covers. For any step that reaches back two terms,
  you have two base cases.
* Every variable is introduced ("let $n \ge 1$", "for some integer $k$").
* Nothing is assumed that you are trying to prove, and no proof works backwards from the goal.
* **The breaking test:** change a theorem slightly so it becomes false (for example, $F_{n+1} - 1$
  in theorem 1) and walk through your proof. It must fail somewhere. If your proof would "prove"
  the false version too, it does not prove the true one.
* Ask a friend to read one proof aloud and explain each step back to you.

**Your program.**

* Run every check on a deliberately wrong claim and confirm that it reports the right failing $n$.
* Compare `fib_list` against an independent implementation (a simple recursive one for $n \le 25$).
* Confirm $F_{100} = 354224848179261915075$ and that $F_{1000}$ has 209 digits.
* Never use `**0.5`, division `/` or floats in the checks; `//`, `%` and `math.gcd` keep everything
  exact.

## Stretch goals

* **Addition formula.** Prove $F_{m+n} = F_m F_{n+1} + F_{m-1} F_n$ for $m \ge 1$, $n \ge 0$
  (induct on $n$ with $m$ fixed), and check it for all $m, n \le 100$.
* **Divisibility.** Use the addition formula to prove $F_m \mid F_{km}$ for all $k \ge 1$. Then
  test the stronger fact $\gcd(F_m, F_n) = F_{\gcd(m, n)}$ numerically.
* **Golden ratio bounds.** With $\varphi = \frac{1 + \sqrt5}{2}$, which satisfies $\varphi^2 = \varphi + 1$,
  prove $\varphi^{n-2} \le F_n \le \varphi^{n-1}$ for $n \ge 1$ by strong induction. This sharpens the
  lesson's $F_n < 2^n$. Plot $F_n / \varphi^n$ with matplotlib.
* **Speed.** Use the identities $F_{2k} = F_k(2F_{k+1} - F_k)$ and $F_{2k+1} = F_k^2 + F_{k+1}^2$
  (prove them from the addition formula) to compute $F_n$ with about $\log_2 n$ steps, and time it
  against the loop for $n = 10^5$.

:::challenge Build your own
Design a small "conjecture lab" of your own: find patterns with code, prove what is true, and
refute what is not. Three ideas to start from:

1. **Collatz explorer.** The Collatz map sends $n$ to $n/2$ if $n$ is even and $3n + 1$ if $n$ is odd;
   the famous open conjecture says every start eventually reaches 1. Build a tool that measures
   stopping times, finds record holders and plots them. *Lead:* you cannot prove the conjecture
   (nobody can), but you *can* prove small theorems about the map, such as "if $n \equiv 1 \pmod 4$
   and $n > 1$, then after three steps the value is smaller than $n$". Start by proving that one,
   then search for more with your tool.
2. **Truth-table and tautology engine.** Write a program that reads a formula such as
   `(p -> q) & ~q -> ~p` as text, prints its truth table, decides whether it is a tautology, and
   checks whether two formulas are equivalent. *Lead:* begin with formulas in Python syntax and
   `eval`, using `itertools.product` as in lesson 1; then write a tiny parser of your own so that
   `->` and `<->` work. Test it on every law in lesson 1's table.
3. **Sums-of-powers detective.** Lesson 6 proved formulas for $\sum i$, $\sum i^2$ and
   $\sum i^3$. Find the formula for $\sum_{i=1}^n i^4$ yourself. *Lead:* compute the sums for
   $n = 0, \dots, 6$, assume the answer is a polynomial of degree 5 in $n$, and solve for its six
   coefficients with `sympy` (or with fractions and your own elimination code); then prove the
   formula you found by induction and check it for $n \le 1000$.
:::
