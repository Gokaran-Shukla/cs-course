---
title: "Greedy algorithms"
minutes: 110
objectives:
  - "Describe the greedy strategy and recognise problems where it fails, with counterexamples"
  - "Solve interval scheduling, minimum-lateness scheduling and optimal prefix codes greedily"
  - "Prove a greedy algorithm correct with a 'greedy stays ahead' argument or an exchange argument"
  - "Implement greedy algorithms efficiently with sorting and priority queues"
---

A cashier owes you 48 pence. Without thinking, they hand over the largest coin that fits, then the
largest that fits the remainder, and so on: 20, 20, 5, 2, 1. Five coins, and with British coins
(1, 2, 5, 10, 20, 50 pence, 1 and 2 pounds) that is always the fewest possible. Now go back to
Britain before 1971, when the coins included the threepence (3d), sixpence (6d), shilling (12d),
florin (24d) and half-crown (30d). For 48d the same habit gives a half-crown, a shilling and a
sixpence: three coins, when two florins would do. Taking the best-looking step every time is called
a **greedy** strategy. Sometimes it is perfect, sometimes it is quietly wrong, and the difference
is not visible from the problem's description. This lesson teaches you to design greedy algorithms
and, above all, to **prove** when they work.

## The greedy strategy

A **greedy algorithm** builds a solution one piece at a time, and at each step makes the choice that
looks best right now, according to some simple rule, **without ever undoing a choice**. It never
looks ahead and never backtracks. That makes greedy algorithms fast and easy to write, and it makes
them dangerous: a locally best choice can rule out the globally best solution.

Here is greedy change-making, with a check against every way of paying, for two coin systems:

```python run
from itertools import combinations_with_replacement

def greedy_change(amount, coins):
    used = []
    for c in sorted(coins, reverse=True):
        while amount >= c:
            amount -= c
            used.append(c)
    return used

def fewest_coins(amount, coins, max_coins=6):
    """Brute force: try 1 coin, 2 coins, ... until some combination adds up."""
    for k in range(1, max_coins + 1):
        for combo in combinations_with_replacement(coins, k):
            if sum(combo) == amount:
                return list(combo)
    return None

uk = [1, 2, 5, 10, 20, 50, 100, 200]
old = [1, 3, 6, 12, 24, 30]                 # old pence: 1d, 3d, 6d, shilling, florin, half-crown
for coins, amount in [(uk, 48), (old, 48), ([1, 3, 4], 6)]:
    print(f"coins {coins}, amount {amount}: greedy {greedy_change(amount, coins)},"
          f" best {fewest_coins(amount, coins)}")
```

A coin system for which greedy is always optimal is called **canonical**. Most modern currencies
are canonical; $\{1, 3, 4\}$ and the old British coins are not. The general problem, with any coins,
is solved by dynamic programming in the next lesson.

So the central question for every greedy algorithm is not "does it work on my examples?" but "can I
**prove** it always gives an optimal solution?". Two proof patterns cover most cases:

* **Greedy stays ahead**: show that after each step, the greedy partial solution is at least as good
  as any other solution's corresponding partial solution, by some measure.
* **Exchange argument**: take any optimal solution and transform it, one small swap at a time, into
  the greedy solution, never making it worse. So the greedy solution is optimal too.

## Interval scheduling

You have one lecture hall and a list of requests, each with a start and finish time. Two requests
are **compatible** if they do not overlap. Choose as many mutually compatible requests as possible.
This is **interval scheduling** (also called activity selection).

Several greedy rules suggest themselves. Each picks the "best" remaining request by its rule, adds
it, discards everything that overlaps it, and repeats:

| Rule | Why it fails |
|---|---|
| Earliest start time | one very long request that starts first blocks everything |
| Shortest duration | a short request can overlap two long, compatible ones |
| Fewest conflicts | there are (more elaborate) counterexamples to this too |
| **Earliest finish time** | **always optimal** |

```text
earliest start fails:   |---------------------------------|          greedy picks 1
                          |----|  |----|  |----|  |----|             optimum is 4

shortest fails:         |---------|   |---------|                    optimum is 2
                                 |-----|                             greedy picks 1 (the short one)
```

The winning rule is intuitive once you see it: finishing as early as possible leaves the most time
for everything else.

