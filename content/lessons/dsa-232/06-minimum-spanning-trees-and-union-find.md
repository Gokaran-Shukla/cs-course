---
title: "Minimum spanning trees and union-find"
minutes: 75
objectives:
  - "Define spanning trees and minimum spanning trees, and prove the cut property that makes greedy MST algorithms correct"
  - "Implement a union-find (disjoint-set) structure with union by size and path compression, and explain its near-constant cost"
  - "Implement Kruskal's and Prim's algorithms and compare their running times"
  - "Apply MSTs and union-find to clustering, bottleneck routes and dynamic connectivity"
---

A rural council wants to connect nine villages to a fibre-optic network. Engineers have
priced every possible cable route between pairs of villages; some routes cross a river and
cost a fortune, others run along an existing road and are cheap. The council does not need
a cable between every pair: it only needs every village to be connected to every other,
directly or through other villages, for the least total cost. A network that connects
everything with no wasted loops is a tree, so the council is asking for the **cheapest
tree** that touches every village. This is the minimum spanning tree problem, first solved
in 1926 by Otakar Borůvka for the electrical grid of Moravia. Two greedy algorithms solve
it in nearly linear time, and one of them needs a small, astonishingly efficient data
structure, union-find, that is worth knowing for its own sake.

## Spanning trees and the cut property

Throughout this lesson the graph is **undirected**, **connected** and **weighted**. A
**spanning tree** of a graph is a subset of its edges that connects all $n$ vertices and
contains no cycle. Every spanning tree has exactly $n - 1$ edges: a tree on $n$ vertices
always does (lesson 1). A **minimum spanning tree** (MST) is a spanning tree whose total
edge weight is as small as possible.

Here is the example graph we will use all lesson, as an edge list, which is the form the
algorithms actually use (draw it: six vertices A to F, nine edges):

| edge | A-B | A-C | B-C | B-D | C-D | C-E | D-E | D-F | E-F |
|---|---|---|---|---|---|---|---|---|---|
| weight | 4 | 1 | 2 | 5 | 8 | 10 | 2 | 6 | 3 |

A **cut** is a split of the vertices into two non-empty groups $S$ and $V \setminus S$. An
edge **crosses** the cut if it has one end in each group. Every spanning tree must contain
at least one crossing edge for every cut, or the two sides would be disconnected. The whole
theory of MSTs rests on one fact about cuts.

:::theorem The cut property
Let $F$ be a set of edges contained in some MST, and let $(S, V \setminus S)$ be a cut that
no edge of $F$ crosses. If $e$ is a lightest edge crossing the cut, then $F \cup \{e\}$ is
also contained in some MST.
:::

