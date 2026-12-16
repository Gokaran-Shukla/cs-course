---
title: "Maximum flow"
minutes: 90
objectives:
  - "Define flow networks, flows and cuts, and prove that every flow is at most every cut"
  - "Explain residual graphs and augmenting paths, and run the Ford-Fulkerson method by hand"
  - "Prove the max-flow min-cut theorem and read a minimum cut off the final residual graph"
  - "Implement Edmonds-Karp, explain its O(nm^2) bound, and check it against networkx"
---

In 1955 two analysts at the RAND Corporation, T. E. Harris and F. S. Ross, wrote a report
on the railway network of the Soviet Union and Eastern Europe. Every line had a capacity,
in tons per day. They asked two questions that turn out to be the same question. How many
tons per day can the network move from the Soviet heartland to the western border? And
what is the cheapest set of lines to cut so that nothing gets through at all? The answer
to the first is a **maximum flow**; the answer to the second is a **minimum cut**; and the
theorem of this lesson says the two numbers are always equal. Maximum flow is the first
"advanced" algorithm most people meet, and it is worth the effort: the next lesson shows
that matching students to projects, scheduling exams, deciding which teams are knocked out
of a league and segmenting images are all flow problems in disguise.

## Flow networks, flows and cuts

A **flow network** is a directed graph $G = (V, E)$ with two special vertices, a
**source** $s$ and a **sink** $t \ne s$, and a **capacity** $c(u, v) \ge 0$ on every edge.
Think of water pipes, roads or rail lines: capacity is how much can pass per unit time. We
write $n = |V|$ and $m = |E|$, as in dsa-232.

A **flow** assigns a number $f(u, v)$ to every edge so that two rules hold:

1. **Capacity constraint:** $0 \le f(u, v) \le c(u, v)$ on every edge.
2. **Flow conservation:** at every vertex $v$ other than $s$ and $t$, what flows in equals
   what flows out:
   $$\sum_{u} f(u, v) = \sum_{w} f(v, w).$$

The **value** of a flow, $|f|$, is the net amount leaving the source,
$|f| = \sum_w f(s, w) - \sum_u f(u, s)$. The **maximum flow problem** asks for a flow of
largest value.

Here is the network we will use all lesson. Six junctions, nine one-way lines, capacities
in trains per hour:

```text
               10              4
         s -----------> a -----------> c
         |            /   \            ^ \
      10 |         2 /     \ 8       6 |  \ 10
         v          v       v          |   v
         b ---------------> d ---------+   t
                   9         \             ^
                              \___________/
                                   10
```

| edge | s→a | s→b | a→b | a→c | a→d | b→d | d→c | c→t | d→t |
|---|---|---|---|---|---|---|---|---|---|
| capacity | 10 | 10 | 2 | 4 | 8 | 9 | 6 | 10 | 10 |

An **$s$-$t$ cut** $(S, T)$ splits the vertices into two groups with $s \in S$ and
$t \in T = V \setminus S$. Its **capacity** is the total capacity of edges going *from*
$S$ *to* $T$:
$$c(S, T) = \sum_{u \in S,\ v \in T} c(u, v).$$
Edges from $T$ back to $S$ do **not** count. A cut is a set of lines whose removal
disconnects $s$ from $t$; its capacity is the price of the sabotage. For example
$S = \{s\}$ has capacity $10 + 10 = 20$, and $S = \{s, a, b, c, d\}$ has capacity
$10 + 10 = 20$ too, but $S = \{s, b\}$ has capacity $c(s,a) + c(b,d) = 10 + 9 = 19$.

The first fact is that no flow can beat any cut. It needs a small lemma.

:::theorem Flow across a cut
For any flow $f$ and any $s$-$t$ cut $(S, T)$, the net flow across the cut equals the
value of the flow:
$$|f| = \sum_{u \in S,\ v \in T} f(u, v) - \sum_{u \in T,\ v \in S} f(u, v).$$
:::

:::proof
For each vertex $v$ write $\text{out}(v) - \text{in}(v)$ for the flow leaving minus the
flow entering it. This is $|f|$ at $s$ and $0$ at every other vertex of $S$ (by
conservation; $t \notin S$). So $\sum_{v \in S} (\text{out}(v) - \text{in}(v)) = |f|$. In
this sum, an edge with both ends in $S$ is counted once as "out" and once as "in", and
cancels. An edge from $S$ to $T$ is counted only as "out", and an edge from $T$ to $S$
only as "in". What remains is exactly the right-hand side.
:::

:::theorem Weak duality
For any flow $f$ and any $s$-$t$ cut $(S, T)$, $|f| \le c(S, T)$.
:::

:::proof
By the lemma, $|f| = \sum_{S \to T} f(u, v) - \sum_{T \to S} f(u, v)
\le \sum_{S \to T} f(u, v) \le \sum_{S \to T} c(u, v) = c(S, T)$, using $f \ge 0$ for the
first inequality and $f \le c$ for the second.
:::

So in our network no flow can exceed 19, the capacity of $\{s, b\}$. If we ever find a flow
of value 19, both the flow and the cut are proved optimal at once: each is a
**certificate** for the other. The rest of the lesson shows that such a matching pair
always exists, and how to find it.

## Residual graphs and augmenting paths

The obvious greedy idea is: find any path from $s$ to $t$ with spare capacity on every
edge, push as much as fits, and repeat. It fails. Take this little network, every capacity 1:

```text
      s ------> a ------> t
      |       /           ^
      |     /             |
      v   v               |
      b ------------------+       edges: s→a, s→b, a→b, a→t, b→t
```

