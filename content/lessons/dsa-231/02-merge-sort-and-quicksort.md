---
title: "Merge sort and quicksort"
minutes: 110
objectives:
  - "Implement merge sort and quicksort, and trace both by hand"
  - "Derive merge sort's $\\Theta(n \\log n)$ running time and quicksort's best, worst and expected cases"
  - "Explain how random pivots make quicksort fast on every input with high probability"
  - "Adapt the two algorithms to count inversions, handle duplicates and select the $k$-th smallest element"
---

Ask Python to sort a million random numbers and it finishes in well under a second. Insertion sort,
which you analysed in dsa-130, would make about $n^2/4 = 2.5 \times 10^{11}$ comparisons on the same
list: hours of work in Python. The difference is not faster hardware or clever code tuning. It is
divide and conquer. In this lesson you will build the two most famous $n \log n$ sorting algorithms
from the ideas of the last lesson. They split the work in opposite ways: **merge sort** splits the
list carelessly and does its thinking when it puts the pieces back together; **quicksort** thinks
hard about how to split, after which the pieces need no combining at all.

## Merging two sorted lists

Everything in merge sort rests on one operation. **Merging** takes two lists that are each sorted
and produces one sorted list containing all their elements. You do it with two fingers: point at
the front of each list, repeatedly copy the smaller of the two pointed-at elements to the output,
and advance that finger. When one list runs out, copy the rest of the other.

```python run
def merge(left, right):
    out = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:          # <= (not <) keeps equal elements in order: stability
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    out.extend(left[i:])                 # one of these two is empty
    out.extend(right[j:])
    return out

print(merge([3, 27, 38, 43], [9, 10, 82]))
```

Each comparison sends one element to the output, and the last element is placed without a
comparison, so merging lists of total length $n$ makes **at most $n - 1$ comparisons** and does
$\Theta(n)$ work in total. It is correct because of an invariant: `out` always holds the smallest
`len(out)` elements of the two lists, in order. The smallest remaining element must be at the front
of one of the two lists, since each list is sorted, and that is exactly the one we copy.

## Merge sort

**Merge sort** (John von Neumann, 1945) is now one line of divide and conquer: split the list in
half, sort each half recursively, merge.

```python run
def merge(left, right):                  # the same merge as above
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:]

def merge_sort(a):
    if len(a) <= 1:                      # base case: already sorted
        return a[:]
    mid = len(a) // 2
    return merge(merge_sort(a[:mid]), merge_sort(a[mid:]))

print(merge_sort([38, 27, 43, 3, 9, 82, 10]))
```

(Here slicing is fine: the copies cost $\Theta(n)$ per level, which is the same order as the
merging we do anyway. It changes the constant, not the recurrence.)

:::example Tracing merge sort
**Problem.** Trace `merge_sort([38, 27, 43, 3, 9, 82, 10])`.

**Plan.** Draw the splits going down and the merges coming back up.

**Solution.**

```text
split:          [38 27 43 3 9 82 10]
               /                    \
        [38 27 43]                [3 9 82 10]
        /       \                 /         \
     [38]     [27 43]         [3 9]       [82 10]
              /    \          /   \       /    \
            [27]  [43]      [3]   [9]   [82]   [10]

merge:   [27 43]           [3 9]        [10 82]
      [27 38 43]              [3 9 10 82]
              [3 9 10 27 38 43 82]
```

1. The list of 7 splits into 3 and 4 (`mid = 3`), and so on down to single elements.
2. Merging back up: `[27] + [43] -> [27, 43]`, then `[38] + [27, 43] -> [27, 38, 43]`, and so on.
3. The final merge of `[27, 38, 43]` and `[3, 9, 10, 82]` takes 5 comparisons: 3 and 9 and 10 go
   first, then 27, 38, 43, after which the left list is empty and 82 is copied without comparing.

**Check.** The result is sorted and contains the same 7 numbers.
:::

**Analysis.** Merge sort's recurrence is $T(n) = 2T(n/2) + \Theta(n)$: two half-size sorts plus a
linear merge. By the master theorem (case 2), $T(n) = \Theta(n \log n)$. The recursion tree from
lesson 1 tells the whole story: $\log_2 n$ levels, each merging $n$ elements in total, so at most
about $n \log_2 n$ comparisons, **whatever the input**. Let us count them:

```python run
import math, random

comparisons = 0

def merge_count(left, right):
    global comparisons
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        comparisons += 1
        if left[i] <= right[j]:
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:]

def msort(a):
    if len(a) <= 1:
        return a[:]
    mid = len(a) // 2
    return merge_count(msort(a[:mid]), msort(a[mid:]))

random.seed(2)
for n in [1000, 10000, 100000]:
    for name, data in [("random", random.sample(range(n), n)),
                       ("sorted", list(range(n))),
                       ("reversed", list(range(n, 0, -1)))]:
        comparisons = 0
        assert msort(data) == sorted(data)
        print(f"n = {n:6}  {name:8}  comparisons = {comparisons:8}"
              f"   n log2 n = {n * math.log2(n):9.0f}")
```

Random input uses slightly fewer than $n \log_2 n$ comparisons; sorted and reversed input use about
half that, because one list runs out early in every merge. But even the best case is
$\Theta(n \log n)$: merge sort always splits all the way down.

Two more properties matter in practice:

* **Stable.** Equal elements keep their original order, because `merge` takes from the left list on
  ties (dsa-130 lesson 4 explains why stability matters for sorting by several keys).
* **Not in place.** Merging needs an output list, so merge sort uses $\Theta(n)$ extra memory. This
  is its main cost. Python's built-in sort, **Timsort**, is a merge-sort hybrid that also needs
  extra memory, up to about $n/2$ elements.

## Counting inversions

An **inversion** in a list is a pair of positions $i < j$ with $a[i] > a[j]$. In dsa-130 you saw that
insertion sort does exactly one shift per inversion. The number of inversions measures how far a list
is from sorted. It is used, for example, to compare two people's rankings of the same films: write
one person's ranking in the order of the other's, and count inversions. Checking all pairs is
$\Theta(n^2)$. Merge sort counts them in $\Theta(n \log n)$.

The idea: inversions in the whole list are of three kinds, both elements in the left half, both in
the right half, or one in each. The first two are counted by the recursive calls. The third kind is
counted *during the merge*: when an element of the right half is copied to the output while the left
list still has elements, it is smaller than **every** remaining left element, so it forms an
inversion with each of them.

:::example Counting inversions during the merge
**Problem.** Count the inversions of `[2, 4, 1, 3, 5]`.

**Plan.** Sort and count each half, then count the "split" inversions while merging.

**Solution.**

1. Split into `[2, 4]` and `[1, 3, 5]`. Each half is already sorted, so each has 0 inversions.
2. Merge `[2, 4]` with `[1, 3, 5]`:
   * compare 2 and 1: take **1** from the right while 2 left elements remain: +2 inversions
     ((2, 1) and (4, 1));
   * compare 2 and 3: take 2 from the left;
   * compare 4 and 3: take **3** from the right while 1 left element remains: +1 ((4, 3));
   * compare 4 and 5: take 4; then copy 5.
3. Total $0 + 0 + 3 = 3$.

```python run
import random

def sort_count(a):
    """Return (sorted copy of a, number of inversions in a)."""
    if len(a) <= 1:
        return a[:], 0
    mid = len(a) // 2
    left, x = sort_count(a[:mid])
    right, y = sort_count(a[mid:])
    out, i, j, split = [], 0, 0, 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
            split += len(left) - i       # right[j] beats every remaining left element
    out += left[i:] + right[j:]
    return out, x + y + split

print(sort_count([2, 4, 1, 3, 5]))
brute = lambda a: sum(1 for i in range(len(a)) for j in range(i + 1, len(a)) if a[i] > a[j])
random.seed(1)
for _ in range(200):
    a = [random.randint(0, 9) for _ in range(random.randint(0, 12))]
    assert sort_count(a)[1] == brute(a)
print("agrees with brute force")
```

**Check.** Listing pairs by hand: (2, 1), (4, 1), (4, 3). Three inversions. Note the `<=` on ties:
equal elements are not an inversion, so we must take the left one first and not count it.
:::

The pattern is worth remembering: a divide-and-conquer algorithm can compute extra information
"for free" in its combine step, as long as that information can be assembled from the halves.

## Quicksort

**Quicksort** (Tony Hoare, 1959) does the work *before* recursing. Choose an element, the
**pivot**, and **partition** the list: rearrange it so that everything smaller than the pivot comes
first, then the pivot, then everything else. The pivot is now in its final position. Sort the two
sides recursively; there is nothing to combine.

