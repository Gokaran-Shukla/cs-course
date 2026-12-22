---
title: "Interpolation and approximation"
minutes: 90
objectives:
  - "Construct the interpolating polynomial in Lagrange and barycentric form, and explain why the monomial (Vandermonde) approach is ill conditioned"
  - "Use the interpolation error formula to explain the Runge phenomenon and why Chebyshev points cure it"
  - "Relate the smoothness of a function to how fast its Chebyshev approximations converge"
  - "Interpolate data with piecewise-linear and cubic splines, choose boundary conditions, and measure their order"
  - "Decide when to interpolate and when to fit by least squares"
---

A spectrometer records the brightness of a star at wavelengths 200 nm apart, and you want the
wavelength of peak emission, which tells you the star's temperature. A simulation stores a
potential on a grid, and a particle sits between grid points. A table gives a material property at
round temperatures, and your experiment ran at 293.7 K. In all three cases you know a function only
at a few points and need it everywhere else. **Interpolation** builds a function that passes exactly
through the known points; **approximation** builds a simpler function that stays close to a
complicated one. Done naively, both go spectacularly wrong. Done well, a polynomial of degree 30 can
represent a smooth function to 15 digits, which is how many special-function libraries and spectral
methods (lesson 8) work.

## The interpolating polynomial

Given $n + 1$ points $(x_0, y_0), \dots, (x_n, y_n)$ with distinct **nodes** $x_j$, there is exactly
one polynomial $p$ of degree at most $n$ with $p(x_j) = y_j$ for all $j$. Uniqueness is easy: the
difference of two such polynomials has degree $\le n$ and $n + 1$ roots, so it is zero.

How should you *compute* it? The obvious way writes $p(x) = c_0 + c_1x + \dots + c_nx^n$ and solves the
linear system $Vc = y$, where $V_{jk} = x_j^k$ is the **Vandermonde matrix**. This is a bad idea: on
equally spaced points in $[-1, 1]$ the condition number of $V$ grows exponentially, because $x^{18}$
and $x^{20}$ look almost identical on the interval. By lesson 1, you lose $\log_{10}\kappa(V)$ digits
in the coefficients.

```python run
import numpy as np

for n in [5, 10, 20, 40]:
    x = np.linspace(-1, 1, n + 1)
    print(f"n = {n:2d}: cond(Vandermonde) = {np.linalg.cond(np.vander(x)):.1e}")
```

The **Lagrange form** avoids solving anything. Define the **cardinal functions**

$$ \ell_j(x) = \prod_{k \ne j} \frac{x - x_k}{x_j - x_k}, $$

which equal 1 at $x_j$ and 0 at every other node. Then $p(x) = \sum_j y_j\,\ell_j(x)$ obviously
interpolates. Evaluated directly it costs $O(n^2)$ per point. Rearranging gives the
**barycentric formula**, which is $O(n)$ per point once the **weights**
$w_j = 1/\prod_{k\ne j}(x_j - x_k)$ are known, and which is numerically stable:

$$ p(x) = \frac{\displaystyle\sum_j \frac{w_j}{x - x_j}\, y_j}{\displaystyle\sum_j \frac{w_j}{x - x_j}} . $$

(The denominator is the barycentric formula applied to the constant function 1, which is why the
formula is exact for constants and stable.) `scipy.interpolate.BarycentricInterpolator` implements it.

```python run
import numpy as np
from scipy.interpolate import BarycentricInterpolator

x = np.array([0.0, 1.0, 2.0, 4.0])
y = np.array([1.0, 3.0, 2.0, 5.0])

def lagrange(x_nodes, y_nodes, t):
    total = 0.0
    for j in range(len(x_nodes)):
        others = np.delete(x_nodes, j)
        total += y_nodes[j] * np.prod((t - others) / (x_nodes[j] - others))
    return total

p = BarycentricInterpolator(x, y)
for t in [0.0, 1.5, 3.0]:
    print(f"p({t}) Lagrange = {lagrange(x, y, t):.6f}, barycentric = {float(p(t)):.6f}")
```

## The error formula and the Runge phenomenon

If $f$ has $n + 1$ continuous derivatives and $p$ interpolates it at $x_0, \dots, x_n$, then for each
$x$ there is a $\xi$ in the span of the points with

$$ f(x) - p(x) = \frac{f^{(n+1)}(\xi)}{(n+1)!}\,\prod_{j=0}^{n} (x - x_j) . $$

