---
title: "Algorithm engineering"
minutes: 105
objectives:
  - "Describe the algorithm engineering cycle and why asymptotic analysis alone does not predict running time"
  - "Design sound timing experiments: repetitions, scaling tests, fitted exponents and performance profiles"
  - "Explain and measure the effect of the memory hierarchy and of interpreter overhead"
  - "Engineer exact and heuristic solvers for hard problems with branch and bound, local search and lower-bound certificates"
---

In 1987 Fredman and Tarjan published Fibonacci heaps, which make Dijkstra's algorithm run in
$O(m + n\log n)$ instead of the binary heap's $O(m\log n)$: a clear asymptotic win. Yet
almost every production route planner uses a binary heap, or something even simpler, because
on real road networks the Fibonacci heap is *slower*: its pointers scatter across memory and
its constants are large. Meanwhile, the route planners in navigation apps answer continental
shortest-path queries in under a millisecond, millions of times faster than textbook Dijkstra,
using preprocessing techniques (contraction hierarchies, hub labels) whose worst-case bounds
say little and whose practical performance is extraordinary. **Algorithm engineering** is the
discipline that closes this gap between theory and practice: it treats algorithms as objects
to be designed, analysed, implemented *and measured*, and feeds what it measures back into the
theory. This lesson is about doing that well.

## The algorithm engineering cycle

Sanders and colleagues describe algorithm engineering as a cycle:

```text
      +--------> design ------> analyse ---------+
      |                                          v
  falsifiable                                implement
  hypotheses                                     |
      ^                                          v
      +------------- experiment <----------------+
                         |
                 realistic models, real inputs, libraries
```

Each arrow matters. **Analysis** in a realistic machine model, not just the RAM model with unit
cost per operation. **Implementation** carefully, because a bad implementation can hide a good
algorithm. **Experiments** that are designed like scientific experiments, with hypotheses that
could turn out false. And **real inputs**, because worst-case inputs are rare and typical inputs
have structure that algorithms can exploit.

Three lessons from decades of this work:

1. **Constant factors and lower-order terms matter.** $O(n\log n)$ with constant 100 loses to
   $O(n^2)$ with constant 1 until $n \approx 1000$.
2. **The memory hierarchy dominates.** A cache miss costs about 100 arithmetic operations, so
   algorithms are better compared by their **memory transfers** than by their instruction counts.
   The **external memory model** (Aggarwal and Vitter, 1988) counts block transfers between a fast
   memory of size $M$ and a slow one in blocks of $B$ words; sorting there costs
   $\Theta\bigl(\frac nB\log_{M/B}\frac nB\bigr)$ transfers, and **cache-oblivious** algorithms
   (Frigo, Leiserson, Prokop and Ramachandran, 1999) achieve such bounds without knowing $M$ or $B$.
3. **Worst-case bounds can be very pessimistic.** The simplex method is exponential in the worst
   case yet fast in practice; Spielman and Teng's **smoothed analysis** explains why: tiny random
   perturbations of any input make it polynomial.

Practical sorting shows all three. Python's built-in sort is **Timsort**, a merge sort that
detects runs already sorted in the input (adaptive to real data), switches to insertion sort for
short runs (small constants) and merges in memory order (cache friendly); since Python 3.11 its
merge policy is Munro and Wild's **Powersort**. C++ standard libraries use introsort and its
descendants, such as Peters' pattern-defeating quicksort, for the same reasons.

## Measuring running time properly

A timing experiment answers a question such as "does this run in $\Theta(n^2)$?" or "is $A$
faster than $B$ on road networks?". Good practice:

* **Repeat and take the minimum (or median).** Noise from the operating system only ever adds
  time, so the minimum of several runs estimates the true cost; the median is more robust when
  the input itself is random.
* **Separate setup from the measured work** (generate inputs outside the timed region).
* **Scale the input.** A single size tells you little. In a **doubling experiment** you measure
  $T(n)$ for $n, 2n, 4n, \dots$; if $T(n) \approx cn^b$ then $T(2n)/T(n) \to 2^b$, and the slope
  of $\log T$ against $\log n$ estimates $b$.
* **Count operations as well as seconds.** Counting comparisons, cache misses (with hardware
  counters) or search-tree nodes is machine independent and reveals *why* times differ.
* **Fix seeds and record the environment** (machine, language version, library versions) so the
  experiment can be repeated.

