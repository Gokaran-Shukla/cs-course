---
title: "Limit theorems"
minutes: 90
objectives:
  - "Compute the mean and standard error of a sample mean, and explain why the error shrinks like one over the square root of n"
  - "Bound tail probabilities with the Markov and Chebyshev inequalities"
  - "State the law of large numbers and use it to justify Monte Carlo estimates"
  - "State the central limit theorem and use the normal approximation, with a continuity correction for counts"
  - "Put an error bar on a simulation result and choose how many trials a simulation needs"
---

Flip a fair coin 10,000 times. Will the fraction of heads land between 49% and 51%? Nobody can
predict a single flip, yet the answer to this question is almost certain: about 95.6% of the time
it will. In lesson 1 you ran a birthday simulation with 20,000 trials and saw it land within about
0.003 of the exact answer; in lesson 3 you read that the average of many dice rolls is "very close"
to 3.5. This lesson makes "very close" precise. Two theorems do the work. The **law of large
numbers** says that averages settle down to the mean. The **central limit theorem** says *how*
they scatter around it on the way: like a normal distribution, whatever the individual values
look like. Together they explain why polls of 1,000 people work, why simulations need a million
trials to get three decimal places, and why the bell curve is everywhere.

## The sample mean and its standard error

Let $X_1, X_2, \dots, X_n$ be **independent and identically distributed** (**i.i.d.**) random
variables: independent repetitions of the same experiment, each with mean $\mu$ and variance
$\sigma^2$. Their **sample mean** is

$$
\bar{X}_n = \frac{X_1 + X_2 + \dots + X_n}{n}.
$$

The sample mean is itself a random variable: repeat the whole experiment and you get a different
$\bar{X}_n$. Lesson 3 gave you everything you need to find its mean and variance. By linearity of
expectation,

$$
E[\bar{X}_n] = \frac{1}{n}\,(\mu + \dots + \mu) = \mu,
$$

and since the $X_i$ are independent their variances add, so

$$
\operatorname{Var}(\bar{X}_n) = \frac{1}{n^2}\,(\sigma^2 + \dots + \sigma^2) = \frac{\sigma^2}{n}, \qquad \operatorname{SD}(\bar{X}_n) = \frac{\sigma}{\sqrt{n}}.
$$

The standard deviation of an estimate such as $\bar{X}_n$ has its own name, the **standard
error** (SE). The formula $\sigma/\sqrt{n}$ is the single most important fact in this lesson. It
says that averaging reduces scatter, but slowly: to halve the error you need **four** times as many
observations, and to gain one more decimal digit (a factor of 10) you need **100** times as many.

```python run
import numpy as np

rng = np.random.default_rng(1)
sigma = np.sqrt(35 / 12)                    # SD of one die roll (lesson 3)
for n in [1, 10, 100, 1000]:
    rolls = rng.integers(1, 7, size=(20_000, n))  # 20,000 experiments of n rolls each
    means = rolls.mean(axis=1)
    print(f"n = {n:4d}: average of the means {means.mean():.4f}, "
          f"SD of the means {means.std():.4f}, sigma/sqrt(n) = {sigma / np.sqrt(n):.4f}")
```

Each row repeats "roll $n$ dice and average them" 20,000 times. The averages are always centred
on 3.5, and their spread matches $\sigma/\sqrt{n}$: multiplying $n$ by 100 divides the spread by 10.

## Markov and Chebyshev: bounds that always hold

Before the big theorems, two inequalities that need almost no assumptions. They are often loose,
but they are guaranteed, and they are the tools that prove the law of large numbers.

:::theorem Markov's inequality
If $X \ge 0$ and $a > 0$, then $P(X \ge a) \le \dfrac{E[X]}{a}$.
:::

:::proof
Let $I$ be the indicator of $\{X \ge a\}$. Whatever the outcome, $aI \le X$: if $X \ge a$ then
$aI = a \le X$, and otherwise $aI = 0 \le X$. Taking expectations, $a\,P(X \ge a) = E[aI] \le E[X]$.
:::

So if requests take 50 ms on average, at most $50/500 = 10\%$ of them can take 500 ms or more, with
no knowledge of the distribution at all. Applying Markov's inequality to the non-negative variable
$(X - \mu)^2$ gives a bound on deviations from the mean:

:::theorem Chebyshev's inequality
If $X$ has mean $\mu$ and finite variance $\sigma^2$, then for any $k > 0$,
$P(|X - \mu| \ge k\sigma) \le \dfrac{1}{k^2}$.
:::

