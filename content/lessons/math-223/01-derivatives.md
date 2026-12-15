---
title: "Derivatives and what they mean"
minutes: 75
objectives:
  - "Define the derivative as the limit of a difference quotient and read it as a rate of change and as a slope"
  - "Differentiate functions with the power, product, quotient and chain rules, and check the result with SymPy"
  - "Use the first and second derivatives to find and classify stationary points, and to run Newton's method"
  - "Compute derivatives numerically and explain why the step size cannot be made arbitrarily small"
---

A machine-learning model has millions of adjustable numbers, called weights. Training it means
answering one question over and over, billions of times: *if I nudge this weight up a tiny bit,
does the error go up or down, and by how much?* The answer to that question is a **derivative**.
The same idea tells a game engine how fast a character is moving, tells a compiler how sensitive
a floating-point result is to rounding, and tells a business which price brings in the most money.
This module builds the whole chain from the derivative of a single function to the gradient
descent that trains neural networks. It starts here, with what a derivative is, how you compute
one, and what it tells you.

## From average rate to instantaneous rate

Suppose a car's distance from home, in metres, after $t$ seconds is $s(t) = t^2$. Between
$t = 3$ and $t = 4$ it moves $16 - 9 = 7$ metres, so its **average rate of change** (its average
speed) over that second is 7 m/s. In general, the average rate of change of a function $f$ between
$x$ and $x + h$ is the **difference quotient**

$$
\frac{f(x+h) - f(x)}{h}.
$$

Geometrically, this is the slope of the **secant line** through the two points
$(x, f(x))$ and $(x + h, f(x + h))$ on the graph.

But what is the car's speed *at* $t = 3$, the number the speedometer shows? Make the interval
shorter and shorter and watch the average:

```python run
def s(t):
    return t ** 2

t = 3.0
for h in [1, 0.1, 0.01, 0.001, 0.0001]:
    avg = (s(t + h) - s(t)) / h
    print(f"h = {h:<7} average speed = {avg:.6f}")
```

The averages approach 6. That limiting value is the derivative.

:::definition Derivative
The **derivative** of $f$ at $x$ is

$$
f'(x) = \lim_{h \to 0} \frac{f(x+h) - f(x)}{h},
$$

provided the limit exists. If it does, $f$ is **differentiable** at $x$. Other common notations
are $\frac{df}{dx}$, $\frac{d}{dx} f(x)$ and, in physics, $\dot{f}$ for a time derivative.
:::

For $s(t) = t^2$ we can take the limit exactly with a little algebra:

$$
\frac{(t+h)^2 - t^2}{h} = \frac{2th + h^2}{h} = 2t + h \;\longrightarrow\; 2t \quad (h \to 0).
$$

So $s'(t) = 2t$ and $s'(3) = 6$ m/s, matching the numbers. Notice that $s'$ is itself a
function: it gives the speed at *every* time.

The derivative has two readings, and you need both:

| Reading | $f'(x)$ means | Example |
|---|---|---|
| **Rate of change** | how fast the output changes per unit change of input | speed, the cost of one more server, a loss's sensitivity to a weight |
| **Slope** | the slope of the **tangent line**, the line that touches the graph at $x$ | the steepness of a hill at the point where you stand |

The units of $f'$ are "output units per input unit": metres per second, riyals per item, loss per
unit of weight.

Not every function has a derivative everywhere. The absolute value $|x|$ has a corner at 0: the
difference quotient is $+1$ for $h > 0$ and $-1$ for $h < 0$, so there is no single limit. The
ReLU function $\max(0, x)$ used in neural networks has the same corner. In practice, software just
picks one of the two one-sided values there (usually 0), and training works fine because landing
exactly on the corner is rare.

## Rules for computing derivatives

Taking limits by hand every time would be painful. Instead, you learn the derivatives of a few
basic functions and a few rules for combining them. Each rule is proved from the limit definition
once, and then used forever.

| Function | Derivative | Note |
|---|---|---|
| $c$ (a constant) | $0$ | a constant does not change |
| $x^n$ | $n x^{n-1}$ | the **power rule**, any real $n$ |
| $e^x$ | $e^x$ | its own derivative |
| $\ln x$ | $\frac{1}{x}$ | for $x > 0$ |
| $\sin x$, $\cos x$ | $\cos x$, $-\sin x$ | angles in radians |
| $a f + b g$ | $a f' + b g'$ | **linearity** |
| $f g$ | $f' g + f g'$ | the **product rule** |
| $\frac{f}{g}$ | $\frac{f' g - f g'}{g^2}$ | the **quotient rule** |
| $f(g(x))$ | $f'(g(x))\, g'(x)$ | the **chain rule** |