Two factors control the error: how wild the high derivatives of $f$ are, and the **node polynomial**
$\omega(x) = \prod_j (x - x_j)$, which depends only on where you put the points. For equally spaced
points, $\omega$ is tiny in the middle of the interval and enormous near the ends, about $2^n$ times
larger. For functions whose derivatives grow fast, this ruins everything: the interpolants oscillate
wildly near the ends, and the oscillations grow as you add points. This is the **Runge phenomenon**
(Carl Runge, 1901).

The cure is to cluster the nodes near the ends. The **Chebyshev points**
$x_j = \cos(j\pi/n)$, $j = 0, \dots, n$, are the projections onto the axis of equally spaced points on a
semicircle. Their node polynomial is essentially a Chebyshev polynomial, which oscillates with *equal*
height everywhere, and its maximum is the smallest possible up to a small factor. On an interval
$[a, b]$, map them with $x \mapsto \tfrac{a+b}{2} + \tfrac{b-a}{2}x$.

```text
equispaced:  |    |    |    |    |    |    |    |    |
Chebyshev:   |  |   |      |         |      |   |  ||
            -1                0                     1
```

:::example A Lorentzian line shape
**Problem.** A spectral line broadened by collisions has the **Lorentzian** profile
$f(x) = 1/(1 + 25x^2)$ on $[-1, 1]$ (frequency measured from the line centre, in units of a few
widths). This is Runge's own example. Interpolate it with polynomials of degree $n = 5$ to 80 on
equispaced and Chebyshev points, and plot the maximum error.

**Plan.** Build both interpolants with `BarycentricInterpolator`, evaluate on a fine grid, and plot the
maximum error on a semi-log scale (a straight line there means geometric convergence).

**Solution.**

1. For each $n$, nodes `np.linspace(-1, 1, n + 1)` and `np.cos(np.pi * np.arange(n + 1) / n)`.
2. Compute $\max|f - p|$ on 2001 points.
3. Plot with a logarithmic $y$ axis.

```python run
import numpy as np
import matplotlib.pyplot as plt
from scipy.interpolate import BarycentricInterpolator

f = lambda x: 1 / (1 + 25 * x**2)
xx = np.linspace(-1, 1, 2001)
ns = np.arange(4, 81, 4)
err_eq, err_ch = [], []
for n in ns:
    xe = np.linspace(-1, 1, n + 1)
    xc = np.cos(np.pi * np.arange(n + 1) / n)
    err_eq.append(np.abs(BarycentricInterpolator(xe, f(xe))(xx) - f(xx)).max())
    err_ch.append(np.abs(BarycentricInterpolator(xc, f(xc))(xx) - f(xx)).max())
for n, a, b in zip(ns[4::5], err_eq[4::5], err_ch[4::5]):
    print(f"n = {n:2d}: equispaced {a:9.2e}   Chebyshev {b:9.2e}")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.8))
xe = np.linspace(-1, 1, 13)
xc = np.cos(np.pi * np.arange(13) / 12)
ax1.plot(xx, f(xx), "k", lw=2, label="Lorentzian")
ax1.plot(xx, BarycentricInterpolator(xe, f(xe))(xx), label="equispaced, n = 12")
ax1.plot(xx, BarycentricInterpolator(xc, f(xc))(xx), "--", label="Chebyshev, n = 12")
ax1.set_ylim(-1, 2)
ax1.set_xlabel("$x$")
ax1.legend()
ax2.semilogy(ns, err_eq, "o-", label="equispaced")
ax2.semilogy(ns, err_ch, "s-", label="Chebyshev")
ax2.set_xlabel("degree $n$")
ax2.set_ylabel("max error")
ax2.legend()
fig.tight_layout()
plt.show()
```

**Check.** The equispaced error *grows* exponentially, past $10^{14}$ at $n = 80$, with the familiar
oscillations at the ends in the left panel. The Chebyshev error falls in a straight line on the
semi-log plot, reaching about $10^{-7}$ at $n = 80$. Same function, same degree, same algorithm: only
the nodes changed. The function is smooth on the real line, so why the trouble? It has poles at
$x = \pm i/5$ in the complex plane, close to the interval, and those limit how well any polynomial can
approximate it; the next section makes that precise.
:::

## How fast can approximation converge?

