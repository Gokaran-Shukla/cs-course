---
title: "Graphs and how to store them"
minutes: 60
objectives:
  - "Use the vocabulary of graphs: vertices, edges, directed, weighted, degree, path, cycle, connected"
  - "Store a graph as an edge list, an adjacency matrix and an adjacency list, and convert between them"
  - "Choose a representation by comparing memory use and the cost of the operations an algorithm needs"
  - "Check a hand-built graph against the networkx library"
---

A city's streets, the London Underground, the friendships on a social network, the web's
links, the order in which you must take university courses, the wires on a circuit board:
all of these are the same mathematical object. Each has *things* (junctions, stations,
people, pages, courses, components) and *connections* between pairs of things. Once you
see that, one algorithm for "find the quickest route between two stations" also finds the
fewest handshakes between two strangers and the cheapest way to wire a building. But an
algorithm can only be as fast as the way you store the connections. This lesson gives you
the vocabulary of graphs and the three standard ways to put one in memory, so that every
later lesson in this module has a solid floor to stand on.

## What a graph is

A **graph** $G = (V, E)$ is a set $V$ of **vertices** (also called **nodes**) and a set
$E$ of **edges**, each edge joining a pair of vertices. We write $n = |V|$ for the number
of vertices and $m = |E|$ for the number of edges. (Some books write $V$ and $E$ for
the counts too, as in "$O(V + E)$"; you will see both.)

```text
    A ---- B            vertices: A, B, C, D, E
    |    / |            edges:    A-B, A-C, B-C, B-D, D-E
    |   /  |
    C      D ---- E
```

Graphs come in a few flavours, and you must always know which one you have:

| Kind | Meaning | Example |
|---|---|---|
| **undirected** | an edge $\{u, v\}$ goes both ways | a two-way street, a friendship |
| **directed** (a **digraph**) | an edge $(u, v)$ goes from $u$ to $v$ only; it is often called an **arc** | a one-way street, "follows" on a social network, a web link |
| **weighted** | each edge carries a number $w(u, v)$: a length, time, cost or capacity | road lengths in metres |
| **unweighted** | all edges count the same | "how many hops?" |

Two vertices joined by an edge are **adjacent**, or **neighbours**. The **degree** of a
vertex in an undirected graph is its number of neighbours. In a directed graph each
vertex has an **out-degree** (arcs leaving it) and an **in-degree** (arcs arriving).

A **path** is a sequence of vertices $v_0, v_1, \dots, v_k$ in which each consecutive pair
is joined by an edge; its **length** is $k$, the number of edges (or, in a weighted graph,
the sum of the edge weights). A **cycle** is a path of at least one edge that returns to
where it started without repeating an edge. In the picture, A-B-C-A is a cycle. An
undirected graph is **connected** if there is a path between every pair of vertices. A
directed graph with no directed cycle is a **directed acyclic graph**, or **DAG**: you
will meet DAGs again in lesson 3, because course prerequisites and build systems are DAGs.

A **simple graph** has no **self-loops** (an edge from a vertex to itself) and no
**parallel edges** (two edges between the same pair). Road networks are not always simple:
two different streets can join the same pair of junctions. Most of this module assumes
simple graphs, and we will say so when it matters.

:::definition The handshake lemma
In any undirected graph, the degrees add up to twice the number of edges:
$$\sum_{v \in V} \deg(v) = 2m.$$
Each edge $\{u, v\}$ adds 1 to the degree of $u$ and 1 to the degree of $v$, so it is
counted exactly twice. A consequence: the number of vertices of odd degree is always even.
:::

How many edges can a graph have? A simple undirected graph on $n$ vertices has at most
$\binom{n}{2} = n(n-1)/2$ edges, so $m = O(n^2)$. A graph with $m$ close to $n^2$ is
called **dense**; one with $m$ close to $n$ is **sparse**. Real networks are almost all
sparse. A street junction meets three or four streets, whether the city has a thousand
junctions or a million, so a road network has $m \approx 1.5\,n$ to $2\,n$, nowhere near
$n^2/2$. Keep that in mind: it decides which representation wins.

## Representation 1: the edge list

The simplest way to store a graph is a plain list of its edges, as pairs (or triples
`(u, v, w)` when weighted). This is how graphs usually arrive: in a file, one edge per line.

