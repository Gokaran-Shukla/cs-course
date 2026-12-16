---
title: "Lower bounds and linear-time sorting"
minutes: 100
objectives:
  - "Model a comparison-based algorithm as a decision tree"
  - "Prove that every comparison sort needs $\\Omega(n \\log n)$ comparisons in the worst case, and on average"
  - "Use counting and adversary arguments to prove simple lower bounds"
  - "Implement counting sort, radix sort and bucket sort, and explain why they escape the lower bound"
---

Merge sort makes about $n \log_2 n$ comparisons. Quicksort makes about $1.39\, n \log_2 n$ on
average. Decades of clever people have invented dozens of other sorting algorithms, and none of the
general-purpose ones beats $n \log n$. Is that a failure of imagination, or a law of nature? This
lesson proves it is a law: **no** algorithm that sorts by comparing elements can do better, however
clever, on any computer that will ever be built. And then, in the same lesson, you will sort a
million exam marks in linear time. Both statements are true. Understanding why they do not
contradict each other is understanding what a lower bound really says.

## Upper bounds, lower bounds and models

So far every result in this module has been an **upper bound**: an algorithm, together with a proof
that it uses at most so many steps. "Merge sort sorts in $O(n \log n)$" is an upper bound on the
**complexity of sorting**, the cost of the best possible algorithm. A **lower bound** goes the other
way: a proof that *every* algorithm for the problem must use at least so many steps. That is much
harder, because you must argue about algorithms nobody has invented yet.

To make "every algorithm" precise, we fix a **model of computation**: a statement of which
operations an algorithm may use and what each costs. In the **comparison model**, an algorithm may
learn about its input only by comparing two input elements (`a[i] < a[j]`, `a[i] == a[j]`, and so
on), and we count only comparisons. Moving data, arithmetic on indices and anything else are free.
Insertion sort, selection sort, merge sort, quicksort, heapsort and Python's Timsort are all
**comparison sorts**: they would work unchanged on any data with a `<`, such as strings or
dates, because they never look inside the elements.

A lower bound proved in this model is strong, since we let the algorithm do everything else for
free, but it covers only algorithms that play by the model's rules. Keep that in mind; it is the
key to the second half of the lesson.

## Decision trees

Fix the input size $n$. A comparison sort's behaviour on inputs of that size can be drawn as a
**decision tree**: a binary tree in which each internal node is a comparison such as $a_1 < a_2$,
the two branches are its two possible answers, and each **leaf** is the final output, which we can
describe as the permutation that puts the input in order. Running the algorithm on one input is one
path from the root to a leaf, and the number of comparisons it makes is the **depth** of that leaf.

:::example The decision tree of insertion sort for three elements
**Problem.** Draw the decision tree of insertion sort on three distinct elements $a, b, c$, and find
its worst-case and average number of comparisons.

**Plan.** Follow the algorithm: insert $b$ (compare with $a$), then insert $c$ (compare with the
larger, then possibly the smaller).

**Solution.**

```text
                         a < b ?
                yes /                \ no
             b < c ?                   a < c ?
          yes /    \ no             yes /    \ no
     [a b c]      a < c ?        [b a c]     b < c ?
               yes /   \ no               yes /   \ no
          [a c b]     [c a b]        [b c a]     [c b a]
```

1. Each internal node is one comparison; the leaves list the elements in sorted order.
2. There are $3! = 6$ leaves, one for each possible order of the input.
3. Two leaves are at depth 2 and four at depth 3. Worst case: 3 comparisons. Average over the six
   equally likely orders: $(2 + 2 + 3 + 3 + 3 + 3)/6 = 16/6 \approx 2.67$.

**Check.** A binary tree of depth 2 has at most 4 leaves, fewer than the 6 orders, so **no**
algorithm can sort 3 elements with 2 comparisons in the worst case. Insertion sort's 3 is optimal.
:::

Two facts make decision trees powerful:

1. **Every possible output needs a leaf.** A correct sort must be able to produce each of the $n!$
   orderings of $n$ distinct elements, and two inputs that reach the same leaf get the same
   rearrangement, so the tree has at least $n!$ reachable leaves.