:::proof
$|X - \mu| \ge k\sigma$ is the same event as $(X - \mu)^2 \ge k^2\sigma^2$. By Markov,
its probability is at most $E[(X-\mu)^2]/(k^2\sigma^2) = \sigma^2/(k^2\sigma^2) = 1/k^2$.
:::

Any distribution with a variance puts at most $1/4$ of its probability 2 SDs or more from the mean,
and at most $1/9$ 3 SDs or more away. For the normal the true figures are 4.6% and 0.27%, so
Chebyshev is far from tight there; but it holds for every distribution, including ones you know
nothing about except their mean and variance.

```python run
from scipy import stats

print(" k   Chebyshev   normal   exponential(1)  uniform(0,1)")
for k in [1.5, 2, 3]:
    normal = 2 * stats.norm.sf(k)
    # Expo(1) has mean 1, SD 1; |X - 1| >= k means X >= 1 + k (X >= 1 - k is impossible for k >= 1)
    expo = stats.expon.sf(1 + k)
    # Unif(0,1) has SD 0.2887; |U - 0.5| >= k*sd has probability 1 - 2*k*sd (0 once k*sd >= 0.5)
    sd = (1 / 12) ** 0.5
    unif = max(0.0, 1 - 2 * k * sd)
    print(f"{k:3}   {1 / k**2:8.4f}   {normal:.4f}     {expo:.4f}        {unif:.4f}")
```

## The law of large numbers

Chebyshev applied to the sample mean, which has SD $\sigma/\sqrt{n}$, gives for any tolerance
$\varepsilon > 0$:

$$
P\big(|\bar{X}_n - \mu| \ge \varepsilon\big) \le \frac{\operatorname{Var}(\bar{X}_n)}{\varepsilon^2} = \frac{\sigma^2}{n\varepsilon^2} \;\longrightarrow\; 0 \quad \text{as } n \to \infty.
$$

This is the **weak law of large numbers**: for any tolerance, however small, the probability that
the sample mean misses $\mu$ by more than that tolerance goes to zero as $n$ grows. (The **strong
law**, which is harder to prove, says that with probability 1 the sequence $\bar{X}_1, \bar{X}_2, \dots$
actually converges to $\mu$.)

The law of large numbers is what makes probability useful in practice. It is why a casino that
takes a 2.7% edge on each roulette bet is certain to profit over millions of bets, why an insurer
can price policies, and why the **Monte Carlo method** works: to estimate any probability $p$,
simulate $m$ independent trials and use the fraction of successes, which is the sample mean of
indicators with mean $p$. To estimate an integral $\int_0^1 g(x)\,dx = E[g(U)]$ for
$U \sim \text{Unif}(0, 1)$, average $g$ at random points.

```python run
import numpy as np

rng = np.random.default_rng(3)
m = 1_000_000
x, y = rng.random(m), rng.random(m)
inside = (x**2 + y**2 <= 1)                 # indicator: point lands in the quarter circle
running = np.cumsum(inside) / np.arange(1, m + 1)
for k in [100, 10_000, 1_000_000]:
    est = 4 * running[k - 1]
    print(f"after {k:>9,} points: pi is about {est:.5f}  (error {abs(est - np.pi):.5f})")
```

The fraction of points inside the quarter circle estimates its area $\pi/4$. Each hundredfold
increase in the number of points makes the error about ten times smaller; the next sections explain
that factor of ten.

:::warning What the law does not say
The law of large numbers is about **averages**, not about individual outcomes or totals. After
ten heads in a row a fair coin is still 50:50 on the next flip: the excess of ten heads is not
"corrected" by future tails, it is **diluted** by them. In fact the *count* of heads minus $n/2$
typically grows like $\sqrt{n}$; only the *fraction* converges. And the law needs a finite mean.
The **Cauchy distribution** (the ratio of two independent standard normals) has no mean, and the
average of $n$ Cauchy variables has exactly the same distribution as a single one: averaging does
not help at all.
:::

```python run
import numpy as np

rng = np.random.default_rng(3)
for name, sample in [("normal", rng.standard_normal(1_000_000)),
                     ("Cauchy", rng.standard_cauchy(1_000_000))]:
    running = np.cumsum(sample) / np.arange(1, 1_000_001)
    print(name.ljust(7), " ".join(f"{running[k - 1]:9.4f}" for k in [10**3, 10**4, 10**5, 10**6]))
```

