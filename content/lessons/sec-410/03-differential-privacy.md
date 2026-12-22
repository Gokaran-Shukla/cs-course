---
title: "Differential privacy"
minutes: 130
objectives:
  - "Explain why anonymisation and aggregation fail, using differencing and reconstruction attacks"
  - "State (epsilon, delta)-differential privacy and its hypothesis-testing meaning, and compute sensitivities"
  - "Prove that the Laplace, randomised-response and exponential mechanisms are private, and prove composition and post-processing"
  - "Design private algorithms for counts, histograms, means and medians, and measure their accuracy cost"
  - "Audit a mechanism empirically for privacy bugs"
---

A company publishes the average salary of its staff every month. In March it is 61,250 for 40 people; in
April, after one new hire, it is 61,500 for 41. Anyone can now compute the newcomer's salary:
$41 \times 61{,}500 - 40 \times 61{,}250 = 71{,}500$. No individual record was released, only averages, yet one
person's data is exposed exactly. Removing names does not help either: in 2000 Latanya Sweeney showed that
ZIP code, birth date and sex alone single out most people in the United States, and in 2008 Arvind Narayanan
and Vitaly Shmatikov re-identified users of the "anonymised" Netflix Prize ratings by matching them with public
movie reviews. **Differential privacy**, introduced by Cynthia Dwork, Frank McSherry, Kobbi Nissim and Adam Smith
in 2006, is the answer that has survived: a mathematical promise about what any analysis can reveal about any one
person, whatever else the attacker knows. It protected the 2020 United States census and runs inside phones,
browsers and machine-learning pipelines. In this lesson you will prove its main theorems and build the mechanisms
yourself.

## Why aggregates leak: the fundamental law

The salary example is a **differencing attack**: two harmless-looking aggregates whose difference is one person's
data. Restricting queries to large groups does not stop it, since "everyone" and "everyone except Ann" are both
large. A deeper result shows the problem is not specific to clever query pairs.

In 2003 Irit Dinur and Kobbi Nissim proved that if a database of $n$ secret bits answers many random **subset-sum**
queries ("how many people in this subset have the condition?") with error smaller than about $\sqrt{n}$, an attacker
can reconstruct almost every bit. Watch it happen with least squares:

```python run
import numpy as np
rng = np.random.default_rng(0)
n, m = 100, 600
secret = rng.integers(0, 2, n)                  # one sensitive bit per person
Q = rng.integers(0, 2, (m, n))                  # m random subsets of people

for E in [0, 2, 5, 10, 20, 40]:                 # answers are perturbed by up to E
    answers = Q @ secret + rng.uniform(-E, E, m)
    estimate, *_ = np.linalg.lstsq(Q, answers, rcond=None)
    recovered = (estimate > 0.5).astype(int)
    print("noise up to %2d (sqrt(n) = 10): %3.0f%% of secrets recovered" % (E, 100 * (recovered == secret).mean()))
```

With noise well below $\sqrt{n} = 10$ the attack recovers essentially everything; only noise of order $\sqrt{n}$ or
more protects individuals. This is sometimes called the **fundamental law of information recovery**: answering too
many questions too accurately destroys privacy, *whatever* the answers are. Privacy therefore has to be a property
of the **process** that produces answers, it has to involve **randomness**, and it has to be a **budget** that runs out.

## The definition

Fix a notion of **neighbouring datasets**: $D$ and $D'$ are neighbours, written $D \sim D'$, if one is obtained from
the other by adding or removing one person's record. (Some texts use "replace one record"; sensitivities then double.)

