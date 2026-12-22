---
title: "Support vector machines and kernels"
minutes: 95
objectives:
  - "Compute the geometric margin of a linear classifier and state the maximum-margin problem"
  - "Write the soft-margin SVM as hinge loss plus an L2 penalty and train it by subgradient descent"
  - "Derive the SVM dual with Lagrange multipliers and explain what support vectors are"
  - "Use the kernel trick with polynomial and RBF kernels, and check that a kernel matrix is valid"
  - "Fit a kernel SVM by dual coordinate ascent and kernel ridge regression in closed form"
---

Two classes of points can often be separated by infinitely many straight lines, all with zero training error.
Logistic regression on such data does not even settle on one (lesson 3). Which line should you trust on new
data? Intuition says: the one that stays as far as possible from both classes, so that a new point has to
wander a long way before it is misclassified. Turning that intuition into an optimisation problem gives the
**support vector machine** (**SVM**), developed by Vladimir Vapnik and colleagues in the 1990s. Its dual form
then reveals one of the most beautiful tricks in machine learning: you can fit a linear classifier in a space
with millions, or infinitely many, features without ever computing those features. For over a decade kernel
SVMs were the best off-the-shelf classifiers there were, and they remain a strong choice for small and
medium data sets.

## The widest street: margins

Throughout this lesson the labels are $y_i \in \{-1, +1\}$, which makes the formulas tidy. A linear classifier
predicts $\operatorname{sign}(f(\mathbf{x}))$ with $f(\mathbf{x}) = \mathbf{w}^\top\mathbf{x} + b$; here we keep the
bias $b$ separate from $\mathbf{w}$.

The **signed distance** from a point $\mathbf{x}$ to the hyperplane $\{\mathbf{x} : \mathbf{w}^\top\mathbf{x} + b = 0\}$
is $(\mathbf{w}^\top\mathbf{x} + b)/\lVert\mathbf{w}\rVert$ (project $\mathbf{x}$ onto the unit normal
$\mathbf{w}/\lVert\mathbf{w}\rVert$, math-221). Multiplying by the label gives the **geometric margin** of example $i$,

$$
\gamma_i = \frac{y_i(\mathbf{w}^\top\mathbf{x}_i + b)}{\lVert\mathbf{w}\rVert},
$$

which is positive when the point is on the correct side and equals its distance to the boundary. The margin of
the classifier on the whole data set is the smallest one, $\gamma = \min_i\gamma_i$.

The quantity $y_i f(\mathbf{x}_i)$ without the division is the **functional margin**. Scaling $\mathbf{w}$ and $b$ by
any $c > 0$ changes the functional margin but not the hyperplane, so we may fix the scale by demanding that the
closest points have functional margin exactly 1. Then $\gamma = 1/\lVert\mathbf{w}\rVert$, and maximising the
margin means minimising $\lVert\mathbf{w}\rVert$. The **hard-margin SVM** is

$$
\min_{\mathbf{w}, b}\ \tfrac12\lVert\mathbf{w}\rVert^2 \quad\text{subject to}\quad y_i(\mathbf{w}^\top\mathbf{x}_i + b) \ge 1 \ \text{ for all } i .
$$

It is a convex quadratic programme with a unique solution (when the data are separable). Picture a street between
the classes: the hyperplane is its centre line, the two lines $f(\mathbf{x}) = \pm 1$ are its kerbs, and the street
has width $2/\lVert\mathbf{w}\rVert$. The SVM builds the widest street that keeps every point off the road.

```text
      +   +            +         o  = class -1,  + = class +1
         +      +                *  = support vectors: points on the kerbs
    \     \     \  +
  o  \     *     \    +          left kerb:   f(x) = -1
      \     \     *              centre line: f(x) =  0
   o   *     \     \             right kerb:  f(x) = +1
  o     \     \     \
    o    \     \     \           street width = 2 / |w|
```

Why does a wide margin help? Informally, a classifier with a wide margin is insensitive to small perturbations of
the data, and statistical learning theory makes this precise: the complexity term in generalisation bounds for
large-margin classifiers depends on the margin relative to the radius of the data, not on the number of features.
That is what lets SVMs work in the huge feature spaces of section 4.

## Soft margins and the hinge loss

Real data are rarely separable, and even when they are, one mislabelled point can force a very narrow street. The
**soft-margin SVM** allows violations, at a price. Each point gets a **slack** $\xi_i \ge 0$ measuring how far it
falls short of the margin:

$$
\min_{\mathbf{w}, b, \boldsymbol{\xi}}\ \tfrac12\lVert\mathbf{w}\rVert^2 + C\sum_{i=1}^{n}\xi_i \quad\text{subject to}\quad y_i(\mathbf{w}^\top\mathbf{x}_i + b) \ge 1 - \xi_i,\ \ \xi_i \ge 0 .
$$

The constant $C > 0$ sets the trade-off: a large $C$ makes violations expensive (narrow street, low bias, high
variance); a small $C$ tolerates them (wide street, more regularisation). At the optimum each slack is as small as
its constraints allow, $\xi_i = \max\big(0, 1 - y_if(\mathbf{x}_i)\big)$. Substituting removes the constraints:

$$
\min_{\mathbf{w}, b}\ \frac{\lambda}{2}\lVert\mathbf{w}\rVert^2 + \frac1n\sum_{i=1}^{n}\max\big(0,\ 1 - y_i(\mathbf{w}^\top\mathbf{x}_i + b)\big), \qquad \lambda = \frac{1}{nC}.
$$

