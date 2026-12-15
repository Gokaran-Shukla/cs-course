---
title: "Least squares and applications"
minutes: 90
objectives:
  - "Explain least squares as a projection and derive the normal equations"
  - "Fit lines, polynomials and other models that are linear in their parameters"
  - "Choose between the normal equations, QR and the SVD, and explain why accuracy differs"
  - "Recognise overfitting and control it with ridge regularisation"
  - "Apply least squares to real problems such as performance modelling and positioning"
---

You timed your new sorting function on eight input sizes, from ten thousand to two million items.
The two-million run took 1.29 seconds. How long will ten million items take? Multiplying by five
says about 6.45 seconds, but you know a good sort costs about $n\log n$, not $n$, so the answer
should be a little more. The timings are noisy, and you have eight measurements but only a few
unknown constants in your model, so no formula fits all the data exactly. You need the constants
that fit **best**. That is a **least-squares** problem, the most used tool in all of data analysis.
It fits curves to experiments, trains linear regression models, locates your phone, calibrates
cameras and sharpens blurred images. Everything in it comes from earlier lessons: projections
(lesson 4) explain it, and QR and the SVD (lessons 4 and 6) compute it safely.

## When there is no solution, find the best one

With more equations than unknowns, $A\mathbf{x} = \mathbf{b}$ ($A$ is $m \times n$ with $m > n$)
usually has no solution: $\mathbf{b}$ is not in the column space (lesson 3). Instead of giving up,
measure how badly each $\mathbf{x}$ fails by its **residual** $\mathbf{r} = \mathbf{b} -
A\mathbf{x}$, and choose $\mathbf{x}$ to make the residual as small as possible in length:

$$
\hat{\mathbf{x}} = \operatorname*{arg\,min}_{\mathbf{x}} \lVert A\mathbf{x} - \mathbf{b} \rVert^2
= \operatorname*{arg\,min}_{\mathbf{x}} \sum_{i=1}^{m} \bigl( (A\mathbf{x})_i - b_i \bigr)^2 .
$$

The minimiser $\hat{\mathbf{x}}$ is the **least-squares solution**: it minimises the **sum of
squared residuals**. Why squares rather than absolute values? Squares are smooth, treat positive and
negative errors alike, make the answer a linear system (as you are about to see), and give the
most likely answer when the measurement errors are independent and normally distributed
(math-222).

Lesson 4 has already solved this problem. As $\mathbf{x}$ varies, $A\mathbf{x}$ runs over the column
space of $A$, so we want the point of the column space nearest to $\mathbf{b}$: the projection
$\mathbf{p} = A\hat{\mathbf{x}}$. The residual $\mathbf{b} - A\hat{\mathbf{x}}$ must be perpendicular
to every column, which gives the **normal equations**:

$$
A^TA\,\hat{\mathbf{x}} = A^T\mathbf{b}.
$$

```text
            b                     the residual  r = b - A x_hat
            |\                    is perpendicular to the plane
            | \  r
            |  \
   ---------+---p-----------      column space of A  (all possible A x)
           0     p = A x_hat
```

If you know some calculus, you can reach the same equations without pictures: the gradient of
$f(\mathbf{x}) = \lVert A\mathbf{x} - \mathbf{b} \rVert^2$ is $2A^T(A\mathbf{x} - \mathbf{b})$, and
setting it to zero gives the normal equations (math-223 covers gradients). When the columns of $A$
are independent, $A^TA$ is invertible (lesson 4) and the least-squares solution is unique.

:::example The best line through three points
**Problem.** Find the straight line $y = c_0 + c_1 t$ that best fits the points $(0, 6)$, $(1, 0)$
and $(2, 0)$ in the least-squares sense.

**Plan.** Each point gives one equation $c_0 + c_1 t_i = y_i$. Write them as $A\mathbf{c} =
\mathbf{y}$, then solve the normal equations.

**Solution.**

1. The equations $c_0 = 6$, $c_0 + c_1 = 0$, $c_0 + 2c_1 = 0$ have no common solution. In matrix form, $A = \begin{pmatrix} 1 & 0 \\ 1 & 1 \\ 1 & 2 \end{pmatrix}$ and $\mathbf{y} = (6, 0, 0)$.
2. $A^TA = \begin{pmatrix} 3 & 3 \\ 3 & 5 \end{pmatrix}$ (the number of points, $\sum t_i$, $\sum t_i^2$) and $A^T\mathbf{y} = \begin{pmatrix} 6 \\ 0 \end{pmatrix}$ ($\sum y_i$ and $\sum t_iy_i$).
3. Solve $3c_0 + 3c_1 = 6$ and $3c_0 + 5c_1 = 0$: subtracting gives $2c_1 = -6$, so $c_1 = -3$ and $c_0 = 5$.
4. The best line is $y = 5 - 3t$. Its values at the data points are $\mathbf{p} = (5, 2, -1)$, and the residuals are $\mathbf{r} = (1, -2, 1)$, with sum of squares $1 + 4 + 1 = 6$.

**Check.** The residual must be orthogonal to both columns of $A$: $(1, 1, 1) \cdot (1, -2, 1) = 0$
and $(0, 1, 2) \cdot (1, -2, 1) = 0$. ✓ The first of these says the residuals add to zero, which
is true of every least-squares line with an intercept.
:::

