---
title: "Relations and partial orders"
minutes: 80
objectives:
  - "Represent a relation as a set of pairs, a Boolean matrix and a directed graph, and test it for reflexivity, symmetry, antisymmetry and transitivity"
  - "Prove that a relation is an equivalence relation and describe its equivalence classes as a partition"
  - "Compute the transitive closure of a relation with Warshall's algorithm"
  - "Recognise partial orders, draw their Hasse diagrams and find minimal, maximal, least and greatest elements"
  - "Find a topological sort of a finite partial order, and detect when none exists because of a cycle"
---

You type `pip install` and a package manager has to install forty libraries, some of which need
others installed first. A build tool has to compile hundreds of files, each depending on a few
others. A university timetable must respect course prerequisites. In all three, the question is the
same: given a collection of "this must come before that" facts, is there an order that respects all
of them, how do you find it, and what does it mean when there is none? The answer rests on one
idea, the **relation**, and on one special kind of relation, the **partial order**. Relations also
give the mathematical meaning of "the same as" (equivalence), which is what lets you say that 17 and
5 are "the same" on a 12-hour clock, the starting point of the number theory in lesson 7.

## Relations: three ways to see them

You met functions in math-120 (lesson 3): a function $f : A \to B$ pairs every element of $A$ with
exactly one element of $B$. A relation drops the "exactly one".

:::definition Relation
A **relation** from a set $A$ to a set $B$ is a subset $R \subseteq A \times B$. When $(a, b) \in R$
we write $a \mathrel{R} b$ and say "$a$ is related to $b$". A relation from $A$ to itself is a
**relation on** $A$.
:::

So a relation is nothing more than a set of ordered pairs. Familiar examples on the integers are
$<$, $\le$, $=$ and "divides" ($a \mid b$ when $b = ak$ for some integer $k$). Outside mathematics:
"follows" on the users of a social network, "is a prerequisite of" on courses, "imports" on Python
modules. Every function is a relation too, one in which each $a$ appears in exactly one pair.

A relation on a finite set can be shown in three equivalent ways:

* as a **set of pairs**, which is how you store it in Python: `{(1, 2), (2, 3)}`;
* as a **Boolean matrix** $M$ with $M_{ij} = 1$ exactly when $a_i \mathrel{R} a_j$;
* as a **directed graph** (or **digraph**): a dot for each element and an arrow $a \to b$ for each
  pair $(a, b)$. A pair $(a, a)$ becomes a **loop**, an arrow from $a$ back to itself.

Here is "divides" on $A = \{1, 2, 3, 4, 6\}$ in all three forms:

```python run
A = [1, 2, 3, 4, 6]
R = {(a, b) for a in A for b in A if b % a == 0}     # a divides b
print("pairs:", sorted(R))
print("number of pairs:", len(R))

print("\nmatrix (row a, column b, 1 if a | b):")
print("    " + " ".join(f"{b:>2}" for b in A))
for a in A:
    print(f"{a:>2}: " + " ".join(f"{int((a, b) in R):>2}" for b in A))

print("\narrows (loops left out):")
for a, b in sorted(R):
    if a != b:
        print(f"  {a} -> {b}")
```

How many relations are there on a set with $n$ elements? A relation is any subset of the $n^2$
pairs in $A \times A$, so by the counting of lesson 1 there are $2^{n^2}$ of them: already 65,536 for
$n = 4$. That is small enough to search by brute force, which you will do to check the theorems
below.

## Properties of relations

Four properties of a relation $R$ on a set $A$ come up again and again.

:::definition Four properties
* $R$ is **reflexive** if $a \mathrel{R} a$ for every $a \in A$ (every dot has a loop).
* $R$ is **symmetric** if $a \mathrel{R} b$ implies $b \mathrel{R} a$ (every arrow has a return arrow).
* $R$ is **antisymmetric** if $a \mathrel{R} b$ and $b \mathrel{R} a$ together imply $a = b$ (no two
  different elements point at each other).
* $R$ is **transitive** if $a \mathrel{R} b$ and $b \mathrel{R} c$ imply $a \mathrel{R} c$ (every
  two-step path has a shortcut).
:::

Each is a "for all" statement (math-120, lesson 2), so it is proved by taking arbitrary elements and
disproved by **one** counterexample. Let us check the examples:

| Relation | Reflexive | Symmetric | Antisymmetric | Transitive |
|---|---|---|---|---|
| $=$ on $\mathbb{Z}$ | yes | yes | yes | yes |
| $\le$ on $\mathbb{Z}$ | yes | no ($1 \le 2$, $2 \not\le 1$) | yes | yes |
| $<$ on $\mathbb{Z}$ | no ($1 \not< 1$) | no | yes | yes |
| $\mid$ on $\mathbb{Z}^+$ | yes | no ($1 \mid 2$) | yes | yes |
| $\mid$ on $\mathbb{Z}$ | yes | no | no ($2 \mid -2$ and $-2 \mid 2$) | yes |
| "follows" on a network | no | no | no | no |

Notice that **antisymmetric is not the opposite of symmetric**: $=$ is both, and "follows" is
neither. Notice too that $<$ is antisymmetric in an empty way: $a < b$ and $b < a$ never both hold,
so the "if" part is never satisfied and the implication is true (a **vacuous truth**, math-120
lesson 1). The divides relation on all integers fails antisymmetry because $2$ and $-2$ divide each
other, which is why we usually restrict it to positive integers.

Each property translates directly into Python with `all`, mirroring the quantifiers:

