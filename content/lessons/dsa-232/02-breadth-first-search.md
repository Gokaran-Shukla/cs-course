---
title: "Breadth-first search"
minutes: 65
objectives:
  - "Explain how breadth-first search explores a graph in layers using a FIFO queue"
  - "Implement BFS in $O(n + m)$ time and use it to find shortest paths in unweighted graphs"
  - "Reconstruct a shortest path from parent pointers"
  - "Apply BFS to connected components, grid mazes, bipartite testing and multi-source problems"
---

You are standing at one station of an underground railway and want to reach another with
as few stops as possible. Or you are a game character in a maze of corridors and want the
shortest way out. Or you are a social network wondering whether two people are "friends
of friends of friends". All three questions are the same: in a graph where every edge
counts as one step, what is the fewest number of steps from here to there? The answer is
one of the oldest and most useful algorithms in computer science, **breadth-first
search** (BFS). It explores a graph the way a ripple spreads across a pond: first
everything one step away, then everything two steps away, and so on. By the end of this
lesson you will be able to write it from memory and bend it to a dozen different problems.

## Exploring in layers

Start at a **source** vertex $s$. Call it **layer 0**. Its neighbours form **layer 1**:
everything one edge away. The neighbours of layer 1 that we have not already seen form
**layer 2**, and so on. Each vertex is placed in the first layer that reaches it, and
its layer number is exactly its **distance** from $s$: the fewest edges on any path from
$s$ to it.

```text
          s               layer 0
        /   \
       a     b            layer 1
      / \     \
     c   d     e          layer 2
              /
             f            layer 3
```

To visit vertices in layer order you need a **queue**, the first-in, first-out (**FIFO**)
structure you met in the data-structures module: you add at the back and remove from the
front. Vertices of layer $k$ go into the queue before any vertex of layer $k+1$, so they
come out first. Python's `collections.deque` gives $O(1)$ `append` and `popleft`. (Do not
use `list.pop(0)`: it shifts every remaining element and costs $O(n)$.)

The second ingredient is a record of which vertices have been **discovered**, so that no
vertex goes into the queue twice. Here is BFS in full:

```python run
from collections import deque

graph = {
    "s": ["a", "b"], "a": ["s", "c", "d"], "b": ["s", "e"],
    "c": ["a"], "d": ["a", "e"], "e": ["b", "d", "f"], "f": ["e"],
}

def bfs(graph, source):
    dist = {source: 0}                 # discovered vertices and their distances
    queue = deque([source])
    order = []
    while queue:
        u = queue.popleft()            # the oldest discovered vertex
        order.append(u)
        for v in graph[u]:
            if v not in dist:          # first time we see v
                dist[v] = dist[u] + 1
                queue.append(v)
    return order, dist

order, dist = bfs(graph, "s")
print("visit order:", order)
print("distances:  ", dist)
```

Trace it once by hand. The queue starts as `[s]`. Taking `s` out discovers `a` and `b` at
distance 1. Taking `a` out discovers `c` and `d` at distance 2 (`s` is already known).
Taking `b` out discovers `e` at distance 2. Taking `c`, then `d`, discovers nothing new
(`e` was found by `b` first). Taking `e` out discovers `f` at distance 3.

:::important Mark a vertex when you discover it, not when you remove it
The line `dist[v] = ...` runs the moment `v` is first seen, before it goes into the queue.
If you only marked vertices when you took them *out* of the queue, a vertex with many
neighbours already in the queue would be added many times. The answer would still be
right, but the queue could grow to $O(m)$ entries and the run would do wasted work.
:::

## Why BFS finds shortest paths

It is worth convincing yourself that the layer numbers really are distances, because the
same style of argument proves Dijkstra's algorithm correct in lesson 4.

:::theorem BFS computes distances
When BFS from $s$ finishes on an unweighted graph, `dist[v]` equals the length of a
shortest path from $s$ to $v$, for every vertex $v$ reachable from $s$.
:::

:::proof
Two facts about the queue hold throughout the run. **(i)** The queue's distances never
decrease from front to back, and the last differs from the first by at most 1: it looks
like $k, k, \dots, k, k+1, \dots, k+1$. This is true at the start (just $s$ at 0), and
taking out a vertex at distance $k$ only appends vertices at $k + 1$, so it stays true.
**(ii)** Hence vertices leave the queue in non-decreasing order of `dist`.

