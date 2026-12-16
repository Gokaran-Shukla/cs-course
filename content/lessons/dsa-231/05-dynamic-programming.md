---
title: "Dynamic programming"
minutes: 120
objectives:
  - "Recognise overlapping subproblems and optimal substructure, the two signs that dynamic programming applies"
  - "Turn a slow recursive solution into a memoised one and then into a bottom-up table"
  - "Design a dynamic program by choosing subproblems, writing a recurrence and fixing an evaluation order"
  - "Recover an optimal solution, not just its value, by tracing back through the table"
  - "Analyse a dynamic program's running time as the number of subproblems times the work per subproblem"
---

Suppose a country issues coins worth 1, 5, 10, 21 and 25 cents, and you must pay 63 cents with as few
coins as possible. The greedy habit from the last lesson takes 25, 25, 10, 1, 1, 1: six coins. But
three 21s make 63 with just three. You could try every combination of coins, but the number of
combinations explodes: a plain recursive search for an amount of only 40 makes over 300,000 calls,
and each extra 10 cents multiplies that by about twenty. Yet the answer for 63 needs nothing more than
the answers for 62, 58, 53, 42 and 38, and those need only smaller amounts again. There are only 64
different amounts from 0 to 63. If you solve each of them **once** and write the answer down, the whole
problem takes a few hundred steps. That idea, solving each subproblem once and reusing the answer, is
**dynamic programming**, and it is the most widely useful algorithm design technique you will learn.

## Recursion that repeats itself

Start with the obvious recursive solution. To pay `amount` with the fewest coins, the **last** coin
you use is one of the coins $c \le$ `amount`. Whatever it is, the rest, `amount - c`, must itself be
paid with the fewest coins (otherwise you could pay the rest more cheaply and improve the whole). So

$$
\text{coins}(a) = \begin{cases} 0 & a = 0 \\ 1 + \min\limits_{c \le a} \text{coins}(a - c) & a > 0 \end{cases}
$$

This is easy to code, and it is correct. Count the calls:

```python run
calls = 0

def min_coins(amount, coins):
    global calls
    calls += 1
    if amount == 0:
        return 0
    best = float("inf")
    for c in coins:
        if c <= amount:
            best = min(best, 1 + min_coins(amount - c, coins))
    return best

coins = [1, 5, 10, 21, 25]
for a in [10, 20, 30, 40]:
    calls = 0
    print(f"amount {a}: {min_coins(a, coins)} coins, {calls:,} calls")
```

The number of calls grows exponentially, yet there are only 41 different amounts from 0 to 40. The
recursion solves the same small amounts again and again: `min_coins(30)` is reached from 31 (paying a
1), from 35 (paying a 5), from 40 (paying a 10), and each of those is reached many times too. Two
properties are at work here, and together they are the signature of dynamic programming:

* **Optimal substructure**: an optimal solution to the problem is built from optimal solutions to
  smaller instances of the same problem (the best way to pay 63 ends with a coin plus the best way to
  pay what is left).
* **Overlapping subproblems**: the recursion reaches the same smaller instances many times.

Divide and conquer (lesson 1) also has the first property, but its subproblems, such as the two halves
in merge sort, do not overlap, so there is nothing to reuse. Here there is. The fix is the trick you met
as an aside in the recursion lesson of prog-111: **memoisation**, which means storing the answer to
each subproblem the first time you compute it and looking it up every later time.

```python run
def min_coins_memo(amount, coins):
    memo = {}
    calls = 0

    def solve(a):
        nonlocal calls
        calls += 1
        if a in memo:
            return memo[a]
        if a == 0:
            return 0
        best = float("inf")
        for c in coins:
            if c <= a:
                best = min(best, 1 + solve(a - c))
        memo[a] = best
        return best

    return solve(amount), calls

coins = [1, 5, 10, 21, 25]
for a in [40, 63, 500]:
    answer, calls = min_coins_memo(a, coins)
    print(f"amount {a}: {answer} coins, {calls:,} calls")
```

From 348,144 calls to under 200 for the amount 40. Each amount is actually **computed** once; every
other call is a dictionary lookup. With $n$ the amount and $k$ the number of coin values, there are
$n + 1$ subproblems and each does $O(k)$ work, so the time is $O(nk)$.

:::note Where the name comes from
Richard Bellman named the technique in the early 1950s at the RAND Corporation. In his autobiography,
*Eye of the Hurricane*, he explains that "programming" meant planning (as in a television programme
schedule, or "linear programming"), and he chose "dynamic" partly because it sounded impressive and
was hard to object to. The name tells you nothing about the method: think "filling in a table of
answers to subproblems".
:::

## From memo to table: bottom-up dynamic programming

Memoisation is **top-down**: you start from the big problem and recursion discovers which smaller ones
are needed. The alternative is **bottom-up**, also called **tabulation**: decide in advance on an order
in which every subproblem comes after the subproblems it depends on, and fill a table in that order
with a plain loop.

For coins, `coins(a)` depends only on smaller amounts, so increasing order works:

```python run
def min_coins_table(amount, coins):
    INF = float("inf")
    best = [0] + [INF] * amount          # best[a] = fewest coins to pay a
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and best[a - c] + 1 < best[a]:
                best[a] = best[a - c] + 1
    return best

table = min_coins_table(63, [1, 5, 10, 21, 25])
print("best[0..15] =", table[:16])
print("best[63] =", table[63])
print("an impossible amount with coins [4, 6]:", min_coins_table(7, [4, 6])[7])
```