```python run
def is_reflexive(A, R):
    return all((a, a) in R for a in A)

def is_symmetric(A, R):
    return all((b, a) in R for (a, b) in R)

def is_antisymmetric(A, R):
    return all(a == b for (a, b) in R if (b, a) in R)

def is_transitive(A, R):
    return all((a, d) in R for (a, b) in R for (c, d) in R if b == c)

A = range(1, 13)
tests = {
    "a divides b": {(a, b) for a in A for b in A if b % a == 0},
    "a < b":       {(a, b) for a in A for b in A if a < b},
    "same parity": {(a, b) for a in A for b in A if a % 2 == b % 2},
    "|a - b| = 1": {(a, b) for a in A for b in A if abs(a - b) == 1},
}
for name, R in tests.items():
    print(f"{name:12}  refl={is_reflexive(A, R)!s:5}  sym={is_symmetric(A, R)!s:5}  "
          f"antisym={is_antisymmetric(A, R)!s:5}  trans={is_transitive(A, R)}")
```

The properties can also be counted. A reflexive relation must contain the $n$ loops and may contain
any of the other $n^2 - n$ pairs, so there are $2^{n^2 - n}$ reflexive relations; you will count
equivalence relations in the exercises and check the count by brute force.

## Equivalence relations and partitions

When we say two things are "the same" in some respect (same remainder, same colour, same
birthday), we mean a relation with three properties.

:::definition Equivalence relation
A relation on $A$ is an **equivalence relation** if it is reflexive, symmetric and transitive. For
$a \in A$, the **equivalence class** of $a$ is $[a] = \{x \in A : x \mathrel{R} a\}$, the set of
everything equivalent to $a$.
:::

The most important example in computing is **congruence modulo $n$**: for a positive integer $n$,
write $a \equiv b \pmod n$ when $n \mid (a - b)$. On a clock, $17 \equiv 5 \pmod{12}$. Another
large family comes from functions: for any function $f$, the relation "$f(a) = f(b)$" (same hash
value, same file extension, same length) is an equivalence relation, called the **kernel** of $f$.
Its classes are the sets of elements with the same value of $f$.

A **partition** of $A$ is a collection of non-empty subsets of $A$, called **blocks**, such that
every element of $A$ lies in exactly one block. The great fact about equivalence relations is that
they *are* partitions, seen another way.

:::theorem Equivalence classes partition the set
If $R$ is an equivalence relation on $A$, then its equivalence classes form a partition of $A$.
Conversely, every partition of $A$ comes from exactly one equivalence relation: "$a$ and $b$ lie in
the same block".
:::

:::proof
Every class is non-empty and every $a$ lies in some class, because $a \in [a]$ by reflexivity. It
remains to show that two classes are either equal or disjoint. Suppose $[a]$ and $[b]$ share an
element $c$, so $c \mathrel{R} a$ and $c \mathrel{R} b$. Take any $x \in [a]$, so $x \mathrel{R} a$.
By symmetry $a \mathrel{R} c$, and by transitivity twice, $x \mathrel{R} a$, $a \mathrel{R} c$,
$c \mathrel{R} b$ give $x \mathrel{R} b$, so $x \in [b]$. Hence $[a] \subseteq [b]$, and the same
argument with $a$ and $b$ swapped gives $[b] \subseteq [a]$, so $[a] = [b]$. For the converse,
"same block" is reflexive, symmetric and transitive because each element lies in exactly one block,
and its classes are exactly the blocks. $\blacksquare$
:::

So to describe an equivalence relation, you only need to list its classes. Congruence modulo 3 on
$\{0, 1, \dots, 11\}$ has three classes, the numbers with remainder 0, 1 and 2:

```python run
A = range(12)
R = {(a, b) for a in A for b in A if (a - b) % 3 == 0}

classes = []
for a in A:
    cls = frozenset(x for x in A if (x, a) in R)
    if cls not in classes:
        classes.append(cls)
for cls in classes:
    print(sorted(cls))

# The kernel of a function: group words by length
words = ["cat", "dog", "mouse", "ox", "horse", "emu", "yak", "zebra"]
by_len = {}
for w in words:
    by_len.setdefault(len(w), []).append(w)
print(by_len)
```

The dictionary at the end is the practical form of the theorem: grouping by a key computes the
equivalence classes of the kernel of the key function in a single pass, without ever building the
set of pairs. Database `GROUP BY`, `itertools.groupby` on sorted data and the **union-find** data
structure (which merges classes as new "these are the same" facts arrive, and which you will meet
in the algorithms track) are all machinery for equivalence classes.

Because equivalence relations and partitions correspond one to one, counting one counts the other.
The number of partitions of an $n$-element set is the **Bell number** $B_n$: $1, 1, 2, 5, 15, 52,
203, \dots$ for $n = 0, 1, 2, \dots$. You will compute them in the exercises.

:::example Congruence modulo $n$ is an equivalence relation
**Problem.** Prove that for every positive integer $n$, congruence modulo $n$ is an equivalence
relation on $\mathbb{Z}$, and describe its classes.

**Plan.** Check the three properties one by one, unpacking "$n \mid x$" as "$x = nk$ for an integer
$k$" (math-120, lesson 4). For the classes, use the division algorithm (lesson 7 states it formally):
every integer $a$ can be written $a = qn + r$ with $0 \le r < n$.

**Solution.**

1. *Reflexive.* $a - a = 0 = n \cdot 0$, so $n \mid (a - a)$ and $a \equiv a$.
2. *Symmetric.* If $a \equiv b$ then $a - b = nk$, so $b - a = n(-k)$ and $b \equiv a$.
3. *Transitive.* If $a - b = nk$ and $b - c = n\ell$, add them: $a - c = n(k + \ell)$, so $a \equiv c$.
4. *Classes.* Write $a = qn + r$ with $0 \le r < n$. Then $a - r = qn$, so $a \equiv r$, and $a$ lies in
   the class $[r]$. Two different remainders $0 \le r < s < n$ are not congruent, because
   $0 < s - r < n$ is not a multiple of $n$. So there are exactly $n$ classes,
   $[0], [1], \dots, [n-1]$, called the **residue classes** modulo $n$. $\blacksquare$