Now suppose some vertex got a label larger than its true distance, and let $v$ be one with
the smallest true distance $\delta(v) = d$ among those. Take a shortest path to $v$, and
let $u$ be the vertex before $v$ on it. Then $\delta(u) = d - 1$, and since $u$ is closer,
its label is right: `dist[u]` $= d - 1$. Every label is the length of some real path, so
`dist[v]` $\ge d$, and by assumption `dist[v]` $> d$. When $u$ left the queue, $v$ was either
undiscovered, so it got `dist[u] + 1` $= d$, a contradiction; or $v$ had already been
discovered from a vertex that left the queue before $u$, whose label is at most $d - 1$ by
fact (ii), so `dist[v]` $\le d$, again a contradiction. So no such $v$ exists.
:::

**Running time.** Each vertex enters and leaves the queue at most once: $O(n)$ queue
operations. Each vertex's neighbour list is scanned once, when it leaves the queue, so the
inner loop runs $\sum_v \deg(v) = 2m$ times in an undirected graph ($m$ in a directed one).
Each step is $O(1)$ with a dictionary or a list of flags. Total: $O(n + m)$, linear in the
size of the graph. You cannot do better, because any algorithm must at least read the
graph.

BFS works unchanged on directed graphs: follow out-arcs only, and `dist[v]` is the
shortest directed path. Vertices that never get a distance are **unreachable** from $s$.

## From distances to paths: parent pointers

A distance tells you *how far*, not *which way*. To recover the route, remember for every
vertex $v$ the vertex $u$ that discovered it: its **parent** (or **predecessor**). The
parent edges form a tree rooted at $s$, the **BFS tree**, and the tree path from $s$ to
any $v$ is a shortest path. To read it off, walk backwards from $v$ along parents until you
reach $s$, then reverse.

```python run
from collections import deque

def bfs_parents(graph, source):
    parent = {source: None}            # doubles as the "discovered" set
    queue = deque([source])
    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if v not in parent:
                parent[v] = u
                queue.append(v)
    return parent

def path_to(parent, target):
    if target not in parent:
        return None                    # unreachable
    path = []
    while target is not None:
        path.append(target)
        target = parent[target]
    return path[::-1]                  # we walked backwards

graph = {
    "s": ["a", "b"], "a": ["s", "c", "d"], "b": ["s", "e"],
    "c": ["a"], "d": ["a", "e"], "e": ["b", "d", "f"], "f": ["e"],
}
parent = bfs_parents(graph, "s")
print("parents:", parent)
print("s to f:", path_to(parent, "f"))
print("s to c:", path_to(parent, "c"))
```

A graph can have several shortest paths between two vertices. In the graph above, `s-a-c`
is the only shortest route to `c`, but if we added an edge `b-d`, then `d` could be reached by
`s-a-d` or `s-b-d`, both of 2 edges. BFS returns *one* of the shortest paths; which one
depends on the order of the neighbour lists.

:::example The word ladder
**Problem.** Lewis Carroll's puzzle: turn `COLD` into `WARM` by changing one letter at a
time, where every step must be a real word. Find the shortest ladder using this word list:
`COLD CORD CARD WARD WARM WORM WORD CORM COLT`.

**Plan.** Make a graph whose vertices are the words, with an edge between two words that
differ in exactly one position. Every edge is one move, so the shortest ladder is a BFS
shortest path.

**Solution.**

1. Build the graph by comparing every pair of words (fine for a short list).
2. BFS from `COLD`, keeping parents.
3. Follow parents back from `WARM`.

```python run
from collections import deque

words = "COLD CORD CARD WARD WARM WORM WORD CORM COLT".split()

def one_apart(a, b):
    return sum(x != y for x, y in zip(a, b)) == 1

graph = {w: [x for x in words if one_apart(w, x)] for w in words}

parent = {"COLD": None}
queue = deque(["COLD"])
while queue:
    u = queue.popleft()
    for v in graph[u]:
        if v not in parent:
            parent[v] = u
            queue.append(v)

path, w = [], "WARM"
while w is not None:
    path.append(w)
    w = parent[w]
print(" -> ".join(reversed(path)), f"({len(path) - 1} steps)")
```

