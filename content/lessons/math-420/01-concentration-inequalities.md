---
title: "Concentration inequalities"
minutes: 120
objectives:
  - "Derive Markov's and Chebyshev's inequalities and say when each is the right tool"
  - "Prove the Chernoff bound for sums of independent Bernoulli variables with the moment generating function method"
  - "Prove Hoeffding's lemma and inequality, and turn them into sample-size guarantees"
  - "Combine tail bounds with the union bound to get with-high-probability statements"
  - "Apply McDiarmid's bounded-differences inequality to functions of many independent variables"
---

You run a randomised experiment and want to report the fraction of users who prefer the new
design to within one percentage point, and you want to be wrong at most once in a million
such reports. How many users do you need? Chebyshev's inequality, which you met in math-222,
answers "two and a half billion". The right answer is about seventy-three thousand. The gap
between those numbers is the subject of this lesson. Sums of many independent, bounded pieces
do not merely have small variance: their tails fall off **exponentially**, and the theorems
that quantify this, the **concentration inequalities**, are the most used tools in the
analysis of randomised algorithms, learning theory and high-dimensional statistics. A research
paper that says "with high probability" almost always has a Chernoff or Hoeffding bound
behind it.

## Tail bounds from moments

A **tail bound** is an upper bound on $\Pr[X \ge a]$ (an upper tail) or $\Pr[X \le a]$ (a lower
tail) that holds for every distribution in some class. The class is described by what you
know: a mean, a variance, independence, boundedness. The more you know, the sharper the bound.

:::theorem Markov's inequality
If $X \ge 0$ almost surely and $a > 0$, then $\Pr[X \ge a] \le \mathbb{E}[X]/a$.
:::

:::proof
Pointwise, $a\,\mathbf{1}\{X \ge a\} \le X$: when the indicator is 1 the left side is $a \le X$,
and otherwise it is $0 \le X$. Take expectations: $a\Pr[X \ge a] \le \mathbb{E}[X]$.
:::

The whole of this lesson grows from one trick: **apply Markov to a cleverly chosen
non-negative function of $X$**. If $\varphi$ is non-negative and increasing on the range of
interest, then $\{X \ge a\} \subseteq \{\varphi(X) \ge \varphi(a)\}$, so
$$\Pr[X \ge a] \le \frac{\mathbb{E}[\varphi(X)]}{\varphi(a)}.$$
With $\varphi(x) = (x - \mu)^2$ you get Chebyshev; with $\varphi(x) = |x - \mu|^k$ you get
the $k$-th moment bound; with $\varphi(x) = e^{\lambda x}$ you get Chernoff.

:::theorem Chebyshev's inequality
If $\mathbb{E}[X] = \mu$ and $\operatorname{Var}(X) = \sigma^2 < \infty$, then for every $a > 0$,
$\Pr[|X - \mu| \ge a] \le \sigma^2 / a^2$.
:::

:::proof
$\{|X - \mu| \ge a\} = \{(X-\mu)^2 \ge a^2\}$, and Markov applied to $(X - \mu)^2 \ge 0$ gives
$\mathbb{E}[(X-\mu)^2]/a^2 = \sigma^2/a^2$.
:::

Chebyshev needs only **pairwise** independence to control a sum, since
$\operatorname{Var}(\sum X_i) = \sum \operatorname{Var}(X_i)$ when the covariances vanish. That
makes it the right tool for pairwise-independent hash families (dsa-330) and for the second
moment method (next lesson). Its weakness is the polynomial decay: for the mean
$\bar X_n$ of $n$ independent variables in $[0, 1]$, Chebyshev gives
$\Pr[|\bar X_n - \mu| \ge \varepsilon] \le 1/(4n\varepsilon^2)$, so the failure probability
$\delta$ enters the sample size as $1/\delta$. The exponential bounds below make it
$\log(1/\delta)$.

:::warning Markov is tight, and that is the problem
Markov cannot be improved in general: the variable that equals $a$ with probability $p$ and 0
otherwise has $\Pr[X \ge a] = p = \mathbb{E}[X]/a$. Chebyshev is tight too, for a three-point
distribution. So any sharper bound must use **more information**, and independence of many
summands is the information that pays best.
:::

## The Chernoff method

Let $\lambda > 0$. Markov applied to $e^{\lambda X}$ gives
$$\Pr[X \ge a] \le e^{-\lambda a}\,\mathbb{E}[e^{\lambda X}] \quad\text{for every } \lambda > 0,$$
and since the left side does not depend on $\lambda$, we may take the infimum over $\lambda$.
The function $M_X(\lambda) = \mathbb{E}[e^{\lambda X}]$ is the **moment generating function**
(MGF). Its great virtue is that it turns sums of independent variables into products:
if $X = \sum_i X_i$ with the $X_i$ independent, then
$M_X(\lambda) = \prod_i M_{X_i}(\lambda)$. This is the **Chernoff method** (Herman Chernoff,
1952; the idea is older, going back to Sergei Bernstein in the 1920s).

:::definition Poisson trials
Independent random variables $X_1, \dots, X_n$ with $X_i \in \{0, 1\}$ and
$\Pr[X_i = 1] = p_i$ are called **Poisson trials** (Bernoulli trials when all $p_i$ are
equal). Write $X = \sum_i X_i$ and $\mu = \mathbb{E}[X] = \sum_i p_i$.
:::

:::theorem Chernoff bounds for Poisson trials
For $X$ and $\mu$ as above:

1. for every $\delta > 0$, $\displaystyle \Pr[X \ge (1+\delta)\mu] \le \left(\frac{e^{\delta}}{(1+\delta)^{1+\delta}}\right)^{\mu}$;
2. for $0 < \delta \le 1$, $\Pr[X \ge (1+\delta)\mu] \le e^{-\delta^2\mu/3}$;
3. for $0 < \delta < 1$, $\displaystyle \Pr[X \le (1-\delta)\mu] \le \left(\frac{e^{-\delta}}{(1-\delta)^{1-\delta}}\right)^{\mu} \le e^{-\delta^2\mu/2}$.
:::

:::proof
**MGF of one trial.** $\mathbb{E}[e^{\lambda X_i}] = 1 + p_i(e^\lambda - 1) \le \exp(p_i(e^\lambda - 1))$,
using $1 + x \le e^x$. By independence,
$$\mathbb{E}[e^{\lambda X}] = \prod_i \mathbb{E}[e^{\lambda X_i}] \le \exp\big(\mu(e^\lambda - 1)\big).$$

**Part 1.** By the Chernoff method with $a = (1+\delta)\mu$,
$\Pr[X \ge a] \le \exp\big(\mu(e^\lambda - 1) - \lambda(1+\delta)\mu\big)$. The exponent is
minimised where $\mu e^\lambda = (1+\delta)\mu$, that is $\lambda = \ln(1+\delta) > 0$. Substituting
gives $\exp\big(\mu\delta - (1+\delta)\mu\ln(1+\delta)\big)$, which is the stated bound.

**Part 2.** We need $\delta - (1+\delta)\ln(1+\delta) \le -\delta^2/3$ on $(0, 1]$. Let
$f(\delta) = \delta - (1+\delta)\ln(1+\delta) + \delta^2/3$. Then $f(0) = 0$,
$f'(\delta) = -\ln(1+\delta) + 2\delta/3$ and $f''(\delta) = -1/(1+\delta) + 2/3$. So $f'(0) = 0$,
$f'$ decreases on $[0, \tfrac12]$ and increases on $[\tfrac12, 1]$, and
$f'(1) = \tfrac23 - \ln 2 < 0$. Hence $f' \le 0$ on $[0,1]$, so $f \le f(0) = 0$.

**Part 3.** Apply the method to $-X$: for $\lambda > 0$,
$\Pr[X \le (1-\delta)\mu] \le e^{\lambda(1-\delta)\mu}\,\mathbb{E}[e^{-\lambda X}]
\le \exp\big(\mu(e^{-\lambda} - 1) + \lambda(1-\delta)\mu\big)$. Choose $\lambda = -\ln(1-\delta)$
to get the first form. For the second, $(1-\delta)\ln(1-\delta) \ge -\delta + \delta^2/2$ on
$[0, 1)$ (the difference vanishes at 0 and has derivative $-\ln(1-\delta) - \delta \ge 0$), so
the exponent $-\delta - (1-\delta)\ln(1-\delta)$ is at most $-\delta^2/2$.
:::

Notice the shape of the result: the deviation is measured **relative to the mean**, and the
bound depends on $\mu$, not on $n$. A sum of a million trials with mean 5 concentrates no better
than a Poisson(5) variable. Let us see how the bounds compare with the exact binomial tail.

```python run
import numpy as np
from scipy import stats

n, p = 1000, 0.1          # X ~ Bin(1000, 0.1), mean 100, variance 90
mu, var = n * p, n * p * (1 - p)
print("   a   exact P[X>=a]   Markov    Chebyshev   Chernoff(1)  Chernoff(2)")
for a in [110, 120, 130, 150, 180]:
    delta = a / mu - 1
    exact = stats.binom.sf(a - 1, n, p)            # P[X >= a]
    markov = mu / a
    cheb = var / (a - mu) ** 2                     # P[|X-mu| >= a-mu] >= P[X >= a]
    ch1 = (np.exp(delta) / (1 + delta) ** (1 + delta)) ** mu
    ch2 = np.exp(-delta ** 2 * mu / 3) if delta <= 1 else float("nan")
    print(f"{a:4d}   {exact:12.3e}   {markov:7.3f}   {min(cheb, 1):9.3e}   {ch1:10.3e}   {ch2:10.3e}")
```

Within about one standard deviation of the mean ($a = 110$) every bound is weak, as it must be,
since the true tail is large there. For large deviations the Chernoff bound is off from the truth
by a modest factor while Chebyshev is off by many orders of magnitude. The exact tail behaves like $e^{-c\,\delta^2\mu}$, and so does
Chernoff: it captures the right **exponential rate**.

:::aside Going deeper: the bound is the best exponential rate
For i.i.d. Bernoulli($p$) trials the optimised Chernoff bound equals
$e^{-n\,D(q \,\|\, p)}$ for $\Pr[\bar X_n \ge q]$, $q > p$, where
$D(q\,\|\,p) = q\ln\frac{q}{p} + (1-q)\ln\frac{1-q}{1-p}$ is the Kullback-Leibler divergence
(math-320). **Cramér's theorem** in large deviations theory says
$\frac1n \ln \Pr[\bar X_n \ge q] \to -D(q\,\|\,p)$, so no bound can have a better exponent; only
the polynomial prefactor, about $1/\sqrt{n}$, is lost. You will prove the KL form in an exercise.
:::

## Hoeffding's inequality

Chernoff's bound needs 0/1 variables. Many quantities are bounded but not binary: a loss in
$[0, 1]$, a reward in $[-1, 1]$, the outcome of a randomised rounding. Hoeffding's
inequality handles any bounded independent summands, at the price of measuring deviations on
an **absolute** scale.

:::theorem Hoeffding's lemma
If $\mathbb{E}[X] = 0$ and $a \le X \le b$ almost surely, then for all $\lambda \in \mathbb{R}$,
$\mathbb{E}[e^{\lambda X}] \le \exp\big(\lambda^2 (b-a)^2/8\big)$.
:::

