---
title: "Approximation algorithms"
minutes: 110
objectives:
  - "Define the approximation ratio and prove guarantees by comparing against a lower bound on the optimum"
  - "Prove the 2-approximation for vertex cover, the harmonic bound for greedy set cover and Graham's bound for list scheduling"
  - "Build the double-tree and Christofides algorithms for metric TSP and explain why general TSP cannot be approximated"
  - "Design a fully polynomial-time approximation scheme for knapsack by rounding the input"
  - "Check every guarantee empirically against brute force on small instances"
---

A delivery company has 400 parcels and 12 vans tonight, and wants the routes that finish
earliest. You know from complexity theory that this problem is NP-hard: no one knows an
algorithm that solves every instance exactly in polynomial time, and most researchers
believe none exists. Yet the company does not need *the* optimum. It needs a plan tonight,
and it would love a promise: "this plan is never worse than 1.5 times the best possible".
An **approximation algorithm** is exactly that: a polynomial-time algorithm with a
*proved* bound on how far its answer can be from the optimum, on every input, including
inputs no one has ever seen. This lesson teaches the core ideas through five classic
problems, and the one trick that runs through all of them.

## Approximation ratios and the lower-bound trick

An **optimisation problem** assigns to every instance $I$ a set of feasible solutions and a
cost (or value) for each. $\mathrm{OPT}(I)$ is the best cost. For a **minimisation**
problem, an algorithm $A$ is an **$\alpha$-approximation** (with $\alpha \ge 1$) if it runs
in polynomial time and for every instance
$$\mathrm{cost}(A(I)) \le \alpha \cdot \mathrm{OPT}(I).$$
For a **maximisation** problem we ask for $\mathrm{value}(A(I)) \ge \alpha \cdot
\mathrm{OPT}(I)$ with $\alpha \le 1$ (some authors use $1/\alpha \ge 1$ instead; always
check the convention). The number $\alpha$ is the **approximation ratio**, and it is a
*worst-case* guarantee: one bad instance is enough to break it.

Here is the difficulty. To prove $\mathrm{cost}(A) \le \alpha\,\mathrm{OPT}$, you must
compare against a number you cannot compute: that is the whole reason the problem is hard.
The way out, used in every proof in this lesson and the next, is the **lower-bound trick**:

1. find a quantity $L(I)$ that is easy to compute (or at least easy to reason about) with
   $L(I) \le \mathrm{OPT}(I)$;
2. prove $\mathrm{cost}(A(I)) \le \alpha \cdot L(I)$.

Chaining the two gives the guarantee without ever knowing $\mathrm{OPT}$. Different problems
use different lower bounds: a maximal matching, the average load, a minimum spanning tree, a
linear programming relaxation. Choosing the right lower bound is most of the art.

To check guarantees on small instances we will compare against exhaustive search. Here are
two brute-force helpers that we will reuse; they are exponential and only for testing.

```python run
from itertools import combinations, permutations
import random

def min_vertex_cover(n, edges):
    """Smallest vertex cover by trying all subsets in order of size."""
    for k in range(n + 1):
        for S in combinations(range(n), k):
            s = set(S)
            if all(u in s or v in s for u, v in edges):
                return s

def random_graph(n, p, rng):
    return [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]

rng = random.Random(1)
edges = random_graph(8, 0.4, rng)
print("edges:", edges)
print("a minimum vertex cover:", sorted(min_vertex_cover(8, edges)))
```

## Vertex cover from a maximal matching

A **vertex cover** of a graph $G = (V, E)$ is a set $C \subseteq V$ touching every edge.
Finding a minimum one is NP-hard. A **matching** is a set of edges with no shared endpoint;
it is **maximal** if no edge can be added, which a single greedy pass achieves.

:::theorem Matching-based vertex cover (Gavril, Yannakakis)
Let $M$ be any maximal matching of $G$ and let $C$ be the set of all $2|M|$ endpoints of $M$.
Then $C$ is a vertex cover and $|C| \le 2\,\mathrm{OPT}$.
:::

:::proof
*Feasibility.* Suppose some edge $e = \{u, v\}$ had neither endpoint in $C$. Then $e$
shares no endpoint with any edge of $M$, so $M \cup \{e\}$ is a matching, contradicting
maximality.

*Lower bound.* Every vertex cover, in particular an optimal one $C^*$, must contain at
least one endpoint of each edge of $M$. The edges of $M$ are disjoint, so those endpoints are
distinct: $|C^*| \ge |M|$. Hence $|C| = 2|M| \le 2|C^*|$. $\blacksquare$
:::

The lower bound here is $L = |M|$, the size of *any* matching. Notice that the proof never
needed to know $C^*$.

```python run
from itertools import combinations
import random

def min_vertex_cover(n, edges):          # brute force, as above
    for k in range(n + 1):
        for S in combinations(range(n), k):
            if all(u in S or v in S for u, v in edges):
                return set(S)

def random_graph(n, p, rng):
    return [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < p]

def matching_cover(edges):
    cover = set()
    for u, v in edges:                 # greedy maximal matching
        if u not in cover and v not in cover:
            cover |= {u, v}            # take both endpoints
    return cover

rng = random.Random(1)
worst = 0
for trial in range(300):
    n = rng.randint(2, 10)
    E = random_graph(n, rng.random(), rng)
    if not E:
        continue
    C = matching_cover(E)
    assert all(u in C or v in C for u, v in E)
    opt = len(min_vertex_cover(n, E))
    worst = max(worst, len(C) / opt)
print("worst ratio seen over 300 random graphs:", round(worst, 3))
print("a perfect matching on 2k vertices shows 2 is tight:",
      len(matching_cover([(0, 1), (2, 3), (4, 5)])), "vs OPT", 3)
```

