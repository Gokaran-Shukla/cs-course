---
title: "Convex duality and KKT"
minutes: 120
objectives:
  - "Form the Lagrangian and dual function of an optimisation problem and prove weak duality"
  - "Derive the duals of linear, least-norm, entropy and support vector machine problems"
  - "State Slater's condition and explain why it gives strong duality, and recognise duality gaps in non-convex problems"
  - "Prove that the KKT conditions are necessary under strong duality and sufficient for convex problems"
  - "Use dual solutions as optimality certificates, sensitivities and the basis of decomposition algorithms"
---

A solver hands you a vector $x$ for an optimisation problem with ten thousand variables and claims it is
optimal. Is it? You cannot check every other feasible point. But if you are also handed a few numbers,
one per constraint, you can compute a **lower bound** on the optimal value in seconds, and if the bound
equals $f(x)$, the claim is proved. Those numbers are the **dual variables**, and the theory that produces
them, **Lagrange duality**, is one of the most useful ideas in applied mathematics. You met its linear
case in dsa-330 (LP duality, max-flow min-cut) and its optimality conditions in math-223 (the KKT
conditions). This lesson develops the general theory: why the dual always gives a bound, when the bound is
exact, and how duality explains support vector machines, maximum entropy, prices, and distributed
algorithms. The standard reference is chapter 5 of Boyd and Vandenberghe's *Convex Optimization*.

## The Lagrangian and the dual function

Consider an optimisation problem in **standard form**:
$$\begin{aligned}
\text{minimise}\quad & f_0(x)\\
\text{subject to}\quad & f_i(x) \le 0, \quad i = 1, \dots, m,\\
& h_j(x) = 0, \quad j = 1, \dots, p,
\end{aligned}$$
with $x \in \mathbb{R}^n$, domain $\mathcal D$, and optimal value $p^\star$ (which is $+\infty$ if the problem is
infeasible and $-\infty$ if it is unbounded below). It is a **convex problem** if $f_0, \dots, f_m$ are convex
and every $h_j$ is affine.

:::definition Lagrangian and dual function
The **Lagrangian** is $L(x, \lambda, \nu) = f_0(x) + \sum_{i=1}^m \lambda_i f_i(x) + \sum_{j=1}^p \nu_j h_j(x)$,
with **multipliers** (dual variables) $\lambda \in \mathbb{R}^m$, $\nu \in \mathbb{R}^p$. The **Lagrange dual
function** is
$$g(\lambda, \nu) = \inf_{x \in \mathcal D} L(x, \lambda, \nu),$$
which may take the value $-\infty$.
:::

:::theorem Concavity and weak duality
1. $g$ is concave, whether or not the problem is convex.
2. **Weak duality**: if $\lambda \ge 0$ (componentwise), then $g(\lambda, \nu) \le p^\star$.
:::

:::proof
1. For each fixed $x$, $(\lambda, \nu) \mapsto L(x, \lambda, \nu)$ is affine. A pointwise infimum of affine
   functions is concave, because the hypograph of the infimum is the intersection of half-spaces.
2. Let $\tilde x$ be feasible. Then $f_i(\tilde x) \le 0$ and $\lambda_i \ge 0$ give $\lambda_if_i(\tilde x) \le 0$, and
   $h_j(\tilde x) = 0$. So $L(\tilde x, \lambda, \nu) \le f_0(\tilde x)$, hence
   $g(\lambda, \nu) \le L(\tilde x, \lambda, \nu) \le f_0(\tilde x)$. Take the infimum over feasible $\tilde x$.
:::

The best lower bound is the **dual problem**: maximise $g(\lambda, \nu)$ subject to $\lambda \ge 0$. Its value
$d^\star$ satisfies $d^\star \le p^\star$; the difference $p^\star - d^\star \ge 0$ is the **duality gap**. Because $g$
is concave, the dual is a convex problem even when the primal is not, so it can always be attacked with
convex methods.

The practical meaning is a **certificate**. If $\tilde x$ is feasible and $(\lambda, \nu)$ is dual feasible, then
$$f_0(\tilde x) - p^\star \le f_0(\tilde x) - g(\lambda, \nu),$$
so the computable **duality gap** $f_0(\tilde x) - g(\lambda,\nu)$ bounds how suboptimal $\tilde x$ is. Interior point
solvers report exactly this number and stop when it is below a tolerance.

```python run
import numpy as np

# minimise x^2 subject to 1 - x <= 0. Optimum x* = 1, p* = 1.
# L(x, lam) = x^2 + lam (1 - x) is minimised at x = lam / 2, so g(lam) = lam - lam^2 / 4.
g = lambda lam: lam - lam ** 2 / 4
for lam in [0, 0.5, 1, 2, 3, 4]:
    print(f"lambda = {lam:3}: g = {g(lam):6.3f}  (a lower bound on p* = 1)")
lams = np.linspace(0, 6, 601)
print("best bound d* =", g(lams[np.argmax(g(lams))]), "at lambda =", lams[np.argmax(g(lams))])
```

Every $\lambda \ge 0$ gives a valid lower bound, and the best one, at $\lambda^\star = 2$, equals $p^\star = 1$: zero
duality gap. The value $\lambda^\star = 2$ is also $-\frac{d}{du}$ of the optimal value of "minimise $x^2$ subject to
$x \ge 1 + u$", namely $(1+u)^2$, at $u = 0$: the multiplier is a **price**, as you saw in math-223.

## Computing duals

Deriving a dual is a mechanical skill: write $L$, minimise over $x$ (often in closed form), and record the
conditions under which the infimum is finite as **constraints** of the dual.

