---
title: "Project: A Turing machine simulator and a checked reduction from 3SAT to independent set"
---

This module made two kinds of claim. Some were about machines: a Turing machine is a precise
object, and a short table of rules can decide a language such as $\{0^n1^n\}$. Others were about
reductions: a polynomial-time function $f$ with $w \in A \iff f(w) \in B$ carries hardness from $A$
to $B$, so that one NP-complete problem makes thousands of others NP-complete too. This project
turns both claims into programs you can test. You will build a Turing machine simulator that reads
machines from a plain text file, and you will implement the classic reduction from 3SAT to
INDEPENDENT-SET, together with a **checker** that confirms, by brute force on hundreds of small
formulas, that the reduction keeps yes-instances as yes-instances and no-instances as
no-instances. It draws on lesson 1 (machines and configurations), lesson 6 (SAT, CNF and DPLL) and
lesson 7 (the gallery of reductions, where 3SAT $\le_p$ CLIQUE was proved). The reading is
Michael Sipser's *Introduction to the Theory of Computation* (3rd edition), parts 2 and 3. Build it
yourself first; a reference solution is folded away at the end.

## What you'll build

A single Python module with two halves.

**Part A, the simulator.** A function `parse_tm(text)` reads a machine written one rule per line,
and `run(tm, w)` runs it:

```text
>>> tm = parse_tm(open("zero_one.tm").read())
>>> run(tm, "0011")
{'outcome': 'accept', 'steps': 13, 'tape': 'XXYY', 'space': 6}
>>> run(tm, "0010")["outcome"]
'reject'
>>> run(parse_tm("start: q\nq _ -> q _ R"), "", max_steps=1000)["outcome"]
'timeout'
>>> parse_tm("start: q\nq a -> r b X")
TMError: line 2: direction must be L, R or S, got 'X'
```

With `trace=True` it prints one configuration per step in the notation of lesson 1, the state
written just before the scanned cell:

```text
    0  [q0]0011
    1  X[q1]011
    2  X0[q1]11
    3  X[q2]0Y1
  ...
   12  XXYY[q3]_
```

**Part B, the reduction and its checker.** A function `reduce_3sat_to_is(phi)` turns a 3CNF
formula into a graph $G$ and a number $k$. Two further functions translate certificates in each
direction: `is_from_assignment(phi, a)` turns a satisfying assignment into an independent set of
size $k$, and `assignment_from_is(phi, S)` turns an independent set of size $k$ back into a
satisfying assignment. Finally, `check()` generates random small formulas, solves both sides by
brute force and asserts that they agree:

```text
>>> phi = [[1, 2, 3], [-1, -2, 3], [1, -2, -3]]
>>> V, E, k = reduce_3sat_to_is(phi)
>>> len(V), len(E), k
(9, 15, 3)
>>> check(trials=500)
{'sat': 463, 'unsat': 37}
```

## Specification

**Machine file format.** One item per line; everything after `#` is a comment, and blank lines are
ignored.

| Line | Meaning |
|---|---|
| `start: q0` | the start state (exactly one such line) |
| `q a -> r b D` | in state `q` reading `a`, go to `r`, write `b`, move `D` |

* Symbols are single characters; `_` is the blank. `D` is `L`, `R` or `S` (stay).
* The halting states are `accept` and `reject`; no rule may leave them.
* A missing rule means the machine moves to `reject`, the module-wide convention from lesson 1.
* Moving `L` at cell 0 leaves the head where it is.
* The machine must be deterministic: two rules for the same `(q, a)` are an error.
* Every error is raised as `TMError` with the line number and a short reason.

**`run(tm, w, max_steps=100_000, trace=False)`** returns a dictionary with `outcome` (`"accept"`,
`"reject"` or `"timeout"`), `steps` (the number of moves made), `tape` (the tape contents with
trailing blanks removed) and `space` (the number of cells the head has been able to reach, at
least $\lvert w \rvert$). An input containing `_` is an error.

