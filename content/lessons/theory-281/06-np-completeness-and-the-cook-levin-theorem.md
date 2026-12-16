---
title: "NP-completeness and the Cook-Levin theorem"
minutes: 130
objectives:
  - "Define polynomial-time reductions and NP-completeness, and use them to transfer membership in P"
  - "Write Boolean formulas in conjunctive normal form, and solve SAT with brute force and with the DPLL algorithm"
  - "Prove the Cook-Levin theorem: every problem in NP reduces to SAT in polynomial time"
  - "Implement the Cook-Levin construction for a small nondeterministic machine and check it with a SAT solver"
  - "Reduce SAT to 3SAT, and contrast 3SAT with 2SAT, which is in P"
---

In 1971 Stephen Cook, and independently Leonid Levin in the Soviet Union, proved something astonishing: among the
thousands of problems in NP there is one, **satisfiability**, that is as hard as all the others put together. A
polynomial-time algorithm for it would give a polynomial-time algorithm for every problem in NP, from scheduling
exams to finding proofs of theorems. A year later Richard Karp showed that 21 classic problems are equally hard, and
today thousands are known. Yet the same satisfiability problem is solved every day by **SAT solvers**, on industrial
formulas with millions of variables, to verify chips and plan software builds. This lesson proves the Cook-Levin
theorem, builds the machinery of NP-completeness, and writes a SAT solver that you will then use to run the proof
itself.

## Polynomial-time reductions

Lesson 4's mapping reductions only had to be computable. For complexity we need them to be **fast**, otherwise the
reduction itself could do all the work.

:::definition Polynomial-time reduction
A function $f : \Sigma^* \to \Sigma^*$ is **polynomial-time computable** if some polynomial-time TM computes it.
Language $A$ is **polynomial-time reducible** to $B$, written $A \le_p B$, if there is a polynomial-time computable $f$
with

$$
w \in A \iff f(w) \in B \quad \text{for every } w.
$$
:::

:::theorem
1. If $A \le_p B$ and $B \in \mathsf{P}$, then $A \in \mathsf{P}$.
2. If $A \le_p B$ and $B \le_p C$, then $A \le_p C$.
:::

:::proof
(1) Let $f$ run in time $O(n^k)$ and $B$ be decided in time $O(n^l)$. On input $w$ of length $n$, compute $f(w)$; it has
length at most $O(n^k)$, because a machine cannot write more symbols than it takes steps. Then decide $f(w) \in B$ in
time $O((n^k)^l) = O(n^{kl})$. Total: polynomial. (2) If $f$ and $g$ are the reductions, $g \circ f$ is a reduction from $A$
to $C$ (as in lesson 4), and its running time is a polynomial of a polynomial.
:::

A reduction $A \le_p B$ says "$B$ is at least as hard as $A$, up to polynomial factors". Here is one you can run. In
**$k$-colouring** you must give each vertex of a graph one of $k$ colours so that adjacent vertices differ. It reduces
to satisfiability of a Boolean formula, which the next section defines properly.

:::example Graph colouring reduces to satisfiability
**Problem.** Give a polynomial-time reduction from $k$-$\mathit{COLOR} = \{\langle G, k \rangle : G$ has a proper
$k$-colouring$\}$ to SAT, implement it, and check it on random graphs.

**Plan.** Use a variable $x_{v,c}$ meaning "vertex $v$ gets colour $c$" and write the rules as clauses (ORs of
variables or their negations), all of which must hold.

**Solution.**

1. Every vertex gets a colour: for each $v$, the clause $(x_{v,1} \lor \cdots \lor x_{v,k})$.
2. No vertex gets two: for each $v$ and colours $c < c'$, the clause $(\lnot x_{v,c} \lor \lnot x_{v,c'})$.
3. Neighbours differ: for each edge $\{u, v\}$ and colour $c$, the clause $(\lnot x_{u,c} \lor \lnot x_{v,c})$.
4. A satisfying assignment picks exactly one colour per vertex with no clash, and a proper colouring gives a satisfying
   assignment, so $G$ is $k$-colourable $\iff$ the formula is satisfiable. There are $nk$ variables and
   $O(nk^2 + mk)$ clauses, polynomial in the input.

We write formulas as lists of clauses, and each clause as a list of non-zero integers: variable $i$ is `i`, and its
negation is `-i` (the **DIMACS** convention used by real SAT solvers).

```python run
import random
from itertools import product

def color_to_sat(n, edges, k):
    x = lambda v, c: v * k + c + 1                       # variable number for "v has colour c"
    cnf = [[x(v, c) for c in range(k)] for v in range(n)]
    cnf += [[-x(v, c), -x(v, d)] for v in range(n) for c in range(k) for d in range(c + 1, k)]
    cnf += [[-x(u, c), -x(v, c)] for u, v in edges for c in range(k)]
    return cnf, n * k

def brute_sat(cnf, nvars):
    for bits in product([False, True], repeat=nvars):
        if all(any(bits[abs(l) - 1] == (l > 0) for l in clause) for clause in cnf):
            return True
    return False

def brute_colourable(n, edges, k):
    return any(all(col[u] != col[v] for u, v in edges) for col in product(range(k), repeat=n))

rng = random.Random(6)
for trial in range(200):
    n, k = rng.randint(1, 5), rng.randint(1, 3)
    edges = [(u, v) for u in range(n) for v in range(u + 1, n) if rng.random() < 0.5]
    assert brute_sat(*color_to_sat(n, edges, k)) == brute_colourable(n, edges, k)
cnf, nv = color_to_sat(3, [(0, 1), (1, 2), (0, 2)], 3)
print("triangle, 3 colours:", nv, "variables,", len(cnf), "clauses; first few:", cnf[:4])
print("the reduction agrees with brute force on 200 random graphs")
```

**Check.** On 200 random graphs, the formula is satisfiable exactly when the graph is colourable. Each test decides
both sides by brute force, which is fine for tiny cases; the reduction itself runs in polynomial time on any graph.
:::

## Satisfiability

