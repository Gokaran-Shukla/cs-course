---
title: "Uninformed search"
minutes: 75
objectives:
  - "Explain the difference between a state and a search node, and describe the frontier, expansion and the reached set"
  - "Implement breadth-first search and uniform-cost search on implicitly defined state spaces and reconstruct the solution path"
  - "Implement depth-limited and iterative deepening search, and explain why iterative deepening wastes so little work"
  - "Compare uninformed strategies on completeness, optimality, time and space using the branching factor and solution depth"
---

Here is a scrambled 8-puzzle. You may slide any tile next to the blank into the blank.

```text
 2 3 8          1 2 3
 5 1 6   --->   4 5 6
 _ 4 7          7 8 _
```

What is the *fewest* slides that solve it? You could fiddle with it for an hour and find *a*
solution, but you would never be sure that no shorter one exists. A computer can be sure. It
needs no cleverness about puzzles at all: only a systematic way of trying action sequences that
guarantees it neither misses one nor gets lost repeating itself. That systematic way is
**search**, and the strategies in this lesson are called **uninformed** (or **blind**) because
they use nothing but the problem definition: they cannot tell whether one state is "closer" to
the goal than another. By the end you will have solved this puzzle optimally (it takes 16
slides) and understood exactly what each strategy costs.

## States, nodes and the frontier

Lesson 1 formulated a problem with an initial state, $\textsc{Actions}(s)$,
$\textsc{Result}(s, a)$, a goal test and action costs. These define the **state space** as a
graph, but usually only *implicitly*: nobody writes down all 181,440 reachable 8-puzzle
states. A search algorithm generates the graph piece by piece as it goes.

A search algorithm grows a **search tree** rooted at the initial state. Each tree **node**
records:

- the **state** it corresponds to,
- its **parent** node and the **action** that led from the parent,
- the **path cost** $g(n)$ from the root, and its **depth**.

A state and a node are different things: the same state can appear in many nodes, reached by
different paths (in the 8-puzzle, sliding a tile left and then right brings you back). The
**frontier** is the set of nodes generated but not yet **expanded**; to **expand** a node means
to generate its children by applying every action. Every search strategy follows one loop:

```text
frontier = [node for the initial state]
while the frontier is not empty:
    node = remove the "best" node from the frontier      # the strategy decides what "best" is
    if node's state is a goal: return the path to node
    for each action in ACTIONS(node.state):
        child = node for RESULT(node.state, action)
        add child to the frontier (unless its state was already reached more cheaply)
return failure
```

The only thing that differs between breadth-first, uniform-cost and depth-first search is
*which* node comes off the frontier next: a FIFO queue, a priority queue on path cost, or a
LIFO stack.

**Redundant paths** (two paths to the same state) and **cycles** (a path that returns to a state
on itself) can make the tree infinite even when the state space is tiny. The fix is a
**reached** set (or table) of states already generated: a child whose state is already there is
discarded, unless (for weighted problems) the new path is cheaper. Search that keeps such a
table is called **graph search**; search that does not is **tree-like search**. Graph search
costs memory proportional to the number of states seen, which is why some algorithms below
deliberately avoid it.

In code we rarely need a `Node` class. A dictionary `parent` mapping each reached state to the
`(previous state, action)` pair that first reached it is both the reached set and the tree, and
following it backwards from the goal gives the solution.

## Breadth-first search

**Breadth-first search (BFS)** expands the shallowest unexpanded node first, using a FIFO queue.
You implemented it on explicit graphs in dsa-232; here the graph is generated on the fly. Because
every action costs the same, the first time BFS *generates* a goal it has found a shallowest one,
so it may test for the goal as soon as a child is created (an **early goal test**), saving a
whole layer of work.

```python run
from collections import deque

GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 0)           # 0 is the blank, read row by row
MOVES = {"Up": -3, "Down": 3, "Left": -1, "Right": 1}   # where the blank moves

def actions(s):
    r, c = divmod(s.index(0), 3)
    acts = []
    if r > 0: acts.append("Up")
    if r < 2: acts.append("Down")
    if c > 0: acts.append("Left")
    if c < 2: acts.append("Right")
    return acts

def result(s, a):
    i = s.index(0)
    j = i + MOVES[a]
    t = list(s)
    t[i], t[j] = t[j], t[i]
    return tuple(t)

def bfs(start):
    if start == GOAL:
        return [], 0
    parent = {start: None}
    frontier = deque([start])
    expanded = 0
    while frontier:
        s = frontier.popleft()
        expanded += 1
        for a in actions(s):
            t = result(s, a)
            if t not in parent:
                parent[t] = (s, a)
                if t == GOAL:                  # early goal test
                    path = []
                    while parent[t] is not None:
                        t, act = parent[t]
                        path.append(act)
                    return path[::-1], expanded
                frontier.append(t)
    return None, expanded

start = (2, 3, 8, 5, 1, 6, 0, 4, 7)
plan, expanded = bfs(start)
print("moves of the blank:", plan)
print("solution length:", len(plan), "   nodes expanded:", expanded)
```

