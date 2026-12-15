---
title: "Common distributions"
minutes: 85
objectives:
  - "Recognise situations modelled by the Bernoulli, binomial, geometric and Poisson distributions"
  - "Use the uniform, exponential and normal distributions and standardise normal variables"
  - "State and use the mean and variance of each distribution, and derive the binomial ones with indicators"
  - "Compute probabilities and quantiles with scipy.stats, minding its parameter conventions"
  - "Generate samples from any distribution with a known CDF by inverse transform sampling"
---

A web server receives on average 3 requests per second, at random moments. If it can handle 6
requests in a second, how often will it be overloaded? About 3.4% of seconds, which is more than
once a minute. With capacity for 8 it would be overloaded in about 0.4% of seconds. You cannot
answer questions like this by counting outcomes, as in lesson 1: there are too many, and the
"outcomes" are moments in continuous time. Instead you recognise that the request count follows a
**Poisson distribution**, look up its formula, and compute. A handful of such named distributions
cover a surprising share of real problems, because they arise from a few simple mechanisms. This
lesson introduces the main ones, explains where each comes from, and shows how to use them with
SciPy.

## Successes in independent trials: Bernoulli and binomial

A **Bernoulli trial** is an experiment with two outcomes, "success" with probability $p$ and
"failure" with probability $1 - p$. Its indicator $X$ has the **Bernoulli distribution**,
written $X \sim \text{Bern}(p)$, with $E[X] = p$ and $\operatorname{Var}(X) = E[X^2] - p^2 = p - p^2 = p(1-p)$.

Now run $n$ independent Bernoulli trials with the same $p$ and count the successes. The count
$X$ has the **binomial distribution** $X \sim \text{Bin}(n, p)$:

$$
P(X = k) = \binom{n}{k} p^k (1-p)^{n-k}, \qquad k = 0, 1, \dots, n.
$$

Why: any particular sequence with $k$ successes and $n - k$ failures has probability
$p^k(1-p)^{n-k}$ by independence, and there are $\binom{n}{k}$ ways to choose which trials succeed.
Writing $X = I_1 + \dots + I_n$ as a sum of independent indicators gives the mean and variance
immediately from lesson 3:

$$
E[X] = np, \qquad \operatorname{Var}(X) = np(1-p).
$$

SciPy's `scipy.stats` module knows all the distributions in this lesson. Each has the same
methods: `pmf` (or `pdf` for continuous ones), `cdf`, `sf` (the **survival function**
$P(X > x) = 1 - F(x)$), `ppf` (the quantile function, the inverse of the CDF), `mean`, `var` and
`rvs` for random samples.

```python run
from math import comb
from scipy import stats

n, p = 10, 0.3
X = stats.binom(n, p)                       # a "frozen" distribution object
for k in range(n + 1):
    by_hand = comb(n, k) * p**k * (1 - p) ** (n - k)
    print(f"k = {k:2d}: formula {by_hand:.5f}  scipy {X.pmf(k):.5f}  " + "#" * round(100 * by_hand))
print("mean:", X.mean(), " variance:", X.var(), " (np =", n * p, ", np(1-p) =", n * p * (1 - p), ")")
```

:::example Quality control
**Problem.** A chip fails its test with probability 0.05, independently of other chips. A batch of
20 chips is accepted if at most 1 chip fails. What fraction of batches are accepted? How many
failures does a batch contain on average?

**Plan.** The number of failures is $X \sim \text{Bin}(20, 0.05)$. We need $P(X \le 1)$ and $E[X]$.

**Solution.**

1. $P(X = 0) = 0.95^{20} \approx 0.3585$.
2. $P(X = 1) = 20 \times 0.05 \times 0.95^{19} \approx 0.3774$.
3. $P(X \le 1) \approx 0.3585 + 0.3774 = 0.7358$, so about 74% of batches pass.
4. $E[X] = 20 \times 0.05 = 1$ failure per batch.

```python run
from scipy import stats
print("P(X <= 1) =", stats.binom.cdf(1, 20, 0.05))
print("E[X] =", stats.binom.mean(20, 0.05))
```

**Check.** The answers agree. Note how the average batch has exactly 1 failure, yet a quarter of
batches have 2 or more: the mean alone says little about the tail.
:::