**Check.** `COLD` and `WARM` differ in all four letters, and each step changes only one,
so at least 4 steps are needed. BFS found a 4-step ladder, which is therefore optimal. For
a real dictionary of tens of thousands of words, comparing every pair is too slow; the
trick is to index words by patterns like `C_LD`, so neighbours are found by lookup.
:::

## Connected components

Run BFS from $s$ and you discover exactly the vertices reachable from $s$: its
**connected component** in an undirected graph. To find *all* components, loop over every
vertex, and whenever you meet one not yet discovered, start a fresh BFS from it and give
everything it finds a new component number.

```python run
from collections import deque

def components(graph):
    comp = {}
    count = 0
    for start in graph:
        if start in comp:
            continue
        comp[start] = count
        queue = deque([start])
        while queue:
            u = queue.popleft()
            for v in graph[u]:
                if v not in comp:
                    comp[v] = count
                    queue.append(v)
        count += 1
    return count, comp

graph = {1: [2], 2: [1, 3], 3: [2], 4: [5], 5: [4], 6: []}
count, comp = components(graph)
print("number of components:", count)
print("component of each vertex:", comp)

import networkx as nx
G = nx.Graph(graph)
print("networkx agrees:", nx.number_connected_components(G) == count)
```

Every vertex and every edge is handled once over *all* the searches together, so finding
all components is still $O(n + m)$.

## Grids, bipartite graphs and many sources

Many BFS problems hide their graph. A **grid** maze is a graph whose vertices are the open
cells and whose edges join cells that share a side. You never build an adjacency list: the
neighbours of `(r, c)` are computed on the fly as the four cells around it.

:::example Escape the maze
**Problem.** Find the fewest moves from `S` to `E` in this maze, moving up, down, left or
right through open cells (`.`), never through walls (`#`).

**Plan.** BFS over cells, computing neighbours on the fly and skipping walls and cells off
the edge of the grid. Store distances in a dictionary keyed by `(row, col)`.

**Solution.**

```python run
from collections import deque

maze = [
    "S.#.....",
    ".##.###.",
    "....#...",
    ".##...#E",
]
R, C = len(maze), len(maze[0])
start = next((r, c) for r in range(R) for c in range(C) if maze[r][c] == "S")
end = next((r, c) for r in range(R) for c in range(C) if maze[r][c] == "E")

dist = {start: 0}
queue = deque([start])
while queue:
    r, c = queue.popleft()
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < R and 0 <= nc < C and maze[nr][nc] != "#" and (nr, nc) not in dist:
            dist[(nr, nc)] = dist[(r, c)] + 1
            queue.append((nr, nc))

print("fewest moves:", dist.get(end))
```

1. Find `S` and `E` by scanning the grid.
2. BFS from `S`; the four direction pairs generate neighbours.
3. The bounds test comes first, so `maze[nr][nc]` is never read off the grid.

**Check.** BFS reports 12 moves. Tracing the parents gives the route: down the left
column to row 2, right along row 2 to column 3, down to row 3, right to column 5, up to
row 2 (the wall at row 3, column 6 forces this detour), right to column 7 and down to `E`.
The Manhattan distance from `(0,0)` to `(3,7)` is 10, a lower bound for any route; the
walls cost two extra moves (the step up and the step back down). If `E` were walled off,
`dist.get(end)` would return `None`.
:::

**Bipartite testing.** A graph is **bipartite** if its vertices can be coloured with two
colours so that every edge joins different colours: for example, people and the films
they rated, or jobs and machines. BFS tests this: colour each vertex by the parity of its
layer. If an edge ever joins two vertices of the same colour, the graph contains an odd
cycle and is not bipartite. (A graph is bipartite exactly when it has no cycle of odd
length.)

**Multi-source BFS.** To find, for every cell of a city grid, the distance to the
*nearest* hospital, you do not need one BFS per hospital. Put *all* the hospitals in the
queue at distance 0 to begin with, and run BFS once. It is as if one invisible super-source
were joined to every hospital by an edge of length zero. The cost is a single
$O(n + m)$ search.

