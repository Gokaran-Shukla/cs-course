---
title: "What is learning?"
minutes: 75
objectives:
  - "Describe supervised, unsupervised and reinforcement learning, and write a supervised problem in terms of features, labels, a hypothesis class and a loss"
  - "Define true risk and empirical risk, and explain why minimising training error is not the goal"
  - "Implement the k-nearest-neighbours classifier from scratch in NumPy"
  - "Measure generalisation honestly with a held-out test set and a simple baseline"
  - "Explain inductive bias, the no-free-lunch idea and the curse of dimensionality"
---

Try to write down the rules that decide whether an email is spam. "Contains the word *prize*"
catches some spam and also your colleague's note about the poster prize. "Has more than three
exclamation marks" catches your friends. After an afternoon you would have a hundred rules, each
with exceptions, and next month the spammers would change their wording. Now suppose instead that
you have a hundred thousand emails that people have already marked as spam or not spam. Could a
program *find* the rules itself, from those examples, and keep finding them as spam changes? That is
**machine learning**: writing programs whose behaviour comes from data rather than from rules a
person typed in. This lesson sets up the vocabulary, the mathematics and the honest habits that the
rest of the module builds on, and you will write your first learning algorithm in about ten lines.

## Learning from examples

A classic definition, due to Tom Mitchell, says a program **learns** from experience $E$ with
respect to a task $T$ and performance measure $P$ if its performance at $T$, measured by $P$,
improves with $E$. For the spam filter, $T$ is "label an email", $P$ is the fraction labelled
correctly and $E$ is the pile of labelled emails.

There are three broad kinds of learning, distinguished by what the experience looks like.

| Kind | What you are given | What you want | Example |
|---|---|---|---|
| **Supervised learning** | inputs paired with correct outputs | a rule mapping new inputs to outputs | spam or not; the price of a house |
| **Unsupervised learning** | inputs only | structure in the inputs: groups, directions, density | customer segments; compressing images |
| **Reinforcement learning** | actions and the rewards they earned | a policy that earns high reward | playing Go; controlling a robot arm |

Most of this module is supervised learning, with unsupervised learning in lesson 7.
Reinforcement learning has its own module later in the track.

In supervised learning each example is a pair $(\mathbf{x}_i, y_i)$. The vector
$\mathbf{x}_i \in \mathbb{R}^d$ holds the **features** (also called inputs, attributes or
covariates): word counts, the floor area, the number of bedrooms. The value $y_i$ is the **label**
or **target**. When $y$ is a number (a price) the task is **regression**; when $y$ is one of a few
categories (spam, not spam) the task is **classification**. A **training set** of $n$ examples is
stored as a **design matrix** $X \in \mathbb{R}^{n \times d}$, one example per row, and a label
vector $\mathbf{y} \in \mathbb{R}^n$, exactly the layout you used for least squares in math-221.

```python run
import numpy as np

# A tiny regression data set: floor area (m^2), bedrooms -> price (thousands)
X = np.array([[50, 1], [70, 2], [85, 2], [120, 3], [150, 4]], dtype=float)
y = np.array([110, 150, 172, 240, 300], dtype=float)
print("design matrix shape (n, d):", X.shape)
print("labels shape (n,):", y.shape)
print("example 3: features", X[2], "label", y[2])
```

## A learner is three choices

Every supervised method in this module is defined by three choices. Keep them separate in your head
and every new algorithm becomes easier to understand.

1. **A hypothesis class** $\mathcal{H}$: the set of functions $h: \mathbb{R}^d \to \mathcal{Y}$ the
   learner is allowed to pick from. Linear functions $h(\mathbf{x}) = \mathbf{w}^\top\mathbf{x} + b$
   are one class; decision trees of depth at most 5 are another. A single member $h$ is a
   **hypothesis** or **model**.
2. **A loss function** $\ell(\hat y, y)$ that measures how bad the prediction $\hat y = h(\mathbf{x})$
   is when the truth is $y$. For regression the **squared loss** $(\hat y - y)^2$ is the usual choice;
   for classification the **0-1 loss** is $1$ if $\hat y \ne y$ and $0$ otherwise.
3. **An optimiser**: a procedure that searches $\mathcal{H}$ for a hypothesis with small loss on the
   data, such as solving the normal equations or running gradient descent (math-223).

What do we actually want? We assume the examples are drawn **independently and identically
distributed** (**i.i.d.**) from some unknown distribution $\mathcal{D}$ over pairs $(\mathbf{x}, y)$,
and that future examples will come from the same $\mathcal{D}$. The quantity we care about is the
**true risk** (or **generalisation error**) of a hypothesis, its expected loss on a fresh example:

$$
R(h) = \mathbb{E}_{(\mathbf{x}, y) \sim \mathcal{D}}\big[\ell(h(\mathbf{x}), y)\big].
$$

