---
title: "Statistics for noisy measurements"
minutes: 120
objectives:
  - "Build confidence intervals for differences, including Welch and bias-corrected accelerated (BCa) bootstrap intervals"
  - "Run exact and Monte Carlo permutation tests, including the sign-flip test for paired data"
  - "Report effect sizes (raw, standardised and probability of superiority) alongside p-values"
  - "Control false positives across many comparisons with Bonferroni, Holm and Benjamini-Hochberg"
  - "Compare two classifiers on one test set with McNemar's test, and choose the right unit of replication"
---

Your new model scores 76.3% on the benchmark; the published baseline scores 75.8%. You trained it
with five random seeds and the five scores range from 75.1% to 77.4%. Is the half-point gain real?
A week later you evaluate the model on 40 benchmark tasks and it is "significantly better" on 6
of them. Is that a result, or what you would expect from luck alone? These are the everyday
statistical questions of computer science research, and the tools of math-222 (confidence
intervals, tests, the bootstrap) answer them only if they are matched to the structure of the
data: few replicates, skewed noise, pairing, many simultaneous comparisons. This lesson builds
that matched toolkit, and insists on one habit throughout: **always report how big an effect is
and how uncertain that size is, not just whether a test crossed 0.05.**

## Intervals for a difference

The first thing to report about a comparison is the estimated difference with a confidence interval.
For two independent groups with sizes $n_1, n_2$, sample means $\bar x_1, \bar x_2$ and sample
variances $s_1^2, s_2^2$, the difference $\bar x_2 - \bar x_1$ has estimated standard error

$$
\widehat{\mathrm{SE}} = \sqrt{\frac{s_1^2}{n_1} + \frac{s_2^2}{n_2}} .
$$

The textbook two-sample $t$-test assumes equal variances in the two groups. Two systems rarely have
equal noise (an optimised build is often both faster and less variable), so use **Welch's $t$-test**,
which does not assume it. Welch's statistic $t = (\bar x_2 - \bar x_1)/\widehat{\mathrm{SE}}$ is not exactly
$t$-distributed, but it is well approximated by a $t$ distribution with the
**Welch-Satterthwaite** degrees of freedom

$$
\nu = \frac{\left(\dfrac{s_1^2}{n_1} + \dfrac{s_2^2}{n_2}\right)^2}
{\dfrac{(s_1^2/n_1)^2}{n_1 - 1} + \dfrac{(s_2^2/n_2)^2}{n_2 - 1}},
$$

found by matching the first two moments of $\widehat{\mathrm{SE}}^2$ to a scaled $\chi^2_\nu$ variable.
The 95% interval is $\bar x_2 - \bar x_1 \pm t_{\nu, 0.975}\,\widehat{\mathrm{SE}}$. When the data are
paired (lesson 1), use the one-sample interval on the differences instead.

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(5)
old = rng.normal(120.0, 6.0, 12)      # ms, noisy old build
new = rng.normal(114.0, 2.0, 15)      # ms, faster and steadier new build

v1, v2 = old.var(ddof=1) / old.size, new.var(ddof=1) / new.size
se = np.sqrt(v1 + v2)
nu = (v1 + v2) ** 2 / (v1**2 / (old.size - 1) + v2**2 / (new.size - 1))
diff = new.mean() - old.mean()
h = stats.t.ppf(0.975, nu) * se
print(f"difference {diff:.2f} ms, Welch df {nu:.1f}, 95% CI [{diff - h:.2f}, {diff + h:.2f}]")

res = stats.ttest_ind(new, old, equal_var=False)
print("scipy Welch:", res.confidence_interval(0.95), " p =", round(res.pvalue, 5))
print("pooled-variance df would be", old.size + new.size - 2)
```

The Welch degrees of freedom (about 13) are much lower than the pooled 25, because most of the
uncertainty comes from the small, noisy group. The $t$ interval relies on the central limit theorem
to make the means approximately normal; with a dozen observations of strongly skewed data (timings,
lesson 2) that approximation can be poor, which brings us back to the bootstrap.

## The bootstrap, done properly

In math-222 lesson 6 you met the **percentile bootstrap**: resample, recompute, take the 2.5th and
97.5th percentiles. It is simple, and it is not very accurate when the statistic's sampling
distribution is skewed or its estimate is biased, which is exactly the situation where you reach
for the bootstrap. Bradley Efron's **bias-corrected and accelerated (BCa)** interval fixes both
problems by moving the percentiles it reads off.

Let $\hat\theta$ be the statistic on the data and $\theta^*_1, \dots, \theta^*_B$ the bootstrap
replicates.

* The **bias correction** $z_0 = \Phi^{-1}\big(\#\{\theta^*_b < \hat\theta\}/B\big)$ measures how far the
  middle of the bootstrap distribution is from $\hat\theta$. If half the replicates fall below
  $\hat\theta$, $z_0 = 0$.
* The **acceleration** $a$ measures how fast the standard error of $\hat\theta$ changes with the true
  value, which shows up as skewness. It is estimated with the **jackknife**: let $\hat\theta_{(i)}$ be the
  statistic with observation $i$ left out and $\bar\theta_{(\cdot)}$ their mean; then

$$
a = \frac{\sum_i \big(\bar\theta_{(\cdot)} - \hat\theta_{(i)}\big)^3}
{6\Big[\sum_i \big(\bar\theta_{(\cdot)} - \hat\theta_{(i)}\big)^2\Big]^{3/2}} .
$$

* For a $1 - \alpha$ interval, instead of the $\alpha/2$ and $1 - \alpha/2$ percentiles, read off the
  percentiles
$$
\alpha_{1,2} = \Phi\!\left(z_0 + \frac{z_0 + z_{\alpha/2,\,1-\alpha/2}}{1 - a\,(z_0 + z_{\alpha/2,\,1-\alpha/2})}\right).
$$

With $z_0 = a = 0$ these reduce to the plain percentiles. The theory (Efron, 1987) shows BCa
intervals are **second-order accurate**: their coverage error shrinks like $1/n$ rather than the
$1/\sqrt n$ of the percentile and standard intervals. `scipy.stats.bootstrap` computes BCa by
default. Here is a small simulation comparing the coverage of three 95% intervals for the mean of
skewed (exponential) data:

```python run
import numpy as np
from scipy import stats

