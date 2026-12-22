---
title: "Generalisation, overfitting and regularisation"
minutes: 90
objectives:
  - "Derive the bias-variance decomposition of the expected squared error and estimate both terms by simulation"
  - "Fit ridge regression with an unpenalised intercept and explain it as a Gaussian prior on the weights"
  - "Explain why the L1 penalty gives sparse models, and fit the lasso by coordinate descent with soft-thresholding"
  - "Implement k-fold cross-validation from scratch and use it to choose a regularisation strength honestly"
  - "Read learning curves and recognise early stopping as a form of regularisation"
---

You have 60 patients and 40 blood measurements for each, and you want to predict a recovery score. Ordinary
least squares fits all 40 weights happily and reports a training error far below the noise level. On new
patients its error is almost three times the noise. Collecting more patients is slow and expensive. Can you get
a better model *from the same 60 patients*, simply by fitting less eagerly? Yes, and the price of not knowing
how is paid in every field that uses data. This lesson explains *why* flexible models fail on new data
(the bias-variance trade-off), gives you two standard cures (ridge and the lasso), and shows you how to choose
how strongly to apply them without fooling yourself (cross-validation).

## Underfitting, overfitting and the generalisation gap

In math-221 lesson 7 you fitted polynomials of increasing degree to noisy samples of a sine wave: degree 1 was
too stiff, degree 14 passed through every point and swung wildly in between, and a moderate degree predicted
best. In lesson 1 you saw the same pattern with the $k$ of k-NN. The general picture has a name for each part.

* The **capacity** (or complexity) of a hypothesis class is, informally, how many different patterns it can
  fit: the polynomial degree, $1/k$ for k-NN, the depth of a tree, the number of weights.
* The **generalisation gap** is the difference between the test error and the training error.
* A model **underfits** when its training error is already high: it lacks the capacity for the real pattern.
* A model **overfits** when its training error is low but the gap is large: it used its capacity to fit noise.

As capacity grows, training error falls steadily, while test error typically falls and then rises: the
famous U-shaped curve. The next section explains the shape exactly for squared loss.

```text
 error
   |
   | \                                     /  test error
   |  \                                 __/
   |   \__                          ___/
   |      \___                _____/
   |          \______________/        the gap between the two
   |   \__                             curves widens to the right
   |      \____
   |           \________
   |                    \______________ training error
   +------------------------------------------> capacity
      underfitting    sweet spot    overfitting
```

## The bias-variance decomposition

Assume the labels come from a true function plus noise, $y = f(\mathbf{x}) + \varepsilon$ with
$\mathbb{E}[\varepsilon] = 0$ and $\operatorname{Var}(\varepsilon) = \sigma^2$. A learner trained on a random training
set $\mathcal{S}$ produces a model $\hat f_{\mathcal{S}}$. The training set is random, so $\hat f_{\mathcal{S}}(\mathbf{x})$
at a fixed test point $\mathbf{x}$ is a random variable. Let $\bar f(\mathbf{x}) = \mathbb{E}_{\mathcal{S}}[\hat f_{\mathcal{S}}(\mathbf{x})]$
be its average over training sets: the "average model".

:::theorem Bias-variance decomposition
At a fixed $\mathbf{x}$, with the new label's noise independent of the training set,

$$
\mathbb{E}_{\mathcal{S}, \varepsilon}\Big[\big(y - \hat f_{\mathcal{S}}(\mathbf{x})\big)^2\Big]
= \underbrace{\sigma^2}_{\text{noise}}
+ \underbrace{\big(f(\mathbf{x}) - \bar f(\mathbf{x})\big)^2}_{\text{bias}^2}
+ \underbrace{\mathbb{E}_{\mathcal{S}}\Big[\big(\hat f_{\mathcal{S}}(\mathbf{x}) - \bar f(\mathbf{x})\big)^2\Big]}_{\text{variance}} .
$$
:::

:::proof
Split the error into three pieces:
$y - \hat f_{\mathcal{S}} = \underbrace{(y - f)}_{\varepsilon} + \underbrace{(f - \bar f)}_{\text{constant}} + \underbrace{(\bar f - \hat f_{\mathcal{S}})}_{\text{depends on } \mathcal{S}}$,
all evaluated at $\mathbf{x}$. Square and take expectations. The three squares give the three terms. Each cross term
vanishes: $\mathbb{E}[\varepsilon] = 0$ and $\varepsilon$ is independent of $\mathcal{S}$, which kills the two terms
containing $\varepsilon$; and $\mathbb{E}_{\mathcal{S}}[\bar f - \hat f_{\mathcal{S}}] = 0$ by the definition of $\bar f$,
which kills $2(f - \bar f)\,\mathbb{E}[\bar f - \hat f_{\mathcal{S}}]$.
:::

Each term has a meaning you can act on.

* **Noise** $\sigma^2$ is the **irreducible error**: no model can predict the coin flips in the data.
* **Bias** measures how far the *average* model is from the truth. It is large when the hypothesis class cannot
  express $f$ (a line for a sine wave). It is a property of the learner's assumptions, not of the particular sample.
* **Variance** measures how much the model jumps around from one training set to another. It is large when the
  learner has so much freedom that small changes in the data change the fit a lot.

More capacity usually lowers bias and raises variance; that is the **bias-variance trade-off**, and the U-shaped
test curve is their sum. Regularisation, below, is a dial that accepts a little bias in exchange for a large cut
in variance.

