---
title: "Project: Checking the central limit theorem, then analysing an A/B test"
---

The central limit theorem is a promise: average enough independent values and the result is
approximately normal. Every confidence interval and most of the tests in this module lean on that
promise. In this project you first **check the promise yourself**, with a Monte Carlo study that
measures how quickly (and whether) averages become normal for distributions of different shapes.
Then you **use** what you have learnt, analysing a two-week A/B test of a checkout page the way a
careful data scientist would: sanity checks, a frequentist test, a Bayesian answer, a secondary
metric, a power calculation and a look at what peeking would have done. Everything you need is in
the seven lessons of this module. Build it yourself first; a reference solution is at the end,
folded away.

## What you'll build

Three things:

1. **`clt_study.py`**: a seeded simulation study that, for several source distributions and
   sample sizes, measures how far the standardised sample mean is from a standard normal, and
   whether 95% t intervals really cover the mean 95% of the time. It prints a table, draws plots,
   and attaches a Monte Carlo error bar to every estimate it reports.
2. **`ab_analysis.py`**: an analysis of the simulated A/B test below, written as functions you
   can rerun on new data, plus a simulation that checks your own analysis (false-positive rate and
   coverage).
3. **A short report** (600 to 1,000 words, plus three or four plots) of both parts, written for a
   reader who knows what a mean is but has not taken this module.

A finished report might open like this:

```text
Part 1. How fast do averages become normal?
I simulated 10,000 sample means for each of four distributions and seven sample sizes.
For uniform data the standardised mean is indistinguishable from N(0, 1) by n = 5
(KS distance 0.007, at the simulation's noise floor of about 0.009). For exponential
data it takes about n = 100 before the upper 2.5% tail is within 0.006 of its nominal
value; the skewness of the data survives in the tails long after the centre looks normal...

Part 2. Should we ship the new checkout page?
Yes. Variant B converted 6.28% of 11,967 users against 5.53% of 12,033 for A, a lift of
0.74 percentage points (95% CI 0.14 to 1.34; two-sided p = 0.015). ...
```

## Specification

### Part 1: the CLT study

1. **Distributions.** At least these four, each with its exact mean and SD written down:
   uniform on $[0, 1]$; exponential with rate 1; Bernoulli(0.1); and a Pareto distribution with
   shape 3 (`rng.pareto(3.0, size) + 1`, which has mean 1.5 and variance 0.75, but an infinite
   third moment). Plus a **negative control**: the standard Cauchy, which has no mean.
2. **Sample sizes** $n = 1, 2, 5, 10, 30, 100, 300$, and $R = 10{,}000$ replications for each
   (distribution, $n$) pair. One seeded `np.random.default_rng` at the top makes the whole study
   reproducible.
3. **For each pair, report:**
   * the **Kolmogorov-Smirnov distance** $\sup_z |F_{Z_n}(z) - \Phi(z)|$ between the empirical
     distribution of the standardised means $Z_n = (\bar{X}_n - \mu)/(\sigma/\sqrt{n})$ and the standard
     normal (`stats.kstest(z, "norm").statistic`);
   * the two tail fractions $P(Z_n > 1.96)$ and $P(Z_n < -1.96)$, each nominally 0.025, with their
     Monte Carlo standard errors;
   * the **coverage** of the 95% t interval $\bar{x} \pm t_{n-1, 0.025}\, s/\sqrt{n}$ computed from each
     replication (for $n \ge 2$), nominally 0.95.
4. **The noise floor.** Even for exactly normal data, the KS distance from $R$ samples is not 0.
   Estimate the floor (simulate it, or use the approximation $0.87/\sqrt{R}$) and say which of your
   KS values are distinguishable from it.
5. **The rate.** For the exponential, plot the KS distance against $n$ on log-log axes and estimate
   the slope. Compare with the theoretical rate $n^{-1/2}$ and with the **Berry-Esseen bound**
   $\sup_z|F_{Z_n}(z) - \Phi(z)| \le C\rho/(\sigma^3\sqrt{n})$, where $\rho = E|X - \mu|^3$ and
   $C \le 0.4748$.
6. **The control.** Show that the Cauchy sample mean does not concentrate: its interquartile range
   is the same for every $n$.
7. **Plots:** a grid of histograms of $Z_n$ with the $\mathcal{N}(0, 1)$ density on top (rows are
   distributions, columns a few values of $n$), and the log-log KS plot.