The plan lists moves of the *blank*, which is the easiest way to describe a slide. Sixteen moves
is the true minimum, and BFS needed to expand thousands of states to be sure of it.

**How good is BFS?** Analyse search algorithms with two numbers: the **branching factor** $b$
(the maximum number of children of a node) and the **depth** $d$ of the shallowest solution.

- **Complete**: yes, if $b$ is finite. Every node at depth $d$ is eventually reached.
- **Cost-optimal**: yes when all actions cost the same, because it finds the shallowest goal.
- **Time**: it generates up to $1 + b + b^2 + \dots + b^d = O(b^d)$ nodes.
- **Space**: $O(b^d)$ too, because the whole last layer sits in the frontier and every reached
  state sits in the table.

Exponential growth makes these numbers brutal. Suppose $b = 10$, a computer generates a million
nodes a second, and each node needs 1 KB of memory:

| Depth $d$ | Nodes | Time | Memory |
|---|---|---|---|
| 4 | $1.1 \times 10^4$ | 0.01 s | 11 MB |
| 8 | $1.1 \times 10^8$ | 2 minutes | 111 GB |
| 12 | $1.1 \times 10^{12}$ | 13 days | 1 PB |
| 16 | $1.1 \times 10^{16}$ | 350 years | 10 EB |

The lesson of this table: **memory runs out before time does**. A breadth-first search that
would finish in two minutes needs more RAM than most computers have.

:::example Which 8-puzzles can be solved?
**Problem.** The puzzle `(2, 8, 3, 1, 6, 4, 7, 0, 5)` looks innocent. Before spending minutes on
a search, can you tell whether it has a solution at all?

**Plan.** Find an **invariant**: a quantity that no move changes. Then compare it between the
start and the goal.

**Solution.**

1. Read the tiles row by row, ignoring the blank. An **inversion** is a pair of tiles where the
   larger one comes first.
2. A horizontal slide does not change the reading order, so it changes no inversions.
3. A vertical slide moves one tile past exactly two others in the reading order. Each of those
   two pairs flips, so the number of inversions changes by $-2$, $0$ or $+2$: its **parity**
   (odd or even) never changes.
4. The goal has 0 inversions (even). So a start with an odd number of inversions can never reach
   it.

```python run
def inversions(state):
    tiles = [t for t in state if t != 0]
    return sum(1 for i in range(len(tiles)) for j in range(i + 1, len(tiles))
               if tiles[i] > tiles[j])

for s in [(2, 3, 8, 5, 1, 6, 0, 4, 7), (2, 8, 3, 1, 6, 4, 7, 0, 5), (1, 2, 3, 4, 5, 6, 8, 7, 0)]:
    n = inversions(s)
    print(s, "inversions:", n, "->", "solvable" if n % 2 == 0 else "UNSOLVABLE")
```

**Check.** The puzzle from the hook has an even count and BFS solved it. The second one is odd,
and so is the famous "swap two tiles" position in the last line, which Sam Loyd offered a prize
for in the 1870s knowing nobody could claim it. Exactly half of the $9!$ arrangements are
solvable, which is why BFS from any start reaches at most 181,440 states. Searching an
unsolvable start would explore all of its own 181,440-state half before giving up; one line of
arithmetic saves that.
:::

## Uniform-cost search

When actions have different costs, the shallowest solution need not be the cheapest.
**Uniform-cost search (UCS)** expands the node with the lowest path cost $g(n)$ first, using a
priority queue. It is Dijkstra's algorithm from dsa-232, with two small changes for AI problems:
the graph is generated on the fly, and the search stops as soon as a goal is *removed* from the
frontier (not when one is generated, since a cheaper path to it might still be waiting).

The standard example from Russell and Norvig is a road map of Romania, with road lengths in
kilometres. You want to drive from Arad to Bucharest.