```python run
import numpy as np

t = np.array([0.0, 1, 2])
y = np.array([6.0, 0, 0])
A = np.column_stack([np.ones_like(t), t])        # columns: 1 and t
c = np.linalg.solve(A.T @ A, A.T @ y)            # the normal equations
r = y - A @ c
print("c =", c, " residual =", r, " sum of squares =", r @ r)
print("A^T r =", A.T @ r, "(orthogonal to the columns)")

c2, rss, rank, sing = np.linalg.lstsq(A, y, rcond=None)   # the library routine
print("lstsq:", c2, " residual sum of squares:", rss, " rank:", rank)
```

`np.linalg.lstsq` returns four things: the solution, the residual sum of squares (as a length-1
array, or empty if the rank is deficient or $m \le n$), the rank, and the singular values of $A$.
Pass `rcond=None` to use the modern default tolerance.

## Models that are linear in their parameters

The line was only the start. Least squares fits any model of the form

$$
y \approx c_1 f_1(t) + c_2 f_2(t) + \dots + c_n f_n(t),
$$

where the $f_j$ are fixed functions you choose and the unknown coefficients $c_j$ appear
linearly. The functions themselves can be as curved as you like. Column $j$ of the **design
matrix** $A$ holds $f_j$ evaluated at every data point: $a_{ij} = f_j(t_i)$. Some common choices:

| Model | Basis functions $f_j(t)$ | Typical use |
|---|---|---|
| straight line | $1, t$ | trends, calibration |
| polynomial of degree $d$ | $1, t, t^2, \dots, t^d$ | smooth curves |
| periodic | $1, \cos\omega t, \sin\omega t, \dots$ | seasons, tides, signals |
| running time | $n\log n, \; n, \; 1$ | performance prediction |
| several inputs | $1, x_1, x_2, \dots, x_d$ | **linear regression** in statistics and machine learning |

A model like $y = ae^{bt}$ is *not* linear in $b$, but taking logarithms turns it
into $\ln y = \ln a + bt$, which is. Models that cannot be linearised need iterative methods, such as Gauss–Newton, which solve a least-squares problem at each step.

:::example Predicting a sort's running time
**Problem.** A sort was timed at $n = 10^4, 2 \times 10^4, 5 \times 10^4, 10^5, 2 \times 10^5, 5
\times 10^5, 10^6, 2 \times 10^6$ items, taking $0.00458$, $0.00901$, $0.02525$, $0.05356$,
$0.10354$, $0.28332$, $0.62266$ and $1.2898$ seconds. Fit $T(n) = a\,n\log_2 n + b\,n + c$ and predict
$T(10^7)$. Compare with a straight-line fit.

**Plan.** Build the $8 \times 3$ design matrix with columns $n\log_2 n$, $n$ and $1$; solve by least
squares; evaluate the model at $n = 10^7$.

**Solution.** The code below does it.

1. The fitted constants are about $a = 3.2 \times 10^{-8}$, $b = -2.5 \times 10^{-8}$, $c = -5 \times 10^{-5}$ (the last two are small and partly fit the noise).
2. The model predicts about **7.2 seconds** for $10^7$ items.
3. A straight line $T = c_0 + c_1 n$ predicts only about 6.45 seconds, because it cannot bend upwards like $n\log n$.

**Check.** These timings were in fact generated from $T = 3.1 \times 10^{-8}\,n\log_2 n + 2 \times
10^{-9}\,n + 4 \times 10^{-4}$ with 3% random noise, whose true value at $10^7$ is about 7.23 s. The
$n\log n$ fit is within half a percent; the line is 11% low. Choosing the right basis functions
matters more than anything else in a fit.
:::

```python run
import numpy as np

n = np.array([1e4, 2e4, 5e4, 1e5, 2e5, 5e5, 1e6, 2e6])
T = np.array([0.00458, 0.00901, 0.02525, 0.05356, 0.10354, 0.28332, 0.62266, 1.2898])

A = np.column_stack([n * np.log2(n), n, np.ones_like(n)])     # design matrix
coef, *_ = np.linalg.lstsq(A, T, rcond=None)
print("a, b, c =", coef)
N = 1e7
print(f"n log n model predicts T(1e7) = {coef @ [N * np.log2(N), N, 1]:.2f} s")

line, *_ = np.linalg.lstsq(np.column_stack([np.ones_like(n), n]), T, rcond=None)
print(f"straight line predicts      T(1e7) = {line @ [1, N]:.2f} s")
print("residuals of the n log n fit (ms):", ((T - A @ coef) * 1000).round(2))
```

How good is a fit? The **coefficient of determination** $R^2 = 1 - \sum r_i^2 / \sum (y_i -
\bar y)^2$ compares the residual with the spread of the data around its mean: 1 is a perfect fit,
0 is no better than predicting the mean (exercise 2). But a high $R^2$ does not prove the model is
right: always look at the residuals. If they show a pattern (all positive at the ends, negative in
the middle), the model is missing a shape.

## Three ways to compute it

There are three standard algorithms, and the differences matter.

1. **Normal equations.** Form $A^TA$ and $A^T\mathbf{b}$ and solve (by Cholesky, since $A^TA$ is
   symmetric positive definite). Fastest, about $mn^2$ flops, but $\kappa(A^TA) = \kappa(A)^2$:
   forming $A^TA$ squares the condition number, so a problem that deserved 10 correct digits may get
   only 4.
