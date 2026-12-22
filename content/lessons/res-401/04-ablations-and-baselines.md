---
title: "Ablations and baselines"
minutes: 110
objectives:
  - "Choose baselines that make a result meaningful, from trivial to strongest prior work"
  - "Quantify how unequal tuning budgets bias comparisons, using expected maximum performance curves"
  - "Design ablation studies and attribute an improvement to components with leave-one-out, add-one-in and Shapley values"
  - "Detect test-set reuse and data leakage, and estimate the optimism they cause"
  - "Use negative and positive controls to check that an experiment can fail"
---

A paper introduces a new model with four ingredients: a new attention layer, a data-augmentation
scheme, label smoothing and a longer training schedule. Together they beat the previous best result
by three points. A reviewer asks the two questions that every result invites. **Compared with
what?** Was the previous best re-run with the same training schedule, the same tuning budget, the
same data pipeline? And **which ingredient matters?** If the longer schedule alone gives two and a
half of the three points, the paper's title (about attention) is misleading. Baselines answer the
first question and ablations the second. This lesson treats both as experiments in their own right,
with designs, noise and biases that can be quantified.

## What a baseline is for

A **baseline** is a reference system whose performance gives your number its meaning. A useful
results table usually contains several kinds, each answering a different question:

| Baseline | Example | Question it answers |
|---|---|---|
| **Trivial** | predict the majority class; repeat yesterday's value; random ranking | Is the task even hard? Is the model learning anything? |
| **Simple** | logistic regression on bag-of-words; nearest neighbour; a well-configured off-the-shelf tool | Does the complexity pay for itself? |
| **Strongest prior work** | the published state of the art, re-run under your conditions | Is this an advance? |
| **Ablated self** | your system with the new idea removed | Is the *new idea* responsible for the gain? |
| **Oracle / upper bound** | perfect retrieval, ground-truth segmentation | How much room is left? |

Trivial baselines catch embarrassing failures. On a dataset where 95% of transactions are
legitimate, a fraud detector with 95.5% accuracy is barely better than "always say legitimate"; on a
forecasting task where tomorrow is usually like today, the "persistence" forecast is surprisingly
hard to beat. Such numbers belong in the table, not just in your head.

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 10_000
y = (rng.random(n) < 0.05).astype(int)              # 5% fraud
score = rng.normal(0, 1, n) + 1.2 * y               # a weak but real signal
pred = (score > 2.0).astype(int)                     # a "model" with a threshold

acc_model = np.mean(pred == y)
acc_majority = np.mean(y == 0)
recall = np.sum((pred == 1) & (y == 1)) / np.sum(y == 1)
precision = np.sum((pred == 1) & (y == 1)) / max(np.sum(pred == 1), 1)
print(f"model accuracy {acc_model:.4f} vs always-legitimate {acc_majority:.4f}")
print(f"model recall {recall:.3f}, precision {precision:.3f}")
print("balanced accuracy:", round(0.5 * (recall + np.mean(pred[y == 0] == 0)), 3), "(majority baseline: 0.5)")
```

The model's accuracy is actually *below* the trivial baseline's, while its recall shows it catches
about a fifth of the fraud, and its balanced accuracy (the mean of the per-class accuracies) is
clearly above the baseline's 0.5. The trivial baseline told you that accuracy was the wrong response
variable for this task, a design decision (lesson 1) you would otherwise have missed.

The **strongest prior work** must be given a fair chance: the same data, the same preprocessing,
the same compute and the same tuning effort as your method. Re-running a baseline with its paper's
hyperparameters on a different dataset, while tuning your own method on that dataset, is the most
common way an advance is manufactured rather than made.

## Tuning budgets and the expected maximum

Suppose every configuration you try is a random draw from some distribution of validation scores,
and you report the best of $k$ tries. The best of $k$ grows with $k$, so a method tuned with more
trials looks better **even if it is no better at all**. To compare fairly you need to compare at equal
budgets, or better, show how each method's best score grows with the budget.

Jesse Dodge and colleagues proposed this in *Show Your Work: Improved Reporting of Experimental
Results* (2019) as the **expected validation performance** curve. Given $N$ observed trial scores
sorted as $v_{(1)} \le \dots \le v_{(N)}$, treat them as the distribution of a single trial. The best of $k$
independent draws (with replacement) is at most $v_{(i)}$ with probability $(i/N)^k$, so it equals
$v_{(i)}$ with probability $(i/N)^k - ((i-1)/N)^k$, and

$$
\mathbb{E}\big[\max \text{ of } k\big] = \sum_{i=1}^{N} v_{(i)}\left[\Big(\frac{i}{N}\Big)^k - \Big(\frac{i-1}{N}\Big)^k\right].
$$

Plotting this against $k$ for each method shows which is better *at every budget a reader might
have*. Curves can cross: a method whose configurations are mostly bad but occasionally excellent wins
at large budgets and loses at small ones.

```python run
import numpy as np

