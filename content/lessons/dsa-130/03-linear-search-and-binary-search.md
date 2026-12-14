---
title: "Linear search and binary search"
minutes: 65
objectives:
  - "Implement linear search and count its comparisons in the best, worst and average case"
  - "Implement binary search iteratively and recursively, and argue it is correct with a loop invariant"
  - "Recognise and fix the classic off-by-one bugs in binary search"
  - "Use Python's `bisect` module to search, count and insert in sorted lists"
---

Think of a whole number between 1 and 1,000,000. I promise to find it with at most 20
questions of the form "is it bigger than *x*?". That sounds like a magic trick, but it is
one of the most important algorithms in computer science, and you already use the idea
when you look up a word in a paper dictionary: you open it near the middle, see whether
your word comes before or after, and throw half the book away. In this lesson you will
build that algorithm, **binary search**, prove that it works, learn the subtle bugs that
have caught out professional programmers for decades, and compare it with the obvious
approach of checking every item in turn.

## Linear search: look at everything

The **search problem**: given a list `a` and a value `target`, find a position `i` with
`a[i] == target`, or report that there is none. We return the index, or `-1` if the target
is absent (the same convention as the string method `str.find`).

The simplest method checks the items one by one from the front. This is **linear search**
(also called sequential search):

```python run
def linear_search(a, target):
    for i in range(len(a)):
        if a[i] == target:
            return i          # found: stop immediately
    return -1                 # checked everything: not there

names = ["Ada", "Grace", "Alan", "Edsger", "Barbara"]
print(linear_search(names, "Alan"))      # 2
print(linear_search(names, "Donald"))    # -1
```

Linear search has two great virtues: it is obviously correct, and it works on **any** list,
sorted or not. Its cost is the number of comparisons `a[i] == target`:

| Case | When it happens | Comparisons |
|---|---|---|
| **Best case** | target is at position 0 | 1 |
| **Worst case** | target is last, or absent | $n$ |
| **Average case** | target present, equally likely at each position | $\frac{1 + 2 + \dots + n}{n} = \frac{n+1}{2}$ |

So linear search is $\Theta(n)$ in the worst and average cases and $\Theta(1)$ in the best
case. Double the list and, on average, you double the work. Python's own `x in a` and
`a.index(x)` on a list do exactly this, in fast C code, but still in linear time.

## Binary search: throw away half each time

If the list is **sorted** we can do far better. Compare the target with the **middle**
element:

* if they are equal, we are done;
* if the middle element is smaller than the target, the target can only be to its
  **right** (everything to its left is smaller still), so we discard the left half;
* if the middle element is bigger, we discard the right half.

Each comparison halves the part of the list that could still contain the target. That
part is called the **search range** and we track it with two indices, `lo` and `hi`.

```python run
def binary_search(a, target):
    lo, hi = 0, len(a) - 1            # search range is a[lo..hi], inclusive
    while lo <= hi:                   # range not empty
        mid = (lo + hi) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid + 1              # target can only be right of mid
        else:
            hi = mid - 1              # target can only be left of mid
    return -1

a = [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]
print(binary_search(a, 23))   # 5
print(binary_search(a, 40))   # -1
print(binary_search(a, 2), binary_search(a, 91))   # 0 9
```

:::example Tracing binary search by hand
**Problem.** Trace `binary_search(a, 23)` and `binary_search(a, 40)` on
`a = [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]`.

**Plan.** Record `lo`, `hi`, `mid` and `a[mid]` at the start of each pass through the loop.

**Solution.** Searching for 23:

| pass | `lo` | `hi` | `mid` | `a[mid]` | decision |
|---|---|---|---|---|---|
| 1 | 0 | 9 | 4 | 16 | 16 < 23, so `lo = 5` |
| 2 | 5 | 9 | 7 | 56 | 56 > 23, so `hi = 6` |
| 3 | 5 | 6 | 5 | 23 | equal: return 5 |

Searching for 40:

| pass | `lo` | `hi` | `mid` | `a[mid]` | decision |
|---|---|---|---|---|---|
| 1 | 0 | 9 | 4 | 16 | 16 < 40, so `lo = 5` |
| 2 | 5 | 9 | 7 | 56 | 56 > 40, so `hi = 6` |
| 3 | 5 | 6 | 5 | 23 | 23 < 40, so `lo = 6` |
| 4 | 6 | 6 | 6 | 38 | 38 < 40, so `lo = 7` |
| 5 | 7 | 6 | | | `lo > hi`: range empty, return −1 |

