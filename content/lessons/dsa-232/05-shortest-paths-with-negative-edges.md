---
title: "Shortest paths with negative edges"
minutes: 70
objectives:
  - "Explain where negative edge weights come from and why Dijkstra's algorithm fails on them"
  - "Implement Bellman-Ford, prove it correct with its dynamic-programming invariant, and analyse its $O(nm)$ running time"
  - "Detect a negative cycle, recover one from parent pointers, and say which distances it makes undefined"
  - "Model currency arbitrage and systems of difference constraints as shortest-path problems"
  - "Compute all-pairs shortest paths with Floyd-Warshall"
---

A currency trader can swap 1,000 US dollars for 900 euros, the euros for 810 pounds, and
the pounds back for 1,053 dollars. Three trades, and 53 dollars appear from nowhere. Real
exchange rates drift out of line like this for a fraction of a second, and banks run
algorithms to spot such **arbitrage** loops before anyone else does. Turn every rate into
an edge weight and the loop becomes a cycle whose total weight is *negative*. In this
lesson you meet the algorithms that handle negative weights: Bellman-Ford, which finds
shortest paths when they exist and loudly reports a negative cycle when they do not, and
Floyd-Warshall, which finds every pairwise distance at once.

## Where negative weights come from, and why Dijkstra breaks

A negative weight is any step that *reduces* the total you are adding up:

| setting | edge weight | negative when |
|---|---|---|
| a delivery route that pays you per stop | cost minus payment | a stop pays more than it costs to reach |
| a game level graph | damage taken | a square heals you |
| currency exchange | $-\log(\text{rate})$ | the rate is above 1 |
| scheduling constraints | allowed time gap | "B must start at least 5 minutes after A" |

Lesson 4's proof of Dijkstra used one fact: the rest of a path cannot make it shorter. A
single negative edge breaks that, and Dijkstra then settles a vertex too early:

```python run
import heapq

graph = {"A": [("B", 2), ("C", 3)], "B": [("D", 1)], "C": [("B", -2)], "D": []}

def dijkstra(graph, s):
    dist, settled, heap = {s: 0}, set(), [(0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if u in settled:
            continue
        settled.add(u)
        for v, w in graph[u]:
            if v not in dist or d + w < dist[v]:
                dist[v] = d + w
                heapq.heappush(heap, (d + w, v))
    return dist

print("Dijkstra says:", dijkstra(graph, "A"))
print("Truth: B = 3 - 2 = 1 and D = 1 + 1 = 2")
```

Dijkstra settled `B` at distance 2 and passed that on to `D` before discovering the
cheaper route through `C`. `dist["B"]` was later lowered to 1, but `B`'s edges were never
relaxed again, so `D` is stuck at 3.