2. **QR.** Factor $A = QR$ (Householder, lesson 4). Then $\lVert A\mathbf{x} - \mathbf{b} \rVert$ is
   minimised by solving the triangular system $R\hat{\mathbf{x}} = Q^T\mathbf{b}$. It works with $A$
   itself, so its accuracy is governed by $\kappa(A)$, not $\kappa(A)^2$. About twice the cost of
   the normal equations. The standard choice.
3. **SVD.** $\hat{\mathbf{x}} = A^+\mathbf{b} = V\Sigma^+U^T\mathbf{b}$ (lesson 6). The most
   expensive, and the most robust: it handles rank-deficient or nearly rank-deficient $A$ by
   dropping tiny singular values, and gives the minimum-norm solution. `np.linalg.lstsq` uses an
   SVD-based LAPACK routine.

Why does $\kappa(A^TA) = \kappa(A)^2$? With $A = U\Sigma V^T$, $A^TA = V\Sigma^T\Sigma V^T$, whose
eigenvalues (and singular values) are the $\sigma_i^2$; the ratio of largest to smallest is
$(\sigma_1/\sigma_n)^2$. Polynomial fitting with the monomials $1, t, \dots, t^d$ on $[0, 1]$ is
the classic victim: those functions look more and more alike as the degree grows, so the columns are
nearly dependent. (The matrix $A^TA$ is then close to a multiple of lesson 3's Hilbert matrix.) The
experiment below fits data that is *exactly* a polynomial with all coefficients 1, so any error is
pure rounding:

```python run
import numpy as np

t = np.linspace(0, 1, 100)
print("degree  cond(A)   cond(A^T A)   error: normal eqns     QR      lstsq (SVD)")
for d in [5, 10, 15]:
    A = np.vander(t, d + 1, increasing=True)       # columns 1, t, t^2, ..., t^d
    c_true = np.ones(d + 1)
    b = A @ c_true
    c_normal = np.linalg.solve(A.T @ A, A.T @ b)
    Q, R = np.linalg.qr(A)
    c_qr = np.linalg.solve(R, Q.T @ b)              # R is triangular
    c_svd = np.linalg.lstsq(A, b, rcond=None)[0]
    err = lambda c: np.linalg.norm(c - c_true) / np.linalg.norm(c_true)
    print(f"{d:4}   {np.linalg.cond(A):9.1e} {np.linalg.cond(A.T @ A):11.1e}"
          f"        {err(c_normal):9.1e} {err(c_qr):9.1e} {err(c_svd):9.1e}")
```

At degree 10, $\kappa(A) \approx 2 \times 10^7$: QR and the SVD keep about 9 or 10 digits, as the
rule of thumb predicts, while the normal equations, facing $\kappa \approx 5 \times 10^{14}$, keep
about 3. At degree 15 the normal equations get not a single digit right. (Exact numbers vary by
machine.) The lesson: **use `np.linalg.lstsq` (or QR) unless you know the problem is well
conditioned.** For polynomial fitting, also choose a better basis, such as Chebyshev or Legendre
polynomials (`np.polynomial.Chebyshev.fit`), whose columns are much closer to orthogonal.

## Overfitting and regularisation

More basis functions always reduce the residual on the data you fitted: with as many coefficients
as data points, the fit passes through every point exactly. But the purpose of a model is usually
to predict **new** data, and a curve that chases every wiggle of the noise predicts badly. This is
**overfitting**. The standard way to detect it is to hold back some data: fit on a **training set**,
measure the error on a separate **test** (or **validation**) set.

```python run
import numpy as np

rng = np.random.default_rng(3)
f = lambda t: np.sin(2 * np.pi * t)
t_train = np.linspace(0, 1, 15)
y_train = f(t_train) + 0.15 * rng.normal(size=15)        # noisy measurements
t_test = np.linspace(0, 1, 201)
y_test = f(t_test)                                        # the truth, for testing
rms = lambda r: np.sqrt(np.mean(r**2))

print("degree  train RMS   test RMS")
for d in [1, 3, 5, 9, 14]:
    A = np.vander(t_train, d + 1, increasing=True)
    c = np.linalg.lstsq(A, y_train, rcond=None)[0]
    pred = np.vander(t_test, d + 1, increasing=True) @ c
    print(f"{d:5}   {rms(A @ c - y_train):8.3f}   {rms(pred - y_test):8.3f}")
```

Degree 1 **underfits** (a line cannot follow a sine wave: both errors are large). Degree 5 does
best on the test set. Degree 14 has 15 coefficients for 15 points: its training error is zero and
its test error is large (about 8, for a signal of size 1), because between the data points the curve swings wildly. The fitted
coefficients tell the same story: they become huge, with large positive and negative terms
cancelling.

**Ridge regression** (also called **Tikhonov regularisation**) fights this by penalising large
coefficients. It minimises

$$
\lVert A\mathbf{x} - \mathbf{b} \rVert^2 + \lambda \lVert \mathbf{x} \rVert^2,
\qquad\text{so}\qquad
(A^TA + \lambda I)\,\hat{\mathbf{x}}_\lambda = A^T\mathbf{b},
$$

for a chosen $\lambda > 0$. The matrix $A^TA + \lambda I$ has eigenvalues $\sigma_i^2 + \lambda \ge
\lambda$, so it is always invertible and much better conditioned. The SVD shows exactly what ridge
does:

$$
\hat{\mathbf{x}}_\lambda = \sum_i \frac{\sigma_i}{\sigma_i^2 + \lambda}\,(\mathbf{u}_i \cdot \mathbf{b})\,\mathbf{v}_i .
$$

Compare plain least squares, $\sum_i \frac{1}{\sigma_i}(\mathbf{u}_i \cdot \mathbf{b})\mathbf{v}_i$.
For large $\sigma_i$ (strong, reliable directions) the two factors agree. For $\sigma_i \ll
\sqrt\lambda$ (weak directions, where dividing by a tiny $\sigma_i$ amplifies noise), ridge's factor
is close to $\sigma_i/\lambda \approx 0$: those directions are switched off smoothly. The value of
$\lambda$ is chosen by trying several and keeping the one with the best validation error.

```python run
import numpy as np

rng = np.random.default_rng(3)
f = lambda t: np.sin(2 * np.pi * t)
t_train = np.linspace(0, 1, 15)
y_train = f(t_train) + 0.15 * rng.normal(size=15)
t_test = np.linspace(0, 1, 201)
rms = lambda r: np.sqrt(np.mean(r**2))

A = np.vander(t_train, 15, increasing=True)              # degree 14: badly overfitted
U, s, Vt = np.linalg.svd(A, full_matrices=False)
print("singular values range from", s[0].round(2), "down to", s[-1])
print("  lambda    train RMS  test RMS   |coefficients|")
for lam in [0, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2, 1]:
    c = Vt.T @ ((s / (s**2 + lam)) * (U.T @ y_train))     # ridge via the SVD
    pred = np.vander(t_test, 15, increasing=True) @ c
    print(f"{lam:8.0e}   {rms(A @ c - y_train):8.3f}  {rms(pred - f(t_test)):8.3f}   {np.linalg.norm(c):12.1f}")
```

A tiny $\lambda$ already tames the degree-14 polynomial; around $\lambda = 10^{-6}$ its test error is
comparable with the best low-degree fit; a large $\lambda$ shrinks everything towards zero and
underfits again. This trade-off between fitting the data and keeping the model simple is the
**bias–variance trade-off**, and ridge regression (with its cousin the lasso) is one of the core
methods of statistical learning; Hastie, Tibshirani and Friedman's *The Elements of Statistical
Learning*, chapter 3, is the classic account.

## Least squares in the wild

Least squares turns up wherever there are more measurements than unknowns. One more example shows
a useful trick: **linearising** a problem that does not look linear.

:::example Locating a phone from tower distances
**Problem.** Four radio towers stand at $(0, 0)$, $(10, 0)$, $(0, 10)$ and $(10, 10)$ (kilometres).
Signal timing gives the phone's distances to them as $d = 5.1$, $8.0123$, $6.7882$ and $9.0995$ km,
each with a small error. Estimate the phone's position $(x, y)$.

**Plan.** Each tower gives a circle, $(x - x_i)^2 + (y - y_i)^2 = d_i^2$, which is quadratic in $x$
and $y$. Subtracting the first tower's equation from each of the others cancels the $x^2 + y^2$
terms and leaves three **linear** equations in two unknowns, which we solve by least squares.

**Solution.**

1. Expanding and subtracting tower 1's equation from tower $i$'s gives $2(x_i - x_1)x + 2(y_i - y_1)y = d_1^2 - d_i^2 + x_i^2 + y_i^2 - x_1^2 - y_1^2$.
2. With the numbers: $20x = 61.8137$, $20y = 79.9303$, and $20x + 20y = 143.2083$. Divide by 20: $x = 3.0907$, $y = 3.9965$, $x + y = 7.1604$. These disagree slightly, because of the measurement errors.
3. With $A = \begin{pmatrix} 1 & 0 \\ 0 & 1 \\ 1 & 1 \end{pmatrix}$ and $\mathbf{b} = (3.0907, 3.9965, 7.1604)$: $A^TA = \begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}$ and $A^T\mathbf{b} = (10.2511, 11.1569)$.
4. Solving: $x = (2 \cdot 10.2511 - 11.1569)/3 \approx 3.1151$ and $y = (2 \cdot 11.1569 - 10.2511)/3 \approx 4.0209$.

