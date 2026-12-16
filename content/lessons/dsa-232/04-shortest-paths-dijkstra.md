---
title: "Shortest paths: Dijkstra"
minutes: 70
objectives:
  - "Explain why breadth-first search fails on weighted graphs and define shortest-path distance, relaxation and the shortest-path tree"
  - "Implement Dijkstra's algorithm with a binary heap and lazy deletion, and analyse its $O((n + m) \\log n)$ running time"
  - "Prove that Dijkstra's greedy choice is correct when all edge weights are non-negative, and show where the proof breaks otherwise"
  - "Model real problems (grids, delays, reliability, extra state) as weighted graphs and solve them with Dijkstra"
---

Your phone's map app is asked for the fastest way across town. The street network has
hundreds of thousands of junctions, and a route that takes fewer turns is often slower:
a motorway detour of twelve road segments beats a short cut of five segments through a
market. Breadth-first search, which counted *edges*, would happily send you through the
market. What you need is the path whose total **length** (or time, or cost) is smallest.
In 1956 Edsger Dijkstra, then a young programmer in Amsterdam, worked out how to do this
in about twenty minutes at a café, without pen and paper. His algorithm is still at the
heart of every route planner, network router and game path-finder, and in this lesson you
will understand it well enough to prove it correct and bend it to new problems.

## From hops to lengths

In a **weighted graph** every edge $u \to v$ carries a number $w(u, v)$, its **weight**.
The **length** of a path is the sum of its edge weights, and the **shortest-path distance**
$\delta(s, v)$ is the smallest length of any path from $s$ to $v$ ($\infty$ if there is no
path). We store weighted graphs as in lesson 1: a dictionary mapping each vertex to a list
of `(neighbour, weight)` pairs.

Why not simply run BFS? Because BFS settles vertices in order of the number of edges, and
that order is wrong as soon as edges differ in length:

```python run
from collections import deque

graph = {
    "A": [("B", 10), ("C", 1)],
    "C": [("D", 1)],
    "D": [("B", 1)],
    "B": [],
}

# BFS distance in hops, then add up the weights along the BFS path
parent = {"A": None}
queue = deque(["A"])
while queue:
    u = queue.popleft()
    for v, w in graph[u]:
        if v not in parent:
            parent[v] = u
            queue.append(v)

def path_length(t):
    total = 0
    while parent[t] is not None:
        p = parent[t]
        total += dict(graph[p])[t]
        t = p
    return total

print("BFS route to B has length", path_length("B"))   # A -> B directly: 10
print("but A -> C -> D -> B has length", 1 + 1 + 1)
```

BFS reaches `B` in one hop and never reconsiders. The three-hop path is more than three
times shorter.

### Relaxation

Every shortest-path algorithm in this module is built from one small operation. Keep a
**tentative distance** `dist[v]`, an upper bound on $\delta(s, v)$: the length of the best
path to $v$ found so far. To **relax** the edge $u \to v$ is to ask "is going through $u$
better than what I have?":

```python
if dist[u] + w(u, v) < dist[v]:
    dist[v] = dist[u] + w(u, v)
    parent[v] = u
```

Relaxation never makes `dist[v]` wrong: it only ever replaces a bound by the length of an
actual path. The **parent** pointers record which edge gave each improvement, and when the
algorithm finishes they form a **shortest-path tree**: following parents from any $v$ back
to $s$ traces a shortest path, exactly as in BFS.

The whole art is choosing **which** edges to relax, in **what order**, so that every
`dist[v]` falls all the way to $\delta(s, v)$ with as little work as possible. True
distances obey the **triangle inequality** $\delta(s, v) \le \delta(s, u) + w(u, v)$ for
every edge, so once no edge can be relaxed any more, every bound is exact.

## Dijkstra's idea: settle the nearest vertex next

Picture the source as a lamp whose light spreads along the edges at one metre per second.
Vertices light up in order of their distance. Dijkstra's algorithm simulates exactly that:

1. Set `dist[s] = 0` and every other `dist` to $\infty$. No vertex is **settled** yet.
2. Repeat: among the unsettled vertices, pick the one $u$ with the **smallest** `dist`.
   Declare it settled; `dist[u]` is now final. Relax every edge leaving $u$.
