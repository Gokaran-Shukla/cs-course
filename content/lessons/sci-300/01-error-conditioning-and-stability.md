---
title: "Error, conditioning and stability"
minutes: 90
objectives:
  - "Distinguish forward error from backward error, and use the residual as a backward error"
  - "Compute the condition number of a function and of a linear system, and predict how many digits a computation can lose"
  - "Tell an ill-conditioned problem from an unstable algorithm, and fix the algorithm when it is the culprit"
  - "Measure the order of convergence of a method from a convergence plot, with or without the exact answer"
---

In 1963 the numerical analyst James Wilkinson took the polynomial whose roots are the integers
1 to 20, $p(x) = (x-1)(x-2)\cdots(x-20)$, multiplied it out, and changed a single coefficient,
the $-210$ in front of $x^{19}$, by $2^{-23} \approx 10^{-7}$. That is a change in the eighth
significant digit of one number. Ten of the twenty roots became complex, some with imaginary
parts near 3. Run it yourself:

```python run
import numpy as np

c = np.poly(np.arange(1, 21))        # coefficients of (x-1)(x-2)...(x-20)
c_pert = c.copy()
c_pert[1] -= 2.0**-23                 # -210 becomes -210.0000001192...
roots = np.sort_complex(np.roots(c_pert))
print("coefficient of x^19:", c[1])
print(np.round(roots, 3))
```

Nothing went wrong with the computer here: the *problem* "find the roots from the
coefficients" is violently sensitive to its input. Other times the problem is perfectly
tame and the *algorithm* ruins it. Every result in this module, from a root to an orbit, comes
with the same two questions: how sensitive is the problem, and how much does my method add? This
lesson gives you the vocabulary and the tools to answer both, building on the floating-point
facts of sci-200 (machine epsilon $\varepsilon \approx 2.2 \times 10^{-16}$, cancellation, the
truncation-versus-rounding trade-off).

## Forward error and backward error

Think of a numerical task as evaluating a function: a **problem** $f$ maps input data $x$ to an
answer $y = f(x)$. An **algorithm** produces a computed answer $\hat y$ instead. There are two
natural ways to say how wrong $\hat y$ is.

The **forward error** is the difference in the answer: $|\hat y - y|$, or relative to the size of
the answer, $|\hat y - y| / |y|$. This is what you usually care about, but you usually cannot
compute it, because you do not know $y$.

The **backward error** asks a different question: for which input *would* $\hat y$ be the exact
answer? It is the smallest $|\delta x|$ such that $f(x + \delta x) = \hat y$, often measured
relative to $|x|$. If the backward error is about $\varepsilon$, the algorithm has given you the
exact answer to a problem that differs from yours by less than the rounding of the input itself.
You cannot ask for more than that.

```text
   input space                  answer space
        x  ---------- f ---------->  y = f(x)
        |  \                        |
 backward  \  algorithm            | forward error
   error    \                      |
        |    -------------------->  ŷ
     x + δx  ------- f ---------->  ŷ = f(x + δx)
```

The backward error is often easy to compute even when the forward error is not. For a square
root, $\hat y = 1.4142$ approximates $\sqrt 2$; it is exactly $\sqrt{1.99996164}$, so its relative
backward error is $|1.4142^2 - 2|/2 \approx 1.9 \times 10^{-5}$. For a linear system $Ax = b$, a
computed $\hat x$ satisfies exactly $A\hat x = b - r$, where $r = b - A\hat x$ is the
**residual**. So the residual is a backward error: it says by how much you would have to change
$b$ to make $\hat x$ exact.

```python run
import numpy as np

y_hat = 1.4142
print("forward relative error :", abs(y_hat - np.sqrt(2)) / np.sqrt(2))
print("backward relative error:", abs(y_hat**2 - 2) / 2)
```

Notice that the backward error is almost exactly twice the forward error. That factor is not a
coincidence; it is the subject of the next section.

## The condition number of a problem

The **condition number** of a problem measures how much a small relative change in the input
can change the answer:

$$
\kappa(x) = \lim_{\delta \to 0}\, \sup_{|\delta x| \le \delta}
\frac{|f(x+\delta x) - f(x)| \,/\, |f(x)|}{|\delta x| \,/\, |x|}.
$$

