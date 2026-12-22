---
title: "Numerical integration"
minutes: 95
objectives:
  - "Derive and use the composite trapezoid, midpoint and Simpson rules, and predict their errors"
  - "Explain why the trapezoid rule is spectrally accurate for smooth periodic integrands, and accelerate it with Romberg integration"
  - "Use Gauss–Legendre quadrature and explain its degree of exactness"
  - "Integrate safely with adaptive quadrature (`scipy.integrate.quad`), and remove singularities and infinite ranges by substitution"
  - "Choose a method for integrals in many dimensions"
---

A grandfather clock's pendulum swings through a few degrees, and its period is the textbook
$2\pi\sqrt{L/g}$. Pull the same pendulum out to 170° and let go: the period is now more than twice as
long, and the exact formula is an integral,

$$ T = \sqrt{\frac{8L}{g}} \int_0^{\theta_0} \frac{d\theta}{\sqrt{\cos\theta - \cos\theta_0}} , $$

whose integrand is **infinite** at the upper limit. Feed it to the midpoint rule with 10,000 points and
you still have only two correct digits. Rewrite it with one substitution and the humble trapezoid rule
gets ten digits from 64 points. This lesson is about that difference: how quadrature rules work, how
fast they converge, and how to reshape an integral so that the rule you have works brilliantly.

## Newton–Cotes rules: trapezoid and Simpson

Divide $[a, b]$ into $n$ panels of width $h = (b - a)/n$ with nodes $x_i = a + ih$. Replacing $f$ on each
panel by a straight line through its end values gives the **composite trapezoid rule**; using the value
at the centre of each panel gives the **midpoint rule**; fitting a parabola through pairs of panels gives
**Simpson's rule** ($n$ even):

$$
\begin{aligned}
T_n &= h\left[\tfrac12 f_0 + f_1 + \dots + f_{n-1} + \tfrac12 f_n\right], \\
M_n &= h\sum_{i=0}^{n-1} f\!\left(x_i + \tfrac h2\right), \\
S_n &= \tfrac h3\left[f_0 + 4f_1 + 2f_2 + 4f_3 + \dots + 4f_{n-1} + f_n\right].
\end{aligned}
$$

These are **Newton–Cotes** rules: integrate the interpolating polynomial (lesson 3) on equally spaced
points. Expanding $f$ in a Taylor series on each panel gives their errors, for some $\xi \in (a, b)$:

| Rule | Error | Order | Exact for polynomials of degree |
|---|---|---|---|
| Trapezoid | $-\dfrac{(b-a)h^2}{12}f''(\xi)$ | 2 | 1 |
| Midpoint | $+\dfrac{(b-a)h^2}{24}f''(\xi)$ | 2 | 1 |
| Simpson | $-\dfrac{(b-a)h^4}{180}f^{(4)}(\xi)$ | 4 | 3 |

Two surprises hide in this table. The midpoint rule, with one point per panel, is twice as accurate as
the trapezoid rule and has the opposite sign of error, which is why $S = \tfrac23 M + \tfrac13 T$ (on the
same panels) cancels the $h^2$ terms. And Simpson's rule, built from parabolas, is exact for cubics too,
a free extra degree that comes from symmetry.

```python run
import numpy as np
import matplotlib.pyplot as plt

def trapezoid(f, a, b, n):
    x = np.linspace(a, b, n + 1)
    y = f(x)
    return (b - a) / n * (y.sum() - 0.5 * (y[0] + y[-1]))

def simpson(f, a, b, n):
    x = np.linspace(a, b, n + 1)
    y = f(x)
    return (b - a) / n / 3 * (y[0] + y[-1] + 4 * y[1:-1:2].sum() + 2 * y[2:-1:2].sum())

f, a, b, exact = np.exp, 0.0, 1.0, np.e - 1
ns = 2 ** np.arange(1, 11)
e_t = [abs(trapezoid(f, a, b, n) - exact) for n in ns]
e_s = [abs(simpson(f, a, b, n) - exact) for n in ns]
for n, et, es in zip(ns[:6], e_t, e_s):
    print(f"n = {n:3d}: trapezoid error {et:.2e}, Simpson error {es:.2e}")

fig, ax = plt.subplots(figsize=(5.5, 4))
ax.loglog(ns, e_t, "o-", label="trapezoid")
ax.loglog(ns, e_s, "s-", label="Simpson")
ax.loglog(ns, 0.2 / ns**2.0, "k:", label="slope $-2$")
ax.loglog(ns, 0.01 / ns**4.0, "k--", label="slope $-4$")
ax.set_xlabel("number of panels $n$")
ax.set_ylabel(r"error in $\int_0^1 e^x\,dx$")
ax.legend()
fig.tight_layout()
plt.show()
```