:::note Why not add a constant to every weight?
A tempting fix is to add 2 to every weight so that none is negative. It changes the
answer: a path with $k$ edges grows by $2k$, so paths with many edges are punished more
than paths with few. In the graph above, $A \to C \to B$ (2 edges, true length 1) becomes
5, while $A \to B$ (1 edge, length 2) becomes 4, and the wrong route now looks best.
(There *is* a clever reweighting that works, Johnson's, in the aside at the end.)
:::

### Negative cycles

A **negative cycle** is a cycle whose weights sum to less than zero. If one can be reached
from $s$ and can reach $v$, then going round it once more always gives a shorter path, so
$\delta(s, v) = -\infty$: no shortest path exists. Any algorithm must therefore do two jobs:
compute distances when they are well defined, and detect the cycle when they are not.

When there is no negative cycle, some shortest path is **simple** (it repeats no vertex),
because a repeated vertex means a cycle of non-negative weight that can be cut out
without making the path longer. A simple path in a graph with $n$ vertices has at most
$n - 1$ edges. That small fact is the key to the next algorithm.

## Bellman-Ford: relax everything, again and again

Dijkstra relaxes each edge once, in a clever order. **Bellman-Ford** (Richard Bellman and
Lester Ford Jr., 1950s) gives up on cleverness: it relaxes **every** edge, in any order,
and repeats this $n - 1$ times.

```python run
def bellman_ford(n, edges, s):
    """Vertices 0..n-1, edges (u, v, w). Returns (dist, parent), or None on a negative cycle."""
    INF = float("inf")
    dist = [INF] * n
    parent = [None] * n
    dist[s] = 0
    for _ in range(n - 1):
        changed = False
        for u, v, w in edges:
            if dist[u] + w < dist[v]:        # inf + w stays inf, so unreached u does nothing
                dist[v] = dist[u] + w
                parent[v] = u
                changed = True
        if not changed:                      # nothing moved: every distance is final
            break
    for u, v, w in edges:                    # one more pass: can anything still improve?
        if dist[u] + w < dist[v]:
            return None
    return dist, parent

S, A, B, C, D = range(5)
edges = [(A, C, 3), (B, A, -4), (C, D, 2), (S, A, 6), (S, B, 5), (B, D, 4)]
dist, parent = bellman_ford(5, edges, S)
print("dist:  ", dict(zip("SABCD", dist)))
print("parent:", dict(zip("SABCD", ["-" if p is None else "SABCD"[p] for p in parent])))
```

:::theorem The Bellman-Ford invariant
After $k$ rounds, for every vertex $v$, `dist[v]` is at most the length of the shortest
path from $s$ to $v$ that uses **at most $k$ edges**.
:::

:::proof
By induction on $k$. For $k = 0$ only $s$ has a path of zero edges, and `dist[s]` $= 0$.
Suppose the claim holds after $k$ rounds, and let $P$ be a shortest path to $v$ with at
most $k + 1$ edges, whose last edge is $u \to v$. The part of $P$ before $u$ uses at most
$k$ edges, so after $k$ rounds `dist[u]` is at most its length. During round $k + 1$ the
edge $u \to v$ is relaxed, which sets `dist[v]` $\le$ `dist[u]` $+ w(u, v) \le$ length of
$P$. Values never increase, so the bound survives the rest of the round.
:::

With no negative cycle, every shortest path can be taken simple, with at most $n - 1$
edges, so after $n - 1$ rounds every `dist[v]` is at most $\delta(s, v)$. It is also at
least $\delta(s, v)$, because relaxation only ever records lengths of real paths. So the
distances are exact, and one more pass changes nothing. If a $n$-th pass *can* still
improve something, the distances are not well defined: there must be a reachable negative
cycle. (Proof sketch: if no edge could improve, summing `dist[v]` $\le$ `dist[u]` $+ w$
around any reachable cycle gives cycle weight $\ge 0$.)

Each round looks at all $m$ edges, so Bellman-Ford costs $O(nm)$: on a sparse graph that
is about $n^2$, much slower than Dijkstra's $O(m \log n)$. Use it when you must, not by
default. The `changed` flag often stops it after a few rounds in practice.

Bellman-Ford is really **dynamic programming** (dsa-231): define $d_k(v)$, the shortest
length using at most $k$ edges, with
$d_{k+1}(v) = \min\big(d_k(v),\ \min_{u \to v} d_k(u) + w(u, v)\big)$. The code computes
these tables in place, which can only make values smaller sooner, never wrong.

:::example Tracing Bellman-Ford
**Problem.** Trace the code above round by round, relaxing edges in the listed order
$(A, C), (B, A), (C, D), (S, A), (S, B), (B, D)$.

**Plan.** Keep one row of distances; update it edge by edge within each round.

1. **Round 1.** $(A, C)$, $(B, A)$, $(C, D)$: their tails are still $\infty$, nothing
   happens. $(S, A)$: $A \gets 6$. $(S, B)$: $B \gets 5$. $(B, D)$: $D \gets 9$.
2. **Round 2.** $(A, C)$: $C \gets 6 + 3 = 9$. $(B, A)$: $5 - 4 = 1 < 6$, so $A \gets 1$.
   $(C, D)$: $9 + 2 = 11$, no better than 9. The rest change nothing.
3. **Round 3.** $(A, C)$: $1 + 3 = 4 < 9$, so $C \gets 4$. $(C, D)$: $4 + 2 = 6 < 9$, so
   $D \gets 6$. Nothing else improves.
4. **Round 4.** No edge improves anything, so `changed` stays `False` and the loop stops.

| after round | S | A | B | C | D |
|---|---|---|---|---|---|
| 0 | 0 | $\infty$ | $\infty$ | $\infty$ | $\infty$ |
| 1 | 0 | 6 | 5 | $\infty$ | 9 |
| 2 | 0 | 1 | 5 | 9 | 9 |
| 3 | 0 | 1 | 5 | 4 | 6 |
| 4 | 0 | 1 | 5 | 4 | 6 |

**Check.** $D$'s shortest path $S \to B \to A \to C \to D$ has 4 edges and length
$5 - 4 + 3 + 2 = 6$. The invariant promised it by round 4; it arrived in round 3 because
edges relaxed earlier in a round help later ones in the same round. Relaxing the edges in
a lucky order (say, a topological order) would finish in one round.
:::

## Finding the negative cycle

Saying "there is a negative cycle" is useful; showing it is better. If round $n$ relaxes
an edge into some vertex $x$, then walking parent pointers back from $x$ must eventually
loop. Walk $n$ steps first: that guarantees you are *on* the cycle and not on a path
leading into it. Then follow parents until you return.

To find a negative cycle **anywhere** in the graph, not just one reachable from a chosen
$s$, start with every `dist` at 0. That is the same as adding a new source joined to every
vertex by an edge of weight 0, a trick you will use again below.

```python run
def find_negative_cycle(n, edges):
    dist = [0] * n                     # a virtual source reaches every vertex at cost 0
    parent = [None] * n
    x = None
    for _ in range(n):                 # n rounds: one more than the n-1 needed
        x = None
        for u, v, w in edges:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                x = v
    if x is None:
        return None                    # the last round changed nothing
    for _ in range(n):                 # step back n times to land on the cycle
        x = parent[x]
    cycle, y = [x], parent[x]
    while y != x:
        cycle.append(y)
        y = parent[y]
    return cycle[::-1]                 # parents point backwards, so reverse

edges = [(0, 1, 1), (1, 2, 2), (2, 3, -6), (3, 1, 1), (3, 4, 2)]
cyc = find_negative_cycle(5, edges)
w = {(u, v): c for u, v, c in edges}
print("cycle:", cyc, "weight:", sum(w[(cyc[i], cyc[(i + 1) % len(cyc)])] for i in range(len(cyc))))
```

Which distances does a negative cycle spoil? Exactly the vertices **reachable from** a
vertex on a reachable negative cycle. Mark every vertex that round $n$ can still improve,
then run BFS or DFS from those marks: everything found has distance $-\infty$, and every
other vertex keeps its correct finite (or $\infty$) distance.

:::example Spotting an arbitrage
**Problem.** Given these exchange rates (1 unit of the first currency buys this much of
the second), is there a sequence of trades that turns money into more money?

| from | to | rate |
|---|---|---|
| USD | EUR | 0.90 |
| EUR | GBP | 0.90 |
| GBP | USD | 1.30 |
| EUR | USD | 1.10 |
| GBP | EUR | 1.12 |

**Plan.** A loop of trades multiplies your money by the product of its rates, and is
profitable when the product exceeds 1. Taking logarithms, that is
$\sum \log r > 0$, or $\sum (-\log r) < 0$. So give each trade the weight $-\log r$ and look
for a negative cycle.

1. Number the currencies and build edges `(u, v, -log(rate))`.
2. Run `find_negative_cycle` from above.
3. Multiply the rates around the cycle to check the profit.

```python run
import math

def find_negative_cycle(n, edges, eps=1e-12):
    dist, parent, x = [0.0] * n, [None] * n, None
    for _ in range(n):
        x = None
        for u, v, w in edges:
            if dist[u] + w < dist[v] - eps:      # ignore floating-point noise
                dist[v], parent[v], x = dist[u] + w, u, v
    if x is None:
        return None
    for _ in range(n):
        x = parent[x]
    cycle, y = [x], parent[x]
    while y != x:
        cycle.append(y)
        y = parent[y]
    return cycle[::-1]

rates = [("USD", "EUR", 0.90), ("EUR", "GBP", 0.90), ("GBP", "USD", 1.30),
         ("EUR", "USD", 1.10), ("GBP", "EUR", 1.12)]
names = sorted({c for a, b, _ in rates for c in (a, b)})
idx = {c: i for i, c in enumerate(names)}
edges = [(idx[a], idx[b], -math.log(r)) for a, b, r in rates]

cycle = find_negative_cycle(len(names), edges)
rate = {(a, b): r for a, b, r in rates}
loop = [names[i] for i in cycle]
gain = 1.0
for i in range(len(loop)):
    gain *= rate[(loop[i], loop[(i + 1) % len(loop)])]
print("trade loop:", " -> ".join(loop + [loop[0]]))
print("1000 becomes", round(1000 * gain, 2))
```

**Check.** The algorithm reports a loop whose product of rates is greater than 1, so
1,000 units grow. Two loops are profitable here: USD, EUR, GBP, USD multiplies by
$0.9 \times 0.9 \times 1.3 = 1.053$, and EUR, GBP, EUR multiplies by
$0.9 \times 1.12 = 1.008$. Bellman-Ford returns whichever its parent pointers lead to; any
negative cycle is a valid answer. The small `eps` stops rounding errors in the logarithms
from reporting "cycles" that gain 0.0000000001%.
:::

## Difference constraints: scheduling with shortest paths

Here is a surprising use. Suppose you have unknowns $x_1, \dots, x_n$ (say, start times)
and constraints each of the form

$$ x_j - x_i \le c. $$

"Task 2 starts at most 4 minutes after task 1" is $x_2 - x_1 \le 4$. "Task 2 starts at
least 3 minutes after task 1" is $x_1 - x_2 \le -3$. Such a system is a **system of
difference constraints**.

Compare it with the triangle inequality: shortest distances satisfy
$\delta(v) \le \delta(u) + w(u, v)$, that is, $\delta(v) - \delta(u) \le w(u, v)$. So:

1. Make a vertex for each unknown, and for each constraint $x_j - x_i \le c$ add an edge
   $i \to j$ of weight $c$.
2. Add a source joined to every vertex with weight 0 (or start every `dist` at 0).
3. Run Bellman-Ford. If there is a negative cycle, the constraints are **contradictory**
   (adding them up around the cycle gives $0 \le$ a negative number). Otherwise
   $x_i = $ `dist[i]` satisfies every constraint.

Any solution can be shifted by a constant (all differences stay the same), so you can add
a constant to make the earliest start time 0. You will build this solver in the last
exercise.

## All pairs at once: Floyd-Warshall

Sometimes you want the distance between **every** pair of vertices: a table of driving
distances between towns, or the "how far is everyone from everyone" matrix behind a
network analysis. Running Bellman-Ford from each vertex costs $O(n^2 m)$. **Floyd-Warshall**
(1962) does it in $O(n^3)$ with three nested loops and a beautiful dynamic programme.

Number the vertices $0, \dots, n - 1$. Let $d_k(i, j)$ be the shortest length of a path
from $i$ to $j$ whose *intermediate* vertices all lie in $\{0, \dots, k - 1\}$. Either the
best such path avoids vertex $k$, or it passes through it once:

$$ d_{k+1}(i, j) = \min\big(d_k(i, j),\ d_k(i, k) + d_k(k, j)\big). $$

$d_0$ is the edge weights (0 on the diagonal), and $d_n$ is the answer. As with
Bellman-Ford, one table updated in place is enough.

```python run
def floyd_warshall(n, edges):
    INF = float("inf")
    d = [[0 if i == j else INF for j in range(n)] for i in range(n)]
    for u, v, w in edges:
        d[u][v] = min(d[u][v], w)
    for k in range(n):                 # allow k as an intermediate vertex
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    if any(d[i][i] < 0 for i in range(n)):
        return None                    # some vertex reaches itself at negative cost
    return d

edges = [(0, 1, 3), (1, 2, -2), (0, 2, 4), (2, 3, 2), (3, 0, 1)]
for row in floyd_warshall(4, edges):
    print(row)
```

The loop over `k` **must** be the outermost: the recurrence builds $d_{k+1}$ from a complete
$d_k$. Negative weights are fine, and a negative cycle shows up as a negative number on the
diagonal. For dense graphs, or small $n$ (a few hundred), Floyd-Warshall's tiny constant
makes it the practical choice.

:::aside Going deeper: Johnson's algorithm and faster tools
For all pairs on a *sparse* graph with negative edges, **Johnson's algorithm** (1977) runs
Bellman-Ford once from a virtual source to get potentials $h(v) = \delta(v)$, then
reweights each edge to $w'(u, v) = w(u, v) + h(u) - h(v)$. The triangle inequality makes
every $w' \ge 0$, and every path from $s$ to $t$ changes by the same amount $h(s) - h(t)$,
so shortest paths stay shortest. Then it runs Dijkstra from every vertex:
$O(nm \log n)$ in all. This is the reweighting that works, unlike adding a constant. The
same potential idea makes A\* (lesson 4) correct. For a single source, a queue-based
variant of Bellman-Ford (often called SPFA) is quick on many inputs but still $O(nm)$ in
the worst case; and if the graph is a DAG, lesson 3's topological-order relaxation handles
negative weights in $O(n + m)$.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Using Dijkstra "because the negative edge is small".** Any negative edge can break it.
   Check `min(w) >= 0` before you choose Dijkstra.
2. **Adding a constant to remove negatives.** It favours paths with fewer edges and
   changes the answer.
3. **Too few rounds, or no final check.** $n - 1$ rounds give the distances; you need the
   extra pass to *know* there is no negative cycle.
4. **Counting $n$ wrongly with a virtual source.** Adding a source makes $n + 1$ vertices,
   so you need $n$ rounds. Starting all `dist` at 0 has the same effect.
5. **Limiting the number of edges with in-place updates.** "At most $k$ edges" needs each
   round to read the *previous* round's values (a copy), or a long path can sneak through
   in a single round.
6. **Wrong loop order in Floyd-Warshall.** `k` outermost. With `i` or `j` outermost the
   code still runs but gives wrong distances.
7. **Recovering a cycle without stepping back $n$ times.** The vertex relaxed in round $n$
   may lie on a path *into* the cycle rather than on it.
:::

:::quiz Quick check
- q: "Bellman-Ford runs on a graph with 6 vertices and no negative cycle. At most how many rounds of relaxing every edge are needed before all distances are correct?"
  options: ["1", "5", "6", "It depends on the weights, with no fixed bound"]
  answer: B
  solution: |
    1. With no negative cycle, some shortest path to each vertex is simple, so it has at most $n - 1 = 5$ edges.
    2. The invariant says after $k$ rounds every path with at most $k$ edges has been accounted for, so 5 rounds suffice.
    3. A is enough only for lucky edge orders. C is the number of rounds used to *detect* a negative cycle. D is false: the bound is $n - 1$ regardless of weights.
    4. So the answer is **B**.
- q: "Which statements about negative edges are true? Select all that apply."
  type: multi
  options: ["Adding the same constant to every edge weight preserves shortest paths", "If a negative cycle is reachable from $s$ and can reach $v$, then the distance from $s$ to $v$ is $-\\infty$", "Floyd-Warshall reports a negative cycle as a negative entry on the diagonal", "A DAG with negative edges can be solved in $O(n + m)$"]
  answer: [B, C, D]
  solution: |
    1. A is false: a path with $k$ edges grows by $k$ times the constant, so paths with more edges are punished more.
    2. B is true: going round the cycle once more always shortens the path, without limit.
    3. C is true: a vertex on a negative cycle reaches itself with negative total weight.
    4. D is true: a DAG has no cycles at all, so relaxing edges in topological order (lesson 3) works with any weights.
    5. So the answer is **B, C and D**.
- q: "To use shortest paths for currency arbitrage, which weight should the trade with exchange rate $r$ get?"
  options: ["$r$", "$-r$", "$-\\log r$", "$1 / r$"]
  answer: C
  solution: |
    1. A loop is profitable when the product of its rates is greater than 1, i.e. $\sum \log r > 0$.
    2. That is $\sum (-\log r) < 0$: a negative cycle when the weight is $-\log r$.
    3. A and B add rates instead of multiplying them. D still multiplies, and shortest paths add weights, so the product of $1/r$ cannot be tested.
    4. So the answer is **C**.
- q: "In Floyd-Warshall, which loop must be the outermost?"
  options: ["The loop over the intermediate vertex `k`", "The loop over the start vertex `i`", "The loop over the end vertex `j`", "Any order gives the same result"]
  answer: A
  solution: |
    1. The recurrence computes $d_{k+1}$ from the complete table $d_k$, which allows only intermediates $0..k-1$.
    2. So every pair $(i, j)$ must be updated for one value of $k$ before moving to $k + 1$: `k` outermost.
    3. With `i` or `j` outermost, some entries are combined before the paths they need have been found, giving wrong answers. So D is false.
    4. So the answer is **A**.
:::

## Exercises

:::exercise [easy] Bellman-Ford distances
Write `bellman_ford(n, edges, s)` for vertices `0 .. n - 1` and directed edges
`(u, v, w)` (weights may be negative, but there is no negative cycle). Return the list of
distances from `s`, with `float("inf")` for unreachable vertices.

```python starter
def bellman_ford(n, edges, s):
    pass
```

```python tests
INF = float("inf")
assert bellman_ford(4, [(0, 1, 2), (0, 2, 3), (2, 1, -2), (1, 3, 1)], 0) == [0, 1, 3, 2]
assert bellman_ford(3, [(0, 1, -5)], 0) == [0, -5, INF]
assert bellman_ford(1, [], 0) == [0]
chain = [(i + 1, i, -1) for i in range(5)]           # edges listed in the worst order
assert bellman_ford(6, chain, 5) == [-5, -4, -3, -2, -1, 0]
```

:::solution
```python
def bellman_ford(n, edges, s):
    INF = float("inf")
    dist = [INF] * n
    dist[s] = 0
    for _ in range(n - 1):
        changed = False
        for u, v, w in edges:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                changed = True
        if not changed:
            break
    return dist
```
The chain test lists its edges backwards, so each round moves the information only one step
along the chain: it really needs all $n - 1 = 5$ rounds. `float("inf") + w` is still
infinite for any finite `w`, so edges out of unreached vertices never change anything.
:::
:::

:::exercise [easy] Any negative cycle?
Write `has_negative_cycle(n, edges)` returning `True` if the directed graph (vertices
`0 .. n - 1`) contains a negative cycle **anywhere**, reachable or not.

```python starter
def has_negative_cycle(n, edges):
    pass
```

```python tests
assert has_negative_cycle(3, [(0, 1, 1), (1, 2, -1), (2, 0, -1)]) is True
assert has_negative_cycle(3, [(0, 1, 1), (1, 2, -1), (2, 0, 0)]) is False, "weight exactly 0 is not negative"
assert has_negative_cycle(4, [(0, 1, 5), (2, 3, -1), (3, 2, -1)]) is True, "the cycle 2-3 is not reachable from 0"
assert has_negative_cycle(2, [(0, 1, -10)]) is False, "a negative edge alone is not a cycle"
assert has_negative_cycle(1, [(0, 0, -1)]) is True, "a negative self-loop is a cycle"
```

:::solution
```python
def has_negative_cycle(n, edges):
    dist = [0] * n                    # a virtual source at distance 0 from everyone
    for _ in range(n):                # n + 1 vertices with the virtual source: n rounds
        changed = False
        for u, v, w in edges:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                changed = True
        if not changed:
            return False
    return True
```
Starting every distance at 0 acts like a new source joined to every vertex, so every cycle
is reachable. That graph has $n + 1$ vertices, so distances must settle within $n$ rounds
if there is no negative cycle. If the $n$-th round still changes something, there is one.
Stopping as soon as a round changes nothing is both a speed-up and the "no cycle" answer.
:::
:::

:::exercise [medium] Cheapest flight with few stops
Flights are directed edges `(u, v, price)` between cities `0 .. n - 1`, prices
non-negative. Write `cheapest_within(n, flights, src, dst, k)` returning the cheapest price
from `src` to `dst` using **at most `k` stops** (that is, at most `k + 1` flights), or `-1`
if impossible.

```python starter
def cheapest_within(n, flights, src, dst, k):
    pass
```

```python tests
f = [(0, 1, 100), (1, 2, 100), (0, 2, 500)]
assert cheapest_within(3, f, 0, 2, 1) == 200
assert cheapest_within(3, f, 0, 2, 0) == 500, "no stops: only the direct flight"
f2 = [(0, 1, 1), (1, 2, 1), (2, 3, 1), (0, 3, 10)]
assert cheapest_within(4, f2, 0, 3, 1) == 10, "the cheap route needs 2 stops"
assert cheapest_within(4, f2, 0, 3, 2) == 3
assert cheapest_within(2, [], 0, 1, 5) == -1
# in-place updates would let the 3-flight route sneak through with k = 0
f3 = [(0, 1, 1), (1, 2, 1), (2, 3, 1), (0, 3, 50)]
assert cheapest_within(4, f3, 0, 3, 0) == 50
```

:::hint
This is Bellman-Ford limited to $k + 1$ rounds, where round $r$ means "at most $r$
flights". To keep that meaning exact, read from the *previous* round's distances: copy the
list at the start of each round and write into the copy.
:::

:::solution
```python
def cheapest_within(n, flights, src, dst, k):
    INF = float("inf")
    dist = [INF] * n
    dist[src] = 0
    for _ in range(k + 1):
        new = dist[:]                      # this round may only build on last round
        for u, v, p in flights:
            if dist[u] + p < new[v]:
                new[v] = dist[u] + p
        dist = new
    return -1 if dist[dst] == INF else dist[dst]
```
After round $r$, `dist[v]` is exactly the cheapest price with at most $r$ flights, because
each round extends last round's paths by one flight only. Updating in place (as plain
Bellman-Ford does) is fine when you only want the final distances, but here it could chain
$0 \to 1 \to 2 \to 3$ within a single round if the flights happen to be listed in that
order, breaking the stop limit, which is what the last test catches. Dijkstra on its own
is wrong here too: the cheapest way to an intermediate city may use too many stops.
:::
:::

