---
title: "Almost-linear-time graph algorithms"
minutes: 190
objectives:
  - "Explain the Laplacian paradigm: electrical flows, effective resistances and fast Laplacian solvers, with proofs of Thomson's principle and Foster's theorem"
  - "Approximate maximum flow with multiplicative weights over electrical flows, and explain the width argument behind it"
  - "Describe, at the level of its key ideas, how maximum flow and minimum-cost flow were solved in $m^{1+o(1)}$ time"
  - "Use price functions to handle negative edge weights, and summarise the recent near-linear shortest-path results"
  - "Name the open problems that remain after these breakthroughs and a first step on one of them"
---

Maximum flow is one of the oldest problems in algorithms: Ford and Fulkerson published their
augmenting-path method in 1956, and for sixty years every improvement was a polynomial factor:
Edmonds–Karp, Dinic, Goldberg–Rao, and then a string of results that used linear algebra and
continuous optimisation instead of paths. In 2022 Chen, Kyng, Liu, Peng, Probst Gutenberg and
Sachdeva announced "Maximum flow and minimum-cost flow in almost-linear time": $m^{1+o(1)}$ for
graphs with $m$ edges and polynomially bounded integer capacities. Reading the input takes $m$
steps, so the problem is now, up to the $m^{o(1)}$ factor, as easy as it could be. How can a
combinatorial problem about paths be solved by thinking about electrical networks, gradients and
potential functions? This lesson builds the toolkit (Laplacians, electrical flows, sparsifiers,
low-stretch trees), runs each tool in miniature, sketches how they fit together, and ends with
what is still open.

## The Laplacian paradigm

Let $G = (V, E)$ be an undirected graph with $n$ vertices, $m$ edges and positive weights
(conductances) $w_e$. Orient each edge arbitrarily and let $B$ be the $m \times n$ **incidence
matrix**: the row of edge $e = (u, v)$ has $+1$ in column $u$ and $-1$ in column $v$. The
**Laplacian** is
$$ L = B^\top W B, \qquad x^\top L x = \sum_{(u,v) \in E} w_{uv}(x_u - x_v)^2, $$
where $W = \mathrm{diag}(w)$. $L$ is symmetric and positive semidefinite, its rows sum to zero,
and for a connected graph its null space is spanned by the all-ones vector $\mathbf 1$.

A **flow** is a vector $f \in \mathbb{R}^E$ (negative values mean flow against the orientation);
it **routes the demand** $b \in \mathbb{R}^V$ if $B^\top f = b$, that is, the net flow out of each
vertex $v$ is $b_v$. To send $F$ units from $s$ to $t$, take $b = F(e_s - e_t)$. Think of edge
$e$ as a resistor with **resistance** $r_e = 1/w_e$. The **electrical flow** for demand $b$
is $f = W B \varphi$, where the vertex **potentials** $\varphi$ solve the **Laplacian system**
$L \varphi = b$. In words: current on an edge equals conductance times potential difference
(Ohm's law), and the net current out of each vertex is its demand (Kirchhoff's law).

:::theorem Thomson's principle
Among all flows routing demand $b$, the electrical flow is the unique minimiser of the **energy**
$\mathcal{E}(f) = \sum_e r_e f_e^2$, and its energy is $b^\top L^{+} b$, where $L^+$ is the
pseudoinverse.
:::

:::proof
Let $f^* = W B\varphi$ be the electrical flow and $f$ any other flow routing $b$. Then $g = f -
f^*$ satisfies $B^\top g = 0$: it is a **circulation**. Expand
$$\mathcal{E}(f) = \sum_e r_e (f^*_e + g_e)^2 = \mathcal{E}(f^*) + 2\sum_e r_e f^*_e g_e +
\mathcal{E}(g).$$
Since $r_e f^*_e = (B\varphi)_e$, the cross term is $2\,(B\varphi)^\top g = 2\,\varphi^\top
B^\top g = 0$. Hence $\mathcal{E}(f) = \mathcal{E}(f^*) + \mathcal{E}(g) \ge \mathcal{E}(f^*)$,
with equality only when $g = 0$. Finally $\mathcal{E}(f^*) = \varphi^\top B^\top W B \varphi =
\varphi^\top L\varphi = b^\top L^+ b$. $\blacksquare$
:::

The **effective resistance** between $u$ and $v$ is the energy of one unit of electrical flow
from $u$ to $v$: $R(u, v) = (e_u - e_v)^\top L^+ (e_u - e_v)$. It is a distance (it obeys the
triangle inequality) that is small when $u$ and $v$ are joined by many short, parallel routes.

The engine of the paradigm is a theorem.

:::theorem Fast Laplacian solvers (Spielman and Teng, 2004)
A system $L\varphi = b$ with an $n \times n$ graph Laplacian with $m$ non-zeros can be solved to
relative accuracy $\varepsilon$ in time $\tilde O(m \log(1/\varepsilon))$.
:::

Here $\tilde O$ hides polylogarithmic factors. The paper is "Nearly-linear time algorithms for
graph partitioning, graph sparsification, and solving linear systems" (Spielman and Teng, STOC
2004). Koutis, Miller and Peng ("Approaching optimality for solving SDD linear systems", 2010)
simplified it with recursive preconditioning by low-stretch trees, and Kelner, Orecchia, Sidford
and Zhu ("A simple, combinatorial algorithm for solving SDD systems in nearly-linear time", 2013)
gave a solver that repeatedly fixes the voltage drop around a random cycle of a spanning tree.
All three are **proved**. So "compute an electrical flow" costs $\tilde O(m)$, and every algorithm
in this lesson is a sequence of such steps.

```python run
import numpy as np

def laplacian(n, edges, w):
    L = np.zeros((n, n))
    for (u, v), c in zip(edges, w):
        L[u, u] += c; L[v, v] += c; L[u, v] -= c; L[v, u] -= c
    return L

def electrical_flow(n, edges, w, s, t, F=1.0):
    L = laplacian(n, edges, w)
    b = np.zeros(n); b[s], b[t] = F, -F
    keep = [i for i in range(n) if i != t]           # ground t: phi_t = 0
    phi = np.zeros(n)
    phi[keep] = np.linalg.solve(L[np.ix_(keep, keep)], b[keep])
    return phi, np.array([c * (phi[u] - phi[v]) for (u, v), c in zip(edges, w)])

# a small network: two routes from 0 to 3, one of them via a bridge 1-2
edges = [(0, 1), (0, 2), (1, 2), (1, 3), (2, 3)]
w = np.array([1.0, 2.0, 1.0, 2.0, 1.0])            # conductances
phi, f = electrical_flow(4, edges, w, 0, 3)
energy = np.sum(f ** 2 / w)
print("potentials:", np.round(phi, 4))
print("flow:      ", np.round(f, 4))
print("energy = effective resistance R(0,3) =", round(energy, 4))

# Thomson: adding any circulation increases the energy
cycle = np.array([1.0, -1.0, 1.0, 0.0, 0.0])        # 0->1->2->0 around a triangle
for eps in [0.3, -0.2, 0.05]:
    print(f"energy after adding {eps:+} x circulation: {np.sum((f + eps * cycle) ** 2 / w):.4f}")
```