It is useful to picture the subproblems as the nodes of a graph with an arrow from each subproblem to
the ones it uses. For coins $\{1, 3, 4\}$:

```text
   0 <- 1 <- 2 <- 3 <- 4 <- 5 <- 6        arrows for "pay a 1"
   0 <------- 3 <------- 6                 arrows for "pay a 3" (also 1<-4, 2<-5)
   0 <---------- 4 <-- ...                 arrows for "pay a 4" (also 1<-5, 2<-6)
```

This graph is the **subproblem graph**. It must have **no cycles** (it is a directed acyclic graph,
or DAG), otherwise a subproblem would depend on itself and the recursion would never end. A valid
bottom-up order is exactly a **topological order** of this DAG: every node after the nodes it points
to. You will meet topological sort properly in dsa-232; for most problems the order is obvious, such
as "increasing amount" or "row by row".

Which style should you use?

| | Top-down (memoised recursion) | Bottom-up (table) |
|---|---|---|
| Ease of writing | Closest to the recurrence; just add a cache | Must choose a loop order yourself |
| Subproblems solved | Only the ones actually needed | All of them |
| Overheads | Function calls; Python's recursion limit (about 1,000 deep) | Plain loops, usually faster |
| Saving memory | Hard | Easy: keep only the rows you still need |

In Python, `functools.lru_cache(maxsize=None)` (or `functools.cache`) turns a recursive function into a
memoised one with a single line, which makes top-down the quickest way to get a correct answer. Bottom-up
is what you write when speed or memory matters, or when the recursion would be too deep.

## A recipe for designing dynamic programs

Every dynamic program you write follows the same steps. Erik Demaine's MIT course *Introduction to
Algorithms* (6.006) calls them **SRTBOT**; here is the same recipe in plain words.

1. **Subproblems.** Say in one precise sentence what each table entry means, such as "`best[a]` is the
   fewest coins that pay exactly `a`". Most bugs come from a vague definition. Good subproblems are
   usually **prefixes** (the first $i$ items), **suffixes**, **substrings** (items $i$ to $j$), or a
   smaller **amount** or **capacity**.
2. **Recurrence.** Write the answer to a subproblem in terms of smaller ones, by asking "what is the
   **last decision**?" (which coin is paid last, is item $i$ used or not) and taking the best over all
   possible answers to that question.
3. **Order.** Choose an evaluation order in which dependencies come first.
4. **Base cases.** Fill in the subproblems that need no recursion (`best[0] = 0`).
5. **Original problem.** Say which entry, or which combination of entries, is the final answer.
6. **Time.** Number of subproblems times the work per subproblem (plus any reconstruction).

The second step is where the thinking happens. The guessing view is helpful: you do not know the
last decision, so you **try every possibility** and keep the best. Trying everything is affordable
because each possibility leads to a subproblem whose answer is already in the table.

:::example Counting paths in a grid
**Problem.** A robot starts in the top-left cell of a grid with 3 rows and 4 columns and must reach
the bottom-right cell, moving only right or down. The cell in row 1, column 1 (counting from 0) is
blocked. How many different routes are there?

**Plan.** Follow the recipe.

1. *Subproblems:* `ways[r][c]` = the number of routes from the start to cell `(r, c)`. There are
   $3 \times 4 = 12$ of them.
2. *Recurrence:* the last move into `(r, c)` came either from above, `(r-1, c)`, or from the left,
   `(r, c-1)`. These two sets of routes are different, so we **add**:
   `ways[r][c] = ways[r-1][c] + ways[r][c-1]`, with 0 for a blocked cell or a cell off the grid.
3. *Order:* row by row, left to right; both dependencies are then already filled.
4. *Base case:* `ways[0][0] = 1` (the empty route).
5. *Answer:* `ways[2][3]`.

**Solve.** Filling the table row by row (X is the blocked cell):

```text
          col 0  col 1  col 2  col 3
row 0       1      1      1      1
row 1       1      X      1      2
row 2       1      1      2      4
```

1. Row 0: each cell can only be reached from the left, so all are 1.
2. Row 1: `(1,0)` = 1 from above; `(1,1)` is blocked, so 0; `(1,2)` = 1 (above) + 0 (blocked left) = 1;
   `(1,3)` = 1 + 1 = 2.
3. Row 2: `(2,0)` = 1; `(2,1)` = 0 (blocked above) + 1 = 1; `(2,2)` = 1 + 1 = 2; `(2,3)` = 2 + 2 = **4**.

**Check.** Without the obstacle, a route is any arrangement of 2 downs and 3 rights, so there would be
$\binom{5}{2} = 10$ routes (math-220). Six of those pass through the blocked cell: $\binom{2}{1} = 2$
ways to reach it times $\binom{3}{1} = 3$ ways to continue. $10 - 6 = 4$. The code agrees:

```python run
def count_paths(rows, cols, blocked):
    ways = [[0] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if (r, c) in blocked:
                ways[r][c] = 0
            elif r == 0 and c == 0:
                ways[r][c] = 1
            else:
                up = ways[r - 1][c] if r > 0 else 0
                left = ways[r][c - 1] if c > 0 else 0
                ways[r][c] = up + left
    return ways

for row in count_paths(3, 4, {(1, 1)}):
    print(row)
print("no obstacle:", count_paths(3, 4, set())[-1][-1])
```