```python run
import heapq
from collections import deque

ROADS = [("Arad", "Zerind", 75), ("Arad", "Sibiu", 140), ("Arad", "Timisoara", 118),
         ("Zerind", "Oradea", 71), ("Oradea", "Sibiu", 151), ("Timisoara", "Lugoj", 111),
         ("Lugoj", "Mehadia", 70), ("Mehadia", "Drobeta", 75), ("Drobeta", "Craiova", 120),
         ("Craiova", "Rimnicu Vilcea", 146), ("Craiova", "Pitesti", 138),
         ("Sibiu", "Fagaras", 99), ("Sibiu", "Rimnicu Vilcea", 80),
         ("Rimnicu Vilcea", "Pitesti", 97), ("Fagaras", "Bucharest", 211),
         ("Pitesti", "Bucharest", 101), ("Bucharest", "Giurgiu", 90),
         ("Bucharest", "Urziceni", 85), ("Urziceni", "Hirsova", 98), ("Hirsova", "Eforie", 86),
         ("Urziceni", "Vaslui", 142), ("Vaslui", "Iasi", 92), ("Iasi", "Neamt", 87)]
graph = {}
for a, b, km in ROADS:
    graph.setdefault(a, []).append((b, km))
    graph.setdefault(b, []).append((a, km))

def path_to(parent, s):
    path = []
    while s is not None:
        path.append(s)
        s = parent[s]
    return path[::-1]

def ucs(start, goal):
    best = {start: 0}
    parent = {start: None}
    frontier = [(0, start)]
    expanded = []
    while frontier:
        g, s = heapq.heappop(frontier)
        if g > best[s]:
            continue                          # stale entry: a cheaper path was found later
        expanded.append(s)
        if s == goal:                         # goal test on expansion, not generation
            return g, path_to(parent, s), expanded
        for t, km in graph[s]:
            if t not in best or g + km < best[t]:
                best[t] = g + km
                parent[t] = s
                heapq.heappush(frontier, (g + km, t))
    return None

def bfs_route(start, goal):
    parent = {start: None}
    queue = deque([start])
    while queue:
        s = queue.popleft()
        for t, _ in graph[s]:
            if t not in parent:
                parent[t] = s
                queue.append(t)
    path = path_to(parent, goal)
    km = sum(dict(graph[a])[b] for a, b in zip(path, path[1:]))
    return km, path

cost, path, expanded = ucs("Arad", "Bucharest")
print("UCS:", cost, "km via", " -> ".join(path))
print("    expansion order:", ", ".join(expanded))
km, path = bfs_route("Arad", "Bucharest")
print("BFS:", km, "km via", " -> ".join(path))
```

BFS finds the route with the fewest roads, through Fagaras, and it is 32 km longer. UCS finds the
cheapest route through Rimnicu Vilcea and Pitesti.

**Properties.** UCS is complete and cost-optimal provided every action costs at least some
$\varepsilon > 0$ (zero-cost loops could trap it otherwise). Its cost depends on the optimal
cost $C^*$ rather than the depth: it explores every node cheaper than $C^*$, which is
$O(b^{1 + \lfloor C^*/\varepsilon \rfloor})$ in the worst case. When all costs are equal, this
reduces to $O(b^{d+1})$, slightly worse than BFS, because UCS only stops when it expands the goal.

:::example Tracing uniform-cost search
**Problem.** Trace UCS from Arad to Bucharest by hand and explain why it does not stop when it
first *generates* Bucharest.

**Plan.** Keep the frontier sorted by $g$. At each step pop the cheapest, then push its
neighbours with their new path costs.

**Solution.**

1. Expand Arad (0). Frontier: Zerind 75, Timisoara 118, Sibiu 140.
2. Expand Zerind (75): add Oradea 146. Expand Timisoara (118): add Lugoj 229.
3. Expand Sibiu (140): add Rimnicu Vilcea 220, Fagaras 239. (Oradea via Sibiu would cost 291,
   worse than 146, so it is ignored.)
4. Expand Oradea (146), then Rimnicu Vilcea (220): add Pitesti 317, Craiova 366.
5. Expand Lugoj (229), Fagaras (239): Fagaras **generates** Bucharest with cost 450.
6. A goal is now on the frontier, but cheaper nodes remain. Expand Mehadia (299), then Pitesti
   (317): Bucharest via Pitesti costs 418, cheaper than 450, so its entry is updated.
7. Keep expanding nodes cheaper than 418 (Craiova 366, Drobeta 374). Then Bucharest (418) is the
   cheapest node on the frontier: pop it and stop.