**Check.** The distances were generated from the true position $(3, 4)$, with errors of $0.1$,
$-0.05$, $0.08$ and $-0.12$ km added. The estimate is about 117 m from the truth, in line with
measurement errors of about 100 m. Real GPS solves a version of this problem (with a fourth unknown
for the receiver's clock error), and refines the linearised answer by a few Gauss–Newton steps.
:::

```python run
import numpy as np

towers = np.array([[0, 0], [10, 0], [0, 10], [10, 10]], dtype=float)
d = np.array([5.1, 8.0123, 6.7882, 9.0995])

M = 2 * (towers[1:] - towers[0])                       # one row per tower after the first
rhs = d[0]**2 - d[1:]**2 + (towers[1:]**2).sum(axis=1) - (towers[0]**2).sum()
pos, *_ = np.linalg.lstsq(M, rhs, rcond=None)
print("estimated position:", pos.round(4))
print("error from the true (3, 4):", np.linalg.norm(pos - [3, 4]).round(4), "km")
print("distances from the estimate:", np.linalg.norm(towers - pos, axis=1).round(3))
print("measured distances:         ", d)
```

A few more places where you will meet least squares:

* **Linear regression** in statistics and machine learning is exactly this lesson with many input
  features. Scikit-learn's `LinearRegression` and `Ridge` solve it with the methods above.
* **Computer vision** calibrates cameras, stitches panoramas and reconstructs 3-D scenes by
  least-squares fits of geometric models to thousands of matched points.
* **Signal processing** fits sums of sines (the discrete Fourier transform is a least-squares fit
  with an orthogonal design matrix, so it needs no solve at all), and deblurs images with
  regularised least squares.
* **Recommender systems**, this module's project, fit a low-rank matrix to the known ratings; the
  popular "alternating least squares" algorithm solves one small least-squares problem per user and
  per film, in turn.

:::warning Common mistakes
1. **Solving the normal equations for an ill-conditioned problem.** Forming $A^TA$ squares the
   condition number. Use `np.linalg.lstsq` or QR.
2. **`np.linalg.solve(A, b)` with a rectangular `A`.** `solve` needs a square matrix and raises an
   error. Least squares needs `lstsq`.
3. **Forgetting the intercept.** A design matrix without a column of ones forces the fit through
   the origin. Include $f_1 = 1$ unless the model really has no constant term.
4. **Judging a model only by its training error.** More parameters always fit the training data
   better. Use a held-out test set, and prefer the simplest model that predicts well.
5. **Extrapolating far beyond the data.** A fit is only trustworthy where there are measurements; a
   polynomial can do anything outside them. The sort-time prediction is safer because the model
   comes from theory ($n\log n$), not just from curve-shape.
6. **Badly scaled columns.** Columns of wildly different sizes (like $n\log n \approx 4 \times 10^7$
   next to $1$) inflate the condition number. `lstsq` copes, but rescaling inputs (say, $n$ in
   millions) is good practice, and it is essential for ridge regression, whose penalty treats all
   coefficients alike.
7. **Linearising and forgetting what it does to the errors.** Fitting $\ln y$ instead of $y$
   minimises errors in the logarithm, which weights small $y$ values more heavily. Sometimes that is
   right, sometimes not; know which you are doing.
:::

:::quiz Quick check
- q: "Which statements about the least-squares solution $\\hat{\\mathbf{x}}$ of $A\\mathbf{x} \\approx \\mathbf{b}$ are true? Select all that apply."
  type: multi
  options: ["$A\\hat{\\mathbf{x}}$ is the projection of $\\mathbf{b}$ onto the column space of $A$", "The residual $\\mathbf{b} - A\\hat{\\mathbf{x}}$ is orthogonal to every column of $A$", "The residual is always zero", "$\\hat{\\mathbf{x}}$ satisfies $A^TA\\hat{\\mathbf{x}} = A^T\\mathbf{b}$"]
  answer: [A, B, D]
  solution: |
    1. A: $A\mathbf{x}$ ranges over the column space, and the nearest point to $\mathbf{b}$ there is the projection.
    2. B: that is the defining property of the projection, and it is what the normal equations say.
    3. C is false: the residual is zero only when $\mathbf{b}$ happens to lie in the column space.
    4. D: these are the normal equations.
- q: "A matrix $A$ has condition number $10^6$. Roughly what is the condition number of $A^TA$?"
  options: ["$10^{12}$", "$10^6$", "$10^3$", "$2 \\times 10^6$"]
  answer: A
  solution: |
    1. The singular values of $A^TA$ are the squares $\sigma_i^2$.
    2. So $\kappa(A^TA) = (\sigma_1/\sigma_n)^2 = \kappa(A)^2 = 10^{12}$.
    3. In double precision that leaves only about 4 of 16 digits, against about 10 for QR. B, C and D are not how condition numbers combine.
- q: "You fit polynomials of increasing degree to 20 noisy points. Training error keeps falling, but test error falls and then rises sharply. What is happening?"
  options: ["Overfitting: the high-degree fits follow the noise", "Underfitting: the high-degree fits are too simple", "A bug: training and test error always move together", "Rounding error in `lstsq`"]
  answer: A
  solution: |
    1. Extra coefficients let the curve pass closer to every training point, including its noise, so training error falls.
    2. Between and beyond the points, a curve that chases noise oscillates, so test error rises: overfitting.
    3. B is the opposite situation (both errors high at low degree). C is false: the two errors often diverge. D is possible at very high degree but does not explain the typical U-shaped test error.
- q: "In ridge regression, what happens to the contribution of a direction with a very small singular value $\\sigma_i \\ll \\sqrt{\\lambda}$?"
  options: ["It is multiplied by about $\\sigma_i/\\lambda$, so it is almost removed", "It is multiplied by $1/\\sigma_i$, so it is amplified", "It is unchanged", "It becomes negative"]
  answer: A
  solution: |
    1. Ridge's factor is $\sigma_i/(\sigma_i^2 + \lambda)$.
    2. When $\sigma_i^2 \ll \lambda$, this is about $\sigma_i/\lambda$, which is tiny: the noisy direction is suppressed.
    3. B is plain least squares, which amplifies noise along weak directions; that is exactly the problem ridge solves.
:::

## Exercises

:::exercise [easy] Fit a straight line
Write `fit_line(t, y)` returning `(c0, c1)` for the least-squares line $y = c_0 + c_1t$, by
building the design matrix and calling `np.linalg.lstsq`.

```python starter
import numpy as np

def fit_line(t, y):
    pass
```

```python tests
import numpy as np
c0, c1 = fit_line([0, 1, 2], [6, 0, 0])
assert abs(c0 - 5) < 1e-10 and abs(c1 + 3) < 1e-10, "the worked example: y = 5 - 3t"
c0, c1 = fit_line([1, 2, 3, 4], [3, 5, 7, 9])
assert abs(c0 - 1) < 1e-10 and abs(c1 - 2) < 1e-10, "points exactly on y = 1 + 2t"
rng = np.random.default_rng(0)
t = rng.uniform(0, 10, 50); y = 4 - 0.5 * t + 0.01 * rng.normal(size=50)
c0, c1 = fit_line(t, y)
assert abs(c0 - 4) < 0.02 and abs(c1 + 0.5) < 0.01
```

:::solution
```python
import numpy as np

def fit_line(t, y):
    t = np.asarray(t, dtype=float)
    A = np.column_stack([np.ones_like(t), t])
    c, *_ = np.linalg.lstsq(A, np.asarray(y, dtype=float), rcond=None)
    return float(c[0]), float(c[1])
```
Each data point contributes one row $(1, t_i)$ to the design matrix, so that row times
$(c_0, c_1)$ is the model's prediction at $t_i$. The column of ones carries the intercept. When the
points lie exactly on a line, the residual is zero and least squares recovers the line exactly; with
noise, it recovers it approximately, and more data means a better estimate.
:::
:::

:::exercise [easy] How good is the fit?
Write `r_squared(y, y_hat)` returning $R^2 = 1 - \sum (y_i - \hat y_i)^2 / \sum (y_i - \bar y)^2$.

```python starter
import numpy as np

def r_squared(y, y_hat):
    pass
```

```python tests
import numpy as np
assert abs(r_squared([1, 2, 3], [1, 2, 3]) - 1) < 1e-12, "a perfect fit"
assert abs(r_squared([1, 2, 3], [2, 2, 2])) < 1e-12, "predicting the mean gives 0"
assert abs(r_squared([6, 0, 0], [5, 2, -1]) - (1 - 6 / 24)) < 1e-12, "the worked example: 0.75"
assert r_squared([1, 2, 3], [3, 2, 1]) < 0, "worse than the mean gives a negative value"
```

:::solution
```python
import numpy as np

def r_squared(y, y_hat):
    y = np.asarray(y, dtype=float)
    y_hat = np.asarray(y_hat, dtype=float)
    ss_res = np.sum((y - y_hat)**2)
    ss_tot = np.sum((y - y.mean())**2)
    return float(1 - ss_res / ss_tot)
```
The denominator is the residual of the simplest possible model, "always predict the mean". $R^2$ is
the fraction of that variation the model explains. In the worked example the mean of $(6, 0, 0)$ is
2, so $\sum(y_i - \bar y)^2 = 16 + 4 + 4 = 24$, and the line's residual sum of squares is 6, giving
$R^2 = 0.75$. A least-squares fit that includes an intercept never does worse than the mean, so its
$R^2$ is between 0 and 1; an arbitrary prediction can be worse, giving a negative value.
:::
:::

:::exercise [medium] Polynomial fitting
Write `poly_fit(t, y, d)` that returns the coefficients $(c_0, c_1, \dots, c_d)$ of the
least-squares polynomial $c_0 + c_1t + \dots + c_dt^d$, using `np.vander(..., increasing=True)` and
`np.linalg.lstsq`. Also write `poly_eval(c, t)`.

```python starter
import numpy as np

def poly_fit(t, y, d):
    pass

def poly_eval(c, t):
    pass
```

```python tests
import numpy as np
t = np.linspace(-1, 1, 30)
c = poly_fit(t, 2 - t + 3 * t**2, 2)
assert np.allclose(c, [2, -1, 3]), "exact quadratic data"
rng = np.random.default_rng(1)
y = np.cos(3 * t) + 0.05 * rng.normal(size=30)
c = poly_fit(t, y, 6)
assert len(c) == 7
assert np.allclose(c, np.polynomial.polynomial.polyfit(t, y, 6)), "agrees with NumPy's polyfit"
assert np.allclose(poly_eval([1, 2, 3], [0, 1, 2]), [1, 6, 17])
assert np.allclose(poly_eval(poly_fit([0, 1, 2], [6, 0, 0], 1), [0, 1, 2]), [5, 2, -1])
```

:::hint
`np.vander(t, d + 1, increasing=True)` has columns $1, t, \dots, t^d$. For evaluation, the same
matrix built at the new points times the coefficients gives the values.
:::

:::solution
```python
import numpy as np

def poly_fit(t, y, d):
    A = np.vander(np.asarray(t, dtype=float), d + 1, increasing=True)
    c, *_ = np.linalg.lstsq(A, np.asarray(y, dtype=float), rcond=None)
    return c

def poly_eval(c, t):
    t = np.asarray(t, dtype=float)
    return np.vander(t, len(c), increasing=True) @ np.asarray(c, dtype=float)
```
A polynomial is a model linear in its coefficients, with basis functions $1, t, \dots, t^d$, so the
design matrix is a Vandermonde matrix. `lstsq` handles the moderate ill-conditioning of degree 6 on
$[-1, 1]$ comfortably. NumPy's own `polyfit` does the same computation (after rescaling the
columns), which is why the coefficients agree. For high degrees, switch to a Chebyshev basis, whose
columns are far less alike.
:::
:::