The simplest in-place partition is the **Lomuto scheme**. Use the last element as the pivot and
sweep a pointer `j` from left to right, maintaining the invariant

```text
  lo          i              j            hi
  [  < pivot  |  >= pivot    |  unseen    | pivot ]
```

When `a[j]` is smaller than the pivot, swap it to the end of the "small" region. At the end, swap the
pivot into place between the two regions.

```python run
def partition(a, lo, hi):
    """Partition a[lo..hi] (inclusive) around a[hi]; return the pivot's final index."""
    pivot = a[hi]
    i = lo                               # a[lo:i] < pivot
    for j in range(lo, hi):
        if a[j] < pivot:
            a[i], a[j] = a[j], a[i]
            i += 1
    a[i], a[hi] = a[hi], a[i]            # pivot goes between the two regions
    return i

def quicksort(a, lo=0, hi=None):
    if hi is None:
        hi = len(a) - 1
    if lo < hi:
        p = partition(a, lo, hi)
        quicksort(a, lo, p - 1)
        quicksort(a, p + 1, hi)

data = [38, 27, 43, 3, 9, 82, 10]
quicksort(data)
print(data)
```

:::example Tracing one partition
**Problem.** Partition `[7, 2, 9, 1, 6, 8, 5]` with the Lomuto scheme.

**Plan.** Follow `i` and `j`, swapping each element smaller than the pivot 5 into the small region.

**Solution.**

| `j` | `a[j]` | `< 5`? | action | list afterwards | `i` |
|---|---|---|---|---|---|
| 0 | 7 | no | none | `[7, 2, 9, 1, 6, 8, 5]` | 0 |
| 1 | 2 | yes | swap `a[0]`, `a[1]` | `[2, 7, 9, 1, 6, 8, 5]` | 1 |
| 2 | 9 | no | none | `[2, 7, 9, 1, 6, 8, 5]` | 1 |
| 3 | 1 | yes | swap `a[1]`, `a[3]` | `[2, 1, 9, 7, 6, 8, 5]` | 2 |
| 4 | 6 | no | none | unchanged | 2 |
| 5 | 8 | no | none | unchanged | 2 |
| end | | | swap `a[2]` with pivot | `[2, 1, 5, 7, 6, 8, 9]` | 2 |

The function returns 2.

**Check.** Everything left of index 2 (`2, 1`) is smaller than 5, everything right of it
(`7, 6, 8, 9`) is larger, and 5 sits where it belongs in the sorted list `[1, 2, 5, 6, 7, 8, 9]`.
Notice that partitioning is not stable: 7 and 9 swapped places relative to each other's original
neighbours.
:::

Quicksort is **in place** (only $O(\log n)$ stack space when it goes well) and has a very fast inner
loop, which is why versions of it sort numbers in C's `qsort`, C++'s `std::sort` and Java's
`Arrays.sort` for primitive types.

## How fast is quicksort?

Partitioning $n$ elements takes $n - 1$ comparisons. Everything depends on where the pivot lands.

* **Best case.** The pivot is the median each time, so $T(n) = 2T(n/2) + \Theta(n) = \Theta(n \log n)$.
* **Worst case.** The pivot is the smallest or largest element each time, so one side is empty and
  $T(n) = T(n-1) + \Theta(n) = \Theta(n^2)$, with recursion depth $n$. With the last element as the
  pivot this happens on **already sorted input**, a very common input in practice.
