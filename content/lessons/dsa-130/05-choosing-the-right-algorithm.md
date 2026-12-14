---
title: "Choosing the right algorithm"
minutes: 60
objectives:
  - "Explain why constant factors and input sizes matter as well as big-O"
  - "Describe what Python's `sorted`/`list.sort` (Timsort) and set membership cost, and use them well"
  - "Compare repeated linear search, sort-then-binary-search and sets by counting total work for many queries"
  - "Apply a checklist to choose an approach, then confirm the choice by measuring"
---

An online shop has 50,000 product codes in stock, and every evening it must check 10,000
order lines against them. You now know three ways to answer "is this code in stock?":
scan the list each time, sort it once and binary-search it, or put the codes in a set. Which
should you choose? Big-O gives a first answer, but real decisions also depend on constant
factors, on how many times you will search, on whether the data changes, and on what
Python already does for you in fast C code. This lesson pulls the module together into a
practical skill: choosing an algorithm on purpose, then checking the choice with
measurements.

## Big-O is not the whole story

Big-O tells you how cost **grows**. It deliberately hides two things that matter in
practice: the **constant factor** (how much each step costs) and **small inputs** (where the
growth has not kicked in yet).

**Constant factors.** Here are two linear searches. Both are $\Theta(n)$. One is a loop you
write in Python; the other is the `in` operator on a list, whose loop runs inside the Python
interpreter's C code.

```python run
import time

def python_loop_search(a, target):
    for x in a:
        if x == target:
            return True
    return False

a = list(range(200_000))
target = -1                                   # absent: the worst case
for name, f in [("Python loop", python_loop_search),
                ("built-in 'in'", lambda a, t: t in a)]:
    best = float("inf")
    for _ in range(3):
        start = time.perf_counter()
        f(a, target)
        best = min(best, time.perf_counter() - start)
    print(f"{name:>14}: {best * 1000:7.2f} ms")
```

Same algorithm, same big-O, yet the built-in is typically 5 to 20 times faster. Each step of
the Python loop is interpreted bytecode; each step of the C loop is a few machine
instructions.

**Crossovers.** Suppose algorithm A costs $100\,n \log_2 n$ steps and algorithm B costs
$n^2$. A is asymptotically better, but where does it actually start winning?

```python run
import math
A = lambda n: 100 * n * math.log2(n)
B = lambda n: n ** 2
n = 2
while A(n) >= B(n):
    n += 1
print("A beats B from n =", n)
for m in [10, 100, 1000, 10_000, 100_000]:
    print(f"n = {m:>7}: A = {A(m):>14,.0f}   B = {B(m):>14,}")
```

Below about a thousand items, the "worse" quadratic algorithm wins. This is why practical
sorting libraries are **hybrids**: they use a fast $n \log n$ method on big inputs but switch
to insertion sort on small pieces, where its tiny constant factor and simple inner loop win.

:::tip The two lessons of constant factors
1. For small inputs, the simplest code is usually fast enough, and sometimes the fastest.
2. Before writing a clever algorithm in Python, check whether a built-in already does the
   job in C. It often wins by a factor of ten before big-O even enters the picture.
:::

## What Python's built-ins really cost

**Sorting.** `sorted(iterable)` returns a new sorted list; `a.sort()` sorts a list in place
and returns `None`. Both use **Timsort**, an algorithm Tim Peters designed for Python in
2002 and later adopted by Java (for sorting objects), Android and other platforms. Its key
properties:

* **$O(n \log n)$ comparisons in the worst case**, like the best general-purpose sorts.
* **Adaptive**: it scans for **runs**, stretches that are already in order (or in strictly
  reverse order, which it flips), and merges them. Already sorted or reversed input takes
  only $O(n)$ time.
* **Stable**: equal keys keep their original order.
* **A hybrid**: short runs are extended to a minimum length (between 32 and 64 items) with
  **binary insertion sort**, the very algorithm from lesson 4's last coding exercise.
* Written in C, so its constant factor is tiny compared with any sort you write in Python.

