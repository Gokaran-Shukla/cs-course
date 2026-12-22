---
title: "Spectral graph theory"
minutes: 120
objectives:
  - "Build the adjacency, Laplacian and normalised Laplacian matrices and prove the Laplacian quadratic form identity"
  - "Read connectivity from the spectrum and compute the spectra of standard graphs"
  - "Use the Courant-Fischer theorem to characterise eigenvalues as optimisation problems"
  - "State and prove the easy half of Cheeger's inequality and use sweep cuts for spectral clustering"
  - "Explain expanders through the adjacency spectrum and the expander mixing lemma"
---

A social network of two hundred people secretly consists of two communities: friendships are
common inside each and rare between them. You are given only the list of friendships. Trying every
way to split the people in two means $2^{199}$ partitions. Yet one call to an eigenvalue routine,
followed by sorting a vector, finds the communities almost perfectly. And the same eigenvalue
answers a question that seems to need exponential search too: is this network a good **expander**,
with no bottleneck anywhere? **Spectral graph theory** studies graphs through the eigenvalues and
eigenvectors of matrices attached to them. It is the source of spectral clustering, of PageRank's
convergence analysis, of expander-based error-correcting codes and derandomisation, and of the
fastest known solvers for graph Laplacian systems.

## The Laplacian and its quadratic form

Let $G = (V, E)$ be an undirected graph on $n$ vertices, optionally with edge weights
$w_{uv} > 0$ (take $w_{uv} = 1$ for an unweighted graph). The **adjacency matrix** $A$ has
$A_{uv} = w_{uv}$ if $uv \in E$ and 0 otherwise. The **degree** of $v$ is $d(v) = \sum_u A_{uv}$, and
$D$ is the diagonal matrix of degrees.

:::definition Graph Laplacian
The **Laplacian** of $G$ is $L = D - A$. For an unweighted graph, $L_{vv} = d(v)$, $L_{uv} = -1$ for
an edge $uv$, and all other entries are 0.
:::

The name comes from the discrete analogue of $-\nabla^2$: $(Lx)_v = \sum_{u \sim v} w_{uv}(x_v - x_u)$
compares the value at $v$ with its neighbours. Everything in this lesson follows from one identity.

:::theorem The Laplacian quadratic form
For every $x \in \mathbb{R}^V$,
$$x^\top L x = \sum_{uv \in E} w_{uv}\,(x_u - x_v)^2.$$
Consequently $L$ is symmetric positive semidefinite, and $L\mathbf{1} = 0$.
:::

:::proof
Write $L = \sum_{uv \in E} w_{uv} L_{uv}$, where $L_{uv}$ is the Laplacian of the single edge $uv$: it
has $1$ at positions $(u,u)$ and $(v,v)$ and $-1$ at $(u,v)$ and $(v,u)$. Then
$x^\top L_{uv} x = x_u^2 + x_v^2 - 2x_ux_v = (x_u - x_v)^2$. Summing gives the identity, which is a sum
of non-negative terms; and a constant vector makes every term vanish.
:::

By the **spectral theorem**, a real symmetric matrix has real eigenvalues and an orthonormal basis of
eigenvectors. For $L$ we order them $0 = \lambda_1 \le \lambda_2 \le \dots \le \lambda_n$, with
eigenvectors $v_1 = \mathbf 1/\sqrt n, v_2, \dots, v_n$.

:::theorem Connectivity in the spectrum
The multiplicity of the eigenvalue 0 of $L$ equals the number of connected components of $G$. In
particular $\lambda_2 > 0$ if and only if $G$ is connected.
:::

:::proof
$Lx = 0$ implies $x^\top L x = 0$, so every term $w_{uv}(x_u - x_v)^2$ vanishes: $x$ is constant along
every edge, hence on every component. Conversely, every vector constant on each component satisfies
$Lx = 0$, because $(Lx)_v = \sum_{u\sim v} w_{uv}(x_v - x_u) = 0$. So the null space of $L$ is spanned
by the indicator vectors of the components, which are linearly independent; its dimension is the
number of components.
:::

```python run
import numpy as np

def laplacian(n, edges):
    L = np.zeros((n, n))
    for u, v in edges:
        L[u, u] += 1; L[v, v] += 1
        L[u, v] -= 1; L[v, u] -= 1
    return L

# Two components: a triangle {0,1,2} and a path 3-4-5
edges = [(0, 1), (1, 2), (0, 2), (3, 4), (4, 5)]
L = laplacian(6, edges)
x = np.random.default_rng(0).normal(size=6)
print("x^T L x            =", round(x @ L @ x, 10))
print("sum (x_u - x_v)^2  =", round(sum((x[u] - x[v]) ** 2 for u, v in edges), 10))
print("eigenvalues:", np.round(np.linalg.eigvalsh(L), 6))
print("zero eigenvalues (components):", int(np.sum(np.abs(np.linalg.eigvalsh(L)) < 1e-9)))
```

## Eigenvalues as optimisation problems

The quadratic form turns eigenvalues into optimisation problems, and optimisation problems into
statements about graphs. The **Rayleigh quotient** of a symmetric $M$ at $x \ne 0$ is
$R_M(x) = x^\top M x / x^\top x$.

:::theorem Courant-Fischer
Let $M$ be real symmetric with eigenvalues $\lambda_1 \le \dots \le \lambda_n$. Then
$$\lambda_k = \min_{\substack{S \subseteq \mathbb{R}^n \\ \dim S = k}}\; \max_{x \in S \setminus\{0\}} R_M(x).$$
In particular $\lambda_1 = \min_x R_M(x)$, $\lambda_n = \max_x R_M(x)$, and if $v_1$ is an eigenvector
for $\lambda_1$, then $\lambda_2 = \min\{R_M(x) : x \perp v_1,\ x \neq 0\}$.
:::

