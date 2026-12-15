---
title: "Hypothesis testing and Bayesian inference"
minutes: 95
objectives:
  - "Set up a hypothesis test, compute a p-value and interpret it correctly"
  - "Explain type I and type II errors and power, and choose a sample size for an A/B test"
  - "Run binomial, two-proportion, t and permutation tests in Python"
  - "Recognise multiple testing, peeking and the misreading of p-values"
  - "Update a Beta prior with binomial data and answer questions such as 'how likely is B better than A?' from the posterior"
---

Your team tests a new checkout page. Of 4,000 visitors who saw the old page (A), 200 bought
something: 5.0%. Of 4,000 who saw the new page (B), 248 did: 6.2%. Should you ship B? The
difference could be real, or it could be the luck of which visitors happened to arrive on which
day. This is an **A/B test**, the most common experiment in the software industry, and it has two
standard answers. The frequentist answer is "if B were no better than A, a gap this large would
happen only about 2% of the time" (a **p-value** of 0.02). The Bayesian answer is "given these
data, B is better than A with probability 99%". This lesson explains where both numbers come from,
what each one does and does not mean, and the mistakes that make so many published "findings"
fail to replicate. It closes the circle with Bayes' rule from lesson 2, now applied to unknown
parameters rather than to events.

## The logic of a hypothesis test