```python run
def schedule(requests):
    """Maximum set of non-overlapping (start, finish) intervals, by earliest finish time."""
    chosen = []
    last_finish = float("-inf")
    for s, f in sorted(requests, key=lambda r: r[1]):   # by finish time
        if s >= last_finish:                             # compatible with everything chosen
            chosen.append((s, f))
            last_finish = f
    return chosen

talks = [(1, 4), (3, 5), (0, 6), (5, 7), (3, 9), (5, 9), (6, 10), (8, 11), (8, 12), (2, 14), (12, 16)]
print(schedule(talks))
```

Sorting costs $O(n \log n)$ and the scan is linear, so the whole algorithm is $O(n \log n)$. We treat
an interval that starts exactly when another finishes as compatible (`s >= last_finish`).

:::example Interval scheduling, step by step
**Problem.** Run earliest-finish-first on the eleven talks above.

**Plan.** Sort by finish time, then take each talk that starts no earlier than the last chosen
finish.

**Solution.**

1. Sorted by finish: (1,4), (3,5), (0,6), (5,7), (3,9), (5,9), (6,10), (8,11), (8,12), (2,14), (12,16).
2. Take (1,4); `last_finish = 4`.
3. (3,5) starts at 3 < 4: skip. (0,6): skip. (5,7) starts at 5 ≥ 4: **take**, `last_finish = 7`.
4. (3,9), (5,9), (6,10) all start before 7: skip. (8,11): **take**, `last_finish = 11`.
5. (8,12), (2,14) start before 11: skip. (12,16): **take**.
6. Result: (1,4), (5,7), (8,11), (12,16), four talks.

**Check.** The proof below guarantees that four is optimal. A quick sanity check: the talks (3,5),
(0,6) and (1,4) all contain the time 3.5, so any solution takes at most one of them, and similar
groups around times 6.5, 10.5 and 13 show at most four can be chosen. Here the greedy answer matches
that upper bound exactly.
:::

## Proving it: greedy stays ahead

:::theorem Earliest finish time is optimal
The earliest-finish-time algorithm returns a maximum-size set of compatible intervals.
:::

:::proof
Let the greedy algorithm choose $g_1, g_2, \dots, g_k$, in the order chosen (so by increasing finish
time), and let $o_1, o_2, \dots, o_m$ be any optimal set of compatible intervals, sorted by finish
time. Write $f(x)$ for the finish time of $x$. We must show $k \ge m$.

**Claim (greedy stays ahead):** $f(g_r) \le f(o_r)$ for every $r \le k$.

By induction on $r$. For $r = 1$, greedy chooses the interval with the earliest finish time of all,
so $f(g_1) \le f(o_1)$. Suppose $f(g_{r-1}) \le f(o_{r-1})$. The interval $o_r$ starts after $o_{r-1}$
finishes (they are compatible and sorted), so it starts after $f(o_{r-1}) \ge f(g_{r-1})$. So $o_r$
was still available, compatible with everything greedy had chosen, when greedy chose $g_r$. Greedy
picks the available interval with the earliest finish, so $f(g_r) \le f(o_r)$.

**Conclusion.** Suppose $m > k$. Then $o_{k+1}$ exists and starts after $f(o_k) \ge f(g_k)$, so it
was compatible with all of greedy's choices when greedy stopped. But greedy stops only when no
compatible interval remains. Contradiction, so $m \le k$, and greedy's solution is optimal. $\square$
:::

The shape of this proof is typical: define a measure of progress (here, the finish time of the
$r$-th chosen interval), show by induction that greedy is never behind, and conclude that it cannot
end up behind either.

## Exchange arguments: scheduling to minimise lateness

Now a different problem. You have one machine and $n$ jobs; job $j$ takes $t_j$ hours and has a
deadline $d_j$. You must run them all, one at a time, starting at time 0. If job $j$ finishes at time
$f_j$, its **lateness** is $\max(0, f_j - d_j)$. Find an order that minimises the **maximum
lateness**.

Plausible rules: shortest job first (ignores deadlines), smallest slack $d_j - t_j$ first (fails on
$t = (1, 10)$, $d = (2, 10)$: slack favours the second job, which makes the first one 9 hours late).
The correct rule is **earliest deadline first** (EDF): sort by deadline, run in that order, no idle
time. It ignores the lengths entirely, which is surprising.

:::example Earliest deadline first and its proof
**Problem.** Schedule the jobs $(t, d)$ = A $(3, 6)$, B $(2, 8)$, C $(1, 9)$, D $(4, 9)$, E $(3, 14)$,
F $(2, 15)$ to minimise the maximum lateness, and prove the method is optimal.

**Plan.** Run EDF, then prove EDF optimal with an exchange argument about **inversions**.

**Solution.**

