---
title: "LP rounding and primal-dual methods"
minutes: 110
objectives:
  - "Formulate a hard problem as an integer program and use its LP relaxation as a lower bound"
  - "Prove guarantees for deterministic threshold rounding and for randomised rounding"
  - "Compute and interpret integrality gaps"
  - "Design primal-dual algorithms that never solve an LP, and prove them through relaxed complementary slackness"
---

The previous lesson's proofs each needed a clever, problem-specific lower bound: a matching,
a spanning tree, the average load. That does not scale. Suppose your manager adds costs to
the vertices, or demands that some elements be covered twice, or wants the sets to come from
a catalogue of 10,000 candidate warehouse sites. You need a *systematic* lower bound that
adapts to whatever constraints the problem has. Linear programming is that machine. Write
the problem as an integer program, drop integrality, solve the relaxation in polynomial
time, and you hold a number that is guaranteed to be at most the optimum, plus a fractional
solution full of hints about what a good integral answer looks like. This lesson turns that
idea into algorithms, and then shows how to get the same guarantees without solving any LP
at all.

## Relax, solve, round

In dsa-330 you met linear programming, duality and the LP-rounding 2-approximation for
vertex cover. Now we treat it as a general method. Take **weighted set cover**: universe $U$
of $n$ elements, sets $S_1, \dots, S_m$ with costs $c_j \ge 0$. Its **integer linear program**
(ILP) has one 0/1 variable per set:
$$\text{minimise } \sum_j c_j x_j \quad\text{s.t.}\quad \sum_{j : e \in S_j} x_j \ge 1 \ \ (e
\in U), \qquad x_j \in \{0, 1\}.$$
Replacing $x_j \in \{0,1\}$ by $0 \le x_j \le 1$ gives the **LP relaxation**. Every
integral solution is feasible for the LP, so
$$\mathrm{OPT}_{LP} \le \mathrm{OPT}.$$
That is the lower bound, valid for every instance. The **integrality gap** of the relaxation
is the worst ratio $\sup_I \mathrm{OPT}(I)/\mathrm{OPT}_{LP}(I)$ (for minimisation). Any
algorithm whose analysis only compares with $\mathrm{OPT}_{LP}$ cannot prove a ratio better
than the gap, so the gap tells you how strong the relaxation is.

The recipe, **relax, solve, round**:

1. write an ILP whose optimum is the problem's optimum;
2. solve the LP relaxation, obtaining $x^*$;
3. convert $x^*$ into an integral solution whose cost is at most $\alpha \cdot c^\top x^*$.

Here is step 2 with `scipy.optimize.linprog`, which takes constraints as $A_{ub} x \le b_{ub}$,
so we multiply the covering constraints by $-1$.

```python run
import numpy as np
from scipy.optimize import linprog

def set_cover_lp(universe, sets, costs):
    U = sorted(universe)
    A = np.array([[1.0 if e in S else 0.0 for S in sets] for e in U])
    res = linprog(costs, A_ub=-A, b_ub=-np.ones(len(U)), bounds=[(0, 1)] * len(sets),
                  method="highs")
    return res.x, res.fun

universe = {1, 2, 3, 4, 5, 6}
sets = [{1, 2, 3}, {3, 4, 5}, {5, 6, 1}, {2, 4, 6}, {1, 4}, {2, 5}, {3, 6}]
costs = [2, 2, 2, 2, 1.5, 1.5, 1.5]
x, lp = set_cover_lp(universe, sets, costs)
print("fractional solution:", np.round(x, 3) + 0.0)   # + 0.0 turns -0.0 into 0.0
print("LP lower bound:", round(lp, 3))
```

## Deterministic rounding and the frequency bound

Let the **frequency** $f$ be the largest number of sets containing any one element. (For
vertex cover, $f = 2$: each edge lies in the sets of its two endpoints.) The simplest
rounding takes every set whose LP value is large.

:::theorem Threshold rounding (Hochbaum, 1982)
Let $x^*$ be an optimal LP solution and $C = \{j : x^*_j \ge 1/f\}$. Then $C$ is a set cover
and $c(C) \le f \cdot \mathrm{OPT}_{LP} \le f \cdot \mathrm{OPT}$.
:::

:::proof
*Cover.* Element $e$ lies in at most $f$ sets and $\sum_{j : e \in S_j} x^*_j \ge 1$, so the
largest of those at most $f$ values is at least $1/f$: that set is in $C$.

*Cost.* For $j \in C$, $f x^*_j \ge 1$, so
$$c(C) = \sum_{j \in C} c_j \le \sum_{j \in C} c_j \, f x_j^* \le f \sum_j c_j x_j^* = f\,
\mathrm{OPT}_{LP}. \qquad\blacksquare$$
:::

For vertex cover this is the 2-approximation from dsa-330, now with weights for free. The
whole proof is two lines because the LP did the work: it encodes the constraints, and its
optimum is the lower bound.

:::example Rounding the running instance
**Problem.** Apply threshold rounding to the instance above and check the bound.

**Plan.** Compute $f$, round at $1/f$, verify coverage, and compare with the LP value and the
true optimum (by brute force).

**Solution.**