If the greedy happens to send its first unit along $s \to a \to b \to t$, then $s \to a$,
$a \to b$ and $b \to t$ are full, and no path with spare capacity remains: it stops at
value 1. But the maximum is 2 ($s \to a \to t$ and $s \to b \to t$). The greedy made a bad
early choice and has no way to take it back.

The fix is to allow **undoing**. Given a flow $f$, the **residual capacity** of a pair
$(u, v)$ is how much more we could push from $u$ to $v$:

* along an edge $u \to v$ we can add up to $c(u, v) - f(u, v)$ more (a **forward** residual
  edge);
* against an edge $v \to u$ that carries flow, we can *cancel* up to $f(v, u)$ of it (a
  **backward** residual edge). Cancelling flow from $v$ to $u$ has the same effect on
  conservation as sending flow from $u$ to $v$.

The **residual graph** $G_f$ has an edge $u \to v$ wherever the residual capacity
$c_f(u, v)$ is positive. An **augmenting path** is a path from $s$ to $t$ in $G_f$. Its
**bottleneck** $b$ is the smallest residual capacity on it. **Augmenting** means: for
every edge of the path, add $b$ to the flow if it is a forward edge, or subtract $b$ if it
is a backward edge. The result is still a flow (each inner vertex of the path gains $b$
in and $b$ out), and its value is $b$ larger, because the path leaves $s$ once and never
returns.

In the little network, after the bad first unit the residual graph contains $s \to b$
(spare 1), the backward edge $b \to a$ (cancel the unit on $a \to b$) and $a \to t$ (spare 1).
The augmenting path $s \to b \to a \to t$ reroutes the flow, and we reach 2.

The **Ford-Fulkerson method** (L. R. Ford Jr. and D. R. Fulkerson, 1956) is just:

1. start with $f = 0$;
2. while $G_f$ has an augmenting path, augment along it;
3. return $f$.

:::note Storing the residual graph
You do not need to store $f$ and $c$ separately. Keep one number $r(u, v)$ per ordered
pair, starting at $r(u, v) = c(u, v)$ and $r(v, u) = 0$ for each edge. Augmenting by $b$
along $u \to v$ does $r(u, v) \mathrel{-}= b$ and $r(v, u) \mathrel{+}= b$. This one rule
handles forward and backward edges alike. The flow on an original edge is
$c(u, v) - r(u, v)$ when there is no edge $v \to u$ as well.
:::

:::example Ford-Fulkerson by hand
**Problem.** Find a maximum flow in the five-edge network above (every capacity 1), even
if the first augmenting path is the unlucky $s \to a \to b \to t$.

**Plan.** Keep the residual numbers $r$, find paths in the residual graph, augment, and
stop when $t$ is unreachable. Then exhibit a cut of equal capacity as a certificate.

**Solution.**

1. Start: $r(s,a) = r(s,b) = r(a,b) = r(a,t) = r(b,t) = 1$; all reverse entries are 0.
2. Augment along $s \to a \to b \to t$ by 1. Now $r(s,a) = r(a,b) = r(b,t) = 0$ and
   $r(a,s) = r(b,a) = r(t,b) = 1$. Value 1.
3. Search the residual graph from $s$: $s \to b$ has $r = 1$; from $b$, $b \to t$ is 0 but
   the backward edge $b \to a$ has $r = 1$; from $a$, $a \to t$ has $r = 1$. Augmenting
   path $s \to b \to a \to t$, bottleneck 1.
4. Augment: $r(s,b) = 0$, $r(b,a) = 0$ (so $r(a,b)$ is back to 1: the unit on $a \to b$
   is cancelled), $r(a,t) = 0$. Value 2.
5. Search again: both edges out of $s$ have $r = 0$. Nothing is reachable; stop.

**Check.** The final flow is $s \to a \to t$ and $s \to b \to t$, one unit each, with
nothing on $a \to b$. The cut $S = \{s\}$ has capacity $1 + 1 = 2$, equal to the flow
value, so by weak duality both are optimal.
:::

## The max-flow min-cut theorem

Ford-Fulkerson stops when there is no augmenting path. Why is the flow then *maximum*, and
not just stuck? Because the vertices it can still reach form a cut that the flow fills
exactly.

:::theorem Max-flow min-cut theorem (Ford and Fulkerson; Elias, Feinstein and Shannon, 1956)
For a flow $f$ in a network, the following are equivalent:

1. $f$ is a maximum flow;
2. the residual graph $G_f$ has no augmenting path;
3. $|f| = c(S, T)$ for some $s$-$t$ cut $(S, T)$.

In particular, the maximum value of a flow equals the minimum capacity of a cut.
:::

:::proof
**(1 ⇒ 2).** If there were an augmenting path, augmenting along it would give a flow of
larger value, so $f$ would not be maximum.

**(2 ⇒ 3).** Let $S$ be the set of vertices reachable from $s$ in $G_f$, and
$T = V \setminus S$. Then $s \in S$, and $t \in T$ because there is no augmenting path, so
$(S, T)$ is an $s$-$t$ cut. Take any edge $u \to v$ with $u \in S$, $v \in T$. If it had
spare capacity, $v$ would be reachable, so $f(u, v) = c(u, v)$. Take any edge $v \to u$
with $v \in T$, $u \in S$. If it carried flow, the backward residual edge $u \to v$ would
make $v$ reachable, so $f(v, u) = 0$. By the flow-across-a-cut lemma,
$|f| = \sum_{S \to T} c(u, v) - 0 = c(S, T)$.