The chain rule deserves a sentence now and a whole lesson later (lesson 3). It says: to
differentiate a function of a function, multiply the outer derivative (evaluated at the inner
value) by the inner derivative. For example, with outer $f(u) = u^3$ and inner $g(x) = 2x + 1$,

$$
\frac{d}{dx}(2x+1)^3 = 3(2x+1)^2 \cdot 2 = 6(2x+1)^2.
$$

Rates multiply: if $u$ changes twice as fast as $x$, and $f$ changes $3u^2$ times as fast as $u$,
then $f$ changes $3u^2 \cdot 2$ times as fast as $x$.

A computer algebra system such as **SymPy** applies these rules mechanically, which makes it a
good way to check your hand calculations:

```python run
import sympy as sp

x = sp.symbols('x')
examples = [x**5, sp.sqrt(x), sp.exp(3*x), sp.log(x**2 + 1),
            x * sp.sin(x), sp.sin(x) / x, (2*x + 1)**3]
for f in examples:
    print(f"d/dx {str(f):<14} = {sp.simplify(sp.diff(f, x))}")
```

Read each line and confirm it with the table. For $\ln(x^2+1)$, the chain rule gives
$\frac{1}{x^2+1} \cdot 2x$. For $\sqrt{x} = x^{1/2}$, the power rule gives
$\tfrac12 x^{-1/2} = \frac{1}{2\sqrt{x}}$.

:::example Differentiate and interpret a product
**Problem.** A web server's throughput (requests handled per second) under a load parameter
$x \ge 0$ is modelled by $f(x) = x^3 e^{-x}$: it rises with load and then collapses as the server
thrashes. Find $f'(x)$, the load at which throughput peaks, and the peak throughput.