## Waiting for the first success: the geometric distribution

Repeat independent Bernoulli($p$) trials until the first success, and let $T$ be the number of
trials needed (including the success). Then $T$ has the **geometric distribution**:

$$
P(T = k) = (1-p)^{k-1} p, \qquad k = 1, 2, 3, \dots
$$

since the first $k - 1$ trials fail and the $k$-th succeeds. Its mean $E[T] = 1/p$ (you met it in
the coupon collector) and its variance is $(1-p)/p^2$. Its tail is simple: $P(T > k) = (1-p)^k$,
because $T > k$ means the first $k$ trials all failed.

The geometric distribution is **memoryless**: $P(T > s + t \mid T > s) = (1-p)^{s+t}/(1-p)^s = P(T > t)$.
Having failed $s$ times does not bring success any closer. That is exactly right for dice and
coin flips, and exactly the "gambler's fallacy" that a long losing streak makes a win "due".

:::note Two conventions
Some books (and NumPy's and SciPy's documentation in places) count the number of **failures**
before the first success, which is $T - 1$, with values $0, 1, 2, \dots$ and mean $(1-p)/p$.
`scipy.stats.geom` and `numpy`'s `rng.geometric` count trials, like this lesson. Always check which
convention a library or a textbook uses.
:::

## Counting rare events: the Poisson distribution

Suppose events happen independently at random times at an average **rate** $\lambda$ per unit of
time: requests to a server, typos on a page, radioactive decays, goals in a football match.
Split one unit of time into $n$ tiny slots. Each slot contains an event with probability about
$\lambda/n$, independently, so the count is roughly $\text{Bin}(n, \lambda/n)$. As $n \to \infty$
this binomial converges to the **Poisson distribution** $X \sim \text{Pois}(\lambda)$:

$$
P(X = k) = e^{-\lambda} \frac{\lambda^k}{k!}, \qquad k = 0, 1, 2, \dots
$$

Its mean and variance are both $\lambda$. The same limit gives a practical rule, the **Poisson
approximation**: if $n$ is large and $p$ small, $\text{Bin}(n, p) \approx \text{Pois}(np)$. It is
excellent for, say, $n = 1000$ and $p = 0.003$ and poor for $n = 20$ and $p = 0.3$.

```python run
import numpy as np
from scipy import stats

for n, p in [(1000, 0.003), (100, 0.03), (20, 0.3)]:
    k = np.arange(n + 1)
    err = np.max(np.abs(stats.binom.pmf(k, n, p) - stats.poisson.pmf(k, n * p)))
    print(f"Bin({n}, {p}) vs Pois({n * p:g}): largest PMF difference = {err:.5f}")
```

:::example Provisioning a server
**Problem.** Requests arrive as a Poisson process with rate 3 per second. In what fraction of
seconds do more than 6 requests arrive? What capacity $c$ makes the overload probability per
second at most 1%?

**Plan.** The count in one second is $X \sim \text{Pois}(3)$. Compute $P(X > 6)$ with the survival
function, then search for the smallest $c$ with $P(X > c) \le 0.01$.

**Solution.**

1. $P(X > 6) = 1 - \sum_{k=0}^{6} e^{-3} 3^k / k! \approx 0.0335$.
2. Trying $c = 7, 8, \dots$: $P(X > 7) \approx 0.0119$ and $P(X > 8) \approx 0.0038$.
3. So the smallest capacity with at most 1% overload is $c = 8$.

```python run
from scipy import stats

X = stats.poisson(3)
print("P(X > 6) =", round(X.sf(6), 4))
c = 0
while X.sf(c) > 0.01:
    c += 1
print("smallest capacity with P(overload) <= 1%:", c, " P(X >", c, ") =", round(X.sf(c), 4))
print("the same from the quantile function:", X.ppf(0.99))
```

**Check.** `ppf(0.99)` returns the smallest $c$ with $P(X \le c) \ge 0.99$, the same thing. A
capacity of 8 is well above the mean of 3 because the SD is $\sqrt{3} \approx 1.7$ and the tail
matters. An overload in 3.4% of seconds sounds rare, but it is about twice a minute.
:::

## Continuous waiting times: uniform and exponential