The time is $O(\text{rows} \times \text{cols})$: 12 subproblems with $O(1)$ work each. Notice that this
problem **counts** (so the recurrence adds) where coin change **optimises** (so it takes a minimum).
The same table shape serves both.
:::

## Getting the solution back

The table tells you that 63 cents needs 3 coins, but not **which** coins. To recover the solution,
remember the decision that achieved each optimum, then walk backwards from the answer, following the
decisions. This **traceback** costs no more than one extra array.

```python run
def pay(amount, coins):
    INF = float("inf")
    best = [0] + [INF] * amount
    last = [None] * (amount + 1)          # last[a] = the coin used last in an optimal payment of a
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and best[a - c] + 1 < best[a]:
                best[a] = best[a - c] + 1
                last[a] = c
    if best[amount] == INF:
        return None                       # cannot be paid at all
    used = []
    while amount > 0:                     # walk back along the recorded decisions
        used.append(last[amount])
        amount -= last[amount]
    return used

print(pay(63, [1, 5, 10, 21, 25]))
print(pay(48, [1, 3, 6, 12, 24, 30]))     # the old British coins from lesson 4
print(pay(7, [4, 6]))
```

An alternative that needs no extra array: at each step of the walk, try each coin $c$ and move to
`a - c` for any $c$ with `best[a - c] == best[a] - 1`. Recomputing the decision this way is slower but
saves memory, and it is the method you will use for sequence problems in the next lesson.

## Weighted interval scheduling

In lesson 4, "earliest finish time" found the **largest number** of compatible talks. Now give each
talk a **weight** (the fee it pays, say) and ask for a set of non-overlapping talks of **largest total
weight**. Greedy rules all fail. Earliest finish ignores weights. "Heaviest first" fails on talks
$(0, 10)$ worth 5 and $(0, 5)$, $(5, 10)$ worth 4 each: it takes the 5 and blocks the pair worth 8.

Dynamic programming handles it cleanly. Sort the talks by finish time, $1, 2, \dots, n$. For talk $j$,
let $p(j)$ be the number of talks that finish no later than talk $j$ starts. Since the list is sorted by
finish time, those are exactly talks $1, \dots, p(j)$: the ones compatible with $j$ that come before it.

1. *Subproblems:* $\text{OPT}(j)$ = the largest total weight using only talks $1, \dots, j$.
2. *Recurrence:* the last decision is "is talk $j$ used?". If not, the best is $\text{OPT}(j-1)$. If
   it is, we gain $w_j$, and the other talks must come from those compatible with $j$, namely
   $1, \dots, p(j)$, so the best is $w_j + \text{OPT}(p(j))$:
   $$\text{OPT}(j) = \max\big(\text{OPT}(j-1),\; w_j + \text{OPT}(p(j))\big).$$
3. *Order:* increasing $j$. *Base case:* $\text{OPT}(0) = 0$. *Answer:* $\text{OPT}(n)$.
4. *Time:* sorting is $O(n \log n)$; each $p(j)$ is a binary search over the sorted finish times,
   $O(\log n)$; the table is $O(n)$. Total $O(n \log n)$.

:::example Weighted interval scheduling by hand
**Problem.** Talks as (name, start, finish, weight): A (0, 3, 2), B (1, 5, 4), C (4, 6, 4),
D (2, 8, 7), E (6, 9, 2), F (8, 11, 3). Find a compatible set of maximum total weight. A talk may
start exactly when another finishes.

**Plan.** They are already sorted by finish time (3, 5, 6, 8, 9, 11). Compute each $p(j)$, fill
$\text{OPT}$, then trace back.

**Solve.**

| $j$ | talk | start, finish | $w_j$ | $p(j)$ | $\text{OPT}(j-1)$ | $w_j + \text{OPT}(p(j))$ | $\text{OPT}(j)$ |
|---|---|---|---|---|---|---|---|
| 1 | A | 0, 3 | 2 | 0 | 0 | 2 + 0 = 2 | 2 |
| 2 | B | 1, 5 | 4 | 0 | 2 | 4 + 0 = 4 | 4 |
| 3 | C | 4, 6 | 4 | 1 | 4 | 4 + 2 = 6 | 6 |
| 4 | D | 2, 8 | 7 | 0 | 6 | 7 + 0 = 7 | 7 |
| 5 | E | 6, 9 | 2 | 3 | 7 | 2 + 6 = 8 | 8 |
| 6 | F | 8, 11 | 3 | 4 | 8 | 3 + 7 = 10 | 10 |

1. $p(3) = 1$ because C starts at 4 and only A (finish 3) has finished by then. $p(5) = 3$: E starts
   at 6, and A, B, C finish by 6. $p(6) = 4$: F starts at 8, when A, B, C and D (finish 8) are done.
2. Trace back from $j = 6$: the second option won ($10 > 8$), so **F is used**; jump to $p(6) = 4$.
3. At $j = 4$: $7 > 6$, so **D is used**; jump to $p(4) = 0$ and stop.

The answer is $\{D, F\}$ with weight **10**.

**Check.** D runs 2 to 8 and F runs 8 to 11, so they are compatible. Earliest finish time would choose
A, C, E for a weight of only 8. The code below agrees, and a brute force over all $2^6 = 64$ subsets
confirms that 10 is the maximum.
:::

