---
title: "Testing numerical code"
minutes: 90
objectives:
  - "Compare floating-point results with relative and absolute tolerances chosen from error analysis, not by trial"
  - "Verify a solver against exact answers, including manufactured solutions, and measure its observed order of convergence"
  - "Test invariants, symmetries and backward error with property-based tests on random inputs"
  - "Test stochastic code with statistical tests whose false-alarm rate and power you control"
---

A student writes a fourth-order Runge–Kutta integrator for a population model and tests it the
sensible way: integrate the logistic equation, whose exact solution is known, with 20 steps, and
check that the error is below $10^{-3}$. The test passes, the paper is written, and a year later
someone notices that the method is only *second* order. A copy-and-paste slip used `k1` instead of
`k2` in the third stage. With 20 steps the buggy method's error is $4.7 \times 10^{-4}$, comfortably
under the threshold; a correct RK4 would have given $3 \times 10^{-6}$. The test asked "is the answer
roughly right?", and a wrong method can be roughly right. The question that would have caught it is
different: *does the error shrink as fast as the theory says it must?* Testing numerical code is
mostly about asking questions like that one, because for most scientific computations you do not
know the right answer, and when you do, "close to it" is a weak test.

## Comparing floating-point numbers

In se-170 you learnt never to test floats with `==`. The replacement is a **tolerance**, and there
are two kinds:

* an **absolute tolerance** $a$: accept if $|x - y| \le a$;
* a **relative tolerance** $r$: accept if $|x - y| \le r \cdot \max(|x|, |y|)$.

Relative tolerance is the natural one for floating point, whose error is relative: a sum of numbers
near $10^{8}$ is uncertain in the eighth decimal place before the point, not after it. But relative
tolerance fails near zero, where $r \cdot 0 = 0$ demands exact equality. So most comparisons use both:
$|x - y| \le \max(r \cdot \max(|x|, |y|),\ a)$. That is what `math.isclose` does (with default
`rel_tol=1e-9`, `abs_tol=0`). NumPy's `isclose` and `allclose` use a different, *asymmetric* rule,
$|x - y| \le a + r\,|y|$, with defaults $r = 10^{-5}$, $a = 10^{-8}$; the second argument is the
reference. The defaults matter: NumPy's $a = 10^{-8}$ is enormous if your quantities are of order
$10^{-12}$, so every such comparison passes.

```python run
import math
import numpy as np

print(0.1 + 0.2 == 0.3, math.isclose(0.1 + 0.2, 0.3))
print("near zero, relative only :", math.isclose(1e-17, 0.0))
print("near zero, with abs_tol  :", math.isclose(1e-17, 0.0, abs_tol=1e-12))

# NumPy's default absolute tolerance hides everything at the 1e-12 scale:
capacitance_ok, capacitance_bad = 3.0e-12, 7.0e-12
print("np.isclose(3e-12, 7e-12) with defaults:", np.isclose(capacitance_ok, capacitance_bad))
print("with atol=0                         :", np.isclose(capacitance_ok, capacitance_bad, atol=0))

# Asymmetry: the tolerance scales with the SECOND argument.
print(np.isclose(1.0, 1.00001, rtol=1e-5, atol=0), np.isclose(1.00001, 1.0, rtol=1e-5, atol=0))

# The spacing of floats near a value: one "unit in the last place".
for v in (1.0, 1e8, 1e-8):
    print(f"ulp({v:g}) = {math.ulp(v):.3e}   relative: {math.ulp(v) / v:.3e}")
```

How tight should the tolerance be? Not "whatever makes the test pass". Work it out from the
sources of error, which you met in sci-300:

| Source | Typical size | Example tolerance |
|---|---|---|
| Rounding in a stable computation of $n$ operations | a few $\times\, n\,\varepsilon$, often $\sqrt{n}\,\varepsilon$ | `rtol = 1e-12` for a sum of $10^3$ terms |
| Rounding amplified by conditioning | $\kappa \cdot \varepsilon$ | `rtol = 1e-8` for $\kappa \approx 10^{8}$ |
| **Discretisation** (truncation) error | $C h^p$ | from a convergence study |
| Iterative solver stopping criterion | the solver's own tolerance | slightly looser than it |
| Monte Carlo sampling | $\sigma / \sqrt{N}$ | a few standard errors (section 5) |

Here $\varepsilon = 2^{-52} \approx 2.2 \times 10^{-16}$ is machine epsilon for double precision and
$\kappa$ is the condition number. A tolerance much looser than the error analysis predicts lets
bugs through; one much tighter makes tests fail on another machine (lesson 2) for no reason. Write
the reasoning next to the tolerance in a comment, so a reader can tell a principled number from a
desperate one.

In tests, prefer the helpers that print useful diagnostics: `numpy.testing.assert_allclose(actual,
desired, rtol=..., atol=...)` reports the largest absolute and relative differences and how many
elements failed, and pytest's `approx` does the same for scalars and sequences.

## Exact answers and the method of manufactured solutions

The strongest test of a solver compares it with an exact answer. A few problems have textbook
solutions (decay, the harmonic oscillator, heat flow in a slab), but real solvers handle variable
coefficients, odd geometries and nonlinear terms for which no exact solution is known.

