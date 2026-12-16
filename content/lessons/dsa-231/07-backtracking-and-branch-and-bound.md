---
title: "Backtracking and branch and bound"
minutes: 120
objectives:
  - "Model a search problem as a tree of partial solutions and explore it recursively with backtracking"
  - "Prune a search early with constraint checks, and speed it up with the most-constrained-variable heuristic"
  - "Solve optimisation problems with branch and bound, using an optimistic bound and the best solution so far"
  - "Choose between brute force, backtracking, branch and bound, dynamic programming and greedy for a new problem"
---

In 1848 a chess magazine asked how to place eight queens on a chessboard so that no two attack each
other: no two in the same row, column or diagonal. There are 4,426,165,368 ways to put eight queens on
64 squares, and even if you insist on one queen per row there are still $8^8 = 16{,}777{,}216$. Checking
each one would work, slowly. But think about how a person solves the puzzle: put a queen in the first
row, then one in the second row that is not attacked, and so on; when a row has no safe square, **go
back** and move the previous queen. Searching this way, a computer finds all 92 solutions after looking
at only 2,057 partial placements. Most problems in this module had clever structure (an exchange argument,
overlapping subproblems). Puzzles, schedules with awkward rules and many NP-hard problems have none, and
for them **systematic search with pruning** is the best tool there is. This lesson teaches the two forms of
it: backtracking, for finding solutions, and branch and bound, for finding the best one.

## Searching a tree of choices

Many problems ask you to make a **sequence of choices**: for each item, take it or not; for each
position, which element goes there; for each region of a map, which colour. All the possible sequences
form a tree, the **state-space tree**. The root is the empty partial solution, each node is a partial
solution, its children extend it by one more choice, and the leaves are complete candidates.

```text
                       []                       subsets of {a, b, c}: at depth i,
              +a /           \ -a               decide whether item i is in
              [a]             []
          +b /   \ -b     +b /   \ -b
         [a,b]   [a]     [b]     []
         /  \    /  \    /  \    /  \
     [a,b,c] ... ...    ...       []           8 leaves = 2^3 subsets
```

**Backtracking** walks this tree depth first, using recursion: make a choice, recurse to extend the
partial solution, then **undo** the choice and try the next one. The pattern is always the same three
moves: **choose, explore, unchoose**.

```python run
def subsets(items):
    result, chosen = [], []

    def explore(i):
        if i == len(items):                  # a leaf: one complete candidate
            result.append(chosen[:])         # copy, because `chosen` keeps changing
            return
        chosen.append(items[i])              # choose: take item i
        explore(i + 1)                       # explore
        chosen.pop()                         # unchoose
        explore(i + 1)                       # the other branch: leave item i out

    explore(0)
    return result

def permutations(items):
    result, perm, used = [], [], [False] * len(items)

    def explore():
        if len(perm) == len(items):
            result.append(perm[:])
            return
        for i, x in enumerate(items):
            if not used[i]:
                used[i] = True; perm.append(x)        # choose
                explore()                             # explore
                perm.pop(); used[i] = False           # unchoose
    explore()
    return result

print(subsets(["a", "b", "c"]))
print(permutations([1, 2, 3]))
```

Undoing each choice means the whole search shares **one** list (`chosen` or `perm`) instead of copying
it at every step, so each step costs $O(1)$ beyond the work at the leaves. On its own, though, this is
just exhaustive search: it visits all $2^n$ subsets or all $n!$ permutations. Backtracking becomes
powerful when you stop exploring a branch **as soon as you can tell it is hopeless**.

## Pruning: the n-queens problem

Place $n$ queens on an $n \times n$ board so that none attack each other. Since each row holds exactly
one queen, decide row by row which **column** the row's queen goes in. A partial solution is a list of
columns for the first $r$ rows.

The key idea is to check the constraints on a **partial** solution: if the queen just placed is
attacked by an earlier one, no way of filling in the remaining rows can fix that, so the entire
subtree below can be skipped. This is called **pruning**. Two queens at $(r_1, c_1)$ and $(r_2, c_2)$
share a diagonal exactly when $r_1 - c_1 = r_2 - c_2$ (a "\\" diagonal) or $r_1 + c_1 = r_2 + c_2$ (a "/"
diagonal), so three sets of used columns and diagonals make each check $O(1)$.

```python run
def queens(n):
    cols, diag1, diag2 = set(), set(), set()
    placement, solutions = [], []
    nodes = 0

    def place(r):
        nonlocal nodes
        nodes += 1
        if r == n:
            solutions.append(placement[:])
            return
        for c in range(n):
            if c in cols or r - c in diag1 or r + c in diag2:
                continue                                   # prune: attacked square
            cols.add(c); diag1.add(r - c); diag2.add(r + c); placement.append(c)
            place(r + 1)
            placement.pop(); cols.remove(c); diag1.remove(r - c); diag2.remove(r + c)

    place(0)
    return solutions, nodes

for n in [4, 6, 8, 10]:
    sols, nodes = queens(n)
    print(f"n = {n:2}: {len(sols):4} solutions, {nodes:6,} nodes visited, vs {n**n:,} one-per-row placements")

board = queens(8)[0][0]
for c in board:
    print(" ".join("Q" if j == c else "." for j in range(8)))
```

:::example Four queens by hand
**Problem.** Find a placement of 4 non-attacking queens on a $4 \times 4$ board, by backtracking.

