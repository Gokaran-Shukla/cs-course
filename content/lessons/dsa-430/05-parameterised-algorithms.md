---
title: "Parameterised algorithms"
minutes: 110
objectives:
  - "Define fixed-parameter tractability and distinguish FPT from XP running times"
  - "Design bounded search tree algorithms and compute their branching numbers"
  - "Build kernels, including Buss's kernel for vertex cover, and explain why kernels characterise FPT"
  - "Use colour coding to find paths of length k and dynamic programming over trees and tree decompositions"
  - "Explain W[1]-hardness, the (Strong) Exponential Time Hypothesis and fine-grained reductions such as SAT to orthogonal vectors"
---

A biologist wants to know whether at most 12 proteins can be removed from an interaction
network of 50,000 proteins so that no two remaining proteins conflict: a vertex cover of size
12. Vertex cover is NP-hard, so is the request hopeless? Trying all $\binom{50000}{12}
\approx 10^{48}$ subsets certainly is. But the NP-hardness proof builds instances where the
answer $k$ is *large*, around $n/2$. When $k$ is small, there is an algorithm running in time
about $1.28^k \cdot n$: for $k = 12$ that is under a second. **Parameterised algorithms** make
this precise. Instead of measuring running time by the input size $n$ alone, we measure it by
$n$ *and* a **parameter** $k$, and we confine the exponential explosion to $k$. This lesson
gives the main design techniques and then the theory that says when they must fail, including
the fine-grained conjectures that explain why some polynomial algorithms, like quadratic edit
distance, have not been improved in fifty years.

## Fixed-parameter tractability

A **parameterised problem** is a decision problem whose instances come with an integer
**parameter** $k$: the solution size, the treewidth of the graph, the number of colours, the
length of a path. It is **fixed-parameter tractable** (FPT) if it can be solved in time
$$f(k) \cdot n^{O(1)}$$
for some computable function $f$, where the degree of the polynomial does not depend on $k$.
It is in **XP** if it can be solved in time $n^{f(k)}$. Both are polynomial for each fixed $k$,
but they are worlds apart: $2^k n$ is fast for $k = 40$ and $n = 10^6$, while $n^k$ is
impossible for $k = 5$.

| problem (parameter $k$) | obvious algorithm | best kind known |
|---|---|---|
| vertex cover of size $k$ | $n^k$ (try all $k$-sets) | FPT, $1.2738^k + kn$ |
| path on $k$ vertices | $n^k$ | FPT, $2^{O(k)} n^{O(1)}$ |
| independent set or clique of size $k$ | $n^k$ | XP only (W[1]-hard) |
| dominating set of size $k$ | $n^{k+1}$ | XP only (W[2]-hard) |
| graph colouring with $k = 3$ colours | | not even XP unless P = NP |

The last row shows that the choice of parameter matters: with the number of colours as
parameter, 3-colouring is NP-hard already for $k = 3$, so it is not FPT (unless P = NP).

## Bounded search trees

**Branching** solves a problem by trying a few options, each of which makes progress on the
parameter, and recursing. For vertex cover: pick any edge $uv$. Every cover contains $u$ or
$v$, so either delete $u$ and look for a cover of size $k - 1$, or delete $v$ and do the same.

:::theorem Vertex cover in $O(2^k \cdot m)$
The branching algorithm decides whether a graph with $m$ edges has a vertex cover of size at
most $k$ in time $O(2^k m)$.
:::

:::proof
*Correctness.* If a cover $C$ of size at most $k$ exists, it contains $u$ or $v$; in the
corresponding branch, $C$ minus that vertex covers the remaining graph with at most $k - 1$
vertices. Conversely a cover found in a branch plus the deleted vertex covers the graph.
*Time.* The recursion tree is binary and has depth at most $k$ (each level reduces $k$; at
$k = 0$ we just check whether edges remain), so it has at most $2^{k+1}$ nodes, each doing
$O(m)$ work. $\blacksquare$
:::

The running time of a branching algorithm is governed by its **branching vector**. If a rule
branches into cases reducing $k$ by $t_1, \dots, t_r$, the number of leaves satisfies $T(k) \le
T(k - t_1) + \dots + T(k - t_r)$, whose solution is $T(k) = O(\lambda^k)$ where $\lambda$, the
**branching number**, is the unique root greater than 1 of
$$\sum_{i=1}^r \lambda^{-t_i} = 1.$$
For $(1, 1)$, $\lambda = 2$. Better rules give smaller $\lambda$:

* If every vertex has degree at most 2, the graph is a disjoint union of paths and cycles:
  solve it directly (a path on $p$ vertices needs $\lfloor p/2 \rfloor$, a cycle on $p$ needs
  $\lceil p/2 \rceil$).
* Otherwise pick $v$ with degree $d \ge 3$. Either $v$ is in the cover ($k - 1$), or it is not,
  and then *all* $d \ge 3$ neighbours are ($k - d \le k - 3$). The vector $(1, 3)$ gives
  $\lambda \approx 1.4656$.