**Check.** For $n = 3$ the code above printed exactly three classes, and $-7 = (-3) \cdot 3 + 2$
lies in $[2]$; Python agrees, since `-7 % 3` is `2`.
:::

## Closures and Warshall's algorithm

A relation may lack a property you need. "Is a direct prerequisite of" is not transitive: if A is
required for B and B for C, then A is needed before C too, but that pair may not be listed. The fix
is to add the fewest pairs that give the property.

:::definition Closure
The **reflexive**, **symmetric** or **transitive closure** of $R$ is the smallest relation that
contains $R$ and has that property. The transitive closure is written $R^+$.
:::

The reflexive closure adds all loops $(a, a)$; the symmetric closure adds the reverse of every pair.
The transitive closure is the interesting one: $a \mathrel{R^+} b$ exactly when there is a path
$a = x_0 \to x_1 \to \dots \to x_k = b$ of one or more arrows in the digraph of $R$. In other
words, $R^+$ is **reachability**: who can reach whom by following arrows. "Can user A see posts
that user B shares, through a chain of reshares?" is a question about the transitive closure of
"follows".

One way to compute $R^+$ is to keep adding the pairs $(a, d)$ for $(a, b), (b, d) \in R^+$ until
nothing changes. A neater way is **Warshall's algorithm** (1962). Number the elements
$a_1, \dots, a_n$. In round $k$, allow paths whose intermediate stops are among $a_1, \dots, a_k$:
$a_i$ reaches $a_j$ through $\{a_1, \dots, a_k\}$ exactly when it already did through
$\{a_1, \dots, a_{k-1}\}$, or it reaches $a_k$ and $a_k$ reaches $a_j$. After round $n$, every
path is allowed.

```python run
def warshall(A, R):
    A = list(A)
    reach = {a: {b for b in A if (a, b) in R} for a in A}
    for k in A:                      # now allow k as an intermediate stop
        for i in A:
            if k in reach[i]:        # i reaches k ...
                reach[i] |= reach[k] # ... so i reaches everything k reaches
    return {(i, j) for i in A for j in reach[i]}

A = ["intro", "loops", "functions", "recursion", "trees"]
direct = {("intro", "loops"), ("loops", "functions"),
          ("functions", "recursion"), ("recursion", "trees")}
closure = warshall(A, direct)
print(len(direct), "direct prerequisites,", len(closure), "after closure")
print("Is intro needed before trees?", ("intro", "trees") in closure)
print("Is trees needed before intro?", ("trees", "intro") in closure)
```

Warshall's algorithm takes $O(n^3)$ steps: $n$ rounds, each looking at $n$ rows of length $n$. For
a large sparse graph you would instead run a search (breadth-first or depth-first, lesson 6) from
each vertex. Either way, the closure is transitive by construction, contains $R$, and is the
smallest such relation, because any transitive relation containing $R$ must contain every pair
joined by a path.

## Partial orders and Hasse diagrams

Prerequisites, "is a subset of", "divides" on positive integers and $\le$ share a shape: they rank
things, but they need not rank every pair.

:::definition Partial order
A **partial order** on $A$ is a relation that is reflexive, antisymmetric and transitive. The pair
$(A, \preceq)$ is a **partially ordered set**, or **poset**. Elements $a, b$ are **comparable** if
$a \preceq b$ or $b \preceq a$, and **incomparable** otherwise. A partial order in which every pair is
comparable is a **total order** (or **linear order**).
:::

$\le$ on numbers is total. Divisibility on $\{1, \dots, 12\}$ is only partial: 4 and 6 are
incomparable, since neither divides the other. $\subseteq$ on the subsets of $\{x, y\}$ is partial:
$\{x\}$ and $\{y\}$ are incomparable. A **strict partial order** $\prec$ (irreflexive and transitive,
like $<$ or $\subsetneq$) is the same information with the loops removed; you can pass between the
two by adding or deleting the pairs $(a, a)$.

Drawing every arrow of a partial order is cluttered, because transitivity forces many of them. A
**Hasse diagram** keeps only the essential ones. Say $b$ **covers** $a$ if $a \prec b$ and there is
no $c$ with $a \prec c \prec b$. The Hasse diagram draws an edge for each covering pair, with the
larger element higher on the page, and leaves out loops and arrowheads: "up" means "bigger", and
every other comparison is a path going upwards. Here is divisibility on the divisors of 12:

```text
         12
        /  \
       4    6
        \  / \
         2    3
          \  /
           1
```

$2 \mid 12$ is not drawn directly; it is the upward path $2 - 4 - 12$ (or $2 - 6 - 12$). The code
below finds the covering pairs, which is all you need to draw any Hasse diagram:

```python run
def covers(A, leq):
    """Pairs (a, b) such that b covers a in the partial order leq."""
    lt = lambda x, y: x != y and leq(x, y)
    return sorted((a, b) for a in A for b in A
                  if lt(a, b) and not any(lt(a, c) and lt(c, b) for c in A))

divisors_12 = [d for d in range(1, 13) if 12 % d == 0]
print(covers(divisors_12, lambda a, b: b % a == 0))

subsets = [frozenset(s) for s in [(), ("x",), ("y",), ("z",), ("x", "y"), ("x", "z"), ("y", "z"), ("x", "y", "z")]]
show = lambda s: "{" + ",".join(sorted(s)) + "}"
for a, b in covers(subsets, lambda a, b: a <= b):
    print(show(a), "is covered by", show(b))
```

The subsets of a 3-set form a cube when drawn this way; the subsets of an $n$-set form an
$n$-dimensional cube with $n2^{n-1}$ covering pairs, one for each way of adding one element.

