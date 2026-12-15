---
title: "Random variables and expectation"
minutes: 85
objectives:
  - "Describe a random variable by its probability mass function, cumulative distribution function or density"
  - "Compute expectations, including of functions of a random variable"
  - "Use linearity of expectation and indicator variables to solve counting problems without listing outcomes"
  - "Compute variances, standard deviations and covariances, and the variance of a sum"
  - "Work with continuous random variables through their densities"
---

How many times, on average, must you roll a die before you have seen all six faces? The answer
is 14.7, and you will be able to derive it in three lines by the end of this lesson. The same
three lines tell a programmer how many random requests it takes to touch every server in a
cluster, and a closely related calculation says that a hash table with as many keys as buckets
leaves about 37% of its buckets empty. The secret weapon is **linearity of expectation**, the
most useful single fact in applied probability. First you need the idea that makes it possible
to talk about averages at all: the random variable.

## Random variables

A **random variable** is a function $X : \Omega \to \mathbb{R}$ that assigns a number to every
outcome. Despite the name, it is neither random nor a variable: the randomness lives in the
outcome $\omega$, and $X$ just reports a number about it. Roll two dice; the outcome is a pair
$(a, b)$ and

* $S(a, b) = a + b$ is the sum,
* $M(a, b) = \max(a, b)$ is the larger value,
* $I(a, b) = 1$ if $a = b$ and $0$ otherwise is an **indicator** of a double.

The event "$X$ takes the value $x$" is written $\{X = x\} = \{\omega : X(\omega) = x\}$, and
$P(X = x)$ is its probability. A random variable is **discrete** if it takes finitely many or
countably many values. Its **probability mass function** (PMF) is $p_X(x) = P(X = x)$. A PMF is
never negative and its values add up to 1. The PMF, or anything equivalent to it, is called the
**distribution** of $X$.

```python run
from itertools import product
from fractions import Fraction
from collections import Counter

omega = list(product(range(1, 7), repeat=2))
S = lambda w: w[0] + w[1]                         # a random variable is just a function

counts = Counter(S(w) for w in omega)
pmf = {x: Fraction(c, 36) for x, c in sorted(counts.items())}
for x, p in pmf.items():
    print(f"P(S = {x:2d}) = {str(p):5s} " + "#" * counts[x])
print("total:", sum(pmf.values()))
```

The **cumulative distribution function** (CDF) is $F_X(x) = P(X \le x)$. It rises from 0 to 1,
never decreases, and for a discrete variable it jumps by $p_X(x)$ at each possible value. CDFs
are useful because they work for every kind of random variable, and because
$P(a < X \le b) = F_X(b) - F_X(a)$.

## Expectation

The **expected value** (or **expectation**, or **mean**) of a discrete random variable is the
average of its values, each weighted by its probability:

$$
E[X] = \sum_x x \, P(X = x).
$$

For a fair die, $E[X] = (1 + 2 + \dots + 6)/6 = 3.5$. The expected value need not be a possible
value: no roll shows 3.5. Its meaning is the **long-run average**: roll the die a million times
and the average of the rolls will be very close to 3.5. (Lesson 5 makes "very close" precise.)
Physicists will recognise $E[X]$ as the centre of mass of the PMF.

```python run
import numpy as np

rng = np.random.default_rng(3)
rolls = rng.integers(1, 7, size=1_000_000)
print("exact E[X]   = 3.5")
print("average roll =", rolls.mean())
```

To find the expectation of a function of $X$, you do not need the distribution of $g(X)$; weight
$g(x)$ by the probabilities of $X$. This is the **law of the unconscious statistician** (LOTUS):

$$
E[g(X)] = \sum_x g(x)\, P(X = x).
$$

For a die, $E[X^2] = (1 + 4 + 9 + 16 + 25 + 36)/6 = 91/6 \approx 15.17$. Notice that
$E[X^2] \ne (E[X])^2 = 12.25$. In general $E[g(X)] \ne g(E[X])$ unless $g$ is linear.

## Linearity of expectation and indicators

:::theorem Linearity of expectation
For any random variables $X$ and $Y$ and constants $a$, $b$, $c$:
$$
E[aX + bY + c] = a\,E[X] + b\,E[Y] + c.
$$
This holds **whether or not $X$ and $Y$ are independent**.
:::

