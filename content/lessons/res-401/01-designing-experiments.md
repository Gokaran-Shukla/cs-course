---
title: "Designing experiments"
minutes: 110
objectives:
  - "Turn a research claim into a testable hypothesis with a response, factors, units and replicates"
  - "Use randomisation, blocking and pairing to remove confounding and reduce variance"
  - "Design and analyse a two-level factorial experiment, including interactions"
  - "Compute the number of runs an experiment needs from a power analysis"
  - "Write an analysis plan before collecting data, and explain why it matters"
---

A colleague tells you their new caching layer makes the build server 18% faster. They ran the
old build ten times on Monday morning and the new build ten times on Monday afternoon, and the
afternoon runs were quicker on average. Is the cache any good? You cannot tell. The afternoon
may have been quieter on the shared machine; the file system cache may have been warm by then;
an operating system update may have landed at lunchtime. Every one of these explanations
predicts exactly the same data. Nothing was wrong with the *measurements*: the **design** of the
experiment made the question unanswerable before the first run started. This lesson is about
designing computational experiments (benchmarks, training runs, simulations, user studies) so
that the data you collect can actually support, or refute, the claim you care about.

## From a claim to an experiment

Every experiment starts from a **claim**: "the new cache speeds up builds", "dropout helps on
small datasets", "our scheduler reduces tail latency". To test it you need to pin down five
things.

* The **response** (or outcome) is what you measure: wall-clock build time, validation accuracy,
  99th-percentile latency. Choose it before you start, and choose one primary response. If you
  measure twelve things and report whichever moved, you are not testing a claim but searching
  for one.
* The **factors** are what you deliberately vary (cache on or off, dropout rate, scheduler).
  Each factor takes a set of **levels** (off/on; 0.0, 0.1, 0.3). A combination of levels is a
  **treatment** (or configuration).
* The **experimental unit** is the thing a treatment is applied to, and whose response you
  record: one build, one training run with one random seed, one request.
* **Replicates** are independent repetitions of the same treatment on different units. Without
  replicates you cannot separate the effect of the treatment from noise.
* **Nuisance variables** affect the response but are not of interest: which machine, the time of
  day, the random seed, the order of runs, the temperature of the processor.

Writing these down forces you to say what "faster" means. Faster on which inputs, on which
hardware, measured how, compared with what? A claim that cannot be written as "response $Y$ is
larger under treatment $B$ than under treatment $A$, for units drawn from population $P$" is not
yet a claim you can test.

The most important distinction in this lesson is between **variance** and **bias**. Noise makes
repeated measurements scatter: that is variance, and more replicates reduce it. A nuisance
variable that is *tangled up* with the treatment shifts the whole comparison in one direction:
that is bias, and no number of replicates removes it. In the build-server story, "afternoon" and
"cache on" always occur together. A variable that moves with the treatment in this way is a
**confounder**, and the treatment's effect is **confounded** with it.

## Randomisation: the cure for confounding

You cannot list every nuisance variable, let alone control them all. The great idea of
experimental design, due to Ronald Fisher in the 1920s and 1930s, is that you do not have to:
assign treatments to units **at random**, and every nuisance variable, known or unknown, is
independent of the treatment *by construction*. It still adds noise, but it can no longer
add bias.

To see this, simulate a machine that slowly heats up and throttles, so that each successive run
is a little slower. Version A truly takes 100 ms, version B truly takes 97 ms: B is 3 ms better.
We try three **run orders** (schedules): all A runs then all B runs; strict alternation
ABAB...; and **randomised blocks**, where runs are grouped in pairs and the order within each
pair is a coin flip.

```python run
import numpy as np

rng = np.random.default_rng(0)
TRUE_A, TRUE_B = 100.0, 97.0          # milliseconds; B is truly 3 ms faster
DRIFT = 0.25                          # each run is 0.25 ms slower than the one before
NOISE = 2.0                           # run-to-run noise (standard deviation, ms)
N = 20                                # runs per version

def run_experiment(schedule):
    """schedule: list of 'A'/'B' in run order. Returns the estimated effect mean(B) - mean(A)."""
    t = np.arange(len(schedule))
    true = np.where(np.array(schedule) == "A", TRUE_A, TRUE_B)
    y = true + DRIFT * t + rng.normal(0, NOISE, len(schedule))
    s = np.array(schedule)
    return y[s == "B"].mean() - y[s == "A"].mean()

def sequential():  return ["A"] * N + ["B"] * N
def alternating(): return ["A", "B"] * N
def random_blocks():
    out = []
    for _ in range(N):
        out += list(rng.permutation(["A", "B"]))
    return out

for name, make in [("sequential", sequential), ("alternating", alternating),
                   ("random blocks", random_blocks)]:
    est = np.array([run_experiment(make()) for _ in range(4000)])
    print(f"{name:14s} mean estimate {est.mean():+6.2f} ms   spread (sd) {est.std():.2f}   "
          f"concludes B slower in {(est > 0).mean():.0%} of experiments")
print("truth: B - A = -3.00 ms")
```