**Check.** 23 was found at index 5 after 3 probes. 40 belongs between 38 (index 6) and 56
(index 7), and the search ended with `lo = 7`, exactly where 40 would have to be inserted
to keep the list sorted. That is no accident: when binary search fails, `lo` is the
**insertion point**. Linear search would have needed 6 comparisons to find 23 and 10 to
discover that 40 is absent.
:::

## Why binary search is correct: the loop invariant

Binary search is famous for being easy to explain and hard to write correctly. The tool
that makes it reliable is a **loop invariant**: a statement that is true before the loop
starts and stays true after every iteration. For our version it is:

:::definition Invariant of binary search
If `target` is anywhere in `a`, then it is in `a[lo..hi]` (the elements from index `lo` to
index `hi`, inclusive).
:::

We check three things, just as in a proof by induction.

1. **Initialisation.** Before the loop, `lo = 0` and `hi = len(a) - 1`, so `a[lo..hi]` is
   the whole list. The invariant holds trivially.
2. **Maintenance.** Suppose it holds at the start of a pass. If `a[mid] < target`, then
   because the list is sorted, every element `a[lo..mid]` is at most `a[mid]`, hence smaller
   than `target`. So the target, if present, is in `a[mid+1..hi]`, and setting
   `lo = mid + 1` keeps the invariant true. The case `a[mid] > target` is symmetric.
3. **Termination.** Each pass either returns or makes the range strictly smaller (`mid` is
   inside the range and we move past it). So the loop ends. If it ends because `lo > hi`,
   the range is empty, and by the invariant the target is not in the list: returning
   `-1` is correct.

How many passes? The range starts with $n$ elements and each pass leaves at most half of
them (at most $\lfloor n/2 \rfloor$ remain on either side of `mid`). After $k$ passes at
most $n/2^k$ remain, and once that drops below 1 the loop stops. So binary search makes at
most

$$
\lfloor \log_2 n \rfloor + 1
$$

probes, and runs in $\Theta(\log n)$ time in the worst case. The difference from linear
search is staggering:

| $n$ | linear search, worst case | binary search, worst case |
|---|---|---|
| 10 | 10 | 4 |
| 1,000 | 1,000 | 10 |
| 1,000,000 | 1,000,000 | 20 |
| 1,000,000,000 | 1,000,000,000 | 30 |

That is the number game from the start of the lesson: $\lfloor \log_2 10^6 \rfloor + 1 = 20$.

```python run
import random, time

def linear_search(a, target):
    for i in range(len(a)):
        if a[i] == target:
            return i
    return -1

def binary_search(a, target):
    lo, hi = 0, len(a) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1

a = list(range(0, 40_000, 2))                 # 20,000 sorted even numbers
targets = [random.randrange(40_000) for _ in range(100)]
for f in (linear_search, binary_search):
    start = time.perf_counter()
    results = [f(a, t) for t in targets]
    print(f"{f.__name__:>14}: {(time.perf_counter() - start) * 1000:8.2f} ms for 100 searches")
print("same answers:", [linear_search(a, t) for t in targets] == [binary_search(a, t) for t in targets])
```

:::warning The price of admission: the list must be sorted
Binary search on an unsorted list does not crash. It just gives wrong answers, silently.
`binary_search([5, 1, 4, 2], 1)` probes index 1 by luck and finds it, but
`binary_search([5, 1, 4, 2], 5)` looks at `a[1] = 1`, decides 5 must be to the right, and
returns −1 although 5 is at index 0. Sorting costs $O(n \log n)$, more than a single linear
search, so binary search pays off when you search the same data **many** times (lesson 5).
:::

## Off-by-one pitfalls

Jon Bentley reported in the book *Programming Pearls* that when professional programmers
were given a couple of hours to write binary search, about 90% of them produced code with bugs. Almost all
the bugs are **off-by-one errors**: a bound one too big or one too small. The defence is
to pick a convention for the range and apply it consistently. Our version uses the
**inclusive** convention: the range is `a[lo..hi]` with both ends included. Here is what
goes wrong when one piece is changed.

