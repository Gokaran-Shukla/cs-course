---
title: "More dynamic programming: sequences and knapsack"
minutes: 120
objectives:
  - "Compute the longest common subsequence and the edit distance of two sequences, and recover an alignment"
  - "Find a longest increasing subsequence in $O(n^2)$ and in $O(n \\log n)$ time"
  - "Solve the 0/1 knapsack, unbounded knapsack and subset-sum problems with tables, and reduce their memory"
  - "Explain why an $O(nW)$ knapsack algorithm is called pseudo-polynomial and does not contradict NP-hardness"
---

You type "recieve" and your phone suggests "receive". You change three lines of a 2,000-line program and
a version-control tool shows you exactly those three lines, not the whole file. A biologist lines up the
DNA of a human gene against the same gene in a mouse to see which letters changed. All three are the same
question: **how similar are two sequences, and what is the cheapest way to turn one into the other?**
There are exponentially many ways to line up two strings, yet a table of a few thousand entries answers
the question exactly. This lesson applies the recipe from the last lesson to sequences, where the
subproblems are **prefixes**, and then to the knapsack problem that greedy could not solve in lesson 4.

## Two sequences: the longest common subsequence

A **subsequence** of a sequence keeps some of its elements in their original order, not necessarily
next to each other: `ACE` is a subsequence of `ABCDE`, but `EA` is not. (A **substring** must be
contiguous, so `ACE` is not a substring.) The **longest common subsequence** (LCS) of two sequences is
a longest sequence that is a subsequence of both. For `ABCBDAB` and `BDCABA`, one LCS is `BCBA`, of
length 4.

Comparing every subsequence of a string of length $m$ (there are $2^m$) is hopeless. Follow the recipe
instead, with **pairs of prefixes** as subproblems.

1. *Subproblems:* $L(i, j)$ = the length of an LCS of the first $i$ characters of $a$ and the first $j$
   characters of $b$. There are $(m+1)(n+1)$ of them.
2. *Recurrence:* look at the **last characters**, $a_i$ and $b_j$.
   * If they are equal, an LCS can end with that shared character, so $L(i, j) = L(i-1, j-1) + 1$.
   * If they differ, at least one of them is not the last character of a common subsequence, so drop
     one or the other and take the better: $L(i, j) = \max(L(i-1, j),\ L(i, j-1))$.
3. *Base cases:* $L(i, 0) = L(0, j) = 0$ (an empty prefix has only the empty subsequence).
4. *Order:* row by row; each entry needs the entries above, to the left and diagonally above-left.
5. *Answer:* $L(m, n)$. *Time:* $O(mn)$, with $O(1)$ work per entry.

Why is it safe, when the characters match, to use them? Take any LCS of the two prefixes. If it does not
end by matching $a_i$ with $b_j$, its last element is matched against an earlier position in at least one
string, and you can re-match that element to $a_i$ and $b_j$ (they are the same character) without
breaking anything. So some LCS does use the match.

```python run
def lcs(a, b):
    m, n = len(a), len(b)
    L = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                L[i][j] = L[i - 1][j - 1] + 1
            else:
                L[i][j] = max(L[i - 1][j], L[i][j - 1])
    # traceback: start at the bottom-right corner and retrace the decisions
    out, i, j = [], m, n
    while i > 0 and j > 0:
        if a[i - 1] == b[j - 1]:
            out.append(a[i - 1])
            i, j = i - 1, j - 1
        elif L[i - 1][j] >= L[i][j - 1]:
            i -= 1
        else:
            j -= 1
    return L, "".join(reversed(out))

L, common = lcs("ABCBDAB", "BDCABA")
print("     " + "  ".join(" BDCABA"))
for i, row in enumerate(L):
    print(" " + (" ABCBDAB"[i]) + "  " + "  ".join(str(x) for x in row))
print("an LCS:", common, "of length", L[-1][-1])
```

The traceback **recomputes** each decision instead of storing it: at a match it steps diagonally,
otherwise it moves towards whichever neighbour holds the larger value. There can be several LCSs (here
`BCBA`, `BCAB` and `BDAB` all have length 4); the tie-breaking rule decides which one you get.

**This is how `diff` works.** Treat each **line** of two files as one element. The lines in an LCS are
the unchanged lines; every other line of the old file was deleted and every other line of the new file
was inserted. The classic Unix `diff` (Hunt and McIlroy, 1976) and the faster algorithm used by Git
(Eugene Myers, *An O(ND) Difference Algorithm and Its Variations*, 1986) are refinements of exactly this
idea. You will build one in this module's project.

## Edit distance

The LCS only allows deleting and inserting. A spelling checker also wants **substitution**: "recieve"
becomes "receive" by changing two letters. The **edit distance** (or **Levenshtein distance**, after
Vladimir Levenshtein, 1965) between strings $a$ and $b$ is the smallest number of single-character
**insertions**, **deletions** and **substitutions** that turn $a$ into $b$.

1. *Subproblems:* $D(i, j)$ = the edit distance between the first $i$ characters of $a$ and the first
   $j$ characters of $b$.