:::exercise [medium] Arbitrage detector
Write `has_arbitrage(rates)` where `rates` is a list of `(from_currency, to_currency, rate)`
triples with currency names as strings. Return `True` if some sequence of trades starting
and ending in the same currency multiplies your money by more than `1 + 1e-9`.

```python starter
import math

def has_arbitrage(rates):
    pass
```

```python tests
r = [("USD", "EUR", 0.9), ("EUR", "GBP", 0.9), ("GBP", "USD", 1.3)]
assert has_arbitrage(r) is True, "0.9 * 0.9 * 1.3 = 1.053"
fair = [("USD", "EUR", 0.9), ("EUR", "USD", 1 / 0.9), ("EUR", "JPY", 160.0), ("JPY", "EUR", 1 / 160.0)]
assert has_arbitrage(fair) is False, "fair rates round-trip to exactly 1"
assert has_arbitrage([("A", "B", 2.0)]) is False
assert has_arbitrage([("A", "B", 2.0), ("B", "C", 0.3), ("C", "A", 2.0)]) is True, "1.2 > 1"
assert has_arbitrage([("A", "B", 2.0), ("B", "C", 0.2), ("C", "A", 2.0)]) is False, "0.8 < 1"
```

:::hint
Number the currencies, give each trade the weight $-\log r$, and look for a negative cycle
anywhere. Floating-point logs of fair rates do not cancel exactly, so only count an
improvement if it is larger than a small tolerance such as `1e-9`.
:::