:::proof
For a finite sample space, $E[X] = \sum_{\omega} X(\omega) P(\{\omega\})$ (group the outcomes by
the value of $X$ to get the earlier formula). Then
$E[aX + bY + c] = \sum_\omega (aX(\omega) + bY(\omega) + c)P(\{\omega\})$, and splitting the sum
gives $a E[X] + b E[Y] + c$, using $\sum_\omega P(\{\omega\}) = 1$. No independence was used.
:::

The power of linearity comes with **indicator random variables**. For an event $A$, the
indicator $I_A$ is 1 if $A$ happens and 0 otherwise, so $E[I_A] = 1 \cdot P(A) + 0 \cdot P(A^c) = P(A)$.
To find the expected *number* of things that happen, write the count as a sum of indicators:

$$
X = I_{A_1} + \dots + I_{A_n} \quad\Longrightarrow\quad E[X] = P(A_1) + \dots + P(A_n).
$$

You never need the distribution of $X$, and the events may depend on each other in complicated
ways.

:::example Empty buckets in a hash table
**Problem.** You insert $n$ keys into a hash table with $m$ buckets, and each key lands in a
uniformly random bucket, independently. How many buckets do you expect to stay empty?

**Plan.** Let $I_j$ indicate that bucket $j$ is empty. The number of empty buckets is
$X = I_1 + \dots + I_m$, so $E[X] = \sum_j P(\text{bucket } j \text{ empty})$.

**Solution.**

1. Each key misses bucket $j$ with probability $1 - 1/m$, independently, so
   $P(\text{bucket } j \text{ empty}) = (1 - 1/m)^n$.
2. All buckets are alike, so $E[X] = m(1 - 1/m)^n$.
3. With $n = m = 100$: $E[X] = 100 \times 0.99^{100} \approx 36.6$.

```python run
import numpy as np

n, m = 100, 100
print("formula:   ", m * (1 - 1 / m) ** n)

rng = np.random.default_rng(0)
trials = 20_000
keys = rng.integers(0, m, size=(trials, n))
empty = np.array([m - len(np.unique(row)) for row in keys])
print("simulation:", empty.mean())
```

**Check.** The events "bucket 1 is empty" and "bucket 2 is empty" are dependent (if bucket 1
is empty, the keys went elsewhere), but linearity does not care. Since $(1 - 1/m)^m \to 1/e$,
a table with as many keys as buckets leaves about $1/e \approx 37\%$ of buckets empty.
:::

:::example Collecting all six faces
**Problem.** You roll a fair die until every face has appeared. What is the expected number of
rolls? (This is the **coupon collector problem**.)

**Plan.** Split the waiting time into stages: $T = T_1 + T_2 + \dots + T_6$, where $T_k$ is the
number of rolls needed to see a new face once you have seen $k - 1$ faces. Then use linearity.

**Solution.**

1. If an attempt succeeds with probability $p$ and attempts are independent, the expected number
   of attempts until the first success is $1/p$. (Reason: after the first attempt you either
   stop, with probability $p$, or start again, so $E = 1 + (1 - p)E$, which gives $E = 1/p$.
   Lesson 4 calls this the geometric distribution.)
2. With $k - 1$ faces already seen, a roll shows a new face with probability $(6 - k + 1)/6$, so
   $E[T_k] = 6/(7 - k)$.
3. $E[T] = \frac{6}{6} + \frac{6}{5} + \frac{6}{4} + \frac{6}{3} + \frac{6}{2} + \frac{6}{1} = 6\left(1 + \tfrac12 + \dots + \tfrac16\right) = 14.7$.

```python run
import numpy as np
from fractions import Fraction

exact = 6 * sum(Fraction(1, k) for k in range(1, 7))
print("exact:", exact, "=", float(exact))

rng = np.random.default_rng(11)
def rolls_until_all(rng):
    seen, count = set(), 0
    while len(seen) < 6:
        seen.add(int(rng.integers(1, 7)))
        count += 1
    return count
print("simulation:", np.mean([rolls_until_all(rng) for _ in range(20_000)]))
```