2. *Recurrence:* in an optimal edit, the last character of $a$'s prefix is either deleted, or the last
   character of $b$'s prefix is inserted, or the two last characters are lined up (free if equal, one
   substitution if not):
   $$D(i, j) = \min\begin{cases} D(i-1, j) + 1 & \text{delete } a_i \\ D(i, j-1) + 1 & \text{insert } b_j \\ D(i-1, j-1) + [a_i \ne b_j] & \text{match or substitute} \end{cases}$$
   where $[a_i \ne b_j]$ is 1 if the characters differ and 0 if they are equal.
3. *Base cases:* $D(i, 0) = i$ (delete everything) and $D(0, j) = j$ (insert everything).
4. *Order:* row by row. *Answer:* $D(m, n)$. *Time:* $O(mn)$.

A useful picture is an **alignment**: write one string above the other, with gaps (`-`), so that each
column is a match, a substitution, a deletion (gap below) or an insertion (gap above). The edit distance
is the cheapest alignment, and each path through the table from the top-left to the bottom-right corner
is one alignment.

:::example Turning "kitten" into "sitting"
**Problem.** Find the edit distance from `kitten` to `sitting`, and an optimal sequence of edits.

**Plan.** Fill the $7 \times 8$ table $D$, then trace back from the bottom-right corner.

**Solve.**

```text
            ""  s   i   t   t   i   n   g
       ""    0   1   2   3   4   5   6   7
       k     1   1   2   3   4   5   6   7
       i     2   2   1   2   3   4   5   6
       t     3   3   2   1   2   3   4   5
       t     4   4   3   2   1   2   3   4
       e     5   5   4   3   2   2   3   4
       n     6   6   5   4   3   3   2   3
```

1. The first row and column are the base cases $0, 1, 2, \dots$.
2. Entry $(k, s)$: the letters differ, so $\min(1 + 1,\ 1 + 1,\ 0 + 1) = 1$ (substitute).
3. Entry $(i, i)$: the letters match, so the diagonal gives $D(1,1) + 0 = 1$.
4. Entry $(e, i)$ in row 5, column 5: $\min(D(4,5) + 1, D(5,4) + 1, D(4,4) + 1) = \min(3, 3, 2) = 2$.
5. The answer is $D(6, 7) = $ **3**.
6. Trace back from $(6, 7)$: its value 3 came from the left, $D(6, 6) + 1$, so **insert `g`**. From
   $(6, 6)$, `n` matches `n` with $D(5,5) = 2$, so move diagonally for free. At $(5, 5)$, `e` against `i`
   came from $D(4,4) + 1$: **substitute `e` by `i`**. Then `t`, `t`, `i` match diagonally down to
   $(1, 1)$, where `k` against `s` came from $D(0,0) + 1$: **substitute `k` by `s`**.

```text
k i t t e n -        three edits:  k -> s,  e -> i,  insert g
s i t t i n g
```

**Check.** Applying the three edits to `kitten` gives `sitten`, then `sittin`, then `sitting`, so three
edits are enough. That two are not enough is exactly what the table proves: every entry is the true
minimum for its pair of prefixes. The code below confirms the distance, and the alignment it prints has
three non-matching columns.
:::

```python run
def edit_distance(a, b):
    m, n = len(a), len(b)
    D = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        D[i][0] = i
    for j in range(n + 1):
        D[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            D[i][j] = min(D[i - 1][j] + 1,                        # delete a[i-1]
                          D[i][j - 1] + 1,                        # insert b[j-1]
                          D[i - 1][j - 1] + (a[i - 1] != b[j - 1]))  # match / substitute
    # traceback into an alignment
    top, bottom, i, j = [], [], m, n
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            top.append(a[i - 1]); bottom.append(b[j - 1]); i, j = i - 1, j - 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1:
            top.append(a[i - 1]); bottom.append("-"); i -= 1
        else:
            top.append("-"); bottom.append(b[j - 1]); j -= 1
    return D[m][n], " ".join(reversed(top)), " ".join(reversed(bottom))

for a, b in [("kitten", "sitting"), ("recieve", "receive"), ("sunday", "saturday")]:
    d, top, bottom = edit_distance(a, b)
    print(f"{a} -> {b}: distance {d}\n  {top}\n  {bottom}")
```

**Saving memory.** Row $i$ of the table needs only row $i - 1$, so if you want only the distance you can
keep two rows and use $O(n)$ memory instead of $O(mn)$ (exercise 3). Recovering the alignment itself in
linear memory is harder; Dan Hirschberg's divide-and-conquer algorithm (1975) does it in the same
$O(mn)$ time, and it is the trick that makes aligning very long DNA sequences possible.

:::aside Weighted versions
Nothing in the recurrence needs the costs to be 1. Bioinformatics uses a **scoring matrix** that makes
some substitutions cheaper than others (chemically similar amino acids) and a **gap penalty**. This is
the **Needleman–Wunsch** algorithm (1970) for aligning whole sequences, and the **Smith–Waterman**
algorithm (1981) finds the best-matching **parts** of two sequences by allowing an alignment to start
and end anywhere (the recurrence gains a fourth option, 0). Both are the same table with different
numbers in it.
:::

## One sequence: the longest increasing subsequence

Given a list of numbers, a **longest increasing subsequence** (LIS) is a longest subsequence whose values
strictly increase. In `3 1 4 1 5 9 2 6 5 3 5 8 9 7 9`, one LIS is `1 4 5 6 8 9`, of length 6.

With one sequence, the natural subproblems are again prefixes, but you need to know where the
subsequence **ends** to know what may follow it:

1. *Subproblems:* $E(i)$ = the length of the longest increasing subsequence that **ends at** position $i$.
2. *Recurrence:* the element before $a_i$ in such a subsequence is some earlier $a_j < a_i$, or there is
   none: $E(i) = 1 + \max\{E(j) : j < i,\ a_j < a_i\}$, with the maximum of an empty set taken as 0.
3. *Answer:* $\max_i E(i)$, because the LIS can end anywhere. *Time:* $O(n^2)$.

Adding "ends exactly here" to a subproblem is a standard move whenever the recurrence needs to know the
last element chosen.

```python run
def lis_quadratic(a):
    n = len(a)
    E = [1] * n
    prev = [-1] * n                     # prev[i] = index before i in a best subsequence ending at i
    for i in range(n):
        for j in range(i):
            if a[j] < a[i] and E[j] + 1 > E[i]:
                E[i], prev[i] = E[j] + 1, j
    i = max(range(n), key=lambda k: E[k])
    seq = []
    while i != -1:
        seq.append(a[i])
        i = prev[i]
    return E, seq[::-1]

a = [3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9]
E, seq = lis_quadratic(a)
print("a =", a)
print("E =", E)
print("an LIS:", seq)
```

**Faster: $O(n \log n)$.** There is a cleverer table. Keep a list `tails` where `tails[k]` is the
**smallest possible last value** of an increasing subsequence of length $k + 1$ seen so far. That list is
always strictly increasing (a longer subsequence ends with a larger value than the best shorter one), so
for each new value $x$ a **binary search** finds the first entry $\ge x$ and replaces it with $x$, or
appends $x$ if every entry is smaller. The length of `tails` at the end is the length of the LIS. This is
called **patience sorting**, after a card game; David Aldous and Persi Diaconis wrote a famous survey of
it, *Longest increasing subsequences: from patience sorting to the Baik–Deift–Johansson theorem* (1999).

```python run
import bisect

def lis_length(a):
    tails = []
    for x in a:
        k = bisect.bisect_left(tails, x)   # first tail >= x
        if k == len(tails):
            tails.append(x)                 # x extends the longest subsequence so far
        else:
            tails[k] = x                    # x is a smaller ending for length k + 1
        print(f"after {x}: tails = {tails}")
    return len(tails)

print("LIS length:", lis_length([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9]))
```

Careful: `tails` is **not** always an increasing subsequence of the input. For `2 5 3 7 1` it ends as
`[1, 3, 7]`, but the 1 comes **last** in the input, so `1 3 7` is not a subsequence. The 1 only records
that a subsequence of length 1 can end with 1. Only the **length** of `tails` is meaningful. To recover an
actual LIS, also store for each element the index of the element sitting in the previous position of
`tails` when it was placed, and follow those links back from the last element placed in the final
position.

## The 0/1 knapsack

In lesson 4 you met the thief with a bag of capacity $W$ and $n$ items, item $i$ having weight $w_i$ and
value $v_i$. Each item is taken whole or not at all: this is the **0/1 knapsack** problem. Greedy by
value per kilogram fails. Dynamic programming succeeds, with a subproblem that has **two** parameters:
how many items are still allowed, and how much room is left.

1. *Subproblems:* $K(i, c)$ = the largest total value using only items $1, \dots, i$ with capacity $c$.
2. *Recurrence:* the last decision is whether item $i$ is taken.
   $$K(i, c) = \begin{cases} K(i-1, c) & w_i > c \\ \max\big(K(i-1, c),\ v_i + K(i-1, c - w_i)\big) & w_i \le c \end{cases}$$
3. *Base cases:* $K(0, c) = 0$. *Order:* increasing $i$. *Answer:* $K(n, W)$.
4. *Time:* $(n+1)(W+1)$ entries, $O(1)$ each: $O(nW)$. Weights must be whole numbers.

Notice the shape: exactly the "use item $j$ or not" choice of weighted interval scheduling, with the
capacity playing the role of the compatibility constraint.

:::example The knapsack that defeated greedy
**Problem.** Capacity 50 kg; items A (10 kg, £60), B (20 kg, £100), C (30 kg, £120). Greedy by density
takes A then B for £160. What is the true optimum, and which items give it?

**Plan.** All weights are multiples of 10, so measure in units of 10 kg: weights 1, 2, 3 and capacity 5.
Fill $K(i, c)$ for $i = 0..3$ and $c = 0..5$, then trace back.

**Solve.**

| $K(i, c)$ | $c=0$ | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| $i = 0$ (no items) | 0 | 0 | 0 | 0 | 0 | 0 |
| $i = 1$ (A: 1, £60) | 0 | 60 | 60 | 60 | 60 | 60 |
| $i = 2$ (B: 2, £100) | 0 | 60 | 100 | 160 | 160 | 160 |
| $i = 3$ (C: 3, £120) | 0 | 60 | 100 | 160 | 180 | **220** |