:::exercise [medium] Least squares by QR
Write `lstsq_qr(A, b)` that solves a full-column-rank least-squares problem by the reduced QR
decomposition, using `scipy.linalg.solve_triangular` for $R\hat{\mathbf{x}} = Q^T\mathbf{b}$.

```python starter
import numpy as np
from scipy.linalg import solve_triangular

def lstsq_qr(A, b):
    pass
```

```python tests
import numpy as np
assert np.allclose(lstsq_qr(np.array([[1.0, 0], [1, 1], [1, 2]]), [6, 0, 0]), [5, -3])
rng = np.random.default_rng(4)
A = rng.normal(size=(40, 6)); b = rng.normal(size=40)
assert np.allclose(lstsq_qr(A, b), np.linalg.lstsq(A, b, rcond=None)[0])
t = np.linspace(0, 1, 100)
V = np.vander(t, 11, increasing=True)
x = lstsq_qr(V, V @ np.ones(11))
assert np.linalg.norm(x - 1) < 1e-6, "QR stays accurate where the normal equations fail"
```

:::hint
`Q, R = np.linalg.qr(A)` gives the reduced factorisation by default ($Q$ is $m \times n$). Then
`solve_triangular(R, Q.T @ b)` does back substitution (lesson 3); it assumes an upper-triangular
matrix unless you pass `lower=True`.
:::