The trapezoid error falls by 4 per doubling and Simpson's by 16; by 1024 panels Simpson's error is about
$10^{-14}$, close to the rounding floor. NumPy and SciPy provide `np.trapezoid` (called `np.trapz` in older NumPy)
and `scipy.integrate.simpson` for sampled data.

## Euler–Maclaurin, periodic functions and Romberg

The trapezoid error has a precise expansion, the **Euler–Maclaurin formula**:

$$ T_n - \int_a^b f\,dx = \frac{h^2}{12}\bigl[f'(b) - f'(a)\bigr] - \frac{h^4}{720}\bigl[f'''(b) - f'''(a)\bigr] + \dots $$

Every term involves derivatives **at the end points only**. Two consequences follow.

**Periodic functions.** If $f$ is smooth and periodic and you integrate over a whole period, all the
end-point differences vanish, and the trapezoid rule converges faster than any power of $h$: for analytic
functions, geometrically. This is why the trapezoid rule is the method of choice for Fourier coefficients,
for averages over an orbit, and for integrals over angles, and it underlies the FFT of lesson 8.

**Romberg integration.** For non-periodic $f$, the error is a series in even powers $h^2, h^4, \dots$, so
Richardson extrapolation (lesson 1) can kill the terms one by one. With $R_{k,0} = T_{2^k}$,

$$ R_{k,j} = R_{k,j-1} + \frac{R_{k,j-1} - R_{k-1,j-1}}{4^j - 1}, $$

and the column $j$ has error $O(h^{2j+2})$. The first extrapolated column is exactly Simpson's rule.

:::example The period of a pendulum at large amplitude
**Problem.** Compute the period of a simple pendulum with $L = 1$ m released from rest at $\theta_0 = 170°$,
and compare with the small-angle period.

**Plan.** The integral above has an inverse-square-root singularity at $\theta_0$, so any rule that samples
near it converges slowly. The substitution $\sin(\theta/2) = k\sin\varphi$ with $k = \sin(\theta_0/2)$ maps
$[0, \theta_0]$ to $[0, \pi/2]$ and gives

$$ T = 4\sqrt{\frac Lg}\int_0^{\pi/2} \frac{d\varphi}{\sqrt{1 - k^2\sin^2\varphi}} = 4\sqrt{\frac Lg}\,K(k), $$

the **complete elliptic integral of the first kind**. The new integrand is smooth, and it is even and
periodic with period $\pi$, so the integral over $[0, \pi/2]$ is half of an integral over a full period:
exactly the case where the trapezoid rule is spectacular. `scipy.special.ellipk(m)` (with $m = k^2$)
gives a reference value.

**Solution.**

1. Midpoint rule on the original singular integral (the midpoint rule never evaluates the infinite end).
2. Trapezoid rule on the transformed integral.
3. Compare with $4\sqrt{L/g}\,K(k)$.

```python run
import numpy as np
from scipy.special import ellipk

L, g, th0 = 1.0, 9.81, np.radians(170)
k = np.sin(th0 / 2)
exact = 4 * np.sqrt(L / g) * ellipk(k**2)
print(f"exact period {exact:.12f} s; small-angle period {2 * np.pi * np.sqrt(L / g):.6f} s")

f_sing = lambda th: 1 / np.sqrt(np.cos(th) - np.cos(th0))
for n in [10, 100, 1000, 10000]:
    h = th0 / n
    T = np.sqrt(8 * L / g) * h * f_sing((np.arange(n) + 0.5) * h).sum()
    print(f"midpoint, singular form, n = {n:5d}: error {abs(T - exact):.1e}")

f_smooth = lambda phi: 1 / np.sqrt(1 - k**2 * np.sin(phi)**2)
for n in [4, 8, 16, 32, 64]:
    x = np.linspace(0, np.pi / 2, n + 1)
    y = f_smooth(x)
    T = 4 * np.sqrt(L / g) * (np.pi / 2 / n) * (y.sum() - 0.5 * (y[0] + y[-1]))
    print(f"trapezoid, smooth form, n = {n:3d}: error {abs(T - exact):.1e}")
```