Grounding $t$ (fixing $\varphi_t = 0$) removes the null space and leaves an invertible system.
Every perturbation by a circulation raises the energy, as the theorem promises.

## Effective resistances and spectral sparsifiers

A dense graph may have $m \approx n^2$ edges. A **spectral sparsifier** is a reweighted subgraph
$H$ with $\tilde O(n)$ edges such that
$$ (1-\varepsilon)\, x^\top L_G x \le x^\top L_H x \le (1+\varepsilon)\, x^\top L_G x \quad
\text{for all } x \in \mathbb{R}^V. $$
Then every cut, every effective resistance and every Laplacian solve in $G$ is approximated in $H$.
How should edges be kept? Uniform sampling fails: a bridge holds the graph together but is one edge
among many. The right importance of an edge is its **leverage**, $w_e R_e$, the fraction of its
own unit current that flows through it directly.

:::theorem Foster's theorem
For a connected graph, $\sum_{e} w_e R_e = n - 1$.
:::

:::proof
Write $b_e = e_u - e_v$ for $e = (u, v)$, so $R_e = b_e^\top L^+ b_e$ and $L = \sum_e w_e b_e
b_e^\top$. Then
$$\sum_e w_e R_e = \sum_e w_e\, \mathrm{tr}(L^+ b_e b_e^\top) = \mathrm{tr}\Bigl(L^+ \sum_e w_e b_e
b_e^\top\Bigr) = \mathrm{tr}(L^+ L).$$
$L^+L$ is the orthogonal projection onto $\mathbf 1^\perp$, a subspace of dimension $n - 1$, and
the trace of a projection is its rank. $\blacksquare$
:::

:::theorem Sparsification by effective resistances (Spielman and Srivastava, 2008)
Sample $q = O(n \log n/\varepsilon^2)$ edges independently with replacement, choosing $e$ with
probability $p_e = w_e R_e/(n-1)$, and give each sampled copy weight $w_e/(q p_e)$. With high
probability the result is a $(1 \pm \varepsilon)$ spectral sparsifier.
:::

The proof ("Graph sparsification by effective resistances", STOC 2008) writes $L_H$ as a sum of
$q$ independent random rank-one matrices with expectation $L_G$; after normalising by
$L_G^{+/2}$, each term has spectral norm exactly $(n-1)/q$ because of the choice of $p_e$, and a
matrix Chernoff bound finishes the job. Foster's theorem is what makes the probabilities sum to
one. Batson, Spielman and Srivastava ("Twice-Ramanujan sparsifiers", 2009) later showed that
$O(n/\varepsilon^2)$ edges suffice, which is optimal (**proved**).

```python run
import numpy as np, random

def laplacian(n, edges):
    L = np.zeros((n, n))
    for u, v, w in edges:
        L[u, u] += w; L[v, v] += w; L[u, v] -= w; L[v, u] -= w
    return L

rng = random.Random(2)
n = 40
edges = [(i, j, rng.randint(1, 3)) for i in range(n) for j in range(i + 1, n) if rng.random() < 0.9]
LG = laplacian(n, edges)
Lp = np.linalg.pinv(LG)
R = [Lp[u, u] + Lp[v, v] - 2 * Lp[u, v] for u, v, w in edges]
lev = [w * r for (u, v, w), r in zip(edges, R)]
print(f"m = {len(edges)}, sum of leverages = {sum(lev):.6f}  (n - 1 = {n - 1})")

q = 500
p = [x / sum(lev) for x in lev]
H = {}
for e in rng.choices(range(len(edges)), weights=p, k=q):
    u, v, w = edges[e]
    H[(u, v)] = H.get((u, v), 0) + w / (q * p[e])
LH = laplacian(n, [(u, v, w) for (u, v), w in H.items()])
print("edges kept:", len(H))
ratios = []
for _ in range(200):
    x = np.random.default_rng(len(ratios)).standard_normal(n)
    ratios.append((x @ LH @ x) / (x @ LG @ x))
print(f"x^T L_H x / x^T L_G x over 200 random x: min {min(ratios):.3f}, max {max(ratios):.3f}")
```

About 700 edges become under 400 distinct ones, and quadratic forms are preserved within about
20 per cent; more samples tighten this like $1/\sqrt q$. (For a 40-vertex graph the savings are modest; the theorem matters when $m \gg n
\log n$.)

## Approximate maximum flow from electrical flows

Electrical flows minimise energy, a sum of squares, but maximum flow cares about the *largest*
congestion $\max_e |f_e|/u_e$, a maximum. The **multiplicative weights** method bridges the two.
Fix a target value $F$. Keep a weight $w_e$ per edge, set resistances
$$ r_e = \frac{w_e + \varepsilon W/m}{u_e^2}, \qquad W = \textstyle\sum_e w_e, $$
compute the electrical flow of value $F$, and increase the weights of congested edges
multiplicatively. Edges that were overloaded become more resistant, so the next electrical flow
avoids them. The average of all the flows is the answer.

:::proof Sketch of the width bound (Christiano, Kelner, Mądry, Spielman and Teng, 2011)
Suppose a flow $f^\star$ of value $F$ with congestion at most 1 exists. Its energy under the
current resistances is at most $\sum_e r_e u_e^2 = W + \varepsilon W = (1+\varepsilon)W$. By
Thomson's principle the electrical flow $f$ has energy at most that. Each single term then
satisfies $\frac{\varepsilon W}{m}\bigl(\frac{f_e}{u_e}\bigr)^2 \le r_e f_e^2 \le
(1+\varepsilon)W$, so every congestion is at most $\sqrt{(1+\varepsilon)m/\varepsilon}$. This
bound $\rho = O(\sqrt{m/\varepsilon})$ is the **width** of the oracle, and the standard
multiplicative weights analysis needs $O(\rho\log m/\varepsilon^2)$ rounds. That gives $\tilde
O(m^{1/2}\varepsilon^{-5/2})$ Laplacian solves, $\tilde O(m^{3/2}\varepsilon^{-5/2})$ time in total.
The paper, "Electrical flows, Laplacian systems, and faster approximation of maximum flow in
undirected graphs", reaches $\tilde O(m^{4/3}\varepsilon^{-3})$ by also deleting the few edges
whose congestion is unusually high. $\blacksquare$
:::

