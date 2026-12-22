---
title: "Linear regression"
minutes: 85
objectives:
  - "Write linear regression as a model, a loss and an optimiser, and derive squared loss from maximum likelihood under Gaussian noise"
  - "Derive the gradient and the normal equations of the mean squared error, and solve them stably"
  - "Implement batch and mini-batch gradient descent for linear regression and choose a safe step size"
  - "Explain why feature scaling speeds up gradient descent, and convert scaled weights back to original units"
  - "Fit curves and categorical effects with basis functions, and judge a fit with residuals and R²"
---

An estate agent has the floor area, the number of bedrooms and the age of 200 recently sold flats, and
their prices. A new flat comes on the market: 95 square metres, 2 bedrooms, 12 years old. What should
the asking price be, and how much does one extra bedroom add, *holding area and age fixed*? Linear
regression answers both questions at once. It is the oldest learning algorithm in this module (Gauss
and Legendre used it two centuries ago to predict planetary orbits), it is still the first thing a
careful analyst tries, and every idea in it (a model, a loss, a gradient, a step size) reappears in
logistic regression, support vector machines and neural networks. You met its linear algebra in
math-221; this lesson adds the learning view: where the loss comes from, how to optimise it by
gradient descent when there are millions of examples, and how to make that optimisation fast.

## The model and where squared loss comes from

A **linear regression** model predicts a number as a weighted sum of the features plus a constant:

$$
\hat y = h_{\mathbf{w}, b}(\mathbf{x}) = w_1 x_1 + w_2 x_2 + \dots + w_d x_d + b = \mathbf{w}^\top\mathbf{x} + b .
$$

The $w_j$ are the **weights** (or **coefficients**) and $b$ is the **bias** (or **intercept**). A
standard trick removes $b$ as a special case: add a feature that is always $1$, so
$\mathbf{x} \to (1, x_1, \dots, x_d)$ and $\mathbf{w} \to (b, w_1, \dots, w_d)$. Then
$\hat y = \mathbf{w}^\top\mathbf{x}$, and for the whole data set $\hat{\mathbf{y}} = X\mathbf{w}$, where
the first column of the design matrix $X$ is all ones. From now on we assume that column is there.

The weight $w_j$ has a clean meaning: it is the change in the prediction when $x_j$ rises by one unit
*and every other feature stays fixed*. That "holding the others fixed" is what makes regression more
useful than looking at one feature at a time.

The loss is the **mean squared error** (**MSE**):

$$
L(\mathbf{w}) = \frac{1}{n}\sum_{i=1}^{n}\big(\mathbf{w}^\top\mathbf{x}_i - y_i\big)^2 = \frac1n\lVert X\mathbf{w} - \mathbf{y}\rVert^2 .
$$

Why squares? Lesson 1 showed that squared loss asks for the *mean* of the label. There is also a
probabilistic reason. Suppose the data really are generated as

$$
y_i = \mathbf{w}^\top\mathbf{x}_i + \varepsilon_i, \qquad \varepsilon_i \sim \mathcal{N}(0, \sigma^2) \text{ independently}.
$$

Then $y_i$ given $\mathbf{x}_i$ is normal with mean $\mathbf{w}^\top\mathbf{x}_i$, and the **likelihood**
of the weights (math-222) is the product of the normal densities:

$$
p(\mathbf{y} \mid X, \mathbf{w}) = \prod_{i=1}^{n} \frac{1}{\sqrt{2\pi\sigma^2}} \exp\!\left(-\frac{(y_i - \mathbf{w}^\top\mathbf{x}_i)^2}{2\sigma^2}\right).
$$

Taking logs turns the product into a sum:

$$
\log p(\mathbf{y} \mid X, \mathbf{w}) = -\frac{n}{2}\log(2\pi\sigma^2) - \frac{1}{2\sigma^2}\sum_{i=1}^{n}(y_i - \mathbf{w}^\top\mathbf{x}_i)^2 .
$$

The first term does not depend on $\mathbf{w}$, and the second is $-\tfrac{n}{2\sigma^2}L(\mathbf{w})$.
So **maximising the likelihood is exactly minimising the mean squared error**. Squared loss is the right
loss when the noise is Gaussian. When it is not (when a few labels are wildly wrong, say) other losses
do better; one of the exercises builds such a robust regression.

## The closed-form solution

$L(\mathbf{w})$ is a quadratic function of $\mathbf{w}$. Expand it:

$$
L(\mathbf{w}) = \frac1n\big(\mathbf{w}^\top X^\top X\mathbf{w} - 2\mathbf{y}^\top X\mathbf{w} + \mathbf{y}^\top\mathbf{y}\big).
$$

Using the gradient rules from math-223 ($\nabla_{\mathbf{w}}\, \mathbf{w}^\top A\mathbf{w} = 2A\mathbf{w}$
for symmetric $A$, and $\nabla_{\mathbf{w}}\,\mathbf{c}^\top\mathbf{w} = \mathbf{c}$):