```python run
import random, time

def insertion_sort(a):
    for i in range(1, len(a)):
        key, j = a[i], i - 1
        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = key

def best_time(f, make_input, repeat=3):
    best = float("inf")
    for _ in range(repeat):
        data = make_input()                      # fresh copy, outside the timing
        start = time.perf_counter()
        f(data)
        best = min(best, time.perf_counter() - start)
    return best

n = 2000
rand = [random.random() for _ in range(n)]
print(f"insertion sort, random, n={n}: {best_time(insertion_sort, lambda: list(rand)) * 1000:8.2f} ms")
print(f"sorted(),       random, n={n}: {best_time(sorted, lambda: list(rand)) * 1000:8.3f} ms")

big = [random.random() for _ in range(200_000)]
already = sorted(big)
print(f"sorted(), 200,000 random:        {best_time(sorted, lambda: big) * 1000:8.2f} ms")
print(f"sorted(), 200,000 already sorted: {best_time(sorted, lambda: already) * 1000:8.2f} ms")
```

The built-in sorts 2,000 numbers hundreds of times faster than our insertion sort, and an
already sorted list of 200,000 items is far quicker to sort than a shuffled one: Timsort
finds a single run and stops. **Use `sorted` and `list.sort` in real code.** You write your
own sorts to understand them, not to use them.

The `key` argument tells the sort what to compare, and `reverse=True` sorts in decreasing
order. Because the sort is stable, you can sort by several criteria either with a **tuple
key** or with **two passes**, least important criterion first:

```python run
students = [("Maya", 88), ("Ali", 92), ("Chen", 88), ("Bea", 92), ("Dev", 75)]

# One pass with a tuple key: grade high to low, then name A to Z.
print(sorted(students, key=lambda s: (-s[1], s[0])))

# Two stable passes: secondary key first, then primary key.
by_name = sorted(students, key=lambda s: s[0])
print(sorted(by_name, key=lambda s: s[1], reverse=True))
```

Both print the same order. (The `-s[1]` trick only works for numbers; the two-pass method
works for any keys.) Python guarantees that `reverse=True` keeps equal keys in their
original order too, so the second pass does not undo the first.

**Other built-ins.** `min`, `max`, `sum`, `len`, `any`, `all`, `list.count` and `list.index`
are all implemented in C. All except `len` (which is $O(1)$) take $O(n)$ time, so call them
once outside a loop, not on every iteration. The `bisect` module (lesson 3) gives
$O(\log n)$ searches on a sorted list, and `heapq.nsmallest(k, a)` finds the $k$ smallest
items in $O(n \log k)$ time without sorting everything.

## Membership: list versus set

"Is `x` in this collection?" is one of the most common questions a program asks, and the
choice of collection changes its cost completely.

* **List**: `x in a` compares `x` with each element in turn: $O(n)$.
* **Set** (and dict keys): `x in s` takes $O(1)$ time **on average**, however large the set.

How can a set answer without looking at every element? It uses **hashing**: from the value
`x` itself, Python computes a number called its **hash**, and from that number works out
where in its internal table `x` would be stored. It then looks only there (and, rarely, at a
few neighbours). You will build a hash table yourself in the Level 2 data structures module.
For now, know the consequences:

| | list | set | sorted list + `bisect` |
|---|---|---|---|
| build from $n$ items | $O(n)$ | $O(n)$ on average | $O(n \log n)$ |
| `x in …` | $O(n)$ | $O(1)$ on average | $O(\log n)$ |
| keeps order and duplicates | yes | no | sorted order, duplicates kept |
| "smallest item $\ge x$", "items between $a$ and $b$" | $O(n)$ | $O(n)$ | $O(\log n)$ |
| items must be | anything | **hashable** (numbers, strings, tuples; not lists) | comparable with `<` |
| memory | compact | several times more | compact |

```python run
import random, time

n = 20_000
items = list(range(0, 2 * n, 2))                 # n even numbers
queries = [random.randrange(2 * n) for _ in range(1000)]

start = time.perf_counter()
hits_list = sum(1 for q in queries if q in items)
t_list = time.perf_counter() - start

start = time.perf_counter()
item_set = set(items)                            # building the set counts too!
hits_set = sum(1 for q in queries if q in item_set)
t_set = time.perf_counter() - start

print(f"list: {hits_list} hits in {t_list * 1000:8.2f} ms")
print(f"set:  {hits_set} hits in {t_set * 1000:8.2f} ms  (including building the set)")
```