```python run
import time, random, math

def measure(fn, make_input, n, repeats=3):
    best = float("inf")
    for _ in range(repeats):
        data = make_input(n)                  # setup outside the timed region
        t0 = time.perf_counter()
        fn(data)
        best = min(best, time.perf_counter() - t0)
    return best

def insertion_sort(a):
    for i in range(1, len(a)):
        x, j = a[i], i - 1
        while j >= 0 and a[j] > x:
            a[j + 1] = a[j]; j -= 1
        a[j + 1] = x

def merge_sort(a):
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    L, R = merge_sort(a[:mid]), merge_sort(a[mid:])
    out, i, j = [], 0, 0
    while i < len(L) and j < len(R):
        if L[i] <= R[j]:
            out.append(L[i]); i += 1
        else:
            out.append(R[j]); j += 1
    return out + L[i:] + R[j:]

rng = random.Random(0)
make = lambda n: [rng.random() for _ in range(n)]
ns = [250, 500, 1000, 2000]
for name, fn in [("insertion", insertion_sort), ("merge", merge_sort), ("built-in", sorted)]:
    ts = [measure(fn, make, n) for n in ns]
    ratios = [ts[i + 1] / ts[i] for i in range(len(ts) - 1)]
    slope = (math.log(ts[-1]) - math.log(ts[0])) / (math.log(ns[-1]) - math.log(ns[0]))
    print(f"{name:9s} times(ms) {[round(1000 * t, 2) for t in ts]}  "
          f"doubling ratios {[round(r, 2) for r in ratios]}  exponent ~ {slope:.2f}")
```

Insertion sort's ratios approach $4 = 2^2$; merge sort's approach $2$ (times a slowly growing
$\log$ factor); the built-in sort is both asymptotically better than insertion sort and, being
written in C, tens of times faster than our merge sort at every size. That last gap is pure
constant factor, and it is typical: in Python, the interpreter's overhead per operation (tens of
nanoseconds) usually matters more than anything else, which is why scientific Python pushes
inner loops into **vectorised** library calls.

:::example Reading a doubling experiment
**Problem.** A colleague's graph algorithm takes 0.8 s, 3.3 s, 13.0 s and 52.5 s on graphs with
$10^5$, $2 \times 10^5$, $4\times 10^5$ and $8 \times 10^5$ edges. They claim it is $O(m\log
m)$. Do the data support this? How long will $1.6 \times 10^6$ edges take?

**Plan.** Compute doubling ratios and a fitted exponent; compare with what $m\log m$ predicts.

**Solution.**

1. Ratios: $3.3/0.8 = 4.1$, $13.0/3.3 = 3.9$, $52.5/13.0 = 4.0$.
2. For $m\log m$ the ratio would be $2\log(2m)/\log m \approx 2.1$; for $m^2$ it is 4.
3. The fitted exponent (slope on a log-log scale) is $\log(52.5/0.8)/\log 8 \approx 2.01$.
4. Predicted time for $1.6\times10^6$ edges: about $4 \times 52.5 = 210$ s.

```python run
import math
ms = [1e5, 2e5, 4e5, 8e5]
ts = [0.8, 3.3, 13.0, 52.5]
print("ratios:", [round(ts[i + 1] / ts[i], 2) for i in range(3)])
xs, ys = [math.log(m) for m in ms], [math.log(t) for t in ts]
mx, my = sum(xs) / 4, sum(ys) / 4
b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
print(f"least-squares exponent {b:.3f}; prediction for 1.6e6 edges: {ts[-1] * 2 ** b:.0f} s")
```

**Check.** The behaviour is clearly quadratic, not $m\log m$. Either the claim is wrong or the
implementation has a hidden quadratic step: a classic culprit is `list.pop(0)` or `x in list`
inside a loop, each $O(n)$ in Python. The experiment does not prove the algorithm is quadratic
in the worst case, but it falsifies the claim that this *implementation* runs in $O(m \log m)$.
:::

To compare several algorithms over a whole benchmark set, report a **performance profile**
(Dolan and Moré, 2002): for each solver $s$ and factor $\tau \ge 1$, plot the fraction of
instances on which $s$ is within a factor $\tau$ of the best solver on that instance. The value
at $\tau = 1$ is how often $s$ wins; the value as $\tau$ grows is how robust it is. Averages of
times, by contrast, are dominated by a few hard instances.

## The memory hierarchy

A modern processor has registers, three levels of cache (tens of kilobytes to tens of megabytes),
main memory and storage, each level roughly ten times larger and slower than the one above. Data
moves between levels in **cache lines** of 64 bytes. Two consequences:

* **Spatial locality**: touching consecutive addresses uses every byte of each line fetched.
* **Temporal locality**: reusing data while it is still cached avoids fetching it again.

