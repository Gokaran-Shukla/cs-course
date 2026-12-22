---
title: "Logistic regression and classification"
minutes: 85
objectives:
  - "Explain why least squares is a poor tool for classification and model class probabilities instead"
  - "Derive the cross-entropy loss of logistic regression from maximum likelihood, and its gradient"
  - "Fit logistic regression by gradient descent, interpret its weights as log-odds and draw its decision boundary"
  - "Recognise what happens on linearly separable data and why regularisation is needed"
  - "Extend the model to many classes with softmax regression"
---

A hospital wants to flag patients at risk of a complication from two measurements taken at admission. A
yes/no answer is not enough: a doctor will treat a 51% risk differently from a 99% risk, and the hospital
may want to change how cautious the flag is without retraining anything. What you want from a classifier is
therefore a **probability**, $P(y = 1 \mid \mathbf{x})$, that you can threshold later. Logistic regression
produces exactly that. It is linear regression's sibling for classification, it is the workhorse of
medicine, credit scoring and online advertising, and it is a one-layer neural network: the gradient you
derive in this lesson is the one that backpropagation computes at the output of almost every classifier
network in ai-300.

## Why not just use linear regression?

Code the two classes as $y \in \{0, 1\}$ and fit a straight line by least squares. You get a number, not a
probability: it can be $-0.4$ or $1.7$. Worse, least squares tries to make $\hat y$ *equal* to 0 or 1 for
every point, so a perfectly classified point far from the boundary, with prediction $5$, counts as a huge
error and drags the line towards it.

```python run
import numpy as np

x = np.array([1, 2, 3, 4, 6, 7, 8, 9], dtype=float)
y = np.array([0, 0, 0, 0, 1, 1, 1, 1], dtype=float)

def boundary(x, y):
    X = np.column_stack([np.ones(len(x)), x])
    b, w = np.linalg.lstsq(X, y, rcond=None)[0]
    return (0.5 - b) / w            # where the fitted line crosses 0.5

print("least-squares boundary:", round(boundary(x, y), 2))
x2 = np.append(x, [40.0]); y2 = np.append(y, [1.0])   # one more, very obvious, class-1 point
print("after adding an easy point at x = 40:", round(boundary(x2, y2), 2))
```

The first boundary sits between 4 and 6, as it should. Adding a point that is *easily* class 1 moves the
boundary to the right, past the training point at $x = 6$, which is now misclassified. A sensible
classifier should not be hurt by easy examples. We need a model whose output lives in $[0, 1]$ and a loss
that stops caring once a point is confidently right.

## The logistic model

The **logistic** (or **sigmoid**) function squashes any real number into $(0, 1)$:

$$
\sigma(z) = \frac{1}{1 + e^{-z}}, \qquad \sigma(0) = \tfrac12,\quad \sigma(-z) = 1 - \sigma(z),\quad \sigma'(z) = \sigma(z)\big(1 - \sigma(z)\big).
$$

(The last identity follows from the quotient rule: $\sigma'(z) = e^{-z}/(1 + e^{-z})^2$, which factors as
$\sigma(z)\cdot\frac{e^{-z}}{1 + e^{-z}}$.) **Logistic regression** models

$$
P(y = 1 \mid \mathbf{x}) = \sigma(\mathbf{w}^\top\mathbf{x}), \qquad \text{with a ones column for the bias.}
$$

Inverting the sigmoid shows what is linear. If $p = \sigma(z)$ then $z = \log\frac{p}{1 - p}$, the
**log-odds** or **logit**. So logistic regression says the log-odds are a linear function of the features:

$$
\log\frac{P(y = 1 \mid \mathbf{x})}{P(y = 0 \mid \mathbf{x})} = w_0 + w_1x_1 + \dots + w_dx_d .
$$

Raising $x_j$ by one unit adds $w_j$ to the log-odds, which multiplies the **odds** $p/(1 - p)$ by
$e^{w_j}$: the **odds ratio** that medical papers report.

To turn a probability into a label, pick a **threshold** $t$ and predict 1 when $p \ge t$. With $t = 0.5$
this means $\mathbf{w}^\top\mathbf{x} \ge 0$, so the **decision boundary** $\{\mathbf{x} : \mathbf{w}^\top\mathbf{x} = 0\}$
is a hyperplane (a line in two dimensions), and logistic regression is a **linear classifier**. The weight
vector (without the bias) is perpendicular to the boundary, and $\mathbf{w}^\top\mathbf{x}$ grows with the
distance from it: points far from the boundary get confident probabilities. Other thresholds give parallel
boundaries.

```python run
import numpy as np

def sigmoid(z):
    return 1 / (1 + np.exp(-z))

z = np.array([-6, -2, -1, 0, 1, 2, 6])
print("z      :", z)
print("sigma  :", sigmoid(z).round(4))
print("logit(sigma(z)) recovers z:", np.log(sigmoid(z) / (1 - sigmoid(z))).round(6))
print("odds multiply by e^w per unit; e^0.7 =", round(np.exp(0.7), 3))
```