For a differentiable function of one variable this is simply

$$ \kappa(x) = \left| \frac{x\, f'(x)}{f(x)} \right|. $$

A problem with a small condition number is **well conditioned**; one with a large condition number
is **ill conditioned**. Condition is a property of the problem alone, not of any algorithm. The
fundamental rule of thumb ties everything together:

$$ \boxed{\ \text{relative forward error} \;\lesssim\; \kappa \times \text{relative backward error}\ } $$

Since even a perfect algorithm has backward error of about $\varepsilon$ (the input must be
rounded to a float), you should expect to lose about $\log_{10}\kappa$ significant digits out of
16. For the square root, $\kappa = |x \cdot \tfrac{1}{2\sqrt x} / \sqrt x| = \tfrac12$, which
explains the factor of 2 above.

| Problem | $\kappa(x)$ | Ill conditioned when |
|---|---|---|
| $f(x) = \sqrt x$ | $1/2$ | never |
| $f(x) = e^x$ | $\lvert x \rvert$ | $\lvert x \rvert$ is huge |
| $f(x) = \ln x$ | $1 / \lvert\ln x\rvert$ | $x \approx 1$ |
| $f(x) = x - a$ | $\lvert x/(x-a) \rvert$ | $x \approx a$ (cancellation) |
| $f(x) = \sin x$ | $\lvert x \cot x \rvert$ | $x$ near a nonzero multiple of $\pi$ |

The fourth row is catastrophic cancellation from sci-200 seen in a new light: subtraction itself
is a perfectly accurate operation, but the problem "subtract $a$ from a number near $a$" is ill
conditioned, so any error already in $x$ is magnified.

```python run
import numpy as np

def kappa(f, df, x):
    return abs(x * df(x) / f(x))

print("sqrt at 7       :", kappa(np.sqrt, lambda x: 0.5 / np.sqrt(x), 7.0))
print("exp at 300      :", kappa(np.exp, np.exp, 300.0))
print("log at 1.000001 :", kappa(np.log, lambda x: 1 / x, 1.000001))
print("sin at 3.14159  :", kappa(np.sin, np.cos, 3.14159))
```

`log` near 1 has $\kappa \approx 10^6$: if $x$ is known to 16 digits, $\ln x$ is known to only
about 10. Again the cure is not a better logarithm but a better *formulation*: if you really
know $u = x - 1$ accurately, compute `np.log1p(u)`, a well-conditioned problem in $u$.

## Conditioning of linear systems

For $Ax = b$ the input is the matrix and the right-hand side, the answer is a vector, and sizes
are measured with norms. Perturbing $b$ by $\delta b$ changes the solution by
$\delta x = A^{-1}\delta b$, and a short calculation gives

$$
\frac{\lVert \delta x \rVert}{\lVert x \rVert} \;\le\; \kappa(A)\,\frac{\lVert \delta b\rVert}{\lVert b \rVert},
\qquad \kappa(A) = \lVert A \rVert\,\lVert A^{-1} \rVert .
$$

In the 2-norm $\kappa(A) = \sigma_{\max}/\sigma_{\min}$, the ratio of the largest to the smallest
**singular value**: how much $A$ stretches its most-stretched direction compared with its most-squashed
one. `np.linalg.cond(A)` computes it. A singular matrix has $\kappa = \infty$; a matrix with
$\kappa = 10^{12}$ is "numerically almost singular", and you should trust only about 4 digits of
the solution.

The classic ill-conditioned family is the **Hilbert matrix** $H_{ij} = 1/(i + j - 1)$, which
appears when you fit a polynomial by least squares on $[0, 1]$ in the monomial basis. Solve
$Hx = b$ with a known answer $x = (1, \dots, 1)$:

```python run
import numpy as np
from scipy.linalg import hilbert

print(" n     cond(H)     rel. error   rel. residual")
for n in [4, 6, 8, 10, 12, 14]:
    H = hilbert(n)
    x_true = np.ones(n)
    b = H @ x_true
    x = np.linalg.solve(H, b)
    err = np.linalg.norm(x - x_true) / np.linalg.norm(x_true)
    res = np.linalg.norm(b - H @ x) / np.linalg.norm(b)
    print(f"{n:2d}  {np.linalg.cond(H):10.1e}  {err:10.1e}  {res:10.1e}")
```

Read the table carefully, because it contains the most important idea of the lesson. The
**residual** is always about $10^{-16}$: `np.linalg.solve` is a backward-stable algorithm (lesson 6
explains why), so it always solves a nearby problem. The **error** grows with $\kappa$, roughly as
$\kappa\varepsilon$: at $n = 12$ only about one digit is right, and at $n = 14$ none are. A small
residual tells you the algorithm did its job. It does **not** tell you the answer is accurate.
Only the condition number does that.

## Stable and unstable algorithms

An algorithm is **backward stable** if, for every input, its computed answer is the exact
answer for an input perturbed by a relative amount of order $\varepsilon$. Combine that with
the rule of thumb and you get the best possible guarantee:

$$ \text{forward error} \lesssim \kappa\,\varepsilon. $$

An **unstable** algorithm can lose far more digits than the condition number allows. Here is a
well-conditioned problem, $e^{-20}$ ($\kappa = 20$, so we may lose about one digit), computed by
a perfectly correct formula, the Taylor series $e^{x} = \sum_k x^k/k!$:

```python run
import numpy as np

def exp_series(x):
    total, term, k = 0.0, 1.0, 0
    while k < 5 or abs(term) > 1e-17 * abs(total):
        total += term
        k += 1
        term *= x / k
    return total

print("series at x = -20 :", exp_series(-20.0))
print("1 / series at +20 :", 1.0 / exp_series(20.0))
print("np.exp(-20)       :", np.exp(-20.0))
```

The direct series is wrong in the first digit. Its terms alternate in sign and reach
$20^{20}/20! \approx 4.3 \times 10^{7}$ before shrinking, so the true answer $2 \times 10^{-9}$ is
the tiny remainder of huge cancelling terms, each carrying a rounding error of about
$4 \times 10^{7} \times 10^{-16} \approx 10^{-8}$. Summing the series at $+20$, where all terms are
positive and nothing cancels, then taking the reciprocal, is stable and accurate to full precision.
Same mathematics, different algorithm.

Unstable algorithms often hide in **recurrences**, where each step multiplies the previous error.
If a recurrence has two families of solutions, one growing and one decaying, and you want the
decaying one, any rounding error excites the growing one, which soon swamps everything.

:::example Bessel functions and Miller's backward recurrence
**Problem.** The Bessel functions $J_n(x)$ describe the vibration modes of a drumhead and the
diffraction pattern of a circular telescope aperture. They satisfy the three-term recurrence

$$ J_{n+1}(x) = \frac{2n}{x} J_n(x) - J_{n-1}(x). $$

Starting from accurate values of $J_0(1)$ and $J_1(1)$, compute $J_n(1)$ for $n$ up to 20 by
running the recurrence upwards. Explain what happens and fix it.

**Plan.** The recurrence has a second solution, $Y_n(x)$, which *grows* with $n$ like $(2n/x)^n$
while $J_n$ *decays*. Running upwards amplifies any error in the $Y_n$ direction. Running the same
recurrence **downwards**, $J_{n-1} = \frac{2n}{x}J_n - J_{n+1}$, reverses the roles: the wanted
$J_n$ now grows as $n$ decreases and swamps the unwanted part. This is **Miller's algorithm**:
start far above the range you need with arbitrary values ($J_{N+1} = 0$, $J_N = 10^{-30}$), recur
down, then fix the unknown overall scale with the identity $J_0(x) + 2\sum_{k\ge1} J_{2k}(x) = 1$.

**Solution.**

1. Upward recurrence from the exact $J_0$ and $J_1$.
2. Downward recurrence from $N = 40$, then normalise.
3. Compare both with `scipy.special.jv`.

```python run
import numpy as np
from scipy.special import jv

x, nmax = 1.0, 20
up = [jv(0, x), jv(1, x)]
for n in range(1, nmax):
    up.append(2 * n / x * up[n] - up[n - 1])

N = 40
down = np.zeros(N + 2)
down[N] = 1e-30                       # arbitrary small seed; down[N+1] = 0
for n in range(N, 0, -1):
    down[n - 1] = 2 * n / x * down[n] - down[n + 1]
down /= down[0] + 2 * down[2::2].sum()   # normalisation identity

print(" n   upward rel. err   Miller rel. err")
for n in range(0, nmax + 1, 4):
    exact = jv(n, x)
    print(f"{n:2d}   {abs(up[n] - exact) / exact:12.1e}   {abs(down[n] - exact) / exact:12.1e}")
```

**Check.** The upward recurrence loses about one digit per step once $n > x$: by $n = 8$ only
4 digits are right, at $n = 12$ the "answer" is a million times too large, and at $n = 20$ it is
$10^{30}$ times too large. The backward recurrence is accurate to about $10^{-15}$ for every $n$.
The *problem* (evaluating $J_{20}(1)$) is well conditioned; the upward *algorithm* is unstable.
Library routines for special functions use exactly such tricks.
:::

## Measuring the order of convergence

Most numerical methods have a step size $h$ (a grid spacing, a time step, a panel width) and a
**truncation error** that shrinks like a power of it:

$$ E(h) \approx C h^{p}. $$

The exponent $p$ is the method's **order of convergence**. Halving $h$ divides the error by $2^p$:
by 2 for a first-order method, by 16 for a fourth-order one. Taking logarithms,
$\log E = \log C + p \log h$, a straight line of slope $p$ on a log-log plot (sci-200, lesson 5).
Plotting error against $h$ on log-log axes, a **convergence plot**, is the single most useful
check that a numerical code is correct: if you implemented a fourth-order method and the slope is
1, there is a bug.

From two step sizes the **observed order** is

$$ p \approx \frac{\log\bigl(E(h_1)/E(h_2)\bigr)}{\log(h_1/h_2)}. $$

When the exact answer is unknown, which is the usual case, compute the result $F$ at three steps
$h$, $h/2$, $h/4$. The differences $F(h) - F(h/2)$ and $F(h/2) - F(h/4)$ are themselves
proportional to $h^p$ and $(h/2)^p$, so

$$ p \approx \log_2 \frac{F(h) - F(h/2)}{F(h/2) - F(h/4)} . $$

:::example The speed of a falling skydiver
**Problem.** With quadratic air drag, a skydiver dropped from rest falls a distance
$y(t) = \dfrac{v_t^2}{g} \ln\cosh\!\left(\dfrac{g t}{v_t}\right)$, where $v_t$ is the terminal
speed. Estimate the speed at $t = 5$ s from position data alone, with a forward difference
$\bigl(y(t+h) - y(t)\bigr)/h$ and a central difference $\bigl(y(t+h) - y(t-h)\bigr)/2h$. Measure
the order of each method, first with the exact speed $v_t \tanh(gt/v_t)$, then without it.

**Plan.** Evaluate both formulas on a geometric sequence of $h$, plot the errors on log-log axes,
fit the slopes, and apply the three-step formula.

**Solution.**

1. Use $g = 9.81$ m/s² and $v_t = 55$ m/s.
2. Errors for $h = 10^{-1}, 10^{-1.25}, \dots, 10^{-4}$; fit a straight line to $\log E$ against
   $\log h$ with `np.polyfit`.
3. Three-step estimate with $h = 0.1, 0.05, 0.025$.

```python run
import numpy as np
import matplotlib.pyplot as plt

g, vt, t = 9.81, 55.0, 5.0
y = lambda t: vt**2 / g * np.log(np.cosh(g * t / vt))
v_exact = vt * np.tanh(g * t / vt)

h = np.logspace(-1, -4, 13)
fwd = (y(t + h) - y(t)) / h
cen = (y(t + h) - y(t - h)) / (2 * h)
e_fwd, e_cen = abs(fwd - v_exact), abs(cen - v_exact)
print(f"exact speed {v_exact:.10f} m/s")
print("fitted order, forward:", np.polyfit(np.log(h), np.log(e_fwd), 1)[0].round(3))
print("fitted order, central:", np.polyfit(np.log(h), np.log(e_cen), 1)[0].round(3))

F = lambda h: (y(t + h) - y(t - h)) / (2 * h)      # pretend we do not know v_exact
p = np.log2((F(0.1) - F(0.05)) / (F(0.05) - F(0.025)))
print("order from three steps, no exact answer:", round(p, 3))

fig, ax = plt.subplots(figsize=(5.5, 4))
ax.loglog(h, e_fwd, "o-", label="forward difference")
ax.loglog(h, e_cen, "s-", label="central difference")
ax.loglog(h, 0.5 * h, "k:", label="slope 1")
ax.loglog(h, 0.05 * h**2, "k--", label="slope 2")
ax.set_xlabel("step $h$ (s)")
ax.set_ylabel("error in speed (m/s)")
ax.legend()
fig.tight_layout()
plt.show()
```

**Check.** The fitted slopes are close to 1 and 2, the known orders of the two formulas, and the
three-step estimate gives $p \approx 2$ without using the exact answer at all. The speed is about
39.2 m/s, about 70% of terminal speed after 5 s, which is physically sensible. At these
step sizes the errors are far above $\varepsilon$, so we are in the truncation-dominated part of
the U-shaped curve from sci-200; go much below $h = 10^{-5}$ and rounding would bend the lines up.
:::

Once you know $p$ you can also *remove* the leading error. If $F(h) = F^* + Ch^p + \dots$, then
$\bigl(2^pF(h/2) - F(h)\bigr)/(2^p - 1)$ cancels the $Ch^p$ term. This is **Richardson
extrapolation**, which you met in math-223 and will use again for integrals in lesson 4.

:::warning Common mistakes
1. **Trusting a small residual.** A residual of $10^{-16}$ means the algorithm was backward stable,
   not that the answer is right. Multiply by the condition number to bound the error.
2. **Blaming the algorithm for an ill-conditioned problem.** No algorithm can beat
   $\kappa\varepsilon$. If $\kappa$ is huge, reformulate the problem (a better basis, `log1p`,
   orthogonal polynomials) instead of searching for a cleverer solver.
3. **Blaming the problem for an unstable algorithm.** If the error is far above $\kappa\varepsilon$,
   the method is the culprit: look for cancellation of large terms or a recurrence running in
   the growing direction.
4. **Computing `np.linalg.inv(A) @ b`.** It is slower and less accurate than `np.linalg.solve(A, b)`
   (lesson 6). And never test `np.linalg.det(A) == 0` for singularity: use `np.linalg.cond`.
5. **Measuring order in the rounding regime.** Fit slopes only where the error is well above
   $\varepsilon$ times the size of the answer; otherwise you measure noise.
6. **Reading the order off one pair of steps far from the asymptotic regime.** Use several steps
   and check that the slope has settled.
:::

:::quiz Quick check
- q: "A solver returns $\\hat x$ for $Ax = b$ with relative residual $10^{-16}$, and `np.linalg.cond(A)` is $10^{10}$. About how many correct significant digits should you expect in $\\hat x$?"
  options: ["16", "10", "6", "0"]
  answer: C
  solution: |
    1. The residual is a backward error: about $10^{-16}$.
    2. Forward error $\lesssim \kappa \times$ backward error $= 10^{10} \times 10^{-16} = 10^{-6}$.
    3. A relative error of $10^{-6}$ means about **6** correct digits.
    4. 16 ignores the conditioning; 10 confuses $\log_{10}\kappa$ (digits lost) with digits kept; 0 would need $\kappa \approx 10^{16}$.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "The condition number is a property of the problem, not of the algorithm."
    - "A backward-stable algorithm always gives a small forward error."
    - "Summing the Taylor series of $e^{x}$ at $x = -20$ is unstable even though $e^{-20}$ is well conditioned."
    - "Evaluating $\\ln x$ for $x$ very close to 1 is an ill-conditioned problem."
  answer: [A, C, D]
  solution: |
    1. A is the definition: $\kappa$ measures the sensitivity of $f$ itself.
    2. B is false: a backward-stable algorithm gives forward error about $\kappa\varepsilon$, which is large if $\kappa$ is large (the Hilbert matrix).
    3. C is true: $\kappa(e^x) = |x| = 20$, but the series cancels terms of size $4 \times 10^7$.
    4. D is true: $\kappa = 1/|\ln x| \to \infty$ as $x \to 1$.
- q: "A method's error drops from $3.2 \\times 10^{-4}$ to $2.0 \\times 10^{-5}$ when the step is halved. What is its observed order?"
  options: ["1", "2", "4", "16"]
  answer: C
  solution: |
    1. The ratio of errors is $3.2 \times 10^{-4} / 2.0 \times 10^{-5} = 16$.
    2. Halving $h$ divides the error by $2^p$, so $2^p = 16$ and $p = $ **4**.
    3. 16 is the ratio itself, not the order; 1 and 2 would give ratios 2 and 4.
- q: "Why is the upward Bessel recurrence unstable for $n > x$?"
  options:
    - "Because the recurrence formula is wrong for large $n$"
    - "Because a second, growing solution $Y_n$ of the same recurrence is excited by rounding errors and swamps the decaying $J_n$"
    - "Because $J_n(x)$ is an ill-conditioned function of $x$"
    - "Because floats cannot represent numbers smaller than $10^{-16}$"
  answer: B
  solution: |
    1. The recurrence is exact for both $J_n$ and $Y_n$, so A is wrong.
    2. Each rounding error adds a little of the growing solution, which then grows like $(2n/x)^n$ while $J_n$ decays: **B**.
    3. C is wrong: Miller's algorithm computes the same values accurately, so the problem is fine.
    4. D is wrong: floats go down to about $10^{-308}$; $\varepsilon$ is a *relative* spacing.
:::

## Exercises

:::exercise [easy] The condition number of a function
Write `cond(f, df, x)` that returns the relative condition number $|x f'(x) / f(x)|$ of
evaluating `f` at `x`, given its derivative `df`.

```python starter
import numpy as np

def cond(f, df, x):
    # your code here
    pass
```

```python tests
import numpy as np
assert np.isclose(cond(np.sqrt, lambda x: 0.5 / np.sqrt(x), 9.0), 0.5), "sqrt has kappa = 1/2"
assert np.isclose(cond(np.exp, np.exp, -30.0), 30.0), "exp has kappa = |x|"
k = cond(np.log, lambda x: 1 / x, 1 + 1e-6)
assert 0.99e6 < k < 1.01e6, f"log near 1 should have kappa about 1e6, got {k}"
assert np.isclose(cond(lambda x: x**3, lambda x: 3 * x**2, 2.0), 3.0), "x^n has kappa = n"
```

:::solution
```python
import numpy as np

def cond(f, df, x):
    return abs(x * df(x) / f(x))
```
This is the formula $\kappa = |x f'/f|$: the ratio of the relative change in $f$ to the relative
change in $x$. For a power $x^n$ the answer is always $n$, so cubing triples relative errors;
for `log` near 1 it is $1/|\ln x| \approx 10^6$, so six digits are lost before any algorithm
gets involved.
:::
:::

:::exercise [easy] Two errors of a square root
A calculator returns `y` as the square root of `x`. Write `errors(y, x)` returning the tuple
`(forward, backward)` of relative errors: forward $|y - \sqrt x|/\sqrt x$ and backward
$|y^2 - x|/|x|$ (because $y$ is the exact root of $y^2$).

```python starter
import numpy as np

def errors(y, x):
    # your code here
    pass
```

```python tests
import numpy as np
f, b = errors(1.4142, 2.0)
assert np.isclose(f, 9.5e-6, rtol=0.02), f"forward error should be about 9.5e-6, got {f}"
assert np.isclose(b, 1.9e-5, rtol=0.02), f"backward error should be about 1.9e-5, got {b}"
f, b = errors(3.0, 9.0)
assert f == 0 and b == 0, "an exact root has no error"
f, b = errors(10.01, 100.0)
assert np.isclose(b / f, 2.0, rtol=1e-2), "backward error is about twice the forward error, since kappa = 1/2"
```

:::solution
```python
import numpy as np

def errors(y, x):
    forward = abs(y - np.sqrt(x)) / np.sqrt(x)
    backward = abs(y * y - x) / abs(x)
    return forward, backward
```
Since $\kappa(\sqrt{\cdot}) = 1/2$, the rule "forward $\approx \kappa \times$ backward" predicts
that the backward error is twice the forward error, and that is what you see. The backward
error needed no knowledge of the true $\sqrt x$: that is why it is so useful in practice.
:::
:::

:::exercise [medium] Order from a convergence study
Write `observed_order(h, err)` that takes arrays of step sizes and the corresponding errors and
returns the least-squares slope of $\log(\text{err})$ against $\log h$.

```python starter
import numpy as np

def observed_order(h, err):
    # your code here
    pass
```

```python tests
import numpy as np
h = np.logspace(-1, -3, 9)
assert np.isclose(observed_order(h, 3 * h**2), 2.0), "exact h^2 data should give 2"
rng = np.random.default_rng(0)
noisy = 0.7 * h**4 * (1 + 0.05 * rng.standard_normal(h.size))
assert abs(observed_order(h, noisy) - 4) < 0.1, "noisy h^4 data should give about 4"
x = 1.0
err = np.abs((np.sin(x + h) - np.sin(x)) / h - np.cos(x))
assert abs(observed_order(h, err) - 1) < 0.05, "the forward difference is first order"
```

:::hint
`np.polyfit(np.log(h), np.log(err), 1)` returns `[slope, intercept]`.
:::

:::solution
```python
import numpy as np

def observed_order(h, err):
    h = np.asarray(h, dtype=float)
    err = np.asarray(err, dtype=float)
    slope, intercept = np.polyfit(np.log(h), np.log(err), 1)
    return slope
```
On log-log axes $E = Ch^p$ becomes the line $\log E = \log C + p\log h$, so the slope is the
order. Fitting all the points by least squares averages out the irregularities that a
two-point estimate would pick up, but it only works if every point is in the asymptotic,
truncation-dominated regime.
:::
:::

:::exercise [medium] A stable exponential
Using only addition, multiplication and division (no `np.exp`), write `exp_neg(x)` that returns
$e^{-x}$ for $x \ge 0$ accurate to a relative error below $10^{-13}$, even for $x = 30$.

```python starter
def exp_neg(x):
    # your code here
    pass
```

```python tests
import numpy as np
for x in [0.0, 0.5, 5.0, 20.0, 30.0]:
    got = exp_neg(x)
    assert abs(got - np.exp(-x)) <= 1e-13 * np.exp(-x), f"exp_neg({x}) = {got}, expected {np.exp(-x)}"
```

:::hint
Summing the series for $e^{-x}$ directly cancels huge alternating terms. Sum the series for
$e^{+x}$, whose terms are all positive, and take the reciprocal.
:::

:::solution
```python
def exp_neg(x):
    total, term, k = 0.0, 1.0, 0
    while k < 5 or term > 1e-17 * total:
        total += term
        k += 1
        term *= x / k
    return 1.0 / total
```
The series for $e^{+x}$ has only positive terms, so its sum is computed with relative error of
a few $\varepsilon$ (no cancellation), and a reciprocal adds only one more rounding. The direct
series for $e^{-30}$ has terms as large as $7.8 \times 10^{11}$ and an answer of
$9.4 \times 10^{-14}$: every digit is lost. The problem is well conditioned ($\kappa = 30$) in both
cases; only the algorithm changed.
:::
:::

:::exercise [hard] Integrals by backward recurrence
The integrals $I_n = \int_0^1 x^n e^{x-1}\,dx$ arise in the moments of a decay distribution.
Integrating by parts gives $I_n = 1 - n I_{n-1}$ with $I_0 = 1 - 1/e$. Running this forward
multiplies any error by $n$ at every step, so by $n = 20$ the initial rounding error has been
multiplied by $20! \approx 2.4 \times 10^{18}$. Write `I_backward(n, N=60)` that starts from the
crude guess $I_N = 0$ and runs the recurrence **downwards** to return $I_n$.

```python starter
def I_backward(n, N=60):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.integrate import quad
for n in [0, 1, 5, 20, 30]:
    exact = quad(lambda x: x**n * np.exp(x - 1), 0, 1, epsabs=0, epsrel=1e-13)[0]
    got = I_backward(n)
    assert abs(got - exact) <= 1e-12 * exact, f"I_{n}: got {got}, expected {exact}"
assert np.isclose(I_backward(0), 1 - np.exp(-1)), "I_0 should be 1 - 1/e"
```

:::hint
Rearrange to $I_{n-1} = (1 - I_n)/n$. Going down, the error is *divided* by $n$ at each step,
so the error of the guess $I_N = 0$ (which is at most about $1/N$) is crushed by
$N(N-1)\cdots(n+1)$.
:::

:::solution
```python
def I_backward(n, N=60):
    I = 0.0                      # crude starting guess for I_N
    for k in range(N, n, -1):    # k = N, N-1, ..., n+1
        I = (1.0 - I) / k        # I_{k-1} from I_k
    return I
```
Since $0 < I_N < 1/(N+1)$, the starting guess has an error below $1/61$. Each downward step
divides the error by $k$, so after reaching $n = 30$ it has been divided by $60!/30!$, about
$3 \times 10^{49}$: far below rounding level. This is the same idea as Miller's algorithm: run a
recurrence in the direction in which the solution you want dominates.
:::
:::

:::exercise [hard] Richardson extrapolation with an unknown order
Write `richardson(F, h)` where `F(h)` approximates a quantity with error $Ch^p + \dots$ for an
unknown $p$. Using $F(h)$, $F(h/2)$, $F(h/4)$, return the tuple `(p, improved)` where `p` is the
estimated order and `improved` $= F(h/4) + \dfrac{F(h/4) - F(h/2)}{2^p - 1}$.

```python starter
import numpy as np

def richardson(F, h):
    # your code here
    pass
```

```python tests
import numpy as np
F = lambda h: (np.sin(1 + h) - np.sin(1 - h)) / (2 * h)
p, best = richardson(F, 0.1)
assert abs(p - 2) < 0.02, f"central difference should have order 2, got {p}"
assert abs(best - np.cos(1)) < 1e-7, f"extrapolated value should be within 1e-7, error {abs(best - np.cos(1))}"
assert abs(best - np.cos(1)) < abs(F(0.025) - np.cos(1)) / 100, "extrapolation should be much better than F(h/4)"
G = lambda h: (np.exp(h) - 1) / h          # tends to 1 with error ~ h/2
p, best = richardson(G, 0.1)
assert abs(p - 1) < 0.05, f"(e^h - 1)/h is first order, got {p}"
assert abs(best - 1) < abs(G(0.025) - 1) / 10, "extrapolation should beat G(h/4) by a factor of 10"
```

:::hint
The differences $D_1 = F(h) - F(h/2)$ and $D_2 = F(h/2) - F(h/4)$ have ratio about $2^p$. Once
you know $p$, the error of $F(h/4)$ is about $D_2/(2^p - 1)$.
:::

:::solution
```python
import numpy as np

def richardson(F, h):
    f1, f2, f4 = F(h), F(h / 2), F(h / 4)
    p = np.log2((f1 - f2) / (f2 - f4))
    improved = f4 + (f4 - f2) / (2**p - 1)
    return p, improved
```
Write $F(h) = F^* + Ch^p$. Then $F(h/2) - F(h/4) = Ch^p 2^{-p}(1 - 2^{-p})$ and the error of
$F(h/4)$ is $Ch^p 4^{-p}$, which equals $(F(h/4) - F(h/2))/(2^p - 1)$ with a minus sign, so adding
that correction cancels the leading error. The result is a higher-order method built from a
lower-order one for the price of no new formulas. The order estimate is also a free bug check.
:::
:::

:::summary
- **Forward error** is the error in the answer; **backward error** is the smallest change in the input that makes the computed answer exact. For $Ax = b$ the **residual** $b - A\hat x$ is a backward error.
- The **condition number** $\kappa$ measures how much a problem amplifies relative input changes; for a scalar function $\kappa = |xf'(x)/f(x)|$, for a matrix $\kappa(A) = \lVert A\rVert\lVert A^{-1}\rVert = \sigma_{\max}/\sigma_{\min}$.
- Rule of thumb: relative forward error $\lesssim \kappa \times$ backward error, so expect to lose about $\log_{10}\kappa$ of your 16 digits.
- A **backward-stable** algorithm achieves forward error about $\kappa\varepsilon$; an **unstable** one loses more, typically through cancellation of large terms or a recurrence that amplifies a growing solution. Fix it by reformulating (reciprocal series, backward recurrence).
- A small residual proves the solver worked, not that the answer is accurate.
- Truncation error usually behaves like $Ch^p$; a log-log **convergence plot** reveals the order $p$, three step sizes estimate it without the exact answer, and **Richardson extrapolation** removes the leading error term.
:::
