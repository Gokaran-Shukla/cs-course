---
title: "Big-O notation"
minutes: 60
objectives:
  - "State the formal definition of big-O and prove simple bounds by choosing constants $c$ and $n_0$"
  - "Explain big-Omega and big-Theta, and why none of them means 'worst case'"
  - "Simplify running-time expressions with the rules for constants, sums, products and logarithms"
  - "Find the running time of code with sequences, loops, nested loops and hidden costs"
---

Algorithm A needs $100n + 500$ steps on an input of size $n$; algorithm B needs $n^2$.
Which is faster? On 50 items, B wins easily: 2,500 steps against 5,500. On 1,000 items, A
wins by a factor of ten: 100,500 steps against a million. On a billion items, A wins by a
factor of ten million. The honest answer is "B for tiny inputs, A for everything else,
and the gap grows without limit". Computer scientists have a precise, compact language for
exactly this kind of statement: **big-O notation**. It lets you say "A is linear, B is
quadratic" and have everyone understand what will happen as the input grows.

## Why we ignore constants and small terms

In lesson 1 you counted steps and found formulas such as $n(n-1)/2$. Real counts are often
messier. Suppose careful counting gives $f(n) = 3n^2 + 5n + 20$ basic operations. Look
at how much of the total each part contributes:

| $n$ | $f(n) = 3n^2 + 5n + 20$ | $3n^2$ alone | share from $3n^2$ |
|---|---|---|---|
| 10 | 370 | 300 | 81% |
| 100 | 30,520 | 30,000 | 98.3% |
| 1,000 | 3,005,020 | 3,000,000 | 99.83% |
| 1,000,000 | $3.000005 \times 10^{12}$ | $3 \times 10^{12}$ | 99.9998% |

As $n$ grows, the **dominant term** $3n^2$ takes over completely; the $5n + 20$ becomes
irrelevant. What about the constant 3? It depends on details that have nothing to do with
the algorithm: what you decided to count as one step, how fast the machine is, which
language you used. Change any of those and 3 becomes 1.7 or 40. But one thing never
changes: double $n$ and $f(n)$ roughly quadruples. That **rate of growth** is what we keep.
So we say $f(n)$ "is $O(n^2)$" (read "big-O of n squared", or "order n squared").

```python run
f = lambda n: 3 * n**2 + 5 * n + 20
for n in [10, 100, 1000, 10**6]:
    print(f"n = {n:>8}:  f(n) = {f(n):>16,}   f(2n)/f(n) = {f(2 * n) / f(n):.4f}")
```

The doubling ratio heads to exactly 4, whatever the constants are.

## The formal definition

Saying "keep the dominant term and drop the constant" is a good rule of thumb, but to be
sure of our reasoning we need a precise definition.

:::definition Big-O
Let $f$ and $g$ be functions from the natural numbers to the non-negative real numbers. We
write $f(n) = O(g(n))$ if there exist positive constants $c$ and $n_0$ such that

$$
f(n) \le c \cdot g(n) \quad \text{for all } n \ge n_0 .
$$
:::

In words: **from some point on, $f$ never rises above a fixed multiple of $g$.** The
constant $c$ is what lets us ignore constant factors; the threshold $n_0$ is what lets us
ignore small inputs, where anything can happen.

```python run
import matplotlib.pyplot as plt

f = lambda n: 3 * n**2 + 5 * n + 20
cg = lambda n: 4 * n**2          # c = 4, g(n) = n^2
ns = list(range(1, 21))
plt.plot(ns, [f(n) for n in ns], "o-", label="f(n) = 3n² + 5n + 20")
plt.plot(ns, [cg(n) for n in ns], "s-", label="c·g(n) = 4n²")
plt.axvline(8, color="grey", linestyle="--", label="n0 = 8")
plt.xlabel("n")
plt.ylabel("steps")
plt.title("From n0 onwards, f(n) stays below c·g(n)")
plt.legend()
plt.show()
```

To prove $f(n) = O(g(n))$ you produce a **witness**: a specific pair $c$, $n_0$, and show
the inequality holds for every $n \ge n_0$.

:::example Proving $3n^2 + 5n + 20 = O(n^2)$, and that it is not $O(n)$
**Problem.** Show that $f(n) = 3n^2 + 5n + 20$ is $O(n^2)$ but not $O(n)$.