**Plan.** Use the product rule with $u = x^3$ and $v = e^{-x}$ (the chain rule gives
$v' = -e^{-x}$). Then set $f'(x) = 0$. Check with SymPy and with a numerical estimate.

**Solution.**

1. $u' = 3x^2$ and $v' = e^{-x} \cdot (-1) = -e^{-x}$.
2. Product rule: $f'(x) = 3x^2 e^{-x} + x^3 (-e^{-x}) = x^2 e^{-x} (3 - x)$.
3. $x^2 \ge 0$ and $e^{-x} > 0$, so the sign of $f'$ is the sign of $3 - x$: positive for
   $0 < x < 3$ (throughput rising) and negative for $x > 3$ (falling).
4. So the peak is at $x = 3$, with $f(3) = 27 e^{-3} \approx 1.344$.

```python run
import sympy as sp
import math

x = sp.symbols('x')
f = x**3 * sp.exp(-x)
print("SymPy f'(x) =", sp.factor(sp.diff(f, x)))
print("stationary points:", sp.solve(sp.diff(f, x), x))
print("peak value f(3) =", float(f.subs(x, 3)))

# numerical check of the slope at x = 2: (3 - 2) * 4 * e^-2
g = lambda t: t**3 * math.exp(-t)
h = 1e-6
print("numerical f'(2) =", (g(2 + h) - g(2 - h)) / (2 * h), " exact:", 4 * math.exp(-2))
```

**Check.** SymPy factors the derivative as $-x^2(x-3)e^{-x}$, the same thing. Its stationary
points are $x = 0$ (where the graph is flat at the origin) and $x = 3$. The numerical slope at
$x = 2$ agrees with $4e^{-2} \approx 0.5413$.
:::

## What the derivative tells you

### Linear approximation

Near a point $x$, a differentiable function looks like its tangent line:

$$
f(x + h) \approx f(x) + f'(x)\, h \qquad \text{for small } h.
$$

This **linear approximation** is the single most useful fact in this module. Gradient descent,
Newton's method, error propagation and automatic differentiation are all built on it. For example,
with $f(x) = \sqrt{x}$ at $x = 100$: $f'(100) = \frac{1}{20}$, so
$\sqrt{101} \approx 10 + \frac{1}{20} = 10.05$. The true value is $10.0499\ldots$

The approximation also answers the training question from the start of the lesson: if a weight
moves by $h$, the loss moves by about $f'(x)\,h$. To make the loss *smaller*, move the weight in
the direction **opposite** to the sign of the derivative. That is gradient descent in one sentence
(lesson 5).

### Increasing, decreasing and stationary points

* If $f'(x) > 0$ on an interval, $f$ is **increasing** there; if $f'(x) < 0$, it is **decreasing**.
* A point where $f'(x) = 0$ is a **stationary point** (or **critical point**). The tangent there is
  horizontal.
* A **local minimum** is a point lower than all nearby points; a **local maximum** is higher. A
  **global** minimum or maximum is lowest or highest over the whole domain.

If $f$ is differentiable, every local minimum or maximum in the interior of the domain is a
stationary point. The converse is false: $f(x) = x^3$ has $f'(0) = 0$ but no minimum or maximum
there; the graph flattens and keeps rising. Such a point is a **stationary inflection point**.

### The second derivative and curvature

The **second derivative** $f''(x)$ is the derivative of $f'$. It measures how the slope itself
changes, which is the **curvature** of the graph:

* $f''(x) > 0$: the slope is increasing, the graph bends upwards like a cup. This is called
  **convex** (locally), a word that becomes central in lesson 6.
* $f''(x) < 0$: the graph bends downwards like a cap (**concave**).

This gives the **second-derivative test** at a stationary point $x^*$ (where $f'(x^*) = 0$):

| $f''(x^*)$ | Conclusion |
|---|---|
| $> 0$ | local minimum |
| $< 0$ | local maximum |
| $= 0$ | the test says nothing; look more closely |

Adding a second-order term to the linear approximation gives the **quadratic approximation**

$$
f(x + h) \approx f(x) + f'(x)\, h + \tfrac12 f''(x)\, h^2,
$$

and at a stationary point the middle term vanishes, which is why the sign of $f''$ decides
whether nearby values are higher or lower. For the server model above,
$f''(3) = -9e^{-3} < 0$, confirming that $x = 3$ is a maximum.

:::example Pricing a subscription
**Problem.** An app sells a subscription. Market research says that at a monthly price of $p$
riyals, about $q(p) = 1000 - 20p$ people subscribe (for $0 \le p \le 50$). Which price maximises
revenue?

**Plan.** Revenue is price times quantity, $R(p) = p(1000 - 20p)$. Differentiate, set the derivative
to zero, classify with $R''$, and check the ends of the interval.

**Solution.**

1. Expand: $R(p) = 1000p - 20p^2$.
2. Differentiate: $R'(p) = 1000 - 40p$. Setting $R'(p) = 0$ gives $p = 25$.
3. Second derivative: $R''(p) = -40 < 0$, so $p = 25$ is a local maximum.
4. Compare with the ends: $R(0) = 0$ and $R(50) = 0$, while $R(25) = 25 \cdot 500 = 12{,}500$.
   So the global maximum on $[0, 50]$ is at $p = 25$, with 500 subscribers.

```python run
import numpy as np

p = np.linspace(0, 50, 5001)          # prices in steps of 0.01
R = p * (1000 - 20 * p)
best = np.argmax(R)
print("best price on the grid:", p[best], " revenue:", R[best])
print("R'(p) at 24, 25, 26:", [1000 - 40 * v for v in (24, 25, 26)])
```

**Check.** A brute-force search over 5001 prices agrees: 25 riyals, 12,500 riyals of revenue. The
derivative is positive just below 25 (raise the price!) and negative just above (lower it!).
**Interpretation.** $R'(p)$ is the *marginal revenue*: raising the price by one riyal from $p = 20$
gains about $R'(20) = 200$ riyals a month.
:::

## Newton's method: derivatives as a tool

Derivatives do not just describe functions; they let you *solve* equations. To find a root of
$g(x) = 0$, start from a guess $x_0$, replace $g$ by its tangent line at $x_0$, and solve that
linear equation instead:

$$
g(x_0) + g'(x_0)(x - x_0) = 0 \quad\Longrightarrow\quad x_1 = x_0 - \frac{g(x_0)}{g'(x_0)}.
$$

Repeat from $x_1$. This is **Newton's method**. Near a simple root it converges
**quadratically**: the number of correct digits roughly doubles each step. Here it computes
$\sqrt 2$ as the root of $g(x) = x^2 - 2$, with $g'(x) = 2x$:

```python run
import math

x = 1.0
for k in range(1, 6):
    x = x - (x * x - 2) / (2 * x)
    print(f"step {k}: x = {x:.16f}   error = {abs(x - math.sqrt(2)):.1e}")
```

The errors go roughly $10^{-1}, 10^{-3}, 10^{-6}, 10^{-12}$, then zero to machine precision.
Hardware and libraries use exactly this iteration to compute square roots and reciprocals.

Newton's method also **optimises**: a minimum of $f$ is a root of $f'$, so apply the iteration to
$g = f'$, giving $x_{k+1} = x_k - f'(x_k) / f''(x_k)$. It jumps to the minimum of the quadratic
approximation at each step. Its weaknesses: it needs $f''$, it can diverge from a bad starting
point, and it will happily converge to a maximum, since it only looks for $f' = 0$.

## Computing derivatives numerically

Sometimes you have a function only as code, perhaps a simulation, with no formula to differentiate.
The definition suggests an estimate: pick a small $h$ and compute the **forward difference**

$$
D_+(h) = \frac{f(x+h) - f(x)}{h}.
$$

A better choice is the **central difference**, which looks both ways:

$$
D_0(h) = \frac{f(x+h) - f(x-h)}{2h}.
$$

How accurate are they? Taylor's expansion $f(x \pm h) = f(x) \pm h f'(x) + \tfrac{h^2}{2} f''(x)
\pm \tfrac{h^3}{6} f'''(x) + \dots$ shows that the forward difference has error about
$\frac{h}{2}|f''(x)|$, proportional to $h$ (**first order**), while in the central difference the
$h^2$ terms cancel, leaving error about $\frac{h^2}{6}|f'''(x)|$ (**second order**). Halve $h$ and
the central error drops by four.

So should you take $h = 10^{-15}$? Try it:

```python run
import numpy as np

x, exact = 1.0, np.cos(1.0)          # d/dx sin x = cos x
print(f"{'h':>8} {'forward error':>14} {'central error':>14}")
for k in range(1, 14):
    h = 10.0 ** (-k)
    fwd = (np.sin(x + h) - np.sin(x)) / h
    cen = (np.sin(x + h) - np.sin(x - h)) / (2 * h)
    print(f"{h:8.0e} {abs(fwd - exact):14.2e} {abs(cen - exact):14.2e}")
```

The error falls, then *rises* again. The culprit is **round-off error**. A double-precision float
holds about 16 significant digits (machine epsilon $\varepsilon \approx 2.2 \times 10^{-16}$).
When $h$ is tiny, $f(x+h)$ and $f(x)$ agree in almost all their digits, and subtracting them
cancels those digits, leaving mostly noise. That noise, of size about $\varepsilon |f(x)|$, is then
divided by $h$, so the round-off error grows like $\varepsilon / h$.

The total error is roughly **truncation + round-off**:

| Method | Total error, roughly | Best $h$ | Best error |
|---|---|---|---|
| Forward | $\frac{h}{2}\lvert f''\rvert + \frac{\varepsilon}{h}$ | about $\sqrt{\varepsilon} \approx 10^{-8}$ | about $10^{-8}$ |
| Central | $\frac{h^2}{6}\lvert f'''\rvert + \frac{\varepsilon}{h}$ | about $\varepsilon^{1/3} \approx 10^{-5}$ | about $10^{-11}$ |

That matches the table you just printed: forward differences bottom out near $10^{-8}$ and central
differences near $10^{-11}$, both far from the 16 digits a float can hold. Numerical derivatives
are a fine *check*, but a poor engine for training a model with a million parameters, which would
also need a million extra function evaluations per gradient.

## Three ways to get a derivative

You now know two ways to get a derivative from a computer, and lesson 4 adds a third:

| Method | How | Strength | Weakness |
|---|---|---|---|
| **Symbolic** | apply the rules to a formula (SymPy) | exact formula | needs a formula; expressions can blow up in size |
| **Numerical** | finite differences | works on any code | inexact; one extra evaluation per input |
| **Automatic** | apply the rules to every operation as the program runs | exact to round-off; cheap | needs a special implementation (lessons 3 and 4) |

The size problem of symbolic differentiation is real. Differentiate a function that is built by
repeated composition, and the formula balloons, because the product and chain rules copy
subexpressions:

```python run
import sympy as sp

x = sp.symbols('x')
f = x
for k in range(1, 7):
    f = sp.sin(f) * f           # apply the same step again and again
    d = sp.diff(f, x)
    print(f"depth {k}: f has {sp.count_ops(f):3d} operations, f' has {sp.count_ops(d):5d}")
```

The function grows linearly with depth, but its derivative formula grows much faster. A program
that *computes* the derivative step by step, reusing intermediate values, needs only a constant
amount of extra work per operation. That is the idea behind automatic differentiation, and the
reason the next three lessons exist.

:::warning Common mistakes
1. **Forgetting the inner derivative.** $\frac{d}{dx} e^{3x} = 3e^{3x}$, not $e^{3x}$; and
   $\frac{d}{dx}\sin(x^2) = 2x\cos(x^2)$. Whenever the argument is not plain $x$, the chain rule
   adds a factor.
2. **Treating $f'(x) = 0$ as "minimum".** A stationary point may be a minimum, a maximum or neither
   ($x^3$ at 0). Classify it, and on a closed interval also check the end points.
3. **Using degrees.** $\frac{d}{dx}\sin x = \cos x$ only for radians. NumPy and Python's `math`
   use radians.
4. **Dividing by $2h$ in the forward difference** (or by $h$ in the central one). Match the
   denominator to the distance between the two sample points.
5. **Making $h$ as small as possible.** Below about $10^{-8}$ (forward) or $10^{-5}$ (central),
   round-off makes the estimate worse, not better.
6. **Product rule as "derivative of each factor".** $(fg)' \neq f'g'$. Check: $(x \cdot x)' = 2x$,
   but $1 \cdot 1 = 1$.
:::

:::quiz Quick check
- q: 'If $f(x) = \ln(1 + x^2)$, what is $f''(1)$?'
  options: ['$\tfrac12$', '$1$', '$\ln 2$', '$2$']
  answer: B
  solution: |
    1. Outer function $\ln u$ has derivative $\frac{1}{u}$; inner function $u = 1 + x^2$ has derivative $2x$.
    2. Chain rule: $f'(x) = \frac{2x}{1 + x^2}$.
    3. At $x = 1$: $\frac{2}{2} = 1$, so **B**.
    4. A forgets the factor $2x$ from the inner derivative. C is $f(1)$, the value, not the slope. D forgets to divide by $1 + x^2$.
- q: 'At a point $x^*$ we have $f''(x^*) = 0$ and $f''''(x^*) = -3$. What do you know?'
  options: ['$x^*$ is a local minimum', '$x^*$ is a local maximum', '$x^*$ is a stationary inflection point', 'Nothing: the test is inconclusive']
  answer: B
  solution: |
    1. $f'(x^*) = 0$, so $x^*$ is a stationary point.
    2. The second derivative is negative, so the graph bends downwards (like a cap) there.
    3. By the second-derivative test, $x^*$ is a **local maximum** (B).
    4. A would need $f'' > 0$. C and D apply only when $f''(x^*) = 0$.
- q: 'You estimate $f''(x)$ with the central difference. Which change of $h$ cuts the *truncation* error by a factor of about 100?'
  options: ['Divide $h$ by 10', 'Divide $h$ by 100', 'Multiply $h$ by 10', 'Divide $h$ by $\sqrt{10}$']
  answer: A
  solution: |
    1. The central difference has truncation error about $\frac{h^2}{6}|f'''(x)|$, proportional to $h^2$.
    2. Dividing $h$ by 10 divides $h^2$ by 100: answer **A**.
    3. B would cut it by $10^4$ (if round-off allowed), C makes it 100 times worse, and D cuts it only by 10.
- q: 'Which statements are true? Select all that apply.'
  type: multi
  options: ['Every local minimum of a differentiable function, inside its domain, is a stationary point', 'Every stationary point is a local minimum or a local maximum', 'Forward differences with $h = 10^{-14}$ are more accurate than with $h = 10^{-8}$', 'Newton''s method for minimisation may converge to a maximum']
  answer: [A, D]
  solution: |
    1. A is true: at an interior local minimum the tangent must be horizontal, so $f' = 0$.
    2. B is false: $x^3$ has a stationary point at 0 that is neither.
    3. C is false: at $h = 10^{-14}$ round-off error, about $\varepsilon / h \approx 10^{-2}$, swamps the result; $10^{-8}$ is near the best step.
    4. D is true: Newton's method solves $f'(x) = 0$, and a maximum also has $f' = 0$.
    5. So the answer is **A and D**.
:::

## Exercises

:::exercise [easy] A central-difference function
Write `central_diff(f, x, h=1e-5)` that returns the central-difference estimate of $f'(x)$.

```python starter
def central_diff(f, x, h=1e-5):
    # your code here
    pass
```

```python tests
import math
assert abs(central_diff(lambda t: t**2, 3.0) - 6.0) < 1e-8, "d/dx x^2 at 3 is 6"
assert abs(central_diff(math.sin, 1.0) - math.cos(1.0)) < 1e-9, "d/dx sin x is cos x"
assert abs(central_diff(math.exp, 0.0) - 1.0) < 1e-9, "d/dx e^x at 0 is 1"
assert abs(central_diff(lambda t: t**3, 2.0, h=0.1) - 12.01) < 1e-9, "with h = 0.1 the estimate for x^3 at 2 is 12.01"
```

:::solution
```python
def central_diff(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)
```
The two sample points are $2h$ apart, so the difference is divided by $2h$. The last test is
exact arithmetic: $\frac{2.1^3 - 1.9^3}{0.2} = 12 + h^2 = 12.01$, showing the $h^2$ truncation error
of the central difference for a cubic (whose $f''' = 6$ gives $\frac{h^2}{6} \cdot 6 = h^2$).
:::
:::