**(3 ⇒ 1).** By weak duality every flow $g$ has $|g| \le c(S, T) = |f|$, so $f$ is maximum.
:::

The proof is also an algorithm for the cut: **after the last augmentation, search $G_f$
from $s$; the vertices you reach are $S$.** The edges from $S$ to $T$ are the bottleneck
lines, and every one of them is full.

A second consequence matters as much as the theorem itself.

:::theorem Integrality
If every capacity is an integer, Ford-Fulkerson finds a maximum flow in which every
$f(u, v)$ is an integer.
:::

:::proof
By induction on the augmentations: if all flows, and hence all residual capacities, are
integers, then the bottleneck is a positive integer and the new flows are integers too.
Each augmentation adds at least 1 to the value, which is at most the finite capacity of
the cut $\{s\}$, so the method stops, and by the theorem it stops at a maximum.
:::

Integrality is what lets flows solve *combinatorial* problems: when a flow of value $k$
exists, an integer one does, and integer flows on unit-capacity edges are just sets of
chosen edges. Lesson 2 is built on this.

## Edmonds-Karp: choose the shortest augmenting path

Ford-Fulkerson does not say *which* augmenting path to take, and the choice matters. With
integer capacities each augmentation adds at least 1, so it makes at most $|f^*|$
augmentations of $O(m)$ each, $O(m |f^*|)$ in total, where $f^*$ is a maximum flow. That
is only **pseudo-polynomial**: it depends on the size of the numbers, not just on $n$ and
$m$. Here is the classic bad case. Every edge has capacity 1,000 except the middle one:

```text
          1000           1000
     s ----------> a ----------> t
     |           /               ^
1000 |      1  /                 | 1000
     v       v                   |
     b --------------------------+
```

The two zig-zag paths $s \to a \to b \to t$ and $s \to b \to a \to t$ (the second uses
$b \to a$ backwards) each carry 1 unit. An unlucky rule that alternates between them makes
2,000 augmentations; with capacities of $10^9$ it would run for ever in practice. With
irrational capacities, Ford-Fulkerson can even fail to stop and converge to a value that
is *not* the maximum (Uri Zwick gave a six-edge example in 1995).

In 1972 Jack Edmonds and Richard Karp (and, independently, Yefim Dinitz in 1970) showed the
cure is simple: **always augment along a shortest path**, measured in number of edges, found
by breadth-first search (dsa-232 lesson 2). This is the **Edmonds-Karp algorithm**.

```python run
from collections import deque, defaultdict

def max_flow(n, edges, s, t, verbose=False):
    """Edmonds-Karp. edges: list of (u, v, capacity) on vertices 0..n-1.
    Returns (value, residual) where residual[u][v] is the spare capacity u->v."""
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c            # parallel edges simply add up
        res[v][u] += 0            # make sure the reverse entry exists
    value = 0
    while True:
        parent = [None] * n       # BFS in the residual graph
        parent[s] = s
        queue = deque([s])
        while queue and parent[t] is None:
            u = queue.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    queue.append(v)
        if parent[t] is None:     # no augmenting path: the flow is maximum
            return value, res
        path, v = [t], t
        while v != s:
            v = parent[v]
            path.append(v)
        path.reverse()
        b = min(res[u][v] for u, v in zip(path, path[1:]))   # bottleneck
        for u, v in zip(path, path[1:]):
            res[u][v] -= b
            res[v][u] += b
        value += b
        if verbose:
            print("augment", "-".join("sabcdt"[x] for x in path), "by", b, "-> value", value)

# the railway network: s=0, a=1, b=2, c=3, d=4, t=5
E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
value, res = max_flow(6, E, 0, 5, verbose=True)
print("maximum flow:", value)
```

The last path, $s \to b \to d \to c \to t$, is the one a person easily misses. Now check
the answer against an independent implementation, `networkx`, on hundreds of random
networks. Never trust a flow code until it has passed a test like this.

```python run
import random
import networkx as nx
from collections import deque, defaultdict

def max_flow(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c
        res[v][u] += 0
    value = 0
    while True:
        parent = [None] * n
        parent[s] = s
        queue = deque([s])
        while queue and parent[t] is None:
            u = queue.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    queue.append(v)
        if parent[t] is None:
            return value, res
        path, v = [t], t
        while v != s:
            v = parent[v]
            path.append(v)
        path.reverse()
        b = min(res[u][v] for u, v in zip(path, path[1:]))
        for u, v in zip(path, path[1:]):
            res[u][v] -= b
            res[v][u] += b
        value += b

def nx_value(n, edges, s, t):
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for u, v, c in edges:                 # networkx DiGraph has no parallel edges: merge them
        if G.has_edge(u, v):
            G[u][v]["capacity"] += c
        else:
            G.add_edge(u, v, capacity=c)
    return nx.maximum_flow_value(G, s, t)

rng = random.Random(1)
for trial in range(300):
    n = rng.randint(2, 9)
    edges = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 20))
             for _ in range(rng.randint(0, 25))]
    edges = [(u, v, c) for u, v, c in edges if u != v]
    ours, _ = max_flow(n, edges, 0, n - 1)
    assert ours == nx_value(n, edges, 0, n - 1), (n, edges)
print("300 random networks: Edmonds-Karp agrees with networkx")
```

Why does choosing the shortest path help? Write $d_f(v)$ for the BFS distance (number of
edges) from $s$ to $v$ in $G_f$. Call an edge of an augmenting path **critical** if its
residual capacity equals the bottleneck: augmenting removes it from the residual graph.

