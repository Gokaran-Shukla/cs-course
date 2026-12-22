---
title: "Evaluating models"
minutes: 90
objectives:
  - "Compute and interpret the confusion matrix, precision, recall, F1 and specificity, especially on imbalanced data"
  - "Choose a decision threshold from costs, and summarise ranking quality with ROC and precision-recall curves"
  - "Check whether predicted probabilities are calibrated with reliability tables, the Brier score and log loss"
  - "Recognise data leakage and use stratified, grouped, time-based and nested validation"
  - "Report a score with its uncertainty and compare two models with a paired test"
---

A team announces a fraud detector that is 98.5% accurate. It sounds excellent until you learn that only 1.5% of transactions are
fraudulent, so a "detector" that approves everything is 98.5% accurate too, and catches no fraud at all. Another team reports 88%
cross-validated accuracy on a medical data set with 5,000 features and 100 patients; when someone checks, the labels turn out to be
unrelated to the features, and the 88% came from a single line of preprocessing done in the wrong place. Both stories are common, and
both are failures of *evaluation*, not of learning. Everything in this module so far produced a number at the end; this lesson is about
making that number mean what you claim it means. It is the lesson that separates machine learning that works in the world from machine
learning that only works in a notebook.

## Beyond accuracy: the confusion matrix

For a binary classifier, call class 1 **positive** (fraud, disease, spam) and class 0 **negative**. Every prediction falls in one of four
cells of the **confusion matrix**:

|  | predicted negative | predicted positive |
|---|---|---|
| **actually negative** | true negative (TN) | false positive (FP) |
| **actually positive** | false negative (FN) | true positive (TP) |

From these four counts come the standard rates:

| Metric | Formula | Question it answers |
|---|---|---|
| **accuracy** | $\frac{TP + TN}{\text{all}}$ | What fraction of predictions are right? |
| **precision** | $\frac{TP}{TP + FP}$ | When it says positive, how often is it right? |
| **recall** (sensitivity, true positive rate) | $\frac{TP}{TP + FN}$ | Of the real positives, how many does it find? |
| **specificity** (true negative rate) | $\frac{TN}{TN + FP}$ | Of the real negatives, how many does it clear? |
| **false positive rate** | $\frac{FP}{FP + TN} = 1 - \text{specificity}$ | How many negatives raise a false alarm? |
| **F1 score** | $\frac{2\cdot\text{precision}\cdot\text{recall}}{\text{precision} + \text{recall}}$ | A single balance of the two |

F1 is the **harmonic mean** of precision and recall; unlike the arithmetic mean it is low whenever *either* is low, so a classifier
cannot score well by excelling at one and ignoring the other. For more than two classes, compute these per class ("one class against
the rest") and average: **macro** averaging weights every class equally, **micro** averaging pools all the counts (and equals accuracy
for single-label problems).

Precision and recall pull against each other through the threshold. Lower the threshold and you flag more cases: recall rises, and
precision usually falls as more false alarms come in. Which matters more depends on the application: a cancer screen must not miss
cases (recall), while a spam filter must not bin your job offer (precision on the spam class).

:::example Fraud at 1.5%
**Problem.** A logistic regression scores 20,000 held-out transactions, of which about 1.5% are fraud. Compare it with the trivial
"approve everything" rule, and see how the metrics change with the threshold.

**Plan.** Simulate the data, fit by Newton's method (lesson 3), and tabulate the confusion counts and metrics at several thresholds.

**Solution.**

```python run
import numpy as np
from scipy.special import expit

rng = np.random.default_rng(0)
N = 40_000
X = rng.normal(size=(N, 4))
y = (rng.random(N) < expit(-6 + 1.5 * X[:, 0] + 1.0 * X[:, 1] - 0.8 * X[:, 2] + 0.5 * X[:, 3])).astype(int)
A = np.column_stack([np.ones(N), X])
tr, te = np.arange(20_000), np.arange(20_000, N)

w = np.zeros(5)
for _ in range(25):                                      # Newton / IRLS
    p = expit(A[tr] @ w)
    H = (A[tr] * (p * (1 - p))[:, None]).T @ A[tr]
    w -= np.linalg.solve(H, A[tr].T @ (p - y[tr]))
score, yt = expit(A[te] @ w), y[te]
print("fraud rate in the test set: %.4f" % yt.mean())
print("'approve everything' accuracy: %.4f" % np.mean(yt == 0))
print()
print("threshold    TP    FP    FN   accuracy  precision  recall    F1")
for t in [0.5, 0.2, 0.1, 0.05, 0.02]:
    pred = (score >= t).astype(int)
    TP = np.sum((pred == 1) & (yt == 1)); FP = np.sum((pred == 1) & (yt == 0))
    FN = np.sum((pred == 0) & (yt == 1)); TN = np.sum((pred == 0) & (yt == 0))
    prec, rec = TP / (TP + FP), TP / (TP + FN)
    print(f"{t:9.2f}  {TP:4d}  {FP:4d}  {FN:4d}   {(TP + TN) / len(yt):8.4f}  {prec:9.3f}  {rec:6.3f}  {2 * prec * rec / (prec + rec):.3f}")
```