The ratio 2 is **tight** for this algorithm: on a perfect matching the algorithm takes every
vertex while half suffice. Is it tight for the *problem*? Nobody knows a polynomial-time
$(2 - \varepsilon)$-approximation. Dinur and Safra proved it NP-hard to beat about $1.36$,
later improved to $\sqrt 2$ by Khot, Minzer and Safra, and under the **Unique Games
Conjecture** (Khot and Regev) beating $2 - \varepsilon$ is hard. Results like these are
**hardness of approximation**: they say when to stop looking for a better ratio.

## Greedy set cover and the harmonic number

In **set cover** you are given a universe $U$ of $n$ elements and sets $S_1, \dots, S_m
\subseteq U$ with costs $c_j > 0$; choose a cheapest collection whose union is $U$. Vertex
cover is the special case where elements are edges and sets are the edges at a vertex. The
natural greedy rule: repeatedly pick the set with the smallest **cost per newly covered
element**.

Write $H_d = 1 + \tfrac12 + \dots + \tfrac1d \approx \ln d + 0.577$ for the $d$-th
**harmonic number**.

:::theorem Greedy set cover (Johnson, Lovász, Chvátal)
If every set has at most $d$ elements, greedy costs at most $H_d \cdot \mathrm{OPT} \le
H_n \cdot \mathrm{OPT}$.
:::

:::proof
Use **pricing**. When greedy picks a set $S$ that covers $k$ new elements, charge each of
them the **price** $c(S)/k$. Each element is charged once, when it is first covered, so the
total greedy cost equals the sum of all prices.

Now fix any set $T$ of the optimal solution and list its elements $e_1, \dots, e_t$ in the
order greedy covers them (ties broken arbitrarily). Just before $e_i$ is covered, at least
$t - i + 1$ elements of $T$ are still uncovered, so $T$ itself was available with cost per new
element at most $c(T)/(t - i + 1)$. Greedy picked a set at least as good, so
$\mathrm{price}(e_i) \le c(T)/(t - i + 1)$. Summing over $T$:
$$\sum_{e \in T} \mathrm{price}(e) \le c(T)\Bigl(\tfrac1t + \tfrac1{t-1} + \dots +
\tfrac11\Bigr) = c(T)\,H_t \le c(T)\,H_d.$$
The optimal sets cover every element at least once, and prices are non-negative, so
$$\mathrm{greedy} = \sum_{e \in U} \mathrm{price}(e) \le \sum_{T \in \mathrm{OPT}}
\sum_{e \in T} \mathrm{price}(e) \le H_d \sum_{T \in \mathrm{OPT}} c(T) = H_d\,
\mathrm{OPT}. \qquad \blacksquare$$
:::

Pricing is the first appearance of an idea that the next lesson makes systematic: the prices
are (after scaling by $1/H_d$) a feasible solution of the **dual** linear program, and weak
duality is what turns them into a lower bound.

:::example A weighted instance where greedy loses a factor $H_n$
**Problem.** Show the $H_n$ bound cannot be improved for weighted greedy.

**Plan.** Make greedy keep choosing tiny, cheap-looking sets while one set covers everything
at a price only slightly above 1.

**Solution.**

1. Universe $\{1, \dots, n\}$. For each $i$ take the singleton $\{i\}$ with cost $1/i$, and
   one big set $U$ with cost $1 + \varepsilon$.
2. At the start, the big set costs $(1+\varepsilon)/n$ per element, the singleton $\{n\}$
   costs $1/n$. Greedy takes $\{n\}$.
3. With $k$ elements left, $\{1, \dots, k\}$, the big set offers $(1 + \varepsilon)/k$ per
   new element and $\{k\}$ offers $1/k$. Greedy takes $\{k\}$ every time.
4. Total greedy cost $\sum_i 1/i = H_n$, while $\mathrm{OPT} = 1 + \varepsilon$.

```python run
from fractions import Fraction as F

def greedy_set_cover(universe, sets, costs):
    uncovered, chosen = set(universe), []
    while uncovered:
        j = min((j for j in range(len(sets)) if sets[j] & uncovered),
                key=lambda j: costs[j] / len(sets[j] & uncovered))
        chosen.append(j)
        uncovered -= sets[j]
    return chosen

n = 8
U = set(range(1, n + 1))
sets = [{i} for i in range(1, n + 1)] + [U]
costs = [F(1, i) for i in range(1, n + 1)] + [F(101, 100)]
chosen = greedy_set_cover(U, sets, costs)
print("greedy cost:", float(sum(costs[j] for j in chosen)), " OPT: 1.01",
      " H_8 =", float(sum(F(1, i) for i in range(1, 9))))
```

**Check.** Greedy pays $H_8 \approx 2.718$ against $1.01$, a ratio of about $2.69 \to H_n$ as
$\varepsilon \to 0$. (I used exact fractions so that ties are decided exactly.)
:::

Feige showed that $(1 - \varepsilon)\ln n$ cannot be achieved unless NP has
quasi-polynomial-time algorithms, and Dinur and Steurer made this NP-hardness: greedy is
essentially optimal among polynomial-time algorithms.

## Scheduling: list scheduling and LPT