3. Stop when every reachable vertex is settled.

This is a **greedy** algorithm in the sense of dsa-231: at each step it makes the choice
that looks best right now and never undoes it. Greedy choices are usually wrong, so we
owe a proof that this one is right. It is right only because no edge weight is negative.

:::theorem Dijkstra's invariant
If every edge weight is non-negative, then whenever Dijkstra's algorithm settles a vertex
$u$, `dist[u]` $= \delta(s, u)$.
:::

:::proof
Suppose not, and let $u$ be the **first** vertex settled with `dist[u]` $> \delta(s, u)$.
Then $u \ne s$ and $u$ is reachable, so take a true shortest path $P$ from $s$ to $u$.
At the moment $u$ is chosen, $s$ is settled and $u$ is not, so walking along $P$ there is
a first unsettled vertex $y$; let $x$ be the settled vertex just before it.

* $x$ was settled earlier, correctly (since $u$ is the first mistake), so
  `dist[x]` $= \delta(s, x)$. When $x$ was settled the edge $x \to y$ was relaxed, so
  `dist[y]` $\le \delta(s, x) + w(x, y) = \delta(s, y)$, because the part of $P$ up to $y$ is
  itself a shortest path. Hence `dist[y]` $= \delta(s, y)$.
* $y$ lies on $P$ before $u$, and the rest of $P$ from $y$ to $u$ has **non-negative**
  length, so $\delta(s, y) \le \delta(s, u)$.

Putting these together: `dist[y]` $= \delta(s, y) \le \delta(s, u) <$ `dist[u]`. So $y$ was
unsettled with a strictly smaller `dist` than $u$, and the algorithm would have chosen $y$,
not $u$. Contradiction.
:::

Notice the single place where the proof used non-negative weights: "the rest of the path
cannot make things shorter". In lesson 5 you will see a graph where a negative edge
breaks exactly that step.

## Implementing it with a heap

The step "pick the unsettled vertex with the smallest `dist`" is a job for a **priority
queue**, which you built as a binary heap in dsa-230. Python's `heapq` module keeps a
plain list arranged as a min-heap: `heappush` and `heappop` cost $O(\log k)$ for a heap of
$k$ items, and `heap[0]` is always the smallest. We push pairs `(distance, vertex)`;
tuples compare by their first item, so the nearest vertex comes out first.

`heapq` has no "decrease this key" operation. The standard trick is **lazy deletion**:
when `dist[v]` improves, push a *new* pair and leave the old, larger one in the heap. When
an out-of-date (**stale**) pair is popped later, recognise it and skip it.

```python run
import heapq

def dijkstra(graph, source):
    """Shortest distances and parents from source. All weights must be >= 0."""
    dist = {source: 0}
    parent = {source: None}
    heap = [(0, source)]
    settled = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in settled:              # a stale entry: u was settled more cheaply before
            continue
        settled.add(u)
        for v, w in graph[u]:
            nd = d + w
            if v not in dist or nd < dist[v]:   # relax u -> v
                dist[v] = nd
                parent[v] = u
                heapq.heappush(heap, (nd, v))
    return dist, parent

graph = {
    "A": [("B", 4), ("C", 2)],
    "B": [("D", 5)],
    "C": [("B", 1), ("D", 8), ("E", 10)],
    "D": [("E", 2), ("F", 6)],
    "E": [("F", 2)],
    "F": [],
}
dist, parent = dijkstra(graph, "A")
print("distances:", dist)
print("parents:  ", parent)

def path_to(parent, t):
    path = []
    while t is not None:
        path.append(t)
        t = parent[t]
    return path[::-1]

print("shortest A -> F:", " -> ".join(path_to(parent, "F")), "length", dist["F"])
```

Vertices missing from `dist` are unreachable; using a dictionary this way avoids filling
in $\infty$ for every vertex in a huge graph. An equally common way to recognise a stale
entry, with no `settled` set, is `if d > dist[u]: continue`.

:::example Tracing Dijkstra by hand
**Problem.** Run Dijkstra from `A` on the graph above and record what the heap holds at
each step. Check the final distances.

**Plan.** Pop the smallest pair, skip it if stale, otherwise settle and relax.