:::example Measuring bias and variance by simulation
**Problem.** For polynomial regression on noisy samples of $\sin(2\pi x)$, with 30 training points and noise
$\sigma = 0.3$, estimate the squared bias and the variance for degrees 0 to 9, and check that
noise + bias² + variance matches the directly measured test error.

**Plan.** We can only do this because we *simulate* the data and know $f$. Draw 500 independent training sets,
fit each degree on each, and record the predictions on a grid of test points. Average over training sets for
$\bar f$, then over the grid.

**Solution.**

```python run
import numpy as np
from numpy.polynomial import polynomial as Pnp

rng = np.random.default_rng(0)
f = lambda x: np.sin(2 * np.pi * x)
sigma, n, R = 0.3, 30, 500
xt = np.linspace(0.05, 0.95, 50)                     # test points

print("degree   bias^2   variance   noise+b^2+var   measured test MSE")
for p in [0, 1, 3, 5, 7, 9]:
    preds = np.empty((R, len(xt)))
    measured = 0.0
    for r in range(R):
        x = rng.uniform(0, 1, n)
        y = f(x) + sigma * rng.normal(size=n)
        preds[r] = Pnp.polyval(xt, Pnp.polyfit(x, y, p))
        y_new = f(xt) + sigma * rng.normal(size=len(xt))   # fresh test labels
        measured += np.mean((y_new - preds[r]) ** 2) / R
    f_bar = preds.mean(axis=0)
    bias2 = np.mean((f_bar - f(xt)) ** 2)
    var = np.mean(preds.var(axis=0))
    print(f"{p:5d}   {bias2:7.4f}   {var:8.4f}   {sigma**2 + bias2 + var:13.4f}   {measured:13.4f}")
```

1. `preds[r]` holds model $r$'s predictions on the grid; `preds.mean(axis=0)` estimates $\bar f$ at each test point.
2. Squared bias is the squared gap between $\bar f$ and $f$, averaged over the grid; variance is the spread across
   the 500 models, averaged over the grid.
3. Independently, `measured` is the plain average squared error on fresh labels.

**Check.** The last two columns agree to within simulation error at every degree, as the theorem promises. Degrees
0 and 1 are dominated by bias. Degree 3 has the best total. From degree 7 on, the bias is essentially zero but the
variance takes over, and at degree 9 it explodes: a few training sets leave gaps near the ends of the interval where
a high-degree polynomial swings wildly.
:::

## Ridge regression as a learner

**Regularisation** means adding a penalty on model complexity to the training loss. **Ridge regression**
minimises

$$
\lVert X\mathbf{w} - \mathbf{y}\rVert^2 + \lambda\lVert\mathbf{w}\rVert^2, \qquad \lambda \ge 0,
$$

whose gradient, set to zero, gives $(X^\top X + \lambda I)\hat{\mathbf{w}} = X^\top\mathbf{y}$ (math-221 showed the SVD
view: directions with small singular values are switched off). For learning, three practical points matter.

1. **Do not penalise the intercept.** Shrinking the bias towards 0 would make predictions depend on where the
   label's zero happens to be (degrees Celsius or Fahrenheit). The clean way: **centre** the features and the
   labels, fit ridge without an intercept on the centred data, then set $b = \bar y - \bar{\mathbf{x}}^\top\hat{\mathbf{w}}$.
2. **Scale the features first.** The penalty $\sum_j w_j^2$ treats all weights alike, but a weight's size depends on
   its feature's units. Standardise, or the penalty silently favours features measured in small units.
3. **Choose $\lambda$ on validation data** (section 5). $\lambda = 0$ is least squares; $\lambda \to \infty$ predicts
   the mean.

Why squared weights? A Bayesian reading answers. Put a **prior** on the weights,
$\mathbf{w} \sim \mathcal{N}(\mathbf{0}, \tau^2 I)$, and keep the Gaussian noise model of lesson 2. Bayes' rule
(math-222) says the posterior is proportional to likelihood times prior, so

$$
-\log p(\mathbf{w} \mid \mathbf{y}) = \frac{1}{2\sigma^2}\lVert X\mathbf{w} - \mathbf{y}\rVert^2 + \frac{1}{2\tau^2}\lVert\mathbf{w}\rVert^2 + \text{const}.
$$

Multiplying by $2\sigma^2$ shows that the **maximum a posteriori** (**MAP**) estimate is ridge regression with
$\lambda = \sigma^2/\tau^2$: strong noise or a tight prior belief that weights are small both mean more shrinkage.

```python run
import numpy as np

def ridge_fit(X, y, lam):
    """Ridge with an unpenalised intercept. Returns (b, w)."""
    x_mean, y_mean = X.mean(axis=0), y.mean()
    Xc = X - x_mean
    w = np.linalg.solve(Xc.T @ Xc + lam * np.eye(X.shape[1]), Xc.T @ (y - y_mean))
    return y_mean - x_mean @ w, w

rng = np.random.default_rng(0)
n, d = 60, 40                                   # few examples for so many features
w_true = rng.normal(0, 0.5, d)
def make(m):
    X = rng.normal(size=(m, d))
    return X, 3 + X @ w_true + rng.normal(0, 2, m)   # noise variance 4
X, y = make(n)
X_test, y_test = make(5000)

print("   lambda   train MSE   test MSE   |w|")
for lam in [0, 1, 10, 30, 100, 1000]:
    b, w = ridge_fit(X, y, lam)
    tr = np.mean((b + X @ w - y) ** 2)
    te = np.mean((b + X_test @ w - y_test) ** 2)
    print(f"{lam:8.0f}   {tr:9.2f}   {te:8.2f}   {np.linalg.norm(w):5.2f}")
```

