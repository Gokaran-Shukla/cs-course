---
title: "Applications of flow and matching"
minutes: 90
objectives:
  - "Reduce bipartite matching, disjoint paths and assignment-with-capacities problems to maximum flow"
  - "Implement the augmenting-path algorithm for bipartite matching and check it against networkx"
  - "Prove König's and Hall's theorems from the max-flow min-cut theorem"
  - "Model selection problems with prerequisites as minimum cuts"
---

Every spring a department has 120 final-year students, 130 project topics and a
spreadsheet in which each student has ticked the topics they would accept. Can every
student get a topic, with no topic given twice? If not, *why* not: which group of students
is fighting over too few topics? And next term the same office must put 600 students into
tutorial groups with room limits, given the slots each student can attend. These look like
puzzles for a patient secretary. They are maximum flow problems, and lesson 1's algorithm
answers them in a fraction of a second, *with a proof* when the answer is no. This lesson
is about that art of **reduction**: turning a problem you care about into a flow network,
so that the max-flow min-cut theorem does the thinking.

## Bipartite matching is a flow problem

A graph is **bipartite** if its vertices split into two sides $L$ and $R$ with every edge
joining a vertex of $L$ to a vertex of $R$ (students and topics, workers and jobs). A
**matching** is a set of edges no two of which share a vertex: each student gets at most
one topic and each topic at most one student. A **maximum matching** has as many edges as
possible; a **perfect matching** covers every vertex (here, every student).

Build a flow network from the bipartite graph:

* a new source $s$ with an edge $s \to \ell$ of capacity 1 for every $\ell \in L$;
* every edge of the graph directed $\ell \to r$, capacity 1;
* a new sink $t$ with an edge $r \to t$ of capacity 1 for every $r \in R$.

```text
                 +----> A ------> 1 ----+
                 |                      |
           s ----+----> B ------> 2 ----+----> t
                 |                      |
                 +----> C ------> 3 ----+
     plus every other student -> topic edge (A -> 2, C -> 2, ...);
     every edge has capacity 1
```

:::theorem Matchings are integer flows
The size of a maximum matching equals the value of a maximum flow in this network.
:::

:::proof
A matching $M$ gives a flow of value $|M|$: for each edge $(\ell, r) \in M$ send one unit
along $s \to \ell \to r \to t$. No two units share a vertex, so every capacity holds.
Conversely, by integrality (lesson 1) there is a maximum flow with every edge carrying 0
or 1. Each $\ell$ receives at most 1 unit from $s$, so at most one edge out of $\ell$
carries flow; each $r$ sends at most 1 unit to $t$, so at most one edge into $r$ does. The
middle edges carrying flow therefore form a matching, of size equal to the flow value.
:::

You could now call any max-flow code. It is worth seeing what Ford-Fulkerson *does* on
this network, because it becomes a short, famous algorithm. An augmenting path from $s$
to $t$ enters an unmatched student, then alternates: a non-matching edge forward to a
topic, a matching edge *backwards* to the student who currently holds it, forward again,
and so on, until it reaches an unmatched topic. Such a path is called an **augmenting
path** for the matching, and augmenting along it swaps every edge's status, growing the
matching by one. Claude Berge proved in 1957 that a matching is maximum exactly when no
augmenting path exists, which is our theorem from lesson 1 in matching language.

The **augmenting-path algorithm** (often called **Kuhn's algorithm**, after Harold Kuhn's
1955 Hungarian method) tries to find an augmenting path from each student in turn with a
depth-first search:

```python run
def max_matching(adj):
    """adj: dict student -> list of acceptable topics. Returns dict student -> topic."""
    holder = {}                                 # topic -> student who holds it
    def try_assign(u, seen):
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                # v is free, or its holder can be moved to another topic
                if v not in holder or try_assign(holder[v], seen):
                    holder[v] = u
                    return True
        return False
    for u in adj:
        try_assign(u, set())
    return {u: v for v, u in holder.items()}

prefs = {"A": [1, 2], "B": [1], "C": [2, 3], "D": [3, 4, 5], "E": [1, 2]}
M = max_matching(prefs)
print("matching:", dict(sorted(M.items())))
print("size:", len(M), "of", len(prefs), "students")
```

Each call `try_assign(u, set())` is one depth-first search of the residual graph, $O(m)$,
and there are $n$ students, so the algorithm runs in $O(nm)$. The `seen` set is the DFS's
visited set: a topic already explored in this search cannot lead anywhere new.
**Hopcroft-Karp** (1973) finds many shortest augmenting paths per phase, Dinic-style, and
runs in $O(m\sqrt{n})$; it is what `networkx.bipartite.maximum_matching` uses. Always
cross-check:

```python run
import random
import networkx as nx
from networkx.algorithms import bipartite

def max_matching(adj):
    holder = {}
    def try_assign(u, seen):
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                if v not in holder or try_assign(holder[v], seen):
                    holder[v] = u
                    return True
        return False
    for u in adj:
        try_assign(u, set())
    return {u: v for v, u in holder.items()}

rng = random.Random(5)
for trial in range(300):
    nl, nr = rng.randint(1, 9), rng.randint(1, 9)
    adj = {("L", i): sorted({("R", rng.randrange(nr)) for _ in range(rng.randint(0, 4))})
           for i in range(nl)}
    G = nx.Graph()
    G.add_nodes_from(adj)
    G.add_nodes_from(("R", j) for j in range(nr))
    G.add_edges_from((u, v) for u in adj for v in adj[u])
    ref = bipartite.maximum_matching(G, top_nodes=list(adj))
    M = max_matching(adj)
    assert len(M) == len(ref) // 2         # networkx lists each edge twice
    assert len(set(M.values())) == len(M)  # no topic used twice
print("300 random bipartite graphs: sizes agree with Hopcroft-Karp")
```

## König and Hall: certificates that no better matching exists

When the matching is not perfect, the office wants a *reason*. Max-flow min-cut provides
one, and in bipartite graphs it has a beautiful form.

A **vertex cover** is a set $C$ of vertices touching every edge. Every edge of a matching
needs its own vertex of $C$ (matching edges share no vertices), so
$|M| \le |C|$ for every matching $M$ and every cover $C$: weak duality again.

:::theorem König's theorem (Dénes Kőnig, 1931)
In a bipartite graph, the size of a maximum matching equals the size of a minimum vertex
cover.
:::

:::proof
Use the matching network, but give the middle edges $\ell \to r$ capacity $\infty$ (this
does not change the maximum flow, since each $\ell$ still receives at most 1). Let $k$ be
the maximum matching size; the cut $\{s\}$ has capacity $|L|$, so a minimum cut
$(S, T)$ has finite capacity $k$, and no infinite edge goes from $S$ to $T$. The edges it
cuts are $s \to \ell$ for $\ell \in L \cap T$ and $r \to t$ for $r \in R \cap S$, so
$k = |L \cap T| + |R \cap S|$. Let $C = (L \cap T) \cup (R \cap S)$, so $|C| = k$.

$C$ is a cover: take any edge $(\ell, r)$. If $\ell \in T$, then $\ell \in C$. If
$\ell \in S$, then $r \in S$ as well, otherwise the infinite edge $\ell \to r$ would cross
the cut; so $r \in C$. A cover of size $k$ meets the lower bound $|C| \ge k$, so it is
minimum.
:::

The proof is constructive. From the final matching, search along **alternating paths**
starting at the unmatched students: go from a student to *any* topic through a non-matching
edge, from a topic back to its holder through the matching edge. Call the vertices reached
$Z$. Then $C = (L \setminus Z) \cup (R \cap Z)$ is a minimum cover; $Z$ is just the
residual-reachable set $S$ from the proof.

The most quoted consequence is a criterion for perfect matchings. For a set $X \subseteq L$
write $N(X)$ for its **neighbourhood**, the set of vertices of $R$ adjacent to some vertex
of $X$.

:::theorem Hall's marriage theorem (Philip Hall, 1935)
A bipartite graph has a matching that covers every vertex of $L$ if and only if
$|N(X)| \ge |X|$ for every $X \subseteq L$.
:::

:::proof
**Only if.** The vertices of $X$ are matched to $|X|$ distinct vertices, all in $N(X)$.

**If.** Suppose no matching covers $L$. By König there is a vertex cover $C$ with
$|C| < |L|$. Let $X = L \setminus C$, the students the cover misses. Every edge from $X$
must be covered at its other end, so $N(X) \subseteq C \cap R$. Hence
$|N(X)| \le |C \cap R| = |C| - |C \cap L| < |L| - |C \cap L| = |X|$, and Hall's
condition fails for this $X$.
:::

A set $X$ with $|N(X)| < |X|$ is a **Hall violator**: a group of students who between them
accept fewer topics than there are students. It is exactly the reason the office wanted.

:::example Why can't every student get a topic?
**Problem.** With the preferences A: {1, 2}, B: {1}, C: {2, 3}, D: {3, 4, 5},
E: {1, 2}, find a maximum matching, a minimum vertex cover of the same size, and a Hall
violator.

**Plan.** Run the matching algorithm; search alternating paths from unmatched students to
get $Z$; read off the cover $C$ and the violator $X = L \setminus C$.

**Solution.**

1. The algorithm matches B–1, A–2, C–3, D–4 (size 4); E is unmatched.
2. Alternating search from E: E reaches topics 1 and 2 by non-matching edges; topic 1's
   holder is B, topic 2's holder is A, so B and A join $Z$. From A, topic 1 (already
   seen); from B, topic 1 (seen). So $Z = \{E, B, A, 1, 2\}$.