:::proof
We prove the last statement, which is the one we use; the general case is the same argument with
$k-1$ orthogonality constraints. Expand $x = \sum_i c_i v_i$ in the orthonormal eigenbasis. Then
$x^\top M x = \sum_i \lambda_i c_i^2$ and $x^\top x = \sum_i c_i^2$. If $x \perp v_1$ then $c_1 = 0$, so
$R_M(x) = \sum_{i \ge 2}\lambda_i c_i^2 / \sum_{i\ge2} c_i^2 \ge \lambda_2$, a weighted average of
$\lambda_2, \dots, \lambda_n$. Equality holds at $x = v_2$.
:::

For the Laplacian this reads
$$\lambda_2(L) = \min_{x \perp \mathbf 1,\ x \ne 0} \frac{\sum_{uv\in E}(x_u - x_v)^2}{\sum_v x_v^2}.$$
Miroslav Fiedler (1973) called $\lambda_2$ the **algebraic connectivity**, and its eigenvector is the
**Fiedler vector**. A small $\lambda_2$ means some non-constant $x$ varies little along edges: the graph
has two parts with few edges between them. Two more consequences: any test vector $x \perp \mathbf 1$
gives an **upper bound** $\lambda_2 \le R_L(x)$, and $\lambda_n \le 2\,d_{\max}$, because
$(x_u - x_v)^2 \le 2x_u^2 + 2x_v^2$.

The spectra of standard graphs are worth knowing by heart:

| Graph | Laplacian eigenvalues | $\lambda_2$ |
|---|---|---|
| Complete graph $K_n$ | $0$ once, $n$ with multiplicity $n-1$ | $n$ |
| Cycle $C_n$ | $2 - 2\cos(2\pi k/n)$, $k = 0, \dots, n-1$ | $\approx 4\pi^2/n^2$ |
| Path $P_n$ | $2 - 2\cos(\pi k/n)$, $k = 0, \dots, n-1$ | $\approx \pi^2/n^2$ |
| Hypercube $Q_d$ ($n = 2^d$) | $2j$ with multiplicity $\binom dj$ | $2$ |
| Star $K_{1,n-1}$ | $0$, $1$ (multiplicity $n-2$), $n$ | $1$ |

For the cycle, the eigenvectors are the discrete Fourier modes $x_v = \cos(2\pi kv/n)$ and
$\sin(2\pi kv/n)$: plug in and use $\cos(a+b) + \cos(a-b) = 2\cos a\cos b$. The path and cycle have
$\lambda_2 = \Theta(1/n^2)$: long, thin graphs are poorly connected. The hypercube's $\lambda_2$ does not
shrink with $n$.

```python run
import numpy as np
import networkx as nx

def spectrum(G):
    return np.sort(np.linalg.eigvalsh(nx.laplacian_matrix(G).toarray().astype(float)))

n = 12
cyc = spectrum(nx.cycle_graph(n))
print("cycle  numeric :", np.round(cyc, 4))
print("cycle  formula :", np.round(np.sort(2 - 2 * np.cos(2 * np.pi * np.arange(n) / n)), 4))
cube = spectrum(nx.hypercube_graph(4))
vals, counts = np.unique(np.round(cube, 6), return_counts=True)
print("Q_4 eigenvalues and multiplicities:", {float(a): int(c) for a, c in zip(vals, counts)})
print("K_6:", np.round(spectrum(nx.complete_graph(6)), 6))
```

## Conductance and Cheeger's inequality

Spectral quantities bound combinatorial ones. To make that precise, measure bottlenecks in a way that
respects degrees. For $S \subseteq V$ write $e(S, \bar S)$ for the total weight of edges leaving $S$ and
$\operatorname{vol}(S) = \sum_{v \in S} d(v)$.

:::definition Conductance
The **conductance** of a non-empty proper subset $S$ is
$$\phi(S) = \frac{e(S, \bar S)}{\min(\operatorname{vol}(S), \operatorname{vol}(\bar S))},$$
and the conductance of $G$ is $\phi(G) = \min_{\emptyset \ne S \subsetneq V}\phi(S)$.
:::

A cut of small conductance is a **sparse cut**: few edges leave $S$ compared with the edges inside it.
Computing $\phi(G)$ exactly is NP-hard. The matching spectral object is the **normalised Laplacian**
$$\mathcal{L} = D^{-1/2} L D^{-1/2} = I - D^{-1/2} A D^{-1/2},$$
defined when every degree is positive. Its eigenvalues satisfy $0 = \nu_1 \le \nu_2 \le \dots \le \nu_n \le 2$,
with $\nu_1$'s eigenvector $D^{1/2}\mathbf 1$. Substituting $y = D^{1/2}x$ in Courant-Fischer gives
$$\nu_2 = \min_{\substack{x \neq 0 \\ \sum_v d(v)x_v = 0}} \frac{\sum_{uv\in E} w_{uv}(x_u - x_v)^2}{\sum_v d(v)\,x_v^2}.$$

:::theorem Cheeger's inequality (Cheeger, 1970, for manifolds; Alon and Milman, Dodziuk, Sinclair and Jerrum, for graphs)
For a graph with no isolated vertices,
$$\frac{\nu_2}{2} \;\le\; \phi(G) \;\le\; \sqrt{2\,\nu_2}.$$
:::