Posets have their own vocabulary of extremes. An element $m$ is **minimal** if nothing is strictly
below it, and **maximal** if nothing is strictly above it. It is the **least** element if it is below
*every* element, and the **greatest** if it is above every element. In the divisors of 12, 1 is
least and 12 is greatest. In $\{2, 3, \dots, 12\}$ under divisibility, there is no least element; the
minimal elements are the primes $2, 3, 5, 7, 11$, and the maximal ones are $7, 8, 9, 10, 11, 12$.
A least element is always minimal, and is unique if it exists (if $a$ and $b$ are both least then
$a \preceq b$ and $b \preceq a$, so $a = b$ by antisymmetry), but a poset can have many minimal
elements and no least one. Every **finite** non-empty poset has at least one minimal element: start
anywhere and keep stepping to something strictly smaller; you can never revisit an element (that
would give $a \prec \dots \prec a$, contradicting antisymmetry and transitivity), so the walk must
stop, at a minimal element.

A **chain** is a set of pairwise comparable elements ($1 \mid 2 \mid 4 \mid 12$), and an
**antichain** is a set of pairwise incomparable ones ($\{4, 6\}$, or $\{2, 3\}$). Chains measure how
"tall" a poset is, antichains how "wide"; the aside at the end of the next section says how they are
linked.

## Topological sorting

Back to the opening question: given a partial order of "must come before" facts, put the elements
in one sequence that respects every one of them.

:::definition Topological sort
A **topological sort** (or **linear extension**) of a finite poset $(A, \preceq)$ is a listing
$a_1, a_2, \dots, a_n$ of all its elements such that $a_i \preceq a_j$ implies $i \le j$.
:::

:::theorem Every finite poset has a topological sort
:::

:::proof
By induction on $n = |A|$ (math-120, lesson 6). For $n = 0$ the empty list works. For $n \ge 1$, the
poset has a minimal element $m$ (previous section). Remove it; the rest is still a poset, with
$n - 1$ elements, so by the induction hypothesis it has a topological sort $L$. Put $m$ first and
then $L$. Every requirement $a \preceq b$ with $a \ne b$ is respected: if $a = m$ then $m$ is first; $b$
cannot be $m$, because $m$ is minimal; and requirements between other elements are respected by
$L$. $\blacksquare$
:::

The proof is an algorithm: repeatedly output an element with nothing left before it. That is
**Kahn's algorithm** (1962). Work with the dependency digraph, which only needs to contain enough
arrows that its transitive closure is the order (the covering pairs, or just the dependencies people
wrote down). Keep, for each element, the number of unprocessed arrows coming into it, its
**in-degree**; put every element with in-degree 0 into a queue; repeatedly take one out, append it
to the output, and decrease the in-degree of everything it points to, queueing any that reach 0.
If the queue empties before every element is output, the remaining elements all still wait on each
other: the digraph has a **cycle**, and no valid order exists. That is why a build tool reports a
"circular dependency" instead of hanging.

```python run
from collections import deque

def topo_sort(nodes, edges):
    """edges: pairs (a, b) meaning a must come before b."""
    indeg = {v: 0 for v in nodes}
    out = {v: [] for v in nodes}
    for a, b in edges:
        out[a].append(b)
        indeg[b] += 1
    queue = deque(v for v in nodes if indeg[v] == 0)
    order = []
    while queue:
        v = queue.popleft()
        order.append(v)
        for w in out[v]:
            indeg[w] -= 1
            if indeg[w] == 0:
                queue.append(w)
    if len(order) < len(nodes):
        stuck = [v for v in nodes if indeg[v] > 0]
        raise ValueError(f"cycle among {stuck}")
    return order

tasks = ["fetch", "configure", "compile_lib", "compile_app", "link", "test", "docs", "package"]
deps = [("fetch", "configure"), ("configure", "compile_lib"), ("configure", "compile_app"),
        ("compile_lib", "link"), ("compile_app", "link"), ("link", "test"),
        ("fetch", "docs"), ("test", "package"), ("docs", "package")]
print(topo_sort(tasks, deps))

try:
    topo_sort(["a", "b", "c"], [("a", "b"), ("b", "c"), ("c", "a")])
except ValueError as e:
    print("Error:", e)
```

Each arrow is handled once and each element enters the queue once, so the running time is
$O(|A| + |E|)$ for $|E|$ arrows. Python's standard library has the same algorithm as
`graphlib.TopologicalSorter`, and every package manager, build system (Make, Bazel), spreadsheet
(which cells to recalculate first) and task scheduler runs one.

:::example Planning a build
**Problem.** For the eight build tasks above, find a valid order, count how many valid orders exist,
and find the least number of rounds needed if any number of tasks can run at once in a round
(each task only after all its dependencies finished in earlier rounds).

**Plan.** Kahn's algorithm gives one order. Counting all orders by checking every permutation is
$8! = 40{,}320$ cases, which is fine. For the rounds, give each task a **level**: 0 if it has no
dependencies, otherwise one more than the largest level of its dependencies. Tasks of the same level
never depend on each other, so each level can run as one round.

**Solution.**

```python run
from itertools import permutations

tasks = ["fetch", "configure", "compile_lib", "compile_app", "link", "test", "docs", "package"]
deps = [("fetch", "configure"), ("configure", "compile_lib"), ("configure", "compile_app"),
        ("compile_lib", "link"), ("compile_app", "link"), ("link", "test"),
        ("fetch", "docs"), ("test", "package"), ("docs", "package")]

def valid(order):
    pos = {t: i for i, t in enumerate(order)}
    return all(pos[a] < pos[b] for a, b in deps)

print("valid orders:", sum(valid(p) for p in permutations(tasks)))

level = {}
for t in ["fetch", "configure", "compile_lib", "compile_app", "link", "test", "docs", "package"]:
    level[t] = max((level[a] + 1 for a, b in deps if b == t), default=0)
rounds = {}
for t, l in level.items():
    rounds.setdefault(l, []).append(t)
for l in sorted(rounds):
    print("round", l + 1, ":", rounds[l])
```