Summing the same number of values from a contiguous block or with a stride shows the effect, even
through numpy:

```python run
import numpy as np, time

a = np.ones(1 << 22)                         # 32 MB of float64
def best_time(f, reps=5):
    t = float("inf")
    for _ in range(reps):
        t0 = time.perf_counter(); f(); t = min(t, time.perf_counter() - t0)
    return t

k = 1 << 18                                  # sum 262,144 values either way
contig = best_time(lambda: a[:k].sum())
strided = best_time(lambda: a[::16].sum())   # every 16th value: a new cache line each time
print(f"contiguous: {1e3 * contig:.3f} ms   stride 16: {1e3 * strided:.3f} ms   "
      f"ratio {strided / contig:.1f}x for the same number of additions")

lst = list(range(1 << 20))
arr = np.arange(1 << 20)
t_py = best_time(lambda: sum(lst), 3)
t_np = best_time(lambda: arr.sum(), 3)
print(f"Python sum over a list: {1e3 * t_py:.2f} ms   numpy sum: {1e3 * t_np:.3f} ms   "
      f"ratio {t_py / t_np:.0f}x")
```

The exact numbers depend on your machine (and in the browser, on WebAssembly), but the pattern
is robust: strided access is several times slower for identical arithmetic, and vectorised code
is one to two orders of magnitude faster than interpreted loops.

Engineering responses include **blocking** (process a matrix in tiles that fit in cache: the
difference between naive and tuned matrix multiplication is often 10 to 100 times),
**structure-of-arrays** layouts (store each field contiguously), **cache-friendly layouts of
search trees**, such as the Eytzinger (breadth-first) layout of a sorted array, which makes binary
search's first few levels share cache lines and allows prefetching (Khuong and Morin, 2017), and
**compact representations** such as compressed sparse row (CSR) adjacency arrays instead of lists
of objects for graphs.

## Engineering exact solvers for hard problems

NP-hardness is a worst-case statement. Practical exact solvers for vertex cover, TSP, SAT and
integer programming routinely solve instances with millions of variables, by combining the
previous lessons' ideas:

* **Branch and bound**: a search tree as in lesson 5, plus an *upper bound* (best solution found
  so far, from a heuristic) and a *lower bound* at each node (a relaxation: an LP, a matching, a
  1-tree). A node whose lower bound already meets the upper bound is pruned.
* **Preprocessing**: kernelisation rules (lesson 5) applied exhaustively, often at every node.
* **Good bounds early**: a strong heuristic solution at the root prunes most of the tree.
* **Cutting planes**: add valid inequalities that cut off fractional LP solutions (lesson 2's
  integrality gap, attacked directly).

The champion is the TSP solver **Concorde** (Applegate, Bixby, Chvátal and Cook), which combines
the Held–Karp LP with sophisticated cutting planes and solved a 85,900-city chip-layout instance
to proven optimality in 2006. For integer programs in Python, `scipy.optimize.milp` calls the
HiGHS solver.

:::example Bounds make branch and bound fast
**Problem.** Find a minimum vertex cover of random graphs with 40 vertices by branching on a
maximum-degree vertex ($v$ in, or all of $N(v)$ in), with and without a matching lower bound,
and count search nodes.

**Plan.** The lower bound at a node is the number of chosen vertices plus the size of a greedy
maximal matching of the remaining graph (any matching is a lower bound, lesson 1). The initial
upper bound is the 2-approximation.

**Solution.**

```python run
import random

def solve(n, edges, use_bound):
    adj = {v: set() for v in range(n)}
    for u, v in edges:
        adj[u].add(v); adj[v].add(u)
    def matching_lb(adj):
        used, size = set(), 0
        for u in adj:
            for v in adj[u]:
                if u not in used and v not in used:
                    used |= {u, v}; size += 1
        return size
    best = [2 * matching_lb(adj)]                 # value of the 2-approximation
    nodes = [0]
    def rec(adj, chosen):
        nodes[0] += 1
        live = {u: nb for u, nb in adj.items() if nb}
        if not live:
            best[0] = min(best[0], chosen); return
        if use_bound and chosen + matching_lb(live) >= best[0]:
            return
        if chosen >= best[0]:
            return
        v = max(live, key=lambda u: len(live[u]))
        for S in ({v}, set(live[v])):             # take v, or take all its neighbours
            rest = {u: nb - S for u, nb in live.items() if u not in S}
            rec(rest, chosen + len(S))
    rec(adj, 0)
    return best[0], nodes[0]

rng = random.Random(2)
for trial in range(3):
    n = 40
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.12]
    opt1, plain = solve(n, edges, False)
    opt2, bounded = solve(n, edges, True)
    assert opt1 == opt2
    print(f"graph {trial}: |E| = {len(edges)}, OPT = {opt1}, nodes without bound {plain}, with bound {bounded}")
```

