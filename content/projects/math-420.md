---
title: "Project: A concentration bound, proved and tested"
---

Research papers on randomised algorithms make claims of the form "with probability at least
$1 - \delta$, the output is within $\varepsilon$ of the truth, using $O(\varepsilon^{-2}\log(1/\delta))$ samples".
In this project you make such a claim yourself, about a randomised algorithm of your choice, and then
put it on trial. You will **prove** a tail bound with the tools of lesson 1 (and, if your algorithm
needs them, lessons 2, 4 and 6), **implement** the algorithm, and design an **experiment** that could
catch the bound being false: enough trials to resolve small probabilities, honest confidence
intervals, adversarial inputs, and a measurement of how tight the bound is. A proof with a bug and a
simulation with a bug rarely fail in the same way, so the two together are far more convincing than
either alone. Build it yourself first; a complete reference solution for one algorithm is at the very
end, folded away.

## What you'll build

Three deliverables.

1. **A proof note** (Markdown with KaTeX, or LaTeX), one to two pages: the algorithm, the input class,
   the precise **bad event**, the theorem with explicit constants, and a complete proof that says where
   independence is used and which inequality is applied.
2. **`bound.py`**: the algorithm, a function returning your bound for given parameters, and, where it
   can be computed, the **exact** failure probability.
3. **`experiment.py`** (or a notebook): a harness that runs the algorithm many times, estimates the
   failure probability with a confidence interval, tests the data against the bound, repeats this on
   several input families, and reports how tight the bound is.

Pick one algorithm. Good choices, each with the bound you would prove:

| Algorithm | Bad event | Tool |
|---|---|---|
| Median or quantile by random sampling | output's rank is off by more than $\varepsilon n$ | Hoeffding or Chernoff on a count |
| Estimating a fraction (polling, Monte Carlo integration) | estimate off by more than $\varepsilon$ | Hoeffding |
| Majority vote of a two-sided-error algorithm | majority wrong | Chernoff (dsa-330, lesson 1) |
| Randomised quicksort | recursion depth above $c\ln n$ | Chernoff on good pivots along a path, union bound |
| Hashing $n$ keys into $n$ buckets | maximum load at least $a$ | Chernoff and union bound (lesson 1) |
| Count-min sketch | an estimate exceeds the truth by more than $\varepsilon\|f\|_1$ | Markov per row, independence across rows |
| Johnson-Lindenstrauss random projection | some pairwise distance distorted by more than $1 \pm \varepsilon$ | chi-square (sub-exponential) tails, union bound |
| Random walk sampling on an expander | walk average off by more than $\varepsilon$ | expander Chernoff bound (Gillman) |

A finished run of the reference solution prints a table like this, for the sampled median with
$\varepsilon = 0.1$:

```text
   s   Hoeffding     KL bound    exact       empirical (95% upper)   consistent
  51   0.7212        0.7062      0.1470      0.1510 (0.1552)         yes
 101   0.2653        0.2545      0.0418      0.0423 (0.0447)         yes
 201   0.0359        0.0331      0.0041      0.0043 (0.0052)         yes
 301   0.0049        0.0043      0.0005      0.0006 (0.0010)         yes
fitted decay rate of the exact failure probability: 0.0231 per sample; Hoeffding exponent 0.0200
```

## Specification

Your work must:

1. **State the theorem precisely.** Name the parameters (input size $n$, sample size or repetitions $s$,
   accuracy $\varepsilon$, confidence $\delta$), the probability space (whose coins?), and the bad event. Give a
   bound with explicit constants, and solve it for the parameter a user would choose, for example
   $s \ge \ln(2/\delta)/(2\varepsilon^2)$.
2. **Prove it completely.** Every inequality named; every use of independence justified; the union bound
   written out with the number of events. If you use a simplified Chernoff form, check its range of
   validity ($\delta \le 1$ for $e^{-\delta^2\mu/3}$).
3. **Implement the algorithm and the bound.** The algorithm must use its own random generator passed in
   as an argument, so experiments are reproducible and trials independent.
