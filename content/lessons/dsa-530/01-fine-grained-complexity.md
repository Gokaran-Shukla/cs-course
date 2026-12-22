---
title: "Fine-grained complexity"
minutes: 180
objectives:
  - "State the three central hypotheses of fine-grained complexity (SETH, 3SUM, APSP) and say exactly what is proved, conjectured and open about each"
  - "Define a fine-grained reduction and carry one out, from orthogonal vectors to graph diameter and from 3SUM to collinearity"
  - "Prove the subcubic equivalence between all-pairs shortest paths, min-plus product and negative triangle, at the level of a proof sketch with the key counting argument"
  - "Explain how log-shaving algorithms, the polynomial method and dynamic lower bounds fit into the picture"
  - "Choose an open problem in the area and name a concrete first step towards it"
---

Two bacterial genomes are each about five million letters long. The textbook edit-distance
algorithm of Wagner and Fischer ("The string-to-string correction problem", 1974) fills a table
with $2.5 \times 10^{13}$ cells, and the best exact algorithm anyone has found, by Masek and
Paterson (1980), saves only a factor of about $\log n$. Fifty years of clever people have not
found an $O(n^{1.99})$ algorithm. Is that bad luck, or is there a reason? NP-hardness cannot
answer this: edit distance is in P. **Fine-grained complexity** answers it with a different kind
of theorem: *if* edit distance had an $O(n^{2-\varepsilon})$ algorithm, *then* satisfiability
could be solved faster than any algorithm known for it, refuting a hypothesis that has survived
just as long. This lesson builds that theory from the three hypotheses that anchor it, proves
several of its reductions, runs them in miniature, and ends with the questions that are open
today.

:::note What this module expects
This is a research-level module. You have met ETH, SETH and the reduction from SAT to orthogonal
vectors in dsa-430 (lesson 5), and reductions, oracle machines and barriers in theory-480. Each
lesson here names the papers you should read next, by title, authors and year; find them in the
STOC, FOCS and SODA proceedings or on the arXiv preprint server. Statements are labelled
**proved**, **conjectured**, **open** or **refuted**; keep those labels straight in your own
writing, because confusing them is the commonest error in research seminars.
:::

## The fine-grained programme

Classical complexity asks *whether* a problem is in P. Fine-grained complexity asks for the
*exact exponent*: is the right running time $n^2$ or $n^{1.5}$? Unconditional lower bounds of
that kind are far beyond current techniques (we cannot even prove that SAT needs more than linear
time), so the field does what NP-completeness did: it picks a few problems believed hard and
relates everything else to them.