2. **A binary tree of height $h$ has at most $2^h$ leaves.** Each level at most doubles the number
   of nodes.

## The $\Omega(n \log n)$ lower bound

:::theorem The comparison-sorting lower bound
Every comparison sort makes at least $\lceil \log_2 (n!) \rceil$ comparisons in the worst case on
some input of $n$ distinct elements, and $\log_2 (n!) = \Theta(n \log n)$.
:::

:::proof
Let $h$ be the height of the decision tree, which is the worst-case number of comparisons. By the
two facts above, $2^h \ge \text{leaves} \ge n!$, so $h \ge \log_2(n!)$, and since $h$ is a whole
number, $h \ge \lceil \log_2 (n!) \rceil$.

For the growth rate, keep only the largest half of the factors of $n!$: each of the $n/2$ factors
$n, n-1, \dots, n/2$ is at least $n/2$, so
$$
n! \ge \left(\frac n2\right)^{n/2}
\quad\Longrightarrow\quad
\log_2 (n!) \ge \frac n2 \log_2 \frac n2 = \Omega(n \log n).
$$
In the other direction $n! \le n^n$ gives $\log_2(n!) \le n \log_2 n$. $\square$
:::

**Stirling's formula** gives the precise constant: $\log_2(n!) = n\log_2 n - n \log_2 e + O(\log n)
\approx n \log_2 n - 1.44\,n$. So merge sort, at about $n \log_2 n$ comparisons, is within a
lower-order term of optimal. Compare the bound with real algorithms:

```python run
import math
from itertools import permutations

def ceil_log2_factorial(n):
    return (math.factorial(n) - 1).bit_length()     # exact ceil(log2(n!)) with integers

def merge_sort_count(a):
    """Return (sorted list, comparisons made)."""
    if len(a) <= 1:
        return list(a), 0
    mid = len(a) // 2
    left, x = merge_sort_count(a[:mid])
    right, y = merge_sort_count(a[mid:])
    out, i, j, c = [], 0, 0, 0
    while i < len(left) and j < len(right):
        c += 1
        if left[i] <= right[j]:
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:], x + y + c

print(" n   lower bound   merge sort worst   merge sort average")
for n in range(2, 9):
    counts = [merge_sort_count(p)[1] for p in permutations(range(n))]
    print(f"{n:2} {ceil_log2_factorial(n):10} {max(counts):14} {sum(counts) / len(counts):18.2f}")
```

For each $n$ the program runs merge sort on **all** $n!$ orderings. Its worst case is never below
the bound (it cannot be) and sits close to it. For $n = 5$ the bound is 7 but merge sort needs 8;
a cleverer method, **merge insertion** (Ford and Johnson, 1959), does sort any 5 elements in 7
comparisons, and comes within a few comparisons of the bound for small $n$ generally. Lower bounds
like this one are often called **information-theoretic**: each yes/no comparison yields at most one
bit of information, and identifying one ordering out of $n!$ requires $\log_2(n!)$ bits.

**The average case is no better.** In a binary tree with $L$ leaves, the average depth of a leaf is
at least $\log_2 L$ (a balanced tree is best, and unbalancing it only pushes leaves deeper). With
$L \ge n!$, even the *average* number of comparisons over all input orders is at least
$\log_2(n!)$. Randomised quicksort cannot escape either: for each fixed sequence of coin flips it is
a deterministic comparison sort, so averaging over flips cannot drop below $\log_2(n!)$.

:::note What the bound does not say
It does not say sorting takes $\Omega(n \log n)$ *time* in every possible sense. It says that
algorithms that get their information from pairwise comparisons need that many comparisons. An
algorithm that looks inside the keys, for example using a key's value as an array index, is outside
the model, and the theorem says nothing about it.
:::

## Other lower bounds: counting and adversaries

Counting leaves is one technique. A second is the **adversary argument**: imagine an adversary who
answers the algorithm's comparisons, choosing each answer to keep the algorithm in the dark as long
as possible, while staying consistent with some input. If the adversary can keep going for $k$
comparisons, every algorithm needs more than $k$.