3. Cover $C = (L \setminus Z) \cup (R \cap Z) = \{C, D\} \cup \{1, 2\}$, of size 4.
4. Violator $X = L \setminus C = \{A, B, E\}$, with $N(X) = \{1, 2\}$: three students who
   between them accept only two topics.

```python run
def max_matching(adj):
    holder = {}
    def try_assign(u, seen):
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                if v not in holder or try_assign(holder[v], seen):
                    holder[v] = u
                    return True
        return False
    for u in adj:
        try_assign(u, set())
    return {u: v for v, u in holder.items()}

def koenig(adj, M):
    holder = {v: u for u, v in M.items()}
    ZL = {u for u in adj if u not in M}            # unmatched students
    ZR = set()
    stack = list(ZL)
    while stack:                                   # alternating search
        u = stack.pop()
        for v in adj[u]:
            if v not in ZR:
                ZR.add(v)
                w = holder.get(v)                  # follow the matching edge back
                if w is not None and w not in ZL:
                    ZL.add(w)
                    stack.append(w)
    cover = (set(adj) - ZL) | ZR
    return cover, ZL, ZR

prefs = {"A": [1, 2], "B": [1], "C": [2, 3], "D": [3, 4, 5], "E": [1, 2]}
M = max_matching(prefs)
cover, ZL, ZR = koenig(prefs, M)
X = set(prefs) - cover
NX = {v for u in X for v in prefs[u]}
print("matching size:", len(M), "  cover:", sorted(map(str, cover)), "size", len(cover))
print("Hall violator X =", sorted(X), " N(X) =", sorted(NX))
assert all(u in cover or v in cover for u in prefs for v in prefs[u])
```

**Check.** The cover touches every edge (the `assert`), and its size equals the matching
size, so both are optimal. The office can now say: "A, B and E only accept topics 1 and 2;
one of them must widen their choices."
:::

## Disjoint paths and robust networks

How many independent routes connect two computers in a network, so that the connection
survives failures? Two paths are **edge-disjoint** if they share no edge, and
**vertex-disjoint** (or internally disjoint) if they share no vertex apart from $s$ and $t$.

Give every edge capacity 1. A flow of value $k$ that is integral decomposes into $k$
edge-disjoint $s$-$t$ paths: start at $s$, follow edges carrying flow to $t$ (conservation
guarantees you can always continue), remove that path's flow, and repeat. (If the walk
revisits a vertex you have found a cycle of flow; delete it and carry on.) Conversely $k$
edge-disjoint paths give a flow of value $k$. And a cut of capacity $k$ in a unit network
is a set of $k$ edges whose removal separates $s$ from $t$. Max-flow min-cut becomes:

:::theorem Menger's theorem (Karl Menger, 1927)
The maximum number of edge-disjoint $s$-$t$ paths equals the minimum number of edges whose
removal disconnects $t$ from $s$. With vertex splitting (lesson 1's last-but-one exercise,
each vertex capacity 1), the same holds for vertex-disjoint paths and vertex cuts.
:::

This is how network engineers measure **edge connectivity**: a data centre fabric that
needs to survive any two link failures needs at least three edge-disjoint paths between
every pair of racks. For an undirected network, use two directed edges per link: a flow
never needs both directions of one link, because one unit each way would cancel.

## Assignment with capacities: flows as a scheduling tool

Matching gives each vertex at most one partner. Real assignments have **capacities** on
both sides, and flow handles them with no extra effort: just change the 1s.

Suppose students must each attend exactly one tutorial slot, each student can attend only
some slots, and slot $j$ has room for $\text{cap}_j$ students. Build $s \to$ student
(capacity 1), student $\to$ slot (capacity 1, for each slot they can attend), slot
$\to t$ (capacity $\text{cap}_j$). Everyone can be placed exactly when the maximum flow
equals the number of students, and the integral flow *is* the timetable.

```python run
import networkx as nx

can_attend = {
    "Ana": ["Mon", "Tue"], "Ben": ["Mon"], "Chloe": ["Mon", "Wed"],
    "Dev": ["Tue"], "Eli": ["Mon", "Tue"], "Fay": ["Wed"], "Gus": ["Mon"],
}
room = {"Mon": 2, "Tue": 3, "Wed": 2}

G = nx.DiGraph()
for st, slots in can_attend.items():
    G.add_edge("s", st, capacity=1)
    for sl in slots:
        G.add_edge(st, sl, capacity=1)
for sl, c in room.items():
    G.add_edge(sl, "t", capacity=c)

value, flow = nx.maximum_flow(G, "s", "t")
print("placed", value, "of", len(can_attend), "students")
for st, slots in can_attend.items():
    chosen = [sl for sl in slots if flow[st][sl] == 1]
    print(f"  {st:6s} -> {chosen[0] if chosen else 'UNPLACED'}")
cut, (S, T) = nx.minimum_cut(G, "s", "t")
print("min cut:", cut, " source side:", sorted(S - {"s"}))
```

