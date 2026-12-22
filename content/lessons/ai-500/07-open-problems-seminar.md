---
title: "Open problems seminar"
minutes: 120
objectives:
  - "Critique a current machine-learning paper with a structured checklist covering claims, baselines, statistics and leakage"
  - "Quantify seed variance with bootstrap intervals, interquartile means and paired permutation tests"
  - "Account for hyperparameter-tuning budgets with expected maximum performance, and correct for multiple comparisons"
  - "Choose a tractable open problem from this module and turn it into a reproduction-plus-extension plan for a workshop paper"
---

Each year the main machine-learning conferences accept several thousand papers, and a large fraction claim to beat the state
of the art. A few years later, careful re-evaluations regularly find that the gains shrink or disappear once baselines are
tuned as hard as the new method, once enough random seeds are run, or once the test set is replaced by a fresh one. None of
this requires bad faith: it follows from noisy experiments, flexible analysis and incentives to report wins. A researcher at
the frontier needs two skills that are rarely taught together: reading claims with calibrated scepticism, and choosing a
problem small enough to finish and important enough to matter. This seminar lesson trains both. It ends with a map of the open
problems from this module, each sized for one person and a laptop or a single GPU, and a plan that leads straight into the
module project.

## Reading a frontier paper

res-400 lesson 1 taught you to read a paper in passes, and res-400 lesson 6 to review one. At the frontier you add questions
specific to empirical ML. Lipton and Steinhardt, *Troubling Trends in Machine Learning Scholarship* (2018), named four
patterns: failure to distinguish explanation from speculation, failure to identify the sources of empirical gains (no
ablations), "mathiness" (equations that decorate rather than clarify), and misuse of language (suggestive names such as
"understanding" or "reasoning" for narrow measurements). Sculley, Snoek, Rahimi and Wiltschko, *Winner's Curse? On Pace,
Progress, and Empirical Rigor* (2018), argued that the pace of the field and the focus on leaderboard wins had outrun empirical
rigour.

:::definition A critique checklist for an empirical ML paper
1. **Claim.** What exactly is claimed, about which setting? Is it a capability claim, an efficiency claim, a scientific
   explanation? Underline every word like "understands", "reasons", "emerges" and ask what was measured.
2. **Baselines.** Are the strongest relevant baselines included, at the same compute and tuning budget? Who tuned them?
3. **Variance.** How many seeds? Are intervals reported, and over what sources of randomness (initialisation, data order,
   data split)? Are differences larger than seed-to-seed spread?
4. **Ablations.** Which component causes the gain? Does removing each one remove the effect?
5. **Leakage and contamination.** Could test data, or near-duplicates, have reached training (lesson 6)? For language models,
   is the benchmark older than the training cut-off?
6. **Scale.** Does the effect hold across model sizes, or only at one? Does it shrink with scale?
7. **Metric.** Is the metric the thing you care about, and is it discontinuous (lesson 2)?
8. **Reproducibility.** Code, data, hyperparameters, compute budget? Pineau et al., *Improving Reproducibility in Machine
   Learning Research (A Report from the NeurIPS 2019 Reproducibility Program)* (2021), describe the checklist now required by
   major venues.
9. **Status.** Which statements are demonstrated, which are conjecture? Would the authors' evidence convince someone who
   wanted the opposite result?
:::

The rest of this lesson gives you the statistical tools behind items 2, 3 and 9.

## Seeds, intervals and paired tests

Henderson et al., *Deep Reinforcement Learning that Matters* (2018), showed that two groups of five runs of the **same**
algorithm, differing only in random seed, could produce learning curves that looked like different algorithms. Bouthillier
et al., *Accounting for Variance in Machine Learning Benchmarks* (2021), measured the variance from every source (weight
initialisation, data order, data split, augmentation, hyperparameter search) and found that the data split often dominates,
and that most published comparisons randomise only the seed.

Three tools handle this cheaply:

* A **bootstrap confidence interval**: resample the per-run scores with replacement many times, recompute the statistic, and
  take percentiles. It makes no normality assumption.
* The **interquartile mean** (IQM), recommended by Agarwal, Schwarzer, Castro, Courville and Bellemare, *Deep Reinforcement
  Learning at the Edge of the Statistical Precipice* (2021): the mean of the middle 50% of runs, more robust than the mean and
  more efficient than the median.