(Dividing the objective by $nC$ does not change the minimiser.) This is the module's familiar shape: a loss plus an L2
penalty. The loss $\ell(m) = \max(0, 1 - m)$ of the margin $m = yf(\mathbf{x})$ is the **hinge loss**. Compare the
three classification losses as functions of $m$:

| Margin $m = y f(\mathbf{x})$ | $-2$ | $0$ | $0.5$ | $1$ | $3$ |
|---|---|---|---|---|---|
| 0-1 loss $[m \le 0]$ | 1 | 1 | 0 | 0 | 0 |
| hinge $\max(0, 1 - m)$ | 3 | 1 | 0.5 | 0 | 0 |
| logistic $\log_2(1 + e^{-m})$ | 3.18 | 1 | 0.68 | 0.45 | 0.07 |

The 0-1 loss is what we care about, but it is flat almost everywhere and not convex, so it cannot be optimised by
gradients. Hinge and logistic loss are both convex upper bounds of it (logistic in base 2, so it equals 1 at $m = 0$).
The crucial difference: the hinge loss is *exactly zero* once a point is beyond its kerb ($m \ge 1$). Those points
contribute nothing to the solution, which is where sparsity in the next section comes from.

The hinge loss has a kink at $m = 1$, so it has no gradient there, but it has a **subgradient** (math-223): use $-y_i\mathbf{x}_i$
for points with $m_i < 1$ and $\mathbf{0}$ otherwise. **Subgradient descent** with the decaying step $\eta_t = 1/(\lambda t)$ is the
**Pegasos** algorithm (Shalev-Shwartz, Singer and Srebro, 2007). Because subgradient steps jitter, we average the
iterates from the second half of the run.

:::example A linear SVM by subgradient descent
**Problem.** Train a soft-margin linear SVM on two overlapping clouds of points, report its training accuracy and
geometric margin, and find the support vectors.

**Plan.** Minimise $\frac{\lambda}{2}\lVert\mathbf{w}\rVert^2 + \frac1n\sum\max(0, 1 - m_i)$ by full-batch subgradient descent with
$\eta_t = 1/(\lambda t)$, leave the bias unpenalised, average the second half of the iterates, and compare the objective with a
general-purpose optimiser.

**Solution.**

```python run
import numpy as np
from scipy.optimize import minimize

rng = np.random.default_rng(0)
X = np.vstack([rng.normal([-1.5, -1], 1, (60, 2)), rng.normal([1.5, 1], 1, (60, 2))])
y = np.r_[-np.ones(60), np.ones(60)]
n, lam = len(y), 0.01

def objective(w, b):
    return lam / 2 * w @ w + np.mean(np.maximum(0, 1 - y * (X @ w + b)))

w, b = np.zeros(2), 0.0
w_sum, b_sum, T = np.zeros(2), 0.0, 5000
for t in range(1, T + 1):
    eta = 1 / (lam * t)
    active = y * (X @ w + b) < 1                      # points inside the street or wrong
    gw = lam * w - (y[active, None] * X[active]).sum(axis=0) / n
    gb = -y[active].sum() / n
    w, b = w - eta * gw, b - eta * gb
    if t > T // 2:
        w_sum += w; b_sum += b
w, b = w_sum / (T - T // 2), b_sum / (T - T // 2)

ref = minimize(lambda v: objective(v[:2], v[2]), np.zeros(3), method="Nelder-Mead",
               options=dict(xatol=1e-10, fatol=1e-12, maxiter=20000))
print("subgradient: w =", w.round(4), "b =", round(b, 4), "objective =", round(objective(w, b), 6))
print("Nelder-Mead objective:", round(ref.fun, 6))
m = y * (X @ w + b)
print("training accuracy:", np.mean(m > 0))
print("street width 2/|w| =", round(2 / np.linalg.norm(w), 3))
print("points on or inside the street (m <= 1):", np.sum(m <= 1 + 1e-3), "of", n)
```

1. `active` marks the points with margin below 1; only they contribute to the subgradient, as the hinge loss promised.
2. The step $1/(\lambda t)$ is large at first and shrinks; averaging the later iterates smooths out the zig-zag.
3. A derivative-free optimiser on the same three-parameter objective confirms we found the minimum.

**Check.** The two objectives agree to about five decimal places. Only a minority of the 120 points lie on or inside the
street; the others are beyond their kerbs and have no influence on the final $\mathbf{w}$ at all. Move any of them (without
crossing a kerb) and the classifier stays the same.
:::

## The dual problem and support vectors

The constrained form has a dual (math-223 lesson 6 introduced Lagrange multipliers and the KKT conditions) that is the key
to kernels. Introduce multipliers $\alpha_i \ge 0$ for the margin constraints and $\mu_i \ge 0$ for $\xi_i \ge 0$:

$$
\mathcal{L} = \tfrac12\lVert\mathbf{w}\rVert^2 + C\sum_i\xi_i - \sum_i\alpha_i\big(y_i(\mathbf{w}^\top\mathbf{x}_i + b) - 1 + \xi_i\big) - \sum_i\mu_i\xi_i .
$$

Setting the derivatives with respect to the primal variables to zero:

$$
\frac{\partial\mathcal{L}}{\partial\mathbf{w}} = 0 \Rightarrow \mathbf{w} = \sum_i\alpha_iy_i\mathbf{x}_i, \qquad
\frac{\partial\mathcal{L}}{\partial b} = 0 \Rightarrow \sum_i\alpha_iy_i = 0, \qquad
\frac{\partial\mathcal{L}}{\partial\xi_i} = 0 \Rightarrow \alpha_i = C - \mu_i \le C .
$$