| Change | What breaks | Example |
|---|---|---|
| `hi = len(a)` (but loop stays `lo <= hi`) | `mid` can equal `len(a)`: `IndexError` | search `[1, 2, 3]` for 5 |
| `while lo < hi` (instead of `<=`) | a one-element range is never examined | search `[5]` for 5 returns −1 |
| `lo = mid` (instead of `mid + 1`) | the range can stop shrinking: infinite loop | search `[1, 3]` for 3: `mid` stays 0 |
| `hi = mid` with an inclusive range | same risk of a loop that never ends | |

You can watch the infinite loop safely by limiting the number of passes:

```python run
def buggy_search(a, target, max_passes=10):
    lo, hi = 0, len(a) - 1
    passes = 0
    while lo <= hi and passes < max_passes:
        passes += 1
        mid = (lo + hi) // 2
        print(f"pass {passes}: lo={lo} hi={hi} mid={mid}")
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid            # BUG: should be mid + 1
        else:
            hi = mid - 1
    return "gave up: the range stopped shrinking"

print(buggy_search([1, 3], 3))
```

With `lo = 0` and `hi = 1`, `mid` is 0; `a[0] = 1 < 3` so `lo = mid = 0` again, and nothing
ever changes.

There is a second, equally good convention: the **half-open** range `a[lo:hi]`, which
includes `lo` but not `hi`, exactly like Python slices. Then `hi` starts at `len(a)`, the
loop is `while lo < hi`, and the "go left" step is `hi = mid` (because `hi` is already
excluded). Both conventions are correct; **mixing** them is the bug. Python's `bisect`
module, below, uses the half-open convention.

:::aside A bug that hid for decades
In languages with fixed-size integers, such as Java and C, `(lo + hi) / 2` can **overflow**
when `lo + hi` exceeds the largest representable integer (about 2.1 billion for 32-bit
`int`), producing a negative `mid`. Joshua Bloch described in 2006 how this bug sat in the
binary search of the Java standard library for about nine years, and in the version in
*Programming Pearls* before that. The fix is `mid = lo + (hi - lo) / 2`. Python's integers
never overflow, so `(lo + hi) // 2` is safe here, but write the safe form whenever you
work in Java, C, C++, Rust or Go.
:::

## Recursive binary search

Binary search has a natural recursive description: *to search a range, look at its middle;
if that is not the target, search the left half or the right half*. A **recursive**
function calls itself on a smaller problem until it reaches a **base case** that it can
answer directly. Here the base case is an empty range.

```python run
def binary_search_rec(a, target, lo=0, hi=None):
    if hi is None:                 # first call: search the whole list
        hi = len(a) - 1
    if lo > hi:                    # base case: empty range
        return -1
    mid = (lo + hi) // 2
    if a[mid] == target:
        return mid
    if a[mid] < target:
        return binary_search_rec(a, target, mid + 1, hi)
    return binary_search_rec(a, target, lo, mid - 1)

a = [2, 5, 8, 12, 16, 23, 38, 56, 72, 91]
print([binary_search_rec(a, x) for x in (2, 23, 91, 40)])
```

Each call does $O(1)$ work and makes at most one further call on a range half the size, so
there are at most $\lfloor \log_2 n \rfloor + 1$ calls: $\Theta(\log n)$ time, as before.
Unlike the loop, the recursion also uses $\Theta(\log n)$ **space** for the stack of
waiting calls. For binary search that is tiny (about 30 frames for a billion items), and
Python's default recursion limit of 1,000 is never a problem.

:::warning Do not slice in a recursive search
A tempting version passes **slices** instead of indices:
`return binary_search_rec(a[mid + 1:], target)`. It is wrong twice over. First, the slice
is a **copy**, costing $O(n)$ time per call, so the whole search becomes $O(n)$: no better
than linear search. Second, the index it returns is relative to the slice, not the
original list, so after going right you get the wrong position. Pass `lo` and `hi` instead.
:::

:::quiz Quick check
- q: "At most how many probes does binary search need on a sorted list of 1,000 items?"
  options: ["9", "10", "500", "1,000"]
  answer: B
  solution: |
    1. The worst case is $\lfloor \log_2 n \rfloor + 1$ probes.
    2. $2^9 = 512 \le 1000 < 1024 = 2^{10}$, so $\lfloor \log_2 1000 \rfloor = 9$.
    3. Add 1: **10** probes. A misses the final probe on a one-element range; C is the average for linear search; D is linear search's worst case.