## Maximum likelihood gives the cross-entropy loss

Each label is a Bernoulli trial (math-222) with success probability $p_i = \sigma(\mathbf{w}^\top\mathbf{x}_i)$.
The probability of the observed label can be written in one line as $p_i^{y_i}(1 - p_i)^{1 - y_i}$ (it is $p_i$
when $y_i = 1$ and $1 - p_i$ when $y_i = 0$). Assuming independent examples, the likelihood is the product, and
the average **negative log-likelihood** is

$$
L(\mathbf{w}) = -\frac{1}{n}\sum_{i=1}^{n}\Big(y_i\log p_i + (1 - y_i)\log(1 - p_i)\Big).
$$

This is the **binary cross-entropy** or **log loss**. It is 0 for a confident correct prediction, about
$0.69 = \log 2$ for a coin-flip $p = 0.5$, and grows without limit as a prediction becomes confidently wrong.

Substituting $p = \sigma(z)$ simplifies it. Since $\log\sigma(z) = -\log(1 + e^{-z})$ and
$\log(1 - \sigma(z)) = -z - \log(1 + e^{-z})$, each term becomes

$$
\ell(z, y) = \log\big(1 + e^{z}\big) - yz, \qquad z = \mathbf{w}^\top\mathbf{x}.
$$

(Check: for $y = 1$ this is $\log(1 + e^{z}) - z = \log(1 + e^{-z})$; for $y = 0$ it is $\log(1 + e^{z})$.) Now the
derivative is one line: $\frac{\partial\ell}{\partial z} = \frac{e^z}{1 + e^z} - y = \sigma(z) - y$. By the chain
rule, with $\partial z/\partial\mathbf{w} = \mathbf{x}$,

$$
\nabla L(\mathbf{w}) = \frac{1}{n}\sum_{i=1}^{n}\big(\sigma(\mathbf{w}^\top\mathbf{x}_i) - y_i\big)\mathbf{x}_i = \frac{1}{n}X^\top(\mathbf{p} - \mathbf{y}).
$$

Compare it with linear regression's $\frac{2}{n}X^\top(X\mathbf{w} - \mathbf{y})$: the same "prediction minus
truth, pushed back through $X^\top$", with the prediction now a probability. A point that is confidently
right has $p_i - y_i \approx 0$ and stops pulling, which is exactly the fix the first section asked for.

Differentiating again gives the Hessian $\nabla^2L = \frac1n X^\top S X$ with $S = \operatorname{diag}\big(p_i(1 - p_i)\big)$.
Its diagonal entries are positive, so $\mathbf{v}^\top\nabla^2L\,\mathbf{v} = \frac1n\sum_i p_i(1 - p_i)(\mathbf{x}_i^\top\mathbf{v})^2 \ge 0$:
the loss is **convex**, gradient descent cannot get stuck in a bad local minimum, but setting the gradient to
zero has **no closed-form solution** ($\mathbf{p}$ depends nonlinearly on $\mathbf{w}$). We optimise
iteratively. Because $p(1 - p) \le \tfrac14$, the Hessian is never larger than $\frac{1}{4n}X^\top X$, which
gives a safe step size: $\eta = 4/\lambda_{\max}(X^\top X/n)$.

:::note Computing the loss without overflow
`np.log(1 + np.exp(z))` overflows for $z > 709$ and loses all precision for very negative $z$. NumPy's
`np.logaddexp(0, z)` computes $\log(e^0 + e^z)$ stably, so the loss is `np.mean(np.logaddexp(0, z) - y * z)`.
For the sigmoid itself, use $e^{z}/(1 + e^{z})$ when $z < 0$ and $1/(1 + e^{-z})$ when $z \ge 0$ (an exercise),
or `scipy.special.expit`.
:::

## Fitting and interpreting a logistic regression

:::example Predicting exam success
**Problem.** For 300 students you know the hours studied, the hours slept the night before, and whether they
passed. Fit a logistic regression, report the odds ratios, and predict the chance of passing for a student who
studied 5 hours and slept 6.

**Plan.** Standardise the two features, run gradient descent with the safe step size until the gradient is
tiny, convert the weights back to original units (exactly as for linear regression), then read off $e^{w_j}$.

**Solution.**