**Plan.** For the upper bound, make every term look like a multiple of $n^2$. For the
second part, assume a witness exists and derive a contradiction.

**Solution.**

1. For $n \ge 1$ we have $n \le n^2$ and $1 \le n^2$. So
   $3n^2 + 5n + 20 \le 3n^2 + 5n^2 + 20n^2 = 28n^2$.
2. Therefore $c = 28$, $n_0 = 1$ is a witness: $f(n) = O(n^2)$.
3. A tighter witness also exists. $3n^2 + 5n + 20 \le 4n^2$ is the same as
   $n^2 - 5n - 20 \ge 0$, which holds once $n \ge (5 + \sqrt{105})/2 \approx 7.6$. So
   $c = 4$, $n_0 = 8$ works too. Any one witness is enough; there are infinitely many.
4. Now suppose $f(n) = O(n)$, so $3n^2 + 5n + 20 \le c\,n$ for all $n \ge n_0$. Since
   $5n + 20 > 0$, this gives $3n^2 < c\,n$, so $n < c/3$ for **every** $n \ge n_0$.
5. That is false for any $n$ larger than both $n_0$ and $c/3$. The assumption was wrong, so
   $f(n)$ is not $O(n)$.

**Check.** Test the tighter witness numerically, including the boundary:

```python run
f = lambda n: 3 * n**2 + 5 * n + 20
for n in [6, 7, 8, 9, 100]:
    print(n, f(n), 4 * n**2, f(n) <= 4 * n**2)
print("holds for all 8 <= n < 100000:", all(f(n) <= 4 * n**2 for n in range(8, 100_000)))
```

It fails at $n = 7$ and holds from 8 onwards, just as the algebra said. (A program can only
check finitely many $n$, which is why we still need the proof.)
:::

Two points about the notation trip people up.

* **The equals sign is one-way.** $f(n) = O(g(n))$ really means "$f$ belongs to the set of
  functions that grow no faster than $g$". You can write $n = O(n^2)$ (true: $n \le n^2$ for
  $n \ge 1$) but never $O(n^2) = n$.
* **Big-O is an upper bound, and it need not be tight.** $5n = O(n)$, but also $5n = O(n^2)$
  and $5n = O(2^n)$. All true; only the first is useful. When you analyse an algorithm,
  give the smallest bound you can justify.

## Big-Omega and big-Theta

Big-O says "grows **at most** this fast". Two companions complete the picture.

:::definition Big-Omega and big-Theta
$f(n) = \Omega(g(n))$ ("big-Omega") if there are positive constants $c$ and $n_0$ with
$f(n) \ge c \cdot g(n)$ for all $n \ge n_0$: $f$ grows **at least** as fast as $g$.

$f(n) = \Theta(g(n))$ ("big-Theta") if $f(n) = O(g(n))$ **and** $f(n) = \Omega(g(n))$;
equivalently, there are positive constants $c_1, c_2, n_0$ with
$c_1 g(n) \le f(n) \le c_2 g(n)$ for all $n \ge n_0$: $f$ grows **exactly** as fast as $g$,
up to constant factors.
:::

A handy way to remember them is to compare growth rates the way you compare numbers:

| Notation | Read as | Like |
|---|---|---|
| $f = O(g)$ | $f$ grows no faster than $g$ | $\le$ |
| $f = \Omega(g)$ | $f$ grows no slower than $g$ | $\ge$ |
| $f = \Theta(g)$ | $f$ grows at the same rate as $g$ | $=$ |

For example, the pair count $n(n-1)/2$ from lesson 1 is $\Theta(n^2)$:

* Upper: $n(n-1)/2 \le n^2/2$ for $n \ge 1$, so $c_2 = 1/2$.
* Lower: for $n \ge 2$ we have $n - 1 \ge n/2$, so $n(n-1)/2 \ge n^2/4$, giving $c_1 = 1/4$, $n_0 = 2$.

:::important Big-O is not the same as "worst case"
Big-O, Omega and Theta describe **functions**. "Worst case", "best case" and "average case"
describe **which inputs** you feed the algorithm. They are independent ideas, and you can
combine them freely. Linear search (lesson 3) looks through a list for a value:

* its **worst-case** running time (value absent) is $\Theta(n)$;
* its **best-case** running time (value at the front) is $\Theta(1)$.

