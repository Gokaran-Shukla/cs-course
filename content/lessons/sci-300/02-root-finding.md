---
title: "Root finding"
minutes: 90
objectives:
  - "Bracket a root and find it reliably with bisection, predicting the number of steps"
  - "Analyse fixed-point iteration and Newton's method, and explain linear, superlinear and quadratic convergence"
  - "Choose between Newton, secant and Brent's method, and use `scipy.optimize` safely"
  - "Solve a system of nonlinear equations with Newton's method and a Jacobian"
  - "Pick sensible stopping criteria and recognise ill-conditioned (multiple) roots"
---

Where will Halley's comet be in 2061? Kepler solved the geometry in 1609: a body on an ellipse
of eccentricity $e$ is at **eccentric anomaly** $E$ when its **mean anomaly** $M$ (which grows
uniformly with time) satisfies

$$ M = E - e \sin E . $$

Given the time you know $M$, and you want $E$, but no formula built from $+, -, \times, \div$,
roots and standard functions gives $E$ in terms of $M$. Every satellite tracker, every planetarium
program and every orbit integrator test solves this equation, millions of times, by iteration.
Most equations in science are like this: an energy level is where a transcendental function
crosses zero, an equilibrium is where forces balance, a phase boundary is where two free energies
meet. This lesson gives you the four algorithms behind all of them, and the judgement to choose.

## Bracketing and bisection

We want a **root** $x^*$ of a continuous function, $f(x^*) = 0$. If $f(a)$ and $f(b)$ have
opposite signs, the intermediate value theorem guarantees a root in $[a, b]$: the interval is a
**bracket**. **Bisection** evaluates $f$ at the midpoint $m$ and keeps whichever half still has
a sign change. Each step halves the bracket, so after $n$ steps its width is $(b - a)/2^n$, and
reaching a tolerance $\tau$ takes

$$ n = \left\lceil \log_2 \frac{b - a}{\tau} \right\rceil \text{ steps}. $$

From a bracket of width 1 to full double precision ($\tau \approx 10^{-16}$) is about 53 steps,
one per bit of the answer, whatever $f$ is.

```python run
import numpy as np

def bisect(f, a, b, tol=1e-12):
    fa = f(a)
    if fa * f(b) > 0:
        raise ValueError("f(a) and f(b) must have opposite signs")
    steps = 0
    while b - a > tol:
        m = 0.5 * (a + b)
        fm = f(m)
        if fa * fm <= 0:
            b = m                 # sign change in [a, m]
        else:
            a, fa = m, fm         # sign change in [m, b]
        steps += 1
    return 0.5 * (a + b), steps

root, steps = bisect(lambda x: x**3 - 2, 0, 2)
print(f"cube root of 2 = {root:.12f} in {steps} steps; exact {2 ** (1/3):.12f}")
print("predicted steps:", int(np.ceil(np.log2(2 / 1e-12))))
```

The error shrinks by a constant factor ($\tfrac12$) each step. A method whose errors $e_k = |x_k - x^*|$
satisfy $e_{k+1} \approx C e_k$ with $0 < C < 1$ **converges linearly**; one with
$e_{k+1} \approx C e_k^{\,q}$ has **order** $q$. Bisection is slow but **robust**: it cannot fail
once you have a bracket, it needs only the sign of $f$, and it even works on functions that are
noisy far below the tolerance.

Its weaknesses are that you need a bracket first, it ignores how large $|f|$ is, and it cannot find
roots where $f$ touches zero without changing sign, such as $x^2$ at 0.

## Fixed-point iteration

Rewrite $f(x) = 0$ as $x = g(x)$ and iterate $x_{k+1} = g(x_k)$. A point with $x^* = g(x^*)$ is a
**fixed point**. Kepler's equation has a natural form: $E = M + e\sin E$.

Does the iteration converge? Subtract $x^* = g(x^*)$ and use the mean value theorem:

$$ x_{k+1} - x^* = g(x_k) - g(x^*) = g'(\xi_k)\,(x_k - x^*). $$

So near the fixed point the error is multiplied by about $g'(x^*)$ each step: the iteration
converges linearly if $|g'(x^*)| < 1$ (then $g$ is a **contraction** near $x^*$) and diverges if
$|g'(x^*)| > 1$. For Kepler, $g'(E) = e\cos E$, which is less than 1 in size for every ellipse, so
the iteration always converges, but slowly when $e$ is close to 1.