The **method of manufactured solutions** (MMS) turns this round. Instead of finding the solution of
your equation, *choose* a solution, any smooth function you like, and compute what the source term
must be for it to be exact. Then feed that source term to the solver and check that it returns
your chosen function. For the Poisson problem $-u''(x) = f(x)$ on $[0, 1]$:

1. choose $u(x) = e^x \sin 3x$;
2. differentiate twice to get $f = -u''$ (let SymPy do it, so no slip by hand);
3. set the boundary values to $u(0)$ and $u(1)$;
4. solve, and measure the error against the chosen $u$.

The manufactured function should be smooth, non-trivial (so that every term of the equation is
exercised: not a polynomial that the method happens to reproduce exactly) and cheap to evaluate.
It need not be physically meaningful. MMS is the standard verification method for codes that solve
partial differential equations; Patrick Roache's book *Verification and Validation in Computational
Science and Engineering* is the classic account.

```python run
import numpy as np
import sympy as sp

def solve_poisson(f, ua, ub, n):
    """Second-order finite differences for -u'' = f on [0, 1], n interior points."""
    h = 1.0 / (n + 1)
    x = np.linspace(0.0, 1.0, n + 2)
    A = (2 * np.eye(n) - np.eye(n, k=1) - np.eye(n, k=-1)) / h**2
    b = f(x[1:-1])
    b[0] += ua / h**2
    b[-1] += ub / h**2
    u = np.empty(n + 2)
    u[0], u[-1] = ua, ub
    u[1:-1] = np.linalg.solve(A, b)
    return x, u

X = sp.Symbol("x")
u_exact = sp.exp(X) * sp.sin(3 * X)                    # 1. choose the solution
f_expr = -sp.diff(u_exact, X, 2)                       # 2. manufacture the source
print("manufactured f(x) =", sp.simplify(f_expr))
f = sp.lambdify(X, f_expr, "numpy")
u = sp.lambdify(X, u_exact, "numpy")
ua, ub = float(u_exact.subs(X, 0)), float(u_exact.subs(X, 1))   # 3. boundary values

for n in (10, 20, 40, 80):                             # 4. solve and compare
    x, uh = solve_poisson(f, ua, ub, n)
    print(f"n = {n:3}  max error = {np.max(np.abs(uh - u(x))):.3e}")
```

The error falls by a factor of about four each time the grid spacing halves. That ratio, not the
size of the error, is the real test, and it is the subject of the next section.

## Convergence tests: the order of accuracy

A discretisation method of **order** $p$ has error $e(h) \approx C h^p$ for small step size $h$. Take
two step sizes $h_1 > h_2$; dividing the two errors eliminates the unknown constant $C$:

$$ p_{\text{obs}} = \frac{\log\big(e(h_1)/e(h_2)\big)}{\log(h_1/h_2)}. $$

This **observed order of accuracy** should approach the theoretical order as $h \to 0$: 2 for the
finite differences above, 4 for RK4, 2 for the trapezoid rule. A **convergence test** computes it
over a sequence of refinements and asserts that it is close to the theory. It is far more
discriminating than an error threshold, because almost every bug in a discretisation (a wrong
coefficient, a stage evaluated at the wrong time, an off-by-one in a stencil, a boundary condition
applied half a cell off) lowers the order, even when the error at one resolution looks fine.

Things to know when you write one:

* **Stay in the asymptotic range.** On very coarse grids the $C h^p$ model does not hold yet; on
  very fine ones rounding error ($\approx \varepsilon / h^2$ for a second derivative) takes over and
  the observed order collapses. Use a geometric sequence of a handful of resolutions in between and
  check the last ratios.
* **Use a norm and stick to it.** The maximum error is the strictest; an $L^2$ norm can hide a bug at
  a boundary that affects only a few points.