A **fine-grained reduction** from problem $A$ with conjectured time $a(n)$ to problem $B$ with
conjectured time $b(n)$ is an algorithm for $A$ that makes calls to $B$, such that for every
$\varepsilon > 0$ there is a $\delta > 0$ with this property: if $B$ is solvable in time
$O(b(n)^{1-\varepsilon})$, then $A$ is solvable in time $O(a(n)^{1-\delta})$. (This is the
definition in Vassilevska Williams' survey "On some fine-grained questions in algorithms and
complexity", 2018.) The reduction itself must run in time $O(a(n)^{1-\gamma})$ for some
$\gamma > 0$ plus the cost of its oracle calls, otherwise it could just solve $A$ itself. Two
problems are **fine-grained equivalent** when there are reductions both ways.

Three hypotheses carry almost the whole field.

| Hypothesis | Statement | Best known algorithm | Status |
|---|---|---|---|
| **SETH** | For every $\varepsilon > 0$ there is a $k$ such that $k$-SAT on $n$ variables needs time $2^{(1-\varepsilon)n}$ | $2^{n(1 - \Theta(1/k))}$ for $k$-SAT (PPSZ and its successors) | conjectured |
| **3SUM** | Deciding whether $n$ integers contain $a + b + c = 0$ needs $n^{2-o(1)}$ time | $n^2 (\log\log n)^{O(1)} / \log^2 n$ (Chan, 2018) | conjectured |
| **APSP** | All-pairs shortest paths in $n$-vertex graphs with integer weights polynomial in $n$ needs $n^{3-o(1)}$ time | $n^3 / 2^{\Omega(\sqrt{\log n})}$ (Williams, 2014) | conjectured |

SETH is due to Impagliazzo and Paturi ("On the complexity of $k$-SAT", 2001); the 3SUM
hypothesis goes back to Gajentaan and Overmars ("On a class of $O(n^2)$ problems in computational
geometry", 1995); the APSP hypothesis is folklore, sharpened by the equivalences below. Notice
what the table says: the best algorithms beat the trivial bound by **subpolynomial** factors, and
the hypotheses only claim that no **polynomial** factor $n^{\varepsilon}$ can be saved.

Two facts about how they relate are worth memorising:

* **Open:** whether any of the three implies another. They are believed independent.
* **Proved (conditionally):** Carmosino, Gao, Impagliazzo, Mihajlin, Paturi and Schneider
  ("Nondeterministic extensions of the strong exponential time hypothesis and consequences for
  non-reducibility", 2016) defined **NSETH**, the hypothesis that even *proving
  unsatisfiability* of $k$-SAT (a coNP task) needs $2^{(1-\varepsilon)n}$ time nondeterministically.
  If NSETH holds, there is no deterministic fine-grained reduction from SAT to 3SUM or to APSP,
  because both of those problems have fast nondeterministic *and* co-nondeterministic algorithms.
  So the three worlds may genuinely be separate.

:::definition The orthogonal vectors problem (OV)
Given sets $A, B \subseteq \{0,1\}^d$ with $|A| = |B| = N$, decide whether some $a \in A$,
$b \in B$ have $a \cdot b = \sum_i a_i b_i = 0$. The **OV hypothesis** says that for $d =
\omega(\log N)$ no algorithm runs in $N^{2-\varepsilon}\mathrm{poly}(d)$ time.
:::

You proved in dsa-430 that SETH implies the OV hypothesis (Williams, "A new algorithm for optimal
2-constraint satisfaction and its implications", 2005): split the variables in half, make one
vector per half-assignment with a 1 in each clause that half leaves unsatisfied. OV is the
workhorse: almost every SETH-based lower bound is really an OV-based lower bound.

## From orthogonal vectors to graph problems

Here is a full reduction that you can check by hand. The **diameter** of a graph is the largest
distance between two vertices. Breadth-first search from every vertex computes it in $O(mn)$
time, which is $O(m^2)$ on sparse graphs with $m = O(n)$. Could we at least *approximate* the
diameter much faster?

:::theorem OV-hardness of diameter (Roditty and Vassilevska Williams, 2013)
If there is an algorithm that, on graphs with $m$ edges, distinguishes diameter 2 from diameter 3
in time $O(m^{2-\delta})$ for some $\delta > 0$, then OV with $d = c\log N$ is solvable in
$N^{2-\delta}\mathrm{poly}(d)$ time, refuting SETH. In particular, a $(\tfrac32 - \varepsilon)$-approximation
of the diameter of sparse graphs in truly subquadratic time would refute SETH.
:::

:::proof
Given an OV instance $A, B \subseteq \{0,1\}^d$, build a graph $G$ with vertices
$A \cup B \cup \{1, \dots, d\} \cup \{x, y\}$ and edges:

1. $a$ — $i$ whenever $a_i = 1$, and $b$ — $i$ whenever $b_i = 1$ (coordinate vertices);
2. $x$ — every $a \in A$ and $x$ — every coordinate $i$;
3. $y$ — every $b \in B$ and $y$ — every coordinate $i$;
4. $x$ — $y$.

Check all pairs of vertex types. Two vectors in $A$ are at distance $\le 2$ through $x$; two in
$B$ through $y$; two coordinates through $x$; $a$ and a coordinate through $x$; $b$ and a
coordinate through $y$; $a$ and $y$ through $x$; $b$ and $x$ through $y$. The only interesting
pairs are $(a, b)$. A path of length 2 from $a$ to $b$ must pass through a common neighbour, and
the only possible common neighbours are coordinates $i$ with $a_i = b_i = 1$. So
$\mathrm{dist}(a, b) = 2$ if $a \cdot b \ne 0$, and otherwise $\mathrm{dist}(a, b) = 3$ via
$a, x, y, b$. Hence the diameter is 3 exactly when an orthogonal pair exists, and 2 otherwise.

$G$ has $n = 2N + d + 2$ vertices and $m = O(Nd)$ edges, and it is built in $O(Nd)$ time. An
$O(m^{2-\delta})$ algorithm therefore solves OV in $O((Nd)^{2-\delta}) =
N^{2-\delta}\mathrm{poly}(d)$ time. Any algorithm with approximation ratio below $3/2$ must
answer 2 on a diameter-2 graph and 3 on a diameter-3 graph (it cannot report a value below 2
or above 3, and $3/2$ times 2 is 3). $\blacksquare$
:::

The reduction is small enough to run. The code builds the graph from random vectors and compares
the diameter with a brute-force OV check.

```python run
import random
import networkx as nx

def ov_brute(A, B):
    return any(all(ai * bi == 0 for ai, bi in zip(a, b)) for a in A for b in B)

def ov_graph(A, B):
    d = len(A[0])
    G = nx.Graph()
    G.add_edge("x", "y")
    for i in range(d):
        G.add_edge("x", ("c", i)); G.add_edge("y", ("c", i))
    for t, a in enumerate(A):
        G.add_edge("x", ("a", t))
        G.add_edges_from((("a", t), ("c", i)) for i in range(d) if a[i])
    for t, b in enumerate(B):
        G.add_edge("y", ("b", t))
        G.add_edges_from((("b", t), ("c", i)) for i in range(d) if b[i])
    return G

rng = random.Random(1)
for trial in range(8):
    N, d = 6, 5
    A = [[int(rng.random() < 0.7) for _ in range(d)] for _ in range(N)]
    B = [[int(rng.random() < 0.7) for _ in range(d)] for _ in range(N)]
    G = ov_graph(A, B)
    print(f"trial {trial}: orthogonal pair? {ov_brute(A, B)!s:5}  diameter = {nx.diameter(G)}"
          f"  (n = {G.number_of_nodes()}, m = {G.number_of_edges()})")
```

Every line shows diameter 3 exactly when an orthogonal pair exists. The same template, a
**gadget** per vector and a way to make "orthogonal" mean "far", underlies the SETH lower bounds
for edit distance (Backurs and Indyk, "Edit distance cannot be computed in strongly subquadratic
time (unless SETH is false)", 2015), longest common subsequence and dynamic time warping
(Abboud, Backurs and Vassilevska Williams, "Tight hardness results for LCS and other sequence
similarity measures", 2015; Bringmann and Künnemann, "Quadratic conditional lower bounds for
string problems and dynamic time warping", 2015) and Fréchet distance (Bringmann, "Why walking
the dog takes time: Fréchet distance has no strongly subquadratic algorithms unless SETH fails",
2014). In the string reductions the gadgets are carefully designed strings whose alignment cost
is smaller by a fixed amount exactly when the vectors are orthogonal. That answers the hook:
an $O(n^{2-\varepsilon})$ edit-distance algorithm would refute SETH (**proved**).

:::aside Does the dimension matter?
The OV hypothesis needs $d = \omega(\log N)$. For $d = c \log N$ with a *constant* $c$, Abboud,
Williams and Yu ("More applications of the polynomial method to algorithm design", 2015) solve OV
in $N^{2 - 1/O(\log c)}$ time: truly subquadratic for each fixed $c$, but with savings that vanish
as $c$ grows. A much simpler observation shows why tiny $d$ is easy: there are only $2^d$
distinct vectors, so after removing duplicates an instance with $2^d \ll N$ is solved in
$O(4^d d)$ time. The hard regime is exactly where $d$ is a large multiple of $\log N$, which is
also what the SAT reduction produces ($d$ is the number of clauses, $N = 2^{n/2}$, and SETH is
about $k$-SAT with $m = O(n)$ clauses after sparsification).
:::

## The 3SUM world

**3SUM** asks whether a set $S$ of $n$ integers contains $a, b, c$ (not necessarily distinct in
some variants; we use three distinct positions) with $a + b + c = 0$. Sorting and two pointers
solve it in $O(n^2)$: fix $a$, then walk one pointer up and one down the sorted array looking
for $b + c = -a$.

```python run
import random, time

def three_sum(xs):
    s = sorted(xs)
    n = len(s)
    for i in range(n - 2):
        lo, hi = i + 1, n - 1
        while lo < hi:
            t = s[i] + s[lo] + s[hi]
            if t == 0:
                return (s[i], s[lo], s[hi])
            if t < 0:
                lo += 1
            else:
                hi -= 1
    return None

print(three_sum([5, -9, 13, 4, 7, -2, 22]))   # -9 + 4 + 5 = 0
rng = random.Random(0)
prev = None
for n in [400, 800, 1600]:
    xs = rng.sample(range(1, 10**9), n)   # all positive: no solution, worst case
    t0 = time.perf_counter(); three_sum(xs); t = time.perf_counter() - t0
    ratio = "" if prev is None else f"   ratio to previous: {t / prev:.1f}"
    print(f"n = {n:5}: {t * 1000:7.1f} ms{ratio}")
    prev = t
```

The doubling ratio near 4 is the signature of a quadratic algorithm (dsa-430 lesson 6). The
research story of 3SUM is a tale of logarithms:

* **Proved:** Baran, Demaine and Pătraşcu ("Subquadratic algorithms for 3SUM", 2005) saved about
  $\log^2 n / (\log\log n)^2$ on the word RAM by packing many values per word.
* **Refuted:** the old belief that 3SUM needs $\Omega(n^2)$ time even in natural restricted
  models. Grønlund and Pettie ("Threesomes, degenerates, and love triangles", 2014) gave a
  **decision tree** of depth $O(n^{3/2}\sqrt{\log n})$ and a real algorithm of time
  $n^2/(\log n/\log\log n)^{2/3}$. Kane, Lovett and Moran ("Near-optimal linear decision trees for
  $k$-SUM and related problems", 2018) brought the depth of *linear* decision trees down to
  $O(n\log^2 n)$. So 3SUM's quadratic hardness, if real, is not about comparisons: it is about
  the cost of *deciding which* comparisons to make.
* **Conjectured:** no $O(n^{2-\varepsilon})$ algorithm on the word RAM with $O(\log n)$-bit
  words.

The 3SUM hypothesis is powerful because geometry is full of problems that hide a sum.

:::example 3SUM reduces to three collinear points
**Problem.** Show that deciding whether $n$ points in the plane contain three on a line needs
$n^{2-o(1)}$ time under the 3SUM hypothesis (Gajentaan and Overmars, 1995).

**Plan.** Map each number $a$ to a point on the cubic curve $y = x^3$ and show that three distinct
points on it are collinear exactly when their $x$-coordinates sum to zero.

**Solution.**

1. Send $a \mapsto p_a = (a, a^3)$. This takes $O(n)$ time.
2. For distinct $a, b$ the slope of the line through $p_a$ and $p_b$ is
   $\frac{b^3 - a^3}{b - a} = a^2 + ab + b^2$.
3. $p_a, p_b, p_c$ (distinct $a, b, c$) are collinear iff the slopes from $p_a$ agree:
   $a^2 + ab + b^2 = a^2 + ac + c^2$, that is $(b - c)(a + b + c) = 0$.
4. Since $b \ne c$, this holds iff $a + b + c = 0$.

```python run
from itertools import combinations

def collinear(p, q, r):
    return (q[0] - p[0]) * (r[1] - p[1]) == (q[1] - p[1]) * (r[0] - p[0])

nums = [-7, -4, -1, 0, 2, 3, 5, 8]
pts = {a: (a, a ** 3) for a in nums}
by_sum = {t for t in combinations(nums, 3) if sum(t) == 0}
by_line = {t for t in combinations(nums, 3) if collinear(*(pts[a] for a in t))}
print("triples with sum 0:  ", sorted(by_sum))
print("collinear triples:   ", sorted(by_line))
print("identical:", by_sum == by_line)
```

**Check.** Integer arithmetic makes the collinearity test exact, and the two sets agree. Any
$O(n^{2-\varepsilon})$ collinearity algorithm would therefore solve 3SUM in $O(n^{2-\varepsilon})$
time, so (**proved, conditional on 3SUM**) none exists.
:::

Pătraşcu ("Towards polynomial lower bounds for dynamic problems", 2010) carried 3SUM into data
structures: through a hashing-based reduction to listing triangles, it gives polynomial lower
bounds for dynamic problems such as maintaining reachability under edge insertions and
deletions, a setting where unconditional bounds are stuck at logarithms.

## APSP and the subcubic equivalences

The third world is cubic. The **min-plus product** (or **distance product**) of $n \times n$
matrices is
$$ (A \star B)_{ij} = \min_k \bigl(A_{ik} + B_{kj}\bigr). $$
If $W$ is the weight matrix of a graph (with $W_{ii} = 0$ and $\infty$ for non-edges), then
$W^{\star 2}$ holds shortest distances using at most 2 edges, and by induction $W^{\star 2^t}$
holds distances using at most $2^t$ edges. Squaring $\lceil\log_2 n\rceil$ times gives APSP
(when there are no negative cycles). So APSP costs at most $O(\log n)$ min-plus products, and
a min-plus product reduces to one APSP instance on a three-layer graph, so the two are
**fine-grained equivalent** (the logarithm can be removed with a more careful argument).

```python run
import numpy as np

INF = float("inf")

def min_plus(A, B):
    # (A * B)[i, j] = min_k A[i, k] + B[k, j], vectorised over i and j
    return np.min(A[:, :, None] + B[None, :, :], axis=1)

def apsp(W):
    D, steps = W.copy(), 1
    while steps < len(W) - 1:
        D, steps = min_plus(D, D), 2 * steps
    return D

W = np.array([[0, 4, INF, 1],
              [INF, 0, -2, INF],
              [3, INF, 0, INF],
              [INF, 2, 6, 0]], dtype=float)
print(apsp(W))
```

Check one entry by hand: from vertex 0 to vertex 2 the path $0 \to 3 \to 1 \to 2$ costs
$1 + 2 - 2 = 1$, and the matrix says 1.

The surprising theorem is that APSP is also equivalent to a problem that asks for a *single bit*.

:::definition Negative triangle
Given an $n$-vertex graph with integer edge weights $w$, decide whether there are vertices
$i, j, k$ with $w(i, k) + w(k, j) + w(j, i) < 0$.
:::

:::theorem Subcubic equivalences (Vassilevska Williams and Williams, 2010)
For integer weights in $[-M, M]$, the following are equivalent under subcubic reductions: APSP,
min-plus product, negative triangle detection, and (among others) checking whether a given
matrix is a min-plus product, finding a minimum-weight cycle, and the replacement-paths
problem. In particular, if negative triangle has an $O(n^{3-\varepsilon})$ algorithm, then APSP
has an $O(n^{3-\varepsilon/3}\log M)$ algorithm.
:::

The paper is "Subcubic equivalences between path, matrix, and triangle problems" (FOCS 2010;
journal version 2018). The direction from negative triangle to APSP is easy: a triangle through
the pair $(i, j)$ is negative iff $(W \star W)_{ij} + W_{ji} < 0$. The other direction is the
interesting one, and its proof sketch has two steps.

:::proof Sketch
**Step 1: from one bit to all pairs.** In **all-pairs negative triangle** (APNT) we must
report, for *every* pair $(i, j)$, whether some $k$ makes a negative triangle with it. Suppose
detection takes $T(n) = n^{3-\varepsilon}$. Split the vertex set into $n/s$ blocks of size $s$.
For each triple of blocks $(I, K, J)$, repeatedly run detection on the $3s$-vertex subgraph
induced by $I \cup K \cup J$ (with only the relevant edges). If it says "no", move on to the
next triple. If it says "yes", find the triangle (by self-reduction: a constant number of further
calls on halves), record its pair $(i, j)$ as an answer, and *delete the edge* $(j, i)$ so this
pair is never found again. Each call either finishes a block triple or discovers a new pair, so
the number of calls is at most $(n/s)^3 + n^2$, up to the constant factor for finding. The total
time is
$$\bigl((n/s)^3 + n^2\bigr)\,T(s) = \bigl((n/s)^3 + n^2\bigr)\, s^{3-\varepsilon}.$$
With $s = n^{1/3}$ both terms are $n^2 \cdot n^{1 - \varepsilon/3} = n^{3 - \varepsilon/3}$.
(Deleting edge $(j, i)$ is safe: we have already recorded pair $(i, j)$, and the edge only ever
belongs to triangles whose pair is $(i, j)$.)

**Step 2: from bits to numbers.** To compute $C = A \star B$, keep for every pair $(i, j)$ an
interval $[\ell_{ij}, h_{ij}]$ known to contain $C_{ij}$, starting with $[-2M, 2M]$. In each
round set $T_{ij} = \lfloor(\ell_{ij} + h_{ij})/2\rfloor$ and ask one APNT question with "third
edge" weights $-T_{ij} - 1$: the pair $(i, j)$ answers yes iff $\min_k (A_{ik} + B_{kj}) \le
T_{ij}$. Halve every interval according to its answer. After $O(\log M)$ rounds all intervals
are single values. All $n^2$ binary searches run **in parallel**, which is why the cost is only
a $\log M$ factor. $\blacksquare$
:::

Step 2 is exercise 5. Notice the shape of the argument: a **detection** problem is turned into a
**search** problem and then into an **optimisation** problem, each time losing only a small
factor. This "detection to listing to computing" pattern recurs throughout the field.

What is known algorithmically? Williams ("Faster all-pairs shortest paths via circuit
complexity", 2014) computed APSP in $n^3/2^{\Omega(\sqrt{\log n})}$ time, faster than $n^3/\log^c
n$ for every $c$, by turning a min-plus product of $n \times \log n$ blocks into a low-depth
circuit, then into a sparse polynomial evaluated on many inputs at once with fast rectangular
matrix multiplication. For *small* integer weights the cubic barrier falls: Zwick ("All pairs
shortest paths using bridging sets and rectangular matrix multiplication", 2002) uses fast
matrix multiplication. That is why the APSP hypothesis insists on weights polynomial in $n$.

:::example Detecting a negative triangle three ways
**Problem.** Decide whether a weighted complete graph on 60 vertices has a negative triangle,
and check the answer with two independent methods.

**Plan.** (i) brute force over triples; (ii) the min-plus identity $\min_{i,j}((W \star
W)_{ij} + W_{ji}) < 0$; (iii) report a witness.

**Solution.**

1. Generate a symmetric random weight matrix with mostly positive weights.
2. Compute $P = W \star W$ with the vectorised product.
3. A pair $(i, j)$ is in a negative triangle iff $P_{ij} + W_{ji} < 0$ with the minimising $k$
   distinct from $i, j$; set the diagonal of $W$ to $+\infty$ so $k = i$ or $k = j$ never
   wins.

```python run
import numpy as np
from itertools import combinations

rng = np.random.default_rng(7)
n = 60
W = rng.integers(-6, 60, size=(n, n)).astype(float)
W = np.triu(W, 1); W = W + W.T                        # symmetric weights
np.fill_diagonal(W, np.inf)

P = np.min(W[:, :, None] + W[None, :, :], axis=1)      # W * W
S = P + W.T
neg_pairs = np.argwhere(S < 0)
print("negative-triangle pairs found by min-plus:", len(neg_pairs) // 2)

brute = [(i, j, k) for i, j, k in combinations(range(n), 3)
         if W[i, j] + W[j, k] + W[k, i] < 0]
print("negative triangles found by brute force:  ", len(brute))
if brute:
    i, j, k = brute[0]
    print("a witness:", (i, j, k), "weights", W[i, j], W[j, k], W[k, i])
```

**Check.** Both methods agree on whether any negative triangle exists. (They count different
things: brute force counts triangles, the min-plus method counts *pairs* that lie on at least
one, so the numbers themselves need not match.)
:::

## Beyond the big three

Fine-grained complexity has grown well past these three problems. Four developments are
important for reading current papers.

**Dynamic problems and OMv.** In the **online matrix-vector** problem you get an $n \times n$
Boolean matrix $M$, then $n$ vectors $v_1, \dots, v_n$ one at a time, and must output $M v_t$
before seeing $v_{t+1}$. The **OMv conjecture** (Henzinger, Krinninger, Nanongkai and Saranurak,
"Unifying and strengthening hardness for dynamic problems via the online matrix-vector
multiplication conjecture", 2015) says this needs $n^{3-o(1)}$ total time. It implies tight lower
bounds for dozens of dynamic graph problems, and unlike the static hypotheses it is a statement
about *online* computation, where Williams' trick of batching many queries is unavailable. Abboud
and Vassilevska Williams ("Popular conjectures imply strong lower bounds for dynamic problems",
2014) did the same from SETH, 3SUM and APSP.

**Shaving logs is a lower-bound question.** Abboud, Hansen, Vassilevska Williams and Williams
("Simulating branching programs with edit distance and friends, or: a polylog shaved is a lower
bound made", 2016) proved that shaving *enough* logarithmic factors from edit distance or LCS,
say an $n^2/\log^{1000} n$ algorithm, would imply circuit lower bounds (for example, that
$\mathsf{E}^{\mathsf{NP}}$ has no non-uniform $\mathsf{NC}^1$ circuits) that seem far beyond
current techniques. This connects to theory-480's barriers: an algorithm would *be* a lower bound.

**Combinatorial versus algebraic.** Fast matrix multiplication (exponent $\omega < 2.372$ by the
refined laser method; the latest improvements are Duan, Wu and Zhou, "Faster matrix
multiplication via asymmetric hashing", 2023, and Alman, Duan, Vassilevska Williams, Xu, Xu and
Zhou, "More asymmetry yields faster matrix multiplication", 2024) beats $n^3$ for Boolean
products but is impractical. The informal **combinatorial BMM conjecture** says "combinatorial"
algorithms cannot multiply Boolean matrices in $n^{3-\varepsilon}$ time; it is not a precise
statement, because "combinatorial" has no agreed definition. Abboud, Fischer, Kelley, Lovett and
Meka ("New graph decompositions and combinatorial Boolean matrix multiplication algorithms",
2024) used ideas from the Kelley–Meka 3-progression bounds to shave a super-polylogarithmic factor
combinatorially. The classical log-shaver is the **Four Russians** method (Arlazarov, Dinic,
Kronrod and Faradzev, 1970), exercise 6.

**Fine-grained structure of approximation.** Many SETH-hard problems have fast *approximation*
algorithms, and the frontier is to find the exact trade-off between ratio and time. Edit distance
is the showcase: Chakraborty, Das, Goldenberg, Koucký and Saks ("Approximating edit distance within
constant factor in truly sub-quadratic time", 2018) and then Andoni and Nosatzki ("Edit distance
in near-linear time: it's a constant factor", 2020) showed that SETH hardness disappears as soon as
a constant factor is allowed (**proved**).

## Open problems and leads

| Question | Status | A concrete lead |
|---|---|---|
| Does SETH imply the 3SUM or APSP hypothesis, or vice versa? | open; NSETH says no deterministic reduction from SETH | Find a problem that is hard under *all three* (zero-weight triangle is hard under 3SUM and APSP); read the NSETH paper's section on non-reducibility first. |
| Is there an $O(n^{2-\varepsilon})$ algorithm for 3SUM over reals in the linear decision tree model *with uniform algorithms*? | open | The Kane–Lovett–Moran trees are near-linear depth but not efficiently constructible; ask what a uniform algorithm can extract from them. |
| Tight time–approximation trade-offs for diameter | partly proved: several ratio/time pairs are tight under SETH | Read Backurs, Roditty, Segal, Vassilevska Williams and Wein, "Towards tight approximation bounds for graph diameter and eccentricities" (2018); try the $(\frac53 - \varepsilon)$ regime on small graphs computationally. |
| Combinatorial BMM in $n^{3-\varepsilon}$? | open (and not yet a precise question) | Propose a definition of "combinatorial" that excludes Strassen-like cancellation and check whether the 2024 decomposition algorithms satisfy it. |
| Is edit distance computable in $n^2/\log^{c} n$ for large $c$? | open; would imply circuit lower bounds | Study the Masek–Paterson algorithm and the Abboud–Hansen–Vassilevska Williams–Williams simulation to see which $c$ is the threshold. |
| SETH itself | conjectured; some experts doubt it | Read the PPSZ analysis (Paturi, Pudlák, Saks, Zane, 2005) and Hansen, Kaplan, Zamir and Zwick's "Faster $k$-SAT algorithms using biased-PPSZ" (2019): the savings for $k$-SAT shrink like $1/k$, which is what SETH predicts. |

A good first project in this area is a **new fine-grained reduction**: take a problem in P whose
best algorithm is quadratic or cubic and whose hardness is unknown (look at the open-problem
lists in Vassilevska Williams' survey) and try to embed OV, 3SUM or negative triangle into it,
testing your gadgets on random instances exactly as the code above does.

:::warning Common mistakes
1. **Treating conditional lower bounds as unconditional.** "Edit distance needs quadratic time"
   is not proved; "edit distance needs quadratic time unless SETH fails" is.
2. **Forgetting the parameters.** The OV hypothesis is about $d = \omega(\log N)$; APSP is about
   weights polynomial in $n$; 3SUM is about the word RAM with $O(\log n)$-bit words. Drop a
   parameter and the statement can become false (small weights, small $d$ and decision trees all
   escape).
3. **A reduction that is too slow.** A reduction from OV that spends $N^2$ time building its
   instance proves nothing. Count the reduction's own time as carefully as the oracle calls.
4. **Losing the polynomial in a blow-up.** If a reduction maps OV of size $N$ to an instance of
   size $N^{1.5}$, a quadratic lower bound for OV only gives an $n^{4/3}$ bound for the target.
5. **Confusing logarithmic savings with polynomial ones.** $n^3/2^{\sqrt{\log n}}$ is faster than
   every $n^3/\log^c n$, yet it does not refute the APSP hypothesis.
6. **Assuming the hypotheses are linked.** Results "under SETH" and "under 3SUM" are different
   results; a problem may be hard under one and unknown under the other.
:::

:::quiz Quick check
- q: "A paper proves: if problem X has an $O(n^{1.99})$ algorithm, then CNF-SAT has a $2^{0.999n}\\,\\mathrm{poly}(m)$ algorithm. What is the correct status of the statement 'X needs $n^{2-o(1)}$ time'?"
  options: ["Proved unconditionally", "Proved conditional on SETH", "Refuted", "Equivalent to P ≠ NP"]
  answer: B
  solution: |
    1. The theorem is an implication from a fast algorithm for X to a fast SAT algorithm.
    2. Its contrapositive says: if SAT has no such algorithm (SETH), then X has no $O(n^{1.99})$ algorithm.
    3. So the lower bound is **proved conditional on SETH**: **B**.
    4. A is wrong because SETH is unproved; C is wrong because nothing was refuted; D is wrong because SETH is much stronger than P ≠ NP and the statement is about exponents inside P.
- q: 'In the diameter reduction, vectors $a = (1,0,1)$ and $b = (0,1,0)$ are orthogonal. What is their distance in the graph?'
  options: ["1", "2", "3", "4"]
  answer: C
  solution: |
    1. A path of length 2 needs a common neighbour; the only candidates are coordinates where both vectors have a 1.
    2. $a$ has 1s in coordinates 1 and 3, $b$ only in coordinate 2: no common coordinate, so distance is not 2.
    3. They are not adjacent (no edges between $A$ and $B$), so distance is not 1.
    4. The path $a, x, y, b$ has length 3: **C**. Option D overcounts; the edge $x$–$y$ exists precisely to make this distance 3.
- q: "Which of these are known to beat the trivial running time by a factor larger than every polylogarithm? Select all that apply."
  type: multi
  options: ["APSP (Williams, 2014)", "3SUM on the word RAM", "Edit distance, exactly", "Boolean matrix multiplication with fast matrix multiplication"]
  answer: [A, D]
  solution: |
    1. A: Williams' $n^3/2^{\Omega(\sqrt{\log n})}$ beats every $n^3/\log^c n$.
    2. B: the best known 3SUM algorithms save only polylogarithmic factors.
    3. C: the best exact edit-distance algorithms save about one log factor, and saving very many would imply circuit lower bounds.
    4. D: $\omega < 2.372$ saves a polynomial factor, far more than any polylog.
    5. So **A and D**.
- q: "In Step 1 of the subcubic equivalence proof, why does choosing block size $s = n^{1/3}$ balance the cost?"
  options: ["It makes $(n/s)^3 = n^2$, so both terms in $((n/s)^3 + n^2)\\,T(s)$ are equal", "It makes $T(s)$ constant", "It makes the number of blocks equal to the number of vertices", "It is the only size for which triangle finding is correct"]
  answer: A
  solution: |
    1. The number of calls is $(n/s)^3 + n^2$.
    2. With $s = n^{1/3}$, $(n/s)^3 = (n^{2/3})^3 = n^2$, so the two terms match: **A**.
    3. B is false: $T(s) = s^{3-\varepsilon}$ still grows. C is false: there are $n^{2/3}$ blocks. D is false: correctness holds for every block size; only the running time depends on $s$.
:::

## Exercises

:::exercise [easy] 3SUM with indices
Write `three_sum_indices(xs)` that returns a tuple of three **distinct indices** `(i, j, k)`
with `i < j < k` and `xs[i] + xs[j] + xs[k] == 0`, or `None` if there is none. Use the
sort-and-two-pointers idea, so that the running time is $O(n^2)$.

```python starter
def three_sum_indices(xs):
    # your code here
    pass
```

```python tests
import random
from itertools import combinations
def brute(xs):
    return any(xs[i] + xs[j] + xs[k] == 0 for i, j, k in combinations(range(len(xs)), 3))
assert three_sum_indices([1, 2]) is None
assert three_sum_indices([0, 0, 0]) == (0, 1, 2)
r = random.Random(3)
for _ in range(300):
    xs = [r.randint(-15, 15) for _ in range(r.randint(0, 12))]
    res = three_sum_indices(xs)
    if brute(xs):
        assert res is not None, f"missed a solution in {xs}"
        i, j, k = res
        assert i < j < k and xs[i] + xs[j] + xs[k] == 0, (xs, res)
    else:
        assert res is None, (xs, res)
```

:::solution
```python
def three_sum_indices(xs):
    order = sorted(range(len(xs)), key=lambda t: xs[t])
    s = [xs[t] for t in order]
    n = len(s)
    for a in range(n - 2):
        lo, hi = a + 1, n - 1
        while lo < hi:
            t = s[a] + s[lo] + s[hi]
            if t == 0:
                return tuple(sorted((order[a], order[lo], order[hi])))
            if t < 0:
                lo += 1
            else:
                hi -= 1
    return None
```
Sorting the *indices* by value keeps track of where each value came from. The two-pointer scan
is correct because, for fixed `a`, if the sum is too small the smallest remaining element `s[lo]`
cannot be part of any solution with the current `hi` or any smaller one, so it can be discarded;
symmetrically for too large. Each `a` costs $O(n)$, giving $O(n^2)$ after the $O(n\log n)$ sort.
:::
:::

:::exercise [easy] APSP from min-plus squaring
Write `min_plus(A, B)` for lists of lists (use `float('inf')` for missing edges) and
`apsp(W)` that returns the shortest-path matrix by repeated squaring. Assume $W_{ii} = 0$ and
no negative cycles.

```python starter
INF = float("inf")

def min_plus(A, B):
    pass

def apsp(W):
    pass
```

```python tests
import random
INF = float("inf")
def floyd(W):
    n = len(W); D = [row[:] for row in W]
    for k in range(n):
        for i in range(n):
            for j in range(n):
                if D[i][k] + D[k][j] < D[i][j]:
                    D[i][j] = D[i][k] + D[k][j]
    return D
assert min_plus([[1, 2], [3, 4]], [[0, INF], [5, 1]]) == [[1, 3], [3, 5]]
r = random.Random(4)
for _ in range(40):
    n = r.randint(1, 9)
    W = [[0 if i == j else (r.randint(0, 20) if r.random() < 0.4 else INF) for j in range(n)] for i in range(n)]
    assert apsp(W) == floyd(W), W
```

:::solution
```python
INF = float("inf")

def min_plus(A, B):
    n, m, p = len(A), len(B), len(B[0])
    return [[min(A[i][k] + B[k][j] for k in range(m)) for j in range(p)] for i in range(n)]

def apsp(W):
    D, steps = [row[:] for row in W], 1
    while steps < len(W) - 1:
        D = min_plus(D, D)
        steps *= 2
    return D
```
With zeros on the diagonal, $D^{\star 2}$ allows paths of at most twice as many edges, because
$k = i$ or $k = j$ reproduces the old entries. After $t$ squarings paths of up to $2^t$ edges are
covered, and a shortest path (no negative cycles) has at most $n - 1$ edges. The loop condition
stops once $2^t \ge n - 1$.
:::
:::

:::exercise [medium] Orthogonal vectors to diameter
Write `ov_to_graph(A, B)` returning an adjacency dictionary `{vertex: set_of_neighbours}`
(undirected) for the Roditty–Vassilevska Williams graph, using vertex names `("a", t)`,
`("b", t)`, `("c", i)`, `"x"` and `"y"`. The tests compute the diameter themselves.

```python starter
def ov_to_graph(A, B):
    # your code here
    pass
```

```python tests
import random
from collections import deque
def diameter(adj):
    best = 0
    for s in adj:
        dist = {s: 0}; q = deque([s])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1; q.append(v)
        assert len(dist) == len(adj), "graph must be connected"
        best = max(best, max(dist.values()))
    return best
def ov(A, B):
    return any(all(x * y == 0 for x, y in zip(a, b)) for a in A for b in B)
r = random.Random(5)
for _ in range(60):
    d, N = r.randint(1, 6), r.randint(1, 6)
    A = [[int(r.random() < 0.6) for _ in range(d)] for _ in range(N)]
    B = [[int(r.random() < 0.6) for _ in range(d)] for _ in range(N)]
    adj = ov_to_graph(A, B)
    for u in adj:
        for v in adj[u]:
            assert u in adj[v], "the graph must be undirected"
    assert diameter(adj) == (3 if ov(A, B) else 2), (A, B)
```

:::hint
Write a small helper `add(u, v)` that inserts both directions into a `defaultdict(set)`. Then
follow the four edge rules from the proof literally.
:::

:::solution
```python
from collections import defaultdict

def ov_to_graph(A, B):
    adj = defaultdict(set)
    def add(u, v):
        adj[u].add(v); adj[v].add(u)
    d = len(A[0])
    add("x", "y")
    for i in range(d):
        add("x", ("c", i)); add("y", ("c", i))
    for t, a in enumerate(A):
        add("x", ("a", t))
        for i in range(d):
            if a[i]:
                add(("a", t), ("c", i))
    for t, b in enumerate(B):
        add("y", ("b", t))
        for i in range(d):
            if b[i]:
                add(("b", t), ("c", i))
    return dict(adj)
```
The proof's case analysis shows every pair except $(a, b)$ is within distance 2, and $(a, b)$
is at distance 2 exactly when they share a coordinate with two 1s. The edge $x$–$y$ guarantees
distance 3 otherwise, so the graph is connected and the diameter is 2 or 3. The size is $O(Nd)$,
which is what makes the reduction fine-grained.
:::
:::

:::exercise [medium] Negative triangles through a product
Write `negative_triangle(W)` that takes a symmetric list-of-lists weight matrix (diagonal
ignored) and returns a triple `(i, j, k)` of distinct vertices with $W_{ij} + W_{jk} + W_{ki} <
0$, or `None`. Use one min-plus product (keep track of the minimising $k$), not a triple loop
over all triangles in the final check.

```python starter
def negative_triangle(W):
    # your code here
    pass
```

```python tests
import random
from itertools import combinations
r = random.Random(6)
for _ in range(80):
    n = r.randint(1, 9)
    W = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            W[i][j] = W[j][i] = r.randint(-5, 12)
    brute = any(W[i][j] + W[j][k] + W[k][i] < 0 for i, j, k in combinations(range(n), 3))
    res = negative_triangle(W)
    if brute:
        assert res is not None, W
        i, j, k = res
        assert len({i, j, k}) == 3 and W[i][j] + W[j][k] + W[k][i] < 0, (W, res)
    else:
        assert res is None, (W, res)
```

:::hint
Compute, for each pair $(i, j)$ with $i \ne j$, the minimum of $W_{ik} + W_{kj}$ over $k \notin
\{i, j\}$ together with the arg-min. Then test whether that minimum plus $W_{ji}$ is negative.
:::

:::solution
```python
def negative_triangle(W):
    n = len(W)
    INF = float("inf")
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            best, arg = INF, None
            for k in range(n):
                if k != i and k != j and W[i][k] + W[k][j] < best:
                    best, arg = W[i][k] + W[k][j], k
            if arg is not None and best + W[j][i] < 0:
                return (i, arg, j)
    return None
```
The inner minimisation over $k$ for all pairs $(i, j)$ *is* a min-plus product (with the
diagonal excluded), so the algorithm makes exactly one product and then an $O(n^2)$ scan. The
triple returned is $(i, k, j)$, whose weight is $W_{ik} + W_{kj} + W_{ji}$, the quantity we
tested. In a fast implementation the product would be replaced by any subcubic min-plus
algorithm, which is the easy direction of the equivalence.
:::
:::

:::exercise [hard] Min-plus product from an all-pairs oracle
You are given an oracle `apnt(A, B, T)` that returns an $n \times n$ Boolean matrix whose
$(i, j)$ entry is `True` iff $\min_k (A_{ik} + B_{kj}) \le T_{ij}$. Write
`min_plus_by_search(A, B, apnt, lo, hi)` that computes the min-plus product of integer matrices
whose products all lie in `[lo, hi]`, using at most $\lceil\log_2(hi - lo + 1)\rceil + 1$
oracle calls, all pairs searched simultaneously.

```python starter
def min_plus_by_search(A, B, apnt, lo, hi):
    # your code here
    pass
```

```python tests
import random, math
calls = [0]
def apnt(A, B, T):
    calls[0] += 1
    n, m = len(A), len(B)
    return [[min(A[i][k] + B[k][j] for k in range(m)) <= T[i][j] for j in range(len(B[0]))] for i in range(n)]
r = random.Random(8)
for _ in range(40):
    n = r.randint(1, 6)
    A = [[r.randint(-50, 50) for _ in range(n)] for _ in range(n)]
    B = [[r.randint(-50, 50) for _ in range(n)] for _ in range(n)]
    calls[0] = 0
    C = min_plus_by_search(A, B, apnt, -100, 100)
    exact = [[min(A[i][k] + B[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    assert C == exact, (A, B, C)
    assert calls[0] <= math.ceil(math.log2(201)) + 1, f"{calls[0]} oracle calls is too many"
```

:::hint
Keep matrices `L` and `H` of lower and upper bounds, initially `lo` and `hi` everywhere. In each
round, query with `T = (L + H) // 2` entrywise. Where the answer is `True`, the product is at
most `T`, so set `H = T`; otherwise set `L = T + 1`. Stop when every interval has length 1.
:::

:::solution
```python
def min_plus_by_search(A, B, apnt, lo, hi):
    n, p = len(A), len(B[0])
    L = [[lo] * p for _ in range(n)]
    H = [[hi] * p for _ in range(n)]
    while any(L[i][j] < H[i][j] for i in range(n) for j in range(p)):
        T = [[(L[i][j] + H[i][j]) // 2 for j in range(p)] for i in range(n)]
        ans = apnt(A, B, T)
        for i in range(n):
            for j in range(p):
                if L[i][j] < H[i][j]:
                    if ans[i][j]:
                        H[i][j] = T[i][j]
                    else:
                        L[i][j] = T[i][j] + 1
    return L
```
Each interval $[L_{ij}, H_{ij}]$ always contains the true value: `True` means the value is at
most $T_{ij}$, `False` means it exceeds $T_{ij}$. Every round at least halves every interval
that is not yet a point (its length $\ell$ becomes at most $\lceil \ell/2\rceil$), so after
$\lceil\log_2(hi - lo + 1)\rceil$ rounds every interval is a point. This is Step 2 of the
subcubic equivalence: $O(\log M)$ calls to an all-pairs negative-triangle solver compute the
whole product, because all $n^2$ binary searches share each call.
:::
:::

:::exercise [hard] Four Russians for Boolean matrix multiplication
Write `bmm_four_russians(A, B, t)` multiplying $n \times n$ Boolean matrices given as lists of
0/1 lists. Represent each row of $B$ as a Python integer bitmask. Split the rows of $B$ into
groups of $t$; for each group precompute the OR of every subset of its rows (a table of $2^t$
bitmasks, built incrementally); then for each row of $A$ look up its $t$ bits in each group.
Return the product as a list of 0/1 lists.

```python starter
def bmm_four_russians(A, B, t):
    # your code here
    pass
```

```python tests
import random
import numpy as np
r = random.Random(9)
for _ in range(40):
    n = r.randint(1, 20)
    t = r.randint(1, 5)
    A = [[int(r.random() < 0.2) for _ in range(n)] for _ in range(n)]
    B = [[int(r.random() < 0.2) for _ in range(n)] for _ in range(n)]
    want = ((np.array(A) @ np.array(B)) > 0).astype(int).tolist()
    assert bmm_four_russians(A, B, t) == want, (n, t)
```

:::hint
Row $i$ of the product is the OR of the rows $B_k$ with $A_{ik} = 1$. Within one group of rows
$g t, \dots, g t + t - 1$, the bits $A_{i,gt}, \dots, A_{i,gt+t-1}$ form an index $s$ into the
group's table, and `table[s]` is the OR of exactly the right rows. Build the table with
`table[s] = table[s & (s - 1)] | row[lowest set bit of s]`.
:::

:::solution
```python
def bmm_four_russians(A, B, t):
    n = len(A)
    rows = [sum(bit << j for j, bit in enumerate(Bk)) for Bk in B]
    out = [0] * n
    for g in range(0, n, t):
        group = rows[g:g + t]
        size = len(group)
        table = [0] * (1 << size)
        for s in range(1, 1 << size):
            low = (s & -s).bit_length() - 1
            table[s] = table[s & (s - 1)] | group[low]
        for i in range(n):
            s = 0
            for b in range(size):
                if A[i][g + b]:
                    s |= 1 << b
            out[i] |= table[s]
    return [[(out[i] >> j) & 1 for j in range(n)] for i in range(n)]
```
Each table costs $2^t$ word-operations on $n$-bit rows and each row of $A$ makes one lookup per
group. With $t = \log_2 n$ there are $n/\log n$ groups, each with an $O(n)$-entry table, and
the lookups cost $n \cdot n/\log n$ bitmask ORs of $n$ bits, i.e. $O(n^3/\log^2 n)$ on a word
RAM with $\log n$-bit words. That is the classic **log shaving**: a polylogarithmic gain that
fine-grained complexity says cannot be pushed to a polynomial one combinatorially (conjectured).
The incremental table uses `s & (s - 1)` (clear the lowest set bit) so each entry costs one OR.
:::
:::

:::summary
- Fine-grained complexity relates exact polynomial exponents of problems in P through fine-grained reductions, because unconditional superlinear lower bounds are out of reach.
- Three hypotheses carry the field: SETH (via orthogonal vectors), 3SUM and APSP. All are conjectured; their mutual relationship is open, and NSETH would rule out deterministic reductions from SETH to the other two.
- Reductions are small gadget constructions: OV to diameter 2-versus-3 shows that a $(\frac32 - \varepsilon)$-approximation of sparse-graph diameter in truly subquadratic time would refute SETH; $a \mapsto (a, a^3)$ shows 3SUM-hardness of collinearity.
- APSP, min-plus product and negative-triangle detection are subcubically equivalent: block splitting turns detection into all-pairs answers, and parallel binary search turns bits into distances.
- The best algorithms save subpolynomial factors ($2^{\Omega(\sqrt{\log n})}$ for APSP, polylogs for 3SUM and edit distance), and shaving very many logs from edit distance would itself prove circuit lower bounds.
- Current frontiers: links between the hypotheses, dynamic lower bounds from OMv, the time–approximation trade-off for problems like diameter and edit distance, and a precise theory of "combinatorial" algorithms.
:::