```python run
import bisect
from itertools import combinations

def weighted_schedule(talks):
    """talks: list of (name, start, finish, weight). Returns (best weight, chosen names)."""
    talks = sorted(talks, key=lambda t: t[2])
    finishes = [t[2] for t in talks]
    n = len(talks)
    # p[j] = how many talks (in sorted order) finish no later than talk j starts
    p = [bisect.bisect_right(finishes, talks[j][1], 0, j) for j in range(n)]
    opt = [0] * (n + 1)
    for j in range(1, n + 1):
        opt[j] = max(opt[j - 1], talks[j - 1][3] + opt[p[j - 1]])
    chosen, j = [], n
    while j > 0:                                   # traceback
        if talks[j - 1][3] + opt[p[j - 1]] > opt[j - 1]:
            chosen.append(talks[j - 1][0])
            j = p[j - 1]
        else:
            j -= 1
    return opt[n], chosen[::-1]

talks = [("A", 0, 3, 2), ("B", 1, 5, 4), ("C", 4, 6, 4),
         ("D", 2, 8, 7), ("E", 6, 9, 2), ("F", 8, 11, 3)]
print(weighted_schedule(talks))

def brute(talks):
    best = 0
    for k in range(len(talks) + 1):
        for combo in combinations(sorted(talks, key=lambda t: t[1]), k):
            if all(combo[i][2] <= combo[i + 1][1] for i in range(k - 1)):
                best = max(best, sum(t[3] for t in combo))
    return best
print("brute force:", brute(talks))
```

Notice the binary choice "use item $j$ or not", with "use it" jumping back past everything that
conflicts. You will see the same shape again in the 0/1 knapsack in the next lesson.

## When dynamic programming does not apply

Dynamic programming needs both properties, and it is worth seeing each one fail.

**No optimal substructure.** In a graph, a shortest path has optimal substructure: if the shortest
route from $s$ to $t$ passes through $v$, its first part is a shortest route from $s$ to $v$. The
**longest simple path** (no repeated vertices) does not. In a square $a, b, c, d$ (edges $ab$, $bc$,
$cd$, $da$), the longest simple path from $a$ to $c$ is $a, b, c$ or $a, d, c$, but the longest simple
path from $a$ to $b$ is $a, d, c, b$, which cannot be extended to $c$ without repeating $c$. The best
answers to the subproblems do not combine, because they **compete for the same vertices**. The
subproblems are not independent, and in general this problem is NP-hard.

**Too many subproblems.** Dynamic programming is fast only when the number of distinct subproblems is
small. For the travelling salesman problem, the natural subproblem is "the shortest route that starts
at city 1, visits exactly the set $S$ of cities and ends at city $j$". That works (it is the
**Bellman–Held–Karp** algorithm, from 1962), but there are $2^n \cdot n$ subproblems, so it takes
$O(2^n n^2)$ time: far better than trying all $(n-1)!$ tours, but still exponential. A dynamic program
is only as good as its count of subproblems.

**Subproblems that do not overlap.** If every subproblem is used once, memoisation saves nothing and
you are back to divide and conquer. That is fine: it just means the plain recursive algorithm was
already the right one.

:::warning Common mistakes
1. **A vague subproblem.** "`dp[i]` is about the first $i$ items" is not a definition. Write a full
   sentence ("the largest total weight using only talks $1$ to $i$") before writing any code; it
   decides the recurrence, the base case and the answer.
2. **Forgetting a case in the recurrence.** Each possible last decision must appear. Leaving out
   "talk $j$ is not used" silently forces every talk in.
3. **Wrong evaluation order.** A bottom-up loop that reads `dp[x]` before `dp[x]` has been filled gets
   the initial value (0 or infinity) and gives a wrong answer with no error. Check that every entry you
   read is earlier in your loop order.
4. **Wrong base case or "impossible" value.** Using 0 for "impossible" in a minimisation makes the
   impossible look free. Use `float("inf")` for impossible minima, `float("-inf")` for impossible
   maxima, and check for it at the end.
5. **Counting orders instead of sets.** Looping over amounts outside and coins inside counts
   $1 + 2$ and $2 + 1$ as different ways to pay 3. If order should not matter, put the loop over coins
   **outside** (exercise 3).
6. **Mutable default arguments as a memo.** `def f(n, memo={})` shares one dictionary across every
   call to `f`, even for different inputs such as different coin sets. Create the memo inside a wrapper
   function or use `functools.lru_cache`, and remember that `lru_cache` needs hashable arguments
   (tuples, not lists).
7. **Hitting the recursion limit.** A memoised recursion on an amount of 100,000 goes 100,000 calls deep
   and raises `RecursionError`. Switch to bottom-up.
:::

:::quiz Quick check
- q: "Which two properties together suggest that dynamic programming will give an efficient algorithm?"
  options:
    - "Optimal substructure and overlapping subproblems"
    - "Optimal substructure and independent, non-overlapping subproblems"
    - "A greedy choice property and a sorted input"
    - "A recurrence of the form $T(n) = aT(n/b) + f(n)$"
  answer: A
  solution: |
    1. Optimal substructure lets you build an optimal answer from optimal answers to smaller instances.
    2. Overlapping subproblems mean the same smaller instances are needed many times, so storing each answer saves work.
    3. B describes divide and conquer, where there is nothing to reuse. C is about greedy algorithms. D is the master theorem's form, again for divide and conquer. So **A**.