:::theorem Edmonds-Karp makes O(nm) augmentations
With shortest augmenting paths, (a) the distances $d_f(v)$ never decrease, and (b) each
edge is critical at most $n/2$ times. So there are at most $O(nm)$ augmentations, each
costing $O(m)$ for the BFS, and Edmonds-Karp runs in $O(nm^2)$ time, whatever the
capacities.
:::

:::proof
(a) Augmenting along a shortest path $P$ only deletes edges of $P$ and adds reverse edges
$v \to u$ of edges $u \to v$ on $P$. On a shortest path $d(v) = d(u) + 1$, so each added
edge goes from distance $d(u)+1$ back to distance $d(u)$: one level *down*. Edges that go
down (or stay level) cannot create a shortcut to anything, because a path can only climb
one level per edge whichever edges it uses. So no vertex gets closer to $s$.

(b) Suppose $u \to v$ is critical in one augmentation, when $d(v) = d(u) + 1$. It
disappears from the residual graph and can only come back after some later augmentation
uses $v \to u$, on a shortest path, so at that moment $d'(u) = d'(v) + 1$. By (a),
$d'(v) \ge d(v)$, so $d'(u) = d'(v) + 1 \ge d(v) + 1 = d(u) + 2$. Each time $u \to v$ is
critical again, $d(u)$ has grown by at least 2. Distances are at most $n - 1$ while $u$
is reachable, so this happens at most $n/2$ times. Every augmentation has a critical
edge, and there are at most $2m$ residual edges, giving at most $nm$ augmentations.
:::

On the 1,000-capacity network, Edmonds-Karp takes the two straight paths of length 2 and
stops after **2** augmentations; the zig-zags have length 3 and are never chosen.

:::aside Going deeper: faster flow algorithms
Edmonds-Karp is the right algorithm to *understand*; real solvers are faster.
**Dinic's algorithm** (Dinitz, 1970) builds the BFS **level graph** and pushes a whole
**blocking flow** through it per phase: $O(n^2 m)$ in general and $O(m\sqrt{n})$ on unit
networks such as bipartite matching. **Push-relabel** (Goldberg and Tarjan, 1988) works
locally, letting vertices hold excess flow and pushing it "downhill"; with the
highest-label rule it runs in $O(n^2\sqrt{m})$ and is fast in practice (networkx's default
is a variant of it). James Orlin gave an $O(nm)$ algorithm in 2013. In 2022 Chen, Kyng, Liu,
Peng, Probst Gutenberg and Sachdeva announced an **almost-linear** algorithm, time
$m^{1+o(1)}$, using interior-point methods from lesson 7's world: a landmark result,
though not yet a practical one.
:::

## Reading the minimum cut

The max-flow min-cut proof tells us how to get a minimum cut out of the final residual
graph: everything reachable from $s$.

:::example The bottleneck of the railway
**Problem.** In the railway network, which lines should a planner upgrade? Find a minimum
cut, check its capacity equals the maximum flow, and say which lines it contains.

**Plan.** Run Edmonds-Karp, then BFS from $s$ in the final residual graph using only
entries with $r > 0$. The reachable set is $S$. List edges from $S$ to $T$ and add up
their capacities.

**Solution.**

1. Edmonds-Karp gives value 19 (above).
2. In the final residual graph $r(s, a) = 0$ (all 10 used), $r(s, b) = 1$, and from $b$
   every residual edge is 0: $b \to d$ carries its full 9 and the backward edge $b \to s$
   only leads back. So $S = \{s, b\}$.
3. Edges from $S$ to $T = \{a, c, d, t\}$: $s \to a$ (10) and $b \to d$ (9). Edge $a \to b$
   goes from $T$ into $S$ and does not count.
4. Capacity $10 + 9 = 19$, equal to the flow.

```python run
from collections import deque, defaultdict

def max_flow(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c
        res[v][u] += 0
    value = 0
    while True:
        parent = [None] * n
        parent[s] = s
        queue = deque([s])
        while queue and parent[t] is None:
            u = queue.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    queue.append(v)
        if parent[t] is None:
            return value, res
        path, v = [t], t
        while v != s:
            v = parent[v]
            path.append(v)
        path.reverse()
        b = min(res[u][v] for u, v in zip(path, path[1:]))
        for u, v in zip(path, path[1:]):
            res[u][v] -= b
            res[v][u] += b
        value += b

def min_cut(n, edges, s, t):
    value, res = max_flow(n, edges, s, t)
    S, stack = {s}, [s]
    while stack:                                  # search the residual graph
        u = stack.pop()
        for v, r in res[u].items():
            if r > 0 and v not in S:
                S.add(v)
                stack.append(v)
    return value, S

names = "sabcdt"
E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
value, S = min_cut(6, E, 0, 5)
crossing = [(u, v, c) for u, v, c in E if u in S and v not in S]
print("max flow:", value)
print("S =", {names[x] for x in S})
print("cut edges:", [(names[u] + "->" + names[v], c) for u, v, c in crossing])
print("cut capacity:", sum(c for _, _, c in crossing))
```

**Check.** The cut capacity printed is 19, equal to the flow, so by weak duality the cut
is minimum. The answer to the planner: upgrading any line *other* than $s \to a$ or
$b \to d$ cannot raise the throughput, because this cut would still limit it to 19. (The
converse is subtler: upgrading a cut line helps only if no *other* minimum cut also
contains it; the last exercise explores this.)
:::