**Linear programs.** For $\min c^\top x$ subject to $Ax = b$, $x \ge 0$, the Lagrangian is
$L = c^\top x - \lambda^\top x + \nu^\top(Ax - b) = (c - \lambda + A^\top\nu)^\top x - b^\top\nu$. A linear function of $x$ is
bounded below only if it is constant, so $g(\lambda,\nu) = -b^\top\nu$ when $c - \lambda + A^\top\nu = 0$ and $-\infty$
otherwise. Eliminating $\lambda = c + A^\top\nu \ge 0$ and writing $y = -\nu$ gives the familiar dual LP:
maximise $b^\top y$ subject to $A^\top y \le c$. LP duality from dsa-330 is a special case.

**Least-norm solutions.** For $\min x^\top x$ subject to $Ax = b$ (with $A$ of full row rank),
$L = x^\top x + \nu^\top(Ax - b)$ is minimised at $x = -\tfrac12A^\top\nu$, so
$$g(\nu) = -\tfrac14\nu^\top AA^\top\nu - b^\top\nu,$$
a concave quadratic, maximised at $\nu^\star = -2(AA^\top)^{-1}b$ with $d^\star = b^\top(AA^\top)^{-1}b$. Substituting
back, $x^\star = A^\top(AA^\top)^{-1}b$, the pseudoinverse solution, and $p^\star = d^\star$.

**Conjugate functions.** The **convex conjugate** of $f$ is $f^*(y) = \sup_x\big(y^\top x - f(x)\big)$. It is convex
(a supremum of affine functions of $y$), and it packages the minimisation over $x$: for
$\min f(x)$ subject to $Ax = b$,
$$g(\nu) = \inf_x\big(f(x) + \nu^\top Ax\big) - b^\top\nu = -f^*(-A^\top\nu) - b^\top\nu.$$
A table of conjugates therefore gives duals on sight. Two important ones: the conjugate of
$f(x) = \tfrac12\|x\|_2^2$ is $\tfrac12\|y\|_2^2$, and the conjugate of the negative entropy
$f(x) = \sum_i x_i\ln x_i$ (on $x > 0$) is $f^*(y) = \sum_i e^{y_i - 1}$.