The normal running means close in on 0; the Cauchy ones keep jumping whenever a huge value
arrives. Heavy-tailed data (file sizes, network delays, wealth) can behave like this in practice.

## The central limit theorem

The law of large numbers says $\bar{X}_n - \mu$ shrinks to 0. Magnify it by $\sqrt{n}$, the rate at
which it shrinks, and a universal shape appears.

:::theorem Central limit theorem (CLT)
Let $X_1, X_2, \dots$ be i.i.d. with mean $\mu$ and finite variance $\sigma^2 > 0$. Then the
standardised sample mean

$$
Z_n = \frac{\bar{X}_n - \mu}{\sigma/\sqrt{n}} = \frac{(X_1 + \dots + X_n) - n\mu}{\sigma\sqrt{n}}
$$

satisfies $P(Z_n \le z) \to \Phi(z)$ for every $z$, where $\Phi$ is the standard normal CDF.
:::

In words: **the sum or average of many independent pieces is approximately normal**, whatever
the distribution of the pieces, as long as it has a finite variance. For practical use, for large
$n$,

$$
\bar{X}_n \approx \mathcal{N}\!\left(\mu, \frac{\sigma^2}{n}\right), \qquad X_1 + \dots + X_n \approx \mathcal{N}(n\mu, n\sigma^2).
$$

This is why heights, measurement errors and test scores look normal: each is the sum of many
small, roughly independent effects. The proof uses moment generating functions or characteristic
functions and is in Blitzstein and Hwang, chapter 10; here you will check the theorem by
simulation, which is also what the module project asks you to do in depth.

The exponential distribution is strongly skewed: most values are small and a few are large. Watch
what averaging does to it.

```python run
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt

rng = np.random.default_rng(42)
reps = 20_000
fig, axes = plt.subplots(1, 4, figsize=(13, 3))
z = np.linspace(-4, 4, 200)
for ax, n in zip(axes, [1, 2, 10, 50]):
    means = rng.exponential(1.0, size=(reps, n)).mean(axis=1)   # mu = sigma = 1
    zn = (means - 1.0) / (1.0 / np.sqrt(n))                      # standardise
    ax.hist(zn, bins=60, range=(-4, 4), density=True, alpha=0.6)
    ax.plot(z, stats.norm.pdf(z), "k")
    ax.set_title(f"n = {n}")
    print(f"n = {n:2d}: P(Z_n > 1.645) = {(zn > 1.645).mean():.4f} (normal: 0.0500), "
          f"skewness {stats.skew(zn):.2f}")
plt.tight_layout()
plt.show()
```

At $n = 1$ the histogram is the lopsided exponential; by $n = 50$ it is close to the bell curve.
The skewness (exactly $2/\sqrt{n}$ for averages of exponentials) shrinks slowly, so the tails are
the last part to look normal. For a symmetric distribution, such as a die roll, the approximation
is already good at $n = 5$ or so.

:::example A fair coin, three ways
**Problem.** A fair coin is flipped 10,000 times. Find a guaranteed lower bound and an
approximation for the probability that the proportion of heads $\hat{p}$ lies between 0.49 and
0.51, and compare them with the exact answer.

**Plan.** The number of heads $X$ is $\text{Bin}(10000, 0.5)$, a sum of indicators with $\mu = 0.5$
and $\sigma = 0.5$. So $\hat{p} = X/10000$ has mean 0.5 and SE $0.5/\sqrt{10000} = 0.005$. Use
Chebyshev for the bound, the CLT for the approximation and the binomial CDF for the exact value.

**Solution.**

1. The tolerance 0.01 is $k = 0.01/0.005 = 2$ standard errors.
2. Chebyshev: $P(|\hat{p} - 0.5| \ge 0.01) \le 1/2^2 = 0.25$, so the probability is **at least 0.75**.
3. CLT: $\hat{p}$ is approximately normal, so $P(|Z| < 2) = \Phi(2) - \Phi(-2) \approx 0.9545$.
4. Exactly: $P(4900 \le X \le 5100) = F(5100) - F(4899) \approx 0.9556$.

```python run
from scipy import stats

n, p = 10_000, 0.5
se = (p * (1 - p) / n) ** 0.5
k = 0.01 / se
print("SE =", se, " k =", k)
print("Chebyshev lower bound:", 1 - 1 / k**2)
print("CLT approximation:    ", round(stats.norm.cdf(k) - stats.norm.cdf(-k), 4))
print("exact binomial:       ", round(stats.binom.cdf(5100, n, p) - stats.binom.cdf(4899, n, p), 4))
```