:::proof Proof of the left inequality
Fix any non-empty proper $S$ and define the test vector $x_v = 1/\operatorname{vol}(S)$ for $v \in S$ and
$x_v = -1/\operatorname{vol}(\bar S)$ for $v \notin S$. Then $\sum_v d(v)x_v = 1 - 1 = 0$, so $x$ is
admissible. Only edges leaving $S$ contribute to the numerator:
$$\sum_{uv} w_{uv}(x_u - x_v)^2 = e(S,\bar S)\Big(\tfrac1{\operatorname{vol} S} + \tfrac1{\operatorname{vol}\bar S}\Big)^2,
\qquad \sum_v d(v)x_v^2 = \tfrac1{\operatorname{vol} S} + \tfrac1{\operatorname{vol}\bar S}.$$
So $\nu_2 \le e(S,\bar S)\big(\tfrac1{\operatorname{vol} S} + \tfrac1{\operatorname{vol}\bar S}\big) \le
\frac{2\,e(S,\bar S)}{\min(\operatorname{vol}S, \operatorname{vol}\bar S)} = 2\phi(S)$. This holds for every
$S$, in particular the minimiser.
:::

The right inequality is harder and more useful, because its proof is an **algorithm**. Take the
eigenvector $y$ of $\nu_2$, set $x = D^{-1/2}y$, sort the vertices so that $x_{v_1} \le \dots \le x_{v_n}$,
and consider the $n - 1$ **sweep cuts** $S_i = \{v_1, \dots, v_i\}$. One of them has conductance at most
$\sqrt{2\nu_2}$. The proof picks a random threshold $t$ with a carefully chosen density, shows that the
expected number of cut edges is at most $\sqrt{2\nu_2}$ times the expected smaller volume (a
Cauchy-Schwarz step), and concludes by the expectation argument of lesson 2 that some threshold works.
Daniel Spielman's book *Spectral and Algebraic Graph Theory* and Fan Chung's *Spectral Graph Theory*
give full proofs.

Both sides are tight up to constants. The hypercube has $\phi = 1/d$ and $\nu_2 = 2/d$, so the left
side is an equality (an exercise). The cycle has $\phi = \Theta(1/n)$ and $\nu_2 = \Theta(1/n^2)$, so
$\phi \approx \sqrt{\nu_2}$, and the square root on the right cannot be removed.

:::example Cheeger on a dumbbell
**Problem.** Two copies of $K_6$ are joined by one edge (12 vertices, 31 edges). Compute $\nu_2$, find the
best sweep cut, find $\phi(G)$ by brute force over all $2^{11} - 1$ relevant subsets, and check both
sides of Cheeger's inequality.

**Plan.** Build $\mathcal L$ with NumPy, take the second eigenvector, sweep, and compare.

**Solution.**

1. The obvious bottleneck is the bridge: $S$ = one clique has $e(S, \bar S) = 1$ and
   $\operatorname{vol}(S) = 6 \cdot 5 + 1 = 31$, so $\phi(S) = 1/31 \approx 0.032$.
2. Compute and compare.

```python run
import itertools
import numpy as np

n = 12
edges = [(u, v) for u in range(6) for v in range(u + 1, 6)]
edges += [(u + 6, v + 6) for u, v in edges] + [(5, 6)]
A = np.zeros((n, n))
for u, v in edges:
    A[u, v] = A[v, u] = 1
d = A.sum(1)

def conductance(S):
    S = set(S)
    cut = sum(1 for u, v in edges if (u in S) != (v in S))
    vs = sum(d[v] for v in S)
    return cut / min(vs, d.sum() - vs)

Dm = np.diag(d ** -0.5)
nu, Y = np.linalg.eigh(np.eye(n) - Dm @ A @ Dm)
x = Dm @ Y[:, 1]                       # x = D^(-1/2) y for the second eigenvector
order = np.argsort(x)
sweep = min((conductance(order[:i]), i) for i in range(1, n))
best = min(conductance((0,) + S) for r in range(0, n - 1)
           for S in itertools.combinations(range(1, n), r))   # vertex 0 in S, by symmetry of phi
print(f"nu_2 = {nu[1]:.5f}")
print(f"nu_2 / 2 = {nu[1] / 2:.5f} <= phi(G) = {best:.5f} <= sqrt(2 nu_2) = {np.sqrt(2 * nu[1]):.5f}")
print(f"best sweep cut: phi = {sweep[0]:.5f}, S = {sorted(order[:sweep[1]].tolist())}")
```

**Check.** $\nu_2 \approx 0.0507$, so the bounds are $0.025 \le \phi(G) \le 0.32$, and indeed
$\phi(G) = 1/31 \approx 0.032$, close to the lower bound. The sweep cut recovers exactly one clique: the Fiedler vector is
roughly constant on each clique, with opposite signs.
:::

## Spectral clustering

The sweep is a practical clustering algorithm: compute the bottom eigenvectors, embed each vertex by
its entries, and cut. For two clusters, the sign of the Fiedler vector (or the best sweep) is enough;
for $k$ clusters, embed vertex $v$ as the row $(x_2(v), \dots, x_k(v))$ of the first $k$ eigenvectors and
run $k$-means on the rows. Variants are known as **normalised cuts** (Jianbo Shi and Jitendra Malik,
2000) and the Ng-Jordan-Weiss algorithm (2002). A **higher-order Cheeger inequality** (Lee, Oveis Gharan
and Trevisan, 2012) shows that $\nu_k$ is small exactly when the graph has $k$ disjoint sets of small
conductance, which justifies using $k$ eigenvectors.

The standard test bed is the **stochastic block model** (SBM): $n$ vertices in two hidden groups,
edges inside a group with probability $p$ and between groups with probability $q < p$, independently.

:::example Recovering two communities
**Problem.** Generate an SBM with 200 vertices, groups of 100, $p = 0.10$ and $q = 0.02$. Recover the
groups from the graph alone and measure the accuracy.