- q: "A bottom-up dynamic program has $n^2$ subproblems, and computing each one takes a minimum over $n$ earlier entries. What is the running time?"
  options: ["$O(n^2)$", "$O(n^3)$", "$O(n \\log n)$", "$O(2^n)$"]
  answer: B
  solution: |
    1. Time is the number of subproblems times the work per subproblem.
    2. That is $n^2 \times O(n) = O(n^3)$: **B**.
    3. A forgets the work inside each entry; C and D do not match any part of the count.
- q: "In weighted interval scheduling with talks sorted by finish time, what does $p(j)$ mean?"
  options:
    - "The number of talks that finish no later than talk $j$ starts"
    - "The number of talks that overlap talk $j$"
    - "The index of the heaviest talk before $j$"
    - "The total weight of talks $1$ to $j$"
  answer: A
  solution: |
    1. Because the talks are sorted by finish time, the talks compatible with $j$ that come before it are exactly the first $p(j)$ of them.
    2. So "use talk $j$" leads to the subproblem $\text{OPT}(p(j))$, which needs $p(j)$ to be a count of talks that finish by talk $j$'s start: **A**.
    3. B counts conflicts, not compatible talks; C and D are not used by the recurrence.
- q: "Which statements about memoisation (top-down) and tabulation (bottom-up) are true? Select all that apply."
  type: multi
  options:
    - "Top-down solves only the subproblems that the original problem actually needs"
    - "Bottom-up requires an order in which each subproblem comes after the ones it depends on"
    - "Top-down is always asymptotically faster than bottom-up"
    - "In Python, a deep memoised recursion can raise a RecursionError where a bottom-up loop would not"
  answer: [A, B, D]
  solution: |
    1. A is true: recursion visits only the subproblems reachable from the original one.
    2. B is true: that order is a topological order of the subproblem graph.
    3. C is false: both compute each needed subproblem once, so they have the same asymptotic time in general; bottom-up is often faster in practice because loops are cheaper than calls.
    4. D is true: Python's default recursion limit is about 1,000 frames.
    5. So **A, B and D**.
- q: "Why does the longest simple path problem resist dynamic programming?"
  options:
    - "Optimal solutions to subproblems may use the same vertices, so they cannot be combined"
    - "It has too few subproblems"
    - "Its subproblems never overlap"
    - "Graphs cannot be stored in a table"
  answer: A
  solution: |
    1. The best path to an intermediate vertex may use vertices that the rest of the route needs, so the subproblems are not independent and optimal substructure fails: **A**.
    2. B is backwards: the trouble is never too few subproblems. C is not the issue, and D is false: graphs are stored in tables (adjacency matrices) all the time.
:::

## Exercises

:::exercise [easy] Climbing stairs
You climb a staircase of `n` steps, taking 1 or 2 steps at a time. Write `ways(n)` that returns the
number of different sequences of moves that reach the top. `ways(0)` is 1 (do nothing). It must be fast
for `n = 1000`.

```python starter
def ways(n):
    # your code here
    pass
```

```python tests
assert ways(0) == 1
assert ways(1) == 1
assert ways(2) == 2, "1+1 or 2"
assert ways(3) == 3, "1+1+1, 1+2, 2+1"
assert ways(10) == 89
assert ways(1000) % 1000000007 == 107579939, "must handle n = 1000 quickly"
```

:::solution
```python
def ways(n):
    a, b = 1, 1               # ways(i) and ways(i + 1), starting at i = 0
    for _ in range(n):
        a, b = b, a + b
    return a
```
The last move is either a 1-step (from step $n - 1$) or a 2-step (from step $n - 2$). These cases are
different, so we add: $\text{ways}(n) = \text{ways}(n-1) + \text{ways}(n-2)$, with
$\text{ways}(0) = \text{ways}(1) = 1$. These are the Fibonacci numbers. Each entry depends only on the
previous two, so two variables are enough instead of a whole table: $O(n)$ time and $O(1)$ memory.
Python's big integers handle the 209-digit answer for $n = 1000$ exactly.
:::
:::

:::exercise [easy] Cheapest path through a grid
`grid` is a list of rows of non-negative costs. Starting at the top-left cell and moving only right or
down, you pay the cost of every cell you enter, including the first and last. Write
`min_path_sum(grid)` that returns the smallest total cost of reaching the bottom-right cell.

```python starter
def min_path_sum(grid):
    # your code here
    pass
```

```python tests
assert min_path_sum([[5]]) == 5
assert min_path_sum([[1, 3, 1], [1, 5, 1], [4, 2, 1]]) == 7, "1 -> 3 -> 1 -> 1 -> 1"
assert min_path_sum([[1, 2, 3]]) == 6
assert min_path_sum([[1], [2], [3]]) == 6
assert min_path_sum([[1, 2], [5, 6], [1, 1]]) == 8
import random
random.seed(5)
from itertools import combinations
for _ in range(50):
    r, c = random.randint(1, 4), random.randint(1, 4)
    g = [[random.randint(0, 9) for _ in range(c)] for _ in range(r)]
    best = None
    for downs in combinations(range(r + c - 2), r - 1):
        i = j = 0
        total = g[0][0]
        for step in range(r + c - 2):
            if step in downs:
                i += 1
            else:
                j += 1
            total += g[i][j]
        best = total if best is None else min(best, total)
    assert min_path_sum(g) == best, f"wrong for {g}"
```

