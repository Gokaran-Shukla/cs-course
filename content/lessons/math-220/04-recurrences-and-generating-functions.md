---
title: "Recurrences and generating functions"
minutes: 100
objectives:
  - "Set up a recurrence relation for a counting problem or an algorithm, with the right initial conditions"
  - "Solve linear homogeneous recurrences with constant coefficients using the characteristic equation, including repeated roots"
  - "Solve simple non-homogeneous recurrences by adding a particular solution"
  - "Use generating functions to solve recurrences and to count combinations such as ways to make change"
---

The Tower of Hanoi puzzle has three pegs and $n$ discs of different sizes, stacked on the first peg
with the largest at the bottom. You must move the whole stack to the third peg, one disc at a time,
never putting a larger disc on a smaller one. The legend says that monks are moving a tower of 64
golden discs, and when they finish, the world ends. Should we worry? The best strategy is
naturally described *recursively*: to move $n$ discs, move the top $n - 1$ out of the way, move the
biggest disc, then move the $n - 1$ back on top. So the number of moves $T_n$ satisfies
$T_n = 2T_{n-1} + 1$. That equation, a **recurrence**, is easy to write down but does not tell you
$T_{64}$ at a glance. This lesson teaches you to turn recurrences into closed formulas. You will need
the skill constantly: recurrences describe the running time of recursive algorithms, the growth of
data structures, and the counts of combinatorial objects built from smaller ones.

## Recurrences from counting problems

A **recurrence relation** for a sequence $a_0, a_1, a_2, \dots$ is an equation that expresses $a_n$ in
terms of earlier terms. Together with enough **initial conditions** (the first few terms), it
determines the whole sequence: by strong induction (math-120 lesson 6), each term is fixed once the
earlier ones are. A **closed form** is a formula for $a_n$ that does not refer to other terms, such as
$a_n = 2^n - 1$.

**Hanoi.** Moving 0 discs takes 0 moves, so $T_0 = 0$ and $T_n = 2T_{n-1} + 1$ for $n \ge 1$. (One can
also prove that no strategy does better: the largest disc must move at least once, and before its
first move the other $n - 1$ discs must all be on the spare peg.)

**Bit strings with no two consecutive zeros.** Let $b_n$ count the bit strings of length $n$ with no
`00`. Split such a string by its last bit (sum rule):

* it ends in `1`: the first $n - 1$ bits are any valid string, $b_{n-1}$ ways;
* it ends in `0`: then the bit before must be `1` (else `00`), and the first $n - 2$ bits are any
  valid string, $b_{n-2}$ ways.

So $b_n = b_{n-1} + b_{n-2}$ for $n \ge 2$, with $b_0 = 1$ (the empty string) and $b_1 = 2$. That is
the Fibonacci recurrence; in fact $b_n = F_{n+2}$.

A loop computes any term from a recurrence. Always check the recurrence against brute force before
you try to solve it:

```python run
from itertools import product

def T(n):
    t = 0
    for _ in range(n):
        t = 2 * t + 1
    return t

def b(n):
    if n == 0:
        return 1
    prev, cur = 1, 2             # b_0, b_1
    for _ in range(n - 1):
        prev, cur = cur, cur + prev
    return cur

print("Hanoi:", [T(n) for n in range(8)])
for n in range(8):
    brute = sum(1 for s in product("01", repeat=n) if "00" not in "".join(s))
    print(f"b_{n} = {b(n):3}   brute force {brute:3}")
```

The Hanoi numbers $0, 1, 3, 7, 15, 31, \dots$ invite a guess, $T_n = 2^n - 1$, and a guess can be proved
by induction: $T_0 = 0 = 2^0 - 1$, and if $T_{n-1} = 2^{n-1} - 1$ then
$T_n = 2(2^{n-1} - 1) + 1 = 2^n - 1$. So the monks need $2^{64} - 1 \approx 1.8 \times 10^{19}$ moves; at one
move per second that is about 585 billion years. "Guess and prove" works when the pattern is visible.
The rest of the lesson is about methods that work when it is not.

## Linear recurrences with constant coefficients

A **linear homogeneous recurrence of order $k$ with constant coefficients** has the form

$$a_n = c_1 a_{n-1} + c_2 a_{n-2} + \dots + c_k a_{n-k},$$

where the $c_i$ are constants. "Linear" means the terms appear only to the first power and are not
multiplied together; "homogeneous" means there is no extra term like the $+1$ in Hanoi. Fibonacci
($k = 2$, $c_1 = c_2 = 1$) is the standard example.

Try a solution of the form $a_n = r^n$ with $r \ne 0$. For order 2, substituting gives
$r^n = c_1 r^{n-1} + c_2 r^{n-2}$, and dividing by $r^{n-2}$:

$$r^2 - c_1 r - c_2 = 0.$$

This is the **characteristic equation**, and its roots are the **characteristic roots**.

:::theorem Solving order-2 linear recurrences
Let $a_n = c_1 a_{n-1} + c_2 a_{n-2}$ with $c_2 \ne 0$.

1. If the characteristic equation has two different roots $r_1 \ne r_2$, then every solution has the form

    $$a_n = A\,r_1^n + B\,r_2^n$$

    for constants $A$, $B$ determined by $a_0$ and $a_1$.

2. If it has a single repeated root $r$, every solution has the form

    $$a_n = (A + Bn)\,r^n.$$

:::

**Why it works.** Two facts do the job. First, the recurrence is **linear**: if two sequences satisfy
it, so does any combination $A s_n + B t_n$ (substitute and collect terms). Since $r_1^n$ and $r_2^n$
satisfy it, so does $A r_1^n + B r_2^n$. Second, a solution is fixed by its first two terms, and we can
always choose $A$ and $B$ to match any $a_0, a_1$: the equations $A + B = a_0$ and
$A r_1 + B r_2 = a_1$ have a unique solution because $r_1 \ne r_2$. So the formula covers every
solution. In the repeated-root case one checks directly that $n r^n$ is a second solution (this uses
$2r = c_1$, which holds for a double root). The same method works for any order $k$: find the $k$ roots
of a degree-$k$ polynomial, and a root repeated $m$ times contributes $r^n, n r^n, \dots, n^{m-1} r^n$.

:::example Distinct roots
**Problem.** Solve $a_n = 5a_{n-1} - 6a_{n-2}$ with $a_0 = 2$, $a_1 = 5$.

**Plan.** Write the characteristic equation, find its roots, write the general solution, and fit the
constants to the initial conditions.

**Solution.**

1. Characteristic equation: $r^2 - 5r + 6 = 0$, i.e. $(r - 2)(r - 3) = 0$. Roots $2$ and $3$.
2. General solution: $a_n = A \cdot 2^n + B \cdot 3^n$.
3. Initial conditions: $n = 0$ gives $A + B = 2$; $n = 1$ gives $2A + 3B = 5$.
4. Subtract twice the first from the second: $B = 1$, so $A = 1$.
5. Closed form: $a_n = 2^n + 3^n$.

```python run
a = [2, 5]
for n in range(2, 15):
    a.append(5 * a[-1] - 6 * a[-2])
print(a)
print(all(a[n] == 2**n + 3**n for n in range(15)))

import sympy as sp
n = sp.symbols("n", integer=True)
f = sp.Function("a")
print("sympy:", sp.rsolve(f(n) - 5*f(n-1) + 6*f(n-2), f(n), {f(0): 2, f(1): 5}))
```

**Check.** $a_2 = 5 \cdot 5 - 6 \cdot 2 = 13 = 4 + 9$. The program confirms 15 terms, and SymPy's
recurrence solver `rsolve` gives the same formula. A closed form also tells you the growth rate at a
glance: $a_n$ grows like $3^n$, the larger root.
:::

**Fibonacci.** The characteristic equation is $r^2 - r - 1 = 0$ with roots
$\varphi = \frac{1 + \sqrt5}{2} \approx 1.618$ (the **golden ratio**) and $\psi = \frac{1 - \sqrt5}{2} \approx -0.618$.
Fitting $F_0 = 0$, $F_1 = 1$ gives $A = -B$ and $A(\varphi - \psi) = 1$, so $A = 1/\sqrt5$:

$$F_n = \frac{\varphi^n - \psi^n}{\sqrt5} \qquad \text{(Binet's formula)}.$$

Irrational numbers combine to give integers every time. Since $|\psi| < 1$, the $\psi^n$ term shrinks to
nothing, and $F_n$ is simply $\varphi^n/\sqrt5$ rounded to the nearest integer. That is why Fibonacci
numbers grow by a factor of about $1.618$ per step, and (lesson 7) why Euclid's algorithm is fast.

**A repeated root.** $a_n = 4a_{n-1} - 4a_{n-2}$, $a_0 = 1$, $a_1 = 4$. The equation $r^2 - 4r + 4 = (r-2)^2$
has the double root 2, so $a_n = (A + Bn)2^n$. Then $A = 1$ and $2(1 + B) = 4$, so $B = 1$ and
$a_n = (n + 1)2^n$. The extra factor $n$ is easy to forget; without it you cannot match two initial
conditions with one constant.

## Non-homogeneous recurrences

Hanoi's $T_n = 2T_{n-1} + 1$ has an extra term. A **non-homogeneous** linear recurrence is

$$a_n = c_1 a_{n-1} + \dots + c_k a_{n-k} + f(n).$$

By linearity, the difference of two solutions solves the homogeneous recurrence (the $f(n)$ cancels).
So:

:::important The recipe
**General solution = one particular solution + the general solution of the homogeneous part.**

1. Solve the homogeneous recurrence (drop $f(n)$): this gives terms with unknown constants.
2. Find any one **particular solution** $p_n$ by guessing its shape from $f(n)$, with unknown
   coefficients, and substituting:
   * $f(n)$ a constant: try $p_n = C$;
   * $f(n)$ a polynomial of degree $d$: try a general polynomial of degree $d$;
   * $f(n) = s^n$: try $p_n = C s^n$.
   If the guess already solves the homogeneous recurrence (for example $s$ is a characteristic root),
   multiply it by $n$ and try again.
3. Add them, and **only then** fit the constants to the initial conditions.
:::

**Hanoi again.** Homogeneous part $T_n = 2T_{n-1}$: $A \cdot 2^n$. Particular solution: try $p_n = C$, so
$C = 2C + 1$, giving $C = -1$. General: $T_n = A 2^n - 1$. With $T_0 = 0$: $A = 1$, so $T_n = 2^n - 1$, as
guessed.

:::example A sum that becomes a recurrence
**Problem.** A program processes a list in **rounds**. In round $n$ it does twice the work of round
$n - 1$ plus $n$ extra steps of bookkeeping, and round 0 costs 1 step: $w_0 = 1$,
$w_n = 2w_{n-1} + n$. Find a closed form for $w_n$.

**Plan.** Homogeneous part gives $A 2^n$. $f(n) = n$ is a polynomial of degree 1, so try
$p_n = Cn + D$.

**Solution.**

1. Homogeneous: $w_n = 2w_{n-1}$ has solution $A \cdot 2^n$.
2. Particular: substitute $p_n = Cn + D$: $\;Cn + D = 2(C(n-1) + D) + n = (2C + 1)n + (2D - 2C)$.
3. Match coefficients: $n$-terms give $C = 2C + 1$, so $C = -1$; constants give $D = 2D - 2C$, so
   $D = 2C = -2$. Thus $p_n = -n - 2$.
4. General solution: $w_n = A 2^n - n - 2$.
5. Fit: $w_0 = A - 2 = 1$, so $A = 3$. Closed form: $w_n = 3 \cdot 2^n - n - 2$.

```python run
w = [1]
for n in range(1, 20):
    w.append(2 * w[-1] + n)
print(w[:8])
print(all(w[n] == 3 * 2**n - n - 2 for n in range(20)))
```

**Check.** $w_1 = 2 + 1 = 3$ and $3 \cdot 2 - 1 - 2 = 3$; $w_2 = 6 + 2 = 8$ and $12 - 4 = 8$. The program
checks 20 terms. Note the order of steps: fitting $A$ *before* adding the particular solution (that is,
using $A = 1$ from the homogeneous part alone) is the most common error.
:::

## Generating functions

There is a second, more powerful way to handle sequences: package the whole sequence into one
function. The **(ordinary) generating function** of $a_0, a_1, a_2, \dots$ is the power series

$$A(x) = a_0 + a_1 x + a_2 x^2 + \dots = \sum_{n \ge 0} a_n x^n.$$

Herbert Wilf called it "a clothesline on which we hang up a sequence of numbers for display". You
never need to plug in a value of $x$: the series is a **formal power series**, a bookkeeping device
whose coefficients are the point. You add and multiply them like polynomials that go on for ever.

The key example is the **geometric series**: for the all-ones sequence,

$$1 + x + x^2 + \dots = \frac{1}{1-x},$$

because $(1 - x)(1 + x + x^2 + \dots) = 1$ (everything else cancels). Some consequences:

| Sequence $a_n$ | Generating function |
|---|---|
| $1, 1, 1, \dots$ | $\frac{1}{1-x}$ |
| $s^n$: $1, s, s^2, \dots$ | $\frac{1}{1 - sx}$ |
| $\binom{m}{n}$ (row $m$ of Pascal) | $(1 + x)^m$ |
| $\binom{n + k - 1}{k - 1}$ (multisets, lesson 2) | $\frac{1}{(1-x)^k}$ |
| shift: $0, a_0, a_1, \dots$ | $x A(x)$ |
| **convolution** $c_n = \sum_{i=0}^{n} a_i b_{n-i}$ | $A(x) B(x)$ |

The last row is the heart of counting with generating functions. When you multiply $A(x)B(x)$, the
coefficient of $x^n$ collects every way to get $x^n$ as $x^i \cdot x^{n-i}$, i.e. every way to split $n$ into
a part counted by $a$ and a part counted by $b$. The row above it follows: $\frac{1}{(1-x)^k}$ is the
product of $k$ geometric series, so its $x^n$ coefficient counts ways to write $n = n_1 + \dots + n_k$, which
is stars and bars.

**Solving Fibonacci with a generating function.** Let $F(x) = \sum F_n x^n$. Multiply the recurrence
$F_n = F_{n-1} + F_{n-2}$ by $x^n$ and sum over $n \ge 2$; it is quicker to compute

$$F(x) - xF(x) - x^2F(x) = F_0 + (F_1 - F_0)x + \sum_{n \ge 2}(F_n - F_{n-1} - F_{n-2})x^n = x,$$

since every coefficient from $x^2$ on is zero. So

$$F(x) = \frac{x}{1 - x - x^2}.$$

Now factor $1 - x - x^2 = (1 - \varphi x)(1 - \psi x)$ and split into **partial fractions**:

$$\frac{x}{(1 - \varphi x)(1 - \psi x)} = \frac{1}{\sqrt5}\left(\frac{1}{1 - \varphi x} - \frac{1}{1 - \psi x}\right).$$

Read off the coefficient of $x^n$ using the table: $\frac{1}{\sqrt5}(\varphi^n - \psi^n)$. Binet's formula
again, this time with no guessing at all. SymPy will expand the series for you:

```python run
import sympy as sp

x = sp.symbols("x")
F = x / (1 - x - x**2)
print(sp.series(F, x, 0, 12))
print(sp.apart(1 / ((1 - 2*x) * (1 - 3*x)), x))      # partial fractions of another generating function
print(sp.series(1 / (1 - x)**3, x, 0, 8))              # binomial(n + 2, 2): 1, 3, 6, 10, ...
```

## Counting with generating functions

Generating functions shine when a count is a convolution, as in making change.

:::example Making change
**Problem.** In how many ways can you pay 100 cents using coins of 1, 5, 10, 25 and 50 cents? (Only
the number of each coin matters, not the order.)

**Plan.** The number of 5-cent coins can be $0, 1, 2, \dots$, contributing $0, 5, 10, \dots$ cents: that
choice has generating function $1 + x^5 + x^{10} + \dots = \frac{1}{1 - x^5}$. Choices for different coins
are independent and their values add, so multiply (convolution). The answer is the coefficient of
$x^{100}$ in

$$\frac{1}{(1-x)(1-x^5)(1-x^{10})(1-x^{25})(1-x^{50})}.$$

**Solution.**

1. Represent each series as a list of coefficients up to $x^{100}$ (higher powers can never contribute to
   $x^{100}$, so truncating is exact).
2. Multiply the series one coin at a time.
3. Read off the coefficient of $x^{100}$.

```python run
def multiply(a, b, N):
    """Product of two coefficient lists, truncated after x^N."""
    c = [0] * (N + 1)
    for i, ai in enumerate(a):
        if ai:
            for j in range(0, N + 1 - i):
                c[i + j] += ai * b[j]
    return c

N = 100
product_series = [1] + [0] * N                      # the series "1"
for coin in [1, 5, 10, 25, 50]:
    coin_series = [1 if k % coin == 0 else 0 for k in range(N + 1)]   # 1 + x^coin + x^(2 coin) + ...
    product_series = multiply(product_series, coin_series, N)
print("ways to make 100:", product_series[100])
print("first few:", product_series[:16])
```

**Check.** The answer is 292. For small amounts you can check by hand: 5 cents can be paid as five 1s
or one 5, and indeed the coefficient of $x^5$ is 2; 10 cents has 4 ways (ten 1s; one 5 and five 1s;
two 5s; one 10). In the algorithms track you will meet the same computation as a dynamic programme;
the generating function is the mathematical reason it works.
:::

:::aside Divide-and-conquer recurrences
Recursive algorithms that split a problem in halves give recurrences of a different kind, such as
merge sort's $T(n) = 2T(n/2) + n$. Unrolling it for $n = 2^m$ gives $m$ levels, each doing $n$ work in
total, so $T(n) = n\log_2 n + n\,T(1)$. The general tool, the **master theorem**, is a short table of
cases comparing the work at the top level with the number and size of subproblems. You will study it
with merge sort and binary search in the algorithms track; the methods of this lesson (substitution,
guess and prove by induction) are how it is proved.
:::

:::warning Common mistakes
1. **Wrong or missing initial conditions.** An order-$k$ recurrence needs $k$ initial values, and
   they must be the ones the recurrence actually starts from. Check $b_0 = 1$ versus $b_1 = 2$ by
   listing the objects.
2. **Sign errors in the characteristic equation.** $a_n = c_1a_{n-1} + c_2a_{n-2}$ gives
   $r^2 - c_1r - c_2 = 0$: both coefficients change sign when moved across.
3. **Forgetting the factor $n$** for a repeated root. With a double root $r$, the solutions are $r^n$ and
   $n r^n$; $Ar^n + Br^n$ is really only one constant.
4. **Fitting constants too early.** In a non-homogeneous problem, add the particular solution first,
   then fit the constants to the initial conditions.
5. **A particular guess that resonates.** If $f(n) = 2^n$ and 2 is a characteristic root, $C2^n$ cannot
   work (it gives $0 = 2^n$); use $Cn2^n$.
6. **Trusting a closed form you have not tested.** Compute ten terms from the recurrence and from the
   formula and compare. Floating-point formulas like Binet's also go wrong for large $n$ (around
   $n = 71$ in double precision); for exact values use integers.
:::

:::quiz Quick check
- q: |
    What is the characteristic equation of $a_n = 6a_{n-1} - 9a_{n-2}$, and what is the general solution?
  options:
    - '$r^2 - 6r + 9 = 0$; $a_n = (A + Bn)3^n$'
    - '$r^2 + 6r - 9 = 0$; $a_n = A r_1^n + B r_2^n$'
    - '$r^2 - 6r + 9 = 0$; $a_n = A3^n + B3^n$'
    - '$r^2 - 6r - 9 = 0$; $a_n = (A + Bn)3^n$'
  answer: A
  solution: |
    1. Substitute $a_n = r^n$ and divide by $r^{n-2}$: $r^2 = 6r - 9$, i.e. $r^2 - 6r + 9 = 0$.
    2. This is $(r-3)^2 = 0$: a double root $r = 3$, so the general solution is $(A + Bn)3^n$: **A**.
    3. B and D have sign errors. C has the right equation but forgets the factor $n$: $A3^n + B3^n$ is just $(A+B)3^n$, one free constant, which cannot fit two initial conditions.
- q: |
    The solution of $a_n = a_{n-1} + 2a_{n-2}$ with $a_0 = 0$, $a_1 = 3$ is:
  options: ["$a_n = 2^n - (-1)^n$", "$a_n = 2^n + (-1)^n$", "$a_n = 3 \\cdot 2^{n-1}$", "$a_n = 3n$"]
  answer: A
  solution: |
    1. Characteristic equation $r^2 - r - 2 = (r - 2)(r + 1) = 0$, roots $2$ and $-1$.
    2. $a_n = A2^n + B(-1)^n$. $n = 0$: $A + B = 0$. $n = 1$: $2A - B = 3$. So $3A = 3$, $A = 1$, $B = -1$.
    3. $a_n = 2^n - (-1)^n$: **A**. Check $a_2 = a_1 + 2a_0 = 3$ and $4 - 1 = 3$.
    4. B gives $a_0 = 2$. C gives $a_0 = 3/2$. D gives $a_2 = 6$.
- q: |
    Which generating function has coefficients $1, 2, 4, 8, 16, \dots$?
  options: ["$\\frac{1}{1-2x}$", "$\\frac{2}{1-x}$", "$\\frac{1}{(1-x)^2}$", "$(1+x)^2$"]
  answer: A
  solution: |
    1. The sequence is $2^n$, and $\sum (2x)^n = \frac{1}{1-2x}$ (geometric series with ratio $2x$): **A**.
    2. B is $2 + 2x + 2x^2 + \dots$. C is $1 + 2x + 3x^2 + \dots$ (coefficients $n + 1$). D is the polynomial $1 + 2x + x^2$.
- q: |
    For $a_n = 3a_{n-1} + 4$ with $a_0 = 1$, which statements are true? Select all that apply.
  type: multi
  options:
    - 'A particular solution is the constant $-2$.'
    - 'The general solution is $a_n = A3^n - 2$.'
    - 'The solution is $a_n = 3^{n+1} - 2$.'
    - 'The solution is $a_n = 3^n - 2$.'
  answer: [A, B, C]
  solution: |
    1. Try $p_n = C$: $C = 3C + 4$, so $C = -2$. A is true.
    2. The homogeneous part gives $A3^n$; add the particular solution: B is true.
    3. Fit: $a_0 = A - 2 = 1$, so $A = 3$ and $a_n = 3 \cdot 3^n - 2 = 3^{n+1} - 2$. C is true. (Check: $a_1 = 3 + 4 = 7 = 9 - 2$.)
    4. D fits $A = 1$, as if the particular solution were not there, and gives $a_0 = -1$. False.
    5. So **A, B and C**.
:::

## Exercises

:::exercise [easy] No two zeros
Write `count_no_00(n)`, the number of bit strings of length $n$ with no two consecutive zeros, using
the recurrence from the lesson (a loop, not brute force).

```python starter
def count_no_00(n):
    pass
```

```python tests
from itertools import product
for n in range(0, 12):
    brute = sum(1 for s in product("01", repeat=n) if "00" not in "".join(s))
    assert count_no_00(n) == brute, f"n = {n}"
assert count_no_00(90) == 7540113804746346429, "this is F_92"
```

:::solution
```python
def count_no_00(n):
    prev, cur = 1, 2        # b_0, b_1
    if n == 0:
        return 1
    for _ in range(n - 1):
        prev, cur = cur, prev + cur
    return cur
```
A valid string ends in `1` (any valid prefix of length $n-1$) or in `10` (any valid prefix of length
$n-2$), so $b_n = b_{n-1} + b_{n-2}$ with $b_0 = 1$, $b_1 = 2$. Keeping only the last two values makes it
$O(n)$ time and $O(1)$ memory.
:::
:::

:::exercise [easy] A closed form by hand
Solve $a_n = 3a_{n-1} + 4a_{n-2}$ with $a_0 = 0$, $a_1 = 5$, and write `closed(n)` returning your formula
(computed with integers).

```python starter
def closed(n):
    pass
```

```python tests
a = [0, 5]
for n in range(2, 40):
    a.append(3 * a[-1] + 4 * a[-2])
for n in range(40):
    assert closed(n) == a[n], f"n = {n}: expected {a[n]}"
```

:::solution
```python
def closed(n):
    return 4**n - (-1)**n
```
Characteristic equation $r^2 - 3r - 4 = (r - 4)(r + 1) = 0$, roots $4$ and $-1$. General solution
$A4^n + B(-1)^n$. Initial conditions: $A + B = 0$ and $4A - B = 5$, so $5A = 5$, $A = 1$, $B = -1$.
Check: $a_2 = 15 + 0 = 15$ and $16 - 1 = 15$.
:::
:::

:::exercise [medium] Making change
Write `change_ways(amount, coins)`: the number of ways to pay `amount` with unlimited coins of the
given values (order does not matter), by multiplying truncated generating functions as in the worked
example.

```python starter
def change_ways(amount, coins):
    pass
```

```python tests
from itertools import product
def brute(amount, coins):
    ranges = [range(amount // c + 1) for c in coins]
    return sum(1 for ks in product(*ranges) if sum(k * c for k, c in zip(ks, coins)) == amount)
for amount in range(0, 30):
    for coins in [[1], [2], [1, 2], [1, 5, 10], [3, 7], [2, 5, 6]]:
        assert change_ways(amount, coins) == brute(amount, coins), (amount, coins)
assert change_ways(100, [1, 5, 10, 25, 50]) == 292
assert change_ways(0, [4, 9]) == 1, "paying 0 has one way: no coins"
```

:::hint
Start from the list `[1, 0, 0, ..., 0]` (the series "1"). Multiplying by $\frac{1}{1 - x^c}$ can be done
in place with one loop: going upwards, `ways[i] += ways[i - c]`. Can you see why that loop multiplies by
$1 + x^c + x^{2c} + \dots$?
:::

:::solution
```python
def change_ways(amount, coins):
    ways = [1] + [0] * amount              # generating function "1", truncated
    for c in coins:
        for i in range(c, amount + 1):     # multiply by 1 / (1 - x^c)
            ways[i] += ways[i - c]
    return ways[amount]
```
Multiplying a series $W(x)$ by $\frac{1}{1-x^c}$ gives $V(x)$ with $V(x)(1 - x^c) = W(x)$, i.e.
$v_i = w_i + v_{i-c}$. The in-place loop computes exactly that: when it reaches index $i$, `ways[i - c]`
already holds the new value $v_{i-c}$. This is the classic dynamic programme for coin change, and the
generating function explains why each combination of coins is counted exactly once: the product
$\prod_c \frac{1}{1-x^c}$ picks one power from each factor, i.e. one count for each coin value.
:::
:::

:::exercise [medium] A non-homogeneous recurrence
Solve $a_n = 2a_{n-1} + 3^n$ with $a_0 = 1$. Write `closed(n)` with your formula.

```python starter
def closed(n):
    pass
```

```python tests
a = [1]
for n in range(1, 40):
    a.append(2 * a[-1] + 3**n)
for n in range(40):
    assert closed(n) == a[n], f"n = {n}: expected {a[n]}"
```

:::hint
Homogeneous part: $A 2^n$. The forcing term is $3^n$ and 3 is not a characteristic root, so try
$p_n = C 3^n$.
:::

:::solution
```python
def closed(n):
    return 3**(n + 1) - 2**(n + 1)
```
Particular solution: $C3^n = 2C3^{n-1} + 3^n$; divide by $3^{n-1}$: $3C = 2C + 3$, so $C = 3$ and
$p_n = 3^{n+1}$. General solution $a_n = A2^n + 3^{n+1}$. Fit: $a_0 = A + 3 = 1$, so $A = -2$, giving
$a_n = 3^{n+1} - 2^{n+1}$. Check: $a_1 = 2 + 3 = 5 = 9 - 4$.
:::
:::

:::exercise [medium] Catalan numbers
The **Catalan numbers** count, among many things, the binary trees with $n$ nodes and the balanced
strings of $n$ pairs of brackets. They satisfy $C_0 = 1$ and $C_{n+1} = \sum_{i=0}^{n} C_i C_{n-i}$ (a
convolution: a non-empty binary tree is a root with a left subtree of $i$ nodes and a right subtree of
$n - i$). Write `catalan(n)` from the recurrence, and check against the closed form
$C_n = \frac{1}{n+1}\binom{2n}{n}$, which comes from solving the generating-function equation
$C(x) = 1 + xC(x)^2$.

```python starter
def catalan(n):
    pass
```

```python tests
from math import comb
from itertools import product
for n in range(25):
    assert catalan(n) == comb(2 * n, n) // (n + 1), f"n = {n}"
def balanced(s):
    depth = 0
    for ch in s:
        depth += 1 if ch == "(" else -1
        if depth < 0:
            return False
    return depth == 0
for n in range(0, 7):
    brute = sum(1 for s in product("()", repeat=2 * n) if balanced(s))
    assert catalan(n) == brute, f"bracket strings for n = {n}"
```

:::solution
```python
def catalan(n):
    C = [1]
    for m in range(n):
        C.append(sum(C[i] * C[m - i] for i in range(m + 1)))
    return C[n]
```
The list `C` holds $C_0, \dots, C_m$, and each new term is the convolution of the list with itself, as
the recurrence says. This takes $O(n^2)$ operations. The recurrence says exactly that the generating
function satisfies $C(x) = 1 + x\,C(x)^2$ (the $1$ is the empty tree, the $x$ is the root, and $C(x)^2$ is
the pair of subtrees). Solving that quadratic gives $C(x) = \frac{1 - \sqrt{1 - 4x}}{2x}$, and expanding the
square root with the general binomial theorem yields $C_n = \frac{1}{n+1}\binom{2n}{n}$.
:::
:::

:::exercise [hard] Fibonacci in logarithmic time
The recurrence can be written with a matrix:
$\begin{pmatrix} F_{n+1} \\ F_n \end{pmatrix} = \begin{pmatrix} 1 & 1 \\ 1 & 0 \end{pmatrix}\begin{pmatrix} F_n \\ F_{n-1} \end{pmatrix}$,
so $\begin{pmatrix} 1 & 1 \\ 1 & 0 \end{pmatrix}^n = \begin{pmatrix} F_{n+1} & F_n \\ F_n & F_{n-1} \end{pmatrix}$.
Write `fib(n)` that computes $F_n$ exactly using **repeated squaring** of this $2 \times 2$ matrix, with
$O(\log n)$ matrix multiplications. Use plain Python integers (no NumPy, whose integers overflow).

```python starter
def fib(n):
    pass
```

```python tests
F = [0, 1]
for _ in range(2000):
    F.append(F[-1] + F[-2])
for n in list(range(50)) + [100, 500, 1000, 2000]:
    assert fib(n) == F[n], f"F_{n}"
big = fib(10**5)
assert big % 10**9 == 428746875, "the last nine digits of F_100000 are 428746875"
assert big.bit_length() == 69424, "F_100000 has 69424 bits (about 20899 decimal digits)"
```

:::hint
Represent a matrix as a tuple `(a, b, c, d)` for $\begin{pmatrix} a & b \\ c & d \end{pmatrix}$ and write
`mul(X, Y)`. To compute $M^n$: if $n$ is even, $M^n = (M^{n/2})^2$; if odd, $M^n = M \cdot M^{n-1}$. Or
loop over the bits of $n$, squaring each time. Lesson 7 uses the same idea for powers modulo $m$.
:::

:::solution
```python
def mul(X, Y):
    a, b, c, d = X
    e, f, g, h = Y
    return (a * e + b * g, a * f + b * h, c * e + d * g, c * f + d * h)

def fib(n):
    result = (1, 0, 0, 1)          # identity matrix
    base = (1, 1, 1, 0)
    while n > 0:
        if n & 1:                  # this bit of n is set: include the current power
            result = mul(result, base)
        base = mul(base, base)     # M, M^2, M^4, M^8, ...
        n >>= 1
    return result[1]               # the top-right entry is F_n
```
Write $n$ in binary, $n = \sum 2^{k_j}$. Then $M^n = \prod M^{2^{k_j}}$, and the powers $M^{2^k}$ are
obtained by squaring $\lfloor \log_2 n \rfloor$ times. So the loop does $O(\log n)$ matrix multiplications
instead of the $n$ additions of the simple loop. (The numbers themselves have about $0.209n$ digits, so
each multiplication gets more expensive as $n$ grows, but the method is still far faster for large $n$.)
The matrix identity itself is proved by induction on $n$, using the recurrence for the inductive step.
:::
:::

:::exercise [hard] A general order-2 solver
Write `solve2(c1, c2, a0, a1)` returning a function `nth(n)` that evaluates the closed form of
$a_n = c_1a_{n-1} + c_2a_{n-2}$ (with $c_2 \ne 0$) from the characteristic roots, using complex arithmetic
(`cmath.sqrt`) so that negative discriminants work too, and rounding the real part to the nearest
integer. Handle the repeated-root case. Integer inputs only; the tests use $n \le 20$, small enough
for double-precision floats to stay exact.

```python starter
import cmath

def solve2(c1, c2, a0, a1):
    def nth(n):
        pass
    return nth
```

```python tests
def by_recurrence(c1, c2, a0, a1, N):
    a = [a0, a1]
    while len(a) < N:
        a.append(c1 * a[-1] + c2 * a[-2])
    return a
cases = [(1, 1, 0, 1), (5, -6, 2, 5), (4, -4, 1, 4), (0, -1, 1, 0), (2, -2, 1, 1), (3, 4, 0, 5), (2, -1, 3, 7)]
for c in cases:
    nth = solve2(*c)
    seq = by_recurrence(*c, 21)
    for n in range(21):
        assert nth(n) == seq[n], f"case {c}, n = {n}: got {nth(n)}, expected {seq[n]}"
```

:::hint
Roots: $r_{1,2} = \frac{c_1 \pm \sqrt{c_1^2 + 4c_2}}{2}$. Distinct roots: solve $A + B = a_0$,
$Ar_1 + Br_2 = a_1$, giving $B = \frac{a_1 - a_0 r_1}{r_2 - r_1}$. Repeated root $r = c_1/2$: $A = a_0$ and
$(A + B)r = a_1$. The cases $(0, -1)$ and $(2, -2)$ have complex roots; $(4, -4)$ and $(2, -1)$ are repeated.
:::

:::solution
```python
import cmath

def solve2(c1, c2, a0, a1):
    disc = c1 * c1 + 4 * c2
    if disc == 0:                                  # repeated root r = c1 / 2
        r = c1 / 2
        A = a0
        B = a1 / r - A
        def nth(n):
            return round(((A + B * n) * r**n).real) if isinstance(r, complex) else round((A + B * n) * r**n)
        return nth
    s = cmath.sqrt(disc)
    r1, r2 = (c1 + s) / 2, (c1 - s) / 2
    B = (a1 - a0 * r1) / (r2 - r1)
    A = a0 - B
    def nth(n):
        return round((A * r1**n + B * r2**n).real)
    return nth
```
This is the theorem of the lesson turned into code. With complex roots (negative discriminant) the two
terms are complex conjugates, so their imaginary parts cancel and the real part is the answer; that is
why sequences such as $a_n = -a_{n-2}$ oscillate ($1, 0, -1, 0, 1, \dots$, roots $\pm i$). In the repeated
case, $r = c_1/2 \ne 0$ because $c_2 \ne 0$ forces $c_1 \ne 0$ when the discriminant is 0. Floating point
limits this to moderate $n$: for exact large values, iterate the recurrence or use the matrix method.
:::
:::

:::summary
- A **recurrence** plus enough **initial conditions** determines a sequence; check it against brute force before solving it.
- For $a_n = c_1a_{n-1} + c_2a_{n-2}$, solve the **characteristic equation** $r^2 - c_1r - c_2 = 0$: distinct roots give $Ar_1^n + Br_2^n$, a repeated root gives $(A + Bn)r^n$; fit $A$, $B$ to the initial conditions.
- **Non-homogeneous**: general solution = particular solution (guessed from the shape of $f(n)$) + homogeneous solution; fit constants last. Hanoi gives $2^n - 1$.
- Fibonacci: $F_n = (\varphi^n - \psi^n)/\sqrt5$, so it grows like $1.618^n$.
- A **generating function** $\sum a_n x^n$ turns a sequence into an algebraic object; $\frac{1}{1-sx}$ gives $s^n$, and **multiplying generating functions convolves sequences**, which counts combinations such as ways to make change.
- Generating functions solve recurrences without guessing (via partial fractions) and lead to closed forms such as the Catalan numbers $\frac{1}{n+1}\binom{2n}{n}$.
:::