:::exercise [easy] Differentiate a polynomial
A polynomial $c_0 + c_1 x + c_2 x^2 + \dots + c_n x^n$ is stored as the list `[c0, c1, ..., cn]`.
Write `poly_deriv(coeffs)` that returns the coefficient list of its derivative. The derivative of a
constant is `[0]`.

```python starter
def poly_deriv(coeffs):
    # your code here
    pass
```

```python tests
assert poly_deriv([5, 3, 2]) == [3, 4], "5 + 3x + 2x^2 -> 3 + 4x"
assert poly_deriv([1, 0, 0, 1]) == [0, 0, 3], "1 + x^3 -> 3x^2"
assert poly_deriv([7]) == [0], "a constant has derivative 0"
assert poly_deriv([0, 1]) == [1], "x -> 1"
```

:::solution
```python
def poly_deriv(coeffs):
    if len(coeffs) <= 1:
        return [0]
    return [k * coeffs[k] for k in range(1, len(coeffs))]
```
By the power rule, the term $c_k x^k$ becomes $k c_k x^{k-1}$, so the coefficient that lands in
position $k - 1$ is $k c_k$. The constant term disappears, which is why the list gets one shorter.
:::
:::

:::exercise [medium] Newton's method
Write `newton(g, dg, x0, tol=1e-12, max_iter=50)` that applies Newton's method to find a root of
`g`, given its derivative `dg`. Stop when the step size $|x_{k+1} - x_k|$ is below `tol`, and return
the final $x$. Raise `ZeroDivisionError` if `dg` is exactly zero at some iterate.