**The reduction.** A formula is a list of clauses; each clause is a list of exactly three non-zero
integers, DIMACS style, so `-2` means $\overline{x_2}$. A clause may repeat a variable. The graph
has:

* one vertex $(j, p)$ for the literal in position $p$ of clause $j$, so $3m$ vertices for $m$
  clauses;
* a **triangle** on the three vertices of each clause;
* a **conflict edge** between every two vertices whose literals are $x_i$ and $\overline{x_i}$;
* target $k = m$.

Edges are pairs of vertices; the order of the pair does not matter. `reduce_3sat_to_is` raises
`ValueError` on a clause that does not have exactly three non-zero literals.

**The theorem the checker tests.** $\varphi$ is satisfiable $\iff$ $G$ has an independent set of
size $k$. You should be able to prove it before you test it:

* ($\Rightarrow$) Given a satisfying assignment, pick one true literal in each clause. That is $m$
  vertices, one per triangle, so no triangle edge joins two of them; and all chosen literals are
  true, so no two are $x_i$ and $\overline{x_i}$, and no conflict edge joins two of them.
* ($\Leftarrow$) An independent set of size $m$ holds at most one vertex per triangle, so exactly
  one per clause. No conflict edge lies inside it, so it never contains both $x_i$ and
  $\overline{x_i}$. Set each chosen literal true (and every other variable to anything): this is
  consistent, and every clause has a true literal.

The graph has $3m$ vertices and at most $\binom{3m}{2}$ edges, and building it takes $O(m^2)$
time, so this is a polynomial-time mapping reduction, and INDEPENDENT-SET is NP-hard; it is in NP
because a set of $k$ vertices is a certificate checked in $O(k^2)$ time.

**The checker** must, for each random formula: run the reduction; decide satisfiability by trying
all assignments; decide whether an independent set of size $k$ exists by brute-force search;
assert the two answers agree; and, for satisfiable formulas, assert that both certificate
translations produce valid certificates. It returns counts of satisfiable and unsatisfiable cases,
and the test is only meaningful if **both** counts are well above zero.

## Leads

**First step.** Write the file `zero_one.tm` for $\{0^n1^n : n \ge 0\}$ by hand before writing any
simulator code: cross off a `0` as `X`, run right to the first `1`, cross it off as `Y`, run back
to the `X`, repeat. Having a machine you understand gives every later milestone something to run.

### Milestone 1: a parser with honest errors

Write `parse_tm` to produce the dictionary format used throughout the module,
`{"start": q, "delta": {(q, a): (r, b, D)}}`. Make it reject bad input loudly: a typo in a machine
file should never turn silently into a missing rule, because a missing rule means *reject* and
you will spend an hour wondering why your machine says no.

:::hint
Split each line on whitespace and insist on exactly six parts with `->` in the middle. Keep a line
counter from `enumerate(lines, 1)` so that every message can say where the problem is. Check for
duplicate `(q, a)` keys before inserting, not after.
:::

### Milestone 2: run and trace

Write `run`. Store the tape as a dictionary from cell index to symbol, so that the tape grows to the
right for free and unwritten cells read as `_`. Stop on `accept`, `reject` or the step limit.

:::hint
The loop body is four lines: read the symbol under the head, look up the rule (missing means
reject), write and change state, then move with `max(0, head + offset)`. For the trace, keep track
of the rightmost cell visited so that each printed configuration has the same visible width.
:::

### Milestone 3: a library of machines