:::solution
```python
import numpy as np
from scipy.linalg import solve_triangular

def lstsq_qr(A, b):
    A = np.asarray(A, dtype=float)
    Q, R = np.linalg.qr(A)
    return solve_triangular(R, Q.T @ np.asarray(b, dtype=float))
```
Substituting $A = QR$ into the normal equations gives $R^TQ^TQR\hat{\mathbf{x}} = R^TQ^T\mathbf{b}$,
that is $R^TR\hat{\mathbf{x}} = R^TQ^T\mathbf{b}$; since $R$ is invertible (independent columns), cancel
$R^T$ to get $R\hat{\mathbf{x}} = Q^T\mathbf{b}$. No $A^TA$ is ever formed, so the condition number is
$\kappa(R) = \kappa(A)$, not its square. On the degree-10 Vandermonde problem ($\kappa \approx 2
\times 10^7$), this keeps about 9 digits, while the normal equations keep about 3.
:::
:::

:::exercise [hard] Ridge regression via the SVD
Write `ridge(A, b, lam)` returning the ridge solution $\hat{\mathbf{x}}_\lambda$ that minimises
$\lVert A\mathbf{x} - \mathbf{b}\rVert^2 + \lambda\lVert\mathbf{x}\rVert^2$, computed from the thin
SVD with the filter factors $\sigma_i/(\sigma_i^2 + \lambda)$. Then write
`best_lambda(A_train, b_train, A_val, b_val, lams)` that returns the value in `lams` with the
smallest validation RMS error.

