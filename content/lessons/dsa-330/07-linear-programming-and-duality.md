---
title: "Linear programming and duality"
minutes: 100
objectives:
  - "Model optimisation problems as linear programs and solve them with scipy's linprog"
  - "Explain why an optimum lies at a vertex and how the simplex method moves between vertices"
  - "Write the dual of a linear program, prove weak duality and use complementary slackness"
  - "See max-flow min-cut as LP duality, and use LP relaxation and rounding to approximate hard problems"
---

In 1947 George Dantzig was working for the US Air Force on a question that sounds like
paperwork: how to schedule training, supplies and deployment so that the whole programme
cost as little as possible, subject to hundreds of constraints. He wrote the problem as a
**linear program**, a list of linear inequalities and a linear quantity to optimise, and
invented the **simplex method** to solve it. Within a few years linear programming was
scheduling oil refineries, airline crews and diets; today it routes freight, prices
electricity, allocates advertising budgets and sits inside nearly every industrial
optimisation solver. For a theoretical computer scientist it is something more: a single
framework in which max flow, min cut, matching, vertex cover and zero-sum games are all
special cases, and in which **duality** explains, all at once, why lesson 1's flows and
cuts and lesson 2's matchings and covers come in matching pairs.

## Modelling with linear programs

A **linear program** (LP) asks for real numbers $x_1, \dots, x_n$, the **decision
variables**, that maximise (or minimise) a linear **objective function**
$c_1 x_1 + \dots + c_n x_n$ subject to linear **constraints**, each of the form
$a_1 x_1 + \dots + a_n x_n \le b$, $\ge b$ or $= b$. We will mostly use the
**standard form**
$$\text{maximise } c^\top x \quad \text{subject to } Ax \le b,\ x \ge 0,$$
where $A$ is an $m \times n$ matrix, $b \in \mathbb{R}^m$ and $c \in \mathbb{R}^n$. Any LP can
be put in this form: a $\ge$ constraint is a $\le$ constraint times $-1$, an equality is two
inequalities, a free variable is a difference of two non-negative ones, and minimising
$c^\top x$ is maximising $-c^\top x$. A point $x$ satisfying all constraints is **feasible**;
the set of feasible points is the **feasible region**. An LP is **infeasible** if that set is
empty and **unbounded** if the objective can be made arbitrarily large.

The word "linear" is the whole point. No products of variables, no $x^2$, no "if". That
restriction is what makes LPs solvable fast and with certificates of optimality.

Here is the running example. A workshop makes chairs and tables.

| | chair | table | available |
|---|---|---|---|
| wood (units) | 2 | 4 | 100 |
| labour (hours) | 3 | 2 | 90 |
| finishing (hours) | 0 | 1 | 20 |
| profit | 20 | 35 | |

With $x_1$ chairs and $x_2$ tables per week:
$$\begin{aligned}
\text{maximise } & 20x_1 + 35x_2\\
\text{subject to } & 2x_1 + 4x_2 \le 100 \quad \text{(wood)}\\
& 3x_1 + 2x_2 \le 90 \quad \text{(labour)}\\
& x_2 \le 20 \quad \text{(finishing)}\\
& x_1, x_2 \ge 0.
\end{aligned}$$

`scipy.optimize.linprog` minimises, so we negate the objective. It uses the HiGHS solvers by
default.

```python run
from scipy.optimize import linprog

c = [20, 35]                                  # profit per chair, per table
A = [[2, 4], [3, 2], [0, 1]]                  # wood, labour, finishing
b = [100, 90, 20]
res = linprog([-v for v in c], A_ub=A, b_ub=b, bounds=[(0, None), (0, None)])
print("status:", res.message)
print("chairs, tables:", res.x, " profit:", -res.fun)
used = [round(float(sum(a * x for a, x in zip(row, res.x))), 6) for row in A]
print("resources used:", used, "of", b)
```

The best plan is 20 chairs and 15 tables for a profit of 925, using all the wood and all the
labour but only 15 of the 20 finishing hours.

:::note LP versus integer programming
The LP allows fractional answers such as 12.5 chairs. Here the optimum happened to be whole.
If we *require* integers we have an **integer linear program** (ILP), which is NP-hard in
general (theory-280): solvers attack it with branch and bound (dsa-231 lesson 7), using LP
solutions as bounds. Section 5 shows how LPs still help with integer problems.
:::

## The geometry of LPs and the simplex method

With two variables we can draw the LP. Each constraint $a^\top x \le b$ is a **half-plane**;
the feasible region is their intersection, a convex polygon. The objective's level sets
$20x_1 + 35x_2 = z$ are parallel lines; increasing $z$ slides the line across the polygon,
and the last point it touches is optimal.

```python run
import numpy as np
import matplotlib.pyplot as plt

x1 = np.linspace(0, 40, 400)
fig, ax = plt.subplots(figsize=(5, 4.5))
ax.plot(x1, (100 - 2 * x1) / 4, label="wood: 2x1 + 4x2 = 100")
ax.plot(x1, (90 - 3 * x1) / 2, label="labour: 3x1 + 2x2 = 90")
ax.plot(x1, 20 + 0 * x1, label="finishing: x2 = 20")
# shade the feasible region: below all three lines, in the first quadrant
X, Y = np.meshgrid(np.linspace(0, 40, 300), np.linspace(0, 30, 300))
ok = (2 * X + 4 * Y <= 100) & (3 * X + 2 * Y <= 90) & (Y <= 20)
ax.contourf(X, Y, ok, levels=[0.5, 1], alpha=0.25)
for z in (500, 925):
    ax.plot(x1, (z - 20 * x1) / 35, "--", color="grey")
ax.plot(20, 15, "ko")
ax.annotate("optimum (20, 15), profit 925", (20, 15), (21, 19))
ax.set_xlim(0, 40); ax.set_ylim(0, 30)
ax.set_xlabel("chairs x1"); ax.set_ylabel("tables x2")
ax.legend(fontsize=7, loc="upper right")
plt.show()
for v in [(0, 0), (30, 0), (20, 15), (10, 20), (0, 20)]:
    print("vertex", v, "profit", 20 * v[0] + 35 * v[1])
```