The sequential schedule does not merely add noise: on average it reports that B is *slower*, by
about 2 ms, because every B run happens later, on a hotter machine. The B runs sit, on average,
20 positions after the A runs, so the drift adds $0.25 \times 20 = 5$ ms to the B average relative to
the A average, more than cancelling the true 3 ms improvement. Every one of the 4,000 simulated
sequential experiments reaches the wrong conclusion, and more runs would only make it more
confident. Strict alternation reduces the bias to $0.25$ ms (B always runs one step after its A)
and randomised blocks remove it entirely.

Three practical rules follow.

1. **Never run all of one treatment, then all of another.** Interleave, and randomise the order.
2. **Randomise every assignment you can**: run order, which machine gets which configuration,
   which inputs go to which group, which seeds go with which model.
3. **Use a recorded random seed for the randomisation itself**, so the schedule can be
   reproduced and audited (lesson 5).

:::note Why not just alternate?
Strict alternation is better than sequential, but it is not random: if a nuisance variable
cycles with the same period (a cron job every two minutes, a garbage collector that runs every
other request), alternation lines up with it and you get bias again. Randomisation is the only
schedule that is safe against disturbances you did not think of.
:::

## Blocking and pairing: using structure to cut noise

Randomisation removes bias; **blocking** reduces variance. A **block** is a group of units that
are similar to each other on a nuisance variable: runs on the same machine, runs on the same input
file, training runs with the same random seed. If you compare treatments *within* blocks, the
block-to-block variation cancels.

The simplest block has two units, one per treatment: a **paired design**. Suppose each training
seed has its own "luck" $s_i$ that affects both models equally, plus independent noise. Model A's
accuracy on seed $i$ is $A_i = \mu_A + s_i + \varepsilon_i$ and model B's is
$B_i = \mu_B + s_i + \eta_i$. The per-seed difference is

$$
D_i = B_i - A_i = (\mu_B - \mu_A) + (\eta_i - \varepsilon_i),
$$

in which the seed luck $s_i$ has disappeared. In general, for any two measurements,

$$
\operatorname{Var}(B - A) = \sigma_A^2 + \sigma_B^2 - 2\rho\,\sigma_A\sigma_B,
$$

where $\rho$ is their correlation. Unpaired (independent) units have $\rho = 0$. Pairing on a shared
nuisance variable makes $\rho$ positive, sometimes close to 1, and the variance of the difference
collapses.

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(1)
n = 10                                     # seeds
seed_luck = rng.normal(0, 1.5, n)          # big seed-to-seed variation (accuracy points)
A = 76.0 + seed_luck + rng.normal(0, 0.3, n)
B = 76.5 + seed_luck + rng.normal(0, 0.3, n)   # B is truly 0.5 points better