We cannot compute $R(h)$, because $\mathcal{D}$ is unknown. What we *can* compute is the
**empirical risk**, the average loss on the training set:

$$
\hat R_n(h) = \frac{1}{n}\sum_{i=1}^{n} \ell\big(h(\mathbf{x}_i), y_i\big).
$$

**Empirical risk minimisation** (**ERM**) picks $\hat h = \arg\min_{h \in \mathcal{H}} \hat R_n(h)$.
For a *fixed* $h$, the law of large numbers (math-222) says $\hat R_n(h) \to R(h)$ as $n$ grows, so
the training average is a fair estimate. The catch, which drives half of this module, is that
$\hat h$ is *not* fixed: it was chosen *because* it does well on these particular $n$ points, so
$\hat R_n(\hat h)$ is biased downward. A learner can drive the training error to zero by
memorising, and still be useless on new data.

The loss decides what "best" means. Here is the simplest possible hypothesis class, the constant
predictors $h(\mathbf{x}) = c$, under two different losses.

```python run
import numpy as np

# Delivery times in minutes for one route; one very late delivery.
y = np.array([22, 25, 24, 27, 23, 26, 25, 95], dtype=float)

cs = np.linspace(15, 100, 8501)           # candidate constants, step 0.01
sq = [np.mean((c - y) ** 2) for c in cs]  # empirical risk, squared loss
ab = [np.mean(np.abs(c - y)) for c in cs] # empirical risk, absolute loss
print("best constant, squared loss :", round(cs[np.argmin(sq)], 2), "  mean   =", y.mean())
print("best constant, absolute loss:", round(cs[np.argmin(ab)], 2), "  median =", np.median(y))
```

:::example Why the mean, and why the median?
**Problem.** Show that among constant predictors, squared loss is minimised by the mean of the
labels and absolute loss by a median, and explain which one to prefer for the delivery data above.

**Plan.** Treat $\hat R_n(c)$ as a function of one variable and use calculus (math-223).

**Solution.**

1. Squared loss: $\hat R_n(c) = \frac1n\sum_i (c - y_i)^2$. Its derivative is
   $\frac{2}{n}\sum_i (c - y_i) = 2(c - \bar y)$, which is zero at $c = \bar y$. The second
   derivative is $2 > 0$, so this is the minimum.
2. Absolute loss: $\hat R_n(c) = \frac1n\sum_i |c - y_i|$. Away from the data points its derivative is
   $\frac1n\big(\#\{y_i < c\} - \#\{y_i > c\}\big)$: moving $c$ right by a little increases the
   distance to every point on its left and decreases it to every point on its right. This is negative
   while fewer than half the points are below $c$ and positive once more than half are, so the
   minimum is where half the points lie on each side: a median.
3. With eight points, any $c$ between the 4th and 5th smallest values (25 and 25) is a median, so
   $c = 25$.

**Check.** The code agrees: the squared-loss constant is $33.375$, pulled up by the single 95-minute
delivery, while the absolute-loss constant is $25$. If you want to promise customers a "typical"
delivery time, the median is the honest answer; if you are budgeting total driver hours, the mean is
the right one. The loss function is where you say what you care about.
:::

## Your first learner: k-nearest neighbours

The **k-nearest-neighbours** (**k-NN**) classifier is the most direct way to learn from examples:
to classify a new point, find the $k$ training points closest to it and take a majority vote of their
labels. For regression, average their targets instead. There is no training step beyond storing the
data, which is why k-NN is called a **lazy** or **instance-based** learner.

"Closest" needs a distance; we use the Euclidean distance
$\lVert\mathbf{x} - \mathbf{x}'\rVert = \sqrt{\sum_j (x_j - x'_j)^2}$. With NumPy broadcasting you can
compute all test-to-training distances at once: `Xte[:, None, :] - Xtr[None, :, :]` has shape
$(m, n, d)$, and summing squares over the last axis gives an $m \times n$ matrix of squared
distances. Squared distances are enough, because the square root does not change which points are
nearest.

To have something to learn, we need data. The `make_moons` function below draws two interleaving
half-moons with some noise: a standard toy problem that no straight line separates.

```python run
import numpy as np

def make_moons(n, noise, rng):
    """n points in two interleaving half-moons; labels 0 and 1."""
    lab = rng.integers(0, 2, n)
    t = rng.uniform(0, np.pi, n)
    x1 = np.where(lab == 0, np.cos(t), 1 - np.cos(t))
    x2 = np.where(lab == 0, np.sin(t), 0.5 - np.sin(t))
    X = np.column_stack([x1, x2]) + noise * rng.normal(size=(n, 2))
    return X, lab

def knn_predict(X_train, y_train, X_test, k):
    D = ((X_test[:, None, :] - X_train[None, :, :]) ** 2).sum(axis=2)  # (m, n)
    nearest = np.argsort(D, axis=1)[:, :k]                              # (m, k) indices
    votes = y_train[nearest]                                            # their labels
    return np.array([np.bincount(v).argmax() for v in votes])

rng = np.random.default_rng(0)
X, y = make_moons(400, 0.25, rng)
print("first three points:\n", X[:3].round(3), "labels", y[:3])
print("prediction at (0, 1) and (1, -0.5):",
      knn_predict(X, y, np.array([[0.0, 1.0], [1.0, -0.5]]), k=5))
```