A simplified version of the method, which finds the unit flow of least maximum congestion
(that congestion is exactly $1/\text{max-flow}$), fits in a dozen lines.

```python run
import numpy as np, networkx as nx, random

def electrical(n, edges, cond, s, t):
    L = np.zeros((n, n))
    for (u, v), c in zip(edges, cond):
        L[u, u] += c; L[v, v] += c; L[u, v] -= c; L[v, u] -= c
    b = np.zeros(n); b[s], b[t] = 1.0, -1.0
    keep = [i for i in range(n) if i != t]
    phi = np.zeros(n); phi[keep] = np.linalg.solve(L[np.ix_(keep, keep)], b[keep])
    return np.array([c * (phi[u] - phi[v]) for (u, v), c in zip(edges, cond)])

def mwu_max_flow(n, edges, cap, s, t, rounds=60, eta=0.5):
    cap = np.asarray(cap, float)
    w, avg = np.ones(len(edges)), np.zeros(len(edges))
    for _ in range(rounds):
        r = (w + 0.1 * w.mean()) / cap ** 2           # the CKMST resistances
        f = electrical(n, edges, 1 / r, s, t)
        cong = np.abs(f) / cap
        avg += f / rounds
        w *= np.exp(eta * cong / cong.max())            # punish congested edges
        w /= w.mean()
    return 1 / np.max(np.abs(avg) / cap)                # scale the average to be feasible

rng = random.Random(4)
for seed in range(5):
    G = nx.gnm_random_graph(14, 35, seed=seed)
    if not nx.is_connected(G):
        continue
    edges = list(G.edges())
    cap = [rng.randint(1, 6) for _ in edges]
    for (u, v), c in zip(edges, cap):
        G[u][v]["capacity"] = c
    exact = nx.maximum_flow_value(G, 0, 13)
    approx = mwu_max_flow(14, edges, cap, 0, 13)
    print(f"seed {seed}: exact max flow {exact:3}, electrical MWU {approx:7.3f}  ratio {approx / exact:.3f}")
```

The value printed is always a *valid* flow value (the averaged flow divided by its own maximum
congestion), so it can never exceed the true maximum; after 60 rounds it is within a few per cent.
Sherman ("Nearly maximum flows in nearly linear time", 2013), Kelner, Lee, Orecchia and Sidford
(2014) and Peng ("Approximate undirected maximum flows in $O(m\,\mathrm{polylog}(n))$ time",
2016) replaced electrical flows by $\ell_\infty$-oblivious routings and pushed approximate
*undirected* max flow to near-linear time.

## Exact flows: interior points, min-ratio cycles and dynamic trees

Directed, exact max flow needed a different route: **interior point methods** (IPMs) for linear
programming, where each step solves a Laplacian-like system. Mądry ("Navigating central path with
electrical flows: from flows to matchings, and back", 2013) reached $\tilde O(m^{10/7})$ for unit
capacities; Lee and Sidford ("Path finding methods for linear programming", 2014) reached
$\tilde O(m\sqrt n)$. The almost-linear algorithm changed two things at once.

| Year | Running time for max flow (integer capacities up to $U$) | Main idea | Status |
|---|---|---|---|
| 1956 | $O(mF)$ | augmenting paths | proved |
| 1998 | $\tilde O(m\min(m^{1/2}, n^{2/3})\log U)$ (Goldberg–Rao) | blocking flows with length functions | proved |
| 2014 | $\tilde O(m\sqrt n\log U)$ (Lee–Sidford) | weighted-barrier IPM with Laplacian solves | proved |
| 2022 | $m^{1+o(1)}\log U$ (Chen, Kyng, Liu, Peng, Probst Gutenberg, Sachdeva) | $\ell_1$-IPM + dynamic min-ratio cycles | proved |
| 2023 | $m^{1+o(1)}\log U$, deterministic (van den Brand and co-authors) | derandomised data structures | proved |
| ? | $O(m\,\mathrm{polylog}(n)\log U)$ | ? | open |

:::proof Key idea of the almost-linear algorithm (a sketch, not a proof)
Write min-cost flow as minimising $c^\top f$ over flows $f$ routing $b$ with $\ell \le f \le u$.
Track the **potential**
$$\Phi(f) = C m \log\bigl(c^\top f - F^\star\bigr) + \sum_e \Bigl[(u_e - f_e)^{-\alpha} + (f_e -
\ell_e)^{-\alpha}\Bigr],$$
where $F^\star$ is the optimal cost, $C$ a large constant and $\alpha = \Theta(1/\log(mU))$ small.
The first term rewards progress; the barrier terms keep $f$ strictly inside the capacities.
Every update adds a **circulation** $\Delta$ (so $f$ keeps routing $b$). With gradient $g =
\nabla\Phi(f)$ and edge lengths $\lambda_e$ from the barrier's second derivative, the best update
direction solves the **min-ratio cycle** problem
$$\min_{\Delta:\, B^\top\Delta = 0} \frac{g^\top\Delta}{\sum_e \lambda_e|\Delta_e|}.$$
The analysis shows that one augmentation along an approximately optimal cycle (within an
$m^{o(1)}$ factor) decreases $\Phi$ by $m^{-o(1)}$. Since $\Phi$ starts at $\tilde O(m)$ and an
exact solution can be rounded off once $\Phi \le -\tilde O(m)$, there are $m^{1+o(1)}$ iterations.
The second idea is that consecutive min-ratio cycle problems change only a little, so a
**dynamic data structure** built from low-stretch spanning trees and recursive graph
sparsification answers each one in $m^{o(1)}$ amortised time. Total: $m^{1+o(1)}$. The full proof
is over a hundred pages. $\blacksquare$
:::

Why spanning trees? In a tree, every off-tree edge $e$ closes a unique **fundamental cycle**, so
searching for a good cycle is searching over $m$ candidates rather than an exponential family. The
price is distortion: an edge $(u, v)$ is replaced by the tree path from $u$ to $v$, whose length
over the edge's length is its **stretch**. A **low-stretch spanning tree** has small total
stretch: $O(m\log n\log\log n)$ is achievable (Abraham and Neiman, "Using petal-decompositions to
build a low stretch spanning tree", 2012, building on Alon, Karp, Peleg and West, 1995, and Elkin,
Emek, Spielman and Teng, 2005), while an unlucky tree can have total stretch $\Theta(mn)$.

```python run
import networkx as nx, random
from collections import deque

def wilson(G, rng):
    """A uniformly random spanning tree by loop-erased random walks."""
    nodes = list(G); root = nodes[0]; in_tree = {root}; nxt = {}
    for u in nodes:
        v = u
        while v not in in_tree:
            nxt[v] = rng.choice(list(G[v])); v = nxt[v]
        v = u
        while v not in in_tree:
            in_tree.add(v); v = nxt[v]
    return nx.Graph((u, nxt[u]) for u in nodes if u != root)

def average_stretch(G, T):
    root = next(iter(T)); par, dep = {root: None}, {root: 0}; q = deque([root])
    while q:
        u = q.popleft()
        for v in T[u]:
            if v not in par:
                par[v], dep[v] = u, dep[u] + 1; q.append(v)
    total = 0
    for u, v in G.edges():
        a, b = u, v
        while a != b:                       # walk up to the lowest common ancestor
            if dep[a] < dep[b]:
                a, b = b, a
            a = par[a]; total += 1
    return total / G.number_of_edges()

rng = random.Random(0)
print(" side   BFS tree   random tree")
for k in [8, 16, 32, 64]:
    G = nx.grid_2d_graph(k, k)
    print(f"{k:5} {average_stretch(G, nx.bfs_tree(G, (0, 0)).to_undirected()):10.2f}"
          f" {average_stretch(G, wilson(G, rng)):13.2f}")
```

On a $k \times k$ grid the BFS tree's average stretch grows linearly in $k$ (edges near the
far side close huge cycles), and a uniformly random tree does better but still grows polynomially.
A low-stretch tree keeps the average at $O(\log n\log\log n)$; building one is exercise-worthy
research engineering (see the project guide).