print("correlation between A and B across seeds:", round(np.corrcoef(A, B)[0, 1], 3))
d = B - A
se_unpaired = np.sqrt(A.var(ddof=1) / n + B.var(ddof=1) / n)
se_paired = d.std(ddof=1) / np.sqrt(n)
print(f"estimated effect {d.mean():.3f}")
print(f"standard error if we ignore the pairing: {se_unpaired:.3f}")
print(f"standard error of the paired difference: {se_paired:.3f}")
print("unpaired (Welch) t-test p =", round(stats.ttest_ind(B, A, equal_var=False).pvalue, 4))
print("paired t-test p          =", round(stats.ttest_rel(B, A).pvalue, 6))
```

The same data give a p-value of about 0.3 when analysed as if unpaired and below 0.01 when the
pairing is respected: the paired standard error is three times smaller. The design (same seeds for both models) made a half-point effect visible;
the analysis must then **match the design**. A paired design analysed as unpaired throws away the
benefit; an unpaired design analysed as paired is simply wrong.

Blocking generalises the idea. With several machines, run every treatment on every machine, in
random order on each, and compare within machines. Fisher's slogan is worth memorising:
**"block what you can, randomise what you cannot."** Seeds in machine-learning experiments are
the most common blocking variable in computer science: if model B is compared with model A, use the
same seeds, the same data splits and the same data order for both, so that differences come from the
models and not from the luck of the draw. This trick is also called **common random numbers** in
simulation studies.

:::example Paired or not? A compiler-flag benchmark
**Problem.** You want to know whether a compiler flag speeds up a program. You have 8 input files
of very different sizes (from 0.2 s to 30 s of run time). Design the experiment and decide how to
analyse it.

**Plan.** The input file is a huge nuisance variable: run time varies a hundredfold between files,
while the flag might change it by a few percent. Make the input file a block.

**Solution.**

1. Run both builds on every file, several times each, in a randomised order per file.
2. Because effects are multiplicative ("3% faster") and run times span two orders of magnitude,
   analyse the **log** of run time: a 3% speedup is the same shift $\log(0.97) \approx -0.030$ on
   every file.
3. For each file compute $d_i = \overline{\log t}_{\text{flag},i} - \overline{\log t}_{\text{base},i}$, then
   a paired analysis on the eight $d_i$.

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(2)
base_time = np.array([0.2, 0.5, 1.1, 2.4, 5.0, 9.0, 16.0, 30.0])   # seconds, per file
reps = 5
log_base = np.log(base_time)[:, None] + rng.normal(0, 0.02, (8, reps))
log_flag = np.log(base_time * 0.97)[:, None] + rng.normal(0, 0.02, (8, reps))

d = log_flag.mean(axis=1) - log_base.mean(axis=1)
res = stats.ttest_1samp(d, 0.0)
lo, hi = res.confidence_interval(0.95)
print("per-file log differences:", np.round(d, 4))
print(f"geometric-mean speed ratio: {np.exp(d.mean()):.4f}  95% CI [{np.exp(lo):.4f}, {np.exp(hi):.4f}]")
print("paired p-value:", res.pvalue)
print("unpaired comparison of raw times, p =",
      stats.ttest_ind(np.exp(log_flag).ravel(), np.exp(log_base).ravel()).pvalue)
```

**Check.** The estimated ratio is close to the true 0.97, with a tight interval that excludes 1.
The unpaired test on raw times sees only enormous between-file variation and finds nothing. Same
data, same truth; the blocked analysis answers the question and the unblocked one cannot.
:::

## Factorial designs and interactions

Real systems have many knobs. The tempting approach is **one factor at a time** (OFAT): start from
a default, vary the first knob and keep its best value, then vary the second, and so on. OFAT is
inefficient, and worse, it is blind to **interactions**: cases where the effect of one factor
depends on the level of another. Thread pinning may help only when huge pages are enabled; a
larger learning rate may help only with a larger batch.

A **two-level full factorial design** (a $2^k$ design) runs every combination of $k$ factors, each
at a "low" level (coded $-1$) and a "high" level (coded $+1$). With $k = 3$ that is 8 treatments.
Every run is used to estimate every effect, which is why factorials are so efficient.

The **main effect** of factor $A$ is the average response at $A = +1$ minus the average at
$A = -1$:

$$
\text{effect}(A) = \bar y_{A+} - \bar y_{A-} = \frac{2}{N}\sum_{r=1}^{N} x_{A,r}\, y_r ,
$$

where $x_{A,r} \in \{-1, +1\}$ is the coded level of $A$ in run $r$ and $N$ is the number of runs
(each half of the runs has $A = +1$, the other half $A = -1$). The **interaction** $AB$ uses the
same formula with the product column $x_{A,r}x_{B,r}$: it is half the difference between the effect
of $A$ when $B$ is high and the effect of $A$ when $B$ is low. The coded columns are orthogonal,
so each effect is estimated independently of the others, with the same precision as if the whole
experiment had been spent on that one factor.

```python run
import itertools
import numpy as np

rng = np.random.default_rng(3)
# Three knobs of a server: A = huge pages, B = thread pinning, C = new allocator
design = np.array(list(itertools.product([-1, 1], repeat=3)))   # 8 rows: all combinations
A, B, C = design.T

def true_latency(A, B, C):
    # pinning helps only when huge pages are on (an AB interaction); the allocator helps a bit
    return 50 - 2.0 * A - 0.5 * B - 1.0 * C - 1.5 * A * B

reps = 3
y = np.array([[true_latency(a, b, c) + rng.normal(0, 0.5) for _ in range(reps)]
              for a, b, c in design]).mean(axis=1)

columns = {"A": A, "B": B, "C": C, "AB": A * B, "AC": A * C, "BC": B * C, "ABC": A * B * C}
for name, x in columns.items():
    effect = 2 * np.mean(x * y)          # = mean(y at +1) - mean(y at -1)
    print(f"effect {name:3s} = {effect:+6.2f} ms")
print("\nTrue effects are twice the model coefficients: A -4, B -1, C -2, AB -3, the rest 0.")
```