**Plan.** The expected adjacency matrix has a simple spectrum: it is $\frac{p+q}{2}\mathbf 1\mathbf 1^\top$
plus $\frac{p-q}{2}\sigma\sigma^\top$ (minus a small diagonal), where $\sigma = \pm1$ marks the group. So
the second eigenvector of the expected normalised Laplacian is the group indicator $\sigma$. The actual
matrix is a random perturbation of it; if the perturbation is small compared with the eigenvalue gap,
the Davis-Kahan theorem says the eigenvector moves little.

**Solution.**

1. Sample the graph with NumPy.
2. Compute the second eigenvector of $\mathcal L$, and split by its sign.
3. Compare with the planted labels, up to swapping the two names.

```python run
import numpy as np

rng = np.random.default_rng(3)
n, p, q = 200, 0.10, 0.02
truth = np.repeat([0, 1], n // 2)
P = np.where(truth[:, None] == truth[None, :], p, q)
A = np.triu((rng.random((n, n)) < P).astype(float), 1)
A = A + A.T
d = A.sum(1)
print("min degree:", int(d.min()), " edges:", int(A.sum() / 2))

Dm = np.diag(1 / np.sqrt(d))
nu, Y = np.linalg.eigh(np.eye(n) - Dm @ A @ Dm)
labels = (Y[:, 1] > 0).astype(int)
accuracy = max(np.mean(labels == truth), np.mean(labels != truth))
print("smallest normalised Laplacian eigenvalues:", np.round(nu[:4], 4))
print(f"accuracy of the sign of the Fiedler vector: {accuracy:.3f}")
```

**Check.** There is a clear gap after $\nu_2$ (the third eigenvalue is much larger), and the sign of
the Fiedler vector labels about 98% of the vertices correctly. Lower the gap between $p$ and $q$ and
accuracy falls; in the sparse regime $p = a/n$, $q = b/n$, nontrivial recovery is possible exactly
when $(a - b)^2 > 2(a + b)$ (the **Kesten-Stigum threshold**, proved by Mossel, Neeman and Sly and by
Massoulié), though plain spectral methods need modifications to reach it.
:::

## Expanders and the adjacency spectrum

For a **$d$-regular** graph (every degree $d$), $L = dI - A$, so the Laplacian and adjacency spectra are
the same up to a shift and a reflection. Order the adjacency eigenvalues
$d = \mu_1 \ge \mu_2 \ge \dots \ge \mu_n \ge -d$, and let
$$\lambda(G) = \max(|\mu_2|, |\mu_n|) = \max_{x \perp \mathbf 1,\ x\neq0} \frac{|x^\top A x|}{x^\top x}.$$
A connected $d$-regular graph is bipartite if and only if $\mu_n = -d$. Informally, a family of
$d$-regular graphs with $d$ fixed and $\lambda(G) \le (1 - \varepsilon)d$ is a family of **expanders**: by
Cheeger, their conductance is bounded below by a constant, however large $n$ is. Expanders are sparse
yet as well connected as possible, and they behave like random graphs in a precise sense:

:::theorem Expander mixing lemma (Alon and Chung, 1988)
Let $G$ be $d$-regular on $n$ vertices, and for $S, T \subseteq V$ let $e(S, T)$ be the number of pairs
$(u, v)$ with $u \in S$, $v \in T$ and $uv \in E$. Then
$$\Big| e(S, T) - \frac{d\,|S|\,|T|}{n} \Big| \le \lambda(G) \sqrt{|S|\,|T|}.$$
:::

:::proof
Write $\mathbf 1_S = \frac{|S|}{n}\mathbf 1 + s$ with $s \perp \mathbf 1$, and similarly
$\mathbf 1_T = \frac{|T|}{n}\mathbf 1 + t$. Since $A\mathbf 1 = d\mathbf 1$ and $\mathbf 1^\top s = 0$,
$$e(S, T) = \mathbf 1_S^\top A \mathbf 1_T = \frac{|S||T|}{n^2}\,\mathbf 1^\top A\mathbf 1 + s^\top A t
= \frac{d|S||T|}{n} + s^\top A t.$$
Expanding $s$ and $t$ in eigenvectors orthogonal to $\mathbf 1$, $|s^\top A t| \le \lambda\,\|s\|\,\|t\|$
by Cauchy-Schwarz. Finally $\|s\|^2 = |S| - |S|^2/n \le |S|$, and likewise for $t$.
Keeping the exact norms gives the sharper form
$|e(S,T) - d|S||T|/n| \le \lambda\sqrt{|S||T|(1 - |S|/n)(1 - |T|/n)}$.
:::

The term $d|S||T|/n$ is what a random graph of the same density would give, so a small $\lambda$ means
edges are spread almost uniformly. How small can $\lambda$ be? The **Alon-Boppana bound** says
$\lambda(G) \ge 2\sqrt{d-1} - o(1)$ as $n \to \infty$. Graphs achieving $\lambda \le 2\sqrt{d-1}$ are
called **Ramanujan graphs**; Lubotzky, Phillips and Sarnak (1988) constructed them for $d - 1$ prime, and
Marcus, Spielman and Srivastava (2013) proved that bipartite Ramanujan graphs exist for every degree.
Joel Friedman proved that a random $d$-regular graph has $\lambda \le 2\sqrt{d-1} + \varepsilon$ with high
probability: random graphs are almost optimal expanders.