```python run
edges = [("A", "B"), ("A", "C"), ("B", "C"), ("B", "D"), ("D", "E")]
vertices = sorted({v for e in edges for v in e})
print("n =", len(vertices), " m =", len(edges))
print("vertices:", vertices)

# Is there an edge between B and D? We have to scan the whole list.
print("B-D?", ("B", "D") in edges or ("D", "B") in edges)
```

An edge list uses $\Theta(m)$ memory and is ideal for algorithms that look at every edge in
turn, such as Kruskal's minimum spanning tree algorithm (lesson 6) and Bellman-Ford
(lesson 5). But it is poor at the question almost every other algorithm asks again and
again: *who are the neighbours of $v$?* Answering that means scanning all $m$ edges.

## Representation 2: the adjacency matrix

Number the vertices $0, 1, \dots, n-1$. The **adjacency matrix** is the $n \times n$ table
$A$ with $A[i][j] = 1$ if there is an edge from $i$ to $j$ and $0$ otherwise. For a
weighted graph, store the weight instead of 1 and use a special value (often $\infty$
or `None`) for "no edge". For an undirected graph the matrix is **symmetric**:
$A[i][j] = A[j][i]$.

```python run
names = ["A", "B", "C", "D", "E"]
index = {name: i for i, name in enumerate(names)}    # name -> row number
edges = [("A", "B"), ("A", "C"), ("B", "C"), ("B", "D"), ("D", "E")]

n = len(names)
A = [[0] * n for _ in range(n)]     # NOT [[0] * n] * n : see the warning below
for u, v in edges:
    i, j = index[u], index[v]
    A[i][j] = 1
    A[j][i] = 1                     # undirected: record both directions

print("   " + "  ".join(names))
for name, row in zip(names, A):
    print(name, row)

print("edge B-D?", A[index["B"]][index["D"]] == 1)   # O(1)
print("degree of B:", sum(A[index["B"]]))            # O(n): scan a whole row
```

The matrix answers "is there an edge from $i$ to $j$?" in $O(1)$ time, which is its great
strength. Its weakness is size: it always uses $\Theta(n^2)$ memory, however few edges
there are, and listing the neighbours of a vertex takes $\Theta(n)$ time because you must
scan its whole row. For a road network of a million junctions, the matrix has $10^{12}$
cells, almost all zero: a terabyte of nothing.

The matrix does have a beautiful algebraic property. Multiply $A$ by itself and entry
$(A^2)[i][j] = \sum_k A[i][k]\,A[k][j]$ counts the vertices $k$ with an edge $i \to k$ and an
edge $k \to j$: the number of **walks** of length 2 from $i$ to $j$. (A **walk** is like a
path but may revisit vertices.) In general, $(A^k)[i][j]$ counts walks of length $k$.

```python run
import numpy as np
A = np.array([[0, 1, 1, 0, 0],
              [1, 0, 1, 1, 0],
              [1, 1, 0, 0, 0],
              [0, 1, 0, 0, 1],
              [0, 0, 0, 1, 0]])
A2 = A @ A
print(A2)
print("walks of length 2 from A to D:", A2[0][3])   # A-B-D
print("diagonal = degrees:", np.diag(A2))           # i -> k -> i for each neighbour k
```

The diagonal of $A^2$ is each vertex's degree, because a walk of length 2 from $i$ back to
$i$ goes out along one edge and straight back. This link between graphs and linear
algebra runs deep: Google's original PageRank was an eigenvector of a matrix built from the
web's link graph.

## Representation 3: the adjacency list

The **adjacency list** stores, for each vertex, the list of its neighbours. In Python the
natural form is a dictionary from vertex to list:

```python run
from collections import defaultdict

edges = [("A", "B"), ("A", "C"), ("B", "C"), ("B", "D"), ("D", "E")]

graph = defaultdict(list)
for u, v in edges:
    graph[u].append(v)
    graph[v].append(u)          # undirected: each edge appears twice

for v in sorted(graph):
    print(v, "->", graph[v])
print("neighbours of B:", graph["B"])                     # O(deg B)
print("degree sum:", sum(len(nb) for nb in graph.values()), "= 2m =", 2 * len(edges))
```