- q: "Which conditions must hold for `binary_search(a, x)` to be guaranteed correct? Select all that apply."
  type: multi
  options: ["`a` is sorted in increasing order", "`a` has no duplicates", "the elements of `a` can be compared with `<` and with `x`", "`len(a)` is a power of 2", "`x` is in `a`"]
  answer: [A, C]
  solution: |
    1. A is required: the decision to discard a half relies on the order.
    2. B is not required: with duplicates it still returns *some* index holding `x`, just not necessarily the first.
    3. C is required: the algorithm compares `a[mid] < x`.
    4. D is not required: `mid = (lo + hi) // 2` works for any length.
    5. E is not required: if `x` is absent it correctly returns −1.
- q: "With `lo, hi = 0, len(a) - 1`, the loop condition is changed to `while lo < hi`. What does `binary_search([7], 7)` return?"
  options: ["0", "-1", "It raises `IndexError`", "It loops forever"]
  answer: B
  solution: |
    1. Initially `lo = 0` and `hi = 0`.
    2. `0 < 0` is `False`, so the loop body never runs.
    3. The function falls through to `return -1`: **B**, even though 7 is at index 0.
    4. With `lo <= hi` the one-element range would be examined and 0 returned.
- q: "Linear search on an unsorted list of $n$ distinct items, for a target that is present at a uniformly random position. What is the average number of comparisons?"
  options: ["$n$", "$n/2$", "$(n+1)/2$", "$\\log_2 n$"]
  answer: C
  solution: |
    1. If the target is at position $i$ (counting from 1) it takes $i$ comparisons.
    2. Average over the $n$ equally likely positions: $(1 + 2 + \dots + n)/n = \frac{n(n+1)/2}{n} = (n+1)/2$.
    3. So **C**. B is close but ignores the +1 (for $n = 1$ it would give 0.5 comparisons). A is the worst case. D belongs to binary search on sorted data.
:::

## The `bisect` module, and searching for answers

Python's standard library has binary search built in, in the **`bisect`** module. It works
on any sorted list and returns **insertion points** rather than "found / not found":

* `bisect_left(a, x)` returns the first index `i` with `a[i] >= x`: the position where `x`
  would be inserted **before** any equal items.
* `bisect_right(a, x)` (also called `bisect`) returns the first index `i` with `a[i] > x`:
  the position **after** any equal items.
* `insort(a, x)` inserts `x` at its sorted position (finding the place takes
  $O(\log n)$, but shifting the later elements to make room takes $O(n)$).

```python run
from bisect import bisect_left, bisect_right, insort

a = [10, 20, 20, 20, 30, 40]
print(bisect_left(a, 20), bisect_right(a, 20))   # 1 4: the 20s occupy a[1:4]
print(bisect_left(a, 25), bisect_right(a, 25))   # 4 4: 25 would go at index 4
print(bisect_left(a, 5), bisect_left(a, 99))     # 0 6: before everything, after everything

def contains(a, x):
    i = bisect_left(a, x)
    return i < len(a) and a[i] == x

print(contains(a, 30), contains(a, 35))          # True False

insort(a, 25)
print(a)                                         # [10, 20, 20, 20, 25, 30, 40]
```

Note the pattern in `contains`: `bisect_left` tells you where `x` *would* be; you then check
whether it *is* there, taking care not to index past the end.

:::example Counting values in a range
**Problem.** A class of 12 students has these sorted exam scores. How many scored from 60
to 79 inclusive? Answer with $O(\log n)$ work per question, so it stays fast for a million
scores and many questions.

**Plan.** Everything in the range sits in one contiguous block of the sorted list. Its
start is the first index with score $\ge 60$ (that is `bisect_left(scores, 60)`), and its
end is the first index with score $> 79$ (`bisect_right(scores, 79)`). The count is the
difference.

**Solution.**

```python run
from bisect import bisect_left, bisect_right

scores = [35, 48, 52, 60, 60, 64, 71, 79, 79, 83, 90, 97]

def count_between(sorted_values, low, high):
    """How many values v satisfy low <= v <= high."""
    return bisect_right(sorted_values, high) - bisect_left(sorted_values, low)

print(count_between(scores, 60, 79))     # 6
print(count_between(scores, 80, 100))    # 3
print(count_between(scores, 0, 34))      # 0
```

1. `bisect_left(scores, 60)` is 3 (the first 60 is at index 3).
2. `bisect_right(scores, 79)` is 9 (the first value above 79 is 83, at index 9).
3. $9 - 3 = 6$.

