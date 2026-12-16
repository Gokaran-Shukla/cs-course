---
title: "Numerical error and floating point in practice"
minutes: 85
objectives:
  - "Explain how a 64-bit float stores a number, and use machine epsilon and `np.spacing` to predict rounding error"
  - "Compare floating-point results safely with relative and absolute tolerances (`np.isclose`, `np.allclose`)"
  - "Recognise catastrophic cancellation, overflow and underflow, and rewrite formulas to avoid them"
  - "Sum many numbers accurately, and avoid accumulating error in loops"
  - "Separate truncation error from rounding error, and choose a step size or method that balances them"
---

On 25 February 1991, during the Gulf War, a Patriot missile battery in Dhahran failed to
intercept an incoming Scud missile, and 28 soldiers died. The cause, according to the official
investigation, was a rounding error. The system counted time in tenths of a second, and $0.1$
has no exact binary representation, so each tick was stored slightly too small. After 100
hours of continuous running the accumulated error was about a third of a second, in which a
Scud travels more than 500 metres, and the radar looked in the wrong place. Your simulations
will not be that dramatic, but they meet the same arithmetic every day: an energy that drifts,
a derivative that gets *worse* as you refine the grid, a probability that comes out as `nan`.
This lesson shows where those errors come from and the handful of habits that keep them under
control.

## How a float stores a number