:::example Finding the maximum needs $n - 1$ comparisons
**Problem.** Prove that every comparison-based algorithm for finding the largest of $n$ distinct
elements makes at least $n - 1$ comparisons in the worst case. (The obvious loop makes exactly
$n - 1$, so it is optimal.)

**Plan.** Think of each comparison as a match with a winner (the larger) and a loser. Show that an
algorithm that stops too early can be fooled.

**Solution.**

1. Suppose the algorithm announces that $a_m$ is the maximum. Every other element $a_i$ must have
   **lost** at least one comparison.
2. Why? If some $a_i \ne a_m$ never lost, then no comparison involving $a_i$ ever came out against
   it. Change the input by making $a_i$ larger than everything (say, the old maximum plus one):
   every comparison the algorithm made still has the same answer, because $a_i$ won all of its
   matches before and still wins them now. So the algorithm makes the same moves and announces
   $a_m$ again, which is now wrong.
3. Each comparison has exactly one loser, and $n - 1$ elements each need at least one loss. So at
   least $n - 1$ comparisons.

**Check.** The decision-tree method gives only $\lceil \log_2 n \rceil$ here (there are $n$ possible
answers), a much weaker bound. Different problems need different lower-bound techniques, and the
strongest available bound is the one that matters.
:::

The same style of argument shows that finding **both** the minimum and the maximum needs
$\lceil 3n/2 \rceil - 2$ comparisons, which is achieved by comparing elements in pairs (an
exercise below). And the decision-tree method shows that binary search, at
$\lceil \log_2(n+1) \rceil$ probes, is optimal for searching a sorted list: there are $n + 1$
possible answers ("found at position $i$" or "not present", and more if you want the insertion
point), and each three-way comparison can at best split the remaining possibilities evenly.

:::aside Lower bounds by reduction
Once you know one problem is hard, others follow. **Element distinctness** (are all $n$ numbers
different?) needs $\Omega(n \log n)$ comparisons; the proof (Ben-Or, 1983) uses a stronger
decision-tree model that also allows arithmetic. Many geometric problems inherit this bound: for
instance, if you could find the closest pair of points on a line in $o(n \log n)$ time, you could
test distinctness by checking whether the closest distance is 0. This technique, proving a problem
hard by showing that a fast algorithm for it would give a fast algorithm for a known hard problem,
is a **reduction**, and it is the central tool of complexity theory and NP-completeness.
:::

## Counting sort

Now the escape. Suppose the keys are small whole numbers: exam marks from 0 to 100, ages, bytes from
0 to 255. Then you do not need comparisons at all. **Counting sort** with keys in
$\{0, 1, \dots, k-1\}$:

1. **Count** how many times each key occurs, in an array `count` of length $k$.
2. Turn the counts into **starting positions** with prefix sums: key $v$'s block starts after all
   the smaller keys, at position `count[0] + ... + count[v-1]`.
3. **Place** each element at its key's next free position, scanning the input from left to right.

```python run
def counting_sort(a, k, key=lambda x: x):
    """Stable sort of a by key(x), where every key is an int in range(k)."""
    count = [0] * k
    for x in a:                          # 1. count each key
        count[key(x)] += 1
    start, total = [0] * k, 0
    for v in range(k):                   # 2. prefix sums: where each key's block starts
        start[v] = total
        total += count[v]
    out = [None] * len(a)
    for x in a:                          # 3. place, left to right (keeps equal keys in order)
        out[start[key(x)]] = x
        start[key(x)] += 1
    return out

marks = [("Reem", 72), ("Ghaith", 95), ("Omar", 72), ("Lina", 60), ("Sara", 95)]
print(counting_sort(marks, 101, key=lambda r: r[1]))
```

It makes **no comparisons between elements** and takes $\Theta(n + k)$ time and $\Theta(n + k)$
space: linear when $k = O(n)$. It is not a counterexample to the lower bound; it is outside the
comparison model, because `count[key(x)]` uses the key's *value* as an address, a $k$-way branch in
one step rather than a two-way comparison.

Placing elements left to right into increasing positions makes counting sort **stable**: records
with equal marks come out in input order ("Reem" before "Omar"). That property is not a nicety;
the next algorithm depends on it.