* **Even lopsided splits are fine.** If every pivot split 1:9, the recursion tree would have
  $\log_{10/9} n$ levels of at most $n$ work each: still $\Theta(n \log n)$, just with a bigger
  constant (lesson 1's aside on uneven splits).

The cure for the worst case is to choose the pivot **at random**. Then no particular input is bad;
only bad luck is, and bad luck of the dangerous kind is astronomically unlikely. This is a
**randomised algorithm**: its running time is a random variable, and we analyse its **expected
value** on the worst input.

:::theorem Expected comparisons of randomised quicksort
With a uniformly random pivot at every step, quicksort on $n$ distinct elements makes
$$
E[C] = \sum_{i < j} \frac{2}{j - i + 1} = 2(n + 1)H_n - 4n \approx 2n \ln n \approx 1.39\, n \log_2 n
$$
comparisons on average, for **every** input. Here $H_n = 1 + \frac12 + \dots + \frac1n \approx \ln n$.
:::

:::proof
Name the elements by rank: $z_1 < z_2 < \dots < z_n$. Two elements are compared at most once,
because every comparison is with a pivot, and a pivot is never compared again after its partition.
So $C = \sum_{i<j} X_{ij}$, where $X_{ij}$ is 1 if $z_i$ and $z_j$ are ever compared and 0 otherwise,
and by linearity of expectation $E[C] = \sum_{i<j} P(z_i \text{ and } z_j \text{ are compared})$.

Look at the set $Z_{ij} = \{z_i, z_{i+1}, \dots, z_j\}$, which has $j - i + 1$ elements. These
elements stay together in the same sublist until the first time one of them is chosen as a pivot.
If that first pivot is $z_i$ or $z_j$, the two are compared. If it is any element strictly between
them, they are separated into different sublists and never compared. Each element of $Z_{ij}$ is
equally likely to be that first pivot, so the probability is $2/(j - i + 1)$. Summing these
probabilities gives the formula; grouping the terms by $k = j - i + 1$ gives
$\sum_{k=2}^{n} (n - k + 1)\frac{2}{k} = 2(n+1)H_n - 4n$. $\square$
:::

Here is the theorem tested against experiment, along with the disaster on sorted input when the
pivot is fixed:

```python run
import math, random, sys
sys.setrecursionlimit(10000)

count = 0

def qs(a, lo, hi, randomise):
    global count
    if lo >= hi:
        return
    if randomise:
        r = random.randint(lo, hi)
        a[r], a[hi] = a[hi], a[r]        # move a random pivot to the end
    pivot, i = a[hi], lo
    for j in range(lo, hi):
        count += 1
        if a[j] < pivot:
            a[i], a[j] = a[j], a[i]; i += 1
    a[i], a[hi] = a[hi], a[i]
    qs(a, lo, i - 1, randomise)
    qs(a, i + 1, hi, randomise)

n = 2000
H = sum(1 / k for k in range(1, n + 1))
print(f"theory, random pivots:   {2 * (n + 1) * H - 4 * n:10.0f}")
for name, randomise in [("random pivot", True), ("last-element pivot", False)]:
    for kind in ["random input", "sorted input"]:
        trials = []
        for t in range(5):
            data = random.sample(range(n), n) if kind == "random input" else list(range(n))
            count = 0
            qs(data, 0, n - 1, randomise)
            trials.append(count)
        print(f"{name:20} {kind:13} average comparisons = {sum(trials) / 5:10.0f}")
print(f"n(n-1)/2 = {n * (n - 1) // 2}")
```

With random pivots, sorted input costs the same as random input, close to the theory. With the
last element as pivot, sorted input costs exactly $n(n-1)/2$ comparisons, about 80 times more at
this size. (The recursion limit had to be raised to survive the depth of 2000.)

Quicksort makes about 39% more comparisons than merge sort, yet is often faster in practice: its
inner loop is tiny, it moves data less and it works in place, which keeps the data in the
processor's cache. In Python, where each comparison is expensive, merge-based Timsort wins.

## Practical refinements and quickselect

Real quicksorts add several refinements, each answering a weakness you can now name.

* **Many equal keys.** If every element equals the pivot, the Lomuto partition puts them all on one
  side and quicksort goes quadratic. **Three-way partitioning** (Dijkstra's **Dutch national flag**
  problem) splits into `< pivot`, `== pivot` and `> pivot`, and recurses only on the outer two.
* **Small subarrays.** Below about 10 to 20 elements, insertion sort is faster than more recursion;
  hybrids switch to it.
* **Stack depth.** Recursing on the *smaller* side first and looping on the larger keeps the stack
  at $O(\log n)$ even in the worst case.
* **Guaranteed worst case.** **Introsort** (David Musser, 1997) runs quicksort but switches to
  heapsort if the recursion gets too deep, giving $O(n \log n)$ in the worst case. Most C++ libraries
  implement `std::sort` this way.

Partitioning is also useful without sorting. To find the **$k$-th smallest element** (the median,
say), partition once: if the pivot lands at index $k$ you are done; otherwise recurse into the
**one** side that contains index $k$. This is **quickselect** (Hoare again). With random pivots the
expected work is $n + \frac{n}{2} + \frac{n}{4} + \dots$ roughly, which is $\Theta(n)$: faster than
sorting. There is even a deterministic linear-time selection algorithm, **median of medians** (Blum,
Floyd, Pratt, Rivest and Tarjan, 1973), whose recurrence $T(n) \le T(n/5) + T(7n/10) + \Theta(n)$ is
linear because $\frac15 + \frac{7}{10} < 1$.

| | Merge sort | Quicksort (random pivot) |
|---|---|---|
| Comparisons, worst case | $\approx n \log_2 n$ | $n(n-1)/2$ (extremely unlikely) |
| Comparisons, expected | $\approx n \log_2 n$ | $\approx 1.39\, n \log_2 n$ |
| Extra memory | $\Theta(n)$ | $O(\log n)$ stack |
| Stable | yes | no |
| Where the work is | combine (merge) | divide (partition) |

:::warning Common mistakes
1. **Using `<` in the merge.** `if left[i] < right[j]` takes the right element on ties, which breaks
   stability and, in inversion counting, counts equal pairs as inversions.
2. **Forgetting the leftovers.** When the loop in `merge` ends, one list still has elements. Leaving
   out the two `extend` lines silently loses data.
3. **Off-by-one ranges in quicksort.** Mixing inclusive `hi` (as in `partition` above) with half-open
   ranges leads to the pivot being sorted twice or never, or to infinite recursion. Pick one
   convention and write it in a comment.
4. **Recursing on a range that includes the pivot.** `quicksort(a, lo, p)` instead of `p - 1` can
   recurse on the same range for ever when the pivot is the largest element.
5. **A fixed pivot on sorted data.** First- or last-element pivots make sorted and nearly sorted
   input, the most common real input, quadratic. Randomise or use median-of-three.
6. **Assuming "average case" means "my input".** Deterministic quicksort's average is over random
   *inputs*; randomised quicksort's expectation is over its own coin flips, and holds for every input.
:::

:::quiz Quick check
- q: "How many comparisons can merging two sorted lists of lengths 4 and 5 make, at most?"
  options: ["4", "5", "8", "9"]
  answer: C
  solution: |
    1. Each comparison moves one element to the output.
    2. The merge stops comparing as soon as one list is empty; in the worst case that happens when only one element is left in total.
    3. So at most $4 + 5 - 1 = 8$ comparisons: **C**.
    4. 9 would mean the last element was also compared, but it is copied with nothing left to compare against. 4 is the *minimum* (when all of the shorter list comes first).
- q: "Randomised quicksort with a uniformly random pivot runs on an already sorted list of $n$ distinct elements. Its expected number of comparisons is:"
  options: ["$\\Theta(n)$", "$\\Theta(n \\log n)$", "$\\Theta(n^2)$", "It depends on whether the first or last element is used"]
  answer: B
  solution: |
    1. The expected-comparisons theorem holds for **every** input, because the randomness is in the pivot choice, not in the data.
    2. So the expectation is $\approx 2n \ln n = \Theta(n \log n)$: **B**.
    3. C is the cost of a *fixed* last-element pivot on sorted input. D describes deterministic quicksort, not the randomised version.
- q: "Which statements about merge sort and quicksort are true? Select all that apply."
  type: multi
  options:
    - "Merge sort makes $\\Theta(n \\log n)$ comparisons even on sorted input."
    - "Quicksort with Lomuto partitioning is stable."
    - "Quicksort does its main work before the recursive calls; merge sort does it after."
    - "Merge sort needs only $O(1)$ extra memory."
  answer: [A, C]
  solution: |
    1. A is true: merge sort always splits down to single elements, and each level of merges costs at least about $n/2$ comparisons, so even the best case is $\Theta(n \log n)$.
    2. B is false: partitioning swaps elements over long distances and can reorder equal keys.
    3. C is true: partition first (divide), then recurse; versus recurse first, then merge (combine).
    4. D is false: the standard merge needs a $\Theta(n)$ output buffer.
    5. So **A and C**.
- q: "In randomised quicksort, what is the probability that the smallest and the largest of $n$ distinct elements are compared with each other?"
  options: ["$1/n$", "$2/n$", "$1/2$", "$2/(n-1)$"]
  answer: B
  solution: |
    1. Here $z_1$ and $z_n$, so $Z_{1n}$ is the whole set of $n$ elements.
    2. They are compared only if the very first pivot chosen from this set is $z_1$ or $z_n$; any other first pivot separates them.
    3. That probability is $2/n$: **B**. A counts only one of the two endpoints; D uses $j - i$ instead of $j - i + 1$ elements.
:::

## Exercises

:::exercise [easy] Merge
Write `merge(a, b)` that returns a new sorted list containing all elements of the sorted lists `a`
and `b`, with at most `len(a) + len(b) - 1` comparisons. Do not call `sorted` or `sort`.

```python starter
def merge(a, b):
    # your code here
    pass
```

```python tests
assert merge([], []) == []
assert merge([1, 4], []) == [1, 4]
assert merge([], [2]) == [2]
assert merge([1, 3, 5], [2, 4, 6]) == [1, 2, 3, 4, 5, 6]
assert merge([1, 1, 2], [1, 3]) == [1, 1, 1, 2, 3], "keep duplicates"
assert merge(["b", "d"], ["a", "c", "e"]) == ["a", "b", "c", "d", "e"]
```

:::solution
```python
def merge(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            out.append(a[i]); i += 1
        else:
            out.append(b[j]); j += 1
    out.extend(a[i:])
    out.extend(b[j:])
    return out
```
The loop runs while both lists have elements; each iteration makes one comparison and outputs one
element. Once either list is exhausted, the rest of the other is already sorted and larger than
everything output so far, so it is appended without comparisons.
:::
:::

:::exercise [easy] A stable merge sort with a key
Write `merge_sort(a, key=lambda x: x)` that returns a new list sorted by `key(x)`, and is
**stable**: elements with equal keys keep their original order.

```python starter
def merge_sort(a, key=lambda x: x):
    # your code here
    pass
```

```python tests
import random
assert merge_sort([5, 2, 9, 1]) == [1, 2, 5, 9]
people = [("Reem", 30), ("Ali", 25), ("Sara", 30), ("Omar", 25), ("Lina", 28)]
assert merge_sort(people, key=lambda p: p[1]) == [("Ali", 25), ("Omar", 25), ("Lina", 28), ("Reem", 30), ("Sara", 30)], "equal ages must keep their original order"
random.seed(4)
for _ in range(100):
    data = [(random.randint(0, 3), i) for i in range(random.randint(0, 15))]
    assert merge_sort(data, key=lambda p: p[0]) == sorted(data, key=lambda p: p[0])
```

:::solution
```python
def merge_sort(a, key=lambda x: x):
    if len(a) <= 1:
        return a[:]
    mid = len(a) // 2
    left = merge_sort(a[:mid], key)
    right = merge_sort(a[mid:], key)
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:]
```
Stability comes from two facts: the left half contains the elements that came first, and on a tie
(`<=`) the merge takes from the left. Python's `sorted` is also stable, which is why the test can
compare against it.
:::
:::

:::exercise [medium] Count inversions fast
Write `count_inversions(a)` that returns the number of pairs $i < j$ with `a[i] > a[j]` in
$O(n \log n)$ time. It must not change `a`.

```python starter
def count_inversions(a):
    # your code here
    pass
```

```python tests
import random
assert count_inversions([]) == 0
assert count_inversions([2, 4, 1, 3, 5]) == 3
assert count_inversions([1, 1, 1]) == 0, "equal elements are not inversions"
data = [3, 1, 2]
count_inversions(data)
assert data == [3, 1, 2], "do not modify the input"
n = 20000
assert count_inversions(list(range(n, 0, -1))) == n * (n - 1) // 2, "reversed list: every pair"
random.seed(9)
for _ in range(100):
    a = [random.randint(0, 5) for _ in range(random.randint(0, 10))]
    assert count_inversions(a) == sum(a[i] > a[j] for i in range(len(a)) for j in range(i + 1, len(a)))
```

:::hint
Return a pair (sorted copy, count) from a recursive helper. While merging, each time you take an
element from the **right** list, add the number of elements still waiting in the left list.
:::

:::solution
```python
def count_inversions(a):
    def solve(lo, hi):
        if hi - lo <= 1:
            return a[lo:hi], 0
        mid = (lo + hi) // 2
        left, x = solve(lo, mid)
        right, y = solve(mid, hi)
        out, i, j, split = [], 0, 0, 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                out.append(left[i]); i += 1
            else:
                out.append(right[j]); j += 1
                split += len(left) - i
        out += left[i:] + right[j:]
        return out, x + y + split
    return solve(0, len(a))[1]
```
Every inversion has both elements in the left half, both in the right half, or one in each; the
recursive calls count the first two kinds. A split inversion pairs a right element with a larger
left element. When `right[j]` is output, the left elements still waiting are exactly the left
elements larger than it (the smaller ones have already been output), so `len(left) - i` counts its
split inversions. The reversed list of 20,000 has almost $2 \times 10^8$ inversions, far too many to
count one by one, yet this takes a fraction of a second.
:::
:::

:::exercise [medium] Three-way partition
Write `partition3(a, pivot)` that rearranges the list `a` **in place** into three blocks, elements
`< pivot`, then `== pivot`, then `> pivot`, in a single left-to-right pass, and returns `(lt, gt)`
such that `a[:lt] < pivot`, `a[lt:gt] == pivot` and `a[gt:] > pivot`.

```python starter
def partition3(a, pivot):
    # your code here
    pass
```

```python tests
import random
a = [2, 0, 2, 1, 1, 0, 2, 1]
lt, gt = partition3(a, 1)
assert (lt, gt) == (2, 5) and a[:2] == [0, 0] and a[2:5] == [1, 1, 1] and a[5:] == [2, 2, 2]
b = []
assert partition3(b, 5) == (0, 0)
random.seed(11)
for _ in range(300):
    a = [random.randint(0, 4) for _ in range(random.randint(0, 12))]
    before = sorted(a)
    p = random.randint(-1, 5)
    lt, gt = partition3(a, p)
    assert sorted(a) == before, "must be a rearrangement of the same elements"
    assert all(x < p for x in a[:lt]) and all(x == p for x in a[lt:gt]) and all(x > p for x in a[gt:])
```

:::hint
Keep three pointers: `lt` (end of the `<` block), `i` (next unseen element) and `gt` (start of the
`>` block, which grows from the right). Look at `a[i]`: if it is small, swap it to `lt` and advance
both; if equal, just advance `i`; if large, swap it with `a[gt - 1]` and shrink `gt`, but do **not**
advance `i`, because the element swapped in is still unseen.
:::

:::solution
```python
def partition3(a, pivot):
    lt, i, gt = 0, 0, len(a)
    # invariant: a[:lt] < pivot, a[lt:i] == pivot, a[i:gt] unseen, a[gt:] > pivot
    while i < gt:
        if a[i] < pivot:
            a[lt], a[i] = a[i], a[lt]
            lt += 1
            i += 1
        elif a[i] > pivot:
            gt -= 1
            a[i], a[gt] = a[gt], a[i]
        else:
            i += 1
    return lt, gt
```
Each step shrinks the unseen region `a[i:gt]` by one, so the pass is linear. A quicksort that
partitions this way and recurses on `a[:lt]` and `a[gt:]` never touches the equal keys again: on a
list where all keys are equal it finishes after one pass instead of going quadratic.
:::
:::

:::exercise [hard] Quickselect
Write `quickselect(a, k)` that returns the `k`-th smallest element of `a` (with `k = 0` the minimum)
in expected linear time, using random pivots and partitioning. You may modify a copy of `a`, not
`a` itself. Do not sort.

```python starter
import random

def quickselect(a, k):
    # your code here
    pass
```

```python tests
import random
random.seed(13)
assert quickselect([7], 0) == 7
assert quickselect([5, 1, 4, 2, 3], 0) == 1
assert quickselect([5, 1, 4, 2, 3], 2) == 3, "the median"
data = [9, 8, 7]
quickselect(data, 1)
assert data == [9, 8, 7], "do not modify the input"
for _ in range(200):
    a = [random.randint(0, 20) for _ in range(random.randint(1, 30))]
    k = random.randrange(len(a))
    assert quickselect(a, k) == sorted(a)[k]
big = list(range(200000))
random.shuffle(big)
assert quickselect(big, 100000) == 100000
```

:::hint
Loop rather than recurse: keep a range `lo..hi` that contains index `k`. Partition the range around
a random pivot (swap it to the end, then Lomuto). If the pivot lands at `k`, return it; if it lands
to the right of `k`, set `hi = p - 1`; otherwise `lo = p + 1`.
:::

:::solution
```python
import random

def quickselect(a, k):
    a = a[:]                             # work on a copy
    lo, hi = 0, len(a) - 1
    while True:
        if lo == hi:
            return a[lo]
        r = random.randint(lo, hi)
        a[r], a[hi] = a[hi], a[r]
        pivot, i = a[hi], lo
        for j in range(lo, hi):
            if a[j] < pivot:
                a[i], a[j] = a[j], a[i]
                i += 1
        a[i], a[hi] = a[hi], a[i]
        if i == k:
            return a[i]
        elif k < i:
            hi = i - 1
        else:
            lo = i + 1
```
After partitioning, the pivot is in its sorted position `i`, everything left of it is smaller and
everything right is at least as large; so the $k$-th smallest is the pivot (if `i == k`) or lies on
the side containing `k`. Only one side is kept, so the expected work is about
$n + \frac34 n + (\frac34)^2 n + \dots$: a random pivot leaves at most $\frac34$ of the range with
probability $\frac12$, which is enough to make the sum geometric, $\Theta(n)$ in expectation.
Duplicates are safe because the loop always makes progress: the pivot's own position is excluded
from the next range.
:::
:::

:::exercise [hard] Bottom-up merge sort
Recursion is not needed for merge sort. Write `merge_sort_bu(a)` that sorts a copy of `a` by first
merging neighbouring runs of width 1 into sorted runs of width 2, then width 2 into width 4, and so
on, until one run covers the list. Use no recursion. How many passes does it make for $n$ elements?

```python starter
def merge_sort_bu(a):
    # your code here
    pass
```

```python tests
import random
assert merge_sort_bu([]) == []
assert merge_sort_bu([3]) == [3]
assert merge_sort_bu([4, 3, 2, 1]) == [1, 2, 3, 4]
random.seed(17)
for n in list(range(0, 20)) + [1000, 1025]:
    a = [random.randint(0, 50) for _ in range(n)]
    out = merge_sort_bu(a)
    assert out == sorted(a), f"wrong for n = {n}"
```

:::hint
Use an outer loop `width = 1, 2, 4, ...` while `width < n`, and an inner loop over
`lo = 0, 2*width, 4*width, ...` that merges `a[lo:lo+width]` with `a[lo+width:lo+2*width]`. The
last pair may be short, or have no right half at all; slicing past the end of a list in Python is
safe.
:::

:::solution
```python
def merge_sort_bu(a):
    a = a[:]
    n = len(a)
    width = 1
    while width < n:
        out = []
        for lo in range(0, n, 2 * width):
            left = a[lo:lo + width]
            right = a[lo + width:lo + 2 * width]
            i = j = 0
            while i < len(left) and j < len(right):
                if left[i] <= right[j]:
                    out.append(left[i]); i += 1
                else:
                    out.append(right[j]); j += 1
            out += left[i:] + right[j:]
        a = out
        width *= 2
    return a
```
Before each pass, every block `a[lo:lo+width]` with `lo` a multiple of `width` is sorted (true for
width 1). A pass merges pairs of such blocks, so afterwards every block of width `2*width` is
sorted. The width doubles until it reaches $n$, so there are $\lceil \log_2 n \rceil$ passes, each
linear: $\Theta(n \log n)$ with no recursion at all. This is the version used for sorting files on
disk and linked lists, and Timsort's merging of natural runs is a refined form of it.
:::
:::

:::summary
- **Merging** two sorted lists takes at most $n - 1$ comparisons with two fingers; taking from the left on ties makes it **stable**.
- **Merge sort** splits in half, sorts recursively and merges: $T(n) = 2T(n/2) + \Theta(n) = \Theta(n \log n)$ on every input, stable, with $\Theta(n)$ extra memory.
- The combine step can compute extra information: merge sort counts **inversions** in $\Theta(n \log n)$ by adding `len(left) - i` whenever a right element is output.
- **Quicksort** partitions around a pivot (Lomuto: invariant `< pivot | >= pivot | unseen`), then sorts both sides; no combine step, in place, not stable.
- Quicksort is $\Theta(n \log n)$ for balanced or even lopsided-but-proportional splits and $\Theta(n^2)$ when the pivot is always extreme, as with a fixed pivot on sorted input.
- With **random pivots** the expected comparisons are $\sum_{i<j} \frac{2}{j-i+1} \approx 1.39\, n\log_2 n$ on every input, proved with indicator variables.
- Practical versions add three-way partitioning for duplicates, insertion sort for small ranges and introsort's fallback; **quickselect** finds the $k$-th smallest in expected $\Theta(n)$.
:::