## Negative weights and shortest paths

Dijkstra's algorithm needs non-negative weights; Bellman–Ford handles negative ones in $O(mn)$.
The classical bridge is a **price function** (or potential) $\varphi: V \to \mathbb{Z}$ with
**reduced weights** $w_\varphi(u, v) = w(u, v) + \varphi(u) - \varphi(v) \ge 0$ for every edge.

:::theorem Reweighting preserves shortest paths (Johnson, 1977)
For any $\varphi$ and any $s$–$t$ path $P$, $w_\varphi(P) = w(P) + \varphi(s) - \varphi(t)$.
Hence shortest paths under $w$ and $w_\varphi$ coincide. If $G$ has no negative cycle,
$\varphi(v) = \mathrm{dist}(x, v)$ from a new vertex $x$ joined to every vertex by a 0-weight edge
makes all reduced weights non-negative.
:::

:::proof
The sum telescopes: each interior vertex appears once with $+\varphi$ and once with $-\varphi$.
Since the correction depends only on the endpoints, path comparisons are unchanged. For the second
claim, the triangle inequality for shortest distances gives $\mathrm{dist}(x, v) \le
\mathrm{dist}(x, u) + w(u, v)$, which rearranges to $w_\varphi(u, v) \ge 0$. $\blacksquare$
:::