$$
\nabla L(\mathbf{w}) = \frac{2}{n}\big(X^\top X\mathbf{w} - X^\top\mathbf{y}\big) = \frac{2}{n}X^\top(X\mathbf{w} - \mathbf{y}).
$$

Read the last form aloud: the gradient is the residual vector $X\mathbf{w} - \mathbf{y}$, pushed back
through $X^\top$, so each weight is nudged in proportion to how its feature correlates with the
current errors. The Hessian is $\nabla^2 L = \frac{2}{n}X^\top X$, which is positive semidefinite
($\mathbf{v}^\top X^\top X\mathbf{v} = \lVert X\mathbf{v}\rVert^2 \ge 0$), so $L$ is **convex**
(math-223) and every point with zero gradient is a global minimum. Setting the gradient to zero gives
the **normal equations**:

$$
X^\top X\,\hat{\mathbf{w}} = X^\top\mathbf{y}.
$$

If the columns of $X$ are linearly independent, $X^\top X$ is invertible and the solution is unique.
In code, never form the inverse: use `np.linalg.lstsq`, which works through the SVD (math-221 lesson 7
explains why that is more accurate than solving the normal equations directly).

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 200
area = rng.uniform(40, 200, n)                 # m^2
beds = rng.integers(1, 6, n).astype(float)     # 1..5
age = rng.uniform(0, 50, n)                    # years
price = 50 + 1.8 * area + 10 * beds - 0.8 * age + rng.normal(0, 15, n)   # thousands

X = np.column_stack([np.ones(n), area, beds, age])
w, *_ = np.linalg.lstsq(X, price, rcond=None)
print("fitted [bias, area, beds, age]:", w.round(3))
print("true   [bias, area, beds, age]: [50, 1.8, 10, -0.8]")
print("training MSE:", round(np.mean((X @ w - price) ** 2), 1), " (noise variance is 15^2 = 225)")

new_flat = np.array([1, 95, 2, 12])
print("predicted price of the new flat:", round(new_flat @ w, 1), "thousand")
```

The fitted weights are close to the true ones, and one more bedroom adds about 9 thousand once area and
age are held fixed. The training MSE comes out a little *below* the noise variance of 225: the fitted line
is tuned to these particular 200 points, which is lesson 1's optimism about training error in a mild
form.

## Gradient descent for linear regression

If you have the normal equations, why optimise iteratively? Because solving them costs about
$O(nd^2 + d^3)$ operations and needs all the data in memory at once. With a million features, or a
billion examples arriving in a stream, or a loss that has no closed form (every other model in this
module), you need **gradient descent** (math-223 lesson 5):

$$
\mathbf{w}_{k+1} = \mathbf{w}_k - \eta\,\nabla L(\mathbf{w}_k) = \mathbf{w}_k - \frac{2\eta}{n}X^\top(X\mathbf{w}_k - \mathbf{y}).
$$

For a quadratic loss the safe step sizes are known exactly. If $\lambda_{\max}$ is the largest
eigenvalue of the Hessian $H = \frac{2}{n}X^\top X$, gradient descent converges for
$0 < \eta < 2/\lambda_{\max}$, and $\eta = 1/\lambda_{\max}$ is a good default. How fast it converges
depends on the **condition number** $\kappa = \lambda_{\max}/\lambda_{\min}$: the error shrinks roughly
by a factor $(1 - 1/\kappa)$ per step, so you need on the order of $\kappa$ steps.

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 200
area = rng.uniform(40, 200, n)
beds = rng.integers(1, 6, n).astype(float)
age = rng.uniform(0, 50, n)
price = 50 + 1.8 * area + 10 * beds - 0.8 * age + rng.normal(0, 15, n)
X = np.column_stack([np.ones(n), area, beds, age])

def gradient_descent(X, y, eta, steps):
    w = np.zeros(X.shape[1])
    for _ in range(steps):
        w -= eta * (2 / len(y)) * X.T @ (X @ w - y)
    return w

H = 2 / n * X.T @ X
lam = np.linalg.eigvalsh(H)
print("Hessian eigenvalues:", lam.round(3))
print("condition number: %.0f" % (lam.max() / lam.min()))
for steps in [100, 1000, 10000, 100000]:
    w = gradient_descent(X, price, 1 / lam.max(), steps)
    print(f"{steps:6d} steps: w = {w.round(3)}, MSE = {np.mean((X @ w - price) ** 2):.1f}")
```

After 100,000 steps the weights are still far from the least-squares answer. The condition number is in
the hundreds of thousands, so gradient descent crawls. The reason is visible in the eigenvalues: the area
feature takes values in the hundreds, so the loss is extremely steep in that direction, and the safe step
size, set by the steepest direction, is far too small for the shallow directions (the bias and the
bedrooms).

## Feature scaling: making the valley round