A **Boolean formula** is built from **variables** (taking values TRUE/FALSE, or 1/0) with $\land$ (AND), $\lor$ (OR) and
$\lnot$ (NOT). It is **satisfiable** if some assignment of values to its variables makes it true. For example
$\phi = (\overline{x} \land y) \lor (x \land \overline{z})$ is satisfied by $x = 0, y = 1, z = 0$.

$$
\mathit{SAT} = \{\langle \phi \rangle : \phi \text{ is a satisfiable Boolean formula}\}.
$$

A **literal** is a variable or its negation; a **clause** is an OR of literals; a formula is in **conjunctive normal
form** (CNF) if it is an AND of clauses; it is a **3CNF** formula if every clause has exactly three literals.
$\mathit{3SAT} = \{\langle \phi \rangle : \phi$ is a satisfiable 3CNF formula$\}$.

SAT is in NP: an assignment is a certificate, checked by evaluating the formula in linear time. Trying all $2^n$
assignments decides it in exponential time. Practical solvers are far cleverer. The classic method is **DPLL** (Martin
Davis, Hilary Putnam, George Logemann and Donald Loveland, 1960 to 1962), which is backtracking (dsa-231 lesson 7) with
two pieces of inference:

* **Unit propagation.** If a clause has only one literal left, that literal must be true. Setting it may shrink other
  clauses to one literal, and so on. If some clause becomes empty (all literals false), this branch has a
  **conflict**.
* **Branching.** When no unit clause is left, pick a variable, try it true, and if that fails try it false. Picking
  a literal from a shortest clause tends to cause the most propagation.

```python run
def simplify(clauses, true_lits):
    """Make the literals in true_lits true: drop satisfied clauses, delete false literals. None on conflict."""
    out = []
    for c in clauses:
        if any(l in true_lits for l in c):
            continue
        c2 = [l for l in c if -l not in true_lits]
        if not c2:
            return None                       # empty clause: conflict
        out.append(c2)
    return out

def dpll(clauses, assignment=None, stats=None):
    """Return a satisfying assignment {var: bool} (unset variables are free) or None."""
    assignment = dict(assignment or {})
    while True:                               # unit propagation, a round at a time
        units = {c[0] for c in clauses if len(c) == 1}
        if not units:
            break
        if any(-u in units for u in units):
            return None
        assignment.update({abs(u): u > 0 for u in units})
        clauses = simplify(clauses, units)
        if clauses is None:
            return None
    if not clauses:
        return assignment                     # every clause satisfied
    lit = min(clauses, key=len)[0]            # branch on a literal of a shortest clause
    for choice in (lit, -lit):
        if stats is not None:
            stats["decisions"] += 1
        reduced = simplify(clauses, {choice})
        if reduced is not None:
            result = dpll(reduced, {**assignment, abs(choice): choice > 0}, stats)
            if result is not None:
                return result
    return None

phi = [[1, 2, 3], [-1, -2], [-1, -3], [-2, -3], [-1, 2], [-3]]
print(dpll(phi))
print(dpll(phi + [[-2]]))                     # now unsatisfiable

# Pigeonhole: 6 pigeons in 5 holes is impossible, a classic hard case for DPLL.
def pigeons(p, h):
    x = lambda i, j: i * h + j + 1
    return ([[x(i, j) for j in range(h)] for i in range(p)] +
            [[-x(i, j), -x(k, j)] for j in range(h) for i in range(p) for k in range(i + 1, p)])
for p in [4, 5, 6]:
    stats = {"decisions": 0}
    print(f"{p} pigeons, {p - 1} holes: {dpll(pigeons(p, p - 1), stats=stats)}  decisions: {stats['decisions']}")
```

The pigeonhole formulas are unsatisfiable, and the number of decisions DPLL needs grows exponentially with $p$: it is
known that every DPLL-style search (indeed, every resolution proof) for them has exponential size. Modern solvers add
**conflict-driven clause learning** (CDCL): when a branch fails, they analyse why, learn a new clause that rules out the
cause, and jump back several levels. With learning, careful data structures (watched literals) and restarts, solvers
such as MiniSat, CaDiCaL and Kissat routinely handle formulas from hardware verification and planning with millions of
clauses. NP-completeness says some formulas must be hard (if P $\ne$ NP); it does not say the formulas people meet in
practice are.

## NP-completeness

:::definition NP-complete, NP-hard
A language $B$ is **NP-complete** if

1. $B \in \mathsf{NP}$, and
2. every $A \in \mathsf{NP}$ is polynomial-time reducible to $B$.

If $B$ satisfies condition 2 (whether or not it is in NP), $B$ is **NP-hard**.
:::

:::theorem
1. If $B$ is NP-complete and $B \in \mathsf{P}$, then $\mathsf{P} = \mathsf{NP}$.
2. If $B$ is NP-complete, $B \le_p C$, and $C \in \mathsf{NP}$, then $C$ is NP-complete.
:::

:::proof
(1) Every $A \in \mathsf{NP}$ has $A \le_p B$, so $A \in \mathsf{P}$ by the theorem on reductions. (2) $C$ is in NP. For
any $A \in \mathsf{NP}$, $A \le_p B$ (as $B$ is NP-complete) and $B \le_p C$, so $A \le_p C$ by transitivity.
:::

Part 1 is why NP-complete problems matter: they are the hardest problems in NP, and they all stand or fall together. Part
2 is how new NP-completeness proofs are done: once **one** NP-complete problem is known, each new one needs only a
single reduction from a known one, plus a verifier. But the first one has to be proved from scratch, by reducing
**every** problem in NP to it at once.

## The Cook-Levin theorem

:::theorem Cook-Levin
SAT is NP-complete.
:::

The idea: a problem $A$ is in NP when a nondeterministic machine $N$ decides it in polynomial time. A computation of $N$
on $w$ is a polynomial-size table of tape symbols, states and head positions, and "this table is a legal accepting
computation" is a collection of **local** checks, each of which a small Boolean formula can express. So "$N$ accepts
$w$" becomes "this formula is satisfiable".