```python starter
import numpy as np

def ridge(A, b, lam):
    pass

def best_lambda(A_train, b_train, A_val, b_val, lams):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
A = rng.normal(size=(30, 5)); b = rng.normal(size=30)
assert np.allclose(ridge(A, b, 0.0), np.linalg.lstsq(A, b, rcond=None)[0]), "lambda = 0 is least squares"
lam = 2.5
assert np.allclose(ridge(A, b, lam), np.linalg.solve(A.T @ A + lam * np.eye(5), A.T @ b))
norms = [np.linalg.norm(ridge(A, b, l)) for l in [0, 0.1, 1, 10, 100]]
assert all(x > y for x, y in zip(norms, norms[1:])), "larger lambda gives smaller coefficients"
t = np.linspace(0, 1, 15)
y = np.sin(2 * np.pi * t) + 0.15 * np.random.default_rng(3).normal(size=15)
tv = np.linspace(0, 1, 201)
lams = [1e-12, 1e-6, 1e-2, 10.0]
best = best_lambda(np.vander(t, 15, increasing=True), y, np.vander(tv, 15, increasing=True), np.sin(2 * np.pi * tv), lams)
assert best == 1e-6, "the smallest and largest lambdas over- and underfit"
```

:::hint
With `U, s, Vt = np.linalg.svd(A, full_matrices=False)`, the solution is
`Vt.T @ (f * (U.T @ b))` where `f = s / (s**2 + lam)`. For `best_lambda`, loop over `lams`, fit on
the training data, and measure `np.sqrt(np.mean((A_val @ x - b_val)**2))`.
:::