:::definition Differential privacy
A randomised algorithm $M$ is **$(\varepsilon, \delta)$-differentially private** if for all neighbouring $D \sim D'$ and
all sets $S$ of outputs,
$$\Pr[M(D) \in S] \le e^{\varepsilon}\,\Pr[M(D') \in S] + \delta.$$
With $\delta = 0$ this is **pure** $\varepsilon$-DP. The parameter $\varepsilon$ is the **privacy loss** (typically 0.1 to a few)
and $\delta$ a small failure probability (much smaller than $1/n$).
:::

Read it as a promise to each person: whatever the output, it was almost as likely ($e^{\varepsilon} \approx 1 + \varepsilon$
for small $\varepsilon$) had their data not been there. So nothing an attacker does with the output, with any side
knowledge, can learn much more about you than if you had stayed out. Three features make this definition strong:

* it is **worst case** over neighbours, so it protects outliers, the people most at risk;
* it constrains **every** event $S$, so no analysis of the output can extract more;
* it does not depend on the attacker's knowledge or computing power.

A sharp way to see what $\varepsilon$ means: imagine an attacker who must decide from the output whether your record
is in ($D$) or not ($D'$). That is a hypothesis test.

:::theorem Hypothesis-testing view
If $M$ is $(\varepsilon, \delta)$-DP, then any test that decides "$D$" on the set $S$ of outputs has false-positive rate
$\alpha = \Pr[M(D') \in S]$ and false-negative rate $\beta = \Pr[M(D) \notin S]$ satisfying
$$e^{\varepsilon}\alpha + \beta \ge 1 - \delta \quad\text{and}\quad \alpha + e^{\varepsilon}\beta \ge 1 - \delta.$$
:::

:::proof
Apply the definition to the set $S$: $1 - \beta = \Pr[M(D) \in S] \le e^{\varepsilon}\Pr[M(D') \in S] + \delta = e^{\varepsilon}\alpha + \delta$,
which rearranges to the first inequality. Apply it with $D$ and $D'$ swapped to the complement of $S$:
$1 - \alpha = \Pr[M(D') \notin S] \le e^{\varepsilon}\Pr[M(D) \notin S] + \delta = e^{\varepsilon}\beta + \delta$. $\blacksquare$
:::

With $\varepsilon = 1$, $\delta = 0$, an attacker who wants to be wrong about membership at most 10% of the time when
you are absent ($\alpha = 0.1$) must miss you at least $1 - 0.1e \approx 73\%$ of the time when you are present. This
is also how privacy is **audited**: run a mechanism, try the best test you can, and check that the measured error
rates obey these inequalities (you will do this in the exercises).

## The Laplace mechanism

How much must we perturb a numeric answer? It depends on how much one person can change it.

:::definition Sensitivity
The **$\ell_1$-sensitivity** of $f$ (from datasets to $\mathbb{R}^k$) is $\Delta f = \max_{D \sim D'} \lVert f(D) - f(D') \rVert_1$.
:::

A count ("how many people over 60?") has sensitivity 1. A histogram, where each person falls in exactly one bin,
has $\ell_1$-sensitivity 1: adding a person changes one bin by one. A sum of values known to lie in $[0, B]$ has
sensitivity $B$. A maximum of unbounded values has *infinite* sensitivity, which is why data must be **clipped**.

The **Laplace distribution** $\mathrm{Lap}(b)$ has density $\frac{1}{2b}e^{-|x|/b}$, mean 0, and
$\Pr[|X| \ge tb] = e^{-t}$.

:::theorem The Laplace mechanism is private
For $f$ with $\ell_1$-sensitivity $\Delta f$, the mechanism $M(D) = f(D) + (Y_1, \dots, Y_k)$ with independent
$Y_i \sim \mathrm{Lap}(\Delta f/\varepsilon)$ is $\varepsilon$-DP.
:::

:::proof
Let $b = \Delta f/\varepsilon$ and let $p_D$ and $p_{D'}$ be the output densities. For any point $z \in \mathbb{R}^k$,
$$\frac{p_D(z)}{p_{D'}(z)} = \prod_{i=1}^{k} \frac{\exp(-|z_i - f(D)_i|/b)}{\exp(-|z_i - f(D')_i|/b)}
= \exp\Bigl(\frac{1}{b}\sum_i \bigl(|z_i - f(D')_i| - |z_i - f(D)_i|\bigr)\Bigr)
\le \exp\Bigl(\frac{\lVert f(D) - f(D')\rVert_1}{b}\Bigr) \le e^{\varepsilon},$$
using the triangle inequality $|a| - |c| \le |a - c|$ in each coordinate. Integrating $p_D \le e^{\varepsilon} p_{D'}$ over
any set $S$ gives the definition with $\delta = 0$. $\blacksquare$
:::

The accuracy cost is explicit: the error is at most $\frac{\Delta f}{\varepsilon}\ln(1/\beta)$ with probability $1 - \beta$.
For a count with $\varepsilon = 0.5$, the error is within 6 with probability 95%. That is huge for a group of 10 people and
irrelevant for a group of 10,000: **DP protects individuals while letting population-level statistics through.**

```python run
import numpy as np
rng = np.random.default_rng(1)

def laplace_mechanism(value, sensitivity, eps):
    return value + rng.laplace(0, sensitivity / eps)

true_count = 1234
eps = 0.5
answers = np.array([laplace_mechanism(true_count, 1, eps) for _ in range(100000)])
print("mean %.2f (unbiased)   95%% of errors within %.2f   theory ln(20)/eps = %.2f"
      % (answers.mean(), np.percentile(np.abs(answers - true_count), 95), np.log(20) / eps))

# The privacy guarantee, checked pointwise: densities for D (count 1234) and D' (count 1233).
b = 1 / eps
for z in [1220.0, 1233.5, 1240.0]:
    ratio = np.exp(-abs(z - 1234) / b) / np.exp(-abs(z - 1233) / b)
    print("z = %.1f   p_D(z)/p_D'(z) = %.3f   (bound e^eps = %.3f)" % (z, ratio, np.exp(eps)))
```

## Randomised response: privacy without a trusted curator

The Laplace mechanism assumes a trusted **curator** who holds the raw data. In **local differential privacy** each
person randomises their own answer before it leaves their device. The oldest local mechanism is Stanley Warner's
**randomised response** (1965), invented for surveys on embarrassing questions: flip a coin; on heads answer
truthfully; on tails flip again and answer "yes" on heads and "no" on tails.

:::theorem Randomised response is $\ln 3$-DP
Each person's reported bit satisfies $\Pr[\text{yes} \mid \text{truth yes}] = \tfrac34$ and
$\Pr[\text{yes} \mid \text{truth no}] = \tfrac14$, so the mechanism is $\varepsilon$-DP with $\varepsilon = \ln 3$.
:::

:::proof
With truth "yes": the answer is yes on the first heads ($\tfrac12$) or on tails-then-heads ($\tfrac14$): total $\tfrac34$.
With truth "no": only tails-then-heads gives yes: $\tfrac14$. For the output "yes" the likelihood ratio between the two
possible truths is $\frac{3/4}{1/4} = 3$; for the output "no" it is $\frac{\Pr[\text{no} \mid \text{no}]}{\Pr[\text{no} \mid \text{yes}]} = \frac{3/4}{1/4} = 3$.
Every ratio is at most 3, so $e^{\varepsilon} = 3$. (Here neighbouring means changing one person's bit, the natural notion
for local privacy.) $\blacksquare$
:::

The analyst can still estimate the population rate $p$. The fraction of yes answers has expectation
$\tfrac12 p + \tfrac14$, so $\hat p = 2(\bar y - \tfrac14)$ is unbiased, with standard error about $1/\sqrt{n}$ instead of
$\sqrt{p(1-p)/n}$: local privacy costs a factor of a few in accuracy, which large deployments pay with large $n$.

```python run
import numpy as np
rng = np.random.default_rng(2)
n, p = 20000, 0.30
truth = rng.random(n) < p
heads = rng.random(n) < 0.5
reported = np.where(heads, truth, rng.random(n) < 0.5)
p_hat = 2 * (reported.mean() - 0.25)
print("true rate %.3f   estimate %.3f   standard error ~ %.4f" % (truth.mean(), p_hat, 2 * np.sqrt(0.25 / n)))
```

## Composition and post-processing

Two theorems make differential privacy a usable *engineering* tool: you can process outputs freely, and you can add
up costs.

:::theorem Post-processing
If $M$ is $(\varepsilon, \delta)$-DP and $g$ is any (possibly randomised) function, then $g \circ M$ is $(\varepsilon, \delta)$-DP.
:::

:::proof
First let $g$ be deterministic. For any set $S$, $\Pr[g(M(D)) \in S] = \Pr[M(D) \in g^{-1}(S)] \le e^{\varepsilon}\Pr[M(D') \in g^{-1}(S)] + \delta = e^{\varepsilon}\Pr[g(M(D')) \in S] + \delta$.
A randomised $g$ is a deterministic function $g(\cdot, r)$ of independent randomness $r$; apply the deterministic
case for each fixed $r$ and average over $r$, which preserves the inequality. $\blacksquare$
:::

So rounding, clamping negative counts to zero, training a model on private statistics, or publishing a chart can
never weaken the guarantee. No adversary can "undo" the noise by clever analysis.

:::theorem Basic composition
If $M_1$ is $\varepsilon_1$-DP and $M_2$ is $\varepsilon_2$-DP (with independent randomness, and $M_2$ possibly chosen after
seeing the output of $M_1$), then releasing both outputs is $(\varepsilon_1 + \varepsilon_2)$-DP. With deltas, $(\varepsilon_1+\varepsilon_2, \delta_1+\delta_2)$.
:::

:::proof
For pure DP on discrete outputs (the continuous case replaces sums by integrals): the joint probability of
outputs $(a, b)$ is $\Pr[M_1(D) = a]\Pr[M_2^{a}(D) = b]$, where $M_2^a$ is the mechanism chosen after seeing $a$. Each
factor is at most $e^{\varepsilon_i}$ times the same factor for $D'$, so the product is at most $e^{\varepsilon_1 + \varepsilon_2}$ times
the joint probability for $D'$. Summing over the outputs in any set $S$ gives the claim. $\blacksquare$
:::

Two refinements matter in practice:

* **Parallel composition.** Mechanisms applied to **disjoint** subsets of the data (for example, one count per
  histogram bin, each person in one bin) cost only $\max_i \varepsilon_i$, because one person affects only one of them.
* **Advanced composition** (Dwork, Rothblum and Vadhan, 2010): $k$ mechanisms that are each $(\varepsilon, \delta)$-DP are
  together $(\varepsilon', k\delta + \delta')$-DP with $\varepsilon' = \sqrt{2k\ln(1/\delta')}\,\varepsilon + k\varepsilon(e^{\varepsilon} - 1)$.
  The privacy loss grows like $\sqrt{k}$ instead of $k$, which is what makes iterative algorithms such as private
  gradient descent feasible. Modern accountants (Rényi DP, zero-concentrated DP, privacy-loss distributions) track
  this even more tightly.

**Group privacy** follows from the definition: datasets differing in $k$ people are linked by a chain of $k$
neighbours, so an $\varepsilon$-DP mechanism is $k\varepsilon$-DP for groups of $k$. Privacy for a household of four costs four times as much.

:::example A private mean income
**Problem.** Release the mean income of 5,000 people with $\varepsilon = 0.5$. Incomes are unbounded, so the sum has
infinite sensitivity. Choose a clipping bound $B$ and measure the error.

**Plan.**

1. Clip each income to $[0, B]$: the clipped sum has sensitivity $B$.
2. Spend $\varepsilon/2$ on a noisy sum (scale $2B/\varepsilon$) and $\varepsilon/2$ on a noisy count (scale $2/\varepsilon$); by basic
   composition the pair is $\varepsilon$-DP, and their ratio is post-processing.
3. Compare the root-mean-square error for several $B$.

**Solution.**

```python run
import numpy as np
rng = np.random.default_rng(42)
incomes = np.round(rng.lognormal(10.5, 0.6, 5000))       # synthetic, skewed like real incomes
true_mean = incomes.mean()

def private_mean(data, B, eps):
    noisy_sum = np.clip(data, 0, B).sum() + rng.laplace(0, B / (eps / 2))
    noisy_count = len(data) + rng.laplace(0, 1 / (eps / 2))
    return noisy_sum / max(noisy_count, 1.0)

print("true mean %.0f" % true_mean)
for B in [20_000, 50_000, 100_000, 200_000, 1_000_000]:
    est = np.array([private_mean(incomes, B, 0.5) for _ in range(500)])
    bias = np.clip(incomes, 0, B).mean() - true_mean
    print("B = %9d   clipping bias %7.0f   RMSE %6.0f" % (B, bias, np.sqrt(np.mean((est - true_mean) ** 2))))
```

**Check.** Small $B$ gives a large **bias** (the rich are clipped); large $B$ gives large **variance** (noise scale $2B/\varepsilon$).
The best bound here, around 200,000 (about the 99.8th percentile), has an RMSE near 0.5% of the mean. Note that
choosing $B$ by looking at the data is itself a leak: in a real release, fix $B$ from domain knowledge or spend part of
the budget on a private quantile, as the next section shows how to compute.
:::

## The exponential mechanism

Not every answer is a number. To choose the best item from a set $R$ (the most common diagnosis, the best split in a
decision tree, a median) adding noise to the answer makes no sense. Frank McSherry and Kunal Talwar's **exponential
mechanism** (2007) samples an answer with probability growing exponentially in its quality. Let $u(D, r)$ be a
**utility** score with sensitivity $\Delta u = \max_r \max_{D\sim D'} |u(D,r) - u(D',r)|$.

:::theorem The exponential mechanism is private
The mechanism that outputs $r \in R$ with probability proportional to $\exp\bigl(\varepsilon\,u(D, r)/(2\Delta u)\bigr)$ is $\varepsilon$-DP.
:::

:::proof
Write $w_D(r) = \exp(\varepsilon u(D,r)/(2\Delta u))$ and $Z_D = \sum_{r'} w_D(r')$. For neighbours, $|u(D,r) - u(D',r)| \le \Delta u$,
so $w_D(r) \le e^{\varepsilon/2} w_{D'}(r)$ for every $r$, and therefore $Z_{D'} \le e^{\varepsilon/2} Z_D$. Hence
$$\frac{\Pr[M(D) = r]}{\Pr[M(D') = r]} = \frac{w_D(r)}{w_{D'}(r)} \cdot \frac{Z_{D'}}{Z_D} \le e^{\varepsilon/2} \cdot e^{\varepsilon/2} = e^{\varepsilon}. \qquad\blacksquare$$
:::

Its accuracy is also provable: with probability at least $1 - e^{-t}$ the chosen $r$ has utility at least
$\mathrm{OPT} - \frac{2\Delta u}{\varepsilon}(\ln|R| + t)$, so the cost grows only with the *logarithm* of the number of candidates.

:::example A private median age
**Problem.** Release the median of 1,001 ages (integers 0 to 100) with $\varepsilon = 0.5$.

**Plan.** The median has huge sensitivity in the worst case (a dataset of 0s and 100s), so the Laplace mechanism
fails. Use the exponential mechanism over candidates $c \in \{0, \dots, 100\}$ with utility
$u(D, c) = -\,\bigl|\#\{x < c\} - \#\{x > c\}\bigr|$. Adding or removing one person changes one of the two counts by 1,
so $\Delta u = 1$. A true median has utility near 0.

**Solution.**

```python run
import numpy as np
rng = np.random.default_rng(3)
ages = np.clip(np.round(rng.normal(42, 15, 1001)), 0, 100).astype(int)
cands = np.arange(101)

def exp_mech_median(data, eps):
    u = np.array([-abs(np.sum(data < c) - np.sum(data > c)) for c in cands], dtype=float)
    logits = eps * u / 2
    probs = np.exp(logits - logits.max())          # subtract the max for numerical stability
    probs /= probs.sum()
    return rng.choice(cands, p=probs), probs

draws = [exp_mech_median(ages, 0.5)[0] for _ in range(2000)]
print("true median:", int(np.median(ages)))
print("private medians: mean %.2f, 95%% within +-%d of the true median"
      % (np.mean(draws), np.percentile(np.abs(np.array(draws) - np.median(ages)), 95)))
```

**Check.** The released value is within a year or so of the true median almost always, because moving one year
away from the median changes $u$ by about 50 here (twice the number of people of one age), and each unit of utility
is worth a factor $e^{\varepsilon/2}$ in probability. In a sparse region of the data the mechanism would be less sure, as it
should be: that is exactly where one person's record matters most.
:::

## Practice: sensitivity, budgets and implementation traps

A short field guide to deploying DP.

* **Choose the unit of privacy.** Is a neighbour one *row*, or one *person* who may own many rows? Per-row
  privacy for a person with 1,000 rows is worth nothing by group privacy. Bound each person's contribution first.
* **Account for every release.** The budget is spent by every query, every re-run and every published table.
  Keep an **accountant** that refuses queries once the budget is gone.
* **The Gaussian mechanism** adds $\mathcal{N}(0, \sigma^2)$ noise calibrated to the $\ell_2$-sensitivity $\Delta_2 f$; for
  $\varepsilon < 1$, $\sigma = \Delta_2 f \sqrt{2\ln(1.25/\delta)}/\varepsilon$ gives $(\varepsilon, \delta)$-DP. It is preferred for high-dimensional
  outputs (where $\ell_2$ is much smaller than $\ell_1$) and in **DP-SGD** (Abadi and colleagues, 2016), which clips each
  example's gradient and adds Gaussian noise at each training step.
* **Floating point is not real arithmetic.** Ilya Mironov showed in 2012 that naive Laplace sampling with
  floating-point numbers produces outputs whose low-order bits reveal the true value, breaking privacy completely.
  Use vetted libraries (OpenDP, Google's differential privacy library, Tumult Analytics) that sample on discrete
  grids or snap outputs.
* **Validate empirically.** Bugs in sensitivity or in noise scale are silent: the output looks plausible either way.
  Statistical audits, like the one in the exercises, catch many of them.

:::warning Common mistakes
1. **Data-dependent parameters.** Choosing the clipping bound, the histogram bins or the number of queries by
   looking at the data leaks information outside the accounted budget.
2. **Wrong sensitivity.** Forgetting that one person may contribute many rows, or using "replace" neighbours with
   "add/remove" noise scales (an error of a factor 2).
3. **Releasing the noise-free answer anywhere.** A debug log or a cached exact value undoes everything.
4. **Spending the budget twice.** Re-running a "random" analysis until the result looks good composes the privacy loss
   of every run.
5. **Reading $\varepsilon$ as a probability.** $\varepsilon = 10$ allows likelihood ratios of $e^{10} \approx 22{,}000$: a weak guarantee for any
   individual, even if it may still defeat some attacks in practice.
6. **Clamping or rounding before noise.** Post-processing is free *after* the noise; operations before it change the sensitivity.
:::

:::quiz Quick check
- q: "A dataset has one row per hospital visit, and a patient can have up to 5 visits. You release a count of visits with Laplace noise of scale 1/eps. What guarantee does each patient get?"
  options: ["eps-DP", "5 eps-DP", "eps/5-DP", "No guarantee at all"]
  answer: B
  solution: |
    1. Noise of scale $1/\varepsilon$ on a count gives $\varepsilon$-DP for one row (sensitivity 1).
    2. A patient is up to 5 rows, so removing them changes the count by up to 5: by group privacy the guarantee is $5\varepsilon$.
    3. A ignores the multiple rows; C has the factor upside down; D is too pessimistic, since group privacy still gives a bound.
- q: "Which of these releases are eps-DP if M is eps-DP? Select all that apply."
  type: multi
  options: ["The output of M rounded to the nearest integer", "The output of M with negative values replaced by 0", "M run twice on the same data, both outputs published", "A machine-learning model trained only on the output of M"]
  answer: [A, B, D]
  solution: |
    1. Rounding, clamping and training a model are functions of the output alone: post-processing keeps $\varepsilon$-DP (A, B, D).
    2. Running M twice and publishing both is composition: the guarantee becomes $2\varepsilon$, so C is not $\varepsilon$-DP.
- q: "A histogram over 50 disjoint age bins (each person in exactly one bin) gets independent Laplace noise of scale 1/eps in every bin. What is the total privacy cost?"
  options: ["eps", "50 eps", "sqrt(50) eps", "eps / 50"]
  answer: A
  solution: |
    1. Adding or removing one person changes exactly one bin by 1, so the histogram's $\ell_1$-sensitivity is 1.
    2. The Laplace mechanism with scale $1/\varepsilon$ is then $\varepsilon$-DP for the whole vector: **A** (this is parallel composition).
    3. B would be right only if one person could change all 50 bins; C is an advanced-composition figure that does not apply; D is impossible.
- q: "An attacker wants to decide whether you are in a dataset released by an eps-DP mechanism with eps = ln 2, and accepts a false-positive rate of 0.2. What is the smallest possible false-negative rate?"
  options: ["0", "0.4", "0.6", "0.8"]
  answer: C
  solution: |
    1. From the hypothesis-testing view with $\delta = 0$: $e^{\varepsilon}\alpha + \beta \ge 1$.
    2. With $e^{\varepsilon} = 2$ and $\alpha = 0.2$: $\beta \ge 1 - 0.4 = 0.6$: **C**.
    3. The other inequality, $\alpha + 2\beta \ge 1$, gives only $\beta \ge 0.4$, which is weaker; so 0.4 (B) is not achievable, and 0 is far from it.
:::

## Exercises

:::exercise [easy] The Laplace mechanism
Write `laplace_mechanism(value, sensitivity, eps, rng)` that returns `value` plus Laplace noise calibrated for
$\varepsilon$-DP. Use `rng.laplace`.

```python starter
def laplace_mechanism(value, sensitivity, eps, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(10)
x = np.array([laplace_mechanism(100.0, 2.0, 0.5, rng) for _ in range(40000)])
assert abs(x.mean() - 100.0) < 0.15, "the mechanism should be unbiased"
assert abs(np.mean(np.abs(x - 100.0)) - 4.0) < 0.15, "mean absolute error should equal the scale 2/0.5 = 4"
y = np.array([laplace_mechanism(0.0, 1.0, 2.0, rng) for _ in range(40000)])
assert abs(np.mean(np.abs(y)) - 0.5) < 0.02, "scale should be sensitivity/eps"
```

:::solution
```python
def laplace_mechanism(value, sensitivity, eps, rng):
    return value + rng.laplace(0.0, sensitivity / eps)
```
The scale $b = \Delta f/\varepsilon$ is exactly what the privacy proof needs: the density ratio is $e^{|f(D)-f(D')|/b} \le e^{\varepsilon}$.
For a Laplace variable the mean absolute value equals the scale, which is what the tests check.
:::
:::

:::exercise [easy] Randomised response
Write `randomise(truth, rng)` that applies the two-coin randomised response to a boolean array, and `estimate(reports)`
that returns the unbiased estimate of the true fraction of `True` values.

```python starter
import numpy as np

def randomise(truth, rng):
    # your code here
    pass

def estimate(reports):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(11)
t = np.ones(40000, dtype=bool)
assert abs(np.mean(randomise(t, rng)) - 0.75) < 0.01, "P(yes | truth yes) must be 3/4"
f = np.zeros(40000, dtype=bool)
assert abs(np.mean(randomise(f, rng)) - 0.25) < 0.01, "P(yes | truth no) must be 1/4"
for p in [0.05, 0.3, 0.8]:
    truth = rng.random(100000) < p
    assert abs(estimate(randomise(truth, rng)) - truth.mean()) < 0.015, f"estimate off for p={p}"
```

:::solution
```python
import numpy as np

def randomise(truth, rng):
    truth = np.asarray(truth, dtype=bool)
    first = rng.random(truth.shape) < 0.5          # heads: tell the truth
    second = rng.random(truth.shape) < 0.5         # tails: answer this coin
    return np.where(first, truth, second)

def estimate(reports):
    return 2 * (np.mean(reports) - 0.25)
```
$\mathbb{E}[\bar y] = \tfrac12 p + \tfrac14$, so solving for $p$ gives $\hat p = 2(\bar y - \tfrac14)$. Each respondent has deniability:
a "yes" is only three times likelier if the truth is yes, which is $\varepsilon = \ln 3$.
:::
:::

:::exercise [medium] A private histogram
Write `dp_histogram(values, edges, eps, rng)` that returns the noisy counts of `values` in the bins given by `edges`
(as `np.histogram` does), with $\varepsilon$-DP under add/remove neighbours, and then post-processes them so that no count
is negative.

```python starter
import numpy as np

def dp_histogram(values, edges, eps, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(12)
vals = rng.normal(50, 10, 3000)
edges = np.arange(0, 101, 10)
true, _ = np.histogram(vals, bins=edges)
runs = np.array([dp_histogram(vals, edges, 1.0, rng) for _ in range(3000)])
assert runs.shape == (3000, 10)
assert (runs >= 0).all(), "post-processing must clamp negatives"
big = true > 50
assert np.allclose(runs[:, big].mean(axis=0), true[big], atol=0.2), "large bins should be unbiased"
assert abs(np.mean(np.abs(runs[:, big] - true[big])) - 1.0) < 0.1, "noise scale should be 1/eps for the whole histogram"
```

:::hint
One person changes one bin by one, so the whole histogram has $\ell_1$-sensitivity 1. Clamping after adding noise is
post-processing and costs nothing.
:::

:::solution
```python
import numpy as np

def dp_histogram(values, edges, eps, rng):
    counts, _ = np.histogram(values, bins=edges)
    noisy = counts + rng.laplace(0.0, 1.0 / eps, size=len(counts))
    return np.maximum(noisy, 0.0)
```
Each bin gets noise of scale $1/\varepsilon$, not $k/\varepsilon$: the $\ell_1$-sensitivity of the vector of counts is 1, so the Laplace
mechanism theorem covers all bins at once (parallel composition). Clamping biases small bins upwards, which is why
the tests check unbiasedness only on large bins; better post-processing (for example, projecting onto non-negative
vectors with the right total) reduces that bias.
:::
:::

:::exercise [medium] A privacy accountant
Write a class `Accountant(budget)` with a method `spend(eps)` that records a cost and raises `ValueError` (spending
nothing) if it would exceed the budget, a method `remaining()`, and a method `count(data, predicate, eps, rng)` that
spends `eps` and returns a Laplace-noised count of the items satisfying `predicate`. Use basic composition.

```python starter
import numpy as np

class Accountant:
    def __init__(self, budget):
        # your code here
        pass

    def spend(self, eps):
        pass

    def remaining(self):
        pass

    def count(self, data, predicate, eps, rng):
        pass
```

```python tests
import numpy as np
rng = np.random.default_rng(13)
acc = Accountant(1.0)
data = list(range(100))
c = acc.count(data, lambda x: x < 30, 0.4, rng)
assert isinstance(float(c), float) and abs(c - 30) < 40
assert abs(acc.remaining() - 0.6) < 1e-12
acc.spend(0.5)
try:
    acc.count(data, lambda x: x > 50, 0.2, rng)
    assert False, "should refuse to overspend"
except ValueError:
    pass
assert abs(acc.remaining() - 0.1) < 1e-12, "a refused query must not spend budget"
acc.spend(0.1)
assert acc.remaining() < 1e-9
try:
    acc.spend(-0.1)
    assert False, "negative spending must be refused"
except ValueError:
    pass
```

:::solution
```python
import numpy as np

class Accountant:
    def __init__(self, budget):
        self.budget = float(budget)
        self.spent = 0.0

    def spend(self, eps):
        if eps <= 0:
            raise ValueError("privacy cost must be positive")
        if self.spent + eps > self.budget + 1e-12:
            raise ValueError("privacy budget exhausted")
        self.spent += eps

    def remaining(self):
        return self.budget - self.spent

    def count(self, data, predicate, eps, rng):
        self.spend(eps)                                  # check and record before touching the data
        true = sum(1 for x in data if predicate(x))
        return true + rng.laplace(0.0, 1.0 / eps)
```
By basic composition the total loss is the sum of the costs of all answered queries, so refusing any query that
would push the sum over the budget keeps the whole interaction within it. Spending *before* computing the answer
means a failure can never release an unaccounted result. The small tolerance avoids refusing a query because of
floating-point rounding in the sum. Refusing negative costs blocks an obvious way to "earn" budget back.
:::
:::

:::exercise [hard] The exponential mechanism
Write `exp_mech_probs(scores, eps, sensitivity)` that returns the exponential mechanism's output probabilities for an
array of utility scores, computed in a numerically stable way, and `private_mode(data, categories, eps, rng)` that
returns a category sampled with utility = the count of that category in `data` (sensitivity 1).

```python starter
import numpy as np

def exp_mech_probs(scores, eps, sensitivity):
    # your code here
    pass

def private_mode(data, categories, eps, rng):
    # your code here
    pass
```

```python tests
import numpy as np
p = exp_mech_probs(np.array([0.0, 0.0]), 1.0, 1.0)
assert np.allclose(p, [0.5, 0.5])
p = exp_mech_probs(np.array([2.0, 0.0]), 1.0, 1.0)
assert np.allclose(p, [np.e / (np.e + 1), 1 / (np.e + 1)]), "weights exp(eps*u/(2*sensitivity))"
p = exp_mech_probs(np.array([5000.0, 4990.0, 0.0]), 2.0, 1.0)
assert np.isfinite(p).all() and abs(p.sum() - 1) < 1e-12, "must not overflow"
# privacy check on neighbouring datasets: removing one 'b' changes the counts by one
cats = ["a", "b", "c"]
D  = ["a"] * 10 + ["b"] * 9 + ["c"] * 2
D2 = ["a"] * 10 + ["b"] * 8 + ["c"] * 2
for eps in [0.5, 1.0]:
    p1 = exp_mech_probs(np.array([D.count(c) for c in cats], float), eps, 1.0)
    p2 = exp_mech_probs(np.array([D2.count(c) for c in cats], float), eps, 1.0)
    assert (p1 <= np.exp(eps) * p2 + 1e-12).all() and (p2 <= np.exp(eps) * p1 + 1e-12).all()
rng = np.random.default_rng(14)
big = ["x"] * 500 + ["y"] * 300 + ["z"] * 10
picks = [private_mode(big, ["x", "y", "z"], 0.1, rng) for _ in range(300)]
assert picks.count("x") > 280, "with a clear winner the mode should almost always be chosen"
```

:::hint
Compute `logits = eps * scores / (2 * sensitivity)` and subtract `logits.max()` before exponentiating: the
probabilities do not change, but nothing overflows.
:::

:::solution
```python
import numpy as np

def exp_mech_probs(scores, eps, sensitivity):
    logits = eps * np.asarray(scores, dtype=float) / (2.0 * sensitivity)
    w = np.exp(logits - logits.max())
    return w / w.sum()

def private_mode(data, categories, eps, rng):
    scores = np.array([sum(1 for x in data if x == c) for c in categories], dtype=float)
    p = exp_mech_probs(scores, eps, 1.0)
    return categories[rng.choice(len(categories), p=p)]
```
The weights are those of the theorem, and subtracting a constant from every logit multiplies all weights by the same
factor, which cancels in the normalisation. The test on neighbouring datasets checks the definition directly: every
output probability changes by at most a factor $e^{\varepsilon}$. Note that each category's count is affected by at most one
person's removal, so the sensitivity of the utility is 1 even though there are three scores.
:::
:::

:::exercise [hard] Audit a mechanism
A mechanism claims $\varepsilon$-DP for a count. Write `audit(mech, threshold, trials, rng)` that runs `mech(1, rng)` and
`mech(0, rng)` (the true counts on two neighbouring datasets) `trials` times each, estimates
$p_1 = \Pr[\text{output} > T]$ and $p_0 = \Pr[\text{output} > T]$ for $T$ = `threshold`, and returns the empirical privacy loss
$\ln(p_1/p_0)$. A value clearly above the claimed $\varepsilon$ exposes a bug.

```python starter
import numpy as np

def audit(mech, threshold, trials, rng):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(15)
good = lambda c, r: c + r.laplace(0, 1 / 1.0)           # correct: eps = 1
buggy = lambda c, r: c + r.laplace(0, 0.5 / 1.0)        # wrong scale: really eps = 2
e_good = audit(good, 1.5, 100000, rng)
e_bad = audit(buggy, 1.5, 100000, rng)
assert 0.9 < e_good < 1.1, f"a correct mechanism should audit near its eps, got {e_good}"
assert e_bad > 1.8, f"the buggy mechanism should be caught, got {e_bad}"
```

:::hint
For Laplace noise and any $T \ge 1$, both tail probabilities are exponential in $T$ and their ratio is exactly
$e^{1/b}$: the test event $\{\text{output} > T\}$ is an optimal distinguisher here.
:::

:::solution
```python
import numpy as np

def audit(mech, threshold, trials, rng):
    out1 = np.array([mech(1, rng) for _ in range(trials)])
    out0 = np.array([mech(0, rng) for _ in range(trials)])
    p1 = np.mean(out1 > threshold)
    p0 = np.mean(out0 > threshold)
    return float(np.log(p1 / p0))
```
Any event $S$ gives the lower bound $\varepsilon \ge \ln(\Pr[M(D)\in S]/\Pr[M(D')\in S])$ (from the definition with $\delta = 0$), so
measuring the ratio estimates a lower bound on the true privacy loss. For a correct Laplace mechanism with scale
$1/\varepsilon$ and $T \ge 1$, the ratio is exactly $e^{\varepsilon}$; with half the scale it is $e^{2\varepsilon}$, and the audit catches the bug.
A rigorous audit replaces the point estimates with confidence intervals (for example Clopper–Pearson) so that a
claimed violation is statistically certain; auditing DP-SGD training runs this way, by inserting "canary" examples, is
an active research area.
:::
:::

:::summary
- Aggregates are not private: **differencing** and **reconstruction** attacks (Dinur–Nissim) recover individuals from too many accurate answers, so privacy must come from randomness and a budget.
- **$(\varepsilon,\delta)$-DP** bounds how much any output's probability can change when one person is added or removed; equivalently, any membership test has $e^{\varepsilon}\alpha + \beta \ge 1 - \delta$.
- The **Laplace mechanism** adds noise of scale $\Delta f/\varepsilon$; **randomised response** is $\ln 3$-DP with no trusted curator; the **exponential mechanism** selects from a set with probability $\propto e^{\varepsilon u/(2\Delta u)}$.
- **Post-processing** is free; **composition** adds costs (basic), grows as $\sqrt{k}$ (advanced), and disjoint data costs only the maximum (parallel); groups of $k$ cost $k\varepsilon$.
- Accuracy is a design problem: clip to bound sensitivity, trade bias against variance, and never pick parameters by peeking at the data.
- Implementations fail silently (floating point, wrong sensitivity, double spending): use vetted libraries and **audit** empirically.
:::