Least squares ($\lambda = 0$) has a training error far below the noise variance of 4 and a test error almost three
times it: with 40 weights and 60 points it fits a great deal of noise. A moderate $\lambda$ roughly halves the test
error. Too large a $\lambda$ shrinks the weights so much that the model underfits. The training error rises
monotonically with $\lambda$, as it must; only held-out data reveal the sweet spot.

## The lasso: regularisation that selects features

The **lasso** (Robert Tibshirani, 1996) replaces the squared penalty by the sum of absolute values, the
**L1 norm**:

$$
\tfrac12\lVert X\mathbf{w} - \mathbf{y}\rVert^2 + \lambda\lVert\mathbf{w}\rVert_1, \qquad \lVert\mathbf{w}\rVert_1 = \sum_j |w_j| .
$$

The change looks small, but it has a striking effect: many weights become **exactly zero**, so the lasso chooses a
subset of features for you. Two views explain why.

**Geometry.** Minimising the loss subject to $\lVert\mathbf{w}\rVert_1 \le t$ is equivalent (by Lagrange multipliers,
math-223) to the penalised form. The L1 ball is a diamond with corners on the axes; the elliptical contours of the
squared loss usually first touch it at a corner, where some coordinates are zero. The L2 ball is round, with no
corners, so ridge solutions are almost never exactly sparse.

```text
            w2
            ^           The ellipses (contours of the squared loss) are
            *  <------  centred away from the origin. The first one to touch
           /|\          the diamond usually meets it at a corner, here the
          / | \         corner on the w2 axis, where w1 = 0 exactly.
   ------<--+-->------> w1
          \ | /         A circle (the L2 ball) has no corners, so the contact
           \|/          point almost never lies on an axis.
            v
     the L1 ball |w1| + |w2| <= t
```

**One coordinate at a time.** Fix every weight except $w_j$ and minimise over $w_j$ alone. Let
$\mathbf{r}_{-j} = \mathbf{y} - \sum_{k \ne j}w_k\mathbf{x}_{\cdot k}$ be the residual without feature $j$,
$\rho_j = \mathbf{x}_{\cdot j}^\top\mathbf{r}_{-j}$ and $z_j = \lVert\mathbf{x}_{\cdot j}\rVert^2$. The one-dimensional
problem is $\tfrac12 z_jw_j^2 - \rho_jw_j + \lambda|w_j|$ plus a constant. Checking $w_j > 0$, $w_j < 0$ and the kink at
$w_j = 0$ separately gives

$$
w_j = \frac{S(\rho_j, \lambda)}{z_j}, \qquad S(\rho, \lambda) = \operatorname{sign}(\rho)\max(|\rho| - \lambda, 0).
$$

$S$ is the **soft-thresholding** operator: it shrinks $\rho$ towards zero by $\lambda$ and sets it to exactly zero
when $|\rho| \le \lambda$, that is, when feature $j$'s correlation with the remaining residual is too weak to pay its
penalty. **Coordinate descent** cycles through $j = 1, \dots, d$ applying this update until the weights stop changing.
The objective is convex, so it converges to the global minimum.

```python run
import numpy as np

def soft(rho, lam):
    return np.sign(rho) * np.maximum(np.abs(rho) - lam, 0.0)

def lasso_cd(X, y, lam, sweeps=200):
    """Lasso on centred data by cyclic coordinate descent."""
    n, d = X.shape
    w = np.zeros(d)
    z = (X ** 2).sum(axis=0)
    r = y - X @ w                                    # full residual, kept up to date
    for _ in range(sweeps):
        for j in range(d):
            rho = X[:, j] @ r + z[j] * w[j]          # x_j . (residual without feature j)
            new = soft(rho, lam) / z[j]
            r += X[:, j] * (w[j] - new)              # update the residual cheaply
            w[j] = new
    return w

rng = np.random.default_rng(1)
n, d = 100, 20
w_true = np.zeros(d); w_true[[2, 7, 11]] = [3.0, -2.0, 1.5]   # only 3 features matter
X = rng.normal(size=(n, d)); X -= X.mean(axis=0)
y = X @ w_true + rng.normal(0, 1.0, n); y -= y.mean()

for lam in [1, 20, 60, 150, 300]:
    w = lasso_cd(X, y, lam)
    nz = np.flatnonzero(w)
    print(f"lambda = {lam:3d}: {len(nz):2d} non-zero weights, at {nz.tolist()}")
w = lasso_cd(X, y, 60)
print("weights at lambda = 60 for features 2, 7, 11:", w[[2, 7, 11]].round(2), " (true 3, -2, 1.5)")
```

As $\lambda$ grows the lasso discards features; from about $\lambda = 20$ to $150$ it keeps exactly the three that matter, and by $300$ only the strongest survives.
The surviving weights are shrunk towards zero by the penalty (a bias), which is why practitioners often refit plain
least squares on the selected features. When several features are strongly correlated, the lasso tends to pick one of
them somewhat arbitrarily; the **elastic net**, which adds both penalties, behaves better there.

## Choosing λ honestly: cross-validation

Every regulariser has a strength to set, and lesson 1's rule applies: choose it on data the model was not fitted to,
and keep a test set for the very end. A single validation split wastes data and gives a noisy estimate when the data
set is small. **k-fold cross-validation** uses all of it:

1. Shuffle the training data and split it into $k$ roughly equal **folds** (5 or 10 are common).
2. For each fold $i$: fit on the other $k - 1$ folds, compute the error on fold $i$.
3. Average the $k$ errors. That is the **cross-validation estimate** for this setting.
4. Repeat for every candidate setting, pick the best, and **refit on all the training data** with it.