def expected_max(scores, k):
    v = np.sort(np.asarray(scores))
    N = v.size
    i = np.arange(1, N + 1)
    w = (i / N) ** k - ((i - 1) / N) ** k
    return float(np.sum(w * v))

rng = np.random.default_rng(4)
# 100 random-search trials each. The baseline is robust; the new method is fragile.
baseline = 82 + rng.normal(0, 0.8, 100)
new_method = np.where(rng.random(100) < 0.3, 84 + rng.normal(0, 0.8, 100), 76 + rng.normal(0, 3, 100))

print(" k   baseline   new method")
for k in [1, 2, 5, 10, 20, 50, 100]:
    print(f"{k:3d}   {expected_max(baseline, k):7.2f}   {expected_max(new_method, k):7.2f}")
print("\nUnfair comparison: baseline with 3 trials vs new method with 100:",
      round(expected_max(baseline, 3), 2), "vs", round(expected_max(new_method, 100), 2))
```

With a single trial the robust baseline is far ahead; with ten or more the fragile method's lucky
configurations pull it in front. Both statements are true, and a reader with a small compute budget
needs the first one. Report the curve, or at least the number of trials and the distribution of
scores, not only the best.

:::example The phantom improvement
**Problem.** A new optimiser is compared with the standard one. In truth, they are identical: every
hyperparameter configuration of either gives a validation accuracy drawn from the same distribution,
roughly normal with mean 70 and standard deviation 2. The authors tuned their optimiser with 50
trials and the standard one with 5 (its "recommended settings plus a few variations"). What
improvement will they report on average?

**Plan.** The reported numbers are the expected best of 50 and best of 5 draws from the same
distribution. Compute both by simulation and from the order-statistic formula.

**Solution.**

1. The expected maximum of $k$ standard normals is about 1.16 for $k = 5$ and 2.25 for $k = 50$.
2. So the expected reported scores are about $70 + 2 \times 1.16 = 72.3$ and $70 + 2 \times 2.25 = 74.5$.
3. The phantom improvement is about 2.2 points, with no real difference at all.

```python run
import numpy as np

rng = np.random.default_rng(0)
reps = 20_000
best5 = (70 + 2 * rng.standard_normal((reps, 5))).max(axis=1)
best50 = (70 + 2 * rng.standard_normal((reps, 50))).max(axis=1)
gap = best50 - best5
print(f"mean reported improvement: {gap.mean():.2f} points")
print(f"fraction of papers where the new optimiser 'wins': {np.mean(gap > 0):.3f}")
print(f"fraction where it wins by more than 1 point: {np.mean(gap > 1):.3f}")
```

**Check.** The simulated mean gap is about 2.2 points, and the new optimiser "wins" in about 90% of
such studies. Nothing in the reported table would reveal this; only the trial counts would. This is
why the reporting checklists of lesson 5 ask for the number of hyperparameter trials, the search
space and the selection criterion for every method, baselines included.
:::

## Designing an ablation

An **ablation study** removes or replaces parts of a system to measure what each part contributes.
(The term comes from neuroscience, where it meant surgically removing tissue to see which behaviour
is lost.) With $k$ components there are three common designs, and they can disagree.

* **Leave-one-out** (LOO): start from the full system and remove each component in turn. The
  contribution of $i$ is $v(N) - v(N \setminus \{i\})$, where $v(S)$ is the score with the set $S$ of components
  switched on and $N$ is the set of all of them. It costs $k + 1$ configurations.
* **Add-one-in**: start from the baseline and add each component alone: $v(\{i\}) - v(\varnothing)$. Also $k + 1$
  configurations.
* **Full factorial**: all $2^k$ subsets (lesson 1). It reveals every interaction, and for small $k$ it is
  the honest choice.

When components interact, LOO and add-one-in tell different stories. If augmentation helps only in
combination with the new attention layer, add-one-in says augmentation is useless and LOO says it is
essential. Neither is wrong; they answer "what does it add to the baseline" and "what would we lose
from the full system".

A principled way to split the total improvement $v(N) - v(\varnothing)$ among components, averaging over all
orders in which they could be added, is the **Shapley value** from cooperative game theory (Lloyd
Shapley, 1953):

$$
\phi_i = \sum_{S \subseteq N \setminus \{i\}} \frac{|S|!\,(k - |S| - 1)!}{k!}\,\big[v(S \cup \{i\}) - v(S)\big].
$$

The weight is the fraction of the $k!$ orderings in which exactly the components in $S$ come before $i$.
Shapley values are the unique attribution with four properties: they add up to the total
improvement (**efficiency**), equal contributors get equal credit (**symmetry**), a component that never
changes the score gets zero (**null player**), and contributions over two scores add (**additivity**).
They need the full factorial table, so they are practical for a handful of components; for more,
sample random orderings.

:::example Who gets the credit?
**Problem.** A system has three components: A (new attention), G (augmentation), S (longer schedule).
A full factorial of eight configurations, each averaged over 5 seeds, gave the scores below. Attribute
the 3.0-point improvement.

**Plan.** Compute LOO, add-one-in and Shapley contributions from the table and compare.

**Solution.**

```python run
import itertools
from math import factorial