You have $n$ jobs with processing times $p_1, \dots, p_n$ and $m$ identical machines. Assign
each job to a machine to minimise the **makespan**, the largest total load. **List
scheduling** takes jobs in the given order and puts each on the currently least-loaded
machine. Two lower bounds on $\mathrm{OPT}$ are immediate: the **average load**
$\frac1m\sum_j p_j$ (some machine carries at least the average) and the **longest job**
$p_{\max}$ (it runs somewhere).

:::theorem Graham's bound (1966)
List scheduling has makespan at most $\bigl(2 - \tfrac1m\bigr)\mathrm{OPT}$.
:::

:::proof
Let machine $i$ attain the makespan $C$ and let job $j$ be the last job placed on it. When
$j$ was placed, machine $i$ was the least loaded, so its load then, $C - p_j$, was at most the
average load of all machines at that moment, which is at most $\frac1m\bigl(\sum_k p_k -
p_j\bigr)$. Therefore
$$C \le \frac1m\sum_k p_k + \Bigl(1 - \frac1m\Bigr)p_j \le \mathrm{OPT} + \Bigl(1 -
\frac1m\Bigr)\mathrm{OPT}. \qquad \blacksquare$$
:::

Sorting jobs longest first before list scheduling gives **LPT** (longest processing time
first), with ratio $\tfrac43 - \tfrac1{3m}$ (Graham, 1969). The intuition: the job that
finishes last is now short, at most $\mathrm{OPT}/3$ whenever LPT is not already optimal.

```python run
import heapq, random
from itertools import product
rng = random.Random(1)

def list_schedule(jobs, m):
    loads = [(0, i) for i in range(m)]
    heapq.heapify(loads)
    for p in jobs:
        load, i = heapq.heappop(loads)
        heapq.heappush(loads, (load + p, i))
    return max(load for load, i in loads)

def opt_makespan(jobs, m):
    best = float("inf")
    for assign in product(range(m), repeat=len(jobs)):
        loads = [0] * m
        for p, i in zip(jobs, assign):
            loads[i] += p
        best = min(best, max(loads))
    return best

worst_ls = worst_lpt = 0
for trial in range(200):
    m = rng.randint(2, 3)
    jobs = [rng.randint(1, 20) for _ in range(rng.randint(m, 8))]
    opt = opt_makespan(jobs, m)
    worst_ls = max(worst_ls, list_schedule(jobs, m) / opt)
    worst_lpt = max(worst_lpt, list_schedule(sorted(jobs, reverse=True), m) / opt)
print(f"list scheduling worst {worst_ls:.3f}  (bound at most {2 - 1/3:.3f} for m <= 3)")
print(f"LPT worst {worst_lpt:.3f}  (bound at most {4/3 - 1/9:.3f} for m <= 3)")
```

## Metric TSP: trees, shortcuts and a matching

In the **travelling salesman problem** (TSP) you are given distances $d(u, v)$ between $n$
cities and want the shortest tour visiting each city once. Two facts frame everything.

:::theorem General TSP has no approximation
For any polynomial-time computable $\alpha(n)$, if there were an $\alpha$-approximation for
TSP with arbitrary distances, then P = NP.
:::

:::proof
Reduce from the NP-complete **Hamiltonian cycle** problem. Given a graph $G$ on $n$ vertices,
set $d(u, v) = 1$ if $uv$ is an edge and $d(u, v) = \alpha n + 1$ otherwise. If $G$ has a
Hamiltonian cycle, $\mathrm{OPT} = n$ and the approximation returns a tour of cost at most
$\alpha n$, which therefore uses only edges of $G$. If not, every tour uses a non-edge and
costs more than $\alpha n$. Comparing the returned cost with $\alpha n$ decides Hamiltonicity.
$\blacksquare$
:::

So we need structure. In **metric TSP** the distances obey the **triangle inequality**
$d(u, w) \le d(u, v) + d(v, w)$, as road and straight-line distances do. Then skipping
already-visited cities, called **shortcutting**, never increases length.

**The double-tree algorithm.** Compute a minimum spanning tree $T$. Deleting one edge of an
optimal tour leaves a spanning path, which is a spanning tree, so $w(T) \le \mathrm{OPT}$:
the MST is our lower bound. Walk around $T$ (each edge twice, cost $2w(T)$) and shortcut
repeated vertices, which is the same as listing vertices in depth-first preorder. The tour
costs at most $2w(T) \le 2\,\mathrm{OPT}$.

**Christofides' algorithm** (also found independently by Serdyukov, 1976) does better.
Let $O$ be the vertices of odd degree in $T$; there is an even number of them (handshake
lemma). Add a **minimum-weight perfect matching** $M$ on $O$. Now every vertex has even
degree, so $T \cup M$ has an **Euler tour**, which we shortcut.

:::theorem Christofides–Serdyukov
The tour costs at most $\tfrac32\,\mathrm{OPT}$.
:::

:::proof
The tour costs at most $w(T) + w(M)$ and $w(T) \le \mathrm{OPT}$. For $M$: shortcut an
optimal tour so that it visits only the vertices of $O$; by the triangle inequality its
length is at most $\mathrm{OPT}$. This cycle on an even number of vertices splits into two
perfect matchings of $O$ (alternate edges), so the cheaper one costs at most
$\mathrm{OPT}/2$, and $M$, being minimum, costs no more. $\blacksquare$
:::

For 45 years no one beat $\tfrac32$; in 2021 Karlin, Klein and Oveis Gharan gave a
randomised algorithm with ratio $\tfrac32 - 10^{-36}$, an improvement that is tiny in size but
large in significance. For points in the plane, Arora and Mitchell independently found a
**PTAS** (defined below). The lower bound by MST is weak; the **Held–Karp** linear
programming bound is much tighter, and you will meet it in the project.