```python run
from collections import deque

grid = [
    "H....",
    ".....",
    "..#..",
    "....H",
]
R, C = len(grid), len(grid[0])
sources = [(r, c) for r in range(R) for c in range(C) if grid[r][c] == "H"]
dist = {s: 0 for s in sources}
queue = deque(sources)
while queue:
    r, c = queue.popleft()
    for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
        if 0 <= nr < R and 0 <= nc < C and grid[nr][nc] != "#" and (nr, nc) not in dist:
            dist[(nr, nc)] = dist[(r, c)] + 1
            queue.append((nr, nc))

for r in range(R):
    print(" ".join("#" if grid[r][c] == "#" else str(dist[(r, c)]) for c in range(C)))
```

:::aside BFS on the web and beyond
Web crawlers explore outwards from seed pages much like BFS, and "degrees of separation"
studies run BFS on social graphs. On huge graphs, the frontier (the current layer) can be
processed in parallel: the Graph500 benchmark, used to rank supercomputers on data-heavy
work, is built around BFS on enormous synthetic graphs. A refinement called
**direction-optimising BFS** (Scott Beamer and colleagues, 2012) switches, when the frontier
is large, from "each frontier vertex checks its neighbours" to "each undiscovered vertex
checks whether any neighbour is in the frontier", and it is several times faster on
social-network-like graphs.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Using a stack or `list.pop()`.** Taking from the back of the list turns BFS into a
   depth-first order, and distances come out wrong. Use `deque.popleft()`.
2. **`list.pop(0)` for the queue.** It works but costs $O(n)$ per pop, making BFS
   $O(n^2)$ on long queues.
3. **Marking too late.** Marking `v` visited when it is popped, not when it is pushed, lets
   duplicates into the queue.
4. **Forgetting unreachable vertices.** `dist[target]` raises `KeyError` if `target` was
   never reached. Use `dist.get(target)` and handle `None`.
5. **Grid bounds after the lookup.** Test `0 <= nr < R` *before* reading `grid[nr][nc]`;
   in Python, `grid[-1]` silently wraps round to the last row.
6. **Using BFS on weighted graphs.** BFS minimises the number of edges, not the total
   weight. A route of 2 long roads beats a route of 5 short ones by BFS's count. For
   weights you need Dijkstra (lesson 4).
:::

:::quiz Quick check
- q: "Which data structure makes BFS visit vertices in order of their distance from the source?"
  options: ["A stack (last in, first out)", "A queue (first in, first out)", "A priority queue keyed by vertex name", "A set"]
  answer: B
  solution: |
    1. BFS needs every vertex of layer $k$ to be processed before any vertex of layer $k+1$.
    2. Vertices are discovered layer by layer, so first-in, first-out preserves that order.
    3. A stack (A) gives depth-first order; a priority queue by name (C) gives alphabetical order; a set (D) has no order.
    4. So the answer is **B**.
- q: "BFS runs on a connected undirected graph with $n = 1000$ vertices and $m = 5000$ edges. About how many times is the body of the inner neighbour loop executed?"
  options: ["1,000", "5,000", "10,000", "1,000,000"]
  answer: C
  solution: |
    1. Each vertex is taken from the queue once, and then its whole neighbour list is scanned.
    2. The neighbour lists have total length $\sum_v \deg(v) = 2m = 10{,}000$.
    3. So the inner loop runs **10,000** times (C). 5,000 forgets that each undirected edge appears in two lists; 1,000,000 would be $n^2$.
- q: "Which problems can plain BFS solve correctly? Select all that apply."
  type: multi
  options: ["Fewest edges from $s$ to every vertex in an unweighted graph", "Shortest total length in a road network with different road lengths", "Counting the connected components of an undirected graph", "Testing whether a graph is bipartite"]
  answer: [A, C, D]
  solution: |
    1. A: this is exactly what BFS computes.
    2. B: BFS ignores weights, so it minimises the number of roads, not the total length. Wrong; use Dijkstra.
    3. C: restart BFS from each undiscovered vertex and count the restarts. Right.
    4. D: two-colour by layer parity and look for an edge inside one colour. Right.
    5. So the answer is **A, C and D**.
