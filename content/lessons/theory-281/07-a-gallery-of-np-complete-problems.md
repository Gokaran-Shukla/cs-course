---
title: "A gallery of NP-complete problems"
minutes: 130
objectives:
  - "Follow a five-step recipe to prove a problem NP-complete"
  - "Prove CLIQUE, INDEPENDENT-SET, VERTEX-COVER, SUBSET-SUM, 3-COLOR and HAMPATH NP-complete by reductions built from gadgets"
  - "Implement reductions as programs and check them by brute force on small instances"
  - "Choose a practical response to an NP-complete problem: special cases, approximation, parameterised algorithms or solvers"
---

In 1972 Richard Karp published a paper with a list of 21 problems from graph theory, scheduling, logic and number
theory, and a diagram of arrows showing that each one reduces to the next, all starting from satisfiability. The
problems had been studied separately for years by different communities; overnight they became one problem in
21 disguises. Seven years later Michael Garey and David Johnson's book *Computers and Intractability* catalogued over
300 NP-complete problems, and the list now runs to thousands. For a working programmer the practical value is huge:
when your problem turns out to be one of these, you can stop looking for a fast exact algorithm that works on every
input, and start looking for something that works on **yours**. This lesson walks through the most important members
of the gallery, each with a proof, a program and a brute-force check.

## The recipe

To prove a problem $B$ NP-complete:

1. **Show $B \in \mathsf{NP}$.** Describe the certificate and a polynomial-time verifier.
2. **Choose a known NP-complete problem $A$** that looks similar to $B$. 3SAT is the most common starting point, because
   its rigid structure (variables, and clauses of exactly three literals) is easy to imitate with **gadgets**: small
   pieces of the new problem that behave like a variable (two possible states, true and false) or like a clause
   (satisfied by any one of three inputs).
3. **Construct the reduction** $f$: from an instance of $A$, build an instance of $B$.
4. **Prove correctness in both directions**: a yes-instance of $A$ gives a yes-instance of $B$, **and** a yes-instance of
   $B$ (built by $f$) comes from a yes-instance of $A$. The second direction is usually where the care is needed.
5. **Check that $f$ runs in polynomial time**, usually by counting the size of what it builds.

The reductions of this lesson form a tree, all rooted at the Cook-Levin theorem:

```text
                          SAT (Cook-Levin)
                           |
                          3SAT
          +----------------+----------------+-------------------+
          |                |                |                   |
       CLIQUE           3-COLOR         SUBSET-SUM           HAMPATH
          |                                 |                   |
   INDEPENDENT-SET                      PARTITION           HAMCYCLE
          |                                 |                   |
    VERTEX-COVER                        KNAPSACK              TSP
          |
     SET-COVER
```

## Cliques, independent sets and vertex covers

Recall $\mathit{CLIQUE} = \{\langle G, k \rangle : G$ has $k$ vertices that are pairwise adjacent$\}$. It is in NP (lesson 5).

:::theorem
$3\mathit{SAT} \le_p \mathit{CLIQUE}$, so CLIQUE is NP-complete.
:::

:::proof
Let $\phi = (a_1 \lor b_1 \lor c_1) \land \cdots \land (a_k \lor b_k \lor c_k)$ be a 3CNF formula with $k$ clauses. Build a
graph $G$ with $3k$ vertices, one for each literal occurrence, grouped into $k$ **triples** (one per clause). Connect two
vertices by an edge **unless** they are in the same triple, or their literals contradict (one is $x$ and the other
$\lnot x$). Output $\langle G, k \rangle$.

($\Rightarrow$) Suppose an assignment satisfies $\phi$. In each clause pick one true literal; this gives $k$ vertices, one
per triple. Any two are in different triples, and both literals are true, so they cannot be $x$ and $\lnot x$: they are
adjacent. So $G$ has a $k$-clique.

($\Leftarrow$) Suppose $G$ has a $k$-clique. No two of its vertices are in the same triple (those are not adjacent), so it
has exactly one vertex in each triple. No two of its literals contradict, so we can make all of them true at once (set
$x$ true if $x$ is chosen, false if $\lnot x$ is chosen, anything otherwise). Every clause then has a true literal, so
$\phi$ is satisfiable.

$G$ has $3k$ vertices and at most $\binom{3k}{2}$ edges, built in polynomial time.
:::

:::example 3SAT to CLIQUE, checked by brute force
**Problem.** Implement the reduction and check, on random small 3CNF formulas, that $\phi$ is satisfiable exactly when the
graph has a $k$-clique.

**Plan.** Vertices are pairs (clause number, position); the literal at a vertex is looked up in the formula. Decide both
sides by brute force: all assignments for $\phi$, all $k$-subsets of vertices for the clique.

**Solution.**

1. Build the vertex list and the edge set exactly as in the proof.
2. For each random formula (3 variables, up to 4 clauses), compare the two brute-force answers.
3. As a bonus, turn a clique back into a satisfying assignment, which is the ($\Leftarrow$) direction as a program.