**Check.** The program's expansion order matches this trace, and the answer, 418 km, is the
true shortest distance. Stopping at step 5 would have returned 450 km: that is why UCS tests for
the goal when a node is *expanded*.
:::

## Depth-first search and iterative deepening

**Depth-first search (DFS)** expands the deepest node first, using a stack (or recursion). It is
usually run as tree-like search, remembering only the current path, and that is its great
advantage: memory $O(bm)$, where $m$ is the maximum depth, instead of $O(b^d)$. Its weaknesses
are just as great:

- It is **not complete** in infinite state spaces, or in finite ones with cycles unless it
  checks for repeated states on the current path: it can dive forever down one branch.
- It is **not optimal**: it returns the first solution it stumbles on, however long.
- Its time is $O(b^m)$, which is terrible when $m \gg d$.

**Depth-limited search** fixes the first problem crudely: treat nodes at depth $\ell$ as having
no children. It is complete only if $\ell \ge d$, and you rarely know $d$.

**Iterative deepening search (IDS)** fixes everything by trying $\ell = 0, 1, 2, \dots$ until a
solution appears. It combines the best of both: it is complete and optimal for unit costs like
BFS, and needs only $O(bd)$ memory like DFS.

```python run
GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 0)
MOVES = {"Up": -3, "Down": 3, "Left": -1, "Right": 1}

def actions(s):
    r, c = divmod(s.index(0), 3)
    return [a for a, ok in (("Up", r > 0), ("Down", r < 2), ("Left", c > 0), ("Right", c < 2)) if ok]

def result(s, a):
    i = s.index(0); j = i + MOVES[a]
    t = list(s); t[i], t[j] = t[j], t[i]
    return tuple(t)

def depth_limited(state, limit, path, on_path, counter):
    counter[0] += 1                                  # count nodes generated
    if state == GOAL:
        return list(path)
    if limit == 0:
        return None
    for a in actions(state):
        t = result(state, a)
        if t in on_path:                              # avoid cycles on the current path
            continue
        path.append(a); on_path.add(t)
        found = depth_limited(t, limit - 1, path, on_path, counter)
        path.pop(); on_path.discard(t)
        if found is not None:
            return found
    return None

def iterative_deepening(start, max_depth=30):
    total = [0]
    for limit in range(max_depth + 1):
        before = total[0]
        plan = depth_limited(start, limit, [], {start}, total)
        print(f"limit {limit:2d}: {total[0] - before:6d} nodes")
        if plan is not None:
            return plan, total[0]
    return None, total[0]

plan, nodes = iterative_deepening((1, 3, 6, 5, 0, 2, 4, 7, 8))
print("plan:", plan, " length", len(plan), " total nodes generated:", nodes)
```

Notice that each iteration costs a little under twice the one before (the 8-puzzle's average
branching factor, once you forbid undoing the last move, is about 1.7), so the last few
iterations make up most of the total. The final one is cheaper than the pattern suggests only
because it stops as soon as it finds the goal.

**Why repeating the work is cheap.** IDS regenerates the shallow levels over and over. In a tree
with branching factor $b$, the nodes at depth $d$ are generated once, those at depth $d - 1$
twice, and so on, so the total is

$$N_{\text{IDS}} = d\,b + (d-1)\,b^2 + \dots + 2\,b^{d-1} + 1\cdot b^d = O(b^d).$$

For $b = 10$ and $d = 5$ that is $50 + 400 + 3{,}000 + 20{,}000 + 100{,}000 = 123{,}450$, against
$111{,}110$ for BFS: about 11% extra work for a memory saving from $10^5$ nodes to about 50. Most
of a big tree lives in its bottom layer, so redoing the top costs little. When the state space
is large and the solution depth is unknown, iterative deepening is the preferred uninformed
method.

:::aside Bidirectional search
Another way to beat $b^d$ is to search forwards from the start and backwards from the goal at
the same time, stopping when the two frontiers meet. Each search goes only to depth about $d/2$,
so the work is roughly $2 b^{d/2}$, vastly less than $b^d$ (for $b = 10, d = 8$: $2 \times 10^4$
instead of $10^8$). It needs reversible actions (or a way to compute predecessors), a single
explicit goal state, and care in deciding when the meeting point really gives a shortest path.
You will implement it in an exercise.
:::

## Comparing the strategies