1. Start: heap $\{(0, A)\}$. Pop $(0, A)$, settle $A$. Relax: $B \gets 4$, $C \gets 2$.
   Heap $\{(2, C), (4, B)\}$.
2. Pop $(2, C)$, settle $C$. Relax: $B$: $2 + 1 = 3 < 4$, so $B \gets 3$; $D \gets 10$;
   $E \gets 12$. Heap $\{(3, B), (4, B), (10, D), (12, E)\}$. The pair $(4, B)$ is now stale.
3. Pop $(3, B)$, settle $B$. Relax: $D$: $3 + 5 = 8 < 10$, so $D \gets 8$.
   Heap $\{(4, B), (8, D), (10, D), (12, E)\}$.
4. Pop $(4, B)$: $B$ is settled, skip.
5. Pop $(8, D)$, settle $D$. Relax: $E$: $10 < 12$, so $E \gets 10$; $F \gets 14$.
6. Pop $(10, D)$: stale, skip. Pop $(10, E)$, settle $E$. Relax: $F$: $12 < 14$, so
   $F \gets 12$.
7. Pop $(12, E)$: stale. Pop $(12, F)$, settle $F$. Pop $(14, F)$: stale. Heap empty.

| vertex | A | C | B | D | E | F |
|---|---|---|---|---|---|---|
| settled with dist | 0 | 2 | 3 | 8 | 10 | 12 |

**Check.** Vertices were settled in non-decreasing order of distance (0, 2, 3, 8, 10, 12),
as the lamp picture predicts. The path to $F$ is $A \to C \to B \to D \to E \to F$ with
length $2 + 1 + 5 + 2 + 2 = 12$, five edges long even though $A \to C \to D \to F$ has only
three: $2 + 8 + 6 = 16$.
:::

### Running time

Each vertex is settled once, and its outgoing edges are scanned once, so the relaxation
work is $O(n + m)$. Every successful relaxation pushes one pair, so there are at most
$m + 1$ pushes and as many pops; each costs $O(\log m)$. Because a simple graph has
$m < n^2$, $\log m < 2 \log n$, so

$$ T(n, m) = O\big((n + m) \log n\big). $$

On a road network, where $m$ is a small multiple of $n$, that is nearly linear. Two
alternatives are worth knowing:

| priority queue | running time | best for |
|---|---|---|
| plain array, scan for the minimum | $O(n^2 + m) = O(n^2)$ | dense graphs, $m \approx n^2$ |
| binary heap (this lesson) | $O((n + m) \log n)$ | sparse graphs, the usual case |
| Fibonacci heap | $O(m + n \log n)$ | theory; rarely faster in practice |

### Stopping early

A route planner wants one target $t$, not every vertex. Because vertices are settled in
order of distance, the moment $t$ is popped (not pushed!) its distance is final and you
can `return`. On a city map this typically explores a disc around $s$ whose radius is
$\delta(s, t)$, often a small fraction of the whole graph.

## Modelling problems for Dijkstra

Dijkstra solves far more than road maps, once you see the graph hiding in the problem.
The vertices need not be places: they can be any **states**, and the edges any **moves**
with a non-negative cost.

:::example Cheapest route across rough terrain
**Problem.** A robot crosses a grid of terrain. Entering a cell costs the number written
in it (mud is expensive), and the robot moves up, down, left or right. What is the
cheapest total cost from the top-left to the bottom-right cell, counting the start cell?

```text
1 3 1 1
1 5 1 9
4 2 1 1
```

**Plan.** Each cell $(r, c)$ is a vertex. A move into cell $(r', c')$ is an edge of weight
`grid[r'][c']`. We do not need to build the graph as a dictionary: generate the
neighbours on the fly.

1. Start with `dist[(0, 0)] = grid[0][0]`, because the start cell is counted.
2. Run Dijkstra, producing neighbours inside the loop and checking that they are on the
   grid.
3. Return the distance of the bottom-right cell as soon as it is popped.