A NumPy `float64` (Python's `float`) stores a number in binary scientific notation, following
the **IEEE 754** standard:

$$ x = \pm\, (1.b_1 b_2 \dots b_{52})_2 \times 2^{e}, $$

with a sign bit, 52 stored bits of **significand** (the leading 1 is implicit, so 53 bits of
precision) and an 11-bit **exponent** $e$ between about $-1022$ and $1023$. That gives:

| Property | `float64` | `float32` |
|---|---|---|
| significant decimal digits | about 15 to 16 | about 7 |
| **machine epsilon** $\varepsilon$ (gap between 1 and the next float) | $2^{-52} \approx 2.2 \times 10^{-16}$ | $2^{-23} \approx 1.2 \times 10^{-7}$ |
| largest number | $\approx 1.8 \times 10^{308}$ | $\approx 3.4 \times 10^{38}$ |
| smallest normal positive number | $\approx 2.2 \times 10^{-308}$ | $\approx 1.2 \times 10^{-38}$ |

Only numbers of the form (integer) $\times\, 2^{k}$ are exact. $0.5$, $0.25$ and $3.75$ are; $0.1$,
$0.2$ and $1/3$ are not, just as $1/3$ has no finite decimal expansion. Every arithmetic
operation is carried out exactly and then **rounded** to the nearest float, so each operation
can introduce a relative error of up to $\varepsilon/2 \approx 1.1 \times 10^{-16}$. This is
**rounding error**.

```python run
import numpy as np

print(0.1 + 0.2 == 0.3)                  # False!
print(f"{0.1:.20f}")                     # the float nearest to 0.1
print(f"{0.1 + 0.2:.20f}  vs  {0.3:.20f}")
print("eps float64:", np.finfo(np.float64).eps)
print("eps float32:", np.finfo(np.float32).eps)
print("1 + eps/2 == 1 ?", 1.0 + np.finfo(float).eps / 2 == 1.0)
```

The **spacing** between neighbouring floats grows with their size: it is about $\varepsilon$
times the number. Near 1 floats are $2.2 \times 10^{-16}$ apart; near $10^{16}$ they are 2
apart, so adding 1 to $10^{16}$ does nothing at all.

```python run
import numpy as np
for x in [1.0, 1000.0, 1e8, 1e16]:
    print(f"spacing near {x:>8.0e}: {np.spacing(x):.3e}")
print("1e16 + 1 == 1e16 ?", 1e16 + 1 == 1e16)
print("float32: 16777216 + 1 ->", np.float32(16777216) + np.float32(1))
```

So the right mental model is: **a float carries about 16 significant digits, wherever the decimal
point is**. The question is never "is there an error?" (there almost always is) but "how big is
it, and does it grow?".

## Comparing floats

Because results carry rounding error, testing floats with `==` is almost always a bug. Compare
with a tolerance instead. Two kinds of error are useful:

$$ \text{absolute error} = |\tilde x - x|, \qquad \text{relative error} = \frac{|\tilde x - x|}{|x|}. $$

Relative error is the natural measure for floats (it counts lost digits), but it is useless near
$x = 0$. NumPy's `np.isclose(a, b, rtol=1e-5, atol=1e-8)` combines both: it tests
$|a - b| \le \text{atol} + \text{rtol} \cdot |b|$. `np.allclose` asks the same for every element
of two arrays. The default tolerances are loose; for checking that two computations of the same
thing agree, `rtol=1e-12` is a reasonable float64 choice.

```python run
import numpy as np

print(np.isclose(0.1 + 0.2, 0.3))                       # True
print(np.isclose(1e-20, 0.0))                            # True: within atol
print(np.isclose(1e-20, 0.0, atol=0))                    # False: relative test alone fails at 0
print(np.isclose(1.0, 1.0 + 1e-9, rtol=1e-12, atol=0))   # False with a strict tolerance
print(np.allclose([1.0, 2.0], [1.0 + 1e-14, 2.0]))       # True
```

:::tip Choosing atol
`atol` must be in the **units** of your quantity: $10^{-8}$ is generous for numbers near 1 but
enormous for a nuclear cross-section of $10^{-28}$ m². When values are tiny, scale them or set
`atol` to match.
:::

## Catastrophic cancellation

Subtracting two nearly equal numbers is exact in itself, but it exposes the errors the two
numbers already had. If $a$ and $b$ agree in their first 12 digits, $a - b$ has only about 4
correct digits left. This is **catastrophic cancellation**, the most common way a formula that
is correct on paper gives garbage in a computer.

Take $f(x) = (1 - \cos x)/x^2$, which tends to $1/2$ as $x \to 0$:

```python run
import numpy as np

x = np.array([1e-1, 1e-4, 1e-6, 1e-8])
naive = (1 - np.cos(x)) / x**2
stable = 2 * np.sin(x / 2)**2 / x**2         # the same function, rewritten
for xi, n, s in zip(x, naive, stable):
    print(f"x = {xi:.0e}:  naive {n:.15f}   stable {s:.15f}")
```

At $x = 10^{-8}$, $\cos x = 1 - 5 \times 10^{-17}$, which rounds to exactly 1, and the naive
formula returns 0. The identity $1 - \cos x = 2\sin^2(x/2)$ computes the small difference
directly, with no subtraction of nearly equal numbers. The general cure is always the same:
**rewrite the formula so the small quantity is computed directly**. NumPy has ready-made
functions for the most common cases:

| Unstable | Stable | Why |
|---|---|---|
| `np.exp(x) - 1` for small $x$ | `np.expm1(x)` | $e^x \approx 1$ |
| `np.log(1 + x)` for small $x$ | `np.log1p(x)` | $1 + x$ rounds away $x$ |
| `np.sqrt(x**2 + y**2)` | `np.hypot(x, y)` | avoids overflow of the squares |
| `1 - np.cos(x)` | `2 * np.sin(x/2)**2` | as above |
| `np.mean(x**2) - np.mean(x)**2` | `np.var(x)` (subtracts the mean first) | two large, nearly equal terms |

:::example A quadratic formula that does not lose its root
**Problem.** Solve $x^2 + 10^8 x + 1 = 0$. The roots are about $-10^8$ and $-10^{-8}$. The
school formula $x = (-b \pm \sqrt{b^2 - 4ac})/2a$ gets one of them badly wrong. Find which, and
fix it.

**Plan.** When $b^2 \gg 4ac$, $\sqrt{b^2 - 4ac} \approx |b|$. The root that *adds* $-b$ and
$\pm\sqrt{\cdot}$ with the same sign is fine; the other subtracts two nearly equal numbers. Use
the stable root to get the other from **Vieta's formula** $x_1 x_2 = c/a$.

**Solution.**

1. Compute both roots naively.
2. Stable version: $q = -\tfrac12\bigl(b + \operatorname{sign}(b)\sqrt{b^2 - 4ac}\bigr)$, then
   $x_1 = q/a$ and $x_2 = c/q$. The sum in $q$ never cancels.
3. Check each root by substituting back into the polynomial, relative to the size of its terms.

```python run
import numpy as np

a, b, c = 1.0, 1e8, 1.0
d = np.sqrt(b * b - 4 * a * c)
naive = ((-b + d) / (2 * a), (-b - d) / (2 * a))

q = -0.5 * (b + np.sign(b) * d)
stable = (c / q, q / a)

for name, roots in [("naive ", naive), ("stable", stable)]:
    for r in roots:
        resid = abs(a * r * r + b * r + c) / (abs(a * r * r) + abs(b * r) + abs(c))
        print(f"{name} root {r: .16e}   relative residual {resid:.1e}")
```

**Check.** The small root is $-10^{-8} - 10^{-24} - \dots$, so to 16 digits it is
$-1.000000000000000 \times 10^{-8}$. The naive formula gives about $-7.45 \times 10^{-9}$, with
a relative residual of order 0.1: wrong in the first digit, because $-b + \sqrt{b^2 - 4ac}$
subtracts two numbers that agree in about 16 digits. The stable version is correct to full
precision. Both versions find the large root correctly. `np.roots` and `scipy` use stable
methods internally.
:::

## Accumulating error: sums and loops

One rounding error of $10^{-16}$ is harmless. A billion of them in a loop may not be.

**Adding a small number to a large one** loses the small one's low digits. So does a running
total that grows large while the terms stay small. A naive left-to-right sum of $n$ numbers can
have a relative error growing like $n\varepsilon$ in the worst case. NumPy's `np.sum` uses
**pairwise summation** (it adds in a tree of halves), whose error grows only like
$\varepsilon \log n$. Python's `math.fsum` goes further and returns the correctly rounded exact
sum.

```python run
import math
import numpy as np

x = np.full(10_000_000, 0.1, dtype=np.float32)       # ten million 0.1s in single precision
loop_total = np.float32(0)
for v in x[:1_000_000]:                              # a Python loop (only 10^6 here: loops are slow)
    loop_total += v
print("float32 loop, 10^6 terms:", loop_total, "  (should be 100000)")
print("float32 np.sum, 10^7    :", x.sum(), "  (should be 1000000)")
print("float64 np.sum, 10^7    :", x.astype(np.float64).sum(), "  (float32(0.1) is not 0.1)")
total = 0.0
for _ in range(10):
    total += 0.1
print("loop of ten 0.1s:", repr(total), "  math.fsum:", math.fsum([0.1] * 10))
```

In single precision the running total of a loop drifts by about 1%: once the total is near
$10^5$, the float32 spacing is about 0.008, and each added 0.1 is rounded to a multiple of it.
Two habits follow:

1. **Use `float64` for accumulations**, even if the data are `float32`, and prefer `np.sum` or
   `math.fsum` to hand-written loops.
2. **Do not accumulate what you can compute.** A time-stepping loop that does `t += dt` a
   million times drifts (this is the Patriot bug). Compute `t = n * dt` from the integer step
   counter instead, or build the grid with `np.arange(n) * dt` or `linspace`.

```python run
dt = 0.1
t = 0.0
for n in range(1, 1_000_001):
    t += dt
print("accumulated t:", repr(t))
print("computed  n*dt:", repr(1_000_000 * dt))
print("drift:", t - 1_000_000 * dt)
```

## Overflow, underflow, infinities and NaN

A result too large for a float becomes `inf` (**overflow**); one too small becomes 0 or a
denormal number with fewer digits (**underflow**); and an undefined operation such as `0/0`,
`inf - inf` or `np.sqrt(-1)` gives `nan`. NumPy does not stop; it prints a `RuntimeWarning` and
carries on, and a single `nan` then spreads through every later result.

```python run
import numpy as np

with np.errstate(all="ignore"):                  # silence the warnings for this demo
    print(np.exp(710.0), np.exp(-750.0))         # inf, 0.0
    print(np.float64(1e308) * 10)                # inf
    print(np.array([0.0]) / 0.0, np.sqrt(-1.0))  # nan, nan
    print(np.inf - np.inf, np.nan == np.nan)     # nan, False
print("nan spreads:", np.sum([1.0, 2.0, np.nan]))
```

Turn warnings into errors while debugging, so the program stops at the first bad operation:
`np.seterr(all="raise")` (or `with np.errstate(all="raise"):` around a block). And check results
with `np.isfinite(x).all()`.

Statistical physics and machine learning constantly need sums of exponentials such as the
partition function $Z = \sum_i e^{-E_i/k_BT}$, whose terms overflow or underflow easily. The
**log-sum-exp trick** factors out the largest exponent:

$$ \ln \sum_i e^{a_i} = m + \ln \sum_i e^{a_i - m}, \qquad m = \max_i a_i. $$

Every exponent on the right is $\le 0$, so nothing overflows, and the largest term is exactly 1,
so the sum cannot underflow to 0.

:::example Boltzmann populations at low temperature
**Problem.** A system has energy levels $E_i = 0, 0.01, 0.02, \dots, 1$ eV. At temperature $T$,
level $i$ is occupied with probability $p_i = e^{-E_i/k_BT}/Z$. Compute the probabilities and
the free energy $F = -k_BT \ln Z$ at $T = 300$ K and at $T = 0.5$ K, where the exponents are
huge.

**Plan.** The naive formula divides by $Z$, which underflows to 0 at low temperature, giving
$0/0$. Work with $a_i = -E_i/k_BT$ in log space: $\ln Z$ by log-sum-exp, then
$p_i = e^{a_i - \ln Z}$. (`scipy.special.logsumexp` implements exactly this.)

**Solution.**

1. $k_B = 8.617 \times 10^{-5}$ eV/K.
2. Naive: `w = np.exp(a); p = w / w.sum()`.
3. Stable: `m = a.max(); lnZ = m + np.log(np.exp(a - m).sum()); p = np.exp(a - lnZ)`.

```python run
import numpy as np
from scipy.special import logsumexp

kB = 8.617e-5                                       # eV/K
E = np.linspace(0, 1, 101)                          # eV

def naive(T):
    w = np.exp(-(E - 0.5) / (kB * T))               # energies measured from 0.5 eV, as a code might
    return w / w.sum()

def stable(T):
    a = -(E - 0.5) / (kB * T)
    m = a.max()
    lnZ = m + np.log(np.exp(a - m).sum())
    return np.exp(a - lnZ), lnZ

for T in [300.0, 0.5]:
    with np.errstate(all="ignore"):
        pn = naive(T)
    ps, lnZ = stable(T)
    print(f"T = {T} K: naive p0 = {pn[0]:.6f}, stable p0 = {ps[0]:.6f}, "
          f"sum = {ps.sum():.12f}, F = {-kB * T * lnZ:.6f} eV")
    print("   scipy logsumexp agrees:", np.isclose(lnZ, logsumexp(-(E - 0.5) / (kB * T))))
```

**Check.** At 300 K both methods agree: the ground state holds about 32% of the population, because
the levels are only 0.01 eV apart while $k_BT \approx 0.026$ eV.
At 0.5 K the exponents reach $\pm 11{,}600$; the naive weights overflow to `inf` and the
division gives `nan`, while the stable version gives $p_0 = 1$ exactly and $F = -0.5$ eV, which is
the ground-state energy on this shifted scale, as it must be near absolute zero. The
probabilities sum to 1. The same trick gives a stable **softmax** in neural networks.
:::

## Truncation error versus rounding error

Rounding error is not the only kind. A numerical method that replaces a derivative by a
difference, an integral by a sum or a differential equation by steps makes a **truncation
error** (also called discretisation error) even with exact arithmetic. You met it in lessons 2
and 5: the central difference has truncation error about $\tfrac{h^2}{6} |f'''|$.

The two errors pull in opposite directions. Making $h$ smaller shrinks truncation error, but the
difference $f(x+h) - f(x-h)$ cancels catastrophically, and its rounding error, about
$\varepsilon |f| / h$, grows. The total

$$ E(h) \approx \frac{h^2}{6}|f'''| + \frac{\varepsilon |f|}{h} $$

is smallest near $h^* \sim \varepsilon^{1/3} \approx 6 \times 10^{-6}$ (for $f$ and its
derivatives of order 1), with a best error around $\varepsilon^{2/3} \approx 10^{-11}$. Smaller
steps make things **worse**.

:::example The U-shaped error curve
**Problem.** Plot the error of the central difference for $f = e^x$ at $x = 1$ as $h$ runs from
$10^{-1}$ to $10^{-13}$, and find the best step.

**Plan.** Evaluate the error on a log grid of $h$, plot on log-log axes (lesson 5), and compare
the best $h$ with the estimate $\varepsilon^{1/3}$.

**Solution.**

```python run
import numpy as np
import matplotlib.pyplot as plt

x0 = 1.0
h = np.logspace(-13, -1, 61)
approx = (np.exp(x0 + h) - np.exp(x0 - h)) / (2 * h)
err = np.abs(approx - np.exp(x0))
eps = np.finfo(float).eps

k = err.argmin()
print(f"best h = {h[k]:.1e}, error {err[k]:.1e};  estimate eps^(1/3) = {eps ** (1/3):.1e}")

fig, ax = plt.subplots(figsize=(5.5, 4))
ax.loglog(h, err, "o", ms=3, label="measured error")
ax.loglog(h, h**2 / 6 * np.e, "--", label=r"truncation $h^2 f'''/6$")
ax.loglog(h, eps * np.e / h, ":", label=r"rounding $\varepsilon f / h$")
ax.set_xlabel("Step $h$")
ax.set_ylabel("Error in $f'(1)$")
ax.set_ylim(1e-13, 1)
ax.legend()
fig.tight_layout()
plt.show()
```

**Check.** For large $h$ the error follows the truncation line of slope 2; for small $h$ it
follows the rounding line of slope $-1$, scattered because rounding errors are erratic. The
minimum sits at a few times $10^{-6}$ with error about $10^{-11}$, as predicted. At
$h = 10^{-13}$ the "more accurate" formula is wrong in the third digit.
:::

The same tension appears in integrating differential equations, but there the bigger lesson is
often about **which** method, not which step. Lesson 2 integrated an oscillator with the
**semi-implicit** (symplectic) Euler method, updating $v$ first and then $x$ with the new $v$.
Ordinary (explicit) Euler updates both from the old values. Both have truncation error of order
$\Delta t$ per unit time, but they behave completely differently over long times:

```python run
import numpy as np

def energy_after(method, dt=0.05, steps=20_000):
    x, v = 1.0, 0.0                                   # unit mass, unit spring: E = (v^2 + x^2) / 2
    for _ in range(steps):
        if method == "explicit":
            x, v = x + dt * v, v - dt * x
        else:                                         # symplectic (semi-implicit) Euler
            v = v - dt * x
            x = x + dt * v
    return 0.5 * (v * v + x * x)

print("initial energy           : 0.5")
print("explicit Euler, t = 1000 :", energy_after("explicit"))
print("symplectic Euler, t = 1000:", energy_after("symplectic"))
```

Explicit Euler multiplies the energy by exactly $1 + \Delta t^2$ every step, so it grows
exponentially and the orbit spirals outwards. Symplectic Euler keeps the energy within a small,
bounded wobble for ever, because it exactly conserves a slightly modified energy. No amount of
float64 precision rescues the first method; this is truncation error, and the cure is a method
that respects the physics. You will study such **geometric integrators** in *Numerical methods*.

:::warning Common mistakes
1. **Testing floats with `==`.** Use `np.isclose` / `np.allclose` with a tolerance suited to
   the size and units of the numbers.
2. **Subtracting nearly equal numbers.** Rewrite the formula (`expm1`, `log1p`, `hypot`,
   trigonometric identities, Vieta's formula, subtracting the mean first).
3. **Accumulating with `t += dt` or in `float32`.** Compute `t = n * dt`; sum with `np.sum` or
   `math.fsum` in float64.
4. **Exponentiating large numbers.** Work with logarithms and the log-sum-exp trick.
5. **Ignoring `RuntimeWarning`s.** An overflow or invalid-value warning means `inf` or `nan`
   is now in your data. Find the cause, using `np.seterr(all="raise")` if needed.
6. **"Smaller step = more accurate", always.** Below a certain step, rounding error dominates.
   Find the sweet spot with a convergence plot.
7. **Blaming rounding for every error.** Energy drift in a simulation is usually truncation
   error from the method, not float precision. Check by halving the step: rounding error does
   not change systematically, truncation error does.
:::

:::quiz Quick check
- q: "Which expressions evaluate to `True` in float64 Python? Select all that apply."
  type: multi
  options: ["`0.5 + 0.25 == 0.75`", "`0.1 + 0.2 == 0.3`", "`1e16 + 1.0 == 1e16`", "`np.isclose(0.1 + 0.2, 0.3)`"]
  answer: [A, C, D]
  solution: |
    1. A: 0.5, 0.25 and 0.75 are sums of powers of 2, so they are stored exactly and the addition is exact. True.
    2. B: 0.1, 0.2 and 0.3 are not exact in binary; 0.1 + 0.2 gives 0.30000000000000004. False.
    3. C: floats near $10^{16}$ are 2 apart, so adding 1 rounds back to $10^{16}$. True.
    4. D: the difference is about $5 \times 10^{-17}$, far inside the default tolerance. True.
    5. So **A, C and D**.
- q: "For $x = 10^{-10}$, which expression gives an accurate value of $e^x - 1$?"
  options: ["`np.exp(x) - 1`", "`np.expm1(x)`", "`np.log(1 + x)`", "`(np.exp(x) - 1) / x * x`"]
  answer: B
  solution: |
    1. $e^x - 1 \approx 10^{-10}$, but `np.exp(x)` is $1.0000000001$ rounded to the nearest float, an absolute error of about $10^{-16}$, which is a relative error of $10^{-6}$ once the 1 is subtracted.
    2. A therefore keeps only about 6 of its 16 significant digits after the cancellation, and D repeats the same subtraction.
    3. `np.expm1` computes $e^x - 1$ directly to full precision: **B**.
    4. C computes a different function, $\ln(1 + x)$.
- q: "The central difference with step $h$ has error about $h^2 + 10^{-16}/h$ for some function. Roughly which $h$ gives the smallest error?"
  options: ["$10^{-16}$", "$10^{-8}$", "$10^{-5}$", "$10^{-2}$"]
  answer: C
  solution: |
    1. The two terms are equal when $h^2 = 10^{-16}/h$, i.e. $h^3 = 10^{-16}$, so $h \approx 10^{-5.3} \approx 5 \times 10^{-6}$.
    2. Check: at $h = 10^{-5}$ the error is about $10^{-10} + 10^{-11} \approx 10^{-10}$.
    3. At $h = 10^{-8}$ it is about $10^{-8}$ (rounding dominates); at $10^{-2}$ about $10^{-4}$ (truncation dominates); at $10^{-16}$ about 1.
    4. So **C**.
- q: "A simulation of a planet's orbit with explicit Euler gains energy steadily. Which change is most likely to fix it?"
  options: ["Switch from float64 to a 128-bit float type", "Use a symplectic integrator such as semi-implicit Euler or leapfrog", "Use `math.fsum` to add up the energy", "Compare the energy with `np.isclose` instead of `==`"]
  answer: B
  solution: |
    1. Steady energy growth is the truncation error of explicit Euler, which multiplies the energy by more than 1 every step. It would happen with exact arithmetic.
    2. More precision (A) or a more accurate sum (C) attack rounding error, which is not the problem. D changes a test, not the simulation.
    3. A symplectic method keeps the energy bounded for all time: **B**.
:::

## Exercises

:::exercise [easy] Relative error and agreement
Write `rel_error(approx, exact)` returning $|\tilde x - x|/|x|$ (element-wise for arrays), and
`digits(approx, exact)` returning the approximate number of correct significant digits,
$-\log_{10}$ of the relative error. For an exact match return `np.inf`.

```python starter
import numpy as np

def rel_error(approx, exact):
    pass

def digits(approx, exact):
    pass
```

```python tests
import numpy as np
assert abs(rel_error(3.14, np.pi) - 5.07e-4) < 1e-6
assert np.allclose(rel_error(np.array([1.1, 1.99]), np.array([1.0, 2.0])), [0.1, 0.005])
assert abs(digits(3.14, np.pi) - 3.29) < 0.01, f"got {digits(3.14, np.pi)}"
assert abs(digits(1.0001, 1.0) - 4) < 1e-6
assert digits(2.5, 2.5) == np.inf
```

:::solution
```python
import numpy as np

def rel_error(approx, exact):
    approx = np.asarray(approx, dtype=float)
    exact = np.asarray(exact, dtype=float)
    return np.abs(approx - exact) / np.abs(exact)

def digits(approx, exact):
    r = rel_error(approx, exact)
    if np.all(r == 0):
        return np.inf
    return -np.log10(r)
```
A relative error of $10^{-k}$ means about $k$ correct significant digits, whatever the size of
the number, which is why it is the natural measure for floating point. (Relative error is
undefined for an exact value of 0; there you must use absolute error.)
:::
:::

:::exercise [easy] A time grid without drift
Write `time_grid(T, dt)` returning the array of times $0, \Delta t, 2\Delta t, \dots$ up to and
including $T$, where $T$ is meant to be a whole number of steps, **without** accumulating
`t += dt` and without `np.arange` on floats. The last element must equal `T` to within
rounding and the length must be exactly `round(T / dt) + 1`.

```python starter
import numpy as np

def time_grid(T, dt):
    pass
```

```python tests
import numpy as np
g = time_grid(1.0, 0.1)
assert len(g) == 11, f"expected 11 points, got {len(g)}"
assert np.isclose(g[-1], 1.0, rtol=1e-15) and g[0] == 0
g = time_grid(100.0, 0.001)
assert len(g) == 100_001
assert abs(g[-1] - 100.0) < 1e-12, "no drift at the end"
assert np.allclose(np.diff(g), 0.001)
assert len(time_grid(1.3 - 1.0, 0.1)) == 4, "0.3 / 0.1 is 2.9999999999999996, which still means 3 steps"
```

:::hint
Count the steps first with an integer: `n = int(round(T / dt))`. Then the times are
`np.arange(n + 1) * dt`, integers times a float, with no accumulation.
:::

:::solution
```python
import numpy as np

def time_grid(T, dt):
    n = int(round(T / dt))
    return np.arange(n + 1) * dt
```
Each time is computed independently as (integer) × `dt`, so its error is a single rounding,
about $\varepsilon \cdot t$, instead of a sum of $n$ roundings. `round` protects the step count
from quotients like $0.3/0.1 = 2.9999999999999996$, which `int()` alone would truncate to 2.
`np.linspace(0, T, n + 1)` is an equally good answer.
:::
:::

:::exercise [medium] Stable quadratic roots
Write `quad_roots(a, b, c)` returning the two real roots of $ax^2 + bx + c = 0$ (assume
$a \ne 0$, $b^2 \ge 4ac$, $b \ne 0$) as a sorted tuple `(smaller, larger)`, accurate to full
precision even when $b^2 \gg |4ac|$.

```python starter
import numpy as np

def quad_roots(a, b, c):
    pass
```

```python tests
import numpy as np
r = quad_roots(1.0, -3.0, 2.0)
assert np.allclose(r, (1.0, 2.0)), f"got {r}"
r = quad_roots(1.0, 1e8, 1.0)
assert abs(r[1] / -1e-8 - 1) < 1e-14, f"small root {r[1]!r} is inaccurate"
assert abs(r[0] / -1e8 - 1) < 1e-14
r = quad_roots(1.0, -1e9, 1.0)
assert abs(r[0] / 1e-9 - 1) < 1e-14 and abs(r[1] / 1e9 - 1) < 1e-14
r = quad_roots(2.0, -4.0, -6.0)
assert np.allclose(r, (-1.0, 3.0))
```

:::hint
$q = -\tfrac12\bigl(b + \operatorname{sign}(b)\sqrt{b^2 - 4ac}\bigr)$ never cancels. The roots
are $q/a$ and $c/q$. Sort them before returning.
:::

:::solution
```python
import numpy as np

def quad_roots(a, b, c):
    d = np.sqrt(b * b - 4 * a * c)
    q = -0.5 * (b + np.sign(b) * d)
    x1, x2 = q / a, c / q
    return (min(x1, x2), max(x1, x2))
```
Adding $\operatorname{sign}(b)\sqrt{\cdot}$ to $b$ combines two numbers of the **same** sign, so
nothing cancels and $q$ is accurate. $q/a$ is the large root. The small root comes from the
product of the roots, $x_1 x_2 = c/a$, so $x_2 = c/q$, again with no subtraction. This is the
method recommended in *Numerical Recipes* and used inside good library routines.
:::
:::

:::exercise [medium] Log-sum-exp and a stable softmax
Write `logsumexp(a)` returning $\ln \sum_i e^{a_i}$ for a 1D array without overflow or
underflow, and `softmax(a)` returning $e^{a_i}/\sum_j e^{a_j}$ stably.

```python starter
import numpy as np

def logsumexp(a):
    pass

def softmax(a):
    pass
```

```python tests
import numpy as np
from scipy.special import logsumexp as ref
a = np.array([1.0, 2.0, 3.0])
assert np.isclose(logsumexp(a), np.log(np.exp(a).sum()))
big = np.array([1000.0, 1001.0, 1002.0])
assert np.isfinite(logsumexp(big)) and np.isclose(logsumexp(big), ref(big))
small = np.array([-1000.0, -1001.0])
assert np.isclose(logsumexp(small), ref(small)), "must not underflow to log(0)"
s = softmax(big)
assert np.all(np.isfinite(s)) and np.isclose(s.sum(), 1.0)
assert np.allclose(s, softmax(a)), "softmax is unchanged by adding a constant to every input"
assert np.allclose(softmax(np.array([0.0, 0.0])), [0.5, 0.5])
```

:::hint
Subtract the maximum $m$ before exponentiating, then add it back outside the logarithm. For the
softmax, $e^{a_i - m}$ divided by its own sum gives the same ratios.
:::

:::solution
```python
import numpy as np

def logsumexp(a):
    a = np.asarray(a, dtype=float)
    m = a.max()
    return m + np.log(np.exp(a - m).sum())

def softmax(a):
    a = np.asarray(a, dtype=float)
    w = np.exp(a - a.max())
    return w / w.sum()
```
After subtracting the maximum, every exponent is at most 0 (no overflow) and one of them is
exactly 0, so the sum is at least 1 (no underflow, and the logarithm is safe). Mathematically
$\sum e^{a_i} = e^m \sum e^{a_i - m}$, so nothing changes except the rounding. The softmax is
invariant under adding a constant to all inputs, which the test checks; this is the same fact
as the Boltzmann distribution not depending on where you put the zero of energy.
:::
:::

:::exercise [hard] Compensated (Kahan) summation
**Kahan summation** keeps a running **compensation** $c$ that captures the low-order bits lost
when each term is added:

```text
s = 0, c = 0
for each x:
    y = x - c          # correct the new term by the error from last time
    t = s + y          # add; low bits of y may be lost here
    c = (t - s) - y    # recover exactly what was lost (algebraically zero)
    s = t
```

Write `kahan_sum(xs)` implementing it with plain Python floats, and `naive_sum(xs)` doing a
simple loop. Show that for ten million copies of 0.1 the Kahan result agrees with `math.fsum`
far better than the naive loop. (The tests use a shorter list so they run quickly.)

```python starter
import math

def naive_sum(xs):
    pass

def kahan_sum(xs):
    pass
```

```python tests
import math
xs = [0.1] * 1_000_000
exact = math.fsum(xs)
e_naive = abs(naive_sum(xs) - exact)
e_kahan = abs(kahan_sum(xs) - exact)
assert e_naive > 1e-7, f"the naive loop should drift visibly (error {e_naive})"
assert e_kahan < 1e-9, f"Kahan should be nearly exact (error {e_kahan})"
ys = [1.0, 1e100, 1.0, -1e100] * 3
assert naive_sum([1.0, 2.0, 3.5]) == 6.5 and kahan_sum([1.0, 2.0, 3.5]) == 6.5
assert kahan_sum([]) == 0.0
```

:::hint
Translate the pseudocode line by line; the order of operations in `c = (t - s) - y` matters,
so do not "simplify" it. Rounding error here is the whole point.
:::

:::solution
```python
import math

def naive_sum(xs):
    s = 0.0
    for x in xs:
        s += x
    return s

def kahan_sum(xs):
    s = 0.0
    c = 0.0
    for x in xs:
        y = x - c
        t = s + y
        c = (t - s) - y
        s = t
    return s
```
When the large running sum `s` absorbs the small `y`, the low bits of `y` are rounded away.
`t - s` recovers the part of `y` that actually got in, and subtracting `y` leaves minus the
part that was lost; the next term is corrected by it. The error of Kahan summation stays
around $\varepsilon$ times the sum, independent of the number of terms, while the naive loop's
error grows with $n$ (here about $10^{-6}$ after a million terms). A compiler that "optimises"
`(t - s) - y` to 0 would destroy the algorithm, which is why numerical code is compiled with
care about floating-point reassociation. (The unused list `ys` in the tests is a classic
example on which plain Kahan returns 0 instead of 6: when a term is far *larger* than the
running sum, it is the sum's digits that are lost, which this compensation does not capture.
Neumaier's variant of the algorithm and `math.fsum` get it right. Try it.)
:::
:::

:::exercise [hard] A one-pass variance that does not cancel
The textbook formula $\operatorname{var} = \overline{x^2} - \bar x^2$ cancels catastrophically
when the mean is large compared with the spread, as for temperatures in kelvin or timestamps.
**Welford's algorithm** updates the mean and the sum of squared deviations $M_2$ one value at
a time:

$$ \delta = x_k - \mu_{k-1},\quad \mu_k = \mu_{k-1} + \frac{\delta}{k},\quad M_{2,k} = M_{2,k-1} + \delta\,(x_k - \mu_k), $$

and the (population) variance is $M_2/n$. Write `naive_var(x)` using the textbook formula with
NumPy, and `welford_var(x)` using a Python loop over the values. Both return the population
variance (dividing by $n$).

```python starter
import numpy as np

def naive_var(x):
    pass

def welford_var(x):
    pass
```

```python tests
import numpy as np
x = np.array([2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0])
assert np.isclose(welford_var(x), 4.0) and np.isclose(naive_var(x), 4.0)
rng = np.random.default_rng(0)
y = 1e9 + rng.normal(0, 1, 20_000)              # large offset, unit spread
ref = np.var(y - 1e9)                           # shifting first is exact enough here
assert abs(welford_var(y) / ref - 1) < 1e-6, f"Welford {welford_var(y)} vs {ref}"
assert abs(naive_var(y) / ref - 1) > 1e-3, "the textbook formula should fail visibly here"
assert welford_var(np.array([3.0])) == 0.0
```

:::hint
Start with `mu = 0.0`, `M2 = 0.0`; loop with `for k, xk in enumerate(x, start=1)`. Update
`delta`, then `mu`, then `M2` using the **new** `mu`.
:::

:::solution
```python
import numpy as np

def naive_var(x):
    x = np.asarray(x, dtype=float)
    return np.mean(x**2) - np.mean(x)**2

def welford_var(x):
    mu = 0.0
    M2 = 0.0
    n = 0
    for xk in x:
        n += 1
        delta = xk - mu
        mu += delta / n
        M2 += delta * (xk - mu)
    return M2 / n
```
With values near $10^9$, $\overline{x^2} \approx 10^{18}$, where float64 numbers are spaced
about 128 apart, so a variance of 1 is far below the rounding error of each term: the
textbook answer is noise and can even come out negative. Welford's update only ever handles
deviations from the current mean, which are of order 1, so it keeps full precision. It also
needs one pass and constant memory, which suits data streaming from an instrument. In practice
`np.var` is safe too: it computes the mean first and then averages the squared deviations,
using two passes.
:::
:::

:::summary
- A float64 has a 53-bit significand: about 16 significant digits, **machine epsilon** $\varepsilon \approx 2.2 \times 10^{-16}$, and a spacing that grows with the size of the number. Most decimals, such as 0.1, are not exact.
- Never compare floats with `==`; use `np.isclose`/`np.allclose` with a relative tolerance and an absolute tolerance in the right units.
- **Catastrophic cancellation** (subtracting nearly equal numbers) destroys digits; rewrite the formula, using `expm1`, `log1p`, `hypot`, identities, Vieta's formula or subtracting the mean first.
- Accumulated rounding grows with the number of operations: compute `t = n*dt` rather than `t += dt`, sum in float64 with `np.sum` or `math.fsum`, and use Kahan or Welford updates in streaming loops.
- Overflow gives `inf`, invalid operations give `nan`, and both spread silently; work in log space (log-sum-exp) and use `np.errstate`/`np.seterr` to catch problems.
- **Truncation error** (from the method) and **rounding error** (from the arithmetic) trade off: a convergence plot shows the best step, and long-time behaviour often depends on choosing a method that respects the physics, such as a symplectic integrator.
:::