| Criterion | BFS | Uniform-cost | DFS | Depth-limited | Iterative deepening | Bidirectional |
|---|---|---|---|---|---|---|
| Complete? | yes¹ | yes¹ ² | no | no | yes¹ | yes¹ ³ |
| Cost-optimal? | yes⁴ | yes | no | no | yes⁴ | yes³ ⁴ |
| Time | $O(b^d)$ | $O(b^{1+\lfloor C^*/\varepsilon\rfloor})$ | $O(b^m)$ | $O(b^\ell)$ | $O(b^d)$ | $O(b^{d/2})$ |
| Space | $O(b^d)$ | $O(b^{1+\lfloor C^*/\varepsilon\rfloor})$ | $O(bm)$ | $O(b\ell)$ | $O(bd)$ | $O(b^{d/2})$ |

¹ if $b$ is finite. ² if every action costs at least $\varepsilon > 0$. ³ if both directions use
BFS or UCS. ⁴ if all action costs are equal.

How to choose:

- **Small state space, unit costs**: BFS. Simple, optimal, and memory is not an issue.
- **Different action costs**: uniform-cost search.
- **Huge state space, unknown depth**: iterative deepening.
- **DFS** on its own is for problems where any solution will do and solutions are plentiful and
  deep, or for exhaustive enumeration (you will use it as **backtracking** in lesson 5).

All of these are blind: from Arad, UCS explores towards Zerind and Timisoara, in the wrong
direction, simply because those roads are short. The next lesson gives search a sense of
direction.

:::warning Common mistakes
1. **Testing the goal too early in uniform-cost search.** UCS must test when a node is popped,
   not when it is generated, or it can return a costlier path (450 km instead of 418 km). BFS may
   test early only because all steps cost the same.
2. **Marking states as reached at the wrong moment.** In BFS, add a state to the reached set
   when it is *generated*; otherwise the same state can enter the queue many times. In UCS, a
   state may be generated several times with different costs; keep the cheapest and skip stale
   heap entries when popped.
3. **Forgetting cycle checks in depth-first search.** Without a check against the current path,
   DFS on the 8-puzzle slides one tile back and forth forever.
4. **Using graph search to save time in IDS.** A global reached set across iterations breaks
   IDS: a state first reached by a long path at a shallow limit would be blocked later. Check
   only the current path (or reset the table each iteration).
5. **Confusing $d$ and $m$.** $d$ is the depth of the shallowest *solution*; $m$ is the maximum
   depth of *any* path. DFS costs $O(b^m)$, which can be infinite even when $d$ is small.
6. **Reconstructing the path backwards and forgetting to reverse it.** Following parent pointers
   gives goal-to-start order.
:::

:::quiz Quick check
- q: "Which data structure turns the generic search loop into breadth-first search?"
  options: ["A LIFO stack", "A FIFO queue", "A priority queue ordered by path cost", "A hash set"]
  answer: B
  solution: |
    1. BFS expands the shallowest node first, so nodes must leave the frontier in the order they entered: first in, first out.
    2. A FIFO queue does that, so the answer is **B**.
    3. A stack (A) gives depth-first search; a priority queue on path cost (C) gives uniform-cost search; a hash set (D) is used for the reached set, not as the frontier.
- q: "Uniform-cost search on the Romania map has generated Bucharest with cost 450, while Pitesti (cost 317) is still on the frontier. What should it do?"
  options: ["Stop and return the 450 km route", "Keep expanding cheaper nodes; Bucharest may be reached more cheaply", "Restart with a depth limit", "Discard Pitesti"]
  answer: B
  solution: |
    1. UCS is optimal only if it stops when the goal is the cheapest node on the frontier, that is, when it is *expanded*.
    2. Pitesti costs 317 < 450, so a cheaper path through it is still possible (indeed 317 + 101 = 418).
    3. So the answer is **B**. A returns a suboptimal route; C and D are not part of the algorithm.
- q: "Which statements about iterative deepening search are true? Select all that apply."
  type: multi
  options: ["It needs memory proportional to $b \\cdot d$", "It is optimal when all actions have the same cost", "It regenerates shallow nodes many times, which makes it much slower than BFS for large $b$", "It is complete when $b$ is finite"]
  answer: [A, B, D]
  solution: |
    1. IDS runs depth-limited DFS, which stores only the current path and its siblings: $O(bd)$ memory, so A is true.
    2. It finds the shallowest goal first, so with equal costs it is optimal: B is true.
    3. It is complete for finite $b$, because limit $d$ is eventually tried: D is true.
    4. C is false: the repeated work is a small fraction, because most nodes are in the deepest layer; for $b = 10$ the overhead is about 11%, and it shrinks as $b$ grows.