comps = ["A", "G", "S"]
# validation score for every subset of components (frozenset -> score)
v = {frozenset(): 80.0,
     frozenset("A"): 80.5, frozenset("G"): 80.0, frozenset("S"): 81.5,
     frozenset("AG"): 81.5, frozenset("AS"): 82.0, frozenset("GS"): 81.5,
     frozenset("AGS"): 83.0}
N = frozenset(comps)
k = len(comps)

loo = {c: v[N] - v[N - {c}] for c in comps}
add = {c: v[frozenset(c)] - v[frozenset()] for c in comps}
shap = {}
for c in comps:
    others = [o for o in comps if o != c]
    total = 0.0
    for r in range(len(others) + 1):
        for S in itertools.combinations(others, r):
            S = frozenset(S)
            w = factorial(len(S)) * factorial(k - len(S) - 1) / factorial(k)
            total += w * (v[S | {c}] - v[S])
    shap[c] = total

print("component  leave-one-out  add-one-in  Shapley")
for c in comps:
    print(f"    {c}         {loo[c]:+.2f}         {add[c]:+.2f}      {shap[c]:+.2f}")
print(f"sums:          {sum(loo.values()):+.2f}         {sum(add.values()):+.2f}      {sum(shap.values()):+.2f}"
      f"   (total improvement {v[N] - v[frozenset()]:+.2f})")
```

1. **Add-one-in** says augmentation G contributes nothing ($80.0 - 80.0$) and the schedule S
   contributes most.
2. **Leave-one-out** says removing G costs a full point ($83.0 - 82.0$): G matters, but only together
   with A (look at $v(\{A, G\}) = 81.5$ versus $v(\{A\}) = 80.5$).
3. **Shapley** values split the 3.0 points as A 1.0, G 0.5, S 1.5. They sum exactly to the total,
   which neither LOO nor add-one-in does: LOO sums to 4.0, because the A-G interaction is counted in
   both A's and G's deltas, and add-one-in sums to 2.0, because it never sees the interaction at all.

**Check.** The efficiency property holds (the Shapley values sum to 3.0). The honest summary for the
paper: the longer schedule is the largest single contributor; the attention layer is the second;
augmentation helps only in combination with attention. If the paper is "about" attention, it should
also report that the schedule alone gives 1.5 points to *any* model, including the baseline.
:::

Each entry of an ablation table is itself a noisy measurement. An ablation delta of 0.3 points,
measured with seed-to-seed noise of 0.5, is not evidence of anything. Run each configuration with
the **same seeds** (common random numbers, lesson 1), report each delta with a paired confidence
interval (lesson 3), and size the number of seeds so the deltas you care about are detectable.

## Test-set reuse and leakage

A test set gives an unbiased estimate of performance only if nothing about it influenced the model,
and that includes *your decisions*. Each time you look at test performance and change something in
response, the test set becomes a little more like a validation set. Evaluate $M$ equally good models
on one test set and report the best, and you report the maximum of $M$ noisy estimates: the same
expected-maximum bias as tuning. Researchers call the community-scale version of this **adaptive
overfitting**: a benchmark's test set is reused by hundreds of papers, each choosing what to publish
by looking at it. Benjamin Recht and colleagues tested it in *Do ImageNet Classifiers Generalize to
ImageNet?* (2019) by building a new test set following the original procedure; accuracies dropped
markedly for every model (by roughly ten points on ImageNet), but the *ranking* of models was largely preserved, suggesting that the
drop came mostly from a shift in the data rather than from adaptive overfitting.

```python run
import numpy as np