:::proof
Let $T$ be an MST containing $F$. If $e \in T$ we are done. Otherwise, adding $e = (u, v)$
to $T$ creates exactly one cycle: $e$ plus the tree path from $v$ back to $u$. That path
starts on one side of the cut and ends on the other, so it contains another crossing edge
$e'$. Since $e$ is a lightest crossing edge, $w(e) \le w(e')$. Now $T' = T + e - e'$ is
still connected (any route that used $e'$ can go round the cycle through $e$ instead) and
has $n - 1$ edges, so it is a spanning tree, with
$w(T') = w(T) + w(e) - w(e') \le w(T)$. So $T'$ is an MST too. It contains $F$, because
$e'$ crosses the cut and no edge of $F$ does, and it contains $e$.
:::

The cut property says: **any** cut, **any** lightest crossing edge, is safe to take. The
two classic algorithms differ only in which cut they look at. A companion fact, the
**cycle property**, says the opposite: if an edge is the unique heaviest edge on some
cycle, it belongs to **no** MST, because removing it from any tree that contains it and
reconnecting with a lighter cycle edge does better. If all edge weights are different, the
MST is unique.

## Kruskal's algorithm

**Kruskal's algorithm** (Joseph Kruskal, 1956) is the greediest idea possible:

1. Sort the edges from lightest to heaviest.
2. Go through them in order. Take an edge if it joins two vertices that are **not yet
   connected** by the edges taken so far; skip it if it would close a cycle.
3. Stop after $n - 1$ edges.

Why is it correct? When Kruskal takes $e = (u, v)$, let $S$ be the set of vertices already
connected to $u$ by chosen edges. No chosen edge crosses the cut $(S, V \setminus S)$, and
$e$ does. Every lighter edge crossing this cut was considered earlier, and since it joined
two different groups it would have been taken, merging them, so it would not cross the
cut now. Hence $e$ is a lightest crossing edge, and the cut property says it is safe.

:::example Kruskal by hand
**Problem.** Find an MST of the graph in the table above.

**Plan.** Sort the edges, then accept or reject each one while tracking which vertices are
already connected (the groups).

1. Sorted: A-C 1, B-C 2, D-E 2, E-F 3, A-B 4, B-D 5, D-F 6, C-D 8, C-E 10.
2. A-C (1): A and C are in different groups. **Take.** Groups: {A, C}, {B}, {D}, {E}, {F}.
3. B-C (2): different groups. **Take.** Groups: {A, B, C}, {D}, {E}, {F}.
4. D-E (2): **Take.** Groups: {A, B, C}, {D, E}, {F}.
5. E-F (3): **Take.** Groups: {A, B, C}, {D, E, F}.
6. A-B (4): A and B are both in {A, B, C}. It would close the cycle A-B-C. **Skip.**
7. B-D (5): different groups. **Take.** One group: everything. We have $n - 1 = 5$ edges, so
   stop.

**Check.** Total weight $1 + 2 + 2 + 3 + 5 = 13$. The cut property confirms the most
expensive choice: the cut {A, B, C} versus {D, E, F} is crossed by B-D 5, C-D 8 and C-E 10,
and some edge across it is needed, so B-D, the lightest, is the right one.
:::

The only hard part is step 2's question, "are $u$ and $v$ already connected?", asked $m$
times while the groups keep merging. Running a BFS each time would cost $O(n)$ per edge.
We need a data structure built for exactly this.

## Union-find: keeping track of groups

A **union-find** structure (also called a **disjoint-set** structure) stores a collection
of non-overlapping sets over the items $0, \dots, n - 1$ and supports two operations:

* `find(x)`: return a **representative** of the set containing $x$. Two items are in the
  same set exactly when they have the same representative.
* `union(a, b)`: merge the sets containing $a$ and $b$.

The classic implementation stores each set as a tree in a single `parent` array:
`parent[x]` is $x$'s parent, and a **root** (its own parent) represents its set. `find`
walks up to the root; `union` hangs one root under the other.

Done naively, the trees can become long chains and `find` costs $O(n)$. Two simple rules
fix this:

* **Union by size**: hang the root of the *smaller* tree under the root of the larger.
  An item's depth grows by one only when its tree is merged into one at least as large, so
  its tree's size at least doubles each time; that can happen at most $\log_2 n$ times.
  Every tree therefore has depth at most $\log_2 n$.
* **Path compression**: after `find(x)` has located the root, point every item on the way
  directly at the root. The next `find` on any of them takes one step.

```python run
class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))   # every item starts as its own root
        self.size = [1] * n
        self.components = n

    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while x != root:               # path compression
            nxt = self.parent[x]
            self.parent[x] = root
            x = nxt
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False               # already in the same set
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra            # ra is now the larger root
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.components -= 1
        return True

uf = UnionFind(6)
for a, b in [(0, 1), (2, 3), (1, 3), (4, 5)]:
    print(f"union({a}, {b}) ->", uf.union(a, b), " parent:", uf.parent)
print("0 and 2 connected?", uf.find(0) == uf.find(2))
print("0 and 4 connected?", uf.find(0) == uf.find(4))
print("components:", uf.components)
```

How much do the two rules matter? Here is the worst case for naive union, a sequence that
builds one long chain, compared with union by size:

```python run
def depth(parent, x):
    d = 0
    while parent[x] != x:
        x = parent[x]
        d += 1
    return d

n = 1024
naive = list(range(n))
def naive_find(x):
    while naive[x] != x:
        x = naive[x]
    return x
for i in range(1, n):
    naive[naive_find(0)] = naive_find(i)   # always hang the old tree under the new item

bysize, size = list(range(n)), [1] * n
def size_find(x):
    while bysize[x] != x:
        x = bysize[x]
    return x
for i in range(1, n):
    ra, rb = size_find(0), size_find(i)
    if size[ra] < size[rb]:
        ra, rb = rb, ra
    bysize[rb] = ra
    size[ra] += size[rb]

print("deepest item, naive union:  ", max(depth(naive, x) for x in range(n)))
print("deepest item, union by size:", max(depth(bysize, x) for x in range(n)))
```

With both rules, a sequence of $m$ operations on $n$ items takes $O(m \, \alpha(n))$ time,
where $\alpha$ is the **inverse Ackermann function** (Robert Tarjan, 1975). It grows so
slowly that $\alpha(n) \le 4$ for any $n$ that fits in this universe, so in practice each
operation costs a small constant. This is an **amortised** bound, in the sense of dsa-230:
an individual `find` can still be slow, but it flattens the tree for everyone after it.

:::note Union-find cannot split
Union-find only merges. It cannot delete an edge or split a set. Problems that need both
("is the network still connected after this cable is cut?") need other tools, or a trick
such as processing the cuts in reverse order as additions.
:::

### Kruskal with union-find

```python run
class UnionFind:                       # as defined above, compressed
    def __init__(self, n):
        self.parent, self.size, self.components = list(range(n)), [1] * n, n
    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb], self.size[ra] = ra, self.size[ra] + self.size[rb]
        self.components -= 1
        return True

def kruskal(n, edges):
    """edges: (u, v, w) with vertices 0..n-1. Returns (total, chosen) or None if disconnected."""
    uf = UnionFind(n)
    total, chosen = 0, []
    for u, v, w in sorted(edges, key=lambda e: e[2]):
        if uf.union(u, v):             # False means u and v were already connected
            total += w
            chosen.append((u, v, w))
            if len(chosen) == n - 1:
                break
    return (total, chosen) if len(chosen) == n - 1 else None

names = "ABCDEF"
i = {c: k for k, c in enumerate(names)}
edges = [(i[a], i[b], w) for a, b, w in [("A", "B", 4), ("A", "C", 1), ("B", "C", 2),
         ("B", "D", 5), ("C", "D", 8), ("C", "E", 10), ("D", "E", 2), ("D", "F", 6), ("E", "F", 3)]]
total, chosen = kruskal(6, edges)
print("MST weight:", total)
print("edges:", [(names[u], names[v], w) for u, v, w in chosen])
```

Sorting costs $O(m \log m) = O(m \log n)$, and the $m$ union-find operations cost
$O(m \, \alpha(n))$, so Kruskal runs in $O(m \log n)$, dominated by the sort. If the graph
is disconnected, Kruskal finds a **minimum spanning forest** (an MST of each component),
which the `None` above reports as "no spanning tree".

## Prim's algorithm

**Prim's algorithm** (Vojtěch Jarník in 1930, rediscovered by Robert Prim in 1957 and by
Dijkstra in 1959) grows a single tree from a start vertex. At each step it looks at the cut
between the tree and the rest of the graph, and adds the lightest crossing edge. By the cut
property every step is safe.