The optimum sits at a **vertex** (corner) of the polygon, where two constraints are tight.
This holds in any dimension. The feasible region of an LP is a **polyhedron**, an
intersection of half-spaces, and it is **convex**: the segment between two feasible points
is feasible. A **vertex** is a feasible point that is not the midpoint of two other feasible
points; in $\mathbb{R}^n$ it is a point where $n$ linearly independent constraints are tight.

:::theorem Optimal vertices
If an LP in standard form has an optimal solution, then some vertex of its feasible region
is optimal. There are finitely many vertices (at most $\binom{m+n}{n}$).
:::

:::proof
(Sketch.) Take an optimal $x$ with as many tight constraints as possible. If it is not a
vertex, it is the midpoint of two feasible points $x \pm d$ with $d \ne 0$. Since $x$ is
optimal, $c^\top(x + d) \le c^\top x$ and $c^\top(x - d) \le c^\top x$, so $c^\top d = 0$:
every point $x + td$ on the line is equally good while it stays feasible. Every constraint
tight at $x$ stays tight along the line (it holds with equality at $x$ and with $\le$ at
both $x \pm d$). Because the region has no lines in it ($x \ge 0$), moving along $\pm d$
eventually makes a *new* constraint tight, giving an optimal point with more tight
constraints: a contradiction. A vertex is determined by which $n$ of the $m + n$
constraints are tight, which bounds their number.
:::

So in principle we could try all vertices, which is exponential. The **simplex method**
walks instead: start at a vertex, and repeatedly move along an edge of the polyhedron to an
adjacent vertex with a better objective, until no neighbour is better. Because the region is
convex and the objective linear, a vertex with no better neighbour is optimal globally.

Here is a compact textbook version for LPs with $b \ge 0$, where the origin is a feasible
starting vertex. It keeps a **tableau**, adds one **slack variable** per constraint to turn
$Ax \le b$ into equations, and **pivots** to change which variables are non-zero (the
**basis**). Exact `Fraction` arithmetic avoids rounding, and **Bland's rule** (always pick the
lowest-numbered improving variable) prevents cycling.

```python run
from fractions import Fraction
import random
from scipy.optimize import linprog

def simplex(A, b, c):
    """Maximise c.x subject to A x <= b, x >= 0, assuming every b_i >= 0.
    Returns (value, x) with exact fractions, or None if the LP is unbounded."""
    m, n = len(A), len(c)
    T = [[Fraction(v) for v in A[i]] + [Fraction(int(i == j)) for j in range(m)]
         + [Fraction(b[i])] for i in range(m)]               # rows: [A | I | b]
    z = [Fraction(-v) for v in c] + [Fraction(0)] * (m + 1)  # objective row
    basis = [n + i for i in range(m)]                        # slacks start in the basis
    while True:
        col = next((j for j in range(n + m) if z[j] < 0), None)   # Bland: first improving
        if col is None:
            break                                            # no improving edge: optimal
        rows = [i for i in range(m) if T[i][col] > 0]
        if not rows:
            return None                                      # the edge goes on for ever
        r = min(rows, key=lambda i: (T[i][-1] / T[i][col], basis[i]))  # ratio test
        piv = T[r][col]
        T[r] = [v / piv for v in T[r]]
        for i in range(m):
            if i != r and T[i][col] != 0:
                f = T[i][col]
                T[i] = [a - f * p for a, p in zip(T[i], T[r])]
        f = z[col]
        z = [a - f * p for a, p in zip(z, T[r])]
        basis[r] = col
    x = [Fraction(0)] * (n + m)
    for i, j in enumerate(basis):
        x[j] = T[i][-1]
    return z[-1], x[:n]

val, x = simplex([[2, 4], [3, 2], [0, 1]], [100, 90, 20], [20, 35])
print("workshop:", val, [str(v) for v in x])

rng = random.Random(0)
for trial in range(200):
    m, n = rng.randint(1, 5), rng.randint(1, 5)
    A = [[rng.randint(-3, 6) for _ in range(n)] for _ in range(m)]
    b = [rng.randint(0, 20) for _ in range(m)]
    c = [rng.randint(-5, 9) for _ in range(n)]
    ours = simplex(A, b, c)
    ref = linprog([-v for v in c], A_ub=A, b_ub=b, bounds=[(0, None)] * n)
    if ours is None:
        assert ref.status == 3, "both should report unbounded"
    else:
        assert abs(float(ours[0]) + ref.fun) < 1e-7
print("200 random LPs: simplex agrees with scipy (HiGHS)")
```

:::aside Going deeper: how fast is simplex?
In practice the simplex method takes a number of pivots roughly proportional to the number
of constraints, and it remains a workhorse of commercial solvers. But in 1972 Victor Klee
and George Minty built a squashed cube in $n$ dimensions on which Dantzig's pivot rule
visits all $2^n$ vertices. Whether *some* pivot rule is always polynomial is still open. The
first polynomial-time algorithm for LP was Leonid Khachiyan's **ellipsoid method** (1979), a
theoretical landmark but slow in practice; Narendra Karmarkar's **interior-point method**
(1984) is polynomial *and* fast, moving through the inside of the polyhedron rather than
along its edges. Spielman and Teng's **smoothed analysis** (2001) explained simplex's
practical speed: tiny random perturbations of any input make the expected number of pivots
polynomial. HiGHS, the solver behind `linprog`, implements both simplex and interior-point
methods.
:::

## Duality