Even counting the cost of building it, the set wins by a large factor, and the gap grows with
both $n$ and the number of queries. The set's price is memory and the loss of order: when
you need "the nearest value" or "everything between 60 and 79", a sorted list with `bisect`
is the right tool instead.

:::example The evening stock check
**Problem.** A shop has $n = 50{,}000$ product codes and must check $k = 10{,}000$ order lines
against them. Compare the three approaches by counting basic steps, then confirm with a
scaled-down measurement.

**Plan.** Count total work for each approach, including any preparation, using average costs.

**Solution.**

1. **Repeated linear search**: about $n/2$ comparisons per present code and $n$ per absent
   one, so between $k n / 2$ and $k n$: from $2.5 \times 10^8$ to $5 \times 10^8$ comparisons.
2. **Sort once, then binary search**: sorting costs about $n \log_2 n \approx 50{,}000 \times 15.6
   \approx 7.8 \times 10^5$ comparisons, and each query about $\log_2 n \approx 16$, so
   $16 \times 10^4 = 1.6 \times 10^5$ more. Total: about $9.4 \times 10^5$.
3. **Set**: building it costs about $n = 5 \times 10^4$ steps, then about 1 step per query,
   $10^4$ more. Total: about $6 \times 10^4$.

So the set does several thousand times less work than repeated linear search and about 15
times less than sorting plus binary search. Now measure with $n = 20{,}000$ and $k = 2{,}000$
(scaled down so the slow version finishes quickly):

```python run
import random, time
from bisect import bisect_left

random.seed(42)
stock = random.sample(range(1_000_000), 20_000)
orders = [random.choice(stock) if random.random() < 0.8 else random.randrange(1_000_000)
          for _ in range(2_000)]

def by_list(stock, orders):
    return sum(1 for code in orders if code in stock)

def by_bisect(stock, orders):
    s = sorted(stock)
    count = 0
    for code in orders:
        i = bisect_left(s, code)
        if i < len(s) and s[i] == code:
            count += 1
    return count

def by_set(stock, orders):
    s = set(stock)
    return sum(1 for code in orders if code in s)

for f in (by_list, by_bisect, by_set):
    start = time.perf_counter()
    result = f(stock, orders)
    print(f"{f.__name__:>10}: {result} in stock, {(time.perf_counter() - start) * 1000:8.2f} ms")
```

**Check.** All three agree on the count. The list version is by far the slowest even though
its inner loop runs in C; the sorted and set versions are both fast, with the set ahead. The
measured ratios are smaller than the step counts predict because the list scan's steps are
cheap C comparisons while `bisect` and the comprehension add Python-level overhead per query.
That is the constant-factor lesson again: counting predicts the winner, measuring tells you
by how much.
:::

## A checklist for choosing

When you face a choice of algorithm or data structure, work through these questions.

1. **How big is $n$, now and in a year?** For a few hundred items, almost anything is fast;
   choose the clearest code. For millions, the growth rate decides everything.
2. **How many times will you do each operation?** One search: scan. Thousands of searches on
   the same data: prepare it once (set, dict or sorted list) and query cheaply. Preparation
   pays off when the number of queries is more than a handful.
3. **Does the data change between queries?** A set absorbs insertions in $O(1)$; keeping a
   list sorted costs $O(n)$ per insertion (`insort` must shift elements).
4. **What questions will you ask?** Exact membership: set. Order-based questions (smallest,
   nearest, ranges, rank): sorted list with `bisect`. Counting: dict (or `collections.Counter`).
5. **What do you know about the input?** Nearly sorted data favours adaptive algorithms
   (insertion sort, Timsort). Data that must keep duplicates or order rules out a plain set.
6. **Is there a built-in?** `sorted`, `set`, `dict`, `bisect`, `heapq`, `min`, `max` are
   correct, tested and fast. Prefer them to hand-written code.
7. **Measure.** Time the realistic case with honest timing (lesson 1). If the program is
   slow, measure *where* the time goes before changing anything: Python's `cProfile` module
   reports how long each function takes.