```python run
import numpy as np

def sigmoid(z):
    return 1 / (1 + np.exp(-z))

rng = np.random.default_rng(0)
n = 300
hours = rng.uniform(0, 10, n)
sleep = rng.uniform(4, 9, n)
y = (rng.random(n) < sigmoid(-8 + 0.9 * hours + 0.6 * sleep)).astype(float)   # true model

F = np.column_stack([hours, sleep])
mu, sd = F.mean(axis=0), F.std(axis=0)
Z = np.column_stack([np.ones(n), (F - mu) / sd])
eta = 4 / np.linalg.eigvalsh(Z.T @ Z / n).max()

v = np.zeros(3)
for step in range(10_000):
    g = Z.T @ (sigmoid(Z @ v) - y) / n
    if np.linalg.norm(g) < 1e-10:
        break
    v -= eta * g
w = np.r_[v[0] - np.sum(v[1:] * mu / sd), v[1:] / sd]
z = Z @ v
print("steps:", step, " final loss:", round(np.mean(np.logaddexp(0, z) - y * z), 4))
print("weights [bias, hours, sleep]:", w.round(3), "  (true: [-8, 0.9, 0.6])")
print("odds ratio per extra hour studied:", round(np.exp(w[1]), 2))
print("odds ratio per extra hour slept  :", round(np.exp(w[2]), 2))
print("P(pass | 5 h study, 6 h sleep) =", round(sigmoid(w @ [1, 5, 6]), 3))
print("training accuracy:", np.mean((z >= 0) == y), "  baseline:", max(y.mean(), 1 - y.mean()))
```

1. Standardising keeps gradient descent fast, as in lesson 2; the bound $p(1 - p) \le 1/4$ gives the step size.
2. The loop stops when the gradient norm falls below $10^{-10}$: the maximum-likelihood weights.
3. Each extra hour of study multiplies the odds of passing by about $e^{0.87} \approx 2.4$; each extra hour of
   sleep by about $1.8$, holding the other fixed.

**Check.** The fitted weights are close to the true ones used to simulate the data, and accuracy beats the
majority-class baseline comfortably. Note that a predicted probability, not just a label, comes out for the new
student.
:::

Here is the decision boundary for a two-feature problem. The contour lines are the predicted probabilities;
the $0.5$ line is the boundary.

```python run
import numpy as np
import matplotlib.pyplot as plt

def sigmoid(z):
    return 1 / (1 + np.exp(-z))

rng = np.random.default_rng(3)
X0 = rng.normal([-1, -1], 1.0, size=(100, 2))
X1 = rng.normal([1.5, 1.0], 1.0, size=(100, 2))
F = np.vstack([X0, X1]); y = np.r_[np.zeros(100), np.ones(100)]
X = np.column_stack([np.ones(200), F])

w = np.zeros(3)
eta = 4 / np.linalg.eigvalsh(X.T @ X / 200).max()
for _ in range(5000):
    w -= eta * X.T @ (sigmoid(X @ w) - y) / 200
print("w =", w.round(3), " training accuracy:", np.mean((X @ w >= 0) == y))

g1, g2 = np.meshgrid(np.linspace(-4, 5, 200), np.linspace(-4, 4, 200))
P = sigmoid(w[0] + w[1] * g1 + w[2] * g2)
cs = plt.contour(g1, g2, P, levels=[0.1, 0.25, 0.5, 0.75, 0.9], cmap="coolwarm")
plt.clabel(cs, fmt="%.2f")
plt.scatter(F[:, 0], F[:, 1], c=y, cmap="coolwarm", s=10, edgecolor="k", linewidth=0.3)
plt.title("logistic regression: probability contours")
plt.show()
```

The contours are parallel straight lines: a linear classifier's probabilities change only in the direction
of $\mathbf{w}$. Curved boundaries need curved features ($x_1^2$, $x_1x_2$, ...), exactly as in lesson 2, or the
kernels of lesson 5.

## When the data are separable

If some hyperplane separates the two classes perfectly, something odd happens. Scaling that hyperplane's
weights by a factor $c > 1$ pushes every $p_i$ closer to its label and lowers the loss, so the loss has no
minimum at any finite $\mathbf{w}$: gradient descent keeps making $\lVert\mathbf{w}\rVert$ larger forever,
and the predicted probabilities become absurdly confident.

```python run
import numpy as np

def sigmoid(z):
    return 1 / (1 + np.exp(-z))

rng = np.random.default_rng(0)
F = rng.normal(size=(100, 2))
y = (F[:, 0] + F[:, 1] > 0).astype(float)          # perfectly separable labels
X = np.column_stack([np.ones(100), F])
w = np.zeros(3)
for t in range(1, 100_001):
    w -= 1.0 * X.T @ (sigmoid(X @ w) - y) / 100
    if t in (10, 100, 1_000, 10_000, 100_000):
        z = X @ w
        print(f"step {t:6d}: |w| = {np.linalg.norm(w):6.2f}, loss = {np.mean(np.logaddexp(0, z) - y * z):.4f}")
```