```python run
import random
import networkx as nx
from itertools import combinations, product

def sat_to_clique(phi):
    V = [(j, p) for j in range(len(phi)) for p in range(3)]
    lit = lambda v: phi[v[0]][v[1]]
    E = {frozenset((u, v)) for u, v in combinations(V, 2) if u[0] != v[0] and lit(u) != -lit(v)}
    return V, E, len(phi)

def brute_sat(phi, n):
    return next((bits for bits in product([False, True], repeat=n)
                 if all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in phi)), None)

def find_clique(V, E, k):
    """An independent check: networkx lists the maximal cliques; any k vertices of a big one form a k-clique."""
    G = nx.Graph()
    G.add_nodes_from(V)
    G.add_edges_from(tuple(e) for e in E)
    big = next((c for c in nx.find_cliques(G) if len(c) >= k), None)
    return None if big is None else sorted(big)[:k]

def clique_to_assignment(phi, S, n):
    a = [False] * n
    for (j, p) in S:
        l = phi[j][p]
        if l > 0:
            a[l - 1] = True              # negative literals: leave the variable False
    return a

rng = random.Random(7)
counts = [0, 0]
for trial in range(300):
    l = rng.randint(1, 3)                          # few variables, many clauses: plenty of unsatisfiable cases
    phi = [[rng.choice([1, -1]) * rng.randint(1, l) for _ in range(3)] for _ in range(rng.randint(1, 8))]
    V, E, k = sat_to_clique(phi)
    S = find_clique(V, E, k)
    assert (brute_sat(phi, l) is not None) == (S is not None), phi
    if S:
        a = clique_to_assignment(phi, S, l)
        assert all(any(a[abs(l) - 1] == (l > 0) for l in c) for c in phi)
    counts[S is not None] += 1
print(f"300 formulas checked: {counts[1]} satisfiable, {counts[0]} unsatisfiable")
phi = [[1, 1, 2], [-1, -2, -2], [-1, 2, 2]]
V, E, k = sat_to_clique(phi)
print("Sipser's example formula: clique", find_clique(V, E, k))
```

**Check.** Every one of the 300 random formulas agrees, and every clique found translates into a satisfying assignment.
The formula $(x_1 \lor x_1 \lor x_2)(\lnot x_1 \lor \lnot x_2 \lor \lnot x_2)(\lnot x_1 \lor x_2 \lor x_2)$ is Sipser's
illustration; its clique picks $x_2$ from the first clause and $\lnot x_1$ from the second and third, matching the
assignment $x_1 = 0, x_2 = 1$.
:::

Two close relatives follow at once. An **independent set** in $G$ is a set of vertices no two of which are adjacent; a
**vertex cover** is a set of vertices that touches every edge.

* $S$ is a clique in $G$ $\iff$ $S$ is an independent set in the **complement** graph $\overline{G}$ (same vertices, the
  missing edges). So $\mathit{CLIQUE} \le_p \mathit{INDEPENDENT\text{-}SET}$ by $\langle G, k \rangle \mapsto \langle
  \overline{G}, k \rangle$.
* $S$ is an independent set $\iff$ $V \setminus S$ is a vertex cover (an edge with no end in $V \setminus S$ would have
  both ends in $S$). So $\mathit{INDEPENDENT\text{-}SET} \le_p \mathit{VERTEX\text{-}COVER}$ by $\langle G, k \rangle
  \mapsto \langle G, |V| - k \rangle$.

All three are in NP (the set is the certificate), so all three are NP-complete. VERTEX-COVER reduces in turn to
**SET-COVER** (cover a universe with at most $k$ of the given subsets): the universe is the set of edges, and each vertex
gives the subset of edges it touches. The direct reduction $3\mathit{SAT} \le_p \mathit{INDEPENDENT\text{-}SET}$, with its
checker, is this module's project.

```python run
from itertools import combinations

def complement(n, edges):
    E = {frozenset(e) for e in edges}
    return [(u, v) for u, v in combinations(range(n), 2) if frozenset((u, v)) not in E]

def is_independent(S, edges):
    return all(not (u in S and v in S) for u, v in edges)

def is_cover(S, edges):
    return all(u in S or v in S for u, v in edges)

n, edges = 5, [(0, 1), (0, 2), (1, 2), (2, 3), (3, 4)]
for S in [{0, 1, 2}, {0, 3}, {1, 3}]:
    rest = set(range(n)) - S
    print(f"S = {S}: clique in G? {all(frozenset(p) in {frozenset(e) for e in edges} for p in combinations(S, 2))}"
          f"  independent in complement? {is_independent(S, complement(n, edges))}"
          f"  | independent in G? {is_independent(S, edges)}  V-S = {rest} covers G? {is_cover(rest, edges)}")
```

## Numbers: SUBSET-SUM, PARTITION and KNAPSACK

Problems about numbers need gadgets made of **digits**.

:::theorem
$3\mathit{SAT} \le_p \mathit{SUBSET\text{-}SUM}$, so SUBSET-SUM is NP-complete.
:::

:::proof
Let $\phi$ have variables $x_1, \ldots, x_l$ and clauses $c_1, \ldots, c_k$. All numbers are written in decimal with $l + k$
digits: one column per variable, then one per clause. Create:

* for each variable $x_i$, two numbers $y_i$ and $z_i$, each with a 1 in column $x_i$; $y_i$ also has, in column $c_j$, the
  number of times the literal $x_i$ occurs in $c_j$, and $z_i$ the number of times $\lnot x_i$ occurs;
* for each clause $c_j$, two "slack" numbers $g_j$ and $h_j$, each with a single 1 in column $c_j$;
* the target $t$: a 1 in every variable column and a 3 in every clause column, $t = 1\cdots1\,3\cdots3$.

No column ever sums to more than $3 + 2 = 5$, so there are no carries, and a subset hits $t$ exactly when every column
does. In column $x_i$, exactly one of $y_i$, $z_i$ is chosen: that choice **is** a truth assignment ($y_i$ means $x_i$
true). In column $c_j$, the chosen $y$'s and $z$'s contribute the number of true literals in $c_j$, between 0 and 3, and
the slack numbers can add 0, 1 or 2 more.

($\Rightarrow$) Given a satisfying assignment, choose $y_i$ or $z_i$ accordingly. Each clause column then receives 1, 2 or 3
from true literals; top it up to 3 with two, one or none of $g_j, h_j$.

($\Leftarrow$) Given a subset summing to $t$, the variable columns define an assignment. Each clause column sums to 3, of
which the slack numbers give at most 2, so at least one true literal is in each clause: the assignment satisfies $\phi$.

The construction makes $2l + 2k + 1$ numbers of $l + k$ digits each, in polynomial time. (The numbers are exponentially
large in value, but their **length** is polynomial, which is all a reduction needs; with numbers of polynomially bounded
value, the dynamic programme of lesson 5 would solve the problem in polynomial time.)
:::

```python run
import random
from itertools import product, combinations

def sat_to_subset_sum(phi, l):
    k = len(phi)
    def number(var_col, clause_counts):
        digits = [0] * (l + k)
        if var_col is not None:
            digits[var_col] = 1
        for j, c in clause_counts.items():
            digits[l + j] = c
        return int("".join(map(str, digits)))
    S = []
    for i in range(1, l + 1):
        S.append(number(i - 1, {j: c.count(i) for j, c in enumerate(phi) if i in c}))      # y_i
        S.append(number(i - 1, {j: c.count(-i) for j, c in enumerate(phi) if -i in c}))    # z_i
    for j in range(k):
        S += [number(None, {j: 1}), number(None, {j: 1})]                                    # g_j, h_j
    t = int("1" * l + "3" * k)
    return S, t

def brute_subset_sum(S, t):
    return any(sum(c) == t for r in range(len(S) + 1) for c in combinations(S, r))

def brute_sat(phi, l):
    return any(all(any(b[abs(x) - 1] == (x > 0) for x in c) for c in phi) for b in product([0, 1], repeat=l))

phi = [[1, -2, 3], [-1, 2, 2]]
S, t = sat_to_subset_sum(phi, 3)
print("numbers:", S)
print("target: ", t)
rng = random.Random(3)
for trial in range(150):
    l = rng.randint(1, 3)
    phi = [[rng.choice([1, -1]) * rng.randint(1, l) for _ in range(3)] for _ in range(rng.randint(1, 3))]
    assert brute_sat(phi, l) == brute_subset_sum(*sat_to_subset_sum(phi, l)), phi
print("150 random formulas: the reduction agrees with brute force")
```

From SUBSET-SUM, more problems fall quickly. **PARTITION** asks whether a multiset of positive integers splits into two
halves with equal sums (exercise 3 reduces SUBSET-SUM to it). **KNAPSACK** (decision version: items with sizes and values,
is there a set with total size at most $W$ and value at least $V$?) contains SUBSET-SUM as the special case where each
item's value equals its size and $V = W = t$. This is why the $O(nW)$ knapsack algorithm of dsa-231 is
**pseudo-polynomial**: these problems are NP-complete only when the numbers are long.

## Colouring

$\mathit{3COLOR} = \{\langle G \rangle : G$ has a proper colouring with three colours$\}$, a problem with applications from
register allocation to timetabling. 2-colouring is easy (a graph is 2-colourable exactly when it has no odd cycle, which
breadth-first search checks), but three colours make it NP-complete.

:::theorem
$3\mathit{SAT} \le_p \mathit{3COLOR}$, so 3COLOR is NP-complete.
:::

:::proof
Given $\phi$ with variables $x_1, \ldots, x_l$ and clauses $c_1, \ldots, c_k$, build $G$:

1. **Palette.** A triangle on three vertices called $T$, $F$ and $B$ (true, false, base). In any 3-colouring they get three
   different colours; we **name** the colours after them.
2. **Variable gadgets.** For each $x_i$, two vertices $x_i$ and $\lnot x_i$, joined to each other and both joined to $B$.
   So one of them is coloured $T$ and the other $F$: a truth assignment.
3. **OR gadget.** For inputs $a, b$ (vertices coloured $T$ or $F$) and a new output vertex $o$, add new vertices $a', b'$
   and the edges $a a'$, $b b'$, $a' b'$, $a' o$, $b' o$. If $a$ and $b$ are both $F$, then $a'$ and $b'$ avoid $F$ and
   differ, so they are $T$ and $B$, forcing $o = F$. If $a$ or $b$ is $T$, there is a colouring with $o = T$ (if $a = T$,
   colour $a' = F$, $b' = B$, $o = T$; symmetrically for $b$).