```python run
import numpy as np
import networkx as nx

for d in [3, 4, 8]:
    G = nx.random_regular_graph(d, 400, seed=1)
    mu = np.sort(np.linalg.eigvalsh(nx.to_numpy_array(G)))[::-1]
    lam = max(abs(mu[1]), abs(mu[-1]))
    print(f"d = {d}: mu_1 = {mu[0]:.3f}, lambda(G) = {lam:.3f}, 2 sqrt(d-1) = {2 * np.sqrt(d - 1):.3f}")

G = nx.random_regular_graph(4, 400, seed=2)
A = nx.to_numpy_array(G)
mu = np.sort(np.linalg.eigvalsh(A))
lam = max(abs(mu[-2]), abs(mu[0]))
rng = np.random.default_rng(0)
worst = 0
for _ in range(500):
    S = rng.choice(400, size=rng.integers(10, 200), replace=False)
    T = rng.choice(400, size=rng.integers(10, 200), replace=False)
    gap = abs(A[np.ix_(S, T)].sum() - 4 * len(S) * len(T) / 400) / (lam * np.sqrt(len(S) * len(T)))
    worst = max(worst, gap)
print("largest |e(S,T) - d|S||T|/n| / (lambda sqrt(|S||T|)) over 500 random pairs:", round(worst, 3))
```

## Common mistakes

:::warning Mistakes to watch for
1. **Using the wrong Laplacian.** For irregular graphs, $L$, $\mathcal L = D^{-1/2}LD^{-1/2}$ and the
   random-walk Laplacian $I - D^{-1}A$ have different eigenvectors. Cheeger's inequality with
   conductance needs $\mathcal L$ (or $I - D^{-1}A$, which has the same eigenvalues); sweeping the
   eigenvector of $L$ bounds a different quantity, the edge expansion $e(S,\bar S)/\min(|S|, |\bar S|)$.
2. **Forgetting $D^{-1/2}$ before sweeping.** The eigenvector $y$ of $\mathcal L$ must be rescaled to
   $x = D^{-1/2}y$ before sorting; sorting $y$ directly gives no guarantee.
3. **Trusting signs and order of numerical eigenvectors.** An eigenvector is defined only up to sign
   (and, for repeated eigenvalues, up to rotation within the eigenspace). `eigh` returns eigenvalues in
   ascending order; `eig` does not sort and may return complex types. Use `eigh` for symmetric matrices.
4. **Testing $\lambda_2 = 0$ exactly.** Floating-point eigenvalues of a disconnected graph are about
   $10^{-15}$, not 0. Count eigenvalues below a tolerance such as $10^{-9}$ times the largest.
5. **Reading Cheeger backwards.** A small $\nu_2$ guarantees a sparse cut exists, but a sparse cut only
   guarantees $\nu_2 \le 2\phi$; it does not make $\nu_2$ of the same order as $\phi$ (the cycle shows
   $\nu_2$ can be the square of $\phi$).
6. **Dense matrices for big graphs.** `numpy.linalg.eigh` costs $O(n^3)$; for graphs with millions of
   vertices use sparse matrices and iterative methods such as `scipy.sparse.linalg.eigsh` (Lanczos),
   which need only matrix-vector products.
:::

:::quiz Quick check
- q: "A graph has Laplacian eigenvalues 0, 0, 0, 1.5, 2, 3.2, 4. How many connected components does it have?"
  options: ["3", "1", "4", "It cannot be determined from the spectrum"]
  answer: A
  solution: |
    1. The multiplicity of the eigenvalue 0 equals the number of connected components.
    2. Zero appears three times, so there are **3** components: **A**.
    3. B would need $\lambda_2 > 0$; C counts something else; D is wrong because this is exactly what the theorem determines.
- q: "Which test vector proves the left half of Cheeger's inequality, $\\nu_2 \\le 2\\phi(S)$?"
  options:
    - '$x_v = 1/\mathrm{vol}(S)$ on $S$ and $-1/\mathrm{vol}(\bar S)$ off $S$'
    - '$x_v = 1$ on $S$ and $0$ off $S$'
    - 'The all-ones vector'
    - '$x_v = d(v)$'
  answer: A
  solution: |
    1. The variational formula needs $\sum_v d(v)x_v = 0$; option A satisfies it, and its Rayleigh quotient is $e(S,\bar S)(1/\mathrm{vol}\,S + 1/\mathrm{vol}\,\bar S) \le 2\phi(S)$: **A**.
    2. B violates the constraint (its degree-weighted sum is $\mathrm{vol}(S) > 0$), C is the trivial eigenvector itself, and D is not orthogonal in the required sense either.
- q: "The cycle $C_n$ has $\\lambda_2 = 2 - 2\\cos(2\\pi/n)$. How does it scale for large $n$?"
  options: ['$\Theta(1/n^2)$', '$\Theta(1/n)$', '$\Theta(1)$', '$\Theta(\log n / n)$']
  answer: A
  solution: |
    1. $1 - \cos\theta \approx \theta^2/2$ for small $\theta$, so $2 - 2\cos(2\pi/n) \approx (2\pi/n)^2 = 4\pi^2/n^2$.
    2. That is $\Theta(1/n^2)$: **A**. The cycle is a poor expander; its conductance is $\Theta(1/n)$, the square root of $\lambda_2$ up to constants.
- q: "Which statements about $d$-regular graphs are true? Select all that apply."
  type: multi
  options:
    - "The largest adjacency eigenvalue is $d$"
    - "A connected $d$-regular graph is bipartite exactly when $-d$ is an eigenvalue"
    - "For large $n$, every $d$-regular graph has $\\lambda(G) < \\sqrt{d}$"
    - "Random $d$-regular graphs are nearly Ramanujan with high probability"
  answer: [A, B, D]
  solution: |
    1. A: $A\mathbf 1 = d\mathbf 1$, and $|\mu| \le d$ for every eigenvalue, so $d$ is the largest.
    2. B: true; the eigenvector of $-d$ takes opposite signs on the two sides.
    3. C is false: Alon-Boppana gives $\lambda(G) \ge 2\sqrt{d-1} - o(1)$, which exceeds $\sqrt d$ for $d \ge 2$.
    4. D is Friedman's theorem.
