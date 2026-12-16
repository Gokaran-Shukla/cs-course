---
title: "Parallel algorithms: reduce, scan and sort"
minutes: 95
objectives:
  - "Reduce with any associative operator in logarithmic span, including operators on tuples such as mean and variance"
  - "Compute prefix sums with the Hillis-Steele and Blelloch scans, and compare their work and span"
  - "Use scans as building blocks: stream compaction, radix-sort splits and linear recurrences"
  - "Sort in parallel with sorting networks (bitonic sort) and explain sample sort for distributed memory"
---

Lesson 1 found a loop that would not parallelise: `a[i] = a[i-1] + x[i]`, the running total.
Every iteration needs the one before it, so the loop looks hopelessly serial: its span is $n$.
Yet GPUs compute running totals of a billion numbers in a few milliseconds, and the running
total turns out to be one of the most useful parallel building blocks there is: it is how a GPU
filters an array, allocates output space, sorts by radix, and even solves certain recurrences.
The trick is not to parallelise the loop but to replace it with a different algorithm that
computes the same answer with logarithmic span. This lesson collects the three most important
parallel algorithms, reduce, scan and sort, and analyses each with the work-span model of
lesson 2.

## Reduce: any associative operator, in a tree

A **reduction** combines $n$ values into one with a binary operator $\oplus$:
$x_0 \oplus x_1 \oplus \cdots \oplus x_{n-1}$. Done left to right it has work $n - 1$ and span
$n - 1$. Done as a **tree**, combining pairs, then pairs of pairs, it has the same work and span
$\lceil \log_2 n \rceil$. You have met this tree in every lesson of the module: OpenMP's
`reduction` clause, `MPI_Reduce`, the CUDA block sum.

The tree computes $(x_0 \oplus x_1) \oplus (x_2 \oplus x_3)$ instead of
$((x_0 \oplus x_1) \oplus x_2) \oplus x_3$. These are equal for every input exactly when $\oplus$ is
**associative**: $(a \oplus b) \oplus c = a \oplus (b \oplus c)$. That is the one requirement.
(If the implementation may also reorder the operands, as OpenMP's and MPI's reductions may, the
operator must be **commutative** too.) An **identity** element $e$ with $e \oplus a = a$ is useful
for padding: 0 for $+$, 1 for $\times$, $-\infty$ for max.

Here is a tree reduction written as rounds of data-parallel NumPy operations. Each round combines
all pairs at once, the way a GPU or a team of threads would.

```python run
import numpy as np

def tree_reduce(x, op, identity):
    """Combine pairs in rounds. Returns (result, rounds)."""
    a = np.asarray(x)
    rounds = 0
    while len(a) > 1:
        if len(a) % 2:                          # pad odd lengths with the identity
            a = np.append(a, identity)
        a = op(a[0::2], a[1::2])                # every pair at once: one parallel round
        rounds += 1
    return (a[0] if len(a) else identity), rounds

x = np.arange(1, 1001)
print("sum:", tree_reduce(x, np.add, 0))
print("max:", tree_reduce(x % 97, np.maximum, -np.inf))
print("product of 1..10:", tree_reduce(np.arange(1, 11), np.multiply, 1))
```

A thousand numbers need only 10 rounds. Many useful reductions have operators that are not
built in, and the art is to find a value type and an associative operator for them. Take the
**mean and variance**, which the obvious formula computes from two separate sums (and which is
numerically poor). Instead, describe a chunk of data by the triple $(n, \bar{x}, M_2)$: its count,
its mean, and the sum of squared deviations from its mean. Two such summaries combine exactly
(Chan, Golub and LeVeque, 1979):

$$ n = n_a + n_b,\quad \delta = \bar{x}_b - \bar{x}_a,\quad \bar{x} = \bar{x}_a + \delta\frac{n_b}{n},\quad M_2 = M_{2,a} + M_{2,b} + \delta^2\frac{n_a n_b}{n}. $$

This operator is associative, so the statistics of a huge dataset can be computed in a tree:
per thread, per node, then across nodes with `MPI_Reduce` and a user-defined operator.

```python run
import numpy as np
from functools import reduce

def summary(chunk):
    chunk = np.asarray(chunk, dtype=float)
    return (len(chunk), chunk.mean(), ((chunk - chunk.mean()) ** 2).sum())

def combine(a, b):
    na, ma, m2a = a
    nb, mb, m2b = b
    n = na + nb
    delta = mb - ma
    return (n, ma + delta * nb / n, m2a + m2b + delta ** 2 * na * nb / n)

rng = np.random.default_rng(42)
data = rng.normal(10.0, 3.0, size=100_000)
parts = [summary(c) for c in np.array_split(data, 16)]          # 16 "threads"
while len(parts) > 1:                                             # tree of combines
    parts = [combine(parts[i], parts[i + 1]) if i + 1 < len(parts) else parts[i]
             for i in range(0, len(parts), 2)]
n, mean, m2 = parts[0]
print(f"tree:  mean {mean:.10f}  variance {m2 / (n - 1):.10f}")
print(f"numpy: mean {data.mean():.10f}  variance {data.var(ddof=1):.10f}")
```