:::note Premature optimisation
Donald Knuth wrote in 1974, in *Structured Programming with go to Statements*: "We should
forget about small efficiencies, say about 97% of the time: premature optimization is the
root of all evil. Yet we should not pass up our opportunities in that critical 3%." The
first half warns against making code complicated to save microseconds nobody will notice.
The second half matters just as much: choosing a $\Theta(n)$ approach instead of a
$\Theta(n^2)$ one is not a small efficiency, and it is usually no harder to write.
:::

:::example Removing duplicates while keeping order
**Problem.** Given a list of user IDs, return the IDs with duplicates removed, keeping the
order in which each ID first appears. Compare a list-based and a set-based solution.

**Plan.** Both build an output list. The question is how each one checks "have I already
seen this ID?".

**Solution.**

```python run
import random, time

def dedupe_slow(ids):
    out = []
    for x in ids:
        if x not in out:          # O(len(out)) each time
            out.append(x)
    return out

def dedupe_fast(ids):
    seen = set()
    out = []
    for x in ids:
        if x not in seen:         # O(1) on average
            seen.add(x)
            out.append(x)
    return out

ids = [random.randrange(5000) for _ in range(10_000)]
for f in (dedupe_slow, dedupe_fast):
    start = time.perf_counter()
    r = f(ids)
    print(f"{f.__name__:>12}: {len(r)} unique, {(time.perf_counter() - start) * 1000:8.2f} ms")
print("same result:", dedupe_slow(ids) == dedupe_fast(ids))
print("one-liner:", list(dict.fromkeys([3, 1, 3, 2, 1])))
```

1. `dedupe_slow` checks membership in the **output list**, which grows to $u$ unique items,
   so it costs $O(n u)$: quadratic when most items are unique.
2. `dedupe_fast` keeps a set of IDs seen so far alongside the output list: $O(n)$ on average.
3. Note that `list(set(ids))` would be fast too, but it **loses the order**, failing the
   specification.
4. Since Python 3.7, dicts remember insertion order, so `list(dict.fromkeys(ids))` is an
   idiomatic one-line $O(n)$ answer.

**Check.** Both functions return the same list. The set version uses extra memory for `seen`
(up to $u$ items): the usual trade of space for time.
:::

:::warning Common mistakes
1. **Membership tests on a list inside a loop**: `for x in a: if x in b` is $O(nm)$. Convert
   `b` to a set once, before the loop.
2. **Building the set inside the loop**: `if x in set(b)` rebuilds the set on every
   iteration, which is $O(m)$ each time. That is no better than the list.
3. **Sorting inside a loop.** Sort once, then reuse the sorted list. Re-sorting after every
   insertion turns $O(n)$ work into $O(n^2 \log n)$; use `insort` or a different structure.
4. **Using a set when you need order or duplicates.** Sets have no order and no repeats.
5. **Putting unhashable items in a set.** Lists cannot be set members or dict keys; convert
   them to tuples.
6. **Writing your own sort in production code.** `sorted` is faster, stable and tested.
7. **Optimising without measuring**, or measuring with toy inputs. Use realistic sizes, and
   remember that for small $n$ the simplest code is often the fastest.
8. **Forgetting preparation costs.** Sorting or building a set is not free. For one or two
   queries, a plain scan can win.
:::

:::quiz Quick check
- q: "You must check 5 values for membership in an unsorted list of a million numbers, once. Which approach does the least total work?"
  options: ["Sort the list, then binary search 5 times", "Build a set, then do 5 lookups", "Do 5 linear searches with `in`", "Insertion-sort the list, then binary search"]
  answer: C
  solution: |
    1. Five linear searches cost at most $5 \times 10^6$ comparisons, all in C.
    2. A: sorting alone costs about $10^6 \times 20 = 2 \times 10^7$ comparisons, before any search.
    3. B: building a set touches all $10^6$ items and hashes each one, which is comparable to or more than the 5 scans, and it uses a lot of extra memory.
    4. D: insertion sort is $\Theta(n^2)$, about $2.5 \times 10^{11}$ steps on random data.
    5. With so few queries, preparation does not pay off: **C**.