def bca(x, stat, B, rng, conf=0.95):
    n = x.size
    theta = stat(x)
    boot = stat(x[rng.integers(0, n, (B, n))], axis=1)
    z0 = stats.norm.ppf(np.mean(boot < theta))
    jack = stat(np.tile(x, (n, 1))[~np.eye(n, dtype=bool)].reshape(n, n - 1), axis=1)
    dev = jack.mean() - jack
    a = np.sum(dev**3) / (6 * np.sum(dev**2) ** 1.5)
    z = stats.norm.ppf([(1 - conf) / 2, (1 + conf) / 2])
    alphas = stats.norm.cdf(z0 + (z0 + z) / (1 - a * (z0 + z)))
    return np.quantile(boot, alphas), boot

def sd(x, axis=None):
    return np.std(x, axis=axis, ddof=1)

rng = np.random.default_rng(0)
n, reps, B = 15, 1000, 2000            # the exponential(1) has mean 1 and standard deviation 1
cover = {"mean, t interval": 0, "mean, percentile": 0, "mean, BCa": 0,
         "sd, percentile": 0, "sd, BCa": 0}
for _ in range(reps):
    x = rng.exponential(1.0, n)
    h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
    cover["mean, t interval"] += x.mean() - h <= 1 <= x.mean() + h
    for name, f in [("mean", np.mean), ("sd", sd)]:
        (lo, hi), boot = bca(x, f, B, rng)
        cover[f"{name}, BCa"] += lo <= 1 <= hi
        plo, phi = np.quantile(boot, [0.025, 0.975])
        cover[f"{name}, percentile"] += plo <= 1 <= phi
for k, v in cover.items():
    print(f"{k:17s} coverage {v / reps:.3f}")
```

None of the intervals reaches the promised 95% with only 15 skewed observations. For the mean, the
$t$ interval does about as well as either bootstrap. For the standard deviation, where there is no
simple formula, the difference is large: BCa covers the truth noticeably more often than the
percentile interval, which misses badly. Rerun with `n = 40` and every interval moves closer to 95%,
BCa fastest. No method can conjure information that 15 points do not contain, so with small samples
state the method and treat the interval as approximate.

:::important Resample the right unit
The bootstrap assumes the resampled units are independent draws from the population your claim is
about. If you trained 5 models with different seeds and evaluated each on 10,000 test examples,
resampling the 50,000 predictions treats them as independent and ignores seed-to-seed variation;
the interval will be far too narrow for a claim about the *training method*. Resample seeds (and,
for a claim that also covers test-set sampling, resample seeds and then examples within each, a
**hierarchical bootstrap**). Xavier Bouthillier and colleagues, in *Accounting for Variance in
Machine Learning Benchmarks* (2021), show that data splits, initialisation and hyperparameter search
each contribute variance of the same order as many published improvements.
:::

## Permutation tests

A **permutation test** builds the null distribution of a statistic from the data themselves. The
justification is **exchangeability**: if the null hypothesis says the treatment has no effect, then
the labels "A" and "B" are arbitrary, and every relabelling of the units was equally likely to have
produced the data. Compute the statistic for every relabelling (or many random ones); the p-value
is the fraction at least as extreme as the observed one.

When the labels were assigned by your own randomisation (lesson 1), the test is exactly valid
**because of the design**, with no assumption about normality, equal variances or the shape of the
noise. Fisher called this a **randomisation test**; it is the strongest argument for randomising.

For paired data the relabelling swaps the two measurements within a pair, which flips the sign of
the difference. The **sign-flip test** therefore compares the observed mean difference with the
means of all $2^n$ sign patterns $\pm d_1, \dots, \pm d_n$. With 10 pairs that is only 1,024 patterns,
so the test can be **exact**. For larger problems, draw $R$ random relabellings and use

$$
p = \frac{1 + \#\{\text{relabellings at least as extreme}\}}{1 + R},
$$

which counts the observed labelling as one of the possibilities. This guarantees the test is valid
(never rejects more than $\alpha$ of the time under the null) and never reports an impossible $p = 0$.

:::example Five seeds, or eight?
**Problem.** Models A and B were trained on the same 8 seeds. Is B better, by how much, and how
sure are we?

**Plan.** Paired design, so work with per-seed differences. Report the mean difference with a
paired $t$ interval and a BCa bootstrap interval, and test with the exact sign-flip test.

**Solution.**

```python run
import itertools
import numpy as np
from scipy import stats