The fix is to put all features on the same scale. **Standardisation** replaces each feature (not the
column of ones) by $z_j = (x_j - \mu_j)/\sigma_j$, where $\mu_j$ and $\sigma_j$ are its training mean and
standard deviation. After centring, the column of ones is orthogonal to every other column, and after
dividing by $\sigma_j$ every feature has the same spread. The Hessian becomes close to a multiple of the
identity, the contours of the loss become nearly circular, and gradient descent walks almost straight to
the bottom.

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 200
area = rng.uniform(40, 200, n)
beds = rng.integers(1, 6, n).astype(float)
age = rng.uniform(0, 50, n)
price = 50 + 1.8 * area + 10 * beds - 0.8 * age + rng.normal(0, 15, n)
F = np.column_stack([area, beds, age])           # raw features, no ones column

mu, sd = F.mean(axis=0), F.std(axis=0)
Z = np.column_stack([np.ones(n), (F - mu) / sd])

lam = np.linalg.eigvalsh(2 / n * Z.T @ Z)
print("Hessian eigenvalues after scaling:", lam.round(3))
print("condition number: %.2f" % (lam.max() / lam.min()))

v = np.zeros(4)
for k in range(1, 51):
    v -= (1 / lam.max()) * (2 / n) * Z.T @ (Z @ v - price)
    if k in (1, 5, 10, 20, 50):
        print(f"step {k:2d}: MSE = {np.mean((Z @ v - price) ** 2):.3f}")

# convert back to weights on the original features
w_feat = v[1:] / sd
w_bias = v[0] - np.sum(v[1:] * mu / sd)
print("weights in original units [bias, area, beds, age]:", np.r_[w_bias, w_feat].round(3))
```

The condition number drops from hundreds of thousands to about 1.4, and twenty steps reach the
least-squares MSE. The conversion back follows from substituting $z_j = (x_j - \mu_j)/\sigma_j$ into
$v_0 + \sum_j v_j z_j$:

$$
v_0 + \sum_j v_j\frac{x_j - \mu_j}{\sigma_j} = \underbrace{\Big(v_0 - \sum_j \frac{v_j\mu_j}{\sigma_j}\Big)}_{b} + \sum_j \underbrace{\frac{v_j}{\sigma_j}}_{w_j}x_j .
$$

The model is the same function either way; scaling only changes how easy it is to find.

:::example Linear regression by gradient descent, checked against the exact answer
**Problem.** Write a reusable `fit_linear_gd` that standardises the features, runs gradient descent with
the step size $1/\lambda_{\max}$, stops when the gradient is tiny, and returns weights in the original
units. Check it against `lstsq`.

**Plan.** Combine the three pieces above: scaling, the update, and the conversion back. Use the norm of
the gradient as the stopping test, as in math-223.

**Solution.**

```python run
import numpy as np

def fit_linear_gd(F, y, tol=1e-8, max_steps=10_000):
    n = len(y)
    mu, sd = F.mean(axis=0), F.std(axis=0)
    sd = np.where(sd == 0, 1.0, sd)
    Z = np.column_stack([np.ones(n), (F - mu) / sd])
    eta = 1 / np.linalg.eigvalsh(2 / n * Z.T @ Z).max()
    v = np.zeros(Z.shape[1])
    for step in range(max_steps):
        g = (2 / n) * Z.T @ (Z @ v - y)
        if np.linalg.norm(g) < tol:
            break
        v -= eta * g
    w = v[1:] / sd
    b = v[0] - np.sum(v[1:] * mu / sd)
    return b, w, step

rng = np.random.default_rng(42)
F = rng.normal(size=(500, 5)) * [1, 10, 100, 0.1, 1000]      # wildly different scales
y = F @ np.array([2.0, -0.3, 0.01, 5.0, 0.002]) + 7 + rng.normal(0, 0.5, 500)

b, w, steps = fit_linear_gd(F, y)
exact, *_ = np.linalg.lstsq(np.column_stack([np.ones(500), F]), y, rcond=None)
print("steps taken:", steps)
print("GD     :", np.r_[b, w].round(5))
print("lstsq  :", exact.round(5))
print("max difference:", np.abs(np.r_[b, w] - exact).max())
```

1. The features differ in scale by a factor of $10^4$; standardising makes the Hessian well conditioned.
2. The loop stops once $\lVert\nabla L\rVert < 10^{-8}$, a point where the normal equations hold to high
   accuracy.
3. The weights are mapped back to original units before returning, so the caller never sees $Z$.

**Check.** The two answers agree to about seven decimal places after only about a dozen steps. Without the scaling,
the same loop would need millions of steps on this data.
:::

## Stochastic gradient descent

Each full gradient touches all $n$ examples. When $n$ is in the millions, **mini-batch stochastic
gradient descent** (SGD) estimates the gradient from a random batch $B$ of, say, 32 examples:

$$
\mathbf{w} \leftarrow \mathbf{w} - \eta_t\,\frac{2}{|B|}X_B^\top(X_B\mathbf{w} - \mathbf{y}_B).
$$

The batch gradient is an unbiased estimate of the full one, so on average each step goes the right way,
but it is noisy and does not vanish at the minimum. A **decaying learning rate** such as
$\eta_t = \eta_0/(1 + t/T)$ shrinks the steps so the iterates settle down. One pass through the shuffled
data is an **epoch**.

```python run
import numpy as np