1. At the default threshold 0.5, the model's accuracy is no better than approving everything, and it finds only about one fraud in
   fourteen.
2. Lowering the threshold trades precision for recall: at 0.05 it finds about two thirds of the frauds, at the price of about six
   false alarms per fraud caught.
3. Accuracy *falls* as the detector becomes more useful, because there are so few positives that missing them costs almost nothing in
   accuracy.

**Check.** The fraud rate matches the "approve everything" error, as it must. The lesson: on imbalanced data, report precision and recall
(or the costs below), never accuracy alone, and always next to the trivial baseline.
:::

## Thresholds, costs and ranking curves

**Choosing a threshold from costs.** Suppose a missed fraud costs $c_{FN} = 100$ and investigating a false alarm costs $c_{FP} = 5$. If the
model's probability $p$ is trustworthy, flagging a transaction has expected cost $(1 - p)c_{FP}$ and not flagging it has expected cost
$p\,c_{FN}$. Flag when the first is smaller:

$$
(1 - p)\,c_{FP} < p\,c_{FN} \iff p > \frac{c_{FP}}{c_{FP} + c_{FN}} .
$$

Here the optimal threshold is $5/105 \approx 0.048$, nowhere near 0.5. A threshold of 0.5 is optimal only when the two mistakes cost the
same. This is the cleanest argument for wanting *calibrated probabilities* (next section) rather than bare labels: the threshold becomes a
business decision you can change without retraining.

**ROC curves.** To judge a scoring model independently of any threshold, sweep the threshold from high to low and plot the true positive
rate (recall) against the false positive rate. That is the **receiver operating characteristic** (**ROC**) curve. It starts at $(0, 0)$
(flag nothing) and ends at $(1, 1)$ (flag everything); random scores give the diagonal; a perfect ranking goes straight up to $(0, 1)$. The
**area under the curve** (**AUC**) has a lovely interpretation:

$$
\text{AUC} = P\big(\text{score of a random positive} > \text{score of a random negative}\big),
$$

counting ties as one half. So AUC measures **ranking** quality: 0.5 is chance, 1 is perfect, and it does not depend on the threshold or on
the class balance. It can be computed without drawing anything, from ranks: if $R_+$ is the sum of the ranks of the positives among all
scores (ties get average ranks), then $\text{AUC} = \big(R_+ - n_+(n_+ + 1)/2\big)/(n_+n_-)$, the **Mann-Whitney U** statistic scaled to
$[0, 1]$.

**Precision-recall curves.** When positives are rare, the ROC curve can look excellent while precision is poor, because the false
positive *rate* stays small even when the false positives far outnumber the true ones. The **precision-recall** (**PR**) curve plots
precision against recall and shows that cost directly. Its area, **average precision**, has a baseline equal to the positive rate (1.5%
here), not 0.5. For rare-event problems, look at both.

```python run
import numpy as np
import matplotlib.pyplot as plt
from scipy.special import expit
from scipy.stats import rankdata

rng = np.random.default_rng(0)
N = 40_000
X = rng.normal(size=(N, 4))
y = (rng.random(N) < expit(-6 + 1.5 * X[:, 0] + 1.0 * X[:, 1] - 0.8 * X[:, 2] + 0.5 * X[:, 3])).astype(int)
A = np.column_stack([np.ones(N), X]); tr, te = np.arange(20_000), np.arange(20_000, N)
w = np.zeros(5)
for _ in range(25):
    p = expit(A[tr] @ w)
    w -= np.linalg.solve((A[tr] * (p * (1 - p))[:, None]).T @ A[tr], A[tr].T @ (p - y[tr]))
s, yt = expit(A[te] @ w), y[te]

order = np.argsort(-s)                                   # highest score first
tp = np.cumsum(yt[order]); fp = np.cumsum(1 - yt[order])
tpr, fpr = tp / yt.sum(), fp / (len(yt) - yt.sum())
precision = tp / np.arange(1, len(yt) + 1)

r = rankdata(s); n1 = yt.sum(); n0 = len(yt) - n1
auc = (r[yt == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
ap = np.sum(precision[yt[order] == 1]) / n1             # average precision
print(f"ROC AUC = {auc:.3f} (chance 0.5);  average precision = {ap:.3f} (chance {yt.mean():.3f})")

costs = {t: 5 * np.sum((s >= t) & (yt == 0)) + 100 * np.sum((s < t) & (yt == 1)) for t in [0.5, 0.2, 0.1, 0.048, 0.02]}
for t, c in costs.items():
    print(f"threshold {t:5.3f}: total cost {c}")

fig, ax = plt.subplots(1, 2, figsize=(10, 4))
ax[0].plot(fpr, tpr); ax[0].plot([0, 1], [0, 1], "k--", lw=0.8)
ax[0].set_xlabel("false positive rate"); ax[0].set_ylabel("true positive rate"); ax[0].set_title(f"ROC, AUC = {auc:.3f}")
ax[1].plot(tpr, precision); ax[1].axhline(yt.mean(), color="k", ls="--", lw=0.8)
ax[1].set_xlabel("recall"); ax[1].set_ylabel("precision"); ax[1].set_title(f"precision-recall, AP = {ap:.3f}")
plt.tight_layout(); plt.show()
```