Ben and Gus can only make Monday, which has exactly two places, so the flow must send Ana
and Eli to Tuesday (with Dev, filling its three places) and Chloe to Wednesday (with Fay).
The flow finds that timetable on its own, rerouting with backward edges if an early
augmenting path put Ana on Monday. Now change Monday's room to 1 and run it again: the
maximum flow drops to 6. The reason is the cut with source side $\{s, \text{Ben},
\text{Gus}, \text{Mon}\}$, of capacity $5 + 1 = 6$: Ben and Gus can only attend a
one-place slot, a Hall violator with capacities. (A network can have several minimum cuts,
and `networkx.minimum_cut` may report a different one, even the trivial cut around $t$;
the residual-reachable set of lesson 1 gives the one with the smallest source side, which
is usually the most informative.)

The same pattern assigns doctors to holiday shifts (each doctor at most $c$ shifts in
total and at most one per holiday period, which needs an extra layer of vertices),
reviewers to papers, and jobs to machines over time slots. Two further tools extend it:

* **Lower bounds.** "Each slot needs at least 3 students" is a *lower* bound on an edge.
  Flows with lower bounds and **circulations with demands** reduce to ordinary max flow by
  a standard construction (Kleinberg and Tardos, section 7.7): send the compulsory amount
  first and repair the imbalances with a new source and sink.