1. Row 1: A fits whenever $c \ge 1$, giving 60.
2. Row 2, $c = 3$: $\max(K(1,3), 100 + K(1,1)) = \max(60, 160) = 160$ (A and B).
3. Row 3, $c = 4$: $\max(K(2,4), 120 + K(2,1)) = \max(160, 180) = 180$ (A and C).
4. Row 3, $c = 5$: $\max(K(2,5), 120 + K(2,2)) = \max(160, 220) = 220$.
5. Trace back from $(3, 5)$: $220 \ne K(2,5) = 160$, so **C is taken**; move to $(2, 5 - 3) = (2, 2)$.
   $K(2,2) = 100 \ne K(1,2) = 60$, so **B is taken**; move to $(1, 0)$. $K(1, 0) = 0 = K(0, 0)$, so A is
   not taken.

The optimum is **£220**, with B and C (50 kg exactly).

**Check.** There are only $2^3 = 8$ subsets. The ones that fit are: {}, {A}, {B}, {C}, {A, B} (£160),
{A, C} (£180), {B, C} (£220); {A, B, C} weighs 60 kg. So £220 is the maximum.
:::

```python run
def knapsack(items, W):
    """items: list of (name, weight, value). Returns (best value, names taken)."""
    n = len(items)
    K = [[0] * (W + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        _, w, v = items[i - 1]
        for c in range(W + 1):
            K[i][c] = K[i - 1][c]
            if w <= c and v + K[i - 1][c - w] > K[i][c]:
                K[i][c] = v + K[i - 1][c - w]
    taken, c = [], W
    for i in range(n, 0, -1):                 # traceback
        if K[i][c] != K[i - 1][c]:            # value changed, so item i was taken
            taken.append(items[i - 1][0])
            c -= items[i - 1][1]
    return K[n][W], taken[::-1]

print(knapsack([("A", 10, 60), ("B", 20, 100), ("C", 30, 120)], 50))
print(knapsack([("tent", 5, 30), ("stove", 3, 14), ("camera", 2, 16), ("book", 1, 3),
                ("food", 4, 25), ("water", 6, 28)], 12))
```

**One row is enough.** Row $i$ reads only row $i - 1$. You can keep a single list `best` of length
$W + 1$ and update it in place for each item, as long as you loop over the capacity **downwards**, from
$W$ to $w_i$. Going downwards means that `best[c - w]` still holds the value from **before** this item
was considered, so the item is used at most once:

```python run
def knapsack_value(items, W):
    best = [0] * (W + 1)
    for w, v in items:
        for c in range(W, w - 1, -1):        # downwards: each item used at most once
            best[c] = max(best[c], v + best[c - w])
    return best[W]

print(knapsack_value([(10, 60), (20, 100), (30, 120)], 50))
```

:::important Pseudo-polynomial time
$O(nW)$ looks polynomial, but the 0/1 knapsack problem is **NP-hard** (theory-281 explains exactly
what that means; roughly, no polynomial-time algorithm for it is known or expected). There is no contradiction. An input's size is the number of **bits** needed to write it
down, and a capacity $W$ takes only about $\log_2 W$ bits. With $W = 2^{60}$, the input is tiny but the
table has $2^{60}$ columns. A running time that is polynomial in the **numeric values** of the input,
but exponential in their length in bits, is called **pseudo-polynomial**. It is excellent when the
weights are small whole numbers (kilograms, minutes, pence), and useless when they are large or real.
:::

## Variations: unbounded knapsack and subset sum

Many problems are small changes to the knapsack table.

**Unbounded knapsack.** If every item comes in unlimited supply, the recurrence becomes
$K(c) = \max_{w_i \le c} \big(v_i + K(c - w_i)\big)$: one dimension, just like coin change in the last
lesson. In the one-row code, this is exactly the difference between looping the capacity **upwards**
(an item may be reused, because `best[c - w]` may already include it) and **downwards** (it may not).
One character of code, a completely different problem.

**Subset sum.** Given whole numbers and a target $T$, is there a subset that adds up to exactly $T$? This
is a knapsack where only feasibility matters: $S(i, t)$ is `True` if some subset of the first $i$ numbers
sums to $t$, and $S(i, t) = S(i-1, t) \lor S(i-1, t - x_i)$. It is the decision version of the knapsack
and is NP-complete, with the same pseudo-polynomial $O(nT)$ algorithm.

Python's big integers give a beautiful shortcut for subset sum. Store the set of reachable sums as the
bits of one integer: bit $t$ is 1 if $t$ is reachable. Adding the number $x$ makes every reachable $t$
also reach $t + x$, which is a single shift and OR:

```python run
def reachable_sums(nums):
    bits = 1                         # only the sum 0 is reachable at first
    for x in nums:
        bits |= bits << x            # old sums, and old sums + x
    return bits

nums = [3, 34, 4, 12, 5, 2]
bits = reachable_sums(nums)
print("9 reachable? ", bool(bits >> 9 & 1))   # 4 + 5
print("30 reachable?", bool(bits >> 30 & 1))
print("all reachable sums up to 20:", [t for t in range(21) if bits >> t & 1])
```

Each shift-and-OR processes all $T$ sums in one machine-level operation on many bits at once, so this
is the same $O(nT)$ algorithm but tens of times faster in practice. It is a good example of an
algorithm's **constant factor** mattering as much as its order of growth.