The ROC AUC of about 0.9 looks impressive; the average precision of about 0.3 tells the more sobering story that most flagged transactions
are false alarms at any useful recall. And the cost table confirms the theory: the threshold $0.048$ gives the lowest total cost.

## Probabilities that mean what they say

A model is **calibrated** if, among all the cases it gives probability 0.2, about 20% are positive. Calibration matters whenever someone
acts on the probability itself: the cost threshold above, a doctor weighing a risk, an insurer setting a price. Ranking metrics like AUC
ignore it entirely (any increasing transformation of the scores leaves the AUC unchanged).

Check calibration with a **reliability table** (or diagram): sort predictions into bins by predicted probability, and compare each bin's
mean prediction with its observed positive rate. Two **proper scoring rules** summarise probability quality in one number, both rewarding
calibration and sharpness together:

$$
\text{Brier score} = \frac1n\sum_i(p_i - y_i)^2, \qquad \text{log loss} = -\frac1n\sum_i\big(y_i\log p_i + (1 - y_i)\log(1 - p_i)\big).
$$

Lower is better for both. Logistic regression, trained by maximum likelihood, tends to be well calibrated on data like its training data.
Many other models are not: boosted trees and SVM scores are often distorted, and a model trained on artificially rebalanced data
over-predicts the rare class. The fix is **recalibration** on held-out data: **Platt scaling** fits a one-feature logistic regression to the
scores; **isotonic regression** fits an increasing step function.

```python run
import numpy as np
from scipy.special import expit, logit

rng = np.random.default_rng(1)
z = rng.normal(0, 1.5, 50_000)
y = (rng.random(50_000) < expit(z)).astype(int)        # the true probability is expit(z)
models = {"calibrated": expit(z), "overconfident": expit(2.5 * z), "underconfident": expit(0.4 * z)}

bins = np.linspace(0, 1, 6)
for name, p in models.items():
    brier = np.mean((p - y) ** 2)
    ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
    print(f"{name:14s}  Brier {brier:.4f}  log loss {ll:.4f}")
    idx = np.digitize(p, bins[1:-1])
    rows = [f"{p[idx == b].mean():.2f}->{y[idx == b].mean():.2f}" for b in range(5) if np.any(idx == b)]
    print("    mean predicted -> observed rate, per bin:", "  ".join(rows))
```

All three models rank the cases identically (same AUC), but only the calibrated one has observed rates matching its predictions, and it has
the lowest Brier score and log loss. The overconfident model's top bin predicts far higher rates than occur; the underconfident one huddles
near 0.5.

## Metrics for regression

| Metric | Formula | Notes |
|---|---|---|
| **MAE** | $\frac1n\sum\lvert y_i - \hat y_i\rvert$ | in the target's units; robust to outliers; minimised by medians |
| **RMSE** | $\sqrt{\frac1n\sum(y_i - \hat y_i)^2}$ | in the target's units; punishes large errors; minimised by means |
| **$R^2$** | $1 - \frac{\sum(y_i - \hat y_i)^2}{\sum(y_i - \bar y)^2}$ | relative to predicting the mean; can be negative on test data |
| **MAPE** | $\frac{100}{n}\sum\left\lvert\frac{y_i - \hat y_i}{y_i}\right\rvert$ | percentage; undefined at $y_i = 0$, explodes near it, penalises over-prediction more |

Choose the metric that matches the cost of errors, and train with a loss that matches the metric when you can (lesson 1's mean-versus-median
example). Always report the baseline: the RMSE of predicting the training mean, or of last week's value for a forecast.

## Honest estimates: leakage and the right split