4. **Estimate failure probabilities honestly.** For at least four parameter settings, chosen so the bound
   is between about $10^{-3}$ and $0.5$ (so it is testable), run enough independent trials to resolve the
   failure rate, and report the count, the rate and a one-sided 95% upper confidence limit
   (Clopper-Pearson).
5. **Test the bound.** For each setting, a one-sided binomial test of "true failure probability $\le$ bound"
   must not reject at level $0.001$. Report the p-values.
6. **Try to break it.** Run at least three input families, including one designed to be hard (sorted,
   reversed, many duplicates, adversarial key sets, a graph with a bottleneck, whatever suits your
   algorithm), and say why the bound does or does not depend on the input.
7. **Measure tightness.** Compare the bound with the empirical rate and, where you can, the exact value.
   Fit the exponential decay rate of the failure probability and compare it with your bound's exponent.

The following harness, which you may copy, does items 4 and 5 for any function `run_once(rng)` that
returns `True` when the bad event happens. Here it is applied to a toy algorithm, estimating a coin's
bias from 50 flips, whose failure probability Hoeffding bounds by $2e^{-2 \cdot 50 \cdot 0.15^2} \approx 0.21$.

```python run
import numpy as np
from scipy.stats import binomtest

def estimate_failure(run_once, trials, seed=0):
    """Failure count, rate and one-sided 95% Clopper-Pearson upper limit."""
    rng = np.random.default_rng(seed)
    k = sum(bool(run_once(rng)) for _ in range(trials))
    upper = binomtest(k, trials, 0.5, alternative="less").proportion_ci(0.95, method="exact").high
    return k, k / trials, upper

def consistent_with(k, trials, bound, level=1e-3):
    """One-sided test of H0: failure probability <= bound. Small p-value = evidence against the bound."""
    p = binomtest(k, trials, min(bound, 1.0), alternative="greater").pvalue
    return p >= level, p

p_true, n_flips, eps = 0.3, 50, 0.15
run_once = lambda rng: abs(rng.binomial(n_flips, p_true) / n_flips - p_true) >= eps
bound = 2 * np.exp(-2 * n_flips * eps ** 2)
k, rate, upper = estimate_failure(run_once, 20_000)
ok, pval = consistent_with(k, 20_000, bound)
print(f"bound {bound:.4f}; empirical {rate:.4f} (95% upper limit {upper:.4f}); consistent: {ok} (p = {pval:.3g})")
# A deliberately wrong "bound" is rejected:
ok, pval = consistent_with(k, 20_000, rate / 3)
print(f"claimed bound {rate / 3:.4f}: consistent: {ok} (p = {pval:.2g})")
```

## Leads

**First step.** Write the bad event in words, then as a statement about a **count** or an **average**.
Almost every concentration proof in algorithms has the shape "the algorithm fails only if a sum of
independent indicators is far from its mean". Until you can write that sentence for your algorithm, do
not write code.

### Lead 1: reduce the bad event to a sum

The algorithm's output is usually a complicated function of its random choices; the sum is hidden inside
the failure event, not the output.

:::hint
For the sampled median: the output is too small only if at least half of the samples fall among the
smallest $(\tfrac12 - \varepsilon)n$ elements. That is a statement about $X$ = the number of samples in that set,
a binomial variable with mean at most $(\tfrac12 - \varepsilon)s$. For quicksort's depth: follow one element down
the recursion; each pivot is "good" (shrinks its subproblem to at most $\tfrac34$) with probability at least
$\tfrac12$, independently of the past, and the depth is large only if few of the first $c\ln n$ pivots were good.
Then take a union bound over the $n$ elements.
:::

### Lead 2: choose and optimise the inequality

Hoeffding is simplest; Chernoff is better when the mean is far from $\tfrac12$; the KL form is the best
exponential rate; McDiarmid handles functions that are not sums.