The point $(0, 1)$ sits on top of the upper moon (label 0) and $(1, -0.5)$ at the bottom of the
lower moon (label 1), so the prediction `[0 1]` is right. `np.bincount(v)` counts how many neighbours
have each label and `argmax` picks the most common; on a tie it returns the smaller label, which is a
fine, deterministic rule. (For two classes, an odd $k$ avoids ties altogether.)

Here is what k-NN learns, drawn as the predicted class over a grid of points:

```python run
import numpy as np
import matplotlib.pyplot as plt

def make_moons(n, noise, rng):
    lab = rng.integers(0, 2, n)
    t = rng.uniform(0, np.pi, n)
    x1 = np.where(lab == 0, np.cos(t), 1 - np.cos(t))
    x2 = np.where(lab == 0, np.sin(t), 0.5 - np.sin(t))
    return np.column_stack([x1, x2]) + noise * rng.normal(size=(n, 2)), lab

def knn_predict(X_train, y_train, X_test, k):
    D = ((X_test[:, None, :] - X_train[None, :, :]) ** 2).sum(axis=2)
    votes = y_train[np.argsort(D, axis=1)[:, :k]]
    return np.array([np.bincount(v).argmax() for v in votes])

rng = np.random.default_rng(0)
X, y = make_moons(200, 0.25, rng)
g1, g2 = np.meshgrid(np.linspace(-1.5, 2.5, 120), np.linspace(-1.2, 1.7, 90))
G = np.column_stack([g1.ravel(), g2.ravel()])

fig, axes = plt.subplots(1, 2, figsize=(10, 4))
for ax, k in zip(axes, [1, 25]):
    Z = knn_predict(X, y, G, k).reshape(g1.shape)
    ax.contourf(g1, g2, Z, alpha=0.3, cmap="coolwarm")
    ax.scatter(X[:, 0], X[:, 1], c=y, cmap="coolwarm", s=12, edgecolor="k", linewidth=0.3)
    ax.set_title(f"k = {k}")
plt.tight_layout()
plt.show()
print("k = 1 follows every noisy point; k = 25 draws a smoother boundary.")
```

With $k = 1$ the boundary wraps around every individual point, including the noisy ones that wandered
into the other moon. With $k = 25$ it is smooth. Which is better? You cannot tell from the training
data alone, which is the subject of the next section.

## Training error lies: measuring generalisation

Ask k-NN with $k = 1$ to classify its own training points. Each point's nearest neighbour is itself,
so it gets every one right: training accuracy $100\%$. That number says nothing about new emails or
new houses. To estimate the true risk you need data the learner has **never seen**.

The standard remedy is a **train/test split**: shuffle the data, hold out a fraction (often 20 to
30%) as a **test set**, fit only on the rest (the **training set**), and report the error on the test
set. Because the test points played no part in choosing $\hat h$, the test error is an unbiased
estimate of $R(\hat h)$, just like $\hat R_n(h)$ for a fixed $h$.

```python run
import numpy as np

def make_moons(n, noise, rng):
    lab = rng.integers(0, 2, n)
    t = rng.uniform(0, np.pi, n)
    x1 = np.where(lab == 0, np.cos(t), 1 - np.cos(t))
    x2 = np.where(lab == 0, np.sin(t), 0.5 - np.sin(t))
    return np.column_stack([x1, x2]) + noise * rng.normal(size=(n, 2)), lab

def knn_predict(X_train, y_train, X_test, k):
    D = ((X_test[:, None, :] - X_train[None, :, :]) ** 2).sum(axis=2)
    votes = y_train[np.argsort(D, axis=1)[:, :k]]
    return np.array([np.bincount(v).argmax() for v in votes])

rng = np.random.default_rng(0)
X, y = make_moons(400, 0.25, rng)
perm = rng.permutation(len(y))
tr, te = perm[:300], perm[300:]

print("   k   train acc   test acc")
for k in [1, 3, 9, 31, 61, 151, 299]:
    a_tr = np.mean(knn_predict(X[tr], y[tr], X[tr], k) == y[tr])
    a_te = np.mean(knn_predict(X[tr], y[tr], X[te], k) == y[te])
    print(f"{k:4d}   {a_tr:9.3f}   {a_te:8.3f}")

majority = np.bincount(y[tr]).argmax()
print("majority-class baseline test acc:", np.mean(y[te] == majority))
```