Pinning on its own (effect of $B$) looks almost useless, about $-1$ ms. But the $AB$ interaction
is large: with huge pages on, pinning saves $0.5 + 1.5 = 2$ ms on the coefficient scale; with huge
pages off it *costs* $1.5 - 0.5 = 1$ ms. An OFAT search that tested pinning with huge pages off
would have thrown it away.

When $k$ is large, $2^k$ runs become too many. **Fractional factorial** designs run a carefully
chosen half, quarter or smaller fraction, deliberately **aliasing** high-order interactions (which
are usually small) with main effects. For continuous knobs and many of them, **Latin hypercube**
sampling or Bayesian optimisation take over; those are search methods, whereas a factorial is a
measurement method.

## How many runs? Power analysis

A run is not free: a training run might take a GPU-day. Too few runs and you will miss real
effects (low **power**, math-222 lesson 7); too many and you waste resources. A **power analysis**
answers "how many replicates do I need to detect an effect of size $\delta$ with probability
$1 - \beta$ at significance level $\alpha$?".

For two independent groups with common standard deviation $\sigma$ and $n$ runs each, the estimated
difference $\bar y_B - \bar y_A$ has standard error $\sigma\sqrt{2/n}$. With a two-sided $z$-test we
reject when $|\hat\delta| > z_{1-\alpha/2}\,\sigma\sqrt{2/n}$. If the true difference is $\delta > 0$,
the probability of rejecting (ignoring the tiny chance of rejecting in the wrong direction) is

$$
1 - \beta = P\!\left(\hat\delta > z_{1-\alpha/2}\,\sigma\sqrt{2/n}\right)
= \Phi\!\left(\frac{\delta}{\sigma\sqrt{2/n}} - z_{1-\alpha/2}\right).
$$

Setting this equal to $1-\beta$ means $\delta/(\sigma\sqrt{2/n}) = z_{1-\alpha/2} + z_{1-\beta}$, so

$$
n = \frac{2\sigma^2\,(z_{1-\alpha/2} + z_{1-\beta})^2}{\delta^2}
\qquad\text{(per group, independent)},
\qquad
n = \frac{\sigma_D^2\,(z_{1-\alpha/2} + z_{1-\beta})^2}{\delta^2}
\qquad\text{(pairs)},
$$

where $\sigma_D$ is the standard deviation of a paired difference. Two lessons hide in these
formulas. First, $n$ grows as $1/\delta^2$: halving the effect you want to detect quadruples the
cost. Second, $\sigma$ enters squared, so a design that halves the noise (by pairing or blocking)
cuts the number of runs by four. Reducing noise is usually cheaper than buying more runs.

The $z$ formula is slightly optimistic for small $n$ because you will estimate $\sigma$ from the data
and use a $t$-test. The exact power of a $t$-test uses the **noncentral $t$ distribution**: the
test statistic has $\nu = n - 1$ degrees of freedom (paired) and noncentrality
$\lambda = \delta\sqrt{n}/\sigma_D$.

```python run
import numpy as np
from scipy import stats

def n_pairs_z(delta, sigma_d, alpha=0.05, power=0.8):
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return int(np.ceil((sigma_d * z / delta) ** 2))

def power_paired_t(n, delta, sigma_d, alpha=0.05):
    df = n - 1
    nc = delta * np.sqrt(n) / sigma_d
    tcrit = stats.t.ppf(1 - alpha / 2, df)
    return stats.nct.sf(tcrit, df, nc) + stats.nct.cdf(-tcrit, df, nc)

delta, sigma_d = 0.5, 0.6      # want to detect 0.5 accuracy points; paired sd 0.6
n = n_pairs_z(delta, sigma_d)
print("normal approximation says", n, "seeds")
for m in range(n - 1, n + 4):
    print(f"  n = {m:2d}: exact t-test power = {power_paired_t(m, delta, sigma_d):.3f}")

# Check by simulation: run the experiment 20,000 times with n = 14 seeds
rng = np.random.default_rng(0)
d = rng.normal(delta, sigma_d, size=(20_000, 14))
t = d.mean(axis=1) / (d.std(axis=1, ddof=1) / np.sqrt(14))
print("simulated power with 14 seeds:", np.mean(np.abs(t) > stats.t.ppf(0.975, 13)))
```

Where does $\sigma$ come from before you have data? From a **pilot study** (a few runs to measure
the noise), from previous experiments on the same system, or from the literature. Be conservative:
pilot estimates of $\sigma$ from five runs are themselves noisy.

:::example Sizing a seed study
**Problem.** You propose a regularisation trick and expect it to improve test accuracy by about 0.3
points. A pilot with 5 seeds for each model, using the same seeds for both, gave per-seed
differences with standard deviation 0.45 points. How many seeds do you need for 80% power at
$\alpha = 0.05$? And how many would you need if the runs were not paired, given that the accuracy of
each model alone varies with standard deviation 1.2 across seeds?