```python run
import heapq

def cheapest_crossing(grid):
    rows, cols = len(grid), len(grid[0])
    start, goal = (0, 0), (rows - 1, cols - 1)
    dist = {start: grid[0][0]}
    heap = [(grid[0][0], start)]
    while heap:
        d, (r, c) = heapq.heappop(heap)
        if (r, c) == goal:
            return d                       # popped, so final
        if d > dist[(r, c)]:
            continue                       # stale
        for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= nr < rows and 0 <= nc < cols:
                nd = d + grid[nr][nc]
                if nd < dist.get((nr, nc), float("inf")):
                    dist[(nr, nc)] = nd
                    heapq.heappush(heap, (nd, (nr, nc)))

grid = [[1, 3, 1, 1],
        [1, 5, 1, 9],
        [4, 2, 1, 1]]
print("cheapest crossing:", cheapest_crossing(grid))
```

**Check.** The answer, 8, is the path right, right, down, down, right:
$1 + 3 + 1 + 1 + 1 + 1 = 8$. The tempting path down the left side costs
$1 + 1 + 4 + 2 + 1 + 1 = 10$, and anything through the 5 or the 9 is worse. Note that
weights live on *cells* here, not edges: modelling turned "cost of a cell" into "cost of
the edge entering it".
:::

Three more modelling tricks come up again and again.

**Many sources.** "How far is every house from its *nearest* fire station?" Push every
station with distance 0 at the start. This is the weighted version of multi-source BFS
from lesson 2, and equivalent to adding a super-source joined to every station by an edge
of weight 0.

**Products instead of sums.** On a network where each link succeeds with probability
$p_e$, the most reliable route maximises $\prod p_e$. Since $\log$ turns products into sums
and $0 < p_e \le 1$ makes $-\log p_e \ge 0$, minimising $\sum (-\log p_e)$ with Dijkstra
finds it.

```python run
import heapq, math

links = {"S": [("A", 0.9), ("B", 0.5)], "A": [("T", 0.6)], "B": [("T", 0.99)], "T": []}
g = {u: [(v, -math.log(p)) for v, p in nbrs] for u, nbrs in links.items()}

dist = {"S": 0.0}
heap = [(0.0, "S")]
while heap:
    d, u = heapq.heappop(heap)
    if d > dist[u]:
        continue
    for v, w in g[u]:
        if d + w < dist.get(v, math.inf):
            dist[v] = d + w
            heapq.heappush(heap, (d + w, v))
print("best success probability S -> T:", round(math.exp(-dist["T"]), 4))
print("via A:", 0.9 * 0.6, " via B:", 0.5 * 0.99)
```

**Extra state.** Sometimes the cost of a move depends on your history: whether you have
already used a discount coupon, how much fuel is left, which key you are carrying. Put that
history *into the vertex*. A vertex becomes a pair like `(city, coupon_used)`, and the new
graph, called a **product graph** or **state graph**, is still an ordinary weighted graph
with non-negative weights. You will do this in the last exercise.

:::aside Going deeper: A* search
Dijkstra explores in a growing disc around $s$, even in directions that lead away from
$t$. **A\*** (Hart, Nilsson and Raphael, 1968) orders the heap by `dist[v] + h(v)`, where
$h(v)$ is a **heuristic** estimate of the remaining distance to $t$, such as the
straight-line distance on a map. If $h$ never overestimates and satisfies
$h(u) \le w(u, v) + h(v)$ (it is **consistent**), A\* is exactly Dijkstra on the reweighted
edges $w(u, v) - h(u) + h(v) \ge 0$, so it is still correct, and it explores a narrow
ellipse towards $t$ instead of a disc. With $h = 0$ it *is* Dijkstra. Production route
planners go further with preprocessing, such as contraction hierarchies, to answer
continent-sized queries in microseconds. The project for this module asks you to try A*.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Negative weights.** Dijkstra can return wrong answers silently when any weight is
   negative, even with no negative cycle. Check your input, and use lesson 5's algorithms
   when negatives are possible.
2. **Settling on push instead of pop.** A vertex's distance is final only when it is
   *popped* with its smallest key. Marking it "done" when it is first pushed (as BFS does)
   freezes the first, possibly long, path that reached it.
3. **Forgetting stale entries.** With lazy deletion the same vertex can be popped several
   times. Without the `settled` or `d > dist[u]` check you re-relax its edges each time:
   still correct, but the running time can blow up.
4. **Stopping when the target is pushed.** Early exit is safe only when $t$ is *popped*.
   A cheaper path to $t$ may be found after it was first pushed.
