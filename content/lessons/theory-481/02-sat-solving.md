---
title: "SAT solving"
minutes: 120
objectives:
  - "Explain how conflict-driven clause learning (CDCL) improves on DPLL: implication graphs, first-UIP learning and non-chronological backjumping"
  - "Show that every learnt clause is derived by resolution, and why CDCL terminates"
  - "Implement a CDCL solver with two watched literals, activity-based decisions and restarts"
  - "Encode puzzles and constraints for a SAT solver, including at-most-one and at-most-k constraints"
  - "Check an unsatisfiability certificate with reverse unit propagation"
---

Can you colour each of the numbers $1, 2, 3, \dots$ red or blue so that no Pythagorean triple $a^2 + b^2 = c^2$ is all
one colour? For decades nobody knew. In 2016 Marijn Heule, Oliver Kullmann and Victor Marek settled it with a SAT
solver: it can be done for $1, \dots, 7824$, and it is impossible for $1, \dots, 7825$. The "impossible" half came with
a machine-checkable proof of about 200 terabytes, at the time the largest proof ever produced. The solver they used
descends from the algorithm in this lesson, **conflict-driven clause learning**. You met its ancestor DPLL in
theory-281; here you will see why DPLL alone stalls, how learning from conflicts fixes it, build a working solver in
about 100 lines of Python, and learn to trust its answers.

## From DPLL to CDCL

Recall DPLL from theory-281 lesson 6. It keeps a partial assignment and repeats two moves:

* **Unit propagation**: if every literal of a clause is false except one unassigned literal, that literal must be
  true. Repeat until nothing changes or some clause has all its literals false, a **conflict**.
* **Decision**: pick an unassigned variable, guess a value, and recurse; on a conflict, undo the most recent decision
  and try the other value (**chronological backtracking**).

DPLL is complete, but it is forgetful. Suppose deciding $x_1$ early and $x_{40}$ late together cause a conflict, and
the decisions in between are irrelevant. DPLL undoes only the last decision, so it rediscovers the same clash in every
branch below $x_1$: exponentially many times. CDCL fixes this with three ideas.

1. **Analyse** each conflict to find its real cause, a small set of assignments that cannot hold together.
2. **Learn** a new clause forbidding that combination, and add it to the formula.
3. **Backjump** straight to the decision level where the new clause becomes useful, skipping irrelevant decisions.

To talk about causes, record why each variable was assigned.

:::definition Trail, decision levels, implication graph
The **trail** is the sequence of literals made true, in order. Each decision starts a new **decision level**
(level 0 holds literals implied by the input alone). Every literal on the trail has a level and a **reason**: `None`
for a decision, or the clause that became unit and forced it. The **implication graph** has a node for each trail
literal and an edge from each false literal of a reason clause to the literal that clause forced. A conflict adds a
special node $\kappa$ with edges from the literals of the conflicting clause.
:::

Here is a small formula. Running DPLL on it with the decisions $\lnot x_6$ (level 1) and then $x_1$ (level 2) gives the
implication graph below.

$$
\begin{aligned}
c_1 &= (\lnot x_1 \lor x_2) & c_2 &= (\lnot x_1 \lor x_3 \lor x_5) & c_3 &= (\lnot x_2 \lor x_4) & c_4 &= (\lnot x_3 \lor \lnot x_4)\\
c_5 &= (x_1 \lor x_5 \lor \lnot x_2) & c_6 &= (x_2 \lor x_3) & c_7 &= (x_2 \lor \lnot x_3) & c_8 &= (x_6 \lor \lnot x_5)
\end{aligned}
$$

```text
 level 1:   ~x6 ---c8---> ~x5 ------------------+
                                                | c2
 level 2:   x1 ---c1---> x2 ---c3---> x4 ---+   v
             |                              +--> K   (c4 = ~x3 v ~x4 is false)
             +----------------c2-----> x3 --+
```

## Conflict analysis: learning by resolution

Any set of nodes that separates the decisions from $\kappa$ is a **cut**, and the literals on the reason side of a cut
cannot all be true together. A cut through a single node at the conflict level, through which every path from the
level's decision to $\kappa$ passes, is a **unique implication point** (UIP). The decision itself is always a UIP; the
one closest to the conflict is the **first UIP**, and learning the cut there is what every modern solver does.

The cut is easiest to compute as a chain of resolutions, walking the trail backwards. Start from the conflicting
clause. While it contains two or more literals from the current level, resolve it with the reason of its most recently
assigned literal. Stop when one literal of the current level remains: that literal's variable is the first UIP.

:::example Learning a clause by hand
**Problem.** Find the clause CDCL learns from the conflict above, and where it backjumps.

**Plan.** Resolve backwards from $c_4$ along the trail $\lnot x_6, \lnot x_5, x_1, x_2, x_3, x_4$, stopping when only
one literal is from level 2.

**Solution.**

1. Start with $c_4 = (\lnot x_3 \lor \lnot x_4)$. Two literals are from level 2.
2. The latest is $x_4$, forced by $c_3 = (\lnot x_2 \lor x_4)$. Resolving on $x_4$ gives $(\lnot x_2 \lor \lnot x_3)$.
3. Next is $x_3$, forced by $c_2$. Resolving on $x_3$ gives $(\lnot x_1 \lor \lnot x_2 \lor x_5)$. Still two
   level-2 literals ($\lnot x_1, \lnot x_2$).
4. Next is $x_2$, forced by $c_1$. Resolving on $x_2$ gives $(\lnot x_1 \lor x_5)$. Only $\lnot x_1$ is from level 2,
   so $x_1$ is the first UIP (here it is also the decision).
5. Learn $(\lnot x_1 \lor x_5)$. Its other literal $x_5$ was assigned at level 1, so **backjump to level 1**. There
   $x_5$ is false, so the learnt clause is unit and immediately forces $\lnot x_1$.

The tracer below replays the same steps.