A network can have several minimum cuts. The set reachable from $s$ gives the minimum cut
with the **smallest** source side; the set of vertices that can still reach $t$ in $G_f$
gives the one with the smallest sink side.

## Common mistakes

:::warning Mistakes to watch for
1. **Forgetting backward edges.** Without residual edges that cancel flow you have the
   greedy algorithm, which gets stuck below the maximum (the five-edge example).
2. **Counting both directions in a cut.** A cut's capacity counts only edges from $S$ to
   $T$. Edges from $T$ to $S$ add nothing to the capacity (they can only carry flow
   *back*, which lowers the net flow).
3. **Calling every saturated edge "the cut".** Full edges need not form a cut, and a cut
   need not be every full edge. Take the reachable set $S$ in the final residual graph and
   use exactly the edges from $S$ to $T$.
4. **Undirected edges.** An undirected pipe of capacity $c$ is two directed edges
   $u \to v$ and $v \to u$, each of capacity $c$. With the single-residual-number
   representation, just add $c$ to both $r(u, v)$ and $r(v, u)$.
5. **Antiparallel and parallel edges.** If you store residuals in a matrix or dictionary,
   capacities of parallel edges must be *added*, not overwritten, and the flow on one edge
   of an antiparallel pair cannot be read off as $c - r$. Keep an edge list if you need
   per-edge flows.
6. **Depth-first augmenting paths on large capacities.** Plain Ford-Fulkerson is
   $O(m|f^*|)$, hopeless with capacities like $10^9$. Use BFS (Edmonds-Karp) or Dinic.
:::

:::quiz Quick check
- q: "A network has edges $s \\to a$ (5), $s \\to b$ (4), $a \\to t$ (3), $b \\to t$ (6), $a \\to b$ (2). What is the maximum flow?"
  options: ["7", "8", "9", "11"]
  answer: C
  solution: |
    1. Try the four cuts. $\{s\}$: $5 + 4 = 9$. $\{s, a\}$: $s \to b$ (4) + $a \to t$ (3) + $a \to b$ (2) $= 9$. $\{s, b\}$: $s \to a$ (5) + $b \to t$ (6) $= 11$. $\{s, a, b\}$: $3 + 6 = 9$. So the flow is at most 9.
    2. Find a flow of 9: send 5 on $s \to a$, split as 3 on $a \to t$ and 2 on $a \to b$; send 4 on $s \to b$. Then $b$ receives $4 + 2 = 6$ and sends 6 on $b \to t$. Every capacity and conservation holds.
    3. A flow of 9 and a cut of 9 certify each other, so the answer is **C**. A and B are flows that are not maximum; D is the capacity of a cut that is not minimum.
- q: "In a network the edges out of $s$ have capacities 3 and 4, and the edges into $t$ have capacities 2, 2 and 5. Which of these must be true of the maximum flow value $F$?"
  options: ["$F \\le 7$", "$F = 7$", "$F \\ge 9$", "$F = 9$"]
  answer: A
  solution: |
    1. The cut $S = \{s\}$ has capacity $3 + 4 = 7$, so by weak duality $F \le 7$.
    2. The cut $S = V \setminus \{t\}$ has capacity $2 + 2 + 5 = 9$, so also $F \le 9$, which is weaker.
    3. We cannot conclude $F = 7$ (B): a narrow edge in the middle could limit the flow further. C and D contradict $F \le 7$.
    4. So the answer is **A**.
- q: "Ford-Fulkerson has stopped: there is no augmenting path. Which statements are true? Select all that apply."
  type: multi
  options: ["The flow is maximum", "Every edge leaving the set $S$ of vertices reachable from $s$ in the residual graph is saturated", "Every saturated edge goes from $S$ to $T$", "Every edge from $T$ back into $S$ carries zero flow"]
  answer: [A, B, D]
  solution: |
    1. A is the max-flow min-cut theorem (2 ⇒ 1).
    2. B: an edge from $S$ to $T$ with spare capacity would make its head reachable, contradicting the definition of $S$.
    3. D: an edge from $T$ to $S$ carrying flow gives a backward residual edge into $T$, again contradicting the definition of $S$.
    4. C is false: edges inside $S$ or inside $T$ can be saturated too. In the railway network $d \to t$ ends up full but lies inside $T$.
    5. So the answer is **A, B and D**.
- q: "Why does Edmonds-Karp run in a time bound that does not depend on the capacities?"
  options: ["BFS finds the path with the largest bottleneck", "Residual distances from $s$ never decrease, so each edge can be critical only $O(n)$ times", "Each augmentation removes at least half of the remaining flow", "It never uses backward edges"]
  answer: B
  solution: |
    1. The proof shows that BFS distances in the residual graph never shrink, and that between two times an edge is critical its tail's distance grows by at least 2.
    2. So each of the $O(m)$ residual edges is critical $O(n)$ times, giving $O(nm)$ augmentations, a bound with no capacities in it: **B**.
    3. A describes a different rule ("fattest path"), which BFS does not follow. C is not a property of shortest paths. D is false: Edmonds-Karp follows backward residual edges whenever a shortest path uses them.
- q: "All capacities in a network are integers. What does the integrality theorem guarantee?"
  options: ["Every maximum flow is integral", "Some maximum flow is integral, and Ford-Fulkerson finds one", "The maximum flow value may be a fraction", "Edmonds-Karp may return a fractional flow"]
  answer: B
  solution: |
    1. Starting from zero, every bottleneck is an integer, so every intermediate flow, and the final maximum flow, is integral. That proves **B**.
    2. A is false: take edges $s \to a$, $s \to b$, $a \to c$, $b \to c$, $c \to t$, all of capacity 1. The maximum is 1, and sending half a unit through $a$ and half through $b$ is also a maximum flow, but not an integral one.
    3. C is false because an integral maximum flow exists, so the value is an integer. D is false because Edmonds-Karp is a Ford-Fulkerson method and inherits integrality.
