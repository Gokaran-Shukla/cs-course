---
title: "Estimation and confidence intervals"
minutes: 90
objectives:
  - "Judge an estimator by its bias, variance and mean squared error, and explain the n - 1 in the sample variance"
  - "Find maximum likelihood estimates by calculus and numerically"
  - "Construct and correctly interpret confidence intervals for a mean, using the normal or the t distribution"
  - "Construct confidence intervals for a proportion and choose a sample size"
  - "Use the bootstrap to put an interval on a statistic that has no formula"
---

You benchmark a new sorting function 12 times and get an average of 12.38 ms. A colleague says
the function "really" takes under 12 ms and you were unlucky. Who is right? A survey of 1,000
users finds that 370 of them, 37%, would pay for a feature. How much would that number move if you
asked a different 1,000 users? Every measurement in computing (a benchmark, a click-through rate,
an error rate, a model's accuracy on a test set) is an **estimate** of an unknown quantity from
random data, and a number without an error bar is only half an answer. This lesson shows how to
build good estimates and how to attach honest uncertainty to them: the benchmark's true mean is
somewhere between 11.97 and 12.80 ms, and the survey figure is $37\% \pm 3$ points. Lesson 5's
central limit theorem does most of the work.

## Estimators and what makes them good

In statistics the unknown quantity is a **parameter**, written $\theta$: the true mean run time
$\mu$, the true proportion $p$ of users who would pay. You observe data $X_1, \dots, X_n$, modelled
as i.i.d. draws from a distribution that depends on $\theta$. An **estimator** $\hat{\theta}$ is any
function of the data meant to approximate $\theta$; the number it produces for your particular data
is an **estimate**. Because the data are random, the estimator is a random variable with its own
distribution, called its **sampling distribution**. Three numbers describe how good it is:

* its **bias** $E[\hat{\theta}] - \theta$: does it aim at the right value on average?
* its **variance** $\operatorname{Var}(\hat{\theta})$, whose square root is the **standard error**: how much does it scatter?
* its **mean squared error** $\text{MSE} = E[(\hat{\theta} - \theta)^2] = \text{bias}^2 + \text{variance}$.

An estimator with zero bias is **unbiased**. The sample mean $\bar{X}$ is an unbiased estimator of
$\mu$ with standard error $\sigma/\sqrt{n}$ (lesson 5).

For the variance, the natural guess $\frac{1}{n}\sum (X_i - \bar{X})^2$ is biased: its expectation
is $\frac{n-1}{n}\sigma^2$, a little too small, because the data are closer to their own mean
$\bar{X}$ than to the true mean $\mu$. Dividing by $n - 1$ instead (**Bessel's correction**) fixes
this, and gives the **sample variance**

$$
S^2 = \frac{1}{n - 1}\sum_{i=1}^{n} (X_i - \bar{X})^2, \qquad E[S^2] = \sigma^2 .
$$

Its square root $S$ is the **sample standard deviation**. In NumPy, `np.var(x)` and `np.std(x)`
divide by $n$ by default; pass `ddof=1` ("delta degrees of freedom") to divide by $n - 1$. Pandas'
`.var()` and `.std()` use $n - 1$ by default. The difference matters for small samples.

```python run
import numpy as np

rng = np.random.default_rng(1)
x = rng.normal(0, 3, size=(100_000, 5))     # 100,000 samples of size 5, true variance 9
print("average of var with ddof=0:", x.var(axis=1).mean(), "  theory 9 * 4/5 =", 9 * 4 / 5)
print("average of var with ddof=1:", x.var(axis=1, ddof=1).mean(), "  theory 9")
```

Unbiasedness is not everything. An estimator with a small bias and a much smaller variance can
have a lower MSE than an unbiased one; that trade-off between bias and variance runs through all of
machine learning.

## Maximum likelihood

Where do estimators come from? The most widely used recipe is **maximum likelihood**: choose the
parameter value under which the observed data would have been most probable. For data
$x_1, \dots, x_n$ the **likelihood** is the probability (or density) of the data viewed as a function
of $\theta$:

$$
L(\theta) = \prod_{i=1}^{n} f(x_i; \theta), \qquad \ell(\theta) = \log L(\theta) = \sum_{i=1}^{n} \log f(x_i; \theta).
$$

The **maximum likelihood estimate** (MLE) $\hat{\theta}$ maximises $L$, or equivalently the
**log-likelihood** $\ell$, which turns the product into a sum that is easier to differentiate and
does not underflow on a computer.

**Bernoulli.** You see $k$ successes in $n$ trials. Then $\ell(p) = k\log p + (n - k)\log(1-p)$.
Setting $\ell'(p) = k/p - (n-k)/(1-p) = 0$ gives $\hat{p} = k/n$: the observed proportion, as you
would hope.

**Exponential.** For waiting times $x_i$ with rate $\lambda$, $f(x; \lambda) = \lambda e^{-\lambda x}$, so
$\ell(\lambda) = n\log\lambda - \lambda\sum x_i$, and $\ell'(\lambda) = n/\lambda - \sum x_i = 0$ gives
$\hat{\lambda} = 1/\bar{x}$.

The same calculation gives $\hat{\lambda} = \bar{x}$ for the Poisson, and $\hat{\mu} = \bar{x}$ and
$\hat{\sigma}^2 = \frac1n\sum(x_i - \bar{x})^2$ for the normal: the MLE of a normal variance is the
biased one. MLEs are not always unbiased, but for large $n$ they are approximately unbiased,
approximately normal and as precise as any reasonable estimator can be, which is why they are the
default. When there is no formula, maximise $\ell$ numerically.

:::example Estimating a failure rate
**Problem.** A server's times between failures, in hours, were 3.2, 0.8, 5.1, 1.9, 0.4, 2.7, 7.3,
1.1, 0.6 and 2.9. Modelling them as exponential, estimate the failure rate $\lambda$, and check the
answer by maximising the log-likelihood numerically.

**Plan.** The MLE is $\hat{\lambda} = 1/\bar{x}$. For the check, minimise $-\ell(\lambda)$ with
`scipy.optimize.minimize_scalar` (optimisers minimise, so we flip the sign).

**Solution.**

1. $\sum x_i = 26.0$, so $\bar{x} = 2.6$ hours.
2. $\hat{\lambda} = 1/2.6 \approx 0.385$ failures per hour.

```python run
import numpy as np
from scipy import optimize

gaps = np.array([3.2, 0.8, 5.1, 1.9, 0.4, 2.7, 7.3, 1.1, 0.6, 2.9])

def neg_log_lik(lam):
    return -(len(gaps) * np.log(lam) - lam * gaps.sum())

print("formula:  ", 1 / gaps.mean())
res = optimize.minimize_scalar(neg_log_lik, bounds=(1e-6, 10), method="bounded")
print("numerical:", res.x)
for lam in [0.2, 0.3, 1 / 2.6, 0.5, 0.6]:
    print(f"  log-likelihood at lambda = {lam:.3f}: {-neg_log_lik(lam):.3f}")
```

**Check.** The two agree to six digits, and the table shows the log-likelihood peaking at
$1/2.6$. Ten observations is not much: the next sections show how to say how uncertain 0.385 is.
:::

## Confidence intervals for a mean

A point estimate such as $\bar{x} = 12.38$ ms says nothing about its precision. A **confidence
interval** does. The idea comes straight from the CLT: $\bar{X}$ is approximately
$\mathcal{N}(\mu, \sigma^2/n)$, so

$$
P\left(-1.96 \le \frac{\bar{X} - \mu}{\sigma/\sqrt{n}} \le 1.96\right) \approx 0.95,
$$

and rearranging the inequalities to isolate $\mu$ gives

$$
P\left(\bar{X} - 1.96\frac{\sigma}{\sqrt{n}} \le \mu \le \bar{X} + 1.96\frac{\sigma}{\sqrt{n}}\right) \approx 0.95 .
$$

The interval $\bar{x} \pm 1.96\,\sigma/\sqrt{n}$ is a **95% confidence interval** for $\mu$. In
general, for **confidence level** $1 - \alpha$ use the critical value $z_{\alpha/2} = \Phi^{-1}(1 - \alpha/2)$:
1.645 for 90%, 1.96 for 95%, 2.576 for 99%. The quantity $z_{\alpha/2}\,\sigma/\sqrt{n}$ is the
**margin of error**.

Read the probability statement carefully: it is about the **interval**, which is random, not about
$\mu$, which is a fixed unknown number. The correct interpretation is: *if you repeated the whole
study many times, 95% of the intervals you computed would contain $\mu$.* For one particular
interval, such as $[11.97, 12.80]$, $\mu$ either is or is not inside; the 95% describes the
reliability of the method. (Lesson 7's Bayesian intervals do allow the statement "$\mu$ is in here
with probability 95%", at the price of a prior.)

```python run
import numpy as np

rng = np.random.default_rng(4)
mu, sigma, n = 50, 10, 25
samples = rng.normal(mu, sigma, size=(100, n))     # 100 independent studies
means = samples.mean(axis=1)
half = 1.96 * sigma / np.sqrt(n)
covers = np.abs(means - mu) <= half
print("intervals containing mu:", covers.sum(), "out of 100")
for i in np.where(~covers)[0]:
    print(f"  study {i}: [{means[i] - half:.2f}, {means[i] + half:.2f}] misses {mu}")
```

### When sigma is unknown: the t distribution

The interval above needs the true $\sigma$, which you almost never know. The obvious fix is to
plug in the sample SD $S$. But $S$ is itself random, sometimes too small, and for small samples
the resulting interval is too narrow. The exact correction was found by William Gosset, a
statistician at the Guinness brewery who published in 1908 under the pen name "Student": if the
data are normal, then

$$
T = \frac{\bar{X} - \mu}{S/\sqrt{n}}
$$

has **Student's t distribution** with $n - 1$ **degrees of freedom**. It is bell-shaped like the
normal but with heavier tails, and approaches the normal as $n$ grows. The **t interval** is

$$
\bar{x} \pm t_{n-1,\,\alpha/2}\,\frac{s}{\sqrt{n}},
$$

where $t_{n-1, \alpha/2}$ is `stats.t.ppf(1 - alpha/2, n - 1)`. The 95% critical values show how
much wider it is for small $n$:

| $n$ | 2 | 3 | 5 | 10 | 30 | 100 | $\infty$ |
|---|---|---|---|---|---|---|---|
| $t_{n-1,\,0.025}$ | 12.71 | 4.30 | 2.78 | 2.26 | 2.05 | 1.98 | 1.96 |

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(0)
n = 5
x = rng.normal(10, 2, size=(100_000, n))
m, s = x.mean(axis=1), x.std(axis=1, ddof=1)
se = s / np.sqrt(n)
print("coverage using 1.96 with s:   ", np.mean(np.abs(m - 10) <= 1.96 * se))
print("coverage using t(4) = %.3f:  " % stats.t.ppf(0.975, n - 1), np.mean(np.abs(m - 10) <= stats.t.ppf(0.975, n - 1) * se))
```

With 5 observations, "1.96 with $s$" promises 95% but delivers about 88%; the t interval delivers
95%. The t interval assumes normal data, but thanks to the CLT it is reasonably robust for
moderate $n$ unless the data are very skewed or have outliers.

:::example The benchmark
**Problem.** Twelve runs of a function took 12.1, 11.8, 12.6, 13.0, 11.9, 12.4, 12.2, 14.1, 12.0,
12.3, 11.7 and 12.5 ms. Give a 95% confidence interval for the true mean run time. Is "under 12
ms" ruled out?

**Plan.** $\sigma$ is unknown and $n = 12$ is small, so use the t interval with 11 degrees of
freedom.

**Solution.**

1. $\bar{x} = 148.6/12 \approx 12.383$ ms.
2. $s \approx 0.653$ ms (dividing by $n - 1 = 11$), so the SE is $0.653/\sqrt{12} \approx 0.189$ ms.
3. $t_{11, 0.025} \approx 2.201$, so the margin is $2.201 \times 0.189 \approx 0.415$ ms.
4. The interval is $12.383 \pm 0.415 = [11.97, 12.80]$ ms.

```python run
import numpy as np
from scipy import stats

t = np.array([12.1, 11.8, 12.6, 13.0, 11.9, 12.4, 12.2, 14.1, 12.0, 12.3, 11.7, 12.5])
n, m, s = len(t), t.mean(), t.std(ddof=1)
se = s / np.sqrt(n)
crit = stats.t.ppf(0.975, n - 1)
print(f"mean {m:.3f}, s {s:.3f}, SE {se:.3f}, t critical {crit:.3f}")
print(f"95% CI: [{m - crit * se:.2f}, {m + crit * se:.2f}]")
print("SciPy's version:", stats.t.interval(0.95, n - 1, loc=m, scale=se))
```

**Check.** SciPy agrees. The interval includes values just under 12 ms, so the data do not rule
out the colleague's claim, though most of the plausible range is above 12. Notice the run at 14.1
ms: a single slow outlier (a garbage-collection pause, perhaps) pulls the mean up and widens the
interval. For benchmarks, the median and the bootstrap of the last section are often more robust.
:::

## Confidence intervals for a proportion

A proportion is the mean of 0/1 indicators, with $\sigma = \sqrt{p(1-p)}$. Plugging $\hat{p}$ into
the formula gives the **Wald interval**, the one quoted in news reports:

$$
\hat{p} \pm z_{\alpha/2}\sqrt{\frac{\hat{p}(1 - \hat{p})}{n}} .
$$

For the survey, $\hat{p} = 0.37$ and $n = 1000$ give $0.37 \pm 1.96\sqrt{0.37 \times 0.63/1000} = 0.37 \pm 0.030$.
That is the "margin of error of 3 percentage points" of a typical opinion poll. To plan a study,
solve for $n$: a margin $e$ needs $n \ge z^2 p(1-p)/e^2$, at most $1.96^2/(4e^2)$. A margin of 2 points
needs 2,401 people; 1 point needs 9,604. As in lesson 5, the precision depends on $n$, not on the size
of the population being surveyed (as long as the sample is a small part of it).

The Wald interval behaves badly when $\hat{p}$ is near 0 or 1 or $n$ is small. With 0 errors in
20 tests it gives the absurd interval $[0, 0]$; with 2 successes in 50 it gives
$[-0.014, 0.094]$, which includes impossible negative values. Its actual coverage can be far
below the promised 95%. The **Wilson interval** (1927) fixes this by solving the CLT inequality
$|\hat{p} - p| \le z\sqrt{p(1-p)/n}$ for $p$ instead of plugging in $\hat{p}$:

$$
\frac{\hat{p} + \frac{z^2}{2n}}{1 + \frac{z^2}{n}} \;\pm\; \frac{z}{1 + \frac{z^2}{n}}\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}} .
$$

It is centred slightly towards $\frac12$, never leaves $[0, 1]$, and has close to 95% coverage even
for small samples. SciPy computes it with `stats.binomtest(k, n).proportion_ci(method="wilson")`.

:::example Is the poll's margin honest?
**Problem.** Compute the Wald and Wilson 95% intervals for 370 out of 1,000, and for 2 out of 50.
Then compute the **exact** coverage of each method when the true $p$ is 0.05 and $n = 50$.

**Plan.** Coverage can be computed exactly: for each possible count $k = 0, \dots, n$, check
whether the interval built from $k$ contains the true $p$, and add up $P(X = k)$ for the $k$
where it does.

**Solution.**

```python run
import numpy as np
from scipy import stats

def wald(k, n, z=1.96):
    p = k / n
    h = z * np.sqrt(p * (1 - p) / n)
    return p - h, p + h

def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return centre - h, centre + h

for k, n in [(370, 1000), (2, 50)]:
    print(f"{k}/{n}: Wald [{wald(k, n)[0]:.4f}, {wald(k, n)[1]:.4f}]   "
          f"Wilson [{wilson(k, n)[0]:.4f}, {wilson(k, n)[1]:.4f}]")

def coverage(method, p, n):
    k = np.arange(n + 1)
    lo, hi = method(k, n)
    return stats.binom.pmf(k, n, p)[(lo <= p) & (p <= hi)].sum()

for p, n in [(0.05, 50), (0.1, 20), (0.5, 50)]:
    print(f"true p = {p}, n = {n}: Wald covers {coverage(wald, p, n):.3f}, Wilson covers {coverage(wilson, p, n):.3f}")
```

1. For 370/1000 the two intervals agree to within 0.001: both are about $[0.34, 0.40]$.
2. For 2/50, Wald gives $[-0.014, 0.094]$ and Wilson $[0.011, 0.135]$.
3. When $p = 0.05$ and $n = 50$, Wald's "95%" interval covers $p$ only 92.0% of the time; Wilson's
   covers it 96.2% of the time.

**Check.** For a large sample with $\hat{p}$ far from 0 and 1 the methods agree, as they should,
since both rest on the same CLT. Coverage of a discrete count jumps around as $p$ changes, so no
method hits 95% exactly; Wilson stays close for every $p$, Wald does not.
:::

## The bootstrap

The formulas so far cover means and proportions. What about the **median** latency, the 99th
percentile, a correlation, or the accuracy of a machine-learning model? Often there is no simple
formula for the standard error. The **bootstrap** (Bradley Efron, 1979) gets one by simulation,
using the data as a stand-in for the unknown population:

1. From your $n$ observations, draw $n$ values **with replacement**: a **bootstrap sample**. Some
   observations appear twice or more, some not at all.
2. Compute the statistic on the bootstrap sample.
3. Repeat $B$ times (a few thousand is typical).
4. The spread of the $B$ values estimates the statistic's sampling variability. The **percentile
   interval** takes their 2.5th and 97.5th percentiles as a 95% confidence interval.

The idea is that resampling from the sample mimics sampling from the population, as long as the
sample is a reasonable picture of the population. It is approximate, and it can fail for very small
samples and for extremes such as the maximum, but it works for a remarkable range of statistics.

:::example A confidence interval for median latency
**Problem.** Response times are right-skewed, so you summarise 40 of them by their median. Give a
95% bootstrap confidence interval for the population median.

**Plan.** Simulate 40 latencies from a skewed (lognormal) distribution whose true median is 80 ms,
so that we can see whether the interval works. Then resample them 10,000 times with
`rng.integers` and take percentiles of the bootstrap medians.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(21)
lat = np.round(rng.lognormal(np.log(80), 0.6, size=40), 1)   # true median 80 ms
print("sample median:", np.median(lat), " sample mean:", round(lat.mean(), 1))

B = 10_000
idx = rng.integers(0, len(lat), size=(B, len(lat)))   # B rows of 40 random positions
boot_medians = np.median(lat[idx], axis=1)
lo, hi = np.percentile(boot_medians, [2.5, 97.5])
print(f"bootstrap SE of the median: {boot_medians.std():.1f} ms")
print(f"95% bootstrap CI for the median: [{lo:.1f}, {hi:.1f}] ms")
```

1. The sample median is 91.7 ms; the mean, 102.6 ms, is pulled up by a few slow requests.
2. The bootstrap medians have an SD of about 12 ms.
3. The percentile interval is about $[71, 111]$ ms.

**Check.** The true median, 80 ms, lies inside the interval. The interval is wide: 40 skewed
observations do not pin a median down closely. Indexing `lat[idx]` with a whole array of random
positions draws all 10,000 bootstrap samples at once, with no Python loop.
:::

:::warning Common mistakes
1. **"There is a 95% probability that $\mu$ is in $[11.97, 12.80]$."** In the frequentist view $\mu$
   is fixed; 95% is the long-run success rate of the procedure. Say "we are 95% confident", and
   know what it means.
2. **Confusing the SD with the SE.** The SD $s$ describes the spread of individual observations;
   the SE $s/\sqrt{n}$ describes the uncertainty of the mean. A 95% interval for the mean uses the SE.
   About 95% of *observations* lie within about $2s$ of the mean, which is a different statement.
3. **Using 1.96 with a small sample.** With $n = 5$ and an estimated SD, the right multiplier is
   2.78, not 1.96.
4. **Forgetting `ddof=1`.** `np.std` divides by $n$ by default.
5. **The Wald interval near 0 or 1.** "0 failures in 20 tests, so the failure rate is 0 ± 0" is
   wrong. Use Wilson (or the "rule of three": with 0 events in $n$ trials, a 95% upper bound is
   about $3/n$).
6. **Ignoring how the data were collected.** All these intervals assume a random sample of
   independent observations. A survey of volunteers, or 12 benchmark runs on a laptop that was
   also compiling something, can be biased in ways no interval reflects.
:::

:::quiz Quick check
- q: "Which estimator of a normal variance $\\sigma^2$ is unbiased?"
  options: ['$\frac{1}{n-1}\sum (X_i - \bar{X})^2$', '$\frac{1}{n}\sum (X_i - \bar{X})^2$', '`np.var(x)` with no other arguments', '$\frac{1}{n+1}\sum (X_i - \bar{X})^2$']
  answer: A
  solution: |
    1. $E\left[\sum (X_i - \bar{X})^2\right] = (n-1)\sigma^2$, because deviations from $\bar{X}$ are slightly smaller than deviations from $\mu$.
    2. Dividing by $n - 1$ gives exactly $\sigma^2$ on average: answer **A** (Bessel's correction).
    3. B and C (which is the same thing: NumPy divides by $n$ by default) are biased low; D is even more biased.
- q: 'A 95% confidence interval for a mean is [4.1, 5.3]. Which interpretation is correct?'
  options: ['If the study were repeated many times, about 95% of the intervals computed this way would contain the true mean', 'There is a 95% probability that the true mean lies in [4.1, 5.3]', '95% of the observations lie in [4.1, 5.3]', 'The sample mean lies in [4.1, 5.3] with probability 95%']
  answer: A
  solution: |
    1. The 95% is a property of the procedure: in repeated studies, 95% of the intervals cover the fixed true mean. That is **A**.
    2. B treats the true mean as random, which the frequentist method does not; it is the Bayesian reading of a credible interval (lesson 7).
    3. C confuses the SE with the SD: the interval is about the mean, not individual values.
    4. D is wrong because the sample mean is always exactly at the centre of the interval.
- q: 'A poll wants a 95% margin of error of at most 1 percentage point. About how many people does it need in the worst case?'
  options: ['9,604', '2,401', '100', '96']
  answer: A
  solution: |
    1. The worst case is $p = 0.5$, with $p(1-p) = 0.25$.
    2. $n \ge 1.96^2 \times 0.25 / 0.01^2 = 0.9604/0.0001 = 9604$: answer **A**.
    3. B is the answer for a 2-point margin. C and D forget to square the margin.
- q: 'Which statements about the bootstrap are true? Select all that apply.'
  type: multi
  options: ['It resamples the data with replacement', 'It can give a confidence interval for a median, which has no simple SE formula', 'It creates new information, so it works well even with 3 observations', 'Each bootstrap sample has the same size as the original data']
  answer: [A, B, D]
  solution: |
    1. A and D describe the method: draw $n$ values with replacement from the $n$ observations.
    2. B is its main use: statistics such as medians, percentiles and model accuracies.
    3. C is false: the bootstrap only reuses the data; with 3 observations the sample is a poor picture of the population and the intervals are unreliable.
:::

## Exercises

:::exercise [easy] The sample variance
Write `sample_variance(xs)` that returns $S^2$, dividing by $n - 1$, for a list of numbers, without
using NumPy or the `statistics` module.

```python starter
def sample_variance(xs):
    pass
```

```python tests
import numpy as np
data = [12.1, 11.8, 12.6, 13.0, 11.9, 12.4, 12.2, 14.1, 12.0, 12.3, 11.7, 12.5]
assert abs(sample_variance(data) - np.var(data, ddof=1)) < 1e-12
assert sample_variance([5, 5, 5]) == 0
assert abs(sample_variance([1, 2, 3, 4]) - 5 / 3) < 1e-12, "squared deviations 2.25 + 0.25 + 0.25 + 2.25 = 5, over 3"
```

:::solution
```python
def sample_variance(xs):
    n = len(xs)
    mean = sum(xs) / n
    return sum((x - mean) ** 2 for x in xs) / (n - 1)
```
We measure squared deviations from the sample mean and divide by $n - 1$, not $n$. The data sit
closer to their own mean than to the true mean, so dividing by $n$ would underestimate
$\sigma^2$ by the factor $(n-1)/n$. Using the deviations from the mean (rather than the shortcut
$\sum x^2 - n\bar{x}^2$) also avoids losing digits to cancellation when the values are large.
:::
:::

:::exercise [easy] A z interval
Write `z_interval(xbar, sigma, n, conf=0.95)` returning the tuple `(low, high)` of a confidence
interval for a mean when the population SD `sigma` is known. Compute the critical value with
SciPy, so that any confidence level works.

```python starter
from scipy import stats

def z_interval(xbar, sigma, n, conf=0.95):
    pass
```

```python tests
lo, hi = z_interval(50, 10, 25)
assert abs(lo - 46.08007203) < 1e-6 and abs(hi - 53.91992797) < 1e-6
lo, hi = z_interval(100, 15, 9, conf=0.99)
assert abs((hi - lo) / 2 - 2.5758293035489 * 5) < 1e-6, "99% uses 2.576"
lo90, hi90 = z_interval(0, 1, 1, conf=0.90)
assert abs(hi90 - 1.6448536269514722) < 1e-9 and abs(lo90 + hi90) < 1e-12
```

:::solution
```python
from scipy import stats

def z_interval(xbar, sigma, n, conf=0.95):
    z = stats.norm.ppf(1 - (1 - conf) / 2)
    h = z * sigma / n ** 0.5
    return xbar - h, xbar + h
```
For confidence `conf`, the two tails together hold $\alpha = 1 - $ `conf`, so each holds $\alpha/2$
and the critical value is $\Phi^{-1}(1 - \alpha/2)$: 1.645, 1.96 and 2.576 for 90%, 95% and 99%.
Higher confidence means a wider interval; more data means a narrower one.
:::
:::

:::exercise [medium] A t interval from raw data
Write `t_interval(data, conf=0.95)` returning `(low, high)` for the mean of `data`, using the
sample SD and the t distribution with $n - 1$ degrees of freedom.

```python starter
import numpy as np
from scipy import stats

def t_interval(data, conf=0.95):
    pass
```

```python tests
data = [12.1, 11.8, 12.6, 13.0, 11.9, 12.4, 12.2, 14.1, 12.0, 12.3, 11.7, 12.5]
lo, hi = t_interval(data)
assert abs(lo - 11.968164237747954) < 1e-9 and abs(hi - 12.798502428918711) < 1e-9
lo, hi = t_interval([1.0, 3.0])
assert abs(hi - (2 + 12.706204736174694 * 1.0)) < 1e-9, "n = 2: s = sqrt(2), SE = 1, t = 12.71"
lo, hi = t_interval(list(range(100)), conf=0.9)
assert lo < 49.5 < hi and abs((lo + hi) / 2 - 49.5) < 1e-9
```

:::hint
`np.std(data, ddof=1)` gives $s$, and `stats.t.ppf(q, df)` the quantile. For 95% you need
`q = 0.975`.
:::

:::solution
```python
import numpy as np
from scipy import stats

def t_interval(data, conf=0.95):
    x = np.asarray(data, dtype=float)
    n = len(x)
    se = x.std(ddof=1) / np.sqrt(n)
    t = stats.t.ppf(1 - (1 - conf) / 2, n - 1)
    return x.mean() - t * se, x.mean() + t * se
```
Replacing the unknown $\sigma$ by $s$ adds uncertainty, which the heavier-tailed t distribution
accounts for. With only 2 observations the multiplier is 12.7, not 1.96: two numbers tell you very
little about the spread. `stats.t.interval(conf, n - 1, loc=mean, scale=se)` gives the same answer.
:::
:::

:::exercise [medium] Poisson maximum likelihood
A help desk counts calls per hour. Write `poisson_loglik(lam, counts)`, the log-likelihood of a
list of counts under $\text{Pois}(\lambda)$ (include the $-\log k!$ terms; `math.lgamma(k + 1)` is
$\log k!$), and `poisson_mle(counts)`, the maximum likelihood estimate.

```python starter
import math

def poisson_loglik(lam, counts):
    pass

def poisson_mle(counts):
    pass
```

```python tests
from scipy import stats
counts = [2, 0, 3, 1, 4, 2, 2, 1, 0, 3]
assert abs(poisson_loglik(1.5, counts) - stats.poisson.logpmf(counts, 1.5).sum()) < 1e-9
lam_hat = poisson_mle(counts)
assert abs(lam_hat - 1.8) < 1e-12
for other in [1.0, 1.7, 1.9, 2.5]:
    assert poisson_loglik(lam_hat, counts) > poisson_loglik(other, counts), "the MLE maximises the log-likelihood"
```

:::hint
$\log P(X = k) = -\lambda + k\log\lambda - \log k!$. Differentiate the sum over the data with
respect to $\lambda$ and set it to zero.
:::

:::solution
```python
import math

def poisson_loglik(lam, counts):
    return sum(-lam + k * math.log(lam) - math.lgamma(k + 1) for k in counts)

def poisson_mle(counts):
    return sum(counts) / len(counts)
```
$\ell(\lambda) = -n\lambda + (\sum k_i)\log\lambda - \sum \log k_i!$, so
$\ell'(\lambda) = -n + (\sum k_i)/\lambda = 0$ gives $\hat{\lambda} = \bar{k}$. The $\log k!$ terms do
not depend on $\lambda$, so they do not move the maximum, but they are needed for the
log-likelihood's actual value (and for comparing models later). The second derivative
$-(\sum k_i)/\lambda^2 < 0$ confirms a maximum.
:::
:::

:::exercise [hard] Exact coverage of a proportion interval
Write `wilson(k, n, z=1.96)` returning the Wilson interval `(low, high)`, clipped to $[0, 1]$, and
`coverage(method, p, n)` returning the exact probability that `method(k, n)` contains `p` when
$k \sim \text{Bin}(n, p)$. Then use them to find the true coverage of Wilson's 95% interval.

```python starter
import numpy as np
from scipy import stats

def wilson(k, n, z=1.96):
    pass

def coverage(method, p, n):
    pass
```

```python tests
import numpy as np
lo, hi = wilson(370, 1000)
assert abs(lo - 0.34062614660286095) < 1e-9 and abs(hi - 0.4003688470296006) < 1e-9
lo, hi = wilson(0, 20)
assert lo == 0 and abs(hi - 0.16113012549493322) < 1e-9, "0 successes: the lower end is 0"
assert abs(coverage(wilson, 0.05, 50) - 0.9622238270102229) < 1e-9
def wald(k, n):
    p = k / n
    h = 1.96 * np.sqrt(p * (1 - p) / n)
    return p - h, p + h
assert abs(coverage(wald, 0.01, 100) - 0.6334331242627774) < 1e-9, "Wald covers only 63% here"
```

:::hint
For `coverage`, loop over $k = 0, \dots, n$ (or use arrays), build the interval from $k$, and add
`stats.binom.pmf(k, n, p)` whenever the interval contains $p$. For clipping, `max(0.0, ...)` and
`min(1.0, ...)` work on single numbers.
:::

:::solution
```python
import numpy as np
from scipy import stats

def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return max(0.0, centre - h), min(1.0, centre + h)

def coverage(method, p, n):
    total = 0.0
    for k in range(n + 1):
        lo, hi = method(k, n)
        if lo <= p <= hi:
            total += stats.binom.pmf(k, n, p)
    return total
```
Coverage is an exact sum over the $n + 1$ possible outcomes, so no simulation is needed. With
$p = 0.01$ and $n = 100$, the count is 0 with probability $0.99^{100} \approx 0.366$, and then the
Wald interval is $[0, 0]$, which misses $p$; that alone costs Wald more than a third of its
coverage. Wilson's interval for $k = 0$ is $[0, 0.037]$, which contains 0.01. (Without the clipping
the lower end for $k = 0$ comes out as $-1.4 \times 10^{-17}$, a rounding error.)
:::
:::

:::exercise [hard] A bootstrap function
Write `bootstrap_ci(data, stat, B, rng, conf=0.95)` returning the percentile bootstrap interval
`(low, high)` for the statistic `stat` (a function such as `np.median` that takes an array and an
`axis` argument). Draw all `B` bootstrap samples with `rng.integers`.

```python starter
import numpy as np

def bootstrap_ci(data, stat, B, rng, conf=0.95):
    pass
```

```python tests
import numpy as np
from scipy import stats
rng = np.random.default_rng(5)
x = rng.normal(20, 4, size=200)
lo, hi = bootstrap_ci(x, np.mean, 5000, rng)
se = x.std(ddof=1) / np.sqrt(200)
t_lo, t_hi = x.mean() - 1.972 * se, x.mean() + 1.972 * se
assert abs(lo - t_lo) < 0.12 and abs(hi - t_hi) < 0.12, "for a mean, the bootstrap is close to the t interval"
y = rng.exponential(10, size=300)
lo, hi = bootstrap_ci(y, np.median, 4000, rng)
assert lo < np.median(y) < hi and hi - lo < 4
lo50, hi50 = bootstrap_ci(y, np.median, 4000, rng, conf=0.5)
assert lo < lo50 < hi50 < hi, "a 50% interval sits inside the 95% one"
```

:::hint
`idx = rng.integers(0, n, size=(B, n))` gives `B` rows of random positions; `data[idx]` is then a
`(B, n)` array of bootstrap samples, and `stat(..., axis=1)` computes all `B` statistics at once.
The interval is the $\alpha/2$ and $1 - \alpha/2$ percentiles, with $\alpha = 1 - $ `conf`.
:::

:::solution
```python
import numpy as np

def bootstrap_ci(data, stat, B, rng, conf=0.95):
    x = np.asarray(data)
    n = len(x)
    idx = rng.integers(0, n, size=(B, n))
    values = stat(x[idx], axis=1)
    alpha = 1 - conf
    lo, hi = np.percentile(values, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return lo, hi
```
Each row of `x[idx]` is a bootstrap sample of size $n$ drawn with replacement, and the spread of the
statistic across rows stands in for its sampling distribution. For the mean of 200 normal values,
the bootstrap interval almost matches the t interval, which is reassuring: on a problem with a
known answer the bootstrap reproduces it. For the median it gives an interval that no simple
formula provides. `np.percentile` takes percentages (0 to 100), not fractions.
:::
:::

:::summary
- An **estimator** is judged by its **bias**, **variance** (its square is the SE) and **MSE** $=$ bias$^2$ $+$ variance. The sample mean is unbiased; the **sample variance** divides by $n - 1$ (`ddof=1`) to be unbiased.
- **Maximum likelihood** picks the parameter that makes the data most probable: $\hat{p} = k/n$, $\hat{\lambda} = 1/\bar{x}$ for the exponential, $\hat{\lambda} = \bar{x}$ for the Poisson. Maximise the **log-likelihood**, numerically if needed.
- A **95% confidence interval** comes from a procedure that covers the true value in 95% of repeated studies: $\bar{x} \pm 1.96\,\sigma/\sqrt{n}$ with known $\sigma$.
- With $\sigma$ estimated, use **Student's t**: $\bar{x} \pm t_{n-1,\,\alpha/2}\,s/\sqrt{n}$; it matters for small $n$.
- For proportions, the **Wald** interval $\hat{p} \pm 1.96\sqrt{\hat{p}(1-\hat{p})/n}$ is fine for large $n$ but fails near 0 or 1; the **Wilson** interval works everywhere. A margin $e$ needs $n \approx 1.96^2 p(1-p)/e^2$.
- The **bootstrap** resamples the data with replacement to give SEs and intervals for any statistic, such as a median or percentile.
- Every interval assumes a random, independent sample; no formula fixes biased data collection.
:::