- q: "A problem has branching factor 3 and its shallowest solution is at depth 10. Roughly how many nodes does BFS generate in the worst case?"
  options: ["30", "about 1,000", "about 59,000", "about 3.5 million"]
  answer: C
  solution: |
    1. BFS generates up to $1 + 3 + 3^2 + \dots + 3^{10}$ nodes.
    2. This geometric series equals $(3^{11} - 1)/2 = (177{,}147 - 1)/2 = 88{,}573$, dominated by $3^{10} = 59{,}049$.
    3. So "about 59,000" (the order of $b^d$) is the best answer: **C**. 30 is $b \times d$ (the memory of IDS, not the work of BFS); 1,000 is $10^3$; 3.5 million is $3^{14}$ or so.
:::

## Exercises

:::exercise [easy] Follow the parents
Write `reconstruct(parent, goal)`. `parent` maps each reached state to the state it was reached
from, with the start mapping to `None`. Return the list of states from the start to `goal`.

```python starter
def reconstruct(parent, goal):
    # your code here
    pass
```

```python tests
p = {"S": None, "A": "S", "B": "S", "C": "A", "G": "C"}
assert reconstruct(p, "G") == ["S", "A", "C", "G"], reconstruct(p, "G")
assert reconstruct(p, "B") == ["S", "B"]
assert reconstruct(p, "S") == ["S"]
assert reconstruct({(0, 0): None, (0, 1): (0, 0)}, (0, 1)) == [(0, 0), (0, 1)]
```

:::solution
```python
def reconstruct(parent, goal):
    path = []
    state = goal
    while state is not None:
        path.append(state)
        state = parent[state]
    return path[::-1]
```
Walking the parent pointers gives the path from the goal back to the start, so we reverse it at
the end. The loop stops at the start because its parent is `None`.
:::
:::

:::exercise [easy] Counting a search tree
Write `tree_nodes(b, d)`: the number of nodes in a complete tree with branching factor `b` and
depth `d` (the root is at depth 0). This is the worst-case number of nodes BFS generates.

```python starter
def tree_nodes(b, d):
    # your code here
    pass
```

```python tests
assert tree_nodes(2, 0) == 1
assert tree_nodes(2, 3) == 15
assert tree_nodes(10, 5) == 111111
assert tree_nodes(1, 7) == 8, "a chain of 8 nodes"
```

:::solution
```python
def tree_nodes(b, d):
    return sum(b**k for k in range(d + 1))
```
Depth $k$ has $b^k$ nodes, so the total is the geometric series $\sum_{k=0}^{d} b^k$, which
equals $(b^{d+1} - 1)/(b - 1)$ for $b > 1$. For $b = 1$ that formula divides by zero, but the sum
simply counts $d + 1$ nodes, so the loop version is safer.
:::
:::

:::exercise [medium] Escape the maze
A maze is a list of equal-length strings: `#` is a wall, `.` is open floor, `S` the start and
`G` the goal. You may step up, down, left or right. Write `maze_distance(maze)` returning the
fewest steps from `S` to `G`, or `-1` if the goal cannot be reached.

```python starter
from collections import deque

def maze_distance(maze):
    # your code here
    pass
```

```python tests
m1 = ["S.#",
      ".##",
      "..G"]
assert maze_distance(m1) == 4, maze_distance(m1)
m2 = ["S#G"]
assert maze_distance(m2) == -1
m3 = ["S...",
      "###.",
      "G...",]
assert maze_distance(m3) == 8, maze_distance(m3)
m4 = ["SG"]
assert maze_distance(m4) == 1
```

:::hint
A state is a `(row, column)` pair. Find `S` and `G` first, then run BFS, storing the distance of
each reached cell in a dictionary.
:::

:::solution
```python
from collections import deque

def maze_distance(maze):
    rows, cols = len(maze), len(maze[0])
    for r in range(rows):
        for c in range(cols):
            if maze[r][c] == "S":
                start = (r, c)
            elif maze[r][c] == "G":
                goal = (r, c)
    dist = {start: 0}
    queue = deque([start])
    while queue:
        r, c = queue.popleft()
        if (r, c) == goal:
            return dist[(r, c)]
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and maze[nr][nc] != "#" and (nr, nc) not in dist:
                dist[(nr, nc)] = dist[(r, c)] + 1
                queue.append((nr, nc))
    return -1
```
Every step costs 1, so BFS gives the shortest distance. The bounds check comes before indexing
`maze[nr][nc]`, and `and` short-circuits, so we never read outside the grid. In `m3` the only
route goes right along the top, down the right column and back along the bottom: 3 + 2 + 3 = 8
steps.
:::
:::