```python run
import numpy as np
from itertools import combinations
from scipy.optimize import linprog

def set_cover_lp(universe, sets, costs):
    U = sorted(universe)
    A = np.array([[1.0 if e in S else 0.0 for S in sets] for e in U])
    res = linprog(costs, A_ub=-A, b_ub=-np.ones(len(U)), bounds=[(0, 1)] * len(sets),
                  method="highs")
    return res.x, res.fun

def brute_cover(universe, sets, costs):
    return min(sum(costs[j] for j in S)
               for k in range(1, len(sets) + 1) for S in combinations(range(len(sets)), k)
               if set().union(*(sets[j] for j in S)) >= universe)

universe = {1, 2, 3, 4, 5, 6}
sets = [{1, 2, 3}, {3, 4, 5}, {5, 6, 1}, {2, 4, 6}, {1, 4}, {2, 5}, {3, 6}]
costs = [2, 2, 2, 2, 1.5, 1.5, 1.5]
f = max(sum(e in S for S in sets) for e in universe)
x, lp = set_cover_lp(universe, sets, costs)
C = [j for j in range(len(sets)) if x[j] >= 1 / f - 1e-9]
print("f =", f, " chosen:", C, " covers:", set().union(*(sets[j] for j in C)) >= universe)
print("cost", sum(costs[j] for j in C), "<= f*LP =", round(f * lp, 3),
      "; OPT =", brute_cover(universe, sets, costs))
```

1. Every element lies in exactly three sets, so $f = 3$ and the threshold is $1/3$.
2. The LP puts $\tfrac12$ on each of the four three-element sets (value 4), so all four pass
   the threshold (a tolerance of $10^{-9}$ absorbs floating-point error in the solver's
   output).
3. The rounded cover costs 8, within $f \cdot \mathrm{OPT}_{LP} = 12$.

**Check.** The output confirms coverage and the bound. The true optimum is 4.5, the three pairs
$\{1,4\}, \{2,5\}, \{3,6\}$ (any two triples leave an element uncovered, so triples alone
cost at least 6), so the rounding lost a factor $8/4.5 \approx 1.8$, well inside
its guarantee. Note also the gap on this instance, $4.5/4$: the LP bound is not tight.
:::

## Randomised rounding

When $f$ is large (think of a warehouse covering hundreds of towns), threshold rounding is
weak. **Randomised rounding** (Raghavan and Thompson, 1987) reads $x^*_j$ as a probability.
One round: include each set $S_j$ independently with probability $x^*_j$. Repeat for $t$
rounds and take the union.

:::theorem Randomised rounding for set cover
With $t = \lceil \ln n \rceil + 2$ rounds, the union is a cover with probability at least
$1 - e^{-2} > 0.86$, and its expected cost is at most $t \cdot \mathrm{OPT}_{LP}$. Hence with
probability at least $1 - e^{-2} - \tfrac14 > 0.6$ it is a cover of cost at most
$4t\,\mathrm{OPT}_{LP} = O(\log n)\,\mathrm{OPT}$.
:::

:::proof
*Cost.* One round costs $\sum_j c_j x^*_j = \mathrm{OPT}_{LP}$ in expectation, by
linearity, so $t$ rounds cost at most $t\,\mathrm{OPT}_{LP}$ in expectation (sets chosen
twice are paid once, which only helps).

*Coverage.* Fix $e$, covered by sets with LP values $x_1, \dots, x_k$, $\sum x_i \ge 1$. In
one round, using $1 - x \le e^{-x}$,
$$\Pr[e \text{ uncovered}] = \prod_{i=1}^k (1 - x_i) \le e^{-\sum_i x_i} \le e^{-1}.$$
Rounds are independent, so after $t$ rounds this is at most $e^{-t} \le e^{-2}/n$. A union
bound over the $n$ elements gives $\Pr[\text{not a cover}] \le e^{-2}$.

*Both.* By **Markov's inequality** (math-420), $\Pr[\text{cost} > 4t\,\mathrm{OPT}_{LP}]
\le \tfrac14$. The probability that either bad event happens is at most $e^{-2} + \tfrac14 <
0.4$. $\blacksquare$
:::

Run the algorithm until both conditions hold; the expected number of attempts is below 2. A
**Las Vegas** algorithm like this always returns a good answer; only its running time is
random. The ratio $O(\log n)$ matches greedy's $H_n$ up to constants, and the LP's integrality
gap is also $\Theta(\log n)$, so no rounding of this LP can do fundamentally better.

```python run
import numpy as np, math, random
from scipy.optimize import linprog

rng = random.Random(4)
n, m = 60, 40
universe = set(range(n))
sets = [set(rng.sample(range(n), rng.randint(3, 12))) for _ in range(m)]
sets += [{e} for e in range(n)]                       # make sure a cover exists
costs = [rng.uniform(1, 4) for _ in range(m)] + [5.0] * n
A = np.array([[1.0 if e in S else 0.0 for S in sets] for e in range(n)])
res = linprog(costs, A_ub=-A, b_ub=-np.ones(n), bounds=[(0, 1)] * len(sets), method="highs")
x, lp = res.x, res.fun

t = math.ceil(math.log(n)) + 2
attempts, results = 0, []
for trial in range(200):
    chosen = {j for _ in range(t) for j in range(len(sets)) if rng.random() < x[j]}
    covered = set().union(*(sets[j] for j in chosen)) if chosen else set()
    results.append((covered >= universe, sum(costs[j] for j in chosen)))
print(f"LP = {lp:.2f}, t = {t} rounds")
print("fraction of trials giving a cover:", sum(ok for ok, c in results) / 200)
print("mean cost / LP:", round(np.mean([c for ok, c in results]) / lp, 2), "(theory: at most t)")
```