Read the table from top to bottom. At $k = 1$ the training accuracy is perfect but the test accuracy
is lower: the model has **overfitted**, learning the noise in its training points. As $k$ grows the
training accuracy falls and the test accuracy first holds steady, then collapses when $k$ is so large
that every vote is dominated by whichever class is more common overall. That last regime is
**underfitting**: the model is too simple to capture the moons. Lesson 4 turns these two words into
precise mathematics (bias and variance).

The last line is a **baseline**: the accuracy of always predicting the most common training label. Any
model that does not clearly beat a trivial baseline has learnt nothing. Always compute one first.

:::important The test set is used once
If you look at the test accuracy for $k = 1, 3, 9, \dots$ and then report the best of them, you have
used the test set to *choose* the model, and the reported number is biased upward again, for exactly
the reason that $\hat R_n(\hat h)$ is. The honest procedure splits the data three ways: a **training
set** to fit, a **validation set** to choose settings like $k$ (these settings are called
**hyperparameters**, because the learner does not fit them itself), and a **test set** touched once,
at the very end. Lesson 4 replaces the single validation set with cross-validation, and lesson 8
returns to the many subtle ways test data can leak into training.
:::

:::example Choosing k honestly
**Problem.** Pick $k$ for the moons data and report an unbiased estimate of the chosen model's
accuracy.

**Plan.** Split 60/20/20 into train, validation and test. Choose $k$ by validation accuracy, refit on
train plus validation with that $k$, and evaluate once on the test set.

**Solution.**

```python run
import numpy as np

def make_moons(n, noise, rng):
    lab = rng.integers(0, 2, n)
    t = rng.uniform(0, np.pi, n)
    x1 = np.where(lab == 0, np.cos(t), 1 - np.cos(t))
    x2 = np.where(lab == 0, np.sin(t), 0.5 - np.sin(t))
    return np.column_stack([x1, x2]) + noise * rng.normal(size=(n, 2)), lab

def knn_predict(X_train, y_train, X_test, k):
    D = ((X_test[:, None, :] - X_train[None, :, :]) ** 2).sum(axis=2)
    votes = y_train[np.argsort(D, axis=1)[:, :k]]
    return np.array([np.bincount(v).argmax() for v in votes])

rng = np.random.default_rng(1)
X, y = make_moons(500, 0.3, rng)
perm = rng.permutation(len(y))
tr, va, te = perm[:300], perm[300:400], perm[400:]

ks = [1, 3, 5, 9, 15, 25, 41, 71]
val_acc = [np.mean(knn_predict(X[tr], y[tr], X[va], k) == y[va]) for k in ks]
for k, a in zip(ks, val_acc):
    print(f"k = {k:2d}: validation accuracy {a:.2f}")
best_k = ks[int(np.argmax(val_acc))]            # first (smallest) k among ties

trva = np.concatenate([tr, va])
test_acc = np.mean(knn_predict(X[trva], y[trva], X[te], best_k) == y[te])
print("chosen k:", best_k, " test accuracy:", test_acc)
```

1. The validation accuracies are computed on points the model was not fitted to, so they compare the
   values of $k$ fairly with one another.
2. The largest validation accuracy picks `best_k`. `np.argmax` returns the first maximum, so ties go
   to the smaller $k$.
3. Refitting on train plus validation uses all the non-test data for the final model; for k-NN
   "refitting" just means storing more points.
4. The test accuracy is computed exactly once, after every choice has been made.

**Check.** The chosen $k$ is moderate, neither 1 nor the largest value, and the test accuracy is close
to the best validation accuracy. If the test accuracy had been far below the validation accuracy, that
would be a sign of having chosen among too many options on too little validation data.
:::

## Inductive bias, no free lunch and the curse of dimensionality

Why should *any* learner work? The training set tells you the labels at $n$ points; on every other
input, the data alone say nothing. A learner must assume something about the points it has not
seen. That assumption is its **inductive bias**. k-NN assumes that nearby points have similar labels
(**smoothness**). A linear model assumes the label changes at a constant rate along each feature. A
decision tree assumes the answer depends on a few threshold tests.

The **no-free-lunch theorem** (David Wolpert, 1996) makes this precise: averaged over *all* possible
labelling rules, every learner has the same expected error on unseen points. No learner beats
another everywhere. A learner does well when its inductive bias matches the problem, which is why
this module teaches several families rather than one winner, and why lesson 8 insists on comparing
them honestly on *your* data.

k-NN's bias also shows a famous weakness. In high dimensions, "nearby" stops meaning much: for
random points, the nearest and the farthest neighbours end up at almost the same distance. This is
one face of the **curse of dimensionality**.

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 1000
print("   d   nearest/farthest distance ratio")
for d in [1, 2, 10, 100, 1000]:
    P = rng.random((n, d))           # n points uniform in the unit cube
    q = rng.random(d)                # a query point
    dist = np.sqrt(((P - q) ** 2).sum(axis=1))
    print(f"{d:4d}   {dist.min() / dist.max():.3f}")