rng = np.random.default_rng(1)
n, d = 20_000, 4
Z = np.column_stack([np.ones(n), rng.normal(size=(n, d))])
w_true = np.array([3.0, 1.0, -2.0, 0.5, 4.0])
y = Z @ w_true + rng.normal(0, 1.0, n)

w = np.zeros(d + 1)
batch, eta0 = 32, 0.05
for epoch in range(5):
    order = rng.permutation(n)
    eta = eta0 / (1 + epoch)
    for start in range(0, n, batch):
        idx = order[start:start + batch]
        g = 2 / len(idx) * Z[idx].T @ (Z[idx] @ w - y[idx])
        w -= eta * g
    print(f"epoch {epoch}: MSE = {np.mean((Z @ w - y) ** 2):.4f}, w = {w.round(3)}")

exact, *_ = np.linalg.lstsq(Z, y, rcond=None)
print("least squares MSE:", round(np.mean((Z @ exact - y) ** 2), 4))
```

After one epoch, which costs about as much as a *single* full-gradient step plus bookkeeping, SGD is
already near the optimum: it took about 600 small steps instead of one. This is why SGD and its
descendants (momentum, Adam, from math-223) train practically every large model.

## Beyond straight lines: basis functions and judging the fit

"Linear" regression means linear in the *weights*, not in the inputs. You may transform the inputs
however you like with **basis functions** $\phi_j(\mathbf{x})$ and fit
$\hat y = \sum_j w_j\phi_j(\mathbf{x})$ by exactly the same least squares. Common choices:

* **Polynomial features** $1, x, x^2, \dots, x^p$ for curved relationships.
* **Interactions** $x_1 x_2$ when the effect of one feature depends on another.
* **One-hot encoding** for a categorical feature with $K$ values: $K - 1$ indicator columns (one value is
  the reference level absorbed by the bias; using all $K$ alongside the ones column makes the columns
  linearly dependent, so $X^\top X$ is singular).
* **Logs** of quantities that act multiplicatively, such as incomes or prices.

To judge a fit, look at the **residuals** $r_i = y_i - \hat y_i$. If the model is right, they look like
structureless noise. A curve in the residuals plotted against a feature means a missing nonlinear term;
a funnel shape means the noise grows with the prediction. A one-number summary is the **coefficient of
determination**

$$
R^2 = 1 - \frac{\sum_i (y_i - \hat y_i)^2}{\sum_i (y_i - \bar y)^2},
$$

the fraction of the label's variance that the model explains: $1$ is a perfect fit and $0$ is no better
than predicting the mean $\bar y$ (on held-out data it can even be negative).

:::example Electricity demand against temperature
**Problem.** Daily electricity demand is high on cold days (heating) and on hot days (air conditioning).
Fit demand against temperature, first with a straight line and then with a quadratic, and decide which
model is adequate.

**Plan.** Simulate a U-shaped relationship, fit both models with `lstsq`, compare $R^2$ on held-out days,
and look at the residuals.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(7)
T = rng.uniform(-5, 40, 300)                                 # daily mean temperature, deg C
demand = 400 + 0.9 * (T - 18) ** 2 + rng.normal(0, 25, 300)  # MWh
tr, te = np.arange(200), np.arange(200, 300)

def design(T, degree):
    return np.column_stack([T ** p for p in range(degree + 1)])

def r2(y, yhat):
    return 1 - np.sum((y - yhat) ** 2) / np.sum((y - y.mean()) ** 2)

fig, axes = plt.subplots(1, 2, figsize=(10, 3.5))
for ax, deg in zip(axes, [1, 2]):
    w, *_ = np.linalg.lstsq(design(T[tr], deg), demand[tr], rcond=None)
    res = demand[tr] - design(T[tr], deg) @ w
    print(f"degree {deg}: test R^2 = {r2(demand[te], design(T[te], deg) @ w):.3f}")
    ax.scatter(T[tr], res, s=8)
    ax.axhline(0, color="k", lw=0.8)
    ax.set_title(f"residuals, degree {deg}")
    ax.set_xlabel("temperature")
plt.tight_layout()
plt.show()
```

1. The design matrix for degree $p$ has columns $1, T, \dots, T^p$; the fit is ordinary least squares.
2. The straight line explains only a small part of the variance, and its residuals form a clear U: the
   model is missing curvature.
3. The quadratic's test $R^2$ is high and its residuals are a flat band around zero.

**Check.** The true relationship is quadratic, and the quadratic model recovers it; the residual plot
would have told you so even without knowing the truth. Fitting degree 10 instead would not help and could
hurt, which is lesson 4's topic.
:::