Careful case analysis has pushed this to $1.2738^k$ (Chen, Kanj and Xia, 2010).

```python run
def branching_number(vec, lo=1.0, hi=10.0):
    f = lambda x: sum(x ** (-t) for t in vec) - 1        # decreasing for x > 1
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return lo

for vec in [(1, 1), (1, 2), (1, 3), (1, 4), (2, 2, 3)]:
    lam = branching_number(vec)
    print(f"branching vector {vec}: lambda = {lam:.4f},  lambda^30 = {lam ** 30:.3g}")
```

:::example The degree-3 rule, implemented and checked
**Problem.** Implement the improved branching algorithm and check it against brute force on
random graphs; count recursive calls for both rules.

**Plan.** Represent the graph as a dict of neighbour sets. Handle maximum degree at most 2
directly by walking each component.

**Solution.**

```python run
from itertools import combinations
import random

def neighbours(n, edges):
    N = {v: set() for v in range(n)}
    for u, v in edges:
        N[u].add(v); N[v].add(u)
    return N

def remove(N, vs):
    M = {u: set(nb) - vs for u, nb in N.items() if u not in vs}
    return M

def cover_low_degree(N):
    """Exact minimum cover when every degree is at most 2 (paths and cycles)."""
    seen, total = set(), 0
    for s in N:
        if s in seen or not N[s]:
            continue
        comp, stack = [], [s]
        seen.add(s)
        while stack:
            u = stack.pop(); comp.append(u)
            for w in N[u]:
                if w not in seen:
                    seen.add(w); stack.append(w)
        edges = sum(len(N[u]) for u in comp) // 2
        p = len(comp)
        total += (p + 1) // 2 if edges == p else p // 2       # cycle or path
    return total

calls = 0
def vc_improved(N, k):
    global calls
    calls += 1
    if k < 0:
        return False
    v = max(N, key=lambda u: len(N[u]), default=None)
    if v is None or not N[v]:
        return True
    if len(N[v]) <= 2:
        return cover_low_degree(N) <= k
    return vc_improved(remove(N, {v}), k - 1) or vc_improved(remove(N, set(N[v])), k - len(N[v]))

calls2 = 0
def vc_simple(N, k):
    global calls2
    calls2 += 1
    e = next(((u, w) for u in N for w in N[u]), None)
    if e is None:
        return True
    if k == 0:
        return False
    return vc_simple(remove(N, {e[0]}), k - 1) or vc_simple(remove(N, {e[1]}), k - 1)

def brute(n, edges, k):
    return any(all(u in S or v in S for u, v in edges)
               for r in range(k + 1) for S in combinations(range(n), r))

rng = random.Random(0)
for trial in range(200):
    n = rng.randint(1, 9)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.35]
    k = rng.randint(0, 5)
    N = neighbours(n, edges)
    assert vc_improved(N, k) == vc_simple(N, k) == brute(n, edges, k)
print("all 200 random instances agree with brute force")
print("recursive calls: simple", calls2, " improved", calls)
```

1. `vc_improved` branches on a vertex of maximum degree; when that degree is at most 2 it
   switches to the exact path-and-cycle count.
2. In the second branch all neighbours go into the cover, reducing $k$ by the degree.
3. The assertions compare both algorithms with exhaustive search.

**Check.** All instances agree, and the improved rule makes noticeably fewer calls, as
$1.47^k$ versus $2^k$ predicts.
:::

## Kernelisation

A **kernelisation** is a polynomial-time algorithm that maps an instance $(x, k)$ to an
equivalent instance $(x', k')$ (same yes/no answer) with $|x'| + k' \le g(k)$ for some function
$g$, the **kernel size**. It is a mathematical model of *preprocessing*: shrink the instance
provably before running anything expensive.

**Buss's kernel for vertex cover.** Two rules, applied while possible:

1. A vertex of degree more than $k$ must be in every cover of size at most $k$ (otherwise all
   its more than $k$ neighbours would be). Take it: delete it and decrease $k$.
2. Delete isolated vertices.

:::theorem Buss's kernel
After the rules, if the graph has more than $k^2$ edges, the answer is no; otherwise it has at
most $k^2$ edges and at most $2k^2$ vertices.
:::

:::proof
After rule 1 every degree is at most $k$, so $k$ vertices cover at most $k \cdot k$ edges.
More than $k^2$ edges cannot be covered. After rule 2 every vertex has an edge, and $k^2$ edges
have at most $2k^2$ endpoints. $\blacksquare$
:::

Combine kernel and branching: kernelise in $O(n + m)$, then branch on a graph with $O(k^2)$
edges: $O(n + m + 1.47^k k^2)$. Kernels are not a trick special to vertex cover:

:::theorem Kernels characterise FPT
A decidable parameterised problem is FPT if and only if it has a kernel.
:::

:::proof
($\Leftarrow$) Kernelise in polynomial time, then solve the kernel, of size $g(k)$, by any
algorithm: time $n^{O(1)} + h(g(k))$. ($\Rightarrow$) Suppose an algorithm runs in $f(k)n^c$.
If $n \ge f(k)$, run it: time $n^{c+1}$, polynomial, and output a trivial yes- or no-instance of
constant size. Otherwise $n < f(k)$ and the instance itself is a kernel of size $f(k)$.
$\blacksquare$
:::