So "linear search is $O(n)$" is true (it never does worse than linear), and "linear search
is $\Omega(1)$" is true, but "linear search is $\Theta(n)$" is only true of the worst case.
In everyday speech programmers say "an $O(n^2)$ algorithm" to mean "its worst-case time
grows like $n^2$", that is, they use $O$ where $\Theta$ would be more precise. This course
follows that habit when the meaning is clear, and uses $\Theta$ when precision matters.
:::

:::aside Going deeper: the limit test
When both functions are positive, limits give a quick way to compare them. Let
$L = \lim_{n\to\infty} f(n)/g(n)$.

* If $L$ is a positive, finite number, then $f = \Theta(g)$.
* If $L = 0$, then $f = O(g)$ but not $\Theta(g)$ ($f$ grows strictly slower).
* If $L = \infty$, then $f = \Omega(g)$ but not $\Theta(g)$.

For example $\lim (3n^2 + 5n + 20)/n^2 = 3$, so $f = \Theta(n^2)$; and
$\lim (\log n)/n = 0$ (by L'Hôpital's rule), so $\log n = O(n)$ strictly. Careful: the test
says nothing when the limit does not exist, while the definitions still work.
:::

## Rules for simplifying

You almost never need to find witnesses by hand. These rules, each provable from the
definition, do the work:

1. **Constant factors vanish.** $O(c \cdot f(n)) = O(f(n))$ for any constant $c > 0$. So
   $O(7n) = O(n)$ and $O(n/2) = O(n)$.
2. **Sums keep the biggest term.** $O(f(n) + g(n)) = O(\max(f(n), g(n)))$. So
   $O(n^2 + n \log n + 50) = O(n^2)$.
3. **Products multiply.** If one piece of code is $O(f)$ and it runs $O(g)$ times, the total
   is $O(f \cdot g)$. This is the rule for loops.
4. **Polynomials are their top power.** $a_k n^k + \dots + a_1 n + a_0 = \Theta(n^k)$ when
   $a_k > 0$.
5. **Logarithm bases do not matter.** $\log_a n = \log_b n / \log_b a$, and $1/\log_b a$ is
   a constant. So we just write $O(\log n)$. Also $\log(n^k) = k \log n = O(\log n)$.
6. **Exponential bases do matter.** $4^n = 2^n \cdot 2^n$, and $2^n$ is not a constant, so
   $4^n$ is **not** $O(2^n)$. Do not drop the base of an exponential.

And the **hierarchy** of common functions, from slowest-growing to fastest:

$$
1 \;<\; \log n \;<\; \sqrt{n} \;<\; n \;<\; n \log n \;<\; n^2 \;<\; n^3 \;<\; 2^n \;<\; n! \;<\; n^n
$$

Here $f < g$ means $f = O(g)$ but not $\Theta(g)$. Two general facts sit behind it: **any
power of a logarithm** grows slower than **any positive power of $n$** (even
$(\log n)^{10}$ eventually loses to $n^{0.01}$), and **any polynomial** grows slower than
**any exponential** $b^n$ with $b > 1$. "Eventually" can be a long way off, which the next
program shows. It compares $\log_{10}$ of each function to avoid gigantic numbers.

```python run
import math

functions = {
    "log n":      lambda n: math.log10(math.log2(n)),
    "(log n)^3":  lambda n: 3 * math.log10(math.log2(n)),
    "sqrt n":     lambda n: 0.5 * math.log10(n),
    "n":          lambda n: math.log10(n),
    "n log n":    lambda n: math.log10(n) + math.log10(math.log2(n)),
    "n^2":        lambda n: 2 * math.log10(n),
    "2^n":        lambda n: n * math.log10(2),
}
print("Each entry is the number of decimal digits, roughly: log10 of the value")
print(f"{'':>11}" + "".join(f"{'n=1e' + str(k):>12}" for k in (3, 6, 9, 12)))
for name, lg in functions.items():
    print(f"{name:>11}" + "".join(f"{lg(10**k):>12.1f}" for k in (3, 6, 9, 12)))
```

Look at $(\log n)^3$ and $\sqrt n$: at $n = 1000$ the cube of the logarithm is far bigger
(about 1,000 against 32), and only by $n = 10^{12}$ has $\sqrt n$ overtaken it. The hierarchy
is about the long run.

## Analysing code

Now the practical skill: reading code and stating its running time. Work from the inside
out with these rules.