- q: "Which statements about Python's `sorted` are true? Select all that apply."
  type: multi
  options: ["It is stable", "It takes $O(n \\log n)$ time in the worst case", "It takes $O(n^2)$ time on reverse-sorted input", "It is close to linear time on already sorted input", "It sorts the list in place and returns `None`"]
  answer: [A, B, D]
  solution: |
    1. A: Timsort is guaranteed stable. True.
    2. B: Timsort's worst case is $O(n \log n)$. True.
    3. C: false. Timsort detects a strictly descending run and reverses it in linear time.
    4. D: true. A sorted list is one long run, found in a single pass of $n - 1$ comparisons.
    5. E: false. That describes `list.sort()`. `sorted` returns a new list and leaves its argument unchanged.
- q: "What is the running time of this function when both lists have length $n$?"
  code: |
    def overlap(a, b):
        return [x for x in a if x in set(b)]
  options: ["$O(n)$ on average", "$O(n \\log n)$", "$O(n^2)$", "$O(1)$"]
  answer: C
  solution: |
    1. The comprehension runs once for each of the $n$ elements of `a`.
    2. On **every** iteration, `set(b)` is evaluated again, building a new set from all $n$ elements: $O(n)$.
    3. Total: $n \times O(n) = O(n^2)$, so **C**.
    4. Building the set once before the comprehension (`sb = set(b)`, then `x in sb`) gives the $O(n)$ of option A.
- q: "You need, many times over, 'how many readings lie between 20.5 and 22.0?' on a fixed list of a million temperature readings. Which preparation is most suitable?"
  options: ["Put the readings in a set", "Sort the readings once and use `bisect`", "Keep the list unsorted and count with a loop each time", "Put the readings in a dict mapping each reading to its index"]
  answer: B
  solution: |
    1. A range query depends on **order**, which a set or dict does not keep: answering would still mean examining every reading, $O(n)$ per query (A and D).
    2. C costs $O(n)$ per query too.
    3. Sorting once costs $O(n \log n)$; then each query is two `bisect` calls, $O(\log n)$: **B**. This is the `count_between` function from lesson 3.
:::

## Exercises

:::exercise [easy] Remove duplicates, keep order
Write `dedupe(items)` that returns a new list with duplicates removed, keeping the first
occurrence of each item in its original position. It must run in $O(n)$ time on average.

```python starter
def dedupe(items):
    # your code here
    pass
```
```python tests
assert dedupe([3, 1, 3, 2, 1]) == [3, 1, 2]
assert dedupe([]) == []
assert dedupe(["a", "a", "a"]) == ["a"]
assert dedupe([5, 4, 3]) == [5, 4, 3], "no duplicates: unchanged order"
data = [1, 2, 3]
dedupe(data)
assert data == [1, 2, 3], "do not modify the argument"
big = list(range(50_000)) * 2
assert dedupe(big) == list(range(50_000))
```

:::solution
```python
def dedupe(items):
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out
```
Each item costs one average-$O(1)$ set lookup and at most one set insertion and one append,
so the whole function is $O(n)$. Checking `x not in out` instead would be correct but
$O(n^2)$; the last test (100,000 items, 50,000 unique) would need over a billion
comparisons. `return list(dict.fromkeys(items))` is an equally good answer.
:::
:::

:::exercise [easy] Pick the approach
For each situation, choose the most suitable approach and give a one-line reason.

1. Check once whether the word "zebra" appears in a 300-word essay.
2. A spell checker that checks every word of a novel against a dictionary of 100,000 words.
3. Report every sensor reading between two given values, for many different pairs of values, over a fixed list of 10 million readings.
4. Sort 40 records by date, keeping records with the same date in the order they were entered.
5. Remove repeated email addresses from a mailing list when the order does not matter.

:::solution
1. **A plain linear search** (`"zebra" in words`). One query on 300 items: any preparation
   would cost more than it saves.
2. **A set** of dictionary words, built once. Each lookup is then $O(1)$ on average; hundreds
   of thousands of lookups make the preparation worthwhile.
3. **Sort once and use `bisect`** for each pair. Range queries need order, which a set does
   not keep; each query is then $O(\log n)$ plus the size of the answer.
4. **`sorted(records, key=...)`**. It is stable, so equal dates keep their entry order, and
   for 40 items it is instantaneous. Writing your own sort would add risk for no benefit.