For Chebyshev interpolation the convergence rate depends on the smoothness of $f$, a theme that
runs through Trefethen's *Approximation Theory and Approximation Practice*:

| Smoothness of $f$ on $[-1, 1]$ | Error of degree-$n$ Chebyshev interpolant |
|---|---|
| $f$ has $\nu$ derivatives, the $\nu$-th of bounded variation | $O(n^{-\nu})$ (**algebraic**) |
| $f$ analytic in an ellipse around the interval (sum of semi-axes $\rho$) | $O(\rho^{-n})$ (**geometric**, also called spectral) |
| $f$ entire, such as $e^x$ | faster than any geometric rate |

For the Lorentzian, the poles at $\pm i/5$ give $\rho = 0.2 + \sqrt{1.04} \approx 1.22$, so the error
should fall like $1.22^{-n}$: a factor of 10 every 12 degrees or so, which matches the slope of the
plot above. For $|x|^3$, whose third derivative jumps at 0, convergence is only like $n^{-3}$.

`numpy.polynomial.Chebyshev.interpolate` builds the interpolant in the **Chebyshev basis**
$T_k(x) = \cos(k \arccos x)$, which is as well conditioned as a basis can be (the opposite of the
monomials):

```python run
import numpy as np
from numpy.polynomial import Chebyshev

xx = np.linspace(-1, 1, 2001)
funcs = {"exp(x)": np.exp, "|x|^3": lambda x: np.abs(x)**3, "Lorentzian": lambda x: 1 / (1 + 25 * x**2)}
print("  n " + "".join(f"{name:>14}" for name in funcs))
for n in [4, 8, 16, 32, 64]:
    row = [np.abs(Chebyshev.interpolate(f, n)(xx) - f(xx)).max() for f in funcs.values()]
    print(f"{n:3d} " + "".join(f"{e:14.1e}" for e in row))
p = Chebyshev.interpolate(np.exp, 16)
print("first Chebyshev coefficients of exp:", np.round(p.coef[:6], 8))
```

The exponential reaches rounding level at degree 16, and its coefficients fall off super-exponentially,
which is how you can *see* smoothness: the size of the last coefficients estimates the error. Each time
the degree doubles, $|x|^3$ gains a factor of about 8, as $n^{-3}$ predicts.

## Piecewise interpolation and splines

Often you do not choose the nodes: data come on a fixed grid, often equally spaced. Then use
**piecewise** polynomials of low degree, and refine by adding points rather than raising the degree.

**Piecewise-linear** interpolation (`np.interp`) joins the dots. On a grid of spacing $h$ its error is
at most $\tfrac{h^2}{8}\max|f''|$: second order, robust, but with kinks.

A **cubic spline** uses a cubic on each interval, chosen so that the whole curve has continuous first
and second derivatives. That leaves two free conditions, set at the ends:

| Boundary condition | Meaning | Use when |
|---|---|---|
| `"not-a-knot"` (SciPy default) | the third derivative is also continuous at the second and second-last nodes | no information about the ends |
| `"natural"` | $s'' = 0$ at the ends | the physics really has zero curvature there (a thin elastic beam, the origin of the word *spline*) |
| `"clamped"` or given $s'$ | $s'$ is prescribed at the ends | you know the slopes |
| `"periodic"` | values and derivatives match at both ends | periodic data, such as an angle |

The error of a cubic spline with good end conditions is $O(h^4)$, and its derivative is $O(h^3)$
accurate, which makes splines excellent for differentiating smooth tabulated data. `CubicSpline`
returns an object you can evaluate, differentiate (`.derivative()`), integrate and find roots of.

When data are **monotone** or **positive** (a cumulative distribution, a concentration) a cubic spline
may overshoot and produce unphysical wiggles. `PchipInterpolator` (piecewise cubic Hermite) chooses its
slopes to preserve monotonicity, at the cost of only $C^1$ smoothness.

:::example The peak of a sampled solar spectrum
**Problem.** A black body at the Sun's surface temperature $T = 5800$ K emits spectral radiance
$B(\lambda) = \dfrac{2hc^2}{\lambda^5}\dfrac{1}{e^{hc/\lambda k_BT} - 1}$. You measure it only at
wavelengths from 200 to 2000 nm, every $\Delta\lambda$ nanometres. Find the wavelength of the peak from
the samples, and compare with **Wien's displacement law** $\lambda_{\max} = b/T$, $b = 2.897771955 \times 10^{-3}$ m K.