* A **paired test** when both methods run on the same seeds or the same benchmark items: compare differences, not two separate
  averages. The **sign-flip permutation test** asks how often randomly flipping the signs of the paired differences gives a
  mean as extreme as the observed one.

:::example Is method B really better?
**Problem.** A paper reports method A at 0.750 and method B at 0.754 accuracy, each the mean of 5 seeds run on the same 5 data
orderings. The per-seed scores are given below. Is B better?

**Plan.** Compute the paired differences, a bootstrap interval for their mean and a sign-flip permutation $p$-value. Then ask a
second question: if the authors had shown the best of 3 seeds of B against one seed of A, how often would B "win" when it is
not better at all?

**Solution.**

```python run
import numpy as np

A = np.array([0.751, 0.749, 0.756, 0.751, 0.745])
B = np.array([0.757, 0.766, 0.762, 0.746, 0.740])
d = B - A
rng = np.random.default_rng(0)

boot = rng.choice(d, size=(20000, len(d)), replace=True).mean(axis=1)
lo, hi = np.percentile(boot, [2.5, 97.5])
print(f"mean difference {d.mean():+.4f}, 95% bootstrap interval [{lo:+.4f}, {hi:+.4f}]")

signs = rng.choice([-1, 1], size=(20000, len(d)))
p = np.mean(np.abs((signs * d).mean(axis=1)) >= abs(d.mean()))
print(f"sign-flip permutation p-value: {p:.2f}")

wins = np.mean([(0.75 + 0.01 * rng.normal(size=3)).max() > 0.75 + 0.01 * rng.normal() for _ in range(20000)])
print(f"best-of-3 seeds beats one seed of an identical method {wins:.0%} of the time")
```

1. The mean difference is +0.004 but the interval runs from about $-0.003$ to $+0.011$: zero is well inside.
2. The permutation $p$-value is about 0.4: differences this large arise often by chance.
3. Reporting the best of 3 seeds against a single seed makes an identical method "win" about 75% of the time.

**Check.** With only 5 paired runs the bootstrap interval is itself rough (it tends to be too narrow for tiny samples), so the
honest summary is "no evidence of a difference; more seeds needed". Exercise 5 shows how to compute how many.
:::

A related hazard is **multiple comparisons**. If you evaluate a method on 20 benchmarks and declare victory wherever $p < 0.05$,
you expect one false win even when nothing changed. The **Holm-Bonferroni** procedure controls the probability of any false
win: sort the $m$ $p$-values, compare the $k$-th smallest with $\alpha/(m - k + 1)$, and stop at the first failure. Exercise 6
implements it.

## Tuning budgets and the baseline problem

The most common way a new method "beats" an old one is that the new method was tuned harder. Melis, Dyer and Blunsom, *On the
State of the Art of Evaluation in Neural Language Models* (2018), found that well-tuned standard LSTMs outperformed several
newer architectures. Lucic et al., *Are GANs Created Equal? A Large-Scale Study* (2018), found that with enough
hyperparameter search most GAN variants reached similar scores. Musgrave, Belongie and Lim, *A Metric Learning Reality Check*
(2020), found that a decade of reported improvements in metric learning largely vanished under a fair protocol.

Dodge et al., *Show Your Work: Improved Reporting of Experimental Results* (2019), proposed reporting **expected validation
performance** as a function of the tuning budget $n$: the expected best score among $n$ hyperparameter configurations drawn
from the search space. With $N$ observed trial scores sorted as $v_{(1)} \le \dots \le v_{(N)}$, sampling $n$ of them with
replacement gives
$$
\mathbb E\big[\max \text{ of } n\big] = \sum_{i=1}^N v_{(i)}\left[\left(\frac{i}{N}\right)^n - \left(\frac{i-1}{N}\right)^n\right],
$$
because $(i/N)^n$ is the probability that all $n$ draws are among the $i$ smallest.

:::example The winner depends on the budget
**Problem.** A baseline's hyperparameter trials score $\mathcal N(0.70, 0.05^2)$: sensitive to tuning, with a high ceiling. A new
method's trials score $\mathcal N(0.72, 0.02^2)$: robust but with a lower ceiling. With 50 trials of each, which is better?

**Plan.** Compute expected maximum validation score for budgets of 1 to 50 trials.

**Solution.**