**Plan.** Use the paired formula with $\sigma_D = 0.45$, then the unpaired formula with
$\sigma = 1.2$, and check the paired answer with the exact $t$ power.

**Solution.**

1. $z_{0.975} + z_{0.8} = 1.960 + 0.842 = 2.802$.
2. Paired: $n = (0.45 \times 2.802 / 0.3)^2 = 4.203^2 \approx 17.7$, so 18 seeds.
3. Unpaired: $n = 2 \times 1.2^2 \times 2.802^2 / 0.3^2 \approx 251.2$, so 252 seeds **per model**.

```python run
import numpy as np
from scipy import stats

z = stats.norm.ppf(0.975) + stats.norm.ppf(0.8)
print("paired n   =", (0.45 * z / 0.3) ** 2)
print("unpaired n =", 2 * 1.2**2 * z**2 / 0.3**2)
for n in [18, 19, 20]:
    nc = 0.3 * np.sqrt(n) / 0.45
    tc = stats.t.ppf(0.975, n - 1)
    print(n, "seeds: exact paired t power", round(stats.nct.sf(tc, n - 1, nc), 3))
```

**Check.** The exact power at 18 seeds is about 0.76 and reaches 0.8 only at 20, the usual small
correction to the normal approximation (with so few pairs, estimating $\sigma_D$ costs power). The striking result is the factor of about 14 between the
designs: pairing seeds turns an impossible study into a cheap one. (And with the pilot's $\sigma_D$
estimated from only 5 pairs, it would be wise to budget a few more.)
:::

## Writing the analysis plan first

The last design decision is made with a pen, not a computer: **write down how you will analyse the
data before you see it.** Andrew Gelman and Eric Loken called the alternative the **garden of
forking paths**: even an honest researcher who runs only one analysis makes dozens of small choices
(which runs to exclude as "broken", which metric to report, whether to log-transform, when to stop
collecting) *after* seeing the data, and each choice nudges the result towards what they hoped for.
The p-values that come out are no longer valid, because the test was chosen by the data it tests.

A **pre-registered analysis plan** (it can be half a page in your lab notebook, dated before the
runs) states:

* the hypothesis, the primary response and the comparison;
* the design: treatments, units, blocks, randomisation, number of replicates and why (the power
  analysis);
* the stopping rule: "we will run exactly 20 seeds", not "until it is significant" (peeking,
  math-222 lesson 7);
* exclusion rules decided in advance: "a run whose training loss is NaN is rerun with the next seed";
* the statistical test and how multiple comparisons are handled (lesson 3).

Everything not in the plan is still allowed, but it is reported as **exploratory**, and its
p-values are treated as hints for the next experiment, not as evidence.

:::warning Common mistakes
1. **Sequential runs.** All A then all B confounds the treatment with time. Randomise run order
   within blocks.
2. **Pseudo-replication.** Ten measurements of one training run are not ten replicates of the
   *training procedure*; they replicate only the evaluation. The unit is whatever the treatment was
   applied to. If the claim is about a training method, the replicates are training runs with
   different seeds.
3. **Analysis that ignores the design.** Paired data analysed with an unpaired test (lost power),
   or blocked data pooled across blocks.
4. **Tuning on the test.** Choosing knob settings by looking at the same data you will use to
   report the effect. Split the budget: exploration first, then a fresh confirmatory run.
5. **One factor at a time** when factors may interact. Use a factorial, at least on the two or
   three knobs you care most about.
6. **No power analysis.** Five seeds "because that is what people do" can leave you with a coin
   flip's chance of detecting the effect you are claiming.
:::

:::quiz Quick check
- q: "You benchmark version A for an hour, then version B for an hour, on a machine whose background load slowly rises. What is the main problem?"
  options: ["Too few replicates, so the variance is high", "Treatment is confounded with time, so the comparison is biased", "The response variable is not defined", "There is nothing wrong if each hour has many runs"]
  answer: B
  solution: |
    1. Background load rises with time, and every B run happens later than every A run.
    2. So load moves with the treatment: it is a **confounder**, which biases the difference in one direction (B looks worse).
    3. More runs per hour do not help (D is wrong, and A is about variance, not bias): bias does not shrink with replicates.
    4. C is wrong: run time is a perfectly good response. The cure is randomised, interleaved run order.