**Check.** Count by hand: 60, 60, 64, 71, 79, 79. Six scores. Using `bisect_left` for the
low end and `bisect_right` for the high end is what makes both ends **inclusive**; mixing
them up would miss the 60s or the 79s.
:::

Binary search is not only for lists. It works whenever you have a yes/no question about a
number whose answer switches once, from "yes" to "no", as the number grows. Such a
question is called a **monotone predicate**. You then binary-search on the *answer* itself.

:::example Integer square root by binary search on the answer
**Problem.** Find $\lfloor\sqrt{n}\rfloor$, the largest whole number $r$ with $r^2 \le n$,
using only integer arithmetic (floating-point `n ** 0.5` loses precision for huge `n`).

**Plan.** The predicate "$r^2 \le n$" is true for $r = 0, 1, \dots, \lfloor\sqrt n\rfloor$ and
false from then on: monotone. Keep the invariant "`lo` is a yes and `hi` is a no", and halve
the gap.

**Solution.**

```python run
import math

def isqrt(n):
    lo, hi = 0, n + 1           # invariant: lo*lo <= n < hi*hi
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if mid * mid <= n:
            lo = mid            # mid is a yes
        else:
            hi = mid            # mid is a no
    return lo

for n in [0, 1, 15, 16, 17, 10**6, 10**30 + 12345]:
    print(n, isqrt(n), isqrt(n) == math.isqrt(n))

n = (10**15 + 1) ** 2 - 1                 # just below a perfect square
print("binary search:", isqrt(n))
print("float sqrt:   ", int(n ** 0.5), "(wrong: rounding pushed it up by 1)")
```

1. Start with `lo = 0` (since $0^2 \le n$) and `hi = n + 1` (since $(n+1)^2 > n$).
2. Test the midpoint; it replaces whichever end has the same answer.
3. When `hi - lo == 1`, `lo` is the last yes: the answer.

**Check.** The results agree with `math.isqrt` for every test, including a 31-digit number,
in about $\log_2 n \approx 100$ steps for that one. The last two lines show why we bothered:
for $n = (10^{15}+1)^2 - 1$ the true answer is $10^{15}$, but the floating-point square root
rounds up to $10^{15} + 1$. Here `lo = mid` is correct (no `+ 1`!)
because the loop condition `hi - lo > 1` guarantees `mid` is strictly between `lo` and
`hi`, so the gap always shrinks. Each convention has its own matching update rules; this is
the same pattern you used in lesson 1's "largest input" exercise.
:::

:::warning Common mistakes
1. **Binary searching unsorted data.** No error, just wrong answers. Sort first, or keep the
   list sorted as you build it (`insort`).
2. **Mixing range conventions.** Inclusive `[lo, hi]` goes with `hi = len(a) - 1`,
   `while lo <= hi`, `lo = mid + 1`, `hi = mid - 1`. Half-open `[lo, hi)` goes with
   `hi = len(a)`, `while lo < hi`, `lo = mid + 1`, `hi = mid`. Pick one and stick to it.
3. **Updating to `mid` instead of past it** in the inclusive convention: an infinite loop.
4. **Slicing in recursive versions**: $O(n)$ copies and wrong indices.
5. **Forgetting the bounds check** after `bisect_left`: `a[i]` raises `IndexError` when
   `i == len(a)`.
6. **Expecting the first occurrence.** Plain binary search returns *an* index of the target;
   with duplicates it may not be the first. Use `bisect_left` (or the exercise below).
7. **Testing only "nice" cases.** Always test the empty list, one element, the first and
   last elements, values smaller than everything and larger than everything, and absent
   values in the middle.
:::

## Exercises

:::exercise [easy] Linear search
Write `linear_search(a, target)` that returns the index of the **first** occurrence of
`target` in the list `a`, or `-1` if it is absent. Do not use `in`, `index` or `find`.

```python starter
def linear_search(a, target):
    # your code here
    pass
```
```python tests
assert linear_search([4, 2, 7], 7) == 2
assert linear_search([4, 2, 7], 4) == 0, "the first element"
assert linear_search([4, 2, 7], 5) == -1, "absent"
assert linear_search([], 1) == -1, "the empty list"
assert linear_search([3, 1, 3, 3], 3) == 0, "return the FIRST occurrence"
assert linear_search(["b", "a"], "a") == 1
```