rng = np.random.default_rng(1)
n_test, true_acc, reps = 2000, 0.80, 2000
for M in [1, 5, 20, 100]:
    acc = rng.binomial(n_test, true_acc, size=(reps, M)) / n_test    # M models, all truly 80%
    print(f"best of {M:3d} models on the test set: reported {acc.max(axis=1).mean():.4f} "
          f"(true 0.8000)")
```

The cure is procedural: select with a validation set (or cross-validation inside the training data),
touch the final test set once, and say so.

**Data leakage** is the more dangerous cousin: information from the test data reaches the model
through the pipeline. Classic forms are normalising, imputing or selecting features using all the
data before splitting; duplicates or near-duplicates across the split; splitting time series
randomly so the model sees the future; and splitting by example when the claim is about new users,
patients or programs (split by user instead). The textbook demonstration, from Hastie, Tibshirani and
Friedman's *The Elements of Statistical Learning*, uses pure noise:

```python run
import numpy as np

rng = np.random.default_rng(0)
n, p, n_select, folds = 60, 2000, 20, 5
X = rng.normal(size=(n, p))
y = np.arange(n) % 2                     # labels unrelated to X: true accuracy is 50%

def top_features(X, y, m):
    score = np.abs(X[y == 1].mean(axis=0) - X[y == 0].mean(axis=0))
    return np.argsort(score)[-m:]

def nearest_centroid_acc(Xtr, ytr, Xte, yte):
    c0, c1 = Xtr[ytr == 0].mean(axis=0), Xtr[ytr == 1].mean(axis=0)
    pred = (np.linalg.norm(Xte - c1, axis=1) < np.linalg.norm(Xte - c0, axis=1)).astype(int)
    return np.mean(pred == yte)

fold = np.arange(n) % folds
rng.shuffle(fold)
wrong, right = [], []
leaky = top_features(X, y, n_select)                     # selected using ALL the data
for f in range(folds):
    tr, te = fold != f, fold == f
    wrong.append(nearest_centroid_acc(X[tr][:, leaky], y[tr], X[te][:, leaky], y[te]))
    clean = top_features(X[tr], y[tr], n_select)         # selected using training folds only
    right.append(nearest_centroid_acc(X[tr][:, clean], y[tr], X[te][:, clean], y[te]))