Can the workshop *prove* that 925 is the best possible profit, without asking anyone to
trust a solver? Try combining the constraints. Multiply the wood constraint by $y_1 \ge 0$,
labour by $y_2 \ge 0$ and finishing by $y_3 \ge 0$, and add:
$$(2y_1 + 3y_2)\,x_1 + (4y_1 + 2y_2 + y_3)\,x_2 \le 100y_1 + 90y_2 + 20y_3.$$
If the coefficients on the left are at least the profits, $2y_1 + 3y_2 \ge 20$ and
$4y_1 + 2y_2 + y_3 \ge 35$, then for any feasible $x \ge 0$ the profit
$20x_1 + 35x_2$ is at most the left side, hence at most $100y_1 + 90y_2 + 20y_3$. Every such
$y$ gives an **upper bound**. The best bound is itself an LP, the **dual**:
$$\text{minimise } 100y_1 + 90y_2 + 20y_3 \quad \text{s.t. } 2y_1 + 3y_2 \ge 20,\
4y_1 + 2y_2 + y_3 \ge 35,\ y \ge 0.$$
In general, the **primal** and **dual** pair is
$$\text{(P)}\ \max\ c^\top x \ \text{ s.t. } Ax \le b,\ x \ge 0
\qquad\qquad
\text{(D)}\ \min\ b^\top y \ \text{ s.t. } A^\top y \ge c,\ y \ge 0.$$
One dual variable per primal constraint, one dual constraint per primal variable; the
objective and the right-hand side swap roles. The dual of the dual is the primal.

:::theorem Weak duality
If $x$ is feasible for (P) and $y$ is feasible for (D), then $c^\top x \le b^\top y$.
:::

:::proof
$c^\top x \le (A^\top y)^\top x = y^\top A x \le y^\top b$. The first inequality uses
$A^\top y \ge c$ and $x \ge 0$; the second uses $Ax \le b$ and $y \ge 0$.
:::

So any feasible dual solution certifies an upper bound, and if a primal and a dual solution
have **equal** objective values, both are optimal: exactly the flow-and-cut certificate of
lesson 1. The deep fact is that such a pair always exists.

:::theorem Strong duality (von Neumann; Gale, Kuhn and Tucker, 1951)
If the primal has an optimal solution, so does the dual, and their optimal values are equal:
$\max c^\top x = \min b^\top y$. If the primal is unbounded, the dual is infeasible (and vice
versa).
:::

The proof needs a separating-hyperplane argument (**Farkas' lemma**: either $Ax \le b$ has a
solution, or some non-negative combination of the rows proves it has none); alternatively,
when the simplex method stops, the final objective row *is* an optimal dual solution. A
careful treatment is in Matoušek and Gärtner's *Understanding and Using Linear Programming*.

Weak duality's two inequalities become equalities exactly at optimal pairs, which gives a
practical test.

:::theorem Complementary slackness
Feasible $x$ and $y$ are both optimal if and only if
(1) for every $i$, $y_i = 0$ or the $i$-th primal constraint is tight, and
(2) for every $j$, $x_j = 0$ or the $j$-th dual constraint is tight.
:::

:::proof
In the weak-duality chain, $c^\top x = (A^\top y)^\top x$ exactly when
$\sum_j x_j\big((A^\top y)_j - c_j\big) = 0$, a sum of non-negative terms, so each term is
zero: that is (2). Likewise $y^\top Ax = y^\top b$ exactly when
$\sum_i y_i\big(b_i - (Ax)_i\big) = 0$: that is (1). Both hold iff $c^\top x = b^\top y$, which
by weak and strong duality happens iff both are optimal.
:::

:::example Pricing the workshop's resources
**Problem.** Solve the workshop's dual, check that its optimum equals 925, verify
complementary slackness, and interpret the dual values.

**Plan.** Complementary slackness predicts the answer: finishing is not tight
($15 < 20$), so $y_3 = 0$; both $x_1, x_2 > 0$, so both dual constraints are tight. Solve
those two equations, then confirm with `linprog`.

**Solution.**

1. $y_3 = 0$, and $2y_1 + 3y_2 = 20$, $4y_1 + 2y_2 = 35$.
2. Doubling the first equation and subtracting the second gives $4y_2 = 5$, so
   $y_2 = 1.25$, and then $y_1 = (20 - 3.75)/2 = 8.125$.
3. Dual objective: $100 \times 8.125 + 90 \times 1.25 + 20 \times 0 = 812.5 + 112.5 = 925$.

```python run
from scipy.optimize import linprog
import numpy as np

A = np.array([[2, 4], [3, 2], [0, 1]])
b = np.array([100, 90, 20])
c = np.array([20, 35])
primal = linprog(-c, A_ub=A, b_ub=b, bounds=[(0, None)] * 2)
dual = linprog(b, A_ub=-A.T, b_ub=-c, bounds=[(0, None)] * 3)   # A^T y >= c as -A^T y <= -c
x, y = primal.x, dual.x
print("primal optimum", -primal.fun, "at x =", x)
print("dual optimum  ", dual.fun, "at y =", y)
print("primal slack b - Ax:", b - A @ x, "  times y:", y * (b - A @ x))
print("dual slack A^T y - c:", A.T @ y - c, "  times x:", x * (A.T @ y - c))
```

**Check.** Both optima are 925, and every product of a slack with its partner variable is
zero. The dual values are **shadow prices**: one more unit of wood would raise the best
profit by 8.125, one more labour hour by 1.25, and extra finishing time is worth nothing
because some is already left over. (For small changes; a large change can move the optimum
to a different vertex.) A manager who is offered wood at 6 per unit should buy; at 10, not.
:::

## Max flow, min cut and integrality, through duality