The interesting question is therefore the *size* of the kernel. Vertex cover has a kernel with
$2k$ vertices from the LP relaxation (Nemhauser and Trotter: the half-integral LP solution
tells you vertices that may safely be taken or discarded), and under standard complexity
assumptions no kernel with $O(k^{2-\varepsilon})$ *edges* exists (Dell and van Melkebeek). Some
FPT problems, such as the $k$-path problem, provably have no polynomial-size kernel unless the
polynomial hierarchy collapses.

:::example Buss's rules on a star with extra edges
**Problem.** Graph: centre $c$ joined to vertices $1, \dots, 6$, plus edges $12$, $34$, $56$,
$78$. Is there a vertex cover of size $k = 4$?

**Plan.** Apply rule 1, then check the edge bound, then finish by hand.

**Solution.**

1. $\deg(c) = 6 > 4$: $c$ goes into the cover, $k$ becomes 3. Remaining edges: $12, 34, 56,
   78$.
2. All degrees are now at most 1; delete isolated vertices. There are 4 edges $\le k^2 = 9$, so
   the kernel survives.
3. The four remaining edges are disjoint, so they need 4 vertices, but $k = 3$. The answer is
   **no**.

**Check.** Any cover of the original graph without $c$ needs all six leaves $1, \dots, 6$ plus
one of $7, 8$: size 7. With $c$, it needs one vertex per edge $12, 34, 56, 78$: total 5. So the
minimum is 5 and the answer for $k = 4$ is indeed no.
:::

## Colour coding: finding long paths

Is there a simple path on $k$ vertices? For $k = n$ this is Hamiltonian path, NP-complete. The
**colour coding** technique of Alon, Yuster and Zwick (1995) gives an FPT algorithm.

1. Colour every vertex independently and uniformly with one of $k$ colours.
2. Look for a **colourful** path: one whose $k$ vertices have distinct colours (so it is
   automatically simple). Dynamic programming: $D[S][v]$ is true if some colourful path uses
   exactly the colour set $S$ and ends at $v$. Then $D[\{c(v)\}][v]$ is true, and
   $D[S][v] = \bigvee_{u \in N(v)} D[S \setminus \{c(v)\}][u]$ when $c(v) \in S$. Answer yes if
   some $D[[k]][v]$ is true. Time $O(2^k k\, m)$.
3. Repeat with fresh colourings.

:::theorem Colour coding
If a path on $k$ vertices exists, one random colouring makes it colourful with probability
$k!/k^k > e^{-k}$. Hence $\lceil e^k \ln(1/\delta)\rceil$ repetitions find a path with
probability at least $1 - \delta$, in total time $O\bigl((2e)^k k\, m\log(1/\delta)\bigr)$.
:::

:::proof
Fix one such path. Its $k$ vertices receive $k^k$ equally likely colourings, of which $k!$ are
bijections onto the colours, so the probability is $k!/k^k$, and $k! > (k/e)^k$ by Stirling's
bound. Each repetition fails independently with probability at most $1 - e^{-k}$; after $t =
e^k\ln(1/\delta)$ repetitions, $(1 - e^{-k})^t \le e^{-t e^{-k}} = \delta$. A colourful path is
always a real path, so a "yes" is never wrong. $\blacksquare$
:::

