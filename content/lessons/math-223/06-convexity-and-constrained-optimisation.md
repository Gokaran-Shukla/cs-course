---
title: "Convexity and constrained optimisation"
minutes: 90
objectives:
  - "Define convex sets and convex functions, and test convexity with the chord, tangent and Hessian conditions"
  - "Explain why every local minimum of a convex function is global, and recognise common convex and non-convex losses"
  - "Solve equality-constrained problems with Lagrange multipliers, including as a linear KKT system"
  - "State and apply the KKT conditions for inequality constraints, and interpret a multiplier as a sensitivity"
  - "Implement projected gradient descent for simple constraint sets"
---

Gradient descent stops wherever the gradient vanishes. On the bumpy loss of a neural network that
might be a poor local minimum, a saddle, or a great solution, and in general you cannot tell which.
Yet for linear regression, logistic regression and support vector machines, software reports "the
optimum" with complete confidence. What do those problems have that a neural network lacks? And real
problems come with rules attached: a budget cannot be exceeded, probabilities must be non-negative and
sum to 1, a server cannot run above 100% load. How do you minimise when the gradient points somewhere
you are not allowed to go? This lesson answers both questions. The first answer is **convexity**; the
second is **Lagrange multipliers** and their generalisation, the **KKT conditions**.

## Convex sets and convex functions

A set $C \subseteq \mathbb{R}^n$ is **convex** if the straight segment between any two of its points
stays inside it: for all $\mathbf{x}, \mathbf{y} \in C$ and all $\theta \in [0, 1]$,
$\theta\mathbf{x} + (1 - \theta)\mathbf{y} \in C$. A disc, a box, a half-plane and the set of probability
vectors are convex; a ring (an annulus) and a crescent are not.

:::definition Convex function
A function $f$ defined on a convex set is **convex** if, for all $\mathbf{x}, \mathbf{y}$ and all
$\theta \in [0, 1]$,

$$
f\big(\theta\mathbf{x} + (1 - \theta)\mathbf{y}\big) \le \theta f(\mathbf{x}) + (1 - \theta) f(\mathbf{y}).
$$

In words: the **chord** joining two points of the graph never dips below the graph. The function is
**strictly convex** if the inequality is strict whenever $\mathbf{x} \ne \mathbf{y}$ and $0 < \theta < 1$.
:::

The picture makes it concrete. On the left the chord between $x = -1.2$ and $x = 1.2$ runs above the
graph; on the right the graph has a hump in the middle and rises above the chord:

```python run
import numpy as np
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 2, figsize=(9, 3.5))
xs = np.linspace(-1.8, 1.8, 300)
for ax, f, name in [(axes[0], lambda x: x ** 2 + 0.5 * x, "convex: x^2 + x/2"),
                    (axes[1], lambda x: x ** 4 - 3 * x ** 2 + 1, "not convex: x^4 - 3x^2 + 1")]:
    a, b = -1.2, 1.2
    ax.plot(xs, f(xs), label="graph")
    ax.plot([a, b], [f(a), f(b)], "o--", label="chord")
    ax.set_title(name); ax.legend()
    mid = (a + b) / 2
    print(f"{name}: f(midpoint) = {f(mid):.3f}, chord at midpoint = {(f(a) + f(b)) / 2:.3f}")
plt.tight_layout(); plt.show()
```

For differentiable functions there are two equivalent tests that are easier to use:

* **Tangent (first-order) condition.** $f$ is convex if and only if every tangent plane lies below the
  graph: $f(\mathbf{y}) \ge f(\mathbf{x}) + \nabla f(\mathbf{x})^\top(\mathbf{y} - \mathbf{x})$ for all
  $\mathbf{x}, \mathbf{y}$. The linear approximation of lesson 2 is a global *under*-estimate.
* **Curvature (second-order) condition.** A twice-differentiable $f$ is convex if and only if its Hessian
  is **positive semidefinite** everywhere: all eigenvalues $\ge 0$. If the Hessian satisfies
  $\nabla^2 f \succeq \mu I$ for some $\mu > 0$ (all eigenvalues at least $\mu$), $f$ is **strongly
  convex**.

In one dimension the second condition is just $f''(x) \ge 0$: $x^2$, $e^x$, $|x|$ (which has no
second derivative at 0 but passes the chord test) and $-\ln x$ for $x > 0$ are convex; $x^3$ and
$\sin x$ are not.

The reason convexity matters fits in one line of the tangent condition. If $\nabla f(\mathbf{x}^\star) = \mathbf{0}$,
then $f(\mathbf{y}) \ge f(\mathbf{x}^\star) + \mathbf{0}^\top(\mathbf{y} - \mathbf{x}^\star) = f(\mathbf{x}^\star)$ for
every $\mathbf{y}$.

:::theorem No bad minima
For a convex function, **every stationary point is a global minimum**, and every local minimum is a
global minimum. The set of minimisers is convex, and a strictly convex function has at most one
minimiser.
:::

:::proof
The first claim is the line above. For the second, suppose $\mathbf{x}$ is a local minimum but some
$\mathbf{y}$ has $f(\mathbf{y}) < f(\mathbf{x})$. Points $\mathbf{z}_\theta = \theta\mathbf{y} + (1 - \theta)\mathbf{x}$
with small $\theta > 0$ are arbitrarily close to $\mathbf{x}$, and by convexity
$f(\mathbf{z}_\theta) \le \theta f(\mathbf{y}) + (1 - \theta)f(\mathbf{x}) < f(\mathbf{x})$, contradicting local
minimality. If two points minimise $f$, convexity gives every point between them a value no larger, so
the whole segment minimises; strict convexity would make the midpoint strictly smaller, a contradiction.
:::

So for a convex function, "the gradient is zero" is a certificate of global optimality, and gradient
descent cannot get trapped. It also comes with guarantees on the speed. If $f$ is convex and $L$-smooth
(lesson 5) with minimiser $\mathbf{x}^\star$, gradient descent with $\eta = 1/L$ satisfies

$$
f(\mathbf{x}_k) - f(\mathbf{x}^\star) \le \frac{L\,\lVert\mathbf{x}_0 - \mathbf{x}^\star\rVert^2}{2k},
$$