- q: "Two models are trained on the same 10 seeds. Model accuracies vary with sd 1.0 across seeds, and the per-seed differences have sd 0.2. Roughly what is the correlation between the two models' accuracies?"
  options: ["0", "0.5", "0.98", "It cannot be determined"]
  answer: C
  solution: |
    1. Use $\operatorname{Var}(B-A) = \sigma_A^2 + \sigma_B^2 - 2\rho\sigma_A\sigma_B$ with $\sigma_A = \sigma_B = 1$.
    2. $0.2^2 = 0.04 = 2 - 2\rho$, so $\rho = 0.98$.
    3. A high correlation is exactly why pairing on seeds pays off: the variance of the difference is 50 times smaller than $2\sigma^2$.
- q: "In a $2^2$ factorial with responses $y_{--}=10$, $y_{+-}=14$, $y_{-+}=10$, $y_{++}=20$ (first sign is factor A, second is B), what is the AB interaction effect?"
  options: ["1", "3", "6", "10"]
  answer: B
  solution: |
    1. The AB column is the product of signs: $--\to +$, $+-\to -$, $-+\to -$, $++\to +$.
    2. Mean where AB $=+1$: $(10 + 20)/2 = 15$. Mean where AB $=-1$: $(14 + 10)/2 = 12$.
    3. Interaction effect $= 15 - 12 = 3$. Equivalently: A's effect is $14 - 10 = 4$ when B is low and $20 - 10 = 10$ when B is high; half their difference is $(10-4)/2 = 3$.
- q: "To detect an effect half as large with the same power and $\\alpha$, the number of runs must be multiplied by about"
  options: ["$\\sqrt 2$", "2", "4", "8"]
  answer: C
  solution: |
    1. The sample size formula has $\delta^2$ in the denominator: $n \propto 1/\delta^2$.
    2. Replacing $\delta$ by $\delta/2$ multiplies $n$ by $2^2 = 4$.
:::

## Exercises

:::exercise [easy] The variance of a difference
Write `var_diff(sa, sb, rho)` returning the variance of $B - A$ when $A$ and $B$ have standard
deviations `sa` and `sb` and correlation `rho`.

```python starter
def var_diff(sa, sb, rho):
    pass
```

```python tests
import math
assert math.isclose(var_diff(1, 1, 0), 2), "independent: variances add"
assert math.isclose(var_diff(2, 3, 0), 13)
assert math.isclose(var_diff(1, 1, 1), 0, abs_tol=1e-12), "perfectly correlated equal sds cancel"
assert math.isclose(var_diff(1, 1, 0.98), 0.04)
assert math.isclose(var_diff(1, 2, -0.5), 1 + 4 + 2), "negative correlation makes it worse"
```

:::solution
```python
def var_diff(sa, sb, rho):
    return sa**2 + sb**2 - 2 * rho * sa * sb
```
$\operatorname{Var}(B - A) = \operatorname{Var}(A) + \operatorname{Var}(B) - 2\operatorname{Cov}(A, B)$ and
$\operatorname{Cov}(A, B) = \rho\,\sigma_A\sigma_B$. Positive correlation (from pairing) shrinks the variance;
negative correlation would inflate it, which is why you never pair units that respond in opposite
directions to a nuisance variable.
:::
:::

:::exercise [easy] A randomised block schedule
Write `block_schedule(n_blocks, seed)` that returns a run order of length `2 * n_blocks`, made of
`n_blocks` consecutive pairs, each pair containing one `"A"` and one `"B"` in random order. Use
`np.random.default_rng(seed)` so the schedule is reproducible.

```python starter
import numpy as np

def block_schedule(n_blocks, seed):
    pass
```

```python tests
s = block_schedule(50, seed=1)
assert len(s) == 100
assert all(sorted(s[2*i:2*i+2]) == ["A", "B"] for i in range(50)), "each pair has one A and one B"
assert s == block_schedule(50, seed=1), "same seed, same schedule"
firsts = [s[2*i] for i in range(50)]
assert 10 < firsts.count("A") < 40, "the order within pairs should be random"
assert block_schedule(50, seed=2) != s
```

:::solution
```python
import numpy as np

def block_schedule(n_blocks, seed):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_blocks):
        if rng.random() < 0.5:
            out += ["A", "B"]
        else:
            out += ["B", "A"]
    return out
```
Each block is a small, balanced unit, so slow drift affects A and B almost equally within every
block, and the coin flip prevents any periodic disturbance from lining up with one treatment.
Seeding the generator makes the schedule itself part of the reproducible record.
:::
:::

:::exercise [medium] Runs per group
Write `n_per_group(delta, sigma, alpha=0.05, power=0.8, paired=False)` that returns the
normal-approximation sample size, rounded **up** to a whole number. For `paired=True`, `sigma` is
the standard deviation of a paired difference and the formula has no factor 2.