1. Both versions explore the same branching rule and return the same optimum (asserted).
2. The bounded version stops whenever the chosen vertices plus a matching of what remains cannot
   beat the best cover found.

**Check.** The node counts differ by an order of magnitude or more. The lower bound used is weak
(a greedy matching); an LP bound, or Nemhauser–Trotter preprocessing, prunes far more. This is
how winning solvers in the PACE 2019 challenge on vertex cover were built: kernelisation rules,
strong bounds and careful branching.
:::

## Heuristics, local search and certificates

When exact solution is out of reach, engineers combine construction heuristics (lesson 1's
approximation algorithms, or simpler ones) with **local search**: repeatedly apply small changes
that improve the solution until none does, reaching a **local optimum**. For TSP the classic move
is **2-opt**: remove two edges $(a, b)$ and $(c, d)$ of the tour and reconnect as $(a, c)$ and $(b,
d)$, which reverses the segment between them; apply it whenever it shortens the tour. The
Lin–Kernighan heuristic generalises this to variable-depth moves, and Helsgaun's LKH
implementation finds tours within a fraction of a percent of optimal on instances with millions
of cities.

A heuristic alone gives no guarantee on a given instance. The engineering habit is to **report
a certified gap**: compute a lower bound $L$ as well and report $(\mathrm{cost} - L)/L$. For TSP,
a **1-tree** (a minimum spanning tree on all vertices but one, plus the two cheapest edges from
that vertex) is a lower bound, because every tour is a 1-tree; Held and Karp's Lagrangian
improvement, adding vertex penalties and optimising them by subgradient steps, gives a bound
typically within 1% of the optimum.

```python run
import math, random

def length(pts, t):
    return sum(math.dist(pts[t[i]], pts[t[i - 1]]) for i in range(len(t)))

def nearest_neighbour(pts):
    n, tour, left = len(pts), [0], set(range(1, len(pts)))
    while left:
        last = pts[tour[-1]]
        nxt = min(left, key=lambda j: math.dist(last, pts[j]))
        tour.append(nxt); left.remove(nxt)
    return tour

def two_opt(pts, tour):
    tour, n, improved = tour[:], len(tour), True
    d = lambda i, j: math.dist(pts[i], pts[j])
    while improved:
        improved = False
        for i in range(n - 1):
            for j in range(i + 2, n if i > 0 else n - 1):
                a, b, c, e = tour[i], tour[i + 1], tour[j], tour[(j + 1) % n]
                if d(a, c) + d(b, e) < d(a, b) + d(c, e) - 1e-12:
                    tour[i + 1:j + 1] = reversed(tour[i + 1:j + 1])
                    improved = True
    return tour

def one_tree_bound(pts):
    best = 0
    for s in range(len(pts)):                     # try every special vertex
        rest = [v for v in range(len(pts)) if v != s]
        in_t, dist, w = {rest[0]}, {v: math.dist(pts[rest[0]], pts[v]) for v in rest[1:]}, 0
        while dist:                               # Prim on the other vertices
            v = min(dist, key=dist.get); w += dist.pop(v); in_t.add(v)
            for u in dist:
                dist[u] = min(dist[u], math.dist(pts[v], pts[u]))
        two = sorted(math.dist(pts[s], pts[v]) for v in rest)[:2]
        best = max(best, w + sum(two))
    return best

rng = random.Random(3)
pts = [(rng.random(), rng.random()) for _ in range(60)]
L = one_tree_bound(pts)
nn = nearest_neighbour(pts)
opt2 = two_opt(pts, nn)
for name, t in [("nearest neighbour", nn), ("NN + 2-opt", opt2)]:
    print(f"{name:18s} length {length(pts, t):.3f}   gap to 1-tree bound {100 * (length(pts, t) - L) / L:.1f}%")
```

The reported gap is an upper bound on the true gap to the optimum: if it says 18%, the tour is
*at most* 18% longer than optimal, whatever the optimum is. On random points the plain 1-tree
bound is itself roughly 10% below the optimum, so most of that 18% is slack in the bound, not in
the tour; the Held–Karp penalties of the project close most of it. That is a guarantee for *this*
instance, which is often more useful than a worst-case ratio for all instances.

