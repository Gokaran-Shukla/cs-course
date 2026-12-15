---
title: "Graphs and trees"
minutes: 85
objectives:
  - "Define graphs, degrees, paths, cycles and connectivity, and store a graph as an adjacency list or an adjacency matrix"
  - "Prove and use the handshake lemma"
  - "Find connected components, shortest path lengths and 2-colourings with breadth-first search"
  - "Decide when a graph has an Euler circuit, and explain why"
  - "Prove the basic properties of trees, including that a tree with n vertices has n - 1 edges"
---

In 1736 the citizens of Königsberg had a puzzle: their city sat on both banks of a river and on two
islands, joined by seven bridges. Could you take a walk that crossed every bridge exactly once and
came back to where you started? Nobody could find one, and Leonhard Euler showed why nobody ever
would, by throwing away everything except which land masses each bridge joins. That act of
abstraction created **graph theory**, and today the same abstraction describes road maps, the
internet, social networks, molecules, the dependency graphs of lesson 5, the call graph of a program
and the file system on your computer (a tree). In this lesson you learn the vocabulary, the first
theorems and how to prove them, and the one search algorithm that answers a surprising number of
questions about graphs.

## Graphs and how to store them

:::definition Graph
A **graph** $G = (V, E)$ is a set $V$ of **vertices** (or nodes) and a set $E$ of **edges**, each edge
being a set $\{u, v\}$ of two different vertices. The edge $\{u, v\}$ **joins** $u$ and $v$; they are its
**endpoints**, and $u$ and $v$ are **adjacent**, or **neighbours**. The **degree** $\deg(v)$ is the
number of edges at $v$.
:::

This is the **simple undirected** graph: an edge has no direction, there are no loops (an edge from a
vertex to itself) and no **multiple edges** (two edges joining the same pair). Two relatives drop
these restrictions. A **directed graph** has ordered pairs $(u, v)$ as edges, exactly the digraph of a
relation in lesson 5; a simple undirected graph is the same thing as a symmetric, irreflexive
relation. A **multigraph** allows several edges between the same two vertices, which Königsberg
needs, since two of its bridges joined the same pair of places.

Since an edge is a 2-subset of $V$, a simple graph on $n$ vertices has at most $\binom{n}{2}$ edges (the
**complete graph** $K_n$ has all of them), and there are $2^{\binom{n}{2}}$ different graphs on a fixed
set of $n$ labelled vertices (lesson 2).

A program stores a graph in one of three ways:

| Representation | What it stores | Memory | "Are $u$, $v$ adjacent?" | "List $v$'s neighbours" |
|---|---|---|---|---|
| **Edge list** | the list of pairs | $O(m)$ | $O(m)$ | $O(m)$ |
| **Adjacency list** | for each vertex, its set of neighbours | $O(n + m)$ | $O(1)$ with sets | $O(\deg v)$ |
| **Adjacency matrix** | an $n \times n$ table of 0s and 1s | $O(n^2)$ | $O(1)$ | $O(n)$ |

Here $n = |V|$ and $m = |E|$. Most real graphs are **sparse** ($m$ much smaller than $n^2$: you have
hundreds of friends, not billions), so the adjacency list is the usual choice. In Python, a dictionary
of sets is an adjacency list:

```python run
edges = [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4), (5, 6)]
n = 7

adj = {v: set() for v in range(n)}
for u, v in edges:
    adj[u].add(v)
    adj[v].add(u)          # undirected: record the edge at both ends

print("adjacency list:", adj)
print("degrees:", {v: len(adj[v]) for v in adj})

matrix = [[int(v in adj[u]) for v in range(n)] for u in range(n)]
for row in matrix:
    print(row)
```

## Degrees and the handshake lemma

Add up the degrees in the graph above: $2 + 2 + 3 + 2 + 1 + 1 + 1 = 12$, exactly twice the number of
edges. That is no accident.

:::theorem The handshake lemma
In every graph, $\displaystyle\sum_{v \in V} \deg(v) = 2|E|$.
:::

:::proof
Count the pairs $(v, e)$ in which $v$ is an endpoint of the edge $e$, in two ways (a **double
counting** argument, like the combinatorial proofs of lesson 2). Grouping by vertex, vertex $v$ is in
$\deg(v)$ such pairs, giving $\sum_v \deg(v)$. Grouping by edge, every edge has exactly two endpoints,
giving $2|E|$. Both count the same set, so they are equal. $\blacksquare$
:::

The name comes from a party: if everyone shakes some hands, the total of everyone's handshake counts
is twice the number of handshakes, because each handshake is counted by both people. An immediate
consequence is easy to remember and often useful:

:::theorem Corollary
Every graph has an even number of vertices of odd degree.
:::

:::proof
The degrees sum to $2|E|$, which is even. The even degrees contribute an even amount, so the odd
degrees must also sum to an even number, and a sum of odd numbers is even only when there is an even
number of them. $\blacksquare$
:::

Lesson 3 proved, with the pigeonhole principle, that at any party of two or more people, two of them
have the same number of friends there. In graph language: **every graph with at least two vertices
has two vertices of the same degree.** (The degrees lie in $\{0, \dots, n-1\}$, but 0 and $n - 1$
cannot both occur, so $n$ vertices share at most $n - 1$ values.)