**Check.** The period is 4.894 s, 2.44 times the small-angle value: near the top the pendulum lingers.
The midpoint rule on the singular form improves only like $n^{-1/2}$ (a factor of about 3 per tenfold
increase in work), because the singularity dominates. The trapezoid rule on the smooth periodic form
gains digits geometrically: error $10^{-5}$ at 32 panels, $10^{-10}$ at 64. The convergence is slower
than for a gentle swing because $k = 0.996$ puts the integrand's complex singularities close to the real
axis, the same effect that slowed the Lorentzian in lesson 3.
:::

## Gaussian quadrature

Newton–Cotes rules fix the nodes and choose the weights. If you may choose the nodes too, $n$ nodes and
$n$ weights give $2n$ free parameters, enough to integrate every polynomial of degree $2n - 1$ exactly.
The optimal nodes on $[-1, 1]$ are the roots of the **Legendre polynomial** $P_n$, and the resulting
**Gauss–Legendre** rule

$$ \int_{-1}^{1} f(x)\,dx \approx \sum_{i=1}^{n} w_i f(x_i) $$

has all weights positive (so it is stable) and converges geometrically for analytic $f$, typically about
twice as fast as Chebyshev-point methods with the same number of evaluations. `np.polynomial.legendre.leggauss(n)`
returns nodes and weights; for $[a, b]$ map $x \mapsto \tfrac{a+b}{2} + \tfrac{b-a}{2}x$ and multiply the
weights by $\tfrac{b-a}{2}$.

```python run
import numpy as np

def gauss_legendre(f, a, b, n):
    x, w = np.polynomial.legendre.leggauss(n)
    return 0.5 * (b - a) * w @ f(0.5 * (b - a) * x + 0.5 * (a + b))

def simpson(f, a, b, n):
    x = np.linspace(a, b, n + 1)
    y = f(x)
    return (b - a) / n / 3 * (y[0] + y[-1] + 4 * y[1:-1:2].sum() + 2 * y[2:-1:2].sum())

print("integral of sin on [0, pi] = 2")
for n in [2, 4, 6, 8, 10]:
    g = gauss_legendre(np.sin, 0, np.pi, n)
    s = simpson(np.sin, 0, np.pi, n)       # n + 1 evaluations
    print(f"{n:2d} points: Gauss error {abs(g - 2):.1e}   Simpson ({n + 1} points) error {abs(s - 2):.1e}")
x, w = np.polynomial.legendre.leggauss(3)
print("3-point rule integrates x^5 exactly:", w @ x**5, " and x^4:", w @ x**4, "vs", 2 / 5)
```

Ten Gauss points reach full precision; Simpson with eleven is at $10^{-4}$. There is a whole family of
Gaussian rules for integrals with a **weight function**: Gauss–Laguerre for $\int_0^\infty e^{-x}f(x)\,dx$
(`laggauss`), Gauss–Hermite for $\int_{-\infty}^\infty e^{-x^2}f(x)\,dx$ (`hermgauss`, used for expectation
values of the harmonic oscillator ground state and for averages over Gaussian noise), and Gauss–Chebyshev
for $1/\sqrt{1 - x^2}$. The weight absorbs the awkward part of the integrand exactly.

## Adaptive quadrature in practice

Real integrands are smooth in some places and wild in others: a sharp resonance, a kink, a boundary
layer. **Adaptive quadrature** estimates the error on each subinterval by comparing two rules (for example
a Gauss rule and an embedded higher-order Kronrod rule on the same points), and subdivides only where the
estimate is too large. `scipy.integrate.quad`, which wraps the long-tested QUADPACK library, does exactly this
and returns the integral and an **error estimate**:

```python run
import numpy as np
from scipy.integrate import quad

# A narrow resonance on a broad background: most of the work belongs near x = 0.3.
f = lambda x: 1 / ((x - 0.3)**2 + 1e-6) + np.sin(x)
val, err, info = quad(f, 0, 1, full_output=True, limit=200)
exact = (np.arctan(0.7 / 1e-3) + np.arctan(0.3 / 1e-3)) / 1e-3 + 1 - np.cos(1)
print(f"quad: {val:.12f}  estimated error {err:.1e}  true error {abs(val - exact):.1e}")
print("function evaluations:", info["neval"])
val2, err2 = quad(f, 0, 1, points=[0.3])          # tell quad where the trouble is
print(f"with points=[0.3]: true error {abs(val2 - exact):.1e}")
```

`quad` placed most of its 525 evaluations near the resonance. Its error estimate ($2 \times 10^{-5}$) is
pessimistic, as QUADPACK's estimates usually are; the true error is $10^{-11}$. Habits that keep `quad`
honest:

1. **Read the error estimate**, and the warnings. An `IntegrationWarning` about the maximum number of
   subdivisions means the answer is not to be trusted.
2. **Tell it where the features are** with `points=` (finite intervals), or split the integral by hand.
3. **Set tolerances deliberately**: `epsabs` and `epsrel` (defaults about $1.5 \times 10^{-8}$). An integral
   that is tiny compared with the integrand needs `epsabs=0`.
4. **Integrate sampled data with `simpson` or `trapezoid`**, not `quad`, which needs a callable.

## Singularities and infinite ranges

Adaptive rules cope with mild trouble, but the best cure is analytic: **transform the integral** so the
integrand is smooth and the range finite. Common moves:

| Problem | Remedy |
|---|---|
| $\int_0^1 g(x)/\sqrt{x}\,dx$ (end-point singularity) | substitute $x = t^2$: $\int_0^1 2g(t^2)\,dt$, now smooth |
| $\int_0^1 \ln(x)\,g(x)\,dx$ | `quad(..., weight="alg-loga", wvar=(0, 0))`, or subtract the singular part analytically |
| $\int_a^\infty f\,dx$ with $f$ decaying | `quad(f, a, np.inf)`, which maps to a finite interval internally; or substitute $x = a + t/(1 - t)$ |
| $\int_0^\infty e^{-x}g(x)\,dx$ | Gauss–Laguerre |
| oscillatory $\int f(x)\cos(\omega x)\,dx$ | `quad(..., weight="cos", wvar=omega)` |

:::example The Stefan–Boltzmann constant from Planck's law
**Problem.** Integrating Planck's spectrum over all frequencies and directions gives the power radiated
per unit area of a black body, $\sigma T^4$, with

$$ \sigma = \frac{2\pi k_B^4}{h^3c^2}\int_0^\infty \frac{x^3}{e^x - 1}\,dx . $$

Evaluate the integral numerically, compare with its exact value $\pi^4/15$, and compute $\sigma$.

**Plan.** The range is infinite and the integrand is $0/0$ at $x = 0$ (it behaves like $x^2$ there).
Write it as $x^3e^{-x}/(1 - e^{-x})$ with `-np.expm1(-x)` in the denominator: no overflow for large $x$,
no cancellation for small $x$. Then use `quad` with an infinite limit, and cross-check with Gauss–Laguerre,
whose weight $e^{-x}$ absorbs the exponential decay.

**Solution.**

1. `quad(f, 0, np.inf)`.
2. Gauss–Laguerre: $\int_0^\infty e^{-x}g(x)\,dx$ with $g(x) = x^3/(1 - e^{-x})$.
3. Multiply by the constants.

```python run
import numpy as np
from scipy.integrate import quad

f = lambda x: x**3 * np.exp(-x) / -np.expm1(-x)
val, err = quad(f, 0, np.inf)
print(f"quad          : {val:.15f}  (estimated error {err:.0e})")
x, w = np.polynomial.laguerre.laggauss(30)
print(f"Gauss-Laguerre: {w @ (x**3 / -np.expm1(-x)):.15f}  (30 points)")
print(f"pi^4 / 15     : {np.pi**4 / 15:.15f}")

h, c, kB = 6.62607015e-34, 2.99792458e8, 1.380649e-23
sigma = 2 * np.pi * kB**4 / (h**3 * c**2) * val
print(f"sigma = {sigma:.6e} W m^-2 K^-4")
print(f"the Sun's surface (5772 K) radiates {sigma * 5772**4 / 1e6:.1f} MW per square metre")
```

**Check.** Both methods agree with $\pi^4/15 = 6.4939394\ldots$ to 13 digits or better, and
$\sigma = 5.6704 \times 10^{-8}$ W m⁻² K⁻⁴, the accepted value. The Sun's surface radiates about
63 MW from every square metre. The careful rewriting of the integrand mattered: the naive
`x**3 / np.expm1(x)` overflows (harmlessly, but with warnings) inside `quad` for large $x$, and
`x**3 / (np.exp(x) - 1)` returns `nan` at $x = 0$.
:::

## Integrals in many dimensions

A product rule with $n$ points per direction in $d$ dimensions needs $n^d$ evaluations: with $n = 10$ and
$d = 6$ (the positions of two particles) that is a million, and $d = 30$ is hopeless. This is the **curse
of dimensionality**. Options, in order of dimension:

1. **$d = 2, 3$ on nice regions**: nested one-dimensional rules (`scipy.integrate.dblquad`, `tplquad`, or
   a tensor product of Gauss rules), or a symmetry that removes a dimension (spherical coordinates).
2. **Moderate $d$**: sparse grids, or quasi-Monte Carlo (`scipy.stats.qmc.Sobol`) with error close to $1/N$.
3. **High $d$**: **Monte Carlo** (sci-200, lesson 4), whose error $\sigma/\sqrt N$ does not depend on $d$ at
   all, plus importance sampling and Markov chain Monte Carlo when the integrand is concentrated.

```python run
import numpy as np
from scipy.integrate import dblquad

# Mass of a disc of radius 1 with surface density rho = 1 + x^2 (exact: pi + pi/4)
val, err = dblquad(lambda y, x: 1 + x**2, -1, 1, lambda x: -np.sqrt(1 - x**2), lambda x: np.sqrt(1 - x**2))
print(f"dblquad: {val:.12f}, exact {np.pi * 1.25:.12f}")

rng = np.random.default_rng(0)
pts = rng.uniform(-1, 1, size=(400_000, 2))
inside = (pts**2).sum(axis=1) <= 1
vals = np.where(inside, 1 + pts[:, 0]**2, 0.0) * 4          # area of the sampling square is 4
print(f"Monte Carlo: {vals.mean():.4f} +/- {vals.std() / np.sqrt(vals.size):.4f}")
```

:::warning Common mistakes
1. **Applying a high-order rule to a non-smooth integrand.** Simpson and Gauss rules assume smoothness;
   at a kink or a singularity they drop to low order. Split the interval at the kink, or transform away the
   singularity.
2. **Evaluating an integrand at a removable singularity.** `np.sin(x)/x` at 0 is `nan`. Use `np.sinc`,
   a series, or a rule that does not sample the end point (midpoint, Gauss).
3. **Ignoring `quad`'s error estimate and warnings.** The returned number always looks plausible.
4. **Using Simpson's rule with an odd number of panels.** The weights $1, 4, 2, 4, \dots, 4, 1$ need $n$ even.
5. **Overflow in infinite-range integrands.** Rewrite $e^{x}$ in the denominator as $e^{-x}$ in the numerator.
6. **Forgetting the Jacobian.** A substitution $x = \phi(t)$ needs the factor $\phi'(t)$, and mapping
   Gauss nodes from $[-1, 1]$ to $[a, b]$ needs the factor $(b - a)/2$.
:::

:::quiz Quick check
- q: "With 100 panels the composite trapezoid rule has error $4 \\times 10^{-6}$ on a smooth, non-periodic integrand. What error do you expect from 400 panels?"
  options: ["$1 \\times 10^{-6}$", "$2.5 \\times 10^{-7}$", "$1.6 \\times 10^{-8}$", "$4 \\times 10^{-6}$"]
  answer: B
  solution: |
    1. The trapezoid rule is second order: error $\propto h^2$.
    2. 400 panels means $h$ is divided by 4, so the error is divided by $16$.
    3. $4 \times 10^{-6}/16 = $ **$2.5 \times 10^{-7}$**.
    4. A assumes first order; C assumes fourth order (Simpson); D assumes no convergence.
- q: "An $n$-point Gauss–Legendre rule integrates exactly every polynomial of degree up to"
  options: ["$n - 1$", "$n$", "$2n - 1$", "$2n + 1$"]
  answer: C
  solution: |
    1. There are $2n$ free parameters ($n$ nodes and $n$ weights).
    2. Polynomials of degree up to $2n - 1$ form a space of dimension $2n$, so all of them can be integrated exactly: **$2n - 1$**.
    3. $n - 1$ is what any interpolatory rule on $n$ fixed nodes achieves; $2n + 1$ would need $2n + 2$ parameters.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "For a smooth periodic function integrated over a full period, the trapezoid rule converges faster than any power of $h$."
    - "The first column of Romberg extrapolation reproduces Simpson's rule."
    - "Monte Carlo integration has an error that grows rapidly with the dimension $d$."
    - "The substitution $x = t^2$ removes the singularity of $\\int_0^1 \\cos(x)/\\sqrt{x}\\,dx$."
  answer: [A, B, D]
  solution: |
    1. A: in Euler–Maclaurin all end-point terms cancel for periodic $f$.
    2. B: $(4T_{2n} - T_n)/3 = S_{2n}$, which you can check from the weights.
    3. C is false: the Monte Carlo error is $\sigma/\sqrt N$ regardless of $d$; it is product rules that suffer.
    4. D: $dx = 2t\,dt$ and $\sqrt x = t$, so the integrand becomes $2\cos(t^2)$, which is smooth.