5. **`set(emails)`** (or `list(set(emails))`). $O(n)$, and the loss of order is acceptable
   here, unlike in the previous exercise.
:::
:::

:::exercise [medium] Is there a pair with this sum?
Write `has_pair_with_sum(nums, target)` that returns `True` if two **different positions**
in `nums` hold values adding up to `target`, in $O(n)$ average time.

```python starter
def has_pair_with_sum(nums, target):
    # your code here
    pass
```
```python tests
assert has_pair_with_sum([3, 9, 5, 1], 10) is True, "9 + 1"
assert has_pair_with_sum([3, 9, 5, 1], 7) is False
assert has_pair_with_sum([5], 10) is False, "one element cannot pair with itself"
assert has_pair_with_sum([5, 5], 10) is True, "two different positions holding 5"
assert has_pair_with_sum([], 0) is False
assert has_pair_with_sum([-4, 2, 7], 3) is True, "-4 + 7"
big = list(range(0, 400_000, 2))
assert has_pair_with_sum(big, 399_997) is False, "the sum of two evens is never odd"
assert has_pair_with_sum(big, 399_994) is True
```

:::hint
Walk through the list once, keeping a set of the values seen **so far**. For each new value
`x`, the partner it needs is `target - x`. Check before you add `x`, so an element never
pairs with itself.
:::

:::solution
```python
def has_pair_with_sum(nums, target):
    seen = set()
    for x in nums:
        if target - x in seen:
            return True
        seen.add(x)
    return False
```
Every pair of positions $i < j$ is considered at the moment we reach position $j$: at that
point $a[i]$ is already in `seen`. Checking before adding means `[5]` with target 10 is
`False`, while `[5, 5]` is `True` because the first 5 is in `seen` when we reach the second.
The brute-force double loop is $O(n^2)$: for the 200,000-element tests that is 20 billion
pairs.
:::
:::

:::exercise [medium] Sort the class list
Write `rank_students(records)` where each record is a `(name, grade)` pair. Return a **new**
list sorted by grade from highest to lowest, with students who have the same grade in
alphabetical order of name. Use Python's built-in sorting.

```python starter
def rank_students(records):
    # your code here
    pass
```
```python tests
r = [("Maya", 88), ("Ali", 92), ("Chen", 88), ("Bea", 92), ("Dev", 75)]
assert rank_students(r) == [("Ali", 92), ("Bea", 92), ("Chen", 88), ("Maya", 88), ("Dev", 75)]
assert r[0] == ("Maya", 88), "return a new list; do not change the argument"
assert rank_students([]) == []
assert rank_students([("Zed", 50), ("Amy", 50)]) == [("Amy", 50), ("Zed", 50)]
```

:::solution
```python
def rank_students(records):
    return sorted(records, key=lambda rec: (-rec[1], rec[0]))
```
Tuples compare element by element, so the key `(-grade, name)` orders first by negated grade
(highest grade gives the smallest key) and breaks ties by name. An equally correct answer
uses two stable sorts:
`sorted(sorted(records, key=lambda r: r[0]), key=lambda r: r[1], reverse=True)`. Using
`sorted` rather than `records.sort()` returns a new list and leaves the argument untouched.
:::
:::

:::exercise [medium] The smallest gap
Write `min_gap(nums)` that returns the smallest absolute difference between two numbers at
different positions of `nums` (a list of at least two numbers). Comparing every pair is
$O(n^2)$; find an $O(n \log n)$ method.

```python starter
def min_gap(nums):
    # your code here
    pass
```
```python tests
assert min_gap([7, 1, 12, 4]) == 3, "4 and 7, or 1 and 4"
assert min_gap([10, 3]) == 7
assert min_gap([5, 9, 5]) == 0, "equal values"
assert min_gap([-10, 0, 15, -2]) == 2
data = [i * i for i in range(200_000)]
assert min_gap(data) == 1, "0 and 1"
data = [3 * i for i in range(300_000, 0, -1)] + [1]
assert min_gap(data) == 2, "1 and 3"
```

:::hint
After sorting, where must the two closest numbers be relative to each other?
:::