That should feel familiar: it is Dijkstra's algorithm with one change. Dijkstra keys each
vertex by `dist[u] + w`, the length of the whole path; Prim keys it by `w` alone, the cost
of the single edge that would attach it to the tree.

```python run
import heapq

def prim(graph, start):
    """graph: dict u -> list of (v, w), undirected. Returns (total, tree edges)."""
    in_tree = {start}
    total, tree = 0, []
    heap = [(w, start, v) for v, w in graph[start]]
    heapq.heapify(heap)
    while heap and len(in_tree) < len(graph):
        w, u, v = heapq.heappop(heap)
        if v in in_tree:
            continue                   # stale: both ends already in the tree
        in_tree.add(v)
        total += w
        tree.append((u, v, w))
        for x, wx in graph[v]:
            if x not in in_tree:
                heapq.heappush(heap, (wx, v, x))
    return total, tree

graph = {c: [] for c in "ABCDEF"}
for a, b, w in [("A", "B", 4), ("A", "C", 1), ("B", "C", 2), ("B", "D", 5), ("C", "D", 8),
                ("C", "E", 10), ("D", "E", 2), ("D", "F", 6), ("E", "F", 3)]:
    graph[a].append((b, w))
    graph[b].append((a, w))
total, tree = prim(graph, "A")
print("Prim from A:", total, tree)
```

Prim adds A-C (1), then B-C (2), then B-D (5), the only cheap way out of {A, B, C}, then
D-E (2) and E-F (3). The order differs from Kruskal's but the tree is the same, as it must
be here, because the two edges of weight 2 never compete. With a binary heap Prim runs in
$O(m \log n)$, like Dijkstra.