### The same idea for MAX-SAT

In **MAX-SAT** you are given clauses, each an OR of literals ($x_i$ or $\lnot x_i$), and want
an assignment satisfying as many clauses as possible. Setting each variable true with
probability $\tfrac12$ satisfies a clause with $k$ literals with probability $1 - 2^{-k} \ge
\tfrac12$: a $\tfrac12$-approximation that is great for long clauses and poor for unit clauses.
The LP, with $y_i$ for variables and $z_c$ for clauses ($P_c$, $N_c$ are the variables
appearing positively and negatively in $c$), is
$$\text{maximise } \sum_c z_c \quad\text{s.t.}\quad z_c \le \sum_{i \in P_c} y_i + \sum_{i
\in N_c} (1 - y_i),\quad 0 \le y_i, z_c \le 1.$$
Round by setting $x_i$ true with probability $y^*_i$.

:::theorem LP rounding for MAX-SAT (Goemans and Williamson, 1994)
A clause with $k$ literals is satisfied with probability at least
$\bigl(1 - (1 - \tfrac1k)^k\bigr) z^*_c \ge (1 - \tfrac1e)\, z^*_c$. Taking the better of
uniform and LP rounding is a $\tfrac34$-approximation.
:::

:::proof
Treat $c$ as $x_1 \lor \dots \lor x_k$ (negated variables just swap $y_i$ and $1 - y_i$). By
the AM–GM inequality and the LP constraint,
$$\Pr[c \text{ unsatisfied}] = \prod_{i=1}^k (1 - y_i) \le \Bigl(1 - \tfrac1k \sum_i
y_i\Bigr)^k \le \Bigl(1 - \tfrac{z_c}{k}\Bigr)^k.$$
The function $g(z) = 1 - (1 - z/k)^k$ is concave with $g(0) = 0$, so on $[0, 1]$ it lies
above its chord: $g(z) \ge g(1)\,z$. Since $(1 - 1/k)^k < 1/e$ the first claim follows.

For the second, the expected value of the better assignment is at least the average of the
two. Per clause with $k$ literals, uniform rounding gives at least $(1 - 2^{-k})z_c$ (as
$z_c \le 1$), so the average is at least $\tfrac12\bigl[(1 - 2^{-k}) + 1 - (1 - \tfrac1k)^k
\bigr] z_c$. This is $\tfrac34 z_c$ for $k = 1$ and $k = 2$, and at least $\tfrac12(\tfrac78
+ 1 - \tfrac1e)z_c > 0.75\,z_c$ for $k \ge 3$. Summing, the better of the two has expected
value at least $\tfrac34\,\mathrm{OPT}_{LP} \ge \tfrac34\,\mathrm{OPT}$. $\blacksquare$
:::

The two algorithms have opposite weaknesses, which is why the combination wins. Expected values
are made deterministic by the **method of conditional expectations**: fix variables one by
one, each time choosing the value that keeps the conditional expectation highest.

## Integrality gaps: how good can rounding be?

The gap is a property of the *formulation*, not the algorithm. For vertex cover on the
complete graph $K_n$, setting every $x_v = \tfrac12$ satisfies every edge constraint, so
$\mathrm{OPT}_{LP} \le n/2$, while any cover misses at most one vertex, so $\mathrm{OPT} =
n - 1$. The gap is at least $\frac{n-1}{n/2} = 2 - \frac2n \to 2$. Threshold rounding's ratio 2
is therefore the best any analysis against this LP can prove.

```python run
import numpy as np
from scipy.optimize import linprog

def vc_lp(n, edges):
    A = np.zeros((len(edges), n))
    for r, (u, v) in enumerate(edges):
        A[r, u] = A[r, v] = 1
    res = linprog(np.ones(n), A_ub=-A, b_ub=-np.ones(len(edges)), bounds=[(0, 1)] * n,
                  method="highs")
    return res.fun

for n in [3, 5, 10, 20]:
    edges = [(u, v) for u in range(n) for v in range(u + 1, n)]
    lp = vc_lp(n, edges)
    print(f"K_{n}: LP = {lp:.1f}, OPT = {n - 1}, gap = {(n - 1) / lp:.3f}")
```

Gaps also point the way forward. Adding valid inequalities (constraints satisfied by every
integral solution but violated by bad fractional ones, such as "each triangle needs two
vertices") shrinks the gap. Systematic hierarchies of such strengthenings exist (Sherali–Adams,
Lasserre), and a famous line of work shows that for vertex cover even many rounds of them leave
the gap near 2.

## The primal-dual method

Solving an LP is polynomial but not free, and an LP with exponentially many constraints may
not even be writable. The **primal-dual method** builds an integral primal solution and a
feasible dual solution *together*, combinatorially, and uses weak duality for the bound.