**Data leakage** is any way that information about the validation or test targets reaches the model during training. It makes estimates
optimistic, sometimes absurdly so, and it is the most common reason a model that "worked" fails in deployment. Typical sources:

* **Preprocessing on all the data before splitting**: scaling, imputing, feature selection or PCA fitted on rows that include the test rows.
  Every such step is part of the model and must be fitted inside each training fold.
* **Features that would not exist at prediction time**: a "treatment given" column when predicting the diagnosis, a refund flag when predicting
  fraud.
* **Duplicates or near-duplicates across the split**: the same patient's two scans, the same user's sessions, the same photo cropped twice.
* **The future predicting the past**: a random split of time-series data lets the model learn from tomorrow.

The matching cures are to put every data-dependent step in the training fold; to use **grouped** splits (all rows of one patient or user in the
same fold); **time-based** splits for forecasting (train on the past, validate on the following period, roll forward); and **stratified** splits
(each fold keeps the class proportions) for small or imbalanced classification data.

:::example A perfect-looking classifier on pure noise
**Problem.** 100 patients, 5,000 random features, random labels. Select the 20 features most correlated with the label, then estimate the
accuracy of a nearest-centroid classifier by 5-fold cross-validation. Do it twice: selecting on all data first (leaky), and selecting inside each
fold (honest).

**Plan.** The true accuracy of *any* classifier here is 50%, because the labels are coin flips. Compare the two estimates with that.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
n, d = 100, 5000
X = rng.normal(size=(n, d))
y = rng.integers(0, 2, n)                     # labels unrelated to X

def top_features(X, y, m):
    score = np.abs(((X - X.mean(0)) * (y - y.mean())[:, None]).sum(0)) / X.std(0)
    return np.argsort(score)[-m:]

def nearest_centroid(Xtr, ytr, Xte):
    m0, m1 = Xtr[ytr == 0].mean(0), Xtr[ytr == 1].mean(0)
    return (((Xte - m1) ** 2).sum(1) < ((Xte - m0) ** 2).sum(1)).astype(int)

folds = np.array_split(rng.permutation(n), 5)
leaky_feats = top_features(X, y, 20)          # uses ALL labels, including the validation folds'
leaky, honest = [], []
for i in range(5):
    va = folds[i]; tr = np.concatenate([folds[j] for j in range(5) if j != i])
    leaky.append(np.mean(nearest_centroid(X[tr][:, leaky_feats], y[tr], X[va][:, leaky_feats]) == y[va]))
    f = top_features(X[tr], y[tr], 20)        # selection inside the fold
    honest.append(np.mean(nearest_centroid(X[tr][:, f], y[tr], X[va][:, f]) == y[va]))