:::

## Exercises

:::exercise [easy] Is it a flow?
Write `is_flow(n, edges, flow, s, t)`. `edges` is a list of `(u, v, capacity)` on vertices
`0 .. n - 1`, and `flow` is a list of numbers, `flow[i]` being the flow on `edges[i]`.
Return `True` if the capacity constraints and conservation (at every vertex except `s`
and `t`) hold, else `False`.

```python starter
def is_flow(n, edges, flow, s, t):
    pass
```

```python tests
E = [(0, 1, 3), (0, 2, 2), (1, 2, 1), (1, 3, 2), (2, 3, 3)]
assert is_flow(4, E, [3, 2, 1, 2, 3], 0, 3) is True
assert is_flow(4, E, [0, 0, 0, 0, 0], 0, 3) is True, "zero is always a flow"
assert is_flow(4, E, [3, 2, 1, 2, 2], 0, 3) is False, "conservation fails at vertex 2"
assert is_flow(4, E, [4, 2, 1, 3, 3], 0, 3) is False, "edge 0 is over capacity"
assert is_flow(4, E, [1, -1, 0, 1, -1], 0, 3) is False, "negative flow is not allowed"
assert is_flow(2, [(0, 1, 5), (0, 1, 5)], [5, 4], 0, 1) is True, "parallel edges"
```

:::solution
```python
def is_flow(n, edges, flow, s, t):
    balance = [0] * n                   # in minus out at each vertex
    for (u, v, c), f in zip(edges, flow):
        if f < 0 or f > c:
            return False
        balance[u] -= f
        balance[v] += f
    return all(balance[v] == 0 for v in range(n) if v not in (s, t))
```
One pass checks every capacity constraint and accumulates, for every vertex, inflow minus
outflow. Conservation says this is 0 everywhere except at the source and sink. (With
floating-point flows you would compare with a small tolerance instead of `== 0`.)
:::
:::

:::exercise [easy] The capacity of a cut
Write `cut_capacity(edges, S)` returning the capacity of the cut whose source side is the
set `S`: the total capacity of edges from a vertex in `S` to a vertex not in `S`.

```python starter
def cut_capacity(edges, S):
    pass
```

```python tests
E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
assert cut_capacity(E, {0}) == 20
assert cut_capacity(E, {0, 2}) == 19
assert cut_capacity(E, {0, 1}) == 2 + 4 + 8 + 10, "s->b, a->b, a->c, a->d"
assert cut_capacity(E, {0, 1, 2, 3, 4}) == 20
assert cut_capacity(E, {0, 4}) == 10 + 10 + 6 + 10, "backward edges into S do not count"
```

:::solution
```python
def cut_capacity(edges, S):
    return sum(c for u, v, c in edges if u in S and v not in S)
```
Only edges that go *from* the source side *to* the sink side count. In the last test the
edges $a \to d$ and $b \to d$ point into $S$ and contribute nothing.
:::
:::

:::exercise [medium] Edmonds-Karp
Write `max_flow_value(n, edges, s, t)` returning the value of a maximum flow, using
shortest augmenting paths. Edges may be parallel or antiparallel; capacities are
non-negative integers. The tests compare your answer with `networkx` on random networks.

```python starter
from collections import deque

def max_flow_value(n, edges, s, t):
    pass
```

```python tests
import random
import networkx as nx

def reference(n, edges, s, t):
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for u, v, c in edges:
        if G.has_edge(u, v):
            G[u][v]["capacity"] += c
        else:
            G.add_edge(u, v, capacity=c)
    return nx.maximum_flow_value(G, s, t)

assert max_flow_value(4, [(0, 1, 1), (0, 2, 1), (1, 2, 1), (1, 3, 1), (2, 3, 1)], 0, 3) == 2
assert max_flow_value(3, [(0, 1, 5)], 0, 2) == 0, "t unreachable"
assert max_flow_value(2, [(0, 1, 3), (0, 1, 4), (1, 0, 9)], 0, 1) == 7
rng = random.Random(7)
for _ in range(200):
    n = rng.randint(2, 8)
    E = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 15)) for _ in range(rng.randint(0, 20))]
    E = [e for e in E if e[0] != e[1]]
    assert max_flow_value(n, E, 0, n - 1) == reference(n, E, 0, n - 1), E
```

:::hint
Keep a residual dictionary per vertex, `res[u][v]`, initialised with `res[u][v] += c` and
`res[v][u] += 0`. Repeat: BFS from `s` over entries with positive residual, recording
parents; if `t` was not reached, return; otherwise walk back from `t` to find the
bottleneck, then walk back again subtracting it forwards and adding it backwards.
:::

:::solution
```python
from collections import deque, defaultdict

def max_flow_value(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c
        res[v][u] += 0
    value = 0
    while True:
        parent = [None] * n
        parent[s] = s
        q = deque([s])
        while q and parent[t] is None:
            u = q.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    q.append(v)
        if parent[t] is None:
            return value
        b, v = float("inf"), t
        while v != s:
            b = min(b, res[parent[v]][v])
            v = parent[v]
        v = t
        while v != s:
            u = parent[v]
            res[u][v] -= b
            res[v][u] += b
            v = u
        value += b
```
The single residual number per ordered pair handles forward edges, backward edges,
parallel edges (capacities add) and antiparallel edges (each direction's capacity starts in
its own entry) uniformly. BFS gives shortest augmenting paths, so the $O(nm^2)$ bound
applies.
:::
:::