**Check.** The CLT is within 0.001 of the truth; Chebyshev is correct but very cautious. The
small gap between 0.9545 and 0.9556 comes from approximating a discrete count by a continuous
curve, which the next section fixes.
:::

## Using the normal approximation well

**The normal approximation to the binomial.** Since $\text{Bin}(n, p)$ is a sum of $n$ Bernoulli
indicators, the CLT gives $\text{Bin}(n, p) \approx \mathcal{N}(np, np(1-p))$. A common rule of thumb
is to trust it when $np \ge 10$ and $n(1-p) \ge 10$; otherwise the distribution is too skewed (and
the Poisson approximation of lesson 4 may be better).

**The continuity correction.** A count takes whole-number values, but the normal curve spreads
probability over every real number. The value $k$ "owns" the interval $[k - \tfrac12, k + \tfrac12]$,
so approximate

$$
P(X \le k) \approx \Phi\!\left(\frac{k + 0.5 - np}{\sqrt{np(1-p)}}\right), \qquad
P(X \ge k) \approx 1 - \Phi\!\left(\frac{k - 0.5 - np}{\sqrt{np(1-p)}}\right).
$$

For 100 flips of a fair coin, the exact $P(X \ge 60) = 0.0284$; the normal approximation gives
$1 - \Phi(2) = 0.0228$ without the correction and $1 - \Phi(1.9) = 0.0287$ with it. For $n$ in the
thousands the correction barely matters; for $n$ around 100 it matters a lot.

:::example How long will the batch job take?
**Problem.** A batch job runs 400 independent tasks one after another. Each task's run time is
exponential with mean 2 seconds (so its SD is also 2 s). What is the probability that the job
takes more than 850 seconds? What run time will the job stay under 99% of the time?

**Plan.** The total $T = X_1 + \dots + X_{400}$ has mean $400 \times 2 = 800$ s and variance
$400 \times 2^2 = 1600$, so SD 40 s. By the CLT, $T \approx \mathcal{N}(800, 40^2)$. As a check, a sum
of independent exponentials has a known exact distribution, the **gamma distribution**
(`stats.gamma(400, scale=2)`).

**Solution.**

1. $z = (850 - 800)/40 = 1.25$, so $P(T > 850) \approx 1 - \Phi(1.25) \approx 0.106$.
2. The 99th percentile is approximately $800 + 2.326 \times 40 \approx 893$ s.

```python run
import numpy as np
from scipy import stats

T_clt = stats.norm(800, 40)
T_exact = stats.gamma(400, scale=2)
print("P(T > 850):  CLT", round(T_clt.sf(850), 4), "  exact", round(T_exact.sf(850), 4))
print("99th pct:    CLT", round(T_clt.ppf(0.99), 1), "  exact", round(T_exact.ppf(0.99), 1))

rng = np.random.default_rng(5)
sims = rng.exponential(2.0, size=(20_000, 400)).sum(axis=1)
print("simulated P(T > 850):", (sims > 850).mean())
```

**Check.** The CLT gives 0.106 against an exact 0.107, and 893 s against 896 s. Each task is very
skewed, but with 400 of them the total is nearly normal. The CLT is slightly low in the upper
tail, because some of the exponential's right skew survives: the skewness of the total is
$2/\sqrt{400} = 0.1$, small but not zero. For an SLA (a promised service level), you would want
the exact or simulated figure.
:::

## Error bars for simulations

Now you can keep lesson 1's promise. A Monte Carlo estimate of a probability $p$ from $m$ trials
is $\hat{p} = (\text{hits})/m$, a sample mean of indicators with $\sigma = \sqrt{p(1-p)}$. So its
standard error is

$$
\operatorname{SE}(\hat{p}) = \sqrt{\frac{p(1-p)}{m}} \approx \sqrt{\frac{\hat{p}(1-\hat{p})}{m}},
$$

and by the CLT the estimate lies within $1.96$ standard errors of the truth about 95% of the time.
For the birthday problem with 20,000 trials, $\sqrt{0.5073 \times 0.4927 / 20000} \approx 0.0035$:
exactly the "typical error" quoted in lesson 1. Always report a simulation as
**estimate ± 1.96 SE**; lesson 6 explains that this is a 95% **confidence interval**.

Turning the formula round tells you how many trials to run. To get within a margin $e$ with 95%
confidence you need $1.96\sqrt{p(1-p)/m} \le e$, that is