When $k$ is huge compared with $n$ (sorting 1,000 phone numbers by counting through $10^{10}$
possible values), counting sort is hopeless. Radix sort fixes that.

## Radix sort and bucket sort

**Radix sort** sorts numbers digit by digit. The surprising, correct way is to start with the
**least significant** digit (**LSD radix sort**): stable-sort by the last digit, then stable-sort by
the second-last digit, and so on, finishing with the most significant.

:::example LSD radix sort by hand
**Problem.** Radix-sort `[329, 457, 657, 839, 436, 720, 355]` in base 10.

**Plan.** Three stable passes, by units, tens and hundreds digit.

**Solution.**

```text
input    by units   by tens    by hundreds
 329       720        720        329
 457       355        329        355
 657       436        436        436
 839       457        839        457
 436       657        355        657
 720       329        457        720
 355       839        657        839
```

1. By units: 720 (0), 355 (5), 436 (6), 457 and 657 (7, in input order), 329 and 839 (9).
2. By tens: 720 and 329 both have tens digit 2, and stay in the order of the previous pass; and so on.
3. By hundreds: the final order is sorted.

**Check.** Why does it work? After pass $i$, the numbers are sorted by their last $i$ digits. In
pass $i + 1$, numbers with different digit $i + 1$ are put in the right order by that digit; numbers
with the same digit $i + 1$ keep the previous pass's order (stability), which was sorted by the last
$i$ digits. So they end up sorted by the last $i + 1$ digits. That induction fails without stability.
:::

```python run
import random, time

def radix_sort(a, base=256):
    """Sort non-negative integers with LSD radix sort, one counting-sort pass per digit."""
    if not a:
        return []
    out, shift = list(a), 1
    biggest = max(a)
    while shift <= biggest:
        buckets = [[] for _ in range(base)]          # appending to buckets in order is stable
        for x in out:
            buckets[(x // shift) % base].append(x)
        out = [x for b in buckets for x in b]
        shift *= base
    return out

random.seed(0)
data = [random.randrange(10 ** 9) for _ in range(200000)]
t = time.perf_counter(); r = radix_sort(data); t1 = time.perf_counter() - t
t = time.perf_counter(); s = sorted(data); t2 = time.perf_counter() - t
print("correct:", r == s)
print(f"radix sort (4 passes, base 256): {t1:.3f} s     built-in sorted: {t2:.3f} s")
```

With $d$ digits in base $b$, radix sort makes $d$ passes of $\Theta(n + b)$ each: $\Theta(d(n + b))$.
Numbers below $10^9 < 256^4$ need $d = 4$ passes in base 256. More generally, $n$ integers in the
range $0$ to $n^c - 1$ have $c$ digits in base $n$, so radix sort handles them in $\Theta(cn)$,
linear for constant $c$, where counting sort would need $\Theta(n^c)$.

Do not be surprised that Python's built-in `sorted` still wins above: it is written in C, while our
radix sort runs in Python. Linear beats $n \log n$ in growth, but $\log_2 n$ is only about 18 here,
and constant factors decide close races (dsa-130 lesson 5). In C, radix sort on fixed-width keys is
genuinely among the fastest sorts known.

**Bucket sort** handles a different special case: real numbers spread **uniformly** over $[0, 1)$.
Make $n$ buckets, put $x$ in bucket $\lfloor nx \rfloor$, sort each bucket with insertion sort, and
concatenate. Each bucket gets about one element, and a short calculation shows the expected total
insertion-sort cost is $\sum_i E[n_i^2] = n(2 - 1/n)$, so the expected time is $\Theta(n)$. If the
input is not uniform (everything in one bucket), it degrades to the cost of the inner sort.

| Algorithm | Assumption about keys | Time | Stable |
|---|---|---|---|
| Comparison sorts | only a `<` | $\Omega(n \log n)$ worst and average | depends |
| Counting sort | integers in $[0, k)$ | $\Theta(n + k)$ | yes |
| LSD radix sort | $d$ digits in base $b$ | $\Theta(d(n + b))$ | yes |
| Bucket sort | uniform over $[0, 1)$ | $\Theta(n)$ expected | yes, if buckets are |