The algorithm has **one-sided error** and can be derandomised with families of perfect hash
functions at cost $2^{O(k)}\log n$. The same idea finds any fixed pattern of bounded treewidth
inside a large graph, which is how subgraph-counting tools for biological networks work. Faster
algebraic methods (Koutis; Williams; Björklund's determinant sums) reach $1.66^k$ for undirected
graphs.

```python run
import math, random
from itertools import permutations

def colourful_path(n, adj, k, colour):
    D = {}                                     # (colour set bitmask, v) reachable?
    layer = {(1 << colour[v], v) for v in range(n)}
    for size in range(2, k + 1):
        nxt = set()
        for S, u in layer:
            for v in adj[u]:
                c = 1 << colour[v]
                if not S & c:
                    nxt.add((S | c, v))
        layer = nxt
    return bool(layer)

def has_k_path(n, edges, k, rng, delta=1e-3):
    if k <= 1:
        return n >= k
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v); adj[v].append(u)
    for _ in range(math.ceil(math.e ** k * math.log(1 / delta))):
        colour = [rng.randrange(k) for _ in range(n)]
        if colourful_path(n, adj, k, colour):
            return True
    return False

def brute(n, edges, k):
    E = set(edges) | {(v, u) for u, v in edges}
    return any(all((p[i], p[i + 1]) in E for i in range(k - 1)) for p in permutations(range(n), k))

rng = random.Random(1)
agree = 0
for trial in range(60):
    n = rng.randint(2, 7)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.3]
    k = rng.randint(2, 5)
    agree += has_k_path(n, edges, k, rng) == brute(n, edges, k)
print("agreement with brute force:", agree, "/ 60")
```

## Dynamic programming on trees and tree decompositions

Many NP-hard graph problems are easy on trees. **Maximum-weight independent set** on a tree:
root it, and for each vertex $v$ compute $\mathrm{in}(v)$, the best weight in $v$'s subtree with
$v$ chosen, and $\mathrm{out}(v)$, with $v$ not chosen:
$$\mathrm{in}(v) = w_v + \sum_{c} \mathrm{out}(c), \qquad \mathrm{out}(v) = \sum_c
\max\bigl(\mathrm{in}(c), \mathrm{out}(c)\bigr),$$
over the children $c$. One pass, $O(n)$.

**Treewidth** measures how tree-like a graph is. A **tree decomposition** of $G$ is a tree whose
nodes carry **bags** (sets of vertices) such that every vertex lies in some bag, every edge has
both endpoints in some bag, and the bags containing any one vertex form a connected subtree. Its
**width** is the largest bag size minus one, and the **treewidth** $\mathrm{tw}(G)$ is the least
width of a decomposition. Trees have treewidth 1, cycles 2, a $k \times k$ grid $k$, the complete
graph $K_n$ treewidth $n - 1$.

The tree DP generalises: instead of "is $v$ in or out", keep a table indexed by the subsets of
each bag that are independent: $2^{t+1}$ entries for width $t$. Independent set, vertex cover,
dominating set, 3-colouring and Hamiltonian cycle are all FPT parameterised by treewidth.
**Courcelle's theorem** (1990) says this is no accident: every graph property expressible in
**monadic second-order logic** (quantifying over vertices, edges, and sets of them) can be decided
in time $f(t, \varphi) \cdot n$ on graphs of treewidth $t$. Bodlaender's algorithm finds a
decomposition of width $t$ in $f(t)\cdot n$ time when one exists. Planar graphs have treewidth
$O(\sqrt n)$, and the theory of **bidimensionality** turns this into $2^{O(\sqrt k)}n^{O(1)}$
algorithms for planar vertex cover, dominating set and more.

## Lower bounds: W[1], ETH and fine-grained complexity

Why do clique and independent set resist every FPT technique? A **parameterised reduction** maps
$(x, k)$ to $(x', k')$ in time $f(k)n^{O(1)}$ with $k' \le g(k)$; FPT is closed under them. The
class **W[1]** consists of problems reducible to $k$-Clique, and $k$-Clique is **W[1]-complete**.
The standard assumption FPT $\ne$ W[1] plays the role of P $\ne$ NP: a W[1]-hard problem is
believed not FPT. Independent set ($k$-Clique in the complement) is W[1]-complete; dominating set
is even W[2]-complete.

Sharper statements come from hypotheses about SAT.

* The **Exponential Time Hypothesis** (ETH; Impagliazzo and Paturi, 2001): there is $\delta > 0$
  such that 3-SAT on $n$ variables needs time $2^{\delta n}$.
* The **Strong ETH** (SETH): for every $\varepsilon > 0$ there is a $k$ such that $k$-SAT cannot be
  solved in time $2^{(1-\varepsilon)n}$. Informally, brute force over assignments is essentially
  optimal for CNF-SAT.

Under ETH, vertex cover has no $2^{o(k)}n^{O(1)}$ algorithm and $k$-Clique has no $f(k)n^{o(k)}$
algorithm (Chen and co-authors, 2006): the trivial $n^k$ is optimal up to the constant in the
exponent. This is how parameterised complexity gives *tight* bounds.

**Fine-grained complexity** applies the same idea inside P. In **orthogonal vectors** (OV) you
are given two lists $A$, $B$ of $N$ vectors in $\{0, 1\}^d$, and you ask whether some $a \in A$,
$b \in B$ have $a \cdot b = 0$. Checking all pairs takes $O(N^2 d)$.

:::theorem SETH implies no truly subquadratic OV (Williams, 2005)
If OV can be solved in time $O(N^{2-\varepsilon}\,\mathrm{poly}(d))$ for some $\varepsilon > 0$,
then CNF-SAT with $n$ variables and $m$ clauses can be solved in time $2^{(1-\varepsilon/2)n}
\mathrm{poly}(m)$, contradicting SETH.
:::

:::proof
Split the variables into halves $V_1, V_2$ of size $n/2$. For each of the $N = 2^{n/2}$
assignments $\alpha$ of $V_1$, build $a_\alpha \in \{0,1\}^m$ with $a_\alpha[j] = 0$ if $\alpha$
already satisfies clause $j$ and 1 otherwise; build $b_\beta$ for assignments $\beta$ of $V_2$ the
same way. Then $a_\alpha \cdot b_\beta = 0$ if and only if every clause is satisfied by $\alpha$
or by $\beta$, that is, if and only if $\alpha \cup \beta$ satisfies the formula. Building the
vectors takes $O(N m n)$ time and the OV algorithm takes $O(N^{2-\varepsilon}\mathrm{poly}(m)) =
O(2^{(1-\varepsilon/2)n}\mathrm{poly}(m))$. (To contradict SETH one also needs $m$ small; the
**sparsification lemma** of Impagliazzo, Paturi and Zane reduces $k$-SAT to instances with
$O(n)$ clauses.) $\blacksquare$
:::

From OV, reductions show that **edit distance** (Backurs and Indyk, 2015), **longest common
subsequence** (Abboud, Backurs and Vassilevska Williams; Bringmann and Künnemann, 2015) and
**Fréchet distance** (Bringmann, 2014) have no $O(n^{2-\varepsilon})$ algorithms under SETH.
That is a satisfying explanation for why dsa-231's quadratic DP for edit distance has never been
beaten by a polynomial factor. Two other hypotheses anchor the field: **3SUM** (no
$O(n^{2-\varepsilon})$ algorithm decides whether three of $n$ integers sum to zero), which
explains quadratic barriers in computational geometry, and **APSP** (no $O(n^{3-\varepsilon})$
all-pairs shortest paths), which Vassilevska Williams and Williams showed equivalent to finding a
negative-weight triangle. Level 5's module dsa-530 opens with this theory.

:::example SAT to OV on a small formula
**Problem.** Reduce $(x_1 \lor x_3) \land (\lnot x_1 \lor x_2) \land (\lnot x_2 \lor \lnot x_4)$
to OV and confirm the answers agree.

**Plan.** $V_1 = \{x_1, x_2\}$, $V_2 = \{x_3, x_4\}$; build four vectors per side of dimension 3.

**Solution.**

```python run
from itertools import product

clauses = [[1, 3], [-1, 2], [-2, -4]]          # 3 means x3, -2 means NOT x2
n = 4
V1, V2 = [1, 2], [3, 4]

def vectors(side):
    out = {}
    for bits in product([False, True], repeat=len(side)):
        val = dict(zip(side, bits))
        out[bits] = [0 if any(abs(l) in val and val[abs(l)] == (l > 0) for l in c) else 1
                     for c in clauses]
    return out

A, B = vectors(V1), vectors(V2)
for bits, a in A.items():
    print("x1,x2 =", bits, "->", a)
pairs = [(p, q) for p, a in A.items() for q, b in B.items()
         if sum(x * y for x, y in zip(a, b)) == 0]
print("orthogonal pairs (x1,x2 | x3,x4):", pairs)
sat = [bits for bits in product([False, True], repeat=n)
       if all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in clauses)]
print("satisfying assignments by brute force:", len(sat), " OV pairs:", len(pairs))
```

1. Each vector has a 1 exactly where its half-assignment leaves the clause unsatisfied.
2. A pair is orthogonal when no clause is left unsatisfied by both halves.

**Check.** The number of orthogonal pairs equals the number of satisfying assignments, because
each satisfying assignment splits uniquely into its two halves.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Calling $n^k$ FPT.** FPT requires the exponent of $n$ to be independent of $k$. $O(n^k)$ is
   XP; that is what makes clique different from vertex cover.
2. **Branching that does not decrease the parameter.** Every branch must reduce $k$ (or
   another measure bounded by a function of $k$); otherwise the search tree is not bounded.
3. **Kernel rules that change the answer.** Each reduction rule must be *safe*: the new instance
   is a yes-instance exactly when the old one is. Prove it, and test it against brute force, as
   the exercises do.
4. **Forgetting the no-answer of a kernel.** Buss's kernel must *reject* when more than $k^2$
   edges remain; returning the large graph violates the size bound.
5. **Expecting colour coding to give false positives.** It cannot: a colourful path is a path.
   Its error is one-sided, so a "no" is only probably correct.
6. **Misreading conditional lower bounds.** "No $O(n^{2-\varepsilon})$ edit distance under SETH"
   rules out polynomial speed-ups only; log-factor improvements (like the Four Russians
   $O(n^2/\log^2 n)$) remain possible, and the result says nothing if SETH is false.
:::

:::quiz Quick check
- q: "Which running time is FPT in the parameter $k$?"
  options: ["$O(3^k \\cdot n^2)$", "$O(n^{k})$", "$O(n^{\\sqrt k})$", "$O(2^n k)$"]
  answer: A
  solution: |
    1. FPT means $f(k) \\cdot n^{c}$ with $c$ independent of $k$.
    2. $3^k n^2$ has that form with $f(k) = 3^k$, $c = 2$: **A**.
    3. B and C have exponents of $n$ that grow with $k$ (they are XP). D is exponential in $n$, not FPT.
- q: "A branching rule creates two branches reducing $k$ by 1 and by 2. What is its branching number?"
  options: ["The golden ratio, about 1.618", "2", "1.4656", "1.5"]
  answer: A
  solution: |
    1. Solve $\\lambda^{-1} + \\lambda^{-2} = 1$, i.e. $\\lambda^2 = \\lambda + 1$.
    2. The root greater than 1 is $(1 + \\sqrt5)/2 \\approx 1.618$: **A**, the Fibonacci recurrence.
    3. B is for $(1, 1)$; C is for $(1, 3)$; D is not a root of this equation.
- q: "After Buss's rules with $k = 10$, the graph has 140 edges. What follows?"
  options: ["There is no vertex cover of size 10", "There is a vertex cover of size 10", "Run the branching algorithm on the 140 edges", "Increase $k$ to 12"]
  answer: A
  solution: |
    1. After rule 1 every degree is at most $k = 10$, so 10 vertices cover at most 100 edges.
    2. 140 > 100, so the answer is no: **A**.
    3. B is the opposite; C wastes time (the kernel already decided); D changes the question.
- q: "Which statements are true? Select all that apply."
  type: multi
  options: ["Every decidable FPT problem has a kernel", "Colour coding may wrongly report a path that does not exist", "Under SETH, orthogonal vectors has no $O(N^{2-\\varepsilon}\\,\\mathrm{poly}(d))$ algorithm", "$k$-Clique is believed not to be FPT"]
  answer: [A, C, D]
  solution: |
    1. A is the kernel characterisation theorem.
    2. B is false: a colourful path is a real simple path; colour coding errs only by missing paths.
    3. C is Williams' reduction from CNF-SAT.
    4. D: $k$-Clique is W[1]-complete and FPT $\\ne$ W[1] is the standard assumption.
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] Branching for vertex cover
Write `vc_at_most(edges, k)` that returns `True` if the graph given by an edge list has a vertex
cover of size at most `k`, using the two-way branching on an edge.