```python starter
def newton(g, dg, x0, tol=1e-12, max_iter=50):
    # your code here
    pass
```

```python tests
import math
r = newton(lambda x: x*x - 2, lambda x: 2*x, 1.0)
assert abs(r - math.sqrt(2)) < 1e-14, "should find sqrt(2)"
r = newton(lambda x: math.cos(x) - x, lambda x: -math.sin(x) - 1, 1.0)
assert abs(math.cos(r) - r) < 1e-14, "should solve cos x = x"
r = newton(lambda x: x**3 - 2*x - 5, lambda x: 3*x**2 - 2, 2.0)
assert abs(r - 2.0945514815423265) < 1e-12, "Newton's own example: root near 2.0946"
try:
    newton(lambda x: x*x + 1, lambda x: 2*x, 0.0)
    assert False, "dg(0) = 0 should raise ZeroDivisionError"
except ZeroDivisionError:
    pass
```

:::hint
Loop up to `max_iter` times. In each pass compute `d = dg(x)`, raise if it is 0, form
`x_new = x - g(x) / d`, and return `x_new` if it moved less than `tol`.
:::

:::solution
```python
def newton(g, dg, x0, tol=1e-12, max_iter=50):
    x = x0
    for _ in range(max_iter):
        d = dg(x)
        if d == 0:
            raise ZeroDivisionError("zero derivative at x = %r" % x)
        x_new = x - g(x) / d
        if abs(x_new - x) < tol:
            return x_new
        x = x_new
    return x
```
Each step replaces $g$ by its tangent line and jumps to where that line crosses zero. The cubic
$x^3 - 2x - 5$ is the example Isaac Newton himself used. A zero derivative means the tangent is
horizontal and never crosses zero, so the method cannot continue; for $x^2 + 1$, which has no real
root at all, that happens at the very first step.
:::
:::