Substituting back, the $\xi$ and $b$ terms cancel and we are left with the **dual problem**:

$$
\max_{\boldsymbol{\alpha}}\ \sum_i\alpha_i - \frac12\sum_{i,j}\alpha_i\alpha_jy_iy_j\,\mathbf{x}_i^\top\mathbf{x}_j
\quad\text{subject to}\quad 0 \le \alpha_i \le C,\ \ \sum_i\alpha_iy_i = 0 .
$$

Two facts make this dual remarkable.

**Sparsity: support vectors.** The weight vector is a combination of training points,
$\mathbf{w} = \sum_i\alpha_iy_i\mathbf{x}_i$. **Complementary slackness** (part of KKT) says each multiplier is zero unless its
constraint is tight, which sorts the points into three groups:

| Multiplier | Margin $m_i = y_if(\mathbf{x}_i)$ | Meaning |
|---|---|---|
| $\alpha_i = 0$ | $m_i \ge 1$ | beyond its kerb; plays no part in $\mathbf{w}$ |
| $0 < \alpha_i < C$ | $m_i = 1$ | exactly on a kerb |
| $\alpha_i = C$ | $m_i \le 1$ | inside the street or misclassified |

The points with $\alpha_i > 0$ are the **support vectors**: they alone determine the classifier. On easy data they are a
small fraction of the training set, which makes predictions cheap.

**Only dot products.** The data enter the dual *only* through the dot products $\mathbf{x}_i^\top\mathbf{x}_j$, and predictions
too: $f(\mathbf{x}) = \sum_i\alpha_iy_i\,\mathbf{x}_i^\top\mathbf{x} + b$. Nothing else about the feature vectors is ever needed. Hold
on to that thought.

## The kernel trick

A linear classifier cannot separate a ring of points from a disc inside it. A **feature map** $\phi$ that adds, say,
$x_1^2 + x_2^2$ as a feature makes the problem linear in the new space: a plane at height $r^2$ cuts it cleanly. In general,
mapping to many nonlinear features makes linear methods very flexible, but the feature vectors can be enormous: all
monomials of degree up to 5 in 100 variables number nearly 100 million.