:::aside Going deeper: benchmarks, challenges and reproducibility
Shared benchmark sets make results comparable: TSPLIB for routing (instances such as `berlin52`
and `kroA100` with known optima), the DIMACS Implementation Challenges (graph colouring, cliques,
shortest paths, graph partitioning), the SNAP collection of real networks, the OR-Library for
operations research, and the SAT Competition for solvers. The PACE challenge runs yearly
competitions for parameterised algorithms. Catherine McGeoch's *A Guide to Experimental
Algorithmics* and the volume *Algorithm Engineering: Bridging the Gap between Algorithm Theory
and Practice* (Müller-Hannemann and Schirra, editors) are the standard guides to method.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Timing one run of one size.** Noise, warm-up and caching make a single measurement
   meaningless. Repeat, take the minimum or median, and vary $n$.
2. **Timing the setup.** Generating random input inside the timed region can dominate the
   measurement; generate it first.
3. **Benchmarking on easy or unrepresentative inputs.** Random uniform graphs are a poor model of
   road networks or social networks; use real benchmark instances alongside generators.
4. **Hidden quadratic steps.** `list.pop(0)`, `x in some_list`, string concatenation in a loop and
   repeated `sorted` calls turn $O(n\log n)$ designs into $O(n^2)$ code. A doubling experiment
   finds them quickly; a profiler (`cProfile`) says where.
5. **Optimising before measuring.** Profile first; usually one small part of the code takes most
   of the time.
6. **Reporting heuristic results without a bound.** "Our tour has length 1,234" says little; "at
   most 2.1% above the Held–Karp bound" is a certificate.
7. **Over-trusting the RAM model.** An algorithm that does fewer operations but more random
   memory accesses can be slower; count cache misses or compare memory access patterns.
:::

:::quiz Quick check
- q: "A program takes 2 s on input size $n$ and 16 s on size $2n$. What exponent does a doubling experiment suggest?"
  options: ["3", "8", "2", "$\\log n$"]
  answer: A
  solution: |
    1. If $T(n) \\approx c n^b$, then $T(2n)/T(n) = 2^b$.
    2. $16/2 = 8 = 2^3$, so $b = 3$: **A**.
    3. B is the ratio itself, not the exponent; C would give ratio 4; D is not what a doubling ratio measures.
- q: "Why do timing experiments usually report the minimum of several repetitions for a fixed input?"
  options: ["Interference from the system only adds time, so the minimum is closest to the true cost", "The minimum is always equal to the average", "It hides slow outliers caused by the algorithm itself", "Because the first run is always the fastest"]
  answer: A
  solution: |
    1. For a deterministic computation on a fixed input, the work is the same each time; other processes, interrupts and cache pollution can only slow a run down.
    2. So the minimum best estimates the undisturbed cost: **A**.
    3. B is false in general; C is wrong because the input is fixed, so the algorithm's work does not vary; D is false: the first run is often *slowest* (cold caches).
- q: "A tour has length 105 and a 1-tree lower bound for the instance is 100. What do you know?"
  options: ["The tour is at most 5% longer than the optimal tour", "The tour is exactly 5% longer than optimal", "The optimal tour has length 100", "Nothing, since the bound may be wrong"]
  answer: A
  solution: |
    1. Every tour is a 1-tree, so $\\mathrm{OPT} \\ge 100$.
    2. Hence $105/\\mathrm{OPT} \\le 1.05$: **A**.
    3. B and C assume the bound is tight, which it rarely is; D ignores that the 1-tree bound is a theorem.
- q: "Which practices are sound? Select all that apply."
  type: multi
  options: ["Fixing random seeds and recording software versions", "Generating the input inside the timed region", "Comparing solvers with a performance profile over a benchmark set", "Counting search-tree nodes as well as measuring seconds"]
  answer: [A, C, D]
  solution: |
    1. A makes experiments reproducible.
    2. B is unsound: input generation can dominate the time measured.
    3. C summarises wins and robustness without being dominated by a few hard instances.
    4. D gives a machine-independent measure that explains time differences.
    5. So **A, C and D**.
:::

## Exercises

:::exercise [easy] Fitting an exponent
Write `fit_exponent(ns, times)` returning the least-squares slope $b$ of $\log t$ against $\log n$
(so that $t \approx c n^b$).

```python starter
import math

def fit_exponent(ns, times):
    # your code here
    pass
```

