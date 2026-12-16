---
title: "Space complexity"
minutes: 120
objectives:
  - "Define space complexity classes and relate them to time: $\\mathsf{TIME}(f) \\subseteq \\mathsf{SPACE}(f) \\subseteq \\mathsf{TIME}(2^{O(f)})$"
  - "Prove Savitch's theorem and implement its recursive reachability algorithm"
  - "Define PSPACE, explain why TQBF and two-player games are PSPACE-complete, and evaluate quantified Boolean formulas"
  - "Describe the log-space classes L and NL, with PATH as the central NL-complete problem"
  - "State the hierarchy theorems and draw the map of complexity classes, marking what is known and what is open"
---

Who wins a game of chess on an $n \times n$ board, with perfect play? A "yes, white wins" answer has no obvious short
certificate: to convince you, I would have to show a strategy that answers every possible reply of black, a tree that can be
exponentially large. So the question does not seem to be in NP. Yet a program can settle it by trying every move, then every
reply, and so on, keeping only the current line of play in memory and **reusing** that memory for the next line. Time, once
spent, is gone; memory can be used again. This lesson measures computation by the memory it needs and finds that space is a
surprisingly strong resource: nondeterminism barely helps it (Savitch's theorem), polynomial space contains all of NP, and
games and quantified logic are the natural complete problems.

## Measuring space

:::definition Space complexity
Let $M$ be a deterministic TM that halts on every input. Its **space complexity** is the function $f(n)$ giving the largest
number of tape cells $M$ scans on any input of length $n$. For a nondeterministic decider, take the largest over all branches.

$$
\mathsf{SPACE}(f(n)) = \{L : L \text{ is decided by an } O(f(n)) \text{ space deterministic TM}\}, \qquad
\mathsf{NSPACE}(f(n)) = \{\ldots \text{nondeterministic TM}\}.
$$
:::

Space can be much smaller than time, because cells can be reused. SAT, believed to need exponential time, needs only
**linear space**: try the assignments one after another, **erasing** each before writing the next; the work space is one
assignment plus a little scratch space for evaluating the formula.

Two relations between time and space hold for every machine:

* **Time bounds space.** In $t$ steps a machine scans at most $t$ cells, so $\mathsf{TIME}(f(n)) \subseteq
  \mathsf{SPACE}(f(n))$.
* **Space bounds time.** A machine using $f(n)$ cells (with $f(n) \ge n$) has at most
  $$
  |Q| \cdot f(n) \cdot |\Gamma|^{f(n)} = 2^{O(f(n))}
  $$
  distinct **configurations** (a state, a head position, and tape contents). A decider never repeats a configuration (a
  deterministic machine that did would loop forever), so it halts within $2^{O(f(n))}$ steps:
  $\mathsf{SPACE}(f(n)) \subseteq \mathsf{TIME}(2^{O(f(n))})$.

```python run
def configurations(states, gamma, f):
    return states * f * gamma ** f

for f in [10, 20, 40, 80]:
    print(f"space {f:3}: at most {configurations(20, 4, f):.3e} configurations, so that many steps")
```

For a machine with 20 states and 4 tape symbols, 80 cells already allow about $10^{51}$ configurations: a space bound is
far weaker than the same time bound.

## Savitch's theorem

For time, removing nondeterminism seems to cost an exponential (lesson 5). For space it costs only a square.

:::theorem Savitch's theorem (Walter Savitch, 1970)
For any function $f(n) \ge n$, $\mathsf{NSPACE}(f(n)) \subseteq \mathsf{SPACE}(f(n)^2)$.
:::

The naive simulation (explore the computation tree breadth-first, as in lesson 1) stores whole levels of the tree, which can
be exponentially large. Savitch's idea is to ask a cleverer question recursively: **can configuration $c_1$ reach
configuration $c_2$ in at most $t$ steps?** If $t > 1$, it can exactly when there is a **midpoint** configuration $c_m$ that
$c_1$ reaches in $t/2$ steps and that reaches $c_2$ in $t/2$ steps. Try every possible $c_m$, one at a time, **reusing** the
space.

:::proof
Let $N$ decide $A$ in space $f(n)$. Modify $N$ to erase its tape and move the head to the left end before accepting, so it has
a single accepting configuration $c_{\text{accept}}$. Let $t = 2^{d f(n)}$, where $d$ is a constant such that $N$ has at most
$2^{d f(n)}$ configurations; every accepting branch can be shortened to at most $t$ steps (a branch that repeats a configuration
can cut out the loop).

$\textsc{CanYield}(c_1, c_2, t)$, for $t$ a power of 2:

1. If $t = 1$: accept if $c_1 = c_2$ or $c_1$ yields $c_2$ in one step of $N$ (check directly from $\delta$); else reject.
2. If $t > 1$: for each configuration $c_m$ of $N$ on $w$ using space at most $f(n)$:
   run $\textsc{CanYield}(c_1, c_m, t/2)$ and $\textsc{CanYield}(c_m, c_2, t/2)$; if both accept, accept.
3. Reject.

$M$ = "On input $w$: run $\textsc{CanYield}(c_{\text{start}}, c_{\text{accept}}, 2^{d f(n)})$."

**Correctness** follows by induction on $t$: $\textsc{CanYield}(c_1, c_2, t)$ accepts exactly when $N$ can go from $c_1$ to $c_2$
in at most $t$ steps, because any path of at most $t$ steps has a configuration at its middle.

**Space.** Each recursive call needs to store $c_1$, $c_2$, $t$ and the current $c_m$: $O(f(n))$ cells. The recursion halves $t$
each time, so its depth is $\log_2 t = d f(n) = O(f(n))$. The calls on the stack at any moment use $O(f(n)) \cdot O(f(n)) =
O(f(n)^2)$ space, and space is reused between sibling calls. (Computing $f(n)$ to know $t$ needs care; if $f$ is unknown, try
$f = 1, 2, 3, \ldots$.) So $M$ decides $A$ in space $O(f(n)^2)$.
:::

The same recursion works on any graph: it decides reachability while storing only $O(\log n)$ vertices at a time, at the cost
of a lot of time.

:::example Savitch's algorithm for reachability
**Problem.** Implement $\textsc{CanYield}$ on a directed graph, check it against breadth-first search, and measure its recursion
depth and its number of calls.

**Plan.** Vertices play the role of configurations; the edges are "yields in one step". On $n$ vertices, any path has at most
$n - 1$ steps, so start with $t$ the smallest power of 2 that is at least $n$.

**Solution.**

1. Write `can_yield(u, v, t)` exactly as in the proof, recording the deepest recursion level reached and the number of calls.
2. Compare with BFS on random graphs.
3. Print the depth (the space used, in stored vertices) and the number of calls (the time) as $n$ grows.

```python run
import random
from collections import deque

def savitch_reach(adj, s, t_vertex):
    n = len(adj)
    stats = {"calls": 0, "depth": 0}
    def can_yield(u, v, t, level):
        stats["calls"] += 1
        stats["depth"] = max(stats["depth"], level)
        if t == 1:
            return u == v or v in adj[u]
        return any(can_yield(u, m, t // 2, level + 1) and can_yield(m, v, t // 2, level + 1) for m in range(n))
    t = 1
    while t < n:
        t *= 2
    return can_yield(s, t_vertex, t, 1), stats

def bfs_reach(adj, s, t):
    seen, q = {s}, deque([s])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in seen:
                seen.add(v)
                q.append(v)
    return t in seen

rng = random.Random(8)
for trial in range(300):
    n = rng.randint(1, 8)
    adj = [{v for v in range(n) if v != u and rng.random() < 0.25} for u in range(n)]
    s, t = rng.randrange(n), rng.randrange(n)
    assert savitch_reach(adj, s, t)[0] == bfs_reach(adj, s, t)
print("agrees with BFS on 300 random graphs")
for n in [4, 8, 16]:
    adj = [set() for _ in range(n)]                       # no edges: s cannot reach t, the worst case
    ok, st = savitch_reach(adj, 0, n - 1)
    print(f"n = {n:2}: depth {st['depth']} (stored vertices ~ 3 per level), calls {st['calls']:,}")
```

**Check.** The answers agree with BFS. The recursion depth grows like $\log_2 n$, so only $O(\log n)$ vertices, that is
$O(\log^2 n)$ bits, are stored at once, while BFS keeps a set of up to $n$ vertices. The price is time: the number of calls
grows like $n^{O(\log n)}$, superpolynomially. Savitch's theorem trades time for space.
:::

## PSPACE

$$
\mathsf{PSPACE} = \bigcup_k \mathsf{SPACE}(n^k), \qquad \mathsf{NPSPACE} = \bigcup_k \mathsf{NSPACE}(n^k).
$$

By Savitch's theorem, the square of a polynomial is a polynomial, so $\mathsf{PSPACE} = \mathsf{NPSPACE}$: for polynomial
space, nondeterminism adds nothing. The analogous question for time, P versus NP, is open. Putting the inclusions together:

$$
\mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{PSPACE} = \mathsf{NPSPACE} \subseteq \mathsf{EXPTIME}.
$$

($\mathsf{NP} \subseteq \mathsf{PSPACE}$ because a polynomial-time NTM uses polynomial space, and NPSPACE = PSPACE.
$\mathsf{PSPACE} \subseteq \mathsf{EXPTIME}$ by counting configurations.) Also $\mathsf{coNP} \subseteq \mathsf{PSPACE}$, since
PSPACE is closed under complement.

### Quantified Boolean formulas

A **quantified Boolean formula** puts quantifiers in front of a Boolean formula: $\forall x$ ("for both values of $x$") and
$\exists x$ ("for at least one value of $x$"). A formula in which every variable is quantified is a **sentence**, and it is
either true or false. For example

$$
\forall x\, \exists y\, \big[(x \lor y) \land (\lnot x \lor \lnot y)\big]
$$

is true (choose $y = \lnot x$), while swapping the quantifiers gives $\exists y\, \forall x\, [\cdots]$, which is false (no
single $y$ works for both $x$). Let

$$
\mathit{TQBF} = \{\langle \phi \rangle : \phi \text{ is a true fully quantified Boolean formula}\}.
$$

SAT is the special case with only $\exists$ quantifiers, and TAUTOLOGY the case with only $\forall$.

:::theorem
TQBF is PSPACE-complete: it is in PSPACE, and every language in PSPACE reduces to it in polynomial time.
:::

**In PSPACE.** Evaluate recursively: $\exists x\, \psi$ is true if $\psi[x := 0]$ or $\psi[x := 1]$ is true; $\forall x\, \psi$
if both are. The recursion depth is the number of variables, each level stores one value, and the space is reused between the
two branches, so the space is linear (the time is exponential).

```python run
def tqbf(prefix, cnf, assignment=None):
    """prefix: list of ('A' or 'E', variable); cnf: DIMACS-style clauses over those variables."""
    assignment = assignment or {}
    if not prefix:
        return all(any(assignment[abs(l)] == (l > 0) for l in c) for c in cnf)
    (q, x), rest = prefix[0], prefix[1:]
    results = (tqbf(rest, cnf, {**assignment, x: b}) for b in (False, True))
    return any(results) if q == "E" else all(results)

matrix = [[1, 2], [-1, -2]]                          # (x or y) and (not x or not y), x = 1, y = 2
print("forall x exists y:", tqbf([("A", 1), ("E", 2)], matrix))
print("exists y forall x:", tqbf([("E", 2), ("A", 1)], matrix))

# A three-variable check against nested any/all loops.
phi = [[1, -2, 3], [-1, 2], [2, 3]]
holds = lambda a, b, c: all(any({1: a, 2: b, 3: c}[abs(l)] == (l > 0) for l in cl) for cl in phi)
direct = any(all(any(holds(a, b, c) for c in (False, True)) for b in (False, True)) for a in (False, True))
print("exists x1 forall x2 exists x3:", tqbf([("E", 1), ("A", 2), ("E", 3)], phi), " direct check:", direct)
```

**PSPACE-hard.** Let $A$ be decided by a TM $M$ in space $n^k$, with at most $t = 2^{d n^k}$ configurations. The reduction builds
a formula $\phi_{c_1, c_2, t}$ saying "configuration $c_1$ can reach $c_2$ in at most $t$ steps", with a configuration encoded
by $O(n^k)$ Boolean variables, as in the Cook-Levin tableau. For $t = 1$ it is a Cook-Levin style formula saying $c_1 = c_2$ or
$c_1$ yields $c_2$. For larger $t$ the obvious recursion,
$\exists m\, [\phi_{c_1, m, t/2} \land \phi_{m, c_2, t/2}]$, doubles the formula at each level, giving size $t$: exponential.
The trick is to use a $\forall$ to make **one** copy of the subformula serve for both halves:

$$
\phi_{c_1, c_2, t} = \exists m\, \forall (c_3, c_4) \in \{(c_1, m), (m, c_2)\}\; \big[\phi_{c_3, c_4, t/2}\big],
$$

where "$\forall (c_3, c_4) \in \{\ldots\}\, [\psi]$" abbreviates $\forall c_3 \forall c_4\, [((c_3 = c_1 \land c_4 = m) \lor
(c_3 = m \land c_4 = c_2)) \to \psi]$. Now each level adds only $O(n^k)$ symbols, there are $\log_2 t = O(n^k)$ levels, and the
formula has size $O(n^{2k})$. It is exactly Savitch's recursion, written as logic. Exercise 5 builds this formula for graph
reachability.

### Games

Quantifiers alternate like the moves of a game: "there is a move for me such that for every reply of yours there is a move for
me such that ... I win". In the **formula game** for $\exists x_1 \forall x_2 \exists x_3 \cdots\, \psi$, player E chooses the
values of the $\exists$ variables and player A the $\forall$ ones, in order, and E wins if $\psi$ ends up true. E has a winning
strategy exactly when the formula is true. So deciding who wins such a game is PSPACE-complete, and so are many real games once
generalised to boards of size $n$ with a polynomial bound on game length:

* **Generalised geography**: players take turns moving a token along the edges of a directed graph, never revisiting a vertex;
  whoever cannot move loses. PSPACE-complete (Sipser, Theorem 8.14), and exercise 3 asks you to solve it.
* **Hex** on an $n \times n$ board is PSPACE-complete (Stefan Reisch, 1981).
* Games where play can go on exponentially long, like **generalised chess** (Aviezri Fraenkel and David Lichtenstein, 1981) and
  **Go** with Japanese ko rules (John Robson, 1983), are even **EXPTIME-complete**: provably not in P, by the time hierarchy
  theorem below.

## Logarithmic space: L and NL

Linear space is "small" only next to exponential time. To talk about algorithms that use **less** memory than the size of their
input (streaming algorithms, routers, programs processing files much larger than RAM), we change the model: a TM with a
**read-only input tape** and a separate **work tape**, counting only the work tape's cells.

$$
\mathsf{L} = \mathsf{SPACE}(\log n), \qquad \mathsf{NL} = \mathsf{NSPACE}(\log n).
$$

Logarithmic space is enough to store a constant number of **counters** and **pointers** into the input (each is a number up to
$n$, so $O(\log n)$ bits), but not a copy of the input. $\{0^k1^k : k \ge 0\}$ is in L: count the 0s, then count down on the 1s,
checking the order. Arithmetic on binary numbers is in L.

**PATH is in NL**: a nondeterministic machine keeps only the **current vertex** and a step counter, guesses the next vertex
at each step, and accepts on reaching $t$ within $n$ steps. Every problem in NL reduces to PATH by a **log-space reduction**
(a reduction computed in logarithmic space): the configuration graph of an NL machine has polynomially many vertices, and
"accepts" means "a path from the start configuration to an accepting one". So **PATH is NL-complete**. Three facts follow or are
known:

* $\mathsf{NL} \subseteq \mathsf{P}$: PATH is in P (BFS), and $\mathsf{L} \subseteq \mathsf{NL} \subseteq \mathsf{P}$.
* $\mathsf{NL} \subseteq \mathsf{SPACE}(\log^2 n)$: Savitch's recursion works for $f(n) = \log n$ too, as the example showed.
* **$\mathsf{NL} = \mathsf{coNL}$** (Neil Immerman and Róbert Szelepcsényi, independently, 1987): a nondeterministic log-space
  machine can certify that $t$ is **not** reachable, by an ingenious method of **inductive counting** (count the vertices
  reachable in $i$ steps, for $i = 0, 1, 2, \ldots$, re-verifying each count by guessing paths). This is a striking contrast with
  NP versus coNP, which is open.

Whether $\mathsf{L} = \mathsf{NL}$ is open. One celebrated special case is settled: reachability in **undirected** graphs is in L
(Omer Reingold, 2005).

## Hierarchies and the map

Can more space or time always solve more problems? Yes, by diagonalisation, with a budget.

:::theorem Hierarchy theorems (Hartmanis and Stearns, 1965, and others)
1. **Space.** If $f$ is space-constructible and $g(n) = o(f(n))$, then $\mathsf{SPACE}(g(n)) \subsetneq \mathsf{SPACE}(f(n))$.
2. **Time.** If $f$ is time-constructible and $g(n) \log g(n) = o(f(n))$, then $\mathsf{TIME}(g(n)) \subsetneq \mathsf{TIME}(f(n))$.
:::

(**Constructible** means $f(n)$ can itself be computed within the corresponding resource; all the usual functions, $n^k$,
$n \log n$, $2^n$, are.) The proof is lesson 3's diagonal argument with a meter running: a machine $D$ that, on input
$\langle M \rangle$, simulates $M$ on its own description using at most $f(n)$ space (or time), and does the opposite of what $M$
does if the simulation finishes within the budget. $D$ uses $O(f)$, and it differs from every machine that uses $o(f)$. The extra
$\log$ factor for time pays for the overhead of simulating a machine with a clock.

Consequences: $\mathsf{L} \subsetneq \mathsf{PSPACE}$, $\mathsf{NL} \subsetneq \mathsf{PSPACE}$ (by Savitch, $\mathsf{NL}
\subseteq \mathsf{SPACE}(\log^2 n)$), and $\mathsf{P} \subsetneq \mathsf{EXPTIME}$. Here is the map:

```text
   L  ⊆  NL  ⊆  P  ⊆  NP  ⊆  PSPACE = NPSPACE  ⊆  EXPTIME
   |__________________________________|            known: L ≠ PSPACE, so at least one ⊆ here is strict
                 |____________________________________|
                    known: P ≠ EXPTIME, so at least one ⊆ here is strict

   Complete problems:   NL: PATH       NP: SAT, CLIQUE, 3COLOR, ...
                        PSPACE: TQBF, generalised geography, Hex
                        EXPTIME: generalised chess and Go
```

Every single inclusion in the top line is believed to be strict, and **not one** of them has been proved strict. We know that the
chain from L to PSPACE cannot collapse completely, and neither can the chain from P to EXPTIME, but we do not know where the gaps
are. That is the state of the art: the module ends at the frontier of research.

:::warning Common mistakes
1. **Thinking space and time are interchangeable.** Space can be reused; time cannot. A linear-space algorithm may run for
   exponential time (SAT by trying assignments), so $\mathsf{SPACE}(f)$ can be much bigger than $\mathsf{TIME}(f)$.
2. **Expecting Savitch's simulation to be fast.** It squares the space but its running time is superpolynomial
   ($n^{O(\log n)}$ for reachability). It is a statement about memory, not speed.
3. **Mixing up PSPACE = NPSPACE with P = NP.** The first is a theorem (Savitch); the second is open.
4. **Counting the input in sublinear space.** In L and NL only the work tape counts; the input is read-only. Without this model
   no machine could even read its input in $\log n$ space.
5. **Writing the PSPACE-hardness formula with two recursive copies.** $\phi_{c_1, m} \land \phi_{m, c_2}$ at every level gives an
   exponential formula. The $\forall$ trick keeps one copy per level.
6. **Concluding that an inclusion is strict because a hierarchy theorem separates the ends.** $\mathsf{P} \ne \mathsf{EXPTIME}$
   does not tell you whether $\mathsf{P} \ne \mathsf{NP}$ or $\mathsf{NP} \ne \mathsf{PSPACE}$ or $\mathsf{PSPACE} \ne
   \mathsf{EXPTIME}$, only that one of them holds.
:::

:::quiz Quick check
- q: "A decider uses $f(n) \\ge n$ cells of tape, has 10 states and 3 tape symbols. Which bound on its running time follows from counting configurations?"
  options: ['$10 \cdot f(n) \cdot 3^{f(n)}$', '$f(n)^2$', '$10 \cdot f(n)$', 'There is no bound: it might run forever']
  answer: A
  solution: |
    1. A configuration is a state (10 choices), a head position ($f(n)$ choices) and tape contents ($3^{f(n)}$ choices).
    2. A decider cannot repeat a configuration, otherwise it would loop forever, contradicting that it halts.
    3. So it runs for at most $10 \cdot f(n) \cdot 3^{f(n)}$ steps: **A**. B and C are far too small; D ignores that it is a decider.
- q: "Which statements are theorems (proved, not just believed)? Select all that apply."
  type: multi
  options: ['$\mathsf{PSPACE} = \mathsf{NPSPACE}$', '$\mathsf{NP} \subseteq \mathsf{PSPACE}$', '$\mathsf{P} \ne \mathsf{PSPACE}$', '$\mathsf{NL} = \mathsf{coNL}$', '$\mathsf{P} \ne \mathsf{EXPTIME}$']
  answer: [A, B, D, E]
  solution: |
    1. A: Savitch's theorem.
    2. B: a polynomial-time NTM uses polynomial space, and NPSPACE = PSPACE.
    3. C: open. It would follow from P $\ne$ NP, which is itself open.
    4. D: the Immerman-Szelepcsényi theorem.
    5. E: the time hierarchy theorem.
    6. So **A, B, D and E**.
- q: 'Is $\exists x\, \forall y\, [(x \lor y) \land (x \lor \lnot y)]$ true?'
  options: ['Yes: take $x = 1$', 'No: $y$ can always make it false', 'Yes: take $x = 0$', 'It is not a sentence, so it has no truth value']
  answer: A
  solution: |
    1. With $x = 1$ both clauses contain a true literal whatever $y$ is, so $\forall y$ holds and the sentence is true: **A**.
    2. With $x = 0$ the matrix becomes $y \land \lnot y$, false for both $y$, so C is wrong, and B is wrong because $x = 1$ defeats every $y$.
    3. Every variable is quantified, so it is a sentence (D is wrong).
- q: "Why does Savitch's algorithm need only $O(f(n)^2)$ space?"
  options: ["The recursion has depth $O(f(n))$ and each level stores $O(f(n))$ cells, reused between sibling calls", "It stores every configuration it visits", "It runs breadth-first search on the configuration graph", "It guesses the midpoint nondeterministically"]
  answer: A
  solution: |
    1. Each call halves the step bound $t = 2^{O(f(n))}$, so the depth is $\log t = O(f(n))$.
    2. Each active call stores two or three configurations and a counter, $O(f(n))$ cells; finished calls release their space.
    3. Total: $O(f(n)^2)$, **A**. B and C would need exponential space; D is wrong because the algorithm is deterministic: it tries every midpoint.
:::

## Exercises

:::exercise [easy] A logarithmic-space checker
Write `in_0k1k(w)` that decides $\{0^k1^k : k \ge 0\}$ in the spirit of L: read `w` **once**, left to right, one character at a time,
and store only a constant number of integer variables (no lists, no slicing, no copies or counts of the string). Then explain why
your variables take $O(\log n)$ bits.

```python starter
def in_0k1k(w):
    pass
```

```python tests
from itertools import product
for n in range(11):
    for t in product("01", repeat=n):
        w = "".join(t)
        k = len(w) // 2
        assert in_0k1k(w) == (w == "0" * k + "1" * k), f"wrong on {w!r}"
assert in_0k1k("0" * 5000 + "1" * 5000) and not in_0k1k("0" * 5000 + "1" * 4999)
```

:::solution
```python
def in_0k1k(w):
    zeros, ones, seen_one = 0, 0, 0
    for c in w:
        if c == "0":
            if seen_one:
                return False          # a 0 after a 1
            zeros += 1
        elif c == "1":
            seen_one = 1
            ones += 1
        else:
            return False
    return zeros == ones
```
The program keeps two counters and a flag. Each counter is at most $n$, so it needs about $\log_2 n$ bits; the flag needs one. So
the work space is $O(\log n)$, while the input is only read. A machine for this language with only a **constant** amount of memory
would be a DFA, and theory-280 showed none exists: logarithmic space is exactly enough for counting.
:::
:::

:::exercise [easy] Where does it live?
For each problem, give the smallest class among L, NL, P, NP, PSPACE, EXPTIME that it is known to belong to, and say whether it is
known to be complete for that class.

1. PATH (directed graphs)
2. SAT
3. TQBF
4. Reachability in undirected graphs
5. Deciding who wins generalised chess on an $n \times n$ board
6. TAUTOLOGY (is a Boolean formula true under every assignment?)

:::solution
1. **NL**, NL-complete (under log-space reductions).
2. **NP**, NP-complete (Cook-Levin).
3. **PSPACE**, PSPACE-complete.
4. **L** (Reingold, 2005). It is complete for L under suitably weak reductions.
5. **EXPTIME**, EXPTIME-complete (Fraenkel and Lichtenstein); by the time hierarchy theorem it is provably not in P.
6. Among the listed classes, **PSPACE** (try every assignment, reusing space). It is in coNP, and coNP-complete: its complement,
   "some assignment makes the formula false", is SAT for $\lnot\phi$. It is not known to be in NP; it would be if NP = coNP.
:::
:::

:::exercise [medium] Generalised geography
In **generalised geography**, a token starts on vertex `start` of a directed graph (given as a dict from each vertex to a list of
successors). Player 1 moves first: each move takes the token along an edge to a vertex **not visited before** (the start counts as
visited). A player who cannot move loses. Write `first_player_wins(graph, start)`. Use recursion whose depth is at most the number
of vertices, as in the PSPACE algorithm.

```python starter
def first_player_wins(graph, start):
    pass
```

```python tests
assert first_player_wins({0: []}, 0) is False                       # no move: player 1 loses
assert first_player_wins({0: [1], 1: []}, 0) is True
assert first_player_wins({0: [1], 1: [2], 2: []}, 0) is False
assert first_player_wins({0: [1], 1: [2], 2: [0]}, 0) is False      # 0->1->2, then 0 is used: player 1 stuck
assert first_player_wins({0: [1, 2], 1: [3], 2: [], 3: []}, 0) is True    # move to 2 and win at once
g = {0: [1, 2], 1: [3], 2: [3], 3: [4], 4: []}
assert first_player_wins(g, 0) is True
cycle5 = {i: [(i + 1) % 5] for i in range(5)}
assert first_player_wins(cycle5, 0) is False                        # 4 moves in all: player 2 makes the last
complete = {i: [j for j in range(6) if j != i] for i in range(6)}
assert first_player_wins(complete, 0) is True                       # 5 moves in all: player 1 makes the last
```

:::hint
The player to move wins if **some** move leads to a position where the **other** player (now to move) loses. Pass the set of
visited vertices down the recursion, adding and removing the vertex as you go, so only one path of play is stored at a time.
:::

:::solution
```python
def first_player_wins(graph, start):
    visited = {start}
    def mover_wins(v):
        for u in graph.get(v, []):
            if u not in visited:
                visited.add(u)
                opponent_wins = mover_wins(u)
                visited.remove(u)
                if not opponent_wins:
                    return True
        return False                    # every move (or no move at all) lets the opponent win
    return mover_wins(start)
```
This is the $\exists \forall \exists \cdots$ structure of a quantified formula: "there is a move for me such that for every reply...".
The recursion depth is at most the number of vertices, and each level stores one vertex and the shared visited set, so the space is
polynomial, while the time can be exponential (every simple path may be explored). Generalised geography is PSPACE-complete
(Sipser, Theorem 8.14), by a reduction from the formula game in which diamond-shaped gadgets let the players choose variable values.
:::
:::

:::exercise [medium] Savitch, measured
Write `can_reach(adj, s, t)` that decides whether vertex `t` is reachable from `s` in the directed graph `adj` (a list of sets of
successors) using Savitch's recursion **only**: no BFS, no DFS, no visited set. Return `(answer, max_depth)` where `max_depth` is
the deepest recursion level reached (the top-level call is level 1). The depth must be at most $\lceil \log_2 n \rceil + 1$.

```python starter
def can_reach(adj, s, t):
    pass
```

```python tests
import random, math
from collections import deque
def bfs(adj, s, t):
    seen, q = {s}, deque([s])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in seen:
                seen.add(v); q.append(v)
    return t in seen
rng = random.Random(42)
for trial in range(300):
    n = rng.randint(1, 9)
    adj = [{v for v in range(n) if rng.random() < 0.2} for u in range(n)]
    s, t = rng.randrange(n), rng.randrange(n)
    ans, depth = can_reach(adj, s, t)
    assert ans == bfs(adj, s, t), (adj, s, t)
    assert depth <= math.ceil(math.log2(n)) + 1 if n > 1 else depth <= 1, f"depth {depth} too large for n = {n}"
path = [{i + 1} for i in range(15)] + [set()]           # a path 0 -> 1 -> ... -> 15
assert can_reach(path, 0, 15)[0] and not can_reach(path, 15, 0)[0]
```

:::solution
```python
def can_reach(adj, s, t):
    n = len(adj)
    deepest = 0
    def can_yield(u, v, steps, level):
        nonlocal deepest
        deepest = max(deepest, level)
        if steps == 1:
            return u == v or v in adj[u]
        return any(can_yield(u, m, steps // 2, level + 1) and can_yield(m, v, steps // 2, level + 1)
                   for m in range(n))
    steps = 1
    while steps < n:
        steps *= 2
    return can_yield(s, t, steps, 1), deepest
```
A shortest path has at most $n - 1 < n \le$ `steps` edges, and `can_yield(u, v, 1)` allows zero or one step, so paths of any length
up to `steps` are found (a path can always pause at its end, because $u = v$ counts). Starting from the smallest power of two that is
at least $n$, the bound halves at each level, so the depth is $\lceil \log_2 n \rceil + 1$. Each level stores $u$, $v$, the bound and
the loop variable $m$: $O(\log n)$ bits per level, $O(\log^2 n)$ in total, as Savitch's theorem promises for NL.
:::
:::

:::exercise [hard] Reachability as a short quantified formula
Build the PSPACE-hardness formula for graph reachability and evaluate it. Vertices $0, \ldots, n-1$ are encoded by $k$ bits. Using
the formula language of the starter (tuples with `const`, `var`, `not`, `and`, `or`, `exists`, `forall`), write
`reach_formula(edges, k, A, B, t)` that returns a formula, with free variables the bit-variables in the lists `A` and `B` (variable
names), that is true exactly when vertex `A` can reach vertex `B` in at most `t` steps ($t$ a power of 2). Use the $\forall$ trick, so
the formula's size grows only **linearly** in $\log_2 t$. Use `fresh()` for new variable names.

```python starter
import itertools
_counter = itertools.count()
def fresh():
    return f"v{next(_counter)}"

def evaluate(f, env):
    op = f[0]
    if op == "const": return f[1]
    if op == "var": return env[f[1]]
    if op == "not": return not evaluate(f[1], env)
    if op == "and": return evaluate(f[1], env) and evaluate(f[2], env)
    if op == "or": return evaluate(f[1], env) or evaluate(f[2], env)
    if op in ("exists", "forall"):
        results = (evaluate(f[2], {**env, f[1]: b}) for b in (False, True))
        return any(results) if op == "exists" else all(results)
    raise ValueError(op)

def size(f):
    return 1 + sum(size(g) for g in f[1:] if isinstance(g, tuple))

def iff(a, b):
    return ("or", ("and", a, b), ("and", ("not", a), ("not", b)))

def AND(*fs):
    out = ("const", True)
    for g in fs:
        out = ("and", out, g)
    return out

def equal(X, Y):               # two vertices (lists of bit-variable names) are equal
    return AND(*[iff(("var", x), ("var", y)) for x, y in zip(X, Y)])

def is_vertex(X, u):           # the bits of X spell the number u
    return AND(*[("var", x) if (u >> i) & 1 else ("not", ("var", x)) for i, x in enumerate(X)])

def reach_formula(edges, k, A, B, t):
    pass
```

```python tests
from collections import deque
def bfs_within(n, edges, s, t, steps):
    dist = {s: 0}; q = deque([s])
    while q:
        u = q.popleft()
        for a, b in edges:
            if a == u and b not in dist:
                dist[b] = dist[u] + 1; q.append(b)
    return t in dist and dist[t] <= steps
edges = [(0, 1), (1, 2), (3, 0)]
k, n = 2, 4
A, B = [fresh() for _ in range(k)], [fresh() for _ in range(k)]
for steps in (1, 2, 4):
    f = reach_formula(edges, k, A, B, steps)
    for s in range(n):
        for t in range(n):
            env = {**{a: bool(s >> i & 1) for i, a in enumerate(A)}, **{b: bool(t >> i & 1) for i, b in enumerate(B)}}
            assert evaluate(f, env) == bfs_within(n, edges, s, t, steps), f"{s} -> {t} within {steps}"
sizes = [size(reach_formula(edges, k, A, B, 2 ** j)) for j in range(1, 9)]
diffs = [b - a for a, b in zip(sizes, sizes[1:])]
assert len(set(diffs)) == 1, f"size should grow by a constant per level, got {sizes}"
print("formula sizes for t = 2, 4, ..., 256:", sizes)
```

:::hint
For $t = 1$: `equal(A, B)` or, for some edge $(u, v)$, `is_vertex(A, u)` and `is_vertex(B, v)`. For larger $t$: make fresh bit lists
`M`, `X`, `Y`; build the body "if ($X = A$ and $Y = M$) or ($X = M$ and $Y = B$) then reach(X, Y, t/2)" (write $p \to q$ as
`("or", ("not", p), q)`), then wrap it in `forall` for each bit of `X` and `Y`, and `exists` for each bit of `M`. The recursive call
appears **once**.
:::

:::solution
```python
import itertools
_counter = itertools.count()
def fresh():
    return f"v{next(_counter)}"

def evaluate(f, env):
    op = f[0]
    if op == "const": return f[1]
    if op == "var": return env[f[1]]
    if op == "not": return not evaluate(f[1], env)
    if op == "and": return evaluate(f[1], env) and evaluate(f[2], env)
    if op == "or": return evaluate(f[1], env) or evaluate(f[2], env)
    if op in ("exists", "forall"):
        results = (evaluate(f[2], {**env, f[1]: b}) for b in (False, True))
        return any(results) if op == "exists" else all(results)
    raise ValueError(op)

def size(f):
    return 1 + sum(size(g) for g in f[1:] if isinstance(g, tuple))

def iff(a, b):
    return ("or", ("and", a, b), ("and", ("not", a), ("not", b)))

def AND(*fs):
    out = ("const", True)
    for g in fs:
        out = ("and", out, g)
    return out

def equal(X, Y):
    return AND(*[iff(("var", x), ("var", y)) for x, y in zip(X, Y)])

def is_vertex(X, u):
    return AND(*[("var", x) if (u >> i) & 1 else ("not", ("var", x)) for i, x in enumerate(X)])

def reach_formula(edges, k, A, B, t):
    if t == 1:
        f = equal(A, B)
        for u, v in edges:
            f = ("or", f, ("and", is_vertex(A, u), is_vertex(B, v)))
        return f
    M = [fresh() for _ in range(k)]
    X = [fresh() for _ in range(k)]
    Y = [fresh() for _ in range(k)]
    which = ("or", ("and", equal(X, A), equal(Y, M)), ("and", equal(X, M), equal(Y, B)))
    f = ("or", ("not", which), reach_formula(edges, k, X, Y, t // 2))      # the single recursive copy
    for x in reversed(X + Y):
        f = ("forall", x, f)
    for m in reversed(M):
        f = ("exists", m, f)
    return f
```
The formula says: there is a midpoint $M$ such that for every pair $(X, Y)$, if the pair is one of the two halves $(A, M)$ or $(M, B)$,
then $X$ reaches $Y$ in $t/2$ steps. Because the subformula appears once, each level adds the same fixed number of symbols (the
quantifiers and the equality tests), so the size is $O(k \log t)$ plus the size of the base case: the test confirms the constant
growth. With two copies, the size would double at every level and reach about $t$ times the base size. For a TM with $2^{O(n^k)}$
configurations, encoded by $O(n^k)$ bits, this is exactly the polynomial-size formula that makes TQBF PSPACE-hard.
:::
:::

:::exercise [hard] Somewhere there is a gap
Using the hierarchy theorems and Savitch's theorem, prove that at least one of the inclusions
$\mathsf{NL} \subseteq \mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{PSPACE}$ is strict. Then explain why the same reasoning
cannot tell you **which** one.

:::hint
What does the space hierarchy theorem say about $\mathsf{SPACE}(\log^2 n)$ and $\mathsf{SPACE}(n)$?
:::

:::solution
By Savitch's theorem, $\mathsf{NL} = \mathsf{NSPACE}(\log n) \subseteq \mathsf{SPACE}(\log^2 n)$. By the space hierarchy theorem,
since $\log^2 n = o(n)$ and $n$ is space-constructible, $\mathsf{SPACE}(\log^2 n) \subsetneq \mathsf{SPACE}(n) \subseteq
\mathsf{PSPACE}$. So $\mathsf{NL} \ne \mathsf{PSPACE}$.

Now suppose all three inclusions were equalities: $\mathsf{NL} = \mathsf{P} = \mathsf{NP} = \mathsf{PSPACE}$. Then
$\mathsf{NL} = \mathsf{PSPACE}$, a contradiction. So at least one inclusion is strict.

The argument cannot say which, because it only uses the **ends** of the chain: it separates NL from PSPACE by a diagonal argument
against all machines with a small space bound, and says nothing about the classes in between. Each of the three middle questions
($\mathsf{NL}$ vs $\mathsf{P}$, $\mathsf{P}$ vs $\mathsf{NP}$, $\mathsf{NP}$ vs $\mathsf{PSPACE}$) is a famous open problem, and the
same pattern ($\mathsf{P} \ne \mathsf{EXPTIME}$ by the time hierarchy theorem) leaves $\mathsf{P}$ vs $\mathsf{PSPACE}$ and
$\mathsf{PSPACE}$ vs $\mathsf{EXPTIME}$ open too. It is known that diagonalisation alone **cannot** settle P versus NP (Baker, Gill
and Solovay's relativisation barrier, 1975), which is one reason the question has resisted so long.
:::
:::

:::summary
- **Space complexity** counts tape cells used; space can be reused. $\mathsf{TIME}(f) \subseteq \mathsf{SPACE}(f) \subseteq \mathsf{TIME}(2^{O(f)})$, the second by counting configurations. SAT is in linear space.
- **Savitch's theorem**: $\mathsf{NSPACE}(f) \subseteq \mathsf{SPACE}(f^2)$, by the recursive midpoint test $\textsc{CanYield}(c_1, c_2, t)$ of depth $O(f)$. Hence $\mathsf{PSPACE} = \mathsf{NPSPACE}$.
- $\mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{PSPACE} \subseteq \mathsf{EXPTIME}$. **TQBF** is PSPACE-complete (recursive evaluation; a Savitch-style formula with the $\forall$ trick for hardness), and so are games such as generalised geography and Hex; generalised chess and Go are EXPTIME-complete.
- **L** and **NL** use logarithmic work space on a read-only input: enough for counters and pointers. PATH is **NL-complete**; $\mathsf{L} \subseteq \mathsf{NL} \subseteq \mathsf{P}$; $\mathsf{NL} = \mathsf{coNL}$ (Immerman-Szelepcsényi); undirected reachability is in L (Reingold).
- The **hierarchy theorems** (diagonalisation with a budget) give $\mathsf{L} \ne \mathsf{PSPACE}$ and $\mathsf{P} \ne \mathsf{EXPTIME}$, so some inclusions in the chain $\mathsf{L} \subseteq \mathsf{NL} \subseteq \mathsf{P} \subseteq \mathsf{NP} \subseteq \mathsf{PSPACE} \subseteq \mathsf{EXPTIME}$ are strict, but none is known individually.
:::