:::solution
```python
import numpy as np

def ridge(A, b, lam):
    A = np.asarray(A, dtype=float)
    U, s, Vt = np.linalg.svd(A, full_matrices=False)
    f = s / (s**2 + lam)
    return Vt.T @ (f * (U.T @ np.asarray(b, dtype=float)))

def best_lambda(A_train, b_train, A_val, b_val, lams):
    errors = []
    for lam in lams:
        x = ridge(A_train, b_train, lam)
        errors.append(np.sqrt(np.mean((np.asarray(A_val) @ x - b_val)**2)))
    return lams[int(np.argmin(errors))]
```
Substituting $A = U\Sigma V^T$ into $(A^TA + \lambda I)\mathbf{x} = A^T\mathbf{b}$ gives $V(\Sigma^2 +
\lambda I)V^T\mathbf{x} = V\Sigma U^T\mathbf{b}$, so $V^T\mathbf{x} = (\Sigma^2 + \lambda I)^{-1}\Sigma
U^T\mathbf{b}$: in the $\mathbf{v}$-basis, each coordinate is $\frac{\sigma_i}{\sigma_i^2 +
\lambda}(\mathbf{u}_i \cdot \mathbf{b})$. With $\lambda = 0$ the factor is $1/\sigma_i$, plain least
squares. Every factor decreases as $\lambda$ grows, so the coefficients shrink monotonically, which
the third test checks. One SVD serves every $\lambda$, so a whole validation sweep costs little more
than one fit; in a real project, pass the SVD in rather than recomputing it for each $\lambda$. Note
the validation set must be separate from the training set, or the "best" $\lambda$ would always be
the smallest.
:::
:::

:::exercise [hard] Trilateration
Write `trilaterate(towers, d)` that estimates a 2-D position from the positions of $k \ge 3$
towers (a $k \times 2$ array) and the measured distances `d` to them, by subtracting the first
tower's circle equation from the others and solving the resulting linear system by least squares.

```python starter
import numpy as np

def trilaterate(towers, d):
    pass
```

```python tests
import numpy as np
towers = np.array([[0, 0], [10, 0], [0, 10], [10, 10]], dtype=float)
exact = np.linalg.norm(towers - [3, 4], axis=1)
assert np.allclose(trilaterate(towers, exact), [3, 4]), "exact distances give the exact position"
est = trilaterate(towers, [5.1, 8.0123, 6.7882, 9.0995])
assert np.allclose(est, [3.1151, 4.0209], atol=1e-3), "the worked example"
rng = np.random.default_rng(8)
T = rng.uniform(-20, 20, size=(8, 2)); p = np.array([-2.5, 7.0])
dist = np.linalg.norm(T - p, axis=1) + 0.01 * rng.normal(size=8)
assert np.linalg.norm(trilaterate(T, dist) - p) < 0.05
assert np.allclose(trilaterate(towers[:3], exact[:3]), [3, 4]), "three towers: a square system"
```

:::hint
Expanding $(x - x_i)^2 + (y - y_i)^2 = d_i^2$ and subtracting the version for tower 1 removes
$x^2 + y^2$ and leaves $2(x_i - x_1)x + 2(y_i - y_1)y = d_1^2 - d_i^2 + x_i^2 + y_i^2 - x_1^2 - y_1^2$.
Build one row per tower $i \ge 2$ with NumPy slicing, then call `lstsq`.
:::

:::solution
```python
import numpy as np

def trilaterate(towers, d):
    P = np.asarray(towers, dtype=float)
    d = np.asarray(d, dtype=float)
    M = 2 * (P[1:] - P[0])
    rhs = d[0]**2 - d[1:]**2 + (P[1:]**2).sum(axis=1) - (P[0]**2).sum()
    pos, *_ = np.linalg.lstsq(M, rhs, rcond=None)
    return pos
```
The circle equations are quadratic, but they all share the same $x^2 + y^2$, so differences of them
are linear: geometrically, each difference is the straight line through the two intersection points
of a pair of circles. With exact distances, all the lines meet at the true position; with noise they
nearly meet, and least squares finds the best compromise. With three towers the system is $2 \times
2$ and square. The method needs the towers not to lie on one line (otherwise $M$ has rank 1). It is
also a good starting point for a non-linear refinement (Gauss–Newton on the original distances),
because subtracting equations distorts the error weighting slightly.
:::
:::

:::summary
- With more equations than unknowns, choose $\hat{\mathbf{x}}$ to minimise $\lVert A\mathbf{x} - \mathbf{b}\rVert^2$. Geometrically $A\hat{\mathbf{x}}$ is the projection of $\mathbf{b}$, and the residual is orthogonal to the columns: $A^TA\hat{\mathbf{x}} = A^T\mathbf{b}$.
- Any model linear in its parameters (lines, polynomials, sines, $n\log n$, linear regression) is fitted by building a **design matrix** of basis functions evaluated at the data.
- Three algorithms: the **normal equations** (fast, but square the condition number), **QR** (the standard, $R\hat{\mathbf{x}} = Q^T\mathbf{b}$), and the **SVD** (robust, minimum-norm, used by `np.linalg.lstsq`).
- More parameters always reduce training error; judge models on held-out data to avoid **overfitting**.
- **Ridge regression** adds $\lambda\lVert\mathbf{x}\rVert^2$; in SVD terms it replaces $1/\sigma_i$ by $\sigma_i/(\sigma_i^2 + \lambda)$, damping the noisy weak directions. Choose $\lambda$ by validation.
- Many non-linear problems can be **linearised** (logarithms, subtracting equations) and then solved by least squares: GPS, camera calibration, curve fitting and recommender systems all rest on it.
:::