```python starter
def vc_at_most(edges, k):
    # your code here
    pass
```

```python tests
import random
from itertools import combinations
def _brute(n, E, k):
    return any(all(u in S or v in S for u, v in E) for r in range(min(k, n) + 1) for S in combinations(range(n), r))
assert vc_at_most([], 0)
assert not vc_at_most([(0, 1)], 0)
assert vc_at_most([(0, 1), (1, 2), (2, 0)], 2) and not vc_at_most([(0, 1), (1, 2), (2, 0)], 1)
r = random.Random(3)
for _ in range(150):
    n = r.randint(1, 9)
    E = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < 0.4]
    k = r.randint(0, 6)
    assert vc_at_most(E, k) == _brute(n, E, k), (E, k)
```

:::solution
```python
def vc_at_most(edges, k):
    if not edges:
        return True
    if k == 0:
        return False
    u, v = edges[0]
    return (vc_at_most([e for e in edges if u not in e], k - 1) or
            vc_at_most([e for e in edges if v not in e], k - 1))
```
Removing a vertex means removing every edge it covers. The recursion depth is at most $k$ and
each level filters the edge list in $O(m)$, so the time is $O(2^k m)$.
:::
:::

:::exercise [easy] Branching numbers
Write `branching_number(vec)` returning the root $\lambda > 1$ of $\sum_i \lambda^{-t_i} = 1$ to
within $10^{-9}$, for a tuple of positive integers with at least two entries.