It uses $\Theta(n + m)$ memory: one entry per vertex plus one per edge end. Listing the
neighbours of $v$ takes $\Theta(\deg v)$ time, which is exactly the time you need to look
at them anyway. Since nearly every graph algorithm is "for each vertex, for each neighbour,
do something", the total work is $\sum_v (1 + \deg v) = n + 2m = O(n + m)$. That is why
almost every algorithm in this module is quoted as $O(n + m)$ or close to it, and why the
adjacency list is the default.

For a weighted graph, store `(neighbour, weight)` pairs, or use a dictionary of
dictionaries, `graph[u][v] = w`. The second form also answers "is there an edge $u$-$v$, and
how long is it?" in expected $O(1)$ time, because dictionary lookup is a hash table lookup:

```python run
roads = [("home", "shop", 4), ("home", "park", 2), ("park", "shop", 1),
         ("shop", "school", 5), ("park", "school", 8)]

graph = {}
for u, v, w in roads:
    graph.setdefault(u, {})[v] = w
    graph.setdefault(v, {})[u] = w

print(graph["park"])                       # neighbours with distances
print("park-shop length:", graph["park"]["shop"])
print("home-school edge?", "school" in graph["home"])
```

:::warning Vertices with no edges
A vertex with no edges (an **isolated vertex**) never appears in an edge list, so a
dictionary built only from the edges silently loses it. If the vertex set matters (and it
does when you count components, or report "unreachable"), add every vertex first:
`graph = {v: [] for v in vertices}`, then add the edges.
:::

## Choosing a representation

Here is the comparison that guides every choice in this module, for $n$ vertices and $m$
edges:

| Operation | Edge list | Adjacency matrix | Adjacency list (dict of lists/dicts) |
|---|---|---|---|
| Memory | $\Theta(m)$ | $\Theta(n^2)$ | $\Theta(n + m)$ |
| Is $u$-$v$ an edge? | $O(m)$ | $O(1)$ | $O(\deg u)$, or $O(1)$ expected with dict of dicts |
| List neighbours of $u$ | $O(m)$ | $\Theta(n)$ | $\Theta(\deg u)$ |
| Visit every edge | $\Theta(m)$ | $\Theta(n^2)$ | $\Theta(n + m)$ |
| Add an edge | $O(1)$ | $O(1)$ | $O(1)$ |

The rule of thumb: **use an adjacency list unless you have a reason not to.** Use a matrix
when the graph is dense, when $n$ is small (a few thousand at most), or when you want
linear algebra (matrix powers, eigenvectors). Keep an edge list when the algorithm just
sweeps over all edges.

:::example How much memory for a city?
**Problem.** A city street network has 250,000 junctions and 350,000 two-way street
segments. Estimate the memory for an adjacency matrix of one byte per cell, and for an
adjacency list of about 8 bytes per stored entry.

**Plan.** Count cells for the matrix ($n^2$) and entries for the list ($n$ vertex slots plus
$2m$ edge ends, because each undirected edge is stored at both ends).

**Solution.**

1. Matrix: $n^2 = (2.5 \times 10^5)^2 = 6.25 \times 10^{10}$ cells at 1 byte each: about
   62.5 GB.
2. List: $n + 2m = 250{,}000 + 700{,}000 = 950{,}000$ entries at 8 bytes: about 7.6 MB.
3. Ratio: the matrix is roughly 8,000 times bigger.

```python run
n, m = 250_000, 350_000
matrix_bytes = n * n * 1
list_bytes = (n + 2 * m) * 8
print(f"matrix: {matrix_bytes / 1e9:.1f} GB")
print(f"list:   {list_bytes / 1e6:.1f} MB")
print(f"ratio:  {matrix_bytes / list_bytes:,.0f}x")
print(f"fraction of matrix cells that are 1: {2 * m / (n * n):.6%}")
```

**Check.** Only about 0.001% of the matrix cells would hold a 1. Python's real objects
are bigger than 8 bytes, so the list would really need tens of megabytes, but the
conclusion stands: a matrix is out of the question, and the list fits easily.
:::

## Checking your work with networkx

**networkx** is a Python library of graph data structures and algorithms. It is too
slow for very large graphs but perfect for checking your own code, and it runs in the
browser. Its `Graph` (undirected) and `DiGraph` (directed) are, inside, dictionaries of
dictionaries, just like the weighted adjacency list above.