:::exercise [medium] Stationary points of a cubic
Write `stationary_points(a, b, c, d)` for the cubic $p(x) = ax^3 + bx^2 + cx + d$ with $a \ne 0$.
Return a list of `(x, kind)` pairs sorted by `x`, where `kind` is `"min"`, `"max"` or `"flat"`
(the second derivative is zero). Return an empty list if there are no stationary points.

```python starter
import math

def stationary_points(a, b, c, d):
    # your code here
    pass
```

```python tests
def close(got, want):
    return len(got) == len(want) and all(abs(g[0] - w[0]) < 1e-9 and g[1] == w[1] for g, w in zip(got, want))
assert close(stationary_points(1, 0, -3, 0), [(-1, "max"), (1, "min")]), "x^3 - 3x"
assert close(stationary_points(-2, 0, 6, 1), [(-1, "min"), (1, "max")]), "-2x^3 + 6x + 1"
assert close(stationary_points(1, 0, 0, 5), [(0, "flat")]), "x^3 + 5"
assert stationary_points(1, 0, 1, 0) == [], "x^3 + x has none"
assert close(stationary_points(1, -6, 9, 0), [(1, "max"), (3, "min")]), "x^3 - 6x^2 + 9x"
```

:::hint
$p'(x) = 3ax^2 + 2bx + c$ is a quadratic: use its discriminant $\Delta = (2b)^2 - 4(3a)c$.
$p''(x) = 6ax + 2b$ classifies each root. If $\Delta = 0$ the single root has $p'' = 0$.
:::

