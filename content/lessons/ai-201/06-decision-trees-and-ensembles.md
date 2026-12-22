---
title: "Decision trees and ensembles"
minutes: 95
objectives:
  - "Measure node impurity with Gini and entropy and choose the best split by information gain"
  - "Grow a classification tree greedily from scratch and control its depth"
  - "Explain why averaging reduces variance, and build bagged trees and random forests with out-of-bag error"
  - "Describe AdaBoost and implement gradient boosting as gradient descent in function space"
  - "Choose between linear models, kernels and tree ensembles for tabular data"
---

A bank's loan officer explains a rejection: "Your income is below 30,000, and you have missed more than two payments in
the last year." That is a decision tree, read aloud: a short chain of yes/no questions about single features, ending in an
answer. Trees are easy to explain, need no feature scaling, handle a mixture of numbers and categories, and capture
interactions ("low income *and* missed payments") that a linear model needs hand-made features for. A single tree is also
unstable and overfits badly. The fix, discovered in the 1990s, is to grow hundreds of trees and combine them. Random forests
and gradient-boosted trees built this way are, to this day, the methods that win most prediction contests on tabular data:
spreadsheets of customers, patients, sensors and transactions. This lesson builds both from scratch.

## Trees as twenty questions

A **decision tree** is a binary tree. Each **internal node** holds a test on one feature, $x_j \le t$ for a **threshold** $t$;
each **leaf** holds a prediction. To predict, start at the **root**, go left if the test is true and right otherwise, and
output the leaf's value: the majority class (or the class proportions) of the training points that reached it for
classification, their mean for regression.

```text
                    [ income <= 30k ? ]
                     yes /        \ no
        [ missed payments <= 2 ? ]   APPROVE (0.91)
           yes /        \ no
      APPROVE (0.68)   REJECT (0.85)
```

Geometrically, each test cuts the feature space with an **axis-aligned** plane, so a tree divides the space into boxes and
predicts a constant in each box. That makes trees invariant to monotone transformations of each feature (logs, scaling,
ranks): only the *order* of a feature's values matters, which is why no standardisation is needed. It also means a tree
approximates a diagonal boundary with a staircase.

## Growing a tree: impurity and the greedy split