## Scan: the parallel prefix sum

A **scan** (or **prefix sum**) of $x_0, \ldots, x_{n-1}$ with operator $\oplus$ produces all the
running totals. The **inclusive** scan gives $y_i = x_0 \oplus \cdots \oplus x_i$; the
**exclusive** scan gives $y_i = x_0 \oplus \cdots \oplus x_{i-1}$, with $y_0$ the identity:

```text
input       3  1  7  0  4  1  6  3
inclusive   3  4 11 11 15 16 22 25
exclusive   0  3  4 11 11 15 16 22
```

The first parallel algorithm, by Daniel Hillis and Guy Steele (1986), takes $\log_2 n$ steps. In
step $d = 1, 2, 4, \ldots$ every element adds in the element $d$ places to its left (if there is
one), all at once:

```python run
import numpy as np

def hillis_steele(x):
    a = np.asarray(x).copy()
    n, d, step, work = len(a), 1, 0, 0
    while d < n:
        new = a.copy()
        new[d:] = a[d:] + a[:-d]               # every i >= d adds a[i - d], simultaneously
        work += n - d
        a, d, step = new, 2 * d, step + 1
        print(f"after step {step} (d = {d // 2}): {a}")
    return a, step, work

result, steps, work = hillis_steele([3, 1, 7, 0, 4, 1, 6, 3])
print("inclusive scan:", result, f"  steps {steps}, additions {work} (serial: 7)")
```

After step $k$, element $i$ holds the sum of the $2^k$ elements ending at $i$ (or of all of them,
if there are fewer), so $\lceil\log_2 n\rceil$ steps finish the job. The span is logarithmic, but
the work is about $n \log_2 n$ additions instead of $n - 1$: on a billion elements, thirty times
the serial work. With enough processors that does not matter; with $p \ll n$ it does, because
Brent's bound $T_1/p + T_\infty$ is dominated by the work.

Guy Blelloch's 1990 scan is **work-efficient**: $O(n)$ work and $O(\log n)$ span. It runs a tree
reduction up (the **up-sweep**), which leaves partial sums at the internal nodes, then sends
prefixes back down (the **down-sweep**): each node passes to its left child the prefix it
received, and to its right child that prefix plus the left child's sum.

:::example A Blelloch scan, step by step
**Problem.** Compute the exclusive scan of `[3, 1, 7, 0, 4, 1, 6, 3]` with Blelloch's algorithm,
and count the additions.

**Plan.** Store the tree implicitly in the array. Up-sweep: for $d = 1, 2, 4$, the element at
every index $i \equiv 2d - 1 \pmod{2d}$ adds in the element $d$ to its left. Then set the last
element to 0 (the identity). Down-sweep: for $d = 4, 2, 1$, at the same indices, the left element
receives the right one's value and the right one adds in the old left value.

**Solution.**

```python run
import numpy as np

def blelloch(x, verbose=True):
    a = np.asarray(x).copy()
    n = len(a)                                  # a power of 2
    adds = 0
    d = 1
    while d < n:                                # up-sweep (a reduction tree)
        idx = np.arange(2 * d - 1, n, 2 * d)
        a[idx] += a[idx - d]
        adds += len(idx)
        if verbose: print(f"up   d={d}: {a}")
        d *= 2
    a[n - 1] = 0                                # the root's prefix is the identity
    d = n // 2
    while d >= 1:                               # down-sweep
        idx = np.arange(2 * d - 1, n, 2 * d)
        left = a[idx - d].copy()
        a[idx - d] = a[idx]                     # left child gets the parent's prefix
        a[idx] += left                          # right child: prefix + left subtree's sum
        adds += len(idx)
        if verbose: print(f"down d={d}: {a}")
        d //= 2
    return a, adds

result, adds = blelloch([3, 1, 7, 0, 4, 1, 6, 3])
print("exclusive scan:", result, "  additions:", adds)
```

1. Up-sweep, $d = 1$: pairs combine, `[3, 4, 7, 7, 4, 5, 6, 9]`; $d = 2$: `[3, 4, 7, 11, 4, 5, 6, 14]`;
   $d = 4$: the last element becomes the total 25.
2. Clear the root to 0, then sweep down. At $d = 4$ the left half's prefix is 0 and the right
   half's is 11 (the left half's sum); at $d = 2$ and $d = 1$ the same rule splits each half.
3. The result is `[0, 3, 4, 11, 11, 15, 16, 22]` after 14 additions: $n - 1 = 7$ in each sweep.

**Check.** It matches the exclusive scan in the table, and $2(n-1)$ additions is about twice the
serial count, independent of $\log n$: a work-efficient algorithm. The span is $2\log_2 n$ steps.
:::

