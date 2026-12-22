---
title: "Sublinear and property-testing algorithms"
minutes: 170
objectives:
  - "Define property testers, query complexity, one-sided error and the distance parameter, in the array, dense-graph, bounded-degree and distribution models"
  - "Prove the correctness of the binary-search sortedness tester and the collision-based uniformity tester"
  - "Estimate the number of connected components and the weight of a minimum spanning tree in time independent of the number of edges"
  - "Explain the main structural results (graph removal lemma, regularity, monotonicity testing) with their proved, conjectured and open parts"
  - "Pick an open problem in sublinear algorithms and design a first experiment on it"
---

A social network has two billion users and two hundred billion friendships. A data scientist asks
three questions: is the graph far from bipartite? Roughly how many connected components does it
have? What is the weight of its minimum spanning tree, if edge weights are interaction
strengths? Every classical algorithm reads the whole graph, which takes hours even on a cluster.
The surprise of **sublinear algorithms** is that each question has an approximate answer computed
from a few thousand random queries, *independent of the size of the graph*. The price is that the
answers are approximate, and "far from bipartite" has to be defined carefully. This lesson builds
the theory of **property testing** from its definitions, proves several testers correct, runs
them at a scale where reading the input would be the expensive part, and ends at the open
questions about how many queries are really needed.

## Models: what can you ask, and what does "far" mean?

A sublinear algorithm does not read its input; it **queries** it. The model fixes which queries
are allowed and how distance is measured.

| Model | Input | Query | Distance between inputs |
|---|---|---|---|
| Array / function | $f: [n] \to R$ or $f: \{0,1\}^n \to \{0,1\}$ | "what is $f(x)$?" | fraction of points where they differ |
| Dense graph (Goldreich, Goldwasser and Ron, 1998) | adjacency matrix | "is $uv$ an edge?" | fraction of the $n^2$ entries that differ |
| Bounded degree (Goldreich and Ron, 1997) | adjacency lists, degree $\le d$ | "what is the $i$-th neighbour of $v$?" | fraction of the $dn$ list entries that differ |
| Distribution | a distribution $p$ on $[n]$ | "give me a sample" | total variation distance |

A **property** $\mathcal{P}$ is a set of inputs (sorted arrays, bipartite graphs, uniform
distributions). An input is **$\varepsilon$-far** from $\mathcal{P}$ if it differs from every member
of $\mathcal{P}$ in at least an $\varepsilon$ fraction (or has distance at least $\varepsilon$).

:::definition Property tester
A **tester** for $\mathcal{P}$ with **proximity parameter** $\varepsilon$ is a randomised algorithm
that, with query access to the input,

* accepts every input in $\mathcal{P}$ with probability at least $2/3$, and
* rejects every input that is $\varepsilon$-far from $\mathcal{P}$ with probability at least $2/3$.

It has **one-sided error** if it accepts inputs in $\mathcal{P}$ with probability 1. Its **query
complexity** is the number of queries, as a function of $n$ and $\varepsilon$.
:::