:::warning Common mistakes
1. **"Radix sort beats the lower bound."** It does not break it; it is outside the comparison model.
   The bound is about comparisons, and radix sort makes none.
2. **Sorting from the most significant digit first with plain passes.** MSD-first passes undo each
   other: the last pass (by units) scrambles everything. MSD radix sort exists, but it works
   recursively within each bucket; the simple pass-by-pass method must go LSD first.
3. **An unstable inner sort.** LSD radix sort is only correct if each pass is stable. Placing
   elements by scanning the input *backwards* into increasing positions, or using an unstable sort
   for a pass, breaks the induction.
4. **Ignoring $k$.** Counting sort is $\Theta(n + k)$, not $\Theta(n)$. With 1,000 keys up to
   $10^9$ the $k$ term dominates by a factor of a million.
5. **Negative numbers and non-integers.** Counting and radix sort need non-negative integer keys.
   Shift the keys (subtract the minimum) or map them to integers first; for floats, bucket sort or a
   comparison sort is more natural.
6. **Using a decision-tree bound where it is weak.** $\log_2 n$ is a valid lower bound for finding a
   maximum, but the true answer is $n - 1$. A lower bound shows the problem is *at least* this hard;
   it may be much harder.
:::

:::quiz Quick check
- q: "A decision tree for a correct comparison sort of 4 distinct elements must have at least how many leaves, and so what height at least?"
  options: ["4 leaves, height 2", "16 leaves, height 4", "24 leaves, height 5", "24 leaves, height 4"]
  answer: C
  solution: |
    1. Each of the $4! = 24$ input orders needs its own leaf.
    2. A binary tree of height $h$ has at most $2^h$ leaves, so $2^h \ge 24$.
    3. $2^4 = 16 < 24 \le 32 = 2^5$, so $h \ge 5$: **C**.
    4. D forgets to round up: height 4 allows only 16 leaves. A and B count the wrong outcomes.
- q: "Which of these algorithms are comparison sorts, and so need $\\Omega(n \\log n)$ comparisons in the worst case? Select all that apply."
  type: multi
  options: ["Merge sort", "Counting sort", "Randomised quicksort", "LSD radix sort", "Insertion sort"]
  answer: [A, C, E]
  solution: |
    1. Merge sort, quicksort and insertion sort learn about the data only by comparing elements, so the lower bound applies to them: A, C, E. (Insertion sort actually needs $\Theta(n^2)$ in the worst case, which is consistent with the bound.)
    2. Randomised quicksort is still a comparison sort: for each fixed sequence of random choices it is a deterministic comparison sort.
    3. Counting sort and radix sort use key values as array indices and make no element comparisons, so they are outside the model.
    4. So **A, C and E**.
- q: "LSD radix sort runs a stable counting sort on each digit, from the least significant. What goes wrong if each pass is replaced by an unstable sort on that digit?"
  options:
    - "Nothing: the last pass decides the order anyway"
    - "The result may not be sorted, because numbers with equal leading digits lose the order set by earlier passes"
    - "It still sorts, but takes $\\Theta(n^2)$ time"
    - "It sorts in decreasing order"
  answer: B
  solution: |
    1. The correctness proof says: after pass $i$ the list is sorted by its last $i$ digits, and pass $i+1$ keeps that order among numbers with the same digit $i+1$, by stability.
    2. An unstable pass can reorder numbers that share the current digit, for example 12 and 15 sharing tens digit 1, and so can output 15 before 12.
    3. So the result may not be sorted: **B**. A is wrong because the last pass only orders by one digit. C and D have no basis.
- q: "What is the minimum number of comparisons needed, in the worst case, to find the largest of 8 distinct numbers?"
  options: ["3", "7", "8", "$\\lceil \\log_2 8! \\rceil = 16$"]
  answer: B
  solution: |
    1. The adversary argument: every element except the maximum must lose at least one comparison, and each comparison has one loser, so at least $8 - 1 = 7$ comparisons.
    2. A simple loop achieves 7, so 7 is exactly the answer: **B**.
    3. A is the decision-tree bound $\lceil \log_2 8 \rceil$, which is valid but weak. D is the bound for *sorting*, which is a harder problem.