```python starter
import math
from scipy import stats

def n_per_group(delta, sigma, alpha=0.05, power=0.8, paired=False):
    pass
```

```python tests
assert n_per_group(1, 1) == 16, n_per_group(1, 1)
assert n_per_group(1, 1, paired=True) == 8
assert n_per_group(0.5, 1) == 63, "half the effect, about four times the runs"
assert n_per_group(0.3, 0.45, paired=True) == 18
assert n_per_group(1, 1, power=0.9) == 22
assert n_per_group(1, 1, alpha=0.01) == 24
```

:::hint
$z_{1-\alpha/2}$ is `stats.norm.ppf(1 - alpha/2)` and $z_{1-\beta}$ is `stats.norm.ppf(power)`.
Use `math.ceil` for rounding up.
:::

:::solution
```python
import math
from scipy import stats

def n_per_group(delta, sigma, alpha=0.05, power=0.8, paired=False):
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    factor = 1 if paired else 2
    return math.ceil(factor * (sigma * z / delta) ** 2)
```
For $\delta = \sigma = 1$: $2 \times 2.802^2 = 15.7$, so 16 per group. Rounding *up* matters: rounding
down gives power just below the target. Raising power to 0.9 replaces 0.842 by 1.282, and lowering
$\alpha$ to 0.01 replaces 1.960 by 2.576; both increase $n$.
:::
:::

:::exercise [medium] Effects in a 2x2 factorial
Write `factorial_2x2(y)` where `y` is a list of four responses in the order
`(A-,B-), (A+,B-), (A-,B+), (A+,B+)`. Return a dict with keys `"A"`, `"B"`, `"AB"` giving the main
effects and the interaction effect.

```python starter
def factorial_2x2(y):
    pass
```

```python tests
import math
e = factorial_2x2([10, 14, 10, 20])
assert math.isclose(e["A"], 7) and math.isclose(e["B"], 3) and math.isclose(e["AB"], 3), e
e = factorial_2x2([5, 5, 5, 5])
assert all(math.isclose(v, 0) for v in e.values())
e = factorial_2x2([0, 2, 3, 5])
assert math.isclose(e["AB"], 0), "additive effects have no interaction"
assert math.isclose(e["A"], 2) and math.isclose(e["B"], 3)
```

:::hint
Write the coded columns: A is `[-1, 1, -1, 1]`, B is `[-1, -1, 1, 1]`, and AB is their product.
Each effect is the mean of the responses where the column is $+1$ minus the mean where it is $-1$,
which equals `2 * mean(column * y)`.
:::

:::solution
```python
def factorial_2x2(y):
    A = [-1, 1, -1, 1]
    B = [-1, -1, 1, 1]
    AB = [a * b for a, b in zip(A, B)]
    def effect(col):
        return 2 * sum(c * v for c, v in zip(col, y)) / len(y)
    return {"A": effect(A), "B": effect(B), "AB": effect(AB)}
```
For `[10, 14, 10, 20]`: $A$ is $(14 + 20)/2 - (10 + 10)/2 = 7$, $B$ is $(10 + 20)/2 - (10 + 14)/2 = 3$,
and $AB$ is $(10 + 20)/2 - (14 + 10)/2 = 3$. A zero interaction means the effect of A does not
depend on B: the response surface is additive.
:::
:::

:::exercise [hard] Power by simulation
Write `simulated_power(n, delta, sigma_d, alpha=0.05, reps=20000, seed=0)` that estimates the power
of a two-sided **paired $t$-test** by simulation: draw `reps` experiments of `n` paired differences
from a normal distribution with mean `delta` and standard deviation `sigma_d`, compute each
experiment's $t$ statistic, and return the fraction that reject at level `alpha`. Vectorise it
with numpy (no Python loop over experiments).

```python starter
import numpy as np
from scipy import stats

def simulated_power(n, delta, sigma_d, alpha=0.05, reps=20000, seed=0):
    pass
```

```python tests
import numpy as np
from scipy import stats
def exact(n, delta, s, alpha=0.05):
    nc = delta * np.sqrt(n) / s; tc = stats.t.ppf(1 - alpha / 2, n - 1)
    return stats.nct.sf(tc, n - 1, nc) + stats.nct.cdf(-tc, n - 1, nc)
for n, d, s in [(14, 0.5, 0.6), (5, 1.0, 1.0), (30, 0.2, 1.0)]:
    p = simulated_power(n, d, s)
    assert abs(p - exact(n, d, s)) < 0.02, (n, d, s, p, exact(n, d, s))
p0 = simulated_power(10, 0.0, 1.0)
assert abs(p0 - 0.05) < 0.01, f"with no effect, power equals alpha; got {p0}"
```