Lesson 1's max-flow problem is an LP. With a variable $f_e$ for each edge,
$$\text{maximise } \sum_{e \text{ out of } s} f_e - \sum_{e \text{ into } s} f_e
\quad \text{s.t. } \sum_{e \text{ into } v} f_e = \sum_{e \text{ out of } v} f_e \ (v \ne s, t),
\quad 0 \le f_e \le c_e.$$
Its dual (after a little algebra) has a variable $d_e \ge 0$ for each edge, think of it as
"how much of edge $e$ is cut", and a potential $p_v$ for each vertex:
$$\text{minimise } \sum_e c_e d_e \quad \text{s.t. } d_{uv} \ge p_u - p_v \text{ for every edge } (u, v),
\quad p_s - p_t \ge 1,\quad d \ge 0.$$
Any $s$-$t$ cut $(S, T)$ is a feasible dual solution: $p_v = 1$ on $S$, $0$ on $T$, and
$d_e = 1$ exactly on edges from $S$ to $T$; its objective is the cut capacity. The dual is
a "fractional cut", and strong duality says max flow equals min fractional cut. What makes
this the max-flow min-cut theorem is that the dual always has an **integral** optimal
solution, a genuine cut.

That integrality is no accident. The constraint matrix of a flow LP (and of bipartite
matching) is **totally unimodular**: every square submatrix has determinant $0$, $+1$ or
$-1$. By Cramer's rule, every vertex of $\{x : Ax \le b\}$ then has integer coordinates
whenever $b$ is integral. Since LP optima occur at vertices, these LPs have integral optimal
solutions automatically: the integrality theorem of lesson 1 and König's theorem of lesson 2
are both instances.

```python run
import random
import numpy as np
import networkx as nx
from scipy.optimize import linprog

def lp_max_flow(n, edges, s, t):
    m = len(edges)
    obj = np.zeros(m)                         # maximise net flow out of s
    for k, (u, v, cap) in enumerate(edges):
        if u == s: obj[k] -= 1                # linprog minimises, so negate
        if v == s: obj[k] += 1
    A_eq, b_eq = [], []
    for w in range(n):                        # conservation at every other vertex
        if w in (s, t):
            continue
        row = np.zeros(m)
        for k, (u, v, cap) in enumerate(edges):
            if v == w: row[k] += 1
            if u == w: row[k] -= 1
        A_eq.append(row)
        b_eq.append(0)
    res = linprog(obj, A_eq=A_eq or None, b_eq=b_eq or None,
                  bounds=[(0, cap) for (_, _, cap) in edges])
    return -res.fun, res.x

E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
value, f = lp_max_flow(6, E, 0, 5)
print("LP max flow on the railway network:", round(value, 6))
print("flows:", np.round(f, 6))

rng = random.Random(3)
for trial in range(100):
    n = rng.randint(2, 7)
    edges = {(rng.randrange(n), rng.randrange(n)): rng.randint(1, 9) for _ in range(12)}
    edges = [(u, v, c) for (u, v), c in edges.items() if u != v]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    G.add_weighted_edges_from(edges, weight="capacity")
    lp_value, _ = lp_max_flow(n, edges, 0, n - 1)
    assert abs(lp_value - nx.maximum_flow_value(G, 0, n - 1)) < 1e-6
print("100 random networks: LP value equals networkx max flow")
```

The LP flow values come out as whole numbers, as total unimodularity predicts (the solver
returns a vertex). Specialised flow algorithms remain much faster than a general LP solver,
but the LP view explains *why* the theorems hold and lets you add side constraints that no
flow algorithm handles.

## LP relaxation and rounding

Most combinatorial problems are integer programs that are NP-hard, such as **minimum vertex
cover** in a general graph: choose the fewest vertices touching every edge (in bipartite
graphs König made it easy). Write it as an ILP with $x_v \in \{0, 1\}$:
$$\text{minimise } \sum_v x_v \quad \text{s.t. } x_u + x_v \ge 1 \text{ for every edge } (u, v),
\quad x_v \in \{0, 1\}.$$
The **LP relaxation** replaces $x_v \in \{0, 1\}$ by $0 \le x_v \le 1$. It can be solved in
polynomial time, and since it allows more solutions, its optimum $\text{LP}$ is a lower bound:
$\text{LP} \le \text{OPT}$. Now **round**: take every $v$ with $x_v \ge \frac12$.

:::theorem LP rounding is a 2-approximation for vertex cover
The rounded set $C = \{v : x_v \ge \frac12\}$ is a vertex cover with $|C| \le 2\,\text{OPT}$.
:::

:::proof
For each edge, $x_u + x_v \ge 1$, so at least one of $x_u, x_v$ is at least $\frac12$, and
that endpoint is in $C$: $C$ is a cover. Each $v \in C$ has $2x_v \ge 1$, so
$|C| \le \sum_{v \in C} 2x_v \le 2\sum_v x_v = 2\,\text{LP} \le 2\,\text{OPT}$.
:::

The **integrality gap**, the worst ratio $\text{OPT}/\text{LP}$, limits what any rounding of
this LP can prove. For a triangle, $x = (\frac12, \frac12, \frac12)$ gives $\text{LP} = 1.5$
while $\text{OPT} = 2$; on large complete graphs the ratio approaches 2. This pattern
(relax, solve, round, compare with the LP bound) is the core of **approximation algorithms**,
a rich field covered in Williamson and Shmoys' *The Design of Approximation Algorithms*.

:::example Rounding a vertex cover
**Problem.** For a random graph on 12 vertices, compute the LP relaxation of vertex cover,
round it, and compare with the true minimum found by brute force.

**Plan.** One `linprog` call with a constraint $-x_u - x_v \le -1$ per edge; round at
$\frac12$; brute-force all $2^{12}$ subsets for the optimum.

**Solution.**