The **uniform distribution** $U \sim \text{Unif}(a, b)$ has constant density $1/(b-a)$ on
$[a, b]$: every subinterval of the same length is equally likely. Its mean is $(a+b)/2$ and its
variance $(b-a)^2/12$. `rng.random()` produces $\text{Unif}(0, 1)$ numbers, and every other random
number generator in this lesson is built from them.

The time until the next event in a Poisson process with rate $\lambda$ has the **exponential
distribution** $T \sim \text{Expo}(\lambda)$:

$$
f(t) = \lambda e^{-\lambda t}, \qquad P(T > t) = e^{-\lambda t}, \qquad t \ge 0,
$$

with $E[T] = 1/\lambda$ and $\operatorname{Var}(T) = 1/\lambda^2$. The tail formula comes straight from Poisson:
$T > t$ means "no events in $[0, t]$", and the count in that interval is $\text{Pois}(\lambda t)$, so
$P(T > t) = e^{-\lambda t}$. With 3 requests per second, the mean gap is $1/3$ s and a whole second
without a request happens with probability $e^{-3} \approx 0.05$.

The exponential is the continuous cousin of the geometric and the only continuous memoryless
distribution: $P(T > s + t \mid T > s) = e^{-\lambda(s+t)}/e^{-\lambda s} = P(T > t)$. A component
whose lifetime is exponential does not age.

:::warning SciPy's scale parameter
`scipy.stats.expon` is parameterised by `scale` $= 1/\lambda$, not by the rate. The exponential with
rate 3 is `stats.expon(scale=1/3)`; writing `stats.expon(3)` silently gives you an exponential
**shifted** by 3 with rate 1. Similarly `stats.norm(loc, scale)` takes the standard deviation, not
the variance, and `rng.exponential(scale)` takes the mean.
:::

## The normal distribution

The **normal** (or Gaussian) distribution $X \sim \mathcal{N}(\mu, \sigma^2)$ has the bell-shaped
density

$$
f(x) = \frac{1}{\sigma\sqrt{2\pi}} \exp\!\left(-\frac{(x - \mu)^2}{2\sigma^2}\right),
$$

with mean $\mu$ and variance $\sigma^2$. Lesson 5 explains why it appears everywhere: sums of many
small independent effects are approximately normal.

Every normal variable is a shifted, stretched copy of the **standard normal** $Z \sim \mathcal{N}(0, 1)$.
**Standardising** converts one to the other:

$$
Z = \frac{X - \mu}{\sigma}, \qquad P(X \le x) = \Phi\!\left(\frac{x - \mu}{\sigma}\right),
$$

where $\Phi$ is the standard normal CDF (`stats.norm.cdf`). The number $(x - \mu)/\sigma$ is the
**z-score** of $x$: how many standard deviations it lies from the mean. Two facts are worth
memorising, the **68-95-99.7 rule**: a normal variable lies within 1, 2 and 3 SDs of its mean with
probability about 68.3%, 95.4% and 99.7%. And $\Phi^{-1}(0.975) \approx 1.96$, so 95% of the
probability lies within 1.96 SDs; you will meet 1.96 again in lesson 6.

Sums of independent normal variables are normal, with the means and the variances added:
if $X \sim \mathcal{N}(\mu_1, \sigma_1^2)$ and $Y \sim \mathcal{N}(\mu_2, \sigma_2^2)$ are independent, then
$X + Y \sim \mathcal{N}(\mu_1 + \mu_2, \sigma_1^2 + \sigma_2^2)$.

:::example Request latency
**Problem.** The latency of an API call is approximately normal with mean 120 ms and SD 15 ms.
What fraction of calls take longer than 150 ms? What is the 99th percentile latency, the value
exceeded by only 1% of calls?

**Plan.** Standardise to use $\Phi$, then invert it for the percentile.

**Solution.**

1. The z-score of 150 ms is $(150 - 120)/15 = 2$.
2. $P(L > 150) = 1 - \Phi(2) \approx 0.0228$, about 2.3% of calls.
3. The 99th percentile of $Z$ is $\Phi^{-1}(0.99) \approx 2.326$, so the latency percentile is
   $120 + 2.326 \times 15 \approx 154.9$ ms.