:::warning Common mistakes
1. **Forgetting the column of ones.** Without it the fitted plane is forced through the origin. If your
   predictions are systematically too high or too low, check the bias first.
2. **Inverting $X^\top X$.** `np.linalg.inv(X.T @ X) @ X.T @ y` squares the condition number and loses
   accuracy, and it fails outright when columns are dependent. Use `np.linalg.lstsq`.
3. **Gradient descent on unscaled features.** It converges, eventually, but the step size is limited by the
   steepest direction. Standardise first; then report weights in original units.
4. **A step size that is too big.** If the loss *grows* during gradient descent, $\eta$ exceeds
   $2/\lambda_{\max}$. Halve it, or compute $\lambda_{\max}$.
5. **Reading weights as importance.** A weight's size depends on its feature's units, and when features
   are strongly correlated, individual weights become unstable even though predictions are fine. Compare
   standardised weights, and be careful with causal language: "holding the others fixed" describes the
   model, not necessarily the world.
6. **Including all $K$ one-hot columns with a bias.** They sum to the column of ones, so the design matrix
   is rank-deficient. Drop one level.
:::

:::quiz Quick check
- q: "The gradient of $L(\\mathbf{w}) = \\frac1n\\lVert X\\mathbf{w} - \\mathbf{y}\\rVert^2$ is"
  options: ["$\\frac{2}{n}X^\\top(X\\mathbf{w} - \\mathbf{y})$", "$\\frac{2}{n}(X\\mathbf{w} - \\mathbf{y})$", "$\\frac{2}{n}X(X^\\top\\mathbf{w} - \\mathbf{y})$", "$\\frac{1}{n}X^\\top X$"]
  answer: A
  solution: |
    1. By the chain rule the derivative of $\lVert\mathbf{r}\rVert^2$ is $2\mathbf{r}$, and $\mathbf{r} = X\mathbf{w} - \mathbf{y}$ has Jacobian $X$, so the gradient is $\frac{2}{n}X^\top\mathbf{r}$: **A**.
    2. B has the wrong shape: it is a vector of length $n$, but the gradient must have one entry per weight.
    3. C applies $X$ the wrong way round and does not even have matching shapes for a non-square $X$.
    4. D is (half) the Hessian, not the gradient.
- q: "Under which assumption is minimising squared error the same as maximum likelihood?"
  options: ["The features are normally distributed", "The noise on the labels is independent, normal, with constant variance", "The weights are normally distributed", "There are more examples than features"]
  answer: B
  solution: |
    1. The log-likelihood of independent normal noise with fixed variance is a constant minus the sum of squared residuals over $2\sigma^2$: **B**.
    2. A is wrong: nothing is assumed about how the features are distributed.
    3. C describes a *prior* on the weights; combined with B it leads to ridge regression (lesson 4), not to plain least squares.
    4. D is needed for a unique solution, not for the equivalence.
- q: "Gradient descent on unscaled housing features converges very slowly. Which changes help? Select all that apply."
  type: multi
  options: ["Standardise each feature to mean 0 and standard deviation 1", "Use the step size $1/\\lambda_{\\max}$ of the Hessian", "Multiply the learning rate by 1,000", "Solve the normal equations with `lstsq` instead"]
  answer: [A, B, D]
  solution: |
    1. A reduces the condition number, which is what governs the speed: true.
    2. B gives the largest step that is reliably safe; a smaller hand-picked step would be even slower: true.
    3. C is false: the step size is already capped by the steepest direction; a much larger step makes the iterates diverge along it.
    4. D is true: for a problem of this size the closed form is exact and fast. Gradient descent is for when it is not available or too expensive.
- q: "A model's $R^2$ on the test set is $-0.2$. What does that mean?"
  options: ["The model explains 20% of the variance, in the opposite direction", "The model predicts worse than always predicting the mean of the test labels", "There is a bug: $R^2$ cannot be negative", "The model is overfitted by exactly 20%"]
  answer: B
  solution: |
    1. $R^2 = 1 - \mathrm{SS}_{\text{res}}/\mathrm{SS}_{\text{tot}}$; it is negative exactly when the model's squared error exceeds that of the constant prediction $\bar y$: **B**.
    2. C is wrong: on training data with an intercept, least squares guarantees $R^2 \ge 0$, but on new data nothing does.
    3. A and D give the number a meaning it does not have.
:::

## Exercises

:::exercise [easy] The bias trick
Write `add_bias(X)` that returns a new matrix with a column of ones in front of `X`, and `predict(w, X)` that
returns the predictions $X\mathbf{w}$ of a model whose `w[0]` is the bias (so `predict` must call `add_bias`).

```python starter
import numpy as np

def add_bias(X):
    pass

def predict(w, X):
    pass
```