| Code shape | Cost |
|---|---|
| A simple statement (assignment, arithmetic, comparison, `a[i]`) | $O(1)$ |
| Statements one after another | **add** the costs, then keep the largest |
| A loop | (number of iterations) $\times$ (cost of the body), or a **sum** if the body's cost varies |
| `if`/`else` | the test plus the **more expensive** branch (for the worst case) |
| A function call | the cost of running that function, **not** 1 |

Some common loop shapes:

```python
for i in range(n):              # Θ(n): body runs n times
    ...

for i in range(n):              # Θ(n·m): independent loops multiply
    for j in range(m):
        ...

for i in range(n):              # Θ(n²): (n-1) + (n-2) + ... + 0 = n(n-1)/2
    for j in range(i + 1, n):
        ...

i = n                           # Θ(log n): i halves each time
while i > 1:
    i //= 2

for i in range(n):              # Θ(n log n): a halving loop inside a linear loop
    j = n
    while j > 1:
        j //= 2
```

The last rule in the table is where most mistakes happen. A single line of Python can hide
a loop. Here are the costs of common operations on Python's built-in types:

| Operation | Cost |
|---|---|
| `len(a)`, `a[i]`, `a[i] = x`, `a.append(x)`, `a.pop()` | $O(1)$ |
| `x in s` and `s.add(x)` for a set; `d[k]`, `k in d` for a dict | $O(1)$ on average |
| `x in a`, `a.index(x)`, `a.count(x)` for a list | $O(n)$ |
| `min(a)`, `max(a)`, `sum(a)`, `list(a)`, `a.copy()`, `set(a)` | $O(n)$ |
| `a.insert(0, x)`, `a.pop(0)` | $O(n)$: every other element shifts |
| `a[i:j]` (slicing) | $O(j - i)$: the slice is copied |
| `a + b` (concatenation) | $O(\text{len}(a) + \text{len}(b))$ |
| `sorted(a)`, `a.sort()` | $O(n \log n)$ |

(`a.append` is $O(1)$ **amortised**: occasionally the list must grow and copy itself, but
averaged over many appends the cost per append is constant. You will see why in a later
module on data structures.)

:::example Analysing a function step by step
**Problem.** What is the running time of `report`, as a function of $n = $ `len(a)`?

```python run
def report(a):
    n = len(a)                       # 1
    total = sum(a)                   # 2
    best = 0                         # 3
    for i in range(n):               # 4
        for j in range(i, n):        # 5
            if a[j] - a[i] > best:   # 6
                best = a[j] - a[i]   # 7
    k, halvings = n, 0               # 8
    while k > 1:                     # 9
        k //= 2
        halvings += 1
    return total, best, halvings

print(report([5, 1, 4, 2, 8, 3]))
```

**Plan.** Cost each part separately, add them, keep the dominant term.

**Solution.**

1. Lines 1 and 3 are simple statements: $O(1)$ each.
2. Line 2 calls `sum`, which visits every element: $O(n)$.
3. Lines 4 to 7: for each $i$, the inner loop runs $n - i$ times, and its body (lines 6–7)
   is $O(1)$. Total iterations: $n + (n-1) + \dots + 1 = n(n+1)/2$, which is $\Theta(n^2)$.
4. Lines 8 to 9: `k` halves each time, so $\Theta(\log n)$ iterations of $O(1)$ work.
5. Total: $O(1) + O(n) + \Theta(n^2) + \Theta(\log n) = \Theta(n^2)$.

**Check.** The double loop does the same work for every input of size $n$ (only line 7's
assignment varies), so the bound is tight for all inputs: the running time is
$\Theta(n^2)$ in the best and worst case alike. By the way, `best` is the largest rise
from an earlier element to a later one: for `[5, 1, 4, 2, 8, 3]` it is $8 - 1 = 7$.
:::

:::example The line that hides a loop
**Problem.** `common(a, b)` returns the elements of `a` that also appear in `b`. Find its
running time when `len(a)` is $n$ and `len(b)` is $m$, and make it faster.

**Plan.** Look for operations that are not $O(1)$.

**Solution.**

1. The loop `for x in a` runs $n$ times.
2. Inside it, `x in b` on a **list** scans `b`: up to $m$ comparisons, so $O(m)$.
3. `result.append(x)` is $O(1)$.
4. Total: $n \times O(m) = O(nm)$. If both lists have about $n$ elements, $O(n^2)$.
5. Fix: convert `b` to a set once, costing $O(m)$. Then each `x in b_set` is $O(1)$ on
   average, so the loop costs $O(n)$ and the total is $O(n + m)$.