```python run
F = {"c1": [-1, 2], "c2": [-1, 3, 5], "c3": [-2, 4], "c4": [-3, -4],
     "c5": [1, 5, -2], "c6": [2, 3], "c7": [2, -3], "c8": [6, -5]}

def name(l): return ("~" if l < 0 else "") + f"x{abs(l)}"
def show(c): return "(" + " v ".join(name(l) for l in c) + ")"

def propagate(F, assign, order):
    lvl = max(a[1] for a in assign.values())
    changed = True
    while changed:
        changed = False
        for cname, c in F.items():
            if any(abs(l) in assign and assign[abs(l)][0] == (l > 0) for l in c):
                continue                                 # clause already satisfied
            free = [l for l in c if abs(l) not in assign]
            if not free:
                return cname                             # all literals false: conflict
            if len(free) == 1:
                l = free[0]
                assign[abs(l)] = (l > 0, lvl, cname)     # (value, level, reason)
                order.append(abs(l))
                print(f"   level {lvl}: {name(l):4} forced by {cname} {show(c)}")
                changed = True
    return None

def analyse(F, assign, order, conflict):
    lvl = max(a[1] for a in assign.values())
    clause = set(F[conflict])
    print(f"   conflict in {conflict} {show(F[conflict])}")
    for v in reversed(order):                            # walk the trail backwards
        if len([l for l in clause if assign[abs(l)][1] == lvl]) == 1:
            break                                        # first UIP reached
        if v in {abs(l) for l in clause} and assign[v][2] is not None:
            r = assign[v][2]
            clause = {l for l in clause if abs(l) != v} | {l for l in F[r] if abs(l) != v}
            print(f"   resolve with {r} on x{v:<2} -> {show(sorted(clause, key=abs))}")
    return sorted(clause, key=abs)

order, assign = [], {}
for lvl, d in enumerate([-6, 1], start=1):
    print(f"decide {name(d)} at level {lvl}")
    assign[abs(d)] = (d > 0, lvl, None)
    order.append(abs(d))
    conflict = propagate(F, assign, order)
learnt = analyse(F, assign, order, conflict)
print("learnt clause:", show(learnt), "-> backjump to level",
      max([assign[abs(l)][1] for l in learnt if assign[abs(l)][1] < 2], default=0))
```

**Check.** The learnt clause is a consequence of $c_1, c_2, c_3, c_4$ because it was derived from them by resolution,
which is sound (lesson 1). It says "if $x_1$ then $x_5$", a fact DPLL would never have written down: it would have
backtracked to try $\lnot x_1$ and later rediscovered the same conflict under different irrelevant decisions.
:::

The learnt clause has two key properties.

:::theorem
Let $C$ be the clause learnt by first-UIP analysis at decision level $d$. Then

1. $C$ is derivable from the current clause set by resolution, so adding it changes no models;
2. $C$ contains exactly one literal from level $d$, so after backjumping to the second-highest level $d'$ among its
   literals (or 0 if there is none), $C$ is unit and forces that literal (it is **asserting**);
3. $C$ is not already in the clause set.
:::

:::proof
(1) Each step resolves the current clause with a reason clause, and a reason clause is a member of the set. (2) The
procedure stops exactly when one level-$d$ literal remains, and every other literal is false at a level at most $d'$,
so after undoing levels above $d'$ they are all still false and the remaining literal is unassigned. (3) Every literal
of $C$ was false just before the conflict. Had $C$ been in the set, it would have become unit at level $d'$ or earlier
and unit propagation would have assigned its level-$d$ literal before the solver ever made the decision at level $d$,
contradicting that this literal was assigned (false) at level $d$.
:::

Part 3 gives termination. Only finitely many clauses exist over $n$ variables, every conflict adds a new one, and
between conflicts the solver makes progress through finitely many decisions. So CDCL halts. Part 1 gives something more
striking: **a CDCL run on an unsatisfiable formula is a resolution refutation**. Every learnt clause is a resolution
derivation, and the final conflict at level 0 derives the empty clause. Hence Haken's theorem (lesson 1, exercise 5)
binds CDCL too: on pigeonhole formulas, every run takes exponential time.

## Making it fast

A solver spends almost all its time in unit propagation, so that is what to optimise. Three engineering ideas, all from
the solver Chaff (2001) or refined in MiniSat (2003), turned CDCL from a research curiosity into an industrial tool.

**Two watched literals.** A clause can only become unit or conflicting when one of its literals becomes false. So each
clause **watches** two of its non-false literals, and the solver keeps, for every literal, a list of the clauses
watching it. When literal $\ell$ becomes false, only clauses watching $\ell$ are visited. For each, try to find another
non-false literal to watch instead; if there is none, the clause is unit (its other watch is forced) or conflicting.
The beautiful part is backtracking: unassigning variables can only make watched literals non-false again, so **nothing
needs updating on backjump**. A solver with a million clauses touches a tiny fraction of them per assignment.

**Activity-based decisions (VSIDS).** Each variable has an **activity** score, bumped whenever it appears in conflict
analysis; all scores decay geometrically, so recent conflicts matter most. Decide the most active unassigned variable.
The solver focuses on the part of the problem currently causing trouble. **Phase saving** remembers each variable's last
value and reuses it, so backjumps do not throw away good partial solutions.

**Restarts and clause deletion.** Every so often, backjump to level 0 but keep all learnt clauses and activities:
heavy-tailed runtimes become far more predictable. And because learnt clauses accumulate, solvers periodically delete
the less useful ones, typically those whose literals span many decision levels (high **literal block distance**,
the measure introduced by the solver Glucose).

Here is a complete CDCL solver with watched literals, first-UIP learning, backjumping, activities, phase saving and
geometric restarts. It omits clause deletion and the priority queue real solvers use to find the most active variable.