A = np.array([75.9, 76.8, 74.9, 76.1, 75.5, 77.0, 75.2, 76.4])
B = np.array([76.6, 77.1, 75.8, 76.0, 76.3, 77.9, 75.4, 77.2])
d = B - A
print("differences:", d, " mean", round(d.mean(), 3))

ci_t = stats.ttest_1samp(d, 0).confidence_interval(0.95)
np.random.seed(0)
ci_bca = stats.bootstrap((d,), np.mean, method="BCa", n_resamples=20_000).confidence_interval
print(f"paired t 95% CI   [{ci_t.low:.3f}, {ci_t.high:.3f}]")
print(f"BCa bootstrap CI  [{ci_bca.low:.3f}, {ci_bca.high:.3f}]")

signs = np.array(list(itertools.product([-1, 1], repeat=d.size)))   # all 256 patterns
null_means = signs @ d / d.size
p_exact = np.mean(np.abs(null_means) >= abs(d.mean()) - 1e-12)
print("exact sign-flip p-value:", p_exact, f"({int(round(p_exact * 256))} of 256 patterns)")
print("paired t-test p-value:  ", round(stats.ttest_rel(B, A).pvalue, 5))
print("B beats A on", np.sum(d > 0), "of", d.size, "seeds")
```

1. The mean improvement is about 0.55 points.
2. Both intervals exclude 0 and agree roughly: the improvement is somewhere between about 0.25 and
   0.8 or 0.9 points.
3. The exact sign-flip test gives $p \approx 0.016$: only 4 of the 256 sign patterns produce a mean at
   least as large in absolute value. The test needs no normality assumption, only that the seeds
   were assigned to both models alike.

**Check.** The answer for a paper is a sentence, not a p-value: "B improves accuracy by 0.55 points
(95% CI 0.25 to 0.88 by a paired $t$ interval over 8 seeds; exact sign-flip test $p = 0.016$), and beats A on 7 of 8
seeds." With only 5 seeds the smallest possible exact two-sided p-value would be $2/32 = 0.0625$, so
no result could ever be significant at 0.05: a design that cannot succeed.
:::

## Effect sizes

A p-value mixes two things: how big the effect is and how much data you have. With enough data any
nonzero effect becomes "significant", and with too little data nothing does. An **effect size**
separates out the first. Report, in order of usefulness:

1. **The raw effect in the units the reader cares about**, with its interval: "0.55 accuracy points",
   "12 ms lower median latency", "1.8 times faster". This is almost always the best effect size.
2. **A standardised mean difference** when the units are arbitrary or you are comparing across
   studies. **Cohen's $d$** divides the difference by the pooled standard deviation
   $s_p = \sqrt{((n_1 - 1)s_1^2 + (n_2 - 1)s_2^2)/(n_1 + n_2 - 2)}$. It is biased upwards in small
   samples; **Hedges' $g$** multiplies it by $J = 1 - 3/(4(n_1 + n_2 - 2) - 1)$. For paired data, $d_z$
   divides the mean difference by the standard deviation of the differences. Jacob Cohen's
   conventions (0.2 small, 0.5 medium, 0.8 large) came from behavioural science; they mean little for
   benchmark timings, where the noise can be tiny and $d = 30$ for an irrelevant 0.1% change.
3. **The probability of superiority** $P(X_B > X_A)$: the chance that a random run of B beats a random
   run of A. It is estimated by the fraction of all $n_1 n_2$ pairs in which B wins (ties counted as
   half), which equals the Mann-Whitney $U$ statistic divided by $n_1 n_2$ and the area under the ROC
   curve separating the groups. In software engineering it is known as the **Vargha-Delaney $A$**
   statistic. It is scale-free, robust to outliers and easy to explain.

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(2)
a = rng.lognormal(np.log(100), 0.10, 30)     # run times of A
b = rng.lognormal(np.log(95), 0.10, 30)      # B is about 5% faster

n1, n2 = a.size, b.size
sp = np.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2))
d = (a.mean() - b.mean()) / sp                       # positive: B is faster
g = d * (1 - 3 / (4 * (n1 + n2 - 2) - 1))
ps = np.mean(b[:, None] < a[None, :]) + 0.5 * np.mean(b[:, None] == a[None, :])
u = stats.mannwhitneyu(a, b).statistic               # counts pairs with a > b
print(f"ratio of medians: {np.median(b) / np.median(a):.3f}")
print(f"Cohen's d = {d:.2f}, Hedges' g = {g:.2f}")
print(f"P(a random B run is faster than a random A run) = {ps:.3f}  (U / n1 n2 = {u / (n1 * n2):.3f})")
```