| | Kruskal | Prim |
|---|---|---|
| grows | a forest of pieces that merge | one tree from a start vertex |
| cut used | between the two pieces an edge joins | between the tree and the rest |
| data structure | sorting + union-find | priority queue |
| time | $O(m \log n)$ | $O(m \log n)$ with a heap; $O(n^2)$ with an array |
| best for | edge lists, sparse graphs, clustering | adjacency lists, dense graphs |

:::aside Going deeper: Borůvka and the linear-time question
**Borůvka's algorithm**, the oldest of the three, works in rounds: every component picks its
lightest outgoing edge at once, all are added, and the number of components at least halves.
It needs only $O(\log n)$ rounds, and each round is easy to run in parallel, which makes it
the basis of fast parallel and distributed MST algorithms. Whether an MST can be found in
deterministic linear time is a famous open question. Bernard Chazelle found an
$O(m \, \alpha(m, n))$ algorithm in 2000, Karger, Klein and Tarjan a randomised algorithm
with expected $O(m)$ time in 1995, and Pettie and Ramachandran an algorithm proved optimal
whose exact running time nobody knows.
:::

## What else MSTs and union-find are good for

**Clustering.** Kruskal merges the closest pieces first. Stop it when exactly $k$ pieces
remain and you have split the points into $k$ clusters so that the **spacing**, the
smallest distance between points in different clusters, is as large as possible. This is
**single-linkage clustering**, one of the oldest methods in data analysis.

:::example Splitting points into three clusters
**Problem.** Group these eight points into $k = 3$ clusters with the largest possible
spacing, and report the spacing.

**Plan.** Make a complete graph whose edge weights are distances, run Kruskal, and stop
when 3 components remain. The next edge Kruskal *would* take joins two clusters, and its
length is the spacing.

1. Build all $\binom{8}{2} = 28$ edges with Euclidean lengths and sort them.
2. Union the endpoints of each edge in order, counting components, until there are 3.
3. Continue past edges inside a cluster; the first edge between two clusters gives the
   spacing.

```python run
import math

class UnionFind:                       # as defined above, compressed
    def __init__(self, n):
        self.parent, self.size, self.components = list(range(n)), [1] * n, n
    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb], self.size[ra] = ra, self.size[ra] + self.size[rb]
        self.components -= 1
        return True

points = [(1, 1), (2, 1), (1, 2), (8, 8), (9, 8), (8, 9), (1, 9), (2, 9)]
k = 3
n = len(points)
edges = sorted((math.dist(points[a], points[b]), a, b)
               for a in range(n) for b in range(a + 1, n))
uf = UnionFind(n)
for d, a, b in edges:
    if uf.components == k:
        break
    uf.union(a, b)
spacing = min(d for d, a, b in edges if uf.find(a) != uf.find(b))

clusters = {}
for p in range(n):
    clusters.setdefault(uf.find(p), []).append(points[p])
for c in clusters.values():
    print("cluster:", c)
print("spacing:", round(spacing, 3))
```

**Check.** The three visible clumps come out as the clusters, and the spacing is 6, the
gap between $(2, 9)$ and $(8, 9)$: no two points in different clumps are closer. The proof that no other
3-clustering has a larger spacing uses the cut property's exchange idea: any different
clustering must split two points that Kruskal joined through edges no longer than this
spacing.
:::

**Maximum spanning trees** come from sorting heaviest first (or negating every weight).
They answer **bottleneck** questions: in a road network where each road has a height limit,
the route from $s$ to $t$ that allows the tallest lorry runs along the maximum spanning
tree, and dually the path in an MST between two vertices minimises the heaviest edge used.

**Union-find on its own** answers "are these connected?" while connections are added: pixels
joined into regions in an image, accounts merged when they share an email address, the
classic **percolation** experiment (open random sites in a grid until top connects to
bottom), and cycle detection in an undirected graph as edges arrive. It also builds random
mazes: knock down walls between grid cells in random order, but only when `union` says the
two cells were not yet connected, and you get a maze with exactly one route between any two
cells.

## Common mistakes

:::warning Mistakes to watch for
1. **Using MST algorithms on directed graphs.** The cut property needs undirected edges. The
   directed version (a minimum **arborescence**) needs a different algorithm, Chu-Liu and
   Edmonds'.
2. **Confusing MSTs with shortest-path trees.** The MST minimises the *total* weight of the
   tree; it does not give shortest routes from any vertex. A path in the MST can be much
   longer than the shortest path.