:::solution
```python
def min_gap(nums):
    s = sorted(nums)
    return min(s[i + 1] - s[i] for i in range(len(s) - 1))
```
In a sorted list, the closest pair must be **adjacent**: if $x < y < z$ then $z - x$ is larger
than both $y - x$ and $z - y$, so a non-adjacent pair can never be the closest. Sorting costs
$O(n \log n)$ and the scan $O(n)$, so the total is $O(n \log n)$. The brute force would compare
$4.5 \times 10^{10}$ pairs for the 300,001-element test. "Sort first, then look at neighbours"
is one of the most useful patterns in algorithm design.
:::
:::

:::exercise [hard] Many range queries
Write `answer_queries(data, queries)` that returns a list with, for each `q` in `queries`,
the number of values in `data` that are **less than or equal to** `q`. With $n$ data values
and $k$ queries, it should run in $O((n + k)\log n)$ time. (The final test uses 20,000 values
and 20,000 queries; the naive method needs 400 million comparisons.)

```python starter
def answer_queries(data, queries):
    # your code here
    pass
```
```python tests
assert answer_queries([5, 1, 3], [0, 1, 2, 3, 10]) == [0, 1, 1, 2, 3]
assert answer_queries([], [1, 2]) == [0, 0]
assert answer_queries([2, 2, 2], [2, 1]) == [3, 0], "count values EQUAL to q too"
assert answer_queries([4, 8], []) == []
import random
random.seed(7)
data = [random.randint(0, 10**6) for _ in range(20_000)]
queries = [random.randint(0, 10**6) for _ in range(20_000)]
out = answer_queries(data, queries)
for q, c in list(zip(queries, out))[:50]:
    assert c == sum(1 for x in data if x <= q), f"wrong count for q = {q}"
assert len(out) == len(queries)
```

:::hint
Sort `data` once. For a sorted list, the number of values $\le q$ is the index of the first
value that is $> q$. Which `bisect` function returns exactly that?
:::

:::solution
```python
from bisect import bisect_right

def answer_queries(data, queries):
    s = sorted(data)                           # O(n log n), once
    return [bisect_right(s, q) for q in queries]   # O(log n) per query
```
`bisect_right(s, q)` is the first index whose value is greater than `q`, so exactly that many
values are at most `q`. Total: $O(n \log n + k \log n)$. For $n = k = 20{,}000$ that is about
$40{,}000 \times 15 = 600{,}000$ steps, against 400 million for the naive method. Note that a
set would not help here: the question is about order, not membership.
:::
:::

:::exercise [hard] Two pointers on sorted data
When the input is **already sorted**, you can solve the pair-sum problem in $O(n)$ time with
only $O(1)$ extra memory, no set needed. Write `pair_in_sorted(a, target)` for a sorted list
`a`. Return a tuple of indices `(i, j)` with `i < j` and `a[i] + a[j] == target`, or `None`
if there is no such pair. Any valid pair is accepted.

```python starter
def pair_in_sorted(a, target):
    # your code here
    pass
```
```python tests
def ok(a, target, result):
    if result is None:
        return all(a[i] + a[j] != target for i in range(len(a)) for j in range(i + 1, len(a)))
    i, j = result
    return 0 <= i < j < len(a) and a[i] + a[j] == target

assert ok([1, 3, 4, 6, 9], 10, pair_in_sorted([1, 3, 4, 6, 9], 10))
assert pair_in_sorted([1, 3, 4, 6, 9], 2) is None
assert pair_in_sorted([], 5) is None
assert pair_in_sorted([5], 10) is None
assert pair_in_sorted([5, 5], 10) == (0, 1)
import random
random.seed(3)
for _ in range(300):
    a = sorted(random.randint(-20, 20) for _ in range(random.randint(0, 12)))
    t = random.randint(-40, 40)
    assert ok(a, t, pair_in_sorted(a, t)), f"wrong answer for {a}, target {t}"
big = list(range(0, 2_000_000, 2))
assert pair_in_sorted(big, 7) is None
assert ok(big, 1_999_996, pair_in_sorted(big, 1_999_996))
```

:::hint
Start with `i` at the left end and `j` at the right end. If `a[i] + a[j]` is too small, which
pointer can move to make the sum bigger? If it is too big? Each step moves one pointer, so
there are at most $n$ steps.
:::

