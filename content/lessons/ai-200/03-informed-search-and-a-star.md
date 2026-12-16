---
title: "Informed search and A*"
minutes: 80
objectives:
  - "Use a heuristic function to guide search, and explain why greedy best-first search is fast but not optimal"
  - "Implement A* search with $f(n) = g(n) + h(n)$ and trace it by hand"
  - "Define admissible and consistent heuristics and explain why they make A* optimal"
  - "Design heuristics by relaxing a problem, compare them by dominance and the effective branching factor"
  - "Trade optimality for speed with weighted A* and save memory with IDA*"
---

From Arad, uniform-cost search on the Romania map spent its first moves driving *away* from
Bucharest, towards Zerind and Timisoara, simply because those roads were short. No human would
do that: a glance at the map shows that Bucharest lies to the south-east. That glance is extra
knowledge about the problem, beyond its rules, and search that uses it is called **informed**
(or **heuristic**) search. The best-known informed algorithm, A*, was published in 1968 by Peter
Hart, Nils Nilsson and Bertram Raphael for the robot Shakey at the Stanford Research Institute.
More than half a century later it still plans paths for game characters, warehouse robots and
the route planner on your phone. In this lesson you will build it, prove why it finds optimal
answers, and learn the craft that makes it fast: inventing good heuristics.

## Heuristics and greedy best-first search

A **heuristic function** $h(n)$ estimates the cost of the cheapest path from the state of node
$n$ to a goal. It is computed from the state alone, without searching. For route finding, a
natural heuristic is the **straight-line distance** $h_{\text{SLD}}$ to the destination: no road
can be shorter than a straight line. Here are the straight-line distances to Bucharest (in km)
from Russell and Norvig:

| City | $h_{\text{SLD}}$ | City | $h_{\text{SLD}}$ | City | $h_{\text{SLD}}$ |
|---|---|---|---|---|---|
| Arad | 366 | Hirsova | 151 | Pitesti | 100 |
| Bucharest | 0 | Iasi | 226 | Rimnicu Vilcea | 193 |
| Craiova | 160 | Lugoj | 244 | Sibiu | 253 |
| Drobeta | 242 | Mehadia | 241 | Timisoara | 329 |
| Eforie | 161 | Neamt | 234 | Urziceni | 80 |
| Fagaras | 176 | Oradea | 380 | Vaslui | 199 |
| Giurgiu | 77 | | | Zerind | 374 |

The simplest way to use a heuristic is **greedy best-first search**: always expand the node that
*looks* closest to the goal, the one with the smallest $h(n)$.

```python run
import heapq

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
SLD = {"Arad": 366, "Bucharest": 0, "Craiova": 160, "Drobeta": 242, "Eforie": 161,
       "Fagaras": 176, "Giurgiu": 77, "Hirsova": 151, "Iasi": 226, "Lugoj": 244,
       "Mehadia": 241, "Neamt": 234, "Oradea": 380, "Pitesti": 100, "Rimnicu Vilcea": 193,
       "Sibiu": 253, "Timisoara": 329, "Urziceni": 80, "Vaslui": 199, "Zerind": 374}

def greedy(start, goal):
    parent = {start: None}
    g = {start: 0}
    frontier = [(SLD[start], start)]
    expanded = []
    while frontier:
        _, s = heapq.heappop(frontier)
        expanded.append(s)
        if s == goal:
            path = []
            while s is not None:
                path.append(s); s = parent[s]
            return g[goal], path[::-1], expanded
        for t, km in graph[s]:
            if t not in parent:
                parent[t] = s
                g[t] = g[s] + km
                heapq.heappush(frontier, (SLD[t], t))

cost, path, expanded = greedy("Arad", "Bucharest")
print("expanded:", expanded)
print("route:", " -> ".join(path), "=", cost, "km")
```

Greedy search goes straight for the goal and expands only four nodes, but its route is 450 km,
not the optimal 418. Leaving Sibiu, Fagaras *looks* closer (176 km) than Rimnicu Vilcea (193 km),
and greedy search never looks back at what the route has already cost. In general it is
**neither optimal nor**, as tree-like search, **complete**: going from Iasi to Fagaras it would
oscillate between Iasi and Neamt, which looks closer but is a dead end. With a reached set it is
complete in finite spaces, and with a good heuristic it can be very fast, but it gives no
guarantee about quality.

## A* search

**A\* search** (pronounced "A-star") combines the two pieces of information that uniform-cost
and greedy search use separately:

$$f(n) = g(n) + h(n),$$

where $g(n)$ is the cost of the path so far and $h(n)$ the estimated cost still to go. So $f(n)$
estimates the cost of the cheapest solution *through* $n$. A* expands the node with the lowest
$f$. It is uniform-cost search with the priority changed from $g$ to $g + h$, so the code is
almost identical:

```python run
import heapq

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
SLD = {"Arad": 366, "Bucharest": 0, "Craiova": 160, "Drobeta": 242, "Eforie": 161,
       "Fagaras": 176, "Giurgiu": 77, "Hirsova": 151, "Iasi": 226, "Lugoj": 244,
       "Mehadia": 241, "Neamt": 234, "Oradea": 380, "Pitesti": 100, "Rimnicu Vilcea": 193,
       "Sibiu": 253, "Timisoara": 329, "Urziceni": 80, "Vaslui": 199, "Zerind": 374}

def astar(start, goal, h):
    g = {start: 0}
    parent = {start: None}
    frontier = [(h[start], start)]
    while frontier:
        f, s = heapq.heappop(frontier)
        if f > g[s] + h[s]:
            continue                                   # stale entry
        print(f"expand {s:15s} g={g[s]:3d}  h={h[s]:3d}  f={f}")
        if s == goal:
            path = []
            while s is not None:
                path.append(s); s = parent[s]
            return g[goal], path[::-1]
        for t, km in graph[s]:
            if t not in g or g[s] + km < g[t]:
                g[t] = g[s] + km
                parent[t] = s
                heapq.heappush(frontier, (g[t] + h[t], t))

cost, path = astar("Arad", "Bucharest", SLD)
print("route:", " -> ".join(path), "=", cost, "km")
```

A* expands six nodes, every one of them on or next to the optimal route, and returns 418 km.
Compare that with the thirteen expansions of uniform-cost search in lesson 2.

:::example Tracing A* by hand
**Problem.** Trace A* from Arad to Bucharest and explain the moment it "changes its mind".

**Plan.** Keep the frontier with $f = g + h$ for each node, and always expand the smallest $f$.

**Solution.**

1. Expand Arad: $f = 0 + 366 = 366$. Children: Sibiu $140 + 253 = 393$, Timisoara
   $118 + 329 = 447$, Zerind $75 + 374 = 449$.
2. Expand Sibiu (393). New: Fagaras $239 + 176 = 415$, Rimnicu Vilcea $220 + 193 = 413$,
   Oradea $291 + 380 = 671$ (and Arad again at $280 + 366$, worse than its old $g = 0$, so
   ignored).
3. Expand Rimnicu Vilcea (413). New: Pitesti $317 + 100 = 417$, Craiova $366 + 160 = 526$.
4. Expand Fagaras (415). New: Bucharest $450 + 0 = 450$. A goal is on the frontier, but A* does
   not stop: Pitesti has $f = 417 < 450$.
5. Expand Pitesti (417). Bucharest via Pitesti: $g = 418$, $f = 418 < 450$, so its entry is
   improved.
6. Expand Bucharest (418), the cheapest node. Stop.

**Check.** The trace matches the program's output, and 418 km agrees with uniform-cost search.
The key moment is step 4: Fagaras looked promising, but once its route to Bucharest was known to
cost 450, the cheaper estimate through Pitesti took over. Greedy search had no $g$ term and so
never noticed.
:::

## Why A* is optimal: admissible and consistent heuristics

A* is not optimal with just any heuristic. Two properties matter.

:::definition Admissible and consistent heuristics
A heuristic is **admissible** if it never overestimates: $h(n) \le h^*(n)$ for every node, where
$h^*(n)$ is the true cost of the cheapest path from $n$ to a goal.