4. **Clause gadgets.** For a clause $(\ell_1 \lor \ell_2 \lor \ell_3)$, chain two OR gadgets: $o_1 = \mathrm{OR}(\ell_1,
   \ell_2)$, $o_2 = \mathrm{OR}(o_1, \ell_3)$, and join $o_2$ to both $F$ and $B$, which forces $o_2 = T$.

($\Rightarrow$) Colour the palette, colour each literal vertex $T$ or $F$ by a satisfying assignment, and colour each clause
gadget using step 3: some literal in each clause is $T$, so $o_2$ can be $T$.

($\Leftarrow$) In any 3-colouring, every literal vertex is $T$ or $F$ (it is adjacent to $B$), and $x_i$, $\lnot x_i$ differ:
read off an assignment. If some clause had all three literals $F$, step 3 would force $o_1 = F$ and then $o_2 = F$,
contradicting the edge from $o_2$ to $F$. So every clause has a true literal.

$G$ has $3 + 2l + 6k$ vertices, built in polynomial time.
:::

Exercise 5 asks you to build this graph and check it with a colouring program.

## Paths and tours

$\mathit{HAMPATH}$ (lesson 5) is NP-complete too. Sipser's proof reduces 3SAT to it with a gadget for each variable: a
"diamond" containing a long horizontal row of vertices that a Hamiltonian path must traverse either left-to-right (meaning
$x_i$ true) or right-to-left (false). Each clause is a single vertex, with detour edges into the rows of its three literals,
in the direction that the literal's truth value makes possible; the path can pick up the clause vertex by a detour exactly
when one of its literals is true. Proving that no "cheating" path exists (one that leaves a row through a clause vertex
and never comes back) is the delicate part; see Sipser, Theorem 7.46. The undirected version, $\mathit{UHAMPATH}$, and the
cycle version, $\mathit{HAMCYCLE}$, follow by further small reductions.

The **travelling salesperson problem** in decision form asks: given distances between $n$ cities and a budget $B$, is there
a tour visiting every city exactly once and returning home with total length at most $B$? It is NP-complete:
$\mathit{HAMCYCLE} \le_p \mathit{TSP}$ by giving each edge of the graph length 1 and each non-edge length 2, with budget
$n$ (exercise 4).

## Living with NP-completeness

NP-completeness is a diagnosis, not a death sentence. Here are the main treatments.