:::solution
```python
import math

def has_arbitrage(rates):
    names = sorted({c for a, b, _ in rates for c in (a, b)})
    idx = {c: i for i, c in enumerate(names)}
    edges = [(idx[a], idx[b], -math.log(r)) for a, b, r in rates]
    n = len(names)
    dist = [0.0] * n
    for _ in range(n):
        changed = False
        for u, v, w in edges:
            if dist[u] + w < dist[v] - 1e-9:
                dist[v] = dist[u] + w
                changed = True
        if not changed:
            return False
    return True
```
A loop of trades multiplies money by $\prod r$; it is profitable when $\sum (-\log r) < 0$,
which is a negative cycle. In the "fair" test, $\log 0.9 + \log(1/0.9)$ is $0$ in exact
arithmetic but may come out as about $10^{-17}$ in floating point; the tolerance stops that
noise from being reported as a money machine.
:::
:::

:::exercise [hard] Show me the cycle
Write `negative_cycle(n, edges)` that returns a list of vertices `[c0, c1, ..., ck]` such
that the edges `c0 -> c1 -> ... -> ck -> c0` all exist and their weights sum to less than
zero, or `None` if the graph has no negative cycle. If several edges join the same pair,
use the lightest.

```python starter
def negative_cycle(n, edges):
    pass
```