* **Costs.** If students rank their slots, you want the *cheapest* complete assignment.
  That is **minimum-cost flow** (networkx's `max_flow_min_cost`), or for one-to-one
  assignment the **Hungarian algorithm**, available as
  `scipy.optimize.linear_sum_assignment`. Lesson 7 shows why these problems are linear
  programs whose optimal vertices are integral.

## Minimum cuts as a modelling tool: project selection

Sometimes the *cut* is what you want, not the flow. A company can choose among projects.
Project $i$ has a **profit** $p_i$, which may be negative (building a server costs money
but enables other projects), and some projects **require** others: if you do $i$ you must
also do $j$. Which set of projects maximises total profit? A set $A$ in which every
requirement of a chosen project is also chosen is called **closed**; we want a closed set
of maximum profit. There are $2^n$ sets, but a minimum cut finds the best.

Build a network: $s \to i$ with capacity $p_i$ for each profitable project, $i \to t$ with
capacity $-p_i$ for each costly one, and $i \to j$ with capacity $\infty$ whenever $i$
requires $j$. Let $P$ be the sum of all positive profits.

:::theorem Project selection
The maximum profit of a closed set equals $P - c(S, T)$ for a minimum cut $(S, T)$, and
$A = S \setminus \{s\}$ is an optimal set.
:::

:::proof
A cut of finite capacity has no infinite edge from $S$ to $T$, so if $i \in A$ requires
$j$ then $j \in A$: $A$ is closed. Conversely every closed $A$ gives a finite cut
$S = A \cup \{s\}$. The cut's edges are $s \to i$ for profitable $i \notin A$ and $i \to t$
for costly $i \in A$, so
$$c(S, T) = \sum_{i \notin A,\ p_i > 0} p_i + \sum_{i \in A,\ p_i < 0} (-p_i)
= P - \sum_{i \in A} p_i.$$
The profit of $A$ is $P - c(S, T)$, so minimising the cut maximises the profit.
:::

:::example Which projects should the start-up take on?
**Problem.** A website earns 100, a mobile app 200, an ads partnership 30. The website
needs a server (cost 150); the app needs the server and a database (cost 50); the ads
deal needs an analytics package (cost 40). Which projects should they do?

**Plan.** Build the project-selection network and compute a minimum cut with networkx
(an edge with no `capacity` attribute counts as infinite there). Check by brute force over
all $2^7$ subsets.

**Solution.**

```python run
import itertools
import networkx as nx

profit = {"web": 100, "app": 200, "ads": 30, "server": -150, "db": -50, "analytics": -40}
needs = [("web", "server"), ("app", "server"), ("app", "db"), ("ads", "analytics")]

G = nx.DiGraph()
G.add_nodes_from(["s", "t"])
for p, v in profit.items():
    if v > 0:
        G.add_edge("s", p, capacity=v)
    elif v < 0:
        G.add_edge(p, "t", capacity=-v)
for a, b in needs:
    G.add_edge(a, b)                      # no capacity attribute: infinite
cut, (S, T) = nx.minimum_cut(G, "s", "t")
P = sum(v for v in profit.values() if v > 0)
chosen = sorted(S - {"s"})
print("min cut:", cut, " best profit:", P - cut, " projects:", chosen)

best = max((sum(profit[x] for x in A), sorted(A))
           for k in range(len(profit) + 1)
           for A in itertools.combinations(profit, k)
           if all(b in A for a, b in needs if a in A))
print("brute force:", best)
```

1. $P = 100 + 200 + 30 = 330$.
2. The minimum cut has capacity 230: it cuts $s \to \text{ads}$ (30), $\text{server} \to t$
   (150) and $\text{db} \to t$ (50).
3. Profit $330 - 230 = 100$ from {web, app, server, db}.

**Check.** Brute force over all closed sets agrees: 100. Note the reasoning the cut does
for you: the website alone loses 50, and the app alone loses nothing, but together they
share the server and make 100; the ads deal never pays for its analytics.
:::

The same construction segments images: each pixel is "foreground" or "background", with a
reward for each label and a penalty for neighbouring pixels that disagree, and a minimum
cut finds the best labelling exactly (Greig, Porteous and Seheult, 1989; the "graph cuts"
of computer vision).

:::aside Going deeper: baseball elimination
Late in a season, is a team already mathematically unable to finish first, even if it wins
every remaining game? Counting wins is not enough, because the leaders still play each
other. Benjamin Schwartz showed in 1966 that this is a flow question: a source sends each
remaining game between teams $i$ and $j$ to a "game" vertex, which passes the win to $i$ or
$j$, and each team vertex can absorb only as many wins as keeps it below our team's best
possible total. The team is eliminated exactly when the maximum flow cannot place every
remaining game, and the minimum cut names the set of rivals that proves it. Kleinberg and
Tardos, section 7.12, works through it; it makes a good exercise once you have finished
this lesson's.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Matching in non-bipartite graphs.** The flow reduction needs the two sides. For general
   graphs (pairing up room-mates), maximum matching needs Edmonds' **blossom algorithm**
   (`networkx.max_weight_matching` with `maxcardinality=True`), and König's theorem is
   false: a triangle has maximum matching 1 but minimum cover 2.
2. **Forgetting the capacity-1 edges from $s$ and to $t$.** Without them a student can take
   two topics; the flow is then larger than any matching.
3. **Reading a matching from a fractional flow.** Integrality says *some* maximum flow is
   integral, and Ford-Fulkerson-type codes find one. An LP solver or a scaled algorithm can
   return a fractional optimum; round or re-solve with an integral method.
4. **Requirements in the wrong direction.** In project selection the infinite edge goes from
   the project to what it *requires*. Reversing it makes the cut choose prerequisites
   without the projects.
5. **Infinity as a small number.** "Infinite" capacity must exceed every possible cut; use
   a true infinity or a number larger than the sum of all finite capacities.
6. **Kuhn without resetting `seen`.** The visited set belongs to one search. Sharing it
   between students makes later searches skip topics they could still use.
:::

:::quiz Quick check
- q: "A bipartite graph has 6 students and 6 topics, and its maximum matching has size 4. What is the size of a minimum vertex cover?"
  options: ["2", "4", "6", "8"]
  answer: B
  solution: |
    1. König's theorem: in a bipartite graph the minimum vertex cover has the same size as the maximum matching.
    2. So it has size **4**.
    3. A is too small: each of the 4 matching edges needs its own cover vertex. C and D are covers that exist (all of one side has size 6) but are not minimum.
- q: "Students X, Y, Z all accept only topics 7 and 8. What can you conclude? Select all that apply."
  type: multi
  options: ["No matching covers all students", "The set $\\{X, Y, Z\\}$ is a Hall violator", "The maximum matching has size at most 2 among these three students", "Topic 7 must go to X"]
  answer: [A, B, C]
  solution: |
    1. $N(\{X, Y, Z\}) = \{7, 8\}$, which has 2 < 3 elements, so the set is a Hall violator (B).
    2. By Hall's theorem, no matching covers every student (A).
    3. Only topics 7 and 8 can be matched to these three, so at most 2 of them are matched (C).
    4. D is not forced: any two of the three can take topics 7 and 8.
    5. So the answer is **A, B and C**.
- q: "In the tutorial-slot network, what does a maximum flow smaller than the number of students tell you?"
  options: ["The algorithm failed to find the best timetable", "No timetable can place every student, and a minimum cut identifies a group that cannot all fit", "Some slot must be overfilled", "Every slot is full"]
  answer: B
  solution: |
    1. Every timetable that places every student is a flow of value equal to the number of students, so a smaller maximum means no such timetable exists.
    2. The minimum cut has capacity below the number of students; the students on its source side, with their reachable slots, form a group whose slots cannot hold them all.
    3. A is wrong: the flow is maximum. C is not allowed by the capacities. D need not hold: slots that the stuck students cannot attend may have spare room.
    4. So the answer is **B**.
- q: "In project selection, the total positive profit is 500 and the minimum cut has capacity 320. What is the best achievable profit?"
  options: ["180", "320", "500", "820"]
  answer: A
  solution: |
    1. The theorem says the best profit is $P - c(S, T) = 500 - 320$.
    2. That is **180**.
    3. B is the cut itself, C ignores costs and forgone profits, D adds instead of subtracting.
:::

## Exercises

:::exercise [easy] Is it a matching?
Write `is_matching(edges, M)` where `edges` is a list of pairs `(u, v)` of a graph and `M`
a list of pairs. Return `True` if every pair of `M` is an edge of the graph (in either
order) and no vertex appears in two pairs of `M`.

```python starter
def is_matching(edges, M):
    pass
```

```python tests
E = [("A", 1), ("A", 2), ("B", 1), ("C", 3)]
assert is_matching(E, [("A", 2), ("B", 1), ("C", 3)]) is True
assert is_matching(E, []) is True
assert is_matching(E, [(1, "B")]) is True, "order inside a pair does not matter"
assert is_matching(E, [("A", 1), ("B", 1)]) is False, "topic 1 used twice"
assert is_matching(E, [("A", 1), ("A", 2)]) is False, "A used twice"
assert is_matching(E, [("B", 2)]) is False, "B-2 is not an edge"
```

:::solution
```python
def is_matching(edges, M):
    E = {frozenset(e) for e in edges}
    used = set()
    for u, v in M:
        if frozenset((u, v)) not in E or u in used or v in used:
            return False
        used.add(u)
        used.add(v)
    return True
```
Storing edges as `frozenset`s makes the lookup ignore direction. The `used` set catches any
vertex appearing twice. Both checks together are the definition of a matching.
:::
:::

:::exercise [easy] Find a Hall violator
Write `hall_violator(adj)` where `adj` maps each left vertex to a list of right vertices.
Return a smallest set `X` (as a Python `set`) of left vertices with `len(N(X)) < len(X)`,
or `None` if there is none. The graphs are tiny, so trying every subset in order of size is
fine.

```python starter
from itertools import combinations

def hall_violator(adj):
    pass
```

```python tests
prefs = {"A": [1, 2], "B": [1], "C": [2, 3], "D": [3, 4, 5], "E": [1, 2]}
X = hall_violator(prefs)
assert X is not None and len(X) == 3 and len({v for u in X for v in prefs[u]}) < 3
assert hall_violator({"A": [1], "B": [2]}) is None
assert hall_violator({"A": []}) == {"A"}, "a student with no options"
assert hall_violator({"A": [1], "B": [1], "C": [2, 3]}) == {"A", "B"}
```

:::solution
```python
from itertools import combinations

def hall_violator(adj):
    left = list(adj)
    for k in range(1, len(left) + 1):
        for X in combinations(left, k):
            N = {v for u in X for v in adj[u]}
            if len(N) < k:
                return set(X)
    return None
```
Trying sizes $1, 2, 3, \dots$ returns a smallest violator. This takes $2^{|L|}$ time, which
is why the König construction in the lesson, which finds a violator in polynomial time from
a maximum matching, is so useful. On small cases, though, brute force is the ideal test
oracle for the clever method.
:::
:::

:::exercise [medium] Maximum bipartite matching
Write `max_matching(adj)` returning a maximum matching as a dict from left vertex to right
vertex. The tests compare its size with networkx's Hopcroft-Karp on random graphs and check
that it is a valid matching.

```python starter
def max_matching(adj):
    pass
```

```python tests
import random
import networkx as nx
from networkx.algorithms import bipartite

rng = random.Random(2)
for _ in range(300):
    nl, nr = rng.randint(1, 8), rng.randint(1, 8)
    adj = {("L", i): list({("R", rng.randrange(nr)) for _ in range(rng.randint(0, 4))}) for i in range(nl)}
    M = max_matching(adj)
    assert all(v in adj[u] for u, v in M.items()), "every pair must be an edge"
    assert len(set(M.values())) == len(M), "a right vertex is used twice"
    G = nx.Graph()
    G.add_nodes_from(adj)
    G.add_nodes_from(("R", j) for j in range(nr))
    G.add_edges_from((u, v) for u in adj for v in adj[u])
    assert len(M) == len(bipartite.maximum_matching(G, top_nodes=list(adj))) // 2
```

:::hint
For each left vertex, run a depth-first search that tries its neighbours; a neighbour that
is free can be taken, and a neighbour that is held can be taken if its holder can
(recursively) be moved. Use a fresh `seen` set of right vertices for each left vertex.
:::

:::solution
```python
def max_matching(adj):
    holder = {}
    def try_assign(u, seen):
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                if v not in holder or try_assign(holder[v], seen):
                    holder[v] = u
                    return True
        return False
    for u in adj:
        try_assign(u, set())
    return {u: v for v, u in holder.items()}
```
Each `try_assign` call from the main loop is one depth-first search for an augmenting path
in the residual graph of the unit network: forward along any edge to a topic, backward
along the matching edge to its holder. If it succeeds, reassigning on the way back flips
the path and grows the matching by one. A left vertex that fails can never succeed later
(the set of topics it can reach by alternating paths only shrinks as the matching grows),
so one pass suffices: $O(nm)$ in total.
:::
:::

:::exercise [medium] Count edge-disjoint routes
Write `disjoint_routes(n, edges, s, t)` for a **directed** graph on `0 .. n - 1` with edges
`(u, v)` (no repeats), returning the maximum number of edge-disjoint paths from `s` to `t`.
The tests compare with networkx's edge connectivity.

```python starter
def disjoint_routes(n, edges, s, t):
    pass
```

```python tests
import random
import networkx as nx

assert disjoint_routes(4, [(0, 1), (0, 2), (1, 3), (2, 3), (1, 2)], 0, 3) == 2
assert disjoint_routes(3, [(0, 1), (1, 2)], 0, 2) == 1
assert disjoint_routes(3, [(0, 1), (2, 1)], 0, 2) == 0
rng = random.Random(4)
for _ in range(200):
    n = rng.randint(2, 8)
    E = list({(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 20))})
    E = [e for e in E if e[0] != e[1]]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    G.add_edges_from(E)
    assert disjoint_routes(n, E, 0, n - 1) == nx.edge_connectivity(G, 0, n - 1), E
```

:::hint
Give every edge capacity 1 and compute a maximum flow from `s` to `t`. Since each
augmenting path adds exactly one unit, you can even skip the bottleneck computation.
:::

:::solution
```python
from collections import deque, defaultdict

def disjoint_routes(n, edges, s, t):
    res = [defaultdict(int) for _ in range(n)]
    for u, v in edges:
        res[u][v] += 1
        res[v][u] += 0
    count = 0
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
            return count
        v = t
        while v != s:
            u = parent[v]
            res[u][v] -= 1
            res[v][u] += 1
            v = u
        count += 1
```
By Menger's theorem (max-flow min-cut on a unit network) the number of edge-disjoint paths
equals the maximum flow. On a unit network every bottleneck is 1, so each BFS adds one
path, and there are at most $n - 1$ of them (the edges out of $s$), giving $O(nm)$ time.
:::
:::

:::exercise [hard] A minimum vertex cover from a matching
Write `min_vertex_cover(adj)` for a bipartite graph given as a dict from left vertices to
lists of right vertices (left and right vertex names never clash). Return a minimum vertex
cover as a set. Use König's construction, not brute force; the tests check it against
brute force on small graphs.

```python starter
def min_vertex_cover(adj):
    pass
```

```python tests
import random
from itertools import combinations

def brute(adj):
    verts = list(adj) + sorted({v for u in adj for v in adj[u]})
    edges = [(u, v) for u in adj for v in adj[u]]
    for k in range(len(verts) + 1):
        for C in combinations(verts, k):
            Cs = set(C)
            if all(u in Cs or v in Cs for u, v in edges):
                return k

prefs = {"A": [1, 2], "B": [1], "C": [2, 3], "D": [3, 4, 5], "E": [1, 2]}
C = min_vertex_cover(prefs)
assert len(C) == 4 and all(u in C or v in C for u in prefs for v in prefs[u])
rng = random.Random(8)
for _ in range(200):
    nl, nr = rng.randint(1, 6), rng.randint(1, 6)
    adj = {f"L{i}": list({rng.randrange(nr) for _ in range(rng.randint(0, 3))}) for i in range(nl)}
    C = min_vertex_cover(adj)
    assert all(u in C or v in C for u in adj for v in adj[u]), "not a cover"
    assert len(C) == brute(adj), (adj, C)
```

:::hint
First find a maximum matching. Then search from every unmatched left vertex along
alternating paths (any edge from left to right, the matching edge from right back to left),
collecting the left vertices `ZL` and right vertices `ZR` you reach. The cover is the left
vertices *not* reached plus the right vertices reached.
:::

:::solution
```python
def min_vertex_cover(adj):
    holder = {}
    def try_assign(u, seen):
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                if v not in holder or try_assign(holder[v], seen):
                    holder[v] = u
                    return True
        return False
    for u in adj:
        try_assign(u, set())
    matched_left = set(holder.values())
    ZL = {u for u in adj if u not in matched_left}
    ZR = set()
    stack = list(ZL)
    while stack:
        u = stack.pop()
        for v in adj[u]:
            if v not in ZR:
                ZR.add(v)
                w = holder.get(v)
                if w is not None and w not in ZL:
                    ZL.add(w)
                    stack.append(w)
    return (set(adj) - ZL) | ZR
```
Why it is a cover: an edge $(u, v)$ with $u \in Z_L$ has $v \in Z_R$ (we explored all of
$u$'s edges), and an edge with $u \notin Z_L$ is covered by $u$. Why it is small: every
vertex of $Z_R$ is matched (a free one would end an augmenting path, impossible for a
maximum matching), and its partner is in $Z_L$; every left vertex outside $Z_L$ is matched
(unmatched ones start in $Z_L$), and its partner is not in $Z_R$ (otherwise the search
would have followed the matching edge into it). So each matching edge contributes exactly
one cover vertex, and $|C| = |M|$, which meets the lower bound.
:::
:::

:::exercise [hard] Project selection
Write `best_projects(profit, needs)`, where `profit` maps project names to integers
(possibly negative) and `needs` is a list of pairs `(a, b)` meaning "doing `a` requires
doing `b`". Return a pair `(best_profit, chosen_set)` for a closed set of maximum profit.
Use a minimum cut. The tests compare the profit with brute force.

```python starter
def best_projects(profit, needs):
    pass
```

```python tests
import random
from itertools import combinations

def brute(profit, needs):
    names = list(profit)
    best = 0
    for k in range(len(names) + 1):
        for A in combinations(names, k):
            if all(b in A for a, b in needs if a in A):
                best = max(best, sum(profit[x] for x in A))
    return best

profit = {"web": 100, "app": 200, "ads": 30, "server": -150, "db": -50, "analytics": -40}
needs = [("web", "server"), ("app", "server"), ("app", "db"), ("ads", "analytics")]
v, A = best_projects(profit, needs)
assert v == 100 and A == {"web", "app", "server", "db"}
rng = random.Random(9)
for _ in range(200):
    k = rng.randint(1, 7)
    profit = {f"p{i}": rng.randint(-10, 10) for i in range(k)}
    needs = [(f"p{rng.randrange(k)}", f"p{rng.randrange(k)}") for _ in range(rng.randint(0, 8))]
    needs = [(a, b) for a, b in needs if a != b]
    v, A = best_projects(profit, needs)
    assert all(b in A for a, b in needs if a in A), "the chosen set is not closed"
    assert v == sum(profit[x] for x in A) == brute(profit, needs)
```

:::hint
Use names `"s"` and `"t"` for the source and sink only if no project has those names;
safer to use tuples such as `("src",)`. Put the costly projects on edges to the sink and
requirements on edges of capacity larger than the sum of all positive profits. The chosen
set is the source side of a minimum cut, minus the source.
:::

:::solution
```python
from collections import deque, defaultdict

def best_projects(profit, needs):
    names = list(profit)
    idx = {p: i for i, p in enumerate(names)}
    n = len(names) + 2
    s, t = n - 2, n - 1
    P = sum(v for v in profit.values() if v > 0)
    INF = P + 1                                  # larger than any finite cut
    res = [defaultdict(int) for _ in range(n)]
    def add(u, v, c):
        res[u][v] += c
        res[v][u] += 0
    for p, v in profit.items():
        if v > 0:
            add(s, idx[p], v)
        elif v < 0:
            add(idx[p], t, -v)
    for a, b in needs:
        add(idx[a], idx[b], INF)
    flow = 0
    while True:
        parent = [None] * n
        parent[s] = s
        q = deque([s])
        while q:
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
        flow += b
    chosen = {names[i] for i in range(len(names)) if parent[i] is not None}
    return P - flow, chosen
```
The final BFS's visited set is the source side $S$ of a minimum cut. By the
project-selection theorem $S \setminus \{s\}$ is closed (no infinite edge leaves it, and
`INF` is bigger than the finite cut $\{s\}$, whose capacity is $P$) and its profit is
$P - c(S, T)$, the maximum. The flow value is the cut capacity, so the answer is
`P - flow`. Projects with zero profit get no edge to $s$ or $t$; they join the set only
when a chosen project requires them.
:::
:::

:::summary
- **Reduction** means building a network whose flows are solutions of your problem. Integrality turns integer flows back into combinatorial objects.
- **Bipartite matching** is unit-capacity flow from $s$ through $L$ and $R$ to $t$. The augmenting-path (Kuhn) algorithm runs in $O(nm)$; Hopcroft-Karp in $O(m\sqrt{n})$.
- **König**: maximum matching = minimum vertex cover in bipartite graphs. **Hall**: $L$ can be fully matched iff $|N(X)| \ge |X|$ for all $X \subseteq L$. Both follow from max-flow min-cut, and alternating-path search finds the cover and a violator.
- **Menger**: the number of edge-disjoint (or, with vertex splitting, vertex-disjoint) $s$-$t$ paths equals the size of the smallest separating edge (vertex) set.
- **Assignment with capacities** (timetables, shifts, reviewers) is flow with capacities on the $s$ and $t$ edges; lower bounds, circulations and costs extend it.
- **Minimum cuts** solve selection problems such as **project selection** and image segmentation: infinite edges forbid bad choices, finite edges price them.
:::