$$
m \ge \left(\frac{1.96\sqrt{p(1-p)}}{e}\right)^2 .
$$

Since $p(1-p) \le 1/4$, the worst case $p = 0.5$ gives $m \ge (0.98/e)^2$: about 9,604 trials for a
margin of 0.01 and 960,400 for 0.001.

:::example Planning a simulation
**Problem.** You want to estimate the probability that a randomised algorithm fails, and you
believe it is around 0.1. How many trials give a 95% margin of error of 0.002? After running them,
how do you report the result?

**Plan.** Use $m \ge (1.96\sqrt{p(1-p)}/e)^2$ with the guess $p = 0.1$, then simulate and attach
$\pm 1.96\,\text{SE}$. Here we pretend the algorithm fails with probability exactly 0.1 so we can check.

**Solution.**

1. $\sqrt{0.1 \times 0.9} = 0.3$, so $m \ge (1.96 \times 0.3 / 0.002)^2 = 294^2 = 86{,}436$.
2. Run 86,436 trials, count the failures and report $\hat{p} \pm 1.96\sqrt{\hat{p}(1-\hat{p})/m}$.

```python run
import math
import numpy as np

e, p_guess = 0.002, 0.1
m = math.ceil((1.96 * math.sqrt(p_guess * (1 - p_guess)) / e) ** 2 - 1e-9)  # guard against rounding
print("trials needed:", m)

rng = np.random.default_rng(2024)
fails = rng.random(m) < 0.1                 # stand-in for running the algorithm m times
p_hat = fails.mean()
se = math.sqrt(p_hat * (1 - p_hat) / m)
print(f"estimate {p_hat:.4f} +/- {1.96 * se:.4f}")

# How often does the interval contain the truth? Repeat the whole study 2,000 times.
hits = rng.binomial(m, 0.1, size=2000) / m
half = 1.96 * np.sqrt(hits * (1 - hits) / m)
print("fraction of studies whose interval covers 0.1:", np.mean(np.abs(hits - 0.1) <= half))
```

The `- 1e-9` matters: in floating point the formula gives 86436.00000000003, and `ceil` alone
would round that up to 86,437.

**Check.** The margin printed is about 0.002, as planned, and about 95% of repeated studies
produce an interval containing the true 0.1. If the guess for $p$ is wrong you can recompute the
margin from $\hat{p}$ after the run; using $p = 0.5$ when you have no idea is always safe.
:::

:::warning Common mistakes
1. **Dividing by $n$ instead of $\sqrt{n}$.** The SE of a mean is $\sigma/\sqrt{n}$, not $\sigma/n$.
   Ten times more data gives about three times ($\sqrt{10}$) more precision, not ten.
2. **Thinking the CLT is about the data.** The CLT says the *average* (or sum) is approximately
   normal. The individual observations keep whatever distribution they have: 10,000 exponential
   waiting times still form an exponential histogram.
3. **Applying it with too small an $n$, or in the far tail.** "$n \ge 30$" is a folk rule, not a
   theorem. Skewed data need more; probabilities like $10^{-6}$ in the tail are badly approximated
   even for large $n$. Check by simulation.
4. **Forgetting the assumptions.** The CLT needs independence (or weak dependence) and a finite
   variance. Correlated measurements (users in the same household, consecutive server loads) have a
   larger SE than $\sigma/\sqrt{n}$; heavy-tailed data may have no finite variance at all.
5. **The gambler's fallacy.** The law of large numbers does not make outcomes "balance out"; it
   works by dilution.
6. **Off-by-one in the continuity correction.** $P(X \ge k)$ uses $k - 0.5$, and $P(X > k)$ uses
   $k + 0.5$. Draw the bars of the histogram if unsure.
:::

:::quiz Quick check
- q: "A measurement has SD 8. How many independent measurements must you average to get a standard error of 1?"
  options: ['8', '64', '16', '4']
  answer: B
  solution: |
    1. The SE of a mean of $n$ measurements is $\sigma/\sqrt{n} = 8/\sqrt{n}$.
    2. Setting $8/\sqrt{n} = 1$ gives $\sqrt{n} = 8$, so $n = 64$: answer **B**.
    3. A confuses $\sigma/n$ with $\sigma/\sqrt{n}$. C and D come from other wrong formulas.