```python run
from scipy import stats

L = stats.norm(loc=120, scale=15)
print("P(L > 150) =", round(L.sf(150), 4))
print("99th percentile:", round(L.ppf(0.99), 1), "ms")
for k in (1, 2, 3):
    print(f"P(|Z| < {k}) = {stats.norm.cdf(k) - stats.norm.cdf(-k):.4f}")
```

**Check.** A z-score of 2 is at the edge of the "95%" band, so about 2.3% in each tail is
consistent with the 68-95-99.7 rule. In practice latencies are right-skewed (they cannot be
negative and occasionally spike), so engineers measure percentiles directly rather than trusting a
normal model in the far tail.
:::

## Generating samples: inverse transform sampling

How does a computer produce exponential or normal random numbers from uniform ones? The simplest
general method is **inverse transform sampling**: if $U \sim \text{Unif}(0, 1)$ and $F$ is a
continuous, strictly increasing CDF, then $X = F^{-1}(U)$ has CDF $F$.

The proof is one line: $P(X \le x) = P(F^{-1}(U) \le x) = P(U \le F(x)) = F(x)$, since
$P(U \le u) = u$. For the exponential, $F(t) = 1 - e^{-\lambda t}$, and solving $u = F(t)$ gives
$t = -\ln(1 - u)/\lambda$.

```python run
import numpy as np

rng = np.random.default_rng(12)
lam = 3.0
u = rng.random(200_000)
t = -np.log(1 - u) / lam                    # inverse transform

print("sample mean:", t.mean(), " exact 1/lambda =", 1 / lam)
print("sample var: ", t.var(), " exact 1/lambda^2 =", 1 / lam**2)
print("P(T > 1):   ", (t > 1).mean(), " exact e^-3 =", np.exp(-3))
```

In practice you call `rng.exponential(scale=1/lam, size=...)`, `rng.normal(mu, sigma, size)`,
`rng.binomial(n, p, size)`, `rng.poisson(lam, size)` and `rng.geometric(p, size)`, but knowing the
method lets you sample from a distribution that no library provides.

Here is the whole lesson in one table:

| Distribution | Models | Values | Mean | Variance | SciPy |
|---|---|---|---|---|---|
| $\text{Bern}(p)$ | one yes/no trial | 0, 1 | $p$ | $p(1-p)$ | `bernoulli(p)` |
| $\text{Bin}(n, p)$ | successes in $n$ trials | $0..n$ | $np$ | $np(1-p)$ | `binom(n, p)` |
| $\text{Geom}(p)$ | trials until first success | $1, 2, \dots$ | $1/p$ | $(1-p)/p^2$ | `geom(p)` |
| $\text{Pois}(\lambda)$ | count of rare events | $0, 1, \dots$ | $\lambda$ | $\lambda$ | `poisson(lam)` |
| $\text{Unif}(a, b)$ | "any value equally likely" | $[a, b]$ | $(a+b)/2$ | $(b-a)^2/12$ | `uniform(a, b - a)` |
| $\text{Expo}(\lambda)$ | waiting time | $[0, \infty)$ | $1/\lambda$ | $1/\lambda^2$ | `expon(scale=1/lam)` |
| $\mathcal{N}(\mu, \sigma^2)$ | sums of many small effects | $\mathbb{R}$ | $\mu$ | $\sigma^2$ | `norm(mu, sigma)` |

Note the SciPy uniform: `uniform(loc, scale)` covers $[\text{loc}, \text{loc} + \text{scale}]$.

:::warning Common mistakes
1. **Wrong parameterisation.** Rate versus scale for the exponential, SD versus variance for the
   normal, trials versus failures for the geometric. Print `.mean()` of a SciPy object to check
   that it is the distribution you meant.
2. **Binomial without independence or constant $p$.** Drawing cards without replacement is not
   binomial (that is the **hypergeometric** distribution, `stats.hypergeom`). Users who are
   friends are not independent trials.
3. **Poisson for events that are not rare or not independent.** Requests that arrive in bursts
   have variance much larger than their mean (**overdispersion**); a Poisson model would
   badly underestimate the overload probability.
4. **pmf versus cdf versus sf.** "At most 6" is `cdf(6)`; "more than 6" is `sf(6)`; "at least 6" is
   `sf(5)` for an integer variable. Off-by-one errors here are very common.