5. **Heap ties that cannot be compared.** If two pairs have equal distance, Python compares
   the second items. Vertices that are dictionaries or custom objects raise `TypeError`.
   Push `(dist, counter, vertex)` with an increasing counter, or use vertex ids.
6. **Undirected graphs stored one way.** For a two-way street, add the edge in both
   directions when you build the adjacency list.
:::

:::quiz Quick check
- q: "Dijkstra's algorithm with a binary heap runs on a graph with $n$ vertices and $m$ edges. What is its running time?"
  options: ["$O(n + m)$", "$O((n + m) \\log n)$", "$O(nm)$", "$O(n^2 \\log n)$ always"]
  answer: B
  solution: |
    1. There are at most $m + 1$ pushes and pops, each costing $O(\log m) = O(\log n)$.
    2. Scanning the adjacency lists adds $O(n + m)$.
    3. Total: $O((n + m) \log n)$. A is BFS's time (no heap). C is Bellman-Ford's time from lesson 5. D is not the bound for sparse graphs.
    4. So the answer is **B**.
- q: "In which situations does Dijkstra's algorithm (as written in this lesson) give correct distances? Select all that apply."
  type: multi
  options: ["All weights are positive integers", "Some weights are 0", "One edge has weight $-1$ but there is no cycle", "All weights are positive real numbers"]
  answer: [A, B, D]
  solution: |
    1. The correctness proof needs only that no weight is **negative**: the tail of a path cannot shorten it.
    2. A and D: positive weights, integer or real, are fine.
    3. B: weight 0 is non-negative, so the proof still holds.
    4. C: a single negative edge can break it, as lesson 5 shows; having no cycle does not help.
    5. So the answer is **A, B and D**.
- q: "With lazy deletion, the heap pops the pair $(7, v)$ but `dist[v]` is already 5. What should happen?"
  options: ["Update `dist[v]` to 7", "Skip the pair: it is stale", "Relax $v$'s edges again with distance 7", "Raise an error: the heap is corrupted"]
  answer: B
  solution: |
    1. The pair $(7, v)$ was pushed when 7 was the best known distance; later a path of length 5 was found and $(5, v)$ was pushed and popped first.
    2. The old pair is **stale** and must be ignored.
    3. A would make the distance worse; C wastes work (and with $d = 7$ could set wrong distances if parents were updated without comparison); D is wrong because stale pairs are expected.
    4. So the answer is **B**.
- q: 'You want the route through a network that maximises the product of the link success probabilities. Which weight do you give a link with probability $p$ so that Dijkstra finds it?'
  options: ["$p$", "$1 - p$", "$-\\log p$", "$\\log p$"]
  answer: C
  solution: |
    1. Maximising $\prod p_e$ is the same as maximising $\sum \log p_e$, i.e. minimising $\sum (-\log p_e)$.
    2. Since $0 < p \le 1$, $-\log p \ge 0$: valid for Dijkstra.
    3. A and B are sums of the wrong quantity (minimising $\sum p$ prefers unreliable links). D gives negative weights and minimising it would find the *least* reliable path.
    4. So the answer is **C**.
:::

## Exercises

:::exercise [easy] Distances on numbered vertices
Vertices are `0, 1, ..., n - 1`, and `edges` is a list of directed edges `(u, v, w)` with
`w >= 0`. Write `shortest_distances(n, edges, s)` returning a list `d` of length `n` where
`d[v]` is the shortest distance from `s` to `v`, or `float("inf")` if `v` is unreachable.

```python starter
import heapq

def shortest_distances(n, edges, s):
    # build an adjacency list, then run Dijkstra
    pass
```

```python tests
INF = float("inf")
assert shortest_distances(3, [(0, 1, 5), (1, 2, 1), (0, 2, 10)], 0) == [0, 5, 6]
assert shortest_distances(4, [(0, 1, 1)], 0) == [0, 1, INF, INF], "unreachable vertices get inf"
assert shortest_distances(1, [], 0) == [0]
assert shortest_distances(3, [(0, 1, 2), (1, 0, 2), (1, 2, 0)], 2) == [INF, INF, 0], "edges are directed"
assert shortest_distances(4, [(0, 1, 4), (0, 1, 2), (1, 3, 1), (0, 3, 9)], 0) == [0, 2, INF, 3], "parallel edges"
```