- q: "A random variable has mean 10 and SD 2. What does Chebyshev's inequality guarantee about $P(6 < X < 14)$?"
  options: ['It is at least 0.75', 'It is at least 0.95', 'It equals 0.954', 'It is at most 0.25']
  answer: A
  solution: |
    1. 6 and 14 are $k = 2$ SDs from the mean.
    2. Chebyshev: $P(|X - 10| \ge 4) \le 1/4$, so $P(6 < X < 14) \ge 3/4$: answer **A**.
    3. C is the value for a normal distribution, which we do not know $X$ has. D bounds the wrong event.
- q: 'Which statements about the central limit theorem are true? Select all that apply.'
  type: multi
  options: ['The average of many i.i.d. values with finite variance is approximately normal', 'A large sample from any distribution has a histogram that looks normal', 'It explains why the sum of 400 exponential task times is approximately normal', 'It applies to averages of Cauchy variables']
  answer: [A, C]
  solution: |
    1. A is the theorem.
    2. B is false: the CLT is about the distribution of the average, not of the data. A large exponential sample still has an exponential histogram.
    3. C is a direct application: a sum of i.i.d. pieces with finite variance.
    4. D is false: the Cauchy distribution has no mean or variance, and its averages are again Cauchy.
- q: "A simulation of 2,500 trials gives 500 successes. What is the approximate 95% margin of error of the estimate 0.2?"
  options: ['0.0157', '0.008', '0.0004', '0.04']
  answer: A
  solution: |
    1. SE $= \sqrt{0.2 \times 0.8 / 2500} = \sqrt{0.000064} = 0.008$.
    2. The 95% margin is $1.96 \times 0.008 \approx 0.0157$: answer **A**.
    3. B is the SE itself, without the 1.96. C forgets the square root. D is a rough upper guess, twice too big.
:::

## Exercises

:::exercise [easy] Two guaranteed bounds
Write `markov_bound(mean, a)` returning Markov's upper bound on $P(X \ge a)$ for a non-negative
$X$, and `chebyshev_bound(k)` returning Chebyshev's upper bound on $P(|X - \mu| \ge k\sigma)$.
A probability can never exceed 1, so cap both bounds at 1.

```python starter
def markov_bound(mean, a):
    pass

def chebyshev_bound(k):
    pass
```

```python tests
assert abs(markov_bound(50, 500) - 0.1) < 1e-12, "mean 50, threshold 500"
assert markov_bound(50, 20) == 1, "a bound above 1 is capped at 1"
assert abs(chebyshev_bound(2) - 0.25) < 1e-12
assert abs(chebyshev_bound(3) - 1 / 9) < 1e-12
assert chebyshev_bound(0.5) == 1, "a bound above 1 is capped at 1"
```

:::solution
```python
def markov_bound(mean, a):
    return min(1, mean / a)

def chebyshev_bound(k):
    return min(1, 1 / k**2)
```
Both formulas come straight from the theorems. For small thresholds they exceed 1, which is a
true but useless statement, so we cap them: a probability is always at most 1. Notice how
little they need: Markov only the mean, Chebyshev only the variance.
:::
:::

:::exercise [easy] Report a simulation properly
Write `mc_report(hits, m)` that returns a tuple `(p_hat, margin)`, where `p_hat` is the fraction
of successes and `margin` is the 95% margin of error $1.96\sqrt{\hat{p}(1-\hat{p})/m}$.

```python starter
import math

def mc_report(hits, m):
    pass
```

```python tests
p, e = mc_report(500, 2500)
assert abs(p - 0.2) < 1e-12 and abs(e - 0.01568) < 1e-9
p, e = mc_report(10146, 20000)
assert abs(e - 1.96 * math.sqrt(0.5073 * 0.4927 / 20000)) < 1e-12, "birthday simulation"
p, e = mc_report(0, 100)
assert p == 0 and e == 0
```