**Check.** In general, with $n$ coupons $E[T] = n H_n$, where $H_n = 1 + \tfrac12 + \dots + \tfrac1n \approx \ln n + 0.577$.
For 50 stickers that is about 225 purchases, and the last sticker alone costs 50 on average.
:::

## Variance and standard deviation

Two random variables can share a mean and behave very differently: a guaranteed 50 and a coin
flip between 0 and 100 both have mean 50. The **variance** measures the spread around the mean
$\mu = E[X]$:

$$
\operatorname{Var}(X) = E\big[(X - \mu)^2\big] = E[X^2] - \mu^2.
$$

The second form (expand the square and use linearity) is usually easier to compute. The
**standard deviation** $\sigma = \operatorname{SD}(X) = \sqrt{\operatorname{Var}(X)}$ is in the same units as $X$, which makes
it the natural "typical distance from the mean". For a fair die,
$\operatorname{Var}(X) = 91/6 - 3.5^2 = 35/12 \approx 2.92$ and $\sigma \approx 1.71$.

Variance is **not** linear. Shifting $X$ does not change its spread, and scaling stretches it:

$$
\operatorname{Var}(aX + b) = a^2 \operatorname{Var}(X), \qquad \operatorname{SD}(aX + b) = |a|\operatorname{SD}(X).
$$

```python run
import numpy as np
from fractions import Fraction

pmf = {x: Fraction(1, 6) for x in range(1, 7)}
mean = sum(x * p for x, p in pmf.items())
ex2 = sum(x**2 * p for x, p in pmf.items())          # LOTUS with g(x) = x^2
var = ex2 - mean**2
print("E[X] =", mean, " E[X^2] =", ex2, " Var(X) =", var, "=", float(var))

rng = np.random.default_rng(5)
x = rng.integers(1, 7, 500_000)
print("sample variance of rolls:", x.var())
print("Var(10X + 3) =", 100 * var, "; simulated:", (10 * x + 3).var())
```

## Several random variables: independence, covariance and sums

Random variables $X$ and $Y$ are **independent** if every event about $X$ is independent of
every event about $Y$: $P(X = x, Y = y) = P(X = x)P(Y = y)$ for all $x, y$. The table of
$P(X = x, Y = y)$ is their **joint distribution**.

For independent variables, $E[XY] = E[X]\,E[Y]$. In general the difference is the
**covariance**:

$$
\operatorname{Cov}(X, Y) = E\big[(X - E[X])(Y - E[Y])\big] = E[XY] - E[X]E[Y].
$$

Positive covariance means that $X$ and $Y$ tend to be large together; negative means that one
tends to be large when the other is small. The **correlation**
$\rho = \operatorname{Cov}(X, Y)/(\sigma_X \sigma_Y)$ rescales it to lie in $[-1, 1]$.
Independent variables have covariance 0, but **covariance 0 does not imply independence**: if
$X$ is $-1$, $0$ or $1$ with equal probability and $Y = X^2$, then $\operatorname{Cov}(X, Y) = E[X^3] - 0 = 0$,
yet $Y$ is completely determined by $X$.

Covariance is exactly what appears in the variance of a sum:

$$
\operatorname{Var}(X + Y) = \operatorname{Var}(X) + \operatorname{Var}(Y) + 2\operatorname{Cov}(X, Y).
$$

So for **independent** (or merely uncorrelated) variables, variances add. This has a famous
consequence. If $X_1, \dots, X_n$ are independent with the same variance $\sigma^2$, their
average $\bar{X} = (X_1 + \dots + X_n)/n$ has

$$
\operatorname{Var}(\bar X) = \frac{1}{n^2} \cdot n\sigma^2 = \frac{\sigma^2}{n}, \qquad \operatorname{SD}(\bar X) = \frac{\sigma}{\sqrt n}.
$$

Averaging $n$ independent measurements shrinks the spread by a factor $\sqrt{n}$. That single
formula drives lessons 5 to 7.

```python run
import numpy as np

rng = np.random.default_rng(8)
a = rng.integers(1, 7, 400_000)
b = rng.integers(1, 7, 400_000)
mx = np.maximum(a, b)

print("Var(a) + Var(b) =", a.var() + b.var(), "  Var(a + b) =", (a + b).var())
print("Cov(a, max)     =", np.cov(a, mx)[0, 1], " (exact 35/24 =", 35 / 24, ")")
print("Var(a) + Var(max) =", a.var() + mx.var(), "  Var(a + max) =", (a + mx).var())
```