**Plan.** Go row by row (rows and columns numbered 0 to 3). In each row try the columns from left to
right; skip any attacked square; if a row has no safe square, return to the previous row and move its
queen to its next safe column.

**Solve.**

1. Row 0: column 0. (Partial solution `[0]`.)
2. Row 1: column 0 shares a column, column 1 shares a diagonal; column 2 is safe. `[0, 2]`.
3. Row 2: column 0 (column of row 0), column 1 (diagonal of row 1: $2 + 1 = 1 + 2$), column 2 (column),
   column 3 (diagonal of row 1: $2 - 3 = 1 - 2$). **Dead end.** Back to row 1.
4. Row 1: next safe column is 3. `[0, 3]`.
5. Row 2: column 1 is safe. `[0, 3, 1]`.
6. Row 3: columns 0, 1, 3 share a column with earlier queens and column 2 is on row 2's diagonal
   ($3 - 2 = 2 - 1$). **Dead end.** Back to row 2: no column after 1 is safe. Back to row 1: no column
   after 3. Back to row 0.
7. Row 0: column 1. `[1]`. Row 1: column 3 (columns 0, 1, 2 are attacked). `[1, 3]`. Row 2: column 0.
   `[1, 3, 0]`. Row 3: column 2. **`[1, 3, 0, 2]`**: a solution.

```text
. Q . .
. . . Q
Q . . .
. . Q .
```

**Check.** Columns 1, 3, 0, 2 are all different. Differences $r - c$ are $-1, -2, 2, 1$ and sums $r + c$
are $1, 4, 2, 5$: all distinct, so no two queens share a diagonal. The program above also found it, as
its first solution for $n = 4$, after visiting 17 nodes in total for both solutions.
:::

How much did pruning save? For $n = 8$, 2,057 nodes instead of 16,777,216 complete placements: a factor
of more than 8,000. The worst case of backtracking is still exponential, but pruning near the **root**
cuts off huge subtrees, which is why it is so effective in practice. A rule of thumb follows: **check
constraints as early as possible**, and make the checks cheap.

## Constraint satisfaction and choosing what to try next