```python tests
import numpy as np
X = np.array([[2.0, 3.0], [4.0, 5.0]])
A = add_bias(X)
assert A.shape == (2, 3) and np.all(A[:, 0] == 1), "first column should be ones"
assert np.array_equal(A[:, 1:], X), "the original features follow unchanged"
assert np.allclose(predict(np.array([1.0, 2.0, -1.0]), X), [2.0, 4.0]), "1 + 2*2 - 3 = 2 and 1 + 8 - 5 = 4"
assert X.shape == (2, 2), "do not modify X in place"
```

:::solution
```python
import numpy as np

def add_bias(X):
    return np.column_stack([np.ones(len(X)), X])

def predict(w, X):
    return add_bias(X) @ w
```
`np.column_stack` builds a new array, so the caller's `X` is untouched. With the ones column in place, the
bias is just another weight and every formula in the lesson applies without special cases.
:::
:::

:::exercise [easy] Loss and gradient
Write `mse_and_grad(w, X, y)` returning the pair `(L, g)`: the mean squared error
$\frac1n\lVert X\mathbf{w} - \mathbf{y}\rVert^2$ and its gradient $\frac2n X^\top(X\mathbf{w} - \mathbf{y})$.

```python starter
import numpy as np

def mse_and_grad(w, X, y):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X = rng.normal(size=(30, 4)); y = rng.normal(size=30); w = rng.normal(size=4)
L, g = mse_and_grad(w, X, y)
assert np.isclose(L, np.mean((X @ w - y) ** 2))
eps = 1e-6
num = np.array([(mse_and_grad(w + eps * e, X, y)[0] - mse_and_grad(w - eps * e, X, y)[0]) / (2 * eps) for e in np.eye(4)])
assert np.allclose(g, num, atol=1e-6), "gradient should match a finite-difference check"
w_ls = np.linalg.lstsq(X, y, rcond=None)[0]
assert np.allclose(mse_and_grad(w_ls, X, y)[1], 0, atol=1e-10), "gradient is zero at the least-squares solution"
```

:::solution
```python
import numpy as np

def mse_and_grad(w, X, y):
    r = X @ w - y
    return np.mean(r ** 2), 2 / len(y) * X.T @ r
```
Computing the residual once and reusing it for both outputs halves the work. The test checks the gradient
the way you should check every hand-derived gradient: against central differences
$(L(\mathbf{w} + \epsilon\mathbf{e}_j) - L(\mathbf{w} - \epsilon\mathbf{e}_j))/2\epsilon$.
:::
:::

:::exercise [medium] Gradient descent with a loss history
Write `fit_gd(X, y, eta, steps)` that starts at $\mathbf{w} = \mathbf{0}$, takes `steps` gradient-descent steps
on the MSE, and returns `(w, history)` where `history` is a list of the MSE **before** each step (so it has
length `steps`). `X` already contains a ones column. Then, in a comment, say what `history` looks like when
`eta` is larger than $2/\lambda_{\max}$.

```python starter
import numpy as np

def fit_gd(X, y, eta, steps):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
X = np.column_stack([np.ones(100), rng.normal(size=(100, 3))])
y = X @ np.array([1.0, 2.0, -1.0, 0.5]) + 0.1 * rng.normal(size=100)
lam = np.linalg.eigvalsh(2 / 100 * X.T @ X).max()
w, h = fit_gd(X, y, 1 / lam, 500)
assert len(h) == 500, "one history entry per step"
assert np.isclose(h[0], np.mean(y ** 2)), "first entry is the loss at w = 0"
assert all(a >= b - 1e-12 for a, b in zip(h, h[1:])), "with a safe step the loss never increases"
assert np.allclose(w, np.linalg.lstsq(X, y, rcond=None)[0], atol=1e-6), "should reach the least-squares weights"
_, h2 = fit_gd(X, y, 2.2 / lam, 50)
assert h2[-1] > h2[0], "a step above 2/lambda_max should make the loss grow"
```

:::hint
Inside the loop: compute the residual `r = X @ w - y`, append `np.mean(r**2)` to the history, then update
`w -= eta * 2 / n * X.T @ r`.
:::

:::solution
```python
import numpy as np

def fit_gd(X, y, eta, steps):
    n = len(y)
    w = np.zeros(X.shape[1])
    history = []
    for _ in range(steps):
        r = X @ w - y
        history.append(np.mean(r ** 2))
        w = w - eta * 2 / n * X.T @ r
    return w, history

# With eta > 2/lambda_max the component of the error along the top eigenvector is
# multiplied by |1 - eta*lambda_max| > 1 each step, so the history grows geometrically,
# typically oscillating in sign along that direction: the loss explodes.
```
On a quadratic, gradient descent multiplies the error along each eigenvector $\mathbf{u}_j$ of the Hessian
by $(1 - \eta\lambda_j)$ per step. All factors have size below 1 exactly when $\eta < 2/\lambda_{\max}$, which
is why the history is a reliable diagnostic: a loss that goes up is a step size that is too big.
:::
:::