Recall from dsa-330: if the primal is $\min c^\top x$ s.t. $Ax \ge b$, $x \ge 0$, the dual is
$\max b^\top y$ s.t. $A^\top y \le c$, $y \ge 0$, and **weak duality** says every feasible
dual value is at most every feasible primal value. **Complementary slackness** says that at an
optimum, $x_j > 0$ only if the $j$-th dual constraint is tight. We cannot insist on exact
complementary slackness (that would solve an NP-hard problem), so we relax half of it:

* **primal condition** (kept exactly): we only set $x_j = 1$ if dual constraint $j$ is tight;
* **dual condition** (relaxed): if $y_i > 0$ then primal constraint $i$ is satisfied at most
  $\alpha$ times over, $\sum_j a_{ij}x_j \le \alpha$.

:::theorem Relaxed complementary slackness
If integral $x$ and dual-feasible $y$ satisfy both conditions, then $c^\top x \le \alpha\,
b^\top y \le \alpha\,\mathrm{OPT}$.
:::

:::proof
$c^\top x = \sum_j c_j x_j = \sum_j \bigl(\sum_i a_{ij} y_i\bigr) x_j$ by the primal condition.
Swap the sums: $= \sum_i y_i \sum_j a_{ij}x_j \le \sum_i y_i\, \alpha\, b_i$ by the dual
condition (here every $b_i = 1$, and constraints with $y_i = 0$ contribute nothing). Weak
duality finishes it. $\blacksquare$
:::

For **weighted vertex cover** the dual has a variable $y_e \ge 0$ per edge with packing
constraints $\sum_{e \ni v} y_e \le w_v$: "edges bid for vertices, and no vertex is overpaid".
The algorithm of **Bar-Yehuda and Even** (1981):

1. Start with $y = 0$ and $C = \emptyset$.
2. For each edge $uv$ not yet covered by $C$: raise $y_{uv}$ until $u$ or $v$ becomes
   **tight** ($\sum_{e \ni v} y_e = w_v$); add every newly tight endpoint to $C$.

Each edge either is already covered or gets an endpoint added, so $C$ is a cover. Only tight
vertices enter $C$ (primal condition). Each edge has two endpoints, so each primal constraint
is satisfied at most twice ($\alpha = 2$). The theorem gives $w(C) \le 2\sum_e y_e \le
2\,\mathrm{OPT}$. The algorithm runs in linear time and never touches an LP solver; the LP
lives only in the proof.

:::example Primal-dual on a weighted path
**Problem.** Path $a - b - c - d$ with weights $w = (3, 1, 4, 2)$. Run the algorithm on the
edges in order $ab, bc, cd$ and certify the result.

**Plan.** Track the residual weight $w_v - \sum_{e \ni v} y_e$ of each vertex.

**Solution.**

1. Edge $ab$: residuals $3$ and $1$. Raise $y_{ab} = 1$; $b$ becomes tight. $C = \{b\}$.
2. Edge $bc$: already covered by $b$. Skip.
3. Edge $cd$: residuals $4$ and $2$. Raise $y_{cd} = 2$; $d$ becomes tight. $C = \{b, d\}$.
4. Cost $w(C) = 3$; dual value $\sum y_e = 3$.

```python run
def primal_dual_vc(n, edges, w):
    resid = list(w)
    y, C = {}, set()
    for u, v in edges:
        if u in C or v in C:
            continue
        delta = min(resid[u], resid[v])
        y[(u, v)] = delta
        resid[u] -= delta
        resid[v] -= delta
        C |= {x for x in (u, v) if resid[x] == 0}
    return C, y

C, y = primal_dual_vc(4, [(0, 1), (1, 2), (2, 3)], [3, 1, 4, 2])
print("cover:", sorted(C), " cost:", sum([3, 1, 4, 2][v] for v in C), " dual:", sum(y.values()))
```

**Check.** The dual solution is feasible (vertex $b$ receives $y_{ab} = 1 \le 1$, $d$ receives
$2 \le 2$, the others less than their weights) and has value 3, so by weak duality *every*
vertex cover costs at least 3. Our cover costs 3: it is optimal, and the dual proves it. In
general the certificate guarantees only a factor 2, but you always get an instance-specific
bound for free.
:::

The same scheme with element duals gives an $f$-approximation for set cover (exercise), and
far more: Agrawal, Klein and Ravi and then Goemans and Williamson used primal-dual for a
2-approximation for Steiner forest, Jain and Vazirani for facility location, and the next
lesson shows an online version.

:::aside Going deeper: beyond linear programs
Some of the best ratios come from **semidefinite programming** (SDP), where variables are
vectors. For MAX-CUT, Goemans and Williamson (1995) relax each vertex to a unit vector,
maximise $\sum_{uv}(1 - v_u\cdot v_v)/2$, and round with a random hyperplane, getting ratio
$\approx 0.878$. Khot, Kindler, Mossel and O'Donnell showed that under the Unique Games
Conjecture this constant is optimal. Williamson and Shmoys' book (chapters 5 to 7) covers
rounding, primal-dual and SDP in depth.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Comparing with the wrong optimum.** The guarantee is relative to $\mathrm{OPT}_{LP}$,
   which is at most $\mathrm{OPT}$. Writing $\mathrm{OPT} \le \mathrm{OPT}_{LP}$ (the wrong
   way) for a minimisation problem breaks every proof.
