---
title: "Depth-first search and topological sort"
minutes: 70
objectives:
  - "Implement depth-first search recursively and with an explicit stack, in $O(n + m)$ time"
  - "Use discovery and finish times and the white/grey/black colouring to classify edges and detect cycles"
  - "Produce a topological order of a DAG by reversed finish times and by Kahn's algorithm"
  - "Use topological order to solve problems on DAGs, such as longest paths and counting paths"
---

A university lists its courses with their prerequisites: Algorithms needs Data Structures,
Data Structures needs Programming 1, Compilers needs Algorithms and Theory of Computation,
and so on. In what order can a student take them? The same question is asked every time
you type `make`, `pip install` or open a spreadsheet: build tools, package managers and
spreadsheet engines all have to put tasks in an order that respects "this must come before
that", and must notice when the requirements go round in a circle and no order exists.
The tool for the job is the second great way to explore a graph, **depth-first search**
(DFS). Where BFS spreads out in layers, DFS dives as deep as it can along one path, and only
backs up when it is stuck, like a person exploring a maze with one hand on the wall. That
diving produces a wealth of structure, and the first prize is the **topological sort**.

## Diving deep: DFS

DFS from a vertex $u$ is easiest to state recursively: *mark $u$ as visited; then, for each
neighbour $v$ of $u$ that is not yet visited, run DFS from $v$.*

```python run
graph = {
    "a": ["b", "c"], "b": ["d"], "c": ["d", "e"],
    "d": ["f"], "e": ["f"], "f": [],
}

def dfs(graph, u, visited, order):
    visited.add(u)
    order.append(u)                    # record the vertex when we arrive
    for v in graph[u]:
        if v not in visited:
            dfs(graph, v, visited, order)

order = []
dfs(graph, "a", set(), order)
print("DFS order from a:", order)
```

From `a` it goes to `b`, then `d`, then `f`. `f` has no unvisited neighbours, so the call
returns to `d`, which is also finished, back to `b`, back to `a`, which then tries its next
neighbour `c`, and from `c` reaches `e` (because `d` is already visited). Compare BFS from
`a`, which would give `a b c d e f`.

Every vertex is visited once and every edge is looked at once from its tail, so DFS also
runs in $O(n + m)$ time. Like BFS, a DFS from $s$ reaches exactly the vertices reachable
from $s$, so either search can find connected components. DFS does **not** find shortest
paths: the path it follows to a vertex can be long.

### Without recursion

Python limits recursion depth (about 1000 calls by default), and a DFS on a long path of
100,000 vertices would crash with `RecursionError`. An **explicit stack** fixes this. The
cleanest version pushes an *iterator* over each vertex's neighbours, so the loop resumes
exactly where the recursive call would have:

```python run
def dfs_iterative(graph, s):
    visited = {s}
    order = [s]
    stack = [(s, iter(graph[s]))]
    while stack:
        u, it = stack[-1]
        for v in it:                   # resume u's neighbour loop
            if v not in visited:
                visited.add(v)
                order.append(v)
                stack.append((v, iter(graph[v])))
                break                  # dive into v first
        else:
            stack.pop()                # u has no more neighbours: u is finished
    return order

graph = {"a": ["b", "c"], "b": ["d"], "c": ["d", "e"], "d": ["f"], "e": ["f"], "f": []}
print(dfs_iterative(graph, "a"))

# A path of 100,000 vertices: recursion would overflow, the stack version does not.
long_path = {i: [i + 1] for i in range(99_999)}
long_path[99_999] = []
print("visited", len(dfs_iterative(long_path, 0)), "vertices without recursion")
```

The `for ... else` clause runs only when the loop ends without `break`, which is exactly the
moment the vertex has no unvisited neighbours left. That moment, when a vertex is
**finished**, is the key to everything that follows.

## Discovery times, finish times and colours