:::

## Exercises

:::exercise [easy] Counting sort for small integers
Write `counting_sort(a, k)` that returns a new list with the integers of `a` (each in `range(k)`)
in increasing order, in $\Theta(n + k)$ time and without comparing elements to each other.

```python starter
def counting_sort(a, k):
    # your code here
    pass
```

```python tests
import random
assert counting_sort([], 5) == []
assert counting_sort([3, 0, 3, 1], 4) == [0, 1, 3, 3]
assert counting_sort([0, 0, 0], 1) == [0, 0, 0]
random.seed(2)
for _ in range(100):
    k = random.randint(1, 20)
    a = [random.randrange(k) for _ in range(random.randint(0, 30))]
    assert counting_sort(a, k) == sorted(a)
marks = [random.randint(0, 100) for _ in range(100000)]
assert counting_sort(marks, 101) == sorted(marks)
```

:::solution
```python
def counting_sort(a, k):
    count = [0] * k
    for x in a:
        count[x] += 1
    out = []
    for v in range(k):
        out.extend([v] * count[v])
    return out
```
For plain integers there is nothing to keep stable, so you can simply write each value out
`count[v]` times. The two loops cost $\Theta(n)$ and $\Theta(n + k)$. With records attached to the
keys you need the prefix-sum version from the lesson instead, which moves the records themselves.
:::
:::

:::exercise [easy] The bound, exactly
Write `sort_lower_bound(n)` that returns $\lceil \log_2 (n!) \rceil$ **exactly**, using integer
arithmetic only (floating-point `log2` of huge factorials loses precision). Then write
`max_lower_bound(n)` that returns the minimum worst-case number of comparisons for finding the
maximum of $n$ elements ($n \ge 1$).

```python starter
import math

def sort_lower_bound(n):
    # your code here
    pass

def max_lower_bound(n):
    # your code here
    pass
```

```python tests
assert [sort_lower_bound(n) for n in range(1, 9)] == [0, 1, 3, 5, 7, 10, 13, 16]
assert sort_lower_bound(12) == 29
assert sort_lower_bound(1000) == 8530
assert max_lower_bound(1) == 0 and max_lower_bound(8) == 7
```

:::hint
For a positive integer $m$, $\lceil \log_2 m \rceil$ is the number of bits needed to write $m - 1$:
`(m - 1).bit_length()`. Check it on $m = 8$ (answer 3) and $m = 9$ (answer 4).
:::

:::solution
```python
import math

def sort_lower_bound(n):
    return (math.factorial(n) - 1).bit_length()

def max_lower_bound(n):
    return n - 1
```
If $2^{h-1} < m \le 2^h$ then $m - 1$ lies in $[2^{h-1}, 2^h)$, which takes exactly $h$ bits, so
`(m - 1).bit_length()` is $\lceil \log_2 m \rceil$ (and 0 for $m = 1$). Python's integers are
exact, so this works for $1000!$, a number with 2,568 digits. For the maximum, the adversary
argument gives $n - 1$, and the simple loop achieves it.
:::
:::

:::exercise [medium] Stable counting sort for records
Write `sort_by_key(records, key, k)` that returns a new list of the records sorted by `key(r)`,
an integer in `range(k)`, **stably**, in $\Theta(n + k)$ time, using counts and prefix sums (no
`sorted`, no comparisons between records).

```python starter
def sort_by_key(records, key, k):
    # your code here
    pass
```

```python tests
import random
people = [("Reem", 3), ("Ali", 1), ("Sara", 3), ("Omar", 1), ("Lina", 0)]
assert sort_by_key(people, lambda p: p[1], 4) == [("Lina", 0), ("Ali", 1), ("Omar", 1), ("Reem", 3), ("Sara", 3)]
assert sort_by_key([], lambda p: p, 3) == []
random.seed(8)
for _ in range(100):
    recs = [(random.randrange(6), i) for i in range(random.randint(0, 25))]
    assert sort_by_key(recs, lambda r: r[0], 6) == sorted(recs, key=lambda r: r[0])
```

:::hint
Count keys, compute each key's starting index with a running total, then walk the records **from
left to right**, writing each at `start[key]` and incrementing `start[key]`.
:::