The first die and the maximum are positively correlated, so the variance of their sum is larger
than the sum of their variances, by twice the covariance.

## Continuous random variables

A waiting time, a voltage or a measurement error can take any real value in an interval. For such
a **continuous random variable**, every single value has probability 0, and probabilities come
from a **probability density function** (PDF) $f_X$:

$$
P(a \le X \le b) = \int_a^b f_X(x)\,dx, \qquad f_X(x) \ge 0, \qquad \int_{-\infty}^{\infty} f_X(x)\,dx = 1.
$$

A density is not a probability; it can exceed 1. It is probability *per unit length*: for a tiny
interval, $P(x \le X \le x + dx) \approx f_X(x)\,dx$. The CDF is $F_X(x) = \int_{-\infty}^x f_X(t)\,dt$,
and $f_X = F_X'$. Every formula for discrete variables carries over with sums replaced by
integrals:

$$
E[X] = \int x f_X(x)\,dx, \qquad E[g(X)] = \int g(x) f_X(x)\,dx, \qquad \operatorname{Var}(X) = E[X^2] - (E[X])^2.
$$

Linearity, the variance rules and the covariance formulas are unchanged. For example, $X$
**uniform** on $[0, 1]$ has $f(x) = 1$ there, so $E[X] = \int_0^1 x\,dx = 1/2$ and
$E[X^2] = 1/3$, giving $\operatorname{Var}(X) = 1/3 - 1/4 = 1/12$. SciPy's `quad` does such integrals
numerically, which is a good check on hand calculations:

```python run
from scipy.integrate import quad

f = lambda x: 2 * x                        # a density on [0, 1]: f >= 0 and integrates to 1
total, _ = quad(f, 0, 1)
mean, _ = quad(lambda x: x * f(x), 0, 1)
ex2, _ = quad(lambda x: x**2 * f(x), 0, 1)
print("integral of f:", total)
print("E[X] =", mean, "(exact 2/3)")
print("Var(X) =", ex2 - mean**2, "(exact 1/18 =", 1 / 18, ")")
print("P(X <= 0.5) =", quad(f, 0, 0.5)[0], "(exact 1/4)")
```

:::warning Common mistakes
1. **$E[g(X)] = g(E[X])$.** False in general: $E[X^2] \ne (E[X])^2$ and $E[1/X] \ne 1/E[X]$. Use LOTUS.
2. **Thinking linearity needs independence.** $E[X + Y] = E[X] + E[Y]$ always. It is the *variance*
   of a sum that needs independence (or zero covariance) to split.
3. **$\operatorname{Var}(X - Y) = \operatorname{Var}(X) - \operatorname{Var}(Y)$.** For independent $X$, $Y$ it is
   $\operatorname{Var}(X) + \operatorname{Var}(Y)$: subtracting a random quantity adds uncertainty, since
   $\operatorname{Var}(-Y) = (-1)^2\operatorname{Var}(Y)$.
4. **$\operatorname{Var}(2X) = 2\operatorname{Var}(X)$.** It is $4\operatorname{Var}(X)$. Doubling one roll is not the same
   as adding two independent rolls ($\operatorname{Var}(X_1 + X_2) = 2\operatorname{Var}(X)$).
5. **Reading a density as a probability.** $f(x) = 2$ is fine; $P(X = x) = 0$ for a continuous
   variable. Integrate the density over an interval to get a probability.
6. **Concluding independence from zero covariance.** $Y = X^2$ above is a counterexample.
:::

:::quiz Quick check
- q: "You roll a fair die. What is $E[7 - X]$?"
  options: ['$3.5$', '$-3.5$', '$7$', '$10.5$']
  answer: A
  solution: |
    1. By linearity, $E[7 - X] = 7 - E[X] = 7 - 3.5$.
    2. That is **3.5**: $7 - X$ just relabels the faces 6, 5, ..., 1, which is again a fair die.
    3. B forgets the constant; D adds instead of subtracting.