The loss creeps towards 0 while the weights keep growing. The *direction* of $\mathbf{w}$ settles down (it
approaches the maximum-margin direction of lesson 5, a beautiful result), but the probabilities are
meaningless. The cure is **regularisation**: add $\frac{\lambda}{2}\lVert\mathbf{w}\rVert^2$ to the loss
(usually not penalising the bias), which adds $\lambda\mathbf{w}$ to the gradient and makes the minimum finite
and unique. Lesson 4 is about choosing $\lambda$. With many features, separable data are common, so in
practice logistic regression is almost always fitted with some regularisation.

## More than two classes: softmax regression

For $K$ classes, give each class $k$ its own weight vector $\mathbf{w}_k$ and **score** $z_k = \mathbf{w}_k^\top\mathbf{x}$,
and turn the scores into probabilities with the **softmax** function:

$$
P(y = k \mid \mathbf{x}) = \operatorname{softmax}(\mathbf{z})_k = \frac{e^{z_k}}{\sum_{j=1}^{K} e^{z_j}} .
$$

The outputs are positive and sum to 1. With $K = 2$, softmax reduces to the sigmoid of $z_1 - z_0$. Stack the
weight vectors as columns of a $d \times K$ matrix $W$, so $Z = XW$ holds all scores. Encode the labels
**one-hot** in an $n \times K$ matrix $Y$ ($Y_{ik} = 1$ if $y_i = k$). Maximum likelihood gives the
**cross-entropy** loss $L(W) = -\frac1n\sum_i\log P_{i,y_i}$, and the same derivation as before gives

$$
\nabla_W L = \frac{1}{n}X^\top(P - Y),
$$

prediction minus truth once more. Two numerical details: subtract each row's maximum score before
exponentiating (softmax is unchanged by adding a constant to every score, and this avoids overflow), and note
that adding the same vector to every column of $W$ leaves all probabilities unchanged, so $W$ is not unique
unless you regularise.

An alternative for $K$ classes is **one-vs-rest**: train $K$ separate binary classifiers, "class $k$ or not",
and predict the class whose classifier is most confident. It works with any binary method (SVMs in lesson 5),
but its scores are not calibrated probabilities.

:::example Three species from two measurements
**Problem.** Classify points from three overlapping groups with softmax regression and report the accuracy
and the predicted probabilities for one point.

**Plan.** Build one-hot labels, run gradient descent with the gradient $X^\top(P - Y)/n$ plus a small ridge
term, and predict with the arg-max of the scores.

**Solution.**

```python run
import numpy as np

def softmax(Z):
    Z = Z - Z.max(axis=1, keepdims=True)          # stability: shift each row
    E = np.exp(Z)
    return E / E.sum(axis=1, keepdims=True)

rng = np.random.default_rng(2)
centres = np.array([[0, 0], [3, 0], [1.5, 2.5]])
F = np.vstack([rng.normal(c, 0.9, size=(80, 2)) for c in centres])
y = np.repeat([0, 1, 2], 80)
n, K = len(y), 3
X = np.column_stack([np.ones(n), (F - F.mean(0)) / F.std(0)])
Y = np.eye(K)[y]                                   # one-hot, shape (n, K)

W = np.zeros((X.shape[1], K))
lam, eta = 1e-3, 1.0
for step in range(3000):
    P = softmax(X @ W)
    G = X.T @ (P - Y) / n + lam * W
    W -= eta * G
print("gradient norm at the end:", np.linalg.norm(G))
P = softmax(X @ W)
print("cross-entropy:", round(-np.mean(np.log(P[np.arange(n), y])), 4))
print("training accuracy:", np.mean(P.argmax(axis=1) == y))
print("probabilities for the first point:", P[0].round(3), "true class", y[0])
```

1. `np.eye(K)[y]` picks row $y_i$ of the identity matrix for each example: a compact one-hot encoding.
2. Each step computes all probabilities at once, then the gradient matrix of shape $d \times K$.
3. The small ridge term $\lambda W$ makes the optimum unique.

**Check.** Accuracy is far above the one-in-three of guessing, the gradient has essentially vanished, and each
row of $P$ sums to 1. The leftover errors are points that genuinely sit inside another group's cloud.
:::

:::warning Common mistakes
1. **Computing $\log(1 + e^z)$ naively.** It overflows to `inf` for large $z$. Use `np.logaddexp(0, z)`, and the
   max-shift trick for softmax.
2. **Confusing the score with the probability.** $\mathbf{w}^\top\mathbf{x}$ is a log-odds; apply $\sigma$ before
   calling it a probability, and compare scores (not probabilities) with 0, or probabilities with 0.5.
3. **Expecting a closed form.** There is none; if your normal-equation-style solve "works", you have fitted linear
   regression to 0/1 labels.
4. **Treating 0.5 as sacred.** The threshold should reflect costs. If missing a complication is ten times worse than a
   false alarm, flag at a much lower probability (lesson 8 makes this precise).