print("CV accuracy with selection outside the folds: %.2f" % np.mean(leaky))
print("CV accuracy with selection inside the folds : %.2f" % np.mean(honest))
```

1. Among 5,000 noise features, some correlate with 100 random labels by chance. Selecting them with *all* the labels bakes the validation
   labels into the features.
2. The cross-validation that follows is then evaluating a model partly built from its own answers, and reports high accuracy.
3. Selecting inside each fold uses only that fold's training labels, and the estimate falls back to chance, the truth.

**Check.** The leaky estimate is close to 90%; the honest one is near 50%. This exact mistake was documented in published genomics studies
(Ambroise and McLachlan, 2002, analysed it). Any step that looks at labels, and any step fitted to data, belongs inside the loop.
:::

**Nested cross-validation.** If you choose hyperparameters by CV and then report that same CV score, the selection makes it optimistic (lesson 4).
Nested CV wraps the whole tuning procedure in an outer loop: for each outer fold, run an inner CV on the outer training part to choose the
hyperparameters, refit, and score on the outer validation fold. The outer scores estimate the performance of *the procedure including tuning*.
It costs (outer folds) × (inner folds) × (grid size) fits, but on small data sets it is the honest number.

## Uncertainty and comparing models

A test accuracy is an estimate from a finite sample. If the test set has $n$ independent examples and the accuracy is $\hat a$, its standard
error is about $\sqrt{\hat a(1 - \hat a)/n}$ (math-222's binomial proportion). With $n = 200$ and $\hat a = 0.85$ that is $0.025$, so a 95% interval
spans roughly $0.80$ to $0.90$. A rival at $0.87$ on the same test set may not be better at all.

To compare two models, use the **same** test examples and a **paired** analysis, because most of the variation comes from which examples happen
to be easy, and pairing cancels it. Two standard tools:

* **McNemar's test** looks only at the examples where the models disagree: if model A alone is right on $n_{10}$ of them and B alone on $n_{01}$,
  then under "no difference" $n_{10}$ is $\text{Binomial}(n_{10} + n_{01}, \tfrac12)$.
* The **paired bootstrap** resamples test examples with replacement (keeping each example's pair of outcomes together), recomputes the difference
  in accuracy each time, and reads a confidence interval from the percentiles. If the interval excludes 0, the difference is unlikely to be noise.

Cross-validation scores across folds are *not* independent (the training sets overlap heavily), so a naive t-test on fold scores overstates
confidence. Repeated CV with corrected tests exists (Nadeau and Bengio, 2003), but for most purposes a held-out test set with a paired bootstrap
is simpler and sound.

:::warning Common mistakes
1. **Accuracy on imbalanced data.** Report the confusion matrix, precision and recall (or costs), and the trivial baseline.
2. **Using 0.5 as the threshold by default.** The right threshold comes from the costs of the two errors, and needs calibrated probabilities.
3. **Fitting any preprocessing outside the folds.** Scaling, imputation, feature selection, PCA, target encoding: all inside, every time.
4. **Random splits of grouped or temporal data.** Split by patient, user or time as the deployment will.
5. **Reporting the CV score that was used to tune.** It is optimistic; use a test set or nested CV.
6. **Claiming one model is better from a small difference.** Give an interval, and compare models on the same examples with a paired test.
7. **Testing many ideas against the same test set.** Every look leaks a little. Keep a final test set that is touched once, and record how many
   things you tried.
:::

:::quiz Quick check
- q: "A screening test has TP = 90, FN = 10, FP = 400, TN = 9,500. What are its recall and precision?"
  options: ["Recall 0.90, precision 0.18", "Recall 0.18, precision 0.90", "Recall 0.90, precision 0.96", "Recall 0.96, precision 0.18"]
  answer: A
  solution: |
    1. Recall $= TP/(TP + FN) = 90/100 = 0.90$.
    2. Precision $= TP/(TP + FP) = 90/490 \approx 0.18$. So **A**.
    3. B swaps the two. C confuses precision with accuracy-like ratios: 0.96 is the specificity $9500/9900$. D puts the specificity in place of recall.
- q: "A missed tumour costs 50 times as much as an unnecessary biopsy. With calibrated probabilities, above which probability should you recommend a biopsy?"
  options: ["$0.5$", "$1/51 \\approx 0.02$", "$50/51 \\approx 0.98$", "$1/50 = 0.02$ exactly"]
  answer: B
  solution: |
    1. Biopsy when $(1 - p)c_{FP} < p\,c_{FN}$, i.e. $p > c_{FP}/(c_{FP} + c_{FN})$.
    2. With $c_{FN} = 50c_{FP}$ this is $1/(1 + 50) = 1/51 \approx 0.0196$: **B**.
    3. A assumes equal costs. C reverses the costs. D is close in value but comes from the wrong formula $c_{FP}/c_{FN}$.
- q: "Which statements about ROC AUC are true? Select all that apply."
  type: multi
  options: ["It equals the probability that a random positive is scored above a random negative", "It changes if all scores are squared (scores in $[0, 1]$)", "It ignores whether the probabilities are calibrated", "Its chance level is the positive rate"]
  answer: [A, C]
  solution: |
    1. A is the Mann-Whitney interpretation: true.
    2. B is false: squaring is increasing on $[0, 1]$, so the ranking and the AUC are unchanged.
    3. C is true: any increasing transformation leaves the AUC unchanged, calibrated or not.
    4. D is false: chance AUC is 0.5. The positive rate is the chance level of *average precision*.
- q: "You standardise all 1,000 rows, then run 10-fold cross-validation of a ridge model. What is wrong, and how bad is it likely to be?"
  options: ["Nothing; standardising does not use labels", "It is leakage: the validation rows influenced the means and standard deviations. Usually mild for scaling, but the habit is dangerous", "It is leakage that always makes the estimate useless", "It only matters for tree models"]
  answer: B
  solution: |
    1. Every data-dependent step is part of the model, so fitting it on validation rows leaks information: A is wrong.
    2. For plain scaling with 1,000 rows the effect is usually small, because means and standard deviations barely change when 10% of rows are removed; for steps that use labels (feature selection) it can be huge. So **B**.
    3. C overstates it. D is wrong: trees do not need scaling at all, so the issue is about scale-sensitive models like ridge, k-NN and SVMs.
:::

## Exercises

:::exercise [easy] The confusion matrix
Write `confusion(y_true, y_pred)` for binary labels 0/1 returning the $2 \times 2$ integer array `[[TN, FP], [FN, TP]]` (rows: actual class; columns:
predicted class).

```python starter
import numpy as np

def confusion(y_true, y_pred):
    pass