```python run
import time

def common(a, b):
    result = []
    for x in a:
        if x in b:            # O(m) for a list!
            result.append(x)
    return result

def common_fast(a, b):
    b_set = set(b)            # O(m), done once
    result = []
    for x in a:
        if x in b_set:        # O(1) on average
            result.append(x)
    return result

a = list(range(0, 6000, 2))
b = list(range(0, 6000, 3))
for f in (common, common_fast):
    start = time.perf_counter()
    r = f(a, b)
    print(f"{f.__name__:>12}: {len(r)} common items, {(time.perf_counter() - start) * 1000:.2f} ms")
```

**Check.** Both return the same 1,000 items (the multiples of 6 below 6,000), and the set
version is dramatically faster. The slow version looked like a single loop, which is why
"one loop means linear" is a dangerous shortcut.
:::

## Space as well as time

The same notation measures **memory**. The **auxiliary space** of an algorithm is the extra
memory it uses beyond its input. `sum`-style loops use $O(1)$ extra space (a few
variables); `common_fast` builds a set of $m$ items, so it uses $O(m)$ extra space. Here we
traded memory for time, a trade you will make again and again. A recursive function also
uses space for its call stack: one frame per active call, which matters when you meet
recursive binary search in lesson 3.

:::warning Common mistakes
1. **"Big-O means worst case."** No: O is an upper bound on a function; worst case is a
   choice of input. "Best case is $O(1)$" is a perfectly sensible statement.
2. **Treating a library call as one step.** `x in my_list`, `my_list.index(x)`,
   `my_list.insert(0, x)`, `sum(a)`, slicing and `a + b` all hide a loop.
3. **Adding when you should multiply** (or the reverse). Loops one *after* another add;
   loops one *inside* another multiply.
4. **"Two nested loops always means $n^2$."** Not if the inner loop runs a constant number
   of times ($\Theta(n)$), or if its length doubles from 1 up to $n$ ($\Theta(n)$ in total,
   see the last exercise), or if the outer loop halves ($\Theta(n \log n)$ or less).
5. **Merging different sizes.** Two lists of lengths $n$ and $m$ give $O(nm)$, which is only
   $O(n^2)$ if $m$ is about $n$. Keep both letters.
6. **Dropping the base of an exponential.** Log bases are interchangeable; exponential bases
   are not: $3^n$ is not $O(2^n)$.
7. **Forgetting what big-O hides.** An $O(n)$ algorithm with a huge constant can lose to an
   $O(n^2)$ one for every input you will ever have. Big-O predicts growth, not seconds.
:::

:::quiz Quick check
- q: "What is the simplest big-O form of $f(n) = 7n^3 + 100n^2 \\log n + 10^6$?"
  options: ["$O(10^6)$", "$O(n^2 \\log n)$", "$O(n^3)$", "$O(7n^3 + 100n^2 \\log n)$"]
  answer: C
  solution: |
    1. Compare the terms: $n^3$ grows faster than $n^2 \log n$ (divide both by $n^2$: $n$ beats $\log n$), and both grow faster than a constant.
    2. The sum rule keeps the dominant term, and the constant factor 7 vanishes: **$O(n^3)$**.
    3. A keeps the term that matters least. B keeps a smaller term. D is true but not simplified.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["$5n + 3 = O(n)$", "$5n + 3 = O(n^2)$", "$n^2 = O(5n + 3)$", "$\\log_2 n = O(\\log_{10} n)$", "$4^n = O(2^n)$"]
  answer: [A, B, D]
  solution: |
    1. A: $5n + 3 \le 8n$ for $n \ge 1$. True.
    2. B: big-O is only an upper bound, and $5n + 3 \le 8n^2$ for $n \ge 1$. True (though not tight).
    3. C: $n^2 \le c(5n+3)$ would force $n \le$ a constant for all large $n$. False.
    4. D: $\log_2 n = \log_{10} n / \log_{10} 2 \approx 3.32 \log_{10} n$, a constant multiple. True.
    5. E: $4^n / 2^n = 2^n$ is unbounded, so no constant $c$ works. False.