```python tests
def check(n, edges):
    best = {}
    for u, v, w in edges:
        best[(u, v)] = min(w, best.get((u, v), w))
    cyc = negative_cycle(n, edges)
    assert cyc is not None, "a negative cycle exists"
    assert len(set(cyc)) == len(cyc), "a cycle visits each vertex once"
    total = 0
    for i in range(len(cyc)):
        edge = (cyc[i], cyc[(i + 1) % len(cyc)])
        assert edge in best, f"edge {edge} is not in the graph"
        total += best[edge]
    assert total < 0, f"cycle {cyc} has weight {total}"

check(5, [(0, 1, 1), (1, 2, 2), (2, 3, -6), (3, 1, 1), (3, 4, 2)])
check(3, [(0, 1, -1), (1, 2, -1), (2, 0, -1)])
check(1, [(0, 0, -3)])
check(6, [(0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 4, -10), (4, 2, 1), (5, 0, 1)])
assert negative_cycle(3, [(0, 1, 1), (1, 2, 1), (2, 0, -2)]) is None, "weight 0 is not negative"
assert negative_cycle(2, []) is None
```

:::hint
Run $n$ rounds from all-zero distances, remembering the last vertex `x` relaxed in the last
round. If there is one, step `x = parent[x]` $n$ times so that you are surely on the cycle,
then collect parents until you return to `x`, and reverse.
:::