```python run
import networkx as nx

edges = [("A", "B"), ("A", "C"), ("B", "C"), ("B", "D"), ("D", "E")]
G = nx.Graph()
G.add_edges_from(edges)
G.add_node("F")                                     # an isolated vertex

print("n =", G.number_of_nodes(), " m =", G.number_of_edges())
print("degrees:", dict(G.degree()))
print("neighbours of B:", sorted(G.neighbors("B")))
print("connected?", nx.is_connected(G))             # False, because of F
print("adjacency matrix:")
print(nx.to_numpy_array(G, nodelist=sorted(G.nodes())).astype(int))

D = nx.DiGraph([("A", "B"), ("B", "C"), ("C", "A")])
print("in-degree of A:", D.in_degree("A"), " out-degree of A:", D.out_degree("A"))
print("DAG?", nx.is_directed_acyclic_graph(D))
```

:::example Converting between representations
**Problem.** Write `matrix_to_list(A)` that turns an adjacency matrix (list of lists,
vertices numbered from 0) into an adjacency list `{i: [neighbours]}`, then check it with
networkx on a random graph.

**Plan.** Row $i$ of the matrix lists who $i$ points to: neighbour $j$ wherever
`A[i][j]` is nonzero. Build the dictionary row by row, including vertices with no
neighbours so none are lost. To check, build a networkx graph from the matrix and compare
neighbour sets.

**Solution.**

1. For each row index `i`, collect the column indices `j` with `A[i][j] != 0`.
2. Store them as `adj[i]`, even when the list is empty.
3. Compare with networkx's `from_numpy_array`.

```python run
import random
import numpy as np
import networkx as nx

def matrix_to_list(A):
    return {i: [j for j, x in enumerate(row) if x] for i, row in enumerate(A)}

random.seed(1)
n = 8
A = [[0] * n for _ in range(n)]
for i in range(n):
    for j in range(i + 1, n):
        if random.random() < 0.3:
            A[i][j] = A[j][i] = 1

adj = matrix_to_list(A)
print(adj)

G = nx.from_numpy_array(np.array(A))
ok = all(set(adj[v]) == set(G.neighbors(v)) for v in range(n))
print("agrees with networkx:", ok)
```

**Check.** Every vertex appears as a key, even one with an empty list, and the neighbour
sets match networkx's. The conversion takes $\Theta(n^2)$ time, which is unavoidable:
you must read every cell of the matrix.
:::

## Common mistakes

:::warning Mistakes to watch for
1. **Forgetting the second direction.** In an undirected graph each edge must be added at
   both ends: `graph[u].append(v)` *and* `graph[v].append(u)`. Forget one and a search
   from `v` cannot see `u`. Symptom: the degree sum is $m$ instead of $2m$.
2. **The aliased matrix.** `[[0] * n] * n` makes $n$ references to *one* row, so setting
   `A[0][1] = 1` sets column 1 in every row. Always write `[[0] * n for _ in range(n)]`.
3. **Losing isolated vertices.** A graph built only from edges forgets vertices with no
   edges. Add the vertex set first.
4. **Confusing $O(n + m)$ with $O(n)$.** On a dense graph $m$ can be about $n^2/2$, so
   "linear in the size of the graph" may be quadratic in the number of vertices.
5. **Mixing names and numbers.** Matrices need vertices numbered $0..n-1$; real data has
   names. Keep one `index` dictionary (name to number) and one `names` list (number to
   name), and convert only at the edges of your program.
6. **Parallel edges in a dict of dicts.** `graph[u][v] = w` overwrites an earlier $u$-$v$
   edge. For shortest paths keep the minimum: `graph[u][v] = min(w, graph[u].get(v, inf))`.
:::

:::quiz Quick check
- q: "An undirected simple graph has 10 vertices, each of degree 3. How many edges does it have?"
  options: ["10", "13", "15", "30"]
  answer: C
  solution: |
    1. By the handshake lemma, the degrees add up to $2m$.
    2. The degree sum is $10 \times 3 = 30$, so $2m = 30$ and $m = 15$.
    3. **C**. Option D (30) is the degree sum, which counts every edge twice; A and B have no basis.