### Part 2: the A/B test

The data come from this generator. Copy it into your program exactly; the default seed is the
dataset you analyse, and the parameters let you make new datasets with known answers for testing.

```python run
import numpy as np
import pandas as pd

def make_experiment(seed=2029, n_users=24_000, rate_a=0.050, rate_b=0.057):
    """Simulated two-week A/B test of a checkout page: one row per user."""
    rng = np.random.default_rng(seed)
    variant = np.where(rng.random(n_users) < 0.5, "A", "B")
    day = rng.integers(0, 14, n_users)                    # days 5, 6, 12, 13 are weekends
    weekend = (day % 7) >= 5
    rate = np.where(variant == "A", rate_a, rate_b) * np.where(weekend, 1.25, 1.0)
    converted = rng.random(n_users) < rate
    basket = np.round(rng.lognormal(np.log(40), 0.8, n_users), 2)
    revenue = np.where(converted, basket, 0.0)
    return pd.DataFrame({"user": np.arange(n_users), "variant": variant, "day": day,
                         "converted": converted.astype(int), "revenue": revenue})

df = make_experiment()
print(df.head())
print(df.groupby("variant").agg(users=("user", "size"), conversions=("converted", "sum"),
                                rate=("converted", "mean"), revenue_per_user=("revenue", "mean")))
```

Pretend you do not know the true rates in the generator: you are the analyst. Before looking at
the results, write down your **analysis plan**: the primary metric is the conversion rate, tested
two-sided at $\alpha = 0.05$; the secondary metric is revenue per user, tested at the Bonferroni
level $\alpha/2$. Then your program must:

1. **Check the split.** Users were meant to be assigned 50:50. Test it with an exact binomial test
   (a **sample ratio mismatch** check). A failed check means the experiment is broken and nothing
   else can be trusted.
2. **Primary metric.** Report each variant's conversion rate, the absolute and relative lift, a 95%
   confidence interval for the absolute lift, the pooled two-proportion z statistic and its
   two-sided p-value, and your decision.
3. **Bayesian answer.** With $\text{Beta}(1, 1)$ priors, report $P(p_B > p_A \mid \text{data})$ and a 95%
   credible interval for the lift, using at least 100,000 posterior draws (and say how precise
   that makes the probability).
4. **Secondary metric.** Revenue per user is mostly zeros with a skewed tail. Compare the variants
   with Welch's t-test **and** a bootstrap confidence interval for the difference in means, and
   comment on whether the two agree.
5. **Power.** How many users per group would a test need for 80% power to detect a lift of the
   size you observed? Was this experiment large enough?
6. **Peeking.** Recompute the primary p-value using only the data up to each day $0, 1, \dots, 13$,
   plot it, and say what would have happened if the team had stopped the first time it dipped below
   0.05.
7. **Validate your own analysis** (see *How to test*): wrap steps 1 and 2 in a function
   `analyse(df)` that returns a dictionary, run it on many datasets from the generator, and show
   that it has about a 5% false-positive rate when $p_A = p_B$ and about 95% coverage when they differ.

## Leads

**First step.** Before writing any loops, do one cell of the Part 1 table by hand: 10,000 sample
means of $n = 5$ exponential values, standardised, with the fraction above 1.96 and a histogram.
Get that number right and the rest of Part 1 is bookkeeping. Then build the program one milestone
at a time, running it after each one.

### Milestone 1: one study function

Write `study(sampler, mu, sigma, n, R, rng)` that returns the KS distance, the two tail fractions
and the t-interval coverage for one (distribution, $n$) pair.