Write at least four machine files and test each one against a Python predicate on **every** string
up to length 10 or so: $\{0^n1^n\}$, $\{w\#w\}$ (lesson 1's first example), $\{0^{2^n}\}$ and binary
increment (where you test the final tape, not the outcome).

:::hint
`itertools.product("01", repeat=n)` lists all strings of length `n`. Compare
`run(tm, w)["outcome"] == "accept"` with the predicate and print the first disagreement, with a
trace. Testing every short string is the same habit as the brute-force checks in lessons 4 and 7.
:::

### Milestone 4: the reduction

Write `reduce_3sat_to_is`. Then work the example $\varphi = (x_1 \lor x_2 \lor x_3) \land
(\overline{x_1} \lor \overline{x_2} \lor x_3) \land (x_1 \lor \overline{x_2} \lor \overline{x_3})$
by hand: draw the three triangles, add the conflict edges, and find an independent set of size 3.
Your program should report 9 vertices and 15 edges (9 triangle edges and 6 conflict edges).

:::hint
Loop over all pairs of vertices with `itertools.combinations`. A pair gets an edge if the two
vertices are in the same clause, or if their literals are negatives of each other. That single
condition covers both kinds of edge; nothing else is needed.
:::

### Milestone 5: translating certificates

Write `is_from_assignment` and `assignment_from_is`, following the two directions of the proof.
Then write the two verifiers: `satisfies(phi, a)` and `is_independent(S, edges)`.

:::hint
For the forward direction, for each clause take the first position whose literal is true under
the assignment; the proof guarantees one exists. For the backward direction, start with every
variable `False` and overwrite the variables of the chosen literals. Why can two chosen literals
never disagree about a variable?
:::

### Milestone 6: the checker

Write the two brute-force solvers and the random test loop. Tune the formula sizes until
`check()` reports a healthy mix of satisfiable and unsatisfiable formulas.

:::hint
Random 3CNF formulas with few clauses are nearly always satisfiable; with few variables and many
clauses they are often not. Draw the number of variables from 1 to 5 and the number of clauses from
1 to 10. For the independent-set search, a simple backtracking search (take the next vertex if it
has no neighbour already chosen, or skip it) is fast enough at 30 vertices; trying every subset of
size $k$ also works for small $m$.
:::

## How to test

* **Every short string.** Each machine is compared with a Python predicate on all inputs up to a
  fixed length. Include the empty string: $\{0^n1^n\}$ must accept it.
* **Error cases.** One test per error in the specification: no `start:` line, a line with the
  wrong number of parts, a bad direction, a two-character symbol, a duplicate rule, a rule leaving
  `accept`, a blank in the input.
* **Timeouts.** A machine that moves right forever must come back with `"timeout"` after exactly
  `max_steps` steps, not hang.
* **The reduction's sizes.** For $m$ clauses the graph has exactly $3m$ vertices, $3m$ triangle
  edges, and as many conflict edges as there are complementary literal pairs in different clauses.
  Check this formula on random inputs.
* **Mutation testing.** The strongest evidence that your checker works is that it catches broken
  reductions. Make three deliberate mistakes, one at a time, and confirm the checker fails on each:

```python
# Mistake 1: forget the triangles.      Then picking all 3 literals of one clause is "independent".
# Mistake 2: forget the conflict edges. Then x1 and not-x1 can both be chosen.
# Mistake 3: set k = m - 1.              Then unsatisfiable formulas can map to yes-instances.
```

  If a mutation survives, your random formulas are too easy: usually there are too few
  unsatisfiable ones.

## Stretch goals

* **Nondeterministic machines.** Allow several rules for the same `(q, a)` when the file starts
  with `nondeterministic`, and simulate breadth-first over configurations as in lesson 1's proof
  that NTMs recognise the same languages. Write an NTM that accepts strings of the form $ww$ by
  guessing the midpoint.
* **Multi-tape machines.** Extend the format to `q a,b -> r c,d R,L` for two tapes and rewrite
  $\{0^n1^n\}$ in $O(n)$ steps. Compare the step counts with the one-tape machine.
* **Chain the reductions.** Compose your reduction with the complement-of-a-vertex-cover relation
  of lesson 7 to get 3SAT $\le_p$ VERTEX-COVER, and with the complement graph to get 3SAT $\le_p$
  CLIQUE. Check each composite by brute force in the same way.
* **Solve one problem with another.** Write `independent_set(G, k)` by reducing INDEPENDENT-SET to
  SAT (one variable per vertex, a clause $\overline{x_u} \lor \overline{x_v}$ per edge, and an
  "at least $k$" constraint as in lesson 6) and solving with your DPLL solver. Running
  3SAT $\to$ IS $\to$ SAT $\to$ DPLL end to end is a good stress test of everything.
* **Count, do not just decide.** For satisfiable formulas, compare the number of satisfying
  assignments with the number of independent sets of size $k$. They need not be equal: why not?
  (A reduction that preserves the count is called *parsimonious*.)

:::challenge Build your own
Now design a project of your own on top of these two tools. Each idea comes with a lead.

1. **Hunting busy beavers.** The busy beaver value $S(n)$ is the largest number of steps an
   $n$-state, 2-symbol machine makes on a blank tape before halting. *Lead:* enumerate all
   2-state and 3-state machines in your simulator's format, run each with a step limit, and
   classify the non-halters with simple proofs (a machine that never writes a `1` and moves right
   forever, a configuration that repeats). Lesson 3's aside describes the bbchallenge
   collaboration, whose 2024 proof that $S(5) = 47{,}176{,}870$ was checked in the Coq proof
   assistant. First milestone: confirm $S(2) = 6$ and $S(3) = 21$ by your own search.
2. **A conflict-driven SAT solver.** Modern solvers add clause learning and non-chronological
   backtracking to DPLL. *Lead:* read Eén and Sörensson, *An Extensible SAT-solver* (2003), the
   paper behind MiniSat, and add two-watched-literal propagation and learnt clauses to your DPLL.
   Test on small instances from the SATLIB benchmark collection and compare with a mature solver
   such as Kissat or CaDiCaL if you have one. First milestone: solve the pigeonhole formulas of
   lesson 6 and count how many conflicts learning saves.
3. **The phase transition in random 3SAT.** Random 3CNF formulas with $n$ variables and $m$
   clauses are almost always satisfiable when $m/n$ is well below about $4.27$ and almost always
   unsatisfiable well above it, and the hardest instances sit near the threshold. *Lead:* use
   your DPLL to measure the fraction satisfiable and the average number of decisions as $m/n$
   runs from 2 to 6, for $n = 20, 40, 60$. Mitchell, Selman and Levesque, *Hard and easy
   distributions of SAT problems* (1992), is the classic study. First milestone: one curve of
   "fraction satisfiable" against $m/n$.
4. **Parameterised independent set.** INDEPENDENT-SET is NP-complete, but many graphs from
   practice have structure. *Lead:* read the early chapters of Cygan and others, *Parameterized
   Algorithms* (2015), and implement a branching algorithm whose running time depends
   exponentially on $k$ or on the treewidth of the graph rather than on its size. Graphs from the
   Stanford SNAP collection or the DIMACS challenge instances make good test sets. First
   milestone: maximum independent set on trees in linear time, by dynamic programming.
5. **Certified reductions.** The checker tests a reduction on small cases; a proof covers all of
   them. *Lead:* state the 3SAT $\to$ IS theorem in a proof assistant such as Lean 4 or Coq and
   prove it, following the two directions given in the specification. The Lean community's
   *Mathematics in Lean* is a starting text. First milestone: define formulas, assignments and
   graphs, and prove the forward direction.
:::

## Reference solution

Only open this after you have working code of your own. Compare the structure with yours rather
than the exact code.

:::solution Show a reference solution
```python
# ---------------- Part A: Turing machine simulator ----------------
import random
from itertools import combinations, product

class TMError(Exception):
    pass

def parse_tm(text):
    """Parse a machine: 'start: q0' and rules 'q a -> r b D'. '#' starts a comment; '_' is the blank."""
    start, delta = None, {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("start:"):
            start = line[len("start:"):].strip()
            if not start:
                raise TMError(f"line {lineno}: missing start state")
            continue
        parts = line.split()
        if len(parts) != 6 or parts[2] != "->":
            raise TMError(f"line {lineno}: expected 'state symbol -> state symbol direction', got {raw.strip()!r}")
        q, a, _, r, b, d = parts
        if len(a) != 1 or len(b) != 1:
            raise TMError(f"line {lineno}: symbols must be single characters")
        if d not in ("L", "R", "S"):
            raise TMError(f"line {lineno}: direction must be L, R or S, got {d!r}")
        if q in ("accept", "reject"):
            raise TMError(f"line {lineno}: no moves are allowed out of {q}")
        if (q, a) in delta:
            raise TMError(f"line {lineno}: a second rule for ({q}, {a}): the machine must be deterministic")
        delta[(q, a)] = (r, b, d)
    if start is None:
        raise TMError("no 'start:' line")
    return {"start": start, "delta": delta}

def run(tm, w, max_steps=100_000, trace=False):
    """Return a dict with outcome ('accept', 'reject' or 'timeout'), steps, tape and space (cells visited)."""
    if "_" in w:
        raise TMError("the input may not contain the blank '_'")
    tape, head, q, steps, rightmost = dict(enumerate(w)), 0, tm["start"], 0, max(len(w) - 1, 0)
    lines = []
    while q not in ("accept", "reject") and steps < max_steps:
        sym = tape.get(head, "_")
        if trace:
            cells = "".join(tape.get(i, "_") for i in range(rightmost + 2))
            lines.append(f"{steps:5}  {cells[:head]}[{q}]{cells[head:].rstrip('_') or '_'}")
        move = tm["delta"].get((q, sym))
        if move is None:
            q = "reject"
            break
        q, tape[head], d = move
        head = max(0, head + {"L": -1, "R": 1, "S": 0}[d])
        rightmost = max(rightmost, head)
        steps += 1
    outcome = q if q in ("accept", "reject") else "timeout"
    cells = "".join(tape.get(i, "_") for i in range(max(tape, default=-1) + 1)).rstrip("_")
    if trace:
        print("\n".join(lines))
    return {"outcome": outcome, "steps": steps, "tape": cells, "space": rightmost + 1}

# ---------------- Part B: 3SAT -> INDEPENDENT-SET ----------------
def reduce_3sat_to_is(phi):
    """phi: list of clauses, each a list of 3 non-zero ints. Returns (vertices, edges, k)."""
    for c in phi:
        if len(c) != 3 or 0 in c:
            raise ValueError(f"not a 3CNF clause: {c}")
    vertices = [(j, p) for j in range(len(phi)) for p in range(3)]
    lit = lambda v: phi[v[0]][v[1]]
    edges = set()
    for u, v in combinations(vertices, 2):
        if u[0] == v[0] or lit(u) == -lit(v):       # same clause (triangle) or contradictory literals
            edges.add((u, v))
    return vertices, edges, len(phi)

def is_from_assignment(phi, a):
    """A satisfying assignment (dict var -> bool) gives an independent set: one true literal per clause."""
    S = []
    for j, c in enumerate(phi):
        p = next(p for p in range(3) if a.get(abs(c[p]), False) == (c[p] > 0))
        S.append((j, p))
    return S

def assignment_from_is(phi, S):
    """An independent set of size k gives a satisfying assignment."""
    a = {abs(l): False for c in phi for l in c}
    for (j, p) in S:
        a[abs(phi[j][p])] = phi[j][p] > 0
    return a

def satisfies(phi, a):
    return all(any(a[abs(l)] == (l > 0) for l in c) for c in phi)

def is_independent(S, edges):
    S = set(S)
    return all(not (u in S and v in S) for u, v in edges)

def brute_sat(phi):
    vs = sorted({abs(l) for c in phi for l in c})
    for bits in product([False, True], repeat=len(vs)):
        a = dict(zip(vs, bits))
        if satisfies(phi, a):
            return a
    return None

def brute_is(vertices, edges, k):
    adj = {v: set() for v in vertices}
    for u, v in edges:
        adj[u].add(v); adj[v].add(u)
    def extend(chosen, rest):                  # backtracking search over vertices, in order
        if len(chosen) == k:
            return list(chosen)
        if len(chosen) + len(rest) < k:
            return None
        v, rest2 = rest[0], rest[1:]
        if not (adj[v] & set(chosen)):
            found = extend(chosen + [v], rest2)
            if found:
                return found
        return extend(chosen, rest2)
    return extend([], list(vertices))

def random_3cnf(rng, n, m):
    return [[rng.choice([1, -1]) * v for v in rng.sample(range(1, n + 1), 3)] if n >= 3 else
            [rng.choice([1, -1]) * rng.randint(1, n) for _ in range(3)] for _ in range(m)]

def check(trials=500, seed=1):
    rng = random.Random(seed)
    stats = {"sat": 0, "unsat": 0}
    for _ in range(trials):
        n = rng.randint(1, 5)
        m = rng.randint(1, 10)
        phi = random_3cnf(rng, n, m)
        V, E, k = reduce_3sat_to_is(phi)
        a = brute_sat(phi)
        S = brute_is(V, E, k)
        assert (a is None) == (S is None), f"reduction wrong on {phi}"
        if a is not None:
            S2 = is_from_assignment(phi, a)
            assert len(S2) == k and is_independent(S2, E), f"assignment -> set failed on {phi}"
            a2 = assignment_from_is(phi, S)
            assert satisfies(phi, a2), f"set -> assignment failed on {phi}"
            stats["sat"] += 1
        else:
            stats["unsat"] += 1
    return stats

if __name__ == "__main__":
    ZERO_ONE = """
    # decides { 0^n 1^n : n >= 0 }
    start: q0
    q0 _ -> accept _ R
    q0 0 -> q1 X R
    q0 Y -> q3 Y R
    q1 0 -> q1 0 R
    q1 Y -> q1 Y R
    q1 1 -> q2 Y L
    q2 0 -> q2 0 L
    q2 Y -> q2 Y L
    q2 X -> q0 X R
    q3 Y -> q3 Y R
    q3 _ -> accept _ R
    """
    tm = parse_tm(ZERO_ONE)
    print(run(tm, "0011", trace=True))
    for n in range(11):
        for t in product("01", repeat=n):
            w = "".join(t); k = len(w)//2
            assert (run(tm, w)["outcome"] == "accept") == (w == "0"*k + "1"*k)
    for bad in ["start: q\nq a -> r", "q a -> r b R", "start: q\nq a -> r b X", "start: q\nq a -> r b R\nq a -> s b L"]:
        try:
            parse_tm(bad); print("NOT CAUGHT", bad)
        except TMError as e:
            print("error:", e)
    print(check())
```

Some notes on the design:

* **The simulator** keeps the tape in a dictionary, so it never needs to grow an array, and records
  the rightmost cell reached for the `space` figure and the trace width. The parser does all the
  checking, so `run` can assume a well-formed machine.
* **The reduction** is a single pass over pairs of vertices with one condition, `same clause or
  opposite literals`. It is $O(m^2)$, polynomial as the proof requires.
* **The certificate translations** are the two directions of the proof, written as code. If either
  ever fails the checker, the error message prints the formula, which is small enough to work by
  hand.
* **The checker** solves both sides independently by brute force. That is the point: the
  brute-force solvers are exponential but obviously correct, so their agreement on hundreds of
  formulas is good evidence that the fast, clever part (the reduction) is right. In the reference
  run, 463 of 500 formulas were satisfiable and 37 were not, so both directions of the theorem were
  exercised.
:::