:::exercise [medium] A minimum cut
Write `min_cut(n, edges, s, t)` returning a pair `(value, S)`: the maximum flow value and
the source side `S` (a set) of a minimum cut. You may reuse your Edmonds-Karp code.

```python starter
from collections import deque, defaultdict

def min_cut(n, edges, s, t):
    pass
```

```python tests
import random
import networkx as nx

def reference(n, edges, s, t):
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for u, v, c in edges:
        if G.has_edge(u, v):
            G[u][v]["capacity"] += c
        else:
            G.add_edge(u, v, capacity=c)
    return nx.maximum_flow_value(G, s, t)

E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
v, S = min_cut(6, E, 0, 5)
assert v == 19 and S == {0, 2}
rng = random.Random(3)
for _ in range(200):
    n = rng.randint(2, 8)
    E = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 12)) for _ in range(rng.randint(0, 20))]
    E = [e for e in E if e[0] != e[1]]
    v, S = min_cut(n, E, 0, n - 1)
    assert 0 in S and n - 1 not in S, "S must contain s but not t"
    assert v == reference(n, E, 0, n - 1)
    assert sum(c for a, b, c in E if a in S and b not in S) == v, "cut capacity must equal the flow"
```

:::hint
After the last BFS fails to reach `t`, the vertices it *did* reach are exactly the set $S$
from the proof of the max-flow min-cut theorem. You do not even need a second search.
:::

:::solution
```python
from collections import deque, defaultdict

def min_cut(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c
        res[v][u] += 0
    value = 0
    while True:
        parent = [None] * n
        parent[s] = s
        q = deque([s])
        while q:                         # full BFS, so the final one finds all of S
            u = q.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    q.append(v)
        if parent[t] is None:
            return value, {v for v in range(n) if parent[v] is not None}
        b, v = float("inf"), t
        while v != s:
            b = min(b, res[parent[v]][v])
            v = parent[v]
        v = t
        while v != s:
            u = parent[v]
            res[u][v] -= b
            res[v][u] += b
            v = u
        value += b
```
The BFS here runs to completion instead of stopping at `t`, so when it fails its visited
set is the whole residual-reachable set. By the proof of the theorem every edge leaving
it is saturated and every edge entering it is empty, so its capacity equals the flow
value. The test checks exactly that certificate.
:::
:::

:::exercise [hard] Junctions with capacities
In some networks the limit is at the junctions, not the lines: a station can handle only
so many trains per hour. Write `max_flow_vertex_caps(n, edges, vcap, s, t)` where
`vcap[v]` is the capacity of vertex `v` (the total flow that may pass *through* it; ignore
`vcap[s]` and `vcap[t]`). Return the maximum flow value.

```python starter
def max_flow_vertex_caps(n, edges, vcap, s, t):
    pass
```

```python tests
# s=0 -> 1 -> 3=t and s -> 2 -> t, with a cross edge; vertex 1 is a bottleneck
E = [(0, 1, 10), (0, 2, 10), (1, 3, 10), (2, 3, 10), (2, 1, 10)]
assert max_flow_vertex_caps(4, E, [0, 3, 100, 0], 0, 3) == 13
assert max_flow_vertex_caps(4, E, [0, 100, 100, 0], 0, 3) == 20
assert max_flow_vertex_caps(4, E, [0, 0, 0, 0], 0, 3) == 0, "nothing can pass through"
# a single middle vertex limits everything
E2 = [(0, 1, 50), (1, 2, 50), (2, 3, 50), (0, 2, 50)]
assert max_flow_vertex_caps(4, E2, [0, 100, 7, 0], 0, 3) == 7
assert max_flow_vertex_caps(2, [(0, 1, 4)], [0, 0], 0, 1) == 4, "s and t are not limited"
```

:::hint
Split every vertex $v$ into an "in" copy and an "out" copy joined by one edge of capacity
`vcap[v]`. Every edge $u \to v$ of the original becomes $u_{\text{out}} \to v_{\text{in}}$.
For $s$ and $t$, give the internal edge a huge capacity. Then run ordinary max flow from
$s_{\text{in}}$ to $t_{\text{out}}$.
:::

:::solution
```python
from collections import deque, defaultdict

def _max_flow(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c
        res[v][u] += 0
    value = 0
    while True:
        parent = [None] * n
        parent[s] = s
        q = deque([s])
        while q and parent[t] is None:
            u = q.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    q.append(v)
        if parent[t] is None:
            return value
        b, v = float("inf"), t
        while v != s:
            b = min(b, res[parent[v]][v])
            v = parent[v]
        v = t
        while v != s:
            u = parent[v]
            res[u][v] -= b
            res[v][u] += b
            v = u
        value += b

def max_flow_vertex_caps(n, edges, vcap, s, t):
    BIG = sum(c for _, _, c in edges) + 1       # larger than any possible flow
    new = []
    for v in range(n):                          # v_in = 2v, v_out = 2v + 1
        cap = BIG if v in (s, t) else vcap[v]
        new.append((2 * v, 2 * v + 1, cap))
    for u, v, c in edges:
        new.append((2 * u + 1, 2 * v, c))
    return _max_flow(2 * n, new, 2 * s, 2 * t + 1)
```
All flow entering $v$ arrives at $v_{\text{in}}$ and all flow leaving it departs from
$v_{\text{out}}$, so the single edge between them carries exactly the flow through $v$, and
its capacity enforces the vertex limit. This **vertex splitting** trick is how you turn
any vertex constraint into an edge constraint; lesson 2 uses it to count vertex-disjoint
paths. The graph doubles in size, so the running time grows only by a constant factor.
:::
:::