**Plan.** Interpolate the samples with `CubicSpline`, differentiate the spline, and find the root of the
derivative with the spline's own `.roots()` method (exact for piecewise polynomials). Repeat for several
$\Delta\lambda$ to see the convergence.

**Solution.**

1. Sample $B$ (using `np.expm1` for accuracy at long wavelengths).
2. `s = CubicSpline(lam, B)`, then `s.derivative().roots(extrapolate=False)`.
3. Compare with $b/T$.

```python run
import numpy as np
from scipy.interpolate import CubicSpline

h, c, kB, T = 6.62607015e-34, 2.99792458e8, 1.380649e-23, 5800.0
B = lambda lam_nm: 2 * h * c**2 / (lam_nm * 1e-9)**5 / np.expm1(h * c / (lam_nm * 1e-9 * kB * T))
wien = 2.897771955e-3 / T * 1e9
print(f"Wien's law: {wien:.4f} nm")
for dlam in [200, 100, 50, 25]:
    lam = np.arange(200, 2001, dlam)
    peak = CubicSpline(lam, B(lam)).derivative().roots(extrapolate=False)
    peak = peak[np.argmax(B(peak))]          # the maximum, not another stationary point
    lin = lam[np.argmax(B(lam))]
    print(f"spacing {dlam:3d} nm: spline peak {peak:9.4f} nm (error {abs(peak - wien):.1e}),"
          f" best sample {lin} nm")
```

**Check.** With 200 nm spacing the peak sits between two samples at the edge of the data and the spline
is 12 nm off; at 100 nm spacing the error is about 1.3 nm, at 50 nm about 0.02 nm, at 25 nm about
0.001 nm, far better than simply picking the largest sample. The convergence is faster than $h^3$ (the
order expected for a derivative) because the peak location is a special point where the errors partly
cancel; do not read too much into four points. The answer, about 500 nm (green), is the textbook value
for the Sun.
:::

## Interpolation or least squares?

Interpolation forces the curve through every point. If the data are **noisy**, that is the wrong goal:
a high-degree interpolant faithfully reproduces the noise, amplified by the oscillations of the previous
sections. Instead **fit** a model with few parameters by **least squares**, minimising
$\sum_j (y_j - p(x_j))^2$ (math-223 derived the normal equations; lesson 6 shows how to solve them
stably with QR). Two rules:

1. **Fit a physical model if you have one** (an exponential decay, a resonance curve, a power law),
   with `scipy.optimize.curve_fit`. It extrapolates sensibly and its parameters mean something.
2. **For a generic smooth fit, use a well-conditioned basis.** `Chebyshev.fit` (or `np.polynomial.Polynomial.fit`,
   which rescales $x$ to $[-1, 1]$ internally) instead of raw `np.polyfit` with large degrees.

```python run
import numpy as np
from numpy.polynomial import Chebyshev

rng = np.random.default_rng(1)
t = np.linspace(0, 10, 41)                       # time, s
true = 3.0 * np.exp(-0.4 * t) * np.cos(2.0 * t)  # a damped oscillation
y = true + 0.05 * rng.standard_normal(t.size)    # measured with noise
tt = np.linspace(0, 10, 1001)
exact = 3.0 * np.exp(-0.4 * tt) * np.cos(2.0 * tt)

for deg in [5, 10, 15, 25, 40]:
    fit = Chebyshev.fit(t, y, deg)
    print(f"degree {deg:2d}: residual rms {np.sqrt(np.mean((fit(t) - y)**2)):.3f},"
          f"  error vs truth {np.abs(fit(tt) - exact).max():.3f}")
```

The residual keeps falling as the degree rises, but the error against the true signal is smallest at
a moderate degree (about 15 here, error 0.07) and then grows: at degree 25 it is already larger than the
signal, and at degree 40 (one coefficient per data point) the "fit" is an interpolant of the noise, with
errors in the millions between the data points. Choosing the degree is a bias-variance trade-off, the same one you meet in
machine learning; a residual close to the noise level (here 0.05) is the sign that you have captured the
signal and no more.

:::warning Common mistakes
1. **High-degree polynomials on equally spaced points.** Expect the Runge phenomenon. Use Chebyshev
   points if you can choose the nodes, splines if you cannot.