Inputs that are close to $\mathcal{P}$ but not in it may be accepted or rejected: the tester
promises nothing about them. This gap is what makes constant-query testers possible, and it is the
same gap that makes PCPs work. In fact the founding papers were PCP papers: Blum, Luby and
Rubinfeld's linearity test ("Self-testing/correcting with applications to numerical problems",
1990/1993), which you analysed with Fourier analysis in theory-480, and Rubinfeld and Sudan's low-degree
test ("Robust characterizations of polynomials with applications to program testing", 1996).
Goldreich, Goldwasser and Ron ("Property testing and its connection to learning and
approximation", 1998) then turned testing into a field of its own with combinatorial properties.
The standard textbook is Goldreich, *Introduction to Property Testing* (2017).

## Testing sortedness with binary search

Is an array of $n$ distinct numbers sorted, or $\varepsilon$-far from sorted (at least $\varepsilon n$
entries must change)? Checking random *adjacent* pairs fails: the array $[n/2+1, \dots, n, 1,
\dots, n/2]$, two sorted halves swapped, is $\frac12$-far from sorted, yet a random adjacent pair is
almost always in order. The trick of
Ergün, Kannan, Kumar, Rubinfeld and Viswanathan ("Spot-checkers", 1998) is to check each sampled
index *against the binary search that would find it*.

:::theorem The binary-search sortedness tester
Repeat $O(1/\varepsilon)$ times: pick a uniformly random index $i$, run binary search for the value
$a[i]$, and reject if the search does not end at position $i$ (or meets an inconsistency on the
way). Accept if no check fails. This is a one-sided tester with $O(\log n/\varepsilon)$ queries.
:::

:::proof
Call $i$ **good** if binary search for $a[i]$ ends at $i$. If $a$ is sorted, every index is good, so
the tester never rejects (one-sided error).

*Claim: the good indices form an increasing sequence.* Take good indices $i < j$. Their binary
searches follow the same path from the root of the implicit search tree until the first midpoint
$k$ where they part. Since $i < j$ and the searches end at $i$ and $j$, the search for $a[i]$ went
to the left part (or stopped at $k = i$) and the search for $a[j]$ to the right part (or stopped at
$k = j$). Going left means $a[i] < a[k]$ (or $i = k$) and going right means $a[j] > a[k]$ (or
$j = k$); in every case $a[i] \le a[k] \le a[j]$ with at least one strict, so $a[i] < a[j]$.

*Soundness.* If at most $\varepsilon n$ indices are bad, keep the good ones (already increasing) and
overwrite the bad ones with values that fit between their good neighbours (possible over the
reals, or after rescaling): the array becomes sorted after at most $\varepsilon n$ changes. So if $a$
is $\varepsilon$-far, more than $\varepsilon n$ indices are bad, and each trial rejects with probability
more than $\varepsilon$. After $2/\varepsilon$ trials the probability of never rejecting is below
$(1-\varepsilon)^{2/\varepsilon} < e^{-2} < 1/3$. Each trial costs $O(\log n)$ queries. $\blacksquare$
:::

For constant $\varepsilon$, $\Omega(\log n)$ queries are necessary, so the tester is optimal in $n$
(**proved**: Ergün et al. for comparison-based testers, and Fischer, "On the strength of comparisons
in property testing", 2004, for all testers). Notice the proof's
pattern, which recurs everywhere in testing: **a local check that rarely fails implies a global
structure** (here, a long increasing subsequence).

```python run
import random

def binary_search_check(a, i):
    lo, hi, x = 0, len(a) - 1, a[i]
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == x:
            return mid == i
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid - 1
    return False

def sortedness_tester(a, eps, rng):
    for _ in range(int(2 / eps) + 1):
        if not binary_search_check(a, rng.randrange(len(a))):
            return False
    return True

rng = random.Random(0)
n = 1_000_000
sorted_arr = list(range(n))
swapped = list(range(n // 2, n)) + list(range(n // 2))       # 1/2-far, locally sorted
noisy = list(range(n))
for i in rng.sample(range(n), n // 20):                        # move 5% of entries far away
    j = rng.randrange(n); noisy[i], noisy[j] = noisy[j], noisy[i]
for name, a in [("sorted", sorted_arr), ("two halves swapped", swapped), ("5% displaced", noisy)]:
    acc = sum(sortedness_tester(a, 0.05, rng) for _ in range(50))
    print(f"{name:20}: accepted {acc:2}/50 runs, using at most {41 * 20} queries each")
```

Each run reads at most about 800 entries of a million-element array. The "5% displaced" array is
roughly $0.1$-far from sorted (each swap breaks two entries), so with $\varepsilon = 0.05$ it is rejected
almost always.

## Testing distributions: uniformity from collisions

You can draw samples from an unknown distribution $p$ on $[n]$. Is $p$ uniform, or at total
variation distance at least $\varepsilon$ from uniform? Learning $p$ needs about $n/\varepsilon^2$
samples. Testing needs far fewer, because of the **birthday paradox**: repeated samples (collisions)
are more frequent for non-uniform distributions.

:::theorem Collision statistics
Let $C$ be the number of pairs among $m$ independent samples that collide. Then $\mathbb{E}[C] =
\binom m2\|p\|_2^2$, and $\|p\|_2^2 = \frac1n + \|p - U\|_2^2$, where $U$ is uniform. If
$d_{TV}(p, U) \ge \varepsilon$ then $\|p\|_2^2 \ge \frac{1 + 4\varepsilon^2}{n}$.
:::

:::proof
A fixed pair collides with probability $\sum_i p_i^2 = \|p\|_2^2$; linearity of expectation gives
$\mathbb{E}[C]$. Expanding, $\|p - U\|_2^2 = \sum_i p_i^2 - \frac2n\sum_i p_i + \frac n{n^2} =
\|p\|_2^2 - \frac1n$. Finally $d_{TV} = \frac12\|p - U\|_1$, and Cauchy–Schwarz gives $\|p -
U\|_1^2 \le n\|p - U\|_2^2$, so $\|p - U\|_2^2 \ge (2\varepsilon)^2/n$. $\blacksquare$
:::

So uniform distributions have collision rate exactly $1/n$ and $\varepsilon$-far ones at least
$(1+4\varepsilon^2)/n$. The tester accepts if the empirical rate $C/\binom m2$ is below
$(1+2\varepsilon^2)/n$. A variance calculation shows that $m = O(\sqrt n/\varepsilon^4)$ samples
suffice (Goldreich and Ron's original analysis); a sharper one gives the optimal $\Theta(\sqrt
n/\varepsilon^2)$ (Paninski, "A coincidence-based test for uniformity given very sparsely sampled
discrete data", 2008; Diakonikolas, Gouleakis, Peebles and Price, "Collision-based testers are
optimal for uniformity and closeness", 2019). The $\sqrt n$ is necessary: with $o(\sqrt n)$
samples you see no collisions at all, from either distribution.

```python run
import random

def collision_rate(samples):
    counts = {}
    for x in samples:
        counts[x] = counts.get(x, 0) + 1
    m = len(samples)
    return sum(c * (c - 1) // 2 for c in counts.values()) / (m * (m - 1) / 2)

n, eps = 100_000, 0.25
rng = random.Random(1)
def sample_far(m):
    # half the elements have probability (1 + 2eps)/n, half (1 - 2eps)/n: TV distance eps
    out = []
    for _ in range(m):
        heavy = rng.random() < (1 + 2 * eps) / 2
        out.append(rng.randrange(n // 2) + (0 if heavy else n // 2))
    return out

m = 12_000                                  # about 38 sqrt(n): far fewer than n samples
threshold = (1 + 2 * eps ** 2) / n
for name, gen in [("uniform", lambda m: [rng.randrange(n) for _ in range(m)]), ("0.25-far", sample_far)]:
    rates = [collision_rate(gen(m)) * n for _ in range(20)]
    acc = sum(r <= threshold * n for r in rates)
    print(f"{name:9}: n * rate in [{min(rates):.3f}, {max(rates):.3f}],"
          f" accepted {acc}/20 (threshold {threshold * n:.3f})")
```

The rates cluster at 1 for uniform and at $1 + 4\varepsilon^2 = 1.25$ for the far distribution, and
12,000 samples from a domain of 100,000 separate them. Distribution testing is now a large area:
closeness of two unknown distributions (Batu, Fortnow, Rubinfeld, Smith and White, "Testing that
distributions are close", 2000), estimating entropy and support size with $\Theta(n/\log n)$ samples
(Valiant and Valiant, "Estimating the unseen", 2011), and testing structured families such as
monotone or log-concave distributions. Canonne's survey "A survey on distribution testing: your
data is big. But is it blue?" (2020) is the entry point.

## Graph parameters in constant time

In bounded-degree graphs, some *global* quantities can be estimated with a number of queries that
depends only on $\varepsilon$ and the degree bound $d$.

:::theorem Counting components (Chazelle, Rubinfeld and Trevisan, 2005)
Let $c$ be the number of connected components of an $n$-vertex graph with degree at most $d$.
Sample $s = O(1/\varepsilon^2)$ vertices $v$; from each, run BFS until it has seen the whole component
or $\lceil 2/\varepsilon\rceil$ vertices; let $\hat n_v$ be the number seen. Then $\hat c = \frac ns
\sum_v 1/\hat n_v$ satisfies $|\hat c - c| \le \varepsilon n$ with probability at least $2/3$, using
$O(d/\varepsilon^3)$ queries.
:::

:::proof
For each vertex let $n_v$ be the size of its component. Then $\sum_v 1/n_v = c$, since each
component contributes $n_v \cdot (1/n_v) = 1$. Truncating to $\hat n_v = \min(n_v, \lceil
2/\varepsilon\rceil)$ changes a term only when $n_v > 2/\varepsilon$, and then by less than
$\varepsilon/2$, so $\bigl|\sum_v 1/\hat n_v - c\bigr| \le \varepsilon n/2$. The estimate $\hat c$ is
$n$ times the average of $s$ independent values in $[0, 1]$ with mean $\frac1n\sum_v 1/\hat n_v$;
by Chebyshev (or Hoeffding), $s = O(1/\varepsilon^2)$ samples make that average accurate to within
$\varepsilon/2$ with probability $2/3$. Each BFS explores at most $2/\varepsilon$ vertices of degree
at most $d$. $\blacksquare$
:::

The same paper uses this to approximate the **weight of a minimum spanning tree**. Suppose edge
weights are integers in $\{1, \dots, w\}$, and let $c_i$ be the number of components of the
subgraph $G_i$ with only the edges of weight at most $i$ (so $c_0 = n$).

:::theorem MST weight from component counts
For a connected graph with integer weights in $\{1, \dots, w\}$,
$$ \mathrm{MST}(G) = n - w + \sum_{i=1}^{w-1} c_i. $$
:::

:::proof
Run Kruskal's algorithm. After it has processed all edges of weight at most $i$, its forest has
exactly $c_i$ trees, so the number of MST edges of weight greater than $i$ is $c_i - 1$. An edge of
weight $\omega$ is counted in "weight greater than $i$" for $i = 0, 1, \dots, \omega - 1$, exactly
$\omega$ times, so
$$\mathrm{MST}(G) = \sum_{i=0}^{w-1}(c_i - 1) = (n - 1) + \sum_{i=1}^{w-1} c_i - (w - 1). \qquad
\blacksquare$$
:::

Estimating each $c_i$ to within $\varepsilon n/w$ and using $\mathrm{MST} \ge n - 1$ gives a
$(1+\varepsilon)$-approximation of the MST weight with $\tilde O(d w^4/\varepsilon^3)$ queries
(Chazelle, Rubinfeld and Trevisan improved the dependence with a more careful estimator), with no
dependence on $n$ at all. Exercises 4 and 5 implement both halves.

:::example Estimating components of a large random geometric graph
**Problem.** A random geometric graph has 20,000 vertices. Estimate its number of components with
$\varepsilon = 0.05$ and compare with the exact count.

**Plan.** Use the theorem with $2/\varepsilon + 1 = 41$ as the BFS cap and 2,000 samples, and count
the vertices touched.

**Solution.**

```python run
import random
from collections import deque
import networkx as nx

def estimate_components(adj, eps, samples, rng):
    n, cap = len(adj), int(2 / eps) + 1
    total, touched = 0.0, 0
    for _ in range(samples):
        s = rng.randrange(n); seen = {s}; q = deque([s])
        while q and len(seen) < cap:
            for v in adj[q.popleft()]:
                if v not in seen:
                    seen.add(v); q.append(v)
                    if len(seen) >= cap:
                        break
        total += 1 / len(seen); touched += len(seen)
    return n * total / samples, touched

G = nx.random_geometric_graph(20_000, 0.006, seed=1)
adj = [list(G[v]) for v in range(G.number_of_nodes())]
rng = random.Random(0)
exact = nx.number_connected_components(G)
for run in range(4):
    est, touched = estimate_components(adj, 0.05, 2000, rng)
    print(f"estimate {est:8.0f}   exact {exact}   error {abs(est - exact) / 20000:.4f} n"
          f"   vertices touched {touched}")
```

1. The cap 41 bounds each BFS; vertices in components of size at most 40 are counted exactly.
2. Each estimate touches at most $2000 \times 41 = 82{,}000$ vertex records, independent of $n$.

**Check.** Every error is below $\varepsilon n = 1000$ components (the printed error is a fraction of
$n$). For this sparse graph most components are tiny, so the estimate is better than the bound;
the touched count is the same order as the input size here only because $n$ is small. At
$n = 2 \times 10^9$ it would be unchanged.
:::

## Dense graphs, regularity and the hard limits

In the dense model, a striking theorem says that every property expressible by forbidding a fixed
subgraph is testable with a number of queries depending only on $\varepsilon$. The engine is the
**graph removal lemma**.

:::theorem Triangle removal lemma (Ruzsa and Szemerédi, 1978)
For every $\varepsilon > 0$ there is $\delta(\varepsilon) > 0$ such that every $n$-vertex graph that is
$\varepsilon$-far from triangle-free (more than $\varepsilon n^2$ edges must be removed to kill all
triangles) contains at least $\delta(\varepsilon) n^3$ triangles.
:::

So "sample $O(1/\delta)$ random triples and reject if one is a triangle" is a one-sided tester with
query complexity depending only on $\varepsilon$ (**proved**). The bad news is the size of
$1/\delta$. The proof through Szemerédi's regularity lemma gives a tower of 2s of height polynomial
in $1/\varepsilon$; Fox ("A new proof of the graph removal lemma", 2011) reduced the height to
$O(\log 1/\varepsilon)$. In the other direction, Alon ("Testing subgraphs in large graphs", 2002)
used Behrend's construction of large sets without 3-term arithmetic progressions to show that any
one-sided tester for triangle-freeness needs $(1/\varepsilon)^{\Omega(\log 1/\varepsilon)}$ queries.
**Open:** the gap between quasi-polynomial and tower-type is enormous, and closing it is equivalent
to understanding the removal lemma's true bounds. Alon, Fischer, Newman and Shapira ("A combinatorial
characterization of the testable graph properties: it's all about regularity", 2006) proved that a
graph property is testable with constant queries in the dense model *exactly* when it can be
expressed in terms of regularity partitions.

Two other frontiers are worth knowing.

* **Monotonicity of Boolean functions.** A function $f: \{0,1\}^n \to \{0,1\}$ is monotone if
  flipping an input bit from 0 to 1 never decreases $f$. The **edge tester** (Goldreich, Goldwasser,
  Lehman, Ron and Samorodnitsky, "Testing monotonicity", 2000) samples random hypercube edges and
  rejects on a violated one; if $f$ is $\varepsilon$-far from monotone, at least an $\varepsilon/n$
  fraction of edges is violated, so $O(n/\varepsilon)$ queries suffice (exercise 6 checks this
  inequality exhaustively for small $n$). Khot, Minzer and Safra ("On monotonicity testing and
  Boolean isoperimetric type theorems", 2015) reached $\tilde O(\sqrt n/\varepsilon^2)$ with a directed
  analogue of Talagrand's isoperimetric inequality, which is optimal for non-adaptive testers (Chen,
  De, Servedio and Tan, 2015). For **adaptive** testers the best lower bound is $\tilde\Omega(n^{1/3})$
  (Chen, Waingarten and Xie, "Beyond Talagrand functions: new lower bounds for testing monotonicity
  and unateness", 2017). **Open:** is adaptivity useful, i.e. is the answer $n^{1/3}$, $\sqrt n$ or
  in between?
* **Locally testable codes.** A code is locally testable if a constant number of queries can tell a
  codeword from a word far from the code. Whether such codes could simultaneously have constant
  rate, constant relative distance and constant query complexity (the "$c^3$" question) was open for
  decades; it was settled positively in 2021–22 by Dinur, Evra, Livne, Lubotzky and Mozes ("Locally
  testable codes with constant rate, distance, and locality") and independently by Panteleev and
  Kalachev ("Asymptotically good quantum and locally testable classical LDPC codes"), using
  expanding square complexes. The same ideas gave good quantum LDPC codes.

Finally, **sublinear-time approximation** of optimisation problems has seen rapid progress. Parnas
and Ron (2007) observed that a distributed local algorithm can be simulated by queries around a
random vertex; Nguyen and Onak ("Constant-time approximation algorithms via local improvements",
2008) and Yoshida, Yamamoto and Ito ("An improved constant-time approximation algorithm for maximum
matchings", 2009) estimated maximum matching size with queries depending only on $d$ and $\varepsilon$.
For graphs of unbounded degree, Behnezhad ("Time-optimal sublinear algorithms for matching and vertex
cover", 2021) and Behnezhad, Roghani and Rubinstein ("Sublinear time algorithms and complexity of
approximate maximum matching", 2023) pinned down what is possible in $\tilde O(n)$ time, which is
sublinear in the $\Theta(n^2)$ size of a dense input.

:::example Why "far" needs the right normalisation
**Problem.** In the bounded-degree model with $d = 3$, a graph that is a single cycle of length $n$
($n$ even) is bipartite. Remove one edge and add a chord to make an odd cycle: is the result
$\varepsilon$-far from bipartite for constant $\varepsilon$?

**Plan.** Count how many adjacency-list entries must change to restore bipartiteness, and compare
with $\varepsilon d n$.

**Solution.**

1. An odd cycle needs one edge removal to become bipartite: 2 list entries change.
2. A graph is $\varepsilon$-far only if at least $\varepsilon d n = 3\varepsilon n$ entries must change.
3. For any constant $\varepsilon$ and large $n$, $2 < 3\varepsilon n$, so the graph is $\varepsilon$-close to
   bipartite and a tester may accept it.

**Check.** This is not a weakness but the definition: a tester distinguishes "in the property" from
"far from it". Inputs with a few local defects are exactly the ones it may not see. Bipartiteness
in the bounded-degree model needs $\tilde\Theta(\sqrt n)$ queries (Goldreich and Ron: a lower bound
in 1997 and a random-walk tester in 1999), because odd cycles in far-from-bipartite expanders are
long and must be found by collisions of random walks, the birthday paradox again.
:::

## Open problems and leads

| Question | Status | A concrete lead |
|---|---|---|
| Query complexity of testing triangle-freeness (dense model) | open: between $(1/\varepsilon)^{\Omega(\log 1/\varepsilon)}$ and tower of height $O(\log 1/\varepsilon)$ | Any improvement to the removal lemma; read Fox's proof and the survey by Conlon and Fox, "Graph removal lemmas" (2013). Small cases can be explored by computer search for graphs with few triangles. |
| Adaptive monotonicity testing on the hypercube | open: between $\tilde\Omega(n^{1/3})$ and $\tilde O(\sqrt n)$ | Implement the Khot–Minzer–Safra path tester and the Chen–Waingarten–Xie hard instances for $n \le 20$ and measure how adaptive strategies fare. |
| Estimating maximum matching size to within $(1, \varepsilon n)$ in $n^{2-\Omega(1)}$ time for general graphs | partly open | Start from the 2023 Behnezhad–Roghani–Rubinstein paper's open-problem section; experiment with local simulation of greedy matching. |
| Sample-optimal testing of structured distributions | partly proved | Choose a family (monotone, $k$-modal, histograms) and compare the best known testers empirically with the information-theoretic lower bounds. |
| Practical sublinear algorithms | open (engineering) | The component and MST estimators need many samples when $\varepsilon$ is small; try variance reduction (stratified sampling by degree) on real road or social networks from public collections such as the SNAP datasets. |

:::warning Common mistakes
1. **Forgetting the promise.** A tester's behaviour on inputs that are close to but not in the property
   is unconstrained. "The tester accepted, so the graph is bipartite" is wrong.
2. **Using the wrong normalisation of distance.** $\varepsilon$-far in the dense model means $\varepsilon n^2$
   edge changes, in the bounded-degree model $\varepsilon d n$. The same graph can be far in one and
   close in the other.
3. **Checking adjacent pairs for sortedness.** Local pairwise checks miss arrays made of a few long
   sorted runs; that is why the tester checks against binary search.
4. **Counting samples instead of queries (or vice versa).** In the components estimator one "sample"
   costs up to $O(d/\varepsilon)$ queries. Report query complexity.
5. **Ignoring variance.** An estimator with the right expectation can need far more samples than the
   expectation calculation suggests; uniformity testing's $\sqrt n$ comes from the variance.
6. **Calling a tower-type bound "constant".** It is independent of $n$, which is the theorem, but
   for $\varepsilon = 0.1$ it is astronomically large. State both facts.
:::

:::quiz Quick check
- q: "The binary-search sortedness tester with $\\varepsilon = 0.01$ on an array of $2^{20}$ distinct values makes roughly how many queries?"
  options: ["About 4,000", "About 200", "About $10^6$", "About 20"]
  answer: A
  solution: |
    1. It runs about $2/\varepsilon = 200$ trials.
    2. Each trial is a binary search of about $\log_2 2^{20} = 20$ queries.
    3. Total about $200 \times 20 = 4000$: **A**.
    4. B counts trials only; C reads the whole array; D is a single binary search.
- q: 'A distribution on $[n]$ has $\|p\|_2^2 = 1.09/n$. What is the largest possible total variation distance from uniform that this allows?'
  options: ["$0.15$", "$0.09$", "$0.3$", "$0.045$"]
  answer: A
  solution: |
    1. $\|p - U\|_2^2 = \|p\|_2^2 - 1/n = 0.09/n$.
    2. $d_{TV} = \frac12\|p - U\|_1 \le \frac12\sqrt{n \cdot 0.09/n} = \frac12 \cdot 0.3 = 0.15$: **A**.
    3. C forgets the factor $\frac12$; B and D confuse the squared norm with the distance.
- q: "A graph with weights in {1, 2, 3} on 100 vertices has $c_1 = 40$ and $c_2 = 10$ components using edges of weight at most 1 and at most 2. What is its MST weight?"
  options: ["147", "150", "99", "60"]
  answer: A
  solution: |
    1. $\mathrm{MST} = n - w + c_1 + c_2 = 100 - 3 + 40 + 10 = 147$: **A**.
    2. Check with Kruskal counts: weight-1 MST edges $100 - 40 = 60$, weight-2 edges $40 - 10 = 30$, weight-3 edges $10 - 1 = 9$; total $60 + 60 + 27 = 147$.
    3. B omits the $-w$ term; C is the number of MST edges, not their weight; D counts only the weight-1 edges.
- q: "Which statements are proved? Select all that apply."
  type: multi
  options: ["Triangle-freeness in the dense model is testable with a number of queries depending only on $\\varepsilon$", "Triangle-freeness has a one-sided tester with $\\mathrm{poly}(1/\\varepsilon)$ queries", "Non-adaptive monotonicity testing on the hypercube needs about $\\sqrt n$ queries", "Locally testable codes with constant rate, distance and locality exist"]
  answer: [A, C, D]
  solution: |
    1. A: by the triangle removal lemma.
    2. B: false; Alon (2002) proved a $(1/\varepsilon)^{\Omega(\log 1/\varepsilon)}$ lower bound for one-sided testers.
    3. C: Khot–Minzer–Safra upper bound with the Chen–De–Servedio–Tan lower bound.
    4. D: Dinur et al. and Panteleev–Kalachev (2022).
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] The collision rate
Write `collision_rate(samples)` returning the fraction of the $\binom m2$ pairs of samples that are
equal. Use counts, not a double loop, so it runs in $O(m)$ time.

```python starter
def collision_rate(samples):
    # your code here
    pass
```

```python tests
from itertools import combinations
import random
assert collision_rate([1, 1, 1]) == 1.0
assert collision_rate([1, 2, 3, 4]) == 0.0
assert collision_rate([1, 1, 2, 2]) == 2 / 6
r = random.Random(0)
for _ in range(50):
    s = [r.randrange(6) for _ in range(r.randint(2, 30))]
    brute = sum(a == b for a, b in combinations(s, 2)) / (len(s) * (len(s) - 1) / 2)
    assert abs(collision_rate(s) - brute) < 1e-12
big = [r.randrange(1000) for _ in range(20000)]
assert abs(collision_rate(big) * 1000 - 1) < 0.05, "uniform on [1000]: rate about 1/1000"
```

:::solution
```python
from collections import Counter

def collision_rate(samples):
    m = len(samples)
    pairs = sum(c * (c - 1) // 2 for c in Counter(samples).values())
    return pairs / (m * (m - 1) / 2)
```
A value seen $c$ times contributes $\binom c2$ colliding pairs, so one pass with a `Counter` replaces
the $O(m^2)$ pair loop. Its expectation is $\|p\|_2^2$, the quantity the uniformity tester compares
with $1/n$.
:::
:::

:::exercise [easy] A one-sided sortedness tester
Write `sortedness_tester(a, eps, rng)` for arrays of distinct numbers: run $\lceil 2/\varepsilon\rceil$
binary-search checks at indices `rng.randrange(len(a))` and return `False` as soon as one fails.

```python starter
def sortedness_tester(a, eps, rng):
    # your code here
    pass
```

```python tests
import random
r = random.Random(1)
for _ in range(100):
    a = sorted(r.sample(range(10**6), r.randint(1, 500)))
    assert sortedness_tester(a, 0.1, r), "sorted arrays must always be accepted"
n = 4000
far = list(range(n))
for i in range(0, n, 10):                 # reverse every block of 10: about 0.8-far
    far[i:i + 10] = far[i:i + 10][::-1]
rej = sum(not sortedness_tester(far, 0.1, r) for _ in range(100))
assert rej >= 90, f"rejected only {rej}/100"
halves = list(range(n // 2, n)) + list(range(n // 2))
assert sum(not sortedness_tester(halves, 0.1, r) for _ in range(100)) >= 90
```

:::solution
```python
import math

def sortedness_tester(a, eps, rng):
    def check(i):
        lo, hi, x = 0, len(a) - 1, a[i]
        while lo <= hi:
            mid = (lo + hi) // 2
            if a[mid] == x:
                return mid == i
            if a[mid] < x:
                lo = mid + 1
            else:
                hi = mid - 1
        return False
    for _ in range(math.ceil(2 / eps)):
        if not check(rng.randrange(len(a))):
            return False
    return True
```
On a sorted array of distinct values binary search always finds each value at its own index, so the
tester never rejects. In the block-reversed array most indices are bad: the search for $a[i]$ is
steered by values from other blocks to the position where $a[i]$ *would* be if the array were
sorted, which is not $i$ for 8 of every 10 entries. The proof in the lesson guarantees rejection
probability above $2/3$ for any $0.1$-far array; here it is far higher.
:::
:::

:::exercise [medium] Exact MST weight from component counts
Write `mst_by_components(n, edges, w)` for a connected graph with `edges` as `(u, v, weight)`,
integer weights in $1..w$, returning $n - w + \sum_{i=1}^{w-1} c_i$ where $c_i$ is the number of
components using only edges of weight at most $i$. Count components with union–find.

```python starter
def mst_by_components(n, edges, w):
    # your code here
    pass
```

```python tests
import random, networkx as nx
r = random.Random(2)
for _ in range(40):
    n = r.randint(2, 60)
    G = nx.connected_watts_strogatz_graph(n if n >= 4 else 4, 4 if n >= 5 else 2, 0.3, seed=r.randint(0, 999))
    n = G.number_of_nodes()
    w = r.randint(1, 6)
    E = [(u, v, r.randint(1, w)) for u, v in G.edges()]
    for u, v, x in E:
        G[u][v]["weight"] = x
    want = sum(d["weight"] for _, _, d in nx.minimum_spanning_edges(G, data=True))
    assert mst_by_components(n, E, w) == want, (n, w)
```

:::hint
Sort the edges by weight once. Then sweep $i = 1, \dots, w - 1$, uniting the edges of weight $i$
and recording the current number of components after each level.
:::

:::solution
```python
def mst_by_components(n, edges, w):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    comps, total = n, 0
    by_weight = sorted(edges, key=lambda e: e[2])
    k = 0
    for i in range(1, w):
        while k < len(by_weight) and by_weight[k][2] <= i:
            a, b = find(by_weight[k][0]), find(by_weight[k][1])
            if a != b:
                parent[a] = b
                comps -= 1
            k += 1
        total += comps
    return n - w + total
```
The sweep is Kruskal's algorithm stopped at each weight level: after level $i$ the forest has
$c_i$ trees. The formula then follows from the lesson's proof, which counts each MST edge of weight
$\omega$ once for every level below $\omega$. In the sublinear algorithm each exact $c_i$ is replaced
by the component estimator run on $G_i$.
:::
:::

:::exercise [medium] Estimating the number of components
Write `estimate_components(adj, eps, samples, rng)` implementing the Chazelle–Rubinfeld–Trevisan
estimator: `adj` is a list of neighbour lists; cap each BFS at $\lfloor 2/\varepsilon\rfloor + 1$
vertices; return $\frac{n}{s}\sum 1/\hat n_v$.

```python starter
def estimate_components(adj, eps, samples, rng):
    # your code here
    pass
```

```python tests
import random, networkx as nx
r = random.Random(3)
adj = [[] for _ in range(1000)]                 # 1000 isolated vertices
assert estimate_components(adj, 0.1, 50, r) == 1000
G = nx.path_graph(5000)
adj = [list(G[v]) for v in range(5000)]
assert estimate_components(adj, 0.1, 200, r) <= 0.05 * 5000 + 1, "one long path: a few components at most"
good = 0
for t in range(10):
    G = nx.random_geometric_graph(5000, 0.012, seed=t)
    adj = [list(G[v]) for v in range(5000)]
    c = nx.number_connected_components(G)
    est = estimate_components(adj, 0.1, 800, r)
    good += abs(est - c) <= 0.1 * 5000
assert good >= 8, f"only {good}/10 estimates within eps*n"
```

:::hint
For each sampled vertex, BFS with a `deque` and a `seen` set, stopping as soon as `len(seen)`
reaches the cap or the queue empties. Add `1 / len(seen)` to a running total.
:::

:::solution
```python
from collections import deque

def estimate_components(adj, eps, samples, rng):
    n = len(adj)
    cap = int(2 / eps) + 1
    total = 0.0
    for _ in range(samples):
        s = rng.randrange(n)
        seen, q = {s}, deque([s])
        while q and len(seen) < cap:
            u = q.popleft()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    q.append(v)
                    if len(seen) >= cap:
                        break
        total += 1 / len(seen)
    return n * total / samples
```
Isolated vertices have $\hat n_v = 1$, so the first test is exact. On the long path every BFS hits
the cap, so the estimate is $n/\text{cap} \approx \varepsilon n/2$, inside the $\varepsilon n$ error bound
even though the truth is 1: the estimator is additive, not multiplicative. The random geometric
graphs check the probability bound empirically.
:::
:::

:::exercise [hard] Sublinear MST weight
Combine the previous two exercises. Write `estimate_mst(adjw, w, eps, samples, rng)` where `adjw`
is a list of lists of `(neighbour, weight)` pairs (weights in $1..w$, graph connected). For each
$i = 1, \dots, w-1$ estimate $c_i$ with the component estimator restricted to edges of weight at most
$i$, using proximity $\varepsilon/w$, and return $n - w + \sum_i \hat c_i$.

```python starter
def estimate_mst(adjw, w, eps, samples, rng):
    # your code here
    pass
```

```python tests
import random, networkx as nx
r = random.Random(4)
good = 0
for t in range(6):
    G = nx.random_regular_graph(3, 3000, seed=t)
    while not nx.is_connected(G):
        G = nx.random_regular_graph(3, 3000, seed=t + 100)
    w = 4
    for u, v in G.edges():
        G[u][v]["weight"] = r.randint(1, w)
    adjw = [[(v, G[u][v]["weight"]) for v in G[u]] for u in range(3000)]
    exact = sum(d["weight"] for _, _, d in nx.minimum_spanning_edges(G, data=True))
    est = estimate_mst(adjw, w, 0.2, 600, r)
    good += abs(est - exact) <= 0.2 * exact
assert good >= 5, f"only {good}/6 estimates within 20%"
```

:::hint
Write an inner function `components_at(i)` that runs the capped BFS but follows only edges with
weight at most `i`. The error of each $\hat c_i$ is about $(\varepsilon/w) n$, so the total error is
at most about $\varepsilon n \le \varepsilon\cdot\mathrm{MST}\cdot n/(n-1)$.
:::

:::solution
```python
from collections import deque

def estimate_mst(adjw, w, eps, samples, rng):
    n = len(adjw)
    e = eps / w
    cap = int(2 / e) + 1
    def components_at(i):
        total = 0.0
        for _ in range(samples):
            s = rng.randrange(n)
            seen, q = {s}, deque([s])
            while q and len(seen) < cap:
                u = q.popleft()
                for v, x in adjw[u]:
                    if x <= i and v not in seen:
                        seen.add(v)
                        q.append(v)
                        if len(seen) >= cap:
                            break
            total += 1 / len(seen)
        return n * total / samples
    return n - w + sum(components_at(i) for i in range(1, w))
```
Each $\hat c_i$ has additive error about $\varepsilon n/w$ with good probability, and there are $w - 1$
of them, so the total error is about $\varepsilon n$; since $\mathrm{MST} \ge n - 1$ that is a relative
error of about $\varepsilon$. The cost is $O(w \cdot s \cdot d w/\varepsilon)$ queries, independent of
$n$. Chazelle, Rubinfeld and Trevisan reduce the dependence on $w$ by sampling more cleverly; with
$w$ large, rounding weights to powers of $(1+\varepsilon)$ first keeps the number of levels small.
:::
:::

:::exercise [hard] Violated edges versus distance to monotone
For $f: \{0,1\}^n \to \{0,1\}$ given as a list of $2^n$ bits (index $x$ is the input with binary
digits $x$), write `violated_fraction(f, n)`, the fraction of the $n2^{n-1}$ hypercube edges $(x, x
\,|\, 2^i)$ with bit $i$ of $x$ equal to 0 and $f(x) > f(x | 2^i)$, and `distance_to_monotone(f, n)`,
the minimum fraction of points to change to make $f$ monotone, by brute force over all monotone
functions (fine for $n \le 4$). The tests then check the inequality behind the edge tester,
$\mathrm{violated} \ge \mathrm{distance}/n$.

```python starter
def violated_fraction(f, n):
    pass

def distance_to_monotone(f, n):
    pass
```

```python tests
import random
assert violated_fraction([1, 0], 1) == 1.0 and distance_to_monotone([1, 0], 1) == 0.5
assert violated_fraction([0, 0, 1, 1], 2) == 0.0 and distance_to_monotone([0, 1, 1, 1], 2) == 0.0
r = random.Random(5)
for n in [1, 2, 3, 4]:
    tries = 2 ** (2 ** n) if n <= 3 else 300
    for t in range(tries):
        f = [(t >> x) & 1 for x in range(2 ** n)] if n <= 3 else [r.randrange(2) for _ in range(16)]
        v, d = violated_fraction(f, n), distance_to_monotone(f, n)
        assert (v == 0) == (d == 0), (f, v, d)
        assert v >= d / n - 1e-12, (n, f, v, d)
```

:::hint
For the brute force, a function is monotone iff no edge is violated, so `monotone = [g for g in
all functions if violated_fraction(g, n) == 0]`; cache this list per $n$. Represent functions as
integers (bit $x$ = $f(x)$) so the distance is `bin(F ^ G).count("1")`.
:::

:::solution
```python
_MONO = {}

def violated_fraction(f, n):
    bad = 0
    for x in range(2 ** n):
        for i in range(n):
            if not (x >> i) & 1 and f[x] > f[x | (1 << i)]:
                bad += 1
    return bad / (n * 2 ** (n - 1))

def distance_to_monotone(f, n):
    N = 2 ** n
    if n not in _MONO:
        mono = []
        for G in range(2 ** N):
            g = [(G >> x) & 1 for x in range(N)]
            if violated_fraction(g, n) == 0:
                mono.append(G)
        _MONO[n] = mono
    F = sum(bit << x for x, bit in enumerate(f))
    return min(bin(F ^ G).count("1") for G in _MONO[n]) / N
```
There are 3, 6, 20 and 168 monotone functions for $n = 1, 2, 3, 4$ (the Dedekind numbers), so the
brute force is instant. The inequality $\text{violated} \ge \text{distance}/n$ is the heart of the
edge tester: Goldreich et al. prove it by repairing $f$ one direction at a time with "sorting"
operators, each of which fixes the violated edges in its direction without creating new violations
in the others, and charge each changed point to a violated edge. If $f$ is $\varepsilon$-far, a random
edge is violated with probability at least $\varepsilon/n$, so $O(n/\varepsilon)$ edge queries suffice.
Checking a theorem exhaustively on small cases like this is also how one hunts for counterexamples to
conjectured improvements.
:::
:::

:::summary
- A property tester distinguishes inputs with a property from inputs $\varepsilon$-far from it, using a number of queries that is sublinear and often independent of $n$; the model fixes the queries and the normalisation of "far".
- Sortedness is testable with $O(\log n/\varepsilon)$ queries by checking sampled indices against binary search: good indices always form an increasing sequence.
- Uniformity of a distribution on $[n]$ is testable with $\Theta(\sqrt n/\varepsilon^2)$ samples via collisions, because $\|p\|_2^2 = 1/n + \|p - U\|_2^2$; fewer than $\sqrt n$ samples see no collisions at all.
- In bounded-degree graphs, the number of components and (through $\mathrm{MST} = n - w + \sum_i c_i$) the MST weight can be approximated with queries independent of $n$.
- Dense-graph testability is governed by regularity: triangle-freeness is testable via the removal lemma, but the true query complexity lies between quasi-polynomial and tower-type in $1/\varepsilon$ (open).
- Current frontiers: adaptive monotonicity testing ($n^{1/3}$ versus $\sqrt n$), sublinear matching, structured distribution testing, and the 2022 locally testable codes with constant rate, distance and locality.
:::