1. Already in deadline order: A, B, C, D, E, F. Finish times: 3, 5, 6, 10, 13, 15.
2. Lateness: A 0, B 0, C 0, D $10 - 9 = 1$, E 0, F 0. Maximum lateness 1.
3. **Proof.** Say a schedule has an **inversion** if some job $i$ runs before job $j$ although
   $d_i > d_j$. EDF schedules have no inversions and no idle time, and all such schedules have the same
   maximum lateness (they differ only in the order of jobs with equal deadlines, and among those the
   last one to finish is equally late whichever it is).
4. Take an optimal schedule with no idle time (idle time never helps). If it has an inversion, it has
   one between two **adjacent** jobs: walking along the schedule, somewhere the deadline must
   decrease from one job to the next.
5. Swap two adjacent inverted jobs $i$ (first) and $j$ (second), $d_i > d_j$. Other jobs are
   unaffected. Job $j$ now finishes earlier, so its lateness does not grow. Job $i$ now finishes at
   the time $j$ used to finish, $f$, so its new lateness is $f - d_i < f - d_j$, which was $j$'s old
   lateness. So the maximum lateness does not increase.
6. Each swap removes exactly one inversion, so after finitely many swaps we reach a schedule with no
   inversions, which is an EDF schedule, and it is still optimal.

**Check.** Could anything beat 1? The four jobs A, B, C, D all have deadlines at most 9, and together
they need $3 + 2 + 1 + 4 = 10$ hours. Whichever of them finishes last finishes at time 10 or later,
so it is at least 1 late. EDF's answer meets this lower bound.
:::

That is the **exchange argument** pattern: take an optimal solution that differs from greedy's,
find a local difference (here an adjacent inversion), swap to reduce the difference without making
the solution worse, and repeat until it *is* greedy's.

## Huffman codes

Text is stored as bits. A fixed-length code gives every character the same number of bits (8 in
ASCII). If some characters are far more common than others, a **variable-length** code saves space
by giving them shorter codewords, as Morse code does with E (a single dot). To decode a stream of
bits without separators, we want a **prefix code**: no codeword is a prefix of another. A prefix code
is a binary tree: characters at the leaves, 0 for "go left" and 1 for "go right". The cost of
encoding a text is

$$
\text{cost} = \sum_{c} \text{freq}(c) \cdot \text{depth}(c),
$$

the total number of bits. **Huffman's algorithm** (David Huffman, 1952, as a student term paper)
builds an optimal tree greedily: repeatedly take the two least frequent trees, and merge them under
a new root whose frequency is their sum.

:::example Building a Huffman code
**Problem.** Find an optimal prefix code for the frequencies a:45, b:13, c:12, d:16, e:9, f:5 (per
100 characters).

**Plan.** Repeatedly merge the two smallest frequencies, recording the merges.

**Solution.**

1. Smallest are f:5 and e:9: merge into a node of weight 14.
2. Now 12 (c), 13 (b), 14, 16 (d), 45 (a). Merge c:12 and b:13 into 25.
3. Now 14, 16, 25, 45. Merge 14 and d:16 into 30.
4. Now 25, 30, 45. Merge 25 and 30 into 55.
5. Now 45, 55. Merge into the root, 100.

```text
                  (100)
                0/     \1
              a:45     (55)
                     0/     \1
                   (25)      (30)
                  0/  \1    0/   \1
               c:12  b:13  (14)   d:16
                          0/  \1
                        f:5   e:9
```

Codewords: a = 0, c = 100, b = 101, d = 111, f = 1100, e = 1101.

**Check.** Cost $= 45 \cdot 1 + 12 \cdot 3 + 13 \cdot 3 + 16 \cdot 3 + 5 \cdot 4 + 9 \cdot 4 = 224$
bits per 100 characters, against 300 for a fixed 3-bit code. A useful shortcut: the cost equals the
**sum of all the merge weights**, $14 + 25 + 30 + 55 + 100 = 224$, because each merge adds one bit to
every character beneath it.
:::

A priority queue (a binary heap, dsa-230 lesson 5) makes each "take the two smallest" step cost
$O(\log n)$, so Huffman runs in $O(n \log n)$ for $n$ characters:

```python run
import heapq
from collections import Counter

def huffman(freq):
    """Return {symbol: codeword} for a dict of frequencies (at least two symbols)."""
    # heap entries: (weight, tie-breaker, tree); a tree is a symbol or a (left, right) pair
    heap = [(w, i, sym) for i, (sym, w) in enumerate(freq.items())]
    heapq.heapify(heap)
    count = len(heap)
    while len(heap) > 1:
        w1, _, t1 = heapq.heappop(heap)
        w2, _, t2 = heapq.heappop(heap)
        heapq.heappush(heap, (w1 + w2, count, (t1, t2)))
        count += 1
    codes = {}
    def walk(tree, prefix):
        if isinstance(tree, tuple):
            walk(tree[0], prefix + "0")
            walk(tree[1], prefix + "1")
        else:
            codes[tree] = prefix
    walk(heap[0][2], "")
    return codes

text = "she sells sea shells by the sea shore"
freq = Counter(text)
codes = huffman(freq)
for sym in sorted(codes, key=lambda s: (len(codes[s]), s)):
    print(repr(sym), freq[sym], codes[sym])
bits = sum(freq[s] * len(codes[s]) for s in freq)
print(f"Huffman: {bits} bits;  fixed-length: {len(text) * 4} bits (4 bits for {len(freq)} symbols)")
```

The tie-breaker number in each heap entry stops Python from ever comparing two trees directly when
weights are equal. Different tie-breaks give different trees, all with the same optimal cost.