:::example The maximum-entropy die
**Problem.** A six-sided die has average roll 4.5 (rather than 3.5). Among all distributions $p$ on
$\{1,\dots,6\}$ with that mean, find the one of maximum entropy $H(p) = -\sum_i p_i\ln p_i$, by solving the dual,
and confirm it with a direct numerical solution of the primal. (This is Edwin Jaynes's classic "Brandeis
dice" problem.)

**Plan.** Minimise $\sum_ip_i\ln p_i$ subject to $\sum_ip_i = 1$ and $\sum_i a_ip_i = \mu$, with $a_i = i$,
$\mu = 4.5$. Form the Lagrangian, minimise over $p$, and reduce the dual to one variable.

**Solution.**

1. $L = \sum_i p_i\ln p_i + \nu_0(\sum_i p_i - 1) + \nu_1(\sum_i a_ip_i - \mu)$. Setting
   $\partial L/\partial p_i = \ln p_i + 1 + \nu_0 + \nu_1a_i = 0$ gives $p_i = e^{-1-\nu_0-\nu_1a_i}$.
2. Substituting, $g(\nu_0, \nu_1) = -\sum_i e^{-1-\nu_0-\nu_1a_i} - \nu_0 - \nu_1\mu$. Maximising over $\nu_0$ makes the
   $p_i$ sum to 1. Writing $\theta = -\nu_1$, the dual becomes
   $$\max_\theta\; \theta\mu - \ln Z(\theta), \qquad Z(\theta) = \sum_i e^{\theta a_i},$$
   whose optimality condition is $\mathbb{E}_\theta[a] = \mu$, where $p_i(\theta) = e^{\theta a_i}/Z(\theta)$.
3. Slater holds (the problem is convex, and a strictly positive distribution with mean 4.5 exists), so
   $H_{\max} = -p^\star = \ln Z(\theta^\star) - \theta^\star\mu$.

```python run
import numpy as np
from scipy.optimize import brentq, minimize

a, mu = np.arange(1, 7), 4.5
logZ = lambda th: np.log(np.exp(th * a).sum())
mean = lambda th: (a * np.exp(th * a)).sum() / np.exp(th * a).sum()

theta = brentq(lambda th: mean(th) - mu, -5, 5)          # dual optimality: E_theta[a] = mu
p_dual = np.exp(theta * a) / np.exp(theta * a).sum()
H_dual = logZ(theta) - theta * mu
print("theta* =", round(theta, 6))
print("max-entropy p (dual):", np.round(p_dual, 5), " H =", round(H_dual, 6))

negH = lambda p: np.sum(p * np.log(np.clip(p, 1e-300, None)))
cons = [{"type": "eq", "fun": lambda p: p.sum() - 1}, {"type": "eq", "fun": lambda p: a @ p - mu}]
r = minimize(negH, np.full(6, 1 / 6), method="SLSQP", bounds=[(1e-12, 1)] * 6, constraints=cons, tol=1e-14)
print("primal solver p     :", np.round(r.x, 5), " H =", round(-r.fun, 6))
print("duality gap:", abs(-r.fun - H_dual))
```

**Check.** The primal solver and the one-dimensional dual agree to six decimals, and the gap is essentially 0.
The optimal distribution has the **exponential family** form $p_i \propto e^{\theta a_i}$: this is the duality
behind the Gibbs distribution in statistical physics, logistic regression, and the log-linear models of
natural language processing, where the dual variables are the model's parameters.
:::

## Strong duality and Slater's condition

**Strong duality** means $d^\star = p^\star$. It does not always hold, but for convex problems it usually does.

:::theorem Slater's theorem
Suppose the problem is convex, with $h(x) = Ax - b$, and there is a **strictly feasible** point: some
$x$ in the relative interior of $\mathcal D$ with $f_i(x) < 0$ for all $i$ and $Ax = b$ (**Slater's condition**).
Then $d^\star = p^\star$, and if $p^\star > -\infty$ the dual optimum is attained.
:::

:::proof Proof sketch (inequality constraints only)
Assume $p^\star$ finite and no equality constraints. Consider the set of achievable (constraint, objective) values
$$\mathcal A = \{(u, t) \in \mathbb{R}^m \times \mathbb{R} : \exists x \in \mathcal D,\ f_i(x) \le u_i\ \forall i,\ f_0(x) \le t\}.$$
It is convex because the $f_i$ are convex. The set $\mathcal B = \{(0, s) : s < p^\star\}$ is convex and disjoint
from $\mathcal A$ (a point of $\mathcal A$ with $u = 0$ has $t \ge p^\star$). By the **separating hyperplane theorem**
there is $(\tilde\lambda, \mu) \ne 0$ and $\alpha$ with $\tilde\lambda^\top u + \mu t \ge \alpha$ on $\mathcal A$ and
$\mu s \le \alpha$ on $\mathcal B$. Since $\mathcal A$ is closed upwards in every coordinate, $\tilde\lambda \ge 0$ and
$\mu \ge 0$; letting $s \uparrow p^\star$ gives $\mu p^\star \le \alpha$. If $\mu = 0$, then
$\tilde\lambda^\top f(x) \ge 0$ for all $x \in \mathcal D$, but at the Slater point $\tilde\lambda^\top f(x) < 0$ because
$\tilde\lambda \ge 0$, $\tilde\lambda \ne 0$ and every $f_i(x) < 0$: a contradiction. So $\mu > 0$; dividing by $\mu$
and setting $\lambda = \tilde\lambda/\mu$ gives $f_0(x) + \lambda^\top f(x) \ge p^\star$ for every $x \in \mathcal D$, that is
$g(\lambda) \ge p^\star$. With weak duality, $g(\lambda) = p^\star$: strong duality, attained at $\lambda$.
:::

The proof shows what Slater's condition is for: it rules out a **vertical** separating hyperplane, which
would give no information about the objective. For problems whose inequality constraints are affine,
strong duality holds with mere feasibility (a refined Slater condition), which is why every feasible,
bounded LP has a zero duality gap.

Without convexity, gaps are common. In the **two-way partitioning** problem, minimise $x^\top Wx$ over
$x \in \{-1, +1\}^n$ (written as $x_i^2 = 1$), the dual function is $g(\nu) = -\sum_i\nu_i$ whenever
$W + \operatorname{diag}(\nu) \succeq 0$; choosing $\nu = -\lambda_{\min}(W)\mathbf 1$ gives the bound
$p^\star \ge n\,\lambda_{\min}(W)$, which is usually strictly below $p^\star$ (an exercise). The dual of a hard
combinatorial problem is a tractable relaxation; maximising it over all $\nu$ is a **semidefinite program**,
the starting point of the Goemans-Williamson max-cut algorithm. And even convexity is not quite enough: the
convex problem $\min e^{-x}$ subject to $x^2/y \le 0$ on $y > 0$ has $p^\star = 1$ (feasibility forces $x = 0$)
but $d^\star = 0$, because no point is strictly feasible.

## The KKT conditions, proved

math-223 stated the Karush-Kuhn-Tucker conditions. With duality they can be proved in a few lines. Assume
the $f_i$ and $h_j$ are differentiable.

:::definition KKT conditions
A point $x$ and multipliers $(\lambda, \nu)$ satisfy the **KKT conditions** if
1. **primal feasibility**: $f_i(x) \le 0$ and $h_j(x) = 0$;
2. **dual feasibility**: $\lambda \ge 0$;
3. **complementary slackness**: $\lambda_if_i(x) = 0$ for every $i$;
4. **stationarity**: $\nabla f_0(x) + \sum_i\lambda_i\nabla f_i(x) + \sum_j\nu_j\nabla h_j(x) = 0$.
:::

:::theorem KKT, necessity and sufficiency
1. If strong duality holds and $x^\star$ and $(\lambda^\star, \nu^\star)$ are primal and dual optimal, they satisfy KKT.
2. If the problem is convex and $(\tilde x, \tilde\lambda, \tilde\nu)$ satisfy KKT, then $\tilde x$ and $(\tilde\lambda,\tilde\nu)$ are
   primal and dual optimal, with zero duality gap.
:::

:::proof
1. Chain the definitions:
   $$f_0(x^\star) = g(\lambda^\star, \nu^\star) = \inf_x L(x, \lambda^\star, \nu^\star) \le L(x^\star, \lambda^\star, \nu^\star)
   = f_0(x^\star) + \sum_i\lambda_i^\star f_i(x^\star) + \sum_j \nu_j^\star h_j(x^\star) \le f_0(x^\star).$$
   The ends agree, so both inequalities are equalities. The first says $x^\star$ minimises $L(\cdot, \lambda^\star, \nu^\star)$,
   so its gradient vanishes there: stationarity. The second says $\sum_i\lambda_i^\star f_i(x^\star) = 0$; each term is
   $\le 0$, so each is 0: complementary slackness. Feasibility conditions hold by assumption.
2. With $\tilde\lambda \ge 0$ and the problem convex, $L(\cdot, \tilde\lambda, \tilde\nu)$ is a convex function of $x$ (the
   $\tilde\nu_jh_j$ are affine), and stationarity says its gradient vanishes at $\tilde x$, so $\tilde x$ minimises it.
   Hence $g(\tilde\lambda, \tilde\nu) = L(\tilde x, \tilde\lambda, \tilde\nu) = f_0(\tilde x)$, using complementary slackness and
   $h(\tilde x) = 0$. A feasible point and a dual feasible point with equal values are both optimal, by weak
   duality.
:::

So for a convex problem satisfying Slater's condition, KKT is **equivalent** to optimality. Complementary
slackness is the sharp, combinatorial part: a constraint with slack has zero price, and a positive price
means the constraint is tight.

**Sensitivity.** Perturb the constraints to $f_i(x) \le u_i$, $h_j(x) = v_j$, with optimal value $p^\star(u, v)$. If
strong duality holds at $(0, 0)$ with dual optimum $(\lambda^\star, \nu^\star)$, then for every feasible $x$ of the
perturbed problem, $p^\star(0,0) = g(\lambda^\star,\nu^\star) \le L(x, \lambda^\star, \nu^\star) \le f_0(x) + \lambda^{\star\top} u + \nu^{\star\top}v$,
so
$$p^\star(u, v) \ge p^\star(0, 0) - \lambda^{\star\top}u - \nu^{\star\top}v,$$
a **global** inequality, and where $p^\star$ is differentiable, $\partial p^\star/\partial u_i = -\lambda_i^\star$. A large
$\lambda_i^\star$ means tightening constraint $i$ hurts a lot; that is how shadow prices are read off LP solutions.

:::example The support vector machine and its dual
**Problem.** For linearly separable data $(x_k, y_k)$, $y_k \in \{\pm1\}$, the hard-margin SVM solves
$$\min_{w, b}\ \tfrac12\|w\|^2 \quad\text{subject to}\quad y_k(w^\top x_k + b) \ge 1,\ k = 1..N.$$
Derive the dual, solve both numerically, and confirm zero gap and complementary slackness.

**Plan.** Multipliers $\alpha_k \ge 0$ for the constraints $1 - y_k(w^\top x_k + b) \le 0$.

**Solution.**

1. $L = \tfrac12\|w\|^2 + \sum_k\alpha_k\big(1 - y_k(w^\top x_k + b)\big)$. Stationarity in $w$: $w = \sum_k\alpha_ky_kx_k$.
   In $b$: $L$ is linear in $b$, so the infimum is finite only if $\sum_k\alpha_ky_k = 0$.
2. Substituting: $g(\alpha) = \sum_k\alpha_k - \tfrac12\sum_{k,l}\alpha_k\alpha_ly_ky_l\,x_k^\top x_l$. The dual is: maximise
   $g(\alpha)$ subject to $\alpha \ge 0$, $\sum_k\alpha_ky_k = 0$. The data enter only through inner products
   $x_k^\top x_l$, which is what allows the **kernel trick** (ai-201).
3. Complementary slackness: $\alpha_k > 0$ only where $y_k(w^\top x_k + b) = 1$. These points are the **support
   vectors**; the solution depends on them alone. Any of them gives $b = y_k - w^\top x_k$.
4. The constraints are affine and the data separable, so strong duality holds.

```python run
import numpy as np
from scipy.optimize import minimize

rng = np.random.default_rng(2)
X = np.vstack([rng.normal([2, 2], 0.6, (15, 2)), rng.normal([-1, -1], 0.6, (15, 2))])
y = np.array([1.0] * 15 + [-1.0] * 15)
N = len(y)

# primal: variables (w1, w2, b)
cons = [{"type": "ineq", "fun": lambda z, k=k: y[k] * (z[:2] @ X[k] + z[2]) - 1} for k in range(N)]
pr = minimize(lambda z: 0.5 * z[:2] @ z[:2], np.zeros(3), method="SLSQP", constraints=cons, tol=1e-12)

# dual: minimise -g(alpha) subject to alpha >= 0 and y . alpha = 0
K = (y[:, None] * X) @ (y[:, None] * X).T
du = minimize(lambda al: 0.5 * al @ K @ al - al.sum(), np.zeros(N), jac=lambda al: K @ al - 1,
              method="SLSQP", bounds=[(0, None)] * N,
              constraints=[{"type": "eq", "fun": lambda al: y @ al}], tol=1e-12)
alpha = du.x
w = (alpha * y) @ X
sv = np.where(alpha > 1e-6)[0]
b = np.mean(y[sv] - X[sv] @ w)
print("primal w, b :", np.round(pr.x, 5), "  p* =", round(pr.fun, 6))
print("dual   w, b :", np.round(np.r_[w, b], 5), "  d* =", round(-du.fun, 6))
print("support vectors:", sv.tolist(), " their margins:", np.round(y[sv] * (X[sv] @ w + b), 5))
others = np.setdiff1d(np.arange(N), sv)
print("smallest margin among the other points:", round(float(np.min(y[others] * (X[others] @ w + b))), 3))
```

**Check.** The primal and dual give the same $w$, $b$ and optimal value. Only a few multipliers are positive,
and exactly those points have margin 1; every other point has margin above 1 and multiplier 0, as
complementary slackness demands. Deleting a non-support point would not change the classifier at all.
:::

## Duality as an algorithm

Duality is also a way to **solve** problems. If the Lagrangian separates, so does the dual function. Take a
shared resource: $n$ agents choose $x_i$ to minimise $\sum_i f_i(x_i)$ subject to $\sum_i x_i = B$. The Lagrangian
$\sum_i\big(f_i(x_i) + \nu x_i\big) - \nu B$ splits into $n$ independent problems, one per agent: given the **price** $\nu$,
agent $i$ chooses $x_i(\nu) = \arg\min_{x_i} f_i(x_i) + \nu x_i$. By Danskin's theorem, the dual gradient is the
constraint residual, $g'(\nu) = \sum_ix_i(\nu) - B$, so **dual ascent**
$$\nu \leftarrow \nu + \alpha\Big(\sum_i x_i(\nu) - B\Big)$$
raises the price when demand exceeds supply and lowers it otherwise. This is **dual decomposition**, a
tatonnement-style market: agents never see each other's costs, only the price. It is the idea behind
network utility maximisation (Kelly's analysis of TCP congestion control) and, with an added quadratic penalty
for robustness, the **alternating direction method of multipliers** (ADMM), surveyed in Boyd, Parikh, Chu,
Peleato and Eckstein's monograph *Distributed Optimization and Statistical Learning via the Alternating
Direction Method of Multipliers*. You will implement dual ascent in an exercise.

## Common mistakes

:::warning Mistakes to watch for
1. **Forgetting $\lambda \ge 0$.** Multipliers of inequality constraints must be non-negative for weak duality;
   with a negative $\lambda$ the "bound" can exceed $p^\star$. Equality multipliers $\nu$ are free.
2. **Dropping the implicit constraints of the dual.** When $\inf_x L = -\infty$ for some $(\lambda, \nu)$, those points
   are not in the dual's domain. In the LP dual, the constraint $A^\top y \le c$ is exactly the condition that the
   linear Lagrangian is bounded below. Forgetting it gives a dual that is unbounded and meaningless.
3. **Getting the sign convention wrong.** Write constraints as $f_i(x) \le 0$ before forming $L$. A constraint
   $x \ge 1$ is $1 - x \le 0$, not $x - 1 \le 0$. Software differs too: SciPy's `ineq` constraints mean
   $\text{fun}(x) \ge 0$, and the signs of `linprog`'s reported marginals follow its own conventions.
4. **Assuming strong duality without checking a constraint qualification.** Convexity alone is not enough
   (the $e^{-x}$ example); check Slater's condition, or affinity of the constraints. Without convexity, expect
   a gap.
5. **Treating KKT as sufficient for non-convex problems.** KKT points of non-convex problems include local
   minima, saddle points and maxima. Sufficiency needs convexity.
6. **Reading a duality gap as an error estimate in $x$.** The gap bounds $f_0(\tilde x) - p^\star$, the suboptimality
   in **value**, not the distance $\|\tilde x - x^\star\|$, which can be large when the optimum is flat.
:::

:::quiz Quick check
- q: "For the problem minimise $x^2$ subject to $x \\ge 1$, which is the correct dual function?"
  options: ['$g(\lambda) = \lambda - \lambda^2/4$', '$g(\lambda) = \lambda^2/4 - \lambda$', '$g(\lambda) = 1 - \lambda$', '$g(\lambda) = \lambda^2$']
  answer: A
  solution: |
    1. Write the constraint as $1 - x \le 0$, so $L = x^2 + \lambda(1 - x)$.
    2. Minimising over $x$: $2x - \lambda = 0$, $x = \lambda/2$, giving $\lambda^2/4 + \lambda - \lambda^2/2 = \lambda - \lambda^2/4$: **A**.
    3. B has the wrong sign (it would come from $x - 1 \le 0$); C and D do not come from minimising $L$.
- q: "Which statements are always true, for any optimisation problem? Select all that apply."
  type: multi
  options:
    - "The dual function is concave"
    - "$d^\\star \\le p^\\star$"
    - "$d^\\star = p^\\star$"
    - "The dual problem is a convex optimisation problem"
  answer: [A, B, D]
  solution: |
    1. A: $g$ is an infimum of affine functions of the multipliers.
    2. B is weak duality, which needs nothing beyond $\lambda \ge 0$.
    3. C, strong duality, needs extra conditions such as convexity plus Slater; two-way partitioning has a gap.
    4. D: maximising a concave function over $\lambda \ge 0$ is a convex problem.
- q: "At the optimum of a convex problem satisfying Slater's condition, constraint 3 holds with slack: $f_3(x^\\star) = -0.2$. What is $\\lambda_3^\\star$?"
  options: ["0", "0.2", "-0.2", "It cannot be determined"]
  answer: A
  solution: |
    1. Complementary slackness: $\lambda_3^\star f_3(x^\star) = 0$.
    2. Since $f_3(x^\star) \ne 0$, $\lambda_3^\star = 0$: **A**. A slack constraint has zero price; relaxing it changes nothing locally.
- q: "In the hard-margin SVM, what are the support vectors?"
  options: ["The training points with $\\alpha_k > 0$, which lie exactly on the margin", "All points of the minority class", "The points farthest from the separating line", "The points that are misclassified"]
  answer: A
  solution: |
    1. Complementary slackness: $\alpha_k > 0$ forces $y_k(w^\top x_k + b) = 1$, the margin.
    2. And $w = \sum_k \alpha_k y_k x_k$ depends only on them: **A**.
    3. C is the opposite; D cannot happen for a hard-margin SVM on separable data; B is unrelated.
:::

## Exercises

:::exercise [easy] A dual function by hand
For minimise $(x - 3)^2$ subject to $x \le 1$, derive the dual function $g(\lambda)$ in closed form. Write `g(lam)` and
`dual_optimum()` returning `(lam_star, d_star)`, and check that $d^\star = p^\star = 4$.

```python starter
def g(lam):
    pass

def dual_optimum():
    pass
```

```python tests
import numpy as np
for lam in np.linspace(0, 10, 41):
    assert g(lam) <= 4 + 1e-12, "weak duality: g(lam) <= p* = 4"
lam_star, d_star = dual_optimum()
assert abs(lam_star - 4) < 1e-9 and abs(d_star - 4) < 1e-9
assert abs(g(0) - 0) < 1e-12
```

:::hint
The constraint is $x - 1 \le 0$, so $L = (x-3)^2 + \lambda(x - 1)$. Minimise over $x$ first.
:::

:::solution
```python
def g(lam):
    # L = (x - 3)^2 + lam (x - 1) is minimised at x = 3 - lam / 2
    x = 3 - lam / 2
    return (x - 3) ** 2 + lam * (x - 1)

def dual_optimum():
    # g(lam) = 2 lam - lam^2 / 4, maximised where g'(lam) = 2 - lam / 2 = 0
    lam = 4.0
    return lam, g(lam)
```
Substituting $x = 3 - \lambda/2$ gives $g(\lambda) = \lambda^2/4 + \lambda(2 - \lambda/2) = 2\lambda - \lambda^2/4$. It is concave,
maximised at $\lambda^\star = 4$ with $d^\star = 4$. The primal optimum is the projection $x^\star = 1$ with
$p^\star = 4$: zero gap, as Slater predicts ($x = 0$ is strictly feasible). The multiplier 4 is the price:
$\frac{d}{du}(1 + u - 3)^2 = -4$ at $u = 0$.
:::
:::

:::exercise [easy] An LP and its certificate
For the LP: minimise $c^\top x$ subject to $Ax \ge b$, $x \ge 0$, the dual is: maximise $b^\top y$ subject to $A^\top y \le c$,
$y \ge 0$. Write `certificate_gap(c, A, b, x, y, tol=1e-9)` that raises `ValueError` if $x$ is not primal feasible
or $y$ is not dual feasible (within `tol`), and otherwise returns $c^\top x - b^\top y$. The tests solve both LPs with
SciPy and check that the gap is 0 at the optimum and positive elsewhere.

```python starter
import numpy as np

def certificate_gap(c, A, b, x, y, tol=1e-9):
    pass
```

```python tests
import numpy as np
from scipy.optimize import linprog
c = np.array([3.0, 2.0, 4.0]); A = np.array([[1.0, 1.0, 2.0], [2.0, 0.0, 1.0], [0.0, 1.0, 3.0]]); b = np.array([4.0, 3.0, 5.0])
P = linprog(c, A_ub=-A, b_ub=-b, bounds=[(0, None)] * 3, method="highs")
D = linprog(-b, A_ub=A.T, b_ub=c, bounds=[(0, None)] * 3, method="highs")
assert abs(certificate_gap(c, A, b, P.x, D.x)) < 1e-7
assert certificate_gap(c, A, b, P.x + 1, D.x) > 0
assert certificate_gap(c, A, b, P.x, D.x / 2) > 0
for bad in [(np.zeros(3), D.x), (P.x, D.x + 10)]:
    try:
        certificate_gap(c, A, b, *bad)
        assert False, "infeasible input must raise ValueError"
    except ValueError:
        pass
```

:::solution
```python
import numpy as np

def certificate_gap(c, A, b, x, y, tol=1e-9):
    if np.any(x < -tol) or np.any(A @ x < b - tol):
        raise ValueError("x is not primal feasible")
    if np.any(y < -tol) or np.any(A.T @ y > c + tol):
        raise ValueError("y is not dual feasible")
    return float(c @ x - b @ y)
```
Weak duality for this pair is one line: $c^\top x \ge (A^\top y)^\top x = y^\top(Ax) \ge y^\top b$, using $x \ge 0$,
$A^\top y \le c$, $y \ge 0$ and $Ax \ge b$. So any feasible pair certifies $c^\top x - p^\star \le c^\top x - b^\top y$, and a
zero gap proves both are optimal. Checking feasibility first is essential: the "gap" of an infeasible pair
certifies nothing.
:::
:::

:::exercise [medium] A KKT checker
Write `kkt_residuals(grad_f0, grads, fvals, lam)` for a problem with inequality constraints only. Inputs: the
objective's gradient at $x$ (array of length $n$), the constraints' gradients at $x$ (array $m \times n$), the
constraint values $f_i(x)$ (length $m$), and multipliers $\lambda$ (length $m$). Return a tuple of four non-negative
numbers: the norm of the stationarity residual, the largest primal violation $\max(0, \max_i f_i)$, the largest
dual violation $\max(0, \max_i -\lambda_i)$, and $\max_i|\lambda_if_i|$. Test it on math-223's example: minimise
$(x-3)^2 + (y-2)^2$ subject to $x + y \le 2$, where $(1.5, 0.5)$ with $\lambda = 3$ is optimal.

```python starter
import numpy as np

def kkt_residuals(grad_f0, grads, fvals, lam):
    pass
```

```python tests
import numpy as np
def problem(p):
    x, y = p
    return np.array([2 * (x - 3), 2 * (y - 2)]), np.array([[1.0, 1.0]]), np.array([x + y - 2])
r = kkt_residuals(*problem((1.5, 0.5)), np.array([3.0]))
assert max(r) < 1e-12, r
r = kkt_residuals(*problem((1.0, 1.0)), np.array([3.0]))
assert r[0] > 0.5 and r[1] == 0, "feasible but not stationary"
r = kkt_residuals(*problem((3.0, 2.0)), np.array([0.0]))
assert r[0] == 0 and abs(r[1] - 3) < 1e-12, "stationary for f0 but infeasible"
r = kkt_residuals(*problem((1.5, 0.5)), np.array([-3.0]))
assert r[2] == 3
```

:::solution
```python
import numpy as np

def kkt_residuals(grad_f0, grads, fvals, lam):
    grads = np.atleast_2d(grads)
    stat = float(np.linalg.norm(grad_f0 + grads.T @ lam))
    primal = float(max(0.0, np.max(fvals)))
    dual = float(max(0.0, np.max(-lam)))
    comp = float(np.max(np.abs(lam * fvals)))
    return stat, primal, dual, comp
```
At $(1.5, 0.5)$: $\nabla f_0 = (-3, -3)$, $\nabla f_1 = (1, 1)$, so $\nabla f_0 + 3\nabla f_1 = 0$; the constraint is active and
$\lambda > 0$. All four residuals vanish, so by the sufficiency theorem (the problem is convex) the point is globally
optimal. Solvers report exactly these residuals, scaled, as their stopping test. With $\lambda = -3$ both
stationarity and dual feasibility fail: a negative multiplier would mean the constraint pulls the point
outwards, which a "$\le$" wall can never do.
:::
:::

:::exercise [medium] The least-norm dual
Write `least_norm_dual(A, b)` returning `(x_star, nu_star, gap)`, where $\nu^\star = -2(AA^\top)^{-1}b$ maximises
$g(\nu) = -\tfrac14\nu^\top AA^\top\nu - b^\top\nu$, $x^\star = -\tfrac12A^\top\nu^\star$, and `gap` is $x^{\star\top}x^\star - g(\nu^\star)$.
Use `np.linalg.solve`, not an explicit inverse.

```python starter
import numpy as np

def least_norm_dual(A, b):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
for m, n in [(1, 3), (3, 7), (10, 40)]:
    A = rng.normal(size=(m, n)); b = rng.normal(size=m)
    x, nu, gap = least_norm_dual(A, b)
    assert np.allclose(A @ x, b), "primal feasible"
    assert np.allclose(x, np.linalg.pinv(A) @ b), "equals the pseudoinverse solution"
    assert abs(gap) < 1e-9
    # any other feasible point has larger norm
    z = x + (np.eye(n) - np.linalg.pinv(A) @ A) @ rng.normal(size=n)
    assert np.allclose(A @ z, b) and z @ z >= x @ x - 1e-12
```

:::solution
```python
import numpy as np

def least_norm_dual(A, b):
    nu = -2 * np.linalg.solve(A @ A.T, b)
    x = -0.5 * A.T @ nu
    g = -0.25 * nu @ (A @ A.T) @ nu - b @ nu
    return x, nu, float(x @ x - g)
```
The dual is an unconstrained concave quadratic in $m$ variables, so it is solved by one $m \times m$ linear system
instead of a constrained problem in $n$ variables. Substituting gives $x^\star = A^\top(AA^\top)^{-1}b$ and both values
equal $b^\top(AA^\top)^{-1}b$. Geometrically, $x^\star$ lies in the row space of $A$, orthogonal to the null space,
which is why adding any null-space vector (the test's $z$) can only increase the norm.
:::
:::

:::exercise [hard] A duality gap in graph partitioning
For a symmetric $W$, the two-way partitioning problem minimises $x^\top Wx$ over $x \in \{-1,+1\}^n$. Prove the dual
bound $p^\star \ge n\,\lambda_{\min}(W)$. Write `eigen_bound(W)` and `brute_force(W)` (enumerate all $2^{n-1}$
partitions, using the symmetry $x \to -x$) and show on random instances that the bound holds and that the gap is
usually strictly positive. Find a matrix for which the gap is zero.

```python starter
import itertools
import numpy as np

def eigen_bound(W):
    pass

def brute_force(W):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
gaps = []
for trial in range(15):
    n = int(rng.integers(4, 12))
    B = rng.normal(size=(n, n)); W = (B + B.T) / 2
    lb, opt = eigen_bound(W), brute_force(W)
    assert lb <= opt + 1e-9, "weak duality"
    gaps.append(opt - lb)
assert sum(g > 1e-6 for g in gaps) >= 12, "the gap is usually positive"
n = 7
J = np.ones((n, n))
assert abs(eigen_bound(-J) - brute_force(-J)) < 1e-9, "a zero-gap instance"
```

:::hint
The Lagrangian is $x^\top Wx + \sum_i\nu_i(x_i^2 - 1) = x^\top(W + \operatorname{diag}\nu)x - \mathbf 1^\top\nu$. A quadratic form is
bounded below exactly when its matrix is positive semidefinite, and then its minimum is 0. Choose all $\nu_i$
equal. For a zero gap, look for a $W$ whose bottom eigenvector is a $\pm1$ vector.
:::

:::solution
**Proof.** $g(\nu) = \inf_x x^\top(W + \operatorname{diag}\nu)x - \mathbf 1^\top\nu$, which is $-\mathbf 1^\top\nu$ if
$W + \operatorname{diag}\nu \succeq 0$ and $-\infty$ otherwise. The choice $\nu = -\lambda_{\min}(W)\mathbf 1$ makes
$W - \lambda_{\min}I \succeq 0$, so it is dual feasible with $g = n\lambda_{\min}(W)$, a lower bound by weak duality.

```python
import itertools
import numpy as np

def eigen_bound(W):
    return W.shape[0] * float(np.linalg.eigvalsh(W)[0])

def brute_force(W):
    n = W.shape[0]
    best = np.inf
    for signs in itertools.product([-1.0, 1.0], repeat=n - 1):
        x = np.array((1.0,) + signs)          # fix x_0 = 1: x and -x give the same value
        best = min(best, x @ W @ x)
    return float(best)
```
The same bound has a direct reading: $x^\top Wx \ge \lambda_{\min}\|x\|^2 = n\lambda_{\min}$, with equality only if a $\pm1$
vector is a bottom eigenvector. For $W = -J$, the vector $\mathbf 1$ is a bottom eigenvector (eigenvalue $-n$), and
$x = \mathbf 1$ achieves $-n^2 = n\lambda_{\min}$: zero gap. For random $W$, no sign vector is an eigenvector and the gap
is positive. Optimising $g$ over all $\nu$, not just constant ones, is a semidefinite program whose value is at least
the eigenvalue bound; Goemans and Williamson rounded its solution with a random hyperplane to get a 0.878
approximation for max cut.
:::
:::

:::exercise [hard] Dual ascent for a shared budget
Agents $i = 1..n$ have costs $f_i(x_i) = \tfrac12c_i(x_i - t_i)^2$ ($c_i > 0$) and must share a budget: $\sum_ix_i = B$.
Write `dual_ascent(c, t, B, alpha, iters)` that starts from $\nu = 0$, repeats $x_i \leftarrow t_i - \nu/c_i$ and
$\nu \leftarrow \nu + \alpha(\sum_ix_i - B)$, and returns `(x, nu, g_history)`, where `g_history` lists $g(\nu)$ at
each iterate. Derive $g$, the optimal price $\nu^\star$, and the step sizes for which the iteration converges.

```python starter
import numpy as np

def dual_ascent(c, t, B, alpha, iters):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
c = rng.uniform(0.5, 3, 20); t = rng.uniform(0, 10, 20); B = 60.0
S = np.sum(1 / c)
nu_star = (t.sum() - B) / S
x_star = t - nu_star / c
p_star = 0.5 * np.sum(c * (x_star - t) ** 2)
x, nu, hist = dual_ascent(c, t, B, alpha=1.0 / S, iters=3)
assert abs(nu - nu_star) < 1e-9 and np.allclose(x, x_star), "step 1/S is exact for a quadratic"
x, nu, hist = dual_ascent(c, t, B, alpha=0.5 / S, iters=60)
assert abs(x.sum() - B) < 1e-8 and abs(nu - nu_star) < 1e-8
assert all(h <= p_star + 1e-9 for h in hist), "weak duality at every iterate"
assert all(b >= a - 1e-12 for a, b in zip(hist, hist[1:])), "the dual value never decreases"
x, nu, hist = dual_ascent(c, t, B, alpha=2.5 / S, iters=60)
assert abs(nu - nu_star) > 1, "too large a step diverges"
```

:::hint
$L = \sum_i\tfrac12c_i(x_i - t_i)^2 + \nu(\sum_ix_i - B)$, minimised at $x_i = t_i - \nu/c_i$. Substitute to get a concave
quadratic $g(\nu) = \nu(\sum_it_i - B) - \tfrac{\nu^2}{2}S$ with $S = \sum_i 1/c_i$. Gradient ascent on a quadratic with
curvature $S$ converges for $0 < \alpha < 2/S$.
:::

:::solution
```python
import numpy as np

def dual_ascent(c, t, B, alpha, iters):
    c, t = np.asarray(c, float), np.asarray(t, float)
    S = np.sum(1 / c)
    g = lambda nu: nu * (t.sum() - B) - 0.5 * nu ** 2 * S
    nu, hist = 0.0, []
    for _ in range(iters):
        x = t - nu / c                       # each agent's best response to the price
        hist.append(g(nu))
        nu = nu + alpha * (x.sum() - B)      # raise the price if demand exceeds the budget
    x = t - nu / c
    return x, nu, hist
```
$g(\nu) = \nu(\sum t - B) - \tfrac12\nu^2S$ is concave with maximiser $\nu^\star = (\sum t - B)/S$, and the dual gradient is
$g'(\nu) = \sum_ix_i(\nu) - B$, the excess demand. The update is gradient ascent:
$\nu_{k+1} - \nu^\star = (1 - \alpha S)(\nu_k - \nu^\star)$, which converges exactly when $|1 - \alpha S| < 1$, that is
$0 < \alpha < 2/S$. In that range $g$ also increases at every step, because
$g(\nu_{k+1}) - g(\nu_k) = \tfrac S2(\nu_k - \nu^\star)^2\big(1 - (1 - \alpha S)^2\big) > 0$. With $\alpha = 1/S$ one step lands on $\nu^\star$. Strong
duality holds (a convex quadratic with one affine constraint), so the agents' best responses at $\nu^\star$ form the
optimal allocation, and each $g(\nu_k)$ along the way is a certified lower bound on the total cost.
:::
:::

:::summary
- The **Lagrangian** adds priced constraints to the objective; the **dual function** $g(\lambda,\nu) = \inf_x L$ is always concave.
- **Weak duality**: $g(\lambda,\nu) \le p^\star$ whenever $\lambda \ge 0$, so any dual feasible point certifies a lower bound, and the **duality gap** bounds suboptimality.
- Duals are derived mechanically; conditions for $\inf_x L > -\infty$ become dual constraints. LP duality, least-norm solutions, maximum entropy (exponential families) and the SVM all come out this way, often through **convex conjugates**.
- **Slater's condition** (strict feasibility) gives **strong duality** for convex problems; the proof is a separating hyperplane. Non-convex problems such as graph partitioning usually have gaps, and their duals are relaxations.
- **KKT** (feasibility, $\lambda \ge 0$, complementary slackness, stationarity) is necessary under strong duality and sufficient for convex problems.
- Optimal multipliers are **sensitivities**: $p^\star(u) \ge p^\star(0) - \lambda^{\star\top}u$, and **dual decomposition** turns them into prices that coordinate distributed solvers.
:::