- q: "What is the running time of this code in terms of $n$?"
  code: |
    total = 0
    for i in range(n):
        for j in range(100):
            total += i * j
  options: ["$O(1)$", "$O(n)$", "$O(n \\log n)$", "$O(n^2)$"]
  answer: B
  solution: |
    1. The outer loop runs $n$ times.
    2. The inner loop runs 100 times, a constant that does not depend on $n$.
    3. Total: $100n$ body executions, and $O(100n) = O(n)$: **B**.
    4. D is the classic mistake of assuming every pair of nested loops is quadratic.
- q: "Linear search makes 1 comparison in its best case and $n$ in its worst case. Which statement is correct?"
  options: ["Its running time is $\\Theta(n)$ for every input", "Its worst-case time is $\\Theta(n)$ and its best-case time is $\\Theta(1)$", "Big-O can only describe its worst case", "Its best case is $\\Omega(n)$"]
  answer: B
  solution: |
    1. Worst case: $n$ comparisons, which is $\Theta(n)$. Best case: 1 comparison, $\Theta(1)$. So **B**.
    2. A is false: on the best-case input it is constant time.
    3. C is false: O, Ω and Θ describe functions, and best, worst and average case are all functions of $n$.
    4. D is false: 1 comparison is not at least a constant multiple of $n$.
:::

## Exercises

:::exercise [easy] Simplify
Give the simplest $\Theta$ form of each expression.

1. $5n + 3$
2. $2n^2 + 100 n \log n$
3. $7$
4. $n/1000 + \log n$
5. $3 \cdot 2^n + n^{10}$
6. $\log_2 (n^3)$

:::solution
1. $\Theta(n)$: drop the constant term and the factor 5.
2. $\Theta(n^2)$: $n^2$ beats $n \log n$ (divide both by $n$: $n$ beats $\log n$).
3. $\Theta(1)$: a constant, however large or small, is $\Theta(1)$.
4. $\Theta(n)$: the factor $1/1000$ is still a constant; $n$ beats $\log n$. Tiny constants
   do not change the growth rate.
5. $\Theta(2^n)$: every polynomial, even $n^{10}$, loses to an exponential eventually (though
   only after $n$ is about 59, because $2^n$ starts slowly).
6. $\Theta(\log n)$: $\log_2(n^3) = 3 \log_2 n$, and the 3 is a constant.
:::
:::

:::exercise [easy] Check a witness numerically
Write `check_witness(f, g, c, n0, n_max)` that returns `True` if `f(n) <= c * g(n)` for
every whole number `n` with `n0 <= n <= n_max`, and `False` otherwise. (This cannot prove a
big-O bound, since it checks only finitely many values, but it is a quick way to catch a
wrong witness.)

```python starter
def check_witness(f, g, c, n0, n_max):
    # your code here
    pass
```
```python tests
f = lambda n: 3 * n**2 + 5 * n + 20
g = lambda n: n**2
assert check_witness(f, g, 4, 8, 10_000) is True, "c = 4, n0 = 8 is a valid witness"
assert check_witness(f, g, 4, 7, 10_000) is False, "f(7) = 202 > 4 * 49 = 196"
assert check_witness(f, g, 28, 1, 10_000) is True
assert check_witness(lambda n: n * n, lambda n: n, 1000, 1, 10_000) is False, "n^2 is not O(n)"
assert check_witness(lambda n: 5, lambda n: 1, 5, 0, 100) is True
```

:::solution
```python
def check_witness(f, g, c, n0, n_max):
    for n in range(n0, n_max + 1):
        if f(n) > c * g(n):
            return False
    return True
```
We return `False` at the first counterexample and `True` only after checking every `n` in
the range (note `n_max + 1`, so `n_max` itself is checked). The fourth test shows why a
witness for $n^2 = O(n)$ cannot exist: with $c = 1000$ the bound breaks at $n = 1001$, and
with any larger $c$ it simply breaks later.
:::
:::

:::exercise [medium] What is the running time?
Give the worst-case running time of each fragment in terms of $n$ (assume `a` is a list
of length $n$ and the body marked `...` is $O(1)$).

```python
# (a)
for i in range(n):
    for j in range(n):
        for k in range(n):
            ...

# (b)
for i in range(n):
    ...
for j in range(n):
    ...

# (c)
i = 1
while i < n:
    i *= 3

# (d)
for x in a:
    if x in a:
        ...

# (e)
while a:
    a.pop(0)
```