:::example Can everyone know exactly three others?
**Problem.** A club of 7 people wants each member to be paired with exactly 3 "buddies" (buddyship
being mutual). Is it possible? What about 8 people?

**Plan.** Model people as vertices and buddy pairs as edges. Each member would have degree 3. Apply
the handshake lemma or its corollary.

**Solution.**

1. With 7 people, the degrees would sum to $7 \times 3 = 21$.
2. The handshake lemma says the sum is $2|E|$, an even number. 21 is odd, so **no such graph exists**:
   the club's plan is impossible, however clever the arrangement.
3. With 8 people the sum is 24, so the lemma does not forbid it, and indeed a graph exists: put the
   8 people on a circle, join each to both circle neighbours, and also to the person opposite. Each
   person then has 3 buddies, and there are $24/2 = 12$ edges.

```python run
n = 8
edges = {frozenset((i, (i + 1) % n)) for i in range(n)} | {frozenset((i, (i + 4) % n)) for i in range(n)}
deg = [sum(v in e for e in edges) for v in range(n)]
print("edges:", len(edges), " degrees:", deg)
```

**Check.** The code confirms 12 edges and every degree equal to 3. In general, an $r$-regular graph
(every degree $r$) on $n$ vertices needs $rn$ even, so odd $r$ forces even $n$.
:::

## Paths, connectivity and breadth-first search

A **walk** is a sequence of vertices $v_0, v_1, \dots, v_k$ in which each consecutive pair is joined by
an edge; its **length** is the number of edges, $k$. A **path** is a walk with no repeated vertex. A
**cycle** is a walk of length at least 3 that returns to its start, $v_k = v_0$, with no other
repetition. The **distance** $d(u, v)$ is the length of a shortest path from $u$ to $v$.

Every walk from $u$ to $v$ contains a path from $u$ to $v$: if a vertex repeats, cut out the loop
between its two visits, and repeat until no vertex repeats. So "joined by a walk" and "joined by a
path" mean the same thing. Write $u \sim v$ when they are joined by a path. This relation is
reflexive (the path of length 0), symmetric (reverse the path) and transitive (join the two walks,
then shorten to a path). So, by lesson 5, it is an **equivalence relation**, and its classes are the
**connected components** of the graph. The graph is **connected** if it has just one.

**Breadth-first search (BFS)** explores a graph from a start vertex $s$ in rings: first $s$, then its
neighbours, then their new neighbours, and so on, using a first-in-first-out queue. It finds every
vertex in the component of $s$, and the ring a vertex is found in is its distance from $s$.

```python run
from collections import deque

def bfs(adj, s):
    dist = {s: 0}
    queue = deque([s])
    while queue:
        u = queue.popleft()
        for w in adj[u]:
            if w not in dist:            # first time seen: one ring further out
                dist[w] = dist[u] + 1
                queue.append(w)
    return dist

def components(adj):
    seen, comps = set(), []
    for v in adj:
        if v not in seen:
            comp = set(bfs(adj, v))
            comps.append(comp)
            seen |= comp
    return comps

edges = [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4), (5, 6)]
adj = {v: set() for v in range(8)}
for u, v in edges:
    adj[u].add(v); adj[v].add(u)

print("distances from 0:", bfs(adj, 0))
print("components:", components(adj))
```

Every vertex enters the queue at most once and every adjacency list is scanned once, so BFS takes
$O(n + m)$ time. Why are the distances right? By induction on the distance $d$: all vertices at
distance $d$ are queued, with the label $d$, before any vertex at distance $d + 1$, because a vertex at
distance $d + 1$ is first seen from a neighbour at distance $d$, never earlier. The algorithms track
studies BFS, its cousin **depth-first search** and their many uses.

One more use of BFS answers a classic question. A graph is **bipartite** if its vertices can be split
into two sets $L$ and $R$ so that every edge joins $L$ to $R$; equivalently, if it can be **2-coloured**
so that neighbours get different colours. Job applicants and jobs, students and courses, and the
pages and links of a hypertext all form bipartite graphs.

:::theorem Bipartite graphs (Kőnig, 1936)
A graph is bipartite if and only if it has no cycle of odd length.
:::

:::proof
*Only if.* Walking along a cycle, the colours alternate $L, R, L, R, \dots$; to return to the start
colour you must take an even number of steps. So every cycle in a bipartite graph is even.

*If.* Suppose there is no odd cycle; it is enough to colour each component. Pick a vertex $s$, run
BFS, and colour $v$ by the parity of $d(s, v)$. Suppose an edge $\{u, w\}$ joined two vertices of the
same parity. Distances of neighbours differ by at most 1, so $d(s, u) = d(s, w) = d$. Follow shortest
paths from $u$ and $w$ back towards $s$ until they first meet at a vertex $x$, at distance $t$ from
$s$. The two path pieces from $x$ to $u$ and from $x$ to $w$, together with the edge $\{u, w\}$, form a
cycle of length $(d - t) + (d - t) + 1$, which is odd: a contradiction. $\blacksquare$
:::

The proof is an algorithm: colour by BFS parity, then check every edge. If some edge joins two
vertices of the same colour, the graph is not bipartite, and the proof even shows where the odd
cycle is. You will write it in the exercises.

## Euler circuits