```

In one dimension the nearest point is essentially on top of the query, while in 1,000 dimensions it is
almost as far away as the farthest one. A vote among "nearest" neighbours is then close to a vote
among random points. Real data are usually kinder than uniform noise, because they lie near a
low-dimensional surface inside the big space (the idea behind PCA in lesson 7), but the warning
stands: more features are not automatically better, and features measured in different units need
**scaling** first, or the feature with the largest numbers dominates every distance.

## The machine-learning workflow

Putting the pieces together gives a workflow you will use in every lesson and in the project.

1. **Frame the task.** What is $\mathbf{x}$, what is $y$, and what loss reflects what you care about?
2. **Split the data** into training, validation and test sets (or training and test, with
   cross-validation on the training part) *before* looking closely at it.
3. **Compute a baseline**: the majority class, the mean label, or a one-line rule.
4. **Fit candidate models** on the training data, choosing hyperparameters on validation data.
5. **Evaluate once** on the test set and report that number, with its uncertainty (lesson 8).

:::warning Common mistakes
1. **Reporting training accuracy as if it were performance.** A 1-NN classifier, or any model with
   enough freedom, scores perfectly on its own training data. Only held-out data estimate the true risk.
2. **Choosing with the test set.** Trying ten settings and reporting the best test score inflates it.
   Choose on validation data; test once.
3. **Splitting without shuffling.** Files are often sorted by date, by class or by source. Taking the
   last 20% as the test set may give a test set of a single class. Shuffle with a seeded generator, or
   split by time on purpose when the task is forecasting.
4. **Forgetting the baseline.** "95% accuracy" sounds impressive until you learn that 95% of the emails
   are not spam.
5. **Distances on unscaled features.** Floor area in square metres (values in the hundreds) will swamp
   the number of bedrooms (values below ten) in a Euclidean distance. Standardise each feature to mean
   0 and standard deviation 1, using statistics computed on the training set only.
:::

:::quiz Quick check
- q: "A model has 0% training error and 30% test error. What is the most likely diagnosis?"
  options: ["Underfitting: the model is too simple", "Overfitting: the model memorised its training data", "The test set is too large", "The loss function is wrong"]
  answer: B
  solution: |
    1. Zero training error with much higher test error means the model fits its own data perfectly but does not carry that fit to new points.
    2. That gap is the signature of **overfitting**: **B**.
    3. A is wrong: an underfitting model has *high* training error too.
    4. C is wrong: a larger test set only makes the estimate of the true error more precise. D is not suggested by these numbers.
- q: "Which loss makes the best constant predictor equal to the median of the labels?"
  options: ["Squared loss $(c - y)^2$", "Absolute loss $|c - y|$", "0-1 loss", "Cubed loss $(c - y)^3$"]
  answer: B
  solution: |
    1. The derivative of the mean absolute loss counts points below minus points above $c$, which is zero when half lie on each side: the median. So **B**.
    2. A gives the mean.
    3. C (0-1 loss) gives the most common value, the mode.
    4. D is not a sensible loss at all: it is negative for $c < y$, so it rewards predicting very low values without limit.
- q: "Which statements about the empirical risk $\\hat R_n(\\hat h)$ of the hypothesis chosen by ERM are true? Select all that apply."
  type: multi
  options: ["It is usually lower than the true risk $R(\\hat h)$", "It is an unbiased estimate of $R(\\hat h)$ because of the law of large numbers", "For a hypothesis fixed before seeing the data, the training average is an unbiased estimate of its true risk", "It can be zero even when $R(\\hat h)$ is large"]
  answer: [A, C, D]
  solution: |
    1. $\hat h$ was chosen *because* its training error is small, so its training error is biased downward: A is true.
    2. B is false for the same reason: the law of large numbers applies to a hypothesis fixed in advance, not to one selected using the same data.
    3. C is true: for a fixed $h$, each term $\ell(h(\mathbf{x}_i), y_i)$ is an independent draw with mean $R(h)$.
    4. D is true: 1-NN has zero training error whatever its test error.
- q: "Why does k-NN struggle when the data have 1,000 independent noisy features?"
  options: ["Sorting 1,000 numbers is too slow", "Distances from a query to all points become nearly equal, so 'nearest' carries little information", "Majority votes are undefined in high dimensions", "Euclidean distance cannot be computed for d > 3"]
  answer: B
  solution: |
    1. As the code in the lesson showed, the ratio of nearest to farthest distance approaches 1 as $d$ grows for spread-out data: the **curse of dimensionality**, **B**.
    2. A is wrong: cost grows with $d$, but the problem is quality, not speed.
    3. C and D are wrong: votes and Euclidean distances work in any dimension.
:::

## Exercises

:::exercise [easy] Shuffle and split
Write `train_test_split(X, y, test_frac, seed)` that shuffles the indices with
`np.random.default_rng(seed).permutation(n)`, puts the **first** `round(test_frac * n)` shuffled indices
in the test set and the rest in the training set, and returns `X_train, X_test, y_train, y_test`.

```python starter
import numpy as np