print(f"cross-validated accuracy, selection outside CV: {np.mean(wrong):.2f}")
print(f"cross-validated accuracy, selection inside CV:  {np.mean(right):.2f}")
```

Selecting the 20 features most correlated with the labels on *all* the data, then cross-validating,
reports 95% accuracy on labels that are pure coin flips. The honest pipeline scatters around chance
(here it even lands below 0.5: with 12 test examples per fold, estimates on pure noise are very
noisy, and holding out examples of one class nudges the training centroids the wrong way). Every step that learns anything from data
(scaling, selection, imputation, vocabulary building, hyperparameter tuning) must happen inside the
training fold.

## Controls: can your experiment fail?

An experiment that cannot fail tells you nothing. Experimental scientists run **controls**, and
computational experiments need them as much.

* A **negative control** is a condition where you know the answer is "no effect". Shuffle the labels
  and retrain: accuracy should drop to chance. Feed the benchmark an empty input: the speedup should
  vanish. If a negative control "succeeds", something leaks, as in the selection example above.
* A **positive control** is a condition where you know the answer is "effect". Plant a known signal in
  synthetic data and check the method finds it; inject a known 5% slowdown into a build and check the
  benchmark detects it. If it cannot, it could not have detected your real effect either.
* **Sanity checks on explanations.** Julius Adebayo and colleagues, in *Sanity Checks for Saliency
  Maps* (2018), randomised a trained network's weights and found that several popular saliency methods
  produced nearly the same explanations: the maps reflected the input image's edges, not what the
  model had learnt. The check is general: if your explanation, metric or analysis gives the same
  answer for a broken model, it is not measuring the model.

:::warning Common mistakes
1. **Only one baseline**, usually an old and weak one. Include a trivial baseline, a simple strong
   one, the best prior work and your own system minus the new idea.
2. **Unequal tuning.** Report the number of trials, search space and selection rule for every method;
   compare at equal budgets or show expected-maximum curves.
3. **Ablating one component at a time and summing the deltas** as if they were additive. Check
   interactions with a factorial or Shapley values when components plausibly interact.
4. **Ablation deltas smaller than seed noise**, reported without intervals.
5. **Selecting models on the test set**, or touching it repeatedly during development.
6. **Fitting preprocessing on all the data**, or splitting at the wrong level (by example instead of by
   user, randomly instead of by time).
7. **No controls.** Run a shuffled-label or planted-signal check before believing a surprising result.
:::

:::quiz Quick check
- q: "Two methods have identical score distributions. Method X is tuned with 40 trials, Y with 4, and each reports its best validation score. What do you expect?"
  options: ["No systematic difference", "X reports a higher score on average", "Y reports a higher score on average", "It depends only on the test set size"]
  answer: B
  solution: |
    1. Each reported score is the maximum of its trials.
    2. The expected maximum of 40 draws is larger than that of 4 draws from the same distribution.
    3. So X looks better on average with no real difference: a phantom improvement. Compare at equal budgets or report expected-maximum curves.
- q: "Component G adds 0 points when added to the baseline alone, but removing it from the full system costs 1 point. What does this indicate?"
  options: ["A measurement error", "G interacts with other components", "G is a null player", "The leave-one-out number is wrong"]
  answer: B
  solution: |
    1. Add-one-in measures $v(\{G\}) - v(\varnothing) = 0$; leave-one-out measures $v(N) - v(N \setminus \{G\}) = 1$.
    2. A component whose contribution depends on which others are present interacts with them.
    3. A null player would change nothing in *every* context, so C is wrong; neither number is wrong, they answer different questions.
- q: "Which of these leak test information into training? Select all that apply."
  type: multi
  options: ["Standardising features with the mean and sd of the full dataset before the train/test split", "Choosing the number of layers by test accuracy", "Splitting a time series randomly instead of by time", "Fitting the standardisation on the training split and applying it to the test split"]
  answer: [A, B, C]
  solution: |
    1. A: the test set's statistics shape the training features.
    2. B: the test set is used for selection, so it is no longer an unbiased estimate (test-set reuse).
    3. C: the model is trained on data from after some test points, letting it see the future.
    4. D is the correct procedure: everything learnt from data is learnt on the training split only.
- q: "Shapley values for an ablation with total improvement 4 points and three components must"
  options: ["each be positive", "sum to 4", "equal the leave-one-out deltas", "equal the add-one-in deltas"]
  answer: B
  solution: |
    1. Efficiency: Shapley values always sum to $v(N) - v(\varnothing)$, here 4.
    2. A component that hurts on average gets a negative value, so A is wrong.
    3. They equal the LOO or add-one-in deltas only when there are no interactions, so C and D are wrong in general.
:::

## Exercises

:::exercise [easy] The majority baseline
Write `majority_baseline(y_train, y_test)` that predicts, for every test example, the most common
label in the training set, and returns the resulting test accuracy. Break ties by choosing the
smallest label.

```python starter
import numpy as np

def majority_baseline(y_train, y_test):
    pass
```

```python tests
import math
assert math.isclose(majority_baseline([0, 0, 1], [0, 1, 0, 0]), 0.75)
assert math.isclose(majority_baseline(["a", "b", "b"], ["b", "b"]), 1.0)
assert math.isclose(majority_baseline([2, 1, 1, 2], [1, 2, 2]), 1 / 3), "tie: choose the smallest label, 1"
assert math.isclose(majority_baseline([3, 3, 3], [1, 2]), 0.0)
```

:::solution
```python
import numpy as np