:::hint
Draw an array of shape `(reps, n)`. Row means and row standard deviations (`ddof=1`) give a vector
of $t$ statistics in one line. Reject when `abs(t) > stats.t.ppf(1 - alpha/2, n - 1)`.
:::

:::solution
```python
import numpy as np
from scipy import stats

def simulated_power(n, delta, sigma_d, alpha=0.05, reps=20000, seed=0):
    rng = np.random.default_rng(seed)
    d = rng.normal(delta, sigma_d, size=(reps, n))
    t = d.mean(axis=1) / (d.std(axis=1, ddof=1) / np.sqrt(n))
    crit = stats.t.ppf(1 - alpha / 2, n - 1)
    return float(np.mean(np.abs(t) > crit))
```
Simulation is the universal power calculator: when your test is a bootstrap, a permutation test or
something with no formula, you can still estimate power by simulating data from a plausible model
and running the real analysis. With 20,000 replicates the Monte Carlo standard error of a power
near 0.8 is $\sqrt{0.8 \times 0.2 / 20000} \approx 0.003$. With $\delta = 0$ the "power" is the type I
error rate, a useful sanity check that the test is calibrated.
:::
:::

:::exercise [hard] Rescuing a confounded experiment
Someone ran a benchmark with a known linear drift but recorded the run order. Write
`drift_adjusted_effect(times, labels)` where `times[i]` is the response of run `i` (in run order) and
`labels[i]` is `"A"` or `"B"`. Fit the linear model
$y_i = \beta_0 + \beta_1 i + \beta_2 [\text{label}_i = B] + \varepsilon_i$ by least squares and return
$\hat\beta_2$, the effect of B adjusted for drift.

```python starter
import numpy as np

def drift_adjusted_effect(times, labels):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
labels = ["A"] * 30 + ["B"] * 30                 # the bad, sequential design
t = np.arange(60)
y = np.where(np.array(labels) == "B", 97.0, 100.0) + 0.15 * t + rng.normal(0, 1, 60)
naive = y[30:].mean() - y[:30].mean()
adj = drift_adjusted_effect(y, labels)
assert naive > -1.0, "the naive estimate is badly biased"
assert abs(adj - (-3.0)) < 1.2, f"adjusted estimate should be near -3, got {adj}"
lab2 = ["A", "B"] * 30
y2 = np.where(np.array(lab2) == "B", 5.0, 3.0) + 0.0 * np.arange(60)
assert abs(drift_adjusted_effect(y2, lab2) - 2.0) < 1e-9
```

:::hint
Build a design matrix with three columns: ones, the run index `np.arange(n)`, and an indicator that
is 1 for B runs. `np.linalg.lstsq(X, y, rcond=None)[0]` returns the coefficients.
:::

:::solution
```python
import numpy as np

def drift_adjusted_effect(times, labels):
    y = np.asarray(times, dtype=float)
    n = len(y)
    is_b = (np.asarray(labels) == "B").astype(float)
    X = np.column_stack([np.ones(n), np.arange(n), is_b])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    return float(beta[2])
```
This is **covariate adjustment** (analysis of covariance): the drift is modelled explicitly and its
contribution removed. It rescues the estimate only because the drift really is linear and was
recorded. Notice how much noisier the adjusted estimate is than a randomised design would be: in
the sequential design, run index and treatment are strongly correlated, so the regression has
little independent information to separate them (the standard error of $\hat\beta_2$ is large). An
unmodelled, non-linear drift would still bias it. Adjustment is a repair; randomisation is the
prevention.
:::
:::

:::summary
- Write the claim as an experiment: a primary **response**, **factors** with **levels**, the **experimental unit**, **replicates**, and the **nuisance variables** you expect.
- Noise causes variance, which replicates reduce; a **confounder** causes bias, which they do not. **Randomise** run order and assignments to break confounding with anything you did not think of.
- **Block** on big nuisance variables (machine, input, seed) and analyse within blocks; pairing cuts $\operatorname{Var}(B-A) = \sigma_A^2 + \sigma_B^2 - 2\rho\sigma_A\sigma_B$ dramatically. The analysis must match the design.
- **Factorial designs** estimate every main effect and **interaction** from every run; one-factor-at-a-time misses interactions.
- **Power analysis**: $n = 2\sigma^2(z_{1-\alpha/2} + z_{1-\beta})^2/\delta^2$ per group, or with $\sigma_D^2$ and no factor 2 for pairs; check small $n$ with the noncentral $t$ or by simulation.
- **Write the analysis plan first**: hypothesis, design, stopping rule, exclusions and test. Anything else is exploratory.
:::