- q: '$X$ and $Y$ are independent with $\operatorname{Var}(X) = 4$ and $\operatorname{Var}(Y) = 9$. What is $\operatorname{SD}(X - Y)$?'
  options: ['$1$', '$\sqrt{5}$', '$\sqrt{13}$', '$5$']
  answer: C
  solution: |
    1. For independent variables, $\operatorname{Var}(X - Y) = \operatorname{Var}(X) + (-1)^2\operatorname{Var}(Y) = 4 + 9 = 13$.
    2. So $\operatorname{SD}(X - Y) = \sqrt{13} \approx 3.61$, answer **C**.
    3. B subtracts the variances (a classic error); A subtracts the SDs; D adds the SDs, which is only right if $X$ and $-Y$ are perfectly correlated.
- q: "Ten people throw their hats in a box and each takes one at random. What is the expected number who get their own hat back?"
  options: ['$1/10$', '$1$', '$1/e$', '$10/e$']
  answer: B
  solution: |
    1. Let $I_k$ indicate that person $k$ gets their own hat; $P(I_k = 1) = 1/10$ by symmetry.
    2. The number of matches is $I_1 + \dots + I_{10}$, so by linearity its expectation is $10 \times 1/10 = 1$.
    3. The answer is **1**, for any number of people. C is the probability of *no* match (lesson 1), not an expectation.
- q: "Which statements are always true? Select all that apply."
  type: multi
  options: ['$E[X + Y] = E[X] + E[Y]$', '$E[XY] = E[X]E[Y]$', '$\operatorname{Var}(X + 5) = \operatorname{Var}(X)$', 'If $\operatorname{Cov}(X, Y) = 0$ then $X$ and $Y$ are independent.']
  answer: [A, C]
  solution: |
    1. A is linearity of expectation, valid without independence.
    2. B needs independence (or zero covariance); for $Y = X$ it says $E[X^2] = E[X]^2$, false unless $\operatorname{Var}(X) = 0$.
    3. C is true: shifting by a constant does not change the spread.
    4. D is false: $X$ uniform on $\{-1, 0, 1\}$ and $Y = X^2$ have zero covariance but are dependent.
:::

## Exercises

:::exercise [easy] Mean and variance from a PMF
Write `mean_var(pmf)` that takes a dictionary `{value: probability}` and returns the pair
`(mean, variance)`. It should work with `Fraction` probabilities and with floats.

```python starter
def mean_var(pmf):
    pass
```

```python tests
from fractions import Fraction
die = {x: Fraction(1, 6) for x in range(1, 7)}
assert mean_var(die) == (Fraction(7, 2), Fraction(35, 12))
coin = {0: 0.5, 100: 0.5}
m, v = mean_var(coin)
assert abs(m - 50) < 1e-12 and abs(v - 2500) < 1e-9
assert mean_var({5: 1}) == (5, 0), "a constant has variance 0"
```

:::solution
```python
def mean_var(pmf):
    mean = sum(x * p for x, p in pmf.items())
    ex2 = sum(x * x * p for x, p in pmf.items())
    return mean, ex2 - mean ** 2
```
The coin between 0 and 100 has the same mean as a guaranteed 50 but variance 2500 (SD 50): each
outcome is exactly 50 away from the mean. Using $E[X^2] - \mu^2$ saves a second pass, though for
floats with a huge mean and tiny spread the form $\sum (x - \mu)^2 p$ is more accurate.
:::
:::

:::exercise [easy] The distribution of the maximum
Two fair dice are rolled. Write `max_pmf()` returning the PMF of $M = \max(a, b)$ as a dictionary of
`Fraction`s, and use it to compute `expected_max()`.

```python starter
from fractions import Fraction
from itertools import product

def max_pmf():
    pass

def expected_max():
    pass
```

```python tests
from fractions import Fraction
pm = max_pmf()
assert pm[1] == Fraction(1, 36) and pm[6] == Fraction(11, 36)
assert sum(pm.values()) == 1
assert expected_max() == Fraction(161, 36), "E[max] = 161/36, about 4.47"
```

:::hint
For a formula instead of counting: $P(M \le m) = (m/6)^2$, because both dice must be at most $m$,
so $P(M = m) = (m^2 - (m-1)^2)/36 = (2m - 1)/36$.
:::