```python run
import itertools, random
from scipy.optimize import linprog

rng = random.Random(5)
n = 12
edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.3]
A = []
for u, v in edges:
    row = [0] * n
    row[u] = row[v] = -1
    A.append(row)
res = linprog([1] * n, A_ub=A, b_ub=[-1] * len(edges), bounds=[(0, 1)] * n)
cover = [v for v in range(n) if res.x[v] >= 0.5 - 1e-9]
assert all(u in cover or v in cover for u, v in edges)
opt = next(k for k in range(n + 1)
           for C in itertools.combinations(range(n), k)
           if all(u in C or v in C for u, v in edges))
print("edges:", len(edges))
print("LP value:", round(res.fun, 3), " LP solution values:", sorted(set(round(float(x), 3) for x in res.x)))
print("rounded cover size:", len(cover), " optimum:", opt, " ratio %.2f" % (len(cover) / opt))
```

1. The LP lower bound is at most the optimum, and the rounded cover is at most twice the LP.
2. Notice that the LP values are all $0$, $\frac12$ or $1$: vertex cover's LP is
   **half-integral** (Nemhauser and Trotter, 1974), which is why rounding at $\frac12$ is natural.

**Check.** The printed numbers satisfy $\text{LP} \le \text{OPT} \le |C| \le 2\,\text{LP}$, as
the theorem guarantees.
:::

Duality also settles **two-player zero-sum games**. If the row player picks row $i$ and the
column player column $j$, the column player pays $M_{ij}$. A row player choosing a random
row with probabilities $p$ guarantees $\min_j \sum_i p_i M_{ij}$; maximising that is an LP,
and the column player's best mixed strategy is its dual. Strong duality is then John von
Neumann's **minimax theorem** (1928): the best guarantee each player can secure is the same
number, the **value** of the game. The last exercise computes it.

## Common mistakes

:::warning Mistakes to watch for
1. **Sign conventions in `linprog`.** It *minimises* and takes $\le$ constraints. Negate a
   maximisation objective (and the reported value), and write $a^\top x \ge b$ as
   $-a^\top x \le -b$.
2. **Forgetting the default bounds.** `linprog` assumes $x \ge 0$ unless you pass `bounds`.
   A free variable needs `(None, None)`.
3. **Writing the dual mechanically from the wrong form.** First put the primal in standard
   form (max, $\le$, $x \ge 0$); otherwise the signs of dual variables and inequalities come
   out wrong. Check with a solver that the optimal values agree.
4. **Treating LP answers as integers.** An LP optimum can be fractional. Unless the matrix
   is totally unimodular, rounding needs an argument (and may be infeasible).
5. **Reading shadow prices as valid for any change.** Dual values give the rate of change
   only while the same constraints stay tight.
6. **Comparing floats exactly.** Solvers return values like $14.999999999$. Compare with a
   tolerance, or use exact arithmetic for small problems.
:::

:::quiz Quick check
- q: "What is the dual of: maximise $3x_1 + 2x_2$ subject to $x_1 + x_2 \\le 4$, $x_1 + 3x_2 \\le 6$, $x \\ge 0$?"
  options: ["Minimise $4y_1 + 6y_2$ s.t. $y_1 + y_2 \\ge 3$, $y_1 + 3y_2 \\ge 2$, $y \\ge 0$", "Minimise $3y_1 + 2y_2$ s.t. $y_1 + y_2 \\ge 4$, $y_1 + 3y_2 \\ge 6$, $y \\ge 0$", "Maximise $4y_1 + 6y_2$ s.t. $y_1 + y_2 \\le 3$, $y_1 + 3y_2 \\le 2$", "Minimise $4y_1 + 6y_2$ s.t. $y_1 + 3y_2 \\ge 3$, $y_1 + y_2 \\ge 2$, $y \\ge 0$"]
  answer: A
  solution: |
    1. The primal is in standard form with rows $(1, 1)$ and $(1, 3)$ of $A$, $b = (4, 6)$ and $c = (3, 2)$.
    2. The dual minimises $b^\top y = 4y_1 + 6y_2$ subject to $A^\top y \ge c$. The columns of $A$ are $(1, 1)$ and $(1, 3)$, giving $y_1 + y_2 \ge 3$ and $y_1 + 3y_2 \ge 2$.
    3. So **A**. B swaps $b$ and $c$; C has the wrong direction; D uses the rows of $A$ instead of its columns (forgets the transpose).
- q: "A primal maximisation LP has a feasible solution with value 40, and its dual has a feasible solution with value 40. What follows?"
  options: ["Both solutions are optimal", "Only the primal solution is optimal", "The LP is unbounded", "Nothing, without solving the LP"]
  answer: A
  solution: |
    1. Weak duality: every primal value is at most every dual value.
    2. So no primal solution exceeds 40 (the dual bound) and no dual solution is below 40 (the primal value): both are optimal, **A**.
    3. B is half the conclusion; C is impossible because a feasible dual bounds the primal; D ignores weak duality.