Back to Königsberg. An **Euler circuit** is a closed walk that uses every edge exactly once; an
**Euler trail** uses every edge exactly once but may end somewhere else. Euler reduced the city to
four land masses, $A$ (the large island), $B$ and $C$ (the two banks) and $D$ (the second island),
with seven edges for the bridges:

```text
            B   (north bank)
           / \ '-.
           \ /    '-.
            A ------- D   (second island)
           / \    .-'
           \ /  .-'
            C   (south bank)
```

Each diamond between $A$ and a bank is a pair of bridges.
The exact picture matters less than the degrees: $A$ has degree 5 and $B$, $C$, $D$ have degree 3.

:::theorem Euler's theorem
A connected multigraph has an Euler circuit if and only if every vertex has even degree. It has an
Euler trail that is not a circuit if and only if exactly two vertices have odd degree, and the
trail must start at one of them and end at the other.
:::

:::proof
*Only if.* Follow an Euler circuit. Each time it passes through a vertex it uses one edge to arrive and
one to leave, and the start vertex is left at the beginning and re-entered at the end. Every edge is
used exactly once, so the edges at each vertex are paired up: every degree is even.

*If*, by strong induction on the number of edges. Start anywhere and keep walking along unused edges.
Because every degree is even, whenever you enter a vertex other than the start, an unused edge is
left to leave by, so you can only get stuck back at the start: you have a closed walk $W$. If $W$ uses
every edge, you are done. Otherwise remove $W$'s edges; every degree stays even (you removed an even
number of edges at each vertex), and since the graph is connected, some vertex $x$ of $W$ still has an
unused edge. The remaining edges in the component of $x$ form a smaller connected multigraph with even
degrees, which by the induction hypothesis has an Euler circuit; splice it into $W$ at $x$. Repeat
until all edges are used. The trail statement follows by adding one extra edge between the two odd
vertices, finding a circuit, and deleting the extra edge again. $\blacksquare$
:::

Königsberg has four odd vertices, so there is not even an Euler trail: no walk crosses every bridge
exactly once, whether or not it returns. The proof also gives an efficient algorithm, **Hierholzer's
algorithm** (1873), which you will implement in the exercises; it is used, for instance, in genome
assembly, where DNA fragments are stitched together by finding an Euler trail in a **de Bruijn graph**.

Euler circuits have a famous cousin with a completely different fate. A **Hamiltonian cycle** visits
every *vertex* exactly once. No simple test like "all degrees even" is known: deciding whether one
exists is **NP-complete**, which means that a fast algorithm for it would give fast algorithms for
thousands of other hard problems, and most computer scientists believe none exists. Two questions that
sound alike, one easy and one (probably) hard: a lesson worth remembering when you meet the theory of
computation.

## Trees

:::definition Tree
A **forest** is a graph with no cycle (it is **acyclic**). A **tree** is a connected forest. A **leaf**
is a vertex of degree 1.
:::

Trees are everywhere in computing: file systems, the HTML document tree, parse trees of programs,
decision trees, the search trees of databases, the spanning trees that network switches use to avoid
loops. They are the "minimal" connected graphs, and many equivalent descriptions capture that. First,
a lemma.

:::theorem Lemma: leaves
Every tree with at least two vertices has at least two leaves.
:::

:::proof
Take a path $P = v_0, v_1, \dots, v_k$ of maximum length in the tree (it has $k \ge 1$, since the
tree is connected and has an edge). Suppose $v_0$ had a neighbour $w$ other than $v_1$. If $w$ is on
$P$, say $w = v_i$ with $i \ge 2$, then $v_0, v_1, \dots, v_i, v_0$ is a cycle, impossible in a tree. If
$w$ is not on $P$, then $w, v_0, v_1, \dots, v_k$ is a longer path, contradicting maximality. So
$\deg(v_0) = 1$. The same argument applies to $v_k$, so the two ends of $P$ are different leaves.
$\blacksquare$
:::

:::theorem Characterisations of trees
For a graph $T$ with $n \ge 1$ vertices, the following are equivalent:

1. $T$ is a tree (connected and acyclic);
2. $T$ is connected and has $n - 1$ edges;
3. $T$ is acyclic and has $n - 1$ edges;
4. there is exactly one path between any two vertices of $T$.
:::

We prove the most used part, that a tree has $n - 1$ edges, and the unique-path property; the rest
are good exercises in the same style.

:::example Every tree with $n$ vertices has $n - 1$ edges
**Problem.** Prove that a tree with $n \ge 1$ vertices has exactly $n - 1$ edges, and that any two of
its vertices are joined by exactly one path. Test both claims on random trees.

**Plan.** Induction on $n$ (math-120, lesson 6), removing a leaf to get a smaller tree. For uniqueness,
show that two different paths would produce a cycle.

**Solution.**

1. *Base case.* A tree with $n = 1$ vertex has no edges, and $1 - 1 = 0$.
2. *Inductive step.* Let $T$ have $n \ge 2$ vertices and assume the claim for trees with $n - 1$
   vertices. By the lemma, $T$ has a leaf $\ell$. Delete $\ell$ and its one edge to get $T'$.
3. $T'$ is acyclic (deleting never creates a cycle) and connected: a path between two vertices of $T'$
   never passes through $\ell$, because a vertex in the middle of a path needs two edges and $\ell$ has
   one. So $T'$ is a tree with $n - 1$ vertices and, by the hypothesis, $n - 2$ edges. Adding back
   $\ell$'s edge gives $n - 1$. $\blacksquare$