:::

## Exercises

:::exercise [easy] Build the Laplacian
Write `laplacian(n, edges)` returning the $n \times n$ NumPy Laplacian of an unweighted graph given by a
list of pairs. The tests check the row sums, symmetry and the quadratic-form identity.

```python starter
import numpy as np

def laplacian(n, edges):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
for trial in range(10):
    n = int(rng.integers(2, 15))
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.4]
    L = laplacian(n, edges)
    assert L.shape == (n, n)
    assert np.allclose(L, L.T) and np.allclose(L.sum(axis=1), 0)
    x = rng.normal(size=n)
    assert np.isclose(x @ L @ x, sum((x[u] - x[v]) ** 2 for u, v in edges))
    assert np.linalg.eigvalsh(L).min() > -1e-9, "L is positive semidefinite"
```

:::solution
```python
import numpy as np

def laplacian(n, edges):
    L = np.zeros((n, n))
    for u, v in edges:
        L[u, u] += 1
        L[v, v] += 1
        L[u, v] -= 1
        L[v, u] -= 1
    return L
```
Each edge adds its own small Laplacian $L_{uv}$, exactly as in the proof of the quadratic-form
identity. Building $L$ as a sum of edge Laplacians makes the identity, the zero row sums and positive
semidefiniteness all visible at once.
:::
:::

:::exercise [easy] Components from the spectrum
Write `components_by_spectrum(n, edges)` returning the number of connected components, computed as the
number of Laplacian eigenvalues below `1e-9` (use `numpy.linalg.eigvalsh`). The tests compare with
NetworkX.

```python starter
import numpy as np

def components_by_spectrum(n, edges):
    pass
```

```python tests
import numpy as np
import networkx as nx
rng = np.random.default_rng(2)
for trial in range(20):
    n = int(rng.integers(1, 30))
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 1.5 / max(n, 1)]
    G = nx.Graph(); G.add_nodes_from(range(n)); G.add_edges_from(edges)
    assert components_by_spectrum(n, edges) == nx.number_connected_components(G)
```

:::solution
```python
import numpy as np

def components_by_spectrum(n, edges):
    L = np.zeros((n, n))
    for u, v in edges:
        L[u, u] += 1; L[v, v] += 1
        L[u, v] -= 1; L[v, u] -= 1
    return int(np.sum(np.linalg.eigvalsh(L) < 1e-9))
```
The null space of $L$ is spanned by the component indicators, so the multiplicity of 0 counts
components. Numerically the zero eigenvalues come out as tiny numbers of either sign, so we compare with
a tolerance. This is a lovely fact but a slow algorithm, $O(n^3)$ against $O(n + m)$ for a graph search;
its value is that it generalises: a *nearly* zero $\lambda_2$ means *nearly* disconnected.
:::
:::

:::exercise [medium] Spectra of cycles and paths
Write `cycle_eigs(n)` and `path_eigs(n)` returning the sorted Laplacian eigenvalues of $C_n$ ($n \ge 3$)
and $P_n$ ($n \ge 2$) from the closed forms $2 - 2\cos(2\pi k/n)$ and $2 - 2\cos(\pi k/n)$,
$k = 0, \dots, n-1$. Then verify the cycle formula by showing that $x_v = \cos(2\pi kv/n)$ is an
eigenvector.

```python starter
import numpy as np

def cycle_eigs(n):
    pass

def path_eigs(n):
    pass
```

```python tests
import numpy as np
import networkx as nx
for n in [3, 4, 7, 10, 25]:
    Lc = nx.laplacian_matrix(nx.cycle_graph(n)).toarray().astype(float)
    assert np.allclose(cycle_eigs(n), np.sort(np.linalg.eigvalsh(Lc)))
for n in [2, 3, 8, 30]:
    Lp = nx.laplacian_matrix(nx.path_graph(n)).toarray().astype(float)
    assert np.allclose(path_eigs(n), np.sort(np.linalg.eigvalsh(Lp)))
assert abs(cycle_eigs(1000)[1] - 4 * np.pi ** 2 / 1000 ** 2) < 1e-6, "lambda_2 ~ 4 pi^2 / n^2"
```

:::hint
For the eigenvector check, $(Lx)_v = 2x_v - x_{v-1} - x_{v+1}$ with indices mod $n$. Use
$\cos(a - b) + \cos(a + b) = 2\cos a \cos b$ with $a = 2\pi kv/n$ and $b = 2\pi k/n$.
:::

:::solution
```python
import numpy as np

def cycle_eigs(n):
    k = np.arange(n)
    return np.sort(2 - 2 * np.cos(2 * np.pi * k / n))

def path_eigs(n):
    k = np.arange(n)
    return np.sort(2 - 2 * np.cos(np.pi * k / n))
```
**Eigenvector check.** With $x_v = \cos(2\pi kv/n)$, which is periodic mod $n$,
$(Lx)_v = 2x_v - \cos(a - b) - \cos(a + b) = 2x_v - 2\cos a\cos b = (2 - 2\cos b)\,x_v$. The sine
vectors work the same way, and together they span $\mathbb R^n$, so these are all the eigenvalues.
For the path, the eigenvectors are $x_v = \cos(\pi k(v + \tfrac12)/n)$, the discrete cosine transform
basis, which is why the DCT appears in image compression: it diagonalises the path Laplacian.
:::
:::

:::exercise [medium] The sweep cut
Write `sweep_cut(n, edges)` for a connected graph: compute the second eigenvector $y$ of the normalised
Laplacian, set $x = D^{-1/2}y$, sort, and return the prefix set $S$ (a Python set) of minimum
conductance. The tests check Cheeger's guarantee $\phi(S) \le \sqrt{2\nu_2}$.