Give DFS a clock that ticks at two moments: when a vertex is first reached (its
**discovery time**, $d[v]$), and when all its descendants are done and the call returns (its
**finish time**, $f[v]$). It also helps to colour each vertex:

| Colour | Meaning |
|---|---|
| **white** | not yet discovered |
| **grey** | discovered, call still running (it is on the current path, the "stack") |
| **black** | finished |

Here is a full DFS over a directed graph that restarts from every white vertex, so it covers
the whole graph, and records times:

```python run
WHITE, GREY, BLACK = 0, 1, 2

def dfs_times(graph):
    colour = {v: WHITE for v in graph}
    d, f = {}, {}
    clock = 0
    def visit(u):
        nonlocal clock
        colour[u] = GREY
        clock += 1; d[u] = clock
        for v in graph[u]:
            if colour[v] == WHITE:
                visit(v)
        colour[u] = BLACK
        clock += 1; f[u] = clock
    for v in graph:
        if colour[v] == WHITE:
            visit(v)
    return d, f

graph = {"a": ["b", "c"], "b": ["d"], "c": ["d", "e"], "d": ["f"], "e": ["f"], "f": [],
         "g": ["e"]}
d, f = dfs_times(graph)
for v in graph:
    print(f"{v}: discovered {d[v]:2d}, finished {f[v]:2d}")
```

The intervals $[d[v], f[v]]$ nest like brackets. If $v$ is discovered while $u$ is grey, then
$v$ finishes before $u$ does: $d[u] < d[v] < f[v] < f[u]$. This is the **parenthesis
theorem**, and it lets us sort every edge $u \to v$ into one of four kinds by the colour of
$v$ at the moment the edge is examined:

| Colour of $v$ when $u \to v$ is examined | Edge kind | Meaning |
|---|---|---|
| white | **tree edge** | DFS goes on to discover $v$ |
| grey | **back edge** | $v$ is an ancestor of $u$ on the current path |
| black, and $d[u] < d[v]$ | **forward edge** | $v$ is an already-finished descendant of $u$ |
| black, and $d[u] > d[v]$ | **cross edge** | $v$ is in a part of the search that is already finished |

:::theorem The cycle test
A directed graph has a cycle if and only if a DFS finds a **back edge**.
:::

:::proof
If DFS finds a back edge $u \to v$, then $v$ is grey, so $v$ is on the current path and there
is a path of tree edges $v \leadsto u$; with the edge $u \to v$ that makes a cycle.
Conversely, suppose there is a cycle, and let $v$ be the first of its vertices that DFS
discovers. At that moment every other vertex of the cycle is white and reachable from $v$
along the cycle, so (the "white-path" property) all of them are discovered and finished
while $v$ is still grey. In particular the vertex $u$ just before $v$ on the cycle is
examined while $v$ is grey, so the edge $u \to v$ is a back edge.
:::

Note the grey colour matters. Seeing a *black* vertex is harmless (a forward or cross edge);
only a grey one means a cycle. A version with only "visited/not visited" cannot tell the
difference and reports cycles that are not there.

:::example Spotting a circular dependency
**Problem.** A spreadsheet has these cell formulas: `A1 = B1 + C1`, `B1 = D1 * 2`,
`C1 = D1 + 1`, `D1 = 7`, `E1 = F1`, `F1 = G1`, `G1 = E1 + 1`. Which cells depend on
each other in a loop?

**Plan.** Draw an edge from each cell to the cells its formula uses. A circular reference is
a directed cycle. Run DFS with three colours; a grey neighbour means we have found a back
edge, and the grey vertices on the stack from that neighbour to the current vertex are the
cycle.

**Solution.**

1. Keep the current path as a list `stack`, pushing on discovery and popping on finish.
2. When an edge reaches a grey vertex `v`, the cycle is `stack` from `v` to the end.