:::proof
If $a = b$ then $X = 0$ and there is nothing to prove, so let $a < 0 < b$ (the mean is zero, so
$a \le 0 \le b$, and the edge cases are similar). Since $x \mapsto e^{\lambda x}$ is convex, on
$[a, b]$ it lies below its chord:
$$e^{\lambda x} \le \frac{b - x}{b - a} e^{\lambda a} + \frac{x - a}{b - a} e^{\lambda b}.$$
Take expectations and use $\mathbb{E}[X] = 0$:
$\mathbb{E}[e^{\lambda X}] \le \frac{b}{b-a} e^{\lambda a} - \frac{a}{b-a} e^{\lambda b}$.
Put $\theta = -a/(b-a) \in (0,1)$ and $u = \lambda(b - a)$. The right side is $e^{\phi(u)}$ with
$$\phi(u) = -\theta u + \ln\big(1 - \theta + \theta e^{u}\big).$$
Then $\phi(0) = 0$, $\phi'(u) = -\theta + \frac{\theta e^u}{1 - \theta + \theta e^u}$, so
$\phi'(0) = 0$, and $\phi''(u) = s(1-s)$ where $s = \frac{\theta e^u}{1-\theta+\theta e^u} \in (0,1)$,
so $\phi''(u) \le \tfrac14$. Taylor's theorem with the Lagrange remainder gives
$\phi(u) \le u^2/8 = \lambda^2(b-a)^2/8$.
:::

A variable whose centred MGF satisfies $\mathbb{E}[e^{\lambda(X - \mathbb{E}X)}] \le e^{\lambda^2\sigma^2/2}$
for all $\lambda$ is called **sub-Gaussian with variance proxy $\sigma^2$**: its MGF is no larger
than that of a $\mathcal{N}(0, \sigma^2)$ variable. Hoeffding's lemma says a variable in
$[a, b]$ is sub-Gaussian with $\sigma^2 = (b-a)^2/4$. Sub-Gaussian proxies add over independent
sums, and the Chernoff method then finishes the job.

:::theorem Hoeffding's inequality (Wassily Hoeffding, 1963)
Let $X_1, \dots, X_n$ be independent with $a_i \le X_i \le b_i$, and $S = \sum_i X_i$. For every
$t > 0$,
$$\Pr\big[S - \mathbb{E}S \ge t\big] \le \exp\!\left(-\frac{2t^2}{\sum_i (b_i - a_i)^2}\right),$$
and the same bound holds for $\Pr[S - \mathbb{E}S \le -t]$. In particular, if every
$X_i \in [0,1]$ and $\bar X = S/n$, then
$\Pr\big[|\bar X - \mathbb{E}\bar X| \ge \varepsilon\big] \le 2e^{-2n\varepsilon^2}$.
:::

:::proof
For $\lambda > 0$, by Markov, independence and Hoeffding's lemma applied to each
$X_i - \mathbb{E}X_i \in [a_i - \mathbb{E}X_i,\, b_i - \mathbb{E}X_i]$ (an interval of length
$b_i - a_i$):
$$\Pr[S - \mathbb{E}S \ge t] \le e^{-\lambda t}\prod_i \mathbb{E}\big[e^{\lambda(X_i - \mathbb{E}X_i)}\big]
\le \exp\!\Big(-\lambda t + \frac{\lambda^2}{8}\sum_i (b_i - a_i)^2\Big).$$
The quadratic in $\lambda$ is minimised at $\lambda = 4t/\sum_i(b_i - a_i)^2$, giving the bound.
The lower tail follows by applying this to $-X_i$, and the two-sided mean bound by a union of the
two tails with $t = n\varepsilon$, $\sum_i (b_i-a_i)^2 = n$.
:::

Setting $2e^{-2n\varepsilon^2} \le \delta$ and solving gives the **sample complexity**
$$n \ge \frac{\ln(2/\delta)}{2\varepsilon^2}.$$
This formula is everywhere: in PAC learning (ai-300), in A/B testing, in Monte Carlo integration
with a guaranteed error, in sketching algorithms.

:::example How many users for a guaranteed poll?
**Problem.** Estimate a proportion $p$ to within $\varepsilon = 0.01$ with failure probability at
most $\delta = 10^{-6}$. Compare the sample sizes from Chebyshev and Hoeffding, and then check the
Hoeffding guarantee empirically at a scale a laptop can simulate.

**Plan.** Each user is a Bernoulli($p$) variable in $[0,1]$. Chebyshev uses
$\operatorname{Var}(\bar X) = p(1-p)/n \le 1/(4n)$; Hoeffding uses the formula above. For the
empirical check, choose a looser target such as $\varepsilon = 0.02$, $\delta = 0.05$, simulate many
polls and count how often the estimate misses.

**Solution.**

1. Chebyshev: $\Pr[|\bar X - p| \ge \varepsilon] \le 1/(4n\varepsilon^2) \le \delta$ needs
   $n \ge 1/(4\varepsilon^2\delta) = 2.5 \times 10^9$.
2. Hoeffding: $n \ge \ln(2\times10^6)/(2 \times 10^{-4}) \approx 72{,}544$.
3. Check at $\varepsilon = 0.02$, $\delta = 0.05$: Hoeffding asks for
   $n = \lceil \ln 40 / 0.0008 \rceil = 4{,}612$. Simulate polls of that size at the worst case
   $p = 1/2$ (largest variance).