**Why Huffman is optimal** (sketch of the exchange argument). First, there is an optimal tree in
which the two least frequent symbols $x$ and $y$ are siblings at the deepest level: take any optimal
tree, and swap $x$ and $y$ with the two siblings at the deepest level; moving a less frequent symbol
deeper and a more frequent one shallower cannot increase the cost. Second, if we merge $x$ and $y$
into one symbol $z$ of frequency $f_x + f_y$, any tree $T'$ for the smaller alphabet becomes a tree
$T$ for the original by splitting $z$ into two leaves, and $\text{cost}(T) = \text{cost}(T') + f_x + f_y$.
So an optimal tree for the smaller problem gives an optimal tree for the original, and induction on
the alphabet size finishes the proof.

## When greedy fails, and why

Change-making with non-canonical coins was our first failure. The **knapsack problem** is the most
instructive. A thief with a bag that holds weight $W$ faces items with weights $w_i$ and values
$v_i$.

* In the **fractional knapsack**, the thief may take any fraction of an item (gold dust, not gold
  bars). Greedy by **value per unit weight** is optimal: take the densest item first, as much as fits,
  then the next. An exchange argument proves it: any solution that holds some lower-density material
  while denser material is left behind can swap a little of one for the other and gain.
* In the **0/1 knapsack**, each item is taken whole or not at all. Greedy by density fails.

```python run
def greedy_01(items, W):
    """Greedy by value density for the 0/1 knapsack (NOT optimal in general)."""
    total_w = total_v = 0
    for w, v in sorted(items, key=lambda it: it[1] / it[0], reverse=True):
        if total_w + w <= W:
            total_w += w
            total_v += v
    return total_v

items = [(10, 60), (20, 100), (30, 120)]     # (weight, value); densities 6, 5, 4
print("greedy 0/1 value:", greedy_01(items, 50))
print("best 0/1 value:  ", max(100 + 120, 60 + 100, 60 + 120))   # the pairs that fit
```

Greedy takes the 10 and the 20, then the 30 no longer fits: value 160. Taking the 20 and the 30 gives
220. The exchange argument breaks down because you cannot swap "a little" of an indivisible item. The
0/1 knapsack needs dynamic programming (lesson 6), and in its general form it is NP-hard, so no fast
algorithm is expected to exist at all.

:::aside Matroids: why some greedy algorithms work
There is a beautiful general theory. A **matroid** is a family of "independent" subsets of a set
that is closed under taking subsets and has an **exchange property**: if $A$ and $B$ are independent
and $|A| < |B|$, some element of $B$ can be added to $A$ keeping it independent. Rado and Edmonds
proved that the greedy algorithm "repeatedly add the heaviest element that keeps the set
independent" finds a maximum-weight independent set for every choice of weights **exactly when** the
family is a matroid. Kruskal's minimum spanning tree algorithm, which you will meet in dsa-232, is
greedy on the graphic matroid (sets of edges with no cycle). Interval scheduling is not a matroid
problem, which is why it needed its own proof.
:::

:::warning Common mistakes
1. **Trusting examples instead of proofs.** A greedy rule that works on five examples can still be
   wrong. Before coding, try hard to find a counterexample, especially small ones with 2 or 3 items.
2. **Sorting by the wrong key.** Earliest *start* and shortest *duration* look as reasonable as
   earliest *finish*. Each rule needs its own proof or counterexample.
3. **"Proving" greedy correct by showing the first choice is good.** The proof must cover every
   step, which is why it is an induction ("stays ahead") or a sequence of exchanges.
4. **Confusing the fractional and 0/1 versions.** Greedy by density solves the fractional knapsack,
   not the 0/1 knapsack.
5. **Recomputing the best choice from scratch at every step.** Scanning all items to find the minimum
   each time makes Huffman $\Theta(n^2)$. Sort once, or use a heap.
6. **Comparing incomparable things in a heap.** Pushing `(weight, tree)` makes Python compare trees
   when weights tie, which raises a `TypeError` for tuples mixed with strings. Add a tie-breaking
   counter.
:::

:::quiz Quick check
- q: "Requests (0, 10), (1, 3), (4, 6), (7, 9) are given as (start, finish). How many does the earliest-start-time rule choose, and how many is optimal?"
  options: ["1 and 3", "3 and 3", "1 and 1", "4 and 4"]
  answer: A
  solution: |
    1. Earliest start picks (0, 10) first, which overlaps all the others: it ends with **1** request.
    2. The three short requests (1, 3), (4, 6), (7, 9) are mutually compatible, so **3** is achievable; and 4 is impossible because (0, 10) overlaps the rest.
    3. Earliest finish would pick (1, 3), (4, 6), (7, 9): optimal. So the answer is **A**.
- q: "In the 'greedy stays ahead' proof for interval scheduling, what is shown by induction?"
  options:
    - "The $r$-th interval chosen by greedy finishes no later than the $r$-th interval of any optimal solution"
    - "Greedy's $r$-th interval starts no later than the optimum's $r$-th interval"
    - "Greedy's intervals are shorter than the optimum's"
    - "Greedy chooses the same intervals as the optimum"
  answer: A
  solution: |
    1. The measure of progress is the finish time of the $r$-th chosen interval: $f(g_r) \le f(o_r)$.
    2. That leaves greedy at least as much room as the optimum after each step, which gives the contradiction if the optimum had more intervals: **A**.
    3. Start times (B) and lengths (C) are not what the argument controls. D is false: there can be many different optimal solutions, and greedy finds just one.
- q: "Which problems does a simple greedy rule solve optimally? Select all that apply."
  type: multi
  options:
    - "Fractional knapsack, taking items by value per unit weight"
    - "0/1 knapsack, taking items by value per unit weight"
    - "Making change with coins {1, 3, 4}, largest coin first"
    - "Minimising maximum lateness, earliest deadline first"
  answer: [A, D]
  solution: |
    1. A is optimal: an exchange argument swaps lower-density material for higher-density material.
    2. B fails: weights 10, 20, 30 with values 60, 100, 120 and capacity 50 give greedy 160 but optimum 220.
    3. C fails: for 6, greedy gives 4 + 1 + 1 but 3 + 3 uses two coins.
    4. D is optimal by the adjacent-inversion exchange argument.
    5. So **A and D**.
- q: "Huffman's algorithm on frequencies 1, 1, 2, 4 produces a code whose total cost (sum of frequency times codeword length) is:"
  options: ["8", "14", "16", "6"]
  answer: B
  solution: |
    1. Merge 1 and 1 into 2. Now 2, 2, 4.
    2. Merge 2 and 2 into 4. Now 4, 4.
    3. Merge into 8.
    4. The cost is the sum of merge weights: $2 + 4 + 8 = 14$: **B**. (Codeword lengths 3, 3, 2, 1: $1\cdot3 + 1\cdot3 + 2\cdot2 + 4\cdot1 = 14$.)
    5. A fixed 2-bit code would cost $8 \cdot 2 = 16$ (C), which Huffman beats. 8 and 6 are too small: each character needs at least one bit, so the cost is at least 8, and 8 would need every codeword to have length 1, impossible for four symbols.
:::

## Exercises

:::exercise [easy] Greedy change and its failure
Write `greedy_change(amount, coins)` that returns the list of coins chosen by the largest-first rule
(largest coins first in the list). Then set `counterexample` to the **smallest** amount for which
greedy uses more coins than necessary with coins `[1, 3, 4]`.

```python starter
def greedy_change(amount, coins):
    # your code here
    pass

counterexample = None   # replace with the smallest bad amount for [1, 3, 4]
```

```python tests
assert greedy_change(48, [1, 2, 5, 10, 20, 50]) == [20, 20, 5, 2, 1]
assert greedy_change(0, [1, 2]) == []
assert greedy_change(6, [4, 1, 3]) == [4, 1, 1], "coins may be given in any order"
assert counterexample == 6, "for 1..5 greedy is optimal with [1, 3, 4]; check 6"
```

:::solution
```python
def greedy_change(amount, coins):
    used = []
    for c in sorted(coins, reverse=True):
        while amount >= c:
            amount -= c
            used.append(c)
    return used

counterexample = 6
```
For amounts 1 to 5 greedy gives 1, 1+1, 3, 4, 4+1, all optimal. For 6 it gives 4+1+1 (three
coins) but 3+3 uses two. Note that the 4 is not "wrong" in isolation: the problem is that once
taken, it cannot be undone, and the remainder 2 is awkward with these coins.
:::
:::

:::exercise [easy] Count the talks
Write `max_talks(requests)` that returns the **number** of talks in a largest set of non-overlapping
`(start, finish)` requests. A talk may start exactly when another finishes.

```python starter
def max_talks(requests):
    # your code here
    pass
```

```python tests
assert max_talks([]) == 0
assert max_talks([(0, 10), (1, 3), (4, 6), (7, 9)]) == 3
assert max_talks([(1, 2), (2, 3), (3, 4)]) == 3, "touching intervals are compatible"
assert max_talks([(1, 4), (3, 5), (0, 6), (5, 7), (3, 9), (5, 9), (6, 10), (8, 11), (8, 12), (2, 14), (12, 16)]) == 4
import random, itertools
random.seed(1)
for _ in range(100):
    reqs = []
    for _ in range(random.randint(0, 7)):
        s = random.randint(0, 10)
        reqs.append((s, s + random.randint(1, 5)))
    best = 0
    for k in range(len(reqs) + 1):
        for combo in itertools.combinations(sorted(reqs), k):
            if all(combo[i][1] <= combo[i + 1][0] for i in range(len(combo) - 1)):
                best = max(best, k)
    assert max_talks(reqs) == best, f"wrong for {reqs}"
```

:::solution
```python
def max_talks(requests):
    count, last = 0, float("-inf")
    for s, f in sorted(requests, key=lambda r: r[1]):
        if s >= last:
            count += 1
            last = f
    return count
```
Earliest finish first, as proved in the lesson. The tests compare it with brute force over all
subsets of up to 7 random intervals, which is a good habit whenever you write a greedy algorithm:
the brute force is slow but obviously correct.
:::
:::

:::exercise [medium] How many lecture halls?
All the requests must now be scheduled, using as few halls as possible; requests in the same hall
must not overlap (touching is fine). Write `min_halls(requests)` that returns the minimum number of
halls. Process requests by start time and keep a heap of the finish times of the halls in use.

```python starter
import heapq

def min_halls(requests):
    # your code here
    pass
```

```python tests
assert min_halls([]) == 0
assert min_halls([(0, 3)]) == 1
assert min_halls([(0, 3), (3, 6)]) == 1, "touching requests can share a hall"
assert min_halls([(0, 3), (1, 4), (2, 5)]) == 3
assert min_halls([(9, 10), (9, 12), (9, 10), (11, 12), (11, 14), (13, 14), (13, 15), (14, 16), (15, 16), (15, 16)]) == 3
import random
random.seed(4)
for _ in range(200):
    reqs = []
    for _ in range(random.randint(0, 12)):
        s = random.randint(0, 20)
        reqs.append((s, s + random.randint(1, 6)))
    depth = max([sum(1 for s, f in reqs if s <= t < f) for t in range(30)], default=0)
    assert min_halls(reqs) == depth, f"wrong for {reqs}"
```

:::hint
Sort by start time. For each request, if the hall that frees up earliest (the heap's minimum) is
free by this request's start, reuse it: pop that finish time. Either way, push this request's finish
time. The answer is the largest the heap ever gets.
:::

:::solution
```python
import heapq

def min_halls(requests):
    finishes = []                        # finish times of halls currently in use
    best = 0
    for s, f in sorted(requests):
        if finishes and finishes[0] <= s:
            heapq.heappop(finishes)      # reuse the hall that frees up earliest
        heapq.heappush(finishes, f)
        best = max(best, len(finishes))
    return best
```
**Why it is optimal.** Define the **depth** of the requests as the largest number of them that
contain a common point in time. Any schedule needs at least that many halls. The greedy algorithm
opens a new hall only when every hall in use is busy at time $s$, that is, when $s$ lies inside
that many requests plus the new one; so it never uses more halls than the depth. A lower bound that
the algorithm meets proves optimality: a third proof pattern for greedy algorithms. The tests check
exactly this, by computing the depth directly.
:::
:::

:::exercise [medium] Fractional knapsack
Write `fractional_knapsack(items, capacity)` where `items` is a list of `(weight, value)` pairs with
positive weights. Return the maximum total value when you may take any fraction of each item.

```python starter
def fractional_knapsack(items, capacity):
    # your code here
    pass
```

```python tests
assert abs(fractional_knapsack([(10, 60), (20, 100), (30, 120)], 50) - 240) < 1e-9
assert fractional_knapsack([], 10) == 0
assert abs(fractional_knapsack([(5, 10)], 2) - 4) < 1e-9, "take 2/5 of the item"
assert abs(fractional_knapsack([(1, 1), (2, 10)], 100) - 11) < 1e-9, "everything fits"
assert fractional_knapsack([(3, 9)], 0) == 0
```

:::hint
Sort by `value / weight`, largest first. Take whole items while they fit; take the fitting fraction
of the first one that does not, and stop.
:::

:::solution
```python
def fractional_knapsack(items, capacity):
    total = 0
    for w, v in sorted(items, key=lambda it: it[1] / it[0], reverse=True):
        if capacity <= 0:
            break
        take = min(w, capacity)
        total += v * take / w
        capacity -= take
    return total
```
For the example: densities 6, 5, 4. Take all of the first (10 kg, 60), all of the second (20 kg,
100), then 20 of the 30 kg of the third ($\frac{20}{30} \cdot 120 = 80$): 240. **Exchange
argument:** if an optimal solution left some of a denser item behind while carrying some of a less
dense one, replacing a small weight $\varepsilon$ of the less dense material by the denser one would
increase the value; so an optimal solution fills up in density order, which is what greedy does.
:::
:::

:::exercise [medium] Stab the intervals
A set of points **stabs** a set of intervals if every interval $[s, f]$ (closed) contains at least
one of the points. Write `stab(intervals)` that returns a smallest list of stabbing points. Then
explain why your rule is optimal.

```python starter
def stab(intervals):
    # your code here
    pass
```

```python tests
def ok(points, intervals):
    return all(any(s <= p <= f for p in points) for s, f in intervals)
assert stab([]) == []
iv = [(1, 4), (2, 5), (6, 8), (7, 9), (3, 3)]
pts = stab(iv)
assert ok(pts, iv) and len(pts) == 2, f"{pts} should stab everything with 2 points"
import random, itertools
random.seed(8)
for _ in range(150):
    iv = []
    for _ in range(random.randint(1, 6)):
        s = random.randint(0, 12)
        iv.append((s, s + random.randint(0, 4)))
    pts = stab(iv)
    assert ok(pts, iv), f"{pts} misses an interval of {iv}"
    ends = sorted({f for _, f in iv})
    best = next(k for k in range(1, len(iv) + 1) if any(ok(c, iv) for c in itertools.combinations(ends, k)))
    assert len(pts) == best, f"{iv}: used {len(pts)} points, {best} suffice"
```

:::hint
Sort by finish point. The interval that finishes first must be stabbed somewhere in it; placing the
point as far right as possible, at its finish, can only help the others.
:::

:::solution
```python
def stab(intervals):
    points = []
    for s, f in sorted(intervals, key=lambda iv: iv[1]):
        if not points or s > points[-1]:     # not yet stabbed by the last point
            points.append(f)
    return points
```
**Optimality (greedy stays ahead).** The intervals the algorithm uses to place its points are
pairwise disjoint: each one starts after the previous point, which is the previous chosen interval's
finish. Disjoint intervals need different points, so any stabbing set has at least as many points as
greedy chose. That is the same "meet a lower bound" pattern as the lecture halls. Notice that this
problem and interval scheduling are two sides of one coin: the maximum number of disjoint intervals
equals the minimum number of stabbing points.
:::
:::

:::exercise [hard] Total cost of a Huffman code
Write `huffman_cost(freqs)` that returns the minimum total number of bits, $\sum_c f_c \cdot
\text{depth}(c)$, over all prefix codes for the given list of positive frequencies. A single symbol
costs 0 (its codeword can be empty). Do not build the tree: use the fact that the cost is the sum of
the merge weights.

```python starter
import heapq

def huffman_cost(freqs):
    # your code here
    pass
```

```python tests
assert huffman_cost([45, 13, 12, 16, 9, 5]) == 224
assert huffman_cost([1, 1, 2, 4]) == 14
assert huffman_cost([7]) == 0
assert huffman_cost([5, 5]) == 10
assert huffman_cost([1] * 8) == 24, "eight equal frequencies: a complete tree of depth 3"
assert huffman_cost([1, 2, 4, 8, 16]) == 1 + 2 + 4 + 8 + 16 + (1 + 2) + (3 + 4) + (7 + 8) + (15 + 16) - 31
```

:::hint
Heapify the frequencies. While more than one remains, pop two, add their sum to the running cost, and
push the sum back.
:::

:::solution
```python
import heapq

def huffman_cost(freqs):
    heap = list(freqs)
    heapq.heapify(heap)
    cost = 0
    while len(heap) > 1:
        a = heapq.heappop(heap)
        b = heapq.heappop(heap)
        cost += a + b
        heapq.heappush(heap, a + b)
    return cost
```
**Why the merge weights add up to the cost.** Each merge creates an internal node whose weight is
the total frequency of the leaves below it. A leaf at depth $k$ lies below exactly $k$ internal
nodes, so its frequency is counted $k$ times in the sum of internal weights, which is exactly its
contribution $f_c \cdot k$ to the cost. For frequencies $1, 2, 4, 8, 16$ the merges are 3, 7, 15, 31,
total 56, a maximally lopsided tree. The test's odd-looking expression also equals 56.
:::
:::

:::exercise [hard] Weighted completion time
Jobs have lengths $t_j$ and weights $w_j$ (importance). Running them one after another from time 0,
job $j$ finishes at $C_j$. Find an order that minimises $\sum_j w_j C_j$. Write
`best_order(jobs)` that takes a list of `(t, w)` pairs and returns the jobs in an optimal order, and
prove your rule with an exchange argument.

```python starter
def best_order(jobs):
    # your code here
    pass
```

```python tests
import itertools, random
def total(order):
    time = cost = 0
    for t, w in order:
        time += t
        cost += w * time
    return cost
assert best_order([]) == []
assert total(best_order([(3, 1), (1, 1), (2, 1)])) == 10, "equal weights: shortest first"
assert total(best_order([(1, 1), (3, 10)])) == 34, "the important job goes first despite being longer"
random.seed(12)
for _ in range(200):
    jobs = [(random.randint(1, 6), random.randint(1, 6)) for _ in range(random.randint(1, 6))]
    out = best_order(jobs)
    assert sorted(out) == sorted(jobs), "return the same jobs, reordered"
    assert total(out) == min(total(p) for p in itertools.permutations(jobs)), f"not optimal for {jobs}"
```

:::hint
Look at two **adjacent** jobs $i$ then $j$. Swapping them changes only their own two completion
times. Work out the change in $w_iC_i + w_jC_j$ and find when the swap helps. The answer is a ratio.
:::

:::solution
```python
def best_order(jobs):
    return sorted(jobs, key=lambda job: job[0] / job[1])      # smallest t/w first
```
**Proof (Smith's rule, 1956).** Suppose $i$ runs immediately before $j$, starting at time $T$.
Then $w_iC_i + w_jC_j = w_i(T + t_i) + w_j(T + t_i + t_j)$. After swapping, it is
$w_j(T + t_j) + w_i(T + t_j + t_i)$. All other jobs are unaffected. The difference
(before minus after) is $w_j t_i - w_i t_j$, which is positive exactly when $t_i / w_i > t_j / w_j$.
So in any order with an adjacent pair where the larger ratio $t/w$ comes first, swapping that pair
does not increase the cost (it decreases strictly, or stays equal on a tie). Repeating removes all
such inversions and reaches the sorted order, so sorting by $t/w$ is optimal. With equal weights
this becomes **shortest job first**.
:::
:::

:::summary
- A **greedy algorithm** builds a solution step by step, always taking the choice that looks best now and never undoing it. It is fast and simple, and often wrong: always look for small counterexamples.
- **Interval scheduling**: earliest finish time is optimal; earliest start and shortest duration are not. Proof by **greedy stays ahead**: the $r$-th greedy interval finishes no later than the $r$-th interval of any optimal solution.
- **Minimising maximum lateness**: earliest deadline first, proved by an **exchange argument** that swaps adjacent inversions without making things worse.
- A third pattern: show greedy meets a **lower bound** that every solution must respect (lecture halls and depth, stabbing points and disjoint intervals).
- **Huffman's algorithm** merges the two least frequent trees with a heap, in $O(n \log n)$, giving an optimal prefix code; the cost is the sum of the merge weights.
- Greedy by density solves the **fractional** knapsack but not the **0/1** knapsack, which needs dynamic programming. The theory of **matroids** explains exactly when the simple greedy rule is optimal.
:::