* **When no exact solution exists**, use three resolutions with ratio $r$ and compare the
  solutions with each other (**Richardson's** trick): if $u_h = u + C h^p$, then
  $p = \log\big(|u_{h} - u_{h/r}| / |u_{h/r} - u_{h/r^2}|\big) / \log r$.

:::example Catching the second-order RK4
**Problem.** Show that the student's integrator from the opening is second order, although it
passes the threshold test.

**Plan.** Integrate the logistic equation $y' = y(1 - y)$, $y(0) = 0.1$, to $t = 5$ with
$n = 10, 20, 40, \dots$ steps, using the correct and the buggy method; compute the observed order.

**Solution.**

```python run
import math

def rk4(f, y0, t_end, n, buggy=False):
    h, t, y = t_end / n, 0.0, y0
    for _ in range(n):
        k1 = f(t, y)
        k2 = f(t + h / 2, y + h / 2 * k1)
        k3 = f(t + h / 2, y + h / 2 * (k1 if buggy else k2))   # the copy-and-paste slip
        k4 = f(t + h, y + h * k3)
        y += h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += h
    return y

f = lambda t, y: y * (1 - y)
exact = 1 / (1 + 9 * math.exp(-5.0))                  # logistic solution at t = 5

for buggy in (False, True):
    ns = [10, 20, 40, 80, 160]
    errs = [abs(rk4(f, 0.1, 5.0, n, buggy) - exact) for n in ns]
    orders = [math.log(errs[i] / errs[i + 1]) / math.log(2) for i in range(len(ns) - 1)]
    print("buggy" if buggy else "correct", "error at n=20:", f"{errs[1]:.1e}",
          " observed orders:", [round(p, 2) for p in orders])
```

1. Both methods have small errors at $n = 20$; the threshold test cannot tell them apart.
2. The correct method's observed order tends to 4.00, the buggy one's to 2.00.
3. A test asserting `abs(orders[-1] - 4) < 0.1` fails for the buggy code at once.

**Check.** The theory agrees: with $k_3$ built from $k_1$, the method's Taylor expansion matches the
exact solution only to second order, which is exactly what the test measures.
:::

## Invariants, symmetries and backward error

Many properties of a correct computation hold for *every* input, so you can check them with the
property-based tests of se-270, on random inputs. Typical ones in science:

* **Conservation laws.** A closed system conserves mass, charge, total momentum; a symplectic
  integrator keeps the energy error bounded for all time instead of drifting.
* **Symmetries.** Rotating every particle should rotate the forces; translating should leave them
  unchanged; swapping two identical particles should swap their results.
* **Linearity and scaling.** A linear solver must satisfy $S(\alpha b_1 + b_2) \approx \alpha S(b_1) +
  S(b_2)$; a dimensionless result should not change when every input is converted to other units.
* **Known limits.** At zero coupling the interacting result should reduce to the free one; at
  high temperature, to the classical one.
* **Round trips.** An FFT followed by its inverse returns the input; a change of basis followed by
  its inverse does too.

Each of these is a **metamorphic relation**: a statement about how outputs must change when inputs
change, which you can test without knowing any output exactly.

One property deserves special care: when checking a linear solver, an eigen-solver or an
optimiser, test the **backward error**, not the forward error. The forward error $\|\hat x - x\|$
of a solution to $Ax = b$ can be large for an ill-conditioned matrix *even when the solver is
perfect*, because the problem itself amplifies rounding by up to $\kappa(A)$. The backward error, the
size of the **residual** $\|A\hat x - b\|$ relative to $\|A\|\,\|\hat x\|$, measures whether $\hat x$ is
the exact solution of a nearby problem. A stable solver always makes it a small multiple of
$\varepsilon$, whatever the conditioning. That is a property you can test on any matrix:

```python run
import numpy as np
from scipy.linalg import hilbert

rng = np.random.default_rng(0)
eps = np.finfo(float).eps

def backward_error(A, x, b):
    return np.linalg.norm(A @ x - b) / (np.linalg.norm(A) * np.linalg.norm(x) + np.linalg.norm(b))

for name, A in [("random 50x50", rng.normal(size=(50, 50))), ("Hilbert 12x12", hilbert(12))]:
    x_true = rng.normal(size=A.shape[0])
    b = A @ x_true
    x = np.linalg.solve(A, b)
    fwd = np.linalg.norm(x - x_true) / np.linalg.norm(x_true)
    print(f"{name:14} cond = {np.linalg.cond(A):8.1e}  forward error = {fwd:8.1e}  "
          f"backward error = {backward_error(A, x, b) / eps:5.2f} eps")

# A property-based test: on 200 random systems of random size and conditioning,
# the backward error must stay a small multiple of machine epsilon.
for trial in range(200):
    n = int(rng.integers(2, 40))
    U, _ = np.linalg.qr(rng.normal(size=(n, n)))
    V, _ = np.linalg.qr(rng.normal(size=(n, n)))
    s = np.logspace(0, -rng.uniform(0, 12), n)           # condition numbers up to 1e12
    A = U @ np.diag(s) @ V.T
    b = rng.normal(size=n)
    x = np.linalg.solve(A, b)
    assert backward_error(A, x, b) < 10 * n * eps, (trial, n)
print("200 random systems: backward error always below 10 n eps")
```

The Hilbert matrix's forward error is huge, and that is not a bug: no algorithm in double precision
can do better. A test that asserted `forward error < 1e-10` would "fail" on a perfect solver, and a
programmer under pressure would loosen the tolerance until it passed, after which it could no
longer catch anything. Testing the backward error keeps the tolerance tight and meaningful.

## Testing stochastic code

Monte Carlo simulations, samplers, randomised algorithms and stochastic optimisers give a different
answer for every seed. Two kinds of test apply, and you need both:

1. **Repeatability tests** fix the seed and check that the output is bit-for-bit the same as last
   time (or within a rounding tolerance). They catch unintended *changes*, not wrongness.
2. **Statistical tests** check that the output has the right *distribution*. They catch wrongness,
   but only with a probability, and they sometimes fail on correct code.

A statistical test compares a statistic with what the theory predicts and rejects when the
difference is too unlikely to be chance. The simplest is a test of the mean: if $N$ samples have true
mean $\mu$ and standard deviation $\sigma$, the sample mean has standard error $\sigma / \sqrt N$, and
the **z-score** $z = (\bar x - \mu) / (\sigma/\sqrt N)$ is approximately standard normal. Reject if
$|z| > z_\text{crit}$. For a discrete distribution, compare the counts $O_i$ in each category with the
expected counts $E_i = N p_i$ using **Pearson's chi-square statistic**
$\chi^2 = \sum_i (O_i - E_i)^2 / E_i$, which has a $\chi^2$ distribution with $k - 1$ degrees of freedom
for $k$ categories. For a continuous distribution, the **Kolmogorov–Smirnov test**
(`scipy.stats.kstest`) compares the empirical and theoretical cumulative distribution functions.

Two numbers control such a test:

* The **false-alarm rate** $\alpha$: the probability that correct code fails. With $\alpha = 0.05$,
  one run in twenty fails for nothing, and a suite of 40 such tests fails almost every time. Tests
  that fail at random are called **flaky**, and people learn to ignore them. Use a small $\alpha$
  (say $10^{-4}$, $|z| > 3.9$), fix the seed so a given version passes or fails consistently, and
  when you run many tests, divide $\alpha$ among them (the **Bonferroni correction**).
* The **power**: the probability of detecting a bug of a given size. A bias $\delta$ in a mean is
  detected reliably only when it is several standard errors, so you need roughly
  $N \gtrsim (4\sigma/\delta)^2$ samples. Small samples make weak tests.

:::example A biased weighted sampler
**Problem.** A simulation picks one of four reactions with probabilities proportional to their
rates $w = (0.2, 0.5, 0.9, 1.2)$. The code picks a reaction uniformly at random and accepts it with
probability $w_i$, retrying otherwise. Test it.

**Plan.** Draw $N$ reactions, count them, and run a chi-square test against $p_i = w_i / \sum w$,
for several $N$, comparing with a correct sampler.

**Solution.**

```python run
import numpy as np
from scipy import stats

w = np.array([0.2, 0.5, 0.9, 1.2])
p = w / w.sum()

def buggy(rng, n):
    out = []
    while len(out) < n:
        i = rng.integers(0, len(w))
        if rng.random() < w[i]:                    # BUG: w[3] = 1.2 > 1 is always accepted
            out.append(i)
    return np.array(out)

def correct(rng, n):
    return np.searchsorted(np.cumsum(p), rng.random(n), side="right")

rng = np.random.default_rng(7)
for sampler in (correct, buggy):
    for n in (200, 2000, 20000):
        counts = np.bincount(sampler(rng, n), minlength=len(w))
        chi2, pval = stats.chisquare(counts, n * p)
        verdict = "FAIL" if pval < 1e-4 else "pass"
        print(f"{sampler.__name__:8} N = {n:6}  counts = {counts}  chi2 = {chi2:7.2f}  p = {pval:.1e}  {verdict}")
```

1. Acceptance with probability $w_i$ is correct only if every $w_i \le 1$; the fastest reaction is
   accepted with probability 1 instead of 1.2, so it is under-sampled: about 38% instead of 43%.
2. With $N = 200$, and even with $N = 2000$, the bias is hidden by the sampling noise and the
   test passes: at these sizes it has almost no power.
3. With $N = 20\,000$, $\chi^2$ is enormous and the p-value is below $10^{-27}$: the bug is caught.
4. The correct sampler passes at every $N$.

**Check.** The power calculation agrees: the bias in the last probability is about $0.04$, the
standard deviation of a category's frequency is $\sqrt{p(1-p)/N} \approx 0.5/\sqrt N$, so four
standard errors need $N \approx (4 \times 0.5 / 0.04)^2 = 2500$. The fix is to accept with probability
$w_i / \max w$, which keeps the ratios correct.
:::

## Organising numerical tests

A practical test suite for research code has layers, like any other (se-270), adapted to numerics:

```python
# tests/test_poisson.py   (run with: pytest -q)
from pathlib import Path

import numpy as np
import pytest
from numpy.testing import assert_allclose

from poisson import solve_poisson, manufactured

DATA = Path(__file__).parent / "data"

RTOL_ROUNDING = 1e-12      # stable O(n) algorithm, n <= 1e3: a few n*eps

def test_linear_solution_is_exact():
    # u = 2 + 3x has u'' = 0; second-order differences reproduce it up to rounding
    x, u = solve_poisson(lambda x: 0 * x, 2.0, 5.0, n=50)
    assert_allclose(u, 2 + 3 * x, rtol=RTOL_ROUNDING)

@pytest.mark.parametrize("n", [10, 37, 100])
def test_symmetric_problem_gives_symmetric_solution(n):
    x, u = solve_poisson(lambda x: np.cos(np.pi * (x - 0.5)), 1.0, 1.0, n)
    assert_allclose(u, u[::-1], rtol=RTOL_ROUNDING)

@pytest.mark.slow
def test_observed_order_is_two():
    f, u_exact, ua, ub = manufactured("exp(x)*sin(3*x)")
    errors = []
    for n in (20, 40, 80, 160):
        x, u = solve_poisson(f, ua, ub, n)
        errors.append(np.max(np.abs(u - u_exact(x))))
    orders = np.log2(np.array(errors[:-1]) / np.array(errors[1:]))   # h halves (nearly)
    assert abs(orders[-1] - 2.0) < 0.05, orders

def test_regression_against_stored_result():
    stored = np.load(DATA / "poisson_n64_v0.3.npz")      # golden file, saved with provenance
    f, u_exact, ua, ub = manufactured("exp(x)*sin(3*x)")
    x, u = solve_poisson(f, ua, ub, 64)
    assert_allclose(u, stored["u"], rtol=1e-12)
```

* **Fast, exact-ish tests** (cases the method reproduces exactly, symmetries, small properties) run
  on every commit.
* **Convergence and statistical tests** are slower; mark them (here `@pytest.mark.slow`) and run
  them in continuous integration nightly or before a release.
* **Regression tests** compare with a stored "golden" result. Store it with its provenance record
  (lesson 1) and a tolerance justified by the environment differences you expect (lesson 2), and
  when it changes on purpose, update it in a separate, explained commit.
* **Validation** (comparing with experiment) is not a unit test, but its scripts belong in the
  repository and in the paper's workflow (lesson 5). Verification asks "did we solve the equations
  right?"; validation asks "did we solve the right equations?".

:::warning Common mistakes
1. **Tuning the tolerance until the test passes.** A tolerance needs a reason: rounding, conditioning,
   discretisation or sampling error. If the test fails, find out which, and whether the reason or the
   code is wrong.
2. **Using NumPy's default `atol=1e-8` on small quantities.** Every value below about $10^{-8}$ then
   compares equal to every other. Set `atol` from the scale of your data, often to `0`.
3. **Testing only the error at one resolution.** A wrong method can be accurate enough at one step
   size. Test the observed order.
4. **Manufacturing a solution the method reproduces exactly.** A low-degree polynomial is solved
   exactly by many methods, so the convergence test sees zero error and proves nothing. Use
   exponentials and trigonometric functions.
5. **Testing forward error on ill-conditioned problems.** It measures the problem, not the code. Test
   the residual or backward error.
6. **Statistical tests at $\alpha = 0.05$ with no fixed seed.** They fail one run in twenty and get
   ignored. Use a small $\alpha$, a fixed seed, enough samples for real power, and a correction when
   there are many tests.
:::

:::quiz Quick check
- q: "A function should return exactly zero, and returns `1e-17`. Which check accepts it while still rejecting `1e-6`?"
  options: ["`math.isclose(r, 0.0)`", "`math.isclose(r, 0.0, abs_tol=1e-12)`", "`math.isclose(r, 0.0, rel_tol=1e-3)`", "`r == 0.0`"]
  answer: B
  solution: |
    1. A relative tolerance multiplies the larger magnitude, here `1e-17`, so its allowance is tiny: A and C both reject `1e-17` (and C's rel_tol does not help near zero).
    2. An absolute tolerance does not shrink near zero: `abs_tol=1e-12` accepts `1e-17` and rejects `1e-6`: **B**.
    3. D demands exact equality, which rounding rarely gives.
- q: "Halving the step size reduces a method's error from `8.0e-4` to `1.0e-4`. What is the observed order?"
  options: ["1", "2", "3", "8"]
  answer: C
  solution: |
    1. $p = \log(e_1/e_2) / \log(h_1/h_2) = \log(8) / \log(2)$.
    2. $\log_2 8 = 3$: **C**.
    3. D confuses the error ratio with the order; A and B would mean ratios of 2 and 4.
- q: "A correct sampler is checked by 1000 independent statistical tests, each with false-alarm rate 0.01. About how many tests fail?"
  options: ["0", "About 1", "About 10", "About 100"]
  answer: C
  solution: |
    1. Each test fails on correct code with probability 0.01.
    2. The expected number of false alarms is $1000 \times 0.01 = 10$: **C**.
    3. This is why many tests need a smaller per-test $\alpha$, for example $0.01/1000$ by the Bonferroni correction, and why fixed seeds make suites predictable.
- q: "You test a linear solver on Hilbert matrices, which are very ill-conditioned. Which checks are sound tests of the solver? Select all that apply."
  type: multi
  options: ["The relative residual $\\|A\\hat x - b\\| / (\\|A\\|\\,\\|\\hat x\\|)$ is a small multiple of machine epsilon", "The forward error $\\|\\hat x - x\\| / \\|x\\|$ is below $10^{-12}$", "Solving with $2b$ gives (up to rounding) twice the solution for $b$", "The solver returns the same bits when run twice with the same input on the same machine"]
  answer: [A, C, D]
  solution: |
    1. A tests backward stability, which a good solver achieves whatever the conditioning.
    2. B is unsound: the problem amplifies rounding by up to the condition number (about $10^{16}$ for a 12 x 12 Hilbert matrix), so even a perfect solver fails it.
    3. C is a metamorphic (linearity) property; scaling by 2 is exact in binary floating point, so it holds tightly.
    4. D is a repeatability test: useful, though it shows consistency rather than correctness.
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] A symmetric comparison
Write `close(a, b, rtol=1e-9, atol=0.0)` that returns `True` when
$|a - b| \le \max(\text{rtol} \cdot \max(|a|, |b|),\ \text{atol})$. Two equal infinities are close;
anything compared with `nan` is not.

```python starter
import math

def close(a, b, rtol=1e-9, atol=0.0):
    # your code here
    pass
```

```python tests
import math
assert close(0.1 + 0.2, 0.3)
assert close(1.0, 1.0 + 1e-10) and not close(1.0, 1.0 + 1e-8)
assert close(1.0, 1.00001, rtol=1e-5) == close(1.00001, 1.0, rtol=1e-5), "must be symmetric"
assert not close(1e-17, 0.0) and close(1e-17, 0.0, atol=1e-12), "near zero needs atol"
assert close(math.inf, math.inf) and not close(math.inf, -math.inf) and not close(math.inf, 1e308)
assert not close(math.nan, math.nan) and not close(math.nan, 1.0)
```

:::solution
```python
import math

def close(a, b, rtol=1e-9, atol=0.0):
    if math.isnan(a) or math.isnan(b):
        return False
    if a == b:                                   # handles equal infinities exactly
        return True
    if math.isinf(a) or math.isinf(b):
        return False
    return abs(a - b) <= max(rtol * max(abs(a), abs(b)), atol)
```
Using $\max(|a|, |b|)$ makes the rule symmetric, unlike NumPy's, whose tolerance scales with the
second argument only. Infinities need care: `inf - inf` is `nan`, so equal infinities are accepted by
the `a == b` shortcut before any subtraction, and an infinity is never close to a finite number.
This is the same rule as `math.isclose`.
:::
:::

:::exercise [easy] Observed orders
Write `observed_orders(hs, errors)` that returns the list of observed orders between consecutive
pairs: $\log(e_i/e_{i+1}) / \log(h_i/h_{i+1})$.

```python starter
import math

def observed_orders(hs, errors):
    # your code here
    pass
```

```python tests
import math
p = observed_orders([0.1, 0.05, 0.025], [3e-3, 7.5e-4, 1.875e-4])
assert len(p) == 2 and all(abs(x - 2) < 1e-12 for x in p), p
p = observed_orders([0.3, 0.1], [2.7e-2, 1e-3])
assert abs(p[0] - 3) < 1e-12, "ratio 3 between step sizes, not only 2"
hs = [1 / 2**k for k in range(2, 7)]
assert all(abs(x - 4) < 1e-9 for x in observed_orders(hs, [5 * h**4 for h in hs]))
```

:::solution
```python
import math

def observed_orders(hs, errors):
    return [math.log(errors[i] / errors[i + 1]) / math.log(hs[i] / hs[i + 1])
            for i in range(len(hs) - 1)]
```
Dividing two errors $C h_1^p$ and $C h_2^p$ cancels the unknown constant $C$ and leaves
$(h_1/h_2)^p$; the logarithm extracts $p$. Dividing by $\log(h_1/h_2)$ rather than $\log 2$ makes it
work for any refinement ratio.
:::
:::

:::exercise [medium] Order without an exact answer
When the exact answer is unknown, use three solutions computed with step sizes $h$, $h/r$, $h/r^2$.
Write `richardson_order(u1, u2, u3, r=2)` returning
$p = \log\big(|u_1 - u_2| / |u_2 - u_3|\big) / \log r$, and use it in
`trapezoid_order(f, a, b, n)` that applies the composite trapezoid rule with $n$, $2n$ and $4n$
intervals and returns the estimated order.

```python starter
import math
import numpy as np

def richardson_order(u1, u2, u3, r=2):
    # your code here
    pass

def trapezoid_order(f, a, b, n):
    # your code here
    pass
```

```python tests
import math
import numpy as np
u = 1.234
assert abs(richardson_order(u + 0.4 * 0.1**3, u + 0.4 * 0.05**3, u + 0.4 * 0.025**3) - 3) < 1e-9
assert abs(richardson_order(u + 0.2**2, u + (0.2 / 3)**2, u + (0.2 / 9)**2, r=3) - 2) < 1e-9
p = trapezoid_order(np.exp, 0.0, 1.0, 16)
assert abs(p - 2) < 0.01, f"the trapezoid rule is second order, got {p}"
p = trapezoid_order(lambda x: np.sin(x) ** 2 + x, 0.0, 2.0, 20)
assert abs(p - 2) < 0.02, p
```

:::hint
`u1 - u2` is $C h^p (1 - r^{-p})$ and `u2 - u3` is $C (h/r)^p (1 - r^{-p})$; their ratio is $r^p$. For
the trapezoid rule, sample $n + 1$ equally spaced points and weight the two end points by one half.
:::

:::solution
```python
import math
import numpy as np

def richardson_order(u1, u2, u3, r=2):
    return math.log(abs(u1 - u2) / abs(u2 - u3)) / math.log(r)

def trapezoid_order(f, a, b, n):
    def trap(m):
        x = np.linspace(a, b, m + 1)
        y = f(x)
        return (b - a) / m * (y.sum() - 0.5 * (y[0] + y[-1]))
    return richardson_order(trap(n), trap(2 * n), trap(4 * n), r=2)
```
The differences between successive solutions shrink like the errors themselves, so their ratio
estimates $r^p$ without the exact answer. This is how codes are verified on real problems: refine
three times, estimate $p$, and compare with the theory. A large disagreement means a bug, a
non-smooth solution, or resolutions outside the asymptotic range. The same three values also give
the Richardson-extrapolated estimate $u_3 + (u_3 - u_2)/(r^p - 1)$, an improved answer with an error
bar.
:::
:::

:::exercise [medium] A z-test for a Monte Carlo mean
Write `mean_test(samples, mu, sigma=None, z_crit=4.0)` returning `(passed, z)`, where
$z = (\bar x - \mu) / (\sigma / \sqrt N)$. If `sigma` is `None`, use the sample standard deviation
(with $N - 1$). The test passes when $|z| \le z_\text{crit}$.

```python starter
import numpy as np

def mean_test(samples, mu, sigma=None, z_crit=4.0):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(123)
x = rng.exponential(2.0, 50_000)                 # true mean 2, sd 2
ok, z = mean_test(x, 2.0, sigma=2.0)
assert ok and abs(z) < 4, z
ok2, z2 = mean_test(x, 2.0)
assert ok2 and abs(z2 - z) < 0.1, "sample sd should give nearly the same z"
bad = rng.exponential(2.06, 50_000)              # a 3% bias
ok3, z3 = mean_test(bad, 2.0, sigma=2.0)
assert not ok3 and z3 > 4, f"a 3% bias with N=50000 should be caught, z = {z3}"
ok4, z4 = mean_test(np.array([1.0, 3.0]), 2.0, sigma=1.0)
assert ok4 and z4 == 0.0
```

:::solution
```python
import numpy as np

def mean_test(samples, mu, sigma=None, z_crit=4.0):
    x = np.asarray(samples, dtype=float)
    n = x.size
    s = x.std(ddof=1) if sigma is None else sigma
    z = (x.mean() - mu) / (s / np.sqrt(n))
    return bool(abs(z) <= z_crit), float(z)
```
With $z_\text{crit} = 4$ a correct sampler fails only about once in 16 000 runs, so the test is not
flaky. Its power comes from $N$: the bias of $0.06$ is $0.06 / (2/\sqrt{50\,000}) \approx 6.7$ standard
errors, so it is caught; with $N = 1000$ it would be under one standard error and slip through.
Knowing $\sigma$ from theory is better than estimating it, because a bug can change the spread too.
:::
:::

:::exercise [hard] A chi-square check for a discrete sampler
Write `chi_square_check(counts, probs, alpha=1e-4)` returning `(statistic, p_value, passed)`.
Compute Pearson's statistic against the expected counts $N p_i$ ($N$ = total count) and the p-value
from a $\chi^2$ distribution with $k - 1$ degrees of freedom (`scipy.stats.chi2.sf`). `passed` is
`p_value >= alpha`. Raise `ValueError` if `counts` and `probs` differ in length, if the probabilities
do not sum to 1 within `1e-9`, or if any expected count is below 5 (the approximation is then
unreliable).

```python starter
import numpy as np
from scipy import stats

def chi_square_check(counts, probs, alpha=1e-4):
    # your code here
    pass
```

```python tests
import numpy as np
w = np.array([0.2, 0.5, 0.9, 1.2]); p = w / w.sum()
rng = np.random.default_rng(2024)
good = np.bincount(np.searchsorted(np.cumsum(p), rng.random(20_000), side="right"), minlength=4)
s, pv, ok = chi_square_check(good, p)
assert ok, f"a correct sampler should pass (p = {pv})"
q = np.minimum(w, 1.0) / np.minimum(w, 1.0).sum()     # the buggy sampler's true distribution
bad = np.bincount(np.searchsorted(np.cumsum(q), rng.random(20_000), side="right"), minlength=4)
s, pv, ok = chi_square_check(bad, p)
assert not ok and s > 50, f"the bias should be detected (chi2 = {s})"
s, pv, ok = chi_square_check([30, 70], [0.3, 0.7])
assert s == 0.0 and pv == 1.0 and ok
for args in ([[1, 2, 3], [0.5, 0.5]], [[50, 50], [0.6, 0.6]], [[3, 97], [0.02, 0.98]]):
    try:
        chi_square_check(*args)
        assert False, f"should raise ValueError for {args}"
    except ValueError:
        pass
```

:::hint
Convert both arguments to float arrays first. The statistic is one line with NumPy; the degrees of
freedom are the number of categories minus one, because the counts are constrained to sum to $N$.
:::

:::solution
```python
import numpy as np
from scipy import stats

def chi_square_check(counts, probs, alpha=1e-4):
    counts = np.asarray(counts, dtype=float)
    probs = np.asarray(probs, dtype=float)
    if counts.shape != probs.shape:
        raise ValueError("counts and probs must have the same length")
    if abs(probs.sum() - 1.0) > 1e-9:
        raise ValueError("probabilities must sum to 1")
    expected = counts.sum() * probs
    if np.any(expected < 5):
        raise ValueError("expected counts below 5: merge categories or draw more samples")
    statistic = float(np.sum((counts - expected) ** 2 / expected))
    p_value = float(stats.chi2.sf(statistic, df=len(counts) - 1))
    return statistic, p_value, p_value >= alpha
```
The validation is part of the test's correctness: a chi-square p-value computed from tiny expected
counts is wrong, and a probability vector that does not sum to one makes every sampler "fail". The
survival function `chi2.sf` gives the probability of a statistic at least this large under the null
hypothesis; with $\alpha = 10^{-4}$ and a fixed seed, a correct sampler fails essentially never,
while the biased one is rejected by a huge margin at $N = 20\,000$.
:::
:::

:::exercise [hard] Manufactured solutions, automated
Write `mms_orders(solver, u_expr, ns)`. `u_expr` is a SymPy expression in the symbol `x`;
`solver(f, ua, ub, n)` solves $-u'' = f$ on $[0, 1]$ with $u(0) = $ `ua`, $u(1) = $ `ub` on $n$ interior
points (spacing $h = 1/(n+1)$) and returns `(x, u)` arrays including the end points. Manufacture
$f = -u''$, run the solver for each $n$, measure the maximum error against `u_expr`, and return the
list of observed orders between consecutive resolutions.

```python starter
import math
import numpy as np
import sympy as sp

def mms_orders(solver, u_expr, ns):
    # your code here
    pass
```

```python tests
import numpy as np
import sympy as sp

def good_solver(f, ua, ub, n):
    h = 1.0 / (n + 1); x = np.linspace(0, 1, n + 2)
    A = (2 * np.eye(n) - np.eye(n, k=1) - np.eye(n, k=-1)) / h**2
    b = f(x[1:-1]); b[0] += ua / h**2; b[-1] += ub / h**2
    u = np.empty(n + 2); u[0], u[-1] = ua, ub; u[1:-1] = np.linalg.solve(A, b)
    return x, u

def shifted_solver(f, ua, ub, n):       # BUG: source sampled half a cell off
    h = 1.0 / (n + 1); x = np.linspace(0, 1, n + 2)
    A = (2 * np.eye(n) - np.eye(n, k=1) - np.eye(n, k=-1)) / h**2
    b = f(x[1:-1] + h / 2); b[0] += ua / h**2; b[-1] += ub / h**2
    u = np.empty(n + 2); u[0], u[-1] = ua, ub; u[1:-1] = np.linalg.solve(A, b)
    return x, u

X = sp.Symbol("x")
ns = [10, 20, 40, 80]
p = mms_orders(good_solver, sp.exp(X) * sp.sin(3 * X), ns)
assert len(p) == 3 and abs(p[-1] - 2) < 0.05, f"good solver should be second order: {p}"
q = mms_orders(shifted_solver, sp.exp(X) * sp.sin(3 * X), ns)
assert abs(q[-1] - 1) < 0.05, f"the shifted source makes it first order: {q}"
r = mms_orders(good_solver, sp.cos(2 * X) + X, [15, 30, 60])
assert abs(r[-1] - 2) < 0.05, r
```

:::hint
`sp.diff(u_expr, x, 2)` gives $u''$, and `sp.lambdify(x, expr, "numpy")` turns an expression into a
function that works on arrays. Boundary values come from `float(u_expr.subs(x, 0))`. Compute
$h = 1/(n+1)$ for each $n$ and reuse the observed-order formula.
:::

:::solution
```python
import math
import numpy as np
import sympy as sp

def mms_orders(solver, u_expr, ns):
    x_sym = sp.Symbol("x")
    f = sp.lambdify(x_sym, -sp.diff(u_expr, x_sym, 2), "numpy")
    u = sp.lambdify(x_sym, u_expr, "numpy")
    ua, ub = float(u_expr.subs(x_sym, 0)), float(u_expr.subs(x_sym, 1))
    hs, errs = [], []
    for n in ns:
        x, uh = solver(f, ua, ub, n)
        hs.append(1.0 / (n + 1))
        errs.append(float(np.max(np.abs(uh - u(x)))))
    return [math.log(errs[i] / errs[i + 1]) / math.log(hs[i] / hs[i + 1])
            for i in range(len(ns) - 1)]
```
SymPy does the differentiation, so the manufactured source cannot contain a hand-made slip, which
matters: a wrong source term would make a correct solver look broken. The shifted-source bug is a
realistic one (a staggered-grid index confused with a node index). Its error at $n = 80$ is still
only a couple of per cent, which a threshold test might accept; the order of 1 instead of 2 gives it
away. Wrapping this function in a test that asserts the theoretical order is the single most
valuable test a PDE code can have.
:::
:::

:::summary
- Compare floats with a **relative tolerance** plus an **absolute tolerance** for values near zero;
  know that NumPy's rule is asymmetric and its default `atol=1e-8` hides small quantities.
- Choose tolerances from **error analysis** (rounding, conditioning, discretisation, sampling) and
  write the reason next to the number.
- **Manufactured solutions** give exact answers for any equation: choose $u$, compute the source
  term symbolically, and check the solver reproduces $u$.
- The **observed order of accuracy** $\log(e_1/e_2)/\log(h_1/h_2)$ catches bugs that error
  thresholds miss; Richardson's three-solution trick estimates it without an exact answer.
- Test **invariants**, symmetries, linearity and known limits on random inputs, and test linear
  algebra by its **backward error**, not its forward error.
- Stochastic code needs **repeatability** tests (fixed seeds) and **statistical** tests (z-tests,
  chi-square, Kolmogorov–Smirnov) with a small false-alarm rate, enough samples for **power**, and
  corrections for many tests.
- Layer the suite: fast exact tests on every commit, convergence and statistical tests nightly,
  regression tests against golden results stored with their provenance.
:::