:::solution
```python
import math

def stationary_points(a, b, c, d):
    A, B, C = 3 * a, 2 * b, c            # p'(x) = A x^2 + B x + C
    disc = B * B - 4 * A * C
    if disc < 0:
        return []
    if disc == 0:
        return [(-B / (2 * A), "flat")]
    r = math.sqrt(disc)
    out = []
    for x in sorted([(-B - r) / (2 * A), (-B + r) / (2 * A)]):
        second = 6 * a * x + 2 * b
        out.append((x, "min" if second > 0 else "max"))
    return out
```
Stationary points are roots of $p'$. With two distinct roots, $p''$ is a straight line that
crosses zero exactly halfway between them, so it is nonzero at both and the second-derivative test
always decides. With a double root, that root is exactly where $p''$ crosses zero, so it is a
stationary inflection point like the one of $x^3$. (Comparing `disc == 0` for floats is fine here
because the tests use integers; in real code you would allow a tolerance.)
:::
:::

:::exercise [hard] The complex-step derivative
There is a way to get numerical derivatives with **no** cancellation error. If $f$ is built from
operations that also work on complex numbers, then for tiny real $h$

$$
f'(x) \approx \frac{\operatorname{Im} f(x + ih)}{h}.
$$

Write `complex_step(f, x, h=1e-20)` that returns this estimate, then use the Taylor series of
$f(x + ih)$ to explain why `h` can be as small as $10^{-20}$ here but not in a finite difference.

```python starter
def complex_step(f, x, h=1e-20):
    # your code here
    pass
```

```python tests
import numpy as np
f = lambda z: np.exp(z) * np.sin(z)
exact = np.exp(1.0) * (np.sin(1.0) + np.cos(1.0))
assert abs(complex_step(f, 1.0) - exact) < 1e-14 * abs(exact), "should match to machine precision"
g = lambda z: z**3 / (1 + z**2)
assert abs(complex_step(g, 2.0) - (3*4*5 - 8*4) / 25) < 1e-14, "quotient rule check at x = 2"
assert isinstance(complex_step(f, 1.0), float), "return a real float"
```

:::hint
`complex(x, h)` or `x + 1j * h` builds the complex number. `.imag` takes the imaginary part; wrap
the result in `float(...)`. For the explanation, expand $f(x + ih) = f(x) + ih f'(x) - \frac{h^2}{2}
f''(x) - \dots$ and compare its imaginary part with the formula.
:::

:::solution
```python
def complex_step(f, x, h=1e-20):
    return float(f(x + 1j * h).imag / h)
```
Taylor's expansion with a purely imaginary step is