:::solution
```python
from fractions import Fraction
from itertools import product

def max_pmf():
    pmf = {}
    for a, b in product(range(1, 7), repeat=2):
        m = max(a, b)
        pmf[m] = pmf.get(m, 0) + Fraction(1, 36)
    return pmf

def expected_max():
    return sum(m * p for m, p in max_pmf().items())
```
The hint's CDF trick is the standard way to get the distribution of a maximum: $\{M \le m\}$ is
the intersection of independent events $\{a \le m\}$ and $\{b \le m\}$. Then
$E[M] = \sum_m m(2m-1)/36 = 161/36 \approx 4.47$, noticeably more than 3.5.
:::
:::

:::exercise [medium] Empty buckets, checked
Write `expected_empty(n, m)` (the formula from the worked example) and
`simulate_empty(n, m, trials, seed)` that estimates the same quantity by simulation with
`np.random.default_rng(seed)`.

```python starter
import numpy as np

def expected_empty(n, m):
    pass

def simulate_empty(n, m, trials, seed):
    pass
```

```python tests
assert abs(expected_empty(100, 100) - 36.60323412732292) < 1e-9
assert expected_empty(0, 10) == 10, "no keys: every bucket is empty"
sim = simulate_empty(50, 20, 5000, seed=4)
assert abs(sim - expected_empty(50, 20)) < 0.1, f"simulation {sim} too far from formula"
assert simulate_empty(50, 20, 300, seed=9) == simulate_empty(50, 20, 300, seed=9)
```

:::hint
For the simulation, draw a `(trials, n)` array of bucket numbers. `np.unique(row).size` counts
the non-empty buckets in one row.
:::

:::solution
```python
import numpy as np

def expected_empty(n, m):
    return m * (1 - 1 / m) ** n

def simulate_empty(n, m, trials, seed):
    rng = np.random.default_rng(seed)
    keys = rng.integers(0, m, size=(trials, n))
    return float(np.mean([m - np.unique(row).size for row in keys]))
```
For $n = 50$ keys in $m = 20$ buckets the formula gives $20 \times 0.95^{50} \approx 1.54$ empty
buckets. The number of empty buckets in one trial has an SD of about 1, so 5,000 trials give an
estimate within a few hundredths of the truth.
:::
:::

:::exercise [medium] The coupon collector
Write `expected_collect(n)` that returns the exact expected number of draws (a `Fraction`) needed to
collect all `n` equally likely coupons, and `expected_last(n)`, the expected number of draws spent
waiting for the final new coupon.

```python starter
from fractions import Fraction

def expected_collect(n):
    pass

def expected_last(n):
    pass
```

```python tests
from fractions import Fraction
assert expected_collect(6) == Fraction(147, 10), "six faces of a die: 14.7 rolls"
assert expected_collect(1) == 1
assert abs(float(expected_collect(50)) - 224.96026691647126) < 1e-9
assert expected_last(50) == 50
```

:::hint
Stage $k$ (waiting for the $k$-th new coupon) succeeds on each draw with probability
$(n - k + 1)/n$, so it takes $n/(n - k + 1)$ draws on average.
:::

:::solution
```python
from fractions import Fraction

def expected_collect(n):
    return sum(Fraction(n, n - k + 1) for k in range(1, n + 1))

def expected_last(n):
    return Fraction(n, 1)
```
Linearity over the stages gives $\sum_{k=1}^{n} \frac{n}{n-k+1} = n H_n$. The last stage needs a
draw that hits the one missing coupon, probability $1/n$, so it alone takes $n$ draws on average:
for 50 coupons, 50 of the expected 225 draws are spent waiting for the last one.
:::
:::

:::exercise [hard] Runs in coin flips
A **run** is a maximal block of equal consecutive symbols: `HHTHHHT` has 4 runs (`HH`, `T`, `HHH`,
`T`). Write `expected_runs(n)` using indicators (no enumeration) and `brute_runs(n)` that averages
the number of runs over all $2^n$ equally likely sequences of `n` fair flips, both returning
`Fraction`s.

```python starter
from fractions import Fraction
from itertools import product

def expected_runs(n):
    pass

def brute_runs(n):
    pass
```