:::hint
Draw everything at once: `x = sampler((R, n))` is an `R` by `n` array, one replication per row.
Then `x.mean(axis=1)` gives the `R` sample means and `x.std(axis=1, ddof=1)` the `R` sample SDs, with
no Python loop (lesson 5's dice simulation works this way). Represent each distribution as a small
function of `size` plus its exact $\mu$ and $\sigma$, in a dictionary, so the main loop can treat all
of them alike. Check the function on a case you know: for normal data the tail fractions should be
about 0.025 and the coverage about 0.95, whatever $n$ is.
:::

### Milestone 2: the table, with error bars

Loop over distributions and sample sizes and print one row per pair. Add the Monte Carlo SE of
each tail fraction and the KS noise floor.

:::hint
A tail fraction is a sample proportion from $R$ replications, so its SE is
$\sqrt{\hat{p}(1-\hat{p})/R}$, about 0.0016 for $\hat{p} \approx 0.025$ and $R = 10{,}000$ (lesson 5). A
difference from 0.025 smaller than about two of those is not evidence of anything. For the KS floor,
run `study` on standard normal data several times and look at the typical KS value; with $R = 10{,}000$
it is just under 0.01. Watch Bernoulli(0.1) at $n = 2$: many replications are all zeros, so $s = 0$
and the t interval has zero width. That is a real failure mode, not a bug in your code.
:::

### Milestone 3: plots, rate and Berry-Esseen

Draw the histogram grid and the log-log plot, fit the slope, and compute the Berry-Esseen bound for
the exponential.

:::hint
`plt.subplots(4, 4)` gives a grid; plot `stats.norm.pdf` on each panel with `density=True` histograms.
For the slope, `np.polyfit(np.log(ns), np.log(ks), 1)` returns the slope first. Points at large $n$
sit near the noise floor and flatten the line, so either fit only the points well above the floor
or increase $R$ for them. For $\rho = E|X - 1|^3$ with $X \sim \text{Expo}(1)$, `stats.expon.expect`
with a function argument computes the integral numerically; you should find about 2.41 (exactly
$12/e - 2$). The bound is valid but far from tight; say by how much.
:::

### Milestone 4: the A/B analysis function

Write `analyse(df, alpha=0.05)` that returns a dictionary with the counts, rates, lift, its 95% CI,
the z statistic, the p-value and the sample-ratio p-value. Print it nicely for the real dataset.

:::hint
Split with Boolean masks: `A = df[df.variant == "A"]`. The test uses the **pooled** rate in its SE
(it assumes $H_0$), the confidence interval uses the **unpooled** SE (it does not); lesson 7's
worked example has both. For the split check, `stats.binomtest(n_a, n_a + n_b, 0.5).pvalue`. Check
your z-test against `stats.chi2_contingency(..., correction=False)`: its statistic should be $z^2$.
:::

### Milestone 5: Bayes, revenue and power

Add the posterior probability and credible interval, the revenue comparison and the power
calculation.

:::hint
Posterior draws: `rng.beta(1 + k, 1 + n - k, draws)` for each variant; the fraction of draws with
$p_B > p_A$ is the probability, and its own SE is $\sqrt{q(1-q)/\text{draws}}$. For the revenue
bootstrap, resample each group separately with `rng.integers(0, n, size=(B, n))` (lesson 6) and take
percentiles of the differences in means; 2,000 to 5,000 resamples are plenty. For power, the
per-group sample size formula is in lesson 7; plug in your observed rates, and remember that a
power calculation done *after* the experiment only tells you how lucky you needed to be.
:::

### Milestone 6: peeking and self-checks

Compute the day-by-day p-values; then validate `analyse` by simulation.

:::hint
`df[df.day <= d]` is the data available at the end of day `d`; feed it to `analyse`. For the
validation, call `make_experiment(seed, rate_b=0.050)` for a few hundred seeds and count how often
$p < 0.05$; then use the default rates and count how often your CI contains the true lift. The true
rates include the weekend boost: 4 of the 14 days are weekends with 25% more conversions, so the
expected rate of A is $0.05 \times (1 + 0.25 \times 4/14)$. Each dataset takes a few milliseconds, so
1,000 seeds take seconds. Report each fraction with its Monte Carlo SE.
:::

### Milestone 7: the report

Write it last, from your printed output and plots, with a recommendation in the first two lines of
Part 2.

:::hint
For every number, give its uncertainty (a CI, a credible interval or a Monte Carlo SE) and say in
plain words what it means. State the analysis plan you fixed in advance, and keep separate what the
plan said and what you explored afterwards (the peeking plot, for example, is exploration). End
each part with its limitations: for Part 1, which distributions and which $n$ you did not try; for
Part 2, what an A/B test on two weeks of traffic cannot tell you (novelty effects, long-term revenue).
:::

## How to test

A simulation study is only as trustworthy as its checks. Build these in as you go:

| Check | How | Expected |
|---|---|---|
| Known-answer input | run `study` on standard normal data | tails about 0.025, coverage about 0.95, KS at the floor, for every $n$ |
| Exact means and SDs | compare each sampler's sample mean and SD over $10^6$ draws with the values in your table | agree to 2 to 3 decimals |
| Reproducibility | run the whole study twice | identical output |
| Error bars | rerun Part 1 with a different seed | changes within about 2 SEs |
| Test versus library | your z-test against `chi2_contingency`, your t intervals against `stats.t.interval` | identical |
| A/A test | `analyse` on 1,000 datasets with `rate_b=0.050` | about 5% with $p < 0.05$ (between 3.6% and 6.4%) |
| Coverage | `analyse` on 1,000 datasets with the default rates | the true lift 0.0075 inside about 95% of CIs |
| Bayes versus frequentist | flat priors and large $n$ | credible interval close to the CI, $1 - P(B > A)$ close to the one-sided p-value |

The A/A row catches the most common bug in A/B code: an SE that is too small (for example, dividing
by $n$ instead of $\sqrt{n}$), which shows up as far more than 5% false positives.

## Stretch goals

* **Better intervals.** Add Wilson intervals for each conversion rate and compare their coverage
  with Wald's on small samples (lesson 6), using the exact binomial sum rather than simulation.
* **Skewness explains the tails.** For each distribution, plot $P(Z_n > 1.96) - 0.025$ against
  the skewness of $\bar{X}_n$ (which is the data's skewness divided by $\sqrt{n}$). Do the points fall
  on one curve?
* **Stratify by weekend.** Weekends convert better. Estimate the lift separately on weekdays and
  weekends and combine the two estimates, weighting by their inverse variances. Is the combined
  interval narrower than the unstratified one?
* **Expected loss.** A Bayesian decision rule: ship B if $E[\max(p_A - p_B, 0) \mid \text{data}]$, the
  expected conversion you lose by choosing B, is below a threshold such as 0.0005. Compute it from
  your posterior draws.
* **Holm instead of Bonferroni.** Add three more secondary metrics (for example, conversion on
  weekends only, revenue per converter, revenue above 100) and control the family-wise error with
  Holm's step-down method, which is never less powerful than Bonferroni.

:::challenge Build your own
Now design a study of your own at this level. Each idea comes with a lead: where to start, what to
read, and a first milestone.

1. **The CLT for dependent data.** Real measurements (server load minute by minute, stock returns,
   the steps of a Markov chain Monte Carlo sampler) are correlated, and then the SE of a mean is
   not $\sigma/\sqrt{n}$. *Lead:* simulate an AR(1) series $x_t = \phi x_{t-1} + \varepsilon_t$ and show
   that the variance of its mean is about $\frac{\sigma^2}{n}\cdot\frac{1+\phi}{1-\phi}$, where
   $\sigma^2$ is the variance of one $x_t$. First milestone: a table of naive versus true SEs for
   $\phi = 0, 0.5, 0.9$. Then implement the **batch means** method for estimating the SE from one
   long series, as used in MCMC diagnostics.
2. **Monitoring an A/B test continuously, safely.** Milestone 6 showed that peeking breaks
   p-values. *Lead:* start with Abraham Wald's sequential probability ratio test (SPRT) for a
   Bernoulli rate, then read "Always Valid Inference: Continuous Monitoring of A/B Tests" by Johari,
   Koomen, Pekelis and Walsh, which introduces the mixture SPRT behind several commercial
   experimentation platforms. First milestone: a simulation showing that your sequential test keeps
   its false-positive rate at 5% however often you look.
3. **Smaller experiments through variance reduction.** *Lead:* read "Improving the Sensitivity of
   Online Controlled Experiments by Utilizing Pre-Experiment Data" by Deng, Xu, Kohavi and Walker
   (the CUPED method). Extend the generator so that each user also has a pre-experiment spending
   figure correlated with their revenue, and adjust the metric by regression on it. First
   milestone: show by simulation that the adjusted estimator is unbiased and has a smaller SE, and
   compute how many fewer users the same power then needs. The book *Trustworthy Online Controlled
   Experiments* by Kohavi, Tang and Xu is the practitioner's guide to this whole area.
4. **Bandits instead of A/B tests.** An A/B test sends half of the users to the worse variant until
   the end. **Thompson sampling** sends each new user to a variant chosen with probability equal to
   the posterior probability that it is best, using exactly the Beta posteriors of lesson 7.
   *Lead:* "A Tutorial on Thompson Sampling" by Russo, Van Roy, Kazerouni, Osband and Wen. First
   milestone: three variants, Beta-Bernoulli Thompson sampling, and a plot of cumulative regret
   against a fixed equal split.
5. **Beyond the CLT: heavy tails and stable laws.** For Pareto data with shape between 1 and 2 the
   mean exists but the variance does not, and suitably scaled sums converge to a **stable
   distribution**, not a normal one. *Lead:* the "generalised central limit theorem"; `scipy.stats.levy_stable`
   provides stable distributions. First milestone: show that for shape 1.5 the spread of the sample
   mean shrinks like $n^{-1/3}$, not $n^{-1/2}$, by fitting a slope as in Part 1.
6. **Correcting the normal approximation.** The one-term **Edgeworth expansion** corrects $\Phi$ for
   the skewness $\gamma$ of the data:
   $P(Z_n \le z) \approx \Phi(z) - \frac{\gamma}{6\sqrt{n}}(z^2 - 1)\varphi(z)$. *Lead:* Peter Hall's
   *The Bootstrap and Edgeworth Expansion* explains it and why the bootstrap often beats the plain
   normal approximation. First milestone: for the exponential ($\gamma = 2$), compare $\Phi$ and the corrected CDF
   with the exact distribution of $Z_n$ (the mean of $n$ exponentials has a gamma distribution) and
   show that the correction makes the largest error several times smaller.
7. **Many tests at once.** Genomics and large-scale experimentation run thousands of tests.
   *Lead:* read Benjamini and Hochberg's 1995 paper "Controlling the False Discovery Rate: A
   Practical and Powerful Approach to Multiple Testing". First milestone: simulate 1,000 tests of
   which 10% have a real effect, and compare Bonferroni and Benjamini-Hochberg on true discoveries
   and on the false discovery proportion.
:::

## Reference solution

Only open this after you have a working study and analysis of your own. Compare the structure
(seeded generator, vectorised replications, error bars on every Monte Carlo number, an analysis
function validated by simulation) rather than the details.

:::solution Show a reference solution
**Part 1: `clt_study.py`** (plots omitted to keep it short; Milestone 3's hints describe them).

```python
import numpy as np
from scipy import stats

R = 10_000                                   # replications per (distribution, n)
NS = [1, 2, 5, 10, 30, 100, 300]
rng = np.random.default_rng(222)

# name: (sampler(size) -> array, mean, sd)
DISTS = {
    "uniform(0,1)":   (lambda size: rng.random(size), 0.5, np.sqrt(1 / 12)),
    "exponential(1)": (lambda size: rng.exponential(1.0, size), 1.0, 1.0),
    "bernoulli(0.1)": (lambda size: (rng.random(size) < 0.1).astype(float), 0.1, 0.3),
    "pareto(3)":      (lambda size: rng.pareto(3.0, size) + 1, 1.5, np.sqrt(0.75)),
}

def study(sampler, mu, sigma, n):
    x = sampler((R, n))
    means = x.mean(axis=1)
    z = (means - mu) / (sigma / np.sqrt(n))
    ks = stats.kstest(z, "norm").statistic
    upper = np.mean(z > 1.96)
    lower = np.mean(z < -1.96)
    if n >= 2:                                    # 95% t interval from each replication
        s = x.std(axis=1, ddof=1)
        half = stats.t.ppf(0.975, n - 1) * s / np.sqrt(n)
        cover = np.mean(np.abs(means - mu) <= half)
    else:
        cover = np.nan
    return ks, upper, lower, cover

mc_se = np.sqrt(0.025 * 0.975 / R)
print(f"R = {R}; SE of a tail estimate near 0.025 is {mc_se:.4f}; KS noise floor about {0.87 / np.sqrt(R):.4f}")
print(f"{'distribution':15s} {'n':>4s} {'KS':>7s} {'P(Z>1.96)':>10s} {'P(Z<-1.96)':>11s} {'t-cover':>8s}")
results = {}
for name, (sampler, mu, sigma) in DISTS.items():
    for n in NS:
        ks, up, lo, cov = study(sampler, mu, sigma, n)
        results[name, n] = ks
        print(f"{name:15s} {n:4d} {ks:7.4f} {up:10.4f} {lo:11.4f} {cov:8.4f}")

# How fast does the KS distance shrink? Fit log KS = a + b log n for the exponential.
n_arr = np.array(NS)
ks_arr = np.array([results["exponential(1)", n] for n in NS])
b, a = np.polyfit(np.log(n_arr), np.log(ks_arr), 1)
print(f"exponential: KS distance ~ n^{b:.2f} (theory: n^-0.5)")

# Berry-Esseen bound for the exponential: C * rho / sigma^3 / sqrt(n), C <= 0.4748
rho = stats.expon.expect(lambda x: abs(x - 1) ** 3)
for n in [10, 100]:
    print(f"n = {n}: Berry-Esseen bound {0.4748 * rho / np.sqrt(n):.4f}, observed KS {results['exponential(1)', n]:.4f}")

# Negative control: Cauchy sample means do not concentrate
for n in [1, 10, 100, 1000]:
    m = rng.standard_cauchy((R, n)).mean(axis=1)
    q1, q3 = np.percentile(m, [25, 75])
    print(f"Cauchy n = {n:4d}: interquartile range of the sample mean {q3 - q1:.3f} (stays near 2)")
```

Selected output (the full table has 28 rows):

```text
R = 10000; SE of a tail estimate near 0.025 is 0.0016; KS noise floor about 0.0087
distribution       n      KS  P(Z>1.96)  P(Z<-1.96)  t-cover
uniform(0,1)       5  0.0073     0.0230      0.0239   0.9366
exponential(1)     5  0.0611     0.0432      0.0008   0.8822
exponential(1)   100  0.0170     0.0303      0.0193   0.9394
exponential(1)   300  0.0127     0.0297      0.0217   0.9452
bernoulli(0.1)     2  0.4892     0.0102      0.0000   0.1819
bernoulli(0.1)   300  0.0501     0.0255      0.0164   0.9390
pareto(3)        100  0.0614     0.0357      0.0038   0.9017
pareto(3)        300  0.0324     0.0308      0.0080   0.9307
exponential: KS distance ~ n^-0.42 (theory: n^-0.5)
n = 10: Berry-Esseen bound 0.3625, observed KS 0.0357
n = 100: Berry-Esseen bound 0.1146, observed KS 0.0170
Cauchy n = 1000: interquartile range of the sample mean 2.024 (stays near 2)
```

What it shows:

* Symmetric, light-tailed data (uniform) are effectively normal by $n = 5$.
* Skewed data keep lopsided tails for a long time: for the exponential at $n = 100$ the upper tail
  is still 0.030 and the lower 0.019, although the KS distance is small. The t interval inherits
  this and undercovers (88% at $n = 5$).
* Bernoulli(0.1) is both skewed and discrete; small samples are often all zeros, which wrecks the
  t interval (18% coverage at $n = 2$).
* Pareto(3) has a finite variance, so the CLT holds, but its infinite third moment puts it outside
  Berry-Esseen and it converges slowest of all: 93% coverage even at $n = 300$.
* The fitted slope $-0.42$ is flatter than $-0.5$ because the last points sit near the noise floor;
  the Berry-Esseen bound holds but is about 7 to 10 times larger than the observed distance.
* The Cauchy control behaves exactly as lesson 5 predicts: averaging does nothing.

**Part 2: `ab_analysis.py`** (paste `make_experiment` from the specification above it).

```python
import numpy as np
from scipy import stats

ALPHA = 0.05

def analyse(df, alpha=ALPHA):
    A, B = df[df.variant == "A"], df[df.variant == "B"]
    na, nb = len(A), len(B)
    ka, kb = int(A.converted.sum()), int(B.converted.sum())
    pa, pb = ka / na, kb / nb
    pool = (ka + kb) / (na + nb)
    z = (pb - pa) / np.sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
    se = np.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
    return {"na": na, "nb": nb, "ka": ka, "kb": kb, "pa": pa, "pb": pb, "lift": pb - pa,
            "ci": (pb - pa - 1.96 * se, pb - pa + 1.96 * se), "z": z,
            "p": 2 * stats.norm.sf(abs(z)),
            "srm_p": stats.binomtest(na, na + nb, 0.5).pvalue}

df = make_experiment()
r = analyse(df)
print(f"users A {r['na']}, B {r['nb']}; sample ratio p = {r['srm_p']:.3f}")
print(f"conversion A {r['pa']:.4f}, B {r['pb']:.4f}; lift {r['lift']:+.4f} "
      f"(relative {r['lift'] / r['pa']:+.1%}); 95% CI [{r['ci'][0]:+.4f}, {r['ci'][1]:+.4f}]; "
      f"z = {r['z']:.2f}, p = {r['p']:.4f}")

# Bayesian answer
rng = np.random.default_rng(1)
post_a = rng.beta(1 + r["ka"], 1 + r["na"] - r["ka"], 200_000)
post_b = rng.beta(1 + r["kb"], 1 + r["nb"] - r["kb"], 200_000)
print(f"P(B > A | data) = {np.mean(post_b > post_a):.4f}; credible interval "
      f"{np.round(np.percentile(post_b - post_a, [2.5, 97.5]), 4)}")

# Secondary metric at the Bonferroni level alpha / 2
A, B = df[df.variant == "A"].revenue.values, df[df.variant == "B"].revenue.values
t = stats.ttest_ind(B, A, equal_var=False)
boot = (B[rng.integers(0, len(B), (5000, len(B)))].mean(axis=1)
        - A[rng.integers(0, len(A), (5000, len(A)))].mean(axis=1))
print(f"revenue per user A {A.mean():.3f}, B {B.mean():.3f}; Welch p = {t.pvalue:.4f} "
      f"(threshold {ALPHA / 2}); bootstrap 95% CI {np.round(np.percentile(boot, [2.5, 97.5]), 3)}")

# Power for the observed rates
za, zb = stats.norm.ppf(1 - ALPHA / 2), stats.norm.ppf(0.8)
need = (za + zb) ** 2 * (r["pa"] * (1 - r["pa"]) + r["pb"] * (1 - r["pb"])) / r["lift"] ** 2
print(f"users per group for 80% power: {int(np.ceil(need))}")

# Peeking: the p-value as the data arrived
print("p-value by day:", [round(float(analyse(df[df.day <= d])["p"]), 3) for d in range(14)])

# Validation by simulation
fp = np.mean([analyse(make_experiment(s, rate_b=0.050))["p"] < 0.05 for s in range(1000)])
truth = (0.057 - 0.050) * (1 + 0.25 * 4 / 14)
cis = [analyse(make_experiment(s))["ci"] for s in range(300)]
cover = np.mean([lo <= truth <= hi for lo, hi in cis])
print(f"A/A false-positive rate {fp:.3f} (SE {np.sqrt(0.05 * 0.95 / 1000):.3f}); "
      f"CI coverage {cover:.3f} over 300 datasets")
```

Output:

```text
users A 12033, B 11967; sample ratio p = 0.675
conversion A 0.0553, B 0.0628; lift +0.0074 (relative +13.4%); 95% CI [+0.0014, +0.0134]; z = 2.43, p = 0.0149
P(B > A | data) = 0.9928; credible interval [0.0015 0.0134]
revenue per user A 3.075, B 3.393; Welch p = 0.1781 (threshold 0.025); bootstrap 95% CI [-0.154  0.786]
users per group for 80% power: 15890
p-value by day: [0.618, 0.619, 0.903, 0.368, 0.194, 0.038, 0.093, 0.121, 0.028, 0.01, 0.007, 0.026, 0.041, 0.015]
A/A false-positive rate 0.057 (SE 0.007); CI coverage 0.953 over 300 datasets
```

How to read it:

* The split is fine (p = 0.68), so the experiment can be trusted.
* B's conversion lift is significant ($p = 0.015 < 0.05$) and the Bayesian analysis agrees: B is
  better with probability 0.993. But the interval for the lift runs from 0.14 to 1.34 percentage
  points: we are confident B helps, not sure by how much.
* Revenue per user is higher for B too, but not significantly at the planned level; the t-test and
  bootstrap agree (both intervals include 0). Zero-inflated, skewed revenue needs far more users
  than conversion does.
* At these rates 80% power needs about 15,900 users per group; with 12,000 the test was
  underpowered and had a fair chance of missing a lift of this size.
* Peeking would have "shipped" B on day 5 at $p = 0.038$; the p-value then rose above 0.05 again for
  two days. Here the final answer happens to agree, but the early stop would have been luck, not
  evidence.
* The validation shows the analysis behaves as advertised: 5.7% false positives (within two SEs of
  5%) and 95% coverage.
:::