```python run
import numpy as np

def hoeffding_n(eps, delta):
    return int(np.ceil(np.log(2 / delta) / (2 * eps ** 2)))

def chebyshev_n(eps, delta):
    return int(np.ceil(1 / (4 * eps ** 2 * delta)))

print("eps=0.01, delta=1e-6:  Chebyshev n =", chebyshev_n(0.01, 1e-6), "  Hoeffding n =", hoeffding_n(0.01, 1e-6))

eps, delta, p = 0.02, 0.05, 0.5
n = hoeffding_n(eps, delta)
rng = np.random.default_rng(1)
estimates = rng.binomial(n, p, size=200_000) / n       # 200,000 independent polls
miss = np.mean(np.abs(estimates - p) >= eps)
print(f"n = {n}: empirical miss rate {miss:.2e} versus guaranteed {delta}")
```

**Check.** The empirical miss rate (about $7 \times 10^{-3}$) is below $\delta = 0.05$, as it must be.
It is well below, because Hoeffding uses the worst-case variance proxy $1/4$ and ignores the
$1/\sqrt{n}$ prefactor of the true tail. The bound is honest but conservative; the central limit
theorem would suggest about $n = 2{,}401$ here, but it is an approximation with no guarantee.
:::

## The union bound and "with high probability"

A **union bound** is the inequality $\Pr[\bigcup_i A_i] \le \sum_i \Pr[A_i]$, valid for any
events, dependent or not. Paired with exponential tails, it is extraordinarily effective: if each
of $N$ bad events has probability at most $e^{-c t}$, all of them are avoided with probability at
least $1 - Ne^{-ct}$, so a mere $t = (\ln N + \ln(1/\delta))/c$ suffices. Exponential tails make
**logarithmic** union bounds.

An event depending on a size parameter $n$ holds **with high probability** (w.h.p.) if its
probability is at least $1 - n^{-c}$ for some constant $c > 0$ (often $c = 1$). Statements such as
"randomised quicksort makes $O(n\log n)$ comparisons w.h.p." and "the maximum load is
$O(\log n/\log\log n)$ w.h.p." are proved this way: a Chernoff bound per item, then a union bound over
the $n$ items.

:::example The fullest bucket of a hash table
**Problem.** Hash $n = 10{,}000$ keys independently and uniformly into $n$ buckets. Find a load
$a$ such that, with probability at least $0.99$, no bucket receives $a$ or more keys. Check the
answer by simulation.

**Plan.** The load $L_j$ of bucket $j$ is a sum of $n$ Bernoulli($1/n$) trials with $\mu = 1$.
Use Chernoff part 1 with $1 + \delta = a$, then a union bound over the $n$ buckets.

**Solution.**

1. With $\mu = 1$ and $1+\delta = a$, part 1 gives
   $\Pr[L_j \ge a] \le e^{a-1}/a^a$.
2. Union bound: $\Pr[\max_j L_j \ge a] \le n\,e^{a-1}/a^a$. We need this at most $0.01$.
3. Find the smallest integer $a$ numerically, then compare with simulation.

```python run
import numpy as np
from math import exp, log

n = 10_000
a = 2
while n * exp(a - 1 - a * log(a)) > 0.01:     # n * e^(a-1) / a^a
    a += 1
print("Chernoff + union bound: P[max load >= a] <= 0.01 for a =", a)
print("  (3 ln n / ln ln n =", round(3 * log(n) / log(log(n)), 2), ")")

rng = np.random.default_rng(0)
maxima = [np.bincount(rng.integers(0, n, size=n), minlength=n).max() for _ in range(300)]
values, counts = np.unique(maxima, return_counts=True)
print("simulated max loads over 300 trials:", dict(zip(values.tolist(), counts.tolist())))
print("fraction of trials with max load >=", a, ":", np.mean(np.array(maxima) >= a))
```

**Check.** The bound gives $a = 10$. In simulation the maximum load is usually 6 or 7, and it reached
10 in only 2 of 300 trials, consistent with the guarantee of at most 1%. (The exact Poisson tail
puts the true probability near 0.001, so the Chernoff-plus-union argument is conservative by a factor
of about 7.) As $n \to \infty$, the same argument with $a = 3\ln n/\ln\ln n$ shows the maximum load is
$O(\log n/\log\log n)$ w.h.p., and a second moment argument (lesson 2) shows this order is
correct: the maximum load is $\Theta(\log n/\log\log n)$.
:::

## Beyond sums: bounded differences

Many random quantities are not sums: the number of empty buckets, the length of the longest
increasing subsequence of a random permutation, the chromatic number of a random graph, the
error of a learned classifier on a fresh sample. They are, however, functions of many
independent inputs in which **no single input matters much**.