:::proof
SAT is in NP (an assignment is a certificate). Now let $A \in \mathsf{NP}$, decided by an NTM $N = (Q, \Sigma, \Gamma,
\delta, q_0, q_{\text{accept}}, q_{\text{reject}})$ in time $T = n^k$ (for inputs of length $n$; we may assume every
branch halts within $T$ steps). Given $w$ of length $n$, the reduction outputs a formula $\phi_w$ that is satisfiable
exactly when some branch of $N$ accepts $w$.

**The table.** A branch of at most $T$ steps visits only cells $0, \ldots, T$ (the head moves one cell per step). Number
the moves of $\delta$ as $j = 1, \ldots, J$, each $j$ being a tuple $(q_j, s_j \to r_j, b_j, d_j)$ with $d_j \in \{-1, +1\}$;
add **idle** moves $(h, s \to h, s, 0)$ for each halting state $h$ and symbol $s$, so a branch that halts early simply
stands still until time $T$.

**Variables**, for times $0 \le t \le T$, cells $0 \le i \le T$, states $q$, symbols $s$ and moves $j$:

| Variable | Meaning |
|---|---|
| $Q_{t,q}$ | at time $t$ the state is $q$ |
| $H_{t,i}$ | at time $t$ the head is on cell $i$ |
| $C_{t,i,s}$ | at time $t$ cell $i$ holds $s$ |
| $M_{t,j}$ | the step from time $t$ to $t + 1$ uses move $j$ |

**Clauses.** $\phi_w = \phi_{\text{one}} \land \phi_{\text{start}} \land \phi_{\text{move}} \land \phi_{\text{frame}}
\land \phi_{\text{accept}}$, where:

* $\phi_{\text{one}}$: for each $t$, **exactly one** $Q_{t,q}$ is true, exactly one $H_{t,i}$, exactly one $C_{t,i,s}$ for
  each $i$, and (for $t < T$) exactly one $M_{t,j}$. "Exactly one of $x_1, \ldots, x_m$" is the clause
  $(x_1 \lor \cdots \lor x_m)$ together with $(\lnot x_a \lor \lnot x_b)$ for all $a < b$.