5. **Unregularised fits on separable data.** Huge weights and probabilities of exactly 0 or 1 signal separation. Add an
   L2 penalty.
6. **Reading a weight without its units.** An odds ratio is "per unit of the feature". Standardised weights are per
   standard deviation; say which you report.
:::

:::quiz Quick check
- q: "A logistic regression has $w_{\\text{age}} = 0.05$ per year. What happens to the odds of $y = 1$ when age rises by 10 years, other features fixed?"
  options: ["They rise by 0.5", "They are multiplied by $e^{0.5} \\approx 1.65$", "The probability rises by 0.5", "They are multiplied by $0.05 \\times 10$"]
  answer: B
  solution: |
    1. Ten years adds $10 \times 0.05 = 0.5$ to the log-odds.
    2. Adding $0.5$ to a logarithm multiplies the odds by $e^{0.5} \approx 1.65$: **B**.
    3. A and D confuse the log-odds with the odds. C confuses the log-odds with the probability, which changes by an amount that depends on where you start.
- q: "What is the gradient of the average log loss of logistic regression?"
  options: ["$\\frac1n X^\\top(\\mathbf{p} - \\mathbf{y})$", "$\\frac2n X^\\top(X\\mathbf{w} - \\mathbf{y})$", "$\\frac1n X^\\top S X\\mathbf{w}$", "$\\frac1n (\\mathbf{p} - \\mathbf{y})$"]
  answer: A
  solution: |
    1. Per example, $\partial\ell/\partial z = \sigma(z) - y = p - y$, and $\partial z/\partial\mathbf{w} = \mathbf{x}$, so the average gradient is $\frac1n X^\top(\mathbf{p} - \mathbf{y})$: **A**.
    2. B is the gradient of linear regression's MSE.
    3. C involves the Hessian, not the gradient.
    4. D has length $n$, not one entry per weight.
- q: "Gradient descent on an unregularised logistic regression keeps increasing $\\lVert\\mathbf{w}\\rVert$ and the loss approaches 0. Which statements are true? Select all that apply."
  type: multi
  options: ["The training data are probably linearly separable", "The loss has no finite minimiser", "Adding an L2 penalty $\\frac{\\lambda}{2}\\lVert\\mathbf{w}\\rVert^2$ gives a finite, unique minimiser", "The learning rate is too large"]
  answer: [A, B, C]
  solution: |
    1. If a separating hyperplane exists, scaling its weights up always reduces the loss, so A and B are true.
    2. With an L2 penalty the objective is strictly convex and grows without bound as $\lVert\mathbf{w}\rVert \to \infty$, so it has exactly one finite minimiser: C is true.
    3. D is false: a too-large step makes the loss jump around or increase, not steadily decrease towards 0.
- q: "Softmax scores for one point are $\\mathbf{z} = (2, 2, 2)$. What happens if you add 100 to every score?"
  options: ["The probabilities stay $(1/3, 1/3, 1/3)$", "The first class gets probability 1", "The probabilities overflow to NaN in exact arithmetic", "The probabilities sum to more than 1"]
  answer: A
  solution: |
    1. $e^{z_k + c}/\sum_j e^{z_j + c} = e^{z_k}/\sum_j e^{z_j}$: the factor $e^c$ cancels. So the probabilities are unchanged, $(1/3, 1/3, 1/3)$: **A**.
    2. In floating point, very large shifts *can* overflow, which is why code subtracts the maximum first; but mathematically nothing changes, so C is wrong.
    3. B and D are impossible for softmax.
:::

## Exercises

:::exercise [easy] A sigmoid that never overflows
Write `sigmoid(z)` for a NumPy array `z` that returns $1/(1 + e^{-z})$ without ever computing `exp` of a large
positive number. Use $1/(1 + e^{-z})$ where $z \ge 0$ and $e^{z}/(1 + e^{z})$ where $z < 0$.

```python starter
import numpy as np

def sigmoid(z):
    z = np.asarray(z, dtype=float)
    # your code here
```

```python tests
import numpy as np
with np.errstate(over="raise"):
    s = sigmoid(np.array([-1000.0, -5.0, 0.0, 5.0, 1000.0]))
assert np.allclose(s, [0.0, 1 / (1 + np.exp(5)), 0.5, 1 / (1 + np.exp(-5)), 1.0]), f"wrong values {s}"
z = np.linspace(-30, 30, 61)
assert np.allclose(sigmoid(z) + sigmoid(-z), 1.0), "sigma(z) + sigma(-z) = 1"
assert sigmoid(np.array([-800.0]))[0] >= 0
```