- q: "At an optimal pair, the third primal constraint is slack (strictly less than its bound). What does complementary slackness say?"
  options: ["The third dual variable is 0", "The third primal variable is 0", "The third dual constraint is tight", "The third dual variable is positive"]
  answer: A
  solution: |
    1. Condition (1): for each primal constraint $i$, either it is tight or $y_i = 0$.
    2. The third constraint is slack, so $y_3 = 0$: **A**. Economically, a resource with spare capacity has shadow price zero.
    3. B and C concern condition (2), about primal *variables* and dual *constraints*; D contradicts the condition.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["If an LP has an optimum, some vertex of the feasible region is optimal", "The simplex method is known to take polynomially many pivots for every LP", "LP rounding at 1/2 gives a vertex cover at most twice the minimum", "The max-flow LP has an integral optimal solution when capacities are integers"]
  answer: [A, C, D]
  solution: |
    1. A is the optimal-vertex theorem.
    2. B is false: Klee-Minty cubes make classic pivot rules take exponentially many steps; polynomial-time LP algorithms are the ellipsoid and interior-point methods.
    3. C is the rounding theorem: the rounded set is a cover of size at most $2\,\text{LP} \le 2\,\text{OPT}$.
    4. D follows from total unimodularity (or from lesson 1's integrality theorem).
    5. So the answer is **A, C and D**.
:::

## Exercises

:::exercise [easy] Feasible, and how good?
Write `evaluate(A, b, c, x, tol=1e-9)` for the standard-form LP $\max c^\top x$,
$Ax \le b$, $x \ge 0$. Return a pair `(feasible, value)`: whether $x$ satisfies every
constraint (within `tol`) and the objective value $c^\top x$.

```python starter
def evaluate(A, b, c, x, tol=1e-9):
    pass
```

```python tests
A = [[2, 4], [3, 2], [0, 1]]
b = [100, 90, 20]
c = [20, 35]
assert evaluate(A, b, c, [20, 15]) == (True, 925)
assert evaluate(A, b, c, [0, 0]) == (True, 0)
assert evaluate(A, b, c, [30, 1])[0] is False, "labour: 92 > 90"
assert evaluate(A, b, c, [-1, 5])[0] is False, "x must be non-negative"
assert evaluate(A, b, c, [10, 20]) == (True, 900)
feasible, value = evaluate(A, b, c, [20.0000000001, 15])
assert feasible, "tiny rounding errors are tolerated"
```

:::solution
```python
def evaluate(A, b, c, x, tol=1e-9):
    nonneg = all(v >= -tol for v in x)
    rows_ok = all(sum(a * v for a, v in zip(row, x)) <= bi + tol for row, bi in zip(A, b))
    value = sum(ci * v for ci, v in zip(c, x))
    return nonneg and rows_ok, value
```
Feasibility means every constraint row and every sign constraint holds. The tolerance
matters whenever $x$ comes from a floating-point solver, which can overshoot a tight
constraint by $10^{-12}$ or so.
:::
:::

:::exercise [easy] Write the dual
Write `dual(A, b, c)` that, for the primal $\max c^\top x$ s.t. $Ax \le b$, $x \ge 0$, returns
`(A2, b2, c2)` describing the dual **also in standard form**: $\max\ c_2^\top y$ s.t.
$A_2 y \le b_2$, $y \ge 0$ (so $c_2 = -b$, $A_2 = -A^\top$, $b_2 = -c$, and the dual's optimal
value is the negative of this maximum). Use plain lists. The tests solve both with `linprog`.

```python starter
def dual(A, b, c):
    pass
```

```python tests
from scipy.optimize import linprog
import random

def solve_std(A, b, c):
    r = linprog([-v for v in c], A_ub=A, b_ub=b, bounds=[(0, None)] * len(c))
    return -r.fun if r.status == 0 else None

A2, b2, c2 = dual([[1, 1], [1, 3]], [4, 6], [3, 2])
assert A2 == [[-1, -1], [-1, -3]] and b2 == [-3, -2] and c2 == [-4, -6]
rng = random.Random(1)
checked = 0
for _ in range(200):
    m, n = rng.randint(1, 4), rng.randint(1, 4)
    A = [[rng.randint(0, 5) for _ in range(n)] for _ in range(m)]
    b = [rng.randint(1, 10) for _ in range(m)]
    c = [rng.randint(-3, 6) for _ in range(n)]
    p = solve_std(A, b, c)
    if p is None:
        continue
    A2, b2, c2 = dual(A, b, c)
    d = solve_std(A2, b2, c2)
    assert d is not None and abs(p + d) < 1e-7, "strong duality: max c.x = min b.y"
    checked += 1
assert checked > 50
```

:::solution
```python
def dual(A, b, c):
    m, n = len(A), len(c)
    A2 = [[-A[i][j] for i in range(m)] for j in range(n)]     # -A transposed
    b2 = [-cj for cj in c]
    c2 = [-bi for bi in b]
    return A2, b2, c2
```
The dual is $\min b^\top y$ s.t. $A^\top y \ge c$, $y \ge 0$. Minimising $b^\top y$ is maximising
$-b^\top y$, and $A^\top y \ge c$ is $-A^\top y \le -c$. So the standard-form dual has
$c_2 = -b$, $A_2 = -A^\top$, $b_2 = -c$, and its maximum is $-\min b^\top y$. The tests confirm
strong duality on many random LPs: the primal maximum equals the dual minimum.
:::
:::

:::exercise [medium] Solving a two-variable LP by its vertices
Write `best_vertex(A, b, c)` for an LP $\max c^\top x$, $Ax \le b$, $x \ge 0$ with exactly two
variables and a **bounded, non-empty** feasible region. Find every intersection point of two
boundary lines (the rows of $A$ and the axes $x_1 = 0$, $x_2 = 0$), keep the feasible ones,
and return the best objective value. The tests compare with `linprog`.

```python starter
from itertools import combinations

def best_vertex(A, b, c):
    pass
```

```python tests
import random
from scipy.optimize import linprog
assert abs(best_vertex([[2, 4], [3, 2], [0, 1]], [100, 90, 20], [20, 35]) - 925) < 1e-9
rng = random.Random(4)
for _ in range(300):
    m = rng.randint(1, 5)
    A = [[rng.randint(1, 6), rng.randint(1, 6)] for _ in range(m)]    # positive rows: bounded
    b = [rng.randint(1, 30) for _ in range(m)]
    c = [rng.randint(-4, 8), rng.randint(-4, 8)]
    ref = linprog([-v for v in c], A_ub=A, b_ub=b, bounds=[(0, None)] * 2)
    assert abs(best_vertex(A, b, c) + ref.fun) < 1e-6, (A, b, c)
```

:::hint
Represent every boundary as a line $a_1 x_1 + a_2 x_2 = \beta$, including $(1, 0, 0)$ and
$(0, 1, 0)$ for the axes. For each pair, solve the $2 \times 2$ system by Cramer's rule,
skipping parallel pairs (determinant 0). Keep points that satisfy all constraints within a
small tolerance.
:::

:::solution
```python
from itertools import combinations

def best_vertex(A, b, c, tol=1e-9):
    lines = [(row[0], row[1], bi) for row, bi in zip(A, b)] + [(1, 0, 0), (0, 1, 0)]
    best = None
    for (a1, a2, p), (b1, b2, q) in combinations(lines, 2):
        det = a1 * b2 - a2 * b1
        if abs(det) < 1e-12:
            continue                               # parallel lines never meet
        x = (p * b2 - a2 * q) / det                # Cramer's rule
        y = (a1 * q - p * b1) / det
        if x < -tol or y < -tol:
            continue
        if all(r[0] * x + r[1] * y <= bi + tol for r, bi in zip(A, b)):
            val = c[0] * x + c[1] * y
            best = val if best is None else max(best, val)
    return best
```
Every vertex of a polygon in the plane is where two boundary lines meet, and conversely a
feasible point where two non-parallel boundary lines meet has two independent tight
constraints, so it is a vertex. Checking all pairs and keeping the feasible ones therefore
lists exactly the vertices. By the optimal-vertex theorem the best of them is the optimum. This
takes $O(m^3)$ time for $m$ constraints, fine in two dimensions; in $n$ dimensions the
number of candidate vertices grows like $\binom{m+n}{n}$, which is why the simplex method
walks between vertices instead of listing them.
:::
:::

:::exercise [medium] Max flow as a linear program
Write `lp_flow(n, edges, s, t)` returning the maximum flow value computed with `linprog` (one
variable per edge, bounds $[0, c_e]$, conservation equalities at every vertex except $s$ and
$t$). Edges are `(u, v, capacity)` and may be parallel. The tests compare with networkx.

```python starter
from scipy.optimize import linprog

def lp_flow(n, edges, s, t):
    pass
```

```python tests
import random
import networkx as nx
E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
assert abs(lp_flow(6, E, 0, 5) - 19) < 1e-6
assert abs(lp_flow(2, [(0, 1, 3), (0, 1, 4)], 0, 1) - 7) < 1e-6, "parallel edges"
assert abs(lp_flow(3, [(0, 1, 5)], 0, 2)) < 1e-6, "no route to t"
rng = random.Random(6)
for _ in range(100):
    n = rng.randint(2, 7)
    edges = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 9)) for _ in range(rng.randint(1, 14))]
    edges = [e for e in edges if e[0] != e[1]]
    if not edges:
        continue
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for u, v, c in edges:
        if G.has_edge(u, v):
            G[u][v]["capacity"] += c
        else:
            G.add_edge(u, v, capacity=c)
    assert abs(lp_flow(n, edges, 0, n - 1) - nx.maximum_flow_value(G, 0, n - 1)) < 1e-6
```

:::hint
The objective to *minimise* is $-(\text{flow out of } s - \text{flow into } s)$: coefficient
$-1$ for edges leaving $s$ and $+1$ for edges entering $s$. For each other vertex $w \ne s, t$
add an equality row with $+1$ for edges into $w$ and $-1$ for edges out of $w$. If there are
no such vertices, pass `A_eq=None`.
:::

:::solution
```python
from scipy.optimize import linprog

def lp_flow(n, edges, s, t):
    obj = [0.0] * len(edges)
    for k, (u, v, cap) in enumerate(edges):
        if u == s:
            obj[k] -= 1
        if v == s:
            obj[k] += 1
    A_eq, b_eq = [], []
    for w in range(n):
        if w in (s, t):
            continue
        row = [0.0] * len(edges)
        for k, (u, v, cap) in enumerate(edges):
            if v == w:
                row[k] += 1
            if u == w:
                row[k] -= 1
        A_eq.append(row)
        b_eq.append(0.0)
    res = linprog(obj, A_eq=A_eq or None, b_eq=b_eq or None,
                  bounds=[(0, cap) for (_, _, cap) in edges])
    return -res.fun
```
Bounds express the capacity constraints, equalities express conservation, and the objective
is the net flow out of $s$, exactly the definition from lesson 1. Each parallel edge simply
gets its own variable. The LP may return any optimal flow, but its value is the maximum,
and because the constraint matrix is totally unimodular a vertex solution is integral.
:::
:::

:::exercise [hard] Vertex cover by LP rounding
Write `lp_round_cover(n, edges)` that solves the LP relaxation of vertex cover with `linprog`
and returns the pair `(lp_value, cover)`, where `cover` is the set of vertices with
$x_v \ge \frac12$ (use a tolerance of $10^{-9}$). The tests check
$\text{LP} \le \text{OPT} \le |C| \le 2\,\text{LP}$ against brute force.

```python starter
from scipy.optimize import linprog

def lp_round_cover(n, edges):
    pass
```

```python tests
import random
from itertools import combinations
def brute(n, edges):
    for k in range(n + 1):
        for C in combinations(range(n), k):
            if all(u in C or v in C for u, v in edges):
                return k
lp, C = lp_round_cover(3, [(0, 1), (1, 2), (0, 2)])
assert abs(lp - 1.5) < 1e-6 and len(C) == 3, "the triangle: LP 1.5, rounding takes all three"
lp, C = lp_round_cover(4, [])
assert lp == 0 and C == set()
rng = random.Random(2)
for _ in range(60):
    n = rng.randint(2, 10)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.35]
    lp, C = lp_round_cover(n, edges)
    opt = brute(n, edges)
    assert all(u in C or v in C for u, v in edges), "not a cover"
    assert lp <= opt + 1e-6 and opt <= len(C) <= 2 * lp + 1e-6, (lp, opt, len(C))
```

:::hint
Minimise $\sum_v x_v$ with one row per edge, $-x_u - x_v \le -1$, and bounds $[0, 1]$. With no
edges, return `(0, set())` without calling the solver (or let it handle an empty constraint
list carefully).
:::

:::solution
```python
from scipy.optimize import linprog

def lp_round_cover(n, edges):
    if not edges:
        return 0, set()
    A = []
    for u, v in edges:
        row = [0] * n
        row[u] = row[v] = -1
        A.append(row)
    res = linprog([1] * n, A_ub=A, b_ub=[-1] * len(edges), bounds=[(0, 1)] * n)
    cover = {v for v in range(n) if res.x[v] >= 0.5 - 1e-9}
    return res.fun, cover
```
The LP relaxation allows every integral cover, so its optimum is at most OPT. Each edge
constraint forces one endpoint to at least $\frac12$, so the rounded set is a cover, and it
has at most $2\sum_v x_v = 2\,\text{LP}$ vertices. The triangle shows the factor 2 cannot be
improved much by this LP: the relaxation pays 1.5 where any cover needs 2, and rounding the
all-$\frac12$ solution takes 3. The tolerance guards against a solver returning
0.4999999999 for a value that is exactly $\frac12$.
:::
:::

:::exercise [hard] Solving a zero-sum game
In a zero-sum game with payoff matrix `M` (the row player receives `M[i][j]` when playing row
`i` against column `j`), write `solve_game(M)` returning `(value, p)`: the value of the game
and an optimal mixed strategy `p` for the row player, a probability vector maximising
$\min_j \sum_i p_i M_{ij}$. Use one `linprog` call with variables $(p_1, \dots, p_m, v)$.

```python starter
from scipy.optimize import linprog

def solve_game(M):
    pass
```

```python tests
import random
from scipy.optimize import linprog
rps = [[0, -1, 1], [1, 0, -1], [-1, 1, 0]]
v, p = solve_game(rps)
assert abs(v) < 1e-7 and all(abs(x - 1 / 3) < 1e-6 for x in p), "rock-paper-scissors"
v, p = solve_game([[1, -1], [-1, 1]])
assert abs(v) < 1e-7 and abs(p[0] - 0.5) < 1e-6, "matching pennies"
v, p = solve_game([[3, 5], [2, 1]])
assert abs(v - 3) < 1e-7 and abs(p[0] - 1) < 1e-6, "a saddle point: always play row 0"
rng = random.Random(3)
for _ in range(50):
    m, n = rng.randint(1, 4), rng.randint(1, 4)
    M = [[rng.randint(-5, 5) for _ in range(n)] for _ in range(m)]
    v, p = solve_game(M)
    assert abs(sum(p) - 1) < 1e-7 and min(p) > -1e-9
    assert all(sum(p[i] * M[i][j] for i in range(m)) >= v - 1e-7 for j in range(n))
    # the column player's LP (the dual) gives the same value: minimax theorem
    res = linprog([0] * n + [1], A_ub=[[M[i][j] for j in range(n)] + [-1] for i in range(m)],
                  b_ub=[0] * m, A_eq=[[1] * n + [0]], b_eq=[1],
                  bounds=[(0, None)] * n + [(None, None)])
    assert abs(res.fun - v) < 1e-6
```

:::hint
Minimise $-v$ subject to $v - \sum_i p_i M_{ij} \le 0$ for every column $j$, $\sum_i p_i = 1$,
$p \ge 0$, and $v$ free (bounds `(None, None)`). The row for column $j$ is
`[-M[0][j], ..., -M[m-1][j], 1]`.
:::

:::solution
```python
from scipy.optimize import linprog

def solve_game(M):
    m, n = len(M), len(M[0])
    c = [0] * m + [-1]                                   # maximise v
    A_ub = [[-M[i][j] for i in range(m)] + [1] for j in range(n)]
    b_ub = [0] * n
    A_eq = [[1] * m + [0]]
    b_eq = [1]
    bounds = [(0, None)] * m + [(None, None)]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds)
    return res.x[-1], list(res.x[:m])
```
For a fixed mixed strategy $p$, the column player's best reply is a single column, so the
row player's guarantee is $\min_j \sum_i p_i M_{ij}$. Introducing $v$ with $v \le$ every
column's expected payoff and maximising $v$ turns "maximise a minimum" into an LP. The
column player's problem (minimise $w$ with $\sum_j q_j M_{ij} \le w$ for every row) is
exactly its dual, so strong duality gives the same number from both sides: von Neumann's
minimax theorem. The test solves the column player's LP separately and checks the values
agree.
:::
:::

:::summary
- A **linear program** optimises a linear objective under linear constraints; **standard form** is $\max c^\top x$, $Ax \le b$, $x \ge 0$. `scipy.optimize.linprog` (HiGHS) solves LPs; remember it minimises.
- The feasible region is a convex **polyhedron**; if an optimum exists, a **vertex** is optimal. The **simplex method** moves between adjacent vertices; it is fast in practice, exponential on Klee-Minty cubes, while ellipsoid and **interior-point** methods are polynomial.
- The **dual** of $\max c^\top x$, $Ax \le b$, $x \ge 0$ is $\min b^\top y$, $A^\top y \ge c$, $y \ge 0$. **Weak duality** ($c^\top x \le b^\top y$) makes any equal pair a certificate of optimality; **strong duality** says the optima are equal.
- **Complementary slackness**: at optimality, a slack constraint has dual value 0 and a positive variable has a tight dual constraint. Dual values are **shadow prices**.
- Max flow and min cut are an LP and its dual; **total unimodularity** makes their optimal vertices integral, recovering lesson 1's and lesson 2's theorems. Zero-sum games' **minimax theorem** is LP duality too.
- **LP relaxation and rounding**: relax an integer program, solve, round. For vertex cover, rounding at $\frac12$ gives a 2-approximation; the **integrality gap** limits what rounding can prove.
:::