:::solution
```python
def sort_by_key(records, key, k):
    count = [0] * k
    for r in records:
        count[key(r)] += 1
    start, total = [0] * k, 0
    for v in range(k):
        start[v] = total
        total += count[v]
    out = [None] * len(records)
    for r in records:
        v = key(r)
        out[start[v]] = r
        start[v] += 1
    return out
```
The prefix sums tell each key where its block begins. Records with the same key are written to
consecutive positions in the order they are met, so their input order is preserved: the sort is
stable. (The textbook version in Cormen et al. walks the input from right to left, filling each
block from its *end*; that is stable too.)
:::
:::

:::exercise [medium] Bucket sort
Write `bucket_sort(xs)` for floats in $[0, 1)$: make `n` buckets, put each `x` into bucket
`int(n * x)`, sort each bucket with insertion sort (write it yourself), and concatenate.

```python starter
def bucket_sort(xs):
    # your code here
    pass
```

```python tests
import random
assert bucket_sort([]) == []
assert bucket_sort([0.5]) == [0.5]
assert bucket_sort([0.78, 0.17, 0.39, 0.26, 0.72, 0.94, 0.21, 0.12, 0.23, 0.68]) == sorted([0.78, 0.17, 0.39, 0.26, 0.72, 0.94, 0.21, 0.12, 0.23, 0.68])
random.seed(6)
xs = [random.random() for _ in range(20000)]
assert bucket_sort(xs) == sorted(xs)
assert bucket_sort([0.0, 0.999999, 0.5, 0.0]) == [0.0, 0.0, 0.5, 0.999999]
```

:::hint
`int(n * x)` is at most `n - 1` because `x < 1`. Insertion sort on a short list: for each element,
shift larger elements one place right and drop it into the gap.
:::

:::solution
```python
def bucket_sort(xs):
    n = len(xs)
    buckets = [[] for _ in range(n)]
    for x in xs:
        buckets[int(n * x)].append(x)
    out = []
    for b in buckets:
        for i in range(1, len(b)):           # insertion sort on one bucket
            item, j = b[i], i - 1
            while j >= 0 and b[j] > item:
                b[j + 1] = b[j]
                j -= 1
            b[j + 1] = item
        out.extend(b)
    return out
```
Bucket $i$ holds the values in $[i/n, (i+1)/n)$, so every value in an earlier bucket is smaller
than every value in a later one, and sorting each bucket finishes the job. On uniform data each
bucket holds about one element, so the insertion sorts cost $\Theta(n)$ in expectation. Try
`[0.5 + random.random() / 10**6 for _ in range(5000)]`: everything lands in one bucket and the cost
becomes insertion sort's $\Theta(n^2)$.
:::
:::

:::exercise [hard] Linear time for keys up to $n^2$
Write `sort_small_squares(a)` that sorts a list of $n$ integers, each in the range $0$ to
$n^2 - 1$, in $\Theta(n)$ time. Counting sort alone would take $\Theta(n^2)$. Explain why your
method is linear.

```python starter
def sort_small_squares(a):
    # your code here
    pass
```

```python tests
import random
assert sort_small_squares([]) == []
assert sort_small_squares([0]) == [0]
assert sort_small_squares([8, 3, 0, 5]) == [0, 3, 5, 8], "n = 4, keys below 16"
random.seed(21)
for n in [2, 3, 10, 57, 1000, 50000]:
    a = [random.randrange(n * n) for _ in range(n)]
    assert sort_small_squares(a) == sorted(a), f"wrong for n = {n}"
```

:::hint
Write each number in base $n$: $x = q n + r$ with $0 \le q, r < n$. That is two digits. Sort
stably by $r$, then stably by $q$, each with a counting sort that has $n$ buckets.
:::