:::exercise [medium] Uniform-cost search
Write `ucs(graph, start, goal)` returning `(cost, path)` for a cheapest path, or `None` if the
goal is unreachable. `graph` maps each vertex to a list of `(neighbour, cost)` pairs (directed).

```python starter
import heapq

def ucs(graph, start, goal):
    # your code here
    pass
```

```python tests
g = {"S": [("A", 1), ("G", 12)], "A": [("B", 3), ("C", 1)], "B": [("D", 3)],
     "C": [("D", 1), ("G", 2)], "D": [("G", 3)], "G": []}
assert ucs(g, "S", "G") == (4, ["S", "A", "C", "G"]), ucs(g, "S", "G")
assert ucs(g, "S", "S") == (0, ["S"])
assert ucs(g, "G", "S") is None
h = {"a": [("b", 5), ("c", 1)], "b": [("d", 1)], "c": [("b", 1)], "d": []}
assert ucs(h, "a", "d") == (3, ["a", "c", "b", "d"]), "the 3-edge route is cheaper"
```

:::hint
Push `(g, state)` pairs on a heap. Keep `best[state]` (cheapest cost found) and `parent[state]`.
When you pop an entry whose `g` is larger than `best[state]`, skip it. Test for the goal when you
pop.
:::

:::solution
```python
import heapq

def ucs(graph, start, goal):
    best = {start: 0}
    parent = {start: None}
    heap = [(0, start)]
    while heap:
        g, s = heapq.heappop(heap)
        if g > best[s]:
            continue
        if s == goal:
            path = []
            while s is not None:
                path.append(s)
                s = parent[s]
            return g, path[::-1]
        for t, c in graph[s]:
            if t not in best or g + c < best[t]:
                best[t] = g + c
                parent[t] = s
                heapq.heappush(heap, (g + c, t))
    return None
```
The direct edge `S -> G` (cost 12) is generated early, but UCS keeps expanding cheaper nodes and
finds `S -> A -> C -> G` with cost 4 before popping the goal. Skipping stale entries (lazy
deletion) replaces the "decrease key" operation that `heapq` lacks.
:::
:::

:::exercise [hard] Iterative deepening on any problem
Write `iddfs(start, is_goal, successors, max_depth)` returning a shortest list of states from
`start` to a goal (as a list of states, start included), or `None` if none exists within
`max_depth` steps. `successors(s)` returns a list of next states. Avoid cycles by never
revisiting a state already on the current path.

```python starter
def iddfs(start, is_goal, successors, max_depth):
    # your code here
    pass
```

```python tests
g = {1: [2, 3], 2: [1, 4], 3: [1, 5], 4: [2, 6], 5: [3, 6], 6: [4, 5, 7], 7: [6]}
path = iddfs(1, lambda s: s == 7, lambda s: g[s], 10)
assert path is not None and path[0] == 1 and path[-1] == 7 and len(path) == 5, path
assert all(b in g[a] for a, b in zip(path, path[1:])), "consecutive states must be linked"
assert iddfs(1, lambda s: s == 7, lambda s: g[s], 3) is None, "7 is 4 steps away"
assert iddfs(1, lambda s: s == 1, lambda s: g[s], 0) == [1]
# an infinite state space: count upwards by +1 or *2 until reaching 10
assert iddfs(1, lambda s: s == 10, lambda s: [s + 1, s * 2], 10) == [1, 2, 4, 5, 10]
```

:::hint
Write a recursive helper `dls(path, limit)` that looks at `path[-1]`: return `path` if it is a
goal, `None` if `limit` is 0, otherwise try each successor not already in `path`. Then call it
with limits 0, 1, ..., `max_depth`.
:::

:::solution
```python
def iddfs(start, is_goal, successors, max_depth):
    def dls(path, limit):
        state = path[-1]
        if is_goal(state):
            return list(path)
        if limit == 0:
            return None
        for t in successors(state):
            if t in path:
                continue
            path.append(t)
            found = dls(path, limit - 1)
            path.pop()
            if found is not None:
                return found
        return None

    for limit in range(max_depth + 1):
        found = dls([start], limit)
        if found is not None:
            return found
    return None
```
Each iteration is a depth-limited DFS that remembers only the current path, so memory stays
$O(bd)$. Because limits grow one at a time, the first solution found is a shallowest one. The
last test runs on an *infinite* state space (every number has two successors), where plain DFS
would run forever down the `s + 1` branch; IDS finds `1 -> 2 -> 4 -> 5 -> 10` in four steps.
Checking `t in path` on a list costs $O(d)$, which is fine for short paths; a set kept alongside
the list makes it $O(1)$.
:::
:::