4. *Uniqueness of paths.* A path exists because $T$ is connected. Suppose $P \ne Q$ were two paths
   from $u$ to $v$. Walk along both from $u$ until they first differ, at a vertex $a$; then continue
   along $P$ until the first vertex $b$ that also lies on $Q$ (one exists, since $v$ is on both). The
   part of $P$ from $a$ to $b$ and the part of $Q$ from $b$ back to $a$ share only $a$ and $b$, so
   together they form a cycle, which is impossible. $\blacksquare$

```python run
import random
from collections import deque

def random_tree(n):
    """Attach each new vertex to a random earlier one."""
    return [(v, random.randrange(v)) for v in range(1, n)]

def count_paths(adj, u, v, seen=None):
    seen = (seen or set()) | {u}
    if u == v:
        return 1
    return sum(count_paths(adj, w, v, seen) for w in adj[u] if w not in seen)

random.seed(3)
for n in [1, 2, 5, 9]:
    edges = random_tree(n)
    adj = {x: set() for x in range(n)}
    for a, b in edges:
        adj[a].add(b); adj[b].add(a)
    unique = all(count_paths(adj, u, v) == 1 for u in range(n) for v in range(n))
    print(f"n={n}: edges={len(edges)}, exactly one path between every pair: {unique}")
```

**Check.** For each random tree, the number of edges is $n - 1$, and a brute-force count of all paths
between every pair finds exactly one.
:::

Two consequences are used constantly. **Adding** any edge to a tree creates exactly one cycle (the new
edge plus the unique path between its ends), and **removing** any edge disconnects it (otherwise the
remaining path between the ends plus the edge would have been a cycle). And every connected graph
contains a **spanning tree**, a tree using all its vertices: while there is a cycle, delete one of its
edges, which keeps the graph connected. The edges along which BFS first discovers each vertex already
form one, the **BFS tree**, whose root-to-vertex paths are shortest paths. Finding the cheapest
spanning tree of a weighted graph is the **minimum spanning tree** problem (Kruskal's and Prim's
algorithms), the backbone of network design.

In a **rooted tree** one vertex is chosen as the **root**, which gives every other vertex a **parent**
(its neighbour on the path to the root) and makes the familiar vocabulary of children, ancestors,
descendants and **depth** precise. The **height** is the largest depth. A **binary tree** is a rooted
tree in which every vertex has at most two children. Counting vertices level by level gives the fact
behind every balanced search tree:

$$\text{a binary tree of height } h \text{ has at most } 1 + 2 + 4 + \dots + 2^h = 2^{h+1} - 1 \text{ vertices.}$$

So a binary tree with $n$ vertices has height at least $\log_2(n + 1) - 1$: a million items need at
least 19 levels, and a balanced tree stores them in about 20. That is why lookups in a balanced tree
take $O(\log n)$ steps.

:::aside Counting trees: Cayley's formula
How many different trees can be built on the vertices $1, 2, \dots, n$? For $n = 3$ there are 3 (choose
the middle vertex), for $n = 4$ there are 16. **Cayley's formula** (1889) says the answer is
$n^{n-2}$. The slickest proof, due to Prüfer (1918), is a bijection in the sense of lesson 1: every
labelled tree is encoded by a sequence of $n - 2$ numbers from $\{1, \dots, n\}$, and every such
sequence comes from exactly one tree. You will implement the encoding and decoding in the last
exercise and count the trees by brute force.
:::

:::warning Common mistakes
1. **Forgetting the factor 2 in the handshake lemma.** The degrees sum to $2|E|$, not $|E|$. When you
   build an undirected adjacency list, add each edge at **both** ends.
2. **Confusing walks, paths and cycles.** A path never repeats a vertex; a walk may. Claims like "a
   tree has a unique path" are false for walks, which can go back and forth.
3. **Confusing Euler with Hamilton.** Euler circuits use every **edge** once and have a simple degree
   test; Hamiltonian cycles visit every **vertex** once and have no known efficient test. Also check
   connectivity before applying Euler's theorem: two separate triangles have all degrees even but no
   Euler circuit.
4. **Assuming "$n - 1$ edges" alone means a tree.** It needs connectivity or acyclicity as well: a
   triangle plus an isolated vertex has 4 vertices and 3 edges but is not a tree.
5. **Inducting the wrong way.** In a proof about trees, start from an arbitrary tree with $n$ vertices
   and **remove** a leaf. Starting from a tree with $n - 1$ vertices and adding a vertex risks proving
   the claim only for the trees you know how to build.
6. **Marking BFS vertices too late.** Mark a vertex as seen when it is put in the queue, not when it
   is taken out; otherwise it can be queued many times, and distances can come out wrong.
:::

:::quiz Quick check
- q: |
    A graph has 10 vertices, and its degrees are $3, 3, 3, 3, 2, 2, 2, 2, 2, 2$. How many edges does it have?
  options: ["12", "24", "10", "Impossible: such a graph cannot exist"]
  answer: A
  solution: |
    1. The degrees sum to $4 \cdot 3 + 6 \cdot 2 = 24$.
    2. By the handshake lemma, $2|E| = 24$, so $|E| = 12$: **A**.
    3. B is the degree sum, forgetting to halve it. C guesses one edge per vertex. D is wrong: there are 4 odd-degree vertices, an even number, so the lemma raises no objection (and such graphs exist).