* **Look for structure.** Your instances may belong to an easy special case: 2SAT, 2-colouring, vertex cover on trees or
  bipartite graphs (König's theorem plus matching), Hamiltonian paths in tournaments, knapsack with small weights.
* **Exact algorithms that are exponential only in a parameter.** VERTEX-COVER with $k$ small: pick any uncovered edge
  $\{u, v\}$; one of $u, v$ must be in the cover, so branch on the two choices, each reducing $k$ by one. The search tree
  has at most $2^k$ leaves, giving $O(2^k \cdot m)$ time: fine for $k = 30$ on a graph with a million edges. Problems with
  such algorithms are **fixed-parameter tractable** (exercise 6).
* **Approximation.** For optimisation versions, settle for a provably near-optimal answer. VERTEX-COVER has a simple
  2-approximation, shown below. For TSP with distances obeying the triangle inequality, Christofides' algorithm (1976) is
  within a factor $3/2$. Some problems resist even this: unless P = NP, CLIQUE cannot be approximated within $n^{1 -
  \varepsilon}$, a consequence of the PCP theorem.
* **Solvers and heuristics.** Encode the problem for a SAT solver (as lesson 6 did for colouring and queens), an integer
  linear programming solver, or a constraint solver, which combine search with powerful inference; or use local search
  and metaheuristics that find good answers without guarantees.

:::example A 2-approximation for vertex cover
**Problem.** Find a vertex cover at most twice the size of the smallest, in polynomial time.

**Plan.** Repeatedly take an edge with neither end covered, and put **both** ends in the cover.

**Solution.**

1. The edges taken form a **matching** $M$ (no two share a vertex, since each is taken only while both its ends are
   uncovered), and the algorithm returns the $2|M|$ ends.
2. Every edge is covered at the end, otherwise the algorithm would have taken it.
3. Any vertex cover must contain at least one end of each edge of $M$, and these ends are all different. So the optimum is
   at least $|M|$, and the answer $2|M|$ is at most twice the optimum.

```python run
import random
from itertools import combinations

def approx_cover(edges):
    cover = set()
    for u, v in edges:
        if u not in cover and v not in cover:
            cover |= {u, v}
    return cover

def optimum_cover(n, edges):
    for k in range(n + 1):
        for S in combinations(range(n), k):
            if all(u in S or v in S for u, v in edges):
                return set(S)

rng = random.Random(5)
worst = 0
for trial in range(300):
    n = rng.randint(2, 10)
    edges = [(u, v) for u, v in combinations(range(n), 2) if rng.random() < 0.3]
    if not edges:
        continue
    a, opt = approx_cover(edges), optimum_cover(n, edges)
    assert all(u in a or v in a for u, v in edges) and len(a) <= 2 * len(opt)
    worst = max(worst, len(a) / len(opt))
print(f"worst ratio seen: {worst:.2f} (guaranteed at most 2)")
print("a single edge: approx", approx_cover([(0, 1)]), "optimum", optimum_cover(2, [(0, 1)]))
```

**Check.** The ratio never exceeds 2 on 300 random graphs, and a single edge shows the bound is reached. Remarkably, no
polynomial-time algorithm is known with a constant factor better than 2, and under a conjecture called the Unique Games
Conjecture none exists.
:::

:::warning Common mistakes
1. **Proving only one direction of a reduction.** The ($\Leftarrow$) direction, "any solution of the built instance gives a
   solution of the original", is where gadgets cheat. Ask what a solution that does not look like your intended one would
   mean.
2. **Reducing from the problem you want to prove hard.** The direction is "known NP-complete $\le_p$ new problem". Reducing
   your problem to 3SAT shows only that it is in NP.
3. **Exponential-size constructions.** A gadget per variable and clause is fine; a gadget per assignment is not. Check the
   output size is polynomial in the input **length**.
4. **Unary numbers.** In number problems the reduction must write numbers in binary or decimal. Writing SUBSET-SUM's
   numbers in unary would make the instance exponentially long (and SUBSET-SUM in unary is in P).
5. **Forgetting membership in NP.** NP-hard is not NP-complete: give the verifier too.
6. **Giving up on NP-complete problems in practice.** Real instances are often small, structured, or fine with
   approximations; solvers routinely handle problems that are NP-complete in general.
:::

:::quiz Quick check
- q: "In the reduction from 3SAT to CLIQUE, which pairs of vertices are joined by an edge?"
  options: ["Vertices in different triples whose literals do not contradict", "Vertices in the same triple", "Vertices whose literals are equal", "All pairs except those whose literals contradict"]
  answer: A
  solution: |
    1. A clique must pick one literal per clause, so vertices in the same triple must **not** be adjacent: B and D are wrong.
    2. The chosen literals must be simultaneously true, so contradicting pairs ($x$, $\lnot x$) must not be adjacent.
    3. Every other pair is adjacent: **A**. C is too restrictive (different but compatible literals, such as $x_1$ and $x_2$, must be adjacent too).
- q: 'A graph on 10 vertices has an independent set of size 4. What can you conclude? Select all that apply.'
  type: multi
  options: ['It has a vertex cover of size 6', 'Its complement has a clique of size 4', 'It has a clique of size 4', 'It has a vertex cover of size 4']
  answer: [A, B]
  solution: |
    1. The complement of an independent set $S$ is a vertex cover, of size $10 - 4 = 6$: A.
    2. $S$ has no edges inside it in $G$, so all its pairs are edges of $\overline{G}$: a 4-clique there, B.
    3. C confuses $G$ with its complement; D confuses the sizes ($|V| - k$, not $k$).
    4. So **A and B**.
- q: "In the 3SAT to SUBSET-SUM reduction, why is the target 3 in each clause column rather than 1?"
  options: ["Because a clause may have 1, 2 or 3 true literals, and two slack numbers top the column up to exactly 3", "Because each clause has three literals, all of which must be true", "Because base 10 needs it to avoid carries", "Because the slack numbers contribute 3 each"]
  answer: A
  solution: |
    1. A satisfied clause has between 1 and 3 true literals, so its column receives 1 to 3 from the chosen $y$'s and $z$'s.
    2. A fixed target must work for all these cases; the two slack numbers add 0, 1 or 2, so 3 can always be reached, while 0 true literals can reach at most 2.
    3. So **A**. B is wrong (only one true literal is needed), C is not the reason (no column exceeds 5 anyway), D is wrong (each slack number contributes 1).
- q: "Your problem X is NP-complete and you need answers for graphs with 5,000 vertices. Which responses are reasonable? Select all that apply."
  type: multi
  options: ["Check whether your graphs fall into a special case with a polynomial algorithm", "Encode instances for a SAT or integer programming solver", "Use an approximation algorithm with a proven guarantee", "Conclude that no instance of size 5,000 can ever be solved"]
  answer: [A, B, C]
  solution: |
    1. A: many NP-complete problems are easy on trees, bipartite graphs, planar graphs with small parameters, and so on.
    2. B: industrial solvers handle large structured instances routinely.
    3. C: if near-optimal is good enough, approximations give guarantees in polynomial time.
    4. D is wrong: NP-completeness is about the worst case over all inputs, not about your particular instances.
    5. So **A, B and C**.
:::

## Exercises

:::exercise [easy] Independent set to clique
Write `is_to_clique(n, edges, k)` that maps an INDEPENDENT-SET instance (graph on vertices $0, \ldots, n-1$, target $k$) to
a CLIQUE instance `(n, edges2, k2)` with the same answer.

```python starter
def is_to_clique(n, edges, k):
    pass
```

```python tests
import random
from itertools import combinations
def has_clique(n, edges, k):
    E = {frozenset(e) for e in edges}
    return any(all(frozenset(p) in E for p in combinations(S, 2)) for S in combinations(range(n), k))
def has_is(n, edges, k):
    E = {frozenset(e) for e in edges}
    return any(all(frozenset(p) not in E for p in combinations(S, 2)) for S in combinations(range(n), k))
rng = random.Random(1)
for trial in range(300):
    n = rng.randint(1, 7)
    edges = [(u, v) for u, v in combinations(range(n), 2) if rng.random() < 0.5]
    k = rng.randint(0, n)
    assert has_is(n, edges, k) == has_clique(*is_to_clique(n, edges, k)), (n, edges, k)
```

:::solution
```python
from itertools import combinations

def is_to_clique(n, edges, k):
    E = {frozenset(e) for e in edges}
    edges2 = [(u, v) for u, v in combinations(range(n), 2) if frozenset((u, v)) not in E]
    return n, edges2, k
```
A set of vertices has no edges inside it in $G$ exactly when it has all edges inside it in the complement $\overline{G}$.
Building the complement takes $O(n^2)$ time. The same map, read the other way, reduces CLIQUE to INDEPENDENT-SET, so the
two problems are polynomially equivalent.
:::
:::

:::exercise [easy] Which direction?
A student working on a new problem $X$ writes four statements. For each, say what it proves about $X$ (if anything).

1. "I found a polynomial-time reduction from $X$ to SAT."
2. "I found a polynomial-time reduction from 3SAT to $X$."
3. "I found a polynomial-time reduction from $X$ to 2SAT."
4. "I found a polynomial-time reduction from 3SAT to $X$, and a polynomial-time verifier for $X$."

:::solution
1. $X \le_p \mathit{SAT}$: $X$ is in NP (SAT is in NP and NP is closed under $\le_p$). It says nothing about hardness.
2. $3\mathit{SAT} \le_p X$: $X$ is **NP-hard**. Without a verifier, it might not be in NP.
3. $X \le_p 2\mathit{SAT}$ and $2\mathit{SAT} \in \mathsf{P}$: $X \in \mathsf{P}$. (Easy problems reduce to easy problems.)
4. $X$ is **NP-complete**: NP-hard by the reduction, in NP by the verifier.
:::
:::

:::exercise [medium] Subset sum to partition
Write `subset_sum_to_partition(S, t)` returning a list of positive integers that can be split into two parts with equal
sums exactly when some sub-collection of `S` sums to `t`. Assume all numbers in `S` are positive and $0 < t < \sum S$.

```python starter
def subset_sum_to_partition(S, t):
    pass
```

```python tests
import random
from itertools import combinations
def has_subset(S, t):
    return any(sum(c) == t for r in range(len(S) + 1) for c in combinations(S, r))
def can_partition(P):
    total = sum(P)
    return total % 2 == 0 and has_subset(P, total // 2)
rng = random.Random(9)
for trial in range(300):
    S = [rng.randint(1, 20) for _ in range(rng.randint(1, 7))]
    if sum(S) < 2:
        continue
    t = rng.randint(1, sum(S) - 1)
    P = subset_sum_to_partition(S, t)
    assert all(isinstance(x, int) and x > 0 for x in P)
    assert can_partition(P) == has_subset(S, t), (S, t, P)
```

:::hint
Let $\sigma = \sum S$. Add two new numbers chosen so that each must go to a different side, and so that a side containing the
first new number balances exactly when the original numbers on that side sum to $t$. Try $2\sigma - t$ and $\sigma + t$.
:::

:::solution
```python
def subset_sum_to_partition(S, t):
    sigma = sum(S)
    return list(S) + [2 * sigma - t, sigma + t]
```
The total is $\sigma + (2\sigma - t) + (\sigma + t) = 4\sigma$, so each side must sum to $2\sigma$. The two new numbers add up to
$3\sigma > 2\sigma$, so they are on opposite sides. The side with $2\sigma - t$ needs original numbers summing to exactly $t$;
the other side then gets the rest, $\sigma - t$, plus $\sigma + t$, which is $2\sigma$ too. Conversely, a sub-collection summing
to $t$ goes with $2\sigma - t$. The new numbers have only a couple more digits than $\sigma$, so this is polynomial. With
PARTITION in NP (the split is the certificate), PARTITION is NP-complete.
:::
:::

:::exercise [medium] Hamiltonian cycles to TSP
Write `hamcycle_to_tsp(n, edges)` that maps an undirected graph to a TSP instance `(dist, budget)`, where `dist[i][j]` is
the distance between cities `i` and `j` (a symmetric $n \times n$ list of lists with zeros on the diagonal), such that a
tour of length at most `budget` exists exactly when the graph has a Hamiltonian cycle. Assume $n \ge 3$.

```python starter
def hamcycle_to_tsp(n, edges):
    pass
```

```python tests
import random
from itertools import permutations, combinations
def has_hamcycle(n, edges):
    E = {frozenset(e) for e in edges}
    return any(all(frozenset((p[i], p[(i + 1) % n])) in E for i in range(n)) for p in permutations(range(n)) if p[0] == 0)
def best_tour(dist):
    n = len(dist)
    return min(sum(dist[p[i]][p[(i + 1) % n]] for i in range(n)) for p in permutations(range(n)) if p[0] == 0)
rng = random.Random(4)
for trial in range(200):
    n = rng.randint(3, 7)
    edges = [(u, v) for u, v in combinations(range(n), 2) if rng.random() < 0.55]
    dist, budget = hamcycle_to_tsp(n, edges)
    assert all(dist[i][j] == dist[j][i] for i in range(n) for j in range(n)) and all(dist[i][i] == 0 for i in range(n))
    assert (best_tour(dist) <= budget) == has_hamcycle(n, edges), (n, edges)
```

:::solution
```python
def hamcycle_to_tsp(n, edges):
    E = {frozenset(e) for e in edges}
    dist = [[0 if i == j else (1 if frozenset((i, j)) in E else 2) for j in range(n)] for i in range(n)]
    return dist, n
```
A tour uses exactly $n$ legs, each of length 1 or 2, so it has length $n$ exactly when every leg is an edge of the graph,
that is, when the tour is a Hamiltonian cycle. Building the matrix takes $O(n^2)$. The distances 1 and 2 satisfy the triangle
inequality ($2 \le 1 + 1$), so TSP stays NP-complete even for such "metric" instances; that is the setting in which
Christofides' $3/2$-approximation applies.
:::
:::

:::exercise [hard] 3SAT to 3-colouring
Implement the reduction of section 4: `sat_to_3color(phi, l)` takes a 3CNF formula (a list of clauses, each a list of three
non-zero integers over variables $1, \ldots, l$) and returns a graph `(n, edges)` on vertices $0, \ldots, n-1$ that is
3-colourable exactly when $\phi$ is satisfiable. The tests check it with a backtracking colourer.

```python starter
def sat_to_3color(phi, l):
    pass
```

```python tests
import random
from itertools import product
def three_colourable(n, edges):
    adj = [set() for _ in range(n)]
    for u, v in edges:
        if u == v:
            return False
        adj[u].add(v); adj[v].add(u)
    order = sorted(range(n), key=lambda v: -len(adj[v]))
    col = {}
    def go(i):
        if i == n:
            return True
        v = order[i]
        for c in range(3):
            if all(col.get(u) != c for u in adj[v]):
                col[v] = c
                if go(i + 1):
                    return True
                del col[v]
        return False
    return go(0)
def brute_sat(phi, l):
    return any(all(any(b[abs(x) - 1] == (x > 0) for x in c) for c in phi) for b in product([0, 1], repeat=l))
rng = random.Random(21)
for trial in range(150):
    l = rng.randint(1, 3)
    phi = [[rng.choice([1, -1]) * rng.randint(1, l) for _ in range(3)] for _ in range(rng.randint(1, 4))]
    n, edges = sat_to_3color(phi, l)
    assert n <= 3 + 2 * l + 6 * len(phi), "use the construction from the lesson"
    assert three_colourable(n, edges) == brute_sat(phi, l), phi
```

:::hint
Number the vertices: 0, 1, 2 for $T$, $F$, $B$; then two per variable (for $x_i$ and $\lnot x_i$); then six per clause ($a'$,
$b'$, $o_1$ for the first OR gadget and $a'$, $b'$, $o_2$ for the second). Write a helper `vertex_of(literal)`, and a helper
`or_gadget(a, b)` that adds three vertices and five edges and returns the output vertex.
:::

:::solution
```python
def sat_to_3color(phi, l):
    T, F, B = 0, 1, 2
    edges = [(T, F), (F, B), (B, T)]                       # the palette
    vertex_of = lambda lit: 3 + 2 * (abs(lit) - 1) + (lit < 0)
    for i in range(1, l + 1):
        x, nx = vertex_of(i), vertex_of(-i)
        edges += [(x, nx), (x, B), (nx, B)]                # variable gadget
    n = 3 + 2 * l
    def or_gadget(a, b):
        nonlocal n
        a2, b2, o = n, n + 1, n + 2
        n += 3
        edges.extend([(a, a2), (b, b2), (a2, b2), (a2, o), (b2, o)])
        return o
    for l1, l2, l3 in phi:
        o1 = or_gadget(vertex_of(l1), vertex_of(l2))
        o2 = or_gadget(o1, vertex_of(l3))
        edges += [(o2, F), (o2, B)]                        # force the clause output to be T
    return n, edges
```
The palette fixes the meaning of the colours, the variable gadgets turn colourings into assignments, and the OR gadgets
let the clause output be $T$ exactly when some input is $T$. A clause with a repeated literal, such as $(x \lor x \lor y)$,
needs no special case: the OR gadget works with both inputs joined to the same vertex. The graph has $3 + 2l + 6k$ vertices
and $3 + 3l + 12k$ edges, built in linear time.
:::
:::

:::exercise [hard] Vertex cover with a small parameter
Write `vc_at_most_k(edges, k)` that returns a vertex cover of size at most `k` as a set, or `None` if none exists, in time
$O(2^k \cdot m)$ for $m$ edges, by the bounded search tree of section 6. It must handle a graph with thousands of edges
when `k` is small.

```python starter
def vc_at_most_k(edges, k):
    pass
```

```python tests
import random
from itertools import combinations
def min_cover_size(n, edges):
    for k in range(n + 1):
        for S in combinations(range(n), k):
            if all(u in S or v in S for u, v in edges):
                return k
rng = random.Random(10)
for trial in range(200):
    n = rng.randint(1, 9)
    edges = [(u, v) for u, v in combinations(range(n), 2) if rng.random() < 0.35]
    opt = min_cover_size(n, edges)
    for k in range(0, n + 1):
        c = vc_at_most_k(edges, k)
        if k < opt:
            assert c is None, f"no cover of size {k} exists"
        else:
            assert c is not None and len(c) <= k and all(u in c or v in c for u, v in edges), (edges, k, c)
# a big graph: a star of 2000 leaves around each of 5 centres, plus a few extra edges among the centres
big = [(c, 100 + 2000 * c + j) for c in range(5) for j in range(2000)] + [(0, 1), (2, 3)]
c = vc_at_most_k(big, 5)
assert c == {0, 1, 2, 3, 4}
assert vc_at_most_k(big, 4) is None
```

:::hint
Find any edge $(u, v)$ not yet covered. If $k = 0$, fail. Otherwise try putting $u$ in the cover (remove all edges touching $u$
and recurse with $k - 1$), and if that fails try $v$. Each level of recursion costs $O(m)$ to filter the edges, and there are at
most $2^k$ branches.
:::

:::solution
```python
def vc_at_most_k(edges, k):
    if not edges:
        return set()
    if k == 0:
        return None
    u, v = edges[0]
    for w in (u, v):
        rest = [e for e in edges if w not in e]
        sub = vc_at_most_k(rest, k - 1)
        if sub is not None:
            return sub | {w}
    return None
```
Every cover contains $u$ or $v$, so the two branches miss nothing, and each branch uses up one unit of $k$: at most $2^k$
leaves, each path doing $O(m)$ filtering per level, so $O(2^k k m)$ time (a little more care gives $O(2^k m)$). With $k = 5$
and 10,000 edges that is instant, while trying all $\binom{10005}{5}$ sets would take forever. This is **fixed-parameter
tractability**: the exponential part depends only on the parameter $k$, not on the size of the graph. Better branching
rules bring the base below 1.28, and kernelisation (shrinking the graph first, for example by putting any vertex of degree
greater than $k$ straight into the cover) makes such algorithms practical for $k$ in the hundreds.
:::
:::

:::exercise [hard] Two satisfying assignments
Let $\mathit{DOUBLE\text{-}SAT} = \{\langle \phi \rangle : \phi$ has at least two different satisfying assignments$\}$. Prove that
DOUBLE-SAT is NP-complete.

:::hint
For membership in NP, what certificate convinces you? For hardness, reduce SAT: add a new variable that doubles the number of
satisfying assignments without changing whether there is one.
:::

:::solution
**In NP.** A certificate is a pair of assignments. The verifier checks that they differ and that both satisfy $\phi$: polynomial
time.

**NP-hard.** Reduce SAT to DOUBLE-SAT. Given $\phi$ over variables $x_1, \ldots, x_n$, let $y$ be a new variable and output
$\phi' = \phi \land (y \lor \lnot y)$. This is polynomial (it adds one clause).

($\Rightarrow$) If $\phi$ is satisfied by an assignment $a$, then $(a, y = 0)$ and $(a, y = 1)$ are two different satisfying
assignments of $\phi'$.

($\Leftarrow$) If $\phi'$ has two satisfying assignments, then each, restricted to $x_1, \ldots, x_n$, satisfies $\phi$ (the extra
clause is always true), so $\phi$ is satisfiable.

So $\mathit{SAT} \le_p \mathit{DOUBLE\text{-}SAT}$, and DOUBLE-SAT is NP-complete. Note why the trick is needed: simply asking for
"at least two" with no change would not be a reduction, since a formula with exactly one satisfying assignment is in SAT but
not in DOUBLE-SAT.
:::
:::

:::summary
- To prove $B$ NP-complete: give a verifier, pick a known NP-complete problem, build a polynomial-time reduction **to** $B$ (usually from 3SAT, using **variable** and **clause gadgets**), and prove both directions.
- **CLIQUE** (one vertex per literal, edges between compatible literals of different clauses), **INDEPENDENT-SET** (complement graph), **VERTEX-COVER** (complement set) and **SET-COVER** are NP-complete.
- **SUBSET-SUM** (one decimal column per variable and per clause, with slack numbers), **PARTITION** and **KNAPSACK** are NP-complete, but only because the numbers can be long: the pseudo-polynomial algorithms of dsa-231 handle small values.
- **3COLOR** (palette triangle, variable pairs, OR gadgets), **HAMPATH**, **HAMCYCLE** and **TSP** are NP-complete; 2-colouring and 2SAT are in P.
- In practice: exploit special cases, use **fixed-parameter** algorithms ($O(2^k m)$ vertex cover), **approximation** (the matching-based 2-approximation for vertex cover), or SAT, ILP and constraint solvers.
:::