```python tests
from fractions import Fraction
for n in range(1, 11):
    assert expected_runs(n) == brute_runs(n), f"mismatch at n = {n}"
assert expected_runs(100) == Fraction(101, 2)
```

:::hint
The number of runs is 1 plus the number of positions $i = 2, \dots, n$ where flip $i$ differs from
flip $i - 1$. Write each of those as an indicator and find its probability.
:::

:::solution
```python
from fractions import Fraction
from itertools import product

def expected_runs(n):
    return 1 + Fraction(n - 1, 2)

def brute_runs(n):
    total = 0
    for seq in product("HT", repeat=n):
        total += 1 + sum(seq[i] != seq[i - 1] for i in range(1, n))
    return Fraction(total, 2 ** n)
```
Each "change point" $i$ has probability $1/2$ (the second flip disagrees with the first half of
the time), so $E[\text{runs}] = 1 + (n - 1)/2 = (n + 1)/2$. The change points are in fact
independent here, but the calculation did not need that. Run counts are the basis of the
**runs test**, used to check whether a random number generator or a sequence of measurements
shows suspicious streaks.
:::
:::

:::exercise [hard] A density by integration
A random variable $X$ has density $f(x) = c\,x^2$ for $0 \le x \le 2$ and 0 elsewhere. Write
`c_value()` returning the constant $c$ that makes $f$ a density, and `moments()` returning
`(E[X], Var(X), P(X > 1))`. Use `scipy.integrate.quad` or exact integration; both are fine.

```python starter
from scipy.integrate import quad

def c_value():
    pass

def moments():
    pass
```

```python tests
assert abs(c_value() - 3 / 8) < 1e-9
m, v, p = moments()
assert abs(m - 1.5) < 1e-9, "E[X] should be 3/2"
assert abs(v - 0.15) < 1e-9, "Var(X) should be 3/20"
assert abs(p - 7 / 8) < 1e-9, "P(X > 1) should be 7/8"
```

:::hint
$\int_0^2 x^2\,dx = 8/3$, so $c = 3/8$. Then $E[X] = \int_0^2 x \cdot c x^2 dx$ and
$E[X^2] = \int_0^2 x^2 \cdot c x^2 dx$.
:::

:::solution
```python
from scipy.integrate import quad

def c_value():
    area, _ = quad(lambda x: x**2, 0, 2)
    return 1 / area

def moments():
    c = c_value()
    f = lambda x: c * x**2
    mean = quad(lambda x: x * f(x), 0, 2)[0]
    ex2 = quad(lambda x: x**2 * f(x), 0, 2)[0]
    p_gt1 = quad(f, 1, 2)[0]
    return mean, ex2 - mean**2, p_gt1
```
By hand: $c = 3/8$; $E[X] = \frac38 \cdot \frac{2^4}{4} = \frac32$; $E[X^2] = \frac38 \cdot \frac{2^5}{5} = \frac{12}{5}$;
$\operatorname{Var}(X) = \frac{12}{5} - \frac94 = \frac{3}{20}$; and $P(X > 1) = \frac38 \cdot \frac{8 - 1}{3} = \frac78$.
The density grows with $x$, so most of the probability is near 2 and the mean sits above the
midpoint 1.
:::
:::

:::summary
- A **random variable** is a function from outcomes to numbers. A discrete one is described by its **PMF** $P(X = x)$, any one by its **CDF** $P(X \le x)$, and a continuous one by a **density** that you integrate.
- **Expectation** $E[X] = \sum x P(X = x)$ (or $\int x f(x) dx$) is the long-run average. **LOTUS** gives $E[g(X)]$; in general $E[g(X)] \ne g(E[X])$.
- **Linearity of expectation** holds without independence. Writing a count as a sum of **indicators** turns hard expectations (empty buckets, matches, runs, coupon collecting) into a few lines.
- **Variance** $E[X^2] - (E[X])^2$ measures spread; $\operatorname{Var}(aX + b) = a^2\operatorname{Var}(X)$; the SD is in the units of $X$.
- $\operatorname{Var}(X + Y) = \operatorname{Var}(X) + \operatorname{Var}(Y) + 2\operatorname{Cov}(X, Y)$. For independent variables variances add, so the average of $n$ has SD $\sigma/\sqrt{n}$.
- Zero covariance does not imply independence.
:::