| Problem | Subproblem | Recurrence (last decision) | Time |
|---|---|---|---|
| LCS | prefixes $a_{1..i}$, $b_{1..j}$ | match last characters, or drop one | $O(mn)$ |
| Edit distance | prefixes $a_{1..i}$, $b_{1..j}$ | delete, insert, or match/substitute | $O(mn)$ |
| LIS | subsequence ending at $i$ | which earlier element precedes $a_i$ | $O(n^2)$, or $O(n \log n)$ |
| 0/1 knapsack | items $1..i$, capacity $c$ | take item $i$ or not | $O(nW)$ |
| Unbounded knapsack | capacity $c$ | which item is added last | $O(nW)$ |
| Subset sum | items $1..i$, target $t$ | use $x_i$ or not | $O(nT)$ |

:::warning Common mistakes
1. **Off-by-one between strings and tables.** The table has an extra row and column for the empty
   prefix, so entry $(i, j)$ talks about characters `a[i-1]` and `b[j-1]`. Writing `a[i]` reads the wrong
   character, or runs off the end.
2. **Forgetting the base row and column in edit distance.** $D(i, 0) = i$, not 0: turning `abc` into the
   empty string costs three deletions. Leaving the zeros in makes every answer too small.
3. **Confusing subsequence and substring.** The longest common **substring** needs a different
   recurrence (on a mismatch the run resets to 0). Read the problem carefully.
4. **Looping capacity the wrong way.** In the one-row knapsack, an upward loop lets an item be used
   many times. If your 0/1 answer is too large, check the direction.
5. **Reading the LIS from `tails`.** The patience-sorting list has the right **length** but is usually
   not a subsequence of the input.
6. **Calling $O(nW)$ polynomial.** It is pseudo-polynomial; with a capacity of $10^{12}$ the table cannot
   even be allocated.
7. **Taking LIS's answer from the last entry.** $E(n)$ is the longest subsequence ending at the **last**
   element; the answer is the maximum over all $i$.
:::

:::quiz Quick check
- q: "What is the length of a longest common subsequence of `AGGTAB` and `GXTXAYB`?"
  options: ["3", "4", "5", "2"]
  answer: B
  solution: |
    1. `GTAB` is a subsequence of `AGGTAB` (positions 2 or 3, 4, 5, 6) and of `GXTXAYB` (positions 1, 3, 5, 7).
    2. A length-5 common subsequence would need five of `GXTXAYB`'s characters in `AGGTAB`'s order; `X` and `Y` do not occur in `AGGTAB`, which leaves only `G T A B`.
    3. So the LCS has length **4**: **B**. A and D are too small; C is impossible by step 2.
- q: "In the edit-distance table for $a$ = `abc` and $b$ = the empty string, what is $D(3, 0)$?"
  options: ["0", "1", "3", "It is undefined"]
  answer: C
  solution: |
    1. Turning `abc` into the empty string needs three deletions and nothing cheaper works, since each operation removes at most one character.
    2. So the base case gives $D(3, 0) = 3$: **C**. A is the classic bug of leaving the base column as zeros.
- q: "A one-row knapsack loop runs `for c in range(w, W + 1): best[c] = max(best[c], v + best[c - w])`. What problem does it solve?"
  options:
    - "The 0/1 knapsack"
    - "The unbounded knapsack, where items can be reused"
    - "The fractional knapsack"
    - "Subset sum"
  answer: B
  solution: |
    1. The loop goes **upwards**, so when it computes `best[c]`, `best[c - w]` has already been updated for this same item and may already include it.
    2. That lets the item be taken any number of times: the **unbounded** knapsack, **B**.
    3. A needs a downward loop. C (fractions) is solved greedily, not by this table. D uses booleans, not values.
- q: "Why is the $O(nW)$ knapsack algorithm not a proof that P = NP?"
  options:
    - "Its running time is exponential in the number of bits needed to write $W$"
    - "It only works for at most 64 items"
    - "It does not always find the optimum"
    - "Knapsack is not in NP"
  answer: A
  solution: |
    1. The input size counts bits; $W$ takes about $\log_2 W$ bits, so $W$ itself is exponential in the input size.
    2. The algorithm is therefore **pseudo-polynomial**, not polynomial: **A**.
    3. B is invented; C is false (the algorithm is exact); D is false (a proposed solution is easy to check).
- q: "Which statements about the patience-sorting method for the LIS are true? Select all that apply."
  type: multi
  options:
    - "`tails` is always strictly increasing, so binary search can be used on it"
    - "The final length of `tails` equals the length of a longest increasing subsequence"
    - "The final contents of `tails` always form an increasing subsequence of the input"
    - "It runs in $O(n \\log n)$ time"
  answer: [A, B, D]
  solution: |
    1. A is true: the best ending for length $k + 1$ is always larger than the best ending for length $k$.
    2. B is true: `tails` gains an entry exactly when a longer increasing subsequence becomes possible.
    3. C is false: entries are overwritten at different times. For `2 5 3 7 1` the final `tails` is `1 3 7`, but the 1 comes last in the input, so `1 3 7` is not a subsequence.
    4. D is true: $n$ binary searches of $O(\log n)$ each.
    5. So **A, B and D**.
:::

## Exercises

:::exercise [easy] Length of the LCS
Write `lcs_length(a, b)` that returns the length of a longest common subsequence of two strings (or
lists).

```python starter
def lcs_length(a, b):
    # your code here
    pass
```