:::definition Bounded differences
A function $f : \mathcal{X}_1 \times \dots \times \mathcal{X}_n \to \mathbb{R}$ has the
**bounded differences property** with constants $c_1, \dots, c_n$ if changing the $i$-th argument
alone changes $f$ by at most $c_i$:
$|f(x) - f(x')| \le c_i$ whenever $x$ and $x'$ differ only in coordinate $i$.
:::

:::theorem McDiarmid's inequality (Colin McDiarmid, 1989)
If $X_1, \dots, X_n$ are independent and $f$ has bounded differences $c_1, \dots, c_n$, then for
all $t > 0$,
$$\Pr\big[f(X) - \mathbb{E}f(X) \ge t\big] \le \exp\!\left(-\frac{2t^2}{\sum_i c_i^2}\right),$$
and likewise for the lower tail.
:::

The proof writes $f(X) - \mathbb{E}f(X)$ as a sum of **martingale differences**
$D_i = \mathbb{E}[f \mid X_1..X_i] - \mathbb{E}[f \mid X_1..X_{i-1}]$, shows that each $D_i$, given
the past, lies in an interval of length $c_i$, and applies Hoeffding's lemma conditionally, one
step at a time. The general statement for martingales is the **Azuma-Hoeffding inequality**:
if $M_0, M_1, \dots$ is a martingale with $|M_i - M_{i-1}| \le c_i$, then
$\Pr[M_n - M_0 \ge t] \le \exp(-t^2/(2\sum_i c_i^2))$. Conditional expectations and martingales
are made precise in lesson 6.

When $f$ is a sum, McDiarmid is exactly Hoeffding. Its power is that you need no formula for the
distribution of $f$: you only need to look at what one input can do.

```python run
import numpy as np

# Z = number of empty buckets when m keys go into n buckets.
# Moving one key changes Z by at most 1, so c_i = 1 and P[|Z - EZ| >= t] <= 2 exp(-2 t^2 / m).
m, n = 2000, 1000
EZ = n * (1 - 1 / n) ** m
rng = np.random.default_rng(2)
Z = np.array([n - np.count_nonzero(np.bincount(rng.integers(0, n, m), minlength=n))
              for _ in range(4000)])
print(f"E[Z] = {EZ:.2f}, simulated mean {Z.mean():.2f}, simulated sd {Z.std():.2f}")
for t in [10, 20, 40, 60]:
    print(f"t = {t:2d}: empirical P[|Z-EZ|>=t] = {np.mean(np.abs(Z - EZ) >= t):.4f}"
          f"   McDiarmid bound = {min(1, 2 * np.exp(-2 * t * t / m)):.4f}")
```

McDiarmid predicts fluctuations of order $\sqrt{m} \approx 45$; the true standard deviation is
about 9. The bound is valid but loose here because it ignores the fact that most moves of a key
do *not* change $Z$. Variance-sensitive inequalities (Bernstein's, below) recover the right scale.

:::aside Going deeper: Bernstein, matrices and the modern toolkit
**Bernstein's inequality** uses the variance as well as the range: for independent centred
$X_i$ with $|X_i| \le b$ and $\sum_i \operatorname{Var}(X_i) = \sigma^2$,
$\Pr[\sum_i X_i \ge t] \le \exp\big(-t^2/(2\sigma^2 + 2bt/3)\big)$, which behaves like a Gaussian tail
for small $t$ and like an exponential tail for large $t$. **Matrix concentration** (the matrix
Chernoff and matrix Bernstein inequalities, surveyed in Joel Tropp's monograph *An Introduction
to Matrix Concentration Inequalities*) bounds the largest eigenvalue of a sum of independent
random matrices, and underlies randomised linear algebra and spectral sparsification.
Roman Vershynin's *High-Dimensional Probability* is the standard graduate text for sub-Gaussian
and sub-exponential variables, and Boucheron, Lugosi and Massart's *Concentration Inequalities*
is the reference for the deeper entropy method.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Applying Chernoff or Hoeffding without independence.** Both need independent summands (or a
   martingale structure). Sampling *without* replacement is fine (Hoeffding proved his bound
   still holds), but a sum of correlated indicators, such as the edges of a fixed graph touched
   by one random vertex, is not covered.
2. **Mixing relative and absolute deviations.** Chernoff's $\delta$ is relative to $\mu$; Hoeffding's
   $t$ is absolute. Using $e^{-\delta^2\mu/3}$ with $\delta$ an absolute error, or for $\delta > 1$
   where that simplified form is not proved, gives wrong numbers.
3. **Ignoring the range in Hoeffding.** For $X_i \in [-1, 1]$ the denominator is $\sum (b_i - a_i)^2 = 4n$,
   not $n$. Forgetting this overstates the concentration by a factor of 4 in the exponent.
4. **Union-bounding with polynomial tails.** A union over $N$ events of Chebyshev-sized
   probabilities costs a factor $N$ in sample size; with exponential tails it costs only $\ln N$.
   If your argument needs a union bound, reach for an exponential inequality.
5. **Reading "w.h.p." as "always".** A bound $1 - 1/n$ fails for one input in $n$. Over billions
   of runs, rare failures happen; know your $\delta$.
6. **Testing a bound with too few trials.** To check that a failure probability is below
   $10^{-6}$ you need many millions of trials, or a check at a looser $\delta$; a simulation with
   zero failures in 1,000 trials says only that the rate is probably below about $3 \times 10^{-3}$.
:::

:::quiz Quick check
- q: "A sum $X$ of independent Bernoulli trials has mean $\\mu = 50$. Which bound on $\\Pr[X \\ge 75]$ is the simplified Chernoff bound?"
  options:
    - '$e^{-50/12} \approx 0.0155$'
    - '$50/75 \approx 0.67$'
    - '$e^{-2 \cdot 25^2/50}$'
    - '$1/25$'
  answer: A
  solution: |
    1. $75 = (1 + \delta)\mu$ with $\delta = 0.5 \le 1$, so part 2 applies: $e^{-\delta^2\mu/3} = e^{-0.25 \cdot 50/3} = e^{-50/12} \approx 0.0155$.
    2. B is Markov's bound. C is a Hoeffding-shaped expression with the wrong denominator (it should be $n$, the number of trials, not $\mu$). D is not any of the standard bounds.
    3. So the answer is **A**.
- q: "You need the mean of $n$ independent values in $[0, 1]$ to be within $0.05$ of its expectation with probability at least $0.99$. Which $n$ does Hoeffding's inequality guarantee is enough?"
  options: ["$n = 1060$", "$n = 10000$", "$n = 530$", "$n = 400$"]
  answer: A
  solution: |
    1. Two-sided Hoeffding: $2e^{-2n\varepsilon^2} \le \delta$ needs $n \ge \ln(2/\delta)/(2\varepsilon^2)$.
    2. $\ln(200) \approx 5.298$ and $2\varepsilon^2 = 0.005$, so $n \ge 1059.7$: **1060**.
    3. C is half the correct size, as if the exponent were $4n\varepsilon^2$; B is Chebyshev's $1/(4\varepsilon^2\delta)$; D is a CLT-style guess with no guarantee.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "Chebyshev's inequality for a sum needs only pairwise independence of the summands"
    - "Hoeffding's inequality needs the summands to be identically distributed"
    - "The Chernoff method applies Markov's inequality to $e^{\\lambda X}$"
    - "McDiarmid's inequality applies to the number of empty bins, which is not a sum of independent variables"
  answer: [A, C, D]
  solution: |
    1. A is true: the variance of a sum is the sum of variances once covariances vanish, which pairwise independence ensures.
    2. B is false: Hoeffding allows different ranges $[a_i, b_i]$ and different distributions; it needs independence and boundedness.
    3. C is true: that is the definition of the method.
    4. D is true: the count of empty bins has bounded differences 1 in the bin choices, which are independent.
- q: "With exponential tails $e^{-ct}$ per event, how does the threshold $t$ needed for a union bound over $N$ events (total failure at most $\\delta$) grow with $N$?"
  options: ["Like $\\ln N$", "Like $N$", "Like $\\sqrt{N}$", "It does not depend on $N$"]
  answer: A
  solution: |
    1. We need $N e^{-ct} \le \delta$, so $t \ge (\ln N + \ln(1/\delta))/c$.
    2. That grows like $\ln N$: **A**. Polynomial tails would give polynomial growth, as in B or C.
:::

## Exercises

:::exercise [easy] Hoeffding sample size
Write `hoeffding_n(eps, delta)` returning the smallest integer $n$ with
$2e^{-2n\varepsilon^2} \le \delta$, the two-sided Hoeffding guarantee for means of $[0,1]$
variables.

```python starter
import math

def hoeffding_n(eps, delta):
    pass
```

```python tests
import math
assert hoeffding_n(0.05, 0.01) == 1060, hoeffding_n(0.05, 0.01)
assert hoeffding_n(0.01, 1e-6) == 72544
for eps, delta in [(0.1, 0.1), (0.03, 0.001), (0.2, 0.5)]:
    n = hoeffding_n(eps, delta)
    assert 2 * math.exp(-2 * n * eps ** 2) <= delta, "n is not large enough"
    assert 2 * math.exp(-2 * (n - 1) * eps ** 2) > delta, "n is not the smallest"
```

:::solution
```python
import math

def hoeffding_n(eps, delta):
    n = math.ceil(math.log(2 / delta) / (2 * eps ** 2))
    # guard against rounding at the boundary
    while 2 * math.exp(-2 * (n - 1) * eps ** 2) <= delta:
        n -= 1
    while 2 * math.exp(-2 * n * eps ** 2) > delta:
        n += 1
    return n
```
Solve $2e^{-2n\varepsilon^2} \le \delta$ for $n$: $n \ge \ln(2/\delta)/(2\varepsilon^2)$, and round
up. The two loops only matter if floating-point rounding puts the ceiling one off at the exact
boundary. Notice that $n$ grows like $1/\varepsilon^2$ but only like $\ln(1/\delta)$: halving the error
quadruples the sample, while squaring the confidence level merely doubles it.
:::
:::

:::exercise [easy] Markov versus Chebyshev
Let $X \sim \text{Bin}(100, 1/2)$. Write `markov(mean, a)` returning Markov's bound on
$\Pr[X \ge a]$ and `chebyshev(var, mean, a)` returning Chebyshev's bound on
$\Pr[X \ge a]$ for $a > \text{mean}$ (via $\Pr[|X - \mu| \ge a - \mu]$), each capped at 1. Then
confirm both are above the exact tail for $a = 60, 70, 80$.

```python starter
def markov(mean, a):
    pass

def chebyshev(var, mean, a):
    pass
```

```python tests
from scipy import stats
assert abs(markov(50, 75) - 2 / 3) < 1e-12
assert abs(chebyshev(25, 50, 75) - 0.04) < 1e-12
assert chebyshev(25, 50, 52) == 1, "cap at 1"
for a in (60, 70, 80):
    exact = stats.binom.sf(a - 1, 100, 0.5)
    assert markov(50, a) >= exact and chebyshev(25, 50, a) >= exact
```

:::solution
```python
def markov(mean, a):
    return min(1.0, mean / a)

def chebyshev(var, mean, a):
    return min(1.0, var / (a - mean) ** 2)
```
$\text{Bin}(100, 1/2)$ has mean 50 and variance 25. Markov uses only the mean and gives
$50/a$, which barely moves; Chebyshev uses the variance and gives $25/(a-50)^2$, which falls like
the inverse square of the deviation. Both hold, because $\{X \ge a\} \subseteq \{|X - 50| \ge a - 50\}$.
At $a = 80$ the exact tail is about $4 \times 10^{-10}$: both bounds are far off, which is the
motivation for the Chernoff method.
:::
:::

:::exercise [medium] The Chernoff bound, checked
Write `chernoff_upper(mu, delta)` returning part 1 of the Chernoff theorem,
$(e^\delta/(1+\delta)^{1+\delta})^\mu$, and `chernoff_lower(mu, delta)` returning
$(e^{-\delta}/(1-\delta)^{1-\delta})^\mu$ for $0 < \delta < 1$. Compute them through logarithms so
they do not overflow for large $\mu$. The tests compare them with exact binomial tails and with
the simplified forms.

```python starter
import math

def chernoff_upper(mu, delta):
    pass

def chernoff_lower(mu, delta):
    pass
```

```python tests
import math
from scipy import stats
for n, p in [(100, 0.3), (1000, 0.05), (5000, 0.5)]:
    mu = n * p
    for delta in (0.1, 0.3, 0.8):
        k = math.ceil((1 + delta) * mu)
        assert stats.binom.sf(k - 1, n, p) <= chernoff_upper(mu, delta) + 1e-15
        assert chernoff_upper(mu, delta) <= math.exp(-delta ** 2 * mu / 3) + 1e-15
        k = math.floor((1 - delta) * mu)
        assert stats.binom.cdf(k, n, p) <= chernoff_lower(mu, delta) + 1e-15
        assert chernoff_lower(mu, delta) <= math.exp(-delta ** 2 * mu / 2) + 1e-15
assert chernoff_upper(1e6, 0.5) == 0.0 or chernoff_upper(1e6, 0.5) < 1e-300
```

:::hint
$\ln$ of the upper bound is $\mu(\delta - (1+\delta)\ln(1+\delta))$. Use `math.log1p` for accuracy
when $\delta$ is small, and `math.exp` of the logarithm at the end (it underflows gracefully to 0).
:::

:::solution
```python
import math

def chernoff_upper(mu, delta):
    return math.exp(mu * (delta - (1 + delta) * math.log1p(delta)))

def chernoff_lower(mu, delta):
    return math.exp(mu * (-delta - (1 - delta) * math.log1p(-delta)))
```
These are the optimised Chernoff bounds from the proof, written as $e^{\mu\,h(\delta)}$. Working with
logarithms avoids computing $(1+\delta)^{(1+\delta)\mu}$, which overflows a float for $\mu$ in the
thousands. The tests confirm the chain exact tail $\le$ optimised bound $\le$ simplified bound,
which is exactly what the proof established.
:::
:::

:::exercise [medium] Majority vote, with a guarantee
A Monte Carlo algorithm answers a yes/no question correctly with probability $p = \tfrac12 + \varepsilon$,
independently each run. Write `votes_needed(eps, delta)` returning the smallest **odd** $t$ for
which Hoeffding's inequality guarantees that the majority of $t$ runs is wrong with probability at
most $\delta$. Then the tests check the true error with the exact binomial distribution.

```python starter
import math

def votes_needed(eps, delta):
    pass
```

```python tests
from scipy import stats
for eps, delta in [(0.1, 0.01), (0.05, 1e-4), (0.2, 1e-6)]:
    t = votes_needed(eps, delta)
    assert t % 2 == 1, "use an odd number of votes"
    assert math.exp(-2 * t * eps ** 2) <= delta
    exact_error = stats.binom.cdf(t // 2, t, 0.5 + eps)   # at most t//2 correct votes
    assert exact_error <= delta, (t, exact_error)
assert votes_needed(0.1, 0.01) == 231
```

:::hint
Let $X$ be the number of correct runs, so $\mathbb{E}[X/t] = \tfrac12 + \varepsilon$. The majority is
wrong when $X/t \le \tfrac12$, a deviation of $\varepsilon$ below the mean. Use the one-sided bound.
:::

:::solution
```python
import math

def votes_needed(eps, delta):
    t = math.ceil(math.log(1 / delta) / (2 * eps ** 2))
    if t % 2 == 0:
        t += 1
    return t
```
The majority errs only if $X/t \le \tfrac12$, i.e. $X/t - \mathbb{E}[X/t] \le -\varepsilon$. One-sided
Hoeffding bounds this by $e^{-2t\varepsilon^2}$, so $t \ge \ln(1/\delta)/(2\varepsilon^2)$ suffices; we round up
to an odd number to avoid ties. For $\varepsilon = 0.1$, $\delta = 0.01$: $\ln 100/0.02 = 230.3$, so 231.
The exact error at $t = 231$ is about $10^{-3}$, ten times below the target: again the bound is safe
but conservative.
:::
:::

:::exercise [hard] The KL form of the Chernoff bound
For i.i.d. Bernoulli($p$) trials and $p < q < 1$, prove that
$\inf_{\lambda > 0} e^{-\lambda n q}\,\mathbb{E}[e^{\lambda X}] = e^{-n D(q\|p)}$, where $X$ is the
number of successes and $D(q\|p) = q\ln\frac qp + (1-q)\ln\frac{1-q}{1-p}$. Then write
`kl(q, p)` and `kl_bound(n, p, q)`, and confirm numerically that the bound is (a) at least the
exact tail $\Pr[X \ge nq]$, (b) at most Hoeffding's $e^{-2n(q-p)^2}$, and (c) equal to a numerical
minimisation over $\lambda$.

```python starter
import math

def kl(q, p):
    pass

def kl_bound(n, p, q):
    pass
```

```python tests
import math
import numpy as np
from scipy import stats
from scipy.optimize import minimize_scalar
for n, p, q in [(100, 0.5, 0.6), (500, 0.1, 0.15), (50, 0.3, 0.7)]:
    b = kl_bound(n, p, q)
    exact = stats.binom.sf(math.ceil(n * q) - 1, n, p)
    assert exact <= b + 1e-15, "the bound must dominate the exact tail"
    assert b <= math.exp(-2 * n * (q - p) ** 2) + 1e-15, "Pinsker: KL >= 2 (q-p)^2"
    log_mgf_bound = lambda lam: -lam * n * q + n * math.log(1 - p + p * math.exp(lam))
    best = minimize_scalar(log_mgf_bound, bounds=(1e-9, 20), method="bounded", options={"xatol": 1e-10})
    assert abs(math.exp(best.fun) - b) <= 1e-6 * max(b, 1e-300) + 1e-12
assert abs(kl(0.5, 0.5)) < 1e-15
```

:::hint
$\mathbb{E}[e^{\lambda X}] = (1 - p + pe^\lambda)^n$. Differentiate the exponent
$-\lambda q + \ln(1 - p + pe^\lambda)$ and solve for $e^\lambda$; you should get
$e^\lambda = \frac{q(1-p)}{p(1-q)}$, which is greater than 1 exactly when $q > p$.
:::

:::solution
**Proof.** The exponent per trial is $\psi(\lambda) = -\lambda q + \ln(1 - p + pe^\lambda)$, a convex
function of $\lambda$. Setting $\psi'(\lambda) = -q + \frac{pe^\lambda}{1-p+pe^\lambda} = 0$ gives
$pe^\lambda(1-q) = q(1-p)$, so $e^{\lambda^*} = \frac{q(1-p)}{p(1-q)} > 1$ and $\lambda^* > 0$. Then
$1 - p + pe^{\lambda^*} = (1-p)\big(1 + \frac{q}{1-q}\big) = \frac{1-p}{1-q}$, and
$$\psi(\lambda^*) = -q\ln\frac{q(1-p)}{p(1-q)} + \ln\frac{1-p}{1-q}
= -q\ln\frac qp - (1-q)\ln\frac{1-q}{1-p} = -D(q\|p).$$
Multiplying by $n$ gives the claim.

```python
import math

def kl(q, p):
    total = 0.0
    if q > 0:
        total += q * math.log(q / p)
    if q < 1:
        total += (1 - q) * math.log((1 - q) / (1 - p))
    return total

def kl_bound(n, p, q):
    return math.exp(-n * kl(q, p))
```
Pinsker's inequality, $D(q\|p) \ge 2(q - p)^2$, is why the KL bound is always at least as good as
Hoeffding's. The gain is large when $p$ is near 0 or 1: for $p = 0.1$, $q = 0.15$ the variance
$p(1-p) = 0.09$ is far below Hoeffding's worst case $1/4$, and the KL exponent is more than twice
Hoeffding's.
:::
:::

:::exercise [hard] Empty buckets with McDiarmid
Throw $m$ keys into $n$ buckets and let $Z$ be the number of empty buckets. Write
`mcdiarmid_t(m, delta)` returning the smallest $t$ (a float) for which McDiarmid's two-sided bound
$2e^{-2t^2/m}$ equals $\delta$, and `empty_bucket_trial(m, n, rng)` returning one sample of $Z$ using
a NumPy generator. Show by simulation that $|Z - \mathbb{E}Z| < t$ in at least a $1 - \delta$ fraction
of trials, and explain why the bound is loose.

```python starter
import numpy as np

def mcdiarmid_t(m, delta):
    pass

def empty_bucket_trial(m, n, rng):
    pass
```

```python tests
import numpy as np
m, n, delta = 3000, 1000, 0.01
t = mcdiarmid_t(m, delta)
assert abs(2 * np.exp(-2 * t * t / m) - delta) < 1e-12
rng = np.random.default_rng(7)
EZ = n * (1 - 1 / n) ** m
samples = np.array([empty_bucket_trial(m, n, rng) for _ in range(3000)])
assert abs(samples.mean() - EZ) < 1.0, "the simulated mean should match n(1-1/n)^m"
assert np.mean(np.abs(samples - EZ) >= t) <= delta
```

:::hint
For the simulation, `rng.integers(0, n, size=m)` gives the bucket of each key and
`np.bincount(..., minlength=n)` the loads; count the zeros. For looseness, compare $t$ with the
simulated standard deviation, and think about how often moving one key really changes $Z$.
:::

:::solution
```python
import numpy as np

def mcdiarmid_t(m, delta):
    return float(np.sqrt(m * np.log(2 / delta) / 2))

def empty_bucket_trial(m, n, rng):
    loads = np.bincount(rng.integers(0, n, size=m), minlength=n)
    return int(np.count_nonzero(loads == 0))
```
Moving one key from bucket $u$ to bucket $v$ can empty $u$ and fill $v$, so $Z$ changes by at most 1:
the bounded differences are $c_i = 1$ and McDiarmid gives $2e^{-2t^2/m}$. For $m = 3000$ and
$\delta = 0.01$ this is $t \approx 89$, while the simulated standard deviation is about 7. The bound
treats every key as if it could change $Z$ by a full unit, but a key changes $Z$ only if it is
alone in its bucket or moves into an empty one, which happens with probability about
$2e^{-m/n} \approx 0.1$. Bernstein-type and Efron-Stein arguments use this small variance and give
fluctuations of the correct order $\sqrt{n}$ rather than $\sqrt{m}$.
:::
:::

:::summary
- All tail bounds come from **Markov's inequality** applied to a non-negative function of $X$: $(X - \mu)^2$ gives Chebyshev, $e^{\lambda X}$ gives the Chernoff method.
- The **MGF** of a sum of independent variables is the product of their MGFs; optimising $e^{-\lambda a}\mathbb{E}e^{\lambda X}$ over $\lambda$ gives exponential tails.
- **Chernoff** for Poisson trials: $\Pr[X \ge (1+\delta)\mu] \le e^{-\delta^2\mu/3}$ for $\delta \le 1$ and $\Pr[X \le (1-\delta)\mu] \le e^{-\delta^2\mu/2}$: relative deviations, controlled by the mean.
- **Hoeffding** for independent bounded variables: $\Pr[S - \mathbb{E}S \ge t] \le e^{-2t^2/\sum(b_i - a_i)^2}$, giving the sample size $n \ge \ln(2/\delta)/(2\varepsilon^2)$.
- Exponential tails make **union bounds** cheap: covering $N$ events costs only $\ln N$, which is how "with high probability" statements are proved.
- **McDiarmid's inequality** extends Hoeffding to any function of independent inputs with bounded differences; its martingale form is **Azuma-Hoeffding**.
- Bounds are guarantees, not estimates: they are usually conservative, and checking them empirically needs enough trials to resolve the failure probability.
:::