```python run
import numpy as np

M, e = 0.3, 0.967                # Halley's comet, shortly after perihelion
E = M
for k in range(1, 61):
    E_new = M + e * np.sin(E)
    if k in (1, 2, 5, 10, 20, 40, 60):
        print(f"step {k:2d}: E = {E_new:.15f}")
    E = E_new
print("|g'(E*)| =", abs(e * np.cos(E)), "(the error shrinks by this factor per step)")
```

Fixed-point form matters. The same equation written as $\sin E = (E - M)/e$, iterated as
$E = \arcsin\bigl((E - M)/e\bigr)$, has $|g'| > 1$ and runs away from the root. The art is to
choose a $g$ with small $|g'|$ near the root, and the best choice of all leads to Newton's method.

## Newton's method

Replace $f$ by its tangent line at $x_k$ and jump to where the tangent crosses zero:

$$ x_{k+1} = x_k - \frac{f(x_k)}{f'(x_k)} . $$

This is fixed-point iteration with $g(x) = x - f(x)/f'(x)$, and $g'(x^*) = 0$ at a simple root,
which is why it is so fast. Expanding $f$ in a Taylor series about $x^*$ gives

$$ e_{k+1} \approx \frac{|f''(x^*)|}{2\,|f'(x^*)|}\; e_k^{2}, $$

**quadratic convergence**: once close, the number of correct digits roughly *doubles* every step.
Ten digits after four steps become twenty (well, sixteen) after five.

The price is that you need $f'$, and that Newton is only **locally** convergent. Started too far away
it can overshoot, cycle or escape to infinity; where $f' = 0$ it divides by zero. At a **multiple
root** (where $f'(x^*) = 0$ too, like $x^2$) it degrades to linear convergence.

:::example Kepler's equation by Newton
**Problem.** Solve $E - e\sin E = M$ for the Earth ($e = 0.0167$, $M = 1$) and for Halley's comet
($e = 0.967$, $M = 0.3$) to full precision, and count the iterations.

**Plan.** Use $f(E) = E - e\sin E - M$ and $f'(E) = 1 - e\cos E$, which is never zero for $e < 1$.
A good start matters for very elongated orbits: $E_0 = M$ works when $e$ is small, and $E_0 = \pi$
is a safe choice for $e > 0.8$ (a classic recommendation in orbital mechanics books).

**Solution.**

1. Iterate $E \leftarrow E - f(E)/f'(E)$ until the step is below $10^{-15}$.
2. Print the step size each iteration so you can see the digits double.
3. Check by substituting back.

```python run
import numpy as np

def kepler(M, e, tol=1e-15, verbose=True):
    E = M if e < 0.8 else np.pi
    for k in range(1, 50):
        step = (E - e * np.sin(E) - M) / (1 - e * np.cos(E))
        E -= step
        if verbose:
            print(f"   iteration {k}: E = {E:.16f}, step {abs(step):.1e}")
        if abs(step) < tol:
            return E
    raise RuntimeError("Newton did not converge")

for name, M, e in [("Earth", 1.0, 0.0167), ("Halley", 0.3, 0.967)]:
    print(name)
    E = kepler(M, e)
    print(f"   residual E - e sin E - M = {E - e * np.sin(E) - M:.1e}")
```

**Check.** For the Earth the steps go $10^{-2}, 10^{-6}, 10^{-14}, 0$: the exponent doubles each
time, the signature of quadratic convergence. Halley's comet needs about seven iterations because
the first few are spent getting close; then the same doubling appears. The fixed-point iteration
of the previous section needed about 35 steps for the same accuracy. Substituting back gives a
residual at rounding level. The orbit itself follows: position $(a(\cos E - e),\, b\sin E)$ with
$b = a\sqrt{1 - e^2}$.
:::

## Derivative-free methods: secant and Brent

When $f'$ is unavailable or expensive, replace the tangent by the **secant** through the last two
iterates:

$$ x_{k+1} = x_k - f(x_k)\,\frac{x_k - x_{k-1}}{f(x_k) - f(x_{k-1})} . $$

The **secant method** costs one new function value per step and converges with order
$\varphi = (1 + \sqrt 5)/2 \approx 1.618$, the golden ratio: **superlinear**. Per function
evaluation it is often faster than Newton, which needs both $f$ and $f'$.

Like Newton, the secant method can wander off. **Brent's method** combines the best of both worlds:
it keeps a bracket at all times, tries fast steps (secant or inverse quadratic interpolation), and
falls back to bisection whenever a fast step would leave the bracket or is not making progress. It
is guaranteed to converge and is usually superlinear. It is what you should use for a scalar
equation once you have a bracket:

| Method | Needs | Order | Guaranteed? |
|---|---|---|---|
| Bisection | bracket | 1 (factor $\tfrac12$) | yes |
| Fixed point | $g$ with $\lvert g'\rvert < 1$ | 1 (factor $\lvert g'\rvert$) | locally |
| Newton | $f'$, good start | 2 | locally |
| Secant | two starts | 1.618 | locally |
| Brent (`scipy.optimize.brentq`) | bracket | about 1.6 | yes |

```python run
import numpy as np
from scipy.optimize import brentq, root_scalar

f = lambda x: np.cos(x) - x           # where a pendulum-like balance holds: cos x = x
r, info = brentq(f, 0, 1, xtol=1e-15, full_output=True)
print(f"brentq : {r:.15f} in {info.function_calls} function calls")
sol = root_scalar(f, x0=0.0, x1=1.0, method="secant", xtol=1e-15)
print(f"secant : {sol.root:.15f} in {sol.function_calls} calls")
sol = root_scalar(f, fprime=lambda x: -np.sin(x) - 1, x0=1.0, method="newton", xtol=1e-15)
print(f"newton : {sol.root:.15f} in {sol.function_calls} calls (f and f' counted)")
```

The hard part in practice is usually not the iteration but the **bracketing**: knowing roughly where
the roots are and how many there are. Plot the function first, and use physics: asymptotes, signs at
limits, symmetry.

:::example Bound states of a finite square well
**Problem.** An electron sits in a square potential well of depth $V_0 = 10$ eV and width $2a = 1$ nm.
Its bound-state energies satisfy, with $z = a\sqrt{2m(E + V_0)}/\hbar$ and
$z_0 = a\sqrt{2mV_0}/\hbar$,

$$ \text{even states: } z\tan z = \sqrt{z_0^2 - z^2}, \qquad \text{odd states: } -z\cot z = \sqrt{z_0^2 - z^2}. $$

Find all bound states.

**Plan.** $\tan z$ has poles, which fool root finders (a sign change across a pole is not a root).
Multiply through by $\cos z$ or $\sin z$ to get smooth functions:
$f_{\text{even}} = z\sin z - \sqrt{z_0^2 - z^2}\cos z$ and $f_{\text{odd}} = z\cos z + \sqrt{z_0^2 - z^2}\sin z$.
The analysis of the graphs shows one root of $f_{\text{even}}$ in each interval $(k\pi, k\pi + \tfrac{\pi}{2})$
and one of $f_{\text{odd}}$ in each $(k\pi + \tfrac\pi2, (k+1)\pi)$, cut off at $z_0$. These are our
brackets; Brent does the rest.

**Solution.**

1. Compute $z_0$ from the physical constants.
2. Loop over the intervals of width $\pi/2$ below $z_0$, alternating even and odd states, and call
   `brentq` whenever the ends have opposite signs.
3. Convert back: $E = \hbar^2 z^2 / (2ma^2) - V_0$.

```python run
import numpy as np
from scipy.optimize import brentq

hbar, m_e, eV = 1.054571817e-34, 9.1093837e-31, 1.602176634e-19
a, V0 = 0.5e-9, 10 * eV
z0 = a * np.sqrt(2 * m_e * V0) / hbar
print(f"z0 = {z0:.4f}, so expect {int(np.ceil(2 * z0 / np.pi))} bound states")

f_even = lambda z: z * np.sin(z) - np.sqrt(z0**2 - z**2) * np.cos(z)
f_odd = lambda z: z * np.cos(z) + np.sqrt(z0**2 - z**2) * np.sin(z)

k = 0
while k * np.pi / 2 < z0:
    lo, hi = k * np.pi / 2, min((k + 1) * np.pi / 2, z0)
    f = f_even if k % 2 == 0 else f_odd
    if f(lo) * f(hi) < 0:
        z = brentq(f, lo, hi, xtol=1e-14)
        E = hbar**2 * z**2 / (2 * m_e * a**2) / eV - 10
        print(f"state {k + 1} ({'even' if k % 2 == 0 else 'odd '}): z = {z:.10f}, E = {E:8.4f} eV")
    k += 1
```

**Check.** There are six states, alternating even and odd, the count $\lceil 2z_0/\pi\rceil$ predicts.
The ground state sits about 0.30 eV above the bottom of the well; an *infinite* well of the same width
would give 0.376 eV. The finite well's level is lower because the wavefunction leaks into the walls,
which makes it effectively wider. The top state at $-0.23$ eV is barely bound. Each root is the
$k$-th, so no state was missed or counted twice.
:::

## Systems of equations

For $n$ equations in $n$ unknowns, $\mathbf F(\mathbf x) = \mathbf 0$, Newton's tangent line becomes
the linearisation $\mathbf F(\mathbf x + \boldsymbol\delta) \approx \mathbf F(\mathbf x) + J(\mathbf x)\boldsymbol\delta$,
where $J_{ij} = \partial F_i/\partial x_j$ is the **Jacobian** (math-223). Setting it to zero gives
one linear solve per step:

$$ J(\mathbf x_k)\,\boldsymbol\delta_k = -\mathbf F(\mathbf x_k), \qquad \mathbf x_{k+1} = \mathbf x_k + \boldsymbol\delta_k . $$

Convergence is still quadratic near a root where $J$ is non-singular. In more than one dimension there
is no bracketing to fall back on, so the starting guess matters more. Library solvers such as
`scipy.optimize.root` add safeguards (line searches, trust regions) and can estimate $J$ by finite
differences.

```python run
import numpy as np
from scipy.optimize import root

# A 1 kg mass hangs from two springs anchored at (0, 0) and (2, 0.5).
anchors = np.array([[0.0, 0.0], [2.0, 0.5]])
k = np.array([50.0, 80.0])          # spring constants, N/m
L0 = np.array([1.0, 1.2])           # natural lengths, m
weight = np.array([0.0, -9.81])     # N

def force(r):
    d = r - anchors                  # vectors from each anchor to the mass
    L = np.linalg.norm(d, axis=1)
    return (-(k * (L - L0) / L)[:, None] * d).sum(axis=0) + weight

def jacobian(r, h=1e-7):             # finite-difference Jacobian, one column per variable
    J = np.empty((2, 2))
    for j in range(2):
        dr = np.zeros(2)
        dr[j] = h
        J[:, j] = (force(r + dr) - force(r - dr)) / (2 * h)
    return J

r = np.array([1.0, -1.0])            # guess: somewhere below the anchors
for it in range(1, 8):
    delta = np.linalg.solve(jacobian(r), -force(r))
    r = r + delta
    print(f"iteration {it}: r = {r}, |F| = {np.linalg.norm(force(r)):.1e}")
    if np.linalg.norm(delta) < 1e-12:
        break
print("scipy.optimize.root:", root(force, [1.0, -1.0]).x)
```

The force norm falls quadratically, to rounding level in a handful of iterations, and SciPy agrees.
Note the pattern, which you will use again for implicit ODE methods in lesson 5: **a nonlinear
problem is solved as a sequence of linear ones**, and the linear solves (lesson 6) are where the cost
goes when $n$ is large.

## When to stop, and how accurate a root can be

Three stopping tests are common, and each can fool you on its own:

1. **Small step**, $|x_{k+1} - x_k| < \tau_x(1 + |x_k|)$: good for fast methods, misleading for slow
   linear ones (a step of $10^{-10}$ with a contraction factor of 0.999 leaves an error of $10^{-7}$).
2. **Small residual**, $|f(x_k)| < \tau_f$: depends on the scale of $f$. Multiply $f$ by $10^{6}$ and
   the test changes, but the root does not.
3. **A maximum number of iterations**, always, so a non-converging iteration ends with an error message
   rather than an infinite loop.

How accurately can a root be found at all? If $f$ can only be evaluated with an error $\delta$ (rounding,
or noise), then near a simple root $f(x) \approx f'(x^*)(x - x^*)$, and the computed sign is unreliable
inside an interval of half-width $\delta/|f'(x^*)|$. So the **condition number of a simple root** is
$1/|f'(x^*)|$: flat crossings are poorly determined. At a **double root** $f \approx \tfrac12 f''(x^*)(x - x^*)^2$,
and the uncertainty grows to $\sqrt{2\delta/|f''|}$: with $\delta \approx 10^{-16}$ you get only about
8 digits. This is exactly why Wilkinson's clustered roots in lesson 1 were so fragile.

```python run
import numpy as np

cases = {"simple root": lambda x: x - 1,
         "double root": lambda x: x * x - 2 * x + 1,          # (x - 1)^2 multiplied out
         "triple root": lambda x: x**3 - 3 * x**2 + 3 * x - 1}  # (x - 1)^3 multiplied out
xs = 1 + np.linspace(-1e-4, 1e-4, 200_001)                     # grid spacing 1e-9
for name, f in cases.items():
    vals = f(xs)
    zero_band = xs[np.abs(vals) <= 4e-16]     # where the computed value is at rounding level
    width = zero_band.max() - zero_band.min() if zero_band.size > 1 else 0.0
    print(f"{name}: region where f is indistinguishable from 0 has width {width:.1e}")
```

For the simple root the band is narrower than the grid spacing of $10^{-9}$ (it is about $10^{-16}$
wide), so it shows as 0. For the double and triple roots the computed polynomial is indistinguishable
from zero on bands of width about $4 \times 10^{-8}$ and $2 \times 10^{-5}$: about 16, 8 and 5 correct
digits, however clever the algorithm.

:::warning Common mistakes
1. **Treating a sign change at a pole as a root.** $\tan z$ changes sign at $\pi/2$ without vanishing.
   Multiply out the poles, or check $|f|$ at the returned point.
2. **Starting Newton far from the root.** It may jump to a different root or diverge. Bracket first,
   start from a physically sensible guess, or use a safeguarded method (Brent, `scipy.optimize.root`).
3. **A wrong derivative.** If Newton converges only linearly at a simple root, the derivative is
   probably wrong. Check it against a finite difference.
4. **Stopping on a small step with a slowly converging method.** For linear convergence with factor
   $C$, the remaining error is about $\text{step} \times C/(1 - C)$, which can be much larger than the
   step.
5. **No iteration limit.** Every loop needs a `maxiter` and an error if it is reached.
6. **Expecting 16 digits at a multiple root.** A double root is only determined to about 8 digits;
   if you need more, deflate it or solve $f'(x) = 0$ instead.
:::

:::quiz Quick check
- q: "Bisection starts from the bracket $[0, 8]$. How many steps until the bracket is narrower than $10^{-3}$?"
  options: ["10", "13", "8", "1000"]
  answer: B
  solution: |
    1. After $n$ steps the width is $8/2^n$.
    2. We need $8/2^n < 10^{-3}$, so $2^n > 8000$.
    3. $2^{12} = 4096$ is too small and $2^{13} = 8192$ is enough, so **13** steps.
    4. 10 is the count for a bracket of width 1; 8 is the width itself; 1000 confuses the tolerance with a step count.
- q: "Newton's method has errors $10^{-2}$, $10^{-4}$ at two successive iterations near a simple root. What error do you expect at the next one?"
  options: ["$10^{-5}$", "$10^{-6}$", "$10^{-8}$", "$10^{-16}$"]
  answer: C
  solution: |
    1. Quadratic convergence means $e_{k+1} \approx C e_k^2$.
    2. From $10^{-2}$ to $10^{-4}$ gives $C \approx 1$.
    3. So the next error is about $(10^{-4})^2 = $ **$10^{-8}$**: the number of correct digits doubles.
    4. $10^{-6}$ would be linear convergence with factor $10^{-2}$; $10^{-16}$ skips a step.
- q: "Which statements about the fixed-point iteration $x_{k+1} = g(x_k)$ are true? Select all that apply."
  type: multi
  options:
    - "It converges near $x^*$ if $|g'(x^*)| < 1$."
    - "Its error shrinks by about $|g'(x^*)|$ per step."
    - "Newton's method is a fixed-point iteration with $g'(x^*) = 0$ at a simple root."
    - "It always converges if $f$ has a root."
  answer: [A, B, C]
  solution: |
    1. A and B follow from $x_{k+1} - x^* = g'(\xi)(x_k - x^*)$.
    2. C: $g(x) = x - f/f'$ has $g' = f f''/f'^2$, which is 0 where $f = 0$; that is why Newton is quadratic.
    3. D is false: if $|g'(x^*)| > 1$ the iterates move away from the root, as with the arcsin form of Kepler's equation.
- q: "You need a root of an expensive function with no derivative available, and you know a bracket. What is the best default?"
  options: ["Newton's method", "Brent's method (`brentq`)", "Fixed-point iteration", "Bisection to 16 digits"]
  answer: B
  solution: |
    1. Newton needs $f'$, which you do not have; A is out.
    2. Fixed-point iteration needs a contraction $g$ and is only linear; C is weak.
    3. Bisection is guaranteed but needs about 53 evaluations for full precision; D is wasteful.
    4. **Brent** keeps the bracket (so it is guaranteed) and takes superlinear steps, typically needing 10 or so evaluations.
:::

## Exercises

:::exercise [easy] Bisection
Write `bisection(f, a, b, tol=1e-12)` that returns a root of `f` in `[a, b]` to within `tol`, and
raises `ValueError` if `f(a)` and `f(b)` have the same sign.

```python starter
def bisection(f, a, b, tol=1e-12):
    # your code here
    pass
```

```python tests
import math
r = bisection(lambda x: x * x - 2, 0, 2)
assert abs(r - math.sqrt(2)) < 1e-11, f"got {r}"
r = bisection(lambda x: math.cos(x) - x, 0, 1)
assert abs(math.cos(r) - r) < 1e-11
r = bisection(lambda x: x - 3, 3, 5)
assert abs(r - 3) < 1e-11, "a root at the end of the bracket must be found"
try:
    bisection(lambda x: x * x + 1, -1, 1)
    assert False, "should raise ValueError when there is no sign change"
except ValueError:
    pass
```

:::solution
```python
def bisection(f, a, b, tol=1e-12):
    fa, fb = f(a), f(b)
    if fa * fb > 0:
        raise ValueError("no sign change in [a, b]")
    while b - a > tol:
        m = 0.5 * (a + b)
        fm = f(m)
        if fa * fm <= 0:
            b, fb = m, fm
        else:
            a, fa = m, fm
    return 0.5 * (a + b)
```
We keep the half in which the sign changes. Using `<= 0` includes the case where the midpoint
or an end is exactly a root. Storing `fa` avoids re-evaluating `f(a)` each step, which matters when
`f` is expensive.
:::
:::

:::exercise [easy] How many halvings?
Write `bisection_steps(a, b, tol)` that returns the smallest number of bisection steps $n$ for which
$(b - a)/2^n \le \text{tol}$.

```python starter
def bisection_steps(a, b, tol):
    # your code here
    pass
```

```python tests
assert bisection_steps(0, 8, 1e-3) == 13
assert bisection_steps(0, 1, 0.5) == 1
assert bisection_steps(0, 1, 1.0) == 0
assert bisection_steps(-1, 1, 2**-52) == 53
```

:::solution
```python
import math

def bisection_steps(a, b, tol):
    n = math.ceil(math.log2((b - a) / tol))
    return max(n, 0)
```
Solving $(b - a)/2^n \le \tau$ for $n$ gives $n \ge \log_2\bigl((b - a)/\tau\bigr)$, rounded up.
One step buys one bit of the answer, so 53 steps take a bracket of width 2 down to $2^{-52}$, the
spacing of floats near 1.
:::
:::

:::exercise [medium] Newton with an iteration count
Write `newton(f, df, x0, tol=1e-14, maxiter=50)` returning `(root, iterations)`. Stop when the
step $|f/f'|$ is below `tol`; raise `RuntimeError` if `maxiter` is reached.

```python starter
def newton(f, df, x0, tol=1e-14, maxiter=50):
    # your code here
    pass
```

```python tests
import math
r, n = newton(lambda E: E - 0.5 * math.sin(E) - 2.0, lambda E: 1 - 0.5 * math.cos(E), 2.0)
assert abs(r - 0.5 * math.sin(r) - 2.0) < 1e-14, "Kepler equation residual"
assert n <= 6, f"Newton should need only a few iterations, used {n}"
r, n = newton(lambda x: x**2 - 612, lambda x: 2 * x, 10.0)
assert abs(r - math.sqrt(612)) < 1e-12
try:
    newton(lambda x: x**2 + 1, lambda x: 2 * x, 0.5, maxiter=30)
    assert False, "x^2 + 1 has no real root: should raise RuntimeError"
except RuntimeError:
    pass
```

:::hint
Count the iterations inside the loop, and put `raise RuntimeError(...)` after the loop: it is reached
only if the loop never returned.
:::

:::solution
```python
def newton(f, df, x0, tol=1e-14, maxiter=50):
    x = x0
    for k in range(1, maxiter + 1):
        step = f(x) / df(x)
        x -= step
        if abs(step) < tol:
            return x, k
    raise RuntimeError(f"Newton did not converge in {maxiter} iterations")
```
Because the error roughly squares each step, a small step means the error left after it is far
smaller still, so stopping on the step is safe for Newton (it would not be for a slow linear
method). For $x^2 + 1$ the iterates bounce around chaotically, and the iteration limit turns
an infinite loop into a clear error.
:::
:::

:::exercise [medium] The secant method
Write `secant(f, x0, x1, tol=1e-14, maxiter=100)` that returns a root using the secant update.
Stop when the step is below `tol` or when $f(x_k) = 0$ exactly.

```python starter
def secant(f, x0, x1, tol=1e-14, maxiter=100):
    # your code here
    pass
```

```python tests
import math
r = secant(lambda x: math.cos(x) - x, 0.0, 1.0)
assert abs(math.cos(r) - r) < 1e-14
r = secant(lambda x: x**3 - 2 * x - 5, 2.0, 3.0)
assert abs(r**3 - 2 * r - 5) < 1e-12, "Wallis's classic test equation"
r = secant(lambda x: x - 4, 0.0, 1.0)
assert abs(r - 4) < 1e-14, "a linear function is solved in one step"
```

:::hint
Keep the last two points and their function values; each step needs only one new evaluation of `f`.
Guard against dividing by zero when $f(x_k) = f(x_{k-1})$.
:::

:::solution
```python
def secant(f, x0, x1, tol=1e-14, maxiter=100):
    f0, f1 = f(x0), f(x1)
    for _ in range(maxiter):
        if f1 == 0:
            return x1
        if f1 == f0:
            raise ZeroDivisionError("flat secant")
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
        if abs(x2 - x1) < tol:
            return x2
        x0, f0 = x1, f1
        x1, f1 = x2, f(x2)
    raise RuntimeError("secant did not converge")
```
The secant slope $(f_1 - f_0)/(x_1 - x_0)$ replaces $f'$ in Newton's formula. For a straight line it
*is* the derivative, so one step lands on the root. Each step reuses the previous evaluation, which
is why the secant method, with order 1.618 per evaluation, often beats Newton (order 2 per two
evaluations, so $\sqrt2 \approx 1.41$ per evaluation) when $f'$ costs as much as $f$.
:::
:::

:::exercise [hard] Every bound state of a square well
Write `well_states(z0)` that returns a sorted NumPy array of all $z$ in $(0, z_0)$ satisfying the
even condition $z\sin z = \sqrt{z_0^2 - z^2}\cos z$ **or** the odd condition
$z\cos z = -\sqrt{z_0^2 - z^2}\sin z$ (the finite square well of worked example 2).

```python starter
import numpy as np
from scipy.optimize import brentq

def well_states(z0):
    # your code here
    pass
```

```python tests
import numpy as np
z = well_states(8.100438628338855)
assert len(z) == 6, f"expected 6 states, got {len(z)}"
assert np.isclose(z[0], 1.39741764, atol=1e-7) and np.isclose(z[-1], 8.00645764, atol=1e-7)
assert np.all(np.diff(z) > 0), "states must be sorted"
for z0 in [0.5, 1.0, 3.0, 10.0, 25.3]:
    zz = well_states(z0)
    assert len(zz) == int(np.ceil(2 * z0 / np.pi)), f"z0 = {z0}: wrong number of states {len(zz)}"
    assert np.all((zz > 0) & (zz < z0))
```

:::hint
Use the bracket $(k\pi/2, \min((k+1)\pi/2, z_0))$ for $k = 0, 1, \dots$ while $k\pi/2 < z_0$: even
states for even $k$, odd states for odd $k$. A shallow well always has at least one (even) state.
:::

:::solution
```python
import numpy as np
from scipy.optimize import brentq

def well_states(z0):
    s = lambda z: np.sqrt(max(z0 * z0 - z * z, 0.0))
    f_even = lambda z: z * np.sin(z) - s(z) * np.cos(z)
    f_odd = lambda z: z * np.cos(z) + s(z) * np.sin(z)
    roots = []
    k = 0
    while k * np.pi / 2 < z0:
        lo, hi = k * np.pi / 2, min((k + 1) * np.pi / 2, z0)
        f = f_even if k % 2 == 0 else f_odd
        if f(lo) * f(hi) < 0:
            roots.append(brentq(f, lo, hi, xtol=1e-14))
        k += 1
    return np.array(roots)
```
On $(k\pi, k\pi + \pi/2)$ the even function goes from $-\sqrt{z_0^2 - k^2\pi^2}\,(-1)^k$ to a value of
the opposite sign, so it has exactly one root there; the odd function behaves the same way on the
next quarter-period. Multiplying out $\tan$ and $\cot$ removes the poles that would otherwise create
false sign changes. The `max(..., 0.0)` protects the square root at $z = z_0$ from a tiny negative
rounding error. A well with $z_0 < \pi/2$ has exactly one bound state: in one dimension, any
attractive well binds.
:::
:::

:::exercise [hard] Newton for systems
Write `newton_system(F, J, x0, tol=1e-12, maxiter=50)` that solves $\mathbf F(\mathbf x) = \mathbf 0$
given a function `J` returning the Jacobian matrix. Return the solution as a NumPy array; raise
`RuntimeError` if it does not converge.

```python starter
import numpy as np

def newton_system(F, J, x0, tol=1e-12, maxiter=50):
    # your code here
    pass
```

```python tests
import numpy as np
# where the circle x^2 + y^2 = 4 meets the hyperbola x y = 1
F = lambda v: np.array([v[0]**2 + v[1]**2 - 4, v[0] * v[1] - 1])
J = lambda v: np.array([[2 * v[0], 2 * v[1]], [v[1], v[0]]])
x = newton_system(F, J, [2.0, 0.3])
assert np.allclose(F(x), 0, atol=1e-12), f"residual {F(x)}"
assert x[0] > x[1] > 0
# a 3-variable chemical-equilibrium-like system with known answer (1, 2, 3)
G = lambda v: np.array([v[0] * v[1] - 2, v[1] * v[2] - 6, v[0] + v[1] + v[2] - 6])
JG = lambda v: np.array([[v[1], v[0], 0], [0, v[2], v[1]], [1, 1, 1]])
assert np.allclose(newton_system(G, JG, [1.2, 1.7, 3.3]), [1, 2, 3])
```

:::hint
Each iteration: `delta = np.linalg.solve(J(x), -F(x))`, then `x = x + delta`. Convert `x0` to a
float array first, and stop when `np.linalg.norm(delta)` is below `tol` (scaled by the size of `x`
if you like).
:::

:::solution
```python
import numpy as np

def newton_system(F, J, x0, tol=1e-12, maxiter=50):
    x = np.asarray(x0, dtype=float).copy()
    for _ in range(maxiter):
        delta = np.linalg.solve(J(x), -F(x))
        x = x + delta
        if np.linalg.norm(delta) <= tol * (1 + np.linalg.norm(x)):
            return x
    raise RuntimeError("Newton's method for systems did not converge")
```
Each step replaces $\mathbf F$ by its linearisation and solves the linear system exactly, so near a
root with non-singular $J$ the error squares each step, just as in one dimension. We solve with $J$
rather than inverting it (lesson 6). The relative stopping test $\lVert\boldsymbol\delta\rVert \le \tau(1 + \lVert\mathbf x\rVert)$
works whether the solution is near zero or large.
:::
:::

:::summary
- **Bisection** halves a bracket each step: guaranteed, linear, about $\log_2\bigl((b-a)/\tau\bigr)$ steps, one bit per step.
- **Fixed-point iteration** $x = g(x)$ converges linearly with factor $|g'(x^*)|$ when that is below 1; the choice of $g$ is everything.
- **Newton's method** converges quadratically near a simple root (digits double each step) but needs $f'$ and a good start; it slows to linear at multiple roots.
- The **secant** method (order 1.618) needs no derivative; **Brent's method** (`brentq`) keeps a bracket and takes fast steps, making it the best default for scalar roots.
- For systems, Newton solves $J\boldsymbol\delta = -\mathbf F$ each step; `scipy.optimize.root` adds safeguards. Nonlinear problems become sequences of linear solves.
- Stop on a combination of step size, residual and an iteration limit. A simple root is determined to about $\delta/|f'|$, a double root only to about $\sqrt\delta$: 8 digits, not 16.
:::