def majority_baseline(y_train, y_test):
    labels, counts = np.unique(np.asarray(y_train), return_counts=True)
    majority = labels[np.argmax(counts)]
    return float(np.mean(np.asarray(y_test) == majority))
```
`np.unique` returns sorted labels and `np.argmax` returns the first maximum, so ties go to the
smallest label. The majority is learnt from the **training** labels only, so the baseline obeys the
same rules as any other model. This number belongs in every classification results table.
:::
:::

:::exercise [easy] Leave-one-out contributions
Write `loo(v, comps)` where `v` maps `frozenset`s of component names to scores (every subset is
present) and `comps` is a list of names. Return a dict giving each component's leave-one-out
contribution $v(N) - v(N \setminus \{i\})$.

```python starter
def loo(v, comps):
    pass
```

```python tests
import math
v = {frozenset(): 80.0, frozenset("A"): 80.5, frozenset("G"): 80.0, frozenset("S"): 81.5,
     frozenset("AG"): 81.5, frozenset("AS"): 82.0, frozenset("GS"): 81.5, frozenset("AGS"): 83.0}
r = loo(v, ["A", "G", "S"])
assert math.isclose(r["A"], 1.5) and math.isclose(r["G"], 1.0) and math.isclose(r["S"], 1.5), r
v2 = {frozenset(): 1.0, frozenset("x"): 3.0}
assert loo(v2, ["x"]) == {"x": 2.0}
```

:::solution
```python
def loo(v, comps):
    full = frozenset(comps)
    return {c: v[full] - v[full - {c}] for c in comps}
```
Leave-one-out costs only $k + 1$ configurations and answers "what would the full system lose without
$i$". Here the contributions sum to 4.0 points, more than the 3.0-point total improvement, a telltale
sign of positive interactions that LOO counts more than once.
:::
:::

:::exercise [medium] Expected best of k trials
Write `expected_max(scores, k)` that returns the expected maximum of `k` draws with replacement from
the empirical distribution of `scores`, using the order-statistic formula from the lesson.

```python starter
import numpy as np

def expected_max(scores, k):
    pass
```

```python tests
import numpy as np, math
assert math.isclose(expected_max([1, 2, 3, 4], 1), 2.5), "k = 1 is the mean"
assert math.isclose(expected_max([5, 5, 5], 7), 5.0)
assert math.isclose(expected_max([0, 1], 2), 0.75), "P(max = 1) = 1 - (1/2)^2"
rng = np.random.default_rng(0)
s = rng.normal(0, 1, 50)
mc = s[rng.integers(0, 50, (200000, 10))].max(axis=1).mean()
assert abs(expected_max(s, 10) - mc) < 0.01, (expected_max(s, 10), mc)
assert expected_max(s, 100) <= s.max() + 1e-12
assert expected_max(s, 5) < expected_max(s, 20)
```

:::hint
Sort the scores. With $i = 1, \dots, N$, the weight of $v_{(i)}$ is $(i/N)^k - ((i-1)/N)^k$. The weights are
non-negative and add up to 1.
:::

:::solution
```python
import numpy as np

def expected_max(scores, k):
    v = np.sort(np.asarray(scores, dtype=float))
    N = v.size
    i = np.arange(1, N + 1)
    w = (i / N) ** k - ((i - 1) / N) ** k
    return float(np.sum(w * v))
```
$P(\max \le v_{(i)}) = (i/N)^k$ because all $k$ draws must land among the $i$ smallest values; subtracting
the same quantity for $i - 1$ gives the probability that the maximum is exactly the $i$-th order
statistic. With $k = 1$ the weights are all $1/N$ (the mean); as $k$ grows the weight concentrates on
the largest score. The formula assumes the trials are exchangeable draws, which holds for random
search but not for adaptive methods like Bayesian optimisation.
:::
:::

:::exercise [medium] The optimism of picking the best on the test set
Write `best_of_m_bias(m, n_test, acc, reps=4000, seed=0)` that simulates `reps` studies, each
evaluating `m` models that all have true accuracy `acc` on a test set of `n_test` examples (each
model's test accuracy is an independent binomial proportion), and returns the average of
(best reported accuracy $-$ `acc`).

```python starter
import numpy as np

def best_of_m_bias(m, n_test, acc, reps=4000, seed=0):
    pass