Finding the best tree of a given size is NP-hard, so every practical algorithm (CART by Breiman, Friedman, Olshen and Stone,
1984; Quinlan's ID3 and C4.5) grows the tree **greedily**: choose the single best split at the root, then recursively do the
same in each child.

"Best" means the split that makes the children as **pure** as possible. Let $p_k$ be the fraction of class $k$ among the points
in a node. Two standard **impurity** measures:

$$
\text{Gini} = 1 - \sum_k p_k^2, \qquad \text{entropy} = -\sum_k p_k\log_2 p_k .
$$

Both are 0 for a pure node and largest when the classes are evenly mixed (Gini $\tfrac12$, entropy 1 bit, for two classes).
The Gini index is the probability that two points drawn at random from the node have different labels; entropy is the
information-theoretic uncertainty about the label. A split sends $n_L$ of the node's $n$ points left and $n_R$ right, and its
quality is the **weighted impurity** of the children,

$$
I_{\text{split}} = \frac{n_L}{n}I(\text{left}) + \frac{n_R}{n}I(\text{right}),
$$

or equivalently the **impurity decrease** $I(\text{parent}) - I_{\text{split}}$, which for entropy is called the **information gain**.
For regression trees the impurity is the variance of the targets, so the best split minimises the total squared error around
each child's mean.

To find the best split, try every feature, and for each feature every threshold between consecutive distinct sorted values.
Sorting once and sweeping a cumulative count from left to right makes all thresholds of a feature cost $O(n\log n)$ together.

```python run
import numpy as np

def gini(y):
    p = np.bincount(y) / len(y)
    return 1 - np.sum(p ** 2)

def entropy(y):
    p = np.bincount(y) / len(y)
    p = p[p > 0]                         # 0 log 0 = 0
    return -np.sum(p * np.log2(p))

parent = np.array([0] * 5 + [1] * 5)
print("parent: gini %.3f, entropy %.3f" % (gini(parent), entropy(parent)))
for name, left, right in [("split A", [0, 0, 0, 0, 1], [0, 1, 1, 1, 1]),
                          ("split B", [0, 0, 0, 0, 0, 1, 1], [1, 1, 1])]:
    L, R = np.array(left), np.array(right)
    n = len(L) + len(R)
    g = len(L) / n * gini(L) + len(R) / n * gini(R)
    gain = entropy(parent) - (len(L) / n * entropy(L) + len(R) / n * entropy(R))
    print(f"{name}: weighted gini {g:.3f}, information gain {gain:.3f} bits")
```

Split B leaves a pure right child and wins on both measures. In practice Gini and entropy almost always choose the same split.
Why not use the misclassification rate as the impurity? It is too coarse: many different splits produce the same number of
errors, and a split that improves purity without changing any majority vote scores zero, even though it may enable excellent
splits further down.

The recursion stops when a node is pure, or a **stopping rule** fires: a maximum depth, a minimum number of points per leaf, or
a minimum impurity decrease. Here is a complete classification tree in about forty lines.

```python run
import numpy as np

def make_moons(n, noise, rng):
    lab = rng.integers(0, 2, n); t = rng.uniform(0, np.pi, n)
    x1 = np.where(lab == 0, np.cos(t), 1 - np.cos(t)); x2 = np.where(lab == 0, np.sin(t), 0.5 - np.sin(t))
    return np.column_stack([x1, x2]) + noise * rng.normal(size=(n, 2)), lab

def best_split(X, y, K, features, min_leaf):
    """Return (weighted gini, feature, threshold) of the best split, or feature None."""
    n, best = len(y), (np.inf, None, None)
    total = np.bincount(y, minlength=K)
    for j in features:
        order = np.argsort(X[:, j], kind="stable")
        xs, ys = X[order, j], y[order]
        left = np.cumsum(np.eye(K)[ys], axis=0)[:-1]       # class counts left of each gap
        right = total - left
        nl = np.arange(1, n); nr = n - nl
        score = (nl * (1 - (left ** 2).sum(1) / nl ** 2) + nr * (1 - (right ** 2).sum(1) / nr ** 2)) / n
        ok = (xs[1:] > xs[:-1]) & (nl >= min_leaf) & (nr >= min_leaf)
        if ok.any():
            i = np.flatnonzero(ok)[np.argmin(score[ok])]
            if score[i] < best[0]:
                best = (score[i], j, (xs[i] + xs[i + 1]) / 2)
    return best

def grow(X, y, K, depth=0, max_depth=None, min_leaf=1, max_features=None, rng=None):
    counts = np.bincount(y, minlength=K)
    if (max_depth is not None and depth >= max_depth) or counts.max() == len(y) or len(y) < 2 * min_leaf:
        return {"probs": counts / len(y)}
    feats = range(X.shape[1]) if max_features is None else rng.choice(X.shape[1], max_features, replace=False)
    _, j, thr = best_split(X, y, K, feats, min_leaf)
    if j is None:
        return {"probs": counts / len(y)}
    m = X[:, j] <= thr
    return {"feature": j, "thr": thr,
            "left": grow(X[m], y[m], K, depth + 1, max_depth, min_leaf, max_features, rng),
            "right": grow(X[~m], y[~m], K, depth + 1, max_depth, min_leaf, max_features, rng)}

def predict_proba(node, X):
    out = []
    for x in X:
        nd = node
        while "probs" not in nd:
            nd = nd["left"] if x[nd["feature"]] <= nd["thr"] else nd["right"]
        out.append(nd["probs"])
    return np.array(out)

def count_leaves(node):
    return 1 if "probs" in node else count_leaves(node["left"]) + count_leaves(node["right"])

rng = np.random.default_rng(0)
X, y = make_moons(300, 0.3, rng)
Xt, yt = make_moons(2000, 0.3, rng)
print("max depth   leaves   train acc   test acc")
for md in [1, 2, 3, 5, 8, None]:
    tree = grow(X, y, K=2, max_depth=md)
    a_tr = np.mean(predict_proba(tree, X).argmax(1) == y)
    a_te = np.mean(predict_proba(tree, Xt).argmax(1) == yt)
    print(f"{str(md):>9}   {count_leaves(tree):6d}   {a_tr:9.3f}   {a_te:8.3f}")
root = grow(X, y, K=2, max_depth=1)
print("root split: x[%d] <= %.3f" % (root["feature"], root["thr"]))
```

Read the table: the fully grown tree (no depth limit) is perfect on its training data and *worse* on the test data than a tree of
depth 5. A single tree is the textbook high-variance learner: change a few training points and the top split can change, and every
split below it changes too. Limiting the depth or the leaf size, or growing fully and then **pruning** back the splits that do not
pay for themselves on validation data (CART's **cost-complexity pruning**), trades that variance for some bias. The next two sections
show a far more effective trade.

## Bagging and random forests: averaging away the variance

Suppose you could train $B$ models on $B$ *independent* training sets and average their predictions. If each prediction has variance
$\sigma^2$, the average has variance $\sigma^2/B$, while the bias is unchanged. You have only one training set, but **bootstrapping**
(math-222) imitates new ones: draw $n$ points *with replacement* from the $n$ you have. **Bagging** (bootstrap aggregating, Leo Breiman,
1996) trains one deep, low-bias tree per bootstrap sample and averages them (votes or probabilities for classification, means for
regression).

The bootstrap samples overlap, so the trees are correlated. If each pair of trees has correlation $\rho$, the variance of the average is

$$
\operatorname{Var}\Big(\frac1B\sum_{b=1}^{B}T_b\Big) = \rho\sigma^2 + \frac{1 - \rho}{B}\sigma^2 .
$$

More trees kill the second term, but the first remains: to go further you must make the trees *less correlated*. A **random forest**
(Breiman, 2001) does this by letting each split consider only a random subset of `max_features` features (a common default is
$\sqrt{d}$ for classification). A dominant feature can then no longer be the root of every tree, and the trees explore different
structures. Adding trees never causes overfitting in the sense of the test error rising; it only stops helping.

A bootstrap sample of size $n$ leaves out each point with probability $(1 - 1/n)^n \approx e^{-1} \approx 0.37$. Each tree can therefore be
tested on the roughly 37% of points it never saw. Averaging, for each point, the predictions of the trees that did not train on it gives
the **out-of-bag** (**OOB**) error: a nearly free estimate of the test error without a separate validation set.

:::example A forest beats a tree
**Problem.** On a problem with 8 features, where the class depends on a product of two features, a sine of a third and a square of a
fourth (and four features are pure noise), compare one fully grown tree with bagging and a random forest. Check the OOB estimate against
a large test set.

**Plan.** Reuse the tree code; grow 100 trees on bootstrap samples, with all 8 features per split (bagging) or 3 (random forest). Sum
predicted probabilities; collect OOB predictions.

**Solution.**

```python run
import numpy as np

def best_split(X, y, K, features, min_leaf):
    n, best = len(y), (np.inf, None, None)
    total = np.bincount(y, minlength=K)
    for j in features:
        order = np.argsort(X[:, j], kind="stable"); xs, ys = X[order, j], y[order]
        left = np.cumsum(np.eye(K)[ys], axis=0)[:-1]; right = total - left
        nl = np.arange(1, n); nr = n - nl
        score = (nl * (1 - (left ** 2).sum(1) / nl ** 2) + nr * (1 - (right ** 2).sum(1) / nr ** 2)) / n
        ok = (xs[1:] > xs[:-1]) & (nl >= min_leaf) & (nr >= min_leaf)
        if ok.any():
            i = np.flatnonzero(ok)[np.argmin(score[ok])]
            if score[i] < best[0]:
                best = (score[i], j, (xs[i] + xs[i + 1]) / 2)
    return best

def grow(X, y, K, max_features=None, rng=None, min_leaf=1):
    counts = np.bincount(y, minlength=K)
    if counts.max() == len(y) or len(y) < 2 * min_leaf:
        return {"probs": counts / len(y)}
    feats = range(X.shape[1]) if max_features is None else rng.choice(X.shape[1], max_features, replace=False)
    _, j, thr = best_split(X, y, K, feats, min_leaf)
    if j is None:
        return {"probs": counts / len(y)}
    m = X[:, j] <= thr
    return {"feature": j, "thr": thr, "left": grow(X[m], y[m], K, max_features, rng, min_leaf),
            "right": grow(X[~m], y[~m], K, max_features, rng, min_leaf)}

def predict_proba(node, X):
    out = []
    for x in X:
        nd = node
        while "probs" not in nd:
            nd = nd["left"] if x[nd["feature"]] <= nd["thr"] else nd["right"]
        out.append(nd["probs"])
    return np.array(out)

rng = np.random.default_rng(1)
def make(n):
    X = rng.normal(size=(n, 8))
    s = X[:, 0] * X[:, 1] + np.sin(2 * X[:, 2]) + 0.5 * X[:, 3] ** 2 - 0.5 + 0.3 * rng.normal(size=n)
    return X, (s > 0).astype(int)
X, y = make(400)
Xt, yt = make(2000)
n = len(y)

single = grow(X, y, 2)
print("single deep tree: test accuracy %.3f" % np.mean(predict_proba(single, Xt).argmax(1) == yt))
for name, mf in [("bagging (8 features per split)", None), ("random forest (3 per split)", 3)]:
    P_test, P_oob = np.zeros((len(yt), 2)), np.zeros((n, 2))
    for b in range(100):
        idx = rng.integers(0, n, n)                       # bootstrap sample
        oob = np.setdiff1d(np.arange(n), idx)             # points this tree never saw
        tree = grow(X[idx], y[idx], 2, max_features=mf, rng=rng)
        P_test += predict_proba(tree, Xt)
        P_oob[oob] += predict_proba(tree, X[oob])
    print(f"{name}: test accuracy {np.mean(P_test.argmax(1) == yt):.3f}, "
          f"OOB estimate {np.mean(P_oob.argmax(1) == y):.3f}")
```

1. `rng.integers(0, n, n)` draws a bootstrap sample; `np.setdiff1d` finds the points it missed.
2. Each tree is grown fully (low bias, high variance); the ensemble averages the trees' class probabilities.
3. The OOB vote for point $i$ uses only trees whose bootstrap sample excluded $i$.

**Check.** A single tree reaches roughly 73% test accuracy; both ensembles reach about 80%, a large gain from averaging alone. The OOB
estimates are within a point or so of the test accuracies, computed without touching the test set. Feature subsampling adds a
further couple of points over plain bagging here; it matters most when a few strong, correlated features would otherwise dominate
every tree. (With 100 trees and 2,000 test points, differences of a point or two are near the noise level; lesson 8 shows how to
test them.)
:::

Forests also give a rough **feature importance**: the total impurity decrease contributed by splits on each feature, averaged over
the trees. A more reliable version, **permutation importance**, shuffles one feature's column in held-out data and measures how much
the accuracy drops.

## Boosting: trees that fix each other's mistakes

Bagging trains its trees independently and in parallel to cut variance. **Boosting** trains them *one after another*, each new model
focusing on what the ensemble so far gets wrong, starting from very simple, high-bias models such as **decision stumps** (trees with one
split). It reduces bias first, and variance as a side effect.

**AdaBoost** (Freund and Schapire, 1997), for labels $y \in \{-1, +1\}$, keeps a weight $w_i$ on each training point, initially $1/n$:

1. Fit a stump $h_m$ that minimises the **weighted** error $\varepsilon_m = \sum_i w_i[h_m(\mathbf{x}_i) \ne y_i]$.
2. Give it the vote $\alpha_m = \tfrac12\log\frac{1 - \varepsilon_m}{\varepsilon_m}$: large when $\varepsilon_m$ is small, zero at $\varepsilon_m = \tfrac12$.
3. Reweight: $w_i \leftarrow w_i\exp(-\alpha_my_ih_m(\mathbf{x}_i))$, then normalise. Misclassified points gain weight, so the next stump
   concentrates on them.
4. The final classifier is $\operatorname{sign}\big(\sum_m\alpha_mh_m(\mathbf{x})\big)$.

AdaBoost turns out to be greedy minimisation of the **exponential loss** $\sum_i e^{-y_iF(\mathbf{x}_i)}$, one stump at a time. That
observation (Friedman, Hastie and Tibshirani, 2000) leads to the general method used today.

**Gradient boosting** (Jerome Friedman, 2001) views the ensemble $F(\mathbf{x}) = F_0 + \sum_m\nu f_m(\mathbf{x})$ as one big function and does
**gradient descent in function space**. For a loss $\sum_i\ell(y_i, F(\mathbf{x}_i))$, the steepest-descent direction at the training points is
the vector of **pseudo-residuals**

$$
r_i = -\frac{\partial\ell(y_i, F)}{\partial F}\Big|_{F = F(\mathbf{x}_i)} .
$$

We cannot step in that direction directly (it is defined only at the training points), so we fit a small regression tree $f_m$ to the
$r_i$, which generalises the step to new points, and update $F \leftarrow F + \nu f_m$. For squared loss $\tfrac12(y - F)^2$ the
pseudo-residuals are the ordinary residuals $y_i - F(\mathbf{x}_i)$: each tree fits what the previous trees left unexplained. The
**learning rate** (or **shrinkage**) $\nu$, typically 0.01 to 0.1, makes each step small. Smaller steps need more trees but generalise
better; the number of trees is then chosen by validation or early stopping. Other losses only change the pseudo-residuals: $y_i - p_i$
for the log loss of classification (lesson 3's gradient again), $\operatorname{sign}(y_i - F_i)$ for absolute error.

:::example Gradient boosting with small regression trees
**Problem.** Predict a continuous target from 8 features (the same product, sine and square structure as before, now as a number). Compare
a single deep regression tree with gradient boosting of depth-3 trees, using learning rates 1.0 and 0.1.

**Plan.** Write a regression tree whose splits minimise the sum of squared errors (cumulative sums of $r$ and $r^2$ give every threshold's
error at once), then run the boosting loop on the residuals and track training and test error.

**Solution.**

```python run
import numpy as np

def best_split_reg(X, r, min_leaf):
    n, best = len(r), (np.inf, None, None)
    tot, tot2 = r.sum(), (r ** 2).sum()
    for j in range(X.shape[1]):
        order = np.argsort(X[:, j], kind="stable"); xs, rs = X[order, j], r[order]
        cs, cs2 = np.cumsum(rs)[:-1], np.cumsum(rs ** 2)[:-1]
        nl = np.arange(1, n); nr = n - nl
        sse = (cs2 - cs ** 2 / nl) + ((tot2 - cs2) - (tot - cs) ** 2 / nr)   # SSE left + SSE right
        ok = (xs[1:] > xs[:-1]) & (nl >= min_leaf) & (nr >= min_leaf)
        if ok.any():
            i = np.flatnonzero(ok)[np.argmin(sse[ok])]
            if sse[i] < best[0]:
                best = (sse[i], j, (xs[i] + xs[i + 1]) / 2)
    return best

def grow_reg(X, r, depth, min_leaf=5):
    if depth == 0 or len(r) < 2 * min_leaf:
        return {"value": r.mean()}
    _, j, t = best_split_reg(X, r, min_leaf)
    if j is None:
        return {"value": r.mean()}
    m = X[:, j] <= t
    return {"feature": j, "thr": t, "left": grow_reg(X[m], r[m], depth - 1, min_leaf),
            "right": grow_reg(X[~m], r[~m], depth - 1, min_leaf)}

def predict_reg(node, X):
    out = np.empty(len(X))
    for i, x in enumerate(X):
        nd = node
        while "value" not in nd:
            nd = nd["left"] if x[nd["feature"]] <= nd["thr"] else nd["right"]
        out[i] = nd["value"]
    return out

rng = np.random.default_rng(2)
def make(n):
    X = rng.normal(size=(n, 8))
    return X, X[:, 0] * X[:, 1] + np.sin(2 * X[:, 2]) + 0.5 * X[:, 3] ** 2 + 0.3 * rng.normal(size=n)
X, y = make(500)
Xt, yt = make(2000)
print("variance of the test target: %.3f (the MSE of predicting the mean)" % yt.var())
deep = grow_reg(X, y, depth=20, min_leaf=1)
print("single deep tree: test MSE %.3f" % np.mean((predict_reg(deep, Xt) - yt) ** 2))

for nu in [1.0, 0.1]:
    F, Ft = np.full(len(y), y.mean()), np.full(len(yt), y.mean())     # F_0 = mean
    for m in range(1, 301):
        tree = grow_reg(X, y - F, depth=3)                             # fit the residuals
        F += nu * predict_reg(tree, X)
        Ft += nu * predict_reg(tree, Xt)
        if m in (1, 10, 50, 100, 300):
            print(f"nu = {nu}: {m:3d} trees, train MSE {np.mean((y - F) ** 2):.3f}, test MSE {np.mean((yt - Ft) ** 2):.3f}")
```

1. The cumulative sums give, for every threshold, $\sum r^2 - (\sum r)^2/n$ on each side: the squared error around each side's mean.
2. Each boosting round fits a depth-3 tree to the current residuals and adds a shrunken copy to the ensemble.
3. Training and test errors are tracked for both learning rates.

**Check.** A single deep tree is only a little better than predicting the mean. With $\nu = 1$, boosting drives the training error to zero
within about 100 trees while the test error stalls: it overfits quickly. With $\nu = 0.1$, progress per tree is slower, but after
300 trees the test error is clearly lower than anything $\nu = 1$ achieved, and still falling. Shrinkage is the single most important
setting in gradient boosting.
:::

Industrial implementations, **XGBoost**, **LightGBM** and **CatBoost**, add second-order (Newton) steps, regularisation of leaf values,
row and column subsampling, histogram-based split finding for speed, and native handling of missing values and categories. The idea
is the one you just ran.

## Choosing a method for tabular data

| | Linear / logistic | Kernel SVM | Random forest | Gradient boosting |
|---|---|---|---|---|
| Needs feature scaling | yes (for GD and penalties) | yes | no | no |
| Nonlinearity and interactions | only hand-made features | via the kernel | automatic | automatic |
| Main hyperparameters | $\lambda$ | $C$, $\gamma$ | trees, `max_features` | trees, $\nu$, depth |
| Sensitivity to tuning | low | high | low | medium |
| Scales to millions of rows | yes | no ($O(n^2)$) | yes | yes |
| Interpretability | high (weights) | low | medium (importances) | medium |
| Extrapolates beyond the data | linearly | depends on kernel | no (constant outside) | no |

A sensible order for a new tabular problem: a baseline, a regularised linear model, a random forest (strong with almost no tuning), then
gradient boosting with careful tuning. Trees predict a constant beyond the range of the training data, so for trends that must
continue (prices next year) a linear component is essential.

:::warning Common mistakes
1. **Trusting a single deep tree.** It fits noise and changes completely with small data changes. Limit its depth, prune it, or use an
   ensemble.
2. **Reading a tree's structure as truth.** The top split is one choice among nearly equal ones; a different sample can produce a
   different-looking tree with the same accuracy.
3. **Boosting without a validation curve.** Unlike forests, boosting *does* overfit as trees are added, especially with a large learning
   rate. Choose the number of trees by validation or early stopping.
4. **Using impurity-based importance uncritically.** It favours features with many distinct values (an ID column looks important).
   Prefer permutation importance on held-out data.
5. **Expecting extrapolation.** A forest trained on house prices up to 1 million cannot predict 2 million.
6. **Forgetting that bootstrap duplicates are fine.** A bootstrap sample *should* contain repeats; drawing without replacement is a
   different method (subsampling).
:::

:::quiz Quick check
- q: "A node holds 8 points of class A and 2 of class B. What is its Gini impurity?"
  options: ["$0.2$", "$0.32$", "$0.68$", "$0.72$"]
  answer: B
  solution: |
    1. $p_A = 0.8$, $p_B = 0.2$.
    2. Gini $= 1 - (0.8^2 + 0.2^2) = 1 - (0.64 + 0.04) = 0.32$: **B**.
    3. A is the misclassification rate. C is $p_A^2 + p_B^2$, the probability that two random points *agree*. D is a slip with $1 - 0.8^2 + \dots$.
- q: "Why does a random forest consider only a random subset of features at each split?"
  options: ["To make each tree faster to grow, which is its only purpose", "To decorrelate the trees, so averaging reduces variance more", "To reduce the bias of each tree", "To avoid needing bootstrap samples"]
  answer: B
  solution: |
    1. The variance of an average of correlated trees is $\rho\sigma^2 + (1 - \rho)\sigma^2/B$; the $\rho\sigma^2$ term does not shrink with more trees.
    2. Restricting the features stops every tree from using the same dominant splits, lowering $\rho$: **B**.
    3. A is a side benefit, not the reason. C is backwards: restricting features slightly *raises* each tree's bias. D is wrong: forests use both bootstrapping and feature subsampling.
- q: "In gradient boosting with squared loss $\\tfrac12(y - F)^2$, what does the $m$-th tree fit?"
  options: ["The original labels $y_i$", "The residuals $y_i - F_{m-1}(\\mathbf{x}_i)$ of the current ensemble", "The weights of misclassified points", "Bootstrap samples of the labels"]
  answer: B
  solution: |
    1. The pseudo-residual is $-\partial\ell/\partial F = y_i - F_{m-1}(\mathbf{x}_i)$ for squared loss.
    2. So each tree fits what the ensemble has not yet explained: **B**.
    3. A describes the first tree only (after subtracting $F_0$). C describes AdaBoost's reweighting. D describes bagging.
- q: "Which statements about out-of-bag error are true? Select all that apply."
  type: multi
  options: ["Each training point is out of bag for roughly 37% of the trees", "It requires a separate validation set", "It estimates the test error of the ensemble without extra data", "It is computed from the trees' training-set predictions"]
  answer: [A, C]
  solution: |
    1. A point is missed by a bootstrap sample with probability $(1 - 1/n)^n \approx e^{-1} \approx 0.37$, so A is true.
    2. B is false: OOB uses the training data itself, which is its attraction.
    3. C is true: each point is predicted only by trees that never saw it.
    4. D is false: using predictions from trees that trained on the point would be optimistic, which is exactly what OOB avoids.
:::

## Exercises

:::exercise [easy] Impurity measures
Write `gini(y)` and `entropy(y)` (base 2) for an array of non-negative integer labels. Classes that do not appear contribute nothing; in
particular $0\log 0 = 0$.

```python starter
import numpy as np

def gini(y):
    pass

def entropy(y):
    pass
```

```python tests
import numpy as np
assert np.isclose(gini(np.array([1, 1, 1])), 0.0) and np.isclose(entropy(np.array([1, 1, 1])), 0.0), "pure node"
assert np.isclose(gini(np.array([0, 1, 0, 1])), 0.5) and np.isclose(entropy(np.array([0, 1, 0, 1])), 1.0)
assert np.isclose(gini(np.array([0, 0, 0, 0, 0, 0, 0, 0, 1, 1])), 0.32)
assert np.isclose(entropy(np.array([0, 1, 2, 3])), 2.0), "four equally likely classes: 2 bits"
assert np.isclose(entropy(np.array([2, 2, 5])), entropy(np.array([0, 0, 1]))), "label values do not matter, only proportions"
```

:::solution
```python
import numpy as np

def gini(y):
    p = np.bincount(y) / len(y)
    return 1.0 - np.sum(p ** 2)

def entropy(y):
    p = np.bincount(y) / len(y)
    p = p[p > 0]
    return float(-np.sum(p * np.log2(p)))
```
`np.bincount` counts every label from 0 up to the largest, so unused labels produce zero proportions. Gini handles them naturally
($0^2 = 0$); entropy must drop them before taking logs, implementing the convention $0\log 0 = 0$ (the limit of $p\log p$ as $p \to 0$).
:::
:::

:::exercise [easy] Bootstrap and out-of-bag
Write `bootstrap(n, rng)` returning `(idx, oob)`: `idx` is `rng.integers(0, n, n)` and `oob` is the sorted array of indices in
`range(n)` that do not appear in `idx`. Then check by simulation that the OOB fraction is close to $e^{-1}$.

```python starter
import numpy as np

def bootstrap(n, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
idx, oob = bootstrap(10, rng)
assert len(idx) == 10 and idx.min() >= 0 and idx.max() < 10
assert set(oob.tolist()) == set(range(10)) - set(idx.tolist()), "oob = indices never drawn"
assert np.all(np.diff(oob) > 0), "oob sorted, no repeats"
fr = np.mean([len(bootstrap(1000, rng)[1]) / 1000 for _ in range(200)])
assert abs(fr - np.exp(-1)) < 0.01, f"OOB fraction {fr:.3f} should be near 0.368"
```

:::solution
```python
import numpy as np

def bootstrap(n, rng):
    idx = rng.integers(0, n, n)
    oob = np.setdiff1d(np.arange(n), idx)
    return idx, oob
```
Each of the $n$ draws misses a given point with probability $1 - 1/n$, so all $n$ draws miss it with probability
$(1 - 1/n)^n$, which tends to $e^{-1} \approx 0.368$. So about 63% of the distinct points are in each bootstrap sample, some of them
several times. `np.setdiff1d` returns the sorted set difference.
:::
:::

:::exercise [medium] The best threshold on one feature
Write `best_threshold(x, y)` for a single numeric feature `x` and integer labels `y`. Consider every threshold halfway between two
consecutive **distinct** sorted values of `x`, compute the weighted Gini impurity of the split `x <= t` / `x > t`, and return
`(t, impurity)` for the best one (the smallest `t` on ties). If all values of `x` are equal, return `(None, gini(y))`. A simple loop over
candidate thresholds is fine.

```python starter
import numpy as np

def best_threshold(x, y):
    pass
```

```python tests
import numpy as np
x = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0]); y = np.array([0, 0, 0, 1, 1, 1])
t, imp = best_threshold(x, y)
assert np.isclose(t, 3.5) and np.isclose(imp, 0.0), "a perfect split between 3 and 4"
t, imp = best_threshold(np.array([3.0, 1.0, 2.0, 2.0, 5.0]), np.array([1, 0, 0, 1, 1]))
# candidates 1.5, 2.5, 4: weighted Gini 0.8*0.375 = 0.3, 0.6*(4/9) = 0.267, 0.8*0.5 = 0.4
assert np.isclose(t, 2.5) and np.isclose(imp, 0.6 * 4 / 9), f"expected (2.5, 0.267), got ({t}, {imp})"
assert best_threshold(np.array([2.0, 2.0, 2.0]), np.array([0, 1, 1]))[0] is None, "no split possible"
t, imp = best_threshold(np.array([1.0, 2.0, 3.0, 4.0]), np.array([0, 1, 0, 1]))
assert np.isclose(t, 1.5), "ties go to the smallest threshold (1.5 and 3.5 both give 1/3)"
```

:::hint
Sort the distinct values with `np.unique(x)` (already sorted); the candidates are `(u[:-1] + u[1:]) / 2`. For each, split `y` with the
mask `x <= t` and compute $\frac{n_L}{n}G_L + \frac{n_R}{n}G_R$. Keep the first strictly better one.
:::

:::solution
```python
import numpy as np

def _gini(y):
    p = np.bincount(y) / len(y)
    return 1.0 - np.sum(p ** 2)

def best_threshold(x, y):
    u = np.unique(x)
    if len(u) == 1:
        return None, _gini(y)
    best_t, best_imp = None, np.inf
    for t in (u[:-1] + u[1:]) / 2:
        m = x <= t
        imp = m.mean() * _gini(y[m]) + (1 - m.mean()) * _gini(y[~m])
        if imp < best_imp - 1e-12:
            best_t, best_imp = t, imp
    return best_t, best_imp
```
Thresholds only matter *between* distinct values: any $t$ in the same gap gives the same split, and the midpoint is a conventional,
symmetric choice. Duplicated $x$ values can never be separated, which is why the candidates come from `np.unique`. The lesson's
`best_split` does the same search in $O(n\log n)$ with cumulative counts instead of this $O(n^2)$ loop.
:::
:::

:::exercise [medium] A regression stump
Write `fit_stump(x, r)` for a one-dimensional feature `x` and real targets `r`. Return `(t, left_value, right_value)` minimising the sum
of squared errors when predicting `left_value` (the mean of `r` where `x <= t`) and `right_value` (the mean where `x > t`), with `t` a
midpoint between consecutive distinct values (smallest `t` on ties). Also write `predict_stump(stump, x)`. Assume `x` has at least two
distinct values.

```python starter
import numpy as np

def fit_stump(x, r):
    pass

def predict_stump(stump, x):
    pass
```

```python tests
import numpy as np
x = np.array([0.0, 1.0, 2.0, 3.0]); r = np.array([1.0, 1.0, 5.0, 5.0])
s = fit_stump(x, r)
assert np.isclose(s[0], 1.5) and np.isclose(s[1], 1.0) and np.isclose(s[2], 5.0)
assert np.allclose(predict_stump(s, np.array([-10.0, 1.5, 1.6, 99.0])), [1, 1, 5, 5]), "x <= t goes left"
rng = np.random.default_rng(0)
x = rng.uniform(0, 1, 200); r = np.where(x > 0.7, 3.0, -1.0) + 0.1 * rng.normal(size=200)
t, a, b = fit_stump(x, r)
assert abs(t - 0.7) < 0.02 and abs(a + 1) < 0.05 and abs(b - 3) < 0.05, "should find the jump at 0.7"
sse = lambda s: np.sum((predict_stump(s, x) - r) ** 2)
for tt in np.unique(x)[::17][1:]:
    m = x <= tt
    assert sse((t, a, b)) <= np.sum((r[m] - r[m].mean()) ** 2) + np.sum((r[~m] - r[~m].mean()) ** 2) + 1e-9
```

:::hint
Same loop as the previous exercise, with the impurity replaced by `np.sum((r[m] - r[m].mean())**2) + np.sum((r[~m] - r[~m].mean())**2)`.
:::

:::solution
```python
import numpy as np

def fit_stump(x, r):
    u = np.unique(x)
    best = (np.inf, None, None, None)
    for t in (u[:-1] + u[1:]) / 2:
        m = x <= t
        a, b = r[m].mean(), r[~m].mean()
        sse = np.sum((r[m] - a) ** 2) + np.sum((r[~m] - b) ** 2)
        if sse < best[0] - 1e-12:
            best = (sse, t, a, b)
    return best[1], best[2], best[3]

def predict_stump(stump, x):
    t, a, b = stump
    return np.where(x <= t, a, b)
```
Each leaf predicts the mean of its targets, the constant that minimises squared error (lesson 1). A stump is the building block of the
boosting exercise that follows and of AdaBoost: very high bias on its own, but a sum of many stumps can approximate any function of one
variable as a staircase.
:::
:::

:::exercise [hard] AdaBoost with stumps
Write `adaboost(X, y, M)` for labels in $\{-1, +1\}$ and a feature matrix `X`. In each of `M` rounds, find the stump
$h(\mathbf{x}) = s$ if $x_j \le t$ else $-s$ (over all features $j$, midpoint thresholds $t$ and polarities $s \in \{+1, -1\}$) with the
smallest **weighted** error; compute $\alpha = \tfrac12\log\frac{1 - \varepsilon}{\varepsilon}$ (clip $\varepsilon$ to $[10^{-10}, 1 - 10^{-10}]$);
update and normalise the weights. Return the list of `(alpha, j, t, s)`. Also write `adaboost_predict(model, X)`.

```python starter
import numpy as np

def adaboost(X, y, M):
    pass

def adaboost_predict(model, X):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
X = rng.uniform(-1, 1, size=(200, 2))
y = np.where(X[:, 0] ** 2 + X[:, 1] ** 2 < 0.5, 1.0, -1.0)     # a disc: no single stump can do it
model = adaboost(X, y, 60)
assert len(model) == 60
a1, j1, t1, s1 = model[0]
h1 = np.where(X[:, j1] <= t1, s1, -s1)
e1 = np.mean(h1 != y)
assert np.isclose(a1, 0.5 * np.log((1 - e1) / e1)), "first alpha from the first stump's error under uniform weights"
best = min(np.mean(np.where(X[:, j] <= t, s, -s) != y) for j in range(2)
           for t in np.unique(X[:, j]) for s in (1, -1))
assert e1 <= best + 1e-12, "the first stump should be the best stump"
acc = np.mean(adaboost_predict(model, X) == y)
assert acc > 0.95, f"boosted stumps should fit the disc well, training accuracy {acc:.3f}"
assert acc > 1 - best + 0.2, "far better than any single stump"
```

:::hint
For the weak learner, loop over features and over midpoints of sorted unique values; for each threshold the weighted error of polarity
$+1$ is `w[(x <= t) & (y == -1)].sum() + w[(x > t) & (y == 1)].sum()`, and the error of polarity $-1$ is one minus that. The weight update is
`w *= np.exp(-alpha * y * h)` followed by `w /= w.sum()`.
:::

:::solution
```python
import numpy as np

def _stump_predict(X, j, t, s):
    return np.where(X[:, j] <= t, s, -s)

def adaboost(X, y, M):
    n, d = X.shape
    w = np.full(n, 1.0 / n)
    model = []
    for _ in range(M):
        best = (np.inf, None, None, None)
        for j in range(d):
            u = np.unique(X[:, j])
            for t in (u[:-1] + u[1:]) / 2:
                left = X[:, j] <= t
                err_pos = w[left & (y == -1)].sum() + w[~left & (y == 1)].sum()
                for s, err in ((1.0, err_pos), (-1.0, 1.0 - err_pos)):
                    if err < best[0] - 1e-15:
                        best = (err, j, t, s)
        eps, j, t, s = best
        eps = np.clip(eps, 1e-10, 1 - 1e-10)
        alpha = 0.5 * np.log((1 - eps) / eps)
        h = _stump_predict(X, j, t, s)
        w = w * np.exp(-alpha * y * h)
        w = w / w.sum()
        model.append((alpha, j, t, s))
    return model

def adaboost_predict(model, X):
    F = sum(alpha * _stump_predict(X, j, t, s) for alpha, j, t, s in model)
    return np.where(F >= 0, 1.0, -1.0)
```
A disc cannot be cut out by one axis-aligned split, but a weighted vote of many stumps builds a staircase approximation of its boundary.
After each round the misclassified points carry more weight, so the next stump is chosen to fix them. A useful fact: right after the
update, the stump just added has weighted error exactly $\tfrac12$ under the new weights, so AdaBoost never picks the same stump twice in a
row.
:::
:::

:::exercise [hard] Gradient boosting with absolute loss
Squared-loss boosting chases outliers. With the **absolute loss** $|y - F|$, the pseudo-residuals are $\operatorname{sign}(y_i - F_i)$, and the
best constant in a leaf is the **median** of the current residuals there. Write `l1_boost(x, y, rounds, nu)` for a 1-D feature: start with
$F_0 = \operatorname{median}(y)$; in each round compute $r = y - F$, fit a regression stump (as in the medium exercise) to $\operatorname{sign}(r)$ to
choose the threshold $t$, set each leaf's value to the median of $r$ in that leaf, and add $\nu$ times the stump. Return
`(F0, stumps)` where each stump is `(t, left_value, right_value)` with the median values (unscaled). Also write `l1_boost_predict(model, x, nu)`.

```python starter
import numpy as np

def l1_boost(x, y, rounds, nu):
    pass

def l1_boost_predict(model, x, nu):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(6)
x = np.sort(rng.uniform(0, 1, 300)); f = np.sin(2 * np.pi * x)
y = f + 0.1 * rng.normal(size=300)
bad = rng.choice(300, 30, replace=False); y[bad] += 8.0            # 10% gross outliers, all upward
model = l1_boost(x, y, 200, 0.2)
F0, stumps = model
assert np.isclose(F0, np.median(y)) and len(stumps) == 200
pred = l1_boost_predict(model, x, 0.2)
good = np.setdiff1d(np.arange(300), bad)
mae = np.mean(np.abs(pred[good] - f[good]))
assert mae < 0.15, f"L1 boosting should ignore the outliers: error vs truth {mae:.3f}"
F = np.full(300, y.mean())
for _ in range(200):
    r = y - F; u = np.unique(x); best = None
    for t in (u[:-1] + u[1:]) / 2:
        m = x <= t; s = np.sum((r[m] - r[m].mean()) ** 2) + np.sum((r[~m] - r[~m].mean()) ** 2)
        if best is None or s < best[0]: best = (s, t, r[m].mean(), r[~m].mean())
    F += 0.2 * np.where(x <= best[1], best[2], best[3])
assert np.mean(np.abs(F[good] - f[good])) > mae + 0.3, "squared-loss boosting is dragged up by the outliers"
```

:::hint
Reuse your `fit_stump` from the medium exercise to choose $t$ from $\operatorname{sign}(r)$, then overwrite its leaf values with
`np.median(r[x <= t])` and `np.median(r[x > t])`. The prediction is $F_0 + \nu\sum_m(\text{stump}_m(x))$.
:::

:::solution
```python
import numpy as np

def _threshold_for(x, g):
    u = np.unique(x)
    best_t, best_sse = None, np.inf
    for t in (u[:-1] + u[1:]) / 2:
        m = x <= t
        sse = np.sum((g[m] - g[m].mean()) ** 2) + np.sum((g[~m] - g[~m].mean()) ** 2)
        if sse < best_sse - 1e-12:
            best_t, best_sse = t, sse
    return best_t

def l1_boost(x, y, rounds, nu):
    F0 = np.median(y)
    F = np.full(len(y), F0)
    stumps = []
    for _ in range(rounds):
        r = y - F
        t = _threshold_for(x, np.sign(r))
        m = x <= t
        a, b = np.median(r[m]), np.median(r[~m])
        stumps.append((t, a, b))
        F = F + nu * np.where(m, a, b)
    return F0, stumps

def l1_boost_predict(model, x, nu):
    F0, stumps = model
    F = np.full(len(x), F0, dtype=float)
    for t, a, b in stumps:
        F += nu * np.where(x <= t, a, b)
    return F
```
The signs of the residuals carry no information about *how* wrong a point is, so a residual of 8 pulls exactly as hard as a residual of 0.1,
and leaf medians ignore extreme values. The squared-loss version, checked in the last test, is pulled upwards by the outliers. This
pattern, "choose the split with the gradient, then set leaf values by a line search for the actual loss", is how Friedman's gradient
boosting handles any loss.
:::
:::

:::summary
- A **decision tree** asks axis-aligned questions $x_j \le t$ and predicts a constant in each leaf; it needs no scaling and captures interactions.
- Trees are grown **greedily**, choosing at each node the split that most reduces **impurity** (Gini $1 - \sum p_k^2$, entropy, or variance for regression); depth limits and **pruning** control overfitting.
- A single deep tree has low bias and very high variance. **Bagging** averages trees grown on **bootstrap** samples; **random forests** also subsample features per split to decorrelate the trees. **Out-of-bag** error estimates test error for free.
- **Boosting** adds models sequentially: **AdaBoost** reweights misclassified points; **gradient boosting** fits each new tree to the **pseudo-residuals** (the negative gradient of the loss) with a small **learning rate**, and its number of trees must be chosen by validation.
- For tabular data, try a baseline, a regularised linear model, a random forest and gradient boosting; trees cannot extrapolate beyond the training range.
:::