```python tests
import random
assert abs(fit_exponent([1, 2, 4, 8], [3, 12, 48, 192]) - 2) < 1e-9
assert abs(fit_exponent([10, 100, 1000], [5, 5, 5])) < 1e-9, "constant time has exponent 0"
r = random.Random(1)
ns = [1000 * 2 ** i for i in range(8)]
ts = [1e-7 * n ** 1.5 * r.uniform(0.95, 1.05) for n in ns]
assert abs(fit_exponent(ns, ts) - 1.5) < 0.05
```

:::solution
```python
import math

def fit_exponent(ns, times):
    xs = [math.log(n) for n in ns]
    ys = [math.log(t) for t in times]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = sum((x - mx) ** 2 for x in xs)
    return num / den
```
Taking logarithms turns $t = cn^b$ into the line $\log t = \log c + b\log n$, and the
least-squares slope is covariance over variance. With multiplicative noise of a few percent the
estimate is accurate because the sizes span a factor of 128. Use sizes that differ by large
factors: fitting over $n = 1000, 1100, 1200$ amplifies noise enormously.
:::
:::

:::exercise [easy] Nearest-neighbour tours
Write `nearest_neighbour(pts)` that starts at point 0 and repeatedly moves to the nearest
unvisited point (ties broken by the smaller index), returning the tour as a list of indices.

```python starter
import math

def nearest_neighbour(pts):
    # your code here
    pass
```

```python tests
assert nearest_neighbour([(0, 0), (3, 0), (1, 0), (10, 0)]) == [0, 2, 1, 3]
assert nearest_neighbour([(0, 0)]) == [0]
assert nearest_neighbour([(0, 0), (1, 0), (-1, 0)]) == [0, 1, 2], "tie: smaller index first"
import random
r = random.Random(2)
pts = [(r.random(), r.random()) for _ in range(50)]
t = nearest_neighbour(pts)
assert sorted(t) == list(range(50)) and t[0] == 0
```

:::solution
```python
import math

def nearest_neighbour(pts):
    tour, left = [0], set(range(1, len(pts)))
    while left:
        last = pts[tour[-1]]
        nxt = min(sorted(left), key=lambda j: math.dist(last, pts[j]))
        tour.append(nxt)
        left.remove(nxt)
    return tour
```
`min` returns the first minimal element of the sequence it scans, so scanning the remaining
indices in sorted order breaks ties towards the smaller index. This is $O(n^2)$ (with the sort,
$O(n^2\log n)$; a spatial index such as a k-d tree makes it near $O(n\log n)$). Nearest neighbour
has no constant approximation ratio in general metrics (it is $\Theta(\log n)$ in the worst case,
Rosenkrantz, Stearns and Lewis), yet on random points it is typically about 25% above optimal: a
fine starting point for local search.
:::
:::

:::exercise [medium] 2-opt local search
Write `two_opt(pts, tour)` that applies improving 2-opt moves until none exists and returns the
new tour (do not modify the input list).

```python starter
import math

def two_opt(pts, tour):
    # your code here
    pass
```

```python tests
import math, random
def _len(p, t):
    return sum(math.dist(p[t[i]], p[t[i - 1]]) for i in range(len(t)))
def _locally_optimal(p, t):
    n = len(t)
    d = lambda i, j: math.dist(p[i], p[j])
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            a, b, c, e = t[i], t[i + 1], t[j], t[(j + 1) % n]
            if d(a, c) + d(b, e) < d(a, b) + d(c, e) - 1e-9:
                return False
    return True
r = random.Random(4)
for _ in range(20):
    n = r.randint(4, 40)
    pts = [(r.random(), r.random()) for _ in range(n)]
    start = list(range(n)); r.shuffle(start)
    keep = start[:]
    t = two_opt(pts, start)
    assert start == keep, "input modified"
    assert sorted(t) == list(range(n))
    assert _len(pts, t) <= _len(pts, start) + 1e-9
    assert _locally_optimal(pts, t), "an improving 2-opt move remains"
sq = [(0, 0), (1, 1), (1, 0), (0, 1)]
assert abs(_len(sq, two_opt(sq, [0, 1, 2, 3])) - 4) < 1e-9, "the crossing in a square must be removed"
```

:::hint
For positions $i < j$, the move replaces edges (tour[i], tour[i+1]) and (tour[j], tour[j+1]) by
(tour[i], tour[j]) and (tour[i+1], tour[j+1]) and reverses tour[i+1..j]. Skip pairs of edges that
share a vertex (including $i = 0$, $j = n - 1$, which are adjacent around the cycle). Loop until
a full pass finds no improvement.
:::