2. **Solving the Vandermonde system for coefficients.** It is ill conditioned. Use barycentric
   evaluation, the Chebyshev basis, or `np.polynomial` classes, which rescale the domain.
3. **Extrapolating.** Every interpolant is unreliable outside the data range, polynomials worst of all.
   `CubicSpline` extrapolates by default; pass `extrapolate=False` to get `nan` instead.
4. **Interpolating noisy data.** Fit with least squares and choose the model complexity by checking
   residuals against the noise level.
5. **Natural splines by default.** The condition $s'' = 0$ at the ends is usually false and costs
   accuracy near the boundary ($O(h^2)$ there); not-a-knot is a better default.
6. **Overshoot in monotone data.** Use `PchipInterpolator` when negative values or wiggles would be
   unphysical.
:::

:::quiz Quick check
- q: "Why are Chebyshev points better than equally spaced points for polynomial interpolation?"
  options:
    - "They make the Vandermonde matrix diagonal"
    - "They keep the node polynomial $\\prod (x - x_j)$ uniformly small over the whole interval, instead of huge near the ends"
    - "They are cheaper to compute"
    - "They make the interpolant pass through more points"
  answer: B
  solution: |
    1. The error formula has the factor $\omega(x) = \prod (x - x_j)$.
    2. For equispaced nodes $\omega$ is about $2^n$ times larger near the ends than in the middle, which drives the Runge oscillations.
    3. Chebyshev nodes cluster near the ends, making $|\omega|$ equioscillate with nearly minimal maximum: **B**.
    4. A is false (the matrix is still full), C is irrelevant, and D is meaningless: every interpolant passes through all its nodes.
- q: "A cubic spline interpolates a smooth function on a grid of spacing $h$ with maximum error $8 \\times 10^{-6}$. Roughly what error do you expect with spacing $h/2$?"
  options: ["$4 \\times 10^{-6}$", "$2 \\times 10^{-6}$", "$5 \\times 10^{-7}$", "$1.25 \\times 10^{-7}$"]
  answer: C
  solution: |
    1. Cubic splines (with good end conditions) have error $O(h^4)$.
    2. Halving $h$ divides the error by $2^4 = 16$.
    3. $8 \times 10^{-6} / 16 = $ **$5 \times 10^{-7}$**.
    4. A and B would be first- and second-order behaviour; D would be sixth order.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "Through $n + 1$ distinct points there is exactly one polynomial of degree at most $n$."
    - "Chebyshev interpolation of $e^x$ converges faster than any power of $1/n$."
    - "For noisy data, raising the polynomial degree always reduces the error against the true signal."
    - "`PchipInterpolator` preserves monotonicity of the data."
  answer: [A, B, D]
  solution: |
    1. A: existence by the Lagrange construction, uniqueness because a nonzero polynomial of degree $\le n$ cannot have $n+1$ roots.
    2. B: $e^x$ is entire, so convergence is super-geometric.
    3. C is false: beyond a point a higher degree fits the noise and the error against the truth grows.
    4. D: that is its purpose; it chooses slopes so no overshoot is created.
:::

## Exercises

:::exercise [easy] Lagrange interpolation
Write `lagrange_eval(xs, ys, t)` that evaluates the interpolating polynomial through the points
`(xs[j], ys[j])` at the scalar `t`, using the Lagrange form.

```python starter
import numpy as np

def lagrange_eval(xs, ys, t):
    # your code here
    pass
```

```python tests
import numpy as np
xs = np.array([0.0, 1.0, 3.0])
ys = xs**2 + 1
assert np.isclose(lagrange_eval(xs, ys, 2.0), 5.0), "a quadratic is reproduced exactly by 3 points"
assert np.isclose(lagrange_eval(xs, ys, 3.0), 10.0), "the interpolant passes through the nodes"
xs = np.linspace(0, 1, 6)
assert abs(lagrange_eval(xs, np.sin(xs), 0.33) - np.sin(0.33)) < 1e-6
```

:::solution
```python
import numpy as np

def lagrange_eval(xs, ys, t):
    xs = np.asarray(xs, dtype=float)
    total = 0.0
    for j in range(len(xs)):
        others = np.delete(xs, j)
        ell = np.prod((t - others) / (xs[j] - others))
        total += ys[j] * ell
    return total
```
Each cardinal function $\ell_j$ is 1 at $x_j$ and 0 at the other nodes, so $\sum y_j\ell_j$ takes the
value $y_j$ at $x_j$. Since a degree-2 interpolant is unique, three points of a quadratic reproduce it
exactly; five points of a smooth function like $\sin$ give an error of order $h^6 f^{(6)}/6!$.
:::
:::