| Scan | Work | Span | Use when |
|---|---|---|---|
| serial loop | $n - 1$ | $n - 1$ | one core |
| Hillis-Steele | $\approx n \log_2 n$ | $\log_2 n$ | processors $\approx n$ (within a GPU warp or block) |
| Blelloch | $2(n-1)$ | $2\log_2 n$ | $n \gg p$ |
| blocked (below) | $\approx 2n$ | $n/p + \log p$ | multicore CPU, MPI (`MPI_Scan`, `MPI_Exscan`) |

In practice, with $p$ processors and $n \gg p$, the best scan is **blocked**: each processor scans
its own block serially, the $p$ block totals are scanned (by any method), and each processor adds
its block's offset to its elements. GPU libraries (NVIDIA's CUB and Thrust) use this pattern
hierarchically: warp scans inside blocks, block scans across the grid.

## What scans are good for

Scans matter because so many problems that look serial turn out to be scans in disguise.

**Stream compaction** (filtering). Keep the elements of `x` that satisfy a predicate, in order.
Serially you append them one by one, which is a loop-carried dependence on the output position.
In parallel: compute flags (1 if kept), take their exclusive scan, and the scan value of each kept
element *is* its position in the output. Every element then writes itself independently.

```text
x            5 -3  8 -1  0  9 -7  2
keep (>0)    1  0  1  0  0  1  0  1
excl. scan   0  1  1  2  2  2  3  3
output       5  8  9  2           (x[0] -> out[0], x[2] -> out[1], x[5] -> out[2], x[7] -> out[3])
```

The same idea allocates space whenever each thread produces a variable number of outputs: scan
the counts to get each thread's starting offset (you did exactly this for `MPI_Scatterv`
displacements in lesson 5).

**Radix sort.** Sorting integers by one bit is a stable partition: zeros first, ones after, each
group keeping its order. That is two compactions, computed with one scan; repeating it for every
bit from the least significant up sorts the keys. GPU radix sorts (in CUB, Thrust and CuPy) are
built on this, using several bits per pass.

**Linear recurrences.** The recurrence $x_i = a_i x_{i-1} + b_i$ (a running balance with interest
and deposits, an infinite-impulse-response filter, a step of many simulations) looks inherently
serial. But each step is an affine map $f_i(x) = a_i x + b_i$, and $x_i = f_i(f_{i-1}(\cdots f_1(x_0)))$.
Composing affine maps gives an affine map,

$$ (f_j \circ f_i)(x) = a_j(a_i x + b_i) + b_j = (a_j a_i)\,x + (a_j b_i + b_j), $$

and composition is associative. So a scan over the pairs $(a_i, b_i)$ with this operator computes
every $x_i$ in logarithmic span. The same trick underlies the parallel training of modern
state-space sequence models in machine learning.

```python run
import numpy as np

def affine_scan(a, b):
    """Inclusive Hillis-Steele scan of affine maps (A, B): x -> A x + B.
    After the scan, map i is f_i o ... o f_0."""
    A, B = np.asarray(a, float).copy(), np.asarray(b, float).copy()
    n, d = len(A), 1
    while d < n:
        A_new, B_new = A.copy(), B.copy()
        # compose: (later map) o (earlier map) = (A_l A_e, A_l B_e + B_l)
        A_new[d:] = A[d:] * A[:-d]
        B_new[d:] = A[d:] * B[:-d] + B[d:]
        A, B, d = A_new, B_new, 2 * d
    return A, B

rng = np.random.default_rng(0)
n, x0 = 12, 100.0
a = rng.uniform(0.9, 1.1, n)        # e.g. interest factors
b = rng.uniform(-5, 5, n)           # deposits and withdrawals

serial, x = [], x0
for i in range(n):
    x = a[i] * x + b[i]
    serial.append(x)

A, B = affine_scan(a, b)
parallel = A * x0 + B
print("serial  :", np.round(serial[-4:], 6))
print("scan    :", np.round(parallel[-4:], 6))
print("max diff:", np.abs(np.array(serial) - parallel).max())
```

## Sorting in parallel

Sorting is the hardest of the three. Comparison sorts need $\Theta(n \log n)$ work, and the
classic fast serial sorts (quicksort, merge sort) are full of data-dependent decisions and
sequential merging steps.

**Parallel merge sort** is the natural first try: sort the two halves in parallel (tasks, as in
lesson 4), then merge. With a serial merge the span is $n + n/2 + n/4 + \cdots \approx 2n$, so the
parallelism is only about $\log n$. A parallel merge (split both sequences at matching positions
found by binary search, and merge the pieces independently) brings the span down to
$O(\log^2 n)$ or better; this is what multicore libraries do.

**Sorting networks** take a different approach: a fixed sequence of **compare-exchange**
operations, chosen in advance and independent of the data. Every comparison in a stage involves
different elements, so a stage is perfectly data parallel, with no branches that depend on the
data except the swap itself: ideal for GPUs and SIMD units. Ken Batcher's **bitonic sort** (1968)
sorts $n = 2^k$ elements in $\frac{k(k+1)}{2}$ stages of $n/2$ compare-exchanges each. It
repeatedly builds **bitonic sequences** (ones that rise then fall) and merges them.