:::

## Exercises

:::exercise [easy] The composite trapezoid rule
Write `trapezoid(f, a, b, n)` returning the composite trapezoid approximation with `n` panels.

```python starter
import numpy as np

def trapezoid(f, a, b, n):
    # your code here
    pass
```

```python tests
import numpy as np
assert np.isclose(trapezoid(lambda x: 3 * x + 1, 0, 2, 1), 8.0), "exact for straight lines"
e1 = abs(trapezoid(np.exp, 0, 1, 50) - (np.e - 1))
e2 = abs(trapezoid(np.exp, 0, 1, 100) - (np.e - 1))
assert 3.9 < e1 / e2 < 4.1, f"halving h should divide the error by 4, ratio {e1 / e2:.2f}"
assert abs(trapezoid(np.sin, 0, np.pi, 1000) - 2) < 2e-6
```

:::solution
```python
import numpy as np

def trapezoid(f, a, b, n):
    x = np.linspace(a, b, n + 1)
    y = f(x)
    h = (b - a) / n
    return h * (y.sum() - 0.5 * (y[0] + y[-1]))
```
Every interior node belongs to two panels and gets weight $h$; the two ends belong to one panel each and
get $h/2$. Summing everything and subtracting half of each end value implements exactly that. The error
ratio of 4 on halving $h$ confirms second order.
:::
:::

:::exercise [easy] Simpson's rule
Write `simpson(f, a, b, n)` for composite Simpson with `n` panels. Raise `ValueError` if `n` is odd.

```python starter
import numpy as np

def simpson(f, a, b, n):
    # your code here
    pass
```

```python tests
import numpy as np
assert np.isclose(simpson(lambda x: x**3 - 2 * x, 0, 2, 2), 0.0), "Simpson is exact for cubics"
assert abs(simpson(np.exp, 0, 1, 10) - (np.e - 1)) < 2e-6
try:
    simpson(np.exp, 0, 1, 5)
    assert False, "odd n must raise ValueError"
except ValueError:
    pass
```

:::solution
```python
import numpy as np

def simpson(f, a, b, n):
    if n % 2:
        raise ValueError("Simpson's rule needs an even number of panels")
    x = np.linspace(a, b, n + 1)
    y = f(x)
    h = (b - a) / n
    return h / 3 * (y[0] + y[-1] + 4 * y[1:-1:2].sum() + 2 * y[2:-1:2].sum())
```
Odd-indexed nodes (`y[1:-1:2]`) are the parabola midpoints and get weight 4; even interior nodes
(`y[2:-1:2]`) join two parabolas and get weight 2. For $x^3 - 2x$ on $[0, 2]$ the exact integral is
$4 - 4 = 0$, and Simpson gets it exactly with a single parabola because the rule is exact for cubics.
:::
:::

:::exercise [medium] Romberg integration
Write `romberg(f, a, b, levels)` that builds the Romberg table from $R_{k,0} = T_{2^k}$ for
$k = 0, \dots, \text{levels} - 1$ and returns the final extrapolated value $R_{\text{levels}-1,\,\text{levels}-1}$.

```python starter
import numpy as np

def romberg(f, a, b, levels):
    # your code here
    pass
```

```python tests
import numpy as np
assert abs(romberg(np.exp, 0, 1, 6) - (np.e - 1)) < 1e-14, "six levels should reach full precision"
assert abs(romberg(lambda x: 4 / (1 + x * x), 0, 1, 7) - np.pi) < 1e-12
assert np.isclose(romberg(np.exp, 0, 2, 1), np.e**2 + 1), "one level is the one-panel trapezoid rule"
```

:::hint
Store `R` as a list of lists. Row `k` starts with the trapezoid rule on $2^k$ panels; then
`R[k][j] = R[k][j-1] + (R[k][j-1] - R[k-1][j-1]) / (4**j - 1)`. You can reuse function values by adding only
the new midpoints at each level, but recomputing is fine here.
:::