```python run
import math, random, networkx as nx
from itertools import permutations
rng = random.Random(1)

def tour_length(pts, tour):
    return sum(math.dist(pts[tour[i]], pts[tour[i - 1]]) for i in range(len(tour)))

def complete_graph(pts):
    G = nx.Graph()
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            G.add_edge(i, j, weight=math.dist(pts[i], pts[j]))
    return G

def double_tree(pts):
    T = nx.minimum_spanning_tree(complete_graph(pts))
    return list(nx.dfs_preorder_nodes(T, 0))

def christofides(pts):
    G = complete_graph(pts)
    T = nx.minimum_spanning_tree(G)
    odd = [v for v in T if T.degree(v) % 2 == 1]
    M = nx.min_weight_matching(G.subgraph(odd))
    H = nx.MultiGraph(T)
    H.add_weighted_edges_from((u, v, G[u][v]["weight"]) for u, v in M)
    tour, seen = [], set()
    for u, v in nx.eulerian_circuit(H, source=0):
        if u not in seen:
            seen.add(u); tour.append(u)
    return tour

def brute_tsp(pts):
    n = len(pts)
    return min(tour_length(pts, (0,) + p) for p in permutations(range(1, n)))

w2 = w15 = 0
for trial in range(40):
    pts = [(rng.random(), rng.random()) for _ in range(8)]
    opt = brute_tsp(pts)
    w2 = max(w2, tour_length(pts, double_tree(pts)) / opt)
    w15 = max(w15, tour_length(pts, christofides(pts)) / opt)
print(f"double tree worst ratio {w2:.3f} (bound 2), Christofides {w15:.3f} (bound 1.5)")
```

On random points both algorithms do far better than their worst case; that gap between
worst-case guarantees and typical behaviour is the subject of the last lesson.

## Approximation schemes: knapsack

Some problems can be approximated as well as you like. A **polynomial-time approximation
scheme** (PTAS) is a family of algorithms $A_\varepsilon$, one for each $\varepsilon > 0$,
where $A_\varepsilon$ is a $(1+\varepsilon)$-approximation (or $(1-\varepsilon)$ for
maximisation) running in time polynomial in $n$ for each fixed $\varepsilon$; $n^{1/\varepsilon}$
is allowed. A **fully polynomial-time approximation scheme** (FPTAS) must run in time
polynomial in both $n$ and $1/\varepsilon$.

In **0/1 knapsack**, items have values $v_i$ and weights $w_i$, and you pick a subset of total
weight at most $W$ with maximum value. From dsa-231 you know knapsack by dynamic programming; here we use the version over *values*:
$D[p]$ is the least weight needed to reach value exactly $p$, computed in $O(nP)$ time where
$P = \sum_i v_i$. That is **pseudo-polynomial**: polynomial in the numbers' magnitudes, not
in their bit lengths. The FPTAS shrinks the numbers.

1. Discard items heavier than $W$. Let $v_{\max}$ be the largest remaining value and
   $K = \varepsilon v_{\max}/n$.
2. Replace each value by $v_i' = \lfloor v_i / K \rfloor$, an integer at most $n/\varepsilon$.
3. Solve the scaled problem exactly with the value DP, in $O(n \cdot n \cdot n/\varepsilon) =
   O(n^3/\varepsilon)$ time, and return its item set $S$.

:::theorem Knapsack FPTAS (Ibarra and Kim, 1975)
The returned set satisfies $v(S) \ge (1 - \varepsilon)\,\mathrm{OPT}$.
:::

:::proof
Let $O$ be an optimal set. Rounding down loses less than $K$ per item, so $K v_i' > v_i - K$
and $K v_i' \le v_i$. Since $S$ is optimal for the scaled values,
$$v(S) \ge K\sum_{i \in S} v_i' \ge K \sum_{i \in O} v_i' > \sum_{i \in O}(v_i - K) \ge
\mathrm{OPT} - nK = \mathrm{OPT} - \varepsilon v_{\max}.$$
Every item alone fits, so $\mathrm{OPT} \ge v_{\max}$, giving $v(S) \ge (1 -
\varepsilon)\mathrm{OPT}$. $\blacksquare$
:::

The lower bound this time is $v_{\max} \le \mathrm{OPT}$, used to turn the additive error
$nK$ into a relative one. Strongly NP-hard problems (those that stay hard when the numbers
are written in unary, like bin packing or metric TSP) have no FPTAS unless P = NP, because an
FPTAS with $\varepsilon < 1/\mathrm{OPT}$ would solve them exactly in polynomial time.

:::example Rounding a knapsack instance
**Problem.** Items with values $(60, 100, 120, 75)$, weights $(10, 20, 30, 15)$, capacity
$W = 45$, $\varepsilon = 0.5$. Run the FPTAS by hand and compare with the optimum.

**Plan.** Compute $K$, scale, solve the small DP, then check the bound.

**Solution.**

1. All items fit alone; $v_{\max} = 120$, $n = 4$, so $K = 0.5 \cdot 120/4 = 15$.
2. Scaled values: $\lfloor 60/15 \rfloor = 4$, $\lfloor 100/15\rfloor = 6$, $\lfloor
   120/15\rfloor = 8$, $\lfloor 75/15 \rfloor = 5$.
3. Best scaled subset of weight at most 45: $\{1, 2, 4\}$ (weight 45, scaled value 15) beats
   $\{2, 3\}$ (weight 50, too heavy) and $\{1, 3\}$ (weight 40, scaled value 12).