```

```python tests
import numpy as np
assert abs(best_of_m_bias(1, 1000, 0.8)) < 0.002, "one model: no selection, no bias"
b50 = best_of_m_bias(50, 1000, 0.8)
sd = np.sqrt(0.8 * 0.2 / 1000)
assert 2.0 * sd < b50 < 2.5 * sd, (b50, sd)
assert best_of_m_bias(50, 10000, 0.8) < b50, "a larger test set means less optimism"
assert best_of_m_bias(200, 1000, 0.8) > b50
```

:::hint
`rng.binomial(n_test, acc, size=(reps, m)) / n_test` gives every model's accuracy in every study.
Take the maximum along `axis=1`.
:::

:::solution
```python
import numpy as np

def best_of_m_bias(m, n_test, acc, reps=4000, seed=0):
    rng = np.random.default_rng(seed)
    a = rng.binomial(n_test, acc, size=(reps, m)) / n_test
    return float(a.max(axis=1).mean() - acc)
```
Each test accuracy has standard deviation $\sqrt{0.8 \times 0.2/1000} \approx 1.26$ points, and the expected
maximum of 50 independent standard normals is about 2.25, so reporting the best of 50 equally good
models overstates accuracy by about $2.25 \times 1.26 \approx 2.8$ points. The bias grows slowly with $m$ (like
$\sqrt{2 \log m}$) and shrinks with $\sqrt{n_\text{test}}$. Real candidate models are correlated (they make
similar mistakes), which reduces the bias, but the direction is always the same: optimistic.
:::
:::

:::exercise [hard] Exact Shapley values
Write `shapley(v, comps)` returning a dict of Shapley values, where `v` maps every `frozenset` of
components to a score. Enumerate all subsets.

```python starter
import itertools
from math import factorial

def shapley(v, comps):
    pass
```

```python tests
import math, itertools
v = {frozenset(): 80.0, frozenset("A"): 80.5, frozenset("G"): 80.0, frozenset("S"): 81.5,
     frozenset("AG"): 81.5, frozenset("AS"): 82.0, frozenset("GS"): 81.5, frozenset("AGS"): 83.0}
phi = shapley(v, ["A", "G", "S"])
assert math.isclose(sum(phi.values()), 3.0), "efficiency"
assert math.isclose(phi["A"], 1.0) and math.isclose(phi["G"], 0.5) and math.isclose(phi["S"], 1.5), phi
# additive game: Shapley values equal the individual effects
w = {"p": 1.0, "q": 2.0, "r": -0.5, "s": 0.25}
vadd = {frozenset(S): sum(w[c] for c in S) for r in range(5) for S in itertools.combinations("pqrs", r)}
phi2 = shapley(vadd, list("pqrs"))
assert all(math.isclose(phi2[c], w[c]) for c in "pqrs"), phi2
# a null player gets zero; symmetric players get equal shares
v3 = {frozenset(): 0, frozenset("a"): 0, frozenset("b"): 0, frozenset("n"): 0,
      frozenset("ab"): 6, frozenset("an"): 0, frozenset("bn"): 0, frozenset("abn"): 6}
phi3 = shapley(v3, ["a", "b", "n"])
assert math.isclose(phi3["n"], 0) and math.isclose(phi3["a"], 3) and math.isclose(phi3["b"], 3), phi3
```

:::hint
For each component `c`, loop over every subset `S` of the other components
(`itertools.combinations(others, r)` for each size `r`), and add the weight
$|S|!(k - |S| - 1)!/k!$ times the marginal gain `v[S | {c}] - v[S]`.
:::

:::solution
```python
import itertools
from math import factorial

def shapley(v, comps):
    k = len(comps)
    phi = {}
    for c in comps:
        others = [o for o in comps if o != c]
        total = 0.0
        for r in range(len(others) + 1):
            for S in itertools.combinations(others, r):
                S = frozenset(S)
                weight = factorial(len(S)) * factorial(k - len(S) - 1) / factorial(k)
                total += weight * (v[S | {c}] - v[S])
        phi[c] = total
    return phi