:::solution
```python
import numpy as np

def romberg(f, a, b, levels):
    R = []
    for k in range(levels):
        n = 2**k
        x = np.linspace(a, b, n + 1)
        y = f(x)
        row = [(b - a) / n * (y.sum() - 0.5 * (y[0] + y[-1]))]
        for j in range(1, k + 1):
            row.append(row[j - 1] + (row[j - 1] - R[k - 1][j - 1]) / (4**j - 1))
        R.append(row)
    return R[-1][-1]
```
The trapezoid error is a series in $h^2, h^4, h^6, \dots$ (Euler–Maclaurin). Each column of Richardson
extrapolation with factor $4^j$ eliminates the next even power, so with 6 levels the last entry has error
$O(h^{12})$ using only 33 function values. The method relies on smoothness; for a singular integrand the
error expansion is different and the extrapolation does little.
:::
:::

:::exercise [medium] Gauss–Legendre on any interval
Write `gauss_legendre(f, a, b, n)` using the nodes and weights from `np.polynomial.legendre.leggauss(n)`.

```python starter
import numpy as np

def gauss_legendre(f, a, b, n):
    # your code here
    pass
```

```python tests
import numpy as np
assert np.isclose(gauss_legendre(lambda x: x**7 + x**2, 1, 3, 4), (3**8 - 1) / 8 + (27 - 1) / 3, rtol=1e-14), "4 points are exact to degree 7"
assert abs(gauss_legendre(np.sin, 0, np.pi, 10) - 2) < 1e-14
assert abs(gauss_legendre(lambda x: np.exp(-x**2), -3, 3, 30) - np.sqrt(np.pi) * 0.9999779095030014) < 1e-14
```

:::solution
```python
import numpy as np

def gauss_legendre(f, a, b, n):
    x, w = np.polynomial.legendre.leggauss(n)
    t = 0.5 * (b - a) * x + 0.5 * (a + b)
    return 0.5 * (b - a) * np.dot(w, f(t))
```
The affine map $t = \tfrac{a+b}{2} + \tfrac{b-a}{2}x$ sends $[-1, 1]$ to $[a, b]$, and $dt = \tfrac{b-a}{2}dx$
is the Jacobian factor. A 4-point rule integrates degree $2 \cdot 4 - 1 = 7$ exactly, so $x^7 + x^2$ comes out
right to rounding. The last test is $\sqrt\pi\,\mathrm{erf}(3)$.
:::
:::

:::exercise [hard] Adaptive Simpson
Write `adaptive_simpson(f, a, b, tol)` that applies Simpson's rule on $[a, b]$ and on its two halves; if the
two estimates differ by less than $15\,\text{tol}$, return the halves' sum plus the correction
$(S_{\text{halves}} - S_{\text{whole}})/15$; otherwise recurse on each half with `tol / 2`.

```python starter
import numpy as np

def adaptive_simpson(f, a, b, tol):
    # your code here
    pass
```

```python tests
import numpy as np
assert abs(adaptive_simpson(np.sqrt, 0, 1, 1e-10) - 2 / 3) < 1e-9, "sqrt has an infinite derivative at 0"
assert abs(adaptive_simpson(np.exp, 0, 1, 1e-12) - (np.e - 1)) < 1e-12
peak = lambda x: 1 / ((x - 0.3)**2 + 1e-4)
exact = (np.arctan(0.7 / 1e-2) + np.arctan(0.3 / 1e-2)) / 1e-2
assert abs(adaptive_simpson(peak, 0, 1, 1e-8) - exact) < 1e-6
```

:::hint
Write a helper `rec(a, b, fa, fm, fb, whole, tol)` that receives the three function values and the Simpson
value of its interval, so that each level needs only two new evaluations (at the quarter points). The
factor 15 comes from Richardson: Simpson's error is $O(h^4)$, so halving $h$ divides it by 16.
:::

:::solution
```python
import numpy as np

def adaptive_simpson(f, a, b, tol):
    def simp(a, b, fa, fm, fb):
        return (b - a) / 6 * (fa + 4 * fm + fb)

    def rec(a, b, fa, fm, fb, whole, tol, depth):
        m = 0.5 * (a + b)
        lm, rm = 0.5 * (a + m), 0.5 * (m + b)
        flm, frm = f(lm), f(rm)
        left = simp(a, m, fa, flm, fm)
        right = simp(m, b, fm, frm, fb)
        diff = left + right - whole
        if depth > 50 or abs(diff) <= 15 * tol:
            return left + right + diff / 15
        return (rec(a, m, fa, flm, fm, left, tol / 2, depth + 1)
                + rec(m, b, fm, frm, fb, right, tol / 2, depth + 1))

    fa, fm, fb = f(a), f(0.5 * (a + b)), f(b)
    return rec(a, b, fa, fm, fb, simp(a, b, fa, fm, fb), tol, 0)
```
If $S_1$ is Simpson on the whole interval and $S_2$ the sum over the halves, Simpson's $h^4$ error law gives
$I - S_2 \approx (S_2 - S_1)/15$. That is both an error estimate (accept when it is below `tol`) and a free
correction (adding it is one step of Richardson extrapolation). Splitting the tolerance between the halves
keeps the total error under `tol`. The recursion concentrates points near the peak and near the
$\sqrt x$ singularity, and the depth limit prevents runaway recursion at a true singularity.
:::
:::