1. Kahn's algorithm (previous block) outputs `fetch, configure, docs, compile_lib, compile_app, link,
   test, package`. Every dependency points forwards, so it is valid.
2. Counting: `compile_lib` and `compile_app` can be swapped (2 ways), and `docs` can go anywhere after
   `fetch` and before `package`, which leaves 6 slots among the other 7 tasks. The brute force
   prints $12 = 2 \times 6$.
3. The levels were computed in the order of step 1 (a topological order, so each task's dependencies
   already have levels). The longest chain, `fetch, configure, compile_lib, link, test, package`,
   has 6 tasks, so 6 rounds are needed and 6 suffice.

**Check.** No schedule can beat the length of the longest chain, since its tasks must run one after
another; the level schedule achieves it. This longest chain is the **critical path** of project
planning.
:::

:::aside Chains, antichains and Dilworth's theorem
The example found a general fact: in a finite poset, the length of the longest chain equals the least
number of antichains needed to cover it (**Mirsky's theorem**; the levels are such a cover). Its
harder twin, **Dilworth's theorem**, swaps the roles: the largest antichain has the size of the least
number of chains needed. *Mathematics for Computer Science* (Lehman, Leighton and Meyer) proves both.
:::

:::warning Common mistakes
1. **Treating antisymmetric as "not symmetric".** They are independent: $=$ is both, and "is a
   sibling of" (on people with several siblings) is symmetric but not antisymmetric. Antisymmetry
   says two *different* elements never relate both ways.
2. **Forgetting reflexivity.** $<$ is not a partial order in this lesson's sense, and "lives within
   1 km of" is reflexive and symmetric but **not transitive**, so it is not an equivalence
   relation. Check all required properties, each with its own argument.
3. **Proving transitivity from one example.** "$2 \mid 4$ and $4 \mid 8$ and $2 \mid 8$" checks one
   case. A proof takes arbitrary $a, b, c$; a disproof needs one concrete counterexample.
4. **Drawing transitive edges in a Hasse diagram.** Only covering pairs are drawn. If you draw
   $1 - 4$ as well as $1 - 2 - 4$, the diagram no longer shows what covers what.
5. **Confusing minimal with least.** $\{2, 3, 4\}$ under divisibility has minimal elements 2 and 3
   and no least element. "Minimal" means nothing is below it, not that it is below everything.
6. **Assuming a topological order exists.** It exists exactly when the dependency graph has no
   cycle. An implementation must detect the cycle (Kahn: elements left over) rather than return a
   partial answer.
:::

:::quiz Quick check
- q: |
    Which properties does "divides" have on the positive integers? Select all that apply.
  type: multi
  options: ["Reflexive", "Symmetric", "Antisymmetric", "Transitive"]
  answer: [A, C, D]
  solution: |
    1. Reflexive: $a = a \cdot 1$, so $a \mid a$. True.
    2. Symmetric: $1 \mid 2$ but $2 \nmid 1$. False.
    3. Antisymmetric: if $a \mid b$ and $b \mid a$ with both positive, then $a \le b$ and $b \le a$, so $a = b$. True.
    4. Transitive: if $b = ak$ and $c = b\ell$ then $c = a(k\ell)$. True.
    5. So **A, C and D**: divisibility is a partial order on $\mathbb{Z}^+$.
- q: |
    How many equivalence classes does congruence modulo 4 have on $\{0, 1, 2, \dots, 19\}$, and how big is each?
  options: ["4 classes of 5 elements", "5 classes of 4 elements", "4 classes of different sizes", "20 classes of 1 element"]
  answer: A
  solution: |
    1. The classes are the possible remainders on division by 4: 0, 1, 2, 3, so there are 4 classes.
    2. Each remainder occurs exactly 5 times among 0 to 19 (for example $1, 5, 9, 13, 17$), so each class has 5 elements: **A**.
    3. B swaps the roles of the modulus and the class size. C would be true for a range like 0 to 18. D describes the equality relation, not congruence.
- q: |
    In the Hasse diagram of divisibility on $\{1, 2, 3, 4, 6, 12\}$, which pair is an edge?
  options: ["$1 - 4$", "$2 - 12$", "$3 - 6$", "$4 - 6$"]
  answer: C
  solution: |
    1. An edge joins $a$ to $b$ when $b$ covers $a$: $a \mid b$, $a \ne b$, and nothing lies strictly between them.
    2. $3 \mid 6$ and no divisor of 12 lies strictly between them (it would have to be a multiple of 3 dividing 6, other than 3 and 6). So $3 - 6$ is an edge: **C**.
    3. A: $1 \mid 2 \mid 4$, so 2 lies between. B: $2 \mid 4 \mid 12$. D: 4 and 6 are incomparable, so they are never joined.
- q: |
    How many relations are there on a set with 3 elements?
  options: ["$9$", "$2^3 = 8$", "$2^9 = 512$", "$3^9$"]
  answer: C
  solution: |
    1. A relation is any subset of $A \times A$, which has $3 \times 3 = 9$ pairs.
    2. Each pair is in or out independently: $2^9 = 512$ subsets: **C**.
    3. A counts pairs, not sets of pairs. B counts subsets of $A$. D would allow three choices per pair.
- q: |
    The tasks $a, b, c, d$ have the requirements $a$ before $b$, $a$ before $c$, $b$ before $d$, $c$ before $d$. Which statements are true? Select all that apply.
  type: multi
  options:
    - "There are exactly 2 valid orders."
    - "$a$ is the least element and $d$ the greatest."
    - "$b$ and $c$ are incomparable."
    - "Adding the requirement $d$ before $a$ still leaves a valid order."
  answer: [A, B, C]
  solution: |
    1. $a$ must be first and $d$ last; $b$ and $c$ go in the middle in either order: $abcd$ and $acbd$. A is true.
    2. Every element is reachable from $a$ and reaches $d$, so $a$ is least and $d$ greatest. B is true.
    3. No requirement relates $b$ and $c$, directly or through a path. C is true.
    4. $d$ before $a$ would close the cycle $a \to b \to d \to a$, and a cycle has no topological sort. D is false.
:::

## Exercises

:::exercise [easy] Testing the four properties
Write `properties(A, R)` that returns a dictionary with the keys `"reflexive"`, `"symmetric"`,
`"antisymmetric"` and `"transitive"`, each mapped to `True` or `False`, for the relation `R` (a set of
pairs) on the set `A`.

```python starter
def properties(A, R):
    pass