:::solution
```python
import numpy as np

def sigmoid(z):
    z = np.asarray(z, dtype=float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1 / (1 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])                 # z < 0 here, so exp(z) < 1: no overflow
    out[~pos] = ez / (1 + ez)
    return out
```
Both formulas equal $\sigma(z)$ (multiply the top and bottom of $1/(1 + e^{-z})$ by $e^z$ to get the second). Each
branch only exponentiates a non-positive number, so the largest value `exp` ever sees is 1. Indexing with a
Boolean mask lets the two halves be computed separately and written into one output array.
:::
:::

:::exercise [easy] Labels from probabilities
Write `predict_labels(w, X, threshold=0.5)` returning an integer array of 0s and 1s: 1 where
$\sigma(\mathbf{w}^\top\mathbf{x}_i) \ge$ `threshold`. Avoid computing the sigmoid at all by comparing the score
$\mathbf{w}^\top\mathbf{x}_i$ with the logit of the threshold, $\log\frac{t}{1 - t}$.

```python starter
import numpy as np

def predict_labels(w, X, threshold=0.5):
    pass
```

```python tests
import numpy as np
X = np.array([[1.0, -2.0], [1.0, 0.0], [1.0, 0.5], [1.0, 3.0]])
w = np.array([0.0, 1.0])
assert predict_labels(w, X).tolist() == [0, 1, 1, 1], "score 0 is exactly probability 0.5, which counts as 1"
assert predict_labels(w, X, 0.8).tolist() == [0, 0, 0, 1], "logit(0.8) = 1.386"
assert predict_labels(w, X, 0.1).tolist() == [1, 1, 1, 1], "logit(0.1) = -2.197, and -2 is above it"
assert predict_labels(w, X).dtype.kind == "i", "return integers"
```

:::solution
```python
import numpy as np

def predict_labels(w, X, threshold=0.5):
    cut = np.log(threshold / (1 - threshold))
    return (X @ w >= cut).astype(int)
```
Because $\sigma$ is increasing, $\sigma(z) \ge t$ exactly when $z \ge \sigma^{-1}(t) = \log\frac{t}{1-t}$. Comparing scores
avoids computing probabilities that are not needed, and with $t = 0.5$ the cut-off is 0, the hyperplane itself.
:::
:::

:::exercise [medium] A stable log loss
Write `log_loss(w, X, y)` returning the average binary cross-entropy, computed as
`mean(logaddexp(0, z) - y * z)` with $z = X\mathbf{w}$, and `log_loss_grad(w, X, y)` returning
$\frac1n X^\top(\sigma(X\mathbf{w}) - \mathbf{y})$. Use `scipy.special.expit` (a stable sigmoid) in the gradient.

```python starter
import numpy as np
from scipy.special import expit

def log_loss(w, X, y):
    pass

def log_loss_grad(w, X, y):
    pass
```

```python tests
import numpy as np
from scipy.special import expit
rng = np.random.default_rng(0)
X = rng.normal(size=(50, 3)); y = (rng.random(50) < 0.5).astype(float); w = rng.normal(size=3)
p = expit(X @ w)
naive = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
assert np.isclose(log_loss(w, X, y), naive), "should equal the textbook formula on moderate values"
assert np.isclose(log_loss(np.zeros(3), X, y), np.log(2)), "all p = 0.5 gives log 2"
big = log_loss(np.array([1000.0, 0, 0]), np.array([[1.0, 0, 0]]), np.array([0.0]))
assert np.isfinite(big) and np.isclose(big, 1000.0), "a confidently wrong prediction costs about |z|, not inf"
eps = 1e-6
num = np.array([(log_loss(w + eps * e, X, y) - log_loss(w - eps * e, X, y)) / (2 * eps) for e in np.eye(3)])
assert np.allclose(log_loss_grad(w, X, y), num, atol=1e-7), "gradient should pass a finite-difference check"
```

:::hint
Both are one line each. For the extreme test: with $z = 1000$ and $y = 0$, `logaddexp(0, 1000)` is 1000 to machine
precision, while `np.log(1 - expit(1000))` is `log(0) = -inf`.
:::

:::solution
```python
import numpy as np
from scipy.special import expit

def log_loss(w, X, y):
    z = X @ w
    return np.mean(np.logaddexp(0, z) - y * z)

def log_loss_grad(w, X, y):
    return X.T @ (expit(X @ w) - y) / len(y)
```
The loss uses the simplified form $\log(1 + e^z) - yz$ derived in the lesson, which never takes the log of a probability
and so never meets $\log 0$. A confidently wrong prediction then costs about $|z|$, a large but finite number that
gradient descent can work with.
:::
:::

:::exercise [medium] Logistic regression by gradient descent
Write `fit_logistic(X, y, lam, steps)` that minimises
$\frac1n\sum_i\big(\log(1 + e^{z_i}) - y_iz_i\big) + \frac{\lambda}{2}\lVert\mathbf{w}\rVert^2$ by gradient descent from
$\mathbf{0}$, using the step size $\eta = 1/\big(\lambda_{\max}(X^\top X)/(4n) + \lambda\big)$. (For simplicity the bias is
penalised too.) Return $\mathbf{w}$.