```python tests
assert lcs_length("", "abc") == 0
assert lcs_length("abc", "abc") == 3
assert lcs_length("ABCBDAB", "BDCABA") == 4
assert lcs_length("AGGTAB", "GXTXAYB") == 4
assert lcs_length("abc", "def") == 0
assert lcs_length([1, 2, 3, 4], [2, 4, 3]) == 2, "it should work on lists too"
assert lcs_length("a" * 300, "a" * 200) == 200, "300 x 200 table must be fine"
```

:::solution
```python
def lcs_length(a, b):
    m, n = len(a), len(b)
    L = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                L[i][j] = L[i - 1][j - 1] + 1
            else:
                L[i][j] = max(L[i - 1][j], L[i][j - 1])
    return L[m][n]
```
$L(i, j)$ is the LCS length of the prefixes of lengths $i$ and $j$. A match extends the diagonal; a
mismatch drops one of the two last characters. Indexing only uses `==`, so lists work as well as
strings. Time and memory $O(mn)$.
:::
:::

:::exercise [easy] Subset sum
Write `can_make(nums, target)` that returns `True` if some subset of the non-negative integers `nums`
(each used at most once) adds up to exactly `target`, else `False`. The empty subset adds up to 0.

```python starter
def can_make(nums, target):
    # your code here
    pass
```

```python tests
assert can_make([], 0) is True
assert can_make([3, 34, 4, 12, 5, 2], 9) is True, "4 + 5"
assert can_make([3, 34, 4, 12, 5, 2], 30) is False
assert can_make([5], 10) is False, "each number at most once"
assert can_make([1, 2, 3], 6) is True
assert can_make([2, 4, 6], 5) is False
import random
from itertools import combinations
random.seed(4)
for _ in range(100):
    ns = [random.randint(0, 15) for _ in range(random.randint(0, 7))]
    t = random.randint(0, 40)
    truth = any(sum(c) == t for k in range(len(ns) + 1) for c in combinations(ns, k))
    assert can_make(ns, t) is truth, f"wrong for {ns}, {t}"
```

:::solution
```python
def can_make(nums, target):
    ok = [True] + [False] * target       # ok[t]: some subset of the numbers seen so far sums to t
    for x in nums:
        for t in range(target, x - 1, -1):   # downwards: x used at most once
            if ok[t - x]:
                ok[t] = True
    return ok[target]
```
This is the one-row 0/1 knapsack with booleans: $S(t)$ becomes true if $t - x$ was reachable before $x$
was added. The downward loop keeps each number from being used twice (with an upward loop, `[5]` would
"make" 10). The bit-shift version from the lesson, `bits |= bits << x`, does the same thing faster.
:::
:::

:::exercise [medium] Edit distance in two rows
Write `edit_distance(a, b)` that returns the Levenshtein distance between two strings using only
$O(\min(m, n))$ extra memory: keep two rows of the table, not the whole table.

```python starter
def edit_distance(a, b):
    # your code here
    pass
```

```python tests
assert edit_distance("", "") == 0
assert edit_distance("abc", "") == 3
assert edit_distance("", "abcd") == 4
assert edit_distance("kitten", "sitting") == 3
assert edit_distance("sunday", "saturday") == 3
assert edit_distance("recieve", "receive") == 2
assert edit_distance("flaw", "lawn") == 2
assert edit_distance("intention", "execution") == 5
import random
random.seed(8)
def full(a, b):
    D = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            D[i][j] = min(D[i-1][j] + 1, D[i][j-1] + 1, D[i-1][j-1] + (a[i-1] != b[j-1]))
    return D[-1][-1]
for _ in range(200):
    a = "".join(random.choice("abc") for _ in range(random.randint(0, 8)))
    b = "".join(random.choice("abc") for _ in range(random.randint(0, 8)))
    assert edit_distance(a, b) == full(a, b), f"wrong for {a!r}, {b!r}"
    assert edit_distance(a, b) == edit_distance(b, a), "edit distance is symmetric"
```

:::hint
`prev` holds row $i - 1$ and `cur` row $i$. `cur[0] = i`. The diagonal value $D(i-1, j-1)$ is
`prev[j - 1]`, the value above is `prev[j]` and the value to the left is `cur[j - 1]`. To make the rows
as short as possible, swap the strings first so that `b` is the shorter one; the distance is symmetric.
:::

:::solution
```python
def edit_distance(a, b):
    if len(b) > len(a):
        a, b = b, a                       # make b the shorter string: rows have len(b) + 1 entries
    prev = list(range(len(b) + 1))        # row 0: D(0, j) = j
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)          # D(i, 0) = i
        for j in range(1, len(b) + 1):
            cur[j] = min(prev[j] + 1,                       # delete
                         cur[j - 1] + 1,                    # insert
                         prev[j - 1] + (a[i - 1] != b[j - 1]))  # match or substitute
        prev = cur
    return prev[-1]
```
Each entry needs only the row above and the entry to its left, so two rows of length $\min(m, n) + 1$
suffice. Swapping the strings is safe because edit distance is symmetric: reversing every edit (insert
for delete, and the reverse substitution) turns $a$ into $b$ edits into $b$ into $a$ edits of the same
number. Time is still $O(mn)$. The price of saving memory is that you can no longer trace back the
alignment; Hirschberg's algorithm recovers it with a divide-and-conquer trick.
:::
:::