```python run
import random, itertools, time

def cdcl(clauses, n):
    """Return (model dict or None, stats). Clauses are lists of non-zero ints (DIMACS)."""
    value, level, reason = {}, {}, {}
    trail, trail_lim = [], []            # trail_lim[i] = trail index where level i+1 starts
    db, watches = [], {}                 # clause list; literal -> indices of clauses watching it
    activity, phase = {v: 0.0 for v in range(1, n + 1)}, {}
    stats = {"decisions": 0, "conflicts": 0, "propagations": 0}

    def val(lit):
        b = value.get(abs(lit))
        return None if b is None else b == (lit > 0)

    def assign(lit, why):
        value[abs(lit)], level[abs(lit)], reason[abs(lit)] = lit > 0, len(trail_lim), why
        trail.append(lit)

    def add_clause(c):
        db.append(c)
        for lit in c[:2]:
            watches.setdefault(lit, []).append(len(db) - 1)
        return len(db) - 1

    def propagate(head):
        while head < len(trail):
            false_lit = -trail[head]; head += 1
            ws, i = watches.get(false_lit, []), 0
            while i < len(ws):
                c = db[ws[i]]
                if c[0] == false_lit: c[0], c[1] = c[1], c[0]   # false watch goes to position 1
                if val(c[0]) is True: i += 1; continue
                for k in range(2, len(c)):                       # find a replacement watch
                    if val(c[k]) is not False:
                        c[1], c[k] = c[k], c[1]
                        watches.setdefault(c[1], []).append(ws[i])
                        ws[i] = ws[-1]; ws.pop()
                        break
                else:
                    if val(c[0]) is False: return ws[i], head    # conflict
                    assign(c[0], ws[i]); stats["propagations"] += 1
                    i += 1
        return None, head

    def analyse(ci):
        seen, learnt, counter, idx, lit = set(), [], 0, len(trail) - 1, None
        while True:
            for q in db[ci]:
                if q == lit: continue
                v = abs(q)
                if v not in seen and level[v] > 0:
                    seen.add(v); activity[v] += 1.0
                    if level[v] == len(trail_lim): counter += 1
                    else: learnt.append(q)
            while abs(trail[idx]) not in seen: idx -= 1
            lit = trail[idx]; idx -= 1
            ci, counter = reason[abs(lit)], counter - 1
            if counter == 0: break
        learnt.insert(0, -lit)                                   # the asserting literal
        if len(learnt) == 1: return learnt, 0
        j = max(range(1, len(learnt)), key=lambda k: level[abs(learnt[k])])
        learnt[1], learnt[j] = learnt[j], learnt[1]
        return learnt, level[abs(learnt[1])]

    def backjump(lvl):
        while len(trail_lim) > lvl:
            start = trail_lim.pop()
            for lit in trail[start:]:
                phase[abs(lit)] = lit > 0
                del value[abs(lit)]
            del trail[start:]

    for c in clauses:
        c = list(dict.fromkeys(c))
        if any(-l in c for l in c): continue                     # tautologies are useless
        if not c: return None, stats
        if len(c) == 1:
            if val(c[0]) is False: return None, stats
            if val(c[0]) is None: assign(c[0], None)
        else:
            add_clause(c)
    head, restart_at = 0, 100
    while True:
        conflict, head = propagate(head)
        if conflict is not None:
            stats["conflicts"] += 1
            if not trail_lim: return None, stats                 # conflict at level 0
            learnt, lvl = analyse(conflict)
            backjump(lvl); head = len(trail)
            assign(learnt[0], add_clause(learnt) if len(learnt) > 1 else None)
            for v in activity: activity[v] *= 0.95
            if stats["conflicts"] >= restart_at:
                restart_at = int(restart_at * 1.5); backjump(0); head = len(trail)
        else:
            free = [v for v in range(1, n + 1) if v not in value]
            if not free: return dict(value), stats
            v = max(free, key=lambda u: activity[u])
            stats["decisions"] += 1
            trail_lim.append(len(trail))
            assign(v if phase.get(v, False) else -v, None)

def brute(cl, n):
    return any(all(any(b[abs(l) - 1] == (l > 0) for l in c) for c in cl)
               for b in itertools.product([0, 1], repeat=n))

rng = random.Random(1)
for _ in range(500):                                             # cross-check against brute force
    n = rng.randint(1, 7)
    cl = [[rng.choice([1, -1]) * rng.randint(1, n) for _ in range(rng.randint(1, 3))]
          for _ in range(rng.randint(0, 5 * n))]
    model, _ = cdcl([list(c) for c in cl], n)
    assert (model is not None) == brute(cl, n)
    if model: assert all(any(model[abs(l)] == (l > 0) for l in c) for c in cl)
print("agrees with brute force on 500 random formulas")

print("\nrandom 3-SAT, n = 60, 8 formulas per ratio")
print("clauses/vars  satisfiable  median conflicts")
for ratio in [3.0, 3.5, 4.0, 4.3, 4.6, 5.0, 6.0]:
    sat, confl = 0, []
    for _ in range(8):
        n = 60
        cl = [[rng.choice([1, -1]) * v for v in rng.sample(range(1, n + 1), 3)] for _ in range(int(ratio * n))]
        m, st = cdcl(cl, n)
        sat += m is not None; confl.append(st["conflicts"])
    print(f"{ratio:12.1f}  {sat:6d}/8     {sorted(confl)[4]:8d}")
```

The table shows the famous **phase transition** of random 3-SAT. With few clauses per variable, almost every formula is
satisfiable and easy; with many, almost every formula is unsatisfiable and conflicts come quickly; around a ratio of
**4.26** satisfiability flips from likely to unlikely and the work peaks. Industrial formulas look nothing like random
ones: they have structure (circuits, symmetries, small "backdoor" sets of variables), which is why solvers handle
millions of variables there and struggle with a few hundred random ones.

## Encoding problems for a solver

A SAT solver is only as useful as your encoding. The craft has a few standard pieces.

**Exactly one** of literals $x_1, \dots, x_n$: one clause $(x_1 \lor \cdots \lor x_n)$ for "at least one", and for "at
most one" the **pairwise** encoding $(\lnot x_i \lor \lnot x_j)$ for all $i < j$. That is $\binom{n}{2}$ clauses, fine
for small $n$. For large $n$, the **sequential** (ladder) encoding adds auxiliary variables $s_1, \dots, s_{n-1}$
meaning "some $x_j$ with $j \le i$ is true" and uses $O(n)$ clauses:
$(\lnot x_i \lor s_i)$, $(\lnot s_{i-1} \lor s_i)$, $(\lnot s_{i-1} \lor \lnot x_i)$.