:::solution
```python
import heapq

def shortest_distances(n, edges, s):
    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
    dist = [float("inf")] * n
    dist[s] = 0
    heap = [(0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue                      # stale entry
        for v, w in adj[u]:
            if d + w < dist[v]:
                dist[v] = d + w
                heapq.heappush(heap, (dist[v], v))
    return dist
```
With numbered vertices a list is simpler than a dictionary, and starting every distance
at $\infty$ makes the relaxation test `d + w < dist[v]` work for undiscovered vertices
too. Parallel edges are harmless: the lighter one wins the relaxation.
:::
:::

:::exercise [easy] Following the parents
Write `path_to(parent, t)` that takes the `parent` dictionary produced by `dijkstra` (the
source maps to `None`) and returns the path from the source to `t` as a list. If `t` is not
in `parent` (unreachable), return `[]`.

```python starter
def path_to(parent, t):
    pass
```

```python tests
parent = {"A": None, "C": "A", "B": "C", "D": "B", "E": "D", "F": "E"}
assert path_to(parent, "F") == ["A", "C", "B", "D", "E", "F"]
assert path_to(parent, "A") == ["A"], "the source's path is just itself"
assert path_to(parent, "Z") == [], "unreachable"
assert path_to({0: None, 2: 0}, 2) == [0, 2]
```

:::solution
```python
def path_to(parent, t):
    if t not in parent:
        return []
    path = []
    while t is not None:
        path.append(t)
        t = parent[t]
    return path[::-1]
```
Walking parents gives the path backwards, from `t` to the source, so we reverse it at the
end. Appending and reversing once is $O(k)$ for a path of $k$ vertices; inserting at the
front of a list each time would be $O(k^2)$.
:::
:::

:::exercise [medium] Network delay
A signal is sent from server `k` in a network of `n` servers `0 .. n - 1`. `times` is a
list of directed links `(u, v, t)`: a signal at `u` reaches `v` after `t` milliseconds.
Write `network_delay(n, times, k)` returning how long it takes until **every** server has
received the signal, or `-1` if some server never does.

```python starter
import heapq

def network_delay(n, times, k):
    pass
```

```python tests
assert network_delay(4, [(1, 0, 1), (1, 2, 1), (2, 3, 1)], 1) == 2
assert network_delay(2, [(0, 1, 1)], 1) == -1, "server 0 is never reached from 1"
assert network_delay(1, [], 0) == 0
assert network_delay(3, [(0, 1, 5), (0, 2, 1), (2, 1, 1)], 0) == 2
assert network_delay(3, [(0, 1, 4), (1, 2, 3), (0, 2, 10)], 0) == 7
```

:::hint
The time at which server `v` hears the signal is $\delta(k, v)$, since the signal spreads
along every link at once. The answer is the largest of these distances.
:::

:::solution
```python
import heapq

def network_delay(n, times, k):
    adj = [[] for _ in range(n)]
    for u, v, t in times:
        adj[u].append((v, t))
    dist = [float("inf")] * n
    dist[k] = 0
    heap = [(0, k)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, t in adj[u]:
            if d + t < dist[v]:
                dist[v] = d + t
                heapq.heappush(heap, (dist[v], v))
    worst = max(dist)
    return -1 if worst == float("inf") else worst
```
This is the lamp picture made literal: the signal floods outwards, and each server hears it
at its shortest-path distance. Everyone has heard it once the farthest server has, so the
answer is the maximum distance, and an infinite one means some server is unreachable.
:::
:::

:::exercise [medium] Cheapest grid path
Write `min_path_cost(grid)` for a rectangular grid of non-negative integers: the cheapest
total cost of moving from the top-left to the bottom-right cell with moves up, down, left
or right, where the cost of a path is the sum of **all** cells on it, both ends included.

```python starter
import heapq

def min_path_cost(grid):
    pass
```