The dual needs only dot products in the feature space, $\phi(\mathbf{x})^\top\phi(\mathbf{x}')$. A **kernel** is a function
$k(\mathbf{x}, \mathbf{x}')$ that computes that dot product directly, without forming $\phi$. The classic example is the polynomial
kernel. In two dimensions,

$$
(\mathbf{x}^\top\mathbf{z})^2 = (x_1z_1 + x_2z_2)^2 = x_1^2z_1^2 + 2x_1x_2z_1z_2 + x_2^2z_2^2 = \phi(\mathbf{x})^\top\phi(\mathbf{z}),
\qquad \phi(\mathbf{x}) = \big(x_1^2,\ \sqrt2x_1x_2,\ x_2^2\big).
$$

Computing the left side costs one dot product and a square, whatever the degree; the right side needs every monomial.
Replacing every $\mathbf{x}_i^\top\mathbf{x}_j$ in an algorithm by $k(\mathbf{x}_i, \mathbf{x}_j)$ is the **kernel trick**, and it works for any
algorithm that touches the data only through dot products: SVMs, ridge regression, PCA, k-means, the perceptron.

The commonest kernels:

| Kernel | Formula | Feature space |
|---|---|---|
| linear | $\mathbf{x}^\top\mathbf{z}$ | the original features |
| polynomial | $(\mathbf{x}^\top\mathbf{z} + c)^p$ | all monomials up to degree $p$ |
| Gaussian / **RBF** | $\exp\!\big(-\gamma\lVert\mathbf{x} - \mathbf{z}\rVert^2\big)$ | infinite-dimensional |

The **radial basis function** (RBF) kernel measures similarity: 1 for identical points, falling towards 0 with distance.
The **bandwidth** $\gamma$ sets the scale: large $\gamma$ means only very close points count as similar (wiggly boundaries,
low bias, high variance), small $\gamma$ means smooth boundaries. Its feature space is infinite-dimensional (expand
$e^{2\gamma\mathbf{x}^\top\mathbf{z}}$ as a power series), yet each kernel value costs $O(d)$.

Which functions are valid kernels, that is, dot products in *some* feature space? **Mercer's condition** answers: $k$ must be
symmetric, and for every finite set of points the **kernel (Gram) matrix** $K_{ij} = k(\mathbf{x}_i, \mathbf{x}_j)$ must be positive
semidefinite. You can build new kernels from old: sums and products of kernels, and positive multiples, are kernels.

```python run
import numpy as np

def rbf_kernel(A, B, gamma):
    sq = (A ** 2).sum(axis=1)[:, None] + (B ** 2).sum(axis=1)[None, :] - 2 * A @ B.T
    return np.exp(-gamma * np.maximum(sq, 0))

rng = np.random.default_rng(0)
X = rng.normal(size=(6, 2))
K = rbf_kernel(X, X, gamma=0.5)
print("kernel matrix (rounded):\n", K.round(2))
print("symmetric:", np.allclose(K, K.T), "  smallest eigenvalue:", np.linalg.eigvalsh(K).min().round(6))

# The polynomial kernel equals a dot product of explicit features:
phi = lambda x: np.array([x[0] ** 2, np.sqrt(2) * x[0] * x[1], x[1] ** 2])
x, z = X[0], X[1]
print("(x.z)^2 =", round((x @ z) ** 2, 6), "  phi(x).phi(z) =", round(phi(x) @ phi(z), 6))

# A plausible-looking similarity that is NOT a kernel:
bad = -np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1))       # minus the distance
print("minus-distance 'kernel': smallest eigenvalue", np.linalg.eigvalsh(bad).min().round(3))
```

The RBF matrix is symmetric with non-negative eigenvalues; "minus the distance" has a negative eigenvalue, so no feature
space realises it, and an SVM trained with it has no guarantee of a sensible solution.

## Kernel SVMs and kernel ridge regression in practice

With a kernel, the SVM's decision function becomes

$$
f(\mathbf{x}) = \sum_{i \in \text{SV}}\alpha_iy_i\,k(\mathbf{x}_i, \mathbf{x}) + b,
$$

a weighted sum of similarities to the support vectors. Solving the dual needs a quadratic-programming method. The
production algorithm, **SMO** (John Platt, 1998), updates two multipliers at a time to respect $\sum_i\alpha_iy_i = 0$. A
simpler method suffices if we absorb the bias into the kernel, using $k(\mathbf{x}, \mathbf{z}) + 1$ (equivalent to adding a
constant feature, so the bias is now mildly regularised). The equality constraint disappears and the dual is

$$
\max_{0 \le \alpha_i \le C}\ D(\boldsymbol{\alpha}) = \sum_i\alpha_i - \tfrac12\sum_{i,j}\alpha_i\alpha_jy_iy_jK_{ij} .
$$

Its partial derivative is $\partial D/\partial\alpha_i = 1 - y_if_i$ with $f_i = \sum_j\alpha_jy_jK_{ij}$, and $D$ is a downward
parabola in $\alpha_i$ with curvature $K_{ii}$. So the exact maximum over one coordinate, clipped to the box, is

$$
\alpha_i \leftarrow \operatorname{clip}\Big(\alpha_i + \frac{1 - y_if_i}{K_{ii}},\ 0,\ C\Big).
$$

Sweeping over the coordinates repeatedly is **dual coordinate ascent** (Hsieh and colleagues, 2008); it is the dual
counterpart of the lasso's coordinate descent.

:::example A kernel SVM separates two rings
**Problem.** Classify points on an inner ring ($-1$) and an outer ring ($+1$). Compare a linear kernel with an RBF kernel on
held-out data, and count the support vectors.

**Plan.** Build the kernel matrices (plus 1 for the bias), run dual coordinate ascent, predict with
$\operatorname{sign}\big(\sum_i\alpha_iy_ik(\mathbf{x}_i, \mathbf{x})\big)$.

**Solution.**

```python run
import numpy as np

def make_rings(n, rng):
    r = np.where(rng.random(n) < 0.5, 1.0, 2.2)
    th = rng.uniform(0, 2 * np.pi, n)
    X = np.column_stack([r * np.cos(th), r * np.sin(th)]) + 0.25 * rng.normal(size=(n, 2))
    return X, np.where(r < 1.5, -1.0, 1.0)

def rbf_kernel(A, B, gamma):
    sq = (A ** 2).sum(1)[:, None] + (B ** 2).sum(1)[None, :] - 2 * A @ B.T
    return np.exp(-gamma * np.maximum(sq, 0))

def svm_dual_ca(K, y, C, sweeps, rng):
    n = len(y)
    a, f = np.zeros(n), np.zeros(n)              # f_i = sum_j a_j y_j K_ij, kept up to date
    for _ in range(sweeps):
        for i in rng.permutation(n):
            new = np.clip(a[i] + (1 - y[i] * f[i]) / K[i, i], 0, C)
            if new != a[i]:
                f += (new - a[i]) * y[i] * K[:, i]
                a[i] = new
    return a

rng = np.random.default_rng(0)
X, y = make_rings(200, rng)
Xt, yt = make_rings(1000, rng)

kernels = {
    "linear": lambda A, B: A @ B.T + 1,
    "RBF, gamma = 1": lambda A, B: rbf_kernel(A, B, 1.0) + 1,
}
for name, k in kernels.items():
    a = svm_dual_ca(k(X, X), y, C=1.0, sweeps=50, rng=rng)
    pred = np.sign(k(Xt, X) @ (a * y))
    m = y * (k(X, X) @ (a * y))
    print(f"{name:15s} test accuracy {np.mean(pred == yt):.3f}, support vectors {np.sum(a > 1e-8):3d}")
    on_kerb = (a > 1e-6) & (a < 1 - 1e-6)
    print(f"{'':15s} margins of points strictly between 0 and C: {np.round(m[on_kerb][:4], 3)}")
```

1. `f` caches every $f_i$; one update changes it by a multiple of one kernel column, so each step costs $O(n)$.
2. Prediction on new points needs the kernel between test and training points: `k(Xt, X)` has shape $1000 \times 200$.
3. The KKT table predicts that points with $0 < \alpha_i < C$ sit exactly on a kerb, margin 1.

**Check.** The linear kernel is no better than guessing, because no line separates rings, and almost every training point ends up a support vector. The RBF kernel is nearly
perfect on the test set. The margins of the "free" support vectors come out within about 0.01 of 1, just as complementary slackness says,
which is a good sign the optimisation has converged.
:::

The same trick turns ridge regression into a nonlinear regressor. Ridge on features $\Phi$ (rows $\phi(\mathbf{x}_i)$) solves
$(\Phi^\top\Phi + \lambda I)\mathbf{w} = \Phi^\top\mathbf{y}$. Rearranging, $\mathbf{w} = \Phi^\top(\mathbf{y} - \Phi\mathbf{w})/\lambda = \Phi^\top\boldsymbol{\alpha}$ with
$\boldsymbol{\alpha} = (\mathbf{y} - \Phi\mathbf{w})/\lambda$; substituting $\mathbf{w} = \Phi^\top\boldsymbol{\alpha}$ gives
$\lambda\boldsymbol{\alpha} = \mathbf{y} - \Phi\Phi^\top\boldsymbol{\alpha}$, that is,

$$
\boldsymbol{\alpha} = (K + \lambda I)^{-1}\mathbf{y}, \qquad f(\mathbf{x}) = \sum_i\alpha_ik(\mathbf{x}_i, \mathbf{x}),
$$

with $K = \Phi\Phi^\top$ the kernel matrix. This is **kernel ridge regression**. Both it and the SVM are instances of the
**representer theorem**: for any loss plus an L2 penalty in the feature space, the optimal $\mathbf{w}$ is a combination of the
training points' features. The price of kernel methods is the $n \times n$ kernel matrix: memory $O(n^2)$ and, for kernel ridge,
an $O(n^3)$ solve. Beyond a few tens of thousands of examples they become impractical, which is one reason tree ensembles
(lesson 6) and neural networks (ai-300) took over for big data.

:::warning Common mistakes
1. **Labels 0 and 1.** The SVM formulas need $y \in \{-1, +1\}$. With 0/1 labels, every class-0 point contributes nothing to
   $\mathbf{w} = \sum\alpha_iy_i\mathbf{x}_i$. Convert with `y = 2 * y01 - 1`.
2. **Unscaled features with an RBF kernel.** The kernel uses Euclidean distance, so a feature measured in thousands dominates.
   Standardise first, as for k-NN.
3. **Tuning $C$ and $\gamma$ separately on a coarse grid.** They interact strongly: both control flexibility. Search a
   logarithmic grid over both together with cross-validation, for example $C, \gamma \in \{10^{-3}, \dots, 10^{3}\}$.
4. **Reading SVM scores as probabilities.** $f(\mathbf{x})$ is a signed distance-like score. If you need probabilities, fit a
   logistic regression on the scores of held-out data (**Platt scaling**).
5. **Inventing a similarity and calling it a kernel.** Check symmetry and positive semidefiniteness of the Gram matrix on some
   data; a negative eigenvalue means the "kernel" is not one.
6. **Kernel methods on huge data sets.** The $n \times n$ kernel matrix for a million examples has $10^{12}$ entries. Use a linear
   model, approximate kernels (random features), or trees.
:::

:::quiz Quick check
- q: "A linear classifier has $\\mathbf{w} = (3, 4)$, $b = -5$. What is the geometric margin of the point $\\mathbf{x} = (3, 1)$ with label $y = +1$?"
  options: ["$1$", "$8$", "$1.6$", "$0.32$"]
  answer: C
  solution: |
    1. $f(\mathbf{x}) = 3 \cdot 3 + 4 \cdot 1 - 5 = 8$; the functional margin is $y f = 8$.
    2. $\lVert\mathbf{w}\rVert = \sqrt{9 + 16} = 5$, so the geometric margin is $8/5 = 1.6$: **C**.
    3. B forgets to divide by $\lVert\mathbf{w}\rVert$. D divides by $\lVert\mathbf{w}\rVert^2 = 25$ instead. A is what you would get for a point exactly on a kerb with $\lVert\mathbf{w}\rVert = 1$, which is not the case here.
- q: "After training a soft-margin SVM, which training points have $\\alpha_i = 0$?"
  options: ["Points exactly on a kerb", "Points strictly beyond their kerb, with margin greater than 1", "Misclassified points", "Every point, if $C$ is large"]
  answer: B
  solution: |
    1. Complementary slackness: $\alpha_i > 0$ only if the constraint $y_if(\mathbf{x}_i) \ge 1 - \xi_i$ is tight.
    2. A point with margin above 1 has a slack constraint, so $\alpha_i = 0$: **B**.
    3. A: points on a kerb usually have $0 < \alpha_i < C$. C: misclassified points have $\xi_i > 0$, which forces $\alpha_i = C$. D is false: at least some points are always support vectors.
- q: "Which of these are valid kernels on $\\mathbb{R}^d$? Select all that apply."
  type: multi
  options: ["$k(\\mathbf{x}, \\mathbf{z}) = (\\mathbf{x}^\\top\\mathbf{z} + 1)^3$", "$k(\\mathbf{x}, \\mathbf{z}) = \\exp(-\\lVert\\mathbf{x} - \\mathbf{z}\\rVert^2)$", "$k(\\mathbf{x}, \\mathbf{z}) = 2\\,\\mathbf{x}^\\top\\mathbf{z} + \\exp(-\\lVert\\mathbf{x} - \\mathbf{z}\\rVert^2)$", "$k(\\mathbf{x}, \\mathbf{z}) = -\\lVert\\mathbf{x} - \\mathbf{z}\\rVert$"]
  answer: [A, B, C]
  solution: |
    1. A is the polynomial kernel of degree 3: valid.
    2. B is the RBF kernel with $\gamma = 1$: valid.
    3. C is a positive multiple of the linear kernel plus the RBF kernel; sums and positive multiples of kernels are kernels: valid.
    4. D has zero on the diagonal and negative values elsewhere; for two distinct points its Gram matrix $\begin{pmatrix}0 & -a\\ -a & 0\end{pmatrix}$ has eigenvalues $\pm a$, one negative, so it is not a kernel.
- q: "An RBF-kernel SVM gets 100% training accuracy and 70% test accuracy. Which change is most likely to help?"
  options: ["Increase $\\gamma$", "Decrease $\\gamma$ or decrease $C$", "Switch to labels 0 and 1", "Remove the bias"]
  answer: B
  solution: |
    1. A perfect training score with a poor test score signals overfitting (high variance).
    2. Smaller $\gamma$ widens each point's influence (smoother boundary); smaller $C$ tolerates more margin violations (more regularisation). Both reduce variance: **B**.
    3. A makes the boundary wigglier, worsening the overfitting. C breaks the SVM formulas. D has little to do with variance.
:::

## Exercises

:::exercise [easy] The hinge loss
Write `hinge_loss(w, b, X, y)` returning the average hinge loss $\frac1n\sum_i\max\big(0, 1 - y_i(\mathbf{w}^\top\mathbf{x}_i + b)\big)$ for
labels in $\{-1, +1\}$.

```python starter
import numpy as np

def hinge_loss(w, b, X, y):
    pass
```

```python tests
import numpy as np
X = np.array([[2.0, 0.0], [0.5, 0.0], [-1.0, 0.0], [0.0, 0.0]])
y = np.array([1.0, 1.0, 1.0, -1.0])
w = np.array([1.0, 0.0])
# margins: 2, 0.5, -1, 0  -> losses 0, 0.5, 2, 1
assert np.isclose(hinge_loss(w, 0.0, X, y), 3.5 / 4), "average of 0, 0.5, 2 and 1"
assert np.isclose(hinge_loss(w, 10.0, X[:3], y[:3]), 0.0), "every positive point far beyond its kerb"
assert np.isclose(hinge_loss(np.zeros(2), 0.0, X, y), 1.0), "f = 0 everywhere gives loss 1 for each point"
```

:::solution
```python
import numpy as np

def hinge_loss(w, b, X, y):
    margins = y * (X @ w + b)
    return np.mean(np.maximum(0.0, 1.0 - margins))
```
`np.maximum` (two arrays or an array and a number, element by element) is the right tool; `np.max` would return a single largest
value. Points with margin at least 1 contribute exactly zero, the property that makes most training points irrelevant to the SVM.
:::
:::

:::exercise [easy] Margins of a classifier
Write `geometric_margins(w, b, X, y)` returning the array of geometric margins $\gamma_i = y_i(\mathbf{w}^\top\mathbf{x}_i + b)/\lVert\mathbf{w}\rVert$, and
`street_width(w)` returning $2/\lVert\mathbf{w}\rVert$.

```python starter
import numpy as np

def geometric_margins(w, b, X, y):
    pass

def street_width(w):
    pass
```

```python tests
import numpy as np
w, b = np.array([3.0, 4.0]), -5.0
X = np.array([[3.0, 1.0], [0.0, 0.0]]); y = np.array([1.0, -1.0])
assert np.allclose(geometric_margins(w, b, X, y), [1.6, 1.0])
assert np.allclose(geometric_margins(10 * w, 10 * b, X, y), [1.6, 1.0]), "rescaling w and b must not change geometric margins"
assert np.isclose(street_width(w), 0.4)
```

:::solution
```python
import numpy as np

def geometric_margins(w, b, X, y):
    return y * (X @ w + b) / np.linalg.norm(w)

def street_width(w):
    return 2 / np.linalg.norm(w)
```
The second test is the point of the exercise: the hyperplane $\{\mathbf{w}^\top\mathbf{x} + b = 0\}$ is unchanged by scaling, and so are the
distances to it. Only the *functional* margin scales, which is why the SVM can fix it to 1 for the closest points and then
maximise $1/\lVert\mathbf{w}\rVert$.
:::
:::

:::exercise [medium] A vectorised RBF kernel
Write `rbf_kernel(A, B, gamma)` returning the matrix $K_{ij} = \exp(-\gamma\lVert\mathbf{a}_i - \mathbf{b}_j\rVert^2)$ without Python loops, using
$\lVert\mathbf{a} - \mathbf{b}\rVert^2 = \lVert\mathbf{a}\rVert^2 + \lVert\mathbf{b}\rVert^2 - 2\mathbf{a}^\top\mathbf{b}$. Guard against tiny negative values caused by rounding.

```python starter
import numpy as np

def rbf_kernel(A, B, gamma):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
A = rng.normal(size=(7, 3)); B = rng.normal(size=(5, 3))
K = rbf_kernel(A, B, 0.3)
ref = np.array([[np.exp(-0.3 * np.sum((a - b) ** 2)) for b in B] for a in A])
assert K.shape == (7, 5) and np.allclose(K, ref), "should match the definition"
KA = rbf_kernel(A, A, 2.0)
assert np.allclose(np.diag(KA), 1.0), "every point is perfectly similar to itself"
assert np.linalg.eigvalsh(KA).min() > -1e-10, "an RBF Gram matrix is positive semidefinite"
big = rbf_kernel(A * 1e4, A * 1e4, 1e-8)
assert np.all(big <= 1.0) and np.allclose(np.diag(big), 1.0), "rounding must not push values above 1"
```

:::hint
`(A**2).sum(axis=1)[:, None]` is a column, `(B**2).sum(axis=1)[None, :]` a row, and `A @ B.T` the matrix of dot products; broadcasting
adds them into an $m \times n$ matrix. Wrap the result in `np.maximum(..., 0)` before exponentiating.
:::

:::solution
```python
import numpy as np

def rbf_kernel(A, B, gamma):
    sq = (A ** 2).sum(axis=1)[:, None] + (B ** 2).sum(axis=1)[None, :] - 2 * A @ B.T
    return np.exp(-gamma * np.maximum(sq, 0.0))
```
The expansion replaces an $m \times n \times d$ array of differences by one matrix product, which is much faster and uses less memory.
Its weakness is cancellation: for large, nearly equal vectors the three terms are huge and their difference is computed with a
relative error, possibly giving a small negative "squared distance" and a kernel value above 1. Clipping at zero fixes it.
:::
:::

:::exercise [medium] The polynomial kernel's hidden features
For two-dimensional inputs, $(\mathbf{x}^\top\mathbf{z} + 1)^2$ is a dot product of six features. Write `phi2(X)` mapping each row
$(x_1, x_2)$ to a feature vector such that `phi2(X) @ phi2(Z).T` equals the kernel matrix $(XZ^\top + 1)^2$ (element-wise square).

```python starter
import numpy as np

def phi2(X):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
X = rng.normal(size=(6, 2)); Z = rng.normal(size=(4, 2))
F, G = phi2(X), phi2(Z)
assert F.shape == (6, 6), "six features for each of the six points"
assert np.allclose(F @ G.T, (X @ Z.T + 1) ** 2), "dot products of features must equal the kernel"
```

:::hint
Expand $(x_1z_1 + x_2z_2 + 1)^2$. You get squares $x_1^2z_1^2$, cross terms like $2x_1x_2z_1z_2$ and $2x_1z_1$, and the constant 1. Every
term with a coefficient 2 needs a $\sqrt2$ on each side.
:::

:::solution
```python
import numpy as np

def phi2(X):
    x1, x2 = X[:, 0], X[:, 1]
    r2 = np.sqrt(2)
    return np.column_stack([np.ones(len(X)), r2 * x1, r2 * x2, x1 ** 2, x2 ** 2, r2 * x1 * x2])
```
Expanding: $(x_1z_1 + x_2z_2 + 1)^2 = 1 + 2x_1z_1 + 2x_2z_2 + x_1^2z_1^2 + x_2^2z_2^2 + 2x_1x_2z_1z_2$, and each term is the product of
matching features. The "+1" inside the kernel brings in the lower-degree terms (constant and linear), so a degree-2 kernel SVM can fit
any quadratic boundary: circles, ellipses, parabolas, hyperbolas. In $d$ dimensions with degree $p$ the explicit map has
$\binom{d + p}{p}$ features; the kernel costs one dot product.
:::
:::

:::exercise [hard] Kernel ridge regression
Write `kernel_ridge_fit(K, y, lam)` returning $\boldsymbol{\alpha} = (K + \lambda I)^{-1}\mathbf{y}$ (use `np.linalg.solve`) and
`kernel_ridge_predict(K_new, alpha)` returning $K_{\text{new}}\boldsymbol{\alpha}$, where `K_new[i, j]` is the kernel between new point $i$ and
training point $j$. Then confirm with the tests that the linear kernel reproduces ordinary ridge regression without an intercept.

```python starter
import numpy as np

def kernel_ridge_fit(K, y, lam):
    pass

def kernel_ridge_predict(K_new, alpha):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
X = rng.normal(size=(30, 4)); y = X @ [1.0, -2.0, 0.5, 0.0] + 0.1 * rng.normal(size=30)
Xn = rng.normal(size=(5, 4))
lam = 0.7
a = kernel_ridge_fit(X @ X.T, y, lam)
w = np.linalg.solve(X.T @ X + lam * np.eye(4), X.T @ y)
assert np.allclose(kernel_ridge_predict(Xn @ X.T, a), Xn @ w), "linear kernel = primal ridge"
assert np.allclose(X.T @ a, w), "the weights are a combination of training points: w = X^T alpha"
def rbf(A, B, g):
    return np.exp(-g * ((A[:, None, :] - B[None, :, :]) ** 2).sum(-1))
x = np.linspace(0, 1, 40)[:, None]; t = np.sin(2 * np.pi * x[:, 0]) + 0.1 * rng.normal(size=40)
xt = np.linspace(0.02, 0.98, 200)[:, None]
a = kernel_ridge_fit(rbf(x, x, 30.0), t, 1e-2)
mse = np.mean((kernel_ridge_predict(rbf(xt, x, 30.0), a) - np.sin(2 * np.pi * xt[:, 0])) ** 2)
assert mse < 0.01, f"an RBF kernel ridge should fit the sine well, MSE {mse:.4f}"
```

:::hint
Two one-liners. For the check $X^\top\boldsymbol{\alpha} = \mathbf{w}$, use the identity $(X^\top X + \lambda I)X^\top = X^\top(XX^\top + \lambda I)$ and
multiply on the left and right by the two inverses.
:::

:::solution
```python
import numpy as np

def kernel_ridge_fit(K, y, lam):
    return np.linalg.solve(K + lam * np.eye(len(y)), y)

def kernel_ridge_predict(K_new, alpha):
    return K_new @ alpha
```
With $K = XX^\top$ the identity in the hint gives $X^\top(XX^\top + \lambda I)^{-1} = (X^\top X + \lambda I)^{-1}X^\top$, so
$X^\top\boldsymbol{\alpha} = \mathbf{w}$ exactly: the primal ($d \times d$ solve) and dual ($n \times n$ solve) are the same model. Use whichever is
smaller. With an RBF kernel there is no finite primal, but the dual is just as easy. Unlike the SVM, kernel ridge is not sparse:
every $\alpha_i$ is generally non-zero, so prediction touches all training points.
:::
:::

:::exercise [hard] The kernel perceptron
The **perceptron** (Frank Rosenblatt, 1958) is the simplest linear classifier: cycle through the data, and whenever a point is
misclassified ($y_if(\mathbf{x}_i) \le 0$) add $y_i\mathbf{x}_i$ to $\mathbf{w}$. Since $\mathbf{w}$ is then a sum of training points, it can be kernelised by
keeping a count $\alpha_i$ of the mistakes made on each point: $f(\mathbf{x}) = \sum_j\alpha_jy_jk(\mathbf{x}_j, \mathbf{x})$.

Write `kernel_perceptron(K, y, max_epochs)` that starts with $\boldsymbol{\alpha} = \mathbf{0}$ (integers), visits $i = 0, 1, \dots, n - 1$ in order in each
epoch, increments $\alpha_i$ when $y_if_i \le 0$, and stops after an epoch with no mistakes or after `max_epochs` epochs. Return
$\boldsymbol{\alpha}$.

```python starter
import numpy as np

def kernel_perceptron(K, y, max_epochs):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
def rings(n):
    r = np.where(rng.random(n) < 0.5, 1.0, 2.2); th = rng.uniform(0, 2 * np.pi, n)
    return np.column_stack([r * np.cos(th), r * np.sin(th)]) + 0.1 * rng.normal(size=(n, 2)), np.where(r < 1.5, -1.0, 1.0)
X, y = rings(150); Xt, yt = rings(500)
k = lambda A, B: np.exp(-((A[:, None] - B[None]) ** 2).sum(-1)) + 1
a = kernel_perceptron(k(X, X), y, 100)
assert a.dtype.kind == "i" and a.min() >= 0, "alpha counts mistakes"
assert np.all(np.sign(k(X, X) @ (a * y)) == y), "should converge to zero training errors on separable data"
assert np.mean(np.sign(k(Xt, X) @ (a * y)) == yt) > 0.95, "and generalise to new ring points"
Xs = np.array([[1.0, 1.0], [2.0, 0.5], [-1.0, -1.0], [-2.0, 0.0]]); ys = np.array([1.0, 1.0, -1.0, -1.0])
a2 = kernel_perceptron(Xs @ Xs.T, ys, 10)
assert a2.tolist() == [1, 0, 0, 0], "one mistake on the first point already separates this easy set"
```

:::hint
Keep $f_i$ up to date as in the dual coordinate ascent example: when $\alpha_i$ increases by 1, every $f_j$ increases by
$y_iK_{ji}$, which is `f += y[i] * K[:, i]`. A `mistakes` counter per epoch decides when to stop. For the last test, trace it: at the
start all $f_i = 0$, so point 0 is a "mistake" ($0 \le 0$); after that update, check that every point has $y_if_i > 0$.
:::

:::solution
```python
import numpy as np

def kernel_perceptron(K, y, max_epochs):
    n = len(y)
    alpha = np.zeros(n, dtype=int)
    f = np.zeros(n)
    for _ in range(max_epochs):
        mistakes = 0
        for i in range(n):
            if y[i] * f[i] <= 0:
                alpha[i] += 1
                f += y[i] * K[:, i]
                mistakes += 1
        if mistakes == 0:
            break
    return alpha
```
The perceptron convergence theorem (Albert Novikoff, 1962) says that on data separable with margin $\gamma$ inside a ball of radius $R$,
the perceptron makes at most $(R/\gamma)^2$ mistakes in total, in any dimension. That is the same margin-over-radius ratio that
governs SVM generalisation. With an RBF kernel any finite set of distinct points is separable, so the loop always ends. Unlike the
SVM, the perceptron stops at *some* separating boundary rather than the widest one, which is why SVMs usually generalise better on
noisy data.
:::
:::

:::summary
- Use labels $y \in \{-1, +1\}$. The **geometric margin** $y_i(\mathbf{w}^\top\mathbf{x}_i + b)/\lVert\mathbf{w}\rVert$ is a point's distance to the boundary; the **hard-margin SVM** maximises the smallest one by minimising $\tfrac12\lVert\mathbf{w}\rVert^2$ subject to $y_if(\mathbf{x}_i) \ge 1$.
- The **soft-margin SVM** equals **hinge loss** plus an L2 penalty ($\lambda = 1/(nC)$); it can be trained by **subgradient descent** (Pegasos).
- The **dual** gives $\mathbf{w} = \sum_i\alpha_iy_i\mathbf{x}_i$ with $0 \le \alpha_i \le C$; only **support vectors** ($\alpha_i > 0$) matter, and the data appear only in dot products.
- A **kernel** $k(\mathbf{x}, \mathbf{z}) = \phi(\mathbf{x})^\top\phi(\mathbf{z})$ replaces those dot products (the **kernel trick**); valid kernels give positive semidefinite Gram matrices. The **RBF** kernel has bandwidth $\gamma$; tune $C$ and $\gamma$ together by cross-validation.
- **Dual coordinate ascent** fits a kernel SVM simply; **kernel ridge regression** has the closed form $\boldsymbol{\alpha} = (K + \lambda I)^{-1}\mathbf{y}$. Both follow the **representer theorem** and cost $O(n^2)$ memory, which limits kernel methods to moderate $n$.
:::