```python starter
def branching_number(vec):
    # your code here
    pass
```

```python tests
assert abs(branching_number((1, 1)) - 2) < 1e-9
assert abs(branching_number((1, 2)) - (1 + 5 ** 0.5) / 2) < 1e-9
assert abs(branching_number((1, 3)) - 1.465571231876768) < 1e-9
assert abs(branching_number((1, 1, 1)) - 3) < 1e-9
assert abs(branching_number((2, 2)) - 2 ** 0.5) < 1e-9
```

:::solution
```python
def branching_number(vec):
    f = lambda x: sum(x ** (-t) for t in vec) - 1
    lo, hi = 1.0, float(len(vec)) + 1.0          # f(1) = len - 1 > 0, f(len) <= 0
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
```
$f$ is strictly decreasing for $x > 1$, positive at $x = 1$ (it equals $r - 1 \ge 1$) and at most
0 at $x = r$ (each term is at most $1/r$), so bisection on $[1, r + 1]$ converges to the unique
root. 200 halvings are far more than enough for $10^{-9}$.
:::
:::

:::exercise [medium] Buss's kernel
Write `buss_kernel(edges, k)` that applies Buss's rules and returns `None` if they prove the
answer is no, or a tuple `(kernel_edges, k2, forced)`: the remaining edges, the new parameter and
the set of vertices forced into the cover. The original instance must be a yes-instance exactly
when the kernel is (with parameter `k2`), and the kernel must have at most `k2**2` edges.

```python starter
def buss_kernel(edges, k):
    # your code here
    pass
```

```python tests
import random
from itertools import combinations
def _vc(E, k):
    V = sorted({x for e in E for x in e})
    return k >= 0 and any(all(u in S or v in S for u, v in E) for r in range(min(k, len(V)) + 1)
                          for S in combinations(V, r))
r = random.Random(5)
for _ in range(200):
    n = r.randint(1, 10)
    E = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < r.choice([0.2, 0.5, 0.8])]
    k = r.randint(0, 6)
    res = buss_kernel(E, k)
    if res is None:
        assert not _vc(E, k), "kernel said no but a cover exists"
    else:
        KE, k2, forced = res
        assert len(KE) <= k2 * k2, "kernel too large"
        assert len(forced) + k2 == k
        assert all(u in forced or v in forced or (u, v) in KE for u, v in E), "edges lost"
        assert _vc(KE, k2) == _vc(E, k), "kernel changed the answer"
```