* $\phi_{\text{start}}$: $Q_{0,q_0} \land H_{0,0} \land \bigwedge_{i} C_{0,i,w_i}$, where $w_i = \sqcup$ for $i \ge n$.
* $\phi_{\text{move}}$: for each $t < T$, move $j$ and cell $i$, the clauses for the implications
  $$
  M_{t,j} \to Q_{t,q_j}, \quad M_{t,j} \to Q_{t+1,r_j}, \quad
  M_{t,j} \land H_{t,i} \to C_{t,i,s_j}, \quad M_{t,j} \land H_{t,i} \to C_{t+1,i,b_j}, \quad M_{t,j} \land H_{t,i} \to H_{t+1,i'}
  $$
  where $i' = \max(0, i + d_j)$ (a left move at cell 0 stays put). An implication $a \land b \to c$ is the clause
  $(\lnot a \lor \lnot b \lor c)$.
* $\phi_{\text{frame}}$: cells away from the head do not change: for each $t < T$, $i$, $s$, the clause
  $(H_{t,i} \lor \lnot C_{t,i,s} \lor C_{t+1,i,s})$.
* $\phi_{\text{accept}}$: the single clause $Q_{T,q_{\text{accept}}}$.

**Correctness.** ($\Rightarrow$) If $N$ accepts $w$, take an accepting branch, pad it with idle moves to length $T$, and
set each variable to describe it truthfully. Every clause states a true fact about a legal computation, so $\phi_w$ is
satisfied.

($\Leftarrow$) Suppose an assignment satisfies $\phi_w$. By $\phi_{\text{one}}$, for each $t$ the true variables describe
a single configuration $C_t$ (one state, one head position, one symbol per cell) and a single move $j_t$. By
$\phi_{\text{start}}$, $C_0$ is the start configuration on $w$. By $\phi_{\text{move}}$, move $j_t$ applies in $C_t$ (right
state, right symbol under the head) and $C_{t+1}$ has the state, written symbol and head position it prescribes; by
$\phi_{\text{frame}}$, all other cells are unchanged. So $C_{t+1}$ follows from $C_t$ by a legal move of $N$ (or an idle
move, which only applies in a halting state, as $\delta$ has no moves out of halting states). Hence $C_0, \ldots, C_T$ is a
branch of $N$ on $w$, and by $\phi_{\text{accept}}$ it is in the accept state: $N$ accepts $w$.

**Size and time.** There are $O(T^2)$ variables of the forms $H$ and $C$ (with $|Q|, |\Gamma|, J$ constants for the fixed
machine $N$), and the clauses number $O(T^3)$ (the largest group is the $\binom{T+1}{2}$ pairs in "exactly one head
position", for each of the $T + 1$ times). Each clause has $O(T)$ literals at most, and the formula can be written out by
a few nested loops. So $\phi_w$ has size polynomial in $n$ and is produced in polynomial time. Hence $A \le_p
\mathit{SAT}$ for every $A \in \mathsf{NP}$.
:::

The formula is already in CNF, so the proof shows more: **CNF-SAT is NP-complete**. Here is the construction as a
program, applied to the nondeterministic "third symbol from the end is 1" machine of lesson 1 and to the deterministic
$\{0^k1^k\}$ machine, which moves left. The SAT solver decides each formula, and the answers are compared with direct
simulation.

```python run
from itertools import combinations, product
from collections import deque

def simplify(clauses, true_lits):
    out = []
    for c in clauses:
        if any(l in true_lits for l in c):
            continue
        c2 = [l for l in c if -l not in true_lits]
        if not c2:
            return None
        out.append(c2)
    return out

def dpll(clauses, assignment=None):
    assignment = dict(assignment or {})
    while True:
        units = {c[0] for c in clauses if len(c) == 1}
        if not units:
            break
        if any(-u in units for u in units):
            return None
        assignment.update({abs(u): u > 0 for u in units})
        clauses = simplify(clauses, units)
        if clauses is None:
            return None
    if not clauses:
        return assignment
    lit = min(clauses, key=len)[0]
    for choice in (lit, -lit):
        reduced = simplify(clauses, {choice})
        if reduced is not None:
            result = dpll(reduced, {**assignment, abs(choice): choice > 0})
            if result is not None:
                return result
    return None

def cook_levin(ntm, w, T):
    """A CNF formula satisfiable iff some branch of the NTM accepts w within T steps."""
    moves_of = ntm["delta"]
    gamma = sorted({"_"} | set(w) | {s for (q, s) in moves_of} | {b for ms in moves_of.values() for (r, b, d) in ms})
    states = sorted({ntm["start"], "accept", "reject"} | {q for (q, s) in moves_of}
                    | {r for ms in moves_of.values() for (r, b, d) in ms})
    moves = [(q, s, r, b, {"L": -1, "R": 1}[d]) for (q, s), ms in moves_of.items() for (r, b, d) in ms]
    moves += [(h, s, h, s, 0) for h in ("accept", "reject") for s in gamma]          # idle moves
    var = {}
    v = lambda *key: var.setdefault(key, len(var) + 1)
    cnf = []
    def exactly_one(lits):
        cnf.append(lits)
        cnf.extend([-a, -b] for a, b in combinations(lits, 2))
    cells = range(T + 1)
    for t in range(T + 1):                                                          # phi_one
        exactly_one([v("Q", t, q) for q in states])
        exactly_one([v("H", t, i) for i in cells])
        for i in cells:
            exactly_one([v("C", t, i, s) for s in gamma])
    cnf += [[v("Q", 0, ntm["start"])], [v("H", 0, 0)]]                              # phi_start
    cnf += [[v("C", 0, i, w[i] if i < len(w) else "_")] for i in cells]
    for t in range(T):
        exactly_one([v("M", t, j) for j in range(len(moves))])
        for j, (q, s, r, b, d) in enumerate(moves):                                 # phi_move
            m = v("M", t, j)
            cnf += [[-m, v("Q", t, q)], [-m, v("Q", t + 1, r)]]
            for i in cells:
                h = v("H", t, i)
                cnf += [[-m, -h, v("C", t, i, s)], [-m, -h, v("C", t + 1, i, b)],
                        [-m, -h, v("H", t + 1, min(max(i + d, 0), T))]]
        for i in cells:                                                             # phi_frame
            for s in gamma:
                cnf.append([v("H", t, i), -v("C", t, i, s), v("C", t + 1, i, s)])
    cnf.append([v("Q", T, "accept")])                                               # phi_accept
    return cnf, var

def ntm_accepts(ntm, w, T):                     # direct breadth-first simulation, for comparison
    level = {(ntm["start"], 0, w)}
    for _ in range(T + 1):
        if any(q == "accept" for q, _, _ in level):
            return True
        nxt = set()
        for q, head, tape in level:
            sym = tape[head] if head < len(tape) else "_"
            for r, b, d in ntm["delta"].get((q, sym), []):
                t2 = tape.ljust(head + 1, "_")
                nxt.add((r, max(0, head + (1 if d == "R" else -1)), t2[:head] + b + t2[head + 1:]))
        level = nxt
    return False

third = {"start": "q0", "delta": {
    ("q0", "0"): [("q0", "0", "R")], ("q0", "1"): [("q0", "1", "R"), ("c1", "1", "R")],
    ("c1", "0"): [("c2", "0", "R")], ("c1", "1"): [("c2", "1", "R")],
    ("c2", "0"): [("c3", "0", "R")], ("c2", "1"): [("c3", "1", "R")],
    ("c3", "_"): [("accept", "_", "R")]}}
bad = 0
for n in range(5):
    for t in product("01", repeat=n):
        w = "".join(t)
        bad += (dpll(cook_levin(third, w, n + 1)[0]) is not None) != ntm_accepts(third, w, n + 1)
print("third-from-last NTM, all 31 inputs of length <= 4: disagreements =", bad)

zero_one = {"start": "q0", "delta": {k: [m] for k, m in {
    ("q0", "_"): ("accept", "_", "R"), ("q0", "0"): ("q1", "X", "R"), ("q0", "Y"): ("q3", "Y", "R"),
    ("q1", "0"): ("q1", "0", "R"), ("q1", "Y"): ("q1", "Y", "R"), ("q1", "1"): ("q2", "Y", "L"),
    ("q2", "0"): ("q2", "0", "L"), ("q2", "Y"): ("q2", "Y", "L"), ("q2", "X"): ("q0", "X", "R"),
    ("q3", "Y"): ("q3", "Y", "R"), ("q3", "_"): ("accept", "_", "R")}.items()}}
T = 14                                          # 0011 needs 13 steps; a little slack is harmless
for w in ["01", "0011", "0101", "011"]:
    cnf, var = cook_levin(zero_one, w, T)
    sat = dpll(cnf)
    print(f"0^k1^k machine on {w!r}: {len(var)} variables, {len(cnf)} clauses, satisfiable: {sat is not None}")
    if sat and w == "0011":
        path = [q for t in range(T + 1) for key, num in var.items()
                if key[0] == "Q" and key[1] == t and sat.get(num) for q in [key[2]]]
        print("   states read off the satisfying assignment:", " ".join(path))
```

The satisfying assignment for `0011` **is** the computation: reading off the true $Q$ variables recovers the sequence of
states, padded with `accept` once the machine has halted. Notice the sizes: even a 4-symbol input with 14 steps gives
thousands of variables and tens of thousands of clauses. That is polynomial, but it is why nobody solves problems by
literally running this reduction; its importance is what it proves.

:::aside Sipser's tableau
Sipser's textbook proves the theorem with a $T \times T$ **tableau** whose rows are configurations written as strings (with
the state symbol placed just left of the head symbol), and one variable $x_{i,j,s}$ per cell and symbol. Legality is
then checked by sliding a $2 \times 3$ **window** over the tableau: every window must be one of a finite list of legal
windows. Both versions rest on the same fact, that computation is local, and both give formulas of polynomial size. The
version above, with separate state, head and move variables, is closer to Cook's original 1971 paper.
:::

## 3SAT is NP-complete

Many reductions are much easier from a problem with a rigid structure, so the next step is to show that clauses of
length three are enough.

:::theorem
3SAT is NP-complete.
:::

:::proof
3SAT is in NP (an assignment is a certificate). We reduce CNF-SAT, which the Cook-Levin proof showed NP-complete, to 3SAT.
Given a CNF formula, transform each clause on its own, using new variables for each clause:

* A clause with **one** literal $(\ell)$ becomes $(\ell \lor \ell \lor \ell)$, and **two** literals $(\ell_1 \lor \ell_2)$
  becomes $(\ell_1 \lor \ell_2 \lor \ell_2)$. (If repeated literals are not allowed, use two new variables $p, q$ and
  the four clauses $(\ell \lor p \lor q)(\ell \lor p \lor \lnot q)(\ell \lor \lnot p \lor q)(\ell \lor \lnot p \lor \lnot q)$,
  which together say just $\ell$.)
* A clause with **three** literals stays as it is.
* A clause $(\ell_1 \lor \ell_2 \lor \cdots \lor \ell_k)$ with $k \ge 4$ becomes, with new variables $z_1, \ldots, z_{k-3}$,
  $$
  (\ell_1 \lor \ell_2 \lor z_1) \land (\lnot z_1 \lor \ell_3 \lor z_2) \land (\lnot z_2 \lor \ell_4 \lor z_3) \land \cdots
  \land (\lnot z_{k-3} \lor \ell_{k-1} \lor \ell_k).
  $$

The chain is satisfiable exactly when the original clause is. If some $\ell_i$ is true, set $z_1, \ldots, z_{i-2}$ true
and the rest false: every clause of the chain then contains a true literal (the clauses before $\ell_i$'s are satisfied by
$z$'s, $\ell_i$'s own clause by $\ell_i$, and the later ones by $\lnot z$'s). Conversely, if every $\ell_i$ is false, the first
clause forces $z_1$ true, the second then forces $z_2$ true, ..., and the last clause $(\lnot z_{k-3} \lor \ell_{k-1} \lor
\ell_k)$ is false. Since each clause has its own new variables, the whole transformed formula is satisfiable exactly when
the original is. The output has at most $k - 2$ clauses per original clause of length $k$, so it is produced in linear
time.
:::

Exercise 4 asks you to implement this transformation and check it by brute force.

What about 2SAT, where every clause has two literals? It is in **P** (exercise 6): a clause $(a \lor b)$ is the pair of
implications $\lnot a \to b$ and $\lnot b \to a$, and the formula is unsatisfiable exactly when some variable and its
negation imply each other, which strongly connected components reveal in linear time. The jump from two to three literals
per clause is the jump from easy to NP-complete, one of many such cliffs.

:::warning Common mistakes
1. **Reducing in the wrong direction.** To show $B$ NP-hard, reduce a known NP-complete problem **to** $B$. Reducing $B$ to
   SAT only shows $B \in \mathsf{NP}$ (at most as hard as SAT).
2. **Forgetting the "in NP" half.** NP-completeness needs both a reduction (NP-hardness) and membership in NP, usually a
   short verifier. Some NP-hard problems, such as $\mathit{HALT}_{\mathsf{TM}}$, are not in NP at all.
3. **Using a reduction that is not polynomial.** A reduction that tries all assignments, or produces an exponentially long
   formula, proves nothing. Count the output size.
4. **Checking only one direction.** A reduction must map yes-instances to yes-instances **and** no-instances to
   no-instances. For the 3SAT chain, both directions were needed.
5. **Thinking NP-complete means unsolvable in practice.** It means no known algorithm is fast on **every** instance.
   SAT solvers, integer programming and heuristics solve huge real instances; the hard instances are special.
6. **Confusing NP-hard with "harder than NP".** NP-hard problems are at least as hard as NP; NP-complete problems are the
   NP-hard ones that are also in NP.
:::

:::quiz Quick check
- q: 'Suppose $A \le_p B$. Which conclusions are valid? Select all that apply.'
  type: multi
  options: ['If $B \in \mathsf{P}$ then $A \in \mathsf{P}$', 'If $A \in \mathsf{P}$ then $B \in \mathsf{P}$', 'If $A$ is NP-hard then $B$ is NP-hard', 'If $B$ is NP-hard then $A$ is NP-hard']
  answer: [A, C]
  solution: |
    1. A: compute the reduction, then run $B$'s polynomial algorithm: correct.
    2. B: wrong direction; for instance every $A \in \mathsf{P}$ reduces to SAT, which says nothing about SAT.
    3. C: every NP problem reduces to $A$, and $A \le_p B$, so by transitivity every NP problem reduces to $B$: correct.
    4. D: wrong direction again; any easy $A$ reduces to the NP-hard $B$.
    5. So **A and C**.
- q: "In the Cook-Levin formula for an NTM with time bound $T$, roughly how many variables of the form $C_{t,i,s}$ are there?"
  options: ['$O(T^2)$', '$O(T)$', '$O(2^T)$', '$O(T^{T})$']
  answer: A
  solution: |
    1. $t$ ranges over $T + 1$ times and $i$ over $T + 1$ cells; $s$ over the fixed tape alphabet.
    2. So there are $(T+1)^2 |\Gamma| = O(T^2)$ such variables: **A**.
    3. This is polynomial in $n$ because $T = n^k$. B forgets one of the two dimensions; C and D would make the reduction exponential.
- q: 'What does unit propagation do with the clauses $(x_1)$, $(\lnot x_1 \lor x_2)$, $(\lnot x_2 \lor \lnot x_3)$, $(x_3 \lor x_4)$?'
  options: ['Sets $x_1, x_2, x_4$ true and $x_3$ false, satisfying everything without branching', 'Sets only $x_1$ true and then branches', 'Finds a conflict', 'Sets $x_3$ true']
  answer: A
  solution: |
    1. $(x_1)$ is a unit clause: $x_1$ = true. Then $(\lnot x_1 \lor x_2)$ shrinks to $(x_2)$.
    2. $x_2$ = true, so $(\lnot x_2 \lor \lnot x_3)$ shrinks to $(\lnot x_3)$: $x_3$ = false.
    3. Then $(x_3 \lor x_4)$ shrinks to $(x_4)$: $x_4$ = true. All clauses are satisfied: **A**.
    4. B stops too early; there is no conflict (C); D contradicts step 2.
- q: "The clause $(\\ell_1 \\lor \\ell_2 \\lor \\ell_3 \\lor \\ell_4 \\lor \\ell_5)$ is converted to 3CNF with the chain construction. How many clauses and new variables does it produce?"
  options: ["3 clauses, 2 new variables", "5 clauses, 5 new variables", "2 clauses, 1 new variable", "4 clauses, 3 new variables"]
  answer: A
  solution: |
    1. For $k$ literals the chain uses $k - 3$ new variables and $k - 2$ clauses.
    2. With $k = 5$: $(\ell_1 \lor \ell_2 \lor z_1)(\lnot z_1 \lor \ell_3 \lor z_2)(\lnot z_2 \lor \ell_4 \lor \ell_5)$, three clauses and two new variables: **A**.
    3. C is the count for $k = 4$; B and D do not match the construction.
:::

## Exercises

:::exercise [easy] Checking an assignment
Write `satisfies(cnf, assignment)` that returns `True` if the assignment (a dict from variable number to `True`/`False`)
makes every clause of the DIMACS-style formula `cnf` true. A clause containing an unassigned variable's literal does not
count as satisfied by that literal.

```python starter
def satisfies(cnf, assignment):
    pass
```

```python tests
phi = [[1, -2], [2, 3], [-1, -3]]
assert satisfies(phi, {1: True, 2: True, 3: False})
assert not satisfies(phi, {1: True, 2: False, 3: True})
assert not satisfies(phi, {1: True, 3: False})          # clause [2, 3] has no true literal
assert satisfies([], {})                                 # the empty formula is true
assert not satisfies([[]], {1: True})                    # an empty clause is false
```

:::solution
```python
def satisfies(cnf, assignment):
    def true(lit):
        v = abs(lit)
        return v in assignment and assignment[v] == (lit > 0)
    return all(any(true(l) for l in clause) for clause in cnf)
```
A CNF formula is an AND of ORs, so it is true exactly when **every** clause has **some** true literal: `all` of `any`.
Two edge cases follow from that reading: an empty formula (no clauses) is true, and an empty clause (no literals) is
false. This function is the polynomial-time verifier that puts SAT in NP.
:::
:::

:::exercise [easy] Exactly one
Many reductions need "exactly one of these literals is true". Write `exactly_one(lits)` returning a list of clauses that
is satisfied by an assignment exactly when exactly one literal of `lits` is true, and `at_most_one(lits)` for "at most one".

```python starter
def at_most_one(lits):
    pass

def exactly_one(lits):
    pass
```

```python tests
from itertools import product
for m in range(1, 6):
    lits = list(range(1, m + 1))
    for bits in product([False, True], repeat=m):
        a = {i + 1: bits[i] for i in range(m)}
        sat = lambda cnf: all(any(a[abs(l)] == (l > 0) for l in c) for c in cnf)
        assert sat(at_most_one(lits)) == (sum(bits) <= 1), (m, bits)
        assert sat(exactly_one(lits)) == (sum(bits) == 1), (m, bits)
assert exactly_one([-1, 2]) == [[-1, 2], [1, -2]] or len(exactly_one([-1, 2])) == 2
```

:::solution
```python
from itertools import combinations

def at_most_one(lits):
    return [[-a, -b] for a, b in combinations(lits, 2)]

def exactly_one(lits):
    return [list(lits)] + at_most_one(lits)
```
"At most one" says no two are both true: one clause $(\lnot a \lor \lnot b)$ per pair. "Exactly one" adds "at least
one", the clause of all the literals. This **pairwise** encoding has $\binom{m}{2}$ clauses, fine for small $m$; for large
$m$, solvers use encodings with auxiliary variables (sequential counters, ladders) with only $O(m)$ clauses. Negative
literals work unchanged, since $-(-a) = a$.
:::
:::

:::exercise [medium] Queens as a formula
Write `queens_cnf(n)` returning `(cnf, nvars)`: a formula with one variable per square that is satisfiable exactly when
$n$ queens can be placed on an $n \times n$ board with no two attacking (the puzzle of dsa-231 lesson 7). Every
satisfying assignment must correspond to a valid placement. The tests decide your formula with a DPLL solver.

```python starter
def queens_cnf(n):
    pass
```

```python tests
def simplify(clauses, true_lits):
    out = []
    for c in clauses:
        if any(l in true_lits for l in c): continue
        c2 = [l for l in c if -l not in true_lits]
        if not c2: return None
        out.append(c2)
    return out
def dpll(clauses, assignment=None):
    assignment = dict(assignment or {})
    while True:
        units = {c[0] for c in clauses if len(c) == 1}
        if not units: break
        if any(-u in units for u in units): return None
        assignment.update({abs(u): u > 0 for u in units})
        clauses = simplify(clauses, units)
        if clauses is None: return None
    if not clauses: return assignment
    lit = min(clauses, key=len)[0]
    for choice in (lit, -lit):
        reduced = simplify(clauses, {choice})
        if reduced is not None:
            r = dpll(reduced, {**assignment, abs(choice): choice > 0})
            if r is not None: return r
    return None
for n in range(1, 9):
    cnf, nv = queens_cnf(n)
    a = dpll(cnf)
    assert (a is not None) == (n not in (2, 3)), f"n = {n}"
    if a:
        queens = [(r, c) for r in range(n) for c in range(n) if a.get(r * n + c + 1, False)]
        assert len(queens) == n, f"n = {n}: {len(queens)} queens"
        for (r1, c1) in queens:
            for (r2, c2) in queens:
                if (r1, c1) < (r2, c2):
                    assert r1 != r2 and c1 != c2 and abs(r1 - r2) != abs(c1 - c2), f"attack in {queens}"
```

:::hint
Number square $(r, c)$ as variable $rn + c + 1$ (the tests read the board this way). Each row has exactly one queen;
each column has at most one; each diagonal (squares with equal $r - c$, or equal $r + c$) has at most one.
:::

:::solution
```python
from itertools import combinations

def queens_cnf(n):
    x = lambda r, c: r * n + c + 1
    amo = lambda lits: [[-a, -b] for a, b in combinations(lits, 2)]
    cnf = []
    for r in range(n):
        row = [x(r, c) for c in range(n)]
        cnf.append(row)                                  # at least one queen in each row
        cnf += amo(row)                                  # at most one in each row
    for c in range(n):
        cnf += amo([x(r, c) for r in range(n)])          # at most one in each column
    for d in range(-(n - 1), n):
        cnf += amo([x(r, r - d) for r in range(n) if 0 <= r - d < n])      # "\" diagonals: r - c = d
    for s in range(2 * n - 1):
        cnf += amo([x(r, s - r) for r in range(n) if 0 <= s - r < n])      # "/" diagonals: r + c = s
    return cnf, n * n
```
With $n$ rows each holding exactly one queen, there are exactly $n$ queens, and the column and diagonal constraints rule
out attacks; conversely a valid placement satisfies every clause. The formula has $n^2$ variables and $O(n^3)$ clauses, so
this is a polynomial-time reduction from $n$-queens to SAT. The solver's unit propagation does the work that the
hand-written backtracking of dsa-231 did with its three sets of used columns and diagonals: SAT is a **universal**
problem-solving language.
:::
:::

:::exercise [medium] From CNF to 3CNF
Implement the reduction of section 5: `to_3cnf(cnf, nvars)` returns `(cnf3, nvars3)` where every clause of `cnf3` has
exactly three literals (repeats allowed), the new variables are numbered from `nvars + 1`, and `cnf3` is satisfiable
exactly when `cnf` is. Moreover, every satisfying assignment of `cnf3`, restricted to the original variables, must
satisfy `cnf`.

```python starter
def to_3cnf(cnf, nvars):
    pass
```

```python tests
import random
from itertools import product
def sat_assignments(cnf, nv):
    for bits in product([False, True], repeat=nv):
        if all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in cnf):
            yield bits
rng = random.Random(11)
for trial in range(250):
    nv = rng.randint(1, 4)
    cnf = [[rng.choice([1, -1]) * rng.randint(1, nv) for _ in range(rng.randint(1, 6))] for _ in range(rng.randint(1, 4))]
    cnf3, nv3 = to_3cnf(cnf, nv)
    assert all(len(c) == 3 for c in cnf3), "every clause must have 3 literals"
    assert all(1 <= abs(l) <= nv3 for c in cnf3 for l in c)
    if nv3 > 16:
        continue
    orig = list(sat_assignments(cnf, nv))
    new = list(sat_assignments(cnf3, nv3))
    assert bool(orig) == bool(new), f"satisfiability differs for {cnf}"
    for bits in new:
        assert bits[:nv] in orig, "a satisfying assignment of cnf3 must satisfy cnf on the original variables"
```

:::solution
```python
def to_3cnf(cnf, nvars):
    out, nxt = [], nvars
    for clause in cnf:
        k = len(clause)
        if k == 1:
            out.append([clause[0]] * 3)
        elif k == 2:
            out.append([clause[0], clause[1], clause[1]])
        elif k == 3:
            out.append(list(clause))
        else:
            z = list(range(nxt + 1, nxt + k - 2))          # z_1 .. z_{k-3}
            nxt += k - 3
            out.append([clause[0], clause[1], z[0]])
            for i in range(1, k - 3):
                out.append([-z[i - 1], clause[i + 1], z[i]])
            out.append([-z[-1], clause[-2], clause[-1]])
    return out, nxt
```
Short clauses are padded by repetition, which does not change their meaning. Long clauses become chains linked by fresh
variables. The test's second check is the "($\Leftarrow$)" half of the proof: if all of $\ell_1, \ldots, \ell_k$ were false,
the chain would force $z_1, z_2, \ldots$ true and break the last clause, so any satisfying assignment of the chain makes
some original literal true. (The theorem assumes clauses are non-empty; an empty clause makes the formula unsatisfiable,
and you could map it to the unsatisfiable $(x)(\lnot x)$ padded to three literals.)
:::
:::

:::exercise [hard] From deciding to finding
Suppose you only have a **decision** procedure `is_sat(cnf)` that answers `True`/`False`. Write
`find_assignment(cnf, nvars, is_sat)` that returns a satisfying assignment (a dict for variables 1 to `nvars`) or `None`,
using at most `nvars + 1` calls to `is_sat`. This shows that if SAT can be **decided** in polynomial time, satisfying
assignments can also be **found** in polynomial time (**self-reducibility**).

```python starter
def find_assignment(cnf, nvars, is_sat):
    pass
```

```python tests
import random
from itertools import product
calls = 0
def is_sat(cnf):
    global calls
    calls += 1
    vs = sorted({abs(l) for c in cnf for l in c})
    for bits in product([False, True], repeat=len(vs)):
        a = dict(zip(vs, bits))
        if all(any(a[abs(l)] == (l > 0) for l in c) for c in cnf):
            return True
    return not any(len(c) == 0 for c in cnf) and len(cnf) == 0
rng = random.Random(12)
for trial in range(150):
    nv = rng.randint(1, 7)
    cnf = [[rng.choice([1, -1]) * rng.randint(1, nv) for _ in range(rng.randint(1, 3))] for _ in range(rng.randint(1, 10))]
    calls = 0
    a = find_assignment(cnf, nv, is_sat)
    assert calls <= nv + 1, f"{calls} calls for {nv} variables"
    truth = any(all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in cnf) for bits in product([False, True], repeat=nv))
    if not truth:
        assert a is None
    else:
        assert a is not None and set(a) == set(range(1, nv + 1))
        assert all(any(a[abs(l)] == (l > 0) for l in c) for c in cnf), "not a satisfying assignment"
```

:::hint
Ask once whether the formula is satisfiable. Then fix the variables one at a time: add the unit clause $(x_i)$ and ask
whether the formula is still satisfiable. If yes, keep $x_i$ = true; if not, $x_i$ = false must work (why?), so add
$(\lnot x_i)$ without asking.
:::

:::solution
```python
def find_assignment(cnf, nvars, is_sat):
    if not is_sat(cnf):
        return None
    fixed = [list(c) for c in cnf]
    assignment = {}
    for i in range(1, nvars + 1):
        if is_sat(fixed + [[i]]):
            fixed.append([i])
            assignment[i] = True
        else:
            fixed.append([-i])            # still satisfiable: no need to ask
            assignment[i] = False
    return assignment
```
The invariant is "the formula with the variables fixed so far is satisfiable". It holds at the start (the first call),
and at step $i$: if setting $x_i$ true keeps it satisfiable we do that; otherwise every satisfying assignment of the
current formula has $x_i$ false, so fixing it false keeps it satisfiable, with no call needed. After $n$ steps all
variables are fixed and the formula is still satisfiable, so the fixed values satisfy it. That is $n + 1$ calls in all,
so a polynomial-time decider would give a polynomial-time finder. Many NP-complete problems are self-reducible in this
way, which is why complexity theory can focus on yes/no questions.
:::
:::

:::exercise [hard] 2SAT is in P
Write `two_sat(cnf, nvars)` that decides satisfiability of a formula whose clauses have **at most two** literals, in time
polynomial (in fact linear) in its size, and returns a satisfying assignment (dict) or `None`. Do not try all assignments.

```python starter
def two_sat(cnf, nvars):
    pass
```

```python tests
import random
from itertools import product
rng = random.Random(13)
for trial in range(400):
    nv = rng.randint(1, 8)
    cnf = [[rng.choice([1, -1]) * rng.randint(1, nv) for _ in range(rng.randint(1, 2))] for _ in range(rng.randint(1, 14))]
    truth = any(all(any(bits[abs(l) - 1] == (l > 0) for l in c) for c in cnf) for bits in product([False, True], repeat=nv))
    a = two_sat(cnf, nv)
    assert (a is not None) == truth, f"wrong answer for {cnf}"
    if a is not None:
        assert all(any(a[abs(l)] == (l > 0) for l in c) for c in cnf), "assignment does not satisfy the formula"
big = [[i, i + 1] for i in range(1, 3000)] + [[-i, -(i + 1)] for i in range(1, 3000)]
a = two_sat(big, 3000)          # forces an alternating pattern; brute force would never finish
assert a is not None and all(a[i] != a[i + 1] for i in range(1, 3000))
```

:::hint
Build the **implication graph** with a node for each literal: clause $(a \lor b)$ gives edges $\lnot a \to b$ and
$\lnot b \to a$ (a one-literal clause $(a)$ is $(a \lor a)$). The formula is unsatisfiable exactly when some $x$ and
$\lnot x$ lie in the same strongly connected component. Find components with Kosaraju's or Tarjan's algorithm (iteratively,
to avoid Python's recursion limit). For an assignment, set $x$ true when the component of $x$ comes **after** the
component of $\lnot x$ in topological order.
:::

:::solution
```python
def two_sat(cnf, nvars):
    node = lambda lit: 2 * (abs(lit) - 1) + (lit < 0)      # x -> 2(x-1), not x -> 2(x-1)+1
    N = 2 * nvars
    graph = [[] for _ in range(N)]
    rgraph = [[] for _ in range(N)]
    for clause in cnf:
        a, b = clause[0], clause[-1]
        for u, v in ((node(-a), node(b)), (node(-b), node(a))):
            graph[u].append(v)
            rgraph[v].append(u)
    # Kosaraju, pass 1: order nodes by finishing time (iterative DFS)
    seen, order = [False] * N, []
    for s in range(N):
        if seen[s]:
            continue
        seen[s] = True
        stack = [(s, 0)]
        while stack:
            u, i = stack.pop()
            if i < len(graph[u]):
                stack.append((u, i + 1))
                v = graph[u][i]
                if not seen[v]:
                    seen[v] = True
                    stack.append((v, 0))
            else:
                order.append(u)
    # pass 2: components on the reverse graph, in decreasing finishing time
    comp, c = [-1] * N, 0
    for s in reversed(order):
        if comp[s] != -1:
            continue
        comp[s] = c
        stack = [s]
        while stack:
            u = stack.pop()
            for v in rgraph[u]:
                if comp[v] == -1:
                    comp[v] = c
                    stack.append(v)
        c += 1
    assignment = {}
    for x in range(1, nvars + 1):
        if comp[node(x)] == comp[node(-x)]:
            return None
        assignment[x] = comp[node(x)] > comp[node(-x)]
    return assignment
```
Each clause says "if one literal is false, the other must be true", which is two implications. If $x$ implies $\lnot x$
and $\lnot x$ implies $x$, no value of $x$ works: unsatisfiable. Otherwise, Kosaraju numbers the components in
topological order of the component graph (sources first), and setting each variable so that its true literal is the one
**later** in that order never lets a true literal imply a false one. The algorithm is linear in the size of the formula.
Why does the same idea fail for 3SAT? A clause $(a \lor b \lor c)$ says "if $a$ is false, then $b$ **or** $c$": the
implication has a disjunction on the right, and chains of such "or"s are where the exponential search comes from.
:::
:::

:::summary
- $A \le_p B$: a polynomial-time computable $f$ with $w \in A \iff f(w) \in B$. If $B \in \mathsf{P}$ then $A \in \mathsf{P}$; $\le_p$ is transitive.
- $B$ is **NP-complete** if $B \in \mathsf{NP}$ and every NP problem reduces to it; **NP-hard** if only the second holds. If any NP-complete problem is in P, then P = NP. New NP-completeness proofs need one reduction from a known NP-complete problem plus a verifier.
- **SAT** (and CNF-SAT) is in NP; DPLL decides it by **unit propagation** and **branching**; CDCL solvers handle huge practical instances, though some families (pigeonhole) are provably hard for them.
- **Cook-Levin**: SAT is NP-complete. An NTM's computation on $w$ within $T = n^k$ steps is a polynomial-size table; variables for state, head, cells and moves, with clauses for uniqueness, start, moves, frame and acceptance, give a CNF formula satisfiable exactly when the machine accepts.
- **3SAT** is NP-complete (split long clauses with chain variables); **2SAT** is in P (implication graph and strongly connected components). Decision and search are polynomially equivalent for SAT (**self-reducibility**).
:::