## Many comparisons

Test 40 benchmarks at $\alpha = 0.05$ when nothing really changed, and you expect two "significant"
results. Two ways of controlling this are standard.

The **family-wise error rate** (FWER) is the probability of *any* false positive among $m$ tests.
**Bonferroni** tests each at $\alpha/m$; by the union bound,
$P(\bigcup_i \{\text{false rejection } i\}) \le \sum_i \alpha/m \le \alpha$, whatever the dependence between tests.
**Holm's step-down** procedure is uniformly more powerful and controls FWER just as strictly: sort the
p-values $p_{(1)} \le \dots \le p_{(m)}$, and reject $H_{(1)}, H_{(2)}, \dots$ for as long as
$p_{(i)} \le \alpha/(m - i + 1)$, stopping at the first failure. (The first test faces Bonferroni's
threshold; once it is rejected there are at most $m - 1$ true nulls left, so the next can use
$\alpha/(m-1)$, and so on.) There is no reason to use plain Bonferroni instead of Holm.

When you test many hypotheses and expect a fair number of real effects, insisting on *no* false
positive is too strict. The **false discovery rate** (FDR) is the expected fraction of false
positives among the hypotheses you reject. The **Benjamini-Hochberg** (BH) procedure (1995) controls
it at level $q$ for independent (and positively dependent) tests: find the largest $k$ with
$p_{(k)} \le kq/m$ and reject $H_{(1)}, \dots, H_{(k)}$. It is a **step-up** procedure: it scans from the
largest p-value down, so a single p-value can be rescued by later ones.

```python run
import numpy as np
from scipy import stats

def holm(p, alpha=0.05):
    p = np.asarray(p); m = p.size
    order = np.argsort(p)
    reject = np.zeros(m, bool)
    for i, idx in enumerate(order):
        if p[idx] <= alpha / (m - i):
            reject[idx] = True
        else:
            break
    return reject

def bh(p, q=0.05):
    p = np.asarray(p); m = p.size
    order = np.argsort(p)
    passed = p[order] <= q * np.arange(1, m + 1) / m
    k = np.nonzero(passed)[0].max() + 1 if passed.any() else 0
    reject = np.zeros(m, bool)
    reject[order[:k]] = True
    return reject

rng = np.random.default_rng(1)
m, m_true, n, reps = 100, 10, 10, 300
is_real = np.arange(m) < m_true
stats_ = {k: np.zeros(3) for k in ["none", "Bonferroni", "Holm", "BH"]}
for _ in range(reps):
    a = rng.normal(0, 1, (m, n))
    b = rng.normal(0, 1, (m, n)) + 1.5 * is_real[:, None]   # 10 benchmarks really improve
    p = stats.ttest_ind(b, a, axis=1).pvalue
    for name, rej in [("none", p <= 0.05), ("Bonferroni", p <= 0.05 / m),
                      ("Holm", holm(p)), ("BH", bh(p))]:
        fp, tp = np.sum(rej & ~is_real), np.sum(rej & is_real)
        stats_[name] += [fp, tp, fp / max(fp + tp, 1)]
print(f"{'method':11s} {'false pos':>9s} {'true pos':>9s} {'FDR':>6s}   (averages over {reps} studies)")
for name, (fp, tp, fdr) in stats_.items():
    print(f"{name:11s} {fp / reps:9.2f} {tp / reps:9.2f} {fdr / reps:6.3f}")
```