3. **Forgetting to check for disconnection.** If fewer than $n - 1$ edges are taken, there
   is no spanning tree. Count the edges, or check `components == 1`.
4. **Comparing items instead of roots.** "Same set?" means `find(a) == find(b)`, not
   `parent[a] == parent[b]`: two items can share a root without sharing a parent.
5. **Unbalanced unions.** Writing `parent[a] = b` on the items rather than their roots
   corrupts the structure; always union the *roots*, smaller under larger.
6. **Prim keyed by distance.** Pushing `dist + w` turns Prim into Dijkstra and returns a
   shortest-path tree, which is generally not an MST.
:::

:::quiz Quick check
- q: "A connected graph has 10 vertices and 30 edges. How many edges does a minimum spanning tree have?"
  options: ["9", "10", "20", "30"]
  answer: A
  solution: |
    1. Every spanning tree of a connected graph on $n$ vertices has exactly $n - 1$ edges.
    2. Here $n = 10$, so **9** edges.
    3. B would create a cycle; C and D count edges of the graph, not the tree.
    4. So the answer is **A**.
- q: "Which statements are true for a connected undirected graph? Select all that apply."
  type: multi
  options: ["The lightest edge crossing any cut belongs to some MST", "If all weights are distinct, the MST is unique", "The MST contains a shortest path between every pair of vertices", "An edge that is the unique heaviest edge on some cycle belongs to no MST"]
  answer: [A, B, D]
  solution: |
    1. A is the cut property.
    2. B is true: with distinct weights every cut has a unique lightest edge, so every greedy choice is forced and there is only one MST.
    3. C is false: a triangle with weights 1, 1, 1.5 has MST {1, 1}, but the shortest path between the endpoints of the 1.5 edge uses that edge (1.5 < 2).
    4. D is the cycle property.
    5. So the answer is **A, B and D**.
- q: "Union-find with union by size (no path compression) holds 1,000 items. At most how deep can any tree be?"
  options: ["About 10", "About 32", "About 500", "999"]
  answer: A
  solution: |
    1. Under union by size, an item gets one level deeper only when its tree merges into one at least as large, so its tree's size at least doubles.
    2. Sizes cannot exceed 1,000, so this happens at most $\log_2 1000 \approx 10$ times.
    3. B is $\sqrt{1000}$, which has nothing to do with it; C and D are possible only without balancing (D is the naive chain).
    4. So the answer is **A**.
- q: "Kruskal is processing edges in sorted order and reaches the edge $(u, v)$ with `find(u) == find(v)`. What does it do?"
  options: ["Takes it, and removes the heaviest edge on the cycle", "Skips it: it would close a cycle", "Takes it if it is lighter than the last edge taken", "Stops: the tree is complete"]
  answer: B
  solution: |
    1. Equal roots mean $u$ and $v$ are already connected by chosen edges.
    2. Adding $(u, v)$ would close a cycle, so Kruskal **skips** it.
    3. A cannot happen: edges come in sorted order, so this edge is at least as heavy as every chosen edge on that cycle. C is impossible for the same reason. D is wrong: the tree is complete only after $n - 1$ edges.
    4. So the answer is **B**.
:::

## Exercises

:::exercise [easy] Build union-find
Write a class `DSU` with `DSU(n)` creating items `0 .. n - 1`, a method `find(x)` that
returns the representative of `x`'s set, a method `union(a, b)` that merges two sets and
returns `True`, or returns `False` if they were already one set, and an attribute `count`,
the current number of sets. Use union by size and path compression.

```python starter
class DSU:
    def __init__(self, n):
        pass

    def find(self, x):
        pass

    def union(self, a, b):
        pass
```

```python tests
d = DSU(5)
assert d.count == 5
assert d.union(0, 1) is True
assert d.union(1, 0) is False, "already together"
assert d.union(3, 4) is True
assert d.find(0) == d.find(1) and d.find(3) == d.find(4)
assert d.find(0) != d.find(3)
assert d.count == 3
assert d.union(1, 4) is True and d.count == 2
assert len({d.find(x) for x in range(5)}) == 2
big = DSU(100000)
for i in range(1, 100000):
    big.union(i - 1, i)
assert big.count == 1 and big.find(0) == big.find(99999)
```