:::exercise [easy] Chebyshev points on any interval
Write `chebyshev_points(n, a, b)` returning the $n + 1$ points $\tfrac{a+b}{2} + \tfrac{b-a}{2}\cos(j\pi/n)$,
$j = 0, \dots, n$, sorted in increasing order.

```python starter
import numpy as np

def chebyshev_points(n, a=-1.0, b=1.0):
    # your code here
    pass
```

```python tests
import numpy as np
x = chebyshev_points(4)
assert np.allclose(x, [-1, -np.sqrt(0.5), 0, np.sqrt(0.5), 1]), f"got {x}"
x = chebyshev_points(10, 2.0, 6.0)
assert len(x) == 11 and np.isclose(x[0], 2.0) and np.isclose(x[-1], 6.0)
assert np.all(np.diff(x) > 0), "points must be increasing"
assert np.diff(x)[0] < np.diff(x)[5], "points cluster near the ends"
```

:::solution
```python
import numpy as np

def chebyshev_points(n, a=-1.0, b=1.0):
    x = np.cos(np.pi * np.arange(n + 1) / n)     # from 1 down to -1
    return np.sort(0.5 * (a + b) + 0.5 * (b - a) * x)
```
$\cos(j\pi/n)$ runs from 1 to $-1$, so we sort to get increasing order (or reverse the array). The
affine map sends $[-1, 1]$ to $[a, b]$. Near the ends the spacing is $O(1/n^2)$, in the middle
$O(1/n)$: that clustering is exactly what suppresses the Runge phenomenon.
:::
:::

:::exercise [medium] Barycentric interpolation
Write `bary_weights(xs)` returning the weights $w_j = 1/\prod_{k \ne j}(x_j - x_k)$, and
`bary_eval(xs, ys, w, t)` that evaluates the barycentric formula at an array `t`. Where `t` equals a
node exactly, return the corresponding `ys` value.

```python starter
import numpy as np

def bary_weights(xs):
    # your code here
    pass

def bary_eval(xs, ys, w, t):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.interpolate import BarycentricInterpolator
xs = np.cos(np.pi * np.arange(21) / 20)
f = lambda x: 1 / (1 + 25 * x**2)
w = bary_weights(xs)
t = np.linspace(-1, 1, 101)
assert np.allclose(bary_eval(xs, f(xs), w, t), BarycentricInterpolator(xs, f(xs))(t), atol=1e-12)
assert np.allclose(bary_eval(xs, f(xs), w, xs[:5]), f(xs[:5])), "must return data values at the nodes"
assert np.allclose(bary_eval([0., 1., 2.], [1., 2., 5.], bary_weights([0., 1., 2.]), np.array([3.0])), [10.0])
```

:::hint
Compute `d = t[:, None] - xs[None, :]` with broadcasting. Rows where some entry of `d` is exactly zero
are nodes: fix them after the main computation (for example with `np.errstate(divide="ignore", invalid="ignore")`
and then overwrite those rows).
:::

:::solution
```python
import numpy as np

def bary_weights(xs):
    xs = np.asarray(xs, dtype=float)
    diff = xs[:, None] - xs[None, :]
    np.fill_diagonal(diff, 1.0)
    return 1.0 / diff.prod(axis=1)

def bary_eval(xs, ys, w, t):
    xs, ys, w = (np.asarray(a, dtype=float) for a in (xs, ys, w))
    t = np.atleast_1d(np.asarray(t, dtype=float))
    d = t[:, None] - xs[None, :]
    with np.errstate(divide="ignore", invalid="ignore"):
        q = w / d
        p = (q @ ys) / q.sum(axis=1)
    rows, cols = np.nonzero(d == 0)
    p[rows] = ys[cols]
    return p
```
The weights depend only on the nodes, so they are computed once in $O(n^2)$; each evaluation is then
$O(n)$. The quotient form is exact for constants, which makes it numerically stable even for $n$ in the
thousands with Chebyshev points. At a node, $1/(t - x_j)$ is infinite, so we return the data value
there instead.
:::
:::