:::exercise [medium] Pack the rucksack
Write `pack(items, W)` where `items` is a list of `(weight, value)` pairs with positive whole-number
weights. Return `(best, chosen)`: the largest total value of items with total weight at most `W`, each
item used at most once, and a sorted list of the **indices** of the chosen items.

```python starter
def pack(items, W):
    # your code here
    pass
```

```python tests
def check(items, W, expected):
    best, chosen = pack(items, W)
    assert best == expected, f"best value should be {expected}, got {best}"
    assert chosen == sorted(set(chosen)), "indices must be sorted, without repeats"
    assert sum(items[i][0] for i in chosen) <= W, "the chosen items are too heavy"
    assert sum(items[i][1] for i in chosen) == best, "the chosen items do not add up to best"

check([], 10, 0)
check([(10, 60), (20, 100), (30, 120)], 50, 220)
check([(5, 10)], 4, 0)
check([(1, 1), (3, 4), (4, 5), (5, 7)], 7, 9)
import random
from itertools import combinations
random.seed(6)
for _ in range(100):
    its = [(random.randint(1, 10), random.randint(0, 20)) for _ in range(random.randint(0, 8))]
    W = random.randint(0, 25)
    best = max(sum(its[i][1] for i in c)
               for k in range(len(its) + 1) for c in combinations(range(len(its)), k)
               if sum(its[i][0] for i in c) <= W)
    check(its, W, best)
```

:::hint
Use the two-dimensional table $K(i, c)$, because you need it for the traceback. Walking back from
$(n, W)$: if $K(i, c) \ne K(i-1, c)$, item $i$ was taken.
:::

:::solution
```python
def pack(items, W):
    n = len(items)
    K = [[0] * (W + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        w, v = items[i - 1]
        for c in range(W + 1):
            K[i][c] = K[i - 1][c]
            if w <= c:
                K[i][c] = max(K[i][c], v + K[i - 1][c - w])
    chosen, c = [], W
    for i in range(n, 0, -1):
        if K[i][c] != K[i - 1][c]:
            chosen.append(i - 1)
            c -= items[i - 1][0]
    return K[n][W], chosen[::-1]
```
If $K(i, c)$ differs from $K(i-1, c)$, the best value with item $i$ allowed is strictly better than
without it, so every optimal packing of items $1..i$ into $c$ uses item $i$, and the rest of the
packing is optimal for items $1..i-1$ in $c - w_i$. If they are equal, an optimal packing without item
$i$ exists, so skipping it is safe. Time and memory $O(nW)$.
:::
:::

:::exercise [medium] Show me the subsequence
Write `lis(a)` that returns one longest **strictly** increasing subsequence of the list `a`, as a list.
For an empty input return `[]`. Any longest one is accepted. $O(n^2)$ is fine.

```python starter
def lis(a):
    # your code here
    pass
```

```python tests
def is_sub(s, a):
    it = iter(a)
    return all(x in it for x in s)
def check(a, length):
    s = lis(a)
    assert len(s) == length, f"an LIS of {a} has length {length}, got {s}"
    assert all(x < y for x, y in zip(s, s[1:])), f"{s} is not strictly increasing"
    assert is_sub(s, a), f"{s} is not a subsequence of {a}"

check([], 0)
check([5], 1)
check([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9], 6)
check([5, 4, 3, 2, 1], 1)
check([2, 2, 2], 1)
check([10, 9, 2, 5, 3, 7, 101, 18], 4)
import random
from itertools import combinations
random.seed(9)
for _ in range(100):
    a = [random.randint(0, 9) for _ in range(random.randint(0, 9))]
    best = max((k for k in range(len(a) + 1) for c in combinations(a, k)
                if all(x < y for x, y in zip(c, c[1:]))), default=0)
    check(a, best)
```

:::hint
Compute $E(i)$, the LIS ending at $i$, together with `prev[i]`, the index before $i$ in such a
subsequence. Start the traceback at an index where $E$ is largest.
:::

:::solution
```python
def lis(a):
    n = len(a)
    if n == 0:
        return []
    E = [1] * n
    prev = [-1] * n
    for i in range(n):
        for j in range(i):
            if a[j] < a[i] and E[j] + 1 > E[i]:
                E[i], prev[i] = E[j] + 1, j
    i = max(range(n), key=lambda k: E[k])
    out = []
    while i != -1:
        out.append(a[i])
        i = prev[i]
    return out[::-1]
```
The subproblem "longest increasing subsequence **ending at** $i$" is what makes the recurrence
possible: to append $a_i$ you need to know the last value of the earlier subsequence. `prev` stores the
decision, and following it from the best end produces the subsequence backwards. The strict `<` makes
`[2, 2, 2]` give length 1.
:::
:::

:::exercise [hard] LIS in O(n log n)
Write `lis_length(a)` that returns the length of a longest strictly increasing subsequence in
$O(n \log n)$ time. It must handle 200,000 numbers in about a second.

```python starter
import bisect

def lis_length(a):
    # your code here
    pass
```

```python tests
assert lis_length([]) == 0
assert lis_length([3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9]) == 6
assert lis_length([2, 2, 2, 2]) == 1, "strictly increasing"
assert lis_length(list(range(1000))) == 1000
assert lis_length(list(range(1000, 0, -1))) == 1
import random
random.seed(10)
def slow(a):
    E = [1] * len(a)
    for i in range(len(a)):
        for j in range(i):
            if a[j] < a[i]:
                E[i] = max(E[i], E[j] + 1)
    return max(E, default=0)
for _ in range(200):
    a = [random.randint(0, 20) for _ in range(random.randint(0, 30))]
    assert lis_length(a) == slow(a), f"wrong for {a}"
big = [random.randint(0, 10**9) for _ in range(200000)]
assert 500 < lis_length(big) < 1200, "a random list of n numbers has an LIS of about 2 * sqrt(n)"
```