Every point is used for validation exactly once and for fitting $k - 1$ times. With $k = n$ this is
**leave-one-out** cross-validation. The fold-to-fold spread gives a rough standard error,
$\text{sd}/\sqrt{k}$, and the **one-standard-error rule** picks the *simplest* model (largest $\lambda$) whose CV error is
within one standard error of the best: the data cannot really tell them apart, so prefer the more regularised one.

:::example Choosing the ridge penalty by 5-fold cross-validation
**Problem.** For the 60-patient, 40-feature data above, choose $\lambda$ by 5-fold CV on the training set alone, then
report the test error once.

**Plan.** Write `kfold_indices`, loop over a logarithmic grid of $\lambda$, record the mean and standard error of the
validation MSE, pick the best and the one-standard-error choice, refit on all 60 points, test.

**Solution.**

```python run
import numpy as np

def ridge_fit(X, y, lam):
    x_mean, y_mean = X.mean(axis=0), y.mean()
    Xc = X - x_mean
    w = np.linalg.solve(Xc.T @ Xc + lam * np.eye(X.shape[1]), Xc.T @ (y - y_mean))
    return y_mean - x_mean @ w, w

def kfold_indices(n, k, seed):
    perm = np.random.default_rng(seed).permutation(n)
    folds = np.array_split(perm, k)
    return [(np.concatenate(folds[:i] + folds[i + 1:]), folds[i]) for i in range(k)]

rng = np.random.default_rng(0)
n, d = 60, 40
w_true = rng.normal(0, 0.5, d)
def make(m):
    X = rng.normal(size=(m, d))
    return X, 3 + X @ w_true + rng.normal(0, 2, m)
X, y = make(n)
X_test, y_test = make(5000)

lams = 10.0 ** np.arange(-2, 3.01, 0.5)
means, ses = [], []
for lam in lams:
    errs = []
    for tr, va in kfold_indices(n, 5, seed=0):
        b, w = ridge_fit(X[tr], y[tr], lam)
        errs.append(np.mean((b + X[va] @ w - y[va]) ** 2))
    means.append(np.mean(errs)); ses.append(np.std(errs, ddof=1) / np.sqrt(5))
    print(f"lambda = {lam:8.2f}: CV MSE = {means[-1]:6.2f} +- {ses[-1]:.2f}")

i_best = int(np.argmin(means))
ok = [i for i in range(len(lams)) if means[i] <= means[i_best] + ses[i_best]]
i_1se = max(ok)                                   # largest lambda within one SE
for name, i in [("best", i_best), ("one-SE", i_1se)]:
    b, w = ridge_fit(X, y, lams[i])
    print(f"{name:6s} lambda = {lams[i]:7.2f}: test MSE = {np.mean((b + X_test @ w - y_test) ** 2):.2f}")
b, w = ridge_fit(X, y, 0.0)
print("least squares       : test MSE =", round(np.mean((b + X_test @ w - y_test) ** 2), 2))
```

1. `np.array_split` makes 5 folds of 12 points; each `(train, validation)` pair leaves one fold out.
2. For each $\lambda$, the five validation errors give a mean and a standard error.
3. The best $\lambda$ and the one-standard-error $\lambda$ are both refitted on all 60 training points.
4. The test set, untouched until now, is used once per final model.

**Check.** The CV curve is high at small $\lambda$ (overfitting), dips, and rises again at large $\lambda$
(underfitting), mirroring the test errors in the previous section, which CV never saw. Both chosen models beat least
squares by a wide margin on the test set.
:::

:::note Cross-validation estimates a procedure, not a model
The CV error estimates how well "fit ridge with this $\lambda$ on about $\frac{k-1}{k}n$ points" works, averaged over
training sets. It is slightly pessimistic for the final model, which is fitted on all $n$ points. And once you have
*chosen* $\lambda$ by minimising the CV error, that minimum is itself optimistic, for the same reason training error is.
To report an honest number for the whole pipeline (including the choice of $\lambda$), use a separate test set or
**nested cross-validation**: an outer CV loop whose every training part runs its own inner CV to pick $\lambda$. Lesson 8
and the project use it.
:::

## Other ways to control capacity

Penalties are not the only regulariser.

**More data.** Variance shrinks as $n$ grows, so a flexible model that overfits 60 points may be fine with 6,000. A
**learning curve**, the training and validation error plotted against the training-set size, tells you whether more
data would help: if the two curves have already met at a high error, the model is biased and more data will not fix
it; if a wide gap remains, more data (or more regularisation) will.

```python run
import numpy as np

def ridge_fit(X, y, lam):
    x_mean, y_mean = X.mean(axis=0), y.mean()
    Xc = X - x_mean
    w = np.linalg.solve(Xc.T @ Xc + lam * np.eye(X.shape[1]), Xc.T @ (y - y_mean))
    return y_mean - x_mean @ w, w

rng = np.random.default_rng(0)
d = 40
w_true = rng.normal(0, 0.5, d)
def make(m):
    X = rng.normal(size=(m, d))
    return X, 3 + X @ w_true + rng.normal(0, 2, m)
X_val, y_val = make(5000)
X_all, y_all = make(2000)

print("    n   train MSE   validation MSE   (least squares; noise variance 4)")
for n in [50, 80, 150, 300, 1000, 2000]:
    b, w = ridge_fit(X_all[:n], y_all[:n], 0.0)
    tr = np.mean((b + X_all[:n] @ w - y_all[:n]) ** 2)
    va = np.mean((b + X_val @ w - y_val) ** 2)
    print(f"{n:5d}   {tr:9.2f}   {va:14.2f}")
```