:::example Bitonic sort as data-parallel stages
**Problem.** Sort 8 numbers with a bitonic network written in NumPy, and count the stages. How
does the work compare with a serial sort?

**Plan.** In each stage, element $i$ is paired with partner $i \oplus j$ (bitwise XOR). Whether
the pair is put in ascending or descending order depends on bit $k$ of $i$, where $k$ is the size
of the bitonic sequences being merged. All pairs of a stage are compared at once.

**Solution.**

```python run
import numpy as np

def bitonic_sort(x, verbose=False):
    a = np.array(x)
    n = len(a)                                 # a power of 2
    i = np.arange(n)
    stages = 0
    k = 2
    while k <= n:                              # size of the sequences being merged
        j = k // 2
        while j >= 1:                          # distance between compared elements
            partner = i ^ j
            first = i < partner                # each pair once, from its lower index
            lo, hi = i[first], partner[first]
            ascending = (lo & k) == 0
            x_lo, x_hi = a[lo].copy(), a[hi].copy()
            swap = np.where(ascending, x_lo > x_hi, x_lo < x_hi)
            a[lo[swap]], a[hi[swap]] = x_hi[swap], x_lo[swap]   # all swaps at once
            stages += 1
            if verbose:
                print(f"k={k} j={j}: {a}")
            j //= 2
        k *= 2
    return a, stages

result, stages = bitonic_sort([5, 2, 7, 1, 8, 3, 6, 4], verbose=True)
print("sorted:", result, " stages:", stages)
rng = np.random.default_rng(1)
for n in [64, 1024, 2 ** 16]:
    x = rng.integers(0, 10 ** 6, n)
    s, st = bitonic_sort(x)
    print(f"n = {n:>6}: correct {np.array_equal(s, np.sort(x))}, {st} stages, "
          f"{st * n // 2:>9} comparisons (n log2 n = {int(n * np.log2(n)):>9})")
```

1. For $n = 8$ ($k = 3$) there are $3 \cdot 4/2 = 6$ stages: one to make bitonic pairs, two to make
   sorted fours from them, three to merge the final bitonic eight.
2. Each stage does $n/2$ independent compare-exchanges, so the span is $O(\log^2 n)$.
3. The work is $\frac{n}{2}\cdot\frac{k(k+1)}{2} = O(n\log^2 n)$, more than an optimal sort's
   $O(n \log n)$: for $2^{16}$ elements, $(k+1)/4 = 4.25$ times $n \log_2 n$ comparisons.

**Check.** The network sorts every input (the tests compare with `np.sort`), because its sequence
of comparisons does not depend on the data. Extra work is the price of perfect regularity, which
is why bitonic sort is used for small and medium arrays on GPUs (often inside a block, in shared
memory), while radix sort wins for large arrays of keys.
:::

For **distributed memory**, the standard algorithm is **sample sort**, a parallel generalisation
of quicksort with $p - 1$ pivots at once. Each of the $p$ MPI ranks sorts its local data and picks a
few regularly spaced samples; the samples are gathered and sorted, and $p - 1$ **splitters** are
chosen from them and broadcast. Each rank then partitions its data into $p$ buckets by the
splitters and sends bucket $j$ to rank $j$ (one `MPI_Alltoallv`), and each rank finally sorts or
merges what it received. With good sampling every rank ends up with about $n/p$ keys, and the data
crosses the network only once. Sample sort and its relatives win the large-scale sorting
benchmarks.

**Odd-even transposition sort** is the simplest parallel sort: in alternating rounds, compare-
exchange pairs $(0,1), (2,3), \ldots$ then $(1,2), (3,4), \ldots$. After $n$ rounds the array is
sorted. With one element per processor it runs on a line of processors with only neighbour
communication; with blocks of $n/p$ elements per MPI rank (each "compare-exchange" becoming a
merge-split of two sorted blocks), $p$ rounds suffice. It is a useful exercise in MPI and the
easiest parallel sort to prove correct.

:::warning Common mistakes
1. **Reducing or scanning with a non-associative operator.** Subtraction, division and averaging
   pairs ("mean of means" with unequal counts) give results that depend on the tree shape. Find
   an associative formulation, such as the $(n, \bar{x}, M_2)$ triple.
2. **Expecting identical floating-point results.** Floating-point addition is only approximately
   associative, so parallel sums differ in the last bits from serial ones (and often have *smaller*
   error). Compare with a tolerance.
3. **Confusing inclusive and exclusive scans.** Compaction and offset computation need the
   exclusive scan; an off-by-one here writes every element one slot too far.
4. **Choosing the work-inefficient scan for large $n$ and few processors.** Hillis-Steele does
   $\log_2 n$ times too much work; use a blocked or Blelloch scan unless $p \approx n$.