:::solution
```python
def sort_small_squares(a):
    n = len(a)
    if n <= 1:
        return list(a)

    def stable_pass(xs, digit):
        buckets = [[] for _ in range(n)]
        for x in xs:
            buckets[digit(x)].append(x)
        return [x for b in buckets for x in b]

    out = stable_pass(a, lambda x: x % n)      # least significant base-n digit
    out = stable_pass(out, lambda x: x // n)   # most significant base-n digit
    return out
```
Every key below $n^2$ has exactly two digits in base $n$. Each pass is a stable counting sort with
$n$ buckets, costing $\Theta(n + n) = \Theta(n)$, and there are two passes, so $\Theta(n)$ in total.
This is LSD radix sort with the base chosen to match the input size. In general, keys below $n^c$
take $c$ passes: still linear for any constant $c$.
:::
:::

:::exercise [hard] Minimum and maximum together
Finding the minimum and the maximum separately costs $2n - 2$ comparisons. Write `min_max(a, less)`
that returns `(smallest, largest)` of a non-empty list using at most $\lceil 3n/2 \rceil - 2$
comparisons. You must compare elements **only** by calling `less(x, y)`, which returns `x < y` and
counts the call.

```python starter
def min_max(a, less):
    # your code here
    pass
```

```python tests
import random, math
calls = 0
def less(x, y):
    global calls
    calls += 1
    return x < y
random.seed(23)
for n in list(range(1, 30)) + [999, 1000]:
    for _ in range(5):
        a = random.sample(range(10 * n), n)
        calls = 0
        assert min_max(a, less) == (min(a), max(a)), f"wrong answer for {a[:10]}..."
        assert calls <= math.ceil(3 * n / 2) - 2, f"n = {n}: used {calls} comparisons, limit {math.ceil(3 * n / 2) - 2}"
```

:::hint
Take the elements two at a time. Compare the pair with each other first (1 comparison); then only
the smaller can be a new minimum and only the larger a new maximum (2 more comparisons). That is 3
comparisons per 2 elements. Start with the first element (odd $n$) or the first pair (even $n$).
:::

:::solution
```python
def min_max(a, less):
    n = len(a)
    if n % 2 == 1:
        lo = hi = a[0]
        i = 1
    else:
        if less(a[0], a[1]):
            lo, hi = a[0], a[1]
        else:
            lo, hi = a[1], a[0]
        i = 2
    while i < n:
        x, y = a[i], a[i + 1]
        if less(y, x):
            x, y = y, x                  # now x <= y
        if less(x, lo):
            lo = x
        if less(hi, y):
            hi = y
        i += 2
    return lo, hi
```
**Counting.** For odd $n$: $(n-1)/2$ pairs at 3 comparisons each, $\frac{3(n-1)}{2} = \lceil 3n/2
\rceil - 2$. For even $n$: 1 for the first pair, then $(n-2)/2$ pairs at 3 each, total
$\frac{3n}{2} - 2$. **Why it is optimal** (an adversary argument): to be sure of both answers, every
element except the minimum must lose a comparison and every element except the maximum must win
one, that is $2n - 2$ "units of information". A comparison between two untouched elements yields two
units; any other comparison yields at most one, and an adversary can ensure it does. At most $n/2$
comparisons can be of the first kind, which forces $\lceil 3n/2 \rceil - 2$ in total.
:::
:::

:::summary
- A **lower bound** says every algorithm for a problem needs a certain cost, in a stated **model of computation**. In the **comparison model**, only comparisons between elements count.
- A comparison sort is a **decision tree** with at least $n!$ leaves; a binary tree of height $h$ has at most $2^h$ leaves, so the worst case is at least $\lceil \log_2 n! \rceil = \Theta(n \log n)$. The average case is bound the same way, and randomisation does not help.
- Merge sort is within a lower-order term of the bound ($\log_2 n! \approx n\log_2 n - 1.44n$).
- **Adversary arguments** give other bounds: $n - 1$ comparisons for the maximum, $\lceil 3n/2 \rceil - 2$ for minimum and maximum together.
- **Counting sort** ($\Theta(n + k)$, stable) uses keys as array indices, so it is outside the comparison model and does not contradict the bound.
- **LSD radix sort** makes one stable counting-sort pass per digit, least significant first: $\Theta(d(n + b))$, linear for keys below $n^c$ with base $n$. Stability is what makes it correct.
- **Bucket sort** is expected $\Theta(n)$ for uniformly distributed reals, and degrades when the data cluster.
:::