With 50 points the gap is enormous; by 2,000 both errors sit near the noise variance of 4 and unregularised least
squares is perfectly adequate. Regularisation matters most when data are scarce relative to the number of parameters.

**Early stopping.** Run gradient descent from $\mathbf{w} = \mathbf{0}$ and stop when the validation error starts rising.
Lesson 2 showed that gradient descent fits the directions with large curvature first and the weak, noise-dominated
directions last; stopping early leaves those near zero, much as ridge does. (For linear least squares the two are
closely related: $t$ steps of size $\eta$ behave roughly like ridge with $\lambda \approx 1/(\eta t)$.) Early stopping is the
cheapest regulariser in deep learning.

**Simpler hypothesis classes, data augmentation, averaging many models.** Lower polynomial degrees, shallower trees and
fewer features restrict capacity directly. Training on transformed copies of the data (shifted images, say) builds in
invariances. Averaging many high-variance models cuts variance without adding much bias, which is exactly why the random
forests of lesson 6 work.

:::warning Common mistakes
1. **Tuning on the test set.** Picking $\lambda$ by test error and then reporting that test error is the same mistake as
   in lesson 1, wearing a disguise. Tune with CV on the training data; test once.
2. **Preprocessing outside the folds.** Standardising, selecting features or imputing missing values on the *whole*
   training set before cross-validation lets each validation fold influence its own preprocessing. Fit every step inside
   each fold, on that fold's training part only.
3. **Penalising the intercept or unscaled features.** Centre for the intercept, standardise for the penalty.
4. **Grids on a linear scale.** The useful values of $\lambda$ span several orders of magnitude; use a logarithmic grid
   such as $10^{-3}, 10^{-2.5}, \dots, 10^{3}$, and widen it if the best value is at an end.
5. **Reading lasso zeros as "irrelevant".** A feature dropped by the lasso may be strongly related to the target but
   redundant given a correlated feature that was kept. The selection is also unstable from sample to sample.
6. **Thinking the bias-variance numbers are measurable on real data.** They need many independent training sets and the true
   $f$; on real data you see only their sum, through validation error. Use the decomposition to reason, and CV to decide.
:::

:::quiz Quick check
- q: "A model has training MSE 0.9 and validation MSE 1.0, while the noise variance is 0.1. What is the most likely problem and a sensible fix?"
  options: ["High variance; add regularisation", "High bias; use a more flexible model or better features", "Data leakage; re-split the data", "Nothing; the gap is small, so the model is good"]
  answer: B
  solution: |
    1. Both errors are far above the irreducible noise of 0.1, and they are close to each other.
    2. A small gap with high error is the signature of **underfitting** (high bias): the model cannot express the pattern, so give it more capacity or better features: **B**.
    3. A would make things worse: regularisation adds bias.
    4. C has no evidence here. D ignores that the error is nine times the noise level.
- q: "Which statements about ridge regression are true? Select all that apply."
  type: multi
  options: ["It is the MAP estimate under a Gaussian prior on the weights", "Its training error never decreases as $\\lambda$ increases", "It usually sets some weights exactly to zero", "The features should be standardised before fitting"]
  answer: [A, B, D]
  solution: |
    1. A is true: the negative log posterior is the squared loss plus $\lVert\mathbf{w}\rVert^2/(2\tau^2)$.
    2. B is true: the minimiser for a larger $\lambda$ trades training fit for smaller weights; its training error cannot be lower than the solution for a smaller $\lambda$, which minimised a loss that weights the training error more.
    3. C is false: that is the lasso. Ridge shrinks weights smoothly but almost never to exactly zero.
    4. D is true: the penalty treats all weights alike, so their units must be comparable.
- q: "In lasso coordinate descent, $\\rho_j = 3$, $\\lambda = 5$ and $z_j = 2$. What is the new $w_j$?"
  options: ["$0$", "$-1$", "$1.5$", "$-2$"]
  answer: A
  solution: |
    1. Soft-thresholding: $S(3, 5) = \mathrm{sign}(3)\max(3 - 5, 0) = 0$.
    2. So $w_j = 0/2 = 0$: **A**. Feature $j$'s correlation with the residual (3) is too weak to pay the penalty (5).
    3. B and D come from forgetting the $\max(\cdot, 0)$. C is the unpenalised least-squares value $\rho_j/z_j$.
- q: "You run 10-fold cross-validation on 1,000 training points. How many models do you fit for each value of $\\lambda$, and on how many points is each fitted?"
  options: ["10 models, each on 900 points", "10 models, each on 100 points", "1 model on 1,000 points", "1,000 models, each on 999 points"]
  answer: A
  solution: |
    1. Each fold of 100 points is held out once, and the model is fitted on the other nine folds: 900 points.
    2. So there are 10 fits on 900 points each: **A**.
    3. B swaps the roles of training and validation. C describes the final refit after choosing $\lambda$. D describes leave-one-out CV.
:::

## Exercises

:::exercise [easy] k-fold indices
Write `kfold_indices(n, k, seed)` returning a list of `k` pairs `(train_idx, val_idx)`. Shuffle `range(n)` with
`np.random.default_rng(seed).permutation(n)`, split it into `k` folds with `np.array_split`, and let fold `i` be the
validation part of pair `i`.

```python starter
import numpy as np

def kfold_indices(n, k, seed):
    pass
```