5. **Assuming normality by default.** Counts, waiting times and incomes are often skewed. Plot a
   histogram before you reach for $\mathcal{N}$.
:::

:::quiz Quick check
- q: "A multiple-choice test has 10 questions with 4 options each. A student guesses every answer. What is the expected score and its variance?"
  options: ['mean 2.5, variance 1.875', 'mean 2.5, variance 2.5', 'mean 4, variance 2.4', 'mean 2.5, variance 0.1875']
  answer: A
  solution: |
    1. The score is $\text{Bin}(10, 1/4)$: 10 independent trials, each correct with probability 0.25.
    2. Mean $np = 2.5$; variance $np(1-p) = 10 \times 0.25 \times 0.75 = 1.875$.
    3. So **A**. B uses the Poisson rule "variance = mean", which does not apply; D forgets to multiply by $n$.
- q: "Calls arrive at a help desk as a Poisson process with 2 calls per hour on average. What is the probability of no calls in an hour?"
  options: ['$e^{-2} \approx 0.135$', '$0$', '$1/2$', '$2e^{-2} \approx 0.271$']
  answer: A
  solution: |
    1. The count in one hour is $\text{Pois}(2)$.
    2. $P(X = 0) = e^{-2} 2^0 / 0! = e^{-2} \approx 0.135$, answer **A**.
    3. D is $P(X = 1)$. Equivalently, the waiting time to the first call is $\text{Expo}(2)$ and $P(T > 1) = e^{-2}$.
- q: 'Which SciPy calls give $P(X > 150)$ for $X \sim \mathcal{N}(120, 15^2)$? Select all that apply.'
  type: multi
  options: ['`stats.norm(120, 15).sf(150)`', '`1 - stats.norm.cdf(2)`', '`stats.norm(120, 225).sf(150)`', '`stats.norm.pdf(150, 120, 15)`']
  answer: [A, B]
  solution: |
    1. A: `norm(loc, scale)` takes the SD 15, and `sf` is $1 - F$. Correct.
    2. B: standardising, $z = (150 - 120)/15 = 2$, so $1 - \Phi(2)$ is correct.
    3. C passes the variance 225 as the scale, so it is a much wider normal: wrong.
    4. D is a density value, not a probability.
- q: "A light bulb's lifetime is exponential with mean 1000 hours. It has already worked for 500 hours. What is the probability that it works at least 1000 more hours?"
  options: ['$e^{-1} \approx 0.368$', '$e^{-1.5} \approx 0.223$', '$e^{-0.5} \approx 0.607$', '$0.5$']
  answer: A
  solution: |
    1. The rate is $\lambda = 1/1000$ per hour.
    2. By memorylessness, $P(T > 1500 \mid T > 500) = P(T > 1000) = e^{-1000/1000} = e^{-1}$.
    3. So **A**. B ignores the condition and computes $P(T > 1500)$.
:::

## Exercises

:::exercise [easy] The binomial PMF by hand
Write `binom_pmf(k, n, p)` from the formula, using `math.comb`, returning 0 for `k` outside
`0..n`.

```python starter
from math import comb

def binom_pmf(k, n, p):
    pass
```

```python tests
from scipy import stats
for n, p in [(10, 0.3), (20, 0.05), (7, 0.5)]:
    for k in range(n + 1):
        assert abs(binom_pmf(k, n, p) - stats.binom.pmf(k, n, p)) < 1e-12, (k, n, p)
assert binom_pmf(-1, 5, 0.5) == 0 and binom_pmf(6, 5, 0.5) == 0
assert abs(sum(binom_pmf(k, 12, 0.37) for k in range(13)) - 1) < 1e-12
```

:::solution
```python
from math import comb

def binom_pmf(k, n, p):
    if k < 0 or k > n:
        return 0
    return comb(n, k) * p**k * (1 - p) ** (n - k)
```
$\binom{n}{k}$ counts the arrangements of $k$ successes among $n$ trials and $p^k(1-p)^{n-k}$ is the
probability of each. The probabilities add to 1 by the binomial theorem:
$\sum_k \binom{n}{k}p^k(1-p)^{n-k} = (p + 1 - p)^n = 1$.
:::
:::