- q: |
    Which of these graphs have an Euler circuit? Select all that apply.
  type: multi
  options:
    - "A cycle on 5 vertices"
    - "The complete graph $K_5$"
    - "The complete graph $K_4$"
    - "Two separate triangles"
  answer: [A, B]
  solution: |
    1. Euler's theorem: a connected graph has an Euler circuit exactly when every degree is even.
    2. A: connected, every degree 2. Yes.
    3. B: in $K_5$ every vertex has degree 4. Yes.
    4. C: in $K_4$ every vertex has degree 3, which is odd. No.
    5. D: every degree is 2, but the graph is not connected, so no single closed walk can use the edges of both triangles. No.
    6. So **A and B**.
- q: |
    A tree has 12 vertices. How many edges does it have, and what happens if you add one more edge between two of its vertices?
  options:
    - "11 edges; adding one creates exactly one cycle"
    - "12 edges; adding one creates exactly one cycle"
    - "11 edges; adding one may keep it a tree"
    - "11 edges; adding one creates at least two cycles"
  answer: A
  solution: |
    1. A tree with $n$ vertices has $n - 1 = 11$ edges.
    2. A new edge $\{u, v\}$ together with the unique path from $u$ to $v$ forms a cycle, and any cycle must use the new edge plus a path from $u$ to $v$, which is unique. So exactly one cycle: **A**.
    3. B miscounts the edges. C is impossible: 12 edges on 12 vertices cannot be a tree. D: a second cycle would need a second path between $u$ and $v$ in the tree.
- q: |
    Which graphs are bipartite? Select all that apply.
  type: multi
  options:
    - "A cycle on 6 vertices"
    - "A cycle on 7 vertices"
    - "Every tree"
    - "The complete graph $K_3$"
  answer: [A, C]
  solution: |
    1. A graph is bipartite exactly when it has no odd cycle.
    2. A: its only cycle has length 6, even. Bipartite.
    3. B: it is itself a cycle of odd length 7. Not bipartite.
    4. C: a tree has no cycles at all, so certainly none of odd length. Bipartite (colour by the parity of the depth).
    5. D: $K_3$ is a triangle, a 3-cycle. Not bipartite.
    6. So **A and C**.
- q: |
    What is the smallest possible height of a binary tree with 100 vertices?
  options: ["6", "7", "50", "99"]
  answer: A
  solution: |
    1. A binary tree of height $h$ has at most $2^{h+1} - 1$ vertices.
    2. Height 5 allows at most $63 < 100$; height 6 allows $127 \ge 100$. So the height is at least 6, and filling levels 0 to 5 completely and putting the remaining 37 vertices on level 6 achieves it: **A**.
    3. B is $\lceil \log_2 100 \rceil$, which counts levels rather than height (height counts edges from the root). C and D are heights of unbalanced trees, which are the largest, not the smallest.
:::

## Exercises

In the exercises, a graph is given by its number of vertices `n` (the vertices are `0, 1, ..., n-1`) and
a list `edges` of pairs `(u, v)`.

:::exercise [easy] Degrees
Write `degrees(n, edges)` returning the list of the degrees of vertices `0` to `n - 1`.

```python starter
def degrees(n, edges):
    pass
```

```python tests
assert degrees(4, [(0, 1), (1, 2), (2, 0), (2, 3)]) == [2, 2, 3, 1]
assert degrees(3, []) == [0, 0, 0]
import random
random.seed(2)
for _ in range(20):
    n = random.randint(1, 12)
    E = list({tuple(sorted(random.sample(range(n), 2))) for _ in range(15)}) if n > 1 else []
    d = degrees(n, E)
    assert sum(d) == 2 * len(E), "handshake lemma"
    assert sum(x % 2 for x in d) % 2 == 0, "even number of odd vertices"
```

:::solution
```python
def degrees(n, edges):
    deg = [0] * n
    for u, v in edges:
        deg[u] += 1
        deg[v] += 1
    return deg
```
Each edge adds 1 to the degree of **each** endpoint; that single line is the whole proof of the
handshake lemma, and the tests check the lemma and its corollary on random graphs.
:::
:::

:::exercise [easy] Is it a tree?
Write `is_tree(n, edges)` that returns `True` exactly when the graph is a tree. Use the
characterisation "connected with $n - 1$ edges".

```python starter
def is_tree(n, edges):
    pass
```

```python tests
assert is_tree(1, [])
assert is_tree(4, [(0, 1), (1, 2), (1, 3)])
assert not is_tree(4, [(0, 1), (1, 2), (2, 0)]), "a triangle plus an isolated vertex: 3 edges but not connected"
assert not is_tree(3, [(0, 1), (1, 2), (2, 0)]), "a cycle"
assert not is_tree(4, [(0, 1), (2, 3)]), "a forest with two trees"
assert is_tree(6, [(i, i + 1) for i in range(5)]), "a path"
assert is_tree(6, [(0, i) for i in range(1, 6)]), "a star"
```

:::hint
First compare `len(edges)` with `n - 1`. Then run a BFS or DFS from vertex 0 and check that it reaches
all `n` vertices.
:::