:::solution
```python
def linear_search(a, target):
    for i in range(len(a)):
        if a[i] == target:
            return i
    return -1
```
Returning as soon as we find a match gives the first occurrence and the best case of one
comparison. The `return -1` sits **after** the loop: a common bug is to put it in an
`else` inside the loop, which gives up after looking at only the first element.
`for i, x in enumerate(a)` is an equally good way to write the loop.
:::
:::

:::exercise [easy] Search with a counter
Write `linear_search_count(a, target)` that returns a pair `(index, comparisons)`, where
`comparisons` is how many times you compared an element with `target`.

```python starter
def linear_search_count(a, target):
    # your code here
    pass
```
```python tests
assert linear_search_count([5, 3, 8], 5) == (0, 1), "best case: one comparison"
assert linear_search_count([5, 3, 8], 8) == (2, 3)
assert linear_search_count([5, 3, 8], 9) == (-1, 3), "absent: compare with every element"
assert linear_search_count([], 9) == (-1, 0)
a = list(range(1000))
total = sum(linear_search_count(a, t)[1] for t in a)
assert total / len(a) == 500.5, "average over all present targets should be (n+1)/2"
```

:::solution
```python
def linear_search_count(a, target):
    comparisons = 0
    for i in range(len(a)):
        comparisons += 1
        if a[i] == target:
            return i, comparisons
    return -1, comparisons
```
The last test checks the average-case formula experimentally: searching for each of the
1,000 values once costs $1 + 2 + \dots + 1000 = 500{,}500$ comparisons, an average of
$500.5 = (n+1)/2$.
:::
:::

:::exercise [medium] Binary search
Write an iterative `binary_search(a, target)` for a list sorted in increasing order. Return
an index where `target` occurs, or `-1`. Use the inclusive convention from the lesson,
without looking back if you can.

```python starter
def binary_search(a, target):
    # your code here
    pass
```
```python tests
assert binary_search([], 3) == -1, "empty list"
assert binary_search([3], 3) == 0, "one element, present"
assert binary_search([3], 4) == -1, "one element, absent"
a = [1, 4, 9, 16, 25, 36, 49]
for i, x in enumerate(a):
    assert binary_search(a, x) == i, f"{x} should be found at index {i}"
for x in [0, 2, 10, 30, 50]:
    assert binary_search(a, x) == -1, f"{x} is absent"
big = list(range(0, 3_000_000, 3))
assert binary_search(big, 2_999_997) == 999_999
assert binary_search(big, 1_000_001) == -1
```

:::hint
Start with `lo, hi = 0, len(a) - 1`. Loop while the range `a[lo..hi]` is non-empty. When
`a[mid]` is too small, the answer is strictly to the right of `mid`.
:::

:::solution
```python
def binary_search(a, target):
    lo, hi = 0, len(a) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
```
The invariant "if the target is present, it is in `a[lo..hi]`" holds throughout. Every
update moves past `mid`, so the range shrinks every pass and the loop ends. The large test
(a million elements) finishes after at most 20 passes, which is why it is instant.
:::
:::

:::exercise [medium] Mixed conventions
This function mixes the half-open and inclusive conventions, so it sometimes misses
elements that are present. Find the cause, then fix it in **two** different ways in your
head (one per convention) and submit either.

```python starter
def binary_search(a, target):
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
```
```python tests
for a in ([1, 2, 3], [5], [2, 4, 6, 8], list(range(0, 50, 5))):
    for i, x in enumerate(a):
        assert binary_search(a, x) == i, f"{x} not found in {a}"
    for x in (-1, 3.5, 99):
        assert binary_search(a, x) == -1
assert binary_search([], 1) == -1
```

:::hint
Try `binary_search([1, 2, 3], 1)` by hand. With `hi = len(a)` the range is `a[lo:hi]`,
which already **excludes** `hi`. What does `hi = mid - 1` then throw away?
:::

:::solution
```python
def binary_search(a, target):
    lo, hi = 0, len(a)          # half-open: a[lo:hi]
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] == target:
            return mid
        elif a[mid] < target:
            lo = mid + 1
        else:
            hi = mid            # mid is excluded simply by making it the end
    return -1
```
The original starts half-open (`hi = len(a)`, `lo < hi`) but goes left with the inclusive
rule `hi = mid - 1`. In the half-open convention that excludes **both** `mid` and
`mid - 1`, so the element just left of `mid` is thrown away unchecked. For `[1, 2, 3]` and
target 1: `mid = 1`, `a[1] = 2 > 1`, so `hi = 0` and the range `a[0:0]` is empty; 1 is
missed. The other fix is to make everything inclusive: `hi = len(a) - 1` and
`while lo <= hi`, keeping `hi = mid - 1`.
:::
:::