:::exercise [hard] Which upgrades help?
An edge is **upward critical** if increasing its capacity by 1 increases the maximum flow.
Write `upgrades(n, edges, s, t)` returning the sorted list of indices `i` such that
`edges[i]` is upward critical. Aim for one max-flow computation plus two searches, not
one max flow per edge. The tests compare with the brute-force answer.

```python starter
def upgrades(n, edges, s, t):
    pass
```

```python tests
import random
import networkx as nx

def ref_value(n, edges, s, t):
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for u, v, c in edges:
        if G.has_edge(u, v):
            G[u][v]["capacity"] += c
        else:
            G.add_edge(u, v, capacity=c)
    return nx.maximum_flow_value(G, s, t)

def brute(n, edges, s, t):
    base = ref_value(n, edges, s, t)
    out = []
    for i, (u, v, c) in enumerate(edges):
        E2 = edges[:i] + [(u, v, c + 1)] + edges[i + 1:]
        if ref_value(n, E2, s, t) > base:
            out.append(i)
    return out

E = [(0, 1, 10), (0, 2, 10), (1, 2, 2), (1, 3, 4), (1, 4, 8),
     (2, 4, 9), (4, 3, 6), (3, 5, 10), (4, 5, 10)]
assert upgrades(6, E, 0, 5) == brute(6, E, 0, 5)
assert upgrades(3, [(0, 1, 1), (1, 2, 1)], 0, 2) == [], "two minimum cuts: no single upgrade helps"
rng = random.Random(11)
for _ in range(150):
    n = rng.randint(2, 7)
    E = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 6)) for _ in range(rng.randint(1, 14))]
    E = [e for e in E if e[0] != e[1]]
    assert upgrades(n, E, 0, n - 1) == brute(n, E, 0, n - 1), E
```

:::hint
After a maximum flow, let $A$ be the vertices reachable from $s$ in the residual graph and
$B$ the vertices that can reach $t$ in it (search backwards along residual edges). Raising
$c(u, v)$ by 1 creates a residual edge $u \to v$ (or adds to it). When does that create an
augmenting path?
:::

:::solution
```python
from collections import deque, defaultdict

def upgrades(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v, c in edges:
        res[u][v] += c
        res[v][u] += 0
    while True:
        parent = [None] * n
        parent[s] = s
        q = deque([s])
        while q and parent[t] is None:
            u = q.popleft()
            for v, r in res[u].items():
                if r > 0 and parent[v] is None:
                    parent[v] = u
                    q.append(v)
        if parent[t] is None:
            break
        b, v = float("inf"), t
        while v != s:
            b = min(b, res[parent[v]][v])
            v = parent[v]
        v = t
        while v != s:
            u = parent[v]
            res[u][v] -= b
            res[v][u] += b
            v = u
    A, stack = {s}, [s]                       # reachable from s
    while stack:
        u = stack.pop()
        for v, r in res[u].items():
            if r > 0 and v not in A:
                A.add(v)
                stack.append(v)
    B, stack = {t}, [t]                       # can reach t: search backwards
    while stack:
        v = stack.pop()
        for u in res[v]:                      # every u with an entry res[u][v]
            if res[u][v] > 0 and u not in B:
                B.add(u)
                stack.append(u)
    return sorted(i for i, (u, v, c) in enumerate(edges) if u in A and v in B)
```
Raising $c(u, v)$ by 1 adds 1 to the residual $r(u, v)$ and changes nothing else. A new
augmenting path must use that edge, so one exists exactly when $s$ reaches $u$ and $v$
reaches $t$ in the current residual graph, that is, $u \in A$ and $v \in B$; then the flow
grows by 1. If no augmenting path appears, the current flow is still maximum. The backward
search works because every ordered pair that has an entry `res[u][v]` also has the
reverse entry `res[v][u]`, so `res[v]` lists every possible predecessor $u$. In the
two-edge path test, both edges are full minimum cuts on their own, so upgrading either
leaves the other as a bottleneck.
:::
:::

:::summary
- A **flow network** has capacities on directed edges, a source and a sink. A **flow** respects capacities and conservation; its **value** is the net flow out of $s$.
- An **$s$-$t$ cut** $(S, T)$ has capacity equal to the total capacity of edges from $S$ to $T$. **Weak duality**: every flow is at most every cut, so a flow and a cut of equal value certify each other.
- The **residual graph** has forward edges with spare capacity and backward edges that cancel flow. **Ford-Fulkerson** augments along residual $s$-$t$ paths until none is left.
- **Max-flow min-cut**: the maximum flow value equals the minimum cut capacity. The vertices reachable from $s$ in the final residual graph give a minimum cut.
- **Integrality**: with integer capacities there is an integer maximum flow, and Ford-Fulkerson finds one. This is what makes flow a tool for combinatorial problems.
- **Edmonds-Karp** augments along BFS shortest paths: $O(nm)$ augmentations, $O(nm^2)$ time, independent of the capacities. Dinic, push-relabel and recent almost-linear algorithms are faster.
- Always test a flow code against an independent one such as `networkx.maximum_flow_value`.
:::