:::solution
```python
def negative_cycle(n, edges):
    dist = [0] * n
    parent = [None] * n
    x = None
    for _ in range(n):
        x = None
        for u, v, w in edges:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                x = v
    if x is None:
        return None
    for _ in range(n):
        x = parent[x]
    cycle = [x]
    y = parent[x]
    while y != x:
        cycle.append(y)
        y = parent[y]
    return cycle[::-1]
```
If round $n$ still relaxes an edge into `x`, the parent pointers starting at `x` cannot lead
back to the (virtual) source in fewer than $n$ steps without repeating a vertex, so they
contain a cycle, and one can show its weight is negative (every parent edge is "tight or
better", and summing around the cycle gives a negative total). Walking back $n$ steps
first puts us on that cycle rather than on a tail leading into it. Collecting parents
walks the cycle backwards, so we reverse to list the edges in their real direction. The
relaxation keeps the lightest of any parallel edges, matching the test.
:::
:::

:::exercise [hard] A schedule from constraints
Tasks `0 .. n - 1` have unknown start times. Each constraint `(i, j, c)` means
"$x_j - x_i \le c$" (task `j` starts at most `c` minutes after task `i`; a negative `c`
means at least `-c` minutes **before**). Write `schedule(n, constraints)` returning a list
of integer start times that satisfies every constraint and whose **earliest start is 0**,
or `None` if the constraints contradict each other.

```python starter
def schedule(n, constraints):
    pass
```

```python tests
def ok(n, cons):
    x = schedule(n, cons)
    assert x is not None, "these constraints can be met"
    assert len(x) == n and min(x) == 0, f"earliest start must be 0, got {x}"
    for i, j, c in cons:
        assert x[j] - x[i] <= c, f"x[{j}] - x[{i}] = {x[j] - x[i]} > {c}"

# task 1 at least 3 after task 0, task 2 at least 2 after task 1, task 2 at most 6 after task 0
ok(3, [(1, 0, -3), (2, 1, -2), (0, 2, 6)])
ok(4, [(0, 1, 5), (1, 2, 5), (3, 0, -1)])
ok(2, [])
ok(5, [(0, 1, 0), (1, 0, 0), (2, 3, -4), (4, 2, -1)])
# at least 5 after, but at most 3 after: impossible
assert schedule(2, [(1, 0, -5), (0, 1, 3)]) is None
assert schedule(3, [(0, 1, -1), (1, 2, -1), (2, 0, -1)]) is None
```

:::hint
Each constraint becomes an edge `i -> j` of weight `c`. Start all distances at 0 (a virtual
source), run Bellman-Ford for `n` rounds, and report `None` if the last round still
changes something. The distances satisfy every constraint; subtract their minimum so the
earliest start is 0.
:::

:::solution
```python
def schedule(n, constraints):
    dist = [0] * n
    for _ in range(n):
        changed = False
        for i, j, c in constraints:
            if dist[i] + c < dist[j]:
                dist[j] = dist[i] + c
                changed = True
        if not changed:
            low = min(dist) if dist else 0
            return [d - low for d in dist]
    return None
```
When no edge can be relaxed, `dist[j] <= dist[i] + c` holds for every edge, which is
exactly $x_j - x_i \le c$. Shifting every value by the same amount keeps every difference,
so subtracting the minimum makes the earliest start 0 without breaking anything. If the
$n$-th round still changes something, there is a negative cycle; adding the constraints
around it gives $0 \le (\text{negative number})$, a contradiction, so no schedule exists.
For example, "at least 5 after" and "at most 3 after" give the cycle $0 \to 1 \to 0$ of
weight $3 - 5 = -2$.
:::
:::

:::summary
- Negative weights arise from profits, rewards, $-\log$ of rates and "at least" constraints. **Dijkstra fails** on them, and adding a constant to every weight changes the answer.
- A reachable **negative cycle** makes distances $-\infty$. Without one, shortest paths can be taken simple, with at most $n - 1$ edges.
- **Bellman-Ford** relaxes every edge $n - 1$ times: after round $k$ all paths of at most $k$ edges are accounted for. It costs $O(nm)$, stops early when nothing changes, and detects a negative cycle if an extra round still improves something.
- Starting all distances at 0 (a virtual source) finds cycles **anywhere**; walking parents back $n$ steps and then round the loop **recovers** the cycle.
- **Arbitrage** is a negative cycle under weights $-\log r$; **difference constraints** $x_j - x_i \le c$ become edges $i \to j$ of weight $c$, solved by Bellman-Ford.
- **Floyd-Warshall** finds all-pairs distances in $O(n^3)$ with `k` as the outer loop; a negative diagonal entry signals a negative cycle. Johnson's reweighting makes Dijkstra usable for sparse all-pairs.
:::