:::solution
```python
def is_tree(n, edges):
    if len(edges) != n - 1:
        return False
    adj = {v: [] for v in range(n)}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    seen = {0}
    stack = [0]
    while stack:
        u = stack.pop()
        for w in adj[u]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return len(seen) == n
```
By the characterisation theorem, connected plus $n - 1$ edges is enough: you never need to look for
cycles. The edge count is checked first because it is cheap. The search uses a stack instead of a
queue (depth-first search); for reachability either works.
:::
:::

:::exercise [medium] Connected components
Write `components(n, edges)` returning the connected components as a list of sets, in any order.

```python starter
def components(n, edges):
    pass
```

```python tests
def norm(cs):
    return sorted(sorted(c) for c in cs)
assert norm(components(7, [(0, 1), (1, 2), (3, 4)])) == [[0, 1, 2], [3, 4], [5], [6]]
assert norm(components(3, [])) == [[0], [1], [2]]
assert norm(components(5, [(0, 4), (4, 3), (3, 2), (2, 1)])) == [[0, 1, 2, 3, 4]]
import networkx as nx, random
random.seed(7)
for _ in range(20):
    n = random.randint(1, 20)
    E = [tuple(random.sample(range(n), 2)) for _ in range(random.randint(0, n))] if n > 1 else []
    G = nx.Graph(); G.add_nodes_from(range(n)); G.add_edges_from(E)
    assert norm(components(n, E)) == norm(nx.connected_components(G))
```

:::hint
Loop over the vertices; whenever you meet one not yet seen, run BFS from it, and everything it reaches
is a new component.
:::

:::solution
```python
from collections import deque

def components(n, edges):
    adj = {v: [] for v in range(n)}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    seen, comps = set(), []
    for s in range(n):
        if s in seen:
            continue
        comp = {s}
        queue = deque([s])
        while queue:
            u = queue.popleft()
            for w in adj[u]:
                if w not in comp:
                    comp.add(w)
                    queue.append(w)
        comps.append(comp)
        seen |= comp
    return comps
```
Components are the equivalence classes of "joined by a path", so, exactly as in lesson 5's
`classes` exercise, each new unseen vertex starts a new class, which BFS fills in. Every vertex and
every edge is handled a constant number of times: $O(n + m)$. The tests compare with the `networkx`
library's `connected_components`.
:::
:::

:::exercise [medium] Two colours
Write `two_colour(n, edges)` that returns a list `colour` of 0s and 1s with `colour[u] != colour[v]` for
every edge, or `None` if the graph is not bipartite.

```python starter
def two_colour(n, edges):
    pass
```

```python tests
def ok(n, E, c):
    return c is not None and len(c) == n and all(c[u] != c[v] for u, v in E)
E = [(i, (i + 1) % 6) for i in range(6)]
assert ok(6, E, two_colour(6, E)), "an even cycle is bipartite"
assert two_colour(5, [(i, (i + 1) % 5) for i in range(5)]) is None, "an odd cycle is not"
assert ok(4, [], two_colour(4, []))
E = [(0, 1), (2, 3), (3, 4), (4, 2)]
assert two_colour(5, E) is None, "the triangle is in a second component"
E = [(0, 3), (0, 4), (1, 4), (2, 5), (1, 5)]
assert ok(6, E, two_colour(6, E))
```

:::hint
Run BFS from every uncoloured vertex, giving each newly found vertex the opposite colour of the vertex
it was found from. Afterwards (or during the search) check every edge. Remember that the graph may
have several components.
:::

:::solution
```python
from collections import deque

def two_colour(n, edges):
    adj = {v: [] for v in range(n)}
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    colour = [None] * n
    for s in range(n):
        if colour[s] is not None:
            continue
        colour[s] = 0
        queue = deque([s])
        while queue:
            u = queue.popleft()
            for w in adj[u]:
                if colour[w] is None:
                    colour[w] = 1 - colour[u]
                    queue.append(w)
                elif colour[w] == colour[u]:
                    return None          # an edge inside one colour class: an odd cycle exists
    return colour
```
Colouring by BFS gives each vertex the parity of its distance from the start of its component, which
is exactly the colouring in the proof of Kőnig's theorem. If any edge joins two vertices of equal
colour, the proof shows there is an odd cycle, so **no** 2-colouring exists, not just this one. Running
from every uncoloured vertex handles graphs with several components, which the fourth test checks.
:::
:::