```python tests
assert min_path_cost([[1, 3, 1, 1], [1, 5, 1, 9], [4, 2, 1, 1]]) == 8
assert min_path_cost([[7]]) == 7, "a single cell"
assert min_path_cost([[1, 2], [3, 4]]) == 7
g = [[1, 1, 1, 1],
     [9, 9, 9, 1],
     [1, 1, 1, 1],
     [1, 9, 9, 9],
     [1, 1, 1, 1]]
assert min_path_cost(g) == 14, "the snake path must go left as well as right"
```

:::hint
Use the worked example's approach. Moves that go up or left matter: in the last test the
cheapest path winds back and forth, which a "right and down only" dynamic programme would
miss.
:::

:::solution
```python
import heapq

def min_path_cost(grid):
    rows, cols = len(grid), len(grid[0])
    goal = (rows - 1, cols - 1)
    dist = {(0, 0): grid[0][0]}
    heap = [(grid[0][0], 0, 0)]
    while heap:
        d, r, c = heapq.heappop(heap)
        if (r, c) == goal:
            return d
        if d > dist[(r, c)]:
            continue
        for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= nr < rows and 0 <= nc < cols:
                nd = d + grid[nr][nc]
                if nd < dist.get((nr, nc), float("inf")):
                    dist[(nr, nc)] = nd
                    heapq.heappush(heap, (nd, nr, nc))
```
Each cell is a vertex and moving into a cell costs that cell's value. In the snake grid the
path runs right along row 0, down, left along row 2, down the left column and right along
row 4: 14 cells of cost 1. Dijkstra finds it because it allows all four moves; a
right-and-down dynamic programme would be forced through a 9.
:::
:::

:::exercise [hard] Counting shortest paths
Write `count_shortest_paths(graph, s, t)` for a directed graph with **positive** weights
(given as a dict of `(neighbour, weight)` lists, every vertex a key). Return the number of
different shortest paths from `s` to `t` (0 if `t` is unreachable).

```python starter
import heapq

def count_shortest_paths(graph, s, t):
    pass
```

```python tests
g = {"s": [("a", 1), ("b", 1)], "a": [("t", 1)], "b": [("t", 1)], "t": []}
assert count_shortest_paths(g, "s", "t") == 2
g2 = {"s": [("a", 1), ("b", 2)], "a": [("t", 2)], "b": [("t", 1)], "t": []}
assert count_shortest_paths(g2, "s", "t") == 2, "equal lengths 3 and 3"
g3 = {"s": [("a", 1), ("b", 1)], "a": [("t", 1)], "b": [("t", 5)], "t": []}
assert count_shortest_paths(g3, "s", "t") == 1
assert count_shortest_paths({"s": [], "t": []}, "s", "t") == 0
# a chain of 10 diamonds: 2 ** 10 shortest paths
d = {}
for i in range(10):
    d[i] = [(("u", i), 1), (("l", i), 1)]
    d[("u", i)] = [(i + 1, 1)]
    d[("l", i)] = [(i + 1, 1)]
d[10] = []
assert count_shortest_paths(d, 0, 10) == 1024
assert count_shortest_paths(g, "s", "s") == 1
```

:::hint
Keep `ways[v]` next to `dist[v]`. When relaxing $u \to v$ with a *strictly shorter*
distance, reset `ways[v] = ways[u]`; with an *equal* distance, add `ways[u]`. Why is
`ways[u]` already final when $u$ is popped? Because weights are positive, every vertex on
a shortest path into $u$ is settled before $u$. (Mixed vertex types in the last test mean
the heap must never compare two vertices: add a counter.)
:::

:::solution
```python
import heapq
from itertools import count

def count_shortest_paths(graph, s, t):
    dist = {s: 0}
    ways = {s: 1}
    tie = count()                       # breaks ties so vertices are never compared
    heap = [(0, next(tie), s)]
    settled = set()
    while heap:
        d, _, u = heapq.heappop(heap)
        if u in settled:
            continue
        settled.add(u)
        for v, w in graph[u]:
            nd = d + w
            if v not in dist or nd < dist[v]:
                dist[v] = nd
                ways[v] = ways[u]
                heapq.heappush(heap, (nd, next(tie), v))
            elif nd == dist[v]:
                ways[v] += ways[u]
    return ways.get(t, 0)
```
Every shortest path to $v$ ends with an edge $u \to v$ where $\delta(u) + w = \delta(v)$, so
the number of shortest paths to $v$ is the sum of `ways[u]` over such predecessors. With
positive weights, all those predecessors have $\delta(u) < \delta(v)$ and are settled
(with final counts) before $v$, so each contributes exactly once, when it is popped. Zero
weights would break this: a predecessor at the same distance might be settled after $v$
has already passed its count on. The counter in each heap entry stops Python comparing
an integer vertex with a tuple vertex when distances tie.
:::
:::