```python run
uses = {"A1": ["B1", "C1"], "B1": ["D1"], "C1": ["D1"], "D1": [],
        "E1": ["F1"], "F1": ["G1"], "G1": ["E1"]}

def find_cycle(graph):
    colour = {v: "white" for v in graph}
    stack = []
    def visit(u):
        colour[u] = "grey"
        stack.append(u)
        for v in graph[u]:
            if colour[v] == "grey":                  # back edge
                return stack[stack.index(v):] + [v]
            if colour[v] == "white":
                cycle = visit(v)
                if cycle:
                    return cycle
        colour[u] = "black"
        stack.pop()
        return None
    for v in graph:
        if colour[v] == "white":
            cycle = visit(v)
            if cycle:
                return cycle
    return None

print("cycle:", find_cycle(uses))
import networkx as nx
print("networkx:", nx.find_cycle(nx.DiGraph(uses)))
```

**Check.** `D1` is reached twice (from `B1` and from `C1`), but the second time it is black,
not grey, so it is correctly *not* reported. The loop `E1 -> F1 -> G1 -> E1` is found, and
networkx reports the same three edges. A spreadsheet that ran this check would show an
error in those three cells only.
:::

## Topological sort

A **topological order** (or **topological sort**) of a directed graph lists its vertices so
that every edge $u \to v$ goes *forwards*: $u$ comes before $v$. If you draw the vertices
left to right in that order, all arrows point right. Only DAGs have one: a cycle can never
point all forwards. Every DAG has at least one, and usually many.

DFS finish times give one almost for free:

:::theorem Reverse finish order is topological
In a DAG, for every edge $u \to v$, a DFS gives $f[v] < f[u]$. So listing the vertices in
**decreasing finish time** is a topological order.
:::

:::proof
When the edge $u \to v$ is examined, $u$ is grey. $v$ cannot be grey, because that would be
a back edge and hence a cycle. If $v$ is white, it becomes a descendant of $u$ and finishes
first by the parenthesis theorem. If $v$ is black, it has already finished. Either way
$f[v] < f[u]$.
:::

So: run DFS, append each vertex to a list when it **finishes**, and reverse the list at the
end. This list is called the **reverse postorder**.

```python run
def topo_dfs(graph):
    visited = set()
    finished = []
    def visit(u):
        visited.add(u)
        for v in graph[u]:
            if v not in visited:
                visit(v)
        finished.append(u)             # postorder: u after all its descendants
    for v in graph:
        if v not in visited:
            visit(v)
    return finished[::-1]

courses = {
    "Programming 1": ["Data Structures", "Discrete Maths"],
    "Discrete Maths": ["Algorithms", "Theory"],
    "Data Structures": ["Algorithms"],
    "Algorithms": ["Compilers"],
    "Theory": ["Compilers"],
    "Compilers": [],
}
order = topo_dfs(courses)
print(order)
pos = {v: i for i, v in enumerate(order)}
print("all edges point forwards:",
      all(pos[u] < pos[v] for u in courses for v in courses[u]))
```

(This simple version assumes the input is a DAG; combine it with the three-colour test to
reject cycles.)

### Kahn's algorithm

A second method, published by Arthur Kahn in 1962, works like a student planning a
timetable: *take any course with no remaining prerequisites, then cross it off everyone
else's list.* In graph terms, repeatedly remove a vertex of **in-degree 0** and decrease the
in-degrees of its out-neighbours.

```python run
from collections import deque

def kahn(graph):
    indeg = {v: 0 for v in graph}
    for u in graph:
        for v in graph[u]:
            indeg[v] += 1
    ready = deque(v for v in graph if indeg[v] == 0)
    order = []
    while ready:
        u = ready.popleft()
        order.append(u)
        for v in graph[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    if len(order) < len(graph):
        return None                    # some vertices never reached in-degree 0: a cycle
    return order

courses = {
    "Programming 1": ["Data Structures", "Discrete Maths"],
    "Discrete Maths": ["Algorithms", "Theory"],
    "Data Structures": ["Algorithms"],
    "Algorithms": ["Compilers"],
    "Theory": ["Compilers"],
    "Compilers": [],
}
print(kahn(courses))
print(kahn({"x": ["y"], "y": ["z"], "z": ["x"]}))     # a cycle
```