:::hint
Write the bound as $e^{-s\cdot I(\varepsilon)}$ and compare exponents $I$: Hoeffding gives $2\varepsilon^2$, the KL form gives
$D(q\|p)$ (exercise in lesson 1). They differ a lot when the indicator's probability $p$ is small, as in
balls-into-bins or count-min sketch; there, use Chernoff's relative form, which depends on the mean. For
a union bound over $N$ events, solve $N e^{-sI} \le \delta$ only at the end.
:::

### Lead 3: get the details right

Proofs fail at boundaries: ceilings, ties, even sample sizes, "$\ge$" versus "$>$".

:::hint
Decide how your algorithm breaks ties and how rank is defined when values repeat, and make the proof match
the code. If you sample **without** replacement, Hoeffding's inequality still holds (Hoeffding proved this
in his 1963 paper), but say so and cite it; if your code reuses random numbers across trials, the trials
are not independent and the confidence intervals are wrong. Choose an odd sample size for medians, or
define the median of an even sample explicitly.
:::

### Lead 4: plan the number of trials

A failure probability $p$ needs about $1/p$ trials just to see one failure, and $c/(p\,r^2)$ trials to estimate
it with relative error $r$.

:::hint
Pick parameter settings where the bound is between $10^{-3}$ and $0.5$; below that you cannot test cheaply. With
$T$ trials and zero failures, the 95% upper limit is about $3/T$ (the "rule of three"). Vectorise: simulate all
trials at once with NumPy arrays of shape `(trials, s)` when memory allows, or in batches. For exact values,
`scipy.stats.binom.sf` gives binomial tails directly.
:::

### Lead 5: look for inputs that hurt

A bound that holds "for every input" should be tested on inputs that a naive implementation gets wrong.

:::hint
Comparison-based algorithms (medians, quicksort) depend only on the relative order of the input, so random
choices make them input-independent; check this by running sorted, reversed and random inputs, and inputs with
many repeated values. Hash-based algorithms are different: with a fixed hash function an adversary can choose
colliding keys (dsa-330, lesson 6); with a universal family drawn at random the bound holds again. Your
experiment can demonstrate both.
:::

### Lead 6: measure the slack

A bound that is off by a factor of 100 is still a valid theorem, but you should know where the factor comes
from.

:::hint
Plot $\ln(\text{failure probability})$ against the parameter $s$: exponential tails give straight lines. Fit the slope
of the exact or empirical curve (use only points with enough failures) and compare it with the bound's exponent.
The usual sources of slack are the worst-case variance in Hoeffding, the missing $1/\sqrt{s}$ prefactor, and the
union bound counting overlapping events many times.
:::

## How to test

| Check | How | Expected |
|---|---|---|
| Algorithm correct without randomness issues | tiny inputs, all outputs enumerated | output always valid (for example, an element of the input) |
| Bound function | compare with a hand computation for one setting | agrees to 4 digits |
| Exact probability | compare with brute-force enumeration for tiny $n$ and $s$ | agrees exactly |
| Empirical versus exact | 95% interval of the empirical rate | contains the exact value in most settings |
| Bound holds | one-sided binomial test, level $10^{-3}$ | no rejection |
| A wrong bound is caught | test the bound divided by 3 or 10 | rejected for at least one setting |
| Input independence | three or more input families | rates agree within their intervals (or you explain why not) |
| Reproducibility | rerun with the same seed | identical numbers |

The "wrong bound is caught" row is important: it shows your experiment has the **power** to detect a false
claim. An experiment that would pass any bound tests nothing.

## Stretch goals

* **All quantiles at once.** The Dvoretzky-Kiefer-Wolfowitz inequality, with Pascal Massart's sharp constant
  (1990), says $\Pr\big[\sup_x|F_s(x) - F(x)| > \varepsilon\big] \le 2e^{-2s\varepsilon^2}$ for the empirical CDF of $s$ samples.
  Use it to bound the ranks of every sample quantile simultaneously, with no union bound, and test it.