- q: "Which representation lists all neighbours of a vertex $v$ in time proportional to $\\deg(v)$?"
  options: ["Edge list", "Adjacency matrix", "Adjacency list", "None of them can"]
  answer: C
  solution: |
    1. The adjacency list stores each vertex's neighbours directly, so reading them costs $\Theta(\deg v)$.
    2. The adjacency matrix needs a scan of the whole row: $\Theta(n)$, even if $v$ has one neighbour.
    3. The edge list needs a scan of all $m$ edges.
    4. So the answer is **C**.
- q: "Which statements are true for a simple undirected graph with adjacency matrix $A$? Select all that apply."
  type: multi
  options: ["$A$ is symmetric", "The diagonal of $A$ is all zeros", "$(A^2)[i][i]$ is the degree of vertex $i$", "$A$ needs $\\Theta(n + m)$ memory"]
  answer: [A, B, C]
  solution: |
    1. A: undirected edges go both ways, so $A[i][j] = A[j][i]$. True.
    2. B: a simple graph has no self-loops, so $A[i][i] = 0$. True.
    3. C: $(A^2)[i][i]$ counts walks $i \to k \to i$, one for each neighbour $k$. True.
    4. D: a matrix always has $n^2$ cells, so it needs $\Theta(n^2)$ memory. False.
    5. So the answer is **A, B and C**.
- q: "What does this print? `A = [[0] * 3] * 3; A[0][1] = 1; print(A[2])`"
  options: ["`[0, 0, 0]`", "`[0, 1, 0]`", "`[1, 0, 0]`", "An error"]
  answer: B
  solution: |
    1. `[[0] * 3] * 3` builds a list holding three references to the *same* row object.
    2. `A[0][1] = 1` changes that one shared row.
    3. `A[2]` is the same row, so it prints **`[0, 1, 0]`**. This is the aliasing bug; use a list comprehension instead.
:::

## Exercises

:::exercise [easy] Build an adjacency list
Write `build_graph(vertices, edges)` that returns an undirected adjacency list as a
dictionary mapping every vertex to a **sorted** list of its neighbours. Every vertex in
`vertices` must appear, even with no edges.

```python starter
def build_graph(vertices, edges):
    # your code here
    pass
```

```python tests
g = build_graph(["A", "B", "C", "D"], [("A", "B"), ("C", "A")])
assert g == {"A": ["B", "C"], "B": ["A"], "C": ["A"], "D": []}, f"got {g}"
assert build_graph([1], []) == {1: []}
g2 = build_graph([0, 1, 2], [(0, 1), (1, 2), (2, 0)])
assert g2 == {0: [1, 2], 1: [0, 2], 2: [0, 1]}, f"got {g2}"
```

:::solution
```python
def build_graph(vertices, edges):
    graph = {v: [] for v in vertices}      # every vertex, even isolated ones
    for u, v in edges:
        graph[u].append(v)
        graph[v].append(u)                 # undirected: both directions
    for v in graph:
        graph[v].sort()
    return graph
```
Starting from `{v: [] for v in vertices}` keeps vertex `D`, which has no edges. Each edge
is appended at both ends because the graph is undirected. Sorting at the end makes the
output predictable, which also makes it easy to test.
:::
:::

:::exercise [easy] In-degrees and out-degrees
Write `degrees(n, arcs)` for a **directed** graph with vertices `0..n-1`. Return a pair of
lists `(indeg, outdeg)` where `indeg[v]` is the number of arcs into `v` and `outdeg[v]` the
number out of `v`.

```python starter
def degrees(n, arcs):
    # your code here
    pass
```

```python tests
assert degrees(3, [(0, 1), (0, 2), (1, 2)]) == ([0, 1, 2], [2, 1, 0])
assert degrees(2, []) == ([0, 0], [0, 0])
indeg, outdeg = degrees(4, [(0, 1), (1, 0), (2, 1), (3, 1)])
assert indeg == [1, 3, 0, 0] and outdeg == [1, 1, 1, 1], (indeg, outdeg)
assert sum(indeg) == sum(outdeg) == 4, "each arc adds one to each total"
```