:::exercise [hard] Meet in the middle
Write `bidirectional_distance(start, goal, neighbours)` for an undirected graph with unit costs:
return the length of a shortest path, or `-1` if there is none. Search from both ends, each step
expanding one **whole layer** of the side with the smaller frontier.

```python starter
def bidirectional_distance(start, goal, neighbours):
    # your code here
    pass
```

```python tests
from collections import deque
def plain_bfs(s, t, nb):
    dist = {s: 0}; q = deque([s])
    while q:
        u = q.popleft()
        if u == t: return dist[u]
        for v in nb(u):
            if v not in dist:
                dist[v] = dist[u] + 1; q.append(v)
    return -1

grid = lambda p: [(p[0] + dx, p[1] + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if 0 <= p[0] + dx < 6 and 0 <= p[1] + dy < 6]
assert bidirectional_distance((0, 0), (5, 5), grid) == 10
assert bidirectional_distance((2, 3), (2, 3), grid) == 0
cycle = lambda v: [(v + 1) % 7, (v - 1) % 7]
assert bidirectional_distance(0, 3, cycle) == 3
assert bidirectional_distance(0, 4, cycle) == 3
split = {1: [2], 2: [1], 3: [4], 4: [3]}
assert bidirectional_distance(1, 4, lambda v: split[v]) == -1
tri = {0: [1, 2], 1: [0, 3], 2: [0, 4], 3: [1, 5], 4: [2, 5], 5: [3, 4, 6], 6: [5]}
for a in tri:
    for b in tri:
        assert bidirectional_distance(a, b, lambda v: tri[v]) == plain_bfs(a, b, lambda v: tri[v]), (a, b)
```

:::hint
Keep two distance dictionaries, `df` and `db`, and two frontiers (lists of the current layer).
After expanding a whole layer on one side, look at every newly discovered vertex that the other
side has also reached, and take the minimum of `df[v] + db[v]` over them. Stopping at the first
meeting vertex you happen to find, before finishing the layer, can give a wrong answer.
:::

:::solution
```python
def bidirectional_distance(start, goal, neighbours):
    if start == goal:
        return 0
    df, db = {start: 0}, {goal: 0}
    front_f, front_b = [start], [goal]
    while front_f and front_b:
        if len(front_f) <= len(front_b):
            front, dist, other = front_f, df, db
        else:
            front, dist, other = front_b, db, df
        new = []
        best = None
        for u in front:
            for v in neighbours(u):
                if v not in dist:
                    dist[v] = dist[u] + 1
                    new.append(v)
                    if v in other:
                        total = dist[v] + other[v]
                        if best is None or total < best:
                            best = total
        if best is not None:
            return best
        if front is front_f:
            front_f = new
        else:
            front_b = new
    return -1
```
Each side is an ordinary BFS run one layer at a time, so `df` and `db` hold true distances from
the start and from the goal. When a layer of one side touches vertices already reached by the
other, every shortest path has been accounted for by one of these touching vertices, so the
minimum of `df[v] + db[v]` over the whole layer is the answer. Expanding the smaller frontier
keeps both searches near depth $d/2$, giving about $2b^{d/2}$ work instead of $b^d$. If either
frontier empties, the two components never meet and there is no path.
:::
:::

:::summary
- Search builds a **tree of nodes** (state, parent, action, path cost) over an implicitly defined state space; the **frontier** holds generated but unexpanded nodes, and a **reached** table avoids redundant paths.
- The strategies differ only in which node leaves the frontier: FIFO gives **BFS**, lowest $g$ gives **uniform-cost search**, LIFO gives **DFS**.
- BFS is complete and optimal for unit costs but needs $O(b^d)$ time *and* memory; memory runs out first.
- Uniform-cost search (Dijkstra on the fly) is optimal for positive costs; it must test for the goal when a node is **expanded**, not generated.
- DFS uses only $O(bm)$ memory but is neither complete nor optimal; **iterative deepening** repeats depth-limited DFS with growing limits and gets BFS's guarantees with DFS's memory, at a small extra cost.
- An invariant (such as the 8-puzzle's inversion parity) can prove a problem unsolvable without any search.
:::