5. **Forgetting the padding identity.** Padding a max-reduction with 0 gives a wrong answer for
   all-negative data; pad with $-\infty$ (or the type's minimum).
6. **Using a comparison sort for integer keys on a GPU.** Radix sort, built from scans, is usually
   much faster for integers and floats.
:::

:::quiz Quick check
- q: "Which operators can be used directly in a parallel tree reduction (giving the same result as the serial left-to-right order)? Select all that apply."
  type: multi
  options: ["Integer addition", "`max`", "Subtraction", "Composition of affine maps $(a, b)$", "Taking the average of two numbers"]
  answer: [A, B, D]
  solution: |
    1. A tree reduction is correct exactly for associative operators.
    2. Integer addition (A) and `max` (B) are associative.
    3. Composition of functions is always associative, and affine maps compose to affine maps (D).
    4. Subtraction (C) is not: $(5 - 3) - 1 = 1$ but $5 - (3 - 1) = 3$.
    5. Averaging pairs (E) is not: $\text{avg}(\text{avg}(1, 2), 3) = 2.25$ but $\text{avg}(1, \text{avg}(2, 3)) = 1.75$.
    6. So **A, B and D**.
- q: "What is the exclusive sum-scan of `[2, 0, 5, 1]`?"
  options: ["`[2, 2, 7, 8]`", "`[0, 2, 2, 7]`", "`[0, 2, 7, 8]`", "`[2, 0, 5, 1]`"]
  answer: B
  solution: |
    1. The exclusive scan puts at position $i$ the sum of the elements *before* $i$, starting with the identity 0.
    2. Position 0: 0. Position 1: 2. Position 2: 2 + 0 = 2. Position 3: 2 + 0 + 5 = 7. So **B**.
    3. A is the inclusive scan. C skips the zero. D is the input.
- q: "How many additions do the Hillis-Steele and Blelloch scans do on $n = 1024$ elements?"
  options: ["Both about 1,023", "Hillis-Steele about 9,217; Blelloch 2,046", "Hillis-Steele 2,046; Blelloch about 9,217", "Both about 10,240"]
  answer: B
  solution: |
    1. Hillis-Steele: in step with distance $d$, $n - d$ elements add, for $d = 1, 2, \ldots, 512$: $10 \cdot 1024 - 1023 = 9{,}217$.
    2. Blelloch: $n - 1 = 1023$ additions in the up-sweep and $1023$ in the down-sweep: $2{,}046$.
    3. So **B**. A is the serial count; C swaps the two; D is $n \log_2 n$ for both, ignoring the details.
- q: "A bitonic network sorts $n = 2^{10}$ elements. How many compare-exchange stages does it have?"
  options: ["10", "55", "100", "1024"]
  answer: B
  solution: |
    1. With $n = 2^k$, bitonic sort has $k(k+1)/2$ stages.
    2. $k = 10$: $10 \cdot 11 / 2 = 55$. So **B**.
    3. A is $\log_2 n$, the depth of a tree reduction. C is $k^2$. D is $n$, the number of rounds of odd-even transposition sort.
:::

## Exercises

:::exercise [easy] A tree reduction
Write `tree_reduce(values, op, identity)` that combines adjacent pairs in rounds (padding an odd
length with `identity`) and returns `(result, rounds)`. `op` takes two NumPy arrays and combines
them elementwise. An empty input returns `(identity, 0)`.

```python starter
import numpy as np

def tree_reduce(values, op, identity):
    pass
```

```python tests
import numpy as np
assert tree_reduce(np.arange(1, 9), np.add, 0) == (36, 3)
assert tree_reduce(np.arange(1, 1001), np.add, 0) == (500500, 10)
assert tree_reduce(np.array([-5, -2, -9]), np.maximum, -10**9) == (-2, 2)
assert tree_reduce(np.array([7]), np.add, 0) == (7, 0)
assert tree_reduce(np.array([], dtype=int), np.add, 0) == (0, 0)
```

:::solution
```python
import numpy as np

def tree_reduce(values, op, identity):
    a = np.asarray(values)
    if len(a) == 0:
        return identity, 0
    rounds = 0
    while len(a) > 1:
        if len(a) % 2:
            a = np.append(a, identity)
        a = op(a[0::2], a[1::2])
        rounds += 1
    return a[0].item(), rounds
```
Each round halves the length (rounding up), so there are $\lceil \log_2 n \rceil$ rounds. The
third test is why the identity matters: padding a maximum of negative numbers with 0 would
return 0.
:::
:::

:::exercise [easy] Exclusive from inclusive
Write `inclusive_scan(x)` (using `np.cumsum`) and `exclusive_scan(x)` built from it: shift right
by one and put 0 first. Also write `total_from_exclusive(x, ex)` returning the total sum using only
the last elements of `x` and `ex`.

```python starter
import numpy as np

def inclusive_scan(x):
    pass

def exclusive_scan(x):
    pass

def total_from_exclusive(x, ex):
    pass
```

```python tests
import numpy as np
x = np.array([3, 1, 7, 0, 4, 1, 6, 3])
assert list(inclusive_scan(x)) == [3, 4, 11, 11, 15, 16, 22, 25]
assert list(exclusive_scan(x)) == [0, 3, 4, 11, 11, 15, 16, 22]
assert total_from_exclusive(x, exclusive_scan(x)) == 25
assert list(exclusive_scan(np.array([5]))) == [0]
```

:::solution
```python
import numpy as np

def inclusive_scan(x):
    return np.cumsum(x)

def exclusive_scan(x):
    inc = np.cumsum(x)
    return np.concatenate(([0], inc[:-1])).astype(inc.dtype)

def total_from_exclusive(x, ex):
    return ex[-1] + x[-1]
```
The exclusive scan drops the last running total, so to recover the grand total you add the last
input back. That is exactly what a compaction needs: the exclusive scan of the flags gives each
kept element's position, and `ex[-1] + flags[-1]` gives the length of the output.
:::
:::

:::exercise [medium] Stream compaction with a scan
Write `compact(x, keep)` where `keep` is a boolean array. Do it the parallel way: compute the
exclusive scan of `keep` (as integers), allocate an output of the right length, and scatter each
kept element to its position with one vectorised assignment. Do **not** use `x[keep]` for the
result (the tests compare against it).

```python starter
import numpy as np

def compact(x, keep):
    pass
```

```python tests
import numpy as np
x = np.array([5, -3, 8, -1, 0, 9, -7, 2])
assert list(compact(x, x > 0)) == [5, 8, 9, 2]
rng = np.random.default_rng(3)
for _ in range(20):
    y = rng.integers(-100, 100, rng.integers(0, 50))
    k = y % 3 == 0
    assert np.array_equal(compact(y, k), y[k])
assert len(compact(np.array([1, 2]), np.array([False, False]))) == 0
```

:::hint
`flags = keep.astype(int)`; `pos = np.cumsum(flags) - flags` is the exclusive scan; the output
length is `pos[-1] + flags[-1]` (or 0 for an empty input). With `idx = np.nonzero(flags)[0]`
(the indices of the kept elements), one assignment `out[pos[idx]] = x[idx]` moves every kept
element to its slot. The point is that the output *positions* come from the scan.
:::

:::solution
```python
import numpy as np

def compact(x, keep):
    x = np.asarray(x)
    flags = np.asarray(keep).astype(np.int64)
    if len(flags) == 0:
        return x[:0]
    pos = np.cumsum(flags) - flags                 # exclusive scan: output slot of each element
    out = np.empty(pos[-1] + flags[-1], dtype=x.dtype)
    idx = np.nonzero(flags)[0]                     # the threads whose flag is set
    out[pos[idx]] = x[idx]                         # each writes itself, independently
    return out
```
On a GPU each thread computes its flag, a scan kernel computes the positions, and each thread with
a set flag writes its element to `out[pos[i]]`. No two threads write the same slot, so no
synchronisation is needed, and the output keeps the input order. The whole filter has span
$O(\log n)$.
:::
:::

:::exercise [medium] Hillis-Steele with a work count
Write `hillis_steele(x, op=np.add)` returning `(inclusive_scan, steps, ops)`, where `ops` counts the
individual applications of the operator. Each step must update all elements at once (compute the
new array from the old one).

```python starter
import numpy as np

def hillis_steele(x, op=np.add):
    pass
```

```python tests
import numpy as np
r, s, w = hillis_steele(np.array([3, 1, 7, 0, 4, 1, 6, 3]))
assert list(r) == [3, 4, 11, 11, 15, 16, 22, 25] and s == 3 and w == 17
r, s, w = hillis_steele(np.arange(1024))
assert np.array_equal(r, np.cumsum(np.arange(1024))) and s == 10 and w == 9217
r, s, w = hillis_steele(np.array([4, 1, 5, 2]), np.maximum)
assert list(r) == [4, 4, 5, 5]
assert hillis_steele(np.array([9]))[1:] == (0, 0)
```

:::solution
```python
import numpy as np

def hillis_steele(x, op=np.add):
    a = np.asarray(x).copy()
    n = len(a)
    d = 1
    steps = ops = 0
    while d < n:
        new = a.copy()
        new[d:] = op(a[d:], a[:-d])
        ops += n - d
        a = new
        d *= 2
        steps += 1
    return a, steps, ops
```
Computing `new` from the old `a` matters: an in-place update `a[d:] = a[d:] + a[:-d]` happens to
work in NumPy (which buffers overlapping operands) but on real hardware threads would read values
already updated in the same step, which is why GPU implementations use two buffers ("double
buffering"). The work is $\sum_{k} (n - 2^k) = n\lceil\log_2 n\rceil - (2^{\lceil\log_2 n\rceil} - 1)$:
9,217 for $n = 1024$, against 1,023 serially.
:::
:::

:::exercise [hard] Blelloch scan for any operator
Write `blelloch_scan(x, op, identity)` computing the **exclusive** scan of an array whose length is
a power of 2, with the up-sweep and down-sweep from the worked example. Return `(result, ops)`.
`op(a, b)` combines elementwise, with `a` the earlier (left) operand. Take care with order: for a
non-commutative operator, the right child's prefix is `op(prefix, left_sum)`.

```python starter
import numpy as np

def blelloch_scan(x, op, identity):
    pass
```

```python tests
import numpy as np
r, ops = blelloch_scan(np.array([3, 1, 7, 0, 4, 1, 6, 3]), np.add, 0)
assert list(r) == [0, 3, 4, 11, 11, 15, 16, 22] and ops == 14
x = np.arange(1, 257)
r, ops = blelloch_scan(x, np.add, 0)
assert np.array_equal(r, np.cumsum(x) - x) and ops == 510
r, _ = blelloch_scan(np.array([2, 7, 1, 8, 2, 8, 1, 8]), np.maximum, -1)
assert list(r) == [-1, 2, 7, 7, 8, 8, 8, 8]
# a non-commutative operator: string concatenation
s = np.array(list("abcdefgh"), dtype=object)
r, _ = blelloch_scan(s, lambda a, b: a + b, "")
assert list(r) == ["", "a", "ab", "abc", "abcd", "abcde", "abcdef", "abcdefg"]
```

:::hint
Up-sweep: `a[idx] = op(a[idx - d], a[idx])` (left subtree first). Down-sweep: save
`left = a[idx - d].copy()`, set `a[idx - d] = a[idx]` (the prefix for the left child), then
`a[idx] = op(a[idx], left)` (the prefix, followed by the left subtree's total). Count `len(idx)`
operations per level in each sweep.
:::

:::solution
```python
import numpy as np

def blelloch_scan(x, op, identity):
    a = np.asarray(x).copy()
    n = len(a)
    ops = 0
    d = 1
    while d < n:                                   # up-sweep
        idx = np.arange(2 * d - 1, n, 2 * d)
        a[idx] = op(a[idx - d], a[idx])
        ops += len(idx)
        d *= 2
    a[n - 1] = identity
    d = n // 2
    while d >= 1:                                  # down-sweep
        idx = np.arange(2 * d - 1, n, 2 * d)
        left = a[idx - d].copy()
        a[idx - d] = a[idx]
        a[idx] = op(a[idx], left)
        ops += len(idx)
        d //= 2
    return a, ops
```
The string test catches order mistakes: with concatenation, `op(left, prefix)` would build
`"ba..."` instead of `"ab..."`. In the down-sweep each node holds the prefix of everything to its
left in the whole array; its left child has the same prefix, and its right child's prefix is that
prefix followed by the left subtree. The operation count is $2(n - 1)$, independent of the tree
depth: the scan is work-efficient, and its span, $2\log_2 n$ levels, is only twice that of a
reduction.
:::
:::

:::exercise [hard] Solving a recurrence with a scan
Write `recurrence(a, b, x0)` returning the array of $x_1, \ldots, x_n$ for $x_i = a_i x_{i-1} + b_i$,
computed **without a loop over the elements**: use a Hillis-Steele scan (a loop over the
$\lceil\log_2 n\rceil$ steps is fine) on the affine maps $(a_i, b_i)$, then apply the composed maps
to $x_0$. Return `(xs, steps)`.

```python starter
import numpy as np

def recurrence(a, b, x0):
    pass
```

```python tests
import numpy as np
xs, steps = recurrence([2, 2, 2], [0, 0, 0], 1.0)
assert np.allclose(xs, [2, 4, 8]) and steps == 2
xs, _ = recurrence([1, 1, 1, 1], [1, 2, 3, 4], 0.0)
assert np.allclose(xs, [1, 3, 6, 10]), "a = 1 gives a plain prefix sum"
rng = np.random.default_rng(7)
a = rng.uniform(0.5, 1.5, 1000); b = rng.normal(size=1000)
ref, x = [], 3.0
for ai, bi in zip(a, b):
    x = ai * x + bi
    ref.append(x)
xs, steps = recurrence(a, b, 3.0)
assert steps == 10 and np.allclose(xs, ref, rtol=1e-9, atol=1e-9)
```

:::hint
Keep arrays `A` and `B`. In each step with distance `d`, element `i >= d` becomes the composition
of the map at `i` (later) after the map at `i - d` (earlier):
`A_new[d:] = A[d:] * A[:-d]` and `B_new[d:] = A[d:] * B[:-d] + B[d:]`. At the end, `xs = A * x0 + B`.
:::

:::solution
```python
import numpy as np

def recurrence(a, b, x0):
    A = np.asarray(a, dtype=float).copy()
    B = np.asarray(b, dtype=float).copy()
    n, d, steps = len(A), 1, 0
    while d < n:
        A_new, B_new = A.copy(), B.copy()
        A_new[d:] = A[d:] * A[:-d]
        B_new[d:] = A[d:] * B[:-d] + B[d:]
        A, B = A_new, B_new
        d *= 2
        steps += 1
    return A * x0 + B, steps
```
After the scan, $(A_i, B_i)$ is the single affine map $f_i \circ \cdots \circ f_1$, so
$x_i = A_i x_0 + B_i$ for every $i$ at once. The order inside the composition matters (affine
maps do not commute): the later map is applied to the result of the earlier one. With $a_i = 1$ the
recurrence is a prefix sum, so the plain scan is a special case. This technique extends to vector
recurrences with matrices $A_i$, at the cost of matrix products in the scan.
:::
:::

:::exercise [hard] Odd-even transposition sort
Write `odd_even_sort(x)` returning `(sorted_array, rounds)`. In round $r = 0, 1, 2, \ldots$,
compare-exchange all pairs $(i, i+1)$ with $i$ even when $r$ is even and $i$ odd when $r$ is odd, all
at once with NumPy. Stop after the first full pair of rounds (one even, one odd) in which nothing
was swapped, or after $n$ rounds, whichever comes first; count all rounds performed. Then check
the classic bound: the array is always sorted after $n$ rounds.

```python starter
import numpy as np

def odd_even_sort(x):
    pass
```

```python tests
import numpy as np
s, r = odd_even_sort(np.array([5, 2, 7, 1, 8, 3, 6, 4]))
assert list(s) == [1, 2, 3, 4, 5, 6, 7, 8] and r <= 8
s, r = odd_even_sort(np.arange(10))
assert list(s) == list(range(10)) and r == 2, "already sorted: one quiet even and odd round"
s, r = odd_even_sort(np.arange(10)[::-1].copy())
assert list(s) == list(range(10)) and r == 10, "reversed input needs all n rounds"
rng = np.random.default_rng(5)
for _ in range(50):
    x = rng.integers(0, 20, rng.integers(1, 40))
    s, r = odd_even_sort(x)
    assert np.array_equal(s, np.sort(x)) and r <= max(len(x), 2)
```

:::hint
For round `r`, the left indices are `lo = np.arange(r % 2, n - 1, 2)` and the right ones `lo + 1`.
Compute `swap = a[lo] > a[lo + 1]`, then exchange the swapped pairs with copies. Keep a count of
consecutive rounds without swaps; stop when it reaches 2.
:::

:::solution
```python
import numpy as np

def odd_even_sort(x):
    a = np.asarray(x).copy()
    n = len(a)
    rounds = quiet = 0
    while rounds < n and quiet < 2:
        lo = np.arange(rounds % 2, n - 1, 2)
        hi = lo + 1
        swap = a[lo] > a[hi]
        if swap.any():
            left, right = a[lo[swap]].copy(), a[hi[swap]].copy()
            a[lo[swap]], a[hi[swap]] = right, left
            quiet = 0
        else:
            quiet += 1
        rounds += 1
    return a, rounds
```
Each round is one data-parallel step of independent compare-exchanges between neighbours, so the
algorithm maps directly onto a line of processors. The theorem that $n$ rounds always suffice can
be proved with the **0-1 principle** (Knuth): a network of compare-exchanges sorts all inputs if it
sorts all inputs of 0s and 1s, and for 0-1 inputs each 1 moves steadily right once it starts
moving. The total work, $O(n^2)$, is poor for one element per processor, but with $p$ MPI ranks
each holding a sorted block of $n/p$ keys, the same pattern of $p$ merge-split rounds is a simple
and reasonable distributed sort.
:::
:::

:::summary
- A **reduction** with an **associative** operator runs as a tree: work $n - 1$, span $\lceil\log_2 n\rceil$. Pad with the operator's **identity**. Clever value types, like $(n, \bar{x}, M_2)$ for mean and variance, make more problems reductions.
- A **scan** gives all prefix results, **inclusive** or **exclusive**. **Hillis-Steele** has span $\log_2 n$ but work $\approx n\log_2 n$; **Blelloch**'s up-sweep and down-sweep are **work-efficient** ($2(n-1)$ operations, span $2\log_2 n$); blocked scans suit $n \gg p$.
- Scans turn serial-looking problems parallel: **stream compaction** (positions from an exclusive scan of flags), offsets and allocation, **radix-sort** splits, and **linear recurrences** via scans of composed affine maps.
- Parallel sorting: merge sort needs a parallel merge to have small span; **bitonic sort** is a data-independent network of $\frac{k(k+1)}{2}$ stages for $n = 2^k$ ($O(n\log^2 n)$ work), ideal for GPUs; **sample sort** with splitters and one all-to-all is the distributed-memory workhorse; **odd-even transposition** sort needs $n$ neighbour-only rounds.
- Always weigh work against span: an algorithm with more work but logarithmic span wins only when there are enough processors to absorb the extra work.
:::