:::solution
```python
def degrees(n, arcs):
    indeg = [0] * n
    outdeg = [0] * n
    for u, v in arcs:
        outdeg[u] += 1
        indeg[v] += 1
    return indeg, outdeg
```
Each arc $(u, v)$ leaves $u$ and enters $v$, so it adds one to `outdeg[u]` and one to
`indeg[v]`. This is the directed handshake lemma: the in-degrees and the out-degrees each
sum to $m$.
:::
:::

:::exercise [medium] List to matrix
Write `list_to_matrix(adj)` that takes an adjacency list whose vertices are `0..n-1`
(`adj` is a dict from vertex to list of neighbours, possibly directed) and returns the
adjacency matrix as a list of lists of 0s and 1s.

```python starter
def list_to_matrix(adj):
    # your code here
    pass
```

```python tests
assert list_to_matrix({0: [1], 1: [0]}) == [[0, 1], [1, 0]]
assert list_to_matrix({0: [1, 2], 1: [2], 2: []}) == [[0, 1, 1], [0, 0, 1], [0, 0, 0]]
M = list_to_matrix({0: [], 1: [], 2: [0]})
assert M == [[0, 0, 0], [0, 0, 0], [1, 0, 0]], f"rows must not be shared: {M}"
```

:::hint
`n = len(adj)`. Make the matrix with a list comprehension (not `[[0] * n] * n`), then set
`M[u][v] = 1` for every neighbour `v` of every `u`.
:::

:::solution
```python
def list_to_matrix(adj):
    n = len(adj)
    M = [[0] * n for _ in range(n)]
    for u, nbrs in adj.items():
        for v in nbrs:
            M[u][v] = 1
    return M
```
The comprehension builds `n` independent rows; the third test fails with the aliased
version because setting `M[2][0]` would also set `M[0][0]` and `M[1][0]`. The loop does
$\Theta(n + m)$ work, but building the matrix costs $\Theta(n^2)$ anyway.
:::
:::

:::exercise [medium] Reverse a directed graph
The **reverse** (or **transpose**) of a directed graph has every arc turned round: $u \to v$
becomes $v \to u$. It is used in lesson 3 to find strongly connected components. Write
`reverse(adj)` that returns the reversed adjacency list, with the same keys as `adj` and
sorted neighbour lists.

```python starter
def reverse(adj):
    # your code here
    pass
```

```python tests
assert reverse({"a": ["b"], "b": ["c"], "c": []}) == {"a": [], "b": ["a"], "c": ["b"]}
assert reverse({1: [2, 3], 2: [3], 3: [1]}) == {1: [3], 2: [1], 3: [1, 2]}
assert reverse({0: []}) == {0: []}
```

:::hint
Start with an empty list for every vertex. For each arc $u \to v$ in `adj`, append `u` to
the new list of `v`.
:::

:::solution
```python
def reverse(adj):
    rev = {v: [] for v in adj}
    for u, nbrs in adj.items():
        for v in nbrs:
            rev[v].append(u)
    for v in rev:
        rev[v].sort()
    return rev
```
Each arc is visited once, so this takes $O(n + m)$ time (plus the sorting). Initialising
every key first keeps vertices like `"a"`, which nothing points to.
:::
:::

:::exercise [hard] Counting walks
Write `count_walks(A, i, j, k)` returning the number of walks of exactly `k` edges from
vertex `i` to vertex `j` in the graph with adjacency matrix `A` (a list of lists). Use
matrix multiplication; you may use numpy. `k = 0` means "stay put": 1 walk if `i == j`,
else 0.

```python starter
import numpy as np

def count_walks(A, i, j, k):
    # your code here
    pass
```

```python tests
tri = [[0, 1, 1], [1, 0, 1], [1, 1, 0]]
assert count_walks(tri, 0, 0, 0) == 1
assert count_walks(tri, 0, 1, 0) == 0
assert count_walks(tri, 0, 1, 1) == 1
assert count_walks(tri, 0, 0, 2) == 2
assert count_walks(tri, 0, 0, 3) == 2, "0-1-2-0 and 0-2-1-0"
path = [[0, 1, 0], [1, 0, 1], [0, 1, 0]]
assert count_walks(path, 0, 2, 3) == 0, "a path graph is bipartite: no odd walks 0 to 2"
assert count_walks(path, 0, 2, 4) == 2
assert type(count_walks(tri, 0, 0, 2)) is int, "return a plain int"
```