```python starter
import numpy as np
from scipy.special import expit

def fit_logistic(X, y, lam, steps):
    pass
```

```python tests
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
rng = np.random.default_rng(4)
X = np.column_stack([np.ones(200), rng.normal(size=(200, 2))])
y = (rng.random(200) < expit(X @ np.array([0.3, 1.5, -2.0]))).astype(float)
for lam in (0.1, 0.01):
    f = lambda w: np.mean(np.logaddexp(0, X @ w) - y * (X @ w)) + lam / 2 * w @ w
    best = minimize(f, np.zeros(3), method="BFGS", tol=1e-12).x
    w = fit_logistic(X, y, lam, 3000)
    assert np.allclose(w, best, atol=1e-4), f"lam={lam}: got {w}, expected {best}"
w_big = fit_logistic(X, y, 10.0, 3000)
assert np.linalg.norm(w_big) < np.linalg.norm(fit_logistic(X, y, 0.01, 3000)), "more regularisation, smaller weights"
```

:::hint
The gradient is `X.T @ (expit(X @ w) - y) / n + lam * w`. The Hessian of the data term is at most $X^\top X/(4n)$ and the
penalty adds $\lambda I$, so the step size in the statement is $1/L$ for the smoothness constant $L$ from math-223.
:::

:::solution
```python
import numpy as np
from scipy.special import expit

def fit_logistic(X, y, lam, steps):
    n = len(y)
    L = np.linalg.eigvalsh(X.T @ X).max() / (4 * n) + lam
    w = np.zeros(X.shape[1])
    for _ in range(steps):
        w = w - (1 / L) * (X.T @ (expit(X @ w) - y) / n + lam * w)
    return w
```
The penalty makes the objective *strongly* convex (its Hessian is at least $\lambda I$), so gradient descent converges at
a steady geometric rate, and the minimiser exists even on separable data. Larger $\lambda$ pulls the weights towards 0,
trading a worse fit to the training data for less confident, more stable predictions: the theme of lesson 4.
:::
:::

:::exercise [hard] Softmax regression
Write `fit_softmax(X, y, K, lam, steps, eta)` that fits a $d \times K$ weight matrix by gradient descent from zeros on
$-\frac1n\sum_i\log P_{i,y_i} + \frac{\lambda}{2}\lVert W\rVert_F^2$, where $P = \operatorname{softmax}(XW)$ row by row, and
`predict_softmax(W, X)` returning the arg-max class for each row. `y` holds integers $0, \dots, K-1$.

```python starter
import numpy as np

def fit_softmax(X, y, K, lam, steps, eta):
    pass

def predict_softmax(W, X):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(8)
C = np.array([[0, 0], [4, 0], [0, 4], [4, 4]])
F = np.vstack([rng.normal(c, 1.0, size=(60, 2)) for c in C]); y = np.repeat(np.arange(4), 60)
X = np.column_stack([np.ones(240), (F - F.mean(0)) / F.std(0)])
W = fit_softmax(X, y, 4, 1e-2, 2000, 1.0)
assert W.shape == (3, 4), "one column of weights per class"
assert np.mean(predict_softmax(W, X) == y) > 0.9, "well-separated clusters should be classified well"
Z = X @ W; Z = Z - Z.max(1, keepdims=True); P = np.exp(Z); P /= P.sum(1, keepdims=True)
G = X.T @ (P - np.eye(4)[y]) / 240 + 1e-2 * W
assert np.linalg.norm(G) < 1e-6, f"should be at the optimum, gradient norm {np.linalg.norm(G):.2e}"
assert np.allclose(W.sum(axis=1), 0, atol=1e-6), "with an L2 penalty the optimal columns sum to zero"
```

:::hint
Write a `softmax(Z)` helper with the max-shift. In the loop: `P = softmax(X @ W)`, `G = X.T @ (P - Y) / n + lam * W`,
`W -= eta * G`, with `Y = np.eye(K)[y]`. Why do the columns sum to zero at the optimum? Sum the gradient over classes:
$\sum_k (P_{ik} - Y_{ik}) = 1 - 1 = 0$, so $\sum_k \nabla_{\mathbf{w}_k} = \lambda\sum_k\mathbf{w}_k$, which is zero only if the
columns sum to zero.
:::