:::hint
For (d), what does `x in a` cost when `a` is a list? For (e), what does `pop(0)` cost, and
how long is the list each time?
:::

:::solution
* **(a)** $\Theta(n^3)$: three independent loops of length $n$ multiply.
* **(b)** $\Theta(n)$: the loops are one after another, so $n + n = 2n$.
* **(c)** $\Theta(\log n)$: `i` takes values $1, 3, 9, 27, \dots$ and stops after about
  $\log_3 n$ steps; the base of the logarithm is only a constant factor.
* **(d)** $O(n^2)$: $n$ iterations, each with a list membership test costing up to $n$.
  (Here each `x` is found at or before its own position, so the $i$-th test costs about
  $i$ comparisons; the total is still about $n^2/2$, which is $\Theta(n^2)$.)
* **(e)** $\Theta(n^2)$: `pop(0)` shifts all remaining elements, costing about $n-1$, then
  $n-2$, and so on; the sum is about $n^2/2$. Using `a.pop()` (from the end) instead makes
  each pop $O(1)$ and the whole loop $\Theta(n)$.
:::
:::

:::exercise [medium] Rank by growth
Order these functions from slowest-growing to fastest-growing. Mark any that grow at the
same rate (they are $\Theta$ of each other).

$n \log_2 n,\quad n^{1.5},\quad 2^n,\quad \log_2 n,\quad n!,\quad \sqrt{n},\quad 100n,\quad n^2/1000,\quad \log_2(n^2),\quad (\log_2 n)^2$

:::solution
From slowest to fastest:

$$
\log_2 n \;\equiv\; \log_2(n^2) \;<\; (\log_2 n)^2 \;<\; \sqrt n \;<\; 100n \;<\; n \log_2 n \;<\; n^{1.5} \;<\; n^2/1000 \;<\; 2^n \;<\; n!
$$

* $\log_2(n^2) = 2\log_2 n$, so it is $\Theta(\log n)$, the same rate as $\log_2 n$.
* $(\log_2 n)^2$ beats $\log n$ but, like every power of a log, loses to $\sqrt n = n^{0.5}$.
* $100n$ is $\Theta(n)$; the 100 does not matter.
* $n \log n$ vs $n^{1.5}$: divide both by $n$ and compare $\log n$ with $\sqrt n$; the root wins.
* $n^2/1000$ is $\Theta(n^2)$, which beats $n^{1.5}$ despite the tiny constant.
* $n! = 1 \cdot 2 \cdots n$ eventually beats $2^n = 2 \cdot 2 \cdots 2$, because from the
  third factor onwards each factor of $n!$ is bigger than 2.
:::
:::

:::exercise [medium] Make it linear
Write `common_elements(a, b)` that returns a list of the elements of `a` (in their order in
`a`, keeping repeats) that also appear somewhere in `b`. It must run in $O(n + m)$ time on
average, where $n$ and $m$ are the lengths. State why your version meets that bound.

```python starter
def common_elements(a, b):
    # your code here
    pass
```
```python tests
assert common_elements([1, 2, 3, 4], [4, 2, 9]) == [2, 4], "keep the order of a"
assert common_elements([], [1, 2]) == []
assert common_elements([1, 2], []) == []
assert common_elements([5, 5, 1, 5], [5]) == [5, 5, 5], "keep repeats from a"
assert common_elements(["x", "y"], ["y", "z"]) == ["y"]
big = list(range(100_000))
assert len(common_elements(big, big[::2])) == 50_000
```

:::solution
```python
def common_elements(a, b):
    in_b = set(b)                         # O(m), once
    return [x for x in a if x in in_b]    # n tests, each O(1) on average
```
Building the set visits each of the $m$ elements of `b` once: $O(m)$. The comprehension
visits each of the $n$ elements of `a` once, and set membership is $O(1)$ on average, so
it is $O(n)$. The total is $O(n + m)$. Testing `x in b` against the list instead would cost
$O(m)$ per test and $O(nm)$ in all: the last test would then need 5 billion comparisons.
:::
:::

:::exercise [hard] Two impossibility proofs
Using only the definition of big-O, prove that:

1. $n^2$ is **not** $O(n)$;
2. $4^n$ is **not** $O(2^n)$.

:::hint
Suppose a witness $c, n_0$ exists. Divide both sides of the inequality by the smaller
function and see what it says about $n$.
:::