:::exercise [easy] At least k events
Write `p_at_least(k, lam)` returning $P(X \ge k)$ for $X \sim \text{Pois}(\lambda)$. Use SciPy, and be
careful with the off-by-one.

```python starter
from scipy import stats

def p_at_least(k, lam):
    pass
```

```python tests
assert abs(p_at_least(7, 3) - 0.033508535308841216) < 1e-12, "P(X >= 7) = P(X > 6)"
assert p_at_least(0, 5) == 1
assert abs(p_at_least(1, 2) - (1 - 0.1353352832366127)) < 1e-12
```

:::solution
```python
from scipy import stats

def p_at_least(k, lam):
    return stats.poisson.sf(k - 1, lam)
```
For an integer variable, $X \ge k$ is the same event as $X > k - 1$, and `sf(x)` is $P(X > x)$.
`1 - stats.poisson.cdf(k - 1, lam)` is equivalent but loses accuracy for tiny tail probabilities,
because subtracting from 1 cancels digits; `sf` computes the tail directly.
:::
:::

:::exercise [medium] Your own exponential sampler
Write `sample_exp(lam, size, rng)` that returns a NumPy array of `size` exponential samples with rate
`lam`, using inverse transform sampling on `rng.random(size)` (do not call `rng.exponential`).

```python starter
import numpy as np

def sample_exp(lam, size, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
x = sample_exp(2.0, 200_000, rng)
assert x.shape == (200_000,) and (x >= 0).all()
assert abs(x.mean() - 0.5) < 0.01, "mean should be 1/lambda"
assert abs(x.var() - 0.25) < 0.01, "variance should be 1/lambda^2"
assert abs((x > 1).mean() - np.exp(-2)) < 0.005, "tail P(T > 1) = e^-2"
```

:::hint
Solve $u = 1 - e^{-\lambda t}$ for $t$.
:::

:::solution
```python
import numpy as np

def sample_exp(lam, size, rng):
    u = rng.random(size)
    return -np.log(1 - u) / lam
```
$t = -\ln(1-u)/\lambda$. Since $1 - U$ is also uniform on $(0, 1)$, `-np.log(u) / lam` works too.
`rng.random` returns values in $[0, 1)$, so `1 - u` is never 0 and the logarithm is always finite;
`-np.log(u)` could in principle hit $\log 0$.
:::
:::

:::exercise [medium] Percentiles of latency
Write `latency_report(mu, sigma, threshold)` returning a tuple
`(fraction_slower_than_threshold, p99)` for normally distributed latency with mean `mu` and SD
`sigma`.

```python starter
from scipy import stats

def latency_report(mu, sigma, threshold):
    pass
```

```python tests
frac, p99 = latency_report(120, 15, 150)
assert abs(frac - 0.022750131948179195) < 1e-12
assert abs(p99 - 154.8952181106126) < 1e-9
frac0, _ = latency_report(100, 10, 100)
assert abs(frac0 - 0.5) < 1e-12, "half the calls are slower than the mean"
```

:::solution
```python
from scipy import stats

def latency_report(mu, sigma, threshold):
    L = stats.norm(loc=mu, scale=sigma)
    return L.sf(threshold), L.ppf(0.99)
```
`sf` gives the upper tail and `ppf` inverts the CDF. Because of standardisation, the answers depend
only on the z-score: $(150 - 120)/15 = 2$ gives 2.3% for any normal, and the 99th percentile is
always $\mu + 2.326\sigma$.
:::
:::

:::exercise [hard] When is Poisson good enough?
Write `poisson_error(n, p)`, the largest absolute difference between the PMFs of $\text{Bin}(n, p)$
and $\text{Pois}(np)$ over $k = 0, \dots, n$. Then write `good_enough(n, p, tol)` returning `True`
when that error is below `tol`.

```python starter
import numpy as np
from scipy import stats

def poisson_error(n, p):
    pass

def good_enough(n, p, tol=0.005):
    pass
```

```python tests
assert abs(poisson_error(1000, 0.003) - 0.00033676448447733653) < 1e-10
assert good_enough(1000, 0.003)
assert not good_enough(20, 0.3), "p = 0.3 is not small"
assert poisson_error(500, 0.002) < poisson_error(50, 0.02) < poisson_error(10, 0.1), \
    "with np = 1 fixed, the error shrinks as n grows and p shrinks"
```