2. **Rounding without a tolerance.** Solvers return $0.4999999997$ for $\tfrac12$. Compare with
   `x >= 1/f - 1e-9`, or the rounded set may fail to be a cover.
3. **Forgetting the union bound's price.** One round of randomised rounding covers each element
   with constant probability, *not* all elements; the $\ln n$ rounds are what make all $n$
   elements covered at once.
4. **Assuming independence where there is none.** The coverage proof uses independence of the
   choices of different sets. Correlated rounding schemes need a different argument.
5. **Breaking dual feasibility in primal-dual.** Raise a dual variable only until the *first*
   constraint becomes tight; going further overpays a vertex, and the weak-duality bound
   no longer holds. Check feasibility in your tests.
6. **Confusing the integrality gap with the algorithm's ratio.** The gap bounds what an
   LP-based analysis can prove; a particular algorithm may do worse, and a cleverer
   relaxation may do better.
:::

:::quiz Quick check
- q: "Every element lies in at most 4 sets. Threshold rounding takes the sets with which LP values, and what ratio does it guarantee?"
  options: ["$x_j \\ge 1/4$, ratio 4", "$x_j \\ge 1/2$, ratio 2", "$x_j > 0$, ratio 4", "$x_j \\ge 1/4$, ratio $\\ln 4$"]
  answer: A
  solution: |
    1. With frequency $f = 4$, some set containing each element has $x_j \\ge 1/4$, so the threshold is $1/f = 1/4$.
    2. Each chosen set has $c_j \\le 4 c_j x_j$, so the cost is at most $4\\,\\mathrm{OPT}_{LP}$: **A**.
    3. B may fail to cover (four sets of value $1/4$ each); C covers but the cost bound fails, since $x_j$ may be tiny; D confuses it with greedy's harmonic bound.
- q: "The LP relaxation of vertex cover on $K_6$ has optimum 3 and the true minimum cover has size 5. What is this instance's gap, and what does it imply?"
  options: ["$5/3$; no analysis against this LP can prove a ratio below $5/3$", "$5/3$; every algorithm is at least $5/3$ times optimal on $K_6$", "$3/5$; the LP is too large", "$2$; because vertex cover has frequency 2"]
  answer: A
  solution: |
    1. The ratio $\\mathrm{OPT}/\\mathrm{OPT}_{LP} = 5/3$ on this instance.
    2. An analysis proving $\\mathrm{cost} \\le \\alpha\\,\\mathrm{OPT}_{LP}$ must hold here too, and any cover costs at least 5, so $\\alpha \\ge 5/3$: **A**.
    3. B is false: an algorithm can find the optimal cover of $K_6$. C inverts the ratio. D is the supremum over all graphs (approached by $K_n$ as $n$ grows), not this instance's value.
- q: "In one round of randomised rounding, an element lies in three sets with LP values 0.5, 0.3, 0.2. What is the probability that it stays uncovered?"
  options: ["$0.28$", "$0.03$", "$e^{-1} \\approx 0.37$", "$0$"]
  answer: A
  solution: |
    1. The element is uncovered only if none of the three sets is picked: $(1 - 0.5)(1 - 0.3)(1 - 0.2)$.
    2. That is $0.5 \\times 0.7 \\times 0.8 = 0.28$: **A**.
    3. B multiplies the $x_j$ themselves; C is the upper bound $e^{-\\sum x_j}$, which is larger than the exact value; D would need some $x_j = 1$.
- q: "Which statements about the primal-dual vertex cover algorithm are true? Select all that apply."
  type: multi
  options: ["It never solves a linear program", "The dual it builds certifies a lower bound for that specific instance", "Every vertex in the cover is tight", "It returns a cover of cost exactly twice the dual value"]
  answer: [A, B, C]
  solution: |
    1. A: it only raises dual variables edge by edge; the LP appears only in the analysis.
    2. B: the dual is feasible, so its value lower-bounds every vertex cover by weak duality.
    3. C: vertices enter the cover only when they become tight (the primal condition).
    4. D is false: the cost is *at most* twice the dual value; in the path example they were equal.
    5. So **A, B and C**.
:::

## Exercises

:::exercise [easy] Is this dual feasible?
Write `dual_feasible(y, edges, w)` that returns `True` exactly when the edge prices `y` (a dict
from edge tuple to number) are non-negative and no vertex is overpaid:
$\sum_{e \ni v} y_e \le w_v$ for every vertex (allow a tolerance of `1e-9`).

```python starter
def dual_feasible(y, edges, w):
    # your code here
    pass
```

```python tests
E = [(0, 1), (1, 2), (2, 3)]
assert dual_feasible({(0, 1): 1, (1, 2): 0, (2, 3): 2}, E, [3, 1, 4, 2])
assert not dual_feasible({(0, 1): 1, (1, 2): 0.5, (2, 3): 2}, E, [3, 1, 4, 2]), "vertex 1 overpaid"
assert not dual_feasible({(0, 1): -1, (1, 2): 0, (2, 3): 0}, E, [3, 1, 4, 2]), "negative price"
assert dual_feasible({(0, 1): 0, (1, 2): 0, (2, 3): 0}, E, [0, 0, 0, 0])
```