- q: "In a BFS from $s$, vertex $v$ is at distance 4. Which distances are possible for a neighbour $w$ of $v$ (undirected graph)?"
  options: ["Only 5", "3, 4 or 5", "Any value from 0 to 5", "3 or 5 only"]
  answer: B
  solution: |
    1. Since $v$ and $w$ are adjacent, a path to one extends to the other with one more edge.
    2. So $\delta(w) \le \delta(v) + 1 = 5$ and $\delta(v) \le \delta(w) + 1$, giving $\delta(w) \ge 3$.
    3. Both endpoints can also lie in the same layer (an edge inside layer 4).
    4. So $\delta(w) \in \{3, 4, 5\}$: **B**. D forgets the same-layer case.
:::

## Exercises

:::exercise [easy] Visit order
Write `bfs_order(graph, s)` returning the list of vertices in the order BFS removes them
from the queue, scanning each neighbour list in the order given.

```python starter
from collections import deque

def bfs_order(graph, s):
    # your code here
    pass
```

```python tests
g = {1: [2, 3], 2: [4], 3: [4, 5], 4: [6], 5: [6], 6: []}
assert bfs_order(g, 1) == [1, 2, 3, 4, 5, 6], bfs_order(g, 1)
assert bfs_order(g, 3) == [3, 4, 5, 6]
assert bfs_order({"x": []}, "x") == ["x"]
u = {"a": ["b", "c"], "b": ["a", "d"], "c": ["a", "d"], "d": ["b", "c"]}
assert bfs_order(u, "d") == ["d", "b", "c", "a"]
```

:::solution
```python
from collections import deque

def bfs_order(graph, s):
    seen = {s}
    queue = deque([s])
    order = []
    while queue:
        u = queue.popleft()
        order.append(u)
        for v in graph[u]:
            if v not in seen:
                seen.add(v)
                queue.append(v)
    return order
```
The `seen` set is updated when a vertex is *discovered*, so each vertex enters the queue
at most once. Vertex 4 is discovered from 2 before 3 is processed, so it is not added a
second time from 3.
:::
:::

:::exercise [easy] Distances with unreachable vertices
Write `distances(graph, s)` returning a dictionary that maps **every** vertex of `graph` to
its BFS distance from `s`, or to `-1` if it cannot be reached.

```python starter
from collections import deque

def distances(graph, s):
    # your code here
    pass
```

```python tests
g = {"a": ["b"], "b": ["c"], "c": [], "d": ["a"]}
assert distances(g, "a") == {"a": 0, "b": 1, "c": 2, "d": -1}
assert distances(g, "d") == {"a": 1, "b": 2, "c": 3, "d": 0}
assert distances({0: []}, 0) == {0: 0}
```

:::solution
```python
from collections import deque

def distances(graph, s):
    dist = {v: -1 for v in graph}
    dist[s] = 0
    queue = deque([s])
    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if dist[v] == -1:
                dist[v] = dist[u] + 1
                queue.append(v)
    return dist
```
Using `-1` as "not yet discovered" lets the same dictionary serve as the visited record and
the answer. The graph is directed, so `d` cannot be reached from `a` even though `a` can be
reached from `d`.
:::
:::

:::exercise [medium] Shortest path
Write `shortest_path(graph, s, t)` that returns a shortest path from `s` to `t` as a list
of vertices (starting with `s`, ending with `t`), or `None` if there is none. Stop the
search as soon as `t` is discovered.

```python starter
from collections import deque

def shortest_path(graph, s, t):
    # your code here
    pass
```

```python tests
import networkx as nx
g = {1: [2, 3], 2: [1, 4], 3: [1, 4], 4: [2, 3, 5], 5: [4], 6: []}
p = shortest_path(g, 1, 5)
assert p is not None and p[0] == 1 and p[-1] == 5 and len(p) == 4, p
assert all(b in g[a] for a, b in zip(p, p[1:])), "consecutive vertices must be adjacent"
assert shortest_path(g, 1, 1) == [1]
assert shortest_path(g, 1, 6) is None
G = nx.gnm_random_graph(60, 120, seed=5)
adj = {v: list(G.neighbors(v)) for v in G}
for t in range(60):
    p = shortest_path(adj, 0, t)
    if nx.has_path(G, 0, t):
        assert len(p) - 1 == nx.shortest_path_length(G, 0, t), t
    else:
        assert p is None
```