:::solution
```python
def min_path_sum(grid):
    rows, cols = len(grid), len(grid[0])
    INF = float("inf")
    cost = [[INF] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            if r == 0 and c == 0:
                cost[r][c] = grid[0][0]
            else:
                up = cost[r - 1][c] if r > 0 else INF
                left = cost[r][c - 1] if c > 0 else INF
                cost[r][c] = grid[r][c] + min(up, left)
    return cost[-1][-1]
```
This is the grid-path example with "minimum" in place of "add". `cost[r][c]` is the cheapest total for
reaching `(r, c)`; the last move came from above or from the left, so we take the cheaper of the two
and add the cell's own cost. Off-grid neighbours count as infinity, so they are never chosen. Time
$O(\text{rows} \times \text{cols})$.
:::
:::

:::exercise [medium] Count the ways to make change
Write `count_ways(amount, coins)` that returns the number of different **multisets** of coins that pay
exactly `amount` (order does not matter: 1 + 2 and 2 + 1 are the same way). Each coin value can be used
any number of times. `count_ways(0, coins)` is 1.

```python starter
def count_ways(amount, coins):
    # your code here
    pass
```

```python tests
assert count_ways(0, [1, 2]) == 1
assert count_ways(4, [1, 2, 3]) == 4, "1111, 112, 22, 13"
assert count_ways(3, [2]) == 0
assert count_ways(10, [5, 2, 3]) == 4, "55, 532, 3322, 22222"
assert count_ways(100, [1, 5, 10, 25, 50]) == 292, "the classic: ways to change a US dollar"
assert count_ways(1000, [1, 2, 5, 10, 20, 50, 100, 200]) == 321335886
```

:::hint
The table `ways[a]` from the coin-change examples, filled with amounts outside and coins inside,
counts **sequences**, not multisets. Instead decide coin by coin: "the number of ways to pay `a` using
only the first $i$ coin values". Put the loop over coins on the **outside**.
:::

:::solution
```python
def count_ways(amount, coins):
    ways = [1] + [0] * amount            # ways[a] with the coins processed so far
    for c in coins:                       # coins OUTSIDE: each multiset is counted once
        for a in range(c, amount + 1):
            ways[a] += ways[a - c]
    return ways[amount]
```
Think of the subproblem $W(i, a)$ = the number of ways to pay $a$ using only the first $i$ coin values.
Either coin $i$ is not used at all ($W(i-1, a)$) or it is used at least once, and removing one copy
leaves a way to pay $a - c_i$ still allowed to use coin $i$ ($W(i, a - c_i)$). So
$W(i, a) = W(i-1, a) + W(i, a - c_i)$. The one-dimensional array implements this: before the update,
`ways[a]` holds $W(i-1, a)$, and `ways[a - c]` has already been updated in this pass, so it holds
$W(i, a - c)$. Because every multiset is built in coin order, it is counted exactly once. Swapping the
loops would count ordered sequences (for amount 4 with coins 1, 2, 3 you would get 7 instead of 4).
Time $O(nk)$.
:::
:::

:::exercise [medium] The house robber
Houses along a street hold `values[i]` pounds each. You may take from any set of houses as long as no
two of them are **adjacent**. Write `best_houses(values)` that returns a pair `(total, indices)`: the
largest total and a sorted list of house indices achieving it.

```python starter
def best_houses(values):
    # your code here
    pass
```

```python tests
def check(values, expected_total):
    total, idx = best_houses(values)
    assert total == expected_total, f"total for {values} should be {expected_total}, got {total}"
    assert idx == sorted(idx), "indices must be sorted"
    assert all(b - a >= 2 for a, b in zip(idx, idx[1:])), f"adjacent houses chosen: {idx}"
    assert sum(values[i] for i in idx) == total, "indices do not add up to the total"

check([], 0)
check([7], 7)
check([2, 7, 9, 3, 1], 12)
check([2, 1, 1, 2], 4)
check([5, 1, 1, 5], 10)
import random
from itertools import combinations
random.seed(3)
for _ in range(100):
    v = [random.randint(0, 20) for _ in range(random.randint(0, 9))]
    best = 0
    for k in range(len(v) + 1):
        for c in combinations(range(len(v)), k):
            if all(b - a >= 2 for a, b in zip(c, c[1:])):
                best = max(best, sum(v[i] for i in c))
    check(v, best)
```

:::hint
`best[i]` = the largest total from houses `0 .. i-1`. The last decision: is house `i - 1` robbed? If
so, house `i - 2` is not. For the traceback, walk from the end and ask which option produced each value.
:::

:::solution
```python
def best_houses(values):
    n = len(values)
    best = [0] * (n + 1)                  # best[i]: largest total using houses 0 .. i-1
    for i in range(1, n + 1):
        take = values[i - 1] + (best[i - 2] if i >= 2 else 0)
        best[i] = max(best[i - 1], take)
    idx, i = [], n
    while i > 0:
        take = values[i - 1] + (best[i - 2] if i >= 2 else 0)
        if take > best[i - 1]:            # house i-1 was robbed
            idx.append(i - 1)
            i -= 2
        else:
            i -= 1
    return best[n], idx[::-1]
```
This is weighted interval scheduling in disguise: taking house $i-1$ jumps back to $i-2$, just as using a
talk jumps back to $p(j)$. The recurrence is $\text{best}(i) = \max(\text{best}(i-1),\ v_{i-1} +
\text{best}(i-2))$. The traceback recomputes the "take" option and follows whichever option won. Time
$O(n)$.
:::
:::