:::solution
```python
def dual_feasible(y, edges, w):
    paid = [0.0] * len(w)
    for (u, v) in edges:
        ye = y.get((u, v), 0)
        if ye < -1e-9:
            return False
        paid[u] += ye
        paid[v] += ye
    return all(paid[v] <= w[v] + 1e-9 for v in range(len(w)))
```
Each edge's price counts towards both endpoints. A feasible dual's total $\sum_e y_e$ is a
lower bound on every vertex cover, so this little checker is how you certify any primal-dual
output in tests.
:::
:::

:::exercise [easy] Threshold rounding
Write `threshold_round(x, sets, universe)` that computes the frequency $f$ and returns the
sorted list of indices $j$ with `x[j] >= 1/f - 1e-9`.

```python starter
def threshold_round(x, sets, universe):
    # your code here
    pass
```

```python tests
import numpy as np, random
from scipy.optimize import linprog
r = random.Random(8)
for _ in range(40):
    n = r.randint(2, 8)
    U = set(range(n))
    sets = [set(e for e in U if r.random() < 0.35) for _ in range(r.randint(2, 6))] + [{e} for e in U]
    c = [r.uniform(1, 3) for _ in sets]
    A = np.array([[1.0 if e in S else 0.0 for S in sets] for e in range(n)])
    res = linprog(c, A_ub=-A, b_ub=-np.ones(n), bounds=[(0, 1)] * len(sets), method="highs")
    C = threshold_round(res.x, sets, U)
    assert set().union(*(sets[j] for j in C)) >= U, "not a cover"
    f = max(sum(e in S for S in sets) for e in U)
    assert sum(c[j] for j in C) <= f * res.fun + 1e-6, "cost above f * LP"
```

:::solution
```python
def threshold_round(x, sets, universe):
    f = max(sum(1 for S in sets if e in S) for e in universe)
    return sorted(j for j in range(len(sets)) if x[j] >= 1 / f - 1e-9)
```
The tolerance matters: HiGHS may return $0.333333333$ for $\tfrac13$, and without it a set
needed for coverage could be dropped. The tests check both halves of the theorem.
:::
:::

:::exercise [medium] Primal-dual vertex cover with a certificate
Write `primal_dual_vc(n, edges, w)` returning `(C, y)`: a vertex cover `C` (a set) and a dict
`y` of edge prices that is dual feasible, with `w(C) <= 2 * sum(y)`. Use exact arithmetic if
weights are integers (the tests use integers).

```python starter
def primal_dual_vc(n, edges, w):
    # your code here
    pass
```

```python tests
import random
from itertools import combinations
def _opt(n, E, w):
    return min(sum(w[v] for v in S) for k in range(n + 1) for S in combinations(range(n), k)
               if all(u in S or v in S for u, v in E))
r = random.Random(9)
for _ in range(80):
    n = r.randint(2, 8)
    E = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < 0.4]
    w = [r.randint(1, 9) for _ in range(n)]
    C, y = primal_dual_vc(n, E, w)
    assert all(u in C or v in C for u, v in E), "not a cover"
    paid = [0] * n
    for (u, v), ye in y.items():
        assert ye >= 0
        paid[u] += ye; paid[v] += ye
    assert all(paid[v] <= w[v] for v in range(n)), "dual infeasible"
    assert sum(w[v] for v in C) <= 2 * sum(y.values()), "cost above twice the dual"
    assert sum(y.values()) <= _opt(n, E, w), "dual above OPT: impossible if feasible"
```

:::hint
Keep a residual weight per vertex. For each edge not yet covered, raise its price by the
smaller residual of its two endpoints and add whichever endpoints reach residual zero.
:::

:::solution
```python
def primal_dual_vc(n, edges, w):
    resid = list(w)
    y, C = {}, set()
    for u, v in edges:
        if u in C or v in C:
            continue
        delta = min(resid[u], resid[v])
        y[(u, v)] = delta
        resid[u] -= delta
        resid[v] -= delta
        for x in (u, v):
            if resid[x] == 0:
                C.add(x)
    return C, y
```
Raising by the *smaller* residual keeps both endpoints feasible and makes at least one tight,
so the edge becomes covered. Each vertex in $C$ is tight, so $w(C) = \sum_{v \in C}\sum_{e \ni
v} y_e \le 2\sum_e y_e$ because each edge is counted at most at its two endpoints. The last
test is weak duality in action.
:::
:::

:::exercise [medium] Expected clauses under randomised rounding
Clauses are lists of non-zero integers: `3` means $x_3$, `-3` means $\lnot x_3$ (variables
numbered from 1). Write `expected_satisfied(clauses, p)` where `p[i]` is the probability that
$x_i$ is true (with `p[0]` unused), returning the expected number of satisfied clauses when
variables are set independently. A clause never repeats a variable.

```python starter
def expected_satisfied(clauses, p):
    # your code here
    pass
```