```
For each component the loop visits the $2^{k-1}$ subsets of the others, so the cost is $k\,2^{k-1}$
lookups, fine for the handful of components in a typical ablation. The weights for one component sum
to 1 (they form a probability distribution over "which components came before $c$ in a random order"),
so $\phi_c$ is $c$'s average marginal contribution over all orders. In the third test, `a` and `b` are
useless alone but worth 6 together: Shapley splits the joint credit equally, while leave-one-out would
give each the full 6 and add-one-in would give each 0.
:::
:::

:::exercise [hard] Cross-validation without leakage
Write `cv_accuracy(X, y, n_select, folds=5, select_inside=True)`. Assign example `i` to fold
`i % folds`. For each fold, select the `n_select` features with the largest
$|\text{mean}_{y=1} - \text{mean}_{y=0}|$, computed on the **training folds** if `select_inside` is true
and on **all the data** otherwise; then classify the held-out fold by the nearest class centroid
(Euclidean distance, centroids from the training folds, using the selected features; predict 1 when
strictly closer to the class-1 centroid). Return the mean accuracy over folds.

```python starter
import numpy as np

def cv_accuracy(X, y, n_select, folds=5, select_inside=True):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X = rng.normal(size=(60, 2000)); y = np.arange(60) % 2      # labels unrelated to X
inside = cv_accuracy(X, y, 20, select_inside=True)
outside = cv_accuracy(X, y, 20, select_inside=False)
assert outside > 0.75, f"selection on all data should look impressive on noise, got {outside}"
assert 0.3 < inside < 0.7, f"honest CV on noise should be near chance, got {inside}"
X2 = X.copy(); X2[:, 0] += 3 * y                            # one genuinely useful feature
assert cv_accuracy(X2, y, 1, select_inside=True) > 0.9, "a real signal survives honest CV"
```

:::hint
Write two helpers: one that ranks features on given rows, and one that fits centroids on training
rows and scores test rows. The only difference between the two modes is which rows the first helper
sees.
:::

:::solution
```python
import numpy as np

def cv_accuracy(X, y, n_select, folds=5, select_inside=True):
    X, y = np.asarray(X, float), np.asarray(y)
    fold = np.arange(len(y)) % folds

    def top(Xs, ys):
        score = np.abs(Xs[ys == 1].mean(axis=0) - Xs[ys == 0].mean(axis=0))
        return np.argsort(score)[-n_select:]

    leaky = None if select_inside else top(X, y)
    accs = []
    for f in range(folds):
        tr, te = fold != f, fold == f
        feats = top(X[tr], y[tr]) if select_inside else leaky
        Xtr, Xte = X[tr][:, feats], X[te][:, feats]
        c0 = Xtr[y[tr] == 0].mean(axis=0)
        c1 = Xtr[y[tr] == 1].mean(axis=0)
        pred = (np.linalg.norm(Xte - c1, axis=1) < np.linalg.norm(Xte - c0, axis=1)).astype(int)
        accs.append(np.mean(pred == y[te]))
    return float(np.mean(accs))
```
With 2,000 noise features and 60 examples, some features correlate with any labelling by chance.
Selecting them using all the data bakes the held-out labels into the features, and every fold's
"test" examples then sit on the right side of the centroids. Moving selection inside the loop makes
each fold's test labels invisible to the whole pipeline, and accuracy drops to chance, which is the
truth. The final test with one real feature is the positive control: honest CV still finds genuine
signal.
:::
:::

:::summary
- A results table needs several **baselines**: trivial (is the task hard?), simple (does complexity pay?), strongest prior work run under your conditions (is this an advance?) and your **ablated** system (is the new idea responsible?).
- Best-of-$k$ tuning inflates scores; with unequal budgets an identical method "wins". Compare at equal budgets or report **expected maximum** curves $\mathbb E[\max_k] = \sum_i v_{(i)}[(i/N)^k - ((i-1)/N)^k]$, with trial counts for every method.
- **Leave-one-out** and **add-one-in** ablations disagree when components **interact**; a full factorial reveals interactions and **Shapley values** attribute the total improvement fairly (they sum to it).
- Ablation deltas are noisy measurements: same seeds, paired intervals, enough seeds.
- Selecting on the test set is optimistic (the max of noisy estimates); **leakage** through preprocessing, duplicates or wrong splits can manufacture accuracy from noise. Everything that learns from data happens inside the training fold.
- Run **negative controls** (shuffled labels, no-op inputs) and **positive controls** (planted signal) to show the experiment can fail and can succeed.
:::