:::solution
```python
import math

def mc_report(hits, m):
    p_hat = hits / m
    return p_hat, 1.96 * math.sqrt(p_hat * (1 - p_hat) / m)
```
The estimate is the sample mean of $m$ indicators, so its SE is $\sqrt{p(1-p)/m}$ and the CLT
puts it within 1.96 SEs of the truth 95% of the time. Note the last test: with 0 hits the formula
gives a margin of 0, which is clearly too optimistic. Lesson 6 shows a better interval (Wilson's)
for estimates near 0 or 1.
:::
:::

:::exercise [medium] Normal approximation to the binomial
Write `binom_between(n, p, a, b)` that approximates $P(a \le X \le b)$ for $X \sim \text{Bin}(n, p)$
using the normal approximation **with** the continuity correction.

```python starter
from scipy import stats

def binom_between(n, p, a, b):
    pass
```

```python tests
from scipy import stats
assert abs(binom_between(10_000, 0.5, 4900, 5100) - 0.9555688111411371) < 1e-9
assert abs(binom_between(100, 0.5, 60, 100) - stats.binom.sf(59, 100, 0.5)) < 0.001, "P(X >= 60) for 100 flips"
exact = stats.binom.cdf(130, 400, 0.3) - stats.binom.cdf(109, 400, 0.3)
assert abs(binom_between(400, 0.3, 110, 130) - exact) < 0.002
```

:::hint
The counts $a, a+1, \dots, b$ own the interval from $a - 0.5$ to $b + 0.5$. Standardise both ends
with mean $np$ and SD $\sqrt{np(1-p)}$.
:::

:::solution
```python
from scipy import stats

def binom_between(n, p, a, b):
    mu = n * p
    sd = (n * p * (1 - p)) ** 0.5
    return stats.norm.cdf((b + 0.5 - mu) / sd) - stats.norm.cdf((a - 0.5 - mu) / sd)
```
Each integer $k$ is represented by the strip from $k - 0.5$ to $k + 0.5$ under the normal curve,
so the whole range $a..b$ becomes $[a - 0.5, b + 0.5]$. Without the correction the second test is
off by about 0.006, because for $n = 100$ one count carries a noticeable amount of probability.
:::
:::

:::exercise [medium] How many trials?
Write `trials_needed(margin, p=0.5)` returning the smallest whole number of trials $m$ for which
$1.96\sqrt{p(1-p)/m} \le$ `margin`.

```python starter
import math

def trials_needed(margin, p=0.5):
    pass
```

```python tests
assert trials_needed(0.003) == 106712
assert trials_needed(0.01, p=0.1) == 3458
assert trials_needed(0.002, p=0.1) == 86436
m = trials_needed(0.005, p=0.3)
assert 1.96 * (0.3 * 0.7 / m) ** 0.5 <= 0.005 < 1.96 * (0.3 * 0.7 / (m - 1)) ** 0.5, "smallest such m"
```

:::hint
Solve the inequality for $m$, then round **up** with `math.ceil`. When the exact answer is a whole
number, floating-point rounding can push it a hair above; subtracting a tiny amount such as
`1e-9` before `ceil` guards against that.
:::

:::solution
```python
import math

def trials_needed(margin, p=0.5):
    m = (1.96 * math.sqrt(p * (1 - p)) / margin) ** 2
    return math.ceil(m - 1e-9)
```
Squaring both sides of $1.96\sqrt{p(1-p)/m} \le e$ gives $m \ge 1.96^2 p(1-p)/e^2$. We round up
because $m$ must be a whole number at least this large. For $p = 0.1$ and $e = 0.002$ the exact
value is $294^2 = 86{,}436$, a whole number; the `- 1e-9` stops a rounding error such as
86436.00000000003 turning it into 86,437.
:::
:::

:::exercise [hard] Watching the CLT converge
Averages of $\text{Expo}(1)$ variables have $\mu = \sigma = 1$. Write `upper_tail(n, reps, rng)`
that simulates `reps` sample means of `n` exponential(1) values, standardises each as
$Z_n = (\bar{X}_n - 1)\sqrt{n}$, and returns the fraction of $Z_n$ greater than 1.645. For a normal
this fraction would be 0.05. Use only the generator `rng` you are given.

```python starter
import numpy as np

def upper_tail(n, reps, rng):
    pass
```

```python tests
import numpy as np
from scipy import stats
rng = np.random.default_rng(11)
f1 = upper_tail(1, 20_000, rng)
f100 = upper_tail(100, 20_000, rng)
exact1 = stats.gamma(1, scale=1).sf(1 + 1.645)
exact100 = stats.gamma(100, scale=1 / 100).sf(1 + 1.645 / 10)
assert abs(f1 - exact1) < 0.006, f"n = 1 should give about {exact1:.4f}, got {f1}"
assert abs(f100 - exact100) < 0.006, f"n = 100 should give about {exact100:.4f}, got {f100}"
assert abs(exact100 - 0.05) < abs(exact1 - 0.05), "the tail approaches the normal value"
```

:::hint
Draw a `(reps, n)` array with `rng.exponential(1.0, size=(reps, n))` and average along `axis=1`.
The tests compare with the exact answer: the mean of $n$ exponentials has a gamma distribution.
:::

:::solution
```python
import numpy as np

def upper_tail(n, reps, rng):
    means = rng.exponential(1.0, size=(reps, n)).mean(axis=1)
    z = (means - 1.0) * np.sqrt(n)          # (mean - mu) / (sigma / sqrt(n)) with mu = sigma = 1
    return float((z > 1.645).mean())
```
At $n = 1$ the fraction is $e^{-2.645} \approx 0.071$, not 0.05: the exponential's long right tail
puts too much probability above 1.645. At $n = 100$ the exact value is about 0.055, much closer
but still above 0.05, because averages of a skewed distribution keep a skewness of $2/\sqrt{n}$.
This is the slow convergence in the tails that the common-mistakes box warns about. With
20,000 repetitions the simulation's own SE is about $\sqrt{0.05 \times 0.95 / 20000} \approx 0.0015$,
which is why the tests allow 0.006.
:::
:::

:::exercise [hard] Monte Carlo integration with an error bar
Write `mc_integrate(g, a, b, m, rng)` that estimates $\int_a^b g(x)\,dx$ by averaging $g$ at `m`
uniform random points in $[a, b]$, and returns `(estimate, se)`, where `se` is the estimated
standard error. `g` accepts a NumPy array.

```python starter
import numpy as np

def mc_integrate(g, a, b, m, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(8)
est, se = mc_integrate(np.exp, 0, 1, 100_000, rng)
truth = np.e - 1
assert abs(est - truth) < 4 * se, "estimate should be within a few SEs of e - 1"
assert 0.0012 < se < 0.0019, f"SE should be about 0.00156, got {se}"
est2, se2 = mc_integrate(lambda x: x**2, 0, 3, 400_000, rng)
assert abs(est2 - 9) < 4 * se2
est3, se3 = mc_integrate(lambda x: 5 + 0 * x, 2, 4, 1000, rng)
assert abs(est3 - 10) < 1e-12 and se3 < 1e-12, "a constant is integrated exactly"
```

:::hint
$\int_a^b g(x)\,dx = (b - a)\,E[g(U)]$ for $U \sim \text{Unif}(a, b)$. So the estimate is
$(b-a)$ times a sample mean, and its SE is $(b - a)$ times the sample SD of the $g$ values divided by
$\sqrt{m}$.
:::

:::solution
```python
import numpy as np

def mc_integrate(g, a, b, m, rng):
    x = a + (b - a) * rng.random(m)
    vals = (b - a) * g(x)
    return float(vals.mean()), float(vals.std(ddof=1) / np.sqrt(m))
```
The average of $(b-a)g(U)$ is an unbiased estimate of the integral by the law of large numbers, and
the CLT gives its error bar: SD of one term over $\sqrt{m}$. For $e^x$ on $[0, 1]$ the variance of
one term is $\frac{e^2 - 1}{2} - (e-1)^2 \approx 0.242$, so with $m = 100{,}000$ the SE is about
$\sqrt{0.242/100000} \approx 0.00156$. The error shrinks like $1/\sqrt{m}$ whatever the dimension of
the integral, which is why Monte Carlo beats grid methods for integrals over many variables. The
constant function has zero variance, so its SE is 0: variance, not luck, sets the accuracy.
:::
:::

:::summary
- The sample mean of $n$ i.i.d. values has mean $\mu$ and **standard error** $\sigma/\sqrt{n}$: four times the data halves the error.
- **Markov** ($P(X \ge a) \le E[X]/a$) and **Chebyshev** ($P(|X-\mu| \ge k\sigma) \le 1/k^2$) always hold but are often loose.
- The **law of large numbers**: sample means converge to $\mu$. It justifies Monte Carlo estimates, needs a finite mean, and works by dilution, not by "balancing out".
- The **central limit theorem**: sums and averages of many independent pieces with finite variance are approximately normal, $\bar{X}_n \approx \mathcal{N}(\mu, \sigma^2/n)$, whatever the pieces' distribution.
- $\text{Bin}(n, p) \approx \mathcal{N}(np, np(1-p))$ when $np$ and $n(1-p)$ are both at least about 10; use the **continuity correction** for counts.
- Report a simulation as $\hat{p} \pm 1.96\sqrt{\hat{p}(1-\hat{p})/m}$; a margin $e$ needs about $(1.96\sqrt{p(1-p)}/e)^2$ trials.
- Skewness and heavy tails slow the CLT down, especially in the tails; check with simulation.
:::