Without correction, about 4.5 of the 90 null benchmarks come out "significant" in every study, about
a third of all discoveries. Bonferroni and Holm almost never produce a false positive but find only about a quarter of the 10
real effects (each test has just 10 runs per group, and must clear $p \le 0.0005$); BH finds nearly
twice as many while keeping the false fraction under its 5% target.
Which to use depends on the cost of an error. For the headline claim of a paper ("our method is
better"), make it **one pre-registered primary comparison** (lesson 1), so no correction is needed.
For a table of 40 benchmarks, say which procedure you used; `scipy.stats.false_discovery_control`
computes BH-adjusted p-values.

## Comparing classifiers on one test set

A classifier's accuracy on $n$ test examples is a proportion, with standard error
$\sqrt{p(1 - p)/n}$: on 1,000 examples at 85% accuracy that is 1.1 points, so a 95% interval is about
±2.2 points (use the Wilson interval from math-222 for accuracies near 0 or 1). Two models evaluated
on the *same* examples are paired, and the right test looks only at the examples where they
disagree. Let $b$ be the number A got right and B got wrong, and $c$ the reverse. Under the null
hypothesis that the two models are equally accurate, each disagreement is equally likely to go
either way, so $b \sim \operatorname{Bin}(b + c, 1/2)$. This is **McNemar's test**; with small counts use
the exact binomial version. Thomas Dietterich's study *Approximate Statistical Tests for Comparing
Supervised Classification Learning Algorithms* (1998) found it to have acceptable error rates where
several popular alternatives did not.

:::example Is 86.2% better than 85.0%?
**Problem.** On a test set of 1,000 examples, model A is correct on 850 and model B on 862. They
disagree on 68 examples: A right and B wrong on 28, A wrong and B right on 40. Is B better?

**Plan.** Paired comparison on the same examples: McNemar's exact test on $b = 28$, $c = 40$. For
contrast, also run the unpaired two-proportion test, which (wrongly) treats the two accuracies as
independent.

**Solution.**

```python run
import numpy as np
from scipy import stats

b, c, n = 28, 40, 1000
p_mcnemar = stats.binomtest(b, b + c, 0.5).pvalue
print(f"McNemar exact p = {p_mcnemar:.3f}")

# Unpaired two-proportion z-test (ignores that both models saw the same examples)
pa, pb = 850 / n, 862 / n
pool = (850 + 862) / (2 * n)
z = (pb - pa) / np.sqrt(pool * (1 - pool) * 2 / n)
print(f"unpaired z-test p = {2 * stats.norm.sf(abs(z)):.3f}")

diff = (c - b) / n
se = np.sqrt(b + c - (c - b) ** 2 / n) / n        # SE of a paired difference in proportions
print(f"accuracy gain {100 * diff:.1f} points, approx 95% CI "
      f"[{100 * (diff - 1.96 * se):.2f}, {100 * (diff + 1.96 * se):.2f}]")
```

1. The gain is $(40 - 28)/1000 = 1.2$ points.
2. McNemar's p-value is about 0.18; the paired interval for the gain runs from about $-0.4$ to $+2.8$
   points.
3. The unpaired test gives a larger p-value (about 0.45), because it charges the comparison for the
   uncertainty of each accuracy separately, ignoring that 932 of the examples were classified
   identically.

**Check.** Neither test supports "B is better". With only 68 disagreements, a 40-to-28 split is well
within luck. To detect a 1-point gain reliably you would need a larger test set, or several test
sets, or (for a claim about training methods) several seeds per model. And remember the unit:
McNemar's test treats the *test examples* as the random sample, so it says nothing about whether
retraining with another seed would give the same ranking.
:::

:::warning Common mistakes
1. **A p-value without an effect size.** Report the difference, in meaningful units, with its
   interval. "Significant" is not a size.
2. **The wrong unit of replication.** Bootstrapping or testing over test examples when the claim is
   about a training method; many timings of one binary when the claim is about the software.
3. **Ignoring pairing**, or Student's equal-variance $t$-test on groups with very different noise. Use
   paired methods for paired designs and Welch otherwise.
4. **Testing many things and reporting the winners** without a multiple-comparison procedure, or
   without saying how many things were tested.
5. **"Not significant" read as "no difference".** A wide interval that includes 0 means the
   experiment could not tell; check whether it also includes effects you would care about.
6. **Permutation tests on non-exchangeable data**, such as time series with drift, where shuffling
   destroys structure that exists under the null too.
7. **Monte Carlo p-values of exactly 0.** Use $(1 + \#)/(1 + R)$.
:::

:::quiz Quick check
- q: "Ten pairs are compared with an exact sign-flip test, and all ten differences are positive. What is the two-sided p-value?"
  options: ["$1/1024$", "$2/1024$", "$10/1024$", "0"]
  answer: B
  solution: |
    1. There are $2^{10} = 1024$ equally likely sign patterns under the null.
    2. The observed pattern (all positive) gives the largest possible mean; all negative gives the most negative.
    3. Two patterns are at least as extreme in absolute value, so $p = 2/1024 \approx 0.002$.
    4. It can never be 0: the observed pattern is one of the possibilities.
- q: "Twenty benchmarks give sorted p-values 0.002, 0.004, 0.02, and all the others are above 0.1. Using Holm's procedure at $\\alpha = 0.05$, which hypotheses are rejected?"
  options: ["Only the one with $p = 0.002$", "The two with $p = 0.002$ and $p = 0.004$", "The three smallest", "None"]
  answer: A
  solution: |
    1. Holm's thresholds are $0.05/20 = 0.0025$, then $0.05/19 \approx 0.00263$, then $0.05/18 \approx 0.00278$, and so on.
    2. $p_{(1)} = 0.002 \le 0.0025$: reject.
    3. $p_{(2)} = 0.004 > 0.00263$: stop. Nothing after the first failure is rejected.
    4. So only the first is rejected (A). For comparison, Benjamini-Hochberg at $q = 0.05$ uses thresholds $0.0025k$: $0.002 \le 0.0025$ and $0.004 \le 0.005$ pass, $0.02 > 0.0075$ fails, so BH would reject two (B), because it controls a weaker error rate.
- q: "Which statements about the Benjamini-Hochberg procedure are true? Select all that apply."
  type: multi
  options: ["It controls the expected fraction of false discoveries among rejections", "It guarantees no false positive with probability $1 - q$", "It is at least as powerful as Bonferroni at the same nominal level", "It compares $p_{(k)}$ with $kq/m$"]
  answer: [A, C, D]
  solution: |
    1. A: that is the definition of the false discovery rate it controls.
    2. B describes family-wise error control (Bonferroni, Holm), which BH does not provide.
    3. C: BH's threshold for the smallest p-value is $q/m$, the Bonferroni threshold, and the others are larger, so it rejects everything Bonferroni does and possibly more.
    4. D: yes, it finds the largest $k$ with $p_{(k)} \le kq/m$.
- q: "Two classifiers are evaluated on the same 500 examples. Which numbers does McNemar's test use?"
  options: ["The two accuracies", "Only the examples on which exactly one classifier is correct", "All 500 per-example results, through a $t$-test", "The examples both classifiers get wrong"]
  answer: B
  solution: |
    1. Examples both get right or both get wrong carry no information about which is better.
    2. McNemar's test uses the discordant counts $b$ and $c$ and tests $b \sim \mathrm{Bin}(b + c, 1/2)$.
    3. A ignores the pairing; C is not McNemar's test; D is only part of the concordant examples.
:::

## Exercises

:::exercise [easy] Hedges' g
Write `hedges_g(a, b)` returning Hedges' $g$ for the difference `mean(b) - mean(a)`, using the pooled
standard deviation and the small-sample correction $J = 1 - 3/(4(n_1 + n_2 - 2) - 1)$.

```python starter
import numpy as np

def hedges_g(a, b):
    pass
```

```python tests
import numpy as np, math
a, b = [1, 2, 3, 4], [3, 4, 5, 6]
sp = np.std(a, ddof=1)
assert math.isclose(hedges_g(a, b), 2 / sp * (1 - 3 / (4 * 6 - 1))), hedges_g(a, b)
assert math.isclose(hedges_g(b, a), -hedges_g(a, b)), "swapping the groups flips the sign"
rng = np.random.default_rng(0)
x, y = rng.normal(0, 1, 5000), rng.normal(0.5, 1, 5000)
assert abs(hedges_g(x, y) - 0.5) < 0.05
```

:::solution
```python
import numpy as np

def hedges_g(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n1, n2 = a.size, b.size
    sp = np.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2))
    d = (b.mean() - a.mean()) / sp
    return float(d * (1 - 3 / (4 * (n1 + n2 - 2) - 1)))
```
The pooled variance weights each group's variance by its degrees of freedom. The correction factor
$J$ removes most of the upward bias of $d$, which matters at the small sample sizes typical of seed
studies (with 4 + 4 runs, $J \approx 0.87$) and vanishes for large samples.
:::
:::

:::exercise [easy] Probability of superiority
Write `prob_superiority(a, b)` returning the estimated probability that a random value from `b` is
larger than a random value from `a`, counting ties as one half.

```python starter
import numpy as np

def prob_superiority(a, b):
    pass
```

```python tests
import numpy as np, math
from scipy import stats
assert prob_superiority([1, 2], [3, 4]) == 1.0
assert prob_superiority([3, 4], [1, 2]) == 0.0
assert prob_superiority([1, 2, 3], [1, 2, 3]) == 0.5
rng = np.random.default_rng(1)
a, b = rng.normal(0, 1, 40), rng.normal(0.5, 1, 50)
u = stats.mannwhitneyu(b, a).statistic
assert math.isclose(prob_superiority(a, b), u / (40 * 50)), "equals the Mann-Whitney U over n1*n2"
```

:::solution
```python
import numpy as np

def prob_superiority(a, b):
    a, b = np.asarray(a), np.asarray(b)
    wins = (b[:, None] > a[None, :]).mean()
    ties = (b[:, None] == a[None, :]).mean()
    return float(wins + 0.5 * ties)
```
Broadcasting compares every value of `b` with every value of `a` at once (an $n_2 \times n_1$ table).
The result is the Mann-Whitney $U$ statistic divided by the number of pairs, so the Mann-Whitney test
is a test of whether this probability is 1/2. For very large samples, compute it from ranks instead
of the full table.
:::
:::

:::exercise [medium] Holm's procedure
Write `holm(pvals, alpha=0.05)` returning a list of booleans, in the original order, saying which
hypotheses Holm's step-down procedure rejects.

```python starter
import numpy as np

def holm(pvals, alpha=0.05):
    pass
```

```python tests
assert holm([0.002, 0.004, 0.02] + [0.5] * 17) == [True] + [False] * 19
assert holm([0.01, 0.04, 0.02], alpha=0.05) == [True, True, True], "0.01<=0.05/3, 0.02<=0.05/2, 0.04<=0.05/1"
assert holm([0.01, 0.04, 0.03]) == [True, False, False], "0.03 > 0.05/2, so stop"
assert holm([0.04, 0.01, 0.02]) == [True, True, True], "order of the input must not matter"
assert holm([0.02, 0.03, 0.04]) == [False, False, False], "stops at the first failure"
assert holm([0.001, 0.3, 0.0001, 0.02]) == [True, False, True, True]
```

:::hint
Sort the indices by p-value with `np.argsort`. Walk through them with a counter `i` from 0; the
threshold for the `i`-th smallest is `alpha / (m - i)`. Stop at the first p-value above its threshold.
:::

:::solution
```python
import numpy as np

def holm(pvals, alpha=0.05):
    p = np.asarray(pvals, float)
    m = p.size
    reject = [False] * m
    for i, idx in enumerate(np.argsort(p)):
        if p[idx] <= alpha / (m - i):
            reject[idx] = True
        else:
            break
    return reject
```
Trace `[0.001, 0.3, 0.0001, 0.02]` by hand: sorted, the p-values are 0.0001, 0.001, 0.02, 0.3 with
thresholds $0.05/4 = 0.0125$, $0.05/3 \approx 0.0167$, $0.05/2 = 0.025$ and $0.05/1 = 0.05$. The first three
pass and 0.3 fails, so the result is `[True, False, True, True]`. Note that 0.02 would fail plain
Bonferroni ($0.02 > 0.0125$) but passes Holm: that is the extra power. The `break` is essential:
once one hypothesis survives, all larger p-values survive too, even if one of them happens to fall
below its own threshold, as `[0.02, 0.03, 0.04]` shows ($0.04 \le 0.05$, yet it is not rejected).
:::
:::

:::exercise [medium] McNemar's exact test
Write `mcnemar(y, pred_a, pred_b)` that returns `(b, c, p)`: `b` is the number of examples where A is
correct and B wrong, `c` the reverse, and `p` the two-sided exact McNemar p-value (use
`scipy.stats.binomtest`). If the models never disagree, return `p = 1.0`.

```python starter
import numpy as np
from scipy import stats

def mcnemar(y, pred_a, pred_b):
    pass
```

```python tests
import numpy as np, math
from scipy import stats
y  = np.array([0, 1, 1, 0, 1, 1, 0, 0])
pa = np.array([0, 1, 0, 0, 1, 0, 1, 0])
pb = np.array([0, 1, 1, 1, 1, 1, 0, 0])
b, c, p = mcnemar(y, pa, pb)
assert (b, c) == (1, 3), (b, c)
assert math.isclose(p, stats.binomtest(1, 4, 0.5).pvalue)
assert mcnemar(y, pa, pa) == (0, 0, 1.0)
rng = np.random.default_rng(0)
yy = rng.integers(0, 2, 2000)
a = np.where(rng.random(2000) < 0.80, yy, 1 - yy)
bb = np.where(rng.random(2000) < 0.85, yy, 1 - yy)
b2, c2, p2 = mcnemar(yy, a, bb)
assert c2 > b2 and p2 < 0.01
```

:::solution
```python
import numpy as np
from scipy import stats

def mcnemar(y, pred_a, pred_b):
    y, pa, pb = map(np.asarray, (y, pred_a, pred_b))
    ok_a, ok_b = pa == y, pb == y
    b = int(np.sum(ok_a & ~ok_b))
    c = int(np.sum(~ok_a & ok_b))
    p = 1.0 if b + c == 0 else float(stats.binomtest(b, b + c, 0.5).pvalue)
    return b, c, p
```
Only the discordant examples carry information about which model is better. Under the null, each
of the $b + c$ disagreements is a fair coin flip, so the exact test is a binomial test. Note that the
accuracies of A and B themselves never appear.
:::
:::

:::exercise [hard] An exact sign-flip test
Write `sign_flip_p(d)` returning the exact two-sided p-value of the sign-flip test for paired
differences `d` (at most 20 values): the fraction of all $2^n$ sign patterns whose mean has absolute
value at least that of the observed mean. Vectorise it: build the whole matrix of sign patterns
with numpy rather than looping in Python.

```python starter
import numpy as np

def sign_flip_p(d):
    pass
```

```python tests
import numpy as np, math
from scipy import stats
assert math.isclose(sign_flip_p([1.0] * 10), 2 / 1024)
assert math.isclose(sign_flip_p([1, -1, 2, -2]), 1.0)
d = np.array([0.7, 0.3, 0.9, -0.1, 0.8, 0.9, 0.2, 0.8])
ref = stats.permutation_test((d,), lambda x, axis: np.mean(x, axis=axis),
                             permutation_type="samples", n_resamples=np.inf).pvalue
assert math.isclose(sign_flip_p(d), ref, rel_tol=1e-9), (sign_flip_p(d), ref)
assert math.isclose(sign_flip_p(d), 4 / 256)
```

:::hint
Row $k$ of the pattern matrix can be read off the binary digits of $k$:
`(np.arange(2**n)[:, None] >> np.arange(n)) & 1` gives a 0/1 matrix; map it to $\pm 1$. Then
`signs @ d / n` is the vector of all null means. Compare with a tiny tolerance to avoid
floating-point ties being missed.
:::

:::solution
```python
import numpy as np

def sign_flip_p(d):
    d = np.asarray(d, float)
    n = d.size
    bits = (np.arange(2**n)[:, None] >> np.arange(n)) & 1
    signs = 2 * bits - 1
    null = signs @ d / n
    obs = abs(d.mean())
    return float(np.mean(np.abs(null) >= obs - 1e-12))
```
The pattern with all signs positive is the observed data, so it is always counted and the p-value is
at least $1/2^n$ (two-sided, at least $2/2^n$). The tolerance matters: `null` contains the observed
mean computed by a different sum order, which can differ in the last bit. For $n$ above about 20 the
matrix becomes too big ($2^{20}$ rows); switch to random sign patterns and the $(1 + \#)/(1 + R)$ rule.
:::
:::

:::exercise [hard] A BCa interval from scratch
Write `bca_interval(x, stat, B=20000, conf=0.95, seed=0)` returning the BCa interval `(lo, hi)`.
`stat` is a function like `np.mean` that accepts an `axis` argument, so it can be applied to a
whole `(B, n)` array of resamples at once. Use the jackknife for the acceleration.

```python starter
import numpy as np
from scipy import stats

def bca_interval(x, stat, B=20000, conf=0.95, seed=0):
    pass
```

```python tests
import numpy as np
from scipy import stats
rng = np.random.default_rng(3)
x = rng.lognormal(0, 1, 30)
for f in (np.mean, np.std):
    lo, hi = bca_interval(x, f)
    np.random.seed(1)
    ref = stats.bootstrap((x,), f, method="BCa", n_resamples=20000).confidence_interval
    w = ref.high - ref.low
    assert abs(lo - ref.low) < 0.08 * w and abs(hi - ref.high) < 0.08 * w, (f.__name__, lo, hi, ref)
lo, hi = bca_interval(x, np.mean)
plo, phi = np.quantile(np.mean(x[np.random.default_rng(0).integers(0, 30, (20000, 30))], axis=1), [0.025, 0.975])
assert hi > phi, "for right-skewed data BCa moves the upper end further out than the percentile interval"
```

:::hint
Four steps: (1) resample indices with `rng.integers(0, n, (B, n))` and apply `stat(..., axis=1)`;
(2) $z_0$ from the fraction of replicates below $\hat\theta$; (3) the jackknife values from the
$(n, n-1)$ array `np.tile(x, (n, 1))[~np.eye(n, dtype=bool)].reshape(n, n - 1)`; (4) the adjusted percentile levels,
then `np.quantile`.
:::

:::solution
```python
import numpy as np
from scipy import stats

def bca_interval(x, stat, B=20000, conf=0.95, seed=0):
    x = np.asarray(x, float)
    n = x.size
    rng = np.random.default_rng(seed)
    theta = stat(x)
    boot = stat(x[rng.integers(0, n, (B, n))], axis=1)
    z0 = stats.norm.ppf(np.mean(boot < theta))
    jack = stat(np.tile(x, (n, 1))[~np.eye(n, dtype=bool)].reshape(n, n - 1), axis=1)
    dev = jack.mean() - jack
    a = np.sum(dev**3) / (6 * np.sum(dev**2) ** 1.5)
    z = stats.norm.ppf([(1 - conf) / 2, (1 + conf) / 2])
    levels = stats.norm.cdf(z0 + (z0 + z) / (1 - a * (z0 + z)))
    lo, hi = np.quantile(boot, levels)
    return float(lo), float(hi)
```
For right-skewed data the jackknife values are skewed too, $a > 0$, and both percentile levels move
upwards: the interval shifts right and stretches its upper end, where the sampling distribution has
its long tail. The percentile interval ignores this and under-covers on the high side. Two cautions:
if every bootstrap replicate equals $\hat\theta$ (for example, a median of data with many ties),
$z_0$ is infinite and BCa fails; and for statistics of extremes, such as the maximum, no bootstrap
interval works well.
:::
:::

:::summary
- Report a **difference with a confidence interval** first; use **Welch** intervals for independent groups with unequal noise and one-sample intervals on differences for paired data.
- The **BCa bootstrap** corrects the percentile interval for bias ($z_0$) and skewness (acceleration $a$, from the jackknife) and is second-order accurate; resample the **unit your claim is about** (seeds, not test examples, for training methods).
- **Permutation tests** are exact under exchangeability, which randomisation guarantees; the **sign-flip test** is the paired version. Monte Carlo p-values use $(1 + \#)/(1 + R)$.
- Report **effect sizes**: raw differences in meaningful units, **Hedges' $g$** when units are arbitrary, and the **probability of superiority** ($U/n_1 n_2$).
- For many comparisons, **Holm** controls the family-wise error rate (always prefer it to Bonferroni) and **Benjamini-Hochberg** controls the false discovery rate; make the headline claim a single pre-registered comparison.
- Two classifiers on one test set: **McNemar's test** on the discordant examples; it treats test examples, not training runs, as the random sample.
:::