```

```python tests
import numpy as np
yt = np.array([0, 0, 1, 1, 1, 0, 1]); yp = np.array([0, 1, 1, 0, 1, 0, 1])
M = confusion(yt, yp)
assert M.tolist() == [[2, 1], [1, 3]], f"expected [[2, 1], [1, 3]], got {M.tolist()}"
assert M.sum() == len(yt)
assert confusion(np.zeros(4, int), np.zeros(4, int)).tolist() == [[4, 0], [0, 0]]
```

:::solution
```python
import numpy as np

def confusion(y_true, y_pred):
    M = np.zeros((2, 2), dtype=int)
    for a, p in zip(y_true, y_pred):
        M[a, p] += 1
    return M
```
A vectorised version is `np.bincount(2 * y_true + y_pred, minlength=4).reshape(2, 2)`: the pair (actual, predicted) is encoded as one number from 0 to 3.
Note the layout convention (actual in rows) and always label your tables, because libraries and papers differ on it.
:::
:::

:::exercise [easy] Precision, recall and F1
Write `prf(y_true, y_pred)` returning `(precision, recall, f1)` for the positive class 1. When a ratio has a zero denominator, return 0 for it (and for F1
when precision + recall is 0).

```python starter
import numpy as np

def prf(y_true, y_pred):
    pass
```

```python tests
import numpy as np
p, r, f = prf(np.array([0, 0, 1, 1, 1, 0, 1]), np.array([0, 1, 1, 0, 1, 0, 1]))
assert np.isclose(p, 0.75) and np.isclose(r, 0.75) and np.isclose(f, 0.75)
p, r, f = prf(np.array([1, 1, 0, 0]), np.array([1, 0, 0, 0]))
assert np.isclose(p, 1.0) and np.isclose(r, 0.5) and np.isclose(f, 2 / 3)
assert prf(np.array([1, 0]), np.array([0, 0])) == (0.0, 0.0, 0.0), "no positive predictions: all zero, no crash"
```

:::solution
```python
import numpy as np

def prf(y_true, y_pred):
    tp = np.sum((y_pred == 1) & (y_true == 1))
    fp = np.sum((y_pred == 1) & (y_true == 0))
    fn = np.sum((y_pred == 0) & (y_true == 1))
    precision = tp / (tp + fp) if tp + fp > 0 else 0.0
    recall = tp / (tp + fn) if tp + fn > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall > 0 else 0.0
    return float(precision), float(recall), float(f1)
```
A model that never predicts positive has undefined precision; reporting 0 (as scikit-learn does by default, with a warning) prevents a division error from
hiding the fact that the model is useless for the positive class. In the second test, $F_1 = 2 \cdot 1 \cdot 0.5/1.5 = 2/3$: the harmonic mean sits closer to
the smaller value.
:::
:::

:::exercise [medium] AUC from ranks
Write `auc(scores, y)` computing the ROC AUC with the rank formula $\big(R_+ - n_+(n_+ + 1)/2\big)/(n_+n_-)$, using `scipy.stats.rankdata` so that tied scores
get average ranks.

```python starter
import numpy as np
from scipy.stats import rankdata

def auc(scores, y):
    pass
```

```python tests
import numpy as np
def brute(s, y):
    pos, neg = s[y == 1], s[y == 0]
    return np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg])
rng = np.random.default_rng(0)
s = rng.normal(size=60); y = (rng.random(60) < 0.4).astype(int)
assert np.isclose(auc(s, y), brute(s, y))
s2 = np.round(s, 0)                                   # lots of ties
assert np.isclose(auc(s2, y), brute(s2, y)), "ties count one half"
assert np.isclose(auc(np.array([0.1, 0.4, 0.35, 0.8]), np.array([0, 0, 1, 1])), 0.75)
assert np.isclose(auc(s ** 3, y), auc(s, y)), "AUC is invariant to increasing transformations"
```

:::hint
`r = rankdata(scores)` gives ranks 1..n (average ranks for ties). $R_+$ is `r[y == 1].sum()`. The subtracted term is the smallest possible rank sum of
$n_+$ items, so the numerator counts positive-negative pairs in the right order.
:::

:::solution
```python
import numpy as np
from scipy.stats import rankdata

def auc(scores, y):
    r = rankdata(scores)
    n1 = int(np.sum(y == 1)); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