* **A lower bound.** Show that any sampling algorithm needs $s = \Omega(\varepsilon^{-2}\log(1/\delta))$ samples, by
  comparing two inputs whose medians differ but whose samples are hard to tell apart (bound the total variation
  distance between the two sample distributions, lesson 6). Check numerically that your algorithm's sample size
  is within a constant factor of it.
* **Bernstein.** Rederive your bound with Bernstein's inequality and find the parameter range where it beats
  Hoeffding.
* **Median of means.** For a heavy-tailed variable (Pareto with finite variance), compare the empirical mean
  with the median-of-means estimator: split $s$ samples into $k = \lceil 8\ln(1/\delta)\rceil$ groups, average each,
  take the median. Prove its sub-Gaussian-type guarantee with Chebyshev per group and Hoeffding over groups,
  and show experimentally that the plain mean's failure rate is far worse.
* **Derandomise.** For max cut or MAX-3SAT, compare the randomised algorithm's distribution of results with
  the method of conditional expectations (lesson 2).

:::challenge Build your own
Concentration of measure is an active research area, and many open problems start exactly where this project
ends. Each idea below has a concrete place to start.

1. **Concentration for Markov chain samples.** MCMC estimates use dependent samples, so Hoeffding does not apply.
   *Lead:* read David Gillman's "A Chernoff bound for random walks on expander graphs" (1993) and Daniel
   Paulin's "Concentration inequalities for Markov chains by Marton couplings and spectral methods" (2015), where
   the spectral gap of lesson 4 replaces independence. First milestone: estimate the fraction of vertices in a
   fixed set by a random walk on a random 4-regular graph and by independent sampling, and plot both failure
   rates against the number of samples, together with the expander Chernoff bound.
2. **Matrix concentration and graph sparsification.** Daniel Spielman and Nikhil Srivastava (2008) showed that
   sampling edges with probability proportional to their effective resistance (lesson 4) preserves every
   quadratic form $x^\top Lx$ within $1 \pm \varepsilon$. *Lead:* the proof uses the matrix Chernoff bound, explained in
   Joel Tropp's monograph *An Introduction to Matrix Concentration Inequalities*. First milestone: sparsify a
   dense random graph to $O(n\log n/\varepsilon^2)$ edges and measure the worst relative error over the eigenvalues
   of $L^{+1/2}\tilde LL^{+1/2}$.
3. **Johnson-Lindenstrauss in practice.** *Lead:* prove the JL lemma from chi-square concentration (Sanjoy
   Dasgupta and Anupam Gupta's short paper "An elementary proof of a theorem of Johnson and Lindenstrauss" is
   the classic), then test it on a real dataset such as the MNIST handwritten digits or a bag-of-words corpus,
   comparing Gaussian, sign and sparse (Achlioptas, or the sparse JL transforms of Kane and Nelson) projection
   matrices. First milestone: the empirical distribution of distortions for 1,000 points as the target
   dimension varies, against the bound's prediction.
4. **Time-uniform bounds.** The union bound over all times in lesson 6's last exercise is wasteful. *Lead:* read
   "Time-uniform, nonparametric, nonasymptotic confidence sequences" by Howard, Ramdas, McAuliffe and Sekhon,
   which uses supermartingales and Ville's inequality to get bounds valid at every time simultaneously. First
   milestone: implement one of their boundaries for bounded variables and compare its width over time with the
   Hoeffding-plus-union-bound boundary, empirically checking coverage over whole paths.
5. **The power of two choices.** Putting each key in the less loaded of two random buckets reduces the maximum
   load from $\Theta(\log n/\log\log n)$ to $\ln\ln n/\ln 2 + O(1)$ (Azar, Broder, Karlin and Upfal, 1994). *Lead:*
   the proof is the "layered induction" in chapter 17 of Mitzenmacher and Upfal's *Probability and Computing*,
   which applies Chernoff bounds level by level. First milestone: simulate both schemes up to $n = 10^7$, fit the
   growth of the maximum load, and check the layered-induction bound for $n = 10^6$.