and if $f$ is also $\mu$-strongly convex the distance to the minimiser shrinks geometrically, like
$(1 - \mu/L)^{k}$. Here $L/\mu$ plays the role of the condition number from lesson 5. Nesterov's
*Lectures on Convex Optimization* proves both bounds; Boyd and Vandenberghe's *Convex Optimization*,
chapter 9, treats the strongly convex case.

## Recognising convex functions

Checking the definition directly is tedious. In practice you build convex functions from known ones
with rules that preserve convexity:

| Rule | Example |
|---|---|
| Affine functions $\mathbf{a}^\top\mathbf{x} + b$ are convex (and concave) | a linear model's output |
| Every norm $\lVert\mathbf{x}\rVert$ is convex | $\lVert\mathbf{w}\rVert_1$, $\lVert\mathbf{w}\rVert_2$ |
| Non-negative weighted sums of convex functions are convex | loss + $\lambda \times$ regulariser |
| Convex function of an affine map: $f(A\mathbf{x} + \mathbf{b})$ | $\lVert A\mathbf{x} - \mathbf{b}\rVert^2$ |
| Pointwise maximum of convex functions | hinge loss $\max(0, 1 - y\,\mathbf{w}^\top\mathbf{x})$ |
| $\ln\sum_i e^{x_i}$ (log-sum-exp) is convex | the softmax cross-entropy loss |

With these rules you can read off at a glance that least squares, ridge regression, lasso, logistic
regression and the support vector machine all have convex losses. That is why their solvers can
promise the global optimum.

What breaks convexity? Products of parameters, and compositions of nonlinearities with parameters on
both sides. A neural network multiplies weights of one layer by weights of the next, and that alone is
enough, as the next example shows.

:::example Convex or not?
**Problem.** (1) Show that the logistic-regression loss
$L(\mathbf{w}) = \frac1N\sum_i \big(\ln(1 + e^{z_i}) - y_i z_i\big)$ with $z_i = \mathbf{x}_i^\top\mathbf{w}$ is
convex. (2) Show that the loss of the smallest possible neural network,
$\ell(a, b) = \big(b\tanh(a x) - y\big)^2$ with one input $x = 1$ and target $y = 1$, is not.

**Plan.** For (1), compute the Hessian and show it is positive semidefinite. For (2), use the network's
symmetry to find two minimisers whose midpoint is worse, which breaks the chord test.

**Solution.**

1. For one example, $\frac{d}{dz}\big(\ln(1 + e^z) - yz\big) = \sigma(z) - y$ and the second derivative is
   $\sigma(z)\big(1 - \sigma(z)\big) > 0$. By the chain rule through the affine map $z = \mathbf{x}^\top\mathbf{w}$,
   the Hessian is $\frac1N\sum_i \sigma(z_i)\big(1 - \sigma(z_i)\big)\,\mathbf{x}_i\mathbf{x}_i^\top = \frac1N X^\top D X$
   with $D$ diagonal and positive.
2. For any vector $\mathbf{v}$, $\mathbf{v}^\top X^\top D X\mathbf{v} = \sum_i D_{ii}(X\mathbf{v})_i^2 \ge 0$. So the
   Hessian is positive semidefinite everywhere and $L$ is convex.
3. For the network: $\tanh$ is odd, so $\ell(-a, -b) = \ell(a, b)$. The point $a = 1$,
   $b = 1/\tanh 1 \approx 1.313$ has $b\tanh a = 1$, so $\ell = 0$, a global minimum; by symmetry so
   does $(-1, -1.313)$.
4. Their midpoint is $(0, 0)$, where $\ell = (0 - 1)^2 = 1$. The chord between two points of height 0
   passes at height 0 above $(0, 0)$, below the graph's height 1, so $\ell$ is not convex.

```python run
import numpy as np

rng = np.random.default_rng(0)
X = np.column_stack([np.ones(50), rng.normal(size=(50, 2))])
sig = lambda z: 1 / (1 + np.exp(-z))
for trial in range(3):
    w = rng.normal(size=3) * 3                      # a random point
    p = sig(X @ w)
    H = X.T @ np.diag(p * (1 - p)) @ X / len(X)
    print("logistic Hessian eigenvalues:", np.round(np.linalg.eigvalsh(H), 5))

loss = lambda a, b: (b * np.tanh(a * 1.0) - 1.0) ** 2
m1, m2 = np.array([1.0, 1 / np.tanh(1.0)]), np.array([-1.0, -1 / np.tanh(1.0)])
mid = (m1 + m2) / 2
print("network loss at the two minima:", loss(*m1), loss(*m2))
print("network loss at their midpoint:", loss(*mid))
```

**Check.** The logistic Hessian's eigenvalues are all non-negative at every point tried, as the proof
says they must be (a numerical check can only support convexity; one counterexample, as in part 2,
refutes it). The network's loss is 0 at both minima and 1 halfway between. Every hidden layer has such
symmetries (swap two neurons, or flip signs through an odd activation), so neural-network losses are
never convex, and their training relies on gradient descent working well in practice rather than on a
guarantee.
:::

## Equality constraints and Lagrange multipliers

Now add constraints. Start with one equality: minimise $f(\mathbf{x})$ subject to $h(\mathbf{x}) = 0$.
Picture the level curves of $f$ and the curve $h = 0$. Walking along the constraint curve, you are at a
minimum when you cannot go further downhill without leaving the curve, which happens exactly when the
constraint curve is **tangent** to a level curve of $f$. Tangent curves have parallel normals, and the
normals are the gradients (lesson 2). So at a constrained optimum

$$
\nabla f(\mathbf{x}^\star) + \nu\,\nabla h(\mathbf{x}^\star) = \mathbf{0}
$$

for some number $\nu$, the **Lagrange multiplier**. If $\nabla f$ had any component along the
constraint curve, you could slide that way and decrease $f$.

The condition is neatly packaged by the **Lagrangian** $\mathcal{L}(\mathbf{x}, \nu) = f(\mathbf{x}) + \nu\,h(\mathbf{x})$:
setting its gradient with respect to $\mathbf{x}$ to zero gives the parallel-gradient condition, and
setting its derivative with respect to $\nu$ to zero gives back $h(\mathbf{x}) = 0$. With several
equality constraints $h_j(\mathbf{x}) = 0$ you get one multiplier each, and
$\nabla f + \sum_j \nu_j \nabla h_j = \mathbf{0}$.