:::exercise [medium] Fewest coins, with the coins
Write `fewest(amount, coins)` that returns a list of coins paying exactly `amount` with as few coins as
possible, sorted from largest to smallest, or `None` if the amount cannot be paid. Any optimal list is
accepted.

```python starter
def fewest(amount, coins):
    # your code here
    pass
```

```python tests
def check(amount, coins, size):
    got = fewest(amount, coins)
    if size is None:
        assert got is None, f"{amount} with {coins} cannot be paid"
        return
    assert got is not None and sum(got) == amount, f"coins must add up to {amount}"
    assert all(c in coins for c in got), "use only the given coins"
    assert len(got) == size, f"{amount} with {coins} needs {size} coins, got {len(got)}"
    assert got == sorted(got, reverse=True), "sort from largest to smallest"

check(0, [1, 2], 0)
check(63, [1, 5, 10, 21, 25], 3)
check(6, [1, 3, 4], 2)
check(48, [1, 3, 6, 12, 24, 30], 2)
check(7, [4, 6], None)
check(11, [5, 7], None)
check(12, [5, 7], 2)
check(9999, [1, 7, 13, 99], 101)
```

:::hint
Use the `pay` function from the lesson as a model: a `best` table and a `last` table. Remember to
return `None` when `best[amount]` is still infinity.
:::

:::solution
```python
def fewest(amount, coins):
    INF = float("inf")
    best = [0] + [INF] * amount
    last = [None] * (amount + 1)
    for a in range(1, amount + 1):
        for c in coins:
            if c <= a and best[a - c] + 1 < best[a]:
                best[a] = best[a - c] + 1
                last[a] = c
    if best[amount] == INF:
        return None
    used = []
    while amount > 0:
        used.append(last[amount])
        amount -= last[amount]
    return sorted(used, reverse=True)
```
`best[a]` is the fewest coins paying `a`, and `last[a]` records which coin achieved it. Following `last`
from the target back to 0 lists one optimal payment. Infinity marks amounts that cannot be paid at all;
since `INF + 1 < INF` is false, such amounts never produce a "better" value. Time $O(nk)$.
:::
:::

:::exercise [hard] Weighted interval scheduling, from scratch
Write `schedule(talks)` where each talk is a tuple `(start, finish, weight)` with `start < finish`. Return
`(total, chosen)`: the largest total weight of pairwise compatible talks (a talk may start exactly when
another finishes) and the list of chosen talks, sorted by finish time. It must handle 20,000 talks in
well under a second.

```python starter
import bisect

def schedule(talks):
    # your code here
    pass
```

```python tests
def check(talks, expected):
    total, chosen = schedule(talks)
    assert total == expected, f"best total should be {expected}, got {total}"
    assert sum(t[2] for t in chosen) == total, "chosen talks must add up to the total"
    assert all(t in talks for t in chosen), "choose only given talks"
    for a, b in zip(chosen, chosen[1:]):
        assert a[1] <= b[0], f"{a} and {b} overlap (or are not sorted by finish)"

check([], 0)
check([(0, 10, 5), (0, 5, 4), (5, 10, 4)], 8)
check([(0, 3, 2), (1, 5, 4), (4, 6, 4), (2, 8, 7), (6, 9, 2), (8, 11, 3)], 10)
import random
from itertools import combinations
random.seed(11)
for _ in range(80):
    ts = []
    for _ in range(random.randint(0, 8)):
        s = random.randint(0, 12)
        ts.append((s, s + random.randint(1, 6), random.randint(1, 10)))
    best = 0
    for k in range(len(ts) + 1):
        for c in combinations(sorted(ts, key=lambda t: t[1]), k):
            if all(c[i][1] <= c[i + 1][0] for i in range(k - 1)):
                best = max(best, sum(t[2] for t in c))
    check(ts, best)
big = [(s, s + random.randint(1, 50), random.randint(1, 100))
       for s in (random.randint(0, 100000) for _ in range(20000))]
total, chosen = schedule(big)
assert sum(t[2] for t in chosen) == total
```

:::hint
Sort by finish time. Compute $p(j)$ with `bisect.bisect_right` on the list of finish times, restricted
to the first $j$ talks (`bisect_right(finishes, start, 0, j)`). Then apply the recurrence
$\text{OPT}(j) = \max(\text{OPT}(j-1), w_j + \text{OPT}(p(j)))$ and trace back.
:::