```python run
import numpy as np

def expected_max(scores, n):
    v = np.sort(scores); N = len(v); i = np.arange(1, N + 1)
    return np.sum(v * ((i / N) ** n - ((i - 1) / N) ** n))

rng = np.random.default_rng(0)
baseline = rng.normal(0.70, 0.05, 50)
new = rng.normal(0.72, 0.02, 50)
for n in [1, 2, 5, 10, 20, 50]:
    b, m = expected_max(baseline, n), expected_max(new, n)
    print(f"budget {n:2d} trials: baseline {b:.3f}  new {m:.3f}  -> {'new' if m > b else 'baseline'} looks better")
```

1. With a single trial the new method wins clearly (0.721 against 0.706): it is good out of the box.
2. At two trials they tie, and from then on the baseline wins; by 50 trials it leads by about 0.035.

**Check.** Both statements are true, and they answer different questions: "which method is better for a practitioner with
little tuning budget?" and "which has the better ceiling?". A paper that tunes its own method with 50 trials and the baseline
with 2 has answered neither. Report curves, or at least equal budgets.
:::

## Benchmarks: saturation, overfitting and contamination

A benchmark is a shared test set, and a test set reused by thousands of papers is no longer held out. Recht, Roelofs, Schmidt
and Shankar, *Do ImageNet Classifiers Generalize to ImageNet?* (2019), built a new test set following the original procedure
and found accuracies dropped by roughly 11 to 14 percentage points, yet the **ranking** of models was almost unchanged: the drop
came mostly from a harder distribution, not from adaptive overfitting. That is reassuring for rankings and sobering for
absolute numbers.