def train_test_split(X, y, test_frac, seed):
    # your code here
    pass
```

```python tests
import numpy as np
X = np.arange(20).reshape(10, 2).astype(float)
y = np.arange(10)
Xtr, Xte, ytr, yte = train_test_split(X, y, 0.3, 0)
assert len(yte) == 3 and len(ytr) == 7, "30% of 10 is 3 test examples"
assert sorted(np.concatenate([ytr, yte]).tolist()) == list(range(10)), "every example used exactly once"
assert np.all(Xtr[:, 0] == 2 * ytr), "rows of X must stay paired with their labels"
perm = np.random.default_rng(0).permutation(10)
assert yte.tolist() == perm[:3].tolist(), "test set should be the first shuffled indices"
a = train_test_split(X, y, 0.3, 5)[3]; b = train_test_split(X, y, 0.3, 5)[3]
assert np.array_equal(a, b), "same seed, same split"
```

:::solution
```python
import numpy as np

def train_test_split(X, y, test_frac, seed):
    n = len(y)
    perm = np.random.default_rng(seed).permutation(n)
    n_test = round(test_frac * n)
    te, tr = perm[:n_test], perm[n_test:]
    return X[tr], X[te], y[tr], y[te]
```
Indexing `X` and `y` with the *same* index array keeps each row paired with its label, which is the
whole point: shuffling `X` and `y` separately would scramble the data. A seeded generator makes the
split reproducible, so anyone rerunning your experiment gets the same test set.
:::
:::

:::exercise [easy] Accuracy and a baseline
Write `accuracy(y_true, y_pred)`, the fraction of positions where the two arrays agree, and
`majority_baseline(y_train, m)`, which returns an array of length `m` filled with the most common label
in `y_train` (ties go to the smaller label). Labels are non-negative integers.

```python starter
import numpy as np

def accuracy(y_true, y_pred):
    pass

def majority_baseline(y_train, m):
    pass
```

```python tests
import numpy as np
assert accuracy(np.array([1, 0, 1, 1]), np.array([1, 1, 1, 0])) == 0.5
assert accuracy(np.array([2, 2]), np.array([2, 2])) == 1.0
b = majority_baseline(np.array([0, 2, 2, 1, 2, 0]), 4)
assert b.tolist() == [2, 2, 2, 2], "2 is the most common label"
assert majority_baseline(np.array([1, 0, 1, 0]), 2).tolist() == [0, 0], "ties go to the smaller label"
```

:::solution
```python
import numpy as np

def accuracy(y_true, y_pred):
    return float(np.mean(np.asarray(y_true) == np.asarray(y_pred)))

def majority_baseline(y_train, m):
    label = np.bincount(y_train).argmax()
    return np.full(m, label)
```
`y_true == y_pred` gives a Boolean array; its mean is the fraction of `True`s. `np.bincount` counts
each label, and `argmax` returns the first (smallest) label with the highest count. The baseline
ignores the features entirely, which is exactly what makes it a useful yardstick.
:::
:::

:::exercise [medium] k-NN regression
Write `knn_regress(X_train, y_train, X_test, k)` that predicts, for each test row, the **mean** target of
its `k` nearest training rows (Euclidean distance). Use broadcasting rather than a Python loop over
training points.

```python starter
import numpy as np

def knn_regress(X_train, y_train, X_test, k):
    # your code here
    pass
```

```python tests
import numpy as np
Xtr = np.array([[0.0], [1.0], [2.0], [10.0]])
ytr = np.array([0.0, 1.0, 2.0, 10.0])
p = knn_regress(Xtr, ytr, np.array([[0.2], [9.0]]), 1)
assert np.allclose(p, [0.0, 10.0]), f"1-NN should copy the nearest target, got {p}"
p = knn_regress(Xtr, ytr, np.array([[1.1]]), 3)
assert np.allclose(p, [1.0]), "neighbours of 1.1 are 1, 2, 0 -> mean 1"
p = knn_regress(Xtr, ytr, np.array([[5.0]]), 4)
assert np.allclose(p, [3.25]), "k = n averages everything"
rng = np.random.default_rng(0)
X = rng.normal(size=(50, 3)); y = X.sum(axis=1)
assert knn_regress(X, y, X[:5], 1).shape == (5,)
assert np.allclose(knn_regress(X, y, X[:5], 1), y[:5]), "each training point is its own nearest neighbour"
```

:::hint
Copy the distance computation from `knn_predict`: `D` has shape `(m, n)`. `np.argsort(D, axis=1)[:, :k]`
gives the neighbours' indices; `y_train[idx]` has shape `(m, k)`, so average along `axis=1`.
:::

:::solution
```python
import numpy as np

