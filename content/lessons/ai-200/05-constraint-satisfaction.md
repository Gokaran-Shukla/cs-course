---
title: "Constraint satisfaction"
minutes: 80
objectives:
  - "Formulate problems such as map colouring, n-queens, Sudoku and scheduling as constraint satisfaction problems"
  - "Solve CSPs with backtracking search, and speed it up with the MRV, degree and least-constraining-value heuristics and forward checking"
  - "Define arc consistency and implement the AC-3 algorithm, and combine propagation with search"
  - "Solve large CSPs with the min-conflicts local search, and explain when problem structure makes a CSP easy"
---

A university must schedule 400 exams into 30 time slots so that no student sits two exams at
once, no room is double-booked, and each lecturer's exams avoid their teaching days. A Sudoku
asks you to fill 81 squares so that no row, column or box repeats a digit. A compiler must place
hundreds of variables into 16 machine registers so that no two variables that are alive at the
same time share one. These look like different problems, but they have exactly the same shape:
*variables*, each needing a *value*, subject to *constraints* between them. In the search of
lessons 2 and 3, a state was a black box that only the goal test could look inside. Here we can
see inside it, and that changes everything: a solver can notice that a partial assignment is
already doomed, cross out impossible values before trying them, and solve puzzles with
$10^{60}$ possible fillings in a fraction of a second. This lesson shows how.

## Constraint satisfaction problems

A **constraint satisfaction problem (CSP)** has three parts:

- a set of **variables** $X_1, \dots, X_n$;
- for each variable a **domain** $D_i$ of allowed values;
- a set of **constraints**, each restricting the values that some subset of variables may take
  together.

An **assignment** gives values to some variables. It is **consistent** if it violates no
constraint, **complete** if every variable has a value, and a **solution** is a complete,
consistent assignment. A constraint on one variable is **unary** ($X_1 \ne 3$), on two variables
**binary** ($X_1 \ne X_2$), and on more **global** (for example **AllDiff**: all the variables
take different values). A binary CSP can be drawn as a **constraint graph**: one vertex per
variable, one edge per constraint.

The classic example colours the map of the states and territories of Australia with red, green
and blue so that no two neighbours share a colour.

```text
         NT ------ Q              Variables: WA, NT, SA, Q, NSW, V, T
        /  \      / \             Domains:   {red, green, blue} for each
      WA -- SA ----- NSW          Constraints: neighbours differ:
              \     /               WA≠NT, WA≠SA, NT≠SA, NT≠Q, SA≠Q,
                 V                   SA≠NSW, SA≠V, Q≠NSW, NSW≠V
                                  (T, Tasmania, has no neighbours)
       T
```

Why not just use the search algorithms you already know? You could: a state is a partial
assignment, an action assigns a value to an unassigned variable. But that formulation is blind
to the problem's structure. With $n$ variables and $d$ values, the first level has $nd$
branches, the next $(n - 1)d$ and so on, giving $n!\, d^n$ leaves, even though there are only
$d^n$ complete assignments. CSP solvers exploit two facts that general search ignores:

1. **Commutativity.** The order in which values are assigned does not matter: WA = red then
   NT = green is the same assignment as the reverse. So it suffices to assign **one variable per
   level** of the tree, giving $d^n$ leaves.
2. **Constraints can be checked on partial assignments.** As soon as WA and NT are both red, no
   completion can succeed, so the whole subtree can be abandoned.

## Backtracking search

**Backtracking search** is depth-first search that assigns one variable at a time and backs up
as soon as an assignment breaks a constraint. You met the idea in dsa-231 (backtracking and branch and bound) for
generating permutations and subsets; here it is in its CSP form.

```python run
NEIGHBOURS = {
    "WA": ["NT", "SA"], "NT": ["WA", "SA", "Q"], "SA": ["WA", "NT", "Q", "NSW", "V"],
    "Q": ["NT", "SA", "NSW"], "NSW": ["Q", "SA", "V"], "V": ["SA", "NSW"], "T": [],
}
COLOURS = ["red", "green", "blue"]

def consistent(var, value, assignment):
    return all(assignment.get(n) != value for n in NEIGHBOURS[var])

def backtrack(assignment, order, trace):
    if len(assignment) == len(order):
        return assignment
    var = order[len(assignment)]                 # the next variable in a fixed order
    for value in COLOURS:
        if consistent(var, value, assignment):
            assignment[var] = value
            trace.append(f"{var}={value}")
            result = backtrack(assignment, order, trace)
            if result is not None:
                return result
            del assignment[var]                  # undo and try the next value
            trace.append(f"undo {var}")
    return None

trace = []
print(backtrack({}, ["WA", "NSW", "NT", "V", "SA", "Q", "T"], trace))
print("steps:", " ".join(trace))
```