:::solution
```python
import numpy as np

def _softmax(Z):
    Z = Z - Z.max(axis=1, keepdims=True)
    E = np.exp(Z)
    return E / E.sum(axis=1, keepdims=True)

def fit_softmax(X, y, K, lam, steps, eta):
    n, d = X.shape
    Y = np.eye(K)[y]
    W = np.zeros((d, K))
    for _ in range(steps):
        G = X.T @ (_softmax(X @ W) - Y) / n + lam * W
        W = W - eta * G
    return W

def predict_softmax(W, X):
    return np.argmax(X @ W, axis=1)
```
Prediction does not need the probabilities, because softmax preserves the order of the scores. The column-sum property is
the regulariser resolving the non-uniqueness of softmax: without a penalty, adding a vector to every column changes
nothing, and the penalty picks the representative with the smallest norm, the one whose columns sum to zero. Starting from
zeros, every gradient step keeps the column sum at zero anyway.
:::
:::

:::exercise [hard] Newton's method (IRLS)
Gradient descent uses only slopes. **Newton's method** also uses curvature: $\mathbf{w} \leftarrow \mathbf{w} - H^{-1}\mathbf{g}$,
with $\mathbf{g} = \frac1n X^\top(\mathbf{p} - \mathbf{y}) + \lambda\mathbf{w}$ and
$H = \frac1n X^\top SX + \lambda I$, $S = \operatorname{diag}(p_i(1 - p_i))$. For logistic regression this is called
**iteratively reweighted least squares**. Write `newton_logistic(X, y, lam, iters)` starting from $\mathbf{0}$; solve
$H\boldsymbol{\delta} = \mathbf{g}$ with `np.linalg.solve` rather than inverting $H$. Then explain in a comment why it
needs far fewer iterations than gradient descent but each iteration costs more.

```python starter
import numpy as np
from scipy.special import expit

def newton_logistic(X, y, lam, iters):
    pass
```

```python tests
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
rng = np.random.default_rng(11)
X = np.column_stack([np.ones(500), rng.normal(size=(500, 4)) * [1, 5, 0.2, 3]])
y = (rng.random(500) < expit(X @ np.array([-0.5, 1.0, 0.2, 4.0, -0.3]))).astype(float)
lam = 1e-3
f = lambda w: np.mean(np.logaddexp(0, X @ w) - y * (X @ w)) + lam / 2 * w @ w
g = lambda w: X.T @ (expit(X @ w) - y) / 500 + lam * w
best = minimize(f, np.zeros(5), jac=g, method="BFGS", tol=1e-14).x
w = newton_logistic(X, y, lam, 10)
assert np.allclose(w, best, atol=1e-5), f"10 Newton steps should reach the optimum; got {w}"
assert np.linalg.norm(g(w)) < 1e-10, "gradient should vanish to high accuracy"
```

:::hint
`p = expit(X @ w)`, `s = p * (1 - p)`, and $X^\top SX$ is `(X * s[:, None]).T @ X` (scaling the rows of $X$ avoids building
an $n \times n$ diagonal matrix). Near the optimum Newton's method converges *quadratically*: the number of correct digits
roughly doubles each step.
:::

:::solution
```python
import numpy as np
from scipy.special import expit

def newton_logistic(X, y, lam, iters):
    n, d = X.shape
    w = np.zeros(d)
    for _ in range(iters):
        p = expit(X @ w)
        g = X.T @ (p - y) / n + lam * w
        s = p * (1 - p)
        H = (X * s[:, None]).T @ X / n + lam * np.eye(d)
        w = w - np.linalg.solve(H, g)
    return w

# Newton rescales every direction by its own curvature, so badly scaled or correlated
# features (like the columns here, which differ in scale by a factor of 25) do not slow
# it down: it converges in a handful of steps whatever the condition number. Each step,
# though, forms a d x d Hessian (O(n d^2)) and solves a linear system (O(d^3)), while a
# gradient step costs O(n d). With millions of features, Newton is out of reach and
# gradient methods win.
```
This is how classic statistics packages fit logistic regression: a few Newton steps on modest numbers of features. Deep
learning, with millions of parameters, cannot afford a Hessian and uses first-order methods like those of math-223.
:::
:::

:::summary
- Least squares on 0/1 labels gives outputs outside $[0, 1]$ and is pulled around by easy points; classification wants **probabilities**.
- **Logistic regression** models $P(y = 1 \mid \mathbf{x}) = \sigma(\mathbf{w}^\top\mathbf{x})$: the **log-odds** are linear, $e^{w_j}$ is an **odds ratio**, and the **decision boundary** is a hyperplane.
- Maximum likelihood gives the **cross-entropy** loss $\log(1 + e^{z}) - yz$, convex with gradient $\frac1n X^\top(\mathbf{p} - \mathbf{y})$ and no closed-form minimiser; fit it by gradient descent (safe step $4n/\lambda_{\max}(X^\top X)$) or Newton's method.
- Compute losses stably with `logaddexp` and the max-shift trick.
- On **separable** data the unregularised weights grow without bound; an **L2 penalty** gives a finite, unique solution.
- **Softmax regression** handles $K$ classes with gradient $\frac1n X^\top(P - Y)$; the threshold for acting on a probability is a separate decision about costs.
:::