:::hint
Keep a `parent` dictionary as in the lesson. When you set `parent[v]` and `v == t`, you can
rebuild the path immediately. Remember the case `s == t`.
:::

:::solution
```python
from collections import deque

def shortest_path(graph, s, t):
    parent = {s: None}
    queue = deque([s])
    found = (s == t)
    while queue and not found:
        u = queue.popleft()
        for v in graph[u]:
            if v not in parent:
                parent[v] = u
                if v == t:
                    found = True
                    break
                queue.append(v)
    if t not in parent:
        return None
    path = []
    while t is not None:
        path.append(t)
        t = parent[t]
    return path[::-1]
```
Stopping at discovery is safe: the moment `t` gets a parent, its distance is final (the
proof above shows labels are set once and correctly). The test compares path lengths with
`networkx.shortest_path_length` on a random graph rather than exact paths, because ties
can be broken differently.
:::
:::

:::exercise [medium] Count the islands
A map is a list of strings with `#` for land and `.` for water. An **island** is a group of
land cells joined up, down, left or right. Write `islands(grid)` that returns the number of
islands.

```python starter
from collections import deque

def islands(grid):
    # your code here
    pass
```

```python tests
assert islands(["##..", "#...", "..##", "...#"]) == 2
assert islands(["#.#", ".#.", "#.#"]) == 5, "diagonals do not connect"
assert islands(["...", "..."]) == 0
assert islands(["#"]) == 1
assert islands([]) == 0
```

:::hint
This is "count connected components" on the graph of land cells. Loop over every cell; when
you find land you have not seen, count one more island and run a BFS from it to mark its
whole island as seen.
:::

:::solution
```python
from collections import deque

def islands(grid):
    R = len(grid)
    C = len(grid[0]) if R else 0
    seen = set()
    count = 0
    for r in range(R):
        for c in range(C):
            if grid[r][c] == "#" and (r, c) not in seen:
                count += 1
                seen.add((r, c))
                queue = deque([(r, c)])
                while queue:
                    y, x = queue.popleft()
                    for ny, nx_ in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= ny < R and 0 <= nx_ < C and grid[ny][nx_] == "#" \
                                and (ny, nx_) not in seen:
                            seen.add((ny, nx_))
                            queue.append((ny, nx_))
    return count
```
Each BFS marks one whole island, so the number of BFS starts is the number of islands.
Every cell is examined a constant number of times, so the run is $O(RC)$. The guard
`C = ... if R else 0` handles the empty map.
:::
:::

:::exercise [hard] Two-colouring
Write `two_colour(graph)` for an undirected graph (possibly disconnected). If the graph is
bipartite, return a dictionary mapping each vertex to 0 or 1 so that every edge joins
different colours; otherwise return `None`.

```python starter
from collections import deque

def two_colour(graph):
    # your code here
    pass
```

```python tests
import networkx as nx
def ok(graph, col):
    return col is not None and set(col) == set(graph) and \
        all(col[u] != col[v] for u in graph for v in graph[u])
square = {1: [2, 4], 2: [1, 3], 3: [2, 4], 4: [3, 1]}
assert ok(square, two_colour(square))
triangle = {1: [2, 3], 2: [1, 3], 3: [1, 2]}
assert two_colour(triangle) is None
two_parts = {1: [2], 2: [1], 3: [4, 5], 4: [3, 5], 5: [3, 4]}
assert two_colour(two_parts) is None, "the second component is a triangle"
lonely = {1: [], 2: [3], 3: [2]}
assert ok(lonely, two_colour(lonely))
for seed in range(20):
    G = nx.gnm_random_graph(12, 12, seed=seed)
    adj = {v: list(G.neighbors(v)) for v in G}
    col = two_colour(adj)
    assert (col is not None) == nx.is_bipartite(G), seed
    if col is not None:
        assert ok(adj, col)
```