4. True value of $\{1, 2, 4\}$: $60 + 100 + 75 = 235$.

```python run
def knapsack_fptas(values, weights, W, eps):
    items = [i for i in range(len(values)) if weights[i] <= W]
    if not items:
        return [], 0
    n, vmax = len(items), max(values[i] for i in items)
    K = eps * vmax / n
    sv = {i: int(values[i] // K) for i in items}
    P = sum(sv.values())
    INF = float("inf")
    D = [0] + [INF] * P                 # D[p] = least weight reaching scaled value p
    took = []
    for i in items:
        row = [False] * (P + 1)
        for p in range(P, sv[i] - 1, -1):
            if D[p - sv[i]] + weights[i] < D[p]:
                D[p] = D[p - sv[i]] + weights[i]
                row[p] = True
        took.append(row)
    p = max(q for q in range(P + 1) if D[q] <= W)
    chosen = []
    for t in range(n - 1, -1, -1):      # walk back through the table
        if took[t][p]:
            chosen.append(items[t]); p -= sv[items[t]]
    return sorted(chosen), sum(values[i] for i in chosen)

def knapsack_brute(values, weights, W):
    n = len(values)
    return max(sum(values[i] for i in range(n) if mask >> i & 1)
               for mask in range(1 << n)
               if sum(weights[i] for i in range(n) if mask >> i & 1) <= W)

print(knapsack_fptas([60, 100, 120, 75], [10, 20, 30, 15], 45, 0.5),
      "OPT =", knapsack_brute([60, 100, 120, 75], [10, 20, 30, 15], 45))
```

**Check.** The optimum is also 235, comfortably above the guarantee $(1 - 0.5) \cdot 235$.
Rounding cost us nothing here; the guarantee is a floor, not a forecast.
:::

:::aside Going deeper: the landscape of approximability
Problems fall into rough classes. Knapsack has an FPTAS. Euclidean TSP and bin packing (in an
asymptotic sense) have a PTAS but no FPTAS. Vertex cover, metric TSP and MAX-3SAT are
constant-factor approximable but are **APX-hard**: by the **PCP theorem** there is some
constant they cannot beat unless P = NP. Set cover sits at $\Theta(\log n)$, and problems such
as maximum clique cannot be approximated within $n^{1-\varepsilon}$ (Håstad; Zuckerman).
Williamson and Shmoys' *The Design of Approximation Algorithms* and Vazirani's
*Approximation Algorithms* are the standard texts; the theory-480 module proves the PCP
side.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Comparing with the wrong lower bound.** "The MST weighs at most OPT" is true for TSP
   *tours*; it is false if you mistakenly compare against the optimal *path* problem with
   fixed endpoints, or against a tree for a different graph. Always state which lower bound
   you use and prove it.
2. **Using shortcutting without the triangle inequality.** Double tree and Christofides fail
   completely on non-metric distances; the inapproximability proof above shows nothing can
   save them.
3. **Mixing up ratio conventions for maximisation.** A "2-approximation" for MAX-CUT
   usually means value $\ge \mathrm{OPT}/2$. State $\ge \alpha\,\mathrm{OPT}$ with $\alpha \le 1$ or
   $\ge \mathrm{OPT}/\alpha$ with $\alpha \ge 1$ explicitly.
4. **Believing experiments prove guarantees.** A worst ratio of 1.2 over 10,000 random
   instances says nothing about the worst case; tight examples are usually highly structured
   (look at the set cover example). Experiments test your *code*; proofs certify the
   *algorithm*.
5. **Calling a pseudo-polynomial algorithm polynomial.** The knapsack value DP is $O(nP)$,
   exponential in the bit length of the values. The FPTAS is polynomial *because* it bounds
   the scaled values by $n/\varepsilon$.
6. **Forgetting to discard items heavier than $W$** before taking $v_{\max}$; then
   $\mathrm{OPT} \ge v_{\max}$ fails and the proof breaks.
:::

:::quiz Quick check
- q: "A greedy maximal matching in a graph has 7 edges. What can you conclude about the minimum vertex cover size OPT?"
  options: ["$7 \\le \\mathrm{OPT} \\le 14$", "$\\mathrm{OPT} = 14$", "$\\mathrm{OPT} \\le 7$", "$3.5 \\le \\mathrm{OPT} \\le 7$"]
  answer: A
  solution: |
    1. Any vertex cover needs a distinct endpoint of each of the 7 disjoint matching edges, so $\mathrm{OPT} \ge 7$.
    2. The 14 endpoints form a vertex cover (by maximality), so $\mathrm{OPT} \le 14$.
    3. So **A**. B is only the algorithm's output, not necessarily optimal; C and D contradict the lower bound $\mathrm{OPT} \ge 7$.
- q: "Why does the double-tree algorithm need the triangle inequality?"
  options: ["So that shortcutting repeated vertices never makes the walk longer", "So that a minimum spanning tree exists", "So that the MST weighs at most OPT", "So that the tour visits every vertex"]
  answer: A
  solution: |
    1. The walk around the tree costs exactly $2w(T)$; the tour is obtained by skipping vertices already visited.
    2. Skipping replaces a path $u \\to \\dots \\to w$ by the edge $uw$, which is no longer only if $d$ is a metric: **A**.
    3. B: an MST exists in any connected weighted graph. C: $w(T) \\le \\mathrm{OPT}$ holds for any non-negative weights (delete a tour edge). D: preorder visits every vertex regardless.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Greedy set cover is an $H_d$-approximation when all sets have size at most $d$", "List scheduling sorted longest first has a better worst-case ratio than unsorted list scheduling", "An FPTAS may run in time $n^{1/\\varepsilon}$", "Metric TSP has a polynomial-time 1.5-approximation"]
  answer: [A, B, D]
  solution: |
    1. A is the Johnson–Lovász–Chvátal theorem.
    2. B: LPT achieves $4/3 - 1/(3m)$ versus $2 - 1/m$ for arbitrary order; for $m \\ge 2$ that is better.
    3. C is false: $n^{1/\\varepsilon}$ is allowed for a PTAS, but an FPTAS must be polynomial in $1/\\varepsilon$ too.
    4. D is Christofides–Serdyukov.
    5. So **A, B and D**.