The n-queens puzzle is an example of a **constraint satisfaction problem** (CSP): there is a set of
**variables** (the queens' columns), each with a **domain** of possible values (columns 0 to $n - 1$), and
a set of **constraints** that restrict which combinations are allowed (no attacks). Sudoku, timetabling,
map colouring, register allocation in compilers and many puzzles are CSPs, and they are all solved by
the same backtracking skeleton:

```text
solve(assignment):
    if every variable has a value: return success
    pick an unassigned variable v
    for each value x of v that is consistent with the assignment:
        assign v = x
        if solve(assignment): return success
        unassign v
    return failure
```

Two choices in this skeleton make an enormous difference to speed:

* **Which variable to pick.** The **most-constrained-variable** heuristic, also called
  **minimum remaining values** (MRV), picks the variable with the **fewest** values still allowed. If
  some variable has no allowed values, it is picked immediately and the branch fails at once instead of
  much later. If it has exactly one, that forced value is filled in at once. It is the "fail first"
  principle: find out quickly when you are on a hopeless branch.
* **How much to check.** Checking only the newly assigned variable against the others is the minimum.
  **Forward checking** also removes the new value from the domains of its unassigned neighbours, so a
  neighbour whose domain becomes empty is detected straight away. Stronger **constraint propagation**
  repeats such deductions until nothing changes, which is exactly what a person does with "this cell can
  only be a 7" in sudoku.

Here is **graph colouring**: give each vertex one of $k$ colours so that neighbours differ (on a map,
regions are vertices and shared borders are edges). The program colours a map of Australia's mainland
states and Tasmania, then a random 50-vertex graph with 4 colours, with and without MRV:

```python run
import random

def colour(graph, k, mrv=False):
    colours, nodes = {}, 0

    def options(v):
        used = {colours[u] for u in graph[v] if u in colours}
        return [c for c in range(k) if c not in used]

    def solve():
        nonlocal nodes
        nodes += 1
        uncoloured = [v for v in graph if v not in colours]
        if not uncoloured:
            return True
        if mrv:
            v = min(uncoloured, key=lambda u: len(options(u)))   # fewest choices left
        else:
            v = uncoloured[0]                                    # first in a fixed order
        for c in options(v):
            colours[v] = c
            if solve():
                return True
            del colours[v]
        return False

    found = solve()
    return (dict(colours) if found else None), nodes

borders = [("WA", "NT"), ("WA", "SA"), ("NT", "SA"), ("NT", "Q"), ("SA", "Q"),
           ("SA", "NSW"), ("SA", "V"), ("Q", "NSW"), ("NSW", "V")]
australia = {r: [] for r in ["WA", "NT", "SA", "Q", "NSW", "V", "T"]}
for a, b in borders:
    australia[a].append(b); australia[b].append(a)
print("3 colours:", colour(australia, 3)[0])
print("2 colours:", colour(australia, 2)[0])

random.seed(3)
n = 50
g = {i: [] for i in range(n)}
for i in range(n):
    for j in range(i + 1, n):
        if random.random() < 0.1:
            g[i].append(j); g[j].append(i)
print("random graph, fixed order: nodes =", colour(g, 4)[1])
print("random graph, MRV:         nodes =", colour(g, 4, mrv=True)[1])
```

With a fixed order the search wanders into a doomed region and spends tens of thousands of steps
discovering it; MRV colours the same graph almost without backtracking. On other random graphs the
difference is millions of nodes against about fifty. The variable order does not change the answer, only
how quickly it is found, but "how quickly" can be the difference between a second and a year. You will
use MRV and propagation on sudoku in this module's project.

:::aside Going deeper: the giants built on backtracking
**SAT solvers** decide whether a Boolean formula can be made true. They grew from the
**Davis–Putnam–Logemann–Loveland** (DPLL) backtracking procedure of 1962, which adds "unit propagation"
(a clause with one unassigned variable forces it); modern **conflict-driven clause learning** solvers also
learn a new constraint from every dead end so that they never repeat it. They routinely solve industrial
problems with millions of variables, in chip verification and software analysis. Donald Knuth's
**Algorithm X with Dancing Links** is a backtracking algorithm for "exact cover" problems (sudoku and
pentomino tilings among them) whose undo step is a beautiful pointer trick; it is described in Knuth's
paper *Dancing Links* (2000) and in *The Art of Computer Programming*, Volume 4B.
:::

## Branch and bound: searching for the best

Backtracking finds solutions that satisfy constraints. Many problems instead ask for the **best**
solution: the most valuable knapsack, the shortest tour. You could enumerate every feasible leaf and
keep the best, but **branch and bound** does much better with two extra ingredients:

* the **incumbent**: the best complete solution found so far, and its value;
* a **bound** for every node: an **optimistic** estimate, guaranteed to be at least as good as anything
  in that node's subtree (an upper bound for maximisation, a lower bound for minimisation).

At each node, if the bound is no better than the incumbent, nothing below can beat what you already
have, so the subtree is **pruned**. The bound must never be pessimistic, or you might prune the optimum.
Good bounds usually come from a **relaxation**: an easier version of the problem with some constraint
dropped, whose optimum can only be better.

For the 0/1 knapsack the perfect relaxation is the one from lesson 4: allow **fractions** of items. The
fractional knapsack is solved greedily by value per kilogram, and its value is at least the 0/1 value,
so it is a valid upper bound. Sort the items by density, and branch on "take item $i$" before "leave
item $i$" so that good solutions, and hence a strong incumbent, are found early.

:::example Branch and bound on a small knapsack
**Problem.** Capacity 10 kg. Items A (4 kg, £40), B (7 kg, £42), C (5 kg, £25), D (3 kg, £12), already
sorted by value per kilogram (10, 6, 5, 4). Find the most valuable load.

**Plan.** Depth-first search, "take" branch first. At each node compute the fractional bound: add the
remaining items greedily, and a fraction of the first one that does not fit. Prune when the bound is at
most the incumbent.

**Solve.** Each line is one node visited; $w$ and $v$ are the weight and value so far.

```text
root          w=0 v=0    bound = 40 + 42*(6/7) = 76      explore
 +A           w=4 v=40   bound = 76                       incumbent 40; explore
   +A+B       weight 11 > 10                              infeasible, not visited
   +A-B       w=4 v=40   bound = 40 + 25 + 12*(1/3) = 69  explore
     +A-B+C   w=9 v=65   bound = 65 + 12*(1/3) = 69       incumbent 65; explore
       +C+D   weight 12 > 10                              infeasible
       +C-D   w=9 v=65   a complete solution, value 65    (equal, no change)
     +A-B-C   w=4 v=40   bound = 40 + 12 = 52 <= 65       PRUNE
 -A           w=0 v=0    bound = 42 + 25*(3/5) = 57 <= 65 PRUNE
```

1. The root's bound, 76, says no load can be worth more than £76.
2. Going down the "take" branches finds A + C worth £65 quickly.
3. Leaving out C (with A in) can give at most £52, and leaving out A can give at most £57: both are
   below £65, so these subtrees, which hold 10 of the 16 possible subsets, are never explored (and
   the 4 subsets containing both A and B are ruled out at once because they are too heavy).

The optimum is **A and C, £65**, found after visiting 7 nodes of a tree with 31.

**Check.** The feasible pairs are A+C (9 kg, £65), A+D (7 kg, £52), B+D (10 kg, £54), C+D (8 kg, £37);
no three items fit (the lightest three weigh 12 kg); single items are worth at most £42. So £65 is the
maximum, as the bound argument promised.
:::

```python run
import random

def knapsack_bb(items, W):
    """items: list of (weight, value) with positive weights. Returns (best value, nodes visited)."""
    items = sorted(items, key=lambda it: it[1] / it[0], reverse=True)
    n = len(items)
    best, nodes = 0, 0

    def bound(i, w, v):                      # fractional relaxation of items i..n-1
        for wt, val in items[i:]:
            if w + wt <= W:
                w, v = w + wt, v + val
            else:
                return v + val * (W - w) / wt
        return v

    def explore(i, w, v):
        nonlocal best, nodes
        nodes += 1
        best = max(best, v)                  # every node is itself a feasible load
        if i == n or bound(i, w, v) <= best:
            return                           # leaf, or pruned
        wt, val = items[i]
        if w + wt <= W:
            explore(i + 1, w + wt, v + val)  # take item i
        explore(i + 1, w, v)                 # leave item i

    explore(0, 0, 0)
    return best, nodes

print(knapsack_bb([(4, 40), (7, 42), (5, 25), (3, 12)], 10))
random.seed(1)
items = [(random.uniform(10, 100), random.randint(10, 100)) for _ in range(40)]
W = sum(w for w, _ in items) / 2
best, nodes = knapsack_bb(items, W)
print(f"40 items with real-valued weights: best {best}, {nodes:,} nodes of a tree with {2**41 - 1:,}")
```

Notice that the weights in the second instance are **real numbers**. The $O(nW)$ dynamic program of the
last lesson needs whole-number weights and cannot even be set up, but branch and bound does not care.

Two more points about branch and bound:

* **The order of exploration matters.** Depth first uses little memory and finds complete solutions
  quickly. **Best first** keeps the open nodes in a priority queue (dsa-230) ordered by bound and always
  expands the most promising one; it usually visits fewer nodes but can need a lot of memory.
* **A good incumbent from the start helps.** Running a greedy algorithm first gives a strong incumbent
  before the search begins, so pruning starts at once. Branch and bound with linear-programming
  relaxations is the engine inside commercial **integer programming** solvers, which schedule airlines
  and plan supply chains.

## Choosing a technique

You have now met every major design technique of this module. When facing a new problem, it helps to ask
the questions in this order:

| Question | If yes, try | Typical cost |
|---|---|---|
| Does a simple local rule provably work (exchange argument, greedy stays ahead)? | **Greedy** | $O(n \log n)$ |
| Does it split into **independent** smaller instances? | **Divide and conquer** | e.g. $O(n \log n)$ |
| Do optimal solutions combine **overlapping** subproblems, and are there few of them? | **Dynamic programming** | subproblems $\times$ work each |
| Is it a search for **any** solution under constraints, with no such structure? | **Backtracking** with pruning and good ordering | exponential worst case, often fast |
| Is it a search for the **best** solution, with a good optimistic bound? | **Branch and bound** | exponential worst case, often fast |

Backtracking and dynamic programming are close relatives. If a backtracking search keeps reaching the
**same** partial state by different routes, memoise it, and the search turns into a dynamic program (the
coin-change recursion of lesson 5 is exactly that). If the states are all different, memoising saves
nothing and pruning is what counts.

:::warning Common mistakes
1. **Forgetting to undo a choice.** If you add to a set or list before recursing, remove it afterwards,
   on **every** path, including the one where the recursive call returned early. A missed undo makes
   later branches see constraints that are no longer there, and solutions silently disappear.
2. **Storing the shared list instead of a copy.** `result.append(chosen)` stores a reference to a list
   that is about to change; at the end every entry is the same (usually empty) list. Append
   `chosen[:]` or `list(chosen)`.
3. **Checking constraints only at the leaves.** That is plain brute force. Check each new choice as
   soon as it is made, so dead branches are cut near the root.
4. **A bound that is not optimistic.** In branch and bound, a bound that can be **worse** than the true
   best value in the subtree may prune the optimum. For maximisation it must be an **upper** bound. Prove
   it, usually by relaxation.
5. **Pruning with `<` when ties matter, or `<=` when they do not.** With `bound <= best` you skip subtrees
   that can only **equal** the incumbent, which is right when you want one optimal solution. If you need
   all optimal solutions, prune only with `bound < best`.
6. **Expecting polynomial time.** Pruning helps enormously in practice, but the worst case of backtracking
   and branch and bound is still exponential. Test on growing inputs and watch the node count.
:::

:::quiz Quick check
- q: "What are the three moves of the backtracking pattern, in order?"
  options:
    - "Choose, explore, unchoose"
    - "Divide, conquer, combine"
    - "Sort, scan, select"
    - "Guess, memoise, look up"
  answer: A
  solution: |
    1. Backtracking makes a choice, recurses to explore its consequences, then undoes the choice so the next option starts from the same state: **A**.
    2. B is divide and conquer, C describes many greedy algorithms, and D describes memoised dynamic programming.
- q: "In the n-queens search, queens at (row 2, column 5) and (row 4, column 3) are on the same diagonal because:"
  options:
    - "$2 + 5 = 4 + 3$"
    - "$2 - 5 = 4 - 3$"
    - "$5 - 3 = 4 - 2$ makes them the same column"
    - "They are not on the same diagonal"
  answer: A
  solution: |
    1. Squares on the same "/" diagonal have equal $r + c$: $2 + 5 = 7 = 4 + 3$. So they attack each other: **A**.
    2. B is false: $2 - 5 = -3$ and $4 - 3 = 1$, so they are not on the same "\\" diagonal. C confuses diagonals with columns. D is wrong by step 1.
- q: "Which of these are valid upper bounds for a node of a 0/1 knapsack branch and bound (maximisation)? Select all that apply."
  type: multi
  options:
    - "Value so far plus the fractional-knapsack value of the remaining items in the remaining capacity"
    - "Value so far plus the total value of all remaining items"
    - "Value so far plus the value of the single most valuable remaining item"
    - "The value of the best complete solution found so far"
  answer: [A, B]
  solution: |
    1. A is valid: allowing fractions can only increase the achievable value (relaxation), so it never underestimates.
    2. B is valid but weak: no completion can add more than all the remaining value.
    3. C can underestimate: two remaining items might both fit, giving more than the single best one. Pruning with it could lose the optimum.
    4. D is the incumbent, a lower bound on the optimum, not a bound for the node's subtree.
    5. So **A and B**.
- q: "What does the minimum-remaining-values (MRV) heuristic do?"
  options:
    - "Picks next the unassigned variable with the fewest allowed values"
    - "Picks next the value that rules out the fewest options for neighbours"
    - "Assigns variables in alphabetical order"
    - "Removes all constraints with few variables"
  answer: A
  solution: |
    1. MRV is a variable-ordering rule: fail first by choosing the most constrained variable: **A**.
    2. B describes a different heuristic, about value ordering (often called least-constraining value). C is a fixed order, the opposite of a heuristic. D would change the problem.
- q: "A backtracking search keeps reaching the same partial states along different paths. What should you consider?"
  options:
    - "Memoising those states, turning the search into dynamic programming"
    - "Removing the pruning checks"
    - "Switching to a greedy algorithm, which is always correct for such problems"
    - "Nothing: repeated states cannot be detected"
  answer: A
  solution: |
    1. Repeated states are overlapping subproblems; storing their results avoids re-exploring them: **A**.
    2. B would only make the search slower. C is wrong because greedy is correct only when it can be proved so. D is false: a dictionary keyed by the state detects repeats.
:::

## Exercises

:::exercise [easy] Subsets with a given sum
Write `subsets_with_sum(nums, target)` where `nums` is a list of **positive** integers. Return a list of
all subsets (as lists of **indices**, increasing) whose values add up to `target`. Prune any branch whose
sum already exceeds `target`. The order of the subsets in the result does not matter.

```python starter
def subsets_with_sum(nums, target):
    # your code here
    pass
```

```python tests
def norm(r):
    return sorted(tuple(s) for s in r)
assert norm(subsets_with_sum([1, 2, 3], 3)) == [(0, 1), (2,)]
assert norm(subsets_with_sum([2, 4, 6], 5)) == []
assert norm(subsets_with_sum([5], 5)) == [(0,)]
assert norm(subsets_with_sum([1, 1, 1], 2)) == [(0, 1), (0, 2), (1, 2)], "equal values at different indices are different subsets"
assert norm(subsets_with_sum([3, 34, 4, 12, 5, 2], 9)) == [(0, 2, 5), (2, 4)]
import random
from itertools import combinations
random.seed(13)
for _ in range(60):
    ns = [random.randint(1, 9) for _ in range(random.randint(1, 9))]
    t = random.randint(1, 20)
    truth = sorted(c for k in range(1, len(ns) + 1) for c in combinations(range(len(ns)), k)
                   if sum(ns[i] for i in c) == t)
    assert norm(subsets_with_sum(ns, t)) == truth, f"wrong for {ns}, {t}"
```

:::solution
```python
def subsets_with_sum(nums, target):
    result, chosen = [], []

    def explore(i, total):
        if total == target:
            result.append(chosen[:])       # all numbers are positive: adding more overshoots
            return
        if i == len(nums) or total > target:
            return                         # dead end, or pruned
        chosen.append(i)                   # take nums[i]
        explore(i + 1, total + nums[i])
        chosen.pop()                       # leave nums[i]
        explore(i + 1, total)

    explore(0, 0)
    return result
```
This is the subset tree with a sum carried along. Because every number is positive, a partial sum above
the target can never come back down, so the whole subtree is pruned; and once the sum equals the target
no extension can stay equal, so we record it and stop. Copying `chosen[:]` matters: storing `chosen`
itself would leave every entry as the same, finally empty, list.
:::
:::

:::exercise [easy] Permutations by hand
Write `perms(items)` that returns all permutations of the list `items` as a list of lists, in the same
order as `itertools.permutations` would give them (choose positions from left to right, trying the
remaining items in their original order). Do not use `itertools`.

```python starter
def perms(items):
    # your code here
    pass
```

```python tests
import itertools
assert perms([]) == [[]], "one permutation of nothing: the empty one"
assert perms([1]) == [[1]]
assert perms([1, 2, 3]) == [[1, 2, 3], [1, 3, 2], [2, 1, 3], [2, 3, 1], [3, 1, 2], [3, 2, 1]]
for items in (list("abcd"), [3, 1, 2, 5, 4], [1, 1, 2]):
    assert perms(items) == [list(p) for p in itertools.permutations(items)], f"wrong for {items}"
assert len(perms(list(range(7)))) == 5040
```

:::hint
Keep a list `used` of booleans, one per position of `items`. At each level loop over the positions in
order and try every one that is not yet used.
:::

:::solution
```python
def perms(items):
    result, perm, used = [], [], [False] * len(items)

    def explore():
        if len(perm) == len(items):
            result.append(perm[:])
            return
        for i in range(len(items)):
            if not used[i]:
                used[i] = True
                perm.append(items[i])
                explore()
                perm.pop()
                used[i] = False

    explore()
    return result
```
The tree has $n$ choices at the first level, $n - 1$ at the second and so on, so $n!$ leaves. Trying
positions in their original order at every level reproduces `itertools.permutations` exactly, including
for repeated values (which are treated as different positions). The `used` flags are the "constraint":
each position appears once.
:::
:::

:::exercise [medium] Count the queens
Write `count_queens(n)` that returns the number of ways to place `n` non-attacking queens on an
`n x n` board. It must handle `n = 9` quickly (in well under a second in Python).

```python starter
def count_queens(n):
    # your code here
    pass
```

```python tests
expected = {1: 1, 2: 0, 3: 0, 4: 2, 5: 10, 6: 4, 7: 40, 8: 92, 9: 352}
for n, count in expected.items():
    assert count_queens(n) == count, f"n = {n} should give {count}"
```

:::hint
Place one queen per row. Keep three sets: used columns, used values of $r - c$ and used values of
$r + c$. You only need a count, not the placements.
:::

:::solution
```python
def count_queens(n):
    cols, d1, d2 = set(), set(), set()

    def place(r):
        if r == n:
            return 1
        total = 0
        for c in range(n):
            if c in cols or r - c in d1 or r + c in d2:
                continue
            cols.add(c); d1.add(r - c); d2.add(r + c)
            total += place(r + 1)
            cols.remove(c); d1.remove(r - c); d2.remove(r + c)
        return total

    return place(0)
```
Each call returns the number of completions of the current partial placement, so the counts add up
the tree. The three sets make the attack check $O(1)$: same column, same "\\" diagonal ($r - c$ equal) or
same "/" diagonal ($r + c$ equal). Note that 6 queens have fewer solutions than 5: the counts are famously
irregular, and no formula for them is known.
:::
:::

:::exercise [medium] Colour the graph
Write `k_colour(graph, k)` where `graph` is a dictionary mapping each vertex to a list of its neighbours
(undirected: if `u` lists `v`, `v` lists `u`). Return a dictionary giving every vertex a colour in
`range(k)` with neighbours coloured differently, or `None` if that is impossible.

```python starter
def k_colour(graph, k):
    # your code here
    pass
```

```python tests
def valid(graph, k, col):
    return (set(col) == set(graph) and all(0 <= col[v] < k for v in graph)
            and all(col[u] != col[v] for u in graph for v in graph[u]))
def make(edges, vertices):
    g = {v: [] for v in vertices}
    for a, b in edges:
        g[a].append(b); g[b].append(a)
    return g
tri = make([(0, 1), (1, 2), (0, 2)], range(3))
assert k_colour(tri, 2) is None, "a triangle needs 3 colours"
assert valid(tri, 3, k_colour(tri, 3))
k4 = make([(a, b) for a in range(4) for b in range(a + 1, 4)], range(4))
assert k_colour(k4, 3) is None
cycle5 = make([(i, (i + 1) % 5) for i in range(5)], range(5))
assert k_colour(cycle5, 2) is None, "an odd cycle is not 2-colourable"
assert valid(cycle5, 3, k_colour(cycle5, 3))
petersen = make([(i, (i + 1) % 5) for i in range(5)] + [(i, i + 5) for i in range(5)]
                + [(5 + i, 5 + (i + 2) % 5) for i in range(5)], range(10))
assert valid(petersen, 3, k_colour(petersen, 3))
assert valid({"x": []}, 1, k_colour({"x": []}, 1))
import random
from itertools import product
random.seed(14)
for _ in range(60):
    n = random.randint(1, 7)
    g = make([(a, b) for a in range(n) for b in range(a + 1, n) if random.random() < 0.5], range(n))
    k = random.randint(1, 4)
    possible = any(all(c[u] != c[v] for u in g for v in g[u]) for c in product(range(k), repeat=n))
    got = k_colour(g, k)
    assert (got is not None) == possible, f"wrong for {g} with k = {k}"
    if got is not None:
        assert valid(g, k, got)
```

:::hint
Use the `colour` function from the lesson as a model, with MRV. A vertex's allowed colours are those not
used by its already coloured neighbours.
:::

:::solution
```python
def k_colour(graph, k):
    colours = {}

    def options(v):
        used = {colours[u] for u in graph[v] if u in colours}
        return [c for c in range(k) if c not in used]

    def solve():
        uncoloured = [v for v in graph if v not in colours]
        if not uncoloured:
            return True
        v = min(uncoloured, key=lambda u: len(options(u)))   # most constrained first
        for c in options(v):
            colours[v] = c
            if solve():
                return True
            del colours[v]
        return False

    return dict(colours) if solve() else None
```
Each level colours one vertex with a colour its coloured neighbours do not use, so every complete
assignment reached is valid; and every valid colouring is reachable, so returning `None` after the whole
tree fails is correct. MRV picks a vertex with no options as soon as one exists, failing fast. Deciding
3-colourability is NP-complete, so no algorithm is known to be fast on every graph; backtracking with
good ordering is what practical colouring programs do.
:::
:::

:::exercise [medium] Split into k equal groups
Write `can_split(nums, k)` that returns `True` if the list of positive integers `nums` can be divided
into `k` groups (every number in exactly one group) whose sums are all equal, else `False`. It must
handle 16 numbers quickly.

```python starter
def can_split(nums, k):
    # your code here
    pass
```

```python tests
assert can_split([4, 3, 2, 3, 5, 2, 1], 4) is True, "(5), (1, 4), (2, 3), (2, 3)"
assert can_split([1, 2, 3, 4], 3) is False
assert can_split([1, 1, 1, 1], 2) is True
assert can_split([2, 2, 2, 2, 3, 3], 2) is True
assert can_split([3, 3, 3, 3], 3) is False, "the total 12 splits into 4s, but no group can make 4"
assert can_split([10, 10, 10, 7, 7, 7, 7, 7, 7, 6, 6, 6], 3) is True
assert can_split([5], 1) is True
import random
from itertools import product
random.seed(15)
for _ in range(60):
    ns = [random.randint(1, 6) for _ in range(random.randint(1, 7))]
    k = random.randint(1, 3)
    truth = any(len({sum(n for n, g in zip(ns, a) if g == j) for j in range(k)}) == 1
                for a in product(range(k), repeat=len(ns)))
    assert can_split(ns, k) is truth, f"wrong for {ns}, k = {k}"
big = [random.randint(1, 50) for _ in range(15)]
big.append(-sum(big) % 4 or 4)
can_split(big, 4)
```

:::hint
Each group must sum to `total // k`; if `total % k != 0` or some number is larger than that, answer
`False` at once. Sort the numbers in **decreasing** order (big numbers are the most constrained) and
put them one by one into a group whose current sum leaves room. A strong extra prune: if putting a number
into an **empty** group failed, putting it into another empty group will fail too, so stop trying.
:::

:::solution
```python
def can_split(nums, k):
    total = sum(nums)
    if total % k:
        return False
    target = total // k
    nums = sorted(nums, reverse=True)
    if nums[0] > target:
        return False
    sums = [0] * k

    def place(i):
        if i == len(nums):
            return True                     # every group then sums to target exactly
        for g in range(k):
            if sums[g] + nums[i] <= target:
                sums[g] += nums[i]
                if place(i + 1):
                    return True
                sums[g] -= nums[i]
            if sums[g] == 0:
                break                       # all empty groups are alike: one try is enough
        return False

    return place(0)
```
The variables are the numbers and their values are the groups. Two prunes do the work: a group may never
exceed the target, and **symmetry breaking**: empty groups are interchangeable, so if a number failed in
one empty group there is no point trying another. Sorting in decreasing order is MRV in disguise: large
numbers have the fewest groups they fit in, so contradictions show up near the root. When all numbers
are placed with no group above `target` and the total equal to `k * target`, every group is exactly at
the target.
:::
:::

:::exercise [hard] Knapsack by branch and bound
Write `bb_knapsack(items, W)` where `items` is a list of `(weight, value)` pairs with **positive real**
weights and non-negative values, and `W` is a real capacity. Return the largest total value of a subset
whose total weight is at most `W`. Use branch and bound with the fractional bound: it must handle 40
items in well under a second, where trying all $2^{40}$ subsets is impossible and the integer dynamic
program does not apply.

```python starter
def bb_knapsack(items, W):
    # your code here
    pass
```

```python tests
from itertools import combinations
import random
def brute(items, W):
    return max(sum(v for _, v in c) for k in range(len(items) + 1)
               for c in combinations(items, k) if sum(w for w, _ in c) <= W + 1e-9)
assert bb_knapsack([], 5) == 0
assert bb_knapsack([(4, 40), (7, 42), (5, 25), (3, 12)], 10) == 65
assert bb_knapsack([(10, 60), (20, 100), (30, 120)], 50) == 220
assert bb_knapsack([(2.5, 3), (2.5, 3), (5.1, 7)], 5) == 6
random.seed(16)
for _ in range(80):
    its = [(random.uniform(0.5, 10), random.randint(0, 20)) for _ in range(random.randint(0, 10))]
    W = random.uniform(0, 25)
    assert abs(bb_knapsack(its, W) - brute(its, W)) < 1e-9, f"wrong for {its}, {W}"
def meet_in_middle(items, W):
    h = len(items) // 2
    def sums(part):
        out = [(0.0, 0)]
        for w, v in part:
            out += [(a + w, b + v) for a, b in out]
        return out
    left, right = sums(items[:h]), sorted(sums(items[h:]))
    pref, ws, best = [], [], 0
    for w, v in right:
        ws.append(w); best = max(best, v); pref.append(best)
    import bisect
    ans = 0
    for w, v in left:
        if w <= W:
            j = bisect.bisect_right(ws, W - w) - 1
            ans = max(ans, v + (pref[j] if j >= 0 else 0))
    return ans
big = [(random.uniform(10, 100), random.randint(10, 100)) for _ in range(30)]
assert bb_knapsack(big, 600) == meet_in_middle(big, 600)
huge = [(random.uniform(10, 100), random.randint(10, 100)) for _ in range(40)]
bb_knapsack(huge, sum(w for w, _ in huge) / 2)
```

:::hint
Sort by value per unit of weight, decreasing. The bound for a node "items $0..i-1$ decided, weight $w$,
value $v$" adds the remaining items greedily and then a fraction of the first one that does not fit.
Update the incumbent at every node (each partial load is a feasible load), and prune when the bound is
at most the incumbent. Explore "take" before "leave".
:::

:::solution
```python
def bb_knapsack(items, W):
    items = sorted(items, key=lambda it: it[1] / it[0], reverse=True)
    n = len(items)
    best = 0

    def bound(i, w, v):
        for wt, val in items[i:]:
            if w + wt <= W:
                w, v = w + wt, v + val
            else:
                return v + val * (W - w) / wt
        return v

    def explore(i, w, v):
        nonlocal best
        best = max(best, v)
        if i == n or bound(i, w, v) <= best:
            return
        wt, val = items[i]
        if w + wt <= W:
            explore(i + 1, w + wt, v + val)
        explore(i + 1, w, v)

    explore(0, 0, 0)
    return best
```
**Why the bound is valid.** Allowing fractions of the remaining items can only increase the best
achievable value, and the greedy-by-density rule solves the fractional problem exactly (lesson 4). So no
completion of the node beats `bound(i, w, v)`, and pruning when it is at most `best` never loses a
strictly better solution. **Why it is fast.** Taking the densest items first finds a near-optimal
incumbent at once, and the fractional bound is tight, so most "leave" branches near the root are cut.
The worst case is still exponential; adversarial instances exist where few branches can be pruned.
:::
:::

:::exercise [hard] The shortest round trip
A salesperson must visit every city once and return to the start. `dist` is an `n x n` list of lists of
non-negative distances (`dist[i][j]` is the distance from `i` to `j`, not necessarily equal to
`dist[j][i]`). Write `tsp(dist)` that returns the length of the shortest tour that starts and ends at
city 0 and visits every city exactly once. For `n = 1` the answer is 0. Use branch and bound: it must
handle `n = 10` in about a second.

```python starter
def tsp(dist):
    # your code here
    pass
```

```python tests
from itertools import permutations
import random
def brute(d):
    n = len(d)
    if n == 1:
        return 0
    return min(sum(d[a][b] for a, b in zip((0,) + p, p + (0,))) for p in permutations(range(1, n)))
def held_karp(d):
    n = len(d)
    INF = float("inf")
    C = {(1, 0): 0}
    for mask in range(1, 1 << n):
        if not mask & 1:
            continue
        for j in range(n):
            if (mask, j) not in C:
                continue
            for k in range(n):
                if mask >> k & 1:
                    continue
                key = (mask | 1 << k, k)
                C[key] = min(C.get(key, INF), C[(mask, j)] + d[j][k])
    full = (1 << n) - 1
    return min(C[(full, j)] + d[j][0] for j in range(1, n))
assert tsp([[0]]) == 0
assert tsp([[0, 5], [3, 0]]) == 8
assert tsp([[0, 1, 15, 6], [2, 0, 7, 3], [9, 6, 0, 12], [10, 4, 8, 0]]) == 21
random.seed(17)
for _ in range(40):
    n = random.randint(2, 7)
    d = [[0 if i == j else random.randint(1, 50) for j in range(n)] for i in range(n)]
    assert tsp(d) == brute(d), f"wrong for {d}"
d = [[0 if i == j else random.randint(1, 100) for j in range(10)] for i in range(10)]
assert tsp(d) == held_karp(d)
```

:::hint
Build the tour city by city from city 0, keeping a set of visited cities and the length so far. A
simple lower bound for a partial tour ending at city $c$: the length so far, plus the cheapest edge out
of $c$, plus, for every unvisited city, the cheapest edge out of it. Every complete tour must leave $c$
and each unvisited city exactly once, so this never overestimates. Precompute the cheapest outgoing edge
of each city, and seed the incumbent with a greedy nearest-neighbour tour.
:::

:::solution
```python
def tsp(dist):
    n = len(dist)
    if n == 1:
        return 0
    cheapest = [min(dist[i][j] for j in range(n) if j != i) for i in range(n)]

    # incumbent: nearest-neighbour tour
    tour, seen = [0], {0}
    while len(tour) < n:
        nxt = min((j for j in range(n) if j not in seen), key=lambda j: dist[tour[-1]][j])
        tour.append(nxt); seen.add(nxt)
    best = sum(dist[a][b] for a, b in zip(tour, tour[1:] + [0]))

    visited = [False] * n
    visited[0] = True

    def explore(city, count, length, rest):
        # rest = sum of cheapest[] over unvisited cities
        nonlocal best
        if count == n:
            best = min(best, length + dist[city][0])
            return
        if length + cheapest[city] + rest >= best:
            return                                   # prune: cannot beat the incumbent
        for nxt in sorted(range(n), key=lambda j: dist[city][j]):
            if not visited[nxt]:
                visited[nxt] = True
                explore(nxt, count + 1, length + dist[city][nxt], rest - cheapest[nxt])
                visited[nxt] = False

    explore(0, 1, 0, sum(cheapest[1:]))
    return best
```
**The bound.** In any completion of the partial tour, the current city and every unvisited city each
have exactly one outgoing edge still to choose, and each such edge costs at least that city's cheapest
outgoing edge. So `length + cheapest[city] + rest` is a lower bound, and pruning when it is at least the
incumbent never loses a shorter tour. **The tricks.** The nearest-neighbour tour gives a decent incumbent
before the search starts, and trying the nearest cities first finds good tours early, so pruning starts
working near the root. Stronger bounds (minimum spanning trees, or the assignment-problem relaxation) and
the dynamic program of Bellman, Held and Karp ($O(2^n n^2)$, used in the tests) handle larger $n$; the
record-setting exact solver *Concorde* combines branch and bound with linear-programming cutting planes.
:::
:::

:::summary
- **Backtracking** explores the tree of partial solutions depth first with **choose, explore, unchoose**, sharing one partial solution and undoing each choice.
- **Pruning** checks constraints on partial solutions so that hopeless subtrees are skipped; for 8 queens it visits 2,057 nodes instead of 16.7 million placements.
- A **constraint satisfaction problem** has variables, domains and constraints. The **most-constrained-variable** (MRV) heuristic and **forward checking** find dead ends early and can cut the search by orders of magnitude.
- **Branch and bound** searches for the **best** solution, keeping an **incumbent** and an **optimistic bound** per node, and prunes when the bound cannot beat the incumbent. Bounds come from **relaxations**, such as the fractional knapsack.
- Good orderings (densest item first, nearest city first) and a greedy starting incumbent make pruning start at the root.
- The worst case stays exponential, but these methods handle real-valued data where dynamic programming cannot, and they power SAT solvers, sudoku solvers and integer programming.
- If a search keeps reaching the same states, memoise: backtracking becomes dynamic programming.
:::