:::exercise [medium] Recursive binary search
Write `binary_search_rec(a, target, lo, hi)` that searches the inclusive range `a[lo..hi]`
recursively and returns an index of `target` or `-1`. Do **not** slice the list. A
convenience wrapper `search(a, target)` is provided.

```python starter
def binary_search_rec(a, target, lo, hi):
    # your code here
    pass

def search(a, target):
    return binary_search_rec(a, target, 0, len(a) - 1)
```
```python tests
a = [3, 6, 9, 12, 15, 18, 21]
for i, x in enumerate(a):
    assert search(a, x) == i, f"{x} should be at index {i}"
for x in (0, 7, 22):
    assert search(a, x) == -1
assert search([], 5) == -1
assert binary_search_rec(a, 15, 0, 3) == -1, "15 is outside a[0..3], so it must not be found"
assert binary_search_rec(a, 15, 4, 6) == 4
big = list(range(500_000))
assert search(big, 123_456) == 123_456
```

:::solution
```python
def binary_search_rec(a, target, lo, hi):
    if lo > hi:
        return -1
    mid = (lo + hi) // 2
    if a[mid] == target:
        return mid
    if a[mid] < target:
        return binary_search_rec(a, target, mid + 1, hi)
    return binary_search_rec(a, target, lo, mid - 1)

def search(a, target):
    return binary_search_rec(a, target, 0, len(a) - 1)
```
The base case is the empty range `lo > hi`. Each recursive call works on a strictly smaller
range, so the recursion always reaches the base case. Because we pass indices, every call
is $O(1)$ and the returned index refers to the original list. Notice the `return` in front
of each recursive call: without it the answer found deep in the recursion would be lost
and the function would return `None`.
:::
:::

:::exercise [medium] Count in a range
Write `count_between(sorted_values, low, high)` that returns how many values `v` in the
sorted list satisfy `low <= v <= high`, in $O(\log n)$ time, using the `bisect` module.
If `low > high` the answer is 0.

```python starter
from bisect import bisect_left, bisect_right

def count_between(sorted_values, low, high):
    # your code here
    pass
```
```python tests
s = [1, 3, 3, 3, 5, 8, 8, 13]
assert count_between(s, 3, 8) == 6
assert count_between(s, 4, 7) == 1, "only the 5"
assert count_between(s, 3, 3) == 3, "both ends inclusive"
assert count_between(s, 14, 20) == 0
assert count_between(s, 0, 100) == 8
assert count_between(s, 8, 3) == 0, "an empty range when low > high"
assert count_between([], 1, 2) == 0
```

:::solution
```python
from bisect import bisect_left, bisect_right

def count_between(sorted_values, low, high):
    if low > high:
        return 0
    return bisect_right(sorted_values, high) - bisect_left(sorted_values, low)
```
`bisect_left(…, low)` is the index of the first value $\ge$ `low`; `bisect_right(…, high)`
is the index of the first value $>$ `high`. Everything in between is in the range. The
explicit check for `low > high` matters: without it `count_between(s, 8, 3)` would compute
`bisect_right(s, 3) - bisect_left(s, 8) = 4 - 5 = -1`.
:::
:::

:::exercise [hard] First occurrence
Write `first_occurrence(a, target)` that returns the index of the **first** occurrence of
`target` in the sorted list `a`, or `-1`, in $O(\log n)$ time, **without** using `bisect`.
(Plain binary search may land on any of the copies.)

```python starter
def first_occurrence(a, target):
    # your code here
    pass
```
```python tests
assert first_occurrence([1, 2, 2, 2, 3], 2) == 1
assert first_occurrence([2, 2, 2, 2], 2) == 0
assert first_occurrence([1, 1, 3], 2) == -1
assert first_occurrence([], 2) == -1
assert first_occurrence([5], 5) == 0
import random
random.seed(1)
for _ in range(300):
    a = sorted(random.choices(range(10), k=random.randint(0, 30)))
    t = random.randrange(-1, 11)
    expected = a.index(t) if t in a else -1
    assert first_occurrence(a, t) == expected, f"first_occurrence({a}, {t}) should be {expected}"
big = [7] * 1_000_000
assert first_occurrence(big, 7) == 0
```