So negative-weight shortest paths reduce to *finding a good price function*. Bernstein, Nanongkai
and Wulff-Nilsen ("Negative-weight single-source shortest paths in near-linear time", 2022) found
one in $O(m\log^8 n\log W)$ randomised time for integer weights $\ge -W$, with a purely
combinatorial algorithm: scale the weights, cut the graph with a **low-diameter decomposition**
into pieces that contain few negative edges on any shortest path, recurse, and fix up the edges
between pieces with a Dijkstra/Bellman–Ford hybrid that is fast when shortest paths contain few
negative edges. Bringmann, Cassis and Fischer ("Negative-weight single-source shortest paths in
near-linear time: now faster!", 2023) reduced the overhead to about $\log^2 n$. For *real*
weights the problem is still open; Fineman ("Single-source shortest paths with negative real
weights in $\tilde O(mn^{8/9})$ time", 2024) gave the first polynomial improvement over
Bellman–Ford.

Even non-negative shortest paths moved recently. Haeupler, Hladík, Rozhoň, Tarjan and Tětek
("Universal optimality of Dijkstra via beyond-worst-case heaps", 2024) proved that Dijkstra with a
suitable heap is **universally optimal** for ordering vertices by distance: on *every* graph it is
as fast as any algorithm can be on that graph's worst weights. And Duan, Mao, Mao, Shu and Yin
("Breaking the sorting barrier for directed single-source shortest paths", 2025) computed
distances (not the sorted order) in $O(m\log^{2/3} n)$ time in the comparison-addition model,
beating Dijkstra's $O(m + n\log n)$ on sparse directed graphs.

:::example Repairing negative edges with a price function
**Problem.** A directed graph on 5 vertices has edges $0\to1$ (4), $0\to2$ (2), $2\to1$ ($-3$),
$1\to3$ (2), $2\to3$ (5), $3\to4$ ($-1$), $4\to2$ (3). Find a price function with non-negative
reduced weights and use Dijkstra to get distances from 0.

**Plan.** Bellman–Ford from a virtual source gives $\varphi$; then run Dijkstra on $w_\varphi$ and
undo the shift $\varphi(0) - \varphi(t)$.

**Solution.**

```python run
import heapq

n = 5
E = [(0, 1, 4), (0, 2, 2), (2, 1, -3), (1, 3, 2), (2, 3, 5), (3, 4, -1), (4, 2, 3)]

phi = [0] * n                                   # virtual source: every vertex starts at 0
for _ in range(n):
    for u, v, w in E:
        phi[v] = min(phi[v], phi[u] + w)
print("price function:", phi)
red = [(u, v, w + phi[u] - phi[v]) for u, v, w in E]
print("reduced weights:", [w for _, _, w in red])
assert all(w >= 0 for _, _, w in red)

adj = {u: [] for u in range(n)}
for u, v, w in red:
    adj[u].append((v, w))
dist = [float("inf")] * n; dist[0] = 0; pq = [(0, 0)]
while pq:
    d, u = heapq.heappop(pq)
    if d > dist[u]:
        continue
    for v, w in adj[u]:
        if d + w < dist[v]:
            dist[v] = d + w; heapq.heappush(pq, (dist[v], v))
print("distances from 0:", [dist[t] - phi[0] + phi[t] for t in range(n)])
```

1. Bellman–Ford from the virtual source stabilises after at most $n$ rounds, because there is no
   negative cycle: the two cycles $2\to1\to3\to4\to2$ and $2\to3\to4\to2$ weigh $-3 + 2 - 1 +
   3 = 1$ and $5 - 1 + 3 = 7$.
2. All reduced weights are non-negative, so Dijkstra is correct on them.
3. Undo the shift: $\mathrm{dist}(0, t) = \mathrm{dist}_\varphi(0, t) - \varphi(0) + \varphi(t)$.

**Check.** By hand: $0 \to 2 \to 1$ costs $2 - 3 = -1$, so $\mathrm{dist}(0, 1) = -1$; then
$\mathrm{dist}(0, 3) = 1$ and $\mathrm{dist}(0, 4) = 0$. The printed distances are $[0, -1, 2, 1,
0]$.
:::

## Cuts, expanders and what else fell

The same toolkit, together with **expander decompositions** (partition $V$ into pieces of
conductance at least $\phi$ while cutting only $\tilde O(\phi m)$ edges; Saranurak and Wang,
"Expander decomposition and pruning: faster, stronger, and simpler", 2019), drove a wave of
results. A selection, all **proved**:

* **Global minimum cut**: Karger ("Minimum cuts in near-linear time", 2000) randomised; Li
  ("Deterministic mincut in almost-linear time", 2021) deterministic.
* **Gomory–Hu trees** (all-pairs min cut): Abboud, Li, Panigrahi and Saranurak, "All-pairs
  max-flow is no harder than single-pair max-flow: Gomory–Hu trees in almost-linear time" (2023).
* **Bipartite matching, negative-weight shortest paths, min-cost flow** all follow from min-cost
  flow in $m^{1+o(1)}$.
* **Combinatorial algorithms are catching up**: Chuzhoy and Khanna ("Maximum bipartite matching in
  $n^{2+o(1)}$ time via a combinatorial algorithm", 2024) and Bernstein, Blikstad, Saranurak and
  Tu ("Maximum flow by augmenting paths in $n^{2+o(1)}$ time", 2024) avoid continuous
  optimisation entirely, at the price of $n^2$ rather than $m$.

:::example Sizing a sparsifier
**Problem.** You need a $(1 \pm 0.1)$ spectral sparsifier of a graph with $n = 10^6$ vertices
and $m = 5 \times 10^8$ edges. Roughly how many edges does each theorem give, ignoring constants?

**Plan.** Plug into $q = n\log n/\varepsilon^2$ (Spielman–Srivastava) and $n/\varepsilon^2$
(Batson–Spielman–Srivastava).

**Solution.**

1. $\log n = \ln 10^6 \approx 13.8$ and $1/\varepsilon^2 = 100$.
2. Spielman–Srivastava: $q \approx 10^6 \times 13.8 \times 100 \approx 1.4 \times 10^9$ samples.
   That is *more* than $m$: with these constants sampling saves nothing.
3. Batson–Spielman–Srivastava: $n/\varepsilon^2 = 10^8$ edges, a factor 5 saving.

**Check.** Sparsification pays off only when $m \gg n\log n/\varepsilon^2$, and the hidden
constants matter. This is a typical gap between "nearly linear" in theory and in practice, and
it is one reason almost-linear flow algorithms are not yet used in practice.
:::

## Open problems and leads

| Question | Status | A concrete lead |
|---|---|---|
| Max flow in $O(m\,\mathrm{polylog}\,n)$ | open | The $m^{o(1)}$ comes from the depth of the recursive dynamic data structure; read the 2022 paper's overview and ask which layer could be made polylogarithmic for *unit* capacities first. |
| A practical almost-linear max-flow implementation | open | Implement the $\ell_1$ min-ratio-cycle step with a *static* low-stretch tree on DIMACS-style instances and measure how many IPM iterations are really needed (project guide). |
| Combinatorial max flow in $m^{1+o(1)}$ | open (best combinatorial: $n^{2+o(1)}$) | Study the 2024 augmenting-path algorithm's use of expander hierarchies and try sparse graphs with special structure (planar, bounded degree). |
| Negative real weights in near-linear time | open (best $\tilde O(mn^{8/9})$, later improved) | Fineman's 2024 paper uses "negative sandwiches" and betweenness reduction; try to improve one parameter of its analysis. |
| Directed SSSP in $O(m)$ comparison-addition time | open | Understand where the $\log^{2/3} n$ in the 2025 algorithm comes from (a recursive frontier-reduction step) and test the recursion's behaviour experimentally. |
| Low-depth parallel max flow with almost-linear work | open | The IPM needs $m^{1+o(1)}$ sequential steps; parallel Laplacian solvers exist, so the bottleneck is the iteration count. |

:::warning Common mistakes
1. **Confusing "nearly linear" with "linear".** $\tilde O(m)$ hides polylogs; $m^{1+o(1)}$ hides
   factors like $2^{\sqrt{\log m}}$, which exceed $\log^{10} m$ for every input size you will ever
   meet. Say which one you mean.
2. **Using `pinv` on ill-conditioned Laplacians.** With wildly varying conductances the
   pseudoinverse's cut-off silently drops small singular values and the "flow" no longer routes
   the demand. Ground a vertex and solve, and always check $B^\top f = b$.
3. **Forgetting that energy is quadratic.** Electrical flows minimise $\sum r_e f_e^2$, not
   congestion; a single electrical flow can be far from a maximum flow. Multiplicative weights or
   an IPM is needed on top.
4. **Sampling uniformly.** Uniform edge sampling destroys bridges and sparse cuts; sampling must
   be proportional to leverage $w_eR_e$ (or an upper bound on it).
5. **Reweighting with an invalid price function.** Dijkstra on reduced weights is correct only if
   *every* reduced weight is non-negative; check it, and remember to undo the shift at the end.
6. **Calling a sketch a proof.** The almost-linear max-flow algorithm is proved, but the paragraph
   above is a sketch of its main ideas; do not cite it as if it contained the analysis.
:::

:::quiz Quick check
- q: "A connected graph has 10 vertices and 30 edges, all of weight 1. What is the sum of the effective resistances of its edges?"
  options: ["9", "10", "30", "It depends on the graph"]
  answer: A
  solution: |
    1. Foster's theorem: $\sum_e w_e R_e = n - 1$ for any connected graph.
    2. With all weights 1 and $n = 10$, the sum is **9**: **A**.
    3. B uses $n$ instead of $n - 1$; C is the number of edges; D is wrong because the theorem holds for every connected graph.
- q: "In the CKMST width argument, why is every electrical-flow congestion at most about $\\sqrt{m/\\varepsilon}$?"
  options: ["Because the energy is at most $(1+\\varepsilon)W$ and each resistance is at least $\\varepsilon W/(m u_e^2)$", "Because electrical flows never exceed capacities", "Because Laplacian solvers are accurate", "Because the graph is undirected"]
  answer: A
  solution: |
    1. If a congestion-1 flow exists, its energy is at most $(1+\varepsilon)W$, and the electrical flow's energy is no larger (Thomson).
    2. A single edge contributes $r_e f_e^2 \ge \frac{\varepsilon W}{m}(f_e/u_e)^2$ to that energy.
    3. So $(f_e/u_e)^2 \le (1+\varepsilon)m/\varepsilon$: **A**.
    4. B is false (that is the whole problem); C and D are true facts that do not give the bound.
- q: "Which statements are proved? Select all that apply."
  type: multi
  options: ["Maximum flow with polynomially bounded integer capacities is solvable in $m^{1+o(1)}$ time", "Maximum flow is solvable in $O(m \\log^2 n)$ time", "Negative-weight SSSP with integer weights is solvable in near-linear time", "Every graph has a spanning tree of total stretch $O(m \\log n \\log\\log n)$"]
  answer: [A, C, D]
  solution: |
    1. A: Chen, Kyng, Liu, Peng, Probst Gutenberg and Sachdeva (2022).
    2. B: open; removing the $m^{o(1)}$ factor is a leading open problem.
    3. C: Bernstein, Nanongkai and Wulff-Nilsen (2022), improved by Bringmann, Cassis and Fischer (2023).
    4. D: Abraham and Neiman (2012).
    5. So **A, C and D**.
- q: "A price function gives reduced weight $w_\\varphi(u,v) = w(u,v) + \\varphi(u) - \\varphi(v)$. A path from $s$ to $t$ has reduced length 7, $\\varphi(s) = 2$ and $\\varphi(t) = -3$. What is its original length?"
  options: ["2", "12", "7", "8"]
  answer: A
  solution: |
    1. $w_\varphi(P) = w(P) + \varphi(s) - \varphi(t)$, so $w(P) = w_\varphi(P) - \varphi(s) + \varphi(t)$.
    2. $w(P) = 7 - 2 + (-3) = 2$: **A**.
    3. B adds the correction with the wrong sign; C forgets it; D uses only one endpoint.
:::

## Exercises

:::exercise [easy] Build a Laplacian
Write `laplacian(n, edges)` where `edges` is a list of `(u, v, w)` with $u \ne v$, returning a
NumPy array. Parallel edges add up.

```python starter
import numpy as np

def laplacian(n, edges):
    # your code here
    pass
```

```python tests
import numpy as np, random
L = laplacian(3, [(0, 1, 2.0), (1, 2, 1.0), (0, 1, 1.0)])
assert np.allclose(L, [[3, -3, 0], [-3, 4, -1], [0, -1, 1]]), L
r = random.Random(0)
for _ in range(30):
    n = r.randint(2, 8)
    E = [(u, v, r.uniform(0.1, 5)) for u in range(n) for v in range(u + 1, n) if r.random() < 0.5]
    L = laplacian(n, E)
    assert np.allclose(L, L.T) and np.allclose(L.sum(axis=1), 0)
    x = np.array([r.gauss(0, 1) for _ in range(n)])
    assert np.isclose(x @ L @ x, sum(w * (x[u] - x[v]) ** 2 for u, v, w in E))
```

:::solution
```python
import numpy as np

def laplacian(n, edges):
    L = np.zeros((n, n))
    for u, v, w in edges:
        L[u, u] += w
        L[v, v] += w
        L[u, v] -= w
        L[v, u] -= w
    return L
```
Each edge contributes $w\,(e_u - e_v)(e_u - e_v)^\top$, which has $+w$ on the two diagonal
entries and $-w$ on the two off-diagonal ones. Summing these rank-one pieces gives $L = B^\top W
B$, and the quadratic-form identity in the tests is exactly that sum.
:::
:::

:::exercise [easy] Johnson's reweighting
Write `price_function(n, edges)` for a directed graph given as `(u, v, w)` triples with no
negative cycle. Return a list `phi` of length `n` such that every reduced weight
`w + phi[u] - phi[v]` is non-negative. Use Bellman–Ford from a virtual source.

```python starter
def price_function(n, edges):
    # your code here
    pass
```

```python tests
import random
r = random.Random(1)
for _ in range(100):
    n = r.randint(1, 8)
    order = list(range(n)); r.shuffle(order)
    rank = {v: i for i, v in enumerate(order)}
    E = []
    for _ in range(r.randint(0, 20)):
        u, v = r.randrange(n), r.randrange(n)
        if u == v:
            continue
        # edges going "forward" may be negative; backward edges get a large positive weight
        w = r.randint(-5, 5) if rank[u] < rank[v] else r.randint(5 * n, 6 * n)
        E.append((u, v, w))
    phi = price_function(n, E)
    assert len(phi) == n
    assert all(w + phi[u] - phi[v] >= 0 for u, v, w in E), (E, phi)
```

:::solution
```python
def price_function(n, edges):
    phi = [0] * n
    for _ in range(n):
        changed = False
        for u, v, w in edges:
            if phi[u] + w < phi[v]:
                phi[v] = phi[u] + w
                changed = True
        if not changed:
            break
    return phi
```
Starting every vertex at 0 is the same as adding a virtual source joined to all vertices by
0-weight edges. After convergence $\varphi(v) \le \varphi(u) + w(u, v)$ for every edge, which is
exactly $w_\varphi(u, v) \ge 0$. Without negative cycles, $n$ rounds suffice because shortest
paths from the virtual source have at most $n$ edges. (The test generator makes every cycle use
a backward edge of weight at least $5n$, so no cycle is negative.)
:::
:::

:::exercise [medium] Effective resistances and Foster's theorem
Write `effective_resistances(n, edges)` returning a list with $R_e$ for each `(u, v, w)` in
`edges`, using the pseudoinverse of the Laplacian.

```python starter
import numpy as np

def effective_resistances(n, edges):
    # your code here
    pass
```

```python tests
import numpy as np, random
R = effective_resistances(2, [(0, 1, 1.0), (0, 1, 1.0)])
assert np.allclose(R, [0.5, 0.5]), "two unit resistors in parallel give 1/2"
R = effective_resistances(3, [(0, 1, 1.0), (1, 2, 1.0), (0, 2, 1.0)])
assert np.allclose(R, [2 / 3] * 3), "triangle: 1 in parallel with 2"
r = random.Random(2)
for _ in range(20):
    n = r.randint(2, 10)
    E = [(i, i + 1, r.uniform(0.5, 3)) for i in range(n - 1)]     # a path keeps it connected
    E += [(u, v, r.uniform(0.5, 3)) for u in range(n) for v in range(u + 2, n) if r.random() < 0.3]
    R = effective_resistances(n, E)
    assert np.isclose(sum(w * x for (_, _, w), x in zip(E, R)), n - 1), "Foster's theorem"
```

:::solution
```python
import numpy as np

def effective_resistances(n, edges):
    L = np.zeros((n, n))
    for u, v, w in edges:
        L[u, u] += w; L[v, v] += w; L[u, v] -= w; L[v, u] -= w
    Lp = np.linalg.pinv(L)
    return [Lp[u, u] + Lp[v, v] - 2 * Lp[u, v] for u, v, w in edges]
```
$R(u, v) = (e_u - e_v)^\top L^+ (e_u - e_v) = L^+_{uu} + L^+_{vv} - 2L^+_{uv}$. Here the
pseudoinverse is safe because the weights are moderate; for large graphs you would solve one
Laplacian system per query, or estimate all resistances at once with the Johnson–Lindenstrauss
trick that Spielman and Srivastava use (project the rows of $W^{1/2}B L^+$ onto $O(\log n)$ random
directions).
:::
:::

:::exercise [medium] Total stretch of a spanning tree
Write `total_stretch(edges, tree)` for an unweighted connected graph: `edges` and `tree` are
lists of pairs, `tree` a spanning tree using some of the edges. Return the sum over all graph
edges $(u, v)$ of the number of tree edges on the tree path from $u$ to $v$.

```python starter
def total_stretch(edges, tree):
    # your code here
    pass
```

```python tests
cycle = [(i, (i + 1) % 6) for i in range(6)]
path = cycle[:-1]
assert total_stretch(cycle, path) == 5 + 5, "five tree edges of stretch 1, one edge of stretch 5"
star = [(0, i) for i in range(1, 5)]
K5 = [(i, j) for i in range(5) for j in range(i + 1, 5)]
assert total_stretch(K5, star) == 4 * 1 + 6 * 2
import random, networkx as nx
r = random.Random(3)
for _ in range(10):
    G = nx.connected_watts_strogatz_graph(12, 4, 0.3, seed=r.randint(0, 99))
    T = list(nx.minimum_spanning_tree(G).edges())
    want = sum(nx.shortest_path_length(nx.Graph(T), u, v) for u, v in G.edges())
    assert total_stretch(list(G.edges()), T) == want
```

:::hint
Root the tree, compute each vertex's parent and depth by BFS, and for each graph edge walk the
deeper endpoint upwards until the two meet, counting steps.
:::

:::solution
```python
from collections import deque, defaultdict

def total_stretch(edges, tree):
    adj = defaultdict(list)
    for u, v in tree:
        adj[u].append(v); adj[v].append(u)
    root = tree[0][0] if tree else edges[0][0]
    par, dep = {root: None}, {root: 0}
    q = deque([root])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in par:
                par[v], dep[v] = u, dep[u] + 1
                q.append(v)
    total = 0
    for u, v in edges:
        a, b = u, v
        while a != b:
            if dep[a] < dep[b]:
                a, b = b, a
            a = par[a]
            total += 1
    return total
```
The tree path between $u$ and $v$ goes up to their lowest common ancestor and down again;
always stepping from the deeper endpoint walks exactly that path. Each query costs $O(\text{depth})$,
fine for experiments; a binary-lifting LCA structure would make it $O(\log n)$. Tree edges have
stretch 1, which is why the cycle example gives $5 + 5$.
:::
:::

:::exercise [hard] A spectral sparsifier
Write `sparsify(n, edges, q, rng)` implementing Spielman–Srivastava sampling: draw `q` edge
indices with replacement with probabilities proportional to $w_eR_e$ (use `rng.choices`), give
each draw weight $w_e/(q\,p_e)$, and merge repeated draws. Return a list of `(u, v, w)` triples
with distinct `(u, v)`.

```python starter
import numpy as np

def sparsify(n, edges, q, rng):
    # your code here
    pass
```

```python tests
import numpy as np, random
def lap(n, E):
    L = np.zeros((n, n))
    for u, v, w in E:
        L[u, u] += w; L[v, v] += w; L[u, v] -= w; L[v, u] -= w
    return L
r = random.Random(5)
n = 36
E = [(i, j, r.randint(1, 3)) for i in range(n) for j in range(i + 1, n) if r.random() < 0.85]
H = sparsify(n, E, 450, random.Random(6))
assert len({(u, v) for u, v, _ in H}) == len(H), "merge repeated edges"
assert len(H) < 0.7 * len(E), f"kept {len(H)} of {len(E)} edges"
LG, LH = lap(n, E), lap(n, H)
assert np.isclose(np.trace(LH) / np.trace(LG), 1, atol=0.25)
g = np.random.default_rng(0)
for _ in range(100):
    x = g.standard_normal(n)
    ratio = (x @ LH @ x) / (x @ LG @ x)
    assert 0.6 < ratio < 1.4, ratio
x = np.zeros(n); x[0] = 1.0                       # a single-vertex cut
assert 0.4 < (x @ LH @ x) / (x @ LG @ x) < 1.6
```

:::hint
Compute $L^+$ once, then $R_e = L^+_{uu} + L^+_{vv} - 2L^+_{uv}$ and $p_e = w_eR_e/\sum_f
w_fR_f$. Accumulate weights in a dictionary keyed by `(u, v)`.
:::

:::solution
```python
import numpy as np

def sparsify(n, edges, q, rng):
    L = np.zeros((n, n))
    for u, v, w in edges:
        L[u, u] += w; L[v, v] += w; L[u, v] -= w; L[v, u] -= w
    Lp = np.linalg.pinv(L)
    lev = [w * (Lp[u, u] + Lp[v, v] - 2 * Lp[u, v]) for u, v, w in edges]
    total = sum(lev)
    p = [x / total for x in lev]
    H = {}
    for e in rng.choices(range(len(edges)), weights=p, k=q):
        u, v, w = edges[e]
        H[(u, v)] = H.get((u, v), 0.0) + w / (q * p[e])
    return [(u, v, w) for (u, v), w in H.items()]
```
Each draw contributes $\frac{w_e}{q p_e} b_e b_e^\top$, whose expectation over one draw is
$\frac1q\sum_e w_e b_e b_e^\top = \frac1q L_G$; summing $q$ draws gives $\mathbb{E}[L_H] = L_G$.
Leverage-proportional probabilities make every draw equally "heavy" in the $L_G^{+/2}$ norm
(exactly $(n-1)/q$), which is the condition the matrix Chernoff bound needs. The single-vertex
cut test checks a direction that uniform sampling at this rate would also get roughly right;
try a graph with a bridge to see uniform sampling fail.
:::
:::

:::exercise [hard] Approximate max flow by multiplicative weights
Write `electrical_max_flow(n, edges, cap, s, t, rounds)` for an undirected connected graph.
Run `rounds` rounds of: resistances $r_e = (w_e + 0.1\,\bar w)/u_e^2$ ($\bar w$ the mean
weight), the unit electrical $s$–$t$ flow $f$ for these resistances (ground $t$ and use
`np.linalg.solve`), congestion $c_e = |f_e|/u_e$, then $w_e \leftarrow w_e\exp(0.5\,c_e/\max c)$
and renormalise to mean 1. Return `(value, flow)`: the average flow scaled by
$1/\max_e(|\bar f_e|/u_e)$, and its value.

```python starter
import numpy as np

def electrical_max_flow(n, edges, cap, s, t, rounds=60):
    # your code here
    pass
```

```python tests
import numpy as np, networkx as nx, random
r = random.Random(7)
checked = 0
for seed in range(12):
    G = nx.gnm_random_graph(10, 24, seed=seed)
    if not nx.is_connected(G):
        continue
    E = list(G.edges()); cap = [r.randint(1, 5) for _ in E]
    for (u, v), c in zip(E, cap):
        G[u][v]["capacity"] = c
    exact = nx.maximum_flow_value(G, 0, 9)
    val, f = electrical_max_flow(10, E, cap, 0, 9, rounds=60)
    f = np.asarray(f)
    assert np.all(np.abs(f) <= np.array(cap) + 1e-7), "capacities violated"
    net = np.zeros(10)
    for (u, v), x in zip(E, f):
        net[u] += x; net[v] -= x
    want = np.zeros(10); want[0], want[9] = val, -val
    assert np.allclose(net, want, atol=1e-6), "flow conservation violated"
    assert val <= exact + 1e-6 and val >= 0.85 * exact, (val, exact)
    checked += 1
assert checked >= 5
```

:::hint
Build the Laplacian with conductances $1/r_e$, solve on all vertices except $t$, and compute
$f_e = (\varphi_u - \varphi_v)/r_e$. Accumulate $f$ into a running sum; scale only the final
average.
:::

:::solution
```python
import numpy as np

def electrical_max_flow(n, edges, cap, s, t, rounds=60):
    cap = np.asarray(cap, float)
    m = len(edges)
    w, total = np.ones(m), np.zeros(m)
    keep = [i for i in range(n) if i != t]
    b = np.zeros(n); b[s], b[t] = 1.0, -1.0
    for _ in range(rounds):
        cond = cap ** 2 / (w + 0.1 * w.mean())
        L = np.zeros((n, n))
        for (u, v), c in zip(edges, cond):
            L[u, u] += c; L[v, v] += c; L[u, v] -= c; L[v, u] -= c
        phi = np.zeros(n)
        phi[keep] = np.linalg.solve(L[np.ix_(keep, keep)], b[keep])
        f = np.array([c * (phi[u] - phi[v]) for (u, v), c in zip(edges, cond)])
        cong = np.abs(f) / cap
        total += f
        w = w * np.exp(0.5 * cong / cong.max())
        w = w / w.mean()
    avg = total / rounds
    scale = 1.0 / np.max(np.abs(avg) / cap)
    return scale, avg * scale
```
Every electrical flow routes one unit, so their average does too, and conservation is linear,
so scaling by any constant keeps it. Dividing by the average's maximum congestion makes it
feasible, which is why the value can never exceed the true maximum flow. The multiplicative
weights analysis (with the width bound from the lesson) shows that the average's maximum
congestion approaches the optimum $1/F^\star$, so the value approaches $F^\star$. The
$0.1\bar w$ term is the $\varepsilon W/m$ floor of the CKMST resistances: without it, weights of
uncongested edges shrink towards 0 and the linear system becomes singular.
:::
:::

:::summary
- The Laplacian paradigm solves graph problems through linear algebra: $L = B^\top WB$, electrical flows $f = WB\varphi$ with $L\varphi = b$, and Laplacian solvers that run in $\tilde O(m)$ time (Spielman–Teng, 2004).
- Thomson's principle (electrical flows minimise energy) and Foster's theorem ($\sum_e w_eR_e = n-1$) are the two identities behind most arguments; leverage sampling gives spectral sparsifiers with $O(n\log n/\varepsilon^2)$ edges, and $O(n/\varepsilon^2)$ is possible.
- Multiplicative weights over electrical flows approximates undirected max flow; the width bound $O(\sqrt{m/\varepsilon})$ comes from comparing energies.
- Exact max flow and min-cost flow are solvable in $m^{1+o(1)}$ time (2022) by an $\ell_1$ interior point method whose steps are approximate min-ratio cycles, maintained dynamically with low-stretch trees; a deterministic version followed in 2023.
- Price functions reduce negative-weight shortest paths to finding a good potential; that is now near-linear for integer weights (2022, 2023), while real weights and $O(m)$ directed SSSP remain open.
- Open frontiers: removing the $m^{o(1)}$, practical and parallel implementations, fully combinatorial almost-linear flow, and real-weight shortest paths.
:::