:::exercise [medium] The coefficient of determination
Write `r2_score(y, y_hat)` computing $R^2 = 1 - \sum(y - \hat y)^2/\sum(y - \bar y)^2$. Then show, with the
tests, that for least squares *with an intercept*, the training $R^2$ equals the squared correlation between
$\mathbf{y}$ and $\hat{\mathbf{y}}$.

```python starter
import numpy as np

def r2_score(y, y_hat):
    pass
```

```python tests
import numpy as np
y = np.array([1.0, 2.0, 3.0, 4.0])
assert np.isclose(r2_score(y, y), 1.0), "a perfect fit has R^2 = 1"
assert np.isclose(r2_score(y, np.full(4, 2.5)), 0.0), "predicting the mean gives R^2 = 0"
assert r2_score(y, y[::-1]) < 0, "worse than the mean gives a negative R^2"
rng = np.random.default_rng(2)
X = np.column_stack([np.ones(80), rng.normal(size=(80, 2))])
yy = X @ np.array([1.0, 2.0, 0.5]) + rng.normal(size=80)
yh = X @ np.linalg.lstsq(X, yy, rcond=None)[0]
assert np.isclose(r2_score(yy, yh), np.corrcoef(yy, yh)[0, 1] ** 2), "training R^2 = squared correlation"
```

:::hint
Two sums and one division. For the identity, recall from math-221 that the least-squares residual is
orthogonal to every column of $X$, including the ones column, so the residuals sum to zero and are
orthogonal to $\hat{\mathbf{y}}$.
:::

:::solution
```python
import numpy as np

def r2_score(y, y_hat):
    ss_res = np.sum((y - y_hat) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    return 1 - ss_res / ss_tot
```
Why the identity holds: write $\mathbf{y} = \hat{\mathbf{y}} + \mathbf{r}$. Orthogonality to the ones column
gives $\bar{\hat y} = \bar y$, and orthogonality to $\hat{\mathbf{y}}$ splits the total sum of squares into
$\mathrm{SS}_{\text{tot}} = \lVert\hat{\mathbf{y}} - \bar y\rVert^2 + \lVert\mathbf{r}\rVert^2$. Then
$R^2 = \lVert\hat{\mathbf{y}} - \bar y\rVert^2/\mathrm{SS}_{\text{tot}}$, and the squared correlation
$\big((\mathbf{y} - \bar y)^\top(\hat{\mathbf{y}} - \bar y)\big)^2/(\mathrm{SS}_{\text{tot}}\lVert\hat{\mathbf{y}} - \bar y\rVert^2)$
simplifies to the same thing because $(\mathbf{y} - \bar y)^\top(\hat{\mathbf{y}} - \bar y) = \lVert\hat{\mathbf{y}} - \bar y\rVert^2$.
This is where the name "R squared" comes from. Without an intercept, or on test data, the identity fails.
:::
:::

:::exercise [hard] Mini-batch SGD with a schedule
Write `fit_sgd(X, y, eta0, epochs, batch, seed)` for the MSE, starting from zero weights. Create
`rng = np.random.default_rng(seed)`; in epoch $e$ (from 0) shuffle with `rng.permutation(n)`, walk through the
shuffled indices `batch` at a time (the last batch may be smaller), and use the learning rate
$\eta_0/(1 + e)$. Average the gradient over the actual batch size. Return the weights. `X` contains a ones
column and its features are already standardised.

```python starter
import numpy as np

def fit_sgd(X, y, eta0, epochs, batch, seed):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
n = 3000
X = np.column_stack([np.ones(n), rng.normal(size=(n, 3))])
y = X @ np.array([2.0, -1.0, 0.5, 3.0]) + rng.normal(0, 0.5, n)
w_ls = np.linalg.lstsq(X, y, rcond=None)[0]
L = lambda w: np.mean((X @ w - y) ** 2)
for seed in (0, 1):
    w = fit_sgd(X, y, 0.05, 20, 32, seed)
    assert w.shape == (4,)
    assert L(w) - L(w_ls) < 1e-3, f"seed {seed}: excess loss {L(w) - L(w_ls):.2e} too large"
wa = fit_sgd(X, y, 0.1, 3, n, 0); wb = fit_sgd(X, y, 0.1, 3, n, 9)
assert np.allclose(wa, wb), "with one batch of all n points the shuffling must not change the result"
w7 = fit_sgd(X[:7], y[:7], 0.05, 2, 3, 0)
assert np.all(np.isfinite(w7)), "batches of 3, 3, 1 must all work"
```

:::hint
`for start in range(0, n, batch): idx = order[start:start + batch]`. The gradient on that batch is
`2 / len(idx) * X[idx].T @ (X[idx] @ w - y[idx])`. With a full batch, the result must not depend on the
order of the examples, because a sum does not.
:::