:::hint
Keep `tails`, where `tails[k]` is the smallest last value of an increasing subsequence of length
$k + 1$. For each $x$, find the first position whose value is **at least** $x$. Which of
`bisect_left` and `bisect_right` gives "at least" (and so keeps the subsequence strict)?
:::

:::solution
```python
import bisect

def lis_length(a):
    tails = []
    for x in a:
        k = bisect.bisect_left(tails, x)
        if k == len(tails):
            tails.append(x)
        else:
            tails[k] = x
    return len(tails)
```
**Invariant.** After processing a prefix, `tails[k]` is the smallest value that can end an increasing
subsequence of length $k + 1$ within that prefix, and `tails` is strictly increasing. When $x$ arrives,
the longest subsequence it can extend is the one whose best ending is the largest value **less than**
$x$, at position $k - 1$, where $k$ = `bisect_left(tails, x)` is the first position holding a value
$\ge x$. So $x$ ends a subsequence of length $k + 1$, and since $x \le$ `tails[k]`, it is the new best
ending there (or a new longest length if $k$ is past the end). `bisect_left` gives strictness: an equal
value replaces, rather than extends. Using `bisect_right` instead computes the longest **non-decreasing**
subsequence. Each step is one binary search, so the total is $O(n \log n)$.
:::
:::

:::exercise [hard] Split the treasure fairly
Two pirates want to split a pile of gold bars with whole-number weights `bars` so that the difference
between their totals is as small as possible. Every bar goes to one pirate. Write
`min_difference(bars)` that returns that smallest difference. It must handle 200 bars of weight up to
1,000 quickly.

```python starter
def min_difference(bars):
    # your code here
    pass
```

```python tests
assert min_difference([]) == 0
assert min_difference([7]) == 7
assert min_difference([1, 6, 11, 5]) == 1, "{1, 5, 6} against {11}"
assert min_difference([3, 1, 4, 2, 2]) == 0
assert min_difference([10, 20, 15, 5, 25]) == 5
import random
from itertools import combinations
random.seed(12)
for _ in range(100):
    b = [random.randint(1, 30) for _ in range(random.randint(0, 9))]
    total = sum(b)
    best = min(abs(total - 2 * sum(c)) for k in range(len(b) + 1) for c in combinations(b, k))
    assert min_difference(b) == best, f"wrong for {b}"
big = [random.randint(1, 1000) for _ in range(200)]
assert min_difference(big) in (0, 1), "with many bars a near-perfect split almost always exists"
```

:::hint
If one pirate gets a subset with total $s$, the difference is $|S - 2s|$ where $S$ is the sum of all
bars. So you need the set of all reachable subset sums: a subset-sum table up to $S$, or up to $S / 2$.
Then choose the reachable $s$ closest to $S / 2$.
:::

:::solution
```python
def min_difference(bars):
    total = sum(bars)
    reach = 1                              # bit s set <=> some subset sums to s
    for x in bars:
        reach |= reach << x
    best = total
    for s in range(total // 2 + 1):        # one pirate takes s <= total/2, the other total - s
        if reach >> s & 1:
            best = min(best, total - 2 * s)
    return best
```
The problem reduces to **subset sum**: a split is determined by the subset one pirate takes, with total
$s$, and the difference is $S - 2s$ when $s \le S/2$. So the answer is $S - 2s^*$ where $s^*$ is the
largest reachable sum not above $S / 2$. Computing reachable sums is the pseudo-polynomial $O(nS)$
subset-sum algorithm; with 200 bars of up to 1,000 the total is at most 200,000, so the bitset version
needs only 200 big-integer shifts. This is the **partition problem**, NP-complete in general, yet easy
whenever the numbers are small: a vivid example of pseudo-polynomial time.
:::
:::

:::summary
- For **two sequences**, use pairs of prefixes as subproblems and decide what happens to the **last characters**: the LCS and the edit distance both take $O(mn)$ time, and a traceback turns the table into an alignment.
- **Edit distance** (Levenshtein) allows insertion, deletion and substitution; its base cases are $D(i, 0) = i$ and $D(0, j) = j$. Two rows suffice for the distance alone. `diff` is LCS on lines.
- For **one sequence**, add "ends exactly here" to the subproblem when the recurrence must know the last element: the **LIS** is $O(n^2)$ this way, and $O(n \log n)$ with patience sorting and binary search.
- The **0/1 knapsack** uses $K(i, c)$ with the choice "take item $i$ or not", in $O(nW)$; one row suffices if the capacity loop runs **downwards**, while an **upwards** loop solves the unbounded knapsack.
- **Subset sum** and **partition** are knapsacks with booleans; a Python big integer with `bits |= bits << x` is a fast way to track reachable sums.
- $O(nW)$ is **pseudo-polynomial**: polynomial in the value of $W$ but exponential in its number of bits, which is why knapsack can be NP-hard and still easy for small weights.
:::