```

```python tests
A = range(1, 10)
P = properties(A, {(a, b) for a in A for b in A if b % a == 0})
assert P == {"reflexive": True, "symmetric": False, "antisymmetric": True, "transitive": True}, P
P = properties(A, {(a, b) for a in A for b in A if a < b})
assert P == {"reflexive": False, "symmetric": False, "antisymmetric": True, "transitive": True}, P
P = properties(A, {(a, b) for a in A for b in A if (a - b) % 3 == 0})
assert P == {"reflexive": True, "symmetric": True, "antisymmetric": False, "transitive": True}, P
P = properties(A, {(a, b) for a in A for b in A if abs(a - b) <= 1})
assert P["transitive"] is False, "1 ~ 2 and 2 ~ 3 but not 1 ~ 3"
assert P["symmetric"] and P["reflexive"]
P = properties([1, 2, 3], set())
assert P == {"reflexive": False, "symmetric": True, "antisymmetric": True, "transitive": True}, "the empty relation"
```

:::solution
```python
def properties(A, R):
    return {
        "reflexive": all((a, a) in R for a in A),
        "symmetric": all((b, a) in R for (a, b) in R),
        "antisymmetric": all(a == b for (a, b) in R if (b, a) in R),
        "transitive": all((a, d) in R for (a, b) in R for (c, d) in R if b == c),
    }
```
Each property is a "for all" statement, so each is an `all(...)` over the pairs that the statement
talks about. The empty relation on a non-empty set is a good edge case: it is not reflexive (some
loop is missing), but it is symmetric, antisymmetric and transitive **vacuously**, because there are
no pairs to break the rule.
:::
:::

:::exercise [easy] Equivalence classes
Write `classes(A, R)` that returns the equivalence classes of the equivalence relation `R` on `A`, as
a list of sets in any order.

```python starter
def classes(A, R):
    pass
```

```python tests
def norm(cs):
    return sorted(sorted(c) for c in cs)
A = range(10)
assert norm(classes(A, {(a, b) for a in A for b in A if (a - b) % 3 == 0})) == [[0, 3, 6, 9], [1, 4, 7], [2, 5, 8]]
assert norm(classes(A, {(a, a) for a in A})) == [[a] for a in A], "equality: singletons"
assert norm(classes(A, {(a, b) for a in A for b in A})) == [list(A)], "everything related: one class"
W = ["ant", "bee", "wasp", "moth", "fly", "gnat", "beetle"]
assert norm(classes(W, {(x, y) for x in W for y in W if len(x) == len(y)})) == [["ant", "bee", "fly"], ["beetle"], ["gnat", "moth", "wasp"]]
```

:::solution
```python
def classes(A, R):
    result = []
    seen = set()
    for a in A:
        if a not in seen:
            cls = {x for x in A if (x, a) in R}
            result.append(cls)
            seen |= cls
    return result
```
By the theorem, classes are equal or disjoint, so once an element has appeared in a class you never
need to build its class again; `seen` remembers them. Each new element starts a new class. The loop
does $O(|A|^2)$ membership tests; if you know a key function for the relation, grouping by the key in a
dictionary does it in $O(|A|)$.
:::
:::

:::exercise [medium] Transitive closure
Write `transitive_closure(A, R)` returning $R^+$ as a set of pairs. Use Warshall's algorithm, or
repeat "add all shortcuts" until nothing changes.

```python starter
def transitive_closure(A, R):
    pass
```

```python tests
A = range(6)
chain = {(i, i + 1) for i in range(5)}
assert transitive_closure(A, chain) == {(i, j) for i in A for j in A if i < j}
cycle = {(0, 1), (1, 2), (2, 0)}
assert transitive_closure(range(3), cycle) == {(i, j) for i in range(3) for j in range(3)}, "a cycle reaches everything, itself included"
assert transitive_closure(A, set()) == set()
R = {(0, 1), (2, 3), (3, 4)}
assert transitive_closure(A, R) == {(0, 1), (2, 3), (3, 4), (2, 4)}
import random
random.seed(5)
for _ in range(20):
    R = {(random.randrange(7), random.randrange(7)) for _ in range(8)}
    T = transitive_closure(range(7), R)
    assert R <= T, "the closure must contain R"
    assert all((a, d) in T for (a, b) in T for (c, d) in T if b == c), "the closure must be transitive"
```

:::hint
Warshall: keep a dictionary `reach[a]` of the elements `a` reaches. For each `k` in turn, every `i`
that reaches `k` also reaches everything `k` reaches.
:::

:::solution
```python
def transitive_closure(A, R):
    A = list(A)
    reach = {a: {b for (x, b) in R if x == a} for a in A}
    for k in A:
        for i in A:
            if k in reach[i]:
                reach[i] |= reach[k]
    return {(i, j) for i in A for j in reach[i]}