:::hint
`np.linalg.matrix_power(M, k)` computes $M^k$, and $M^0$ is the identity matrix. Convert
the answer with `int(...)` so you return a Python integer, not a numpy one.
:::

:::solution
```python
import numpy as np

def count_walks(A, i, j, k):
    M = np.array(A, dtype=np.int64)
    return int(np.linalg.matrix_power(M, k)[i][j])
```
By induction on $k$: $(A^{k})[i][j] = \sum_t (A^{k-1})[i][t]\,A[t][j]$, which adds up, over
every last step $t \to j$, the number of walks of length $k-1$ from $i$ to $t$. On the
triangle there are 2 closed walks of length 3 from vertex 0, one in each direction round
the triangle. `matrix_power` uses repeated squaring, so it needs only $O(\log k)$ matrix
multiplications. (For large $k$ the counts grow exponentially and int64 can overflow;
Python integers with `dtype=object` avoid that, more slowly.)
:::
:::

:::exercise [hard] Counting triangles
A **triangle** is a set of three vertices that are all adjacent to each other. Write
`triangles(adj)` for an undirected simple graph given as an adjacency list (dict of lists)
that returns the number of triangles. Aim for better than trying all $\binom{n}{3}$
triples, then check your answer with `networkx.triangles`, which returns, for each vertex,
the number of triangles it belongs to.

```python starter
def triangles(adj):
    # your code here
    pass
```

```python tests
import itertools, random
import networkx as nx
assert triangles({0: [1, 2], 1: [0, 2], 2: [0, 1]}) == 1
assert triangles({0: [1], 1: [0, 2], 2: [1]}) == 0
k4 = {v: [u for u in range(4) if u != v] for v in range(4)}
assert triangles(k4) == 4, "the complete graph on 4 vertices has 4 triangles"
random.seed(7)
G = nx.gnp_random_graph(40, 0.2, seed=3)
adj = {v: list(G.neighbors(v)) for v in G}
assert triangles(adj) == sum(nx.triangles(G).values()) // 3
```

:::hint
Turn each neighbour list into a set. For each edge $\{u, v\}$, the triangles through that
edge are the common neighbours `nbr[u] & nbr[v]`. Every triangle has three edges, so if you
look at each edge once you count each triangle three times. Alternatively, only count a
triangle $u < v < w$ in one fixed order.
:::

:::solution
```python
def triangles(adj):
    nbr = {v: set(ns) for v, ns in adj.items()}
    count = 0
    for u in nbr:
        for v in nbr[u]:
            if u < v:                          # each edge once
                for w in nbr[u] & nbr[v]:
                    if v < w:                  # each triangle once: u < v < w
                        count += 1
    return count
```
Requiring $u < v < w$ means each triangle is counted exactly once, in increasing order. The
work is about $\sum_{\{u,v\} \in E} \min(\deg u, \deg v)$, far less than $n^3$ on sparse
graphs. networkx counts each triangle once at each of its three corners, hence the `// 3`
in the test. The matrix view gives a second check: the number of triangles is
$\operatorname{trace}(A^3)/6$, because each triangle gives 6 closed walks of length 3
(3 starting corners times 2 directions).
:::
:::

:::summary
- A **graph** is a set of vertices and a set of edges; edges may be **directed** or undirected, **weighted** or not. Know which kind you have before you choose an algorithm.
- **Degree** counts neighbours; the **handshake lemma** says the degrees sum to $2m$. Paths, cycles, connectivity and DAGs are the words every later lesson uses.
- An **edge list** ($\Theta(m)$ memory) suits algorithms that sweep all edges; an **adjacency matrix** ($\Theta(n^2)$) gives $O(1)$ edge tests and linear algebra ($A^k$ counts walks); an **adjacency list** ($\Theta(n + m)$) gives neighbours in $\Theta(\deg v)$.
- Real networks are **sparse**, so the adjacency list (a dict of lists, or a dict of dicts for weights) is the default, and graph algorithms run in about $O(n + m)$.
- Add both directions for undirected edges, keep isolated vertices, and never build a matrix with `[[0] * n] * n`.
- Use **networkx** to check your own implementations on small and random graphs.
:::