:::hint
Loop: compute degrees of the current edge set; if some vertex has degree greater than the
current $k$, force it, delete its edges, decrease $k$ (return `None` if $k$ becomes negative), and
repeat. When no high-degree vertex is left, check the $k^2$ bound.
:::

:::solution
```python
from collections import Counter

def buss_kernel(edges, k):
    E = list(edges)
    forced = set()
    while True:
        if k < 0:
            return None
        deg = Counter(x for e in E for x in e)
        high = [v for v, d in deg.items() if d > k]
        if not high:
            break
        v = high[0]
        forced.add(v)
        E = [e for e in E if v not in e]
        k -= 1
    if len(E) > k * k:
        return None
    return E, k, forced
```
Rule 1 is safe because a vertex of degree above $k$ belongs to every cover of size at most $k$;
rule 2 (isolated vertices) is implicit, since we keep only edges. Forcing one vertex at a time and
recomputing degrees matters: after $k$ drops, vertices that had degree exactly $k$ may now exceed
the new $k$. If $k$ goes negative, more than $k$ vertices were forced: answer no.
:::
:::

:::exercise [medium] Independent sets on trees
Write `max_weight_independent_set(n, edges, w)` for a forest (an acyclic graph) on vertices
`0..n-1`, returning the maximum total weight of an independent set. Use the in/out dynamic
program without recursion (trees can be deep).

```python starter
def max_weight_independent_set(n, edges, w):
    # your code here
    pass
```

```python tests
import random
def _brute(n, E, w):
    best = 0
    for mask in range(1 << n):
        if all(not (mask >> u & 1 and mask >> v & 1) for u, v in E):
            best = max(best, sum(w[i] for i in range(n) if mask >> i & 1))
    return best
r = random.Random(7)
for _ in range(150):
    n = r.randint(1, 11)
    E = [(v, r.randrange(v)) for v in range(1, n) if r.random() < 0.85]   # a random forest
    w = [r.randint(0, 9) for _ in range(n)]
    assert max_weight_independent_set(n, E, w) == _brute(n, E, w), (n, E, w)
path = [(i, i + 1) for i in range(99999)]
assert max_weight_independent_set(100000, path, [1] * 100000) == 50000, "deep path: avoid recursion"
```

:::hint
Build adjacency lists. For each unvisited vertex, do an iterative DFS that records a parent and
an order; then process vertices in reverse order, so children are finished before parents.
:::

:::solution
```python
def max_weight_independent_set(n, edges, w):
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    parent = [-1] * n
    seen = [False] * n
    total = 0
    for root in range(n):
        if seen[root]:
            continue
        order, stack = [], [root]
        seen[root] = True
        while stack:
            u = stack.pop()
            order.append(u)
            for v in adj[u]:
                if not seen[v]:
                    seen[v] = True
                    parent[v] = u
                    stack.append(v)
        inc = {u: w[u] for u in order}
        exc = {u: 0 for u in order}
        for u in reversed(order):            # children before parents
            p = parent[u]
            if p >= 0:
                inc[p] += exc[u]
                exc[p] += max(inc[u], exc[u])
        total += max(inc[root], exc[root])
    return total
```
In DFS order every vertex appears after its parent, so the reverse order finishes children first.
Each vertex pushes its two values to its parent once: $O(n)$ overall. A recursive version would hit
Python's recursion limit on the 100,000-vertex path.
:::
:::

:::exercise [hard] Colour coding
Write `has_k_path(n, edges, k, rng)` deciding whether the undirected graph has a simple path on
`k` vertices, by colour coding with enough repetitions for failure probability at most
$10^{-4}$. Use `rng` for the colourings.

```python starter
import math

def has_k_path(n, edges, k, rng):
    # your code here
    pass
```

```python tests
import random
from itertools import permutations
def _brute(n, E, k):
    S = set(E) | {(v, u) for u, v in E}
    return any(all((p[i], p[i + 1]) in S for i in range(k - 1)) for p in permutations(range(n), k))
r = random.Random(11)
assert has_k_path(3, [], 1, r) and not has_k_path(0, [], 1, r)
assert has_k_path(4, [(0, 1), (1, 2), (2, 3)], 4, r)
assert not has_k_path(4, [(0, 1), (0, 2), (0, 3)], 4, r), "a star has no path on 4 vertices"
for _ in range(60):
    n = r.randint(2, 7)
    E = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < 0.35]
    k = r.randint(2, 5)
    assert has_k_path(n, E, k, r) == _brute(n, E, k), (n, E, k)
```

:::hint
For one colouring, grow a set of states (colour bitmask, end vertex) one vertex at a time: from
$(S, u)$ go to $(S \cup \{c(v)\}, v)$ for each neighbour $v$ whose colour is not in $S$. After
$k - 1$ extensions, any surviving state is a colourful path. Repeat $\lceil e^k
\ln(10^4)\rceil$ times. Handle $k \le 1$ separately.
:::