:::exercise [medium] The order of a cubic spline
Write `spline_errors(f, a, b, ns)` that, for each $n$ in `ns`, interpolates `f` with SciPy's
`CubicSpline` (default not-a-knot) on `n + 1` equally spaced points in $[a, b]$ and returns a NumPy array of
the maximum errors measured on 2001 equally spaced points.

```python starter
import numpy as np
from scipy.interpolate import CubicSpline

def spline_errors(f, a, b, ns):
    # your code here
    pass
```

```python tests
import numpy as np
ns = np.array([10, 20, 40, 80])
e = spline_errors(np.cos, 0, np.pi, ns)
assert e.shape == (4,) and np.all(np.diff(e) < 0), "errors must decrease"
order = np.polyfit(np.log(1 / ns), np.log(e), 1)[0]
assert 3.7 < order < 4.3, f"cubic splines should be fourth order, measured {order:.2f}"
assert e[-1] < 1e-7
```

:::hint
`CubicSpline(x, f(x))` returns a callable. The grid spacing is $h = (b - a)/n$, so plotting errors against
$1/n$ gives the order.
:::

:::solution
```python
import numpy as np
from scipy.interpolate import CubicSpline

def spline_errors(f, a, b, ns):
    xx = np.linspace(a, b, 2001)
    errs = []
    for n in ns:
        x = np.linspace(a, b, n + 1)
        s = CubicSpline(x, f(x))
        errs.append(np.abs(s(xx) - f(xx)).max())
    return np.array(errs)
```
Each doubling of $n$ divides the error by about 16, a slope of 4 on a log-log plot. That is the
$O(h^4)$ rate of cubic splines. Now try `bc_type="natural"` on the same function: since
$\cos'' = -\cos$ is $\mp 1$ at the ends, the assumption $s'' = 0$ is false there, and the measured
order drops to 2. (On $\sin$ over $[0, \pi]$ the natural condition happens to be true and you would
see no loss.)
:::
:::

:::exercise [hard] A natural cubic spline from scratch
Write `natural_spline(x, y)` that returns a function `s(t)` evaluating the natural cubic spline through
the points (for `t` inside `[x[0], x[-1]]`). Use the standard construction: unknown second derivatives
$M_i = s''(x_i)$ with $M_0 = M_n = 0$ satisfy, for $i = 1, \dots, n-1$,

$$ h_{i-1}M_{i-1} + 2(h_{i-1} + h_i)M_i + h_iM_{i+1} = 6\left(\frac{y_{i+1} - y_i}{h_i} - \frac{y_i - y_{i-1}}{h_{i-1}}\right), $$

with $h_i = x_{i+1} - x_i$. On $[x_i, x_{i+1}]$, with $A = (x_{i+1} - t)/h_i$ and $B = 1 - A$,

$$ s(t) = Ay_i + By_{i+1} + \frac{h_i^2}{6}\left[(A^3 - A)M_i + (B^3 - B)M_{i+1}\right]. $$

```python starter
import numpy as np

def natural_spline(x, y):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.interpolate import CubicSpline
rng = np.random.default_rng(3)
x = np.sort(rng.uniform(0, 10, 12))
y = np.sin(x) + 0.1 * x
s = natural_spline(x, y)
ref = CubicSpline(x, y, bc_type="natural")
t = np.linspace(x[0], x[-1], 500)
assert np.allclose(s(t), ref(t), atol=1e-10), "must match SciPy's natural spline"
assert np.allclose(s(x), y), "must interpolate the data"
```

:::hint
Build the $(n-1) \times (n-1)$ tridiagonal system and solve it with `np.linalg.solve` (lesson 6 shows
a faster $O(n)$ way). To evaluate, find each `t`'s interval with
`i = np.clip(np.searchsorted(x, t) - 1, 0, n - 1)`.
:::