:::solution
```python
import math

def two_opt(pts, tour):
    tour = list(tour)
    n = len(tour)
    d = lambda i, j: math.dist(pts[i], pts[j])
    improved = True
    while improved:
        improved = False
        for i in range(n - 1):
            for j in range(i + 2, n if i > 0 else n - 1):
                a, b, c, e = tour[i], tour[i + 1], tour[j], tour[(j + 1) % n]
                if d(a, c) + d(b, e) < d(a, b) + d(c, e) - 1e-12:
                    tour[i + 1:j + 1] = reversed(tour[i + 1:j + 1])
                    improved = True
    return tour
```
Reversing the segment between the two removed edges is what reconnects the tour as $(a, c)$ and
$(b, e)$. Each pass is $O(n^2)$ move evaluations, each $O(1)$, plus $O(n)$ per applied move for
the reversal. The tolerance prevents infinite loops from floating-point ties. Engineering
improvements: neighbour lists (only try $c$ among the 10 nearest points of $a$) and "don't look
bits" reduce a pass to near-linear time, which is how 2-opt scales to millions of cities.
:::
:::

:::exercise [medium] Performance profiles
Write `performance_profile(costs, taus)` where `costs` maps solver names to lists of positive
costs (one per instance, same order for every solver). Return a dict mapping each solver to the
list, for each $\tau$ in `taus`, of the fraction of instances on which the solver's cost is at most
$\tau$ times the best cost on that instance.

```python starter
def performance_profile(costs, taus):
    # your code here
    pass
```

```python tests
costs = {"A": [1, 2, 4, 10], "B": [2, 2, 2, 5], "C": [1, 8, 2, 20]}
p = performance_profile(costs, [1, 2, 4])
assert p["A"] == [0.5, 1.0, 1.0], p["A"]
assert p["B"] == [0.75, 1.0, 1.0], p["B"]
assert p["C"] == [0.5, 0.5, 1.0], p["C"]
assert performance_profile({"X": [3]}, [1, 1.5]) == {"X": [1.0, 1.0]}
```

:::hint
First compute the best cost per instance (the minimum over solvers). Then for each solver form
the ratios cost / best and count how many are at most each $\tau$ (allow a tiny tolerance).
:::

:::solution
```python
def performance_profile(costs, taus):
    solvers = list(costs)
    m = len(costs[solvers[0]])
    best = [min(costs[s][i] for s in solvers) for i in range(m)]
    out = {}
    for s in solvers:
        ratios = [costs[s][i] / best[i] for i in range(m)]
        out[s] = [sum(r <= tau + 1e-12 for r in ratios) / m for tau in taus]
    return out
```
At $\tau = 1$ the profile is the fraction of instances a solver wins (ties count for all
winners: B ties A on instance 2). As $\tau$ grows, a robust solver reaches 1 quickly; a solver
that is excellent on some instances and terrible on others (C) rises slowly. Plotting these step
functions for all solvers on one chart is the standard way to report benchmark results.
:::
:::

:::exercise [hard] Branch and bound for vertex cover
Write `bnb_vertex_cover(n, edges)` returning the size of a minimum vertex cover, using branch and
bound: branch on a maximum-degree vertex ($v$ in the cover, or all its neighbours in), keep the
best cover size found so far (start from the 2-approximation), and prune nodes whose chosen
count plus a greedy-matching lower bound reaches the best. It must handle 40-vertex sparse graphs
quickly.

```python starter
def bnb_vertex_cover(n, edges):
    # your code here
    pass
```

```python tests
import random, time
from itertools import combinations
def _brute(n, E):
    for k in range(n + 1):
        for S in combinations(range(n), k):
            if all(u in S or v in S for u, v in E):
                return k
r = random.Random(8)
for _ in range(60):
    n = r.randint(1, 10)
    E = [(u, v) for u in range(n) for v in range(u + 1, n) if r.random() < 0.4]
    assert bnb_vertex_cover(n, E) == _brute(n, E), (n, E)
E = [(u, v) for u in range(40) for v in range(u + 1, 40) if r.random() < 0.1]
t0 = time.perf_counter()
k = bnb_vertex_cover(40, E)
assert time.perf_counter() - t0 < 20, "too slow: is the bound pruning?"
assert all(isinstance(x, int) for x in [k])
```

:::hint
Represent the remaining graph as a dict of neighbour sets with no isolated vertices. The greedy
matching lower bound is a single pass over the edges. Prune when `chosen + lower_bound >= best`:
nothing below this node can *improve* on `best`.
:::