```python tests
import numpy as np
pairs = kfold_indices(23, 5, 0)
assert len(pairs) == 5, "one pair per fold"
vals = np.concatenate([v for _, v in pairs])
assert sorted(vals.tolist()) == list(range(23)), "each point is validated exactly once"
for tr, va in pairs:
    assert len(set(tr.tolist()) & set(va.tolist())) == 0, "train and validation must not overlap"
    assert len(tr) + len(va) == 23
assert sorted(len(v) for _, v in pairs) == [4, 4, 5, 5, 5], "fold sizes differ by at most one"
assert np.array_equal(pairs[0][1], np.array_split(np.random.default_rng(0).permutation(23), 5)[0])
```

:::solution
```python
import numpy as np

def kfold_indices(n, k, seed):
    perm = np.random.default_rng(seed).permutation(n)
    folds = np.array_split(perm, k)
    pairs = []
    for i in range(k):
        train = np.concatenate([folds[j] for j in range(k) if j != i])
        pairs.append((train, folds[i]))
    return pairs
```
`np.array_split` (unlike `np.split`) allows sizes that do not divide evenly: 23 points in 5 folds give sizes 5, 5, 5, 4, 4.
Shuffling first matters when the data are sorted; a fixed seed makes the folds reproducible, so different settings of
$\lambda$ are compared on *the same* folds, which reduces noise in the comparison.
:::
:::

:::exercise [easy] Ridge with an unpenalised intercept
Write `ridge_fit(X, y, lam)` returning `(b, w)` that minimise $\lVert b\mathbf{1} + X\mathbf{w} - \mathbf{y}\rVert^2 + \lambda\lVert\mathbf{w}\rVert^2$
(the intercept $b$ is not penalised). Centre, solve, then recover $b$.

```python starter
import numpy as np

def ridge_fit(X, y, lam):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X = rng.normal(size=(40, 3)) + 5; y = X @ [1.0, -2.0, 0.5] + 10 + rng.normal(size=40)
b0, w0 = ridge_fit(X, y, 0.0)
ref = np.linalg.lstsq(np.column_stack([np.ones(40), X]), y, rcond=None)[0]
assert np.allclose(np.r_[b0, w0], ref), "lambda = 0 must give ordinary least squares"
b, w = ridge_fit(X, y, 1e9)
assert np.allclose(w, 0, atol=1e-6) and np.isclose(b, y.mean()), "huge lambda: zero weights, intercept = mean of y"
b1, w1 = ridge_fit(X, y + 100, 5.0); b2, w2 = ridge_fit(X, y, 5.0)
assert np.allclose(w1, w2) and np.isclose(b1, b2 + 100), "shifting y must only shift the intercept"
assert np.linalg.norm(ridge_fit(X, y, 50.0)[1]) < np.linalg.norm(w0), "the penalty shrinks the weights"
```

:::solution
```python
import numpy as np

def ridge_fit(X, y, lam):
    x_mean, y_mean = X.mean(axis=0), y.mean()
    Xc, yc = X - x_mean, y - y_mean
    w = np.linalg.solve(Xc.T @ Xc + lam * np.eye(X.shape[1]), Xc.T @ yc)
    return y_mean - x_mean @ w, w
```
Why does centring work? For any fixed $\mathbf{w}$, the best unpenalised $b$ is the mean residual,
$b = \bar y - \bar{\mathbf{x}}^\top\mathbf{w}$. Substituting it back leaves the ridge problem on centred data. The third test
shows the payoff: moving the zero of the label moves only the intercept, as it should.
:::
:::

:::exercise [medium] Soft-thresholding and the one-dimensional lasso
Write `soft(rho, lam)` (vectorised over arrays) and `lasso_1d(x, y, lam)`, which returns the minimiser of
$\tfrac12\sum_i(wx_i - y_i)^2 + \lambda|w|$ over the single number $w$. Then explain in a comment for which $\lambda$ the
answer is exactly zero.

```python starter
import numpy as np

def soft(rho, lam):
    pass

def lasso_1d(x, y, lam):
    pass
```

```python tests
import numpy as np
assert np.allclose(soft(np.array([-5.0, -1.0, 0.0, 2.0, 7.0]), 2.0), [-3, 0, 0, 0, 5])
x = np.array([1.0, 2.0, 3.0]); y = np.array([2.0, 4.1, 5.9])
obj = lambda w, lam: 0.5 * np.sum((w * x - y) ** 2) + lam * abs(w)
for lam in [0.0, 1.0, 10.0, 27.9, 40.0]:
    w = lasso_1d(x, y, lam)
    grid = np.linspace(-3, 3, 600001)
    best = grid[np.argmin([obj(g, lam) for g in grid[::100]]) * 100]
    assert obj(w, lam) <= obj(best, lam) + 1e-9, f"lambda={lam}: not the minimiser"
assert lasso_1d(x, y, 28.0) == 0.0 and lasso_1d(x, y, 27.0) != 0.0, "zero exactly when lambda >= |x.y| = 27.9"
```

:::hint
Here $\rho = \mathbf{x}^\top\mathbf{y}$ and $z = \lVert\mathbf{x}\rVert^2$, and the answer is $S(\rho, \lambda)/z$ from the lesson.
:::