def knn_regress(X_train, y_train, X_test, k):
    D = ((X_test[:, None, :] - X_train[None, :, :]) ** 2).sum(axis=2)
    idx = np.argsort(D, axis=1)[:, :k]
    return y_train[idx].mean(axis=1)
```
The only change from classification is the last line: a vote becomes a mean, because the mean is the
constant that minimises squared loss among the neighbours (the worked example in section 2). Using a
median there instead would give a k-NN that is robust to outlying targets.
:::
:::

:::exercise [medium] Standardise without leaking
Write `standardise(X_train, X_test)` that computes each column's mean and standard deviation **on
`X_train` only**, and returns both arrays transformed as $(x - \mu)/\sigma$. If a column has
$\sigma = 0$, leave its standard deviation as 1 so that nothing is divided by zero.

```python starter
import numpy as np

def standardise(X_train, X_test):
    # your code here
    pass
```

```python tests
import numpy as np
Xtr = np.array([[1.0, 100.0, 5.0], [3.0, 300.0, 5.0], [5.0, 200.0, 5.0]])
Xte = np.array([[3.0, 400.0, 7.0]])
A, B = standardise(Xtr, Xte)
assert np.allclose(A.mean(axis=0), 0), "training columns should have mean 0"
assert np.allclose(A[:, :2].std(axis=0), 1), "training columns should have std 1"
assert np.allclose(A[:, 2], 0) and np.allclose(B[0, 2], 2.0), "constant column: subtract mean, divide by 1"
mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
assert np.allclose(B[0, :2], (Xte[0, :2] - mu[:2]) / sd[:2]), "test data must use TRAINING statistics"
```

:::hint
`X_train.mean(axis=0)` and `X_train.std(axis=0)` give one number per column. `np.where(sd == 0, 1, sd)`
replaces the zero standard deviations.
:::

:::solution
```python
import numpy as np

def standardise(X_train, X_test):
    mu = X_train.mean(axis=0)
    sd = X_train.std(axis=0)
    sd = np.where(sd == 0, 1.0, sd)
    return (X_train - mu) / sd, (X_test - mu) / sd
```
The test set is transformed with the *training* mean and standard deviation. Computing them on all the
data would let information about the test points shape the features the model is trained on, a small
case of **data leakage** (lesson 8). In deployment you will only ever have the training statistics, so
the evaluation must use them too.
:::
:::

:::exercise [hard] Choosing k on a validation set
Write `choose_k(X_tr, y_tr, X_val, y_val, ks)` that returns a pair `(best_k, accs)`, where `accs` is the
list of validation accuracies of the k-NN **classifier** for each `k` in `ks` (in order) and `best_k` is
the `k` with the highest accuracy, choosing the **smallest** such `k` on a tie. Labels are non-negative
integers; break voting ties towards the smaller label as `np.bincount(...).argmax()` does. Write your own
k-NN inside the function.

```python starter
import numpy as np

def choose_k(X_tr, y_tr, X_val, y_val, ks):
    # your code here
    pass
```

```python tests
import numpy as np
def ref_knn(Xtr, ytr, Xte, k):
    D = ((Xte[:, None, :] - Xtr[None, :, :]) ** 2).sum(axis=2)
    v = ytr[np.argsort(D, axis=1, kind="stable")[:, :k]]
    return np.array([np.bincount(r).argmax() for r in v])
rng = np.random.default_rng(3)
X = rng.normal(size=(200, 2)); y = (X[:, 0] * X[:, 1] > 0).astype(int)
flip = rng.random(200) < 0.15; y[flip] = 1 - y[flip]
ks = [1, 3, 5, 11, 21, 51]
best, accs = choose_k(X[:140], y[:140], X[140:], y[140:], ks)
exp = [np.mean(ref_knn(X[:140], y[:140], X[140:], k) == y[140:]) for k in ks]
assert len(accs) == len(ks), "one accuracy per k"
assert np.allclose(accs, exp), f"accuracies {accs} differ from expected {exp}"
assert best == ks[int(np.argmax(exp))], "best_k should be the first k with maximal accuracy"
b2, _ = choose_k(np.array([[0.0], [1.0]]), np.array([0, 1]), np.array([[0.1]]), np.array([0]), [1, 2])
assert b2 == 1, "on a tie (both k give accuracy 1) choose the smaller k"
```

:::hint
Write a helper `knn_predict` first (the lesson's version is fine) and test it on its own. Then the
function is a loop over `ks` that records `np.mean(pred == y_val)`. `int(np.argmax(accs))` returns the
first index of the maximum, which handles the tie rule for free if `ks` is in increasing order; to be safe
whatever the order, find all indices with the maximal accuracy and take the smallest `k` among them.
:::

:::solution
```python
import numpy as np