6. **Privacy and accuracy.** The Laplace mechanism of differential privacy adds noise to answers; its accuracy is a
   concentration statement. *Lead:* chapter 3 of Dwork and Roth's *The Algorithmic Foundations of Differential
   Privacy*. First milestone: release 1,000 private counting queries on a synthetic dataset, prove a bound on the
   maximum error over all queries with a union bound over Laplace tails, and test it.
:::

## Reference solution

Open this only after you have a proof and an experiment of your own. It treats the sampled median, the first
row of the table above, in about 70 lines of code plus a proof note.

:::solution Show a reference solution
**The proof note.**

*Algorithm.* Given an array $a$ of $n$ distinct numbers and an odd sample size $s$, draw indices
$I_1, \dots, I_s$ independently and uniformly from $\{0, \dots, n-1\}$ (with replacement) and output the median of
$a_{I_1}, \dots, a_{I_s}$, that is, the sample element of sample rank $(s+1)/2$.

*Theorem.* Let $\operatorname{rank}(x)$ be the number of elements of $a$ smaller than $x$, so ranks are $0..n-1$. For
$0 < \varepsilon < \tfrac12$, the output $m$ satisfies
$$\Pr\Big[\big|\operatorname{rank}(m) - \tfrac n2\big| > \varepsilon n\Big] \le 2e^{-2s\varepsilon^2},$$
so $s \ge \ln(2/\delta)/(2\varepsilon^2)$ samples give an $\varepsilon$-approximate median with probability at least $1 - \delta$,
whatever $n$ and whatever the order of the input.

*Proof.* Let $L = \{i : \operatorname{rank}(a_i) < (\tfrac12 - \varepsilon)n\}$, so $|L| \le (\tfrac12 - \varepsilon)n + 1$; to keep constants clean
assume $(\tfrac12 - \varepsilon)n$ is an integer, so $|L| = (\tfrac12 - \varepsilon)n$ exactly. Let $X = \sum_{j=1}^s\mathbf 1\{I_j \in L\}$, a sum of
$s$ independent indicators (the indices are drawn independently), each with mean $p = |L|/n = \tfrac12 - \varepsilon$. The
output has rank below $(\tfrac12 - \varepsilon)n$ only if at least $(s+1)/2$ samples lie in $L$, i.e.
$X/s \ge \tfrac{s+1}{2s} > \tfrac12 = p + \varepsilon$. By Hoeffding's inequality (lesson 1),
$\Pr[X/s - p \ge \varepsilon] \le e^{-2s\varepsilon^2}$. Symmetrically, with $H = \{i : \operatorname{rank}(a_i) > (\tfrac12 + \varepsilon)n\}$,
$|H| \le (\tfrac12 - \varepsilon)n$, the output is too large only if at least $(s+1)/2$ samples lie in $H$, with the same
bound. A union bound over the two events gives $2e^{-2s\varepsilon^2}$. The argument uses only ranks, so the bound holds for
every input order. $\square$

*Exact value.* With $X_L \sim \text{Bin}(s, |L|/n)$ and $X_H \sim \text{Bin}(s, |H|/n)$, the failure probability is exactly
$\Pr[X_L \ge \tfrac{s+1}2] + \Pr[X_H \ge \tfrac{s+1}2]$: the two events are disjoint, because both would need more than half of
the samples.

**The code.** Ranks are simulated directly, which is exact because the algorithm depends only on ranks; a second
experiment runs the real algorithm on actual arrays to confirm input independence.