:::exercise [hard] The Debye heat capacity
In Debye's model of a solid, the heat capacity per atom in units of $3k_B$ is

$$ \frac{C_V}{3Nk_B} = 3\left(\frac{T}{\Theta}\right)^3 \int_0^{\Theta/T} \frac{x^4e^x}{(e^x - 1)^2}\,dx , $$

where $\Theta$ is the Debye temperature. Write `debye_cv(T, theta)` returning this ratio for a scalar `T > 0`,
accurate to $10^{-10}$. It must tend to 1 at high temperature (the law of Dulong and Petit) and to
$\tfrac{4\pi^4}{5}(T/\Theta)^3$ at low temperature.

```python starter
import numpy as np
from scipy.integrate import quad

def debye_cv(T, theta):
    # your code here
    pass
```

```python tests
import numpy as np
assert abs(debye_cv(1e5, 300.0) - 1) < 1e-6, "Dulong-Petit limit at high T"
low = debye_cv(3.0, 300.0)
assert abs(low / (4 * np.pi**4 / 5 * (3 / 300)**3) - 1) < 1e-9, "T^3 law at low T"
assert abs(debye_cv(300.0, 300.0) - 0.9517321) < 1e-6, "value at T = Theta"
assert abs(debye_cv(428.0, 428.0) - debye_cv(1.0, 1.0)) < 1e-12, "depends only on T/Theta"
```

:::hint
Two numerical traps. At $x = 0$ the integrand is $0/0$; write it as $x^4e^{-x}/(1 - e^{-x})^2$ with
`np.expm1(-x)`, and handle tiny $x$ (where it behaves like $x^2$) or simply never evaluate exactly at 0
(`quad` does not). For large $x$, $e^x$ overflows; the rewritten form has only $e^{-x}$.
:::

:::solution
```python
import numpy as np
from scipy.integrate import quad

def debye_cv(T, theta):
    def integrand(x):
        if x < 1e-8:
            return x * x                      # x^4 e^x / (e^x - 1)^2 -> x^2 as x -> 0
        em = -np.expm1(-x)                    # 1 - e^{-x}, accurate for small x
        return x**4 * np.exp(-x) / (em * em)
    u = theta / T
    val, err = quad(integrand, 0, u, epsabs=0, epsrel=1e-13, limit=200)
    return 3 * val / u**3
```
Multiplying numerator and denominator by $e^{-2x}$ gives $x^4e^{-x}/(1 - e^{-x})^2$: no overflow anywhere,
and `expm1` keeps the small-$x$ denominator accurate. At low temperature the upper limit is large, the
integral approaches $\int_0^\infty = 4\pi^4/15$, and the prefactor gives the $T^3$ law; at high temperature
the range is short, the integrand is $x^2$, the integral is $u^3/3$ and the ratio is 1. Setting `epsabs=0`
makes `quad` work to a relative tolerance, which matters when the answer is small.
:::
:::

:::summary
- Newton–Cotes rules integrate interpolants on equally spaced points: **trapezoid** and **midpoint** are $O(h^2)$, **Simpson** is $O(h^4)$ and exact for cubics.
- The **Euler–Maclaurin** formula puts all trapezoid error at the end points: for smooth **periodic** integrands over a period the trapezoid rule converges geometrically, and **Romberg** extrapolation accelerates it otherwise.
- **Gauss–Legendre** rules with $n$ points are exact to degree $2n - 1$ and converge geometrically for analytic integrands; weighted versions (Laguerre, Hermite) absorb $e^{-x}$ or $e^{-x^2}$.
- **Adaptive quadrature** (`scipy.integrate.quad`) subdivides where its error estimate is large; read the estimate and warnings, and pass `points=` for known features.
- Transform singularities and infinite ranges away (substitution, rewriting $e^{x}$ as $e^{-x}$, weight functions); the right formulation beats more points.
- In many dimensions product rules cost $n^d$; use Monte Carlo or quasi-Monte Carlo when $d$ is large.
:::