:::solution
```python
def bnb_vertex_cover(n, edges):
    adj = {v: set() for v in range(n)}
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)

    def matching(g):
        used, size = set(), 0
        for u in g:
            if u in used:
                continue
            for v in g[u]:
                if v not in used:
                    used.add(u); used.add(v); size += 1
                    break
        return size

    best = [2 * matching(adj)]

    def rec(g, chosen):
        g = {u: nb for u, nb in g.items() if nb}
        if not g:
            best[0] = min(best[0], chosen)
            return
        if chosen + matching(g) >= best[0]:
            return
        v = max(g, key=lambda u: len(g[u]))
        for S in ({v}, set(g[v])):
            rec({u: nb - S for u, nb in g.items() if u not in S}, chosen + len(S))

    rec(adj, 0)
    return best[0]
```
The bound is valid because each matching edge needs its own cover vertex. The initial upper bound
is achievable (the endpoints of a maximal matching), so `best` is always the size of a real
cover; the search returns the optimum because a subtree is cut only when it cannot contain
anything strictly better. The degree-based branching keeps the tree shallow on vertices of high
degree, and the bound removes most of the rest.
:::
:::

:::exercise [hard] A cache-friendly binary search
Write `eytzinger(a)` that returns the **Eytzinger layout** of a sorted list `a`: a list `e` of
length `len(a) + 1` with `e[0]` unused, where `e[1]` is the root of the implicit balanced search
tree and the children of `e[k]` are `e[2k]` and `e[2k+1]`. Then write `lower_bound(e, x)` that
returns the smallest element of the layout that is $\ge x$, or `None`, using the loop
`k = 2*k + (e[k] < x)` with no other comparisons, followed by a bit trick to recover the answer.

```python starter
def eytzinger(a):
    # your code here
    pass

def lower_bound(e, x):
    # your code here
    pass
```

```python tests
import bisect, random
assert eytzinger([1, 2, 3, 4, 5, 6, 7]) == [None, 4, 2, 6, 1, 3, 5, 7]
r = random.Random(3)
for _ in range(200):
    a = sorted(r.sample(range(1000), r.randint(0, 40)))
    e = eytzinger(a)
    assert len(e) == len(a) + 1
    for x in range(-2, 1003, 7):
        i = bisect.bisect_left(a, x)
        want = a[i] if i < len(a) else None
        assert lower_bound(e, x) == want, (a, x)
```

:::hint
Fill the layout by an in-order traversal of the implicit tree (left child, node, right child),
taking elements from the sorted list in order. In the search, each step appends a bit to `k`: 1
for "went right" (the element was smaller than `x`). The answer is the last node where you went
left: strip the trailing 1-bits of `k` and then one more bit. If `k` becomes 0, there is none.
:::

:::solution
```python
def eytzinger(a):
    n = len(a)
    e = [None] * (n + 1)
    it = iter(a)
    stack, k = [], 1
    while stack or k <= n:                 # iterative in-order traversal
        if k <= n:
            stack.append(k)
            k = 2 * k
        else:
            k = stack.pop()
            e[k] = next(it)
            k = 2 * k + 1
    return e

def lower_bound(e, x):
    n = len(e) - 1
    k = 1
    while k <= n:
        k = 2 * k + (e[k] < x)
    while k & 1:                           # undo the trailing "went right" steps
        k >>= 1
    k >>= 1                                # undo the last "went left" step
    return e[k] if k else None
```
In-order traversal of the implicit tree visits positions in increasing key order, so filling them
from the sorted list gives a valid search tree. The search loop has no data-dependent branch other
than the loop condition, so the processor can **prefetch** the next cache lines: the children of
$k$ for the next few levels lie at $2^d k + \text{small}$, close together. In C this layout beats
classic binary search by a factor of 2 to 3 on large arrays (Khuong and Morin); in Python the
interpreter hides the effect, but the bit trick is the same one used in the fast implementations.
:::
:::

:::summary
- Algorithm engineering cycles through design, analysis in realistic models, careful implementation and falsifiable experiments on real inputs.
- Constant factors, the memory hierarchy and typical-case structure often matter more than asymptotic worst-case bounds; external-memory, cache-oblivious and smoothed analysis are theory's answers.
- Measure properly: repeat and take the minimum or median, keep setup outside the timer, scale $n$ by doubling, fit exponents on a log-log scale, count operations, and fix seeds.
- Compare solvers over benchmark sets with performance profiles, not averages.
- Exact solvers for NP-hard problems combine branching, kernelisation, strong lower bounds and good early solutions; the bound is what makes branch and bound practical.
- Heuristics plus local search (2-opt, Lin–Kernighan) give excellent solutions; report them with a certified gap to a lower bound such as the 1-tree or Held–Karp bound.
:::