With this awkward order the solver paints itself into a corner at its second step. WA = red and
NSW = red look harmless (they are not neighbours), but then SA, which borders both, must be green
or blue, and NT and Q, which border SA and each other, cannot both find a colour. The solver only
discovers this deep down, and undoes eight assignments before it gives up NSW = red. Plain backtracking makes
three decisions blindly: *which variable next*, *which value first*, and *what to infer* after an
assignment. Good answers to these questions make all the difference.

**Which variable next?** The **minimum-remaining-values (MRV)** heuristic, also called
"most constrained variable" or "fail first", picks the variable with the fewest legal values
left. If some variable has none, MRV picks it at once and the failure is detected immediately
instead of deep in the tree. To break ties, for example at the very start, the **degree
heuristic** picks the variable involved in the most constraints with unassigned variables: in
Australia, SA (degree 5).

**Which value first?** The **least-constraining-value** heuristic tries first the value that rules
out the fewest choices for the neighbouring variables. Note the asymmetry: choose the variable
that is most likely to *fail* (to prune the tree early), but the value most likely to *succeed*
(we only need one solution).

**What to infer?** **Forward checking**: after assigning $X = v$, delete $v$ (or whatever the
constraints forbid) from the domains of $X$'s unassigned neighbours. If any domain becomes empty,
backtrack immediately. Forward checking and MRV are natural partners: forward checking keeps the
domains up to date, and MRV reads them.

```python run
def plain_backtracking(n):
    """n-queens: one queen per column; the variable for column c is its row."""
    rows, nodes = [], [0]
    def ok(r):
        c = len(rows)
        return all(r != rr and abs(r - rr) != c - cc for cc, rr in enumerate(rows))
    def bt():
        if len(rows) == n:
            return True
        for r in range(n):
            nodes[0] += 1
            if ok(r):
                rows.append(r)
                if bt():
                    return True
                rows.pop()
        return False
    bt()
    return nodes[0]

def mrv_forward_checking(n):
    domains = {c: set(range(n)) for c in range(n)}
    assignment, nodes = {}, [0]
    def bt():
        if len(assignment) == n:
            return True
        var = min((c for c in range(n) if c not in assignment), key=lambda c: (len(domains[c]), c))
        for r in sorted(domains[var]):
            nodes[0] += 1
            removed, wiped_out = [], False
            for c in range(n):                        # forward checking
                if c in assignment or c == var:
                    continue
                for bad in (r, r + (c - var), r - (c - var)):   # same row, both diagonals
                    if bad in domains[c]:
                        domains[c].discard(bad)
                        removed.append((c, bad))
                if not domains[c]:
                    wiped_out = True
                    break
            if not wiped_out:
                assignment[var] = r
                if bt():
                    return True
                del assignment[var]
            for c, bad in removed:                    # undo the pruning
                domains[c].add(bad)
        return False
    bt()
    return nodes[0]

print("  n   plain backtracking   MRV + forward checking   (values tried)")
for n in (8, 12, 16, 30, 60):
    plain = plain_backtracking(n) if n <= 16 else "too slow"
    print(f"{n:3d}   {str(plain):>18}   {mrv_forward_checking(n):>22}")
```

At $n = 16$ plain backtracking tries 160,712 values and MRV with forward checking tries 44. At
$n = 20$ plain backtracking needs about four million; with the two heuristics even 60 queens are
placed after trying fewer than two thousand values. (The counts jump around with $n$, because
they depend on where the first solution happens to lie in the search order.)

:::example Colouring Australia with MRV and the degree heuristic
**Problem.** Colour the Australia map using MRV, the degree heuristic for ties, and forward
checking. Show that no backtracking is needed.

**Plan.** At each step, list the remaining domains, choose a variable, assign the first colour,
and prune the neighbours' domains.

**Solution.**

1. All domains have 3 colours, so MRV ties everywhere. The degree heuristic picks **SA** (5
   neighbours). SA = red. Forward checking removes red from WA, NT, Q, NSW and V.
2. Now WA, NT, Q, NSW and V each have $\{$green, blue$\}$ (2 values); T has 3. Ties again; the
   degree heuristic counts *unassigned* neighbours: NT has 2 (WA, Q), Q has 2 (NT, NSW), NSW 2,
   WA 1, V 1. Pick **NT** = green. Prune: WA and Q lose green.
3. WA = $\{$blue$\}$ and Q = $\{$blue$\}$: MRV picks **WA** = blue (one value). Then **Q** = blue.
   Q's neighbour NSW loses blue: NSW = $\{$green$\}$.
4. **NSW** = green. V loses green: V = $\{$blue$\}$. **V** = blue.
5. **T** = red (any colour works).

**Check.** Every neighbouring pair differs: SA red against WA blue, NT green, Q blue, NSW green and
V blue; NT green against WA blue and Q blue; NSW green against Q blue and V blue. Seven variables
were assigned with no backtracking at all, against the dead end the plain solver hit. MRV made
each choice forced once the first two were made.
:::

## Constraint propagation and arc consistency