- q: "In the knapsack FPTAS with $n = 10$ items, $v_{\\max} = 500$ and $\\varepsilon = 0.1$, what is the scaling factor $K$, and what is the largest possible scaled value of one item?"
  options: ["$K = 5$, at most 100", "$K = 50$, at most 10", "$K = 0.5$, at most 1000", "$K = 5$, at most 10"]
  answer: A
  solution: |
    1. $K = \\varepsilon v_{\\max}/n = 0.1 \\cdot 500/10 = 5$.
    2. The largest scaled value is $\\lfloor 500/5 \\rfloor = 100 = n/\\varepsilon$.
    3. So **A**. B forgets to divide by $n$; C forgets $\\varepsilon$ in the wrong direction; D mixes $K = 5$ with $1/\\varepsilon = 10$.
:::

## Exercises

:::exercise [easy] Matching cover
Write `matching_cover(edges)` that returns the set of endpoints of a greedy maximal matching
of the edge list. The tests check it is a vertex cover within twice the optimum.

```python starter
def matching_cover(edges):
    # your code here
    pass
```

```python tests
from itertools import combinations
import random
def _opt(n, E):
    for k in range(n + 1):
        for S in combinations(range(n), k):
            if all(u in S or v in S for u, v in E):
                return k
r = random.Random(7)
for _ in range(100):
    n = r.randint(2, 9)
    E = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < 0.4]
    C = matching_cover(E)
    assert all(u in C or v in C for u, v in E), "not a vertex cover"
    assert len(C) <= 2 * _opt(n, E), "more than twice the optimum"
assert matching_cover([]) == set(), "empty graph needs no vertices"
```

:::solution
```python
def matching_cover(edges):
    cover = set()
    for u, v in edges:
        if u not in cover and v not in cover:
            cover.add(u)
            cover.add(v)
    return cover
```
An edge is added to the matching exactly when both endpoints are still free, which is the
greedy maximal matching. Taking both endpoints is essential: taking just one endpoint of
each matching edge is *not* always a cover (think of a triangle).
:::
:::

:::exercise [easy] List scheduling
Write `list_schedule(jobs, m)` returning the makespan of list scheduling: jobs in the given
order, each on a currently least-loaded machine.

```python starter
def list_schedule(jobs, m):
    # your code here
    pass
```

```python tests
assert list_schedule([3, 3, 2, 2, 2], 2) == 7, "3,3 on two machines, then 2,2,2"
assert list_schedule([5], 3) == 5
assert list_schedule([1] * 6, 3) == 2
import random
r = random.Random(3)
for _ in range(100):
    m = r.randint(1, 4)
    jobs = [r.randint(1, 30) for _ in range(r.randint(1, 12))]
    C = list_schedule(jobs, m)
    assert C >= max(max(jobs), sum(jobs) / m) - 1e-9, "below a lower bound: impossible"
    assert C <= sum(jobs) / m + (1 - 1 / m) * max(jobs) + 1e-9, "violates Graham's bound"
```

:::solution
```python
import heapq

def list_schedule(jobs, m):
    loads = [0] * m
    heapq.heapify(loads)
    for p in jobs:
        heapq.heappush(loads, heapq.heappop(loads) + p)
    return max(loads)
```
A min-heap gives the least-loaded machine in $O(\log m)$, so the whole algorithm is
$O(n \log m)$. The tests check the inequality from the proof, $C \le \frac1m\sum p +
(1 - \frac1m)p_{\max}$, which is slightly sharper than $(2 - \frac1m)\mathrm{OPT}$.
:::
:::

:::exercise [medium] Graham's bound is tight
Write `bad_instance(m)` returning a list of job lengths (in order) on which list scheduling
with $m$ machines has makespan exactly $(2 - 1/m)$ times the optimum. Include a
`list_schedule` function in your answer.

```python starter
import heapq

def list_schedule(jobs, m):
    loads = [0] * m
    for p in jobs:
        heapq.heapreplace(loads, loads[0] + p)
    return max(loads)

def bad_instance(m):
    # your code here
    pass
```

```python tests
from fractions import Fraction
def _opt_lower(jobs, m):
    return max(max(jobs), Fraction(sum(jobs), m))
for m in range(2, 7):
    jobs = bad_instance(m)
    C = list_schedule(jobs, m)
    L = _opt_lower(jobs, m)
    # the lower bound is achieved by your construction, so it equals OPT
    assert Fraction(C) / L == 2 - Fraction(1, m), f"m={m}: ratio {C}/{L}"
```

:::hint
Many small jobs first spread evenly, then one long job arrives last and lands on top of a
full machine. Choose sizes so that the optimum is exactly the average load *and* the long job.
:::