:::solution
```python
import numpy as np

def natural_spline(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x) - 1
    h = np.diff(x)
    A = np.zeros((n - 1, n - 1))
    rhs = np.zeros(n - 1)
    for i in range(1, n):
        r = i - 1
        A[r, r] = 2 * (h[i - 1] + h[i])
        if r > 0:
            A[r, r - 1] = h[i - 1]
        if r < n - 2:
            A[r, r + 1] = h[i]
        rhs[r] = 6 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
    M = np.zeros(n + 1)
    M[1:n] = np.linalg.solve(A, rhs)

    def s(t):
        t = np.asarray(t, dtype=float)
        i = np.clip(np.searchsorted(x, t) - 1, 0, n - 1)
        Aw = (x[i + 1] - t) / h[i]
        Bw = 1 - Aw
        return (Aw * y[i] + Bw * y[i + 1]
                + h[i]**2 / 6 * ((Aw**3 - Aw) * M[i] + (Bw**3 - Bw) * M[i + 1]))
    return s
```
The formula for $s$ on each interval interpolates $y_i$ and $y_{i+1}$ and has second derivative varying
linearly from $M_i$ to $M_{i+1}$, so $s''$ is automatically continuous. The tridiagonal equations are the
condition that $s'$ is also continuous at each interior node. The matrix is strictly diagonally dominant
($2(h_{i-1} + h_i) > h_{i-1} + h_i$), so it is always non-singular and needs no pivoting.
:::
:::

:::exercise [hard] Chebyshev coefficients by a cosine sum
The degree-$n$ interpolant of $f$ at the Chebyshev points of the first kind,
$x_j = \cos\bigl(\pi(j + \tfrac12)/(n+1)\bigr)$, $j = 0, \dots, n$, is $p = \sum_{k=0}^n c_kT_k$ with

$$ c_k = \frac{2}{n+1}\sum_{j=0}^{n} f(x_j)\cos\!\left(\frac{k\pi(j + \frac12)}{n+1}\right), $$

except that $c_0$ is half of this. Write `cheb_coeffs(f, n)` returning the array $c_0, \dots, c_n$.

```python starter
import numpy as np

def cheb_coeffs(f, n):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.special import iv
c = cheb_coeffs(lambda x: 4 * x**3 - 3 * x, 6)       # this is T_3
assert np.allclose(c, [0, 0, 0, 1, 0, 0, 0], atol=1e-14), f"got {c}"
c = cheb_coeffs(np.exp, 20)
expected = 2 * iv(np.arange(21), 1.0)
expected[0] /= 2
assert np.allclose(c[:15], expected[:15], atol=1e-15), "exp has coefficients 2 I_k(1) (modified Bessel)"
x = np.linspace(-1, 1, 7)
assert np.allclose(np.polynomial.chebyshev.chebval(x, cheb_coeffs(np.cos, 12)), np.cos(x), atol=1e-12)
```

:::hint
With `j = np.arange(n + 1)` and `k = np.arange(n + 1)`, the matrix
`np.cos(np.pi * np.outer(k, j + 0.5) / (n + 1))` holds every cosine at once. This sum is a discrete cosine
transform, so `scipy.fft.dct` can do it in $O(n\log n)$.
:::

:::solution
```python
import numpy as np

def cheb_coeffs(f, n):
    j = np.arange(n + 1)
    x = np.cos(np.pi * (j + 0.5) / (n + 1))
    C = np.cos(np.pi * np.outer(j, j + 0.5) / (n + 1))
    c = 2.0 / (n + 1) * (C @ f(x))
    c[0] /= 2
    return c
```
The functions $T_k$ are orthogonal under this discrete sum over the first-kind points (a discrete version
of $\int T_jT_k/\sqrt{1-x^2}\,dx$), so each coefficient is a projection. For $e^x$ the exact Chebyshev
coefficients are $2I_k(1)$, which decay like $1/(2^kk!)$: super-geometric, as the table promised for an
entire function. The rapid fall-off of $c_k$ is the practical way to judge how many terms you need.
:::
:::

:::summary
- Through $n + 1$ distinct nodes there is one polynomial of degree $\le n$. Evaluate it in **barycentric** form (stable, $O(n)$ per point), never via the ill-conditioned **Vandermonde** system.
- The error is $f^{(n+1)}(\xi)\,\omega(x)/(n+1)!$ with node polynomial $\omega$; on equispaced nodes $\omega$ explodes at the ends and causes the **Runge phenomenon**.
- **Chebyshev points** $\cos(j\pi/n)$ make $\omega$ nearly minimal; then smooth functions converge algebraically, and analytic ones **geometrically**, at a rate set by their nearest complex singularity.
- On fixed grids use **piecewise** interpolation: linear ($O(h^2)$) or **cubic splines** ($O(h^4)$, $C^2$), with not-a-knot as the default end condition and PCHIP for monotone data.
- Never extrapolate an interpolant, and never interpolate noise: **fit** a physical model or a low-degree Chebyshev series by least squares, and judge the fit by comparing residuals with the noise level.
:::