```
The rank of a positive counts how many scores are at or below it. Summing over positives and subtracting the $1 + 2 + \dots + n_+$ that comes from
positives ranking among themselves leaves the number of (positive, negative) pairs in which the positive is higher, with ties counting a half thanks
to average ranks. That is the Mann-Whitney $U$; dividing by $n_+n_-$ turns it into a probability. Cost: one sort, $O(n\log n)$, instead of $O(n_+n_-)$ pairs.
:::
:::

:::exercise [medium] The cheapest threshold
Write `best_threshold(scores, y, c_fp, c_fn)` that tries every threshold $t$ in the sorted unique scores plus `np.inf` (predict 1 when `score >= t`), computes
the total cost $c_{FP}\cdot FP + c_{FN}\cdot FN$, and returns `(t, cost)` with the lowest cost (smallest $t$ on ties).

```python starter
import numpy as np

def best_threshold(scores, y, c_fp, c_fn):
    pass
```

```python tests
import numpy as np
s = np.array([0.1, 0.3, 0.35, 0.6, 0.8, 0.9]); y = np.array([0, 0, 1, 0, 1, 1])
t, c = best_threshold(s, y, 1, 1)
assert np.isclose(t, 0.35) and c == 1, "flag the top 4: one false positive, no misses"
t, c = best_threshold(s, y, 10, 1)
assert np.isclose(t, 0.8) and c == 1, "false alarms expensive: flag only the top 2, miss one"
t, c = best_threshold(s, y, 1, 100)
assert np.isclose(t, 0.35) and c == 1
t, c = best_threshold(np.array([0.2, 0.4]), np.array([0, 0]), 1, 1)
assert t == np.inf and c == 0, "no positives: flagging nothing is best"
```

:::hint
Loop over `np.r_[np.unique(scores), np.inf]` in increasing order, compute `pred = scores >= t`, count FP and FN, and keep the first strictly cheaper
threshold.
:::

:::solution
```python
import numpy as np

def best_threshold(scores, y, c_fp, c_fn):
    best_t, best_c = None, np.inf
    for t in np.r_[np.unique(scores), np.inf]:
        pred = scores >= t
        cost = c_fp * np.sum(pred & (y == 0)) + c_fn * np.sum(~pred & (y == 1))
        if cost < best_c:
            best_t, best_c = t, cost
    return best_t, int(best_c)
```
This is the empirical version of the formula $p > c_{FP}/(c_{FP} + c_{FN})$, and it works even when the scores are not calibrated probabilities. Choose the
threshold on validation data, not on the test set, or the reported cost will be optimistic. With costs that differ a lot, the best threshold can move to
either extreme, as the second case shows.
:::
:::

:::exercise [hard] Stratified k-fold
Write `stratified_kfold(y, k, seed)` returning `k` pairs `(train_idx, val_idx)` with sorted index arrays. Algorithm: `rng = np.random.default_rng(seed)`;
for each class `c` in increasing order, shuffle that class's indices with `rng.permutation(np.flatnonzero(y == c))`, split them with
`np.array_split(..., k)`, and add part `i` to fold `i`. Fold `i` is the validation set of pair `i`.

```python starter
import numpy as np

def stratified_kfold(y, k, seed):
    pass
```

```python tests
import numpy as np
y = np.array([0] * 90 + [1] * 10)
pairs = stratified_kfold(y, 5, 0)
assert len(pairs) == 5
allv = np.concatenate([v for _, v in pairs])
assert sorted(allv.tolist()) == list(range(100)), "every index validated exactly once"
for tr, va in pairs:
    assert np.all(np.diff(va) > 0) and np.all(np.diff(tr) > 0), "sorted index arrays"
    assert len(np.intersect1d(tr, va)) == 0 and len(tr) + len(va) == 100
    assert np.sum(y[va] == 1) == 2 and np.sum(y[va] == 0) == 18, "each fold keeps the 10% positive rate"
y3 = np.array([2, 0, 1] * 7 + [0])
for tr, va in stratified_kfold(y3, 4, 1):
    for c in (0, 1, 2):
        cnt = np.sum(y3[va] == c)
        assert np.sum(y3 == c) // 4 <= cnt <= -(-np.sum(y3 == c) // 4), "class counts per fold differ by at most one"
r = np.random.default_rng(3); p0 = np.array_split(r.permutation(np.flatnonzero(y == 0)), 5)[0]
assert set(p0.tolist()) <= set(stratified_kfold(y, 5, 3)[0][1].tolist()), "follow the specified random calls"
```

:::hint
Keep a list of `k` Python lists (one per fold). For each class, split its shuffled indices and extend fold `i` with part `i`. At the end, build each pair
with `np.sort`, the training part being the concatenation of all other folds.
:::

:::solution
```python
import numpy as np