:::solution
```python
import heapq

def list_schedule(jobs, m):
    loads = [0] * m
    for p in jobs:
        heapq.heapreplace(loads, loads[0] + p)
    return max(loads)

def bad_instance(m):
    return [1] * (m * (m - 1)) + [m]
```
The $m(m-1)$ unit jobs fill every machine to load $m - 1$; the job of length $m$ then lands
on a machine with load $m - 1$, giving makespan $2m - 1$. The optimum puts the long job alone
and the unit jobs $m$ per machine on the other $m - 1$ machines: makespan $m$, which equals
both lower bounds. The ratio is $(2m-1)/m = 2 - 1/m$, so Graham's analysis cannot be improved.
:::
:::

:::exercise [medium] Weighted greedy set cover
Write `greedy_set_cover(universe, sets, costs)` returning the list of chosen set indices using
the cheapest-cost-per-new-element rule. Return `None` if the sets cannot cover the universe.

```python starter
def greedy_set_cover(universe, sets, costs):
    # your code here
    pass
```

```python tests
from itertools import combinations
import random
def _opt(U, sets, costs):
    best = float("inf")
    for k in range(1, len(sets) + 1):
        for S in combinations(range(len(sets)), k):
            if set().union(*(sets[j] for j in S)) >= U:
                best = min(best, sum(costs[j] for j in S))
    return best
assert greedy_set_cover({1, 2}, [{1}], [1.0]) is None, "cannot cover 2"
r = random.Random(5)
for _ in range(60):
    U = set(range(r.randint(2, 7)))
    sets = [set(x for x in U if r.random() < 0.4) for _ in range(r.randint(3, 7))] + [{x} for x in U]
    costs = [r.uniform(0.5, 3) for _ in sets]
    ch = greedy_set_cover(U, sets, costs)
    assert set().union(*(sets[j] for j in ch)) >= U, "does not cover"
    d = max(len(s) for s in sets)
    H = sum(1 / i for i in range(1, d + 1))
    assert sum(costs[j] for j in ch) <= H * _opt(U, sets, costs) + 1e-9, "violates H_d bound"
```

:::hint
Keep a set of uncovered elements. Among sets that cover at least one of them, choose the one
minimising `cost / len(set & uncovered)`. If none covers anything while elements remain, the
instance is infeasible.
:::

:::solution
```python
def greedy_set_cover(universe, sets, costs):
    uncovered = set(universe)
    chosen = []
    while uncovered:
        useful = [j for j in range(len(sets)) if sets[j] & uncovered]
        if not useful:
            return None
        j = min(useful, key=lambda j: costs[j] / len(sets[j] & uncovered))
        chosen.append(j)
        uncovered -= sets[j]
    return chosen
```
Each round covers at least one new element, so there are at most $n$ rounds of $O(m n)$ work.
The tests check the $H_d$ bound against brute force, which is exactly the theorem proved by
pricing.
:::
:::

:::exercise [hard] Knapsack FPTAS
Write `knapsack_fptas(values, weights, W, eps)` returning `(chosen_indices, total_value)` with
total weight at most `W` and value at least `(1 - eps) * OPT`. Values and weights are
positive integers.

```python starter
def knapsack_fptas(values, weights, W, eps):
    # your code here
    pass
```

```python tests
import random
def _brute(v, w, W):
    n = len(v)
    return max(sum(v[i] for i in range(n) if m >> i & 1) for m in range(1 << n)
               if sum(w[i] for i in range(n) if m >> i & 1) <= W)
r = random.Random(11)
for _ in range(80):
    n = r.randint(1, 10)
    v = [r.randint(1, 1000) for _ in range(n)]
    w = [r.randint(1, 50) for _ in range(n)]
    W = r.randint(1, 120)
    eps = r.choice([0.5, 0.25, 0.1])
    S, val = knapsack_fptas(v, w, W, eps)
    assert len(set(S)) == len(S), "repeated item"
    assert sum(w[i] for i in S) <= W, "overweight"
    assert val == sum(v[i] for i in S), "reported value is wrong"
    assert val >= (1 - eps) * _brute(v, w, W) - 1e-9, "below (1-eps) OPT"
```

:::hint
Follow the three steps in the lesson. For reconstruction, record for each item and each
scaled value whether that item improved the table entry, then walk backwards from the best
reachable scaled value. Remember items that do not fit at all.
:::

:::solution
```python
def knapsack_fptas(values, weights, W, eps):
    items = [i for i in range(len(values)) if weights[i] <= W]
    if not items:
        return [], 0
    n, vmax = len(items), max(values[i] for i in items)
    K = eps * vmax / n
    sv = {i: int(values[i] // K) for i in items}
    P = sum(sv.values())
    INF = float("inf")
    D = [0] + [INF] * P
    took = []
    for i in items:
        row = [False] * (P + 1)
        for p in range(P, sv[i] - 1, -1):
            if D[p - sv[i]] + weights[i] < D[p]:
                D[p] = D[p - sv[i]] + weights[i]
                row[p] = True
        took.append(row)
    p = max(q for q in range(P + 1) if D[q] <= W)
    chosen = []
    for t in range(n - 1, -1, -1):
        if took[t][p]:
            chosen.append(items[t])
            p -= sv[items[t]]
    return sorted(chosen), sum(values[i] for i in chosen)
```
`took[t][p]` says that after processing item $t$, the best way to reach scaled value $p$ uses
item $t$; then the state before it was $p - v_t'$. If not, the entry was inherited
unchanged. The scaled total is at most $n \cdot n/\varepsilon$, so the table has
$O(n^2/\varepsilon)$ entries per item and the algorithm is $O(n^3/\varepsilon)$: an FPTAS. The
proof of $(1-\varepsilon)$ is the one in the lesson; note how it relies on discarding items
that do not fit before computing $v_{\max}$.
:::
:::