```
After processing `k`, `reach[i]` contains every `j` reachable from `i` by a path whose intermediate
stops are among the elements processed so far. This holds by induction on the number of rounds: a
path through the new stop `k` is a path from `i` to `k` followed by one from `k` to `j`, and both
halves use only earlier stops. After the last round all stops are allowed. The cycle test shows that
$R^+$ can contain loops even when $R$ has none: 0 reaches itself via 1 and 2.
:::
:::

:::exercise [medium] Hasse diagrams
Write `hasse(A, leq)` returning the set of covering pairs `(a, b)` ($b$ covers $a$) of the partial
order given by the function `leq(a, b)`.

```python starter
def hasse(A, leq):
    pass
```

```python tests
div = lambda a, b: b % a == 0
assert hasse([1, 2, 3, 4, 6, 12], div) == {(1, 2), (1, 3), (2, 4), (2, 6), (3, 6), (4, 12), (6, 12)}
assert hasse(range(5), lambda a, b: a <= b) == {(0, 1), (1, 2), (2, 3), (3, 4)}, "a chain"
assert hasse(["x", "y", "z"], lambda a, b: a == b) == set(), "an antichain has no edges"
from itertools import combinations
S = [frozenset(c) for r in range(4) for c in combinations("abc", r)]
H = hasse(S, lambda a, b: a <= b)
assert len(H) == 12, "the cube has 12 edges"
assert all(len(b - a) == 1 for a, b in H)
D = [d for d in range(1, 61) if 60 % d == 0]
assert len(hasse(D, div)) == 20
```

:::hint
`b` covers `a` when `a != b`, `leq(a, b)`, and there is no `c`, different from both, with
`leq(a, c)` and `leq(c, b)`.
:::

:::solution
```python
def hasse(A, leq):
    A = list(A)
    def lt(x, y):
        return x != y and leq(x, y)
    return {(a, b) for a in A for b in A
            if lt(a, b) and not any(lt(a, c) and lt(c, b) for c in A)}
```
This is the definition of covering written as a set comprehension, in $O(n^3)$ time. For the
divisors of 60, $b$ covers $a$ exactly when $b/a$ is prime; counting such pairs by the prime
($2$: divisors $a$ with $2a \mid 60$, and so on) gives $8 + 6 + 6 = 20$. For subsets, $b$ covers $a$
exactly when $b$ has one more element, so the edges are the 12 edges of a cube.
:::
:::

:::exercise [medium] Counting equivalence relations
Write `bell(n)`, the number of equivalence relations (equivalently, partitions) of an $n$-element set,
using the recurrence

$$B_{n+1} = \sum_{k=0}^{n} \binom{n}{k} B_k, \qquad B_0 = 1.$$

Then explain why the recurrence is true.

```python starter
from math import comb

def bell(n):
    pass
```

```python tests
from itertools import product
assert [bell(n) for n in range(9)] == [1, 1, 2, 5, 15, 52, 203, 877, 4140]
def brute(n):
    pairs = [(a, b) for a in range(n) for b in range(n)]
    count = 0
    for bits in product([0, 1], repeat=len(pairs)):
        R = {p for p, k in zip(pairs, bits) if k}
        if (all((a, a) in R for a in range(n)) and all((b, a) in R for (a, b) in R)
                and all((a, d) in R for (a, b) in R for (c, d) in R if b == c)):
            count += 1
    return count
for n in range(4):
    assert bell(n) == brute(n), f"n = {n}"
assert bell(20) == 51724158235372
```

:::hint
Think about the partitions of $\{1, \dots, n+1\}$ and look at the block containing the element
$n + 1$. If that block has $n - k$ *other* elements, which are they, and what is left?
:::

:::solution
```python
from math import comb

def bell(n):
    B = [1]
    for m in range(n):
        B.append(sum(comb(m, k) * B[k] for k in range(m + 1)))
    return B[n]
```
**Why.** In a partition of $\{1, \dots, n+1\}$, the block containing $n + 1$ consists of $n + 1$
together with some set $S$ of the other $n$ elements. Let $k = n - |S|$ be the number of elements
*not* in that block. There are $\binom{n}{n-k} = \binom{n}{k}$ ways to choose $S$, and the $k$
elements left over can be partitioned in $B_k$ ways, independently. Summing over $k$ (the sum rule)
gives the recurrence. The brute force over all $2^{n^2}$ relations confirms the first values; for
$n = 4$ it would already scan 65,536 relations, which is why the formula matters.
:::
:::

:::exercise [hard] Topological sort with cycle detection
Write `topo_sort(nodes, edges)` returning a list of all the nodes in which `a` comes before `b` for
every pair `(a, b)` in `edges`. If no such order exists, raise `ValueError`.

```python starter
def topo_sort(nodes, edges):
    pass
```

```python tests
import random
def check(nodes, edges):
    order = topo_sort(nodes, edges)
    assert sorted(order) == sorted(nodes), "every node exactly once"
    pos = {v: i for i, v in enumerate(order)}
    for a, b in edges:
        assert pos[a] < pos[b], f"{a} must come before {b}"
check(list("abcdef"), [("a", "d"), ("f", "b"), ("b", "d"), ("f", "a"), ("d", "c")])
check([1, 2, 3], [])
check(list(range(10)), [(i, i + 1) for i in range(9)])
random.seed(1)
for _ in range(30):
    n = random.randint(1, 15)
    perm = random.sample(range(n), n)
    edges = {(perm[i], perm[j]) for i in range(n) for j in range(i + 1, n) if random.random() < 0.3}
    check(list(range(n)), list(edges))
for bad in ([("a", "a")], [("a", "b"), ("b", "a")], [("a", "b"), ("b", "c"), ("c", "d"), ("d", "b")]):
    try:
        topo_sort(list("abcd"), bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad} has a cycle: expected ValueError")