:::solution
1. Suppose $n^2 \le c\,n$ for all $n \ge n_0$. Dividing by $n > 0$ gives $n \le c$ for all
   $n \ge n_0$. But $n = \max(n_0, \lfloor c \rfloor + 1)$ is at least $n_0$ and bigger than
   $c$: contradiction. So no witness exists, and $n^2$ is not $O(n)$.
2. Suppose $4^n \le c \cdot 2^n$ for all $n \ge n_0$. Since $4^n = 2^n \cdot 2^n$, dividing by
   $2^n > 0$ gives $2^n \le c$ for all $n \ge n_0$. But $2^n$ grows without bound, so for
   $n \ge \max(n_0, \log_2 c + 1)$ we get $2^n > c$: contradiction.

Both proofs follow the same pattern: the ratio $f(n)/g(n)$ is unbounded, so no constant
$c$ can cap it. This is exactly what "grows strictly faster" means. The second result is
why you must never drop the base of an exponential.
:::
:::

:::exercise [hard] Nested, yet linear
Here the inner loop's length doubles each time round the outer loop:

```python
ops = 0
i = 1
while i < n:
    for j in range(i):
        ops += 1
    i *= 2
```

Write `ops_formula(n)` that returns the final value of `ops` for any `n >= 1`
**without running the inner loop** (a loop over the doublings alone is fine, or use
`int.bit_length`). Then explain why the fragment runs in $\Theta(n)$ time, not
$\Theta(n \log n)$.

```python starter
def ops_formula(n):
    # your code here
    pass
```
```python tests
def simulate(n):
    ops, i = 0, 1
    while i < n:
        for j in range(i):
            ops += 1
        i *= 2
    return ops

for n in range(1, 3000):
    assert ops_formula(n) == simulate(n), f"wrong for n = {n}"
assert ops_formula(1024) == 1023
assert ops_formula(1025) == 2047
assert ops_formula(10**18) == 2**60 - 1
assert all(ops_formula(n) < 2 * n for n in range(1, 3000)), "ops should always be below 2n"
```

:::hint
The inner loop runs $1, 2, 4, \dots, 2^{k-1}$ times, where $k$ is the number of passes of
the outer loop. What is $1 + 2 + 4 + \dots + 2^{k-1}$? And what is $k$: the number of
doublings of 1 needed to reach at least $n$?
:::

:::solution
```python
def ops_formula(n):
    k = 0            # number of outer passes
    i = 1
    while i < n:
        i *= 2
        k += 1
    return 2 ** k - 1
```
The outer loop runs with $i = 1, 2, 4, \dots, 2^{k-1}$, where $k$ is the smallest number
with $2^k \ge n$. (Equivalently `k = (n - 1).bit_length()`.) The inner loop contributes
$i$ operations each pass, so the total is the **geometric series**

$$
1 + 2 + 4 + \dots + 2^{k-1} = 2^k - 1 .
$$

Because $2^{k-1} < n$, we have $2^k < 2n$, so the total is below $2n$, and it is at least
$n - 1$ (since $2^k \ge n$). Hence $\Theta(n)$. The tempting argument "about $\log n$ outer
passes, each up to $n$ inner steps, so $O(n \log n)$" gives a true upper bound but not a
tight one: most passes are much shorter than $n$, and the last pass alone does about half
of all the work. Geometric series like this one appear all over algorithm analysis, for
example when a list doubles its capacity.
:::
:::

:::summary
- $f(n) = O(g(n))$ means there are constants $c, n_0 > 0$ with $f(n) \le c\,g(n)$ for all $n \ge n_0$: $f$ grows no faster than $g$. To prove it, give a witness; to disprove it, show $f/g$ is unbounded.
- $\Omega$ is the matching lower bound and $\Theta$ means both: $O \approx \le$, $\Omega \approx \ge$, $\Theta \approx =$. None of them means "worst case"; that is a separate choice of input.
- Simplify by dropping constant factors and lower-order terms; log bases do not matter, exponential bases do.
- Hierarchy: $1 < \log n < \sqrt n < n < n\log n < n^2 < n^3 < 2^n < n!$.
- Analyse code from the inside out: sequences add, loops multiply (or sum, when the body varies), and library calls cost what they do, not 1.
- Watch for hidden loops: `in` on a list, `index`, `insert(0, …)`, `pop(0)`, slicing, `sum`, `min`, `max`, `+` on lists.
:::