:::solution
```python
def pair_in_sorted(a, target):
    i, j = 0, len(a) - 1
    while i < j:
        s = a[i] + a[j]
        if s == target:
            return (i, j)
        if s < target:
            i += 1          # a[i] is too small to pair with anything still in range
        else:
            j -= 1          # a[j] is too big to pair with anything still in range
    return None
```
Why is it safe to discard `a[i]` when the sum is too small? Its largest possible partner in
the remaining range is `a[j]`, and even that is not enough, so `a[i]` cannot be in any
solution. Symmetrically for `a[j]` when the sum is too big. The invariant is "if a solution
exists, it lies within `a[i..j]`", the same style of argument as binary search. Each pass
moves a pointer inward, so the loop runs at most $n - 1$ times. If the list were not sorted,
you would have to sort it first ($O(n \log n)$) or use the set method ($O(n)$ time but $O(n)$
memory): another small choice between time and space.
:::
:::

:::exercise [hard] When does preparation pay off?
You have an unsorted list of $n = 10^6$ distinct numbers and will receive $k$ membership
queries, most for absent values. Use this cost model, counting comparisons only:

* linear search: $n$ comparisons per (absent) query;
* sorting: $n \log_2 n$ comparisons, once;
* binary search: $\log_2 n$ comparisons per query.

(1) For which $k$ does "sort once, then binary search" do fewer comparisons than "linear
search every time"? (2) In Python, `x in a_list` runs in C while sorting with `sorted` also
runs in C, but a hand-written binary search loop runs in Python and costs maybe 20 times as
much per comparison. How does that change the answer? (3) What would you actually use, and
why?

:::hint
Write the two totals as functions of $k$, set them equal, and solve. $\log_2 10^6 \approx 20$.
:::

:::solution
1. Linear: $k n$. Sort and search: $n \log_2 n + k \log_2 n$. Sorting wins when
   $k n > n \log_2 n + k \log_2 n$, that is $k (n - \log_2 n) > n \log_2 n$, so
   $k > \dfrac{n \log_2 n}{n - \log_2 n} \approx \log_2 n \approx 20$. With 21 or more queries,
   sorting first does less work.
2. Charge each Python-level binary-search comparison 20 units and each C-level comparison 1:
   sort-and-search costs $n \log_2 n + 20 k \log_2 n = 2 \times 10^7 + 400 k$; linear costs
   $10^6 k$. Sorting still wins when $k > 2 \times 10^7 / (10^6 - 400) \approx 20$. The extra
   constant barely matters, because $20 \log_2 n = 400$ is still tiny next to $n = 10^6$. Only
   when $k$ is very small does the one-off sorting cost dominate. (Using `bisect`, which runs
   in C, removes the factor of 20 anyway.)
3. With more than a couple of dozen queries, build a **set** (about $n$ steps, then $O(1)$ per
   query on average). If you also need order-based questions, sort once and use `bisect`. For
   fewer than about 20 queries, just use `in` on the list: no preparation, no extra memory, and
   the code is simplest. The general lesson: compute the break-even point between paying once
   for preparation and paying per query; it is often far smaller than intuition suggests.
:::
:::

:::summary
- Big-O predicts growth, not speed: constant factors decide small inputs and close races, and a built-in running in C can beat the same algorithm written in Python by 10 times or more.
- `sorted`/`list.sort` use **Timsort**: stable, $O(n \log n)$ worst case, $O(n)$ on sorted or reversed data, a hybrid using binary insertion sort for short runs. Use it rather than your own sort, with `key=` and stability for multi-key ordering.
- `x in list` is $O(n)$; `x in set` is $O(1)$ on average thanks to hashing, at the cost of memory, order and duplicates. Build the set once, never inside a loop.
- For $k$ queries on $n$ items: repeated linear search costs $\Theta(kn)$, sort plus binary search $\Theta((n + k)\log n)$, a set $\Theta(n + k)$ on average. Preparation pays off after a surprisingly small number of queries.
- Use a sorted list with `bisect` when questions depend on order (ranges, nearest values, ranks).
- Choose with a checklist (size, number of operations, updates, kind of question, input properties, built-ins), then **measure** realistic cases before and after optimising.
:::