:::solution
```python
import bisect

def schedule(talks):
    talks = sorted(talks, key=lambda t: t[1])
    finishes = [t[1] for t in talks]
    n = len(talks)
    p = [bisect.bisect_right(finishes, talks[j][0], 0, j) for j in range(n)]
    opt = [0] * (n + 1)
    for j in range(1, n + 1):
        opt[j] = max(opt[j - 1], talks[j - 1][2] + opt[p[j - 1]])
    chosen, j = [], n
    while j > 0:
        if talks[j - 1][2] + opt[p[j - 1]] > opt[j - 1]:
            chosen.append(talks[j - 1])
            j = p[j - 1]
        else:
            j -= 1
    return opt[n], chosen[::-1]
```
**Why it is correct.** By induction on $j$: an optimal set from talks $1..j$ either omits talk $j$ (and
is then optimal for $1..j-1$) or contains it, in which case every other talk in it finishes by talk $j$'s
start, so lies among $1..p(j)$, and must be optimal there (otherwise swapping in a better set would
improve the whole). The recurrence takes the better of these two cases. **Why the bound on `bisect`.**
`bisect_right(finishes, s, 0, j)` counts talks among the first $j$ whose finish is at most $s$. Talks
after $j$ finish no earlier than talk $j$, hence after its start, so they never count anyway; the bound
just makes the meaning exact. Sorting and $n$ binary searches give $O(n \log n)$ in total.
:::
:::

:::exercise [hard] Multiplying a chain of matrices
Multiplying a $p \times q$ matrix by a $q \times r$ matrix costs $pqr$ scalar multiplications. Matrix
multiplication is associative, so a chain $A_1 A_2 \cdots A_n$ can be bracketed in many ways, with very
different costs. Matrix $A_i$ has shape `dims[i-1] x dims[i]`. Write `chain_cost(dims)` that returns the
smallest total number of scalar multiplications needed to compute the product. A single matrix
(`len(dims) == 2`) costs 0.

```python starter
def chain_cost(dims):
    # your code here
    pass
```

```python tests
assert chain_cost([10, 20]) == 0
assert chain_cost([10, 20, 30]) == 6000
assert chain_cost([10, 100, 5, 50]) == 7500, "(A1 A2) A3 costs 5000 + 2500"
assert chain_cost([40, 20, 30, 10, 30]) == 26000
assert chain_cost([30, 35, 15, 5, 10, 20, 25]) == 15125, "the textbook example from CLRS"
import random
random.seed(2)
def brute(d):
    def best(i, j):
        if i == j:
            return 0
        return min(best(i, k) + best(k + 1, j) + d[i - 1] * d[k] * d[j] for k in range(i, j))
    return best(1, len(d) - 1)
for _ in range(40):
    d = [random.randint(1, 30) for _ in range(random.randint(2, 7))]
    assert chain_cost(d) == brute(d), f"wrong for {d}"
assert chain_cost([random.randint(1, 100) for _ in range(121)]) > 0, "must handle 120 matrices"
```

:::hint
Use **interval** subproblems: $C(i, j)$ = the cheapest way to compute $A_i \cdots A_j$. The last
decision is where the **outermost** multiplication splits the chain: $(A_i \cdots A_k)(A_{k+1} \cdots
A_j)$. Fill the table by increasing chain length $j - i$.
:::

:::solution
```python
def chain_cost(dims):
    n = len(dims) - 1                         # number of matrices
    C = [[0] * (n + 1) for _ in range(n + 1)] # C[i][j] for 1 <= i <= j <= n
    for length in range(2, n + 1):            # chain length j - i + 1
        for i in range(1, n - length + 2):
            j = i + length - 1
            C[i][j] = min(C[i][k] + C[k + 1][j] + dims[i - 1] * dims[k] * dims[j]
                          for k in range(i, j))
    return C[1][n]
```
The product $A_i \cdots A_k$ has shape `dims[i-1] x dims[k]` and $A_{k+1} \cdots A_j$ has shape
`dims[k] x dims[j]`, so the final multiplication costs `dims[i-1] * dims[k] * dims[j]`. Whatever the best
split $k$ is, both halves must themselves be computed optimally (optimal substructure), so
$C(i,j) = \min_{i \le k < j} \big(C(i,k) + C(k+1,j) + d_{i-1} d_k d_j\big)$ with $C(i,i) = 0$. A
subproblem of length $L$ uses only shorter ones, so increasing length is a valid order. There are
$O(n^2)$ subproblems with $O(n)$ choices each: $O(n^3)$ time, compared with the exponentially many
bracketings (the Catalan numbers) that a brute force would try. This **interval** pattern, "split a
range at the best point", also solves optimal binary search trees and parsing with context-free
grammars (the CYK algorithm).
:::
:::

:::summary
- **Dynamic programming** solves each subproblem once and stores the answer. It applies when a problem has **optimal substructure** (optimal solutions are built from optimal sub-solutions) and **overlapping subproblems** (the same subproblems recur).
- **Memoisation** (top-down) adds a cache to the natural recursion; **tabulation** (bottom-up) fills a table in an order where dependencies come first, a topological order of the **subproblem DAG**.
- The recipe: define the subproblem in one exact sentence, write the recurrence by trying every possible **last decision**, choose an order, set the base cases, name the final answer, and count the time.
- Running time = number of subproblems $\times$ work per subproblem. Coin change is $O(nk)$, grid paths $O(rc)$, weighted interval scheduling $O(n \log n)$, matrix chains $O(n^3)$.
- Recover the solution itself by recording each decision (or recomputing it) and **tracing back** from the final entry.
- Use infinity, not 0, for impossible subproblems in minimisations; put the coin loop outside when counting unordered combinations.
- Dynamic programming fails when subproblems interfere (longest simple path) and is slow when there are exponentially many of them (Bellman–Held–Karp for the travelling salesman is $O(2^n n^2)$).
:::