```python run
import numpy as np
from scipy import stats
from scipy.stats import binomtest

def sampled_median(a, s, rng):
    sample = a[rng.integers(0, len(a), size=s)]
    return np.partition(sample, s // 2)[s // 2]

def hoeffding_bound(s, eps):
    return min(1.0, 2 * np.exp(-2 * s * eps ** 2))

def kl_bound(s, eps):
    q, p = 0.5, 0.5 - eps
    D = q * np.log(q / p) + (1 - q) * np.log((1 - q) / (1 - p))
    return min(1.0, 2 * np.exp(-s * D))

def exact_failure(n, s, eps):
    L = int(np.ceil((0.5 - eps) * n))                 # ranks 0..L-1 are too small
    H = n - 1 - int(np.floor((0.5 + eps) * n))        # ranks above (1/2 + eps) n are too large
    need = (s + 1) // 2
    return stats.binom.sf(need - 1, s, L / n) + stats.binom.sf(need - 1, s, H / n)

def simulate_ranks(n, s, eps, trials, rng):
    """Failures of the sampled median, simulated through ranks (valid for any input)."""
    ranks = rng.integers(0, n, size=(trials, s), dtype=np.int32)
    med = np.partition(ranks, s // 2, axis=1)[:, s // 2]
    return int(np.sum(np.abs(med - n / 2) > eps * n))

n, eps, trials = 100_000, 0.1, 20_000
rng = np.random.default_rng(42)
print("   s   Hoeffding     KL bound    exact       empirical (95% upper)   consistent")
rows = []
for s in [51, 101, 201, 301]:
    k = simulate_ranks(n, s, eps, trials, rng)
    upper = binomtest(k, trials, 0.5, alternative="less").proportion_ci(0.95, method="exact").high
    hb = hoeffding_bound(s, eps)
    p_val = binomtest(k, trials, hb, alternative="greater").pvalue
    ex = exact_failure(n, s, eps)
    rows.append((s, ex))
    print(f"{s:4d}   {hb:.4f}        {kl_bound(s, eps):.4f}      {ex:.4f}      "
          f"{k / trials:.4f} ({upper:.4f})         {'yes' if p_val >= 1e-3 else 'NO'}")

ss, ex = np.array(rows).T
slope = -np.polyfit(ss, np.log(ex), 1)[0]
print(f"fitted decay rate of the exact failure probability: {slope:.4f} per sample; Hoeffding exponent {2 * eps ** 2:.4f}")

# Power check: a bound three times too small must be rejected somewhere.
k = simulate_ranks(n, 101, eps, trials, rng)
print("a false bound (exact / 3) rejected:", binomtest(k, trials, exact_failure(n, 101, eps) / 3,
                                                        alternative="greater").pvalue < 1e-3)

# Input independence: run the real algorithm on three input orders.
s, T = 101, 4000
base = rng.permutation(n).astype(float)
inputs = {"random order": base, "sorted": np.sort(base), "reversed": np.sort(base)[::-1].copy()}
for name, a in inputs.items():
    order = np.argsort(np.argsort(a))                 # rank of each value (values are distinct)
    rank_of = dict(zip(a.tolist(), order.tolist()))
    fails = sum(abs(rank_of[float(sampled_median(a, s, rng))] - n / 2) > eps * n for _ in range(T))
    print(f"{name:12s}: failure rate {fails / T:.4f}  (exact {exact_failure(n, s, eps):.4f})")
```

**What the numbers say.**

* The bound holds in every setting, and the binomial test never rejects, while a bound one third of the exact value
  is rejected: the experiment has the power to catch a false claim.
* The Hoeffding bound is about 5 to 10 times larger than the truth, and the factor grows with $s$. Two sources: the
  missing $1/\sqrt s$ prefactor, and the exponent. The exact decay rate (about 0.023 per sample) is a little better than
  Hoeffding's $2\varepsilon^2 = 0.02$ and the KL exponent $D(\tfrac12\|\tfrac12 - \varepsilon) \approx 0.0204$; at these small $s$ the fitted
  slope also absorbs the polynomial prefactor and the extra half sample needed in the tail set.
* The three input orders give the same failure rate up to sampling noise, as the rank argument predicts. With repeated
  values the theorem needs a convention: define the rank of a value as an interval of positions and count a success when
  the interval meets the target band; the proof goes through unchanged with $L$ and $H$ defined by strict inequalities.
* The sample size needed does not depend on $n$ at all: 301 samples locate the median of a billion numbers to within
  ten percentiles with probability above 0.99, which is why databases estimate quantiles by sampling.
:::