:::solution
```python
class DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n
        self.count = n

    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        self.count -= 1
        return True
```
`find` is iterative, so a long chain cannot overflow Python's recursion limit. The line
`self.parent[x], x = root, self.parent[x]` evaluates the right side first (the root and
`x`'s old parent), then points `x` at the root and moves on to the old parent. `count`
drops by one only on a real merge, which is why `union` must check the roots first.
:::
:::

:::exercise [easy] The edge that closes a loop
Edges `(u, v)` of an undirected graph on vertices `0 .. n - 1` arrive one at a time, in
list order. Write `first_cycle_edge(n, edges)` returning the first edge that connects two
already-connected vertices (and so closes a cycle), or `None` if no edge does.

```python starter
def first_cycle_edge(n, edges):
    pass
```

```python tests
assert first_cycle_edge(3, [(0, 1), (1, 2), (2, 0)]) == (2, 0)
assert first_cycle_edge(4, [(0, 1), (2, 3), (1, 2)]) is None, "a tree has no cycle"
assert first_cycle_edge(5, [(0, 1), (1, 2), (3, 4), (2, 4), (0, 3), (1, 4)]) == (0, 3)
assert first_cycle_edge(2, [(0, 1), (0, 1)]) == (0, 1), "a repeated edge is a 2-cycle"
assert first_cycle_edge(1, [(0, 0)]) == (0, 0), "a self-loop is a cycle"
```

:::solution
```python
def first_cycle_edge(n, edges):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]   # path halving, a cheap form of compression
            x = parent[x]
        return x
    for u, v in edges:
        ru, rv = find(u), find(v)
        if ru == rv:
            return (u, v)
        parent[ru] = rv
    return None
```
An edge closes a cycle exactly when its ends are already in the same set. In the third
test, after (0, 1), (1, 2), (3, 4) and (2, 4) everything is one set, so (0, 3) is the first
edge inside a set. **Path halving** (point each visited item at its grandparent) gives the
same amortised guarantee as full compression with one loop; even without union by size it
is fast enough here.
:::
:::

:::exercise [medium] Kruskal
Write `kruskal(n, edges)` for an undirected graph on `0 .. n - 1` with edges `(u, v, w)`.
Return a pair `(total, tree)` where `tree` is a list of the chosen edges, or `None` if the
graph is not connected.

```python starter
def kruskal(n, edges):
    pass
```

```python tests
def spans(n, tree):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for u, v, w in tree:
        parent[find(u)] = find(v)
    return len({find(x) for x in range(n)}) == 1

e = [(0, 1, 4), (0, 2, 1), (1, 2, 2), (1, 3, 5), (2, 3, 8), (2, 4, 10), (3, 4, 2), (3, 5, 6), (4, 5, 3)]
total, tree = kruskal(6, e)
assert total == 13 and len(tree) == 5 and spans(6, tree)
assert all(t in e for t in tree), "tree edges must come from the input"
assert kruskal(4, [(0, 1, 1), (2, 3, 1)]) is None, "two components"
assert kruskal(1, []) == (0, [])
total, tree = kruskal(3, [(0, 1, 5), (0, 1, 2), (1, 2, 1), (0, 2, 9)])
assert total == 3, "use the lighter of two parallel edges"
total, tree = kruskal(4, [(0, 1, -2), (1, 2, -1), (2, 3, 4), (0, 3, -5)])
assert total == -8, "negative weights are fine for MSTs"
```

:::hint
Sort the edges by weight, then use your union-find: `union` returning `True` means the edge
joined two pieces and belongs in the tree. Count the edges taken: a spanning tree needs
exactly $n - 1$.
:::

:::solution
```python
def kruskal(n, edges):
    parent = list(range(n))
    size = [1] * n
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    total, tree = 0, []
    for u, v, w in sorted(edges, key=lambda e: e[2]):
        ru, rv = find(u), find(v)
        if ru == rv:
            continue
        if size[ru] < size[rv]:
            ru, rv = rv, ru
        parent[rv] = ru
        size[ru] += size[rv]
        total += w
        tree.append((u, v, w))
    return (total, tree) if len(tree) == n - 1 else None
```
Sorting puts the lighter parallel edge first, so the heavier one is later skipped as a
cycle. Unlike Dijkstra, MST algorithms do not care about negative weights: the cut property
only compares weights, never adds them, so the last test works unchanged. For $n = 1$ the
empty tree has $n - 1 = 0$ edges and weight 0.
:::
:::

:::exercise [medium] Prim
Write `prim_weight(graph)` for a connected undirected graph given as a dict mapping each
vertex to a list of `(neighbour, weight)` pairs (each edge appears in both lists). Return
the weight of a minimum spanning tree, using Prim's algorithm from any start vertex.

```python starter
import heapq

def prim_weight(graph):
    pass
```

```python tests
def undirected(edges, vertices):
    g = {v: [] for v in vertices}
    for a, b, w in edges:
        g[a].append((b, w))
        g[b].append((a, w))
    return g

g = undirected([("A", "B", 4), ("A", "C", 1), ("B", "C", 2), ("B", "D", 5), ("C", "D", 8),
                ("C", "E", 10), ("D", "E", 2), ("D", "F", 6), ("E", "F", 3)], "ABCDEF")
assert prim_weight(g) == 13
assert prim_weight({"x": []}) == 0
sq = undirected([(0, 1, 1), (1, 2, 1), (2, 3, 1), (3, 0, 1), (0, 2, 1), (1, 3, 1)], range(4))
assert prim_weight(sq) == 3
star = undirected([(0, i, i) for i in range(1, 6)] + [(1, 2, 100)], range(6))
assert prim_weight(star) == 15
```

:::hint
Start from `next(iter(graph))`. Push `(weight, vertex)` for each edge leaving the tree;
when you pop a vertex already in the tree, skip it, just like a stale entry in Dijkstra.
The key is the edge weight alone, not a path length.
:::

:::solution
```python
import heapq

def prim_weight(graph):
    start = next(iter(graph))
    in_tree = {start}
    heap = [(w, v) for v, w in graph[start]]
    heapq.heapify(heap)
    total = 0
    while heap and len(in_tree) < len(graph):
        w, v = heapq.heappop(heap)
        if v in in_tree:
            continue
        in_tree.add(v)
        total += w
        for x, wx in graph[v]:
            if x not in in_tree:
                heapq.heappush(heap, (wx, x))
    return total
```
Each pop that is not stale adds the lightest edge crossing the cut between the tree and
the rest, so by the cut property it is safe. The loop also stops once every vertex is in
the tree, which skips the remaining stale entries. Using `dist[u] + w` as the key here
would compute a shortest-path tree instead, which in general is not an MST: try a triangle
with edges a-b 1.5, a-c 1 and c-b 1, starting at a. The shortest-path tree uses a-b and
a-c (weight 2.5); the MST uses a-c and c-b (weight 2).
:::
:::

:::exercise [hard] Best clustering spacing
Write `max_spacing(points, k)` where `points` is a list of distinct `(x, y)` pairs and
`1 <= k <= len(points)`. Split the points into exactly `k` non-empty clusters so that the
**spacing** (the smallest Euclidean distance between two points in different clusters) is
as large as possible, and return that spacing. For `k = 1` return `0.0`.

```python starter
import math

def max_spacing(points, k):
    pass
```

```python tests
pts = [(0, 0), (0, 1), (5, 0), (5, 1), (20, 0)]
assert abs(max_spacing(pts, 3) - 5.0) < 1e-9
assert abs(max_spacing(pts, 2) - 15.0) < 1e-9
assert abs(max_spacing(pts, 4) - 1.0) < 1e-9
assert abs(max_spacing(pts, 5) - 1.0) < 1e-9, "k = n: spacing is the closest pair"
assert max_spacing(pts, 1) == 0.0
three = [(1, 1), (2, 1), (1, 2), (8, 8), (9, 8), (8, 9), (1, 9), (2, 9)]
assert abs(max_spacing(three, 3) - 6.0) < 1e-9
```

:::hint
Run Kruskal on the complete graph of distances and stop once exactly `k` components
remain. The answer is the length of the next edge, in sorted order, whose ends are in
different components. Edges inside a cluster must be skipped when you look for it.
:::

:::solution
```python
import math

def max_spacing(points, k):
    n = len(points)
    if k == 1:
        return 0.0
    edges = sorted((math.dist(points[a], points[b]), a, b)
                   for a in range(n) for b in range(a + 1, n))
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    components = n
    for d, a, b in edges:
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        if components == k:
            return d                  # the first edge between two final clusters
        parent[ra] = rb
        components -= 1
```
Kruskal merges the closest pair of clusters each time, so with $k$ clusters left, every
edge it has *not* used across clusters is at least as long as the next one it would use,
and that edge's length $d^*$ is the spacing. Any other $k$-clustering $C$ must separate two
points $p, q$ that our clustering puts together. They are joined by a chain of Kruskal
edges each of length at most $d^*$, and somewhere along it the chain steps from one cluster
of $C$ to another, so $C$'s spacing is at most $d^*$. This is the cut property's exchange
argument again. Building all $\binom{n}{2}$ edges makes it $O(n^2 \log n)$, fine for a few
thousand points.
:::
:::

:::exercise [hard] Which edges can be in an MST?
Write `in_some_mst(n, edges)` for a connected undirected graph on `0 .. n - 1` with edges
`(u, v, w)`. Return a list of booleans, one per edge in input order: `True` if that edge
belongs to **at least one** minimum spanning tree.

```python starter
def in_some_mst(n, edges):
    pass
```

```python tests
e = [(0, 1, 1), (1, 2, 1), (0, 2, 1), (2, 3, 5), (0, 3, 5), (1, 3, 7)]
assert in_some_mst(4, e) == [True, True, True, True, True, False]
e2 = [(0, 1, 1), (1, 2, 2), (0, 2, 3)]
assert in_some_mst(3, e2) == [True, True, False], "the unique heaviest edge of a cycle"
e3 = [(0, 1, 2), (0, 1, 2), (1, 2, 1)]
assert in_some_mst(3, e3) == [True, True, True], "either parallel edge can be used"
e4 = [(0, 1, 3), (1, 2, 3), (2, 3, 3), (3, 0, 3), (0, 2, 1)]
assert in_some_mst(4, e4) == [True, True, True, True, True]
e5 = [(0, 1, 4), (0, 1, 1), (1, 2, 2)]
assert in_some_mst(3, e5) == [False, True, True]
```

:::hint
An edge $(u, v, w)$ is in some MST exactly when $u$ and $v$ are **not** already connected
by edges of weight strictly less than $w$. Sort the edges and process them in groups of
equal weight: first answer every edge in the group using the union-find built from lighter
edges, and only then union the whole group.
:::

:::solution
```python
def in_some_mst(n, edges):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    order = sorted(range(len(edges)), key=lambda i: edges[i][2])
    answer = [False] * len(edges)
    i = 0
    while i < len(order):
        j = i
        while j < len(order) and edges[order[j]][2] == edges[order[i]][2]:
            j += 1
        group = order[i:j]                 # all edges of this weight
        for idx in group:                  # answer using lighter edges only
            u, v, _ = edges[idx]
            answer[idx] = find(u) != find(v)
        for idx in group:                  # then add the group
            u, v, _ = edges[idx]
            parent[find(u)] = find(v)
        i = j
    return answer
```
If $u$ and $v$ are joined by strictly lighter edges, those edges and $(u, v)$ form a cycle on
which $(u, v)$ is the unique heaviest, so by the cycle property it is in no MST. If they
are not, put the edge first among the edges of weight $w$ and run Kruskal: everything
before it is lighter, so its ends are still in different pieces and Kruskal takes it. Both
directions together prove the rule. Answering the whole group *before* merging it is
essential: in `e3`, merging the first parallel edge before answering the second would
wrongly report the second as useless.
:::
:::

:::summary
- A **spanning tree** connects all $n$ vertices with $n - 1$ edges and no cycle; a **minimum spanning tree** has the least total weight. MSTs are for undirected graphs and allow negative weights.
- The **cut property**: the lightest edge across any cut (that the chosen edges do not cross) is safe to add. The **cycle property**: the unique heaviest edge of a cycle is in no MST. Distinct weights give a unique MST.
- **Union-find** keeps disjoint sets as trees in a `parent` array. With **union by size** and **path compression**, $m$ operations cost $O(m\,\alpha(n))$: effectively constant each. It merges but cannot split.
- **Kruskal** sorts the edges and takes each one that joins two different sets: $O(m \log n)$, dominated by sorting.
- **Prim** grows one tree, always adding the lightest edge leaving it, with a heap: $O(m \log n)$. It is Dijkstra with the key `w` instead of `dist + w`.
- Applications: **single-linkage clustering** (stop Kruskal at $k$ pieces), **bottleneck routes** via maximum spanning trees, and union-find for connectivity, percolation and maze generation.
:::