:::exercise [hard] Double-tree TSP
Write `double_tree(pts)` that returns a tour (a list containing each index of `pts` once) for
points in the plane: build a minimum spanning tree with Prim's algorithm (no libraries needed)
and list the vertices in depth-first preorder from vertex 0. The tests check the tour is
within twice the optimum.

```python starter
import math

def double_tree(pts):
    # your code here
    pass
```

```python tests
import math, random
from itertools import permutations
def _len(p, t):
    return sum(math.dist(p[t[i]], p[t[i - 1]]) for i in range(len(t)))
r = random.Random(2)
assert sorted(double_tree([(0, 0)])) == [0]
for _ in range(40):
    n = r.randint(2, 8)
    pts = [(r.random(), r.random()) for _ in range(n)]
    t = double_tree(pts)
    assert sorted(t) == list(range(n)), "not a permutation"
    opt = min(_len(pts, (0,) + q) for q in permutations(range(1, n)))
    assert _len(pts, t) <= 2 * opt + 1e-9, "more than twice optimal"
```

:::hint
Prim: keep `best[v]` (cheapest connection to the tree) and `parent[v]`; repeatedly add the
closest outside vertex. Record children lists from `parent`, then do an iterative DFS from 0.
:::

:::solution
```python
import math

def double_tree(pts):
    n = len(pts)
    in_tree = [False] * n
    best = [math.inf] * n
    parent = [-1] * n
    best[0] = 0
    children = [[] for _ in range(n)]
    for _ in range(n):                          # Prim, O(n^2): fine for dense graphs
        u = min((v for v in range(n) if not in_tree[v]), key=lambda v: best[v])
        in_tree[u] = True
        if parent[u] >= 0:
            children[parent[u]].append(u)
        for v in range(n):
            if not in_tree[v]:
                d = math.dist(pts[u], pts[v])
                if d < best[v]:
                    best[v], parent[v] = d, u
    tour, stack = [], [0]
    while stack:                                # preorder = shortcut Euler walk
        u = stack.pop()
        tour.append(u)
        stack.extend(reversed(children[u]))
    return tour
```
The preorder is exactly the order in which a walk around the tree first meets each vertex, so
the tour is the shortcut doubled tree: length at most $2w(T) \le 2\,\mathrm{OPT}$ in any
metric. $O(n^2)$ Prim is optimal for complete graphs, where there are $\Theta(n^2)$ edges anyway.
:::
:::

:::exercise [hard] A lower bound for the matching proof
Prove that the size of a maximum matching $\nu(G)$ and the minimum vertex cover $\tau(G)$
satisfy $\nu(G) \le \tau(G) \le 2\nu(G)$, and give, for every $k$, a graph with
$\tau = 2\nu = 2k$ and another with $\tau = \nu = k$. Then explain why this means the
matching lower bound alone can never prove a ratio better than 2 for vertex cover.

:::hint
The inequalities are the two halves of the theorem's proof, applied to a *maximum* matching
(which is in particular maximal). For tight examples think of complete graphs and stars.
:::

:::solution
*Upper and lower bounds.* Any cover contains a distinct endpoint of each edge of a matching,
so $\tau \ge \nu$. A maximum matching is maximal, so its $2\nu$ endpoints form a cover:
$\tau \le 2\nu$.

*Tight examples.* $k$ disjoint triangles: each triangle has $\nu = 1$ and needs 2 vertices to
cover, so $\nu = k$ and $\tau = 2k$. (The complete graph $K_{2k+1}$ also works: $\nu = k$,
$\tau = 2k$.) A disjoint union of $k$ stars, or $k$ disjoint edges, gives $\tau = \nu = k$.

*Consequence.* An analysis that only compares the algorithm's cost with $\nu(G)$ must allow for
graphs with $\tau = 2\nu$; on those, an algorithm whose cost is less than $2\nu$ would also
be less than $\tau$, which is impossible for a cover. So "cost $\le \alpha\nu$" with
$\alpha < 2$ is false in general, and any better ratio must use a *stronger lower bound*. The
next lesson's LP relaxation is the natural candidate, and it turns out to have the same
barrier: its **integrality gap** is also 2.
:::
:::

:::summary
- An $\alpha$-approximation is a polynomial-time algorithm with a proved worst-case bound $\mathrm{cost} \le \alpha\,\mathrm{OPT}$ (or value $\ge \alpha\,\mathrm{OPT}$ for maximisation).
- The universal method: find a lower bound $L \le \mathrm{OPT}$ that you can reason about (a matching, the average load, an MST, $v_{\max}$, an LP), then prove $\mathrm{cost} \le \alpha L$.
- Vertex cover: endpoints of a maximal matching, ratio 2. Set cover: greedy by cost per new element, ratio $H_n$, proved by pricing, and essentially best possible.
- List scheduling is a $(2 - 1/m)$-approximation; sorting longest first (LPT) improves it to $4/3 - 1/(3m)$.
- General TSP cannot be approximated at all unless P = NP; metric TSP has the double tree (2) and Christofides (3/2), both built on the MST lower bound and shortcutting.
- Rounding the input gives approximation schemes: knapsack has an FPTAS running in $O(n^3/\varepsilon)$; strongly NP-hard problems have none unless P = NP.
- Check implementations against brute force on small instances, but remember that experiments never prove a worst-case ratio.
:::