```python tests
from itertools import product
import random
def _exact(clauses, p, nv):
    tot = 0.0
    for bits in product([0, 1], repeat=nv):
        pr = 1.0
        for i in range(1, nv + 1):
            pr *= p[i] if bits[i - 1] else 1 - p[i]
        tot += pr * sum(any((bits[abs(l) - 1] == 1) == (l > 0) for l in c) for c in clauses)
    return tot
assert abs(expected_satisfied([[1], [-1]], [None, 0.5, 0.5]) - 1.0) < 1e-12
r = random.Random(1)
for _ in range(50):
    nv = r.randint(1, 6)
    clauses = [[v * r.choice([1, -1]) for v in r.sample(range(1, nv + 1), r.randint(1, nv))]
               for _ in range(r.randint(1, 8))]
    p = [None] + [r.random() for _ in range(nv)]
    assert abs(expected_satisfied(clauses, p) - _exact(clauses, p, nv)) < 1e-9
```

:::hint
By linearity of expectation, sum over clauses the probability the clause is satisfied: one
minus the probability that every literal is false.
:::

:::solution
```python
def expected_satisfied(clauses, p):
    total = 0.0
    for c in clauses:
        all_false = 1.0
        for lit in c:
            q = p[abs(lit)]
            all_false *= (1 - q) if lit > 0 else q
        total += 1 - all_false
    return total
```
Linearity of expectation needs no independence between clauses, but the product inside one
clause uses independence of its (distinct) variables. This function is the engine of the
method of conditional expectations: fix $x_1$ to whichever of 0 or 1 gives the larger
`expected_satisfied` (with `p[1]` set to 0 or 1), then $x_2$, and so on. The value never
drops, so you end with a deterministic assignment at least as good as the expectation.
:::
:::

:::exercise [hard] Primal-dual set cover
Generalise the vertex cover algorithm: write `primal_dual_set_cover(universe, sets, costs)`
returning `(chosen, y)` where `chosen` is a list of set indices forming a cover and `y` maps
each element to a non-negative price with $\sum_{e \in S_j} y_e \le c_j$ for every set. The
tests check cost $\le f\sum_e y_e$. Costs are integers; use exact arithmetic.

```python starter
def primal_dual_set_cover(universe, sets, costs):
    # your code here
    pass
```

```python tests
import random
from itertools import combinations
r = random.Random(12)
for _ in range(60):
    n = r.randint(2, 7)
    U = set(range(n))
    sets = [set(e for e in U if r.random() < 0.4) for _ in range(r.randint(2, 6))] + [{e} for e in U]
    c = [r.randint(1, 9) for _ in sets]
    chosen, y = primal_dual_set_cover(U, sets, c)
    assert set().union(*(sets[j] for j in chosen)) >= U, "not a cover"
    assert all(y.get(e, 0) >= 0 for e in U)
    assert all(sum(y.get(e, 0) for e in S) <= cj for S, cj in zip(sets, c)), "dual infeasible"
    f = max(sum(e in S for S in sets) for e in U)
    assert sum(c[j] for j in set(chosen)) <= f * sum(y.values()), "cost above f * dual"
    opt = min(sum(c[j] for j in S) for k in range(1, len(sets) + 1)
              for S in combinations(range(len(sets)), k) if set().union(*(sets[j] for j in S)) >= U)
    assert sum(y.values()) <= opt
```

:::hint
Keep a residual cost per set. For each element not yet covered, raise its price by the
smallest residual among the sets containing it, subtract that from every set containing the
element, and add every set whose residual becomes zero.
:::

:::solution
```python
def primal_dual_set_cover(universe, sets, costs):
    resid = list(costs)
    y, chosen, covered = {}, [], set()
    for e in sorted(universe):
        if e in covered:
            continue
        containing = [j for j in range(len(sets)) if e in sets[j]]
        delta = min(resid[j] for j in containing)
        y[e] = delta
        for j in containing:
            resid[j] -= delta
            if resid[j] == 0 and j not in chosen:
                chosen.append(j)
                covered |= sets[j]
    return chosen, y
```
Raising $y_e$ by the smallest residual keeps every set's dual constraint satisfied and makes at
least one set containing $e$ tight, which then covers $e$. Every chosen set is tight, so
$c(\text{chosen}) = \sum_{j}\sum_{e \in S_j} y_e \le f\sum_e y_e$, since each element is in at
most $f$ chosen sets. With $f = 2$ and sets equal to vertex stars this is exactly Bar-Yehuda and
Even. (If some element lies in no set, `min` of an empty list raises an error, correctly
signalling an infeasible instance.)
:::
:::

:::exercise [hard] Randomised rounding that always covers
Write `round_and_cover(sets, costs, universe, x, rng)` that performs randomised rounding with
$t = \lceil \ln n \rceil + 2$ rounds from LP values `x`, using `rng.random()`. If the result is
not a cover, repeat the whole procedure, up to 50 attempts; then, if still not covered, add
for each uncovered element the set with the largest `x` containing it. Return the set of
chosen indices.

```python starter
import math

def round_and_cover(sets, costs, universe, x, rng):
    # your code here
    pass
```

```python tests
import numpy as np, random, math
from scipy.optimize import linprog
r = random.Random(21)
ratios = []
for _ in range(25):
    n = r.randint(5, 30)
    U = set(range(n))
    sets = [set(r.sample(range(n), r.randint(1, max(1, n // 3)))) for _ in range(n)] + [{e} for e in U]
    c = [r.uniform(1, 3) for _ in range(n)] + [4.0] * n
    A = np.array([[1.0 if e in S else 0.0 for S in sets] for e in range(n)])
    res = linprog(c, A_ub=-A, b_ub=-np.ones(n), bounds=[(0, 1)] * len(sets), method="highs")
    C = round_and_cover(sets, c, U, res.x, random.Random(r.random()))
    assert set().union(*(sets[j] for j in C)) >= U, "not a cover"
    ratios.append(sum(c[j] for j in C) / res.fun / (math.ceil(math.log(n)) + 2))
assert np.mean(ratios) <= 2.0, f"cost is far above t * LP on average: {np.mean(ratios)}"
```