:::exercise [medium] Is a degree sequence possible?
A list of numbers is **graphical** if some simple graph has exactly those degrees. The
**Havel–Hakimi** test decides it: sort the list in decreasing order, remove the largest entry $d$, and
subtract 1 from each of the next $d$ entries. The original list is graphical if and only if the new one
is (with any negative entry, or $d$ larger than the number of remaining entries, meaning "not
graphical"). A list of zeros is graphical. Write `is_graphical(seq)`.

```python starter
def is_graphical(seq):
    pass
```

```python tests
from itertools import combinations, product
assert is_graphical([3, 3, 3, 3])          # K4
assert not is_graphical([3, 3, 3, 3, 3, 3, 3]), "7 vertices of degree 3: odd sum"
assert is_graphical([3] * 8)
assert not is_graphical([3, 3, 1, 1]), "degree sum is even but it is still impossible"
assert is_graphical([]) and is_graphical([0, 0])
assert not is_graphical([1])
# brute force: all degree sequences of all graphs on 5 vertices
pairs = list(combinations(range(5), 2))
real = set()
for bits in product([0, 1], repeat=len(pairs)):
    d = [0] * 5
    for (u, v), b in zip(pairs, bits):
        if b:
            d[u] += 1; d[v] += 1
    real.add(tuple(sorted(d)))
for seq in product(range(5), repeat=5):
    assert is_graphical(list(seq)) == (tuple(sorted(seq)) in real), f"{seq}"
```

:::hint
Use a loop: while the list has a positive entry, sort it in decreasing order, pop the first entry `d`,
and return `False` if `d > len(seq)`; otherwise subtract 1 from the first `d` entries and return
`False` if any becomes negative.
:::

:::solution
```python
def is_graphical(seq):
    seq = list(seq)
    while seq:
        seq.sort(reverse=True)
        d = seq.pop(0)
        if d == 0:
            return True                 # the largest is 0, so all are 0
        if d > len(seq):
            return False
        for i in range(d):
            seq[i] -= 1
            if seq[i] < 0:
                return False
    return True
```
One direction of the theorem is easy: if the shorter list is realised by a graph, add a new vertex
joined to the $d$ vertices whose degrees were decreased. The other direction is the clever part: if the
original list is realised by some graph, you can swap edges around so that the vertex of largest
degree is joined to the $d$ vertices of next-largest degree, and then deleting it realises the
shorter list. The brute force over all $2^{10} = 1024$ graphs on 5 vertices confirms the test on every
possible list. Note that $[3, 3, 1, 1]$ passes the handshake parity test but is not graphical: the
two vertices of degree 3 would each need three neighbours among only three others, forcing the two
degree-1 vertices to have degree 2.
:::
:::

:::exercise [hard] Finding an Euler circuit
Write `euler_circuit(n, edges)` returning a list of vertices $v_0, v_1, \dots, v_m = v_0$ that walks
along every edge exactly once (`edges` may contain repeated pairs: it is a multigraph), or `None` if no
Euler circuit exists. If there are no edges, return `[0]`. Vertices with no edges may be ignored when
checking connectivity.

```python starter
def euler_circuit(n, edges):
    pass
```

```python tests
from collections import Counter
def check(n, E):
    c = euler_circuit(n, E)
    assert c is not None, f"{E} has an Euler circuit"
    assert c[0] == c[-1], "the walk must be closed"
    used = Counter(frozenset(p) for p in zip(c, c[1:]))
    assert used == Counter(frozenset(e) for e in E), "every edge exactly once"
check(3, [(0, 1), (1, 2), (2, 0)])
check(5, [(0, 1), (1, 2), (2, 0), (0, 3), (3, 4), (4, 0)])           # a bow tie
check(4, [(0, 1), (0, 1), (1, 2), (2, 3), (3, 1), (1, 0), (0, 1)])    # a multigraph
check(6, [(a, b) for a in range(5) for b in range(a + 1, 5)])          # K5, vertex 5 unused
assert euler_circuit(4, [(a, b) for a in range(4) for b in range(a + 1, 4)]) is None, "K4 has odd degrees"
assert euler_circuit(6, [(0, 1), (1, 2), (2, 0), (3, 4), (4, 5), (5, 3)]) is None, "not connected"
konigsberg = [(0, 1), (0, 1), (0, 2), (0, 2), (0, 3), (1, 3), (2, 3)]
assert euler_circuit(4, konigsberg) is None
assert euler_circuit(3, []) == [0]
```

:::hint
Check the conditions first: all degrees even, and all vertices with edges in one component. Then use
**Hierholzer's algorithm** with a stack: start with `stack = [start]`; repeatedly look at the top
vertex `u`; if it has an unused edge, mark the edge used and push the other end; if not, pop `u` onto
the output. The output, reversed, is the circuit. Give each edge an index so that repeated pairs are
handled correctly.
:::

:::solution
```python
def euler_circuit(n, edges):
    if not edges:
        return [0]
    adj = {v: [] for v in range(n)}
    for i, (u, v) in enumerate(edges):
        adj[u].append((v, i))
        adj[v].append((u, i))
    if any(len(adj[v]) % 2 for v in range(n)):
        return None
    start = edges[0][0]
    seen, stack = {start}, [start]              # connectivity check
    while stack:
        u = stack.pop()
        for w, _ in adj[u]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    if any(adj[v] and v not in seen for v in range(n)):
        return None
    used = [False] * len(edges)
    pos = {v: 0 for v in range(n)}              # next adjacency entry to look at
    stack, circuit = [start], []
    while stack:
        u = stack[-1]
        while pos[u] < len(adj[u]) and used[adj[u][pos[u]][1]]:
            pos[u] += 1
        if pos[u] == len(adj[u]):
            circuit.append(stack.pop())         # no unused edge: u is finished
        else:
            w, i = adj[u][pos[u]]
            used[i] = True
            stack.append(w)
    return circuit[::-1]
```
The stack holds the closed walk currently being built. When the top vertex has no unused edge, the
walk cannot continue from it, so it is moved to the output, and the algorithm backtracks to the
previous vertex, which may still have unused edges: that is where a new closed walk is spliced in,
exactly as in the proof of Euler's theorem. The pointer `pos[u]` means each adjacency entry is looked at
once, so the algorithm runs in $O(n + m)$. Edge indices make the multigraph work: the two parallel
bridges of Königsberg are different edges with the same endpoints.
:::
:::

:::exercise [hard] Prüfer codes and Cayley's formula
The **Prüfer code** of a tree on vertices $0, \dots, n-1$ ($n \ge 2$) is built by repeating $n - 2$
times: remove the leaf with the **smallest label**, and write down its neighbour. Write
`prufer_encode(n, edges)` returning the code as a list, and `prufer_decode(code)` returning the tree's
edges (as a list of pairs in any order). Then use them to check Cayley's formula, $n^{n-2}$ labelled
trees, by brute force for small $n$.

```python starter
def prufer_encode(n, edges):
    pass

def prufer_decode(code):
    pass
```

```python tests
from itertools import combinations, product
assert prufer_encode(6, [(0, 3), (1, 3), (2, 3), (3, 4), (4, 5)]) == [3, 3, 3, 4]
assert sorted(map(sorted, prufer_decode([3, 3, 3, 4]))) == [[0, 3], [1, 3], [2, 3], [3, 4], [4, 5]]
assert prufer_decode([]) in ([(0, 1)], [(1, 0)]), "n = 2: the single edge"
for n in range(2, 7):
    for code in product(range(n), repeat=n - 2):
        E = prufer_decode(list(code))
        assert len(E) == n - 1
        assert prufer_encode(n, E) == list(code), f"round trip failed for {code}"
def is_tree(n, E):
    parent = list(range(n))
    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    for u, v in E:
        ru, rv = find(u), find(v)
        if ru == rv:
            return False
        parent[ru] = rv
    return len(E) == n - 1
for n in range(2, 6):
    pairs = list(combinations(range(n), 2))
    trees = [E for E in combinations(pairs, n - 1) if is_tree(n, E)]
    assert len(trees) == n ** (n - 2), f"Cayley's formula for n = {n}"
    assert len({tuple(prufer_encode(n, list(E))) for E in trees}) == len(trees), "different trees, different codes"
```

:::hint
Encoding: keep the degree of each vertex and an adjacency set; at each step find the smallest vertex of
degree 1, record its only neighbour, and delete it. Decoding: a vertex appears in the code exactly
$\deg(v) - 1$ times, so start with `deg[v] = 1 + code.count(v)`; for each entry `x` of the code, join
`x` to the smallest vertex of degree 1, then decrease both degrees. At the end, two vertices of degree
1 remain: join them.
:::

:::solution
```python
def prufer_encode(n, edges):
    adj = {v: set() for v in range(n)}
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    code = []
    for _ in range(n - 2):
        leaf = min(v for v in range(n) if len(adj[v]) == 1)
        (nb,) = adj[leaf]
        code.append(nb)
        adj[nb].remove(leaf)
        adj[leaf].clear()
    return code

def prufer_decode(code):
    n = len(code) + 2
    deg = [1] * n
    for x in code:
        deg[x] += 1
    edges = []
    for x in code:
        leaf = min(v for v in range(n) if deg[v] == 1)
        edges.append((leaf, x))
        deg[leaf] -= 1                 # leaf is used up (degree 0)
        deg[x] -= 1
    u, v = [w for w in range(n) if deg[w] == 1]
    edges.append((u, v))
    return edges
```
Each vertex $v$ is written down once for every neighbour removed before it, which is $\deg(v) - 1$
times (a leaf: never), and that is what lets the decoder recover the degrees and so the leaf removed at
each step. Since `encode` and `decode` undo each other, they form a **bijection** between labelled trees
on $n$ vertices and sequences in $\{0, \dots, n-1\}^{n-2}$, and the product rule (lesson 1) counts the
sequences: $n^{n-2}$. That is the whole proof of Cayley's formula; the tests confirm the count by
brute force up to $n = 5$ (125 trees) and the round trip for every code up to $n = 6$.
:::
:::

:::summary
- A **graph** is a set of vertices and a set of edges (2-subsets); store sparse graphs as **adjacency lists** (a dictionary of sets), dense ones as **adjacency matrices**.
- **Handshake lemma**: $\sum \deg(v) = 2|E|$, so the number of odd-degree vertices is even; it settles many "is this possible?" questions instantly.
- "Joined by a path" is an equivalence relation whose classes are the **connected components**; **BFS** finds them and all distances from a start vertex in $O(n + m)$.
- A graph is **bipartite** if and only if it has no odd cycle; BFS parity finds a 2-colouring or proves none exists.
- **Euler's theorem**: a connected multigraph has an Euler circuit exactly when all degrees are even (Königsberg fails); Hierholzer's algorithm finds one in linear time. Hamiltonian cycles, by contrast, are NP-complete.
- A **tree** is a connected acyclic graph; with $n$ vertices it has $n - 1$ edges, a unique path between any two vertices, and at least two leaves. Every connected graph has a **spanning tree**.
- A binary tree of height $h$ has at most $2^{h+1} - 1$ vertices, so balanced trees have height $O(\log n)$; there are $n^{n-2}$ labelled trees (Cayley, via Prüfer codes).
:::