$$
f(x + ih) = f(x) + ih f'(x) - \frac{h^2}{2} f''(x) - \frac{ih^3}{6} f'''(x) + \dots
$$

The real terms are $f(x) - \frac{h^2}{2}f''(x) + \dots$ and the imaginary terms are
$h f'(x) - \frac{h^3}{6} f'''(x) + \dots$, so $\operatorname{Im} f(x + ih) / h = f'(x) + O(h^2)$.
The derivative is read off directly: there is **no subtraction** of two nearly equal numbers, so
there is no cancellation, and we can shrink $h$ until the $h^2$ error is far below machine
precision. A finite difference must subtract $f(x+h) - f(x)$, which loses about $\varepsilon/h$
to round-off. The complex step is used in aerospace engineering to check gradients; it is a
cousin of the dual numbers you will meet in lesson 4.
:::
:::

:::exercise [hard] Richardson extrapolation
The central difference $C(h)$ has error $a h^2 + b h^4 + \dots$ for constants $a, b$ that depend on
$f$ and $x$. Combine $C(h)$ and $C(h/2)$ to cancel the $h^2$ term. Write `richardson(f, x, h)`
returning the combined estimate, which should have error proportional to $h^4$.

```python starter
def richardson(f, x, h):
    # your code here
    pass
```

```python tests
import math
C = lambda f, x, h: (f(x + h) - f(x - h)) / (2 * h)
ex = math.cos(1.0)
e_central = abs(C(math.sin, 1.0, 0.1) - ex)
e_rich = abs(richardson(math.sin, 1.0, 0.1) - ex)
assert e_rich < 1e-6, f"Richardson error {e_rich} should be below 1e-6 at h = 0.1"
assert e_rich < e_central / 1000, "should beat the plain central difference by far"
r1 = abs(richardson(math.exp, 0.0, 0.2) - 1)
r2 = abs(richardson(math.exp, 0.0, 0.1) - 1)
assert 12 < r1 / r2 < 20, f"halving h should cut the error by about 16, got {r1 / r2}"
```

:::hint
$C(h) \approx f' + a h^2$ and $C(h/2) \approx f' + a h^2 / 4$. Find numbers $\alpha$ and $\beta$ with
$\alpha + \beta = 1$ such that $\alpha C(h) + \beta C(h/2)$ has no $h^2$ term.
:::

:::solution
```python
def richardson(f, x, h):
    def C(step):
        return (f(x + step) - f(x - step)) / (2 * step)
    return (4 * C(h / 2) - C(h)) / 3
```
Write $C(h) = f' + a h^2 + b h^4$ and $C(h/2) = f' + \frac{a h^2}{4} + \frac{b h^4}{16}$. Then
$4C(h/2) - C(h) = 3f' + 0 \cdot a h^2 - \frac{3}{4} b h^4$, so dividing by 3 leaves
$f' - \frac{b h^4}{4}$: the $h^2$ term has gone and the error is fourth order. With $h = 0.1$ the
error for $\sin$ at 1 falls from about $9 \times 10^{-4}$ to about $10^{-7}$, and halving $h$ divides
it by about $2^4 = 16$. This trick, **Richardson extrapolation**, is used throughout numerical
computing, for example in Romberg integration.
:::
:::

:::summary
- The **derivative** $f'(x) = \lim_{h\to 0} \frac{f(x+h) - f(x)}{h}$ is the instantaneous rate of change of $f$ and the slope of its tangent line.
- A few basic derivatives plus the **linearity, product, quotient and chain rules** differentiate any formula; SymPy checks your work.
- The **linear approximation** $f(x+h) \approx f(x) + f'(x)h$ says which way to move $x$ to decrease $f$: the idea behind gradient descent.
- **Stationary points** have $f'(x) = 0$; the **second derivative** (curvature) classifies them as minima ($f'' > 0$) or maxima ($f'' < 0$). Check end points too.
- **Newton's method** $x_{k+1} = x_k - g(x_k)/g'(x_k)$ solves equations with quadratic convergence; applied to $f'$ it optimises.
- **Numerical derivatives** trade truncation error against round-off: central differences are second order and best near $h \approx 10^{-5}$, giving about 11 digits.
- Derivatives can be computed **symbolically, numerically or automatically**; automatic differentiation is exact and cheap, and is where this module is heading.
:::