**At most $k$** (cardinality): Carsten Sinz's **sequential counter** (2005) generalises the ladder with variables
$s_{i,j}$ meaning "at least $j$ of $x_1, \dots, x_i$ are true", using $O(nk)$ clauses (exercise 3). Pseudo-Boolean
constraints $\sum a_i x_i \le b$ use adders or decision diagrams.

**Symmetry breaking.** If colours, pigeons or machines are interchangeable, the solver wastes time on every
permutation of each failed attempt. Adding clauses that pick one representative (for example "vertex 1 gets colour
1") can turn hours into seconds.

**Incremental solving.** Real applications solve many related formulas. Solvers accept **assumptions** (literals
forced true for one call only) and keep learnt clauses between calls. Bounded model checking (lesson 4) and SMT
solving (lesson 3) depend on this.

:::example Sudoku as SAT
**Problem.** Solve a Sudoku with the CDCL solver.

**Plan.** Variable $v(r, c, d)$ means "cell $(r, c)$ holds digit $d$": $9^3 = 729$ variables. Each cell holds exactly
one digit; each digit appears exactly once in every row, column and box; the givens are unit clauses.

**Solution.**

1. Number the variables $v(r, c, d) = 81r + 9c + d + 1$ for $0 \le r, c, d \le 8$.
2. Add exactly-one constraints: $81$ for cells and $3 \times 81$ for digit placements in rows, columns and boxes.
3. Add a unit clause per given, call the solver, and read the grid off the model.

```python run
def cdcl(clauses, n):
    value, level, reason, trail, trail_lim, db, watches = {}, {}, {}, [], [], [], {}
    activity, phase, stats = {v: 0.0 for v in range(1, n + 1)}, {}, {"decisions": 0, "conflicts": 0}
    def val(l):
        b = value.get(abs(l)); return None if b is None else b == (l > 0)
    def assign(l, why):
        value[abs(l)], level[abs(l)], reason[abs(l)] = l > 0, len(trail_lim), why; trail.append(l)
    def add(c):
        db.append(c)
        for l in c[:2]: watches.setdefault(l, []).append(len(db) - 1)
        return len(db) - 1
    def propagate(h):
        while h < len(trail):
            fl = -trail[h]; h += 1; ws, i = watches.get(fl, []), 0
            while i < len(ws):
                c = db[ws[i]]
                if c[0] == fl: c[0], c[1] = c[1], c[0]
                if val(c[0]) is True: i += 1; continue
                for k in range(2, len(c)):
                    if val(c[k]) is not False:
                        c[1], c[k] = c[k], c[1]; watches.setdefault(c[1], []).append(ws[i])
                        ws[i] = ws[-1]; ws.pop(); break
                else:
                    if val(c[0]) is False: return ws[i], h
                    assign(c[0], ws[i]); i += 1
        return None, h
    def analyse(ci):
        seen, learnt, cnt, idx, lit = set(), [], 0, len(trail) - 1, None
        while True:
            for q in db[ci]:
                if q != lit and abs(q) not in seen and level[abs(q)] > 0:
                    seen.add(abs(q)); activity[abs(q)] += 1
                    if level[abs(q)] == len(trail_lim): cnt += 1
                    else: learnt.append(q)
            while abs(trail[idx]) not in seen: idx -= 1
            lit = trail[idx]; idx -= 1; ci, cnt = reason[abs(lit)], cnt - 1
            if cnt == 0: break
        learnt.insert(0, -lit)
        if len(learnt) == 1: return learnt, 0
        j = max(range(1, len(learnt)), key=lambda k: level[abs(learnt[k])])
        learnt[1], learnt[j] = learnt[j], learnt[1]
        return learnt, level[abs(learnt[1])]
    def backjump(lv):
        while len(trail_lim) > lv:
            s = trail_lim.pop()
            for l in trail[s:]: phase[abs(l)] = l > 0; del value[abs(l)]
            del trail[s:]
    for c in clauses:
        c = list(dict.fromkeys(c))
        if not c: return None, stats
        if len(c) == 1:
            if val(c[0]) is False: return None, stats
            if val(c[0]) is None: assign(c[0], None)
        else: add(c)
    h = 0
    while True:
        conflict, h = propagate(h)
        if conflict is not None:
            stats["conflicts"] += 1
            if not trail_lim: return None, stats
            learnt, lv = analyse(conflict); backjump(lv); h = len(trail)
            assign(learnt[0], add(learnt) if len(learnt) > 1 else None)
            for v in activity: activity[v] *= 0.95
        else:
            free = [v for v in range(1, n + 1) if v not in value]
            if not free: return dict(value), stats
            v = max(free, key=lambda u: activity[u]); stats["decisions"] += 1
            trail_lim.append(len(trail)); assign(v if phase.get(v, False) else -v, None)

def var(r, c, d): return 81 * r + 9 * c + d + 1
def exactly_one(lits): return [lits] + [[-a, -b] for i, a in enumerate(lits) for b in lits[i + 1:]]

def sudoku_cnf(grid):
    R, cnf = range(9), []
    for r in R:
        for c in R:
            cnf += exactly_one([var(r, c, d) for d in R])
    for d in R:
        for i in R:
            cnf += exactly_one([var(i, c, d) for c in R])                       # row i
            cnf += exactly_one([var(r, i, d) for r in R])                       # column i
            br, bc = 3 * (i // 3), 3 * (i % 3)
            cnf += exactly_one([var(br + a, bc + b, d) for a in range(3) for b in range(3)])  # box i
    for r, row in enumerate(grid.split()):
        for c, ch in enumerate(row):
            if ch != ".": cnf.append([var(r, c, int(ch) - 1)])
    return cnf

puzzle = """8........ ..36..... .7..9.2.. .5...7... ....457.. ...1...3. ..1....68 ..85...1. .9....4.."""
cnf = sudoku_cnf(puzzle)
model, stats = cdcl(cnf, 729)
print(len(cnf), "clauses;", stats["decisions"], "decisions,", stats["conflicts"], "conflicts")
grid = [[next(d + 1 for d in range(9) if model[var(r, c, d)]) for c in range(9)] for r in range(9)]
for row in grid: print(" ".join(map(str, row)))
ok = all(len(set(row)) == 9 for row in grid) and all(len({grid[r][c] for r in range(9)}) == 9 for c in range(9))
print("rows and columns valid:", ok)
```

**Check.** The puzzle, which was publicised as one of the hardest for human solvers, falls after a few dozen
conflicts, and the solution satisfies the row and column checks (the boxes are guaranteed by the encoding too). Easy
newspaper puzzles need **no decisions at all**: unit propagation alone solves them, because the human "only one place
for this digit" rule is exactly unit propagation on the encoding.
:::

## Trusting the answer: certificates

A "satisfiable" answer is easy to trust: check the model against every clause. An "unsatisfiable" answer is a claim that
**no** assignment works, and SAT solvers are large, heavily optimised programs with bugs. Since the competitions of the
2010s, solvers must emit a **proof** that a small, simple checker can verify.

The common format, **DRUP** (and its extension **DRAT**), is just the list of learnt clauses in order, ending with the
empty clause. Each one is checked by **reverse unit propagation** (RUP): clause $C$ follows from the clause set $F$ if
assuming every literal of $C$ false and running unit propagation on $F$ yields a conflict. Learnt clauses always pass
this test: the conflict analysis that produced them is exactly such a propagation run. So the checker never trusts the
solver; it re-derives each step with a dozen lines of code.

:::theorem
If unit propagation on $F \cup \{\lnot\ell : \ell \in C\}$ reaches a conflict, then $F \models C$.
:::

:::proof
Unit propagation is sound: each forced literal is true in every model of the clauses and assumptions used. Reaching a
conflict shows $F \cup \{\lnot\ell : \ell \in C\}$ is unsatisfiable, and by the theorem of lesson 1, $F \models C$.
:::

Exercise 4 asks you to write the checker. The Pythagorean-triples proof was checked this way, by a verified checker,
which is why mathematicians accept a 200-terabyte proof no human will ever read.

:::warning Common mistakes
1. **Learning the decisions instead of the first UIP.** Negating all current decisions is a valid clause but nearly
   useless: it only blocks this exact path. The first-UIP clause is shorter and generalises.
2. **Backjumping to the conflict level minus one.** CDCL jumps to the **second-highest** level in the learnt clause,
   which can skip many levels. Jumping only one level is chronological backtracking with extra steps.
3. **Updating watches on backtrack.** With two watched literals, backtracking needs no watch maintenance. Code that
   moves watches back is doing unnecessary work, and often introduces bugs.
4. **Forgetting tautologies and duplicate literals.** A clause like $(x \lor \lnot x \lor y)$ breaks the "two distinct
   watches" invariant; a clause $(x \lor x)$ is really a unit clause. Clean the input first.
5. **Pairwise at-most-one on huge groups.** $\binom{1000}{2}$ is half a million clauses. Use the ladder or a
   commander encoding.
6. **Trusting UNSAT without a certificate.** Solver bugs exist; in verification an incorrect "unsatisfiable" means a
   bug reported as "proved absent". Check a proof.
:::

:::quiz Quick check
- q: 'In the worked example, what clause is learnt and to which level does the solver jump?'
  options: ['$(\lnot x_1 \lor x_5)$, level 1', '$(\lnot x_1 \lor x_6)$, level 0', '$(\lnot x_3 \lor \lnot x_4)$, level 1', '$(\lnot x_1)$, level 0']
  answer: A
  solution: |
    1. Resolving $c_4$ with the reasons of $x_4$, $x_3$, $x_2$ gives $(\lnot x_1 \lor x_5)$, with one level-2 literal.
    2. The other literal, $x_5$, is from level 1, so the solver backjumps to level 1: **A**.
    3. B uses the decision literals (the decision-based cut), not the first UIP. C is the conflict clause itself, which has two level-2 literals. D drops $x_5$, which is not implied by the formula.
- q: 'Why does CDCL terminate? Select all that apply.'
  type: multi
  options: ['Each learnt clause is not already in the clause set', 'There are finitely many clauses over $n$ variables', 'Restarts reset the learnt clauses', 'Learnt clauses are always unit clauses']
  answer: [A, B]
  solution: |
    1. A: the learnt clause would otherwise have propagated earlier; so every conflict adds a new clause.
    2. B: with at most $3^n$ clauses, only finitely many conflicts can happen.
    3. C is false: restarts keep learnt clauses (deleting them carelessly can break termination).
    4. D is false: learnt clauses become unit only after backjumping.
    5. So **A and B**.
- q: 'With two watched literals, what work is done for a clause when the solver backtracks?'
  options: ['None', 'Its watches are reset to the first two literals', 'It is re-checked for being unit', 'It is removed from all watch lists']
  answer: A
  solution: |
    1. A watched literal is non-false when chosen. Backtracking only unassigns variables, so watched literals stay non-false.
    2. The invariant still holds, so nothing changes: **A**. This is why watched literals make backjumping cheap.
    3. B, C and D describe unnecessary work.
- q: 'Where is random 3-SAT hardest for solvers?'
  options: ['Around 4.26 clauses per variable', 'With very few clauses per variable', 'With very many clauses per variable', 'Hardness does not depend on the ratio']
  answer: A
  solution: |
    1. Few clauses: almost surely satisfiable, and the solver finds a model with few conflicts.
    2. Many clauses: almost surely unsatisfiable, and conflicts come fast with short refutations.
    3. Near the threshold of about 4.26 the probability of satisfiability drops from near 1 to near 0, and the work peaks: **A**.
:::

## Exercises

:::exercise [easy] Unit propagation
Write `unit_propagate(clauses, assignment)` where `assignment` is a dict from variable to bool. Repeatedly assign
literals forced by unit clauses. Return the extended assignment (a new dict), or the string `"conflict"` if some clause
becomes all-false.

```python starter
def unit_propagate(clauses, assignment):
    pass
```

```python tests
assert unit_propagate([[1], [-1, 2], [-2, -3], [3, 4]], {}) == {1: True, 2: True, 3: False, 4: True}
assert unit_propagate([[1], [-1, 2], [-2, -1]], {}) == "conflict"
assert unit_propagate([[1, 2], [3, 4]], {}) == {}
assert unit_propagate([[-1, 2], [-2, 3]], {1: True}) == {1: True, 2: True, 3: True}
a = {1: False}
assert unit_propagate([[1, 2]], a) == {1: False, 2: True} and a == {1: False}, "do not modify the input dict"
assert unit_propagate([[]], {}) == "conflict"
```

:::solution
```python
def unit_propagate(clauses, assignment):
    a = dict(assignment)
    changed = True
    while changed:
        changed = False
        for c in clauses:
            if any(a.get(abs(l)) == (l > 0) for l in c):
                continue                              # satisfied
            free = [l for l in c if abs(l) not in a]
            if not free:
                return "conflict"
            if len(free) == 1:
                a[abs(free[0])] = free[0] > 0
                changed = True
    return a
```
A clause is satisfied if some literal is true; otherwise its unassigned literals are its only hope. Zero left is a
conflict, one left is forced. This naive loop rescans every clause after each change; watched literals avoid exactly
that rescanning.
:::
:::

:::exercise [easy] Exactly one, two ways
Write `exactly_one_pairwise(lits)` returning clauses saying exactly one of `lits` is true (pairwise encoding), and
`at_most_one_ladder(lits, next_var)` returning `(clauses, next_var)` for the sequential encoding of at-most-one, using
fresh variables numbered from `next_var` and returning the next unused number.

```python starter
def exactly_one_pairwise(lits):
    pass

def at_most_one_ladder(lits, next_var):
    pass
```

```python tests
from itertools import product
def count_models(cl, keep, n):
    seen = set()
    for b in product([False, True], repeat=n):
        if all(any(b[abs(l) - 1] == (l > 0) for l in c) for c in cl):
            seen.add(tuple(b[v - 1] for v in keep))
    return seen
for k in range(1, 6):
    xs = list(range(1, k + 1))
    m = count_models(exactly_one_pairwise(xs), xs, k)
    assert m == {tuple(i == j for i in range(k)) for j in range(k)}, f"exactly-one wrong for {k}"
    cl, nxt = at_most_one_ladder(xs, k + 1)
    assert nxt <= 2 * k + 1
    m = count_models(cl, xs, max(nxt - 1, k))
    assert m == {b for b in product([False, True], repeat=k) if sum(b) <= 1}, f"ladder wrong for {k}"
assert len(at_most_one_ladder(list(range(1, 11)), 11)[0]) < 45, "the ladder should use O(n) clauses"
```

:::solution
```python
def exactly_one_pairwise(lits):
    return [list(lits)] + [[-a, -b] for i, a in enumerate(lits) for b in lits[i + 1:]]

def at_most_one_ladder(lits, next_var):
    n = len(lits)
    if n <= 1:
        return [], next_var
    s = list(range(next_var, next_var + n - 1))       # s[i]: some of lits[0..i] is true
    cl = [[-lits[0], s[0]]]
    for i in range(1, n - 1):
        cl += [[-lits[i], s[i]], [-s[i - 1], s[i]], [-s[i - 1], -lits[i]]]
    cl.append([-s[n - 2], -lits[n - 1]])
    return cl, next_var + n - 1
```
The ladder variable $s_i$ is forced true once any $x_j$ with $j \le i$ is true, and stays true up the ladder; a true
$s_{i-1}$ then forbids $x_i$. So two true $x$'s always clash, using $3n - 4$ clauses instead of $\binom{n}{2}$. The
test projects models onto the original variables, because the auxiliary variables are only there to help.
:::
:::

:::exercise [medium] At most k with a sequential counter
Write `at_most_k(lits, k, next_var)` returning `(clauses, next_var)` that allow at most `k` of `lits` to be true
(Sinz's sequential counter). Use auxiliary variables $s_{i,j}$ for $1 \le i < n$, $1 \le j \le k$, meaning "at least
$j$ of the first $i$ literals are true". For `k == 0`, just forbid every literal.

```python starter
def at_most_k(lits, k, next_var):
    pass
```

```python tests
from itertools import product
def projected(cl, xs, n):
    out = set()
    for b in product([False, True], repeat=n):
        if all(any(b[abs(l) - 1] == (l > 0) for l in c) for c in cl):
            out.add(tuple(b[v - 1] for v in xs))
    return out
for n in range(1, 6):
    for k in range(0, n + 1):
        xs = list(range(1, n + 1))
        cl, nxt = at_most_k(xs, k, n + 1)
        got = projected(cl, xs, max(nxt - 1, n))
        want = {b for b in product([False, True], repeat=n) if sum(b) <= k}
        assert got == want, f"at_most_k wrong for n={n}, k={k}"
cl, nxt = at_most_k([-1, 2, -3], 1, 4)
got = projected(cl, [1, 2, 3], nxt - 1)
assert got == {b for b in product([False, True], repeat=3) if (not b[0]) + b[1] + (not b[2]) <= 1}, "negative literals"
```

:::hint
Index the counter as `s[i][j]` for the first `i+1` literals. The clauses are: $x_1 \to s_{1,1}$; $\lnot s_{1,j}$ for
$j > 1$; for each later $i$: $x_i \to s_{i,1}$, $s_{i-1,j} \to s_{i,j}$ (counts never decrease),
$x_i \land s_{i-1,j-1} \to s_{i,j}$ (count up), and $x_i \to \lnot s_{i-1,k}$ (overflow); finally
$x_n \to \lnot s_{n-1,k}$.
:::

:::solution
```python
def at_most_k(lits, k, next_var):
    n = len(lits)
    if k == 0:
        return [[-x] for x in lits], next_var
    if k >= n:
        return [], next_var
    s = [[next_var + i * k + j for j in range(k)] for i in range(n - 1)]   # s[i][j]: >= j+1 of lits[0..i]
    cl = [[-lits[0], s[0][0]]] + [[-s[0][j]] for j in range(1, k)]
    for i in range(1, n - 1):
        x = lits[i]
        cl.append([-x, s[i][0]])
        for j in range(k):
            cl.append([-s[i - 1][j], s[i][j]])
        for j in range(1, k):
            cl.append([-x, -s[i - 1][j - 1], s[i][j]])
        cl.append([-x, -s[i - 1][k - 1]])
    cl.append([-lits[n - 1], -s[n - 2][k - 1]])
    return cl, next_var + (n - 1) * k
```
The counter is a unary register updated literal by literal: it can only go up, and goes up by one when $x_i$ is true.
The overflow clause forbids a true $x_i$ when the count of earlier literals has already reached $k$. The encoding uses
$O(nk)$ clauses and variables, and unit propagation enforces it fully: as soon as $k$ literals are true, propagation
sets all the others false, which is the property solvers need ("arc consistency").
:::
:::

:::exercise [medium] A RUP proof checker
Write `check_rup_proof(clauses, proof)`: `proof` is a list of clauses ending with `[]`. Check each proof clause in
order by reverse unit propagation against the original clauses plus the proof clauses already checked. Return `True`
if every step checks and the last clause is empty, `False` otherwise.

```python starter
def check_rup_proof(clauses, proof):
    pass
```

```python tests
F = [[1, 2], [1, -2], [-1, 2], [-1, -2]]
assert check_rup_proof(F, [[1], []])
assert not check_rup_proof(F, [[]]), "unit propagation alone does not refute F"
assert not check_rup_proof(F, [[3], []]), "[3] does not follow by unit propagation"
assert not check_rup_proof(F, [[1]]), "a proof must end with the empty clause"
php = [[1, 2], [3, 4], [5, 6], [-1, -3], [-1, -5], [-3, -5], [-2, -4], [-2, -6], [-4, -6]]
assert check_rup_proof(php, [[-1, -4], [-1, 4], [-1], [-3, -2], [-3], [-5], []]) is True
assert not check_rup_proof([[1, 2]], [[1], []]), "[1] is not implied by (1 v 2)"
```

:::hint
For a clause $C$, start from the assignment making every literal of $C$ false (an empty clause means no assumptions)
and run unit propagation, as in exercise 1. If propagation reaches a conflict, $C$ is RUP. Note that the empty clause
is RUP exactly when unit propagation alone refutes the current set.
:::

:::solution
```python
def check_rup_proof(clauses, proof):
    def propagate_conflicts(cl, a):
        changed = True
        while changed:
            changed = False
            for c in cl:
                if any(a.get(abs(l)) == (l > 0) for l in c):
                    continue
                free = [l for l in c if abs(l) not in a]
                if not free:
                    return True
                if len(free) == 1:
                    a[abs(free[0])] = free[0] > 0
                    changed = True
        return False
    db = [list(c) for c in clauses]
    for c in proof:
        assumption = {}
        for l in c:
            if assumption.get(abs(l)) == (l > 0):
                break                                  # tautological clause: trivially true
            assumption[abs(l)] = not (l > 0)
        else:
            if not propagate_conflicts(db, assumption):
                return False
        db.append(list(c))
    return bool(proof) and proof[-1] == []
```
Each step is checked against everything accepted so far, so an error anywhere stops the proof. The checker needs no
search: unit propagation is polynomial. That asymmetry is the point: finding the proof took the solver all its
cleverness, checking it takes a few lines anyone can audit. (The pigeonhole test is 3 pigeons in 2 holes, variable
$2(i-1)+j$ meaning "pigeon $i$ sits in hole $j$"; the proof shows, one pigeon at a time, that nobody can sit in hole 1,
after which all three pigeons are forced into hole 2.)
:::
:::

:::exercise [hard] First-UIP conflict analysis
Write `first_uip(trail, clause_db, conflict)` where `trail` is a list of `(literal, level, reason)` triples in
assignment order (`reason` is an index into `clause_db`, or `None` for decisions) and `conflict` is the index of the
all-false clause. Return the learnt clause as a list whose **first** element is the asserting literal, followed by the
other literals in any order, and the backjump level, as a pair.

```python starter
def first_uip(trail, clause_db, conflict):
    pass
```

```python tests
db = [[-1, 2], [-1, 3, 5], [-2, 4], [-3, -4], [1, 5, -2], [2, 3], [2, -3], [6, -5]]
trail = [(-6, 1, None), (-5, 1, 7), (1, 2, None), (2, 2, 0), (3, 2, 1), (4, 2, 2)]
learnt, lvl = first_uip(trail, db, 3)
assert learnt[0] == -1 and sorted(learnt) == [-1, 5] and lvl == 1, (learnt, lvl)
# a UIP that is not the decision: x1 decided, x2 forced, x2 alone forces x3 and x4, which clash
db2 = [[-1, 2], [-2, 3], [-2, 4], [-3, -4, -7]]
trail2 = [(7, 1, None), (1, 2, None), (2, 2, 0), (3, 2, 1), (4, 2, 2)]
learnt, lvl = first_uip(trail2, db2, 3)
assert learnt[0] == -2 and sorted(learnt) == [-7, -2] and lvl == 1, (learnt, lvl)
# a learnt unit clause jumps to level 0
db3 = [[-1, 2], [-1, -2]]
learnt, lvl = first_uip([(1, 1, None), (2, 1, 0)], db3, 1)
assert learnt == [-1] and lvl == 0
```

:::hint
Keep a set of variables already seen and a counter of seen variables at the conflict level that are not yet resolved
away. Walk the trail backwards; each time you reach a seen variable at the conflict level, decrement the counter, and
if it reaches zero that literal is the UIP; otherwise add the literals of its reason clause. Literals at lower levels go
straight into the learnt clause.
:::

:::solution
```python
def first_uip(trail, clause_db, conflict):
    info = {abs(l): (lv, r) for l, lv, r in trail}
    cur = trail[-1][1]
    seen, learnt, counter = set(), [], 0
    def add(clause, skip=None):
        nonlocal counter
        for q in clause:
            v = abs(q)
            if v == skip or v in seen or info[v][0] == 0:
                continue
            seen.add(v)
            if info[v][0] == cur:
                counter += 1
            else:
                learnt.append(q)
    add(clause_db[conflict])
    for lit, lv, reason in reversed(trail):
        v = abs(lit)
        if v not in seen:
            continue
        counter -= 1
        if counter == 0:
            uip = -lit
            break
        add(clause_db[reason], skip=v)
    back = max((info[abs(q)][0] for q in learnt), default=0)
    return [uip] + learnt, back
```
The counter tracks how many conflict-level literals remain in the clause being built. Each resolution step removes one
(the variable being resolved on) and may add more from its reason. When exactly one remains, the cut through it
separates the decision from the conflict, and that variable is the first UIP. In the second test this is $x_2$, not the
decision $x_1$: the learnt clause $(\lnot x_2 \lor \lnot x_7)$ is more general than anything mentioning $x_1$, since any
other way of reaching $x_2$ is blocked too.
:::
:::

:::exercise [hard] Counting solutions with blocking clauses
Write `all_solutions(clauses, n, project)`: return the set of distinct tuples of truth values of the variables in
`project` (in that order) that extend to a model of the clauses. Use a solver plus **blocking clauses**: after each
model, add a clause that forbids its projection, and solve again. Then use it to count proper 3-colourings of a
5-cycle (the answer is 30).

```python starter
def all_solutions(clauses, n, project):
    pass
```

```python tests
from itertools import product
def brute(cl, n, proj):
    return {tuple(b[v - 1] for v in proj) for b in product([False, True], repeat=n)
            if all(any(b[abs(l) - 1] == (l > 0) for l in c) for c in cl)}
import random
rng = random.Random(3)
for _ in range(40):
    n = rng.randint(1, 6)
    cl = [[rng.choice([1, -1]) * rng.randint(1, n) for _ in range(rng.randint(1, 3))] for _ in range(rng.randint(0, 8))]
    proj = sorted(rng.sample(range(1, n + 1), rng.randint(1, n)))
    assert all_solutions(cl, n, proj) == brute(cl, n, proj), cl
x = lambda v, c: 3 * v + c + 1
col = []
for v in range(5):
    col.append([x(v, c) for c in range(3)])
    col += [[-x(v, c), -x(v, d)] for c in range(3) for d in range(c + 1, 3)]
    col += [[-x(v, c), -x((v + 1) % 5, c)] for c in range(3)]
assert len(all_solutions(col, 15, list(range(1, 16)))) == 30
```

:::hint
Any complete solver works; a short recursive DPLL (unit propagation, then branch) is enough here. The blocking clause
for a projected model is the disjunction of the **negated** projected literals: some projected variable must differ
next time. Without projection you would count assignments to irrelevant or auxiliary variables too.
:::

:::solution
```python
def dpll(clauses, a=None):
    a = dict(a or {})
    while True:                                       # unit propagation
        unit = None
        for c in clauses:
            if any(a.get(abs(l)) == (l > 0) for l in c):
                continue
            free = [l for l in c if abs(l) not in a]
            if not free:
                return None
            if len(free) == 1:
                unit = free[0]
                break
        if unit is None:
            break
        a[abs(unit)] = unit > 0
    for c in clauses:                                 # branch on an unassigned literal
        for l in c:
            if abs(l) not in a and not any(a.get(abs(m)) == (m > 0) for m in c):
                for b in (True, False):
                    r = dpll(clauses, {**a, abs(l): b})
                    if r is not None:
                        return r
                return None
    return a

def all_solutions(clauses, n, project):
    cl, found = [list(c) for c in clauses], set()
    while True:
        m = dpll(cl)
        if m is None:
            return found
        sol = tuple(m.get(v, False) for v in project)  # unconstrained variables can take False
        found.add(sol)
        cl.append([-v if b else v for v, b in zip(project, sol)])
```
Each blocking clause removes exactly one projected solution and nothing else, so the loop finds every projected
solution once and then hits UNSAT. Variables left unassigned by DPLL are unconstrained, so setting them to `False` gives
a genuine model. A 5-cycle with 3 colours has $(3-1)^5 + (-1)^5(3-1) = 30$ proper colourings, the chromatic polynomial
of a cycle. Solution counting (#SAT) is much harder than SAT in general; dedicated model counters avoid enumerating one
by one.
:::
:::

:::summary
- DPLL forgets why it failed. **CDCL** analyses each conflict in the **implication graph**, **learns** a clause and
  **backjumps** non-chronologically to the second-highest level of that clause.
- **First-UIP** learning resolves the conflict clause backwards along the trail until one literal of the current level
  remains. The learnt clause is a resolution consequence, is **asserting** after the backjump, and is new, so CDCL
  terminates; a CDCL run on UNSAT input is a resolution refutation (so pigeonhole stays exponential).
- Speed comes from **two watched literals** (no work on backtrack), **VSIDS** activities, **phase saving**,
  **restarts** and learnt-clause deletion. Random 3-SAT is hardest near 4.26 clauses per variable.
- Encodings: exactly-one (pairwise, ladder), at-most-$k$ (Sinz's sequential counter), symmetry breaking, incremental
  solving with assumptions. Unit propagation on a good encoding does much of the reasoning (Sudoku).
- Trust UNSAT answers through **certificates**: DRUP/DRAT proofs checked by **reverse unit propagation**.
:::