For language models the larger problem is **contamination** (ai-301 lesson 7): benchmark items in pretraining data. Remedies:
test sets created after the training cut-off, procedurally generated tasks (lesson 4's perturbed variants), canary strings
embedded in benchmark files so that trainers can filter them, and private held-out sets. Benchmarks also **saturate**: once
the best models score near the ceiling, remaining errors are often label noise, and progress must be measured elsewhere.

For your own research this means: freeze the test protocol before running the method, keep a validation set for every
decision, touch the test set once, and say so in the paper.

## A map of open problems from this module

Good problems for a first research project are **small enough to finish**, **cheap enough to iterate** (minutes per
experiment, not days), **sharp enough that a result either way is informative**, and **connected to a live debate** so that
someone cares about the answer (res-400 lesson 3). Hamming's talk *You and Your Research* (1986) adds the classic advice: work
on important problems, and keep asking what the important problems in your field are.

| Lesson | Open question | A first experiment (weeks, one GPU or a laptop) | Start by reading |
|---|---|---|---|
| Theory | Which functions does feature learning beat kernels on? | One-step feature learning for a single-index target in a two-layer net; compare with the NTK predictor | Ba et al. (2022); Abbe et al. (2022) |
| Theory | Why the edge of stability? | Track sharpness during full-batch training of a small MLP for several learning rates; test self-stabilisation predictions | Cohen et al. (2021); Damian et al. (2023) |
| Scaling | Are quanta real? | Small transformer on a Zipf mixture of sparse-parity tasks; per-task loss against size | Michaud et al. (2023) |
| Scaling | What does synthetic data lose? | Character-level model trained on its own samples: replace vs accumulate vs filtered | Shumailov et al. (2024); Gerstgrasser et al. (2024) |
| Interpretability | Can SAEs be evaluated without ground truth? | Plant features in a small model trained on a synthetic task; compare SAE variants by recovery and downstream use | Makelov et al. (2024); Gao et al. (2024) |
| Interpretability | Automated circuit discovery | Rediscover induction heads in a trained 2-layer attention-only model with patching alone | Conmy et al. (2023) |
| Reasoning | Does RL add strategies or sharpen them? | GRPO on a small model with a synthetic task family that the base model cannot solve | Shao et al. (2024); Yue et al. (2025) |
| Reasoning | Is chain of thought faithful after RL? | Truncation and corruption tests before and after RL on a small open reasoning model | Lanham et al. (2023) |
| Alignment | Conservative reward models | Ensembles or uncertainty penalties in best-of-n; where does the gold peak move? | Gao, Schulman and Hilton (2023) |
| Alignment | Weak-to-strong with systematic errors | Synthetic preference task with tunable systematic labeller error; PGR curves | Burns et al. (2023) |
| Science | Prospective materials evaluation | Time-split and family-split evaluation of a property model on an open materials database | Riebesell et al. (Matbench Discovery); Meredig et al. (2018) |
| Science | Equation discovery from noisy, partial data | Weak-form or smoothed SINDy on noisy Lorenz with a hidden variable | Brunton et al. (2016) |

Two further sources of problems: the "limitations" and "future work" sections of recent papers (often a list of unrun
experiments), and failed replications. The ML Reproducibility Challenge, an annual open event, publishes reports of
reproductions; a careful reproduction that finds a claim does **not** hold, with a diagnosis of why, is a publishable result.

:::aside From idea to workshop paper in ten weeks
Workshops at NeurIPS, ICML and ICLR accept short papers (typically 4 pages) on work in progress, and many are non-archival, so
you can later publish an extended version. A realistic plan:

1. **Weeks 1-2: choose and pre-register.** Pick a paper with code and a cheap core experiment. Write down the claim you will
   test, the metric, the seeds and the comparison before running anything.
2. **Weeks 3-4: reproduce.** Match one headline number within its reported variance, at reduced scale if necessary. Log every
   deviation.
3. **Weeks 5-7: extend.** One focused question: a new setting, a failure case, an ablation the authors did not run, or a
   simpler method that does as well.
4. **Week 8: statistics.** Intervals, paired tests, equal tuning budgets, multiple-comparison correction.
5. **Weeks 9-10: write.** Lead with the question and the answer; put the reproduction in a short section; release code.

The module project follows exactly this plan.
:::

:::warning Common mistakes
1. **Comparing best-of-k seeds with a single seed**, or reporting the best seed of each method. Report all runs with intervals.
2. **Tuning your method harder than the baseline.** Use equal budgets or expected-maximum curves.
3. **Testing many variants and reporting the winner** without correction. Count every comparison you made.
4. **Reusing the test set for decisions.** Every look at the test set during development is a little training on it.
5. **Choosing a problem that needs a frontier-scale run.** Pick questions whose answer is visible at small scale, or whose
   small-scale answer is itself interesting.
6. **Treating a negative result as a failure.** A careful demonstration that a claim does not hold, with the reason, is a
   contribution.
:::

:::quiz Quick check
- q: "Two methods are run on the same 10 seeds. Which comparison uses that design best?"
  options: ["A paired test on the per-seed differences", "Comparing the two means with an unpaired test", "Comparing the best seed of each method", "Comparing the medians only"]
  answer: A
  solution: |
    1. Running both on the same seeds means seed-specific effects (a lucky data order) hit both methods.
    2. Differencing removes those shared effects, so a paired test is more powerful: **A**.
    3. B throws away the pairing; C measures luck; D discards most of the information and still ignores the pairing.
- q: "A baseline's tuning trials are high-variance with a high ceiling; a new method's are low-variance with a lower ceiling. As the tuning budget grows, what happens to the expected best score of each?"
  options: ["Both rise, the baseline faster, so the baseline eventually overtakes", "Both stay constant", "The new method rises faster because it has lower variance", "Only the new method improves"]
  answer: A
  solution: |
    1. The expected maximum of $n$ draws rises with $n$ for any distribution, faster when the spread is larger.
    2. So the high-variance baseline gains more from tuning and overtakes once the budget is large enough: **A**.
    3. B ignores selection; C reverses the effect of variance; D is false: both improve.
- q: "You test a method on 20 benchmarks; in truth it changes nothing. Using $p < 0.05$ separately on each, about how many false wins do you expect?"
  options: ["1", "0", "5", "20"]
  answer: A
  solution: |
    1. Under the null each test has a 5% chance of $p < 0.05$.
    2. Expected false wins = 20 x 0.05 = **1**.
    3. That is why a family-wise correction such as Holm-Bonferroni is needed when claiming wins across many benchmarks.
- q: "Which practices make a reported comparison more trustworthy? Select all that apply."
  type: multi
  options: ["Fixing the metric, seeds and comparisons before running the new method", "Giving the baseline the same tuning budget as the new method", "Reporting only the benchmarks where the method won", "Using the test set to choose the learning rate"]
  answer: [A, B]
  solution: |
    1. A (pre-registration) removes the freedom to choose the analysis after seeing results.
    2. B removes the commonest source of spurious gains.
    3. C is selective reporting; D leaks test information into development.
    4. So **A and B**.
:::

## Exercises

:::exercise [easy] A bootstrap interval
Write `bootstrap_ci(x, stat=np.mean, n_boot=10000, alpha=0.05, seed=0)` returning the percentile bootstrap interval
`(lo, hi)` for the statistic `stat` of the sample `x`.

```python starter
import numpy as np

def bootstrap_ci(x, stat=np.mean, n_boot=10000, alpha=0.05, seed=0):
    pass
```

```python tests
import numpy as np
x = np.random.default_rng(1).normal(10, 2, 400)
lo, hi = bootstrap_ci(x)
assert lo < 10 < hi, "the interval should cover the true mean here"
assert abs((hi - lo) - 2 * 1.96 * 2 / np.sqrt(400)) < 0.06, "width should be close to the normal-theory width"
lo2, hi2 = bootstrap_ci(x, stat=np.median)
assert lo2 < np.median(x) < hi2
assert bootstrap_ci(np.ones(5)) == (1.0, 1.0)
```

:::solution
```python
import numpy as np

def bootstrap_ci(x, stat=np.mean, n_boot=10000, alpha=0.05, seed=0):
    rng = np.random.default_rng(seed)
    x = np.asarray(x)
    idx = rng.integers(0, len(x), size=(n_boot, len(x)))
    vals = np.array([stat(x[i]) for i in idx])
    lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)
```
Each resample is a plausible alternative dataset from the empirical distribution; the spread of the statistic across resamples
estimates its sampling variability. With 400 points it matches the textbook $\pm 1.96\,\sigma/\sqrt n$; with 5 points it is
too narrow, because the empirical distribution of 5 values underrepresents the tails. For very few runs, report the runs
themselves alongside any interval.
:::
:::

:::exercise [easy] The interquartile mean
Write `iqm(x)`: sort the scores, drop the lowest 25% and the highest 25% (use `int(0.25 * n)` scores from each end), and return
the mean of what remains.

```python starter
import numpy as np

def iqm(x):
    pass
```

```python tests
import numpy as np
assert iqm([1, 2, 3, 4]) == 2.5
assert iqm([0, 1, 1, 1, 1, 1, 1, 100]) == 1.0, "outliers at both ends are ignored"
assert iqm([5]) == 5.0
x = np.random.default_rng(0).normal(size=1001)
assert abs(iqm(x)) < 0.1
```

:::solution
```python
import numpy as np

def iqm(x):
    v = np.sort(np.asarray(x, dtype=float))
    k = int(0.25 * len(v))
    return float(v[k:len(v) - k].mean())
```
The mean is pulled around by a single divergent run, and the median uses only one or two values; the IQM keeps half the data
and ignores both tails. Agarwal et al. showed that with the few runs typical of deep RL, IQM plus a stratified bootstrap gives
much more reliable comparisons than the point estimates papers usually report.
:::
:::

:::exercise [medium] A paired permutation test
Write `paired_permutation_p(a, b, n_perm=20000, seed=0)`: the two-sided sign-flip $p$-value for the mean of `b - a`.

```python starter
import numpy as np

def paired_permutation_p(a, b, n_perm=20000, seed=0):
    pass
```

```python tests
import numpy as np
A = np.array([0.751, 0.749, 0.756, 0.751, 0.745]); B = np.array([0.757, 0.766, 0.762, 0.746, 0.740])
p = paired_permutation_p(A, B)
assert 0.25 < p < 0.6, f"no evidence of a difference, got p = {p:.3f}"
r = np.random.default_rng(3)
base = r.normal(0.7, 0.05, 30)
assert paired_permutation_p(base, base + 0.01 + 0.002 * r.normal(size=30)) < 0.001, "a consistent paired gain is detected"
assert paired_permutation_p(base, base) == 1.0
```

:::hint
Under the null hypothesis each difference is equally likely to have either sign. Multiply the differences by random signs,
take means, and count how often their absolute value is at least the observed absolute mean.
:::

:::solution
```python
import numpy as np

def paired_permutation_p(a, b, n_perm=20000, seed=0):
    d = np.asarray(b, float) - np.asarray(a, float)
    obs = abs(d.mean())
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n_perm, len(d)))
    return float(np.mean(np.abs((signs * d).mean(axis=1)) >= obs - 1e-15))
```
The test conditions on the observed magnitudes and asks only whether the signs look random. In the second case the gain of 0.01
is small compared with the 0.05 spread between items, but because every item improves by about the same amount, the paired test
detects it immediately; an unpaired comparison of the two means would not. With 5 pairs there are only $2^5 = 32$ distinct sign
patterns, so the smallest achievable two-sided $p$ is $2/32 \approx 0.06$: five seeds can never give $p < 0.05$ with this test.
:::
:::

:::exercise [medium] Expected maximum validation performance
Write `expected_max(scores, n)` (the formula from the lesson) and `crossover_budget(a, b, n_max=100)` returning the smallest
budget `n` at which method `a`'s expected maximum exceeds method `b`'s, or `None`.

```python starter
import numpy as np

def expected_max(scores, n):
    pass

def crossover_budget(a, b, n_max=100):
    pass
```

```python tests
import numpy as np
s = np.array([0.1, 0.5, 0.9])
assert abs(expected_max(s, 1) - s.mean()) < 1e-12, "one draw: the mean"
assert expected_max(s, 200) > 0.899, "many draws: nearly the maximum"
r = np.random.default_rng(0)
draws = r.choice(s, size=(200000, 3)).max(axis=1).mean()
assert abs(expected_max(s, 3) - draws) < 0.005, "must match simulation"
rng = np.random.default_rng(0)
base, new = rng.normal(0.70, 0.05, 50), rng.normal(0.72, 0.02, 50)
c = crossover_budget(base, new)
assert c is not None and 2 <= c <= 6, f"crossover at {c}"
assert crossover_budget(new - 1, base) is None
```

:::hint
Sort the scores and use $i = 1, \dots, N$; the weight of $v_{(i)}$ is $(i/N)^n - ((i-1)/N)^n$. For the crossover, loop $n$
from 1 to `n_max`.
:::

:::solution
```python
import numpy as np

def expected_max(scores, n):
    v = np.sort(np.asarray(scores, float)); N = len(v); i = np.arange(1, N + 1)
    return float(np.sum(v * ((i / N) ** n - ((i - 1) / N) ** n)))

def crossover_budget(a, b, n_max=100):
    for n in range(1, n_max + 1):
        if expected_max(a, n) > expected_max(b, n):
            return n
    return None
```
The weights are the probabilities that the $i$-th smallest score is the maximum of $n$ draws with replacement; they sum to 1
and shift towards the top scores as $n$ grows. Reporting the whole curve, rather than one number at an unstated budget, lets a
reader pick the budget that matches their own situation, and makes "we tuned our method more" visible.
:::
:::

:::exercise [hard] How many seeds do you need?
For a paired comparison with per-seed differences of standard deviation $\sigma$, the number of seeds needed to detect a true
mean difference $\delta$ with a two-sided test at level $\alpha$ and power $1 - \beta$ is approximately
$n = \big((z_{1-\alpha/2} + z_{1-\beta})\,\sigma/\delta\big)^2$. Write `seeds_needed(delta, sigma, alpha=0.05, power=0.8)` (rounded
up) and `simulated_power(delta, sigma, n, trials=4000, seed=0)` that simulates paired differences and applies a two-sided
$z$-test with the sample standard deviation, returning the fraction of trials that reject.

```python starter
import numpy as np
from scipy.stats import norm

def seeds_needed(delta, sigma, alpha=0.05, power=0.8):
    pass

def simulated_power(delta, sigma, n, trials=4000, seed=0, alpha=0.05):
    pass
```

```python tests
import numpy as np
n = seeds_needed(0.004, 0.008)
assert n == 32, f"expected 32 seeds, got {n}"
assert seeds_needed(0.008, 0.008) == 8
pw = simulated_power(0.004, 0.008, n)
assert 0.72 < pw < 0.88, f"power with the computed n should be near 0.8, got {pw:.3f}"
assert simulated_power(0.004, 0.008, 5) < 0.4, "five seeds are badly underpowered"
assert simulated_power(0.0, 0.008, 40) < 0.08, "with no effect, rejections stay near alpha"
```

:::hint
`norm.ppf(1 - alpha / 2)` and `norm.ppf(power)` give the two $z$ values; use `int(np.ceil(...))`. In the simulation draw an
`(trials, n)` array of differences, compute $t = \bar d/(s/\sqrt n)$ per row with `ddof=1`, and reject when $|t| >
z_{1-\alpha/2}$.
:::

:::solution
```python
import numpy as np
from scipy.stats import norm

def seeds_needed(delta, sigma, alpha=0.05, power=0.8):
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    return int(np.ceil((z * sigma / delta) ** 2))

def simulated_power(delta, sigma, n, trials=4000, seed=0, alpha=0.05):
    rng = np.random.default_rng(seed)
    d = rng.normal(delta, sigma, size=(trials, n))
    t = d.mean(axis=1) / (d.std(axis=1, ddof=1) / np.sqrt(n))
    return float(np.mean(np.abs(t) > norm.ppf(1 - alpha / 2)))
```
To detect a gain half the size of the seed-to-seed spread you need about 32 paired seeds; with the common 3 or 5 you will miss
it most of the time, and the "wins" you do see will be inflated by selection (the winner's curse). The simulation checks the
formula; it slightly overstates power for small $n$ because it uses a normal rather than a $t$ critical value. Doing this
calculation before running experiments is the single most useful habit for empirical ML research.
:::
:::

:::exercise [hard] Correcting for many benchmarks
Write `holm(pvals, alpha=0.05)` returning a boolean array of rejections by the Holm-Bonferroni procedure, and
`family_wise_error(m, trials=4000, seed=0, method="none")` that simulates `m` null benchmarks (independent uniform
$p$-values) and returns the fraction of trials with at least one rejection, without correction (`"none"`) or with Holm
(`"holm"`).

```python starter
import numpy as np

def holm(pvals, alpha=0.05):
    pass

def family_wise_error(m, trials=4000, seed=0, method="none"):
    pass
```

```python tests
import numpy as np
r = holm([0.01, 0.04, 0.03, 0.005], alpha=0.05)
assert list(r) == [True, False, False, True], f"got {list(r)}"
assert list(holm([0.001, 0.002, 0.003])) == [True, True, True]
assert not holm([0.06]).any()
fwe_none = family_wise_error(20)
fwe_holm = family_wise_error(20, method="holm")
assert abs(fwe_none - (1 - 0.95 ** 20)) < 0.03, f"uncorrected family-wise error {fwe_none:.3f}"
assert fwe_holm < 0.07, f"Holm should control it near 0.05, got {fwe_holm:.3f}"
```

:::hint
Sort the $p$-values with `np.argsort`. Walk through them in increasing order; the $k$-th (from 0) is rejected if
$p \le \alpha/(m - k)$, and you stop at the first one that is not. Map the decisions back to the original order.
:::

:::solution
```python
import numpy as np

def holm(pvals, alpha=0.05):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    reject = np.zeros(m, bool)
    for k, idx in enumerate(order):
        if p[idx] <= alpha / (m - k):
            reject[idx] = True
        else:
            break
    return reject

def family_wise_error(m, trials=4000, seed=0, method="none"):
    rng = np.random.default_rng(seed)
    P = rng.uniform(size=(trials, m))
    if method == "holm":
        return float(np.mean([holm(row).any() for row in P]))
    return float(np.mean((P < 0.05).any(axis=1)))
```
In the first test the sorted $p$-values are 0.005, 0.01, 0.03, 0.04 with thresholds 0.0125, 0.0167, 0.025, 0.05: the first two
pass and 0.03 fails, so the procedure stops and 0.04 is not rejected even though it is below its own threshold. Without
correction, 20 null benchmarks produce at least one "significant win" 64% of the time; Holm holds that near 5% while being
uniformly more powerful than plain Bonferroni.
:::
:::

:::summary
- Read empirical ML papers with a checklist: precise **claim**, strong and equally tuned **baselines**, **variance** over
  seeds and splits, **ablations**, **leakage**, **scale**, **metric**, **reproducibility**, and the **status** of each statement.
- Use **bootstrap intervals**, the **IQM** and **paired permutation tests**; never compare best-of-k seeds with single runs;
  compute the number of seeds needed before running.
- Gains often come from **tuning budgets**: report expected maximum performance against budget, and give baselines equal
  effort.
- Benchmarks get **reused, contaminated and saturated**; freeze test protocols, use fresh or generated test sets, and correct
  for **multiple comparisons** (Holm-Bonferroni).
- Good first problems are small, cheap to iterate, informative either way and attached to a live debate; this module's open
  problems table gives a dozen with first experiments.
- The path to a workshop paper: pre-register, reproduce, extend with one question, do the statistics, write and release code.
:::