```

:::hint
Kahn's algorithm: count in-degrees, start with the nodes of in-degree 0, and when a node is output,
decrease the in-degrees of its successors. If fewer nodes come out than went in, there is a cycle.
:::

:::solution
```python
from collections import deque

def topo_sort(nodes, edges):
    indeg = {v: 0 for v in nodes}
    succ = {v: [] for v in nodes}
    for a, b in edges:
        succ[a].append(b)
        indeg[b] += 1
    queue = deque(v for v in nodes if indeg[v] == 0)
    order = []
    while queue:
        v = queue.popleft()
        order.append(v)
        for w in succ[v]:
            indeg[w] -= 1
            if indeg[w] == 0:
                queue.append(w)
    if len(order) != len(nodes):
        raise ValueError("the dependencies contain a cycle")
    return order
```
**Correctness.** A node enters the queue only when all its predecessors have been output, so every
edge points forwards in `order`. If some node is never output, look at a node left over: it still
has an unprocessed predecessor, which is also left over, which has one too, and so on; among
finitely many nodes this backwards walk must repeat a node, giving a cycle. Conversely a cycle
can never be output, since each node on it waits for the previous one. So the function raises
exactly when a cycle exists. The self-loop `("a", "a")` is the smallest cycle. The random tests
build acyclic graphs by only adding edges that go forward in a hidden random order.
:::
:::

:::exercise [hard] How many topological sorts?
Write `count_linear_extensions(A, leq)`: the number of topological sorts of the finite poset given by
`leq`. It must handle posets of up to 16 elements, so trying all $n!$ orders is too slow. Use
**dynamic programming over subsets**: let $f(S)$ be the number of ways to order the elements of a set
$S$ that is "closed downwards" (whenever $b \in S$ and $a \preceq b$, also $a \in S$).

```python starter
def count_linear_extensions(A, leq):
    pass
```

```python tests
from itertools import permutations
from math import factorial
div = lambda a, b: b % a == 0
def brute(A, leq):
    return sum(all(not (leq(p[j], p[i]) and p[i] != p[j]) for i in range(len(p)) for j in range(i + 1, len(p)))
               for p in permutations(A))
assert count_linear_extensions([1, 2, 3, 4, 6, 12], div) == brute([1, 2, 3, 4, 6, 12], div) == 5
assert count_linear_extensions(list(range(6)), lambda a, b: a == b) == factorial(6), "antichain"
assert count_linear_extensions(list(range(10)), lambda a, b: a <= b) == 1, "chain"
D = [d for d in range(1, 25) if 24 % d == 0]
assert count_linear_extensions(D, div) == brute(D, div)
assert count_linear_extensions(list(range(1, 9)), div) == brute(list(range(1, 9)), div)
two_chains = [(i, j) for i in range(2) for j in range(8)]   # two chains of length 8
assert count_linear_extensions(two_chains, lambda a, b: a[0] == b[0] and a[1] <= b[1]) == 12870, "C(16, 8)"
```

:::hint
Represent $S$ as a bitmask. The last element of an ordering of $S$ must be a maximal element of
$S$, so $f(S) = \sum f(S \setminus \{m\})$ over the maximal elements $m$ of $S$, with
$f(\emptyset) = 1$. Precompute, for each element, a bitmask of the elements strictly above it: $m$ is
maximal in $S$ when that mask has no bit in common with $S$. Memoise with `functools.lru_cache`.
:::

:::solution
```python
from functools import lru_cache

def count_linear_extensions(A, leq):
    A = list(A)
    n = len(A)
    above = [0] * n                   # bitmask of elements strictly above A[i]
    for i in range(n):
        for j in range(n):
            if i != j and leq(A[i], A[j]):
                above[i] |= 1 << j

    @lru_cache(maxsize=None)
    def f(S):
        if S == 0:
            return 1
        total = 0
        for i in range(n):
            if S >> i & 1 and not (above[i] & S):   # A[i] is maximal in S
                total += f(S & ~(1 << i))
        return total

    return f((1 << n) - 1)
```
An ordering of a down-closed set $S$ ends with some element $m$ that has nothing above it inside
$S$, and what comes before is an ordering of $S \setminus \{m\}$, which is still down-closed.
Different last elements give different orderings (the sum rule), so the recurrence is right. Only
down-closed sets are ever reached, at most $2^n$ of them, each costing $O(n)$, so the work is
$O(n2^n)$: about a million steps for $n = 16$, against $16! \approx 2 \times 10^{13}$ permutations.
Two disjoint chains of 8 interleave in $\binom{16}{8} = 12{,}870$ ways (choose which 8 positions the
first chain takes), a check from lesson 2. Counting linear extensions exactly is #P-complete in
general (Brightwell and Winkler, 1991), so an exponential algorithm like this is the realistic
exact method.
:::
:::

:::summary
- A **relation** on $A$ is a set of pairs $R \subseteq A \times A$, shown as pairs, a Boolean matrix or a digraph; there are $2^{n^2}$ relations on an $n$-set.
- The key properties are **reflexive**, **symmetric**, **antisymmetric** and **transitive**; each is a "for all" statement, so one counterexample disproves it. Antisymmetric is not the opposite of symmetric.
- An **equivalence relation** (reflexive, symmetric, transitive) is the same thing as a **partition**: its classes are disjoint and cover the set. Congruence modulo $n$ has the $n$ residue classes $[0], \dots, [n-1]$; grouping by a key computes classes directly.
- The **transitive closure** $R^+$ is reachability by paths; **Warshall's algorithm** computes it in $O(n^3)$.
- A **partial order** is reflexive, antisymmetric and transitive; its **Hasse diagram** shows only covering pairs. Distinguish **minimal** from **least**; every finite non-empty poset has a minimal element.
- Every finite poset has a **topological sort**, found by **Kahn's algorithm** in $O(|A| + |E|)$; a dependency graph has one exactly when it has no cycle.
:::