Forward checking only looks one step ahead: it prunes the neighbours of the variable just
assigned, but never asks whether the pruned neighbours are still consistent *with each other*.
Suppose WA = red and then Q = green. Forward checking leaves NT with $\{$blue$\}$ (it borders
both) and SA with $\{$blue$\}$ (likewise). NT and SA are neighbours, so they cannot both be
blue: the partial assignment is already dead, but forward checking does not notice, and the
search wanders on. **Constraint propagation** keeps going: each deletion can cause further
deletions, rippling through the constraint graph, until such contradictions surface.

The most widely used form is arc consistency. An **arc** is a directed pair $(X, Y)$ of variables
linked by a constraint.

:::definition Arc consistency
The arc $(X, Y)$ is **arc consistent** if for every value $x$ in $D_X$ there is some value $y$ in
$D_Y$ such that $(x, y)$ satisfies the constraint between $X$ and $Y$. A CSP is arc consistent
if every arc is.
:::

To make $(X, Y)$ consistent, **revise** $D_X$ by deleting every value with no **support** in
$D_Y$. The **AC-3** algorithm (Alan Mackworth, 1977) keeps a queue of arcs to check. It starts
with all arcs; whenever revising $(X, Y)$ deletes something from $D_X$, every arc $(Z, X)$
pointing *into* $X$ must be checked again, because a value of $Z$ might have relied on what was
deleted.

```text
AC-3(csp):
    queue = all arcs (X, Y)
    while queue not empty:
        (X, Y) = pop(queue)
        if REVISE(X, Y):                   # deleted something from D_X
            if D_X is empty: return False   # no solution
            for each neighbour Z of X except Y:
                push (Z, X)
    return True
```