def stratified_kfold(y, k, seed):
    rng = np.random.default_rng(seed)
    folds = [[] for _ in range(k)]
    for c in np.unique(y):
        idx = rng.permutation(np.flatnonzero(y == c))
        for i, part in enumerate(np.array_split(idx, k)):
            folds[i].extend(part.tolist())
    pairs = []
    for i in range(k):
        va = np.sort(np.array(folds[i], dtype=int))
        tr = np.sort(np.array([j for f in range(k) if f != i for j in folds[f]], dtype=int))
        pairs.append((tr, va))
    return pairs
```
With 10 positives in 100 points, a plain random 5-fold split often puts 0 or 4 positives in a fold, so per-fold recall swings wildly or is undefined.
Stratifying guarantees 2 per fold, which makes the CV estimate much less noisy. (A side effect of `np.array_split` here: the larger parts always go to
the first folds, so fold sizes can differ by more than one when there are many classes; production code deals classes round-robin to even them out.)
:::
:::

:::exercise [hard] A paired bootstrap for two models
Two models were evaluated on the same $n$ test examples; `a` and `b` are arrays of 0/1 saying whether each model was correct on each example. Write
`paired_bootstrap(a, b, B, seed)` returning `(diff, lo, hi)`: the observed accuracy difference `a.mean() - b.mean()` and a 95% percentile interval from `B`
bootstrap resamples. Use `rng = np.random.default_rng(seed)`, and for each resample draw `idx = rng.integers(0, n, n)` and record
`a[idx].mean() - b[idx].mean()`; the interval is `np.percentile(diffs, [2.5, 97.5])`.

```python starter
import numpy as np

def paired_bootstrap(a, b, B, seed):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
n = 400
easy = rng.random(n) < 0.8                                    # most examples are easy for both models
a = (easy | (rng.random(n) < 0.30)).astype(int)
b = (easy | (rng.random(n) < 0.15)).astype(int)
d, lo, hi = paired_bootstrap(a, b, 2000, 1)
assert np.isclose(d, a.mean() - b.mean())
r = np.random.default_rng(1); ref = [a[i].mean() - b[i].mean() for i in (r.integers(0, n, n) for _ in range(2000))]
assert np.allclose([lo, hi], np.percentile(ref, [2.5, 97.5])), "follow the specified resampling"
assert lo < d < hi
d0, lo0, hi0 = paired_bootstrap(a, a, 500, 2)
assert d0 == lo0 == hi0 == 0.0, "a model compared with itself differs by exactly zero"
r2 = np.random.default_rng(9); b_ind = (r2.random(n) < b.mean()).astype(int)
_, lo_u, hi_u = paired_bootstrap(a, b_ind, 2000, 1)
assert hi - lo < hi_u - lo_u, "pairing shared easy examples narrows the interval"
```

:::hint
Index both arrays with the *same* `idx`: that is what makes the bootstrap paired. The last test compares with a model `b_ind` whose successes are unrelated
to `a`'s; the interval is then wider because the "easy example" effect no longer cancels.
:::

:::solution
```python
import numpy as np

def paired_bootstrap(a, b, B, seed):
    rng = np.random.default_rng(seed)
    n = len(a)
    diffs = np.empty(B)
    for i in range(B):
        idx = rng.integers(0, n, n)
        diffs[i] = a[idx].mean() - b[idx].mean()
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float(a.mean() - b.mean()), float(lo), float(hi)
```
The variance of a difference is $\operatorname{Var}(A) + \operatorname{Var}(B) - 2\operatorname{Cov}(A, B)$. When both models get the same easy examples right, the covariance is
large and positive and the difference is far more precise than either accuracy alone. Resampling the *pairs* keeps that covariance; resampling the two
models' results independently would throw it away and could hide a real improvement. If the interval excludes 0, as here, the improvement is unlikely to be
a fluke of this particular test set.
:::
:::

:::summary
- The **confusion matrix** gives **precision** (how often a positive call is right), **recall** (how many positives are found), **specificity** and **F1**; on imbalanced data report these and the trivial baseline, never accuracy alone.
- With calibrated probabilities the cost-minimising threshold is $c_{FP}/(c_{FP} + c_{FN})$; 0.5 is right only for equal costs.
- **ROC AUC** is the probability that a positive outranks a negative (Mann-Whitney); **precision-recall** curves and **average precision** reveal the cost of false alarms when positives are rare.
- **Calibration** is checked with reliability tables and proper scores (**Brier**, **log loss**) and fixed with Platt scaling or isotonic regression on held-out data.
- **Leakage** inflates estimates: fit every preprocessing and selection step inside the folds, and use grouped, time-based and **stratified** splits as the deployment demands; **nested CV** gives an honest estimate of a tuned procedure.
- Report scores with uncertainty ($\sqrt{\hat a(1 - \hat a)/n}$ for accuracy) and compare models on the same examples with a **paired** test such as McNemar's or the paired bootstrap.
:::