def choose_k(X_tr, y_tr, X_val, y_val, ks):
    D = ((X_val[:, None, :] - X_tr[None, :, :]) ** 2).sum(axis=2)
    order = np.argsort(D, axis=1, kind="stable")      # compute the sort once, reuse for every k
    accs = []
    for k in ks:
        votes = y_tr[order[:, :k]]
        pred = np.array([np.bincount(v).argmax() for v in votes])
        accs.append(float(np.mean(pred == y_val)))
    top = max(accs)
    best_k = min(k for k, a in zip(ks, accs) if a == top)
    return best_k, accs
```
Two ideas matter. First, the distances do not depend on `k`, so sorting them once and slicing the first
`k` columns for each value saves a lot of work. Second, the tie rule is explicit: among all `k` that reach
the top accuracy, take the smallest, because with equal evidence the smoother-looking choice is not
obviously better and a smaller `k` is cheaper. Any rule is fine as long as it is fixed *before* looking at
the test set.
:::
:::

:::exercise [hard] Distance-weighted k-NN
In plain k-NN the 5th neighbour counts as much as the 1st. **Distance-weighted** k-NN gives neighbour $j$
the weight $w_j = 1/(\lVert\mathbf{x} - \mathbf{x}_j\rVert + \varepsilon)$ with $\varepsilon = 10^{-12}$,
and predicts the class with the largest total weight (ties to the smaller label). Write
`weighted_knn(X_train, y_train, X_test, k, n_classes)`.

Then answer in a comment: what does weighted k-NN do when a test point coincides exactly with a training
point, and why might that be good or bad?

```python starter
import numpy as np

def weighted_knn(X_train, y_train, X_test, k, n_classes):
    # your code here
    pass
```

```python tests
import numpy as np
Xtr = np.array([[0.0], [1.0], [1.1], [1.2]])
ytr = np.array([0, 1, 1, 1])
p = weighted_knn(Xtr, ytr, np.array([[0.1]]), 4, 2)
assert p.tolist() == [0], "the very close class-0 point should outweigh three farther class-1 points"
p = weighted_knn(Xtr, ytr, np.array([[0.9]]), 4, 2)
assert p.tolist() == [1]
p = weighted_knn(Xtr, ytr, np.array([[1.0]]), 4, 2)
assert p.tolist() == [1], "an exact match dominates the vote"
rng = np.random.default_rng(0)
X = rng.normal(size=(60, 2)); y = rng.integers(0, 3, 60)
assert weighted_knn(X, y, X, 5, 3).tolist() == y.tolist(), "training points are reproduced exactly"
assert weighted_knn(X, y, X[:7], 5, 3).shape == (7,)
```

:::hint
Compute real distances this time (`np.sqrt` of the squared ones), because the weights depend on their size.
For each test row, `np.bincount(labels, weights=w, minlength=n_classes)` adds up the weights per class.
:::

:::solution
```python
import numpy as np

def weighted_knn(X_train, y_train, X_test, k, n_classes):
    D = np.sqrt(((X_test[:, None, :] - X_train[None, :, :]) ** 2).sum(axis=2))
    idx = np.argsort(D, axis=1)[:, :k]
    preds = []
    for i in range(len(X_test)):
        w = 1.0 / (D[i, idx[i]] + 1e-12)
        totals = np.bincount(y_train[idx[i]], weights=w, minlength=n_classes)
        preds.append(totals.argmax())
    return np.array(preds)

# An exact match has weight about 1e12 and wins the vote outright, so weighted k-NN
# reproduces every training label (zero training error, like 1-NN). That is good when
# labels are clean and duplicates are genuine, and bad when labels are noisy: a single
# mislabelled point then decides its own neighbourhood regardless of k.
```
Weighting makes the prediction change smoothly as the query moves, and makes the choice of $k$ matter less,
because far neighbours contribute little anyway. The price is the behaviour at exact matches, which brings
back 1-NN's appetite for memorising noise.
:::
:::

:::summary
- **Supervised learning** maps features $\mathbf{x}$ to labels $y$ (regression for numbers, classification for categories); **unsupervised learning** finds structure in $\mathbf{x}$ alone; **reinforcement learning** learns from rewards.
- A learner is a **hypothesis class**, a **loss** and an **optimiser**. The loss encodes what you care about: squared loss leads to means, absolute loss to medians.
- The goal is small **true risk** $R(h)$ on new data from the same distribution. **Empirical risk minimisation** minimises the training average $\hat R_n(h)$, which is optimistic for the chosen model.
- **k-nearest neighbours** predicts by a vote (or average) of the $k$ closest training points; small $k$ overfits, large $k$ underfits.
- Estimate generalisation on data the model never saw: choose hyperparameters on a **validation set**, report once on a **test set**, and always compare with a **baseline**.
- Every learner has an **inductive bias**; by the **no-free-lunch** theorem none wins everywhere. In high dimensions distances lose contrast (**curse of dimensionality**), and features must be **scaled** using training statistics only.
:::