```python starter
import numpy as np

def sweep_cut(n, edges):
    pass
```

```python tests
import numpy as np
import networkx as nx
def phi(S, n, edges):
    deg = np.zeros(n)
    for u, v in edges:
        deg[u] += 1; deg[v] += 1
    cut = sum((u in S) != (v in S) for u, v in edges)
    vs = sum(deg[v] for v in S)
    return cut / min(vs, deg.sum() - vs)
rng = np.random.default_rng(4)
graphs = [nx.barbell_graph(8, 3), nx.cycle_graph(30), nx.grid_2d_graph(6, 6)]
graphs += [nx.connected_watts_strogatz_graph(60, 4, 0.1, seed=s) for s in range(5)]
for G in graphs:
    G = nx.convert_node_labels_to_integers(G)
    n, edges = G.number_of_nodes(), list(G.edges())
    S = sweep_cut(n, edges)
    assert 0 < len(S) < n
    L = nx.normalized_laplacian_matrix(G).toarray()
    nu2 = np.sort(np.linalg.eigvalsh(L))[1]
    assert phi(S, n, edges) <= np.sqrt(2 * nu2) + 1e-9
    assert phi(S, n, edges) >= nu2 / 2 - 1e-9
```

:::hint
Build $A$ and $d$, form $M = I - D^{-1/2}AD^{-1/2}$, and take column 1 of the eigenvector matrix from
`np.linalg.eigh`. Compute each prefix's conductance; an $O(nm)$ loop is fine here, and keeping the cut
and volume as running totals makes it $O(m)$ after sorting.
:::

:::solution
```python
import numpy as np

def sweep_cut(n, edges):
    A = np.zeros((n, n))
    for u, v in edges:
        A[u, v] = A[v, u] = 1
    d = A.sum(axis=1)
    Dm = np.diag(1 / np.sqrt(d))
    _, Y = np.linalg.eigh(np.eye(n) - Dm @ A @ Dm)
    order = np.argsort(Y[:, 1] / np.sqrt(d))
    total = d.sum()
    in_S = np.zeros(n, dtype=bool)
    cut = vol = 0.0
    best, best_i = np.inf, 1
    for i in range(n - 1):
        v = order[i]
        # moving v into S: edges to S stop being cut, edges to the rest start being cut
        to_S = A[v, in_S].sum()
        cut += d[v] - 2 * to_S
        vol += d[v]
        in_S[v] = True
        c = cut / min(vol, total - vol)
        if c < best:
            best, best_i = c, i + 1
    return set(order[:best_i].tolist())
```
Adding $v$ to $S$ changes the cut by (edges from $v$ to outside $S$) minus (edges from $v$ into $S$),
which is $d(v) - 2\,|N(v) \cap S|$, so the sweep runs in $O(m)$ after sorting. The guarantee
$\phi(S) \le \sqrt{2\nu_2}$ is exactly what the proof of Cheeger's right inequality establishes for the
best sweep cut; the lower bound $\nu_2/2$ holds for every set.
:::
:::

:::exercise [hard] The hypercube, exactly
The hypercube $Q_d$ has vertices $\{0,1\}^d$, adjacent when they differ in one bit. Prove that for each
$a \in \{0,1\}^d$ the vector $\chi_a(x) = (-1)^{a\cdot x}$ is a Laplacian eigenvector with eigenvalue
$2|a|$, where $|a|$ is the number of ones. Deduce $\nu_2 = 2/d$, and show that the cut
$S = \{x : x_1 = 0\}$ has $\phi(S) = 1/d$, so the left side of Cheeger's inequality is an equality. Write
`hypercube_check(d)` returning `(nu2, phi_dimension_cut)` computed numerically.

```python starter
import numpy as np

def hypercube_check(d):
    pass
```

```python tests
import numpy as np
for d in range(1, 8):
    nu2, phi = hypercube_check(d)
    assert abs(nu2 - 2 / d) < 1e-9, (d, nu2)
    assert abs(phi - 1 / d) < 1e-12, (d, phi)
    assert abs(nu2 / 2 - phi) < 1e-9, "Cheeger's left inequality is tight"
```

:::hint
Vertex $x$ is the integer whose binary digits are the bits; its neighbours are `x ^ (1 << i)`. For the
proof, $(L\chi_a)(x) = d\,\chi_a(x) - \sum_i \chi_a(x \oplus e_i)$, and flipping bit $i$ multiplies
$\chi_a$ by $(-1)^{a_i}$.
:::

:::solution
**Proof.** $(L\chi_a)(x) = d\,\chi_a(x) - \sum_{i=1}^d \chi_a(x \oplus e_i)$ and
$\chi_a(x \oplus e_i) = (-1)^{a_i}\chi_a(x)$. The sum of $(-1)^{a_i}$ is $(d - |a|) - |a|$, so
$(L\chi_a)(x) = (d - d + 2|a|)\chi_a(x) = 2|a|\chi_a(x)$. The $2^d$ characters are orthogonal, so these
are all the eigenvalues: $2j$ with multiplicity $\binom dj$. The graph is $d$-regular, so
$\mathcal L = L/d$ and $\nu_2 = 2/d$. The cut $x_1 = 0$ has $2^{d-1}$ crossing edges and volume
$d\,2^{d-1}$ on each side, so $\phi = 1/d = \nu_2/2$.