:::hint
`stats.binom.pmf` and `stats.poisson.pmf` both accept a whole NumPy array of `k` values.
:::

:::solution
```python
import numpy as np
from scipy import stats

def poisson_error(n, p):
    k = np.arange(n + 1)
    return float(np.max(np.abs(stats.binom.pmf(k, n, p) - stats.poisson.pmf(k, n * p))))

def good_enough(n, p, tol=0.005):
    return poisson_error(n, p) < tol
```
A classical result (Le Cam's inequality) bounds the total difference between the two
distributions by $np^2$, so the approximation is good when $p$ is small, whatever $n$ is. With
$np = 1$ fixed, $np^2 = p$, which is why the error falls as $p$ falls in the last test.
:::
:::

:::exercise [hard] Sums of independent Poissons
If $X \sim \text{Pois}(\lambda_1)$ and $Y \sim \text{Pois}(\lambda_2)$ are independent, the PMF of $X + Y$
is the **convolution** $P(X + Y = s) = \sum_{k=0}^{s} P(X = k)P(Y = s - k)$. Write
`pmf_of_sum(p1, p2)` that convolves two PMF arrays (index = value), and use it to check numerically
that $X + Y \sim \text{Pois}(\lambda_1 + \lambda_2)$.

```python starter
import numpy as np
from scipy import stats

def pmf_of_sum(p1, p2):
    pass
```

```python tests
import numpy as np
from scipy import stats
k = np.arange(60)
s = pmf_of_sum(stats.poisson.pmf(k, 2.0), stats.poisson.pmf(k, 3.5))
assert len(s) == 119
assert np.allclose(s[:60], stats.poisson.pmf(k, 5.5), atol=1e-12), "sum should be Pois(5.5)"
die = np.array([0] + [1 / 6] * 6)
two = pmf_of_sum(die, die)
assert abs(two[7] - 1 / 6) < 1e-12 and abs(two[2] - 1 / 36) < 1e-12, "two dice"
```

:::hint
`np.convolve(a, b)` computes exactly $\sum_k a_k b_{s-k}$ for every $s$, returning an array of
length `len(a) + len(b) - 1`. You can also write the double loop yourself.
:::

:::solution
```python
import numpy as np

def pmf_of_sum(p1, p2):
    out = np.zeros(len(p1) + len(p2) - 1)
    for i, a in enumerate(p1):
        for j, b in enumerate(p2):
            out[i + j] += a * b          # X = i and Y = j give X + Y = i + j
    return out
```
The double loop is the law of total probability over the value of $X$, with independence giving
the products; `np.convolve(p1, p2)` does the same faster. Algebraically,
$\sum_k e^{-\lambda_1}\frac{\lambda_1^k}{k!} e^{-\lambda_2}\frac{\lambda_2^{s-k}}{(s-k)!} = e^{-(\lambda_1+\lambda_2)}\frac{(\lambda_1+\lambda_2)^s}{s!}$
by the binomial theorem. This makes sense: merging two independent request streams gives a
stream whose rate is the sum. We only compare the first 60 entries, because values near 119 are
missing contributions from the truncated tails.
:::
:::

:::summary
- **Bernoulli** and **binomial** model yes/no trials and their success counts: $\text{Bin}(n, p)$ has mean $np$ and variance $np(1-p)$, derived from indicators.
- **Geometric**: trials until the first success, mean $1/p$, memoryless. **Poisson**: counts of rare independent events at rate $\lambda$, with mean = variance = $\lambda$; it approximates $\text{Bin}(n, p)$ when $p$ is small.
- **Uniform**, **exponential** (waiting times in a Poisson process, mean $1/\lambda$, memoryless) and **normal** $\mathcal{N}(\mu, \sigma^2)$ are the key continuous distributions.
- **Standardise** normals with $z = (x - \mu)/\sigma$; remember 68-95-99.7 and 1.96.
- `scipy.stats` objects provide `pmf`/`pdf`, `cdf`, `sf`, `ppf` and `rvs`; check the parameter conventions (scale versus rate, SD versus variance).
- **Inverse transform sampling** $X = F^{-1}(U)$ turns uniform random numbers into samples from any distribution with an invertible CDF.
:::