:::solution
```python
import math

def has_k_path(n, edges, k, rng):
    if k <= 1:
        return n >= k
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    reps = math.ceil(math.e ** k * math.log(1e4))
    for _ in range(reps):
        colour = [rng.randrange(k) for _ in range(n)]
        layer = {(1 << colour[v], v) for v in range(n)}
        for _ in range(k - 1):
            layer = {(S | (1 << colour[v]), v) for S, u in layer for v in adj[u]
                     if not S >> colour[v] & 1}
            if not layer:
                break
        if layer:
            return True
    return False
```
The set of states is exactly the table $D[S][v]$ restricted to $|S|$ equal to the current length:
at most $2^k n$ states, each extended along its edges, so one colouring costs $O(2^k m)$. A state
that survives $k - 1$ extensions witnesses $k$ distinct colours, hence $k$ distinct vertices: no
false positives. The number of repetitions makes a false negative happen with probability at most
$10^{-4}$ per call.
:::
:::

:::exercise [hard] From SAT to orthogonal vectors
Write `sat_to_ov(clauses, n)` that returns two lists `A`, `B` of 0/1 lists such that the CNF
formula (clauses as lists of non-zero integers over variables $1, \dots, n$) is satisfiable if and
only if some `a` in `A` and `b` in `B` are orthogonal. Put the first $\lfloor n/2 \rfloor$ variables
on side A. Each list must have length $2^{\text{side size}}$.

```python starter
from itertools import product

def sat_to_ov(clauses, n):
    # your code here
    pass
```

```python tests
import random
from itertools import product
def _sat(clauses, n):
    return any(all(any(b[abs(l) - 1] == (l > 0) for l in c) for c in clauses)
               for b in product([False, True], repeat=n))
r = random.Random(13)
for _ in range(120):
    n = r.randint(1, 8)
    clauses = [[v * r.choice([1, -1]) for v in r.sample(range(1, n + 1), r.randint(1, min(3, n)))]
               for _ in range(r.randint(1, 3 * n + 2))]
    A, B = sat_to_ov(clauses, n)
    assert len(A) == 2 ** (n // 2) and len(B) == 2 ** (n - n // 2)
    assert all(len(v) == len(clauses) for v in A + B)
    ov = any(sum(x * y for x, y in zip(a, b)) == 0 for a in A for b in B)
    assert ov == _sat(clauses, n), clauses
```

:::hint
For each assignment of one side's variables, put a 0 in coordinate $j$ if some literal of clause
$j$ on that side is made true, and a 1 otherwise. Literals on the other side do not count.
:::

:::solution
```python
from itertools import product

def sat_to_ov(clauses, n):
    half = n // 2
    sides = [list(range(1, half + 1)), list(range(half + 1, n + 1))]
    out = []
    for side in sides:
        vecs = []
        for bits in product([False, True], repeat=len(side)):
            val = dict(zip(side, bits))
            vecs.append([0 if any(abs(l) in val and val[abs(l)] == (l > 0) for l in c) else 1
                         for c in clauses])
        out.append(vecs)
    return out[0], out[1]
```
Coordinate $j$ of $a \cdot b$ is 1 exactly when clause $j$ is satisfied by neither half, so the
product is 0 exactly when the combined assignment satisfies every clause. Each side has $N =
2^{n/2}$ vectors of dimension $m$, so a hypothetical $O(N^{2-\varepsilon}\mathrm{poly}(m))$ OV
algorithm would solve SAT in $O(2^{(1-\varepsilon/2)n}\mathrm{poly}(m))$, which (with
sparsification) contradicts SETH. Note that the reduction itself takes only $O(N m n)$ time, so it
is "fine-grained": it preserves the exponent.
:::
:::

:::summary
- A parameterised problem is FPT if it is solvable in $f(k)\,n^{O(1)}$; XP allows $n^{f(k)}$. Which parameter you choose decides which side a problem falls on.
- Bounded search trees branch so that every branch reduces $k$; the branching number (root of $\sum\lambda^{-t_i} = 1$) gives running time $O(\lambda^k)$: $2^k$, then $1.47^k$, and $1.2738^k$ for vertex cover.
- Kernels are provable preprocessing to size $g(k)$; Buss's rules give $k^2$ edges for vertex cover, and a decidable problem is FPT exactly when it has a kernel.
- Colour coding finds $k$-vertex paths in $(2e)^k\,\mathrm{poly}(n)$ time with one-sided error; tree DPs and Courcelle's theorem make many problems FPT in treewidth.
- W[1]-hardness (for $k$-Clique and friends) and ETH show limits: under ETH, $k$-Clique needs $n^{\Omega(k)}$ and vertex cover needs $2^{\Omega(k)}$.
- Fine-grained complexity reduces SAT (SETH), 3SUM and APSP to polynomial problems: under SETH, orthogonal vectors, edit distance and LCS have no $O(n^{2-\varepsilon})$ algorithms.
:::