With $n$ variables, domains of size at most $d$ and $c$ binary constraints, each arc can be
re-queued at most $d$ times (once per deletion from its target's domain), and revising costs
$O(d^2)$, so AC-3 runs in $O(c\,d^3)$ time.

```python run
from collections import deque

def revise(domains, x, y, ok):
    removed = False
    for vx in set(domains[x]):
        if not any(ok(vx, vy) for vy in domains[y]):
            domains[x].discard(vx)
            removed = True
    return removed

def ac3(domains, neighbours, ok):
    queue = deque((x, y) for x in domains for y in neighbours[x])
    while queue:
        x, y = queue.popleft()
        if revise(domains, x, y, ok):
            if not domains[x]:
                return False
            for z in neighbours[x]:
                if z != y:
                    queue.append((z, x))
    return True

NEIGHBOURS = {
    "WA": ["NT", "SA"], "NT": ["WA", "SA", "Q"], "SA": ["WA", "NT", "Q", "NSW", "V"],
    "Q": ["NT", "SA", "NSW"], "NSW": ["Q", "SA", "V"], "V": ["SA", "NSW"], "T": [],
}
different = lambda a, b: a != b

def show(title, fixed):
    domains = {v: {"red", "green", "blue"} for v in NEIGHBOURS}
    domains.update(fixed)
    ok = ac3(domains, NEIGHBOURS, different)
    print(title, "-> AC-3 succeeded:", ok)
    print("   ", {v: sorted(d) for v, d in domains.items()})

show("WA = red, NT = green", {"WA": {"red"}, "NT": {"green"}})
show("WA = red, Q = green", {"WA": {"red"}, "Q": {"green"}})
```

In the first case propagation alone finishes the whole mainland: SA, bordering WA (red) and NT
(green), must be blue; then Q, bordering NT and SA, must be red; NSW must be green and V red. Only
Tasmania keeps all three colours. No search was needed. In the second case AC-3 finds the dead end
that forward checking missed: NT and SA are each forced to blue, and revising the arc between them
empties a domain, so it returns `False` without trying a single further assignment.

Arc consistency is not the end of the story. It can leave a CSP that has no solution looking fine:
three mutually adjacent regions with only two colours each are arc consistent (every value has a
support in each single neighbour) yet unsolvable. Stronger notions, such as **path consistency**
(for every pair, every consistent pair of values extends to any third variable) and
**$k$-consistency**, catch more, at higher cost. In practice solvers interleave cheap propagation
with search: run AC-3 after every assignment, an algorithm called **maintaining arc consistency
(MAC)**.

:::example Sudoku as a CSP
**Problem.** Solve two Sudoku puzzles, an easy one and one famous for being hard, by arc
consistency plus backtracking with MRV, and see how much each part contributes.

**Plan.**

1. Variables: the 81 cells. Domains: $\{1, \dots, 9\}$, or the given digit.
2. Constraints: each cell differs from its 20 **peers** (same row, column or 3-by-3 box). The
   three AllDiff constraints per cell become 20 binary $\ne$ constraints.
3. For a $\ne$ constraint, revising $(X, Y)$ can only delete something when $D_Y$ has a single
   value $v$: then $v$ is removed from $D_X$.
4. Run AC-3 first; if cells remain open, pick the open cell with the fewest values (MRV), try each
   value, and run AC-3 again (MAC).

**Solution.**

```python run
from collections import deque

CELLS = [(r, c) for r in range(9) for c in range(9)]
PEERS = {}
for r, c in CELLS:
    box = {(3 * (r // 3) + i, 3 * (c // 3) + j) for i in range(3) for j in range(3)}
    PEERS[(r, c)] = ({(r, k) for k in range(9)} | {(k, c) for k in range(9)} | box) - {(r, c)}

def ac3(domains, queue):
    while queue:
        x, y = queue.popleft()
        if len(domains[y]) == 1:                  # only then can x lose a value
            v = next(iter(domains[y]))
            if v in domains[x]:
                domains[x] = domains[x] - {v}
                if not domains[x]:
                    return False
                queue.extend((z, x) for z in PEERS[x] if z != y)
    return True

def search(domains, stats):
    open_cells = [v for v in CELLS if len(domains[v]) > 1]
    if not open_cells:
        return domains
    var = min(open_cells, key=lambda v: len(domains[v]))         # MRV
    for value in sorted(domains[var]):
        stats["guesses"] += 1
        trial = {k: set(d) for k, d in domains.items()}
        trial[var] = {value}
        if ac3(trial, deque((z, var) for z in PEERS[var])):      # MAC
            result = search(trial, stats)
            if result:
                return result
    return None

def solve(puzzle):
    domains = {cell: ({int(ch)} if ch != "0" else set(range(1, 10)))
               for cell, ch in zip(CELLS, puzzle)}
    ac3(domains, deque((x, y) for x in CELLS for y in PEERS[x]))
    fixed = sum(len(d) == 1 for d in domains.values())
    stats = {"guesses": 0}
    result = search(domains, stats)
    grid = [[next(iter(result[(r, c)])) for c in range(9)] for r in range(9)]
    return grid, fixed, stats["guesses"]

def valid(grid):
    units = [[(r, c) for c in range(9)] for r in range(9)] + \
            [[(r, c) for r in range(9)] for c in range(9)] + \
            [[(3 * br + i, 3 * bc + j) for i in range(3) for j in range(3)]
             for br in range(3) for bc in range(3)]
    return all(sorted(grid[r][c] for r, c in unit) == list(range(1, 10)) for unit in units)

puzzles = {
    "easy": "003020600900305001001806400008102900700000008006708200002609500800203009005010300",
    "hard": "800000000003600000070090200050007000000045700000100030001000068008500010090000400",
}
for name, p in puzzles.items():
    grid, fixed, guesses = solve(p)
    print(f"{name}: {p.count('0')} blanks, AC-3 alone fixes {fixed} of 81 cells, "
          f"guesses during search: {guesses}, valid: {valid(grid)}")
    for row in grid[:3]:
        print("   ", row)
```

**Check.** The easy puzzle is solved by propagation alone (all 81 cells fixed, zero guesses), which
is why newspapers grade it easy: a human solves it by repeatedly crossing out digits already used
by peers. The hard puzzle, published in 2012 by the mathematician Arto Inkala as "the world's
hardest Sudoku", gains nothing from arc consistency at the start and needs a couple of thousand
guesses, still well under a second. The `valid` function confirms each row, column and box holds
1 to 9 exactly once.
:::

## Local search: min-conflicts

Backtracking builds a solution one variable at a time. **Local search** works with *complete*
assignments instead: start with every variable assigned (probably violating many constraints)
and repeatedly change one variable's value to reduce the number of violations. The
**min-conflicts** heuristic picks a variable that is in conflict at random, and gives it the value
that minimises the number of conflicts, breaking ties at random.

```text
MIN-CONFLICTS(csp, max_steps):
    current = a complete assignment (random or greedy)
    repeat max_steps times:
        if current is a solution: return current
        var = a randomly chosen conflicted variable
        value = the value of var that minimises conflicts
        set var = value in current
    return failure
```

On n-queens it is astonishingly effective: the number of steps needed is roughly independent of
$n$, so a million queens are placed in about 50 steps on average from a good start (Steven Minton
and colleagues, 1992). The code keeps counts of queens per row and per diagonal so that each step
costs $O(n)$:

```python run
import numpy as np

def min_conflicts_queens(n, max_steps=100_000, seed=0):
    rng = np.random.default_rng(seed)
    rows = np.empty(n, dtype=int)                 # rows[c] = row of the queen in column c
    in_row = np.zeros(n, int)                     # queens per row
    diag1 = np.zeros(2 * n, int)                  # queens per diagonal r + c
    diag2 = np.zeros(2 * n, int)                  # queens per anti-diagonal r - c + n
    every_row = np.arange(n)

    def place(c, r, sign):
        in_row[r] += sign; diag1[r + c] += sign; diag2[r - c + n] += sign

    def best_row(c):                              # conflicts for every row of column c
        conflicts = in_row + diag1[every_row + c] + diag2[every_row - c + n]
        return rng.choice(np.flatnonzero(conflicts == conflicts.min()))

    for c in range(n):                            # greedy start: least-conflicting rows
        rows[c] = best_row(c)
        place(c, rows[c], +1)
    cols = np.arange(n)
    for step in range(max_steps):
        clash = in_row[rows] + diag1[rows + cols] + diag2[rows - cols + n] - 3
        conflicted = np.flatnonzero(clash > 0)
        if len(conflicted) == 0:
            return rows, step
        c = rng.choice(conflicted)
        place(c, rows[c], -1)                     # lift the queen ...
        rows[c] = best_row(c)                     # ... and put it on the best row
        place(c, rows[c], +1)
    return None, max_steps

for n in (8, 100, 1000, 5000):
    rows, steps = min_conflicts_queens(n)
    ok = len(set(rows)) == n and len(set(rows + np.arange(n))) == n and len(set(rows - np.arange(n))) == n
    print(f"n = {n:5d}: solved after {steps:4d} repair steps, valid: {ok}")
```

Min-conflicts shines when solutions are dense and scattered through the space, and it adapts
gracefully to change: if a constraint is added to a solved schedule (a lecturer falls ill), it
repairs the old solution rather than starting again. It was used to schedule observations for the
Hubble Space Telescope, cutting the time to plan a week of observations from three weeks to around
ten minutes. Like all local search, it can get stuck on **plateaus** and local minima; random
restarts and **tabu search** (forbidding recently changed values) help. It also cannot prove that
no solution exists; only systematic search can.

:::aside The structure of a problem
The constraint graph often tells you how hard a CSP is. **Independent subproblems**: Tasmania is
disconnected from the mainland, so it can be coloured separately; splitting $n$ variables into
components of size $c$ turns $d^n$ work into $(n/c)\, d^c$. **Trees**: if the constraint graph has
no cycles, the CSP can be solved in $O(n d^2)$ time with *no backtracking at all*. Order the
variables so that each comes after its parent, make each arc (parent, child) consistent from the
leaves up, then assign values from the root down; each value chosen is guaranteed a consistent
value for its children. **Nearly trees**: delete a small **cycle cutset** of $c$ variables (in
Australia, SA alone) to leave a tree, then try each of the $d^c$ assignments of the cutset and
solve the remaining tree: $O(d^c \cdot (n - c) d^2)$. These results connect hardness to graph
structure, an idea that runs through modern AI, from Bayesian networks (lesson 7) to database
query optimisation.
:::

:::warning Common mistakes
1. **Forgetting to undo.** Backtracking must restore everything it changed: the assignment *and*
   the pruned domain values. A forgotten `domains[c].add(...)` corrupts the search silently, and the
   solver then reports "no solution" for solvable problems.
2. **Re-queueing the wrong arcs in AC-3.** When $D_X$ shrinks, it is the arcs *into* $X$, $(Z, X)$,
   that must be rechecked, not the arcs out of $X$.
3. **Thinking arc consistency means solvable.** Arc consistency can leave every domain non-empty
   while no solution exists (a triangle with two colours). Only search, or stronger consistency,
   decides.
4. **Mixing up the two "most" heuristics.** Choose the *most* constrained **variable** (fail
   first) but the *least* constraining **value** (succeed first).
5. **Iterating over a set while deleting from it.** `for v in domains[x]: domains[x].discard(v)`
   raises an error; loop over a copy (`set(domains[x])`).
6. **Expecting local search to prove impossibility.** If min-conflicts fails after many steps, the
   problem may still have solutions, or may have none; it cannot tell you which.
:::

:::quiz Quick check
- q: "In the Australia map-colouring CSP, which variable does the degree heuristic choose first?"
  options: ["WA", "SA", "T", "NSW"]
  answer: B
  solution: |
    1. At the start every domain has 3 values, so MRV ties and the degree heuristic breaks the tie.
    2. The degree is the number of constraints with unassigned variables: SA has 5 (WA, NT, Q, NSW, V).
    3. So **B**, SA. NSW has 3, WA has 2 and T has 0.
- q: "Variables X and Y have domains {1, 2, 3} and the constraint X < Y. After making both arcs consistent, what are the domains?"
  options: ["X = {1, 2}, Y = {2, 3}", "X = {1, 2, 3}, Y = {1, 2, 3}", "X = {1}, Y = {3}", "X = {1, 2}, Y = {1, 2, 3}"]
  answer: A
  solution: |
    1. Revise (X, Y): X = 3 has no supporting Y (nothing is larger than 3 in {1, 2, 3}), so delete it: X = {1, 2}.
    2. Revise (Y, X): Y = 1 has no supporting X (nothing smaller than 1), so delete it: Y = {2, 3}.
    3. Check again: X = 1 and X = 2 have supports (Y = 2 or 3, and Y = 3); Y = 2 and 3 have supports. Stable.
    4. So the answer is **A**. C is the result of a stronger (and wrong) reasoning that tries to fix one solution; D forgets to revise Y.
- q: "Which statements about constraint satisfaction are true? Select all that apply."
  type: multi
  options: ["Forward checking deletes values from the domains of the just-assigned variable's neighbours", "An arc-consistent CSP always has a solution", "A CSP whose constraint graph is a tree can be solved in $O(nd^2)$ time", "Min-conflicts can prove that a CSP has no solution"]
  answer: [A, C]
  solution: |
    1. A is true: that is exactly what forward checking does.
    2. B is false: a triangle of three mutually different variables with domains {red, green} is arc consistent but unsolvable.
    3. C is true: tree-structured CSPs are solved by directional arc consistency and a backtrack-free pass.
    4. D is false: local search explores complete assignments without bookkeeping that could prove impossibility.
- q: "Why does a CSP solver assign one variable per level of the search tree instead of choosing any variable at any level?"
  options: ["Because the order of assignments does not change the resulting assignment", "Because it makes the solution optimal", "Because constraints can only be checked at the leaves", "Because variables must be assigned alphabetically"]
  answer: A
  solution: |
    1. Assignment is **commutative**: WA = red, NT = green is the same as NT = green, WA = red.
    2. So exploring every variable at every level only repeats the same assignments in different orders, multiplying the leaves by $n!$. Fixing one variable per level removes that redundancy: **A**.
    3. B is wrong (CSPs have no costs to optimise here); C is the opposite of the truth (early checking is the point); D is not a rule.
:::

## Exercises

:::exercise [easy] A consistent colouring?
Write `consistent(assignment, neighbours)`: `assignment` maps some regions to colours, and
`neighbours` maps each region to its neighbours. Return `True` if no two assigned neighbours share
a colour. Unassigned regions are ignored.

```python starter
def consistent(assignment, neighbours):
    # your code here
    pass
```

```python tests
NB = {"WA": ["NT", "SA"], "NT": ["WA", "SA", "Q"], "SA": ["WA", "NT", "Q", "NSW", "V"],
      "Q": ["NT", "SA", "NSW"], "NSW": ["Q", "SA", "V"], "V": ["SA", "NSW"], "T": []}
assert consistent({}, NB) is True
assert consistent({"WA": "red", "NT": "green"}, NB) is True
assert consistent({"WA": "red", "NT": "red"}, NB) is False
assert consistent({"WA": "red", "Q": "red", "T": "red"}, NB) is True, "WA and Q are not neighbours"
full = {"WA": "red", "NT": "green", "SA": "blue", "Q": "red", "NSW": "green", "V": "red", "T": "green"}
assert consistent(full, NB) is True
```

:::solution
```python
def consistent(assignment, neighbours):
    for region, colour in assignment.items():
        for other in neighbours[region]:
            if assignment.get(other) == colour:
                return False
    return True
```
`assignment.get(other)` returns `None` for an unassigned neighbour, which never equals a colour, so
unassigned regions are ignored automatically. Each edge is checked twice (once from each end),
which is harmless.
:::
:::

:::exercise [easy] Counting attacks
In the n-queens problem with one queen per column, `rows[c]` is the row of the queen in column
`c`. Write `attacking_pairs(rows)` returning the number of pairs of queens that attack each other
(same row or same diagonal).

```python starter
def attacking_pairs(rows):
    # your code here
    pass
```

```python tests
assert attacking_pairs([0, 0]) == 1
assert attacking_pairs([0, 1]) == 1, "a diagonal"
assert attacking_pairs([1, 3, 0, 2]) == 0, "a 4-queens solution"
assert attacking_pairs([0, 1, 2, 3]) == 6, "all on one diagonal"
assert attacking_pairs([0, 0, 0]) == 3
```

:::solution
```python
def attacking_pairs(rows):
    n = len(rows)
    count = 0
    for a in range(n):
        for b in range(a + 1, n):
            if rows[a] == rows[b] or abs(rows[a] - rows[b]) == b - a:
                count += 1
    return count
```
Two queens in columns $a < b$ share a diagonal exactly when the difference in rows equals the
difference in columns. This count is the objective that min-conflicts drives to zero. Counting
queens per row and per diagonal, as the lesson's code does, gives the same number in $O(n)$ time
instead of $O(n^2)$: a line with $k$ queens contributes $k(k-1)/2$ pairs.
:::
:::

:::exercise [medium] Revise one arc
Write `revise(domains, x, y, ok)`: delete from `domains[x]` (a set) every value `vx` for which no
`vy` in `domains[y]` satisfies `ok(vx, vy)`. Change `domains[x]` in place and return `True` if
anything was deleted.

```python starter
def revise(domains, x, y, ok):
    # your code here
    pass
```

```python tests
d = {"X": {1, 2, 3}, "Y": {1, 2, 3}}
assert revise(d, "X", "Y", lambda a, b: a < b) is True
assert d["X"] == {1, 2}
assert revise(d, "X", "Y", lambda a, b: a < b) is False, "nothing more to delete"
d = {"A": {"red", "green"}, "B": {"green"}}
assert revise(d, "A", "B", lambda a, b: a != b) is True and d["A"] == {"red"}
d = {"P": {0, 1, 2, 3, 4}, "Q": {4}}
assert revise(d, "P", "Q", lambda p, q: p + q == 6) is True and d["P"] == {2}
```

:::hint
Loop over a **copy** of `domains[x]`, because you will delete from the set while looping.
:::

:::solution
```python
def revise(domains, x, y, ok):
    removed = False
    for vx in set(domains[x]):
        if not any(ok(vx, vy) for vy in domains[y]):
            domains[x].discard(vx)
            removed = True
    return removed
```
`any` stops at the first supporting value, so a value with support costs little to check. The
worst case is $O(d^2)$ checks per call. Note that revising $(X, Y)$ only ever changes $D_X$; to
make the constraint consistent in both directions you also need $(Y, X)$, which is why AC-3 puts
both arcs of every constraint in its queue.
:::
:::

:::exercise [medium] How many ways to place the queens?
Write `count_queens(n)` returning the number of solutions of the n-queens problem, by
backtracking with one queen per column. Make the consistency check fast by keeping sets of used
rows and diagonals.

```python starter
def count_queens(n):
    # your code here
    pass
```

```python tests
assert count_queens(1) == 1
assert count_queens(2) == 0 and count_queens(3) == 0
assert count_queens(4) == 2
assert count_queens(5) == 10
assert count_queens(6) == 4
assert count_queens(8) == 92
```

:::hint
A queen at `(row, col)` is on the diagonal `row - col` and the anti-diagonal `row + col`. Keep three
sets; for each column, try every row whose row, diagonal and anti-diagonal are all free, add them,
recurse on the next column, and remove them afterwards.
:::

:::solution
```python
def count_queens(n):
    used_rows, used_d1, used_d2 = set(), set(), set()
    def place(col):
        if col == n:
            return 1
        total = 0
        for row in range(n):
            if row in used_rows or row - col in used_d1 or row + col in used_d2:
                continue
            used_rows.add(row); used_d1.add(row - col); used_d2.add(row + col)
            total += place(col + 1)
            used_rows.discard(row); used_d1.discard(row - col); used_d2.discard(row + col)
        return total
    return place(0)
```
To *count* solutions the search cannot stop at the first one, so it explores the whole pruned tree
and adds up the leaves that reach column `n`. The sets make each check $O(1)$. The answers 1, 0, 0,
2, 10, 4, 40, 92 for $n = 1, \dots, 8$ are a well-known integer sequence; curiously, 6 has fewer
solutions than 5.
:::
:::

:::exercise [hard] Implement AC-3
Write `ac3(domains, neighbours, ok)`. `domains` maps variables to sets (modify them in place),
`neighbours` maps each variable to the list of variables it shares a constraint with, and
`ok(x, vx, y, vy)` says whether `X = vx, Y = vy` satisfies the constraint between `x` and `y`.
Return `False` if some domain becomes empty, otherwise `True`.

```python starter
from collections import deque

def ac3(domains, neighbours, ok):
    # your code here
    pass
```

```python tests
# a chain A < B < C < D on {1, 2, 3, 4} has a single solution, found by propagation alone
order = ["A", "B", "C", "D"]
nb = {"A": ["B"], "B": ["A", "C"], "C": ["B", "D"], "D": ["C"]}
def less(x, vx, y, vy):
    return vx < vy if order.index(x) < order.index(y) else vx > vy
d = {v: {1, 2, 3, 4} for v in order}
assert ac3(d, nb, less) is True
assert d == {"A": {1}, "B": {2}, "C": {3}, "D": {4}}, d
d = {v: {1, 2, 3} for v in order}
assert ac3(d, nb, less) is False, "four increasing values cannot fit in {1, 2, 3}"
# a triangle of differences with two colours is arc consistent but has no solution
tri = {"P": ["Q", "R"], "Q": ["P", "R"], "R": ["P", "Q"]}
d = {v: {"r", "g"} for v in tri}
assert ac3(d, tri, lambda x, a, y, b: a != b) is True
assert all(len(s) == 2 for s in d.values())
d = {"P": {"r"}, "Q": {"r", "g"}, "R": {"r", "g"}}
assert ac3(d, tri, lambda x, a, y, b: a != b) is False
```

:::hint
Use your `revise` idea with `ok(x, vx, y, vy)`. Start the queue with every arc `(x, y)` for `y` in
`neighbours[x]`. When `revise(x, y)` deletes something, push `(z, x)` for every neighbour `z` of
`x` other than `y`.
:::

:::solution
```python
from collections import deque

def ac3(domains, neighbours, ok):
    def revise(x, y):
        removed = False
        for vx in set(domains[x]):
            if not any(ok(x, vx, y, vy) for vy in domains[y]):
                domains[x].discard(vx)
                removed = True
        return removed

    queue = deque((x, y) for x in domains for y in neighbours[x])
    while queue:
        x, y = queue.popleft()
        if revise(x, y):
            if not domains[x]:
                return False
            for z in neighbours[x]:
                if z != y:
                    queue.append((z, x))
    return True
```
On the chain, revising $(A, B)$ removes 4 from $A$, $(B, C)$ removes 4 from $B$ and so on; the
deletions ripple back and forth until each variable is pinned to one value. With only three values
for four strictly increasing variables, the ripples eventually empty a domain, proving there is no
solution without any search. The triangle shows the limit of arc consistency: each value has a
support in each *single* neighbour, so nothing is deleted, yet no assignment satisfies all three
constraints at once. The last test fixes $P = r$, which forces $Q = g$ and $R = g$, and then the
arc $(Q, R)$ empties a domain.
:::
:::

:::exercise [hard] A general CSP solver
Write `solve(variables, domains, neighbours, ok)` using backtracking with **MRV** and **forward
checking**. `domains[v]` is a list of values; `ok(x, vx, y, vy)` checks the constraint between
neighbours `x` and `y`. Return a complete consistent assignment as a dictionary, or `None`.

```python starter
def solve(variables, domains, neighbours, ok):
    # your code here
    pass
```

```python tests
NB = {"WA": ["NT", "SA"], "NT": ["WA", "SA", "Q"], "SA": ["WA", "NT", "Q", "NSW", "V"],
      "Q": ["NT", "SA", "NSW"], "NSW": ["Q", "SA", "V"], "V": ["SA", "NSW"], "T": []}
diff = lambda x, a, y, b: a != b
sol = solve(list(NB), {v: ["r", "g", "b"] for v in NB}, NB, diff)
assert sol is not None and set(sol) == set(NB)
assert all(sol[x] != sol[y] for x in NB for y in NB[x]), sol
k4 = {i: [j for j in range(4) if j != i] for i in range(4)}
assert solve(list(k4), {i: [0, 1, 2] for i in k4}, k4, diff) is None, "K4 needs 4 colours"
assert solve(list(k4), {i: [0, 1, 2, 3] for i in k4}, k4, diff) is not None
# 8 queens as a CSP: variable = column, value = row
cols = list(range(8))
qn = {c: [d for d in cols if d != c] for c in cols}
qok = lambda c1, r1, c2, r2: r1 != r2 and abs(r1 - r2) != abs(c1 - c2)
s = solve(cols, {c: list(range(8)) for c in cols}, qn, qok)
assert s is not None and all(qok(a, s[a], b, s[b]) for a in cols for b in cols if a != b)
```

:::hint
Keep `current = {v: list(domains[v])}`. Choose the unassigned variable with the shortest current
domain. For each value, build the pruned domains of its unassigned neighbours (keep only values
`w` with `ok(var, value, n, w)`); if none is empty, recurse with those domains. Copying the
dictionary of domains for each recursive call is the simplest way to undo correctly.
:::

:::solution
```python
def solve(variables, domains, neighbours, ok):
    def backtrack(assignment, current):
        if len(assignment) == len(variables):
            return dict(assignment)
        var = min((v for v in variables if v not in assignment), key=lambda v: len(current[v]))
        for value in current[var]:
            pruned = dict(current)
            wiped_out = False
            for n in neighbours[var]:
                if n in assignment:
                    continue
                pruned[n] = [w for w in current[n] if ok(var, value, n, w)]
                if not pruned[n]:
                    wiped_out = True
                    break
            if wiped_out:
                continue
            assignment[var] = value
            pruned[var] = [value]
            result = backtrack(assignment, pruned)
            if result is not None:
                return result
            del assignment[var]
        return None

    return backtrack({}, {v: list(domains[v]) for v in variables})
```
Copying the dictionary (`dict(current)`) and building new lists for the pruned neighbours means the
caller's domains are never modified, so undoing is automatic. Forward checking guarantees that every
value left in an unassigned neighbour's domain is consistent with all assigned variables, so the
solver never needs to re-check old assignments. On $K_4$ with three colours, MRV and forward
checking discover quickly that the fourth vertex has no colour left, and the search exhausts the
small tree and returns `None`.
:::
:::

:::summary
- A **CSP** has variables, domains and constraints; a solution is a complete, consistent assignment. Map colouring, n-queens, Sudoku, scheduling and register allocation are all CSPs.
- **Backtracking search** assigns one variable per level (assignments commute) and backs up as soon as a constraint fails.
- Choose the **most constrained variable** (MRV, ties broken by degree) and the **least constraining value**; **forward checking** prunes the neighbours' domains after each assignment.
- **Arc consistency** (AC-3, $O(cd^3)$) propagates deletions through the constraint graph; it can solve easy problems alone and, interleaved with search (MAC), solves hard Sudoku in a fraction of a second, but it cannot by itself prove that a solution exists.
- **Min-conflicts** local search repairs complete assignments and solves million-queen problems in a few dozen steps, but cannot prove impossibility.
- Structure matters: independent components split the work, and **tree-structured** CSPs are solvable in $O(nd^2)$ without backtracking.
:::