A **hypothesis test** is a proof by contradiction with probabilities. You state a **null
hypothesis** $H_0$, the boring explanation ("the coin is fair", "B converts at the same rate as
A"), and an **alternative hypothesis** $H_1$ ("the coin is biased", "the rates differ"). You
choose a **test statistic**, a number computed from the data that tends to be larger when $H_1$ is
true. Then you ask: *if $H_0$ were true, how surprising would data like mine be?*

The **p-value** is the probability, computed assuming $H_0$ is true, of a test statistic at least
as extreme as the one observed. A small p-value means the data would be rare under $H_0$: either
something rare happened, or $H_0$ is false. Before looking at the data you fix a **significance
level** $\alpha$, conventionally 0.05. If $p \le \alpha$ you **reject** $H_0$ and call the result
**statistically significant**; otherwise you **fail to reject** $H_0$. Failing to reject is not
proving $H_0$: absence of evidence is not evidence of absence, especially with little data.

:::example Is the coin fair?
**Problem.** A coin lands heads 60 times in 100 flips. Is that evidence that it is biased?

**Plan.** $H_0$: $p = 0.5$. $H_1$: $p \ne 0.5$ (a **two-sided** alternative, since bias either way
counts). The test statistic is the number of heads $X$, which under $H_0$ is $\text{Bin}(100, 0.5)$.
"At least as extreme" means at least as far from the expected 50 as 60 is, in either direction.

**Solution.**

1. One tail: $P(X \ge 60) = 0.0284$ (computed in lesson 5 with the continuity correction as 0.0287).
2. By symmetry $P(X \le 40)$ is the same, so the two-sided p-value is $2 \times 0.0284 = 0.0569$.
3. Since $0.0569 > 0.05$, at the 5% level we do **not** reject $H_0$.

```python run
from scipy import stats

print("P(X >= 60) =", stats.binom.sf(59, 100, 0.5))
res = stats.binomtest(60, n=100, p=0.5)                 # two-sided by default
print("two-sided p-value:", res.pvalue)
print("one-sided (alternative: p > 0.5):", stats.binomtest(60, 100, 0.5, alternative="greater").pvalue)
print("exact 95% CI for p: ", res.proportion_ci(method="exact"))
print("Wilson 95% CI for p:", res.proportion_ci(method="wilson"))
```

**Check.** The exact (Clopper-Pearson) 95% confidence interval, which is built from the same
binomial tail probabilities as the test, is about $[0.497, 0.697]$: it just includes 0.5, matching a
p-value just above 0.05. That is no coincidence: a two-sided test at level $\alpha$ rejects
$H_0: \theta = \theta_0$ when $\theta_0$ lies outside the matching $1 - \alpha$ confidence interval.
Lesson 6's Wilson interval, $[0.502, 0.691]$, rests on a slightly different approximation and just
excludes 0.5. At the borderline, reasonable methods disagree: a reminder that 0.05 is a convention,
not a cliff edge.
Had we decided *in advance* that only a bias towards heads mattered, the one-sided p-value 0.028
would have been significant, which is exactly why the choice must be made before seeing the data.
:::

## Errors, power and sample size

A test can go wrong in two ways:

| | $H_0$ true (no effect) | $H_0$ false (real effect) |
|---|---|---|
| Reject $H_0$ | **Type I error** (false positive), probability $\alpha$ | correct, probability = **power** |
| Do not reject | correct | **Type II error** (false negative), probability $\beta$ |

The significance level $\alpha$ is the type I error rate you accept: when $H_0$ is true, the
p-value is (for a continuous test statistic) uniformly distributed on $[0, 1]$, so it falls below
0.05 exactly 5% of the time. The **power** $1 - \beta$ is the probability of detecting an effect
that really exists. It grows with the sample size and with the size of the effect, and a study with
low power is a waste: it will usually miss the effect, and when it does find one the estimate is
typically exaggerated.

```python run
import numpy as np
from scipy import stats

def ab_p_value(ka, na, kb, nb):
    """Two-sided p-value of the two-proportion z-test (explained in the next section)."""
    pool = (ka + kb) / (na + nb)
    se = np.sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
    z = (kb / nb - ka / na) / se
    return 2 * stats.norm.sf(np.abs(z))

rng = np.random.default_rng(3)
# 10,000 "A/A tests": both groups have the same true rate 5%, so H0 is true
ka, kb = rng.binomial(4000, 0.05, 10_000), rng.binomial(4000, 0.05, 10_000)
p = ab_p_value(ka, 4000, kb, 4000)
print("A/A tests with p < 0.05:", (p < 0.05).mean(), "(type I error rate, should be about 0.05)")
print("p-values in ten bins of width 0.1:", np.histogram(p, bins=10, range=(0, 1))[0])

for n in [4000, 8155]:
    ka, kb = rng.binomial(n, 0.05, 10_000), rng.binomial(n, 0.06, 10_000)   # a real effect
    print(f"n = {n} per group, true rates 5% vs 6%: power = {(ab_p_value(ka, n, kb, n) < 0.05).mean():.3f}")
```

To detect a difference between rates $p_A$ and $p_B$ with a two-sided test at level $\alpha$ and
power $1 - \beta$, each group needs about

$$
n = \frac{(z_{\alpha/2} + z_{\beta})^2\,\big[p_A(1 - p_A) + p_B(1 - p_B)\big]}{(p_B - p_A)^2}
$$

observations, where $z_{\alpha/2} = 1.96$ and $z_\beta = \Phi^{-1}(0.8) = 0.842$ for 80% power. For 5%
against 6% this is about 8,155 per group. The simulation confirms it: with 8,155 per group the
power is 80%, while the team's 4,000 per group gave only a coin flip's chance (50%) of detecting a
true one-point lift. Small effects need big samples; halving the effect quadruples $n$.

## A toolbox of tests

Most tests follow one pattern: (estimate $-$ value under $H_0$) / standard error, compared with a
normal or t distribution. Here are the ones you will use most.

**Two proportions (A/B tests).** Under $H_0: p_A = p_B$, both groups share one rate, best estimated
by the **pooled** proportion $\hat{p} = (k_A + k_B)/(n_A + n_B)$. The statistic

$$
z = \frac{\hat{p}_B - \hat{p}_A}{\sqrt{\hat{p}(1 - \hat{p})\left(\frac{1}{n_A} + \frac{1}{n_B}\right)}}
$$

is approximately $\mathcal{N}(0, 1)$ under $H_0$, by the CLT. The **chi-squared test** on the
$2 \times 2$ table of counts (`stats.chi2_contingency`) is the same test: its statistic is $z^2$.

**Means.** To compare the means of two groups, use **Welch's t-test**,
`stats.ttest_ind(x, y, equal_var=False)`, with statistic
$(\bar{x} - \bar{y})/\sqrt{s_x^2/n_x + s_y^2/n_y}$. To test one mean against a value, use
`stats.ttest_1samp`. Both rely on the t distribution of lesson 6.

**Permutation tests.** When you do not trust a formula, simulate the null directly. If the two
groups are really the same, the labels "old" and "new" are arbitrary, so shuffling them should
produce differences as large as the observed one quite often. The **permutation test** p-value
is the fraction of random relabellings whose difference is at least as extreme as the real one. It
needs no normality assumption and works for any statistic.

:::example Did the A/B test work?
**Problem.** Analyse the checkout test: A had 200 sales from 4,000 visitors, B had 248 from 4,000.
Give the p-value and a 95% confidence interval for the lift $p_B - p_A$.

**Plan.** Two-proportion z-test with the pooled SE for the p-value; for the interval, use the
unpooled SE $\sqrt{\hat{p}_A(1-\hat{p}_A)/n_A + \hat{p}_B(1-\hat{p}_B)/n_B}$, since the interval does
not assume $H_0$.

**Solution.**

1. $\hat{p}_A = 0.050$, $\hat{p}_B = 0.062$, pooled $\hat{p} = 448/8000 = 0.056$.
2. Pooled SE $= \sqrt{0.056 \times 0.944 \times (2/4000)} \approx 0.00514$, so $z = 0.012/0.00514 \approx 2.33$.
3. Two-sided p-value $= 2(1 - \Phi(2.33)) \approx 0.020$: significant at the 5% level.
4. Unpooled SE $\approx 0.00515$, so the 95% CI for the lift is $0.012 \pm 0.0101 = [0.002, 0.022]$.

```python run
import numpy as np
from scipy import stats

ka, na, kb, nb = 200, 4000, 248, 4000
pa, pb = ka / na, kb / nb
pool = (ka + kb) / (na + nb)
z = (pb - pa) / np.sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
print(f"z = {z:.3f}, two-sided p = {2 * stats.norm.sf(abs(z)):.4f}")

table = [[ka, na - ka], [kb, nb - kb]]
chi2, p, dof, expected = stats.chi2_contingency(table, correction=False)
print(f"chi-squared = {chi2:.3f} (z^2 = {z**2:.3f}), p = {p:.4f}")

se = np.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
print(f"lift {pb - pa:.4f}, 95% CI [{pb - pa - 1.96 * se:.4f}, {pb - pa + 1.96 * se:.4f}]")
```

**Check.** The chi-squared test gives the identical p-value, and the confidence interval excludes
0, consistent with $p < 0.05$. But the interval also shows how uncertain the size of the lift is:
anything from 0.2 to 2.2 percentage points is plausible. A significant result is not a precise one.
:::

Here is a permutation test on page-load times, compared with Welch's t-test:

```python run
import numpy as np
from scipy import stats

old = np.array([312, 298, 335, 290, 341, 305, 322, 318, 299, 330.0])
new = np.array([289, 301, 276, 295, 284, 310, 279, 292, 288, 297.0])
observed = old.mean() - new.mean()
print("observed difference in means:", round(observed, 1), "ms")

rng = np.random.default_rng(0)
pooled = np.concatenate([old, new])
reps = 20_000
shuffled = rng.permuted(np.tile(pooled, (reps, 1)), axis=1)   # each row is a random relabelling
diffs = shuffled[:, :10].mean(axis=1) - shuffled[:, 10:].mean(axis=1)
print("permutation p-value:", np.mean(np.abs(diffs) >= abs(observed)))
print("Welch t-test:       ", stats.ttest_ind(old, new, equal_var=False))
```

Both give a p-value of about 0.002. (With 20 values there are only $\binom{20}{10} = 184{,}756$ ways
to split them, so the exact permutation p-value can be computed by listing them all: it is 0.0016.)

## How tests go wrong

**Multiple testing.** Run 20 independent tests where every null is true, each at $\alpha = 0.05$,
and the chance of at least one "significant" result is $1 - 0.95^{20} \approx 0.64$. Test twenty
button colours, twenty user segments or twenty metrics, and you will almost surely "discover"
something. The simplest fix is the **Bonferroni correction**: with $m$ tests, use $\alpha/m$ for each,
which keeps the probability of any false positive at most $\alpha$.

**Peeking.** Checking an A/B test every day and stopping as soon as $p < 0.05$ is multiple
testing in disguise. Each look is another chance for noise to cross the line.

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(1)
reps, looks, batch = 20_000, 20, 500           # check after every 500 visitors per group
a = rng.binomial(batch, 0.05, size=(reps, looks)).cumsum(axis=1)   # A/A test: H0 is true
b = rng.binomial(batch, 0.05, size=(reps, looks)).cumsum(axis=1)
n = batch * np.arange(1, looks + 1)
pool = (a + b) / (2 * n)
z = (b - a) / n / np.sqrt(pool * (1 - pool) * 2 / n)
p = 2 * stats.norm.sf(np.abs(z))
print("false positive rate, one look at the end:", (p[:, -1] < 0.05).mean())
print("false positive rate, stop at first p < 0.05 in 20 looks:", (p < 0.05).any(axis=1).mean())
```

Peeking 20 times turns a 5% false-positive rate into about 25%. Fix the sample size in advance
(from a power calculation), or use methods designed for continuous monitoring (sequential tests,
or the Bayesian approach below with care).

**Significance is not importance.** With millions of users, a lift of 0.01 percentage points can be
"highly significant" and worthless. Always report the effect size with a confidence interval, not
just the p-value.

**A p-value is not the probability that $H_0$ is true.** It is $P(\text{data this extreme} \mid H_0)$,
not $P(H_0 \mid \text{data})$; confusing them is the base-rate fallacy of lesson 2. Suppose only 10%
of the ideas a team tests really work, tests have 80% power, and $\alpha = 0.05$. Out of 1,000 ideas,
100 work and 80 of those test significant; 900 do not work and 45 of those test significant anyway.
So only $80/(80 + 45) = 64\%$ of significant results are real. To get $P(H_0 \mid \text{data})$ you need a
prior, which is what Bayesian inference provides.

## Bayesian inference

In the Bayesian view, an unknown parameter is described by a probability distribution that
represents your uncertainty about it. Before the data you have a **prior** $f(\theta)$; the data
enter through the **likelihood** $f(\text{data} \mid \theta)$ of lesson 6; and Bayes' rule from lesson
2, applied to densities, gives the **posterior**:

$$
f(\theta \mid \text{data}) = \frac{f(\text{data} \mid \theta)\, f(\theta)}{f(\text{data})} \;\propto\; \text{likelihood} \times \text{prior}.
$$

The posterior is the complete answer: its mean is an estimate, an interval holding 95% of its
probability is a **credible interval** (and this one *does* mean "$\theta$ is in here with probability
95%, given the data and the prior"), and any question such as $P(\theta > 0.5 \mid \text{data})$ is a
direct calculation.

For a proportion the natural prior is the **beta distribution** $\text{Beta}(a, b)$, with density
proportional to $p^{a-1}(1-p)^{b-1}$ on $[0, 1]$ and mean $a/(a+b)$. $\text{Beta}(1, 1)$ is uniform:
every $p$ equally plausible. With $k$ successes in $n$ trials the likelihood is proportional to
$p^k(1-p)^{n-k}$, and multiplying gives

$$
\text{prior } \text{Beta}(a, b) \;\xrightarrow{\;k \text{ successes in } n \text{ trials}\;}\; \text{posterior } \text{Beta}(a + k,\; b + n - k).
$$

The beta family is **conjugate** to the binomial: the posterior is in the same family as the prior,
and updating is just adding counts. You can read $a$ and $b$ as "pseudo-counts" of successes and
failures seen before the experiment. The posterior mean $(a + k)/(a + b + n)$ is a compromise
between the prior mean and the observed proportion $k/n$, and the data dominate once $n$ is much
larger than $a + b$.

```python run
from scipy import stats

k, n = 9, 10                                    # 9 heads in 10 flips
for name, a, b in [("uniform prior Beta(1, 1)", 1, 1), ("'coins are fair' prior Beta(50, 50)", 50, 50)]:
    post = stats.beta(a + k, b + n - k)
    lo, hi = post.ppf([0.025, 0.975])
    print(f"{name}: posterior mean {post.mean():.3f}, 95% credible [{lo:.3f}, {hi:.3f}], "
          f"P(p > 0.5) = {post.sf(0.5):.3f}")
```

With a uniform prior, 9 heads in 10 flips makes a heads-bias very likely (99.4%). With a prior that
encodes strong experience that coins are fair, the same data only nudge the estimate to 0.54. Priors
matter when data are scarce; that is a feature (you can use what you know) and a responsibility
(you must say what prior you used and check that the conclusion survives reasonable alternatives).

:::example A Bayesian A/B test
**Problem.** Reanalyse the checkout test (200/4000 for A, 248/4000 for B) with uniform priors. What
is the probability that B's true rate is higher than A's, and what is a 95% credible interval for
the lift $p_B - p_A$?

**Plan.** The posteriors are $p_A \sim \text{Beta}(201, 3801)$ and $p_B \sim \text{Beta}(249, 3753)$,
independent. There is no neat formula for $P(p_B > p_A)$, but sampling is easy: draw many pairs
from the two posteriors and count.

**Solution.**

```python run
import numpy as np
from scipy import stats

ka, na, kb, nb = 200, 4000, 248, 4000
rng = np.random.default_rng(0)
draws = 400_000
pa = rng.beta(1 + ka, 1 + na - ka, draws)
pb = rng.beta(1 + kb, 1 + nb - kb, draws)
lift = pb - pa
print("P(B better than A):", (lift > 0).mean())
print("95% credible interval for the lift:", np.percentile(lift, [2.5, 97.5]).round(4))
print("expected relative lift:", ((pb - pa) / pa).mean().round(3))
print("posterior mean of p_B:", stats.beta(1 + kb, 1 + nb - kb).mean().round(4))
```

1. $P(p_B > p_A \mid \text{data}) \approx 0.990$.
2. The 95% credible interval for the lift is about $[0.002, 0.022]$.
3. On average B's rate is about 24% higher than A's, relative to A.

**Check.** The credible interval is almost exactly the frequentist confidence interval, and
$1 - 0.990$ is close to the one-sided p-value 0.0098. With a flat prior and plenty of data the two
schools agree numerically; the difference is in the interpretation. The Bayesian numbers answer
the question the team actually asked, "how likely is B better?", directly. With 400,000 Monte
Carlo draws, the sampling error in 0.990 is negligible (lesson 5: SE about
$\sqrt{0.99 \times 0.01/400000} \approx 0.0002$).
:::

**Which should you use?** Frequentist methods give guarantees about long-run error rates without
needing a prior, which is why regulators and journals expect them. Bayesian methods answer
probability questions about the parameter directly, combine naturally with prior knowledge, and
extend to complex models (with tools such as PyMC or Stan) where they are often the only practical
route. With lots of data and weak priors they usually agree. The real dangers are the ones in the
previous section, and both schools suffer from them.

:::warning Common mistakes
1. **"$p = 0.02$ means a 2% chance that $H_0$ is true."** No: it is the probability of data this
   extreme *if* $H_0$ were true. The probability that $H_0$ is true depends on the prior.
2. **"Not significant, so there is no effect."** A small study fails to reject even real effects.
   Report the confidence interval: $[-0.5\%, +3\%]$ says "we don't know", not "no effect".
3. **Choosing one-sided after seeing the data**, or choosing among several tests, metrics or
   subgroups until something is significant ("**p-hacking**"). Decide the analysis in advance.
4. **Peeking** at an A/B test and stopping when it looks good: the false-positive rate balloons.
5. **Ignoring multiple comparisons.** Twenty tests at 5% give about a 64% chance of a false alarm.
6. **Using a confident prior without saying so**, or one chosen after seeing the data. Report the
   prior and try a few.
7. **Treating dependent data as independent.** Ten page views from one user are not ten
   independent visitors; randomise and analyse by user.
:::

:::quiz Quick check
- q: 'A test of $H_0$ gives $p = 0.03$. Which statement is correct?'
  options: ['If $H_0$ were true, data at least this extreme would occur about 3% of the time', 'There is a 3% probability that $H_0$ is true', 'There is a 97% probability that the alternative is true', 'The effect is large and important']
  answer: A
  solution: |
    1. The p-value is computed assuming $H_0$: it is $P(\text{data this extreme or more} \mid H_0)$. That is **A**.
    2. B and C reverse the conditional probability (the base-rate fallacy); $P(H_0 \mid \text{data})$ needs a prior.
    3. D confuses significance with effect size: with huge samples, tiny effects give small p-values.
- q: 'An A/B test is checked every day for a month and stopped the first day that $p < 0.05$. What happens to the false-positive rate?'
  options: ['It is well above 5%', 'It stays at 5%', 'It falls below 5%, because more data are used', 'It becomes exactly $0.05 \times 30$']
  answer: A
  solution: |
    1. Each daily look is another chance for random noise to dip below 0.05, so the chance of a false alarm grows with the number of looks: **A**.
    2. In the lesson's simulation, 20 looks gave about 25% instead of 5%.
    3. D is wrong: the looks are strongly correlated (they share most of their data), so the rate grows much more slowly than 30 times, and $1.5$ is not even a probability.
- q: 'With a $\text{Beta}(2, 8)$ prior for a conversion rate, you observe 3 conversions in 10 visits. What is the posterior?'
  options: ['$\text{Beta}(5, 15)$', '$\text{Beta}(5, 18)$', '$\text{Beta}(3, 7)$', '$\text{Beta}(2.3, 8.7)$']
  answer: A
  solution: |
    1. Conjugate update: $\text{Beta}(a + k, b + n - k)$ with $a = 2$, $b = 8$, $k = 3$, $n = 10$.
    2. $a + k = 5$ and $b + n - k = 8 + 7 = 15$: **A**. Its mean is $5/20 = 0.25$, between the prior mean 0.2 and the data's 0.3.
    3. B adds all $n$ visits to $b$ instead of only the failures. C ignores the prior. D is not how updating works.
- q: 'Which changes increase the power of an A/B test? Select all that apply.'
  type: multi
  options: ['More visitors per group', 'A larger true difference between the variants', 'A smaller significance level, such as 0.01 instead of 0.05', 'Running the same test on 20 metrics and reporting the best']
  answer: [A, B]
  solution: |
    1. A: more data shrink the SE, making a real difference easier to detect.
    2. B: a bigger effect is easier to detect; $n$ scales like $1/\text{effect}^2$.
    3. C lowers power: a stricter threshold means fewer rejections, of true effects too.
    4. D does not increase power; it inflates the false-positive rate (multiple testing).
:::

## Exercises

:::exercise [easy] Is the die loaded?
A die shows a six 30 times in 120 rolls. Write `six_p_value(sixes, rolls)` returning the two-sided
exact binomial p-value for $H_0: p = 1/6$, using `stats.binomtest`.

```python starter
from scipy import stats

def six_p_value(sixes, rolls):
    pass
```

```python tests
from scipy import stats
assert abs(six_p_value(30, 120) - stats.binomtest(30, 120, 1 / 6).pvalue) < 1e-12
assert six_p_value(20, 120) == 1.0, "exactly the expected count is not evidence of anything"
assert six_p_value(30, 120) < 0.05 < six_p_value(26, 120)
```

:::solution
```python
from scipy import stats

def six_p_value(sixes, rolls):
    return stats.binomtest(sixes, rolls, 1 / 6).pvalue
```
Under $H_0$ the number of sixes is $\text{Bin}(120, 1/6)$ with mean 20 and SD about 4.1. Thirty sixes
is about 2.45 SDs above the mean, and the two-sided p-value is about 0.02, so we reject a fair die
at the 5% level. Twenty-six sixes (1.5 SDs) is not significant. For an asymmetric binomial,
SciPy's two-sided p-value adds up all outcomes that are no more likely than the observed one,
which is the standard exact definition.
:::
:::

:::exercise [easy] Updating a beta prior
Write `beta_update(a, b, k, n)` that returns the posterior parameters and mean as a tuple
`(a_post, b_post, mean)` after observing `k` successes in `n` trials with a $\text{Beta}(a, b)$ prior.

```python starter
def beta_update(a, b, k, n):
    pass
```

```python tests
assert beta_update(2, 8, 3, 10) == (5, 15, 0.25)
a, b, m = beta_update(1, 1, 248, 4000)
assert (a, b) == (249, 3753) and abs(m - 249 / 4002) < 1e-15
a, b, m = beta_update(*beta_update(1, 1, 3, 10)[:2], 5, 10)
assert (a, b) == (9, 13), "updating twice equals updating once with all the data"
```

:::solution
```python
def beta_update(a, b, k, n):
    a_post = a + k
    b_post = b + (n - k)
    return a_post, b_post, a_post / (a_post + b_post)
```
Multiplying the prior $p^{a-1}(1-p)^{b-1}$ by the likelihood $p^k(1-p)^{n-k}$ gives
$p^{a+k-1}(1-p)^{b+n-k-1}$, the shape of $\text{Beta}(a + k, b + n - k)$. The last test shows a lovely
property: updating on 3/10 and then on 5/10 gives the same posterior as updating once on 8/20.
Yesterday's posterior is today's prior.
:::
:::

:::exercise [medium] The two-proportion z-test
Write `two_prop_ztest(ka, na, kb, nb)` returning `(z, p)`: the pooled z statistic for
$\hat{p}_B - \hat{p}_A$ and its two-sided p-value.

```python starter
import numpy as np
from scipy import stats

def two_prop_ztest(ka, na, kb, nb):
    pass
```

```python tests
z, p = two_prop_ztest(200, 4000, 248, 4000)
assert abs(z - 2.3340826653355387) < 1e-9 and abs(p - 0.01959139379458745) < 1e-9
z, p = two_prop_ztest(248, 4000, 200, 4000)
assert abs(z + 2.3340826653355387) < 1e-9, "swapping the groups flips the sign of z"
z, p = two_prop_ztest(50, 1000, 50, 1000)
assert z == 0 and abs(p - 1) < 1e-12
from scipy import stats
chi2 = stats.chi2_contingency([[30, 470], [45, 455]], correction=False)
z, p = two_prop_ztest(30, 500, 45, 500)
assert abs(z**2 - chi2[0]) < 1e-9 and abs(p - chi2[1]) < 1e-9, "same as the chi-squared test"
```

:::hint
Under $H_0$ both groups share one rate, so estimate it from the combined counts. The two-sided
p-value is $2(1 - \Phi(|z|))$, which `2 * stats.norm.sf(abs(z))` computes accurately.
:::

:::solution
```python
import numpy as np
from scipy import stats

def two_prop_ztest(ka, na, kb, nb):
    pool = (ka + kb) / (na + nb)
    se = np.sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
    z = (kb / nb - ka / na) / se
    return z, 2 * stats.norm.sf(abs(z))
```
The pooled rate is used because the p-value is computed *assuming* $H_0$, under which both groups
have the same rate. The statistic is the observed difference measured in standard errors, and the
CLT makes it approximately standard normal. Its square is exactly the chi-squared statistic for the
$2 \times 2$ table, so the two tests always agree.
:::
:::

:::exercise [medium] A permutation test
Write `permutation_test(x, y, reps, rng)` returning the two-sided permutation p-value for the
difference in means between arrays `x` and `y`: the fraction of `reps` random relabellings whose
absolute difference in means is at least the observed one.

```python starter
import numpy as np

def permutation_test(x, y, reps, rng):
    pass
```

```python tests
import numpy as np
old = np.array([312, 298, 335, 290, 341, 305, 322, 318, 299, 330.0])
new = np.array([289, 301, 276, 295, 284, 310, 279, 292, 288, 297.0])
rng = np.random.default_rng(42)
p = permutation_test(old, new, 20_000, rng)
assert abs(p - 0.0016) < 0.0015, f"the exact permutation p-value is 0.0016, got {p}"
same = rng.normal(0, 1, 30)
p2 = permutation_test(same[:15], same[15:], 5000, rng)
assert 0.01 < p2 <= 1
p3 = permutation_test(np.array([1.0, 2, 3]), np.array([1.0, 2, 3]), 1000, rng)
assert p3 == 1.0, "identical groups: every relabelling is at least as extreme as a difference of 0"
```

:::hint
Concatenate the two arrays, shuffle the combined array (`rng.permutation`), split it back into
groups of the original sizes, and record the difference in means. Compare absolute values for a
two-sided test.
:::

:::solution
```python
import numpy as np

def permutation_test(x, y, reps, rng):
    pooled = np.concatenate([x, y])
    nx = len(x)
    observed = abs(np.mean(x) - np.mean(y))
    count = 0
    for _ in range(reps):
        s = rng.permutation(pooled)
        if abs(s[:nx].mean() - s[nx:].mean()) >= observed - 1e-12:
            count += 1
    return count / reps
```
If the null hypothesis is true, the labels carry no information, so every relabelling of the
pooled data was equally likely to be the one we observed. The p-value is the fraction of those
relabellings that look at least as extreme as reality. The tiny tolerance `1e-12` makes sure that a
relabelling giving exactly the observed difference counts, despite floating-point rounding in the
means. (Some authors use $(\text{count} + 1)/(\text{reps} + 1)$ so that the p-value is never exactly 0;
both are fine with many repetitions.)
:::
:::

:::exercise [hard] Planning an A/B test
Write `required_n(pa, pb, alpha=0.05, power=0.8)`, the per-group sample size from the lesson's
formula, rounded up, and `simulated_power(n, pa, pb, reps, rng, alpha=0.05)` that simulates
`reps` A/B tests with `n` visitors per group and returns the fraction with a two-sided pooled
z-test p-value below `alpha`.

```python starter
import math
import numpy as np
from scipy import stats

def required_n(pa, pb, alpha=0.05, power=0.8):
    pass

def simulated_power(n, pa, pb, reps, rng, alpha=0.05):
    pass
```

```python tests
import numpy as np
assert required_n(0.05, 0.06) == 8155
assert required_n(0.10, 0.12) == 3839
assert required_n(0.05, 0.06, power=0.9) > 8155
rng = np.random.default_rng(7)
pw = simulated_power(8155, 0.05, 0.06, 20_000, rng)
assert abs(pw - 0.8) < 0.02, f"power should be about 0.80, got {pw}"
a = simulated_power(4000, 0.05, 0.05, 20_000, rng)
assert abs(a - 0.05) < 0.01, "with no real difference, the rejection rate is alpha"
```

:::hint
For the formula, $z_{\alpha/2}$ is `stats.norm.ppf(1 - alpha / 2)` and $z_\beta$ is
`stats.norm.ppf(power)`. For the simulation, draw all the counts at once with
`rng.binomial(n, pa, reps)` and compute the z statistics as arrays.
:::

:::solution
```python
import math
import numpy as np
from scipy import stats

def required_n(pa, pb, alpha=0.05, power=0.8):
    za = stats.norm.ppf(1 - alpha / 2)
    zb = stats.norm.ppf(power)
    n = (za + zb) ** 2 * (pa * (1 - pa) + pb * (1 - pb)) / (pb - pa) ** 2
    return math.ceil(n)

def simulated_power(n, pa, pb, reps, rng, alpha=0.05):
    ka = rng.binomial(n, pa, reps)
    kb = rng.binomial(n, pb, reps)
    pool = (ka + kb) / (2 * n)
    z = (kb - ka) / n / np.sqrt(pool * (1 - pool) * 2 / n)
    p = 2 * stats.norm.sf(np.abs(z))
    return float(np.mean(p < alpha))
```
The formula comes from requiring that, when the true difference is $p_B - p_A$, the z statistic
exceeds $z_{\alpha/2}$ with probability $1 - \beta$; the simulation checks it without any
approximation beyond the test itself. Detecting a lift from 5% to 6% needs over 8,000 visitors per
group; from 10% to 12% (a bigger absolute gap) needs only about 3,800. When $p_A = p_B$ the
"power" is just the type I error rate, about 0.05, which is a useful sanity check of any test.
:::
:::

:::exercise [hard] How likely is B better?
Write `prob_b_better(ka, na, kb, nb, draws, rng, prior=(1, 1))` that uses a $\text{Beta}$ prior
`prior = (a, b)` for both rates, samples `draws` values from each posterior, and returns a tuple
`(prob, lo, hi)`: the posterior probability that $p_B > p_A$ and a 95% credible interval for
$p_B - p_A$.

```python starter
import numpy as np

def prob_b_better(ka, na, kb, nb, draws, rng, prior=(1, 1)):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(10)
prob, lo, hi = prob_b_better(200, 4000, 248, 4000, 200_000, rng)
assert abs(prob - 0.9902) < 0.003, f"exact value about 0.9902, got {prob}"
assert abs(lo - 0.0019) < 0.0008 and abs(hi - 0.0221) < 0.0008
prob, lo, hi = prob_b_better(50, 1000, 50, 1000, 200_000, rng)
assert abs(prob - 0.5) < 0.01 and lo < 0 < hi, "identical data: a coin flip"
prob_strong, _, _ = prob_b_better(2, 20, 6, 20, 200_000, rng, prior=(50, 950))
prob_flat, _, _ = prob_b_better(2, 20, 6, 20, 200_000, rng)
assert prob_strong < prob_flat, "a strong prior that both rates are about 5% tempers the evidence"
```

:::hint
The posterior for A is `Beta(a + ka, b + na - ka)`; draw from it with `rng.beta(...)`. Then compare the
two arrays of draws elementwise, and take `np.percentile` of their difference.
:::

:::solution
```python
import numpy as np

def prob_b_better(ka, na, kb, nb, draws, rng, prior=(1, 1)):
    a, b = prior
    pa = rng.beta(a + ka, b + na - ka, draws)
    pb = rng.beta(a + kb, b + nb - kb, draws)
    diff = pb - pa
    lo, hi = np.percentile(diff, [2.5, 97.5])
    return float(np.mean(diff > 0)), float(lo), float(hi)
```
Each pair of draws is a plausible pair of true rates given the data, so the fraction of pairs with
$p_B > p_A$ estimates $P(p_B > p_A \mid \text{data})$, and percentiles of the differences give a credible
interval. In the last test, 2/20 against 6/20 looks like a big gap, but the prior $\text{Beta}(50, 950)$
says from long experience that conversion rates are near 5%; it acts like 1,000 earlier
observations per variant and pulls both posteriors towards 5%, so the evidence for B is weaker. The
exact value 0.9902 in the first test comes from numerical integration of
$\int f_A(x)\,P(p_B > x)\,dx$.
:::
:::

:::summary
- A **hypothesis test** asks how surprising the data would be under the **null hypothesis**. The **p-value** is $P(\text{statistic at least this extreme} \mid H_0)$; reject $H_0$ when $p \le \alpha$.
- **Type I error** (false positive) has probability $\alpha$; **power** is the probability of detecting a real effect. Plan the sample size: $n \approx (z_{\alpha/2} + z_\beta)^2[p_A(1-p_A) + p_B(1-p_B)]/(p_B - p_A)^2$ per group.
- Tests: exact binomial (`binomtest`), two-proportion z (equivalent to chi-squared), Welch's t (`ttest_ind(..., equal_var=False)`) and **permutation tests** for anything else. Tests and confidence intervals agree.
- Pitfalls: **multiple testing** (use Bonferroni), **peeking**, p-hacking, confusing significance with importance, and reading $p$ as $P(H_0 \mid \text{data})$.
- **Bayesian inference**: posterior $\propto$ likelihood $\times$ prior. With a $\text{Beta}(a, b)$ prior and $k$ successes in $n$ trials, the posterior is $\text{Beta}(a + k, b + n - k)$.
- **Credible intervals** and probabilities such as $P(p_B > p_A \mid \text{data})$ come straight from the posterior, often by sampling.
- With plenty of data and weak priors, Bayesian and frequentist answers agree numerically but mean different things; state your prior and your analysis plan before you look.
:::