The most useful case is a quadratic objective with linear constraints: minimise
$\frac12\mathbf{x}^\top Q\mathbf{x} + \mathbf{c}^\top\mathbf{x}$ subject to $A\mathbf{x} = \mathbf{b}$. The
conditions $Q\mathbf{x} + \mathbf{c} + A^\top\boldsymbol\nu = \mathbf{0}$ and $A\mathbf{x} = \mathbf{b}$ form one
linear system, the **KKT system**:

$$
\begin{pmatrix} Q & A^\top \\ A & 0 \end{pmatrix}
\begin{pmatrix} \mathbf{x} \\ \boldsymbol\nu \end{pmatrix}
=
\begin{pmatrix} -\mathbf{c} \\ \mathbf{b} \end{pmatrix}.
$$

So equality-constrained least squares is no harder than solving linear equations (math-221).

:::example Combining three noisy sensors
**Problem.** Three sensors measure the same quantity with errors of variances 4, 2 and 3, and the errors
are correlated with covariance matrix

$$
\Sigma = \begin{pmatrix} 4 & 1 & 0.5 \\ 1 & 2 & 0.8 \\ 0.5 & 0.8 & 3 \end{pmatrix}.
$$

You combine them as $\hat\theta = \mathbf{w}^\top\mathbf{m}$ with weights summing to 1 (so the estimate is
unbiased). The error variance is $\mathbf{w}^\top\Sigma\mathbf{w}$ (math-222). Which weights minimise it?

**Plan.** Minimise $f(\mathbf{w}) = \mathbf{w}^\top\Sigma\mathbf{w}$ subject to $h(\mathbf{w}) = \mathbf{1}^\top\mathbf{w} - 1 = 0$
with a Lagrange multiplier, then check numerically with SciPy's constrained solver.

**Solution.**

1. $\nabla f = 2\Sigma\mathbf{w}$ and $\nabla h = \mathbf{1}$, so the condition is $2\Sigma\mathbf{w} + \nu\mathbf{1} = \mathbf{0}$,
   giving $\mathbf{w} = -\frac{\nu}{2}\Sigma^{-1}\mathbf{1}$: the weights are proportional to $\Sigma^{-1}\mathbf{1}$.
2. The constraint fixes the scale: $\mathbf{w}^\star = \dfrac{\Sigma^{-1}\mathbf{1}}{\mathbf{1}^\top\Sigma^{-1}\mathbf{1}}$.
3. Substituting, the minimum variance is $1 / (\mathbf{1}^\top\Sigma^{-1}\mathbf{1})$. Since $\Sigma$ is
   positive definite, $f$ is convex and the constraint is affine, so this stationary point is the
   global minimum.

```python run
import numpy as np
from scipy.optimize import minimize

S = np.array([[4.0, 1.0, 0.5], [1.0, 2.0, 0.8], [0.5, 0.8, 3.0]])
one = np.ones(3)
u = np.linalg.solve(S, one)                       # Sigma^{-1} 1, without forming the inverse
w = u / (one @ u)
print("Lagrange weights:", np.round(w, 5), " variance:", round(w @ S @ w, 5))
print("1 / (1' S^-1 1)  =", round(1 / (one @ u), 5))
print("equal weights variance:", round(one @ S @ one / 9, 5), "  best single sensor:", S.diagonal().min())
nu = -(2 * S @ w)[0]                              # from 2 S w + nu 1 = 0
print("multiplier nu =", round(nu, 5), " (every component of 2 S w equals -nu:", np.round(2 * S @ w, 5), ")")

res = minimize(lambda v: v @ S @ v, one / 3, method="SLSQP",
               constraints=[{"type": "eq", "fun": lambda v: v.sum() - 1}], tol=1e-12)
print("SciPy SLSQP weights:", np.round(res.x, 5))
```

**Check.** The weights $(0.195, 0.492, 0.313)$ agree with SciPy's solver and give variance $1.429$,
better than equal weights ($1.511$) and better than the best single sensor ($2$). The most precise
sensor gets the largest weight, as you would expect. All components of $2\Sigma\mathbf{w}$ are equal,
which is exactly the Lagrange condition: the gradient is parallel to $\mathbf{1}$, the normal of the
constraint.
:::

## Inequality constraints: the KKT conditions

Most real constraints are inequalities: minimise $f(\mathbf{x})$ subject to $g_i(\mathbf{x}) \le 0$ for
$i = 1, \dots, m$ (and possibly equalities $h_j(\mathbf{x}) = 0$). At the optimum each inequality is either
**active** ($g_i = 0$: you are pressed against that wall) or **inactive** ($g_i < 0$: it does not matter
locally). An inactive constraint behaves as if it were absent; an active one behaves like an equality,
with one extra twist: its multiplier must have the right sign, because the wall can only push you
*back* into the allowed region, never pull you out.

:::important The Karush-Kuhn-Tucker (KKT) conditions
At an optimum $\mathbf{x}^\star$ of a well-behaved problem there are multipliers $\mu_i$ and $\nu_j$ with

1. **Stationarity:** $\nabla f(\mathbf{x}^\star) + \sum_i \mu_i \nabla g_i(\mathbf{x}^\star) + \sum_j \nu_j \nabla h_j(\mathbf{x}^\star) = \mathbf{0}$.
2. **Primal feasibility:** $g_i(\mathbf{x}^\star) \le 0$ and $h_j(\mathbf{x}^\star) = 0$.
3. **Dual feasibility:** $\mu_i \ge 0$.
4. **Complementary slackness:** $\mu_i\,g_i(\mathbf{x}^\star) = 0$ for every $i$: an inactive constraint has $\mu_i = 0$.