:::exercise [hard] One half-price ticket
You travel between cities `0 .. n - 1` along directed routes `(u, v, price)` with even,
non-negative prices. You hold **one** coupon that lets you pay half price on a single route
of your choice. Write `cheapest_with_coupon(n, routes, s, t)` returning the cheapest cost
from `s` to `t`, or `-1` if `t` is unreachable.

```python starter
import heapq

def cheapest_with_coupon(n, routes, s, t):
    pass
```

```python tests
r = [(0, 1, 10), (1, 2, 10), (0, 2, 30)]
assert cheapest_with_coupon(3, r, 0, 2) == 15, "halve the 30 route"
r2 = [(0, 1, 100), (1, 2, 2), (0, 3, 40), (3, 2, 40)]
assert cheapest_with_coupon(4, r2, 0, 2) == 52, "halve the 100 route"
assert cheapest_with_coupon(2, [], 0, 1) == -1
assert cheapest_with_coupon(1, [], 0, 0) == 0
r3 = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (0, 3, 20)]
assert cheapest_with_coupon(4, r3, 0, 3) == 10
```

:::hint
Halving the most expensive edge of the cheapest path is **not** always optimal (look at
the second test). Make a state graph whose vertices are `(city, used)` with `used` in
`{0, 1}`. From `(u, 0)` a route can be taken at full price to `(v, 0)` or at half price to
`(v, 1)`; from `(u, 1)` only at full price to `(v, 1)`. The answer is the better of the two
copies of `t`.
:::

:::solution
```python
import heapq

def cheapest_with_coupon(n, routes, s, t):
    adj = [[] for _ in range(n)]
    for u, v, p in routes:
        adj[u].append((v, p))
    INF = float("inf")
    dist = {(s, 0): 0}
    heap = [(0, s, 0)]
    while heap:
        d, u, used = heapq.heappop(heap)
        if d > dist[(u, used)]:
            continue
        for v, p in adj[u]:
            moves = [(v, used, p)]
            if used == 0:
                moves.append((v, 1, p // 2))   # spend the coupon here
            for nv, nused, cost in moves:
                nd = d + cost
                if nd < dist.get((nv, nused), INF):
                    dist[(nv, nused)] = nd
                    heapq.heappush(heap, (nd, nv, nused))
    best = min(dist.get((t, 0), INF), dist.get((t, 1), INF))
    return -1 if best == INF else best
```
The state graph has $2n$ vertices and at most $3m$ edges, all non-negative, so Dijkstra
applies and costs $O(m \log n)$. In the second test, the cheapest path without a coupon is
$0 \to 3 \to 2$ at 80 (halving gives 60), but $0 \to 1 \to 2$ at 102 becomes $50 + 2 = 52$.
Greedy reasoning about one fixed path cannot see that; the state graph considers every
path and every choice of discounted edge at once.
:::
:::

:::summary
- In a weighted graph BFS's hop counts are wrong; the **shortest-path distance** $\delta(s, v)$ is the least total weight. Algorithms improve tentative distances by **relaxing** edges and record a **shortest-path tree** with parent pointers.
- **Dijkstra** repeatedly settles the unsettled vertex with the smallest tentative distance and relaxes its edges. It is correct whenever **no edge weight is negative**: the tail of a path can never make it shorter.
- With a binary heap (`heapq`) and **lazy deletion** of stale entries it runs in $O((n + m) \log n)$; a plain array gives $O(n^2)$, better for dense graphs.
- A vertex's distance is final when it is **popped**, not pushed, which also makes early exit at a target safe.
- Many problems become Dijkstra after modelling: cells as vertices, several sources at distance 0, $-\log p$ for reliabilities, and **state graphs** that fold extra history (coupons, fuel, keys) into the vertices. **A\*** adds a heuristic to aim the search at the target.
:::