:::hint
When `a[mid] == target`, do not stop. Remember `mid` as a candidate answer and keep
searching to the **left** (`hi = mid - 1`), because an earlier copy might exist. Or use
the half-open lower-bound pattern: if `a[mid] < target` then `lo = mid + 1`, else
`hi = mid`; when the loop ends, `lo` is the first index with `a[lo] >= target`.
:::

:::solution
```python
def first_occurrence(a, target):
    lo, hi = 0, len(a)              # half-open range a[lo:hi]
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] < target:
            lo = mid + 1            # first occurrence is right of mid
        else:
            hi = mid                # a[mid] >= target: answer is at mid or to its left
    if lo < len(a) and a[lo] == target:
        return lo
    return -1
```
This is the **lower bound** search, the same algorithm as `bisect_left`. Its invariant is:
everything in `a[:lo]` is less than `target`, and everything in `a[hi:]` is at least
`target`. When `lo == hi` the two parts meet, so `lo` is the first index whose value is at
least `target`. Then one check tells us whether that value actually equals `target`. A
version that stops at the first match and walks left one step at a time would be $O(n)$ on
the last test, a million copies of 7.
:::
:::

:::exercise [hard] Searching on the answer
A factory machine produces one part every `t` seconds, for each `t` in a list `times` (one
entry per machine, all working in parallel). Write `min_time(times, parts)` that returns the
smallest whole number of seconds `T` such that the machines together can produce at least
`parts` parts in `T` seconds. (In `T` seconds a machine with period `t` makes `T // t`
parts.) Your solution must handle `parts` up to $10^{12}$ quickly.

```python starter
def min_time(times, parts):
    # your code here
    pass
```
```python tests
assert min_time([2, 3], 5) == 6, "in 6 s: 3 + 2 = 5 parts; in 5 s only 2 + 1 = 3"
assert min_time([1], 10) == 10
assert min_time([4], 1) == 4
assert min_time([5, 5, 5], 3) == 5
assert min_time([7, 3, 9], 0) == 0, "zero parts take zero time"
assert min_time([1, 2], 10**12) == 666_666_666_667
assert min_time([3, 7, 11], 10**12) == 1_763_358_778_629
```

:::hint
The predicate "can we make `parts` parts in `T` seconds?" is monotone in `T`: once true, it
stays true. `T = min(times) * parts` is certainly enough. Binary search for the smallest
`T` that works, keeping "`lo` is not enough, `hi` is enough" as the invariant.
:::

:::solution
```python
def min_time(times, parts):
    if parts == 0:
        return 0
    def enough(T):
        return sum(T // t for t in times) >= parts
    lo, hi = 0, min(times) * parts      # enough(lo) is False, enough(hi) is True
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if enough(mid):
            hi = mid
        else:
            lo = mid
    return hi
```
Checking one candidate `T` costs $O(m)$ for $m$ machines. The search range has size
$\min(t) \cdot \text{parts}$, so the number of checks is about
$\log_2(\min(t)\cdot\text{parts})$, roughly 40 for $10^{12}$ parts. Trying `T = 1, 2, 3, …`
instead would need about $6.7 \times 10^{11}$ checks for the sixth test. This technique,
**binary search on the answer**, turns many optimisation problems into a sequence of
yes/no questions, and you will meet it again in algorithm-design modules.
:::
:::

:::summary
- **Linear search** checks items one by one: works on any list, $\Theta(n)$ worst case, $(n+1)/2$ comparisons on average when the target is present, 1 in the best case.
- **Binary search** needs a sorted list and halves the search range each step: at most $\lfloor\log_2 n\rfloor + 1$ probes, $\Theta(\log n)$ time; 30 probes cover a billion items.
- Its correctness rests on the **loop invariant** "if the target is present, it is in `a[lo..hi]`", plus the fact that the range shrinks every pass.
- Off-by-one bugs come from mixing conventions. Inclusive: `hi = len(a)-1`, `lo <= hi`, `mid ± 1`. Half-open: `hi = len(a)`, `lo < hi`, `hi = mid`.
- The recursive version passes `lo`/`hi` (never slices) and uses $\Theta(\log n)$ stack space.
- `bisect_left` and `bisect_right` give insertion points; their difference counts equal or in-range values. Binary search also works **on the answer** whenever a yes/no question is monotone.
:::