Kahn's algorithm is also $O(n + m)$, detects cycles for free (vertices on a cycle never reach
in-degree 0), and is easy to adapt: use a min-heap instead of a queue to get the
alphabetically smallest order, or process all ready vertices together to find how many
"semesters" are needed. Which to use? DFS is shorter when you already have a DFS; Kahn's
is iterative (no recursion limit) and makes the "ready set" explicit, which is how build
systems run independent tasks in parallel.

## Dynamic programming on a DAG

A topological order is a schedule in which, by the time you reach a vertex, every vertex
that points to it is already done. That is exactly what **dynamic programming** needs:
compute an answer for each vertex from the answers of its predecessors. Many problems that
are hard on general graphs become linear-time on DAGs.

:::example The critical path of a project
**Problem.** Building a small shed involves tasks with durations in days and dependencies:
foundation (3) before frame (4); frame before roof (2) and walls (3); walls before windows
(1); roof and windows before painting (2). Tasks can run in parallel once their
prerequisites are done. What is the shortest time to finish everything?

**Plan.** The project takes as long as the longest chain of dependent tasks, the
**critical path**. Process tasks in topological order and compute
$\text{finish}(v) = \text{duration}(v) + \max_{u \to v} \text{finish}(u)$.

**Solution.**

1. Topologically sort the tasks.
2. For each task in order, its earliest finish is its duration plus the latest finish among
   its prerequisites (0 if it has none).
3. The answer is the largest finish time; follow the "which prerequisite was latest" choices
   back to get the critical path.

```python run
duration = {"foundation": 3, "frame": 4, "roof": 2, "walls": 3, "windows": 1, "paint": 2}
before = {"foundation": ["frame"], "frame": ["roof", "walls"], "walls": ["windows"],
          "roof": ["paint"], "windows": ["paint"], "paint": []}

def topo(graph):
    seen, out = set(), []
    def visit(u):
        seen.add(u)
        for v in graph[u]:
            if v not in seen:
                visit(v)
        out.append(u)
    for v in graph:
        if v not in seen:
            visit(v)
    return out[::-1]

finish, via = {}, {}
preds = {v: [] for v in before}
for u in before:
    for v in before[u]:
        preds[v].append(u)
for v in topo(before):
    start = max((finish[u] for u in preds[v]), default=0)
    via[v] = max(preds[v], key=lambda u: finish[u], default=None)
    finish[v] = start + duration[v]

end = max(finish, key=finish.get)
path = []
while end is not None:
    path.append(end)
    end = via[end]
print("earliest finish times:", finish)
print("project length:", max(finish.values()), "days")
print("critical path:", " -> ".join(reversed(path)))
```

**Check.** The chain foundation, frame, walls, windows, paint takes $3+4+3+1+2 = 13$ days;
the other chain through the roof takes $3+4+2+2 = 11$. So 13 days is right, and delaying
the roof by up to 2 days would not delay the project, while any delay on the critical path
would. This is the critical path method that project managers use.
:::