For a **convex problem** ($f$ and every $g_i$ convex, every $h_j$ affine) that has a strictly feasible
point (**Slater's condition**), the KKT conditions are both necessary and sufficient: any point that
satisfies them is a global optimum.
:::

The multipliers have a valuable meaning. If you relax constraint $i$ to $g_i(\mathbf{x}) \le \delta$, the
optimal value changes by about $-\mu_i\,\delta$. So $\mu_i$ is the **price** of the constraint: how much
better you could do per unit of extra room. A multiplier of 0 says the constraint costs nothing.

:::example A constraint that bites
**Problem.** Minimise $f(x, y) = (x - 3)^2 + (y - 2)^2$ subject to $x + y \le 2$. Find the optimum and
the multiplier, and check the multiplier's meaning as a price.

**Plan.** Write $g(x, y) = x + y - 2 \le 0$. Try the case where the constraint is inactive; if that
fails, try the active case.

**Solution.**

1. **Inactive case** ($\mu = 0$): stationarity gives $\nabla f = \mathbf{0}$, so $(x, y) = (3, 2)$. But
   $3 + 2 = 5 > 2$ is infeasible, so this case is impossible.
2. **Active case** ($x + y = 2$): stationarity says $2(x - 3) + \mu = 0$ and $2(y - 2) + \mu = 0$, so
   $x - 3 = y - 2$, that is $x = y + 1$. With $x + y = 2$: $y = 0.5$, $x = 1.5$.
3. Then $\mu = -2(1.5 - 3) = 3 \ge 0$, so dual feasibility holds. The problem is convex and, for
   example, $(0, 0)$ is strictly feasible, so $(1.5, 0.5)$ is the global optimum, with $f = 4.5$.
4. **Price check.** With the constraint $x + y \le 2 + \delta$ the optimum is the closest point to $(3, 2)$
   on the line $x + y = 2 + \delta$, at squared distance $(3 - \delta)^2/2$. Its derivative at
   $\delta = 0$ is $-3 = -\mu$, as promised.

```python run
import numpy as np
from scipy.optimize import minimize

f = lambda p: (p[0] - 3) ** 2 + (p[1] - 2) ** 2
def solve(limit):
    cons = [{"type": "ineq", "fun": lambda p: limit - p[0] - p[1]}]   # SciPy wants fun >= 0
    return minimize(f, [0.0, 0.0], method="SLSQP", constraints=cons, tol=1e-12)

r = solve(2.0)
print("optimum:", np.round(r.x, 6), " f =", round(r.fun, 6))
grad_f = 2 * (r.x - np.array([3.0, 2.0]))
print("grad f at optimum:", np.round(grad_f, 6), " -> mu =", round(-grad_f[0], 6))
d = 1e-4
print("price check: (f*(2 + d) - f*(2)) / d =", round((solve(2.0 + d).fun - r.fun) / d, 4))
```

**Check.** The solver agrees: $(1.5, 0.5)$ with $f = 4.5$, and relaxing the constraint by a tiny amount
lowers the optimum at rate 3, the multiplier. Geometrically, $(1.5, 0.5)$ is the projection of the
unconstrained minimiser $(3, 2)$ onto the half-plane, and $-\nabla f = (3, 3)$ points straight out
through the wall, along the constraint's normal $(1, 1)$.
:::

:::aside Going deeper: duality
The multipliers are variables of their own problem. Minimising the Lagrangian over $\mathbf{x}$ for fixed
multipliers gives a **dual function** $d(\boldsymbol\mu, \boldsymbol\nu)$ that is always a lower bound on
the optimal value (**weak duality**); for convex problems satisfying Slater's condition the best lower
bound equals the optimum (**strong duality**). Solving the dual is often easier, and it is how support
vector machines reveal their **support vectors** (the training points with $\mu_i > 0$) and admit the
kernel trick (ai-201). Boyd and Vandenberghe, chapter 5, is the standard treatment.
:::

## Projected gradient descent

Lagrange and KKT conditions characterise the answer; you still need an algorithm. For constraint sets
that are simple to project onto, the easiest is **projected gradient descent**: take an ordinary
gradient step, then snap back to the nearest allowed point,

$$
\mathbf{x}_{k+1} = \Pi_C\big(\mathbf{x}_k - \eta\nabla f(\mathbf{x}_k)\big), \qquad \Pi_C(\mathbf{z}) = \arg\min_{\mathbf{x} \in C}\lVert\mathbf{x} - \mathbf{z}\rVert.
$$

For a closed convex set $C$ the projection exists and is unique, and for convex $L$-smooth $f$ with
$\eta = 1/L$ the method keeps the same convergence guarantees as unconstrained gradient descent. Some
projections are one-liners:

| Constraint set $C$ | Projection $\Pi_C(\mathbf{z})$ |
|---|---|
| box $l_i \le x_i \le u_i$ | clip each coordinate: `np.clip(z, l, u)` |
| ball $\lVert\mathbf{x}\rVert \le r$ | $\mathbf{z}$ if inside, else $r\,\mathbf{z}/\lVert\mathbf{z}\rVert$ |
| hyperplane $\mathbf{a}^\top\mathbf{x} = b$ | $\mathbf{z} - \frac{\mathbf{a}^\top\mathbf{z} - b}{\lVert\mathbf{a}\rVert^2}\mathbf{a}$ |
| probability simplex $x_i \ge 0,\ \sum x_i = 1$ | sort and threshold (an exercise below) |

Here is least squares with every coefficient forced into $[0, 1]$, solved by projected gradient descent
and checked against SciPy's dedicated `lsq_linear`:

```python run
import numpy as np
from scipy.optimize import lsq_linear

rng = np.random.default_rng(1)
A = rng.normal(size=(30, 3))
b = A @ np.array([0.4, 1.3, -0.2]) + 0.1 * rng.normal(size=30)

L = 2 * np.linalg.eigvalsh(A.T @ A)[-1]          # smoothness constant of ||Ax - b||^2
x = np.zeros(3)
for k in range(300):
    x = np.clip(x - (1 / L) * 2 * A.T @ (A @ x - b), 0.0, 1.0)

unconstrained = np.linalg.lstsq(A, b, rcond=None)[0]
print("unconstrained least squares:", np.round(unconstrained, 4))
print("clipped afterwards (wrong): ", np.round(np.clip(unconstrained, 0, 1), 4))
print("projected gradient descent: ", np.round(x, 4))
print("SciPy lsq_linear:           ", np.round(lsq_linear(A, b, bounds=(0, 1)).x, 4))
```

Projected gradient descent matches the dedicated solver. Notice that solving without constraints and
clipping afterwards gives a *different*, wrong answer: once $x_2$ is held at 1 and $x_3$ at 0, the best
value of $x_1$ changes too ($0.447$ rather than $0.416$), because the coefficients are coupled.

For constraint sets without an easy projection there are other tools: **penalty methods** add a large
cost for violating the constraint, **interior-point (barrier) methods** add a term like
$-\frac1t\sum_i\ln(-g_i(\mathbf{x}))$ that blows up at the walls (Boyd and Vandenberghe, chapter 11), and
general solvers such as SciPy's SLSQP handle smooth constraints directly. Convex modelling libraries such
as CVXPY let you state a convex problem in near-mathematical notation and pick a solver for you.

:::warning Common mistakes
1. **Believing a numerical check proves convexity.** Non-negative Hessian eigenvalues at a few points, or a
   few chords above the graph, only fail to find a counterexample. Use the composition rules or a proof;
   one violated chord is enough to *disprove* convexity.
2. **Calling a function convex because it is convex in each variable separately.** $f(x, y) = xy$ is
   linear in $x$ and linear in $y$, but its Hessian has eigenvalues $\pm 1$: it is a saddle, not convex.
3. **Clipping the unconstrained solution.** Solving without constraints and then forcing the answer into
   the feasible set is not the constrained optimum when variables interact, as the box example showed.
4. **Getting the sign convention wrong.** With $\mathcal{L} = f + \sum\mu_i g_i$ and constraints written as
   $g_i \le 0$, multipliers must be $\ge 0$. A constraint $x \ge 1$ must first be rewritten as
   $1 - x \le 0$. SciPy uses the opposite form, `fun(x) >= 0`.
5. **Forgetting complementary slackness.** Each inequality needs a case: active (then solve with it as an
   equality and check $\mu \ge 0$) or inactive (then $\mu = 0$ and check feasibility). A negative $\mu$ or an
   infeasible point means that case is wrong.
6. **Expecting the Lagrange condition to give a minimum.** It finds stationary points of $f$ on the
   constraint set, which may be maxima or saddles. Convexity (or checking values) settles which.
:::

:::quiz Quick check
- q: 'Which functions are convex on all of $\mathbb{R}$ (or $\mathbb{R}^n$)? Select all that apply.'
  type: multi
  options: ['$e^x$', '$x^3$', '$\lVert A\mathbf{x} - \mathbf{b}\rVert^2$', '$\max(0, 1 - x)$', '$\sin x$']
  answer: [A, C, D]
  solution: |
    1. A: $(e^x)'' = e^x > 0$, so convex.
    2. B: $(x^3)'' = 6x$ is negative for $x < 0$, so not convex on all of $\mathbb{R}$.
    3. C: a convex function (the squared norm) of an affine map $A\mathbf{x} - \mathbf{b}$ is convex; its Hessian $2A^\top A$ is positive semidefinite.
    4. D: the maximum of two affine functions, $0$ and $1 - x$, is convex (this is the hinge loss).
    5. E: $(\sin x)'' = -\sin x$ changes sign, so not convex.
    6. So the answer is **A, C and D**.
- q: 'A differentiable convex function has $\nabla f(\mathbf{x}_0) = \mathbf{0}$. What can you conclude?'
  options: ['$\mathbf{x}_0$ is a global minimum', '$\mathbf{x}_0$ may be a saddle point', '$\mathbf{x}_0$ is the unique minimum', 'Nothing without the Hessian']
  answer: A
  solution: |
    1. The tangent condition gives $f(\mathbf{y}) \ge f(\mathbf{x}_0) + \nabla f(\mathbf{x}_0)^\top(\mathbf{y} - \mathbf{x}_0) = f(\mathbf{x}_0)$ for every $\mathbf{y}$: **A**.
    2. B is impossible for a convex function, since the tangent plane at a saddle would not lie below the graph.
    3. C needs *strict* convexity: $f(x, y) = x^2$ is convex with a whole line of minimisers.
    4. D is wrong: convexity plus a zero gradient already settles it.
- q: 'At the optimum of a problem with constraint $g(\mathbf{x}) \le 0$ you find $g(\mathbf{x}^\star) = -0.7$. What is its KKT multiplier $\mu$?'
  options: ['$0$', '$0.7$', '$-0.7$', 'It cannot be determined']
  answer: A
  solution: |
    1. Complementary slackness requires $\mu\,g(\mathbf{x}^\star) = 0$.
    2. Since $g(\mathbf{x}^\star) = -0.7 \ne 0$, the constraint is inactive and $\mu = 0$: **A**.
    3. Intuitively, the constraint is not touching the optimum, so relaxing it would not help: its price is zero. B and C confuse the multiplier with the constraint value, and D is wrong because complementary slackness pins it down.
- q: 'Minimise $x^2 + y^2$ subject to $x + 2y = 5$. What is the minimum value?'
  options: ['$5$', '$25/3$', '$5/2$', '$1$']
  answer: A
  solution: |
    1. Lagrange: $2x + \nu = 0$ and $2y + 2\nu = 0$, so $x = -\nu/2$ and $y = -\nu$, hence $y = 2x$.
    2. The constraint gives $x + 4x = 5$, so $x = 1$, $y = 2$, and the value is $1 + 4 = 5$: **A**.
    3. Check: the distance from the origin to the line is $5/\sqrt{1^2 + 2^2} = \sqrt5$, whose square is 5. C is the value you get by wrongly taking $x = y$, and D is $x^2$ alone.
:::

## Exercises

:::exercise [easy] Is this quadratic convex?
The quadratic $f(\mathbf{x}) = \mathbf{x}^\top A\mathbf{x}$ is convex exactly when the symmetric part
$\frac12(A + A^\top)$ is positive semidefinite. Write `is_convex_quadratic(A)` returning `True` or
`False`. Allow for round-off: treat eigenvalues above $-10^{-10}$ as non-negative.

```python starter
import numpy as np

def is_convex_quadratic(A):
    # your code here
    pass
```

```python tests
import numpy as np
assert is_convex_quadratic(np.eye(3)) is True
assert is_convex_quadratic(np.array([[0.0, 1.0], [1.0, 0.0]])) is False, "f = 2xy is a saddle"
assert is_convex_quadratic(np.array([[1.0, 4.0], [-4.0, 1.0]])) is True, "the antisymmetric part contributes nothing to f"
assert is_convex_quadratic(np.array([[1.0, 1.0], [1.0, 1.0]])) is True, "(x + y)^2: semidefinite still counts"
assert is_convex_quadratic(np.array([[2.0, 3.0], [3.0, 2.0]])) is False, "eigenvalues 5 and -1"
```

:::solution
```python
import numpy as np

def is_convex_quadratic(A):
    A = np.asarray(A, dtype=float)
    S = (A + A.T) / 2                     # only the symmetric part matters
    return bool(np.linalg.eigvalsh(S).min() > -1e-10)
```
Since $\mathbf{x}^\top A\mathbf{x}$ is a number, it equals its own transpose $\mathbf{x}^\top A^\top\mathbf{x}$, so
$f = \mathbf{x}^\top\frac{A + A^\top}{2}\mathbf{x}$ and the Hessian is $A + A^\top$. Convexity needs that to be
positive semidefinite. `eigvalsh` requires a symmetric matrix, another reason to symmetrise first. The
`bool(...)` turns NumPy's `numpy.bool_` into a plain `True`/`False`, which the `is True` tests need.
:::
:::

:::exercise [easy] The closest point on a hyperplane
Use a Lagrange multiplier to find the point $\mathbf{x}$ minimising $\lVert\mathbf{x} - \mathbf{p}\rVert^2$
subject to $\mathbf{a}^\top\mathbf{x} = b$. Write `closest_on_hyperplane(p, a, b)` returning it as a NumPy
array.

```python starter
import numpy as np

def closest_on_hyperplane(p, a, b):
    # your code here
    pass
```

```python tests
import numpy as np
x = closest_on_hyperplane([3.0, 2.0], [1.0, 1.0], 2.0)
assert np.allclose(x, [1.5, 0.5]), f"got {x}"
x = closest_on_hyperplane([0.0, 0.0], [1.0, 2.0], 5.0)
assert np.allclose(x, [1.0, 2.0]), "the quiz problem: (1, 2)"
rng = np.random.default_rng(0)
p, a = rng.normal(size=5), rng.normal(size=5)
x = closest_on_hyperplane(p, a, 0.7)
assert abs(a @ x - 0.7) < 1e-12, "the answer must lie on the hyperplane"
assert abs(np.linalg.matrix_rank(np.column_stack([x - p, a])) - 1) == 0, "x - p must be parallel to a"
```

:::hint
Stationarity of $\lVert\mathbf{x} - \mathbf{p}\rVert^2 + \nu(\mathbf{a}^\top\mathbf{x} - b)$ gives
$2(\mathbf{x} - \mathbf{p}) + \nu\mathbf{a} = \mathbf{0}$, so $\mathbf{x} = \mathbf{p} - \frac{\nu}{2}\mathbf{a}$.
Substitute into the constraint to find $\nu$.
:::

:::solution
```python
import numpy as np

def closest_on_hyperplane(p, a, b):
    p, a = np.asarray(p, dtype=float), np.asarray(a, dtype=float)
    return p - (a @ p - b) / (a @ a) * a
```
From $\mathbf{x} = \mathbf{p} - \frac{\nu}{2}\mathbf{a}$ and $\mathbf{a}^\top\mathbf{x} = b$:
$\mathbf{a}^\top\mathbf{p} - \frac{\nu}{2}\lVert\mathbf{a}\rVert^2 = b$, so $\frac{\nu}{2} = \frac{\mathbf{a}^\top\mathbf{p} - b}{\lVert\mathbf{a}\rVert^2}$.
The correction moves $\mathbf{p}$ along the normal $\mathbf{a}$ by exactly the amount that fixes the
constraint, which is the hyperplane projection in the lesson's table. For $\mathbf{p} = (3, 2)$ and the
line $x + y = 2$ it recovers the KKT example's answer $(1.5, 0.5)$.
:::
:::

:::exercise [medium] Solving the KKT system
Write `solve_eq_qp(Q, c, A, b)` that minimises $\frac12\mathbf{x}^\top Q\mathbf{x} + \mathbf{c}^\top\mathbf{x}$ subject
to $A\mathbf{x} = \mathbf{b}$ by solving the KKT system from the lesson. Return the pair `(x, nu)`. Assume
$Q$ is symmetric positive definite and $A$ (shape $m \times n$) has independent rows.

```python starter
import numpy as np

def solve_eq_qp(Q, c, A, b):
    # your code here
    pass
```

```python tests
import numpy as np
S = np.array([[4.0, 1.0, 0.5], [1.0, 2.0, 0.8], [0.5, 0.8, 3.0]])
x, nu = solve_eq_qp(2 * S, np.zeros(3), np.ones((1, 3)), np.array([1.0]))
assert np.allclose(x, [0.19527079, 0.49199085, 0.31273837]), f"sensor weights wrong: {x}"
assert abs(x @ S @ x - 1.42944317) < 1e-7, "minimum variance 1.4294"
rng = np.random.default_rng(2)
M = rng.normal(size=(5, 5)); Q = M @ M.T + np.eye(5); c = rng.normal(size=5)
A = rng.normal(size=(2, 5)); b = rng.normal(size=2)
x, nu = solve_eq_qp(Q, c, A, b)
assert x.shape == (5,) and nu.shape == (2,), "x has n entries, nu has m"
assert np.allclose(A @ x, b), "constraints must hold"
assert np.allclose(Q @ x + c + A.T @ nu, 0), "stationarity must hold"
x0, _ = solve_eq_qp(np.eye(2) * 2, np.array([-6.0, -4.0]), np.array([[1.0, 1.0]]), np.array([2.0]))
assert np.allclose(x0, [1.5, 0.5]), "(x-3)^2 + (y-2)^2 on x + y = 2, up to a constant"
```

:::hint
Build the block matrix with `np.block([[Q, A.T], [A, np.zeros((m, m))]])` and the right-hand side with
`np.concatenate([-c, b])`, solve with `np.linalg.solve`, and split the solution into its first $n$ and last
$m$ entries.
:::

:::solution
```python
import numpy as np

def solve_eq_qp(Q, c, A, b):
    Q, c = np.asarray(Q, dtype=float), np.asarray(c, dtype=float)
    A, b = np.atleast_2d(np.asarray(A, dtype=float)), np.atleast_1d(np.asarray(b, dtype=float))
    n, m = Q.shape[0], A.shape[0]
    K = np.block([[Q, A.T], [A, np.zeros((m, m))]])
    sol = np.linalg.solve(K, np.concatenate([-c, b]))
    return sol[:n], sol[n:]
```
The first block row is stationarity of the Lagrangian $\frac12\mathbf{x}^\top Q\mathbf{x} + \mathbf{c}^\top\mathbf{x} +
\boldsymbol\nu^\top(A\mathbf{x} - \mathbf{b})$, namely $Q\mathbf{x} + \mathbf{c} + A^\top\boldsymbol\nu = \mathbf{0}$; the
second is feasibility. With $Q$ positive definite and independent constraint rows the KKT matrix is
invertible, and because the problem is convex the solution is the global minimum. For the sensors,
$Q = 2\Sigma$ makes $\frac12\mathbf{x}^\top Q\mathbf{x} = \mathbf{w}^\top\Sigma\mathbf{w}$, reproducing the worked example.
Expanding $(x - 3)^2 + (y - 2)^2$ gives $Q = 2I$, $\mathbf{c} = (-6, -4)$ plus a constant, which does not move
the minimiser.
:::
:::

:::exercise [medium] Projected gradient descent in a box
Write `box_least_squares(A, b, lo, hi, steps=500)` that minimises $\lVert A\mathbf{x} - \mathbf{b}\rVert^2$ subject
to $lo \le x_i \le hi$ by projected gradient descent from $\mathbf{x} = \mathbf{0}$ clipped into the box, with
step size $1/L$ where $L = 2\lambda_{\max}(A^\top A)$. Return $\mathbf{x}$.

```python starter
import numpy as np

def box_least_squares(A, b, lo, hi, steps=500):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.optimize import lsq_linear
rng = np.random.default_rng(1)
A = rng.normal(size=(30, 3))
b = A @ np.array([0.4, 1.3, -0.2]) + 0.1 * rng.normal(size=30)
x = box_least_squares(A, b, 0.0, 1.0)
assert np.allclose(x, lsq_linear(A, b, bounds=(0, 1)).x, atol=1e-6), f"got {x}"
assert x.min() >= 0 and x.max() <= 1, "stay in the box"
A2 = rng.normal(size=(40, 6)); b2 = rng.normal(size=40) * 3
x2 = box_least_squares(A2, b2, -0.5, 0.5, steps=3000)
assert np.allclose(x2, lsq_linear(A2, b2, bounds=(-0.5, 0.5)).x, atol=1e-6), "a second problem"
x3 = box_least_squares(A, b, -10.0, 10.0, steps=3000)
assert np.allclose(x3, np.linalg.lstsq(A, b, rcond=None)[0], atol=1e-6), "a loose box changes nothing"
```

:::hint
The gradient of $\lVert A\mathbf{x} - \mathbf{b}\rVert^2$ is $2A^\top(A\mathbf{x} - \mathbf{b})$. Each step is
`x = np.clip(x - grad / L, lo, hi)`.
:::

:::solution
```python
import numpy as np

def box_least_squares(A, b, lo, hi, steps=500):
    L = 2 * np.linalg.eigvalsh(A.T @ A)[-1]
    x = np.clip(np.zeros(A.shape[1]), lo, hi)
    for _ in range(steps):
        grad = 2 * A.T @ (A @ x - b)
        x = np.clip(x - grad / L, lo, hi)      # step, then project onto the box
    return x
```
The Hessian of the objective is $2A^\top A$, so $L = 2\lambda_{\max}(A^\top A)$ is its smoothness constant and
$\eta = 1/L$ is a safe step (lesson 5). Projection onto a box is coordinate-wise clipping because the box
constraints do not interact: the nearest point in a box is found one coordinate at a time. At convergence
the KKT conditions hold: each free coordinate has zero partial derivative, and each coordinate stuck at a
bound has a partial derivative pushing it outward, which the projection cancels. When the box is large
enough not to bind, the method is just gradient descent and finds the ordinary least-squares solution.
:::
:::

:::exercise [hard] Projecting onto the probability simplex
The **probability simplex** is the set of vectors with $x_i \ge 0$ and $\sum_i x_i = 1$. Write
`project_simplex(v)` returning the closest point of the simplex to `v`. The KKT conditions show that the
answer has the form $x_i = \max(v_i - \tau, 0)$ for a single threshold $\tau$ chosen so the entries sum
to 1. Find $\tau$ exactly by sorting, not by iteration.

```python starter
import numpy as np

def project_simplex(v):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.optimize import minimize
assert np.allclose(project_simplex([0.5, 1.2, -0.3]), [0.15, 0.85, 0.0]), "threshold 0.35"
assert np.allclose(project_simplex([0.2, 0.3, 0.5]), [0.2, 0.3, 0.5]), "a point already in the simplex stays"
assert np.allclose(project_simplex([3.0, 3.0, 3.0]), [1 / 3] * 3)
assert np.allclose(project_simplex([-1.0, -2.0, -3.0]), [1.0, 0.0, 0.0])
rng = np.random.default_rng(5)
for _ in range(5):
    v = rng.normal(size=6) * 2
    x = project_simplex(v)
    assert abs(x.sum() - 1) < 1e-12 and x.min() >= 0, "must lie in the simplex"
    ref = minimize(lambda z: ((z - v) ** 2).sum(), np.ones(6) / 6, method="SLSQP", bounds=[(0, None)] * 6,
                   constraints=[{"type": "eq", "fun": lambda z: z.sum() - 1}], tol=1e-14).x
    assert np.allclose(x, ref, atol=1e-6), f"not the closest point: {x} vs {ref}"
    assert np.allclose(project_simplex(x), x), "projecting twice changes nothing"
```

:::hint
Sort $v$ in decreasing order as $u_1 \ge u_2 \ge \dots$. If exactly the $r$ largest entries stay positive, then
$\sum_{j \le r}(u_j - \tau) = 1$ gives $\tau = \big(\sum_{j \le r}u_j - 1\big)/r$. The right $r$ is the largest
$k$ with $u_k - \big(\sum_{j \le k}u_j - 1\big)/k > 0$. `np.cumsum` gives all the partial sums at once.
:::

:::solution
```python
import numpy as np

def project_simplex(v):
    v = np.asarray(v, dtype=float)
    u = np.sort(v)[::-1]                          # decreasing
    css = np.cumsum(u)
    k = np.arange(1, len(v) + 1)
    positive = u - (css - 1) / k > 0              # would entry k still be positive?
    r = k[positive][-1]                           # the largest such k
    tau = (css[r - 1] - 1) / r
    return np.maximum(v - tau, 0.0)
```
**Why the form $\max(v_i - \tau, 0)$.** The Lagrangian of $\frac12\lVert\mathbf{x} - \mathbf{v}\rVert^2$ with
constraints $-x_i \le 0$ (multipliers $\mu_i \ge 0$) and $\sum x_i = 1$ (multiplier $\tau$) has stationarity
$x_i - v_i + \tau - \mu_i = 0$. If $x_i > 0$, complementary slackness gives $\mu_i = 0$ and $x_i = v_i - \tau$;
if $x_i = 0$, then $\mu_i = \tau - v_i \ge 0$, so $v_i \le \tau$. Both cases are $x_i = \max(v_i - \tau, 0)$.
**Why sorting finds $\tau$.** The entries that survive are the largest ones, so only $r$, the number of
survivors, is unknown; the test checks, for each candidate $k$, whether the $k$-th largest entry would
still be positive with the threshold that $k$ survivors imply. The cost is $O(n\log n)$ for the sort. This
projection is used in projected gradient descent over probability vectors, for example for mixture weights.
The algorithm is described in Duchi, Shalev-Shwartz, Singer and Chandra, *Efficient Projections onto the
l1-Ball for Learning in High Dimensions* (2008).
:::
:::

:::exercise [hard] Water-filling
You have a total power of 1 to share among $n$ communication channels with noise levels $\alpha_i > 0$.
Giving power $x_i \ge 0$ to channel $i$ yields capacity $\ln(\alpha_i + x_i)$, so you want to maximise
$\sum_i\ln(\alpha_i + x_i)$ subject to $x_i \ge 0$ and $\sum_i x_i = 1$ (the classic example from Boyd and
Vandenberghe, section 5.5.3). The KKT conditions give the solution $x_i = \max(0, w - \alpha_i)$ for a
"water level" $w$ chosen so the powers sum to 1: pour water over a floor of heights $\alpha_i$. Write
`water_fill(alpha, total=1.0)` that finds $w$ by bisection and returns the vector $\mathbf{x}$.

```python starter
import numpy as np

def water_fill(alpha, total=1.0):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.optimize import minimize
x = water_fill([0.8, 0.2, 1.5, 0.5])
assert np.allclose(x, [1 / 30, 19 / 30, 0.0, 1 / 3], atol=1e-9), f"water level 5/6; got {x}"
assert abs(x.sum() - 1) < 1e-9 and x.min() >= 0
assert np.allclose(water_fill([1.0, 1.0]), [0.5, 0.5]), "equal channels share equally"
assert np.allclose(water_fill([0.1, 5.0], total=2.0), [2.0, 0.0]), "a very noisy channel gets nothing"
rng = np.random.default_rng(3)
al = rng.uniform(0.1, 2.0, size=7)
x = water_fill(al, total=1.5)
ref = minimize(lambda z: -np.log(al + z).sum(), np.ones(7) * 1.5 / 7, method="SLSQP", bounds=[(0, None)] * 7,
               constraints=[{"type": "eq", "fun": lambda z: z.sum() - 1.5}], tol=1e-14).x
assert np.allclose(x, ref, atol=1e-5), "should match a general solver"
```

:::hint
The total poured, $\sum_i\max(0, w - \alpha_i)$, increases with $w$. It is 0 at $w = \min\alpha_i$ and at least
`total` at $w = \min\alpha_i + \text{total}$. Bisect between those two levels about 100 times, keeping the
half where the total crosses the target.
:::

:::solution
```python
import numpy as np

def water_fill(alpha, total=1.0):
    alpha = np.asarray(alpha, dtype=float)
    lo, hi = alpha.min(), alpha.min() + total     # poured(lo) = 0 <= total <= poured(hi)
    for _ in range(100):
        w = (lo + hi) / 2
        if np.maximum(w - alpha, 0).sum() > total:
            hi = w
        else:
            lo = w
    return np.maximum((lo + hi) / 2 - alpha, 0)
```
**Why water-filling.** Minimise $-\sum\ln(\alpha_i + x_i)$ (convex) with multipliers $\mu_i \ge 0$ for
$-x_i \le 0$ and $\nu$ for $\sum x_i = 1$. Stationarity: $-\frac{1}{\alpha_i + x_i} - \mu_i + \nu = 0$. If
$x_i > 0$ then $\mu_i = 0$, so $\alpha_i + x_i = 1/\nu$: every channel that gets power is filled to the same
level $w = 1/\nu$. If $x_i = 0$ then $\mu_i = \nu - 1/\alpha_i \ge 0$, so $\alpha_i \ge w$: channels whose floor
is above the water get nothing. For the test, channels with floors $0.8, 0.2, 0.5$ are under water:
$3w - 1.5 = 1$ gives $w = 5/6$, and the floor $1.5$ stays dry. Bisection halves the interval each time, so
100 steps reach full double precision. Since the problem is convex and $\mathbf{x} = (1/n, \dots, 1/n)$ is
strictly feasible, these KKT points are the global optimum, which is why a general solver agrees.
:::
:::

:::summary
- A function is **convex** if every chord lies above its graph; equivalently every tangent plane lies below it, or (twice differentiable) its Hessian is **positive semidefinite** everywhere.
- For convex functions **every stationary point and every local minimum is global**, and gradient descent comes with convergence guarantees ($O(1/k)$, or geometric for strongly convex functions).
- Build convex functions from known ones: non-negative sums, affine substitutions, norms, pointwise maxima, log-sum-exp. Least squares, logistic regression and SVMs are convex; neural networks are not, because of their symmetries.
- With equality constraints, at the optimum $\nabla f + \sum_j\nu_j\nabla h_j = \mathbf{0}$ (**Lagrange multipliers**); for quadratic objectives with linear constraints this is one linear **KKT system**.
- With inequalities, the **KKT conditions** add $\mu_i \ge 0$ and **complementary slackness** $\mu_i g_i = 0$; for convex problems with a strictly feasible point they are necessary and sufficient. A multiplier is the **price** of its constraint.
- **Projected gradient descent** steps and then projects onto the feasible set; boxes, balls, hyperplanes and the simplex have cheap projections. Clipping an unconstrained solution afterwards is not the same thing.
:::