```python
import numpy as np

def hypercube_check(d):
    n = 2 ** d
    A = np.zeros((n, n))
    for x in range(n):
        for i in range(d):
            A[x, x ^ (1 << i)] = 1
    L = d * np.eye(n) - A
    nu2 = np.sort(np.linalg.eigvalsh(L / d))[1]
    S = [x for x in range(n) if x & 1 == 0]
    inS = np.zeros(n, dtype=bool); inS[S] = True
    cut = A[np.ix_(inS, ~inS)].sum()
    phi = cut / min(d * inS.sum(), d * (~inS).sum())
    return float(nu2), float(phi)
```
The characters $\chi_a$ are the Fourier basis of the group $\mathbb Z_2^d$; for any Cayley graph of an
abelian group the characters are eigenvectors, which is why cycles (Cayley graphs of $\mathbb Z_n$) and
hypercubes have closed-form spectra. The hypercube shows that Cheeger's lower bound cannot be improved,
just as the cycle shows that the square root in the upper bound is needed.
:::
:::

:::exercise [hard] The expander mixing lemma, empirically and in the worst case
Write `mixing_ratio(A, S, T)` returning
$$\frac{|e(S,T) - d|S||T|/n|}{\lambda\sqrt{|S||T|(1 - |S|/n)(1 - |T|/n)}}$$
for a $d$-regular adjacency matrix $A$ (compute $d$, $n$ and $\lambda$ from $A$; assume $S, T$ are
proper subsets). The sharp form of the lemma says the ratio is at most 1. Then show that the bound can be
nearly attained: in a graph with a bottleneck, take $S = T$ = the vertices where the eigenvector of $\mu_2$
is positive.

```python starter
import numpy as np

def mixing_ratio(A, S, T):
    pass
```

```python tests
import numpy as np
import networkx as nx
rng = np.random.default_rng(9)
for d, n, seed in [(3, 150, 0), (6, 150, 1), (10, 100, 2)]:
    A = nx.to_numpy_array(nx.random_regular_graph(d, n, seed=seed))
    for _ in range(40):
        S = rng.choice(n, size=rng.integers(1, n), replace=False)
        T = rng.choice(n, size=rng.integers(1, n), replace=False)
        assert mixing_ratio(A, S, T) <= 1 + 1e-9
# a graph with a bottleneck: two random 4-regular graphs, with one edge swapped between them
G1 = nx.random_regular_graph(4, 50, seed=5)
G2 = nx.relabel_nodes(nx.random_regular_graph(4, 50, seed=6), lambda v: v + 50)
G = nx.union(G1, G2)
(a, b), (c, e) = list(G1.edges())[0], list(G2.edges())[0]
G.remove_edges_from([(a, b), (c, e)]); G.add_edges_from([(a, c), (b, e)])
A = nx.to_numpy_array(G)
mu, V = np.linalg.eigh(A)
S = np.where(V[:, -2] > 0)[0]
assert mixing_ratio(A, S, S) > 0.95, "the bound is nearly attained on the bottleneck side"
```

:::hint
$e(S,T)$ is `A[np.ix_(S, T)].sum()`. Get $\lambda$ from `np.linalg.eigvalsh(A)` sorted: the largest
absolute value among all but the top eigenvalue.
:::

:::solution
```python
import numpy as np

def mixing_ratio(A, S, T):
    n = A.shape[0]
    d = A[0].sum()
    mu = np.sort(np.linalg.eigvalsh(A))
    lam = max(abs(mu[0]), abs(mu[-2]))
    S, T = np.asarray(S), np.asarray(T)
    e = A[np.ix_(S, T)].sum()
    s, t = len(S), len(T)
    return abs(e - d * s * t / n) / (lam * np.sqrt(s * t * (1 - s / n) * (1 - t / n)))
```
On random regular graphs, random sets give ratios far below 1: random sets are not adversarial. The
proof shows when the bound is tight: when $s = \mathbf 1_S - \frac{|S|}{n}\mathbf 1$ points along the
eigenvector of an eigenvalue of absolute value $\lambda$. In the two-community graph, $\mu_2 \approx 3.96$ is
close to $d = 4$ and is the largest in absolute value, and its eigenvector is roughly $+1$ on one community and
$-1$ on the other. So $S$ is (nearly) one community, $s$ is nearly that eigenvector, and the ratio is about
0.99. Here $e(S, S) = 198$, almost $d|S| = 200$, while a random graph of the same density would give
$d|S|^2/n = 100$. A small $\lambda$ therefore certifies that **no** pair of sets deviates much from random,
something no amount of random sampling of sets could establish.
:::
:::

:::summary
- The **Laplacian** $L = D - A$ satisfies $x^\top Lx = \sum_{uv\in E} w_{uv}(x_u - x_v)^2$: it is positive semidefinite, and the multiplicity of the eigenvalue 0 counts connected components.
- **Courant-Fischer** makes eigenvalues optimisation problems: $\lambda_2 = \min_{x\perp\mathbf1} R_L(x)$, so any test vector gives an upper bound.
- Standard spectra: $K_n$ has $\lambda_2 = n$; cycles and paths have $\lambda_2 = \Theta(1/n^2)$; the hypercube has eigenvalues $2j$ with multiplicity $\binom dj$.
- **Conductance** measures bottlenecks; **Cheeger's inequality** $\nu_2/2 \le \phi(G) \le \sqrt{2\nu_2}$ links it to the normalised Laplacian, and both sides are tight.
- The proof of the upper bound is the **sweep cut** algorithm, the basis of **spectral clustering**; $k$ eigenvectors and $k$-means find $k$ clusters.
- For $d$-regular graphs, a small second eigenvalue $\lambda(G)$ means good **expansion**; the **expander mixing lemma** makes edge counts between any two sets close to random. Alon-Boppana limits $\lambda \ge 2\sqrt{d-1} - o(1)$, and random regular graphs nearly attain it.
:::