:::aside Strongly connected components
In a directed graph that does have cycles, the vertices split into **strongly connected
components** (SCCs): maximal groups in which every vertex can reach every other. Shrinking
each SCC to a single vertex always leaves a DAG. **Kosaraju's algorithm** finds them with two
DFS passes: one DFS on the graph to get finish times, then DFS on the *reversed* graph
(lesson 1's exercise), starting each search from the unvisited vertex of latest finish time;
each search of the second pass is exactly one SCC. Tarjan's algorithm does it in a single
pass. Both run in $O(n + m)$ and networkx provides `strongly_connected_components`.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Two colours for cycle detection in a directed graph.** "Seen a visited vertex, so
   cycle!" is wrong for directed graphs: in `a -> b, a -> c, b -> c`, DFS meets `c` twice
   with no cycle. Only a *grey* (on-stack) vertex means a cycle.
2. **Recording on discovery instead of finish.** Preorder (order of discovery) is **not** a
   topological order in general. Append on *finish* and reverse.
3. **Forgetting to restart.** One DFS from one vertex only reaches what that vertex can
   reach. Loop over all vertices for a full topological sort or full cycle check.
4. **Recursion depth.** Deep graphs (long chains) crash recursive DFS in Python. Use an
   explicit stack, or `sys.setrecursionlimit` with care.
5. **Kahn's without the final check.** If the graph has a cycle, Kahn's algorithm just stops
   early. Always compare `len(order)` with the number of vertices.
6. **Undirected cycle checks.** In an undirected graph the edge back to your own parent is
   not a cycle; skip the parent (once) when looking for back edges.
:::

:::quiz Quick check
- q: "During DFS on a directed graph, the edge $u \\to v$ is examined while $v$ is grey. What does this tell you?"
  options: ["$v$ is a descendant of $u$ that has already finished", "The graph has a directed cycle", "$v$ is unreachable from the source", "The edge is a tree edge"]
  answer: B
  solution: |
    1. Grey means $v$ was discovered and its call has not returned, so $v$ is on the current path: there are tree edges $v \leadsto u$.
    2. Adding $u \to v$ closes a directed cycle. This is a **back edge**.
    3. A finished descendant (A) would be black; a tree edge (D) goes to a white vertex; C is false because $v$ was discovered.
    4. So the answer is **B**.
- q: "Which of these are valid topological orders of the DAG with edges a->b, a->c, b->d, c->d? Select all that apply."
  type: multi
  options: ["a, b, c, d", "a, c, b, d", "b, a, c, d", "a, b, d, c"]
  answer: [A, B]
  solution: |
    1. Every edge must point forwards: a before b and c; b and c before d.
    2. A: all four edges point forwards. Valid.
    3. B: b and c may be in either order. Valid.
    4. C: b comes before a, but a->b must point forwards. Invalid.
    5. D: d comes before c, but c->d must point forwards. Invalid.
    6. So the answer is **A and B**.
- q: "A DFS of a DAG finishes the vertices in the order d, b, c, a. Which list is a topological order?"
  options: ["d, b, c, a", "a, c, b, d", "b, d, a, c", "c, a, d, b"]
  answer: B
  solution: |
    1. A topological order is the vertices by **decreasing** finish time: reverse the finishing order.
    2. Reversing d, b, c, a gives **a, c, b, d**.
    3. A is the finishing order itself, in which every edge points backwards. C and D are neither the finishing order nor its reverse, so the method does not produce them.
- q: "Kahn's algorithm runs on a graph with 8 vertices and outputs only 5 of them. What can you conclude?"
  options: ["The graph is disconnected", "The graph has a directed cycle", "There is a bug: Kahn's always outputs every vertex", "Three vertices have in-degree 0"]
  answer: B
  solution: |
    1. A vertex is output only when its in-degree drops to 0.
    2. Vertices on a cycle (and anything only reachable through one) never reach in-degree 0, because each still has an incoming edge from the cycle.
    3. Disconnection (A) is harmless: each part has its own in-degree-0 vertices. C is false; D is unrelated.
    4. So the answer is **B**.
:::

## Exercises

:::exercise [easy] Preorder and postorder
Write `orders(graph, s)` that runs a recursive DFS from `s`, scanning neighbours in the
given order, and returns a pair `(pre, post)`: the vertices in order of discovery and in
order of finishing.

```python starter
def orders(graph, s):
    # your code here
    pass
```

```python tests
g = {1: [2, 3], 2: [4], 3: [4], 4: []}
assert orders(g, 1) == ([1, 2, 4, 3], [4, 2, 3, 1]), orders(g, 1)
assert orders({"x": []}, "x") == (["x"], ["x"])
g2 = {"a": ["b"], "b": ["c", "a"], "c": []}
assert orders(g2, "a") == (["a", "b", "c"], ["c", "b", "a"])
```

:::solution
```python
def orders(graph, s):
    pre, post = [], []
    visited = set()
    def visit(u):
        visited.add(u)
        pre.append(u)
        for v in graph[u]:
            if v not in visited:
                visit(v)
        post.append(u)
    visit(s)
    return pre, post
```
A vertex goes into `pre` when its call starts and into `post` when its call ends, after all
its descendants. In the first graph, vertex 4 is reached through 2, so when 3 looks at 4 it
is already visited and 3 finishes immediately.
:::
:::

:::exercise [easy] How many can I reach?
Write `reach_count(graph, s)` returning how many vertices (including `s`) are reachable from
`s` in a directed graph. Use an **explicit stack**, not recursion: the tests include a chain
of 50,000 vertices.

```python starter
def reach_count(graph, s):
    # your code here
    pass
```

```python tests
g = {1: [2], 2: [3], 3: [1], 4: [1]}
assert reach_count(g, 1) == 3
assert reach_count(g, 4) == 4
chain = {i: [i + 1] for i in range(49_999)}
chain[49_999] = []
assert reach_count(chain, 0) == 50_000
assert reach_count(chain, 49_999) == 1
```

:::solution
```python
def reach_count(graph, s):
    seen = {s}
    stack = [s]
    while stack:
        u = stack.pop()
        for v in graph[u]:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return len(seen)
```
For *reachability* the exact visiting order does not matter, so the simplest stack loop is
enough: it is BFS with `pop()` in place of `popleft()`. (It does not visit in true DFS order,
and it cannot give finish times; for those use the iterator version from the lesson.) No
recursion means no `RecursionError` on the long chain.
:::
:::

:::exercise [medium] Does it have a cycle?
Write `has_cycle(graph)` for a **directed** graph, returning `True` if it contains a directed
cycle. Use the white/grey/black method. A self-loop `v -> v` counts as a cycle.

```python starter
def has_cycle(graph):
    # your code here
    pass
```

```python tests
import networkx as nx
assert has_cycle({"a": ["b"], "b": ["c"], "c": ["a"]}) is True
assert has_cycle({"a": ["b", "c"], "b": ["c"], "c": []}) is False, "a diamond is not a cycle"
assert has_cycle({"x": ["x"]}) is True
assert has_cycle({1: [], 2: [3], 3: [4], 4: [2]}) is True, "the cycle is not reachable from 1"
for seed in range(30):
    G = nx.gnm_random_graph(10, 14, seed=seed, directed=True)
    adj = {v: list(G.successors(v)) for v in G}
    assert has_cycle(adj) == (not nx.is_directed_acyclic_graph(G)), seed
```

:::hint
Keep a colour per vertex. In `visit(u)`: colour `u` grey, then for each `v`: if `v` is grey
return `True`; if `v` is white and `visit(v)` returns `True`, return `True`. Colour `u` black
before returning `False`. Restart from every white vertex.
:::

:::solution
```python
def has_cycle(graph):
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {v: WHITE for v in graph}
    def visit(u):
        colour[u] = GREY
        for v in graph[u]:
            if colour[v] == GREY:
                return True                 # back edge
            if colour[v] == WHITE and visit(v):
                return True
        colour[u] = BLACK
        return False
    return any(colour[v] == WHITE and visit(v) for v in graph)
```
The diamond test is the one that catches the two-colour bug: `c` is met twice, but the
second time it is black, a forward or cross edge, not a cycle. A self-loop works
automatically because `u` is grey when its own edge is examined. The `any(...)` restarts the
search from each white vertex, so the cycle in the fourth test is found even though vertex 1
cannot reach it.
:::
:::

:::exercise [medium] A timetable in semesters
Courses are given as a DAG of prerequisite edges (`u -> v` means `u` must be passed before
`v`). In one semester a student may take any number of courses whose prerequisites are all
already passed. Write `semesters(graph)` returning the minimum number of semesters needed to
take every course, or `-1` if the prerequisites contain a cycle.

```python starter
def semesters(graph):
    # your code here
    pass
```

```python tests
assert semesters({"a": ["b"], "b": ["c"], "c": []}) == 3
assert semesters({"a": [], "b": [], "c": []}) == 1
g = {"p1": ["ds", "dm"], "dm": ["alg", "th"], "ds": ["alg"], "alg": ["comp"], "th": ["comp"], "comp": []}
assert semesters(g) == 4
assert semesters({"x": ["y"], "y": ["x"]}) == -1
assert semesters({}) == 0
```

:::hint
Kahn's algorithm, one **layer** at a time: the first semester is every course of in-degree 0.
Taking them all may drop other courses to in-degree 0: those form the next semester. Count
the layers, and check at the end that every course was taken.
:::

:::solution
```python
def semesters(graph):
    indeg = {v: 0 for v in graph}
    for u in graph:
        for v in graph[u]:
            indeg[v] += 1
    layer = [v for v in graph if indeg[v] == 0]
    taken = 0
    count = 0
    while layer:
        count += 1
        taken += len(layer)
        nxt = []
        for u in layer:
            for v in graph[u]:
                indeg[v] -= 1
                if indeg[v] == 0:
                    nxt.append(v)
        layer = nxt
    return count if taken == len(graph) else -1
```
Each layer is everything that became available at the same moment, so the number of layers
is the number of semesters, and it equals the number of vertices on the longest path. With
the cycle, neither `x` nor `y` ever reaches in-degree 0, so `taken` stays below the number of
courses and we return `-1`.
:::
:::

:::exercise [hard] Counting paths in a DAG
Write `count_paths(graph, s, t)` returning the number of distinct directed paths from `s` to
`t` in a DAG. It must be fast: the tests include a DAG with more than $10^{15}$ paths.

```python starter
def count_paths(graph, s, t):
    # your code here
    pass
```

```python tests
import networkx as nx
diamond = {"s": ["a", "b"], "a": ["t"], "b": ["t"], "t": []}
assert count_paths(diamond, "s", "t") == 2
assert count_paths(diamond, "a", "b") == 0
assert count_paths(diamond, "t", "t") == 1, "the empty path"
# a ladder: from i you may step to i+1 or i+2; paths from 0 to n are Fibonacci numbers
ladder = {i: [j for j in (i + 1, i + 2) if j <= 80] for i in range(81)}
assert count_paths(ladder, 0, 80) == 37889062373143906
G = nx.gnp_random_graph(12, 0.4, seed=4, directed=True)
D = nx.DiGraph([(u, v) for u, v in G.edges() if u < v]); D.add_nodes_from(range(12))
adj = {v: list(D.successors(v)) for v in D}
assert count_paths(adj, 0, 11) == len(list(nx.all_simple_paths(D, 0, 11)))
```

:::hint
Process vertices in topological order. Let `ways[v]` be the number of paths from `s` to `v`;
`ways[s] = 1`, and each edge `u -> v` adds `ways[u]` to `ways[v]`. Because of the
topological order, `ways[u]` is final before it is passed on. Listing the paths one by one
would take forever.
:::

:::solution
```python
def count_paths(graph, s, t):
    seen, finished = set(), []
    stack = [(s, iter(graph[s]))]
    seen.add(s)
    while stack:                                   # iterative DFS from s
        u, it = stack[-1]
        for v in it:
            if v not in seen:
                seen.add(v)
                stack.append((v, iter(graph[v])))
                break
        else:
            stack.pop()
            finished.append(u)
    ways = {v: 0 for v in seen}
    ways[s] = 1
    for u in reversed(finished):                   # topological order
        for v in graph[u]:
            ways[v] += ways[u]
    return ways.get(t, 0)
```
Only vertices reachable from `s` can lie on an `s`-`t` path, so a DFS from `s` alone gives a
topological order of everything that matters. Then each path to `v` is a path to some
predecessor `u` followed by the edge `u -> v`, and those groups do not overlap, which is the
sum rule. The ladder count is the Fibonacci number $F_{81}$, about $3.8 \times 10^{16}$,
reached in a few hundred additions; enumerating paths would never finish. The iterative DFS
avoids any recursion limit.
:::
:::

:::exercise [hard] Longest path in a weighted DAG
Write `longest_path(graph, s)` where `graph[u]` is a list of `(v, w)` pairs for a DAG with
edge weights (possibly negative). Return a dictionary mapping each vertex reachable from `s`
to the **largest** total weight of a path from `s` to it.

```python starter
def longest_path(graph, s):
    # your code here
    pass
```

```python tests
import networkx as nx
g = {"s": [("a", 2), ("b", 1)], "a": [("c", 1)], "b": [("c", 5)], "c": [], "z": [("s", 1)]}
assert longest_path(g, "s") == {"s": 0, "a": 2, "b": 1, "c": 6}
g2 = {0: [(1, -3), (2, -1)], 1: [(3, 10)], 2: [(3, 1)], 3: []}
assert longest_path(g2, 0) == {0: 0, 1: -3, 2: -1, 3: 7}
D = nx.DiGraph()
import random
random.seed(2)
for u in range(15):
    for v in range(u + 1, 15):
        if random.random() < 0.3:
            D.add_edge(u, v, weight=random.randint(-5, 9))
D.add_nodes_from(range(15))
adj = {u: [(v, D[u][v]["weight"]) for v in D.successors(u)] for u in D}
best = longest_path(adj, 0)
for v in best:
    paths = nx.all_simple_paths(D, 0, v) if v != 0 else [[0]]
    assert best[v] == max(sum(D[a][b]["weight"] for a, b in zip(p, p[1:])) for p in paths), v
```

:::hint
Same pattern as counting paths, with `max` instead of `+`: topologically sort the vertices
reachable from `s`, set `best[s] = 0`, and for each edge `(u, v, w)` in order, set
`best[v] = max(best[v], best[u] + w)`. Start every other vertex at minus infinity.
:::

:::solution
```python
def longest_path(graph, s):
    seen, finished = {s}, []
    stack = [(s, iter(graph[s]))]
    while stack:
        u, it = stack[-1]
        for v, _ in it:
            if v not in seen:
                seen.add(v)
                stack.append((v, iter(graph[v])))
                break
        else:
            stack.pop()
            finished.append(u)
    best = {v: float("-inf") for v in seen}
    best[s] = 0
    for u in reversed(finished):
        for v, w in graph[u]:
            best[v] = max(best[v], best[u] + w)
    return best
```
In topological order, when we reach `u` every path into `u` has already been considered, so
`best[u]` is final and can be passed on. This is $O(n + m)$. On a general graph with cycles,
the longest simple path problem is NP-hard (it contains the Hamiltonian path problem), so the
DAG structure is doing all the work. The same loop with `min` gives shortest paths in a DAG,
even with negative weights, which you will meet again in lesson 5.
:::
:::

:::summary
- **DFS** dives along one path and backs up when stuck; recursively or with an explicit stack it runs in $O(n + m)$. Use a stack for deep graphs to avoid Python's recursion limit.
- **Discovery and finish times** nest like brackets. Colouring vertices **white/grey/black** classifies edges into tree, back, forward and cross edges.
- A directed graph has a cycle **exactly when DFS finds a back edge** (an edge to a grey vertex). Two colours are not enough in directed graphs.
- A **topological order** puts every edge forwards; it exists exactly for DAGs. Get one from **reverse finish order** of DFS, or from **Kahn's algorithm** (repeatedly remove in-degree-0 vertices), which also detects cycles.
- Topological order turns DAG problems into simple **dynamic programming**: counting paths, longest or shortest paths and critical paths, all in $O(n + m)$.
:::