A heuristic is **consistent** (or **monotone**) if, for every node $n$ and every successor $n'$
reached by an action of cost $c(n, a, n')$,

$$h(n) \le c(n, a, n') + h(n'),$$

and $h(\text{goal}) = 0$. This is a **triangle inequality**: the estimate from $n$ can be no
larger than the cost of a step plus the estimate from where that step leads.
:::

Straight-line distance is both: the straight line is the shortest route of all, and moving to a
neighbouring city cannot shorten the straight line by more than the length of the road.

:::theorem A* is optimal
If $h$ is admissible, A* tree-like search returns an optimal solution. If $h$ is consistent,
A* graph search (with a reached table) returns an optimal solution and never needs to re-expand
a state.
:::

:::proof
*Admissible case.* Let $C^*$ be the optimal cost and suppose A* is about to return a goal node
$G_2$ with $g(G_2) > C^*$. Take any optimal path. Some node $n$ on it is on the frontier (the
start was, and each expansion puts the next node of the path there). Because $h$ is admissible
and $n$ lies on an optimal path,
$f(n) = g(n) + h(n) \le g(n) + h^*(n) = C^*$. But $f(G_2) = g(G_2) + 0 > C^*$, so
$f(n) < f(G_2)$ and A* would expand $n$ before $G_2$. Repeating the argument, the whole optimal
path is expanded before $G_2$ is chosen: contradiction.

*Consistent case.* Along any path, if $n'$ follows $n$, then
$f(n') = g(n) + c + h(n') \ge g(n) + h(n) = f(n)$, so $f$ never decreases along a path. Hence
A* expands nodes in non-decreasing order of $f$, and the first time it expands a state, it has
found the cheapest path to it (any other path would reach it with an $f$ at least as large).
So no state is ever re-expanded, and the first goal expanded is optimal.
:::

Every consistent heuristic is admissible (sum the inequality along an optimal path), but not the
other way round. With an admissible but inconsistent heuristic, graph-search A* is still optimal
provided it re-opens a state whenever it finds a cheaper path to it; the code above does exactly
that, because it compares the new $g$ with the stored one.

There is a beautiful geometric picture of consistent A*. Because $f$ never decreases, A*
explores in **contours** of increasing $f$, like the rings of a contour map. Uniform-cost search
($h = 0$) draws circles around the start; a good heuristic stretches the contours towards the
goal. A* expands every node with $f(n) < C^*$ and none with $f(n) > C^*$, which makes it
**optimally efficient**: among algorithms that extend paths from the start and use the same
heuristic, none is guaranteed to expand fewer nodes.

## Designing heuristics

Where do heuristics come from? The most reliable recipe is **relaxation**: remove some of the
problem's rules. A **relaxed problem** has more actions available, so its optimal cost can only
be lower or equal, and that cost is therefore an admissible heuristic for the original. (It is
also consistent, because it is an exact distance in the relaxed problem, and exact distances
obey the triangle inequality.)

The 8-puzzle rule is: *a tile can move from square A to square B if A is adjacent to B and B is
blank.* Relax it in two ways:

- Drop both conditions (a tile can jump anywhere): each misplaced tile needs one move, so the
  number of **misplaced tiles** $h_1$ is admissible.
- Drop only "B is blank" (tiles can slide through each other): each tile needs as many moves as
  its distance in rows plus columns from its goal square. The sum of these **Manhattan
  distances** $h_2$ is admissible.

Since $h_2(n) \ge h_1(n)$ for every state, we say $h_2$ **dominates** $h_1$. A dominating
admissible heuristic is always at least as good: A* expands every node with $f(n) < C^*$, that
is, every node with $h(n) < C^* - g(n)$, and a larger $h$ satisfies this for fewer nodes. To
compare heuristics with one number, use the **effective branching factor** $b^*$: if A* generated
$N$ nodes for a solution at depth $d$, $b^*$ is the branching factor a uniform tree of depth $d$
would need to contain $N + 1$ nodes,

$$N + 1 = 1 + b^* + (b^*)^2 + \dots + (b^*)^d.$$

A $b^*$ close to 1 means the search went almost straight to the goal.

```python run
import heapq, itertools

GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 0)

def neighbours(s):
    i = s.index(0); r, c = divmod(i, 3)
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < 3 and 0 <= nc < 3:
            j = 3 * nr + nc
            t = list(s); t[i], t[j] = t[j], t[i]
            yield tuple(t)

def h0(s):                       # no information: A* becomes uniform-cost search
    return 0

def h1(s):                       # misplaced tiles
    return sum(1 for i, t in enumerate(s) if t != 0 and t != GOAL[i])

def h2(s):                       # Manhattan distance (tile t belongs at index t - 1)
    return sum(abs(i // 3 - (t - 1) // 3) + abs(i % 3 - (t - 1) % 3)
               for i, t in enumerate(s) if t != 0)

def astar(start, h):
    tie = itertools.count()      # breaks ties between equal f values without comparing states
    g = {start: 0}
    frontier = [(h(start), next(tie), start)]
    closed = set()
    while frontier:
        f, _, s = heapq.heappop(frontier)
        if s in closed:
            continue
        closed.add(s)
        if s == GOAL:
            return g[s], len(closed)
        for t in neighbours(s):
            if t not in g or g[s] + 1 < g[t]:
                g[t] = g[s] + 1
                heapq.heappush(frontier, (g[t] + h(t), next(tie), t))

def branching_factor(N, d):
    lo, hi = 1.0, float(N)
    for _ in range(60):                       # bisection on b*
        mid = (lo + hi) / 2
        if sum(mid**k for k in range(d + 1)) < N + 1:
            lo = mid
        else:
            hi = mid
    return lo

print(" d |  h0 nodes   b* |  h1 nodes   b* |  h2 nodes   b*")
for start in [(1, 3, 6, 5, 0, 2, 4, 7, 8), (8, 1, 3, 2, 7, 5, 0, 4, 6),
              (2, 3, 8, 5, 1, 6, 0, 4, 7), (0, 1, 4, 7, 2, 8, 5, 3, 6)]:
    row = []
    for h in (h0, h1, h2):
        d, n = astar(start, h)
        row.append(f"{n:9d} {branching_factor(n, d):4.2f}")
    print(f"{d:2d} | " + " | ".join(row))
```

All three find the same optimal lengths, but the work differs enormously. At depth 20,
uniform-cost search expands tens of thousands of states, misplaced tiles a few thousand, and
Manhattan distance a few hundred. That is the whole value of a heuristic: it changes nothing about
the answer and everything about the cost.

You can also combine heuristics. If $h_a, \dots, h_k$ are all admissible and none dominates the
others, $h(n) = \max(h_a(n), \dots, h_k(n))$ is admissible and dominates each of them. Other
sources of heuristics include **pattern databases** (precompute the exact cost of solving a
subproblem, such as placing tiles 1 to 4, for every arrangement, and look it up) and **learning**
a heuristic from solved examples, though a learnt heuristic is rarely guaranteed admissible.

:::example A heuristic for grid path-finding
**Problem.** A game character moves on a grid with walls, one step up, down, left or right at
cost 1. Choose an admissible heuristic, run A*, and compare its work with uniform-cost search.

**Plan.** Relax the problem by removing the walls. Without walls, the cost from $(r, c)$ to the
goal $(r_g, c_g)$ is exactly the Manhattan distance $|r - r_g| + |c - c_g|$. Run A* with this
heuristic and with $h = 0$.

**Solution.**

```python run
import heapq

MAP = ["....................",
       "....######..........",
       ".........#..........",
       ".S.......#.......G..",
       ".........#..........",
       "....######..........",
       "...................."]
rows, cols = len(MAP), len(MAP[0])
start = next((r, c) for r in range(rows) for c in range(cols) if MAP[r][c] == "S")
goal = next((r, c) for r in range(rows) for c in range(cols) if MAP[r][c] == "G")

def astar(h):
    g = {start: 0}; parent = {start: None}
    frontier = [(h(start), 0, start)]
    closed = set()
    while frontier:
        f, _, s = heapq.heappop(frontier)
        if s in closed:
            continue
        closed.add(s)
        if s == goal:
            break
        r, c = s
        for t in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= t[0] < rows and 0 <= t[1] < cols and MAP[t[0]][t[1]] != "#":
                if t not in g or g[s] + 1 < g[t]:
                    g[t] = g[s] + 1; parent[t] = s
                    heapq.heappush(frontier, (g[t] + h(t), -g[t], t))   # ties: prefer deeper
    path, s = [], goal
    while s is not None:
        path.append(s); s = parent[s]
    return g[goal], closed, path

manhattan = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1])
for name, h in (("uniform-cost", lambda p: 0), ("A* Manhattan", manhattan)):
    cost, closed, path = astar(h)
    print(f"{name}: cost {cost}, expanded {len(closed)} of {rows * cols} cells")

grid = [list(row) for row in MAP]
for r, c in closed:
    if grid[r][c] == ".": grid[r][c] = ","        # expanded cells
for r, c in path[1:-1]:
    grid[r][c] = "*"                               # the path
print("\n".join("".join(row) for row in grid))
```

1. Manhattan distance ignores walls, so it never overestimates: it is admissible, and consistent,
   because one step changes it by exactly 1.
2. Both searches find the same optimal cost.
3. Uniform-cost search floods the grid in all directions; A* expands far fewer cells, mostly
   those that must be checked to get round the wall (marked `,`), and then heads for the goal.

**Check.** The path printed with `*` goes round the end of the wall, and its length equals the
reported cost. The wall makes the heuristic too optimistic near `S` (it points straight through
the wall), which is why A* still expands the pocket behind it. A heuristic can be admissible and
still only as informative as the relaxation behind it.
:::

## Trading optimality for speed and memory

A* has the same weakness as BFS: it keeps every generated node in memory, and for hard problems
it runs out of memory long before it runs out of time. Two families of variants respond.

**Weighted A\*** uses $f(n) = g(n) + w\,h(n)$ with $w > 1$. Inflating the heuristic makes the
search greedier: it expands far fewer nodes, but may return a worse solution. If $h$ is
admissible, the cost found is at most $w$ times the optimal cost, so you control the trade-off.

```python run
import heapq, itertools

GOAL = (1, 2, 3, 4, 5, 6, 7, 8, 0)

def neighbours(s):
    i = s.index(0); r, c = divmod(i, 3)
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < 3 and 0 <= nc < 3:
            j = 3 * nr + nc
            t = list(s); t[i], t[j] = t[j], t[i]
            yield tuple(t)

def h2(s):
    return sum(abs(i // 3 - (t - 1) // 3) + abs(i % 3 - (t - 1) % 3)
               for i, t in enumerate(s) if t != 0)

def weighted_astar(start, w):
    tie = itertools.count()
    g = {start: 0}
    frontier = [(w * h2(start), next(tie), start)]
    closed = set()
    while frontier:
        _, _, s = heapq.heappop(frontier)
        if s in closed:
            continue
        closed.add(s)
        if s == GOAL:
            return g[s], len(closed)
        for t in neighbours(s):
            if t not in g or g[s] + 1 < g[t]:
                g[t] = g[s] + 1
                heapq.heappush(frontier, (g[t] + w * h2(t), next(tie), t))

hardest = (8, 6, 7, 2, 5, 4, 3, 0, 1)      # one of the two 8-puzzles that need 31 moves
for w in (1, 1.5, 2, 5):
    cost, expanded = weighted_astar(hardest, w)
    print(f"w = {w}: solution {cost} moves (bound {w * 31:.0f}), expanded {expanded}")
```

With $w = 1.5$ and even $w = 2$ the solution is still optimal here, while the search is about
twenty and fifty times cheaper; with $w = 5$ it is cheaper still, but the solution is 45 moves
instead of 31. The guarantee is only a bound: weighted A* *may* lose up to a factor $w$, and
often loses much less. Variants of weighted A*
are the workhorses of robot motion planning and game path-finding, where a good answer *now*
beats a perfect answer later.

**Iterative-deepening A\* (IDA\*)** does for A* what iterative deepening did for BFS. It runs a
depth-first search that cuts off any node whose $f$ exceeds a threshold, starting with the
threshold $h(\text{start})$. If no goal is found, the next threshold is the smallest $f$ that
exceeded the old one. Memory is linear in the solution depth, and with an admissible heuristic
the answer is optimal. IDA* (Richard Korf, 1985) was the first algorithm to solve random
instances of the 15-puzzle optimally; you will write it in the exercises. Other memory-bounded
variants, such as **recursive best-first search** and **SMA\***, keep a little more memory to
avoid IDA*'s repeated work.

:::warning Common mistakes
1. **Using an inadmissible heuristic and expecting optimal answers.** A heuristic that sometimes
   overestimates (say, "number of misplaced tiles times 2") can make A* skip the optimal path.
   Check admissibility by asking which relaxed problem the heuristic solves.
2. **Stopping when the goal is generated.** As with uniform-cost search, A* is optimal only if it
   stops when the goal is *removed* from the frontier (step 4 of the trace).
3. **Counting the blank in the 8-puzzle heuristics.** Including the blank in misplaced tiles or
   Manhattan distance can overestimate (a single slide moves the blank *and* a tile) and breaks
   admissibility. Sum over tiles 1 to 8 only.
4. **Comparing states in the heap.** If two entries have equal $f$, Python compares the next
   tuple element. Put a counter between $f$ and the state, as in `(f, next(tie), state)`, so
   unorderable states never get compared and ties are broken predictably.
5. **Believing a bigger heuristic is always better.** Bigger is better only among *admissible*
   heuristics. The perfect heuristic $h^*$ would make search trivial, but computing it is as hard
   as the original problem; a heuristic must also be cheap to evaluate.
6. **Forgetting that $h$ must be 0 at the goal.** A consistent heuristic needs
   $h(\text{goal}) = 0$; otherwise $f$ at the goal is inflated and correct paths look worse.
:::

:::quiz Quick check
- q: "Greedy best-first search from Arad expands Sibiu and then chooses Fagaras rather than Rimnicu Vilcea. Why?"
  options: ["Fagaras has the smaller path cost $g$", "Fagaras has the smaller heuristic $h$ (176 km against 193 km)", "Fagaras has the smaller $f = g + h$", "Fagaras is alphabetically first"]
  answer: B
  solution: |
    1. Greedy best-first search orders the frontier by $h(n)$ alone.
    2. $h(\text{Fagaras}) = 176 < h(\text{Rimnicu Vilcea}) = 193$, so it picks Fagaras: **B**.
    3. A is false: Fagaras costs 239 from Arad, Rimnicu Vilcea 220. C is false too: their $f$ values are 415 and 413, which is why A* chooses Rimnicu Vilcea first. D is irrelevant.
- q: "Which of these heuristics for the 8-puzzle are admissible? Select all that apply."
  type: multi
  options: ["Number of misplaced tiles (not counting the blank)", "Sum of Manhattan distances of the tiles", "Twice the sum of Manhattan distances", "The maximum of misplaced tiles and Manhattan distance"]
  answer: [A, B, D]
  solution: |
    1. A is the exact cost of a relaxed problem where tiles jump anywhere: admissible.
    2. B is the exact cost of a relaxed problem where tiles slide through each other: admissible.
    3. C can overestimate: a state one move from the goal has Manhattan sum 1, so C gives 2 > 1. Not admissible.
    4. D: the maximum of admissible heuristics is admissible, because each is at most $h^*$.
    5. So the answer is **A, B and D**.
- q: "A heuristic satisfies $h(n) \\le c(n, a, n') + h(n')$ for every edge and $h(\\text{goal}) = 0$. Which statement follows?"
  options: ["Along any path, $f = g + h$ never decreases", "A* will expand exactly one node per depth", "The heuristic is exact: $h = h^*$", "Greedy search becomes optimal"]
  answer: A
  solution: |
    1. That inequality is the definition of a **consistent** heuristic.
    2. For a successor $n'$ of $n$: $f(n') = g(n) + c + h(n') \ge g(n) + h(n) = f(n)$. So $f$ never decreases along a path: **A**.
    3. B would need a perfect heuristic; C is false (the zero heuristic is consistent but not exact); D is false because greedy search ignores $g$, so consistency of $h$ does not save it.
- q: "A* expanded $N = 52$ nodes to find a solution at depth $d = 5$. What is the effective branching factor, approximately?"
  options: ["1.92", "2.80", "10.4", "1.05"]
  answer: A
  solution: |
    1. Solve $1 + b + b^2 + b^3 + b^4 + b^5 = 53$.
    2. Try $b = 2$: $1 + 2 + 4 + 8 + 16 + 32 = 63$, a little too big. Try $b = 1.9$: about $1 + 1.9 + 3.61 + 6.86 + 13.03 + 24.76 = 51.2$, a little too small.
    3. So $b^*$ is just above 1.9, about **1.92**: A. The other values give totals far from 53 (2.8 gives about 270; 10.4 is just 52/5; 1.05 gives about 6.8).
:::

## Exercises

:::exercise [easy] Manhattan distance
Write `manhattan(state)` for the 8-puzzle: `state` is a tuple of 9 numbers read row by row, `0`
is the blank, and the goal is `(1, 2, 3, 4, 5, 6, 7, 8, 0)`. Return the sum of the tiles'
Manhattan distances to their goal squares, not counting the blank.

```python starter
def manhattan(state):
    # your code here
    pass
```

```python tests
assert manhattan((1, 2, 3, 4, 5, 6, 7, 8, 0)) == 0
assert manhattan((1, 2, 3, 4, 5, 6, 7, 0, 8)) == 1
assert manhattan((0, 1, 2, 3, 4, 5, 6, 7, 8)) == 12, manhattan((0, 1, 2, 3, 4, 5, 6, 7, 8))
assert manhattan((8, 6, 7, 2, 5, 4, 3, 0, 1)) == 21
```

:::solution
```python
def manhattan(state):
    total = 0
    for index, tile in enumerate(state):
        if tile == 0:
            continue
        goal_index = tile - 1
        total += abs(index // 3 - goal_index // 3) + abs(index % 3 - goal_index % 3)
    return total
```
In the goal, tile $t$ sits at index $t - 1$. Integer division by 3 gives the row and the
remainder gives the column. The blank is skipped, because counting it could overestimate.
For the hardest puzzle the heuristic says 21 while the true cost is 31: admissible, but far from
perfect.
:::
:::

:::exercise [easy] Is it admissible?
Write `is_admissible(h, true_cost)`, where both arguments are dictionaries from states to numbers
(`true_cost[s]` is $h^*(s)$). Return `True` if `h` never overestimates.

```python starter
def is_admissible(h, true_cost):
    # your code here
    pass
```

```python tests
true = {"A": 7, "B": 4, "C": 2, "G": 0}
assert is_admissible({"A": 5, "B": 4, "C": 0, "G": 0}, true) is True
assert is_admissible({"A": 5, "B": 5, "C": 0, "G": 0}, true) is False, "B is overestimated"
assert is_admissible({s: 0 for s in true}, true) is True, "h = 0 is always admissible"
assert is_admissible(dict(true), true) is True, "the perfect heuristic is admissible"
```

:::solution
```python
def is_admissible(h, true_cost):
    return all(h[s] <= true_cost[s] for s in true_cost)
```
Admissibility is a promise about every state, so one overestimate is enough to break it. The
zero heuristic and the perfect heuristic $h^*$ are the two extremes of admissible heuristics; the
useful ones lie in between, as close to $h^*$ as you can afford to compute.
:::
:::

:::exercise [medium] Check consistency
Write `is_consistent(graph, h, goals)`. `graph` maps each state to a list of `(successor, cost)`
pairs, `h` maps states to estimates, and `goals` is a set of goal states. Return `True` if
$h(g) = 0$ for every goal and $h(n) \le c + h(n')$ for every edge.

```python starter
def is_consistent(graph, h, goals):
    # your code here
    pass
```

```python tests
g = {"S": [("A", 2), ("B", 1)], "A": [("G", 2)], "B": [("A", 1), ("G", 5)], "G": []}
assert is_consistent(g, {"S": 3, "A": 2, "B": 3, "G": 0}, {"G"}) is True
assert is_consistent(g, {"S": 3, "A": 1, "B": 3, "G": 0}, {"G"}) is False, "B -> A: 3 > 1 + 1"
assert is_consistent(g, {"S": 0, "A": 0, "B": 0, "G": 1}, {"G"}) is False, "h(goal) must be 0"
assert is_consistent(g, {s: 0 for s in g}, {"G"}) is True
```

:::hint
Two checks: a loop over goals, and a double loop over every state and each of its outgoing edges.
:::

:::solution
```python
def is_consistent(graph, h, goals):
    if any(h[g] != 0 for g in goals):
        return False
    for n, edges in graph.items():
        for n2, cost in edges:
            if h[n] > cost + h[n2]:
                return False
    return True
```
In the second test, $h(B) = 3$ but $B$ can reach $A$ for 1 and $h(A) = 1$, so $h$ claims that $B$
is further from the goal than "one step plus the estimate from $A$": the triangle inequality
fails. That heuristic is still *admissible* ($h^*(B) = 3$), which shows that admissible does not
imply consistent.
:::
:::

:::exercise [medium] A* on a grid
Write `grid_astar(maze)` for a maze of strings (`#` wall, `S` start, `G` goal, anything else is
floor; moves up, down, left, right at cost 1). Return `(cost, expanded)`: the optimal path cost
and the number of cells expanded, or `(None, expanded)` if the goal is unreachable. Use the
Manhattan distance as the heuristic.

```python starter
import heapq

def grid_astar(maze):
    # your code here
    pass
```

```python tests
m = ["S..#.....",
     ".#.#.###.",
     ".#...#...",
     ".####.#.#",
     "......#.G"]
cost, expanded = grid_astar(m)
assert cost == 18, cost
assert expanded <= 30, "there are only 30 floor cells; expand each at most once"
assert grid_astar(["S#G"])[0] is None
assert grid_astar(["SG"])[0] == 1
open_grid = ["S" + "." * 18 + "G"]
c, e = grid_astar(open_grid)
assert c == 19 and e == 20, (c, e)
```

:::hint
Copy the structure of the grid example: a heap of `(f, tiebreak, cell)`, a dictionary `g`, and a
`closed` set of expanded cells. Return `len(closed)` as the expansion count.
:::

:::solution
```python
import heapq

def grid_astar(maze):
    rows, cols = len(maze), len(maze[0])
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    start = next(p for p in cells if maze[p[0]][p[1]] == "S")
    goal = next(p for p in cells if maze[p[0]][p[1]] == "G")
    h = lambda p: abs(p[0] - goal[0]) + abs(p[1] - goal[1])
    g = {start: 0}
    frontier = [(h(start), 0, start)]
    closed = set()
    while frontier:
        f, _, s = heapq.heappop(frontier)
        if s in closed:
            continue
        closed.add(s)
        if s == goal:
            return g[s], len(closed)
        r, c = s
        for t in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= t[0] < rows and 0 <= t[1] < cols and maze[t[0]][t[1]] != "#":
                if t not in g or g[s] + 1 < g[t]:
                    g[t] = g[s] + 1
                    heapq.heappush(frontier, (g[t] + h(t), -g[t], t))
    return None, len(closed)
```
Breaking ties in favour of larger $g$ (the `-g[t]` entry) makes A* push on along a promising path
instead of expanding every cell with the same $f$, which is why the open corridor costs exactly
20 expansions. In the first maze the route has to wind up to the top row and back down through
the gaps, which is why the cost is 18 although the Manhattan distance is only 12; the heuristic
is admissible but optimistic, so A* still has to look at most of this small maze. Closing a cell
twice is prevented by the `closed` set, which is why the count can never exceed the number of
floor cells.
:::
:::

:::exercise [hard] Effective branching factor
Write `effective_branching_factor(N, d)` returning $b^*$ with
$N + 1 = 1 + b^* + \dots + (b^*)^d$, accurate to 4 decimal places. Assume $N \ge d \ge 1$.

```python starter
def effective_branching_factor(N, d):
    # your code here
    pass
```

```python tests
assert abs(effective_branching_factor(52, 5) - 1.9167) < 1e-3, effective_branching_factor(52, 5)
assert abs(effective_branching_factor(14, 3) - 2.0) < 1e-4
assert abs(effective_branching_factor(5, 5) - 1.0) < 1e-4, "a straight line: b* = 1"
assert abs(effective_branching_factor(110, 2) - 10.0) < 1e-4
```

:::hint
The left side $\sum_{k=0}^{d} b^k$ grows with $b$, so you can find the root by **bisection** on
$b$ between 1 and $N$: keep halving the interval, moving the end that is on the wrong side.
:::

:::solution
```python
def effective_branching_factor(N, d):
    def total(b):
        return sum(b**k for k in range(d + 1))
    lo, hi = 1.0, float(N)
    for _ in range(100):
        mid = (lo + hi) / 2
        if total(mid) < N + 1:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
```
At $b = 1$ the sum is $d + 1 \le N + 1$, and at $b = N$ it is at least $1 + N$, so the root lies
in $[1, N]$. The function is increasing, so bisection is guaranteed to converge; 100 halvings
shrink the interval far below the required accuracy. For $N = 14, d = 3$: $1 + 2 + 4 + 8 = 15$,
so $b^* = 2$ exactly. Because $b^*$ is fairly constant across problem sizes for a given
heuristic, a few small experiments predict how a heuristic will scale.
:::
:::

:::exercise [hard] IDA* for the 8-puzzle
Write `ida_star(start)` returning the optimal number of moves for an 8-puzzle `start` (goal
`(1, 2, 3, 4, 5, 6, 7, 8, 0)`), using **IDA\*** with the Manhattan distance. Use depth-first
search with an $f$ threshold; when a pass fails, raise the threshold to the smallest $f$ that
exceeded it. Do not use a table of visited states, only a check that you do not return to the
state you just came from.

```python starter
def ida_star(start):
    # your code here
    pass
```

```python tests
assert ida_star((1, 2, 3, 4, 5, 6, 7, 8, 0)) == 0
assert ida_star((1, 2, 3, 4, 5, 6, 7, 0, 8)) == 1
assert ida_star((1, 3, 6, 5, 0, 2, 4, 7, 8)) == 8
assert ida_star((8, 1, 3, 2, 7, 5, 0, 4, 6)) == 12
assert ida_star((2, 3, 8, 5, 1, 6, 0, 4, 7)) == 16
```

:::hint
Write a recursive `search(state, g, threshold, previous)` that returns either `"FOUND"` or the
smallest $f$ above the threshold that it saw. Compute `f = g + h(state)`; if `f > threshold`,
return `f`; if the state is the goal, return `"FOUND"`; otherwise recurse on each neighbour other
than `previous` and keep the minimum of the returned numbers.
:::

:::solution
```python
def ida_star(start):
    goal = (1, 2, 3, 4, 5, 6, 7, 8, 0)

    def h(s):
        return sum(abs(i // 3 - (t - 1) // 3) + abs(i % 3 - (t - 1) % 3)
                   for i, t in enumerate(s) if t != 0)

    def neighbours(s):
        i = s.index(0); r, c = divmod(i, 3)
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < 3 and 0 <= nc < 3:
                j = 3 * nr + nc
                t = list(s); t[i], t[j] = t[j], t[i]
                yield tuple(t)

    def search(s, g, threshold, previous):
        f = g + h(s)
        if f > threshold:
            return f
        if s == goal:
            return "FOUND"
        smallest = float("inf")
        for t in neighbours(s):
            if t == previous:
                continue
            result = search(t, g + 1, threshold, s)
            if result == "FOUND":
                return "FOUND"
            smallest = min(smallest, result)
        return smallest

    threshold = h(start)
    while True:
        result = search(start, 0, threshold, None)
        if result == "FOUND":
            return threshold
        threshold = result
```
Each pass is a depth-first search that prunes nodes with $f$ above the threshold, so memory is
just the recursion stack. Because the Manhattan heuristic is admissible and the threshold rises
to the *smallest* pruned $f$ each time, no solution cheaper than the current threshold can be
missed, so the threshold at which the goal is first found is the optimal cost. On the 8-puzzle the
threshold always rises by 2 (each move changes the Manhattan sum by exactly 1, and $g$ by 1, so
$f$ changes by 0 or 2), which keeps the number of passes small.
:::
:::

:::summary
- A **heuristic** $h(n)$ estimates the cost from $n$ to a goal using knowledge beyond the problem's rules; **greedy best-first search** follows $h$ alone and is fast but not optimal.
- **A\*** expands the node with the lowest $f(n) = g(n) + h(n)$, an estimate of the cheapest solution through $n$; it must stop when the goal is *expanded*.
- With an **admissible** heuristic ($h \le h^*$) A* is optimal; with a **consistent** one ($h(n) \le c + h(n')$) $f$ never decreases along a path and graph search never re-expands a state.
- Good heuristics come from **relaxed problems** (misplaced tiles, Manhattan distance, distance ignoring walls); a **dominating** admissible heuristic expands fewer nodes, and the **effective branching factor** measures the gain.
- **Weighted A\*** ($g + w h$) trades a bounded loss of quality (at most a factor $w$) for speed; **IDA\*** keeps A*'s optimality with memory linear in the depth.
:::