:::solution
```python
import numpy as np

def soft(rho, lam):
    return np.sign(rho) * np.maximum(np.abs(rho) - lam, 0.0)

def lasso_1d(x, y, lam):
    return float(soft(x @ y, lam) / (x @ x))

# The answer is exactly 0 when lambda >= |x . y|: the slope of the squared-loss term at
# w = 0 is -x.y, and the penalty's kink at 0 can absorb any slope of size up to lambda.
```
The subgradient view makes the threshold clear. At $w = 0$ the derivative of the loss term is $-\mathbf{x}^\top\mathbf{y}$, and the
penalty contributes any value in $[-\lambda, \lambda]$. Zero is optimal exactly when $0 \in -\mathbf{x}^\top\mathbf{y} + [-\lambda, \lambda]$,
that is, $|\mathbf{x}^\top\mathbf{y}| \le \lambda$. Here $\mathbf{x}^\top\mathbf{y} = 2 + 8.2 + 17.7 = 27.9$.
:::
:::

:::exercise [medium] A cross-validation scorer
Write `cv_mse(fit, predict, X, y, k, seed)` that runs k-fold CV (fold construction exactly as in the first exercise) and returns
the mean of the $k$ validation MSEs. `fit(X, y)` returns a model object and `predict(model, X)` returns predictions; your function
must not know anything else about the model.

```python starter
import numpy as np

def cv_mse(fit, predict, X, y, k, seed):
    pass
```

```python tests
import numpy as np
fit_mean = lambda X, y: y.mean()
pred_mean = lambda m, X: np.full(len(X), m)
X = np.zeros((10, 1)); y = np.arange(10, dtype=float)
perm = np.random.default_rng(0).permutation(10); folds = np.array_split(perm, 5)
exp = np.mean([np.mean((y[f] - np.delete(y, f).mean()) ** 2) for f in folds])
assert np.isclose(cv_mse(fit_mean, pred_mean, X, y, 5, 0), exp), "mean-predictor CV error"
rng = np.random.default_rng(1)
X = rng.normal(size=(100, 2)); y = X @ [2.0, -1.0] + 0.1 * rng.normal(size=100)
fit_ls = lambda X, y: np.linalg.lstsq(X, y, rcond=None)[0]
pred_ls = lambda w, X: X @ w
assert cv_mse(fit_ls, pred_ls, X, y, 10, 0) < 0.02, "a correct linear model should have CV MSE near the noise 0.01"
assert cv_mse(fit_mean, pred_mean, X, y, 10, 0) > 3, "the constant model should do far worse"
```

:::hint
Build the folds as in `kfold_indices`, then for each pair call `model = fit(X[tr], y[tr])` and compare `predict(model, X[va])` with
`y[va]`. Passing functions as arguments keeps the scorer reusable for every model in this module.
:::

:::solution
```python
import numpy as np

def cv_mse(fit, predict, X, y, k, seed):
    perm = np.random.default_rng(seed).permutation(len(y))
    folds = np.array_split(perm, k)
    errs = []
    for i in range(k):
        va = folds[i]
        tr = np.concatenate([folds[j] for j in range(k) if j != i])
        model = fit(X[tr], y[tr])
        errs.append(np.mean((predict(model, X[va]) - y[va]) ** 2))
    return float(np.mean(errs))
```
The function is a higher-order function: it takes the learner as two functions. That is the same design as scikit-learn's
`fit`/`predict` interface, and it is what lets one cross-validation routine compare ridge, k-NN, trees and SVMs on equal
terms in the project.
:::
:::

:::exercise [hard] The lasso by coordinate descent
Write `lasso(X, y, lam, tol=1e-10, max_sweeps=10_000)` that minimises $\tfrac12\lVert X\mathbf{w} - \mathbf{y}\rVert^2 + \lambda\lVert\mathbf{w}\rVert_1$
(no intercept; assume centred data) by cyclic coordinate descent from $\mathbf{w} = \mathbf{0}$, stopping when no weight changes by
more than `tol` in a full sweep. Keep the residual up to date rather than recomputing $X\mathbf{w}$ for every coordinate.

```python starter
import numpy as np

def lasso(X, y, lam, tol=1e-10, max_sweeps=10_000):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
X = rng.normal(size=(80, 12)); X[:, 5] = X[:, 4] + 0.1 * rng.normal(size=80)   # two correlated columns
X -= X.mean(0)
y = X @ np.r_[2.0, 0, 0, -1.5, 1.0, 0, 0, 0, 0, 0, 0.5, 0] + rng.normal(size=80); y -= y.mean()
for lam in [0.5, 5.0, 40.0]:
    w = lasso(X, y, lam)
    g = X.T @ (y - X @ w)                     # KKT: |g_j| <= lam, with equality and sign(w_j) where w_j != 0
    nz = w != 0
    assert np.all(np.abs(g) <= lam + 1e-6), f"lambda={lam}: some zero weight should have entered"
    assert np.allclose(g[nz], lam * np.sign(w[nz]), atol=1e-6), f"lambda={lam}: optimality fails on non-zeros"
assert np.all(lasso(X, y, 1e6) == 0), "a huge penalty gives all zeros"
assert np.sum(lasso(X, y, 40.0) != 0) < np.sum(lasso(X, y, 0.5) != 0), "more penalty, fewer features"
```

:::hint
The test checks the **KKT conditions** of the lasso (math-223 lesson 6): at the optimum, every feature's correlation with the
residual, $g_j = \mathbf{x}_{\cdot j}^\top(\mathbf{y} - X\mathbf{w})$, satisfies $|g_j| \le \lambda$, with $g_j = \lambda\operatorname{sign}(w_j)$ whenever
$w_j \ne 0$. The lesson's `lasso_cd` is the core; add a convergence test by tracking the largest change in a sweep.
:::