:::hint
Write one function for a single attempt (a set comprehension over $t$ rounds), loop up to 50
times, and keep the fallback for robustness: it makes the function *always* correct, while the
analysis says it is almost never needed.
:::

:::solution
```python
import math

def round_and_cover(sets, costs, universe, x, rng):
    n = max(len(universe), 1)
    t = math.ceil(math.log(n)) + 2 if n > 1 else 1
    chosen = set()
    for attempt in range(50):
        chosen = {j for _ in range(t) for j in range(len(sets)) if rng.random() < x[j]}
        covered = set().union(*(sets[j] for j in chosen)) if chosen else set()
        if covered >= universe:
            return chosen
    covered = set().union(*(sets[j] for j in chosen)) if chosen else set()
    for e in universe - covered:
        chosen.add(max((j for j in range(len(sets)) if e in sets[j]), key=lambda j: x[j]))
    return chosen
```
Each attempt succeeds with probability above $1 - e^{-2}$, so 50 failures in a row are
astronomically unlikely, but the fallback costs nothing to write and turns "with high
probability" into "always" for correctness. The expected cost of an attempt is at most
$t\,\mathrm{OPT}_{LP}$; conditioning on success raises it by at most a factor
$1/(1 - e^{-2}) < 1.16$, which is why the test allows a factor 2 on average.
:::
:::

:::exercise [hard] Best of two for MAX-SAT
Prove the claim used above: for every $k \ge 1$,
$$\tfrac12\Bigl[(1 - 2^{-k}) + 1 - \bigl(1 - \tfrac1k\bigr)^k\Bigr] \ge \tfrac34,$$
and explain why this gives a $\tfrac34$-approximation even though neither algorithm alone is
better than $1 - \tfrac1e \approx 0.632$ in the worst case. Then check the inequality
numerically for $k = 1, \dots, 50$.

:::hint
Do $k = 1$ and $k = 2$ by hand. For $k \ge 3$, bound each term separately: $1 - 2^{-k} \ge
\tfrac78$ and $(1 - \tfrac1k)^k \le \tfrac1e$.
:::

:::solution
*Small cases.* $k = 1$: $\tfrac12[\tfrac12 + 1] = \tfrac34$. $k = 2$: $\tfrac12[\tfrac34 +
1 - \tfrac14] = \tfrac34$.

*Large $k$.* For $k \ge 3$, $1 - 2^{-k} \ge \tfrac78$, and $(1 - \tfrac1k)^k \le e^{-1}$
because $1 - x \le e^{-x}$. So the average is at least $\tfrac12(\tfrac78 + 1 - e^{-1})
\approx 0.7535 > \tfrac34$.

*Why the combination works.* The per-clause guarantees are $(1 - 2^{-k})z_c$ and
$(1 - (1-1/k)^k)z_c$. Uniform rounding is weakest on short clauses ($k = 1$ gives $\tfrac12$),
LP rounding on long ones ($\to 1 - \tfrac1e$). Running both and keeping the better is at least
running one of them chosen by a fair coin, whose expectation is the average of the two,
clause by clause, and the average is at least $\tfrac34 z_c$ for *every* $k$. Summing gives
$\tfrac34\sum_c z^*_c = \tfrac34\mathrm{OPT}_{LP} \ge \tfrac34\mathrm{OPT}$.

```python
for k in range(1, 51):
    val = 0.5 * ((1 - 2 ** -k) + 1 - (1 - 1 / k) ** k)
    assert val >= 0.75 - 1e-12, k
print("holds for k = 1..50; minimum", min(0.5 * ((1 - 2 ** -k) + 1 - (1 - 1 / k) ** k) for k in range(1, 51)))
```
:::
:::

:::summary
- Write the problem as an integer program; its LP relaxation is solvable in polynomial time and $\mathrm{OPT}_{LP} \le \mathrm{OPT}$ (minimisation) is a universal lower bound.
- Threshold rounding at $1/f$ is an $f$-approximation for set cover (2 for weighted vertex cover), proved in two lines.
- Randomised rounding treats $x^*_j$ as probabilities; $O(\log n)$ independent rounds cover every element with high probability at expected cost $O(\log n)\,\mathrm{OPT}_{LP}$.
- For MAX-SAT, LP rounding gives $1 - 1/e$, uniform gives $1 - 2^{-k}$ per clause, and the better of the two gives $3/4$; conditional expectations derandomise.
- The integrality gap ($2$ for vertex cover, $\Theta(\log n)$ for set cover) is the limit of any analysis against a relaxation.
- Primal-dual algorithms raise dual variables until constraints go tight, take tight primal elements, and prove $\mathrm{cost} \le \alpha \cdot \text{dual} \le \alpha\,\mathrm{OPT}$ by relaxed complementary slackness, without solving an LP.
:::