:::solution
```python
import numpy as np

def fit_sgd(X, y, eta0, epochs, batch, seed):
    rng = np.random.default_rng(seed)
    n = len(y)
    w = np.zeros(X.shape[1])
    for e in range(epochs):
        eta = eta0 / (1 + e)
        order = rng.permutation(n)
        for start in range(0, n, batch):
            idx = order[start:start + batch]
            Xb, yb = X[idx], y[idx]
            w = w - eta * 2 / len(idx) * Xb.T @ (Xb @ w - yb)
    return w
```
Shuffling every epoch keeps consecutive batches from repeating the same pattern; the decaying rate shrinks
the jitter that a noisy gradient causes near the minimum. Dividing by `len(idx)` rather than `batch` keeps
the small last batch from taking an oversized step. With `batch = n` the algorithm is plain gradient descent
with a decaying step, and the permutation has no effect, which the test uses as a sanity check.
:::
:::

:::exercise [hard] Robust regression with the Huber loss
A few wildly wrong labels can drag a least-squares line far off, because squares punish large residuals
enormously. The **Huber loss** is quadratic for small residuals and linear for large ones:

$$
\rho_\delta(r) = \begin{cases} \tfrac12 r^2 & |r| \le \delta \\ \delta\big(|r| - \tfrac12\delta\big) & |r| > \delta \end{cases},
\qquad \rho_\delta'(r) = \operatorname{clip}(r, -\delta, \delta).
$$

Write `huber_fit(X, y, delta, steps)` that minimises $\frac1n\sum_i \rho_\delta(\mathbf{x}_i^\top\mathbf{w} - y_i)$
by gradient descent from $\mathbf{w} = \mathbf{0}$, with step size $\eta = 1/\lambda_{\max}(X^\top X/n)$. `X` includes
a ones column.

```python starter
import numpy as np

def huber_fit(X, y, delta, steps):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
n = 200
x = rng.uniform(0, 10, n)
y = 2 + 3 * x + rng.normal(0, 1, n)
y[np.argsort(x)[-20:]] -= 40                       # 10% of labels badly wrong, all at large x
X = np.column_stack([np.ones(n), x])
w_ols = np.linalg.lstsq(X, y, rcond=None)[0]
w_hub = huber_fit(X, y, 1.0, 5000)
assert abs(w_ols[1] - 3) > 1.5, "sanity: least squares is ruined by the outliers"
assert abs(w_hub[1] - 3) < 0.3, f"Huber slope {w_hub[1]:.3f} should stay near 3"
clean = np.column_stack([np.ones(50), np.linspace(0, 1, 50)])
yc = clean @ np.array([1.0, 0.5])
assert np.allclose(huber_fit(clean, yc, 10.0, 20000), [1.0, 0.5], atol=1e-4), "with large delta Huber = least squares"
```

:::hint
The gradient is $\frac1n X^\top\operatorname{clip}(X\mathbf{w} - \mathbf{y}, -\delta, \delta)$: each residual's
influence is capped at $\delta$. Its Hessian, where it exists, is $\frac1n X^\top D X$ with $D$ diagonal and
entries 0 or 1, so it is never larger than $X^\top X/n$, which is why that step size is safe.
:::

:::solution
```python
import numpy as np

def huber_fit(X, y, delta, steps):
    n = len(y)
    eta = 1 / np.linalg.eigvalsh(X.T @ X / n).max()
    w = np.zeros(X.shape[1])
    for _ in range(steps):
        r = X @ w - y
        w = w - eta * X.T @ np.clip(r, -delta, delta) / n
    return w
```
In least squares a residual of 40 pulls on the line forty times as hard as a residual of 1. Under the Huber
loss its pull is capped at $\delta$, so twenty bad labels cannot outvote a hundred and eighty good ones. With
$\delta$ larger than every residual, the clip never acts and the loss is half the squared error, so the fit
is ordinary least squares. The Huber loss corresponds to maximum likelihood under noise with heavier tails
than the normal distribution; choosing the loss is choosing a noise model.
:::
:::

:::summary
- **Linear regression** predicts $\hat y = \mathbf{w}^\top\mathbf{x}$ (with a ones column for the bias); each weight is the effect of its feature with the others held fixed.
- Minimising **mean squared error** is **maximum likelihood** when the label noise is independent and Gaussian.
- The gradient is $\frac{2}{n}X^\top(X\mathbf{w} - \mathbf{y})$ and the loss is convex; setting the gradient to zero gives the **normal equations** $X^\top X\mathbf{w} = X^\top\mathbf{y}$. Solve them with `lstsq`, never with an explicit inverse.
- **Gradient descent** converges for $\eta < 2/\lambda_{\max}$ of the Hessian, in roughly $\kappa$ steps; **standardising** features makes $\kappa$ small, and the weights can be mapped back to original units.
- **Mini-batch SGD** with a decaying learning rate reaches a good solution in about one pass through huge data sets.
- **Basis functions** (polynomials, interactions, one-hot columns) keep the model linear in the weights; judge fits with **residual plots** and **$R^2$** on held-out data.
:::