:::solution
```python
import numpy as np

def lasso(X, y, lam, tol=1e-10, max_sweeps=10_000):
    n, d = X.shape
    z = (X ** 2).sum(axis=0)
    w = np.zeros(d)
    r = y.astype(float).copy()                 # residual y - X w, with w = 0
    for _ in range(max_sweeps):
        biggest = 0.0
        for j in range(d):
            rho = X[:, j] @ r + z[j] * w[j]
            new = np.sign(rho) * max(abs(rho) - lam, 0.0) / z[j]
            change = new - w[j]
            if change != 0.0:
                r -= X[:, j] * change
                w[j] = new
                biggest = max(biggest, abs(change))
        if biggest < tol:
            break
    return w
```
Each coordinate update costs $O(n)$ thanks to the running residual, so a sweep costs $O(nd)$, the same as one gradient. The KKT
conditions are a better test than comparing with another solver: they certify optimality directly. For the correlated pair of
columns 4 and 5, the lasso will usually keep one and drop or shrink the other, an example of why its selections should not be
over-interpreted.
:::
:::

:::exercise [hard] Bias and variance of k-NN regression
Write `knn_bias_variance(k, n, R, sigma, seed)` that estimates the squared bias and the variance of 1-D k-NN regression for the
true function $f(x) = \sin(2\pi x)$. With `rng = np.random.default_rng(seed)`, repeat `R` times: draw `x = rng.uniform(0, 1, n)`
and `y = f(x) + sigma * rng.normal(size=n)` (in that order), and predict at the 50 test points `np.linspace(0.05, 0.95, 50)` with
the mean of the `k` nearest training targets. Return `(bias2, variance)`, each averaged over the test points.

```python starter
import numpy as np

def knn_bias_variance(k, n, R, sigma, seed):
    pass
```

```python tests
import numpy as np
b1, v1 = knn_bias_variance(1, 50, 300, 0.3, 0)
b5, v5 = knn_bias_variance(5, 50, 300, 0.3, 0)
b9, v9 = knn_bias_variance(9, 50, 300, 0.3, 0)
b15, v15 = knn_bias_variance(15, 50, 300, 0.3, 0)
b20, v20 = knn_bias_variance(20, 50, 300, 0.3, 0)
b40, v40 = knn_bias_variance(40, 50, 300, 0.3, 0)
assert v1 > v5 > v15, f"variance should fall as k grows: {v1:.4f}, {v5:.4f}, {v15:.4f}"
assert b1 < b9 < b20 < b40, f"bias should grow with k: {b1:.4f}, {b9:.4f}, {b20:.4f}, {b40:.4f}"
assert abs(v1 - 0.09) < 0.02, "1-NN copies one noisy label: its variance is about sigma^2 = 0.09"
assert b40 > 0.2, "40 of 50 neighbours average over most of a period of the sine: heavy bias"
```

:::hint
Store the predictions in an `(R, 50)` array. For each repetition use the distance matrix `np.abs(xt[:, None] - x[None, :])`,
take `np.argsort(..., axis=1)[:, :k]`, and average `y` over those indices. Then `bias2 = mean((preds.mean(0) - f(xt))**2)` and
`variance = mean(preds.var(0))`. Why is 1-NN's variance close to $\sigma^2$? Its prediction is one training label, which carries
one full dose of noise, plus a little extra from *which* point happens to be nearest.
:::

:::solution
```python
import numpy as np

def knn_bias_variance(k, n, R, sigma, seed):
    rng = np.random.default_rng(seed)
    f = lambda x: np.sin(2 * np.pi * x)
    xt = np.linspace(0.05, 0.95, 50)
    preds = np.empty((R, len(xt)))
    for r in range(R):
        x = rng.uniform(0, 1, n)
        y = f(x) + sigma * rng.normal(size=n)
        idx = np.argsort(np.abs(xt[:, None] - x[None, :]), axis=1)[:, :k]
        preds[r] = y[idx].mean(axis=1)
    bias2 = np.mean((preds.mean(axis=0) - f(xt)) ** 2)
    variance = np.mean(preds.var(axis=0))
    return bias2, variance
```
Averaging $k$ noisy labels divides the noise variance by about $k$, so the variance falls roughly like $\sigma^2/k$. But the $k$
neighbours spread over a wider stretch of $x$ as $k$ grows, and averaging $f$ over that stretch flattens the peaks of the sine:
the bias grows. The best $k$ balances the two, which is the bias-variance trade-off with $1/k$ playing the role of capacity.
If you print the variance for $k = 40$ you will see it creep up again slightly: when the neighbourhood covers most of the
interval, *which* $x$ values happen to fall inside it changes the average of $f$ noticeably from one training set to the next.
The simple "variance falls like $\sigma^2/k$" picture holds only while the neighbourhood is small.
:::
:::

:::summary
- **Underfitting** shows as high training error; **overfitting** as low training error with a large **generalisation gap**. Test error is typically U-shaped in model **capacity**.
- For squared loss, expected test error = **noise** + **bias²** + **variance**: bias from wrong assumptions, variance from sensitivity to the particular training set.
- **Ridge regression** adds $\lambda\lVert\mathbf{w}\rVert^2$; it is the MAP estimate under a Gaussian prior. Centre to leave the intercept unpenalised, and standardise the features.
- The **lasso** adds $\lambda\lVert\mathbf{w}\rVert_1$ and sets weights exactly to zero; coordinate descent with **soft-thresholding** $S(\rho, \lambda)$ fits it.
- Choose $\lambda$ by **k-fold cross-validation** on the training data (logarithmic grid, preprocessing inside the folds, optionally the one-standard-error rule), refit on all training data, and test once.
- **Learning curves**, **early stopping**, more data and model averaging are further ways to diagnose and control variance.
:::