:::hint
Run BFS from every uncoloured vertex (the graph may have several components). Give the start
colour 0 and each newly discovered neighbour the opposite colour of its parent,
`1 - col[u]`. When you meet an already-coloured neighbour, check that its colour differs.
:::

:::solution
```python
from collections import deque

def two_colour(graph):
    col = {}
    for start in graph:
        if start in col:
            continue
        col[start] = 0
        queue = deque([start])
        while queue:
            u = queue.popleft()
            for v in graph[u]:
                if v not in col:
                    col[v] = 1 - col[u]
                    queue.append(v)
                elif col[v] == col[u]:
                    return None          # an edge inside one colour: odd cycle
    return col
```
Colour equals layer parity within each component. A tree edge always joins layers $k$ and
$k+1$, so it is fine. A non-tree edge joins layers that differ by at most 1; if both ends are
in the same layer, the two tree paths back to their common ancestor plus this edge make a
cycle of odd length, so no two-colouring exists. Checking that colours differ on *every*
edge is exactly this test. The outer loop handles disconnected graphs; forgetting it is the
classic bug the `two_parts` test catches.
:::
:::

:::exercise [hard] Rotting oranges
A crate is a grid of cells: `2` is a rotten orange, `1` a fresh orange, `0` empty. Every
minute, each rotten orange rots the fresh oranges directly up, down, left and right of it.
Write `minutes_to_rot(grid)` (a list of lists of ints) returning the number of minutes until
no fresh orange is left, `0` if there are none to begin with, or `-1` if some can never rot.

```python starter
from collections import deque

def minutes_to_rot(grid):
    # your code here
    pass
```

```python tests
assert minutes_to_rot([[2, 1, 1], [1, 1, 0], [0, 1, 1]]) == 4
assert minutes_to_rot([[2, 1, 1], [0, 1, 1], [1, 0, 1]]) == -1, "bottom-left is cut off"
assert minutes_to_rot([[0, 2]]) == 0
assert minutes_to_rot([[1]]) == -1
assert minutes_to_rot([[2, 1, 1, 1, 2]]) == 2, "rot spreads from both ends at once"
```

:::hint
This is multi-source BFS. Put every rotten orange in the queue at time 0, then spread to
fresh neighbours with time + 1. Afterwards, if a fresh orange was never reached, return
`-1`; otherwise return the largest time reached (or 0).
:::

:::solution
```python
from collections import deque

def minutes_to_rot(grid):
    R, C = len(grid), len(grid[0])
    time = {}
    queue = deque()
    fresh = 0
    for r in range(R):
        for c in range(C):
            if grid[r][c] == 2:
                time[(r, c)] = 0
                queue.append((r, c))
            elif grid[r][c] == 1:
                fresh += 1
    latest = 0
    while queue:
        r, c = queue.popleft()
        for nr, nc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= nr < R and 0 <= nc < C and grid[nr][nc] == 1 and (nr, nc) not in time:
                time[(nr, nc)] = time[(r, c)] + 1
                latest = time[(nr, nc)]
                fresh -= 1
                queue.append((nr, nc))
    return latest if fresh == 0 else -1
```
Starting every rotten orange at time 0 together makes the BFS layers equal to minutes, which
is the "super-source" idea. Running a separate BFS from each rotten orange and taking
minima would give the same answer much more slowly. Because BFS discovers vertices in
non-decreasing time, the last time assigned is the largest. Counting fresh oranges down
tells us whether any were never reached.
:::
:::

:::summary
- **BFS** explores a graph in layers from a source, using a **FIFO queue** (`collections.deque`) and a record of discovered vertices.
- Mark a vertex when it is **discovered** (pushed), so each vertex enters the queue once. Running time is $O(n + m)$.
- On **unweighted** graphs, the layer number is the shortest-path **distance**; **parent pointers** form a BFS tree, and walking parents backwards gives a shortest path.
- Restarting BFS from every undiscovered vertex finds **connected components**; colouring by layer parity tests **bipartiteness**.
- Grids are graphs with neighbours computed on the fly; **multi-source BFS** starts with many sources in the queue at distance 0.
- BFS minimises the *number* of edges, not total weight: weighted graphs need Dijkstra.
:::
