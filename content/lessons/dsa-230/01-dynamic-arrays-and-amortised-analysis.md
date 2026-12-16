---
title: "Dynamic arrays and amortised analysis"
minutes: 70
objectives:
  - "Explain why indexing an array takes constant time, and why a plain array cannot grow"
  - "Implement a dynamic array that grows by doubling and shrinks safely"
  - "Prove that appending to a dynamic array costs $O(1)$ amortised, using the aggregate, accounting and potential methods"
  - "Predict the cost of every operation on Python's `list`, and explain why some growth rules are quadratic"
---

Run `a.append(x)` a million times in Python and it finishes in a blink. Yet a Python list
keeps its items side by side in one block of memory, and memory blocks cannot simply be
stretched: the bytes after your block may already belong to something else. So what happens
when the block is full? The list allocates a bigger block somewhere else and **copies every
item across**. A single append can therefore cost a million steps. How, then, can a million
appends be fast? The answer is one of the most useful ideas in the analysis of data
structures, **amortised analysis**, and in this lesson you will build the structure, the
**dynamic array**, and prove why it works.

## Arrays: constant-time indexing, fixed size

An **array** is a sequence of equally sized slots stored **contiguously**, one after another,
in memory. If the array starts at address $b$ and each slot takes $s$ bytes, then slot $i$
lives at

$$\text{address}(i) = b + i \cdot s.$$

One multiplication and one addition find any slot, however long the array is. That is why
reading or writing `a[i]` takes $O(1)$ time: the computer does not walk from the front, it
jumps straight there. This property is called **random access**.

```text
 index:     0      1      2      3      4
         +------+------+------+------+------+
 memory: |  17  |  42  |   8  |  99  |   3  |
         +------+------+------+------+------+
 address: 1000   1008   1016   1024   1032      (8-byte slots, b = 1000)
```

The price of contiguity is a **fixed size**. When you allocate an array you ask for a
particular number of slots, its **capacity**. The memory just after it may be in use, so the
array cannot grow in place. Languages such as C and Java give you exactly this kind of
array (`int a[5];`, `new int[5]`).

Python has no raw fixed array in its everyday toolbox, so in this module we **simulate** one:
`[None] * capacity` makes a list with `capacity` slots, and we promise to use it only through
indexing, never `append`, `insert` or `pop`. That way every operation we count is honest.

```python run
def make_array(capacity):
    """A pretend fixed-size array: we only ever index into it."""
    return [None] * capacity

raw = make_array(5)
raw[0] = 17
raw[4] = 3
print(raw)          # [17, None, None, None, 3]
# raw[5] = 1        # would fail: there is no slot 5, the array cannot grow
```

## The dynamic array

A **dynamic array** (also called a resizable array or growable array) hides the fixed size.
It keeps two numbers:

* the **size** $n$: how many items are stored, the length the user sees;
* the **capacity** $c$: how many slots the underlying raw array has, with $n \le c$.

The slots from $n$ to $c - 1$ are spare room. Appending writes into the next spare slot. Only
when there is no spare slot ($n = c$) do we **resize**: allocate a new raw array of capacity
$2c$, copy the $n$ items across, and carry on in the new array.

```text
capacity 4, size 4 (full):   [ a | b | c | d ]
append(e): allocate 8 slots, copy 4 items, then write e
capacity 8, size 5:          [ a | b | c | d | e | . | . | . ]
```

Here is a complete implementation. It counts every item it copies, so we can measure the cost
of resizing directly.

```python run
class DynamicArray:
    def __init__(self):
        self._n = 0                      # size: items stored
        self._cap = 1                    # capacity: slots available
        self._a = [None] * self._cap     # the raw fixed-size array
        self.copies = 0                  # instrumentation: items copied so far

    def __len__(self):
        return self._n

    def __getitem__(self, i):
        if not 0 <= i < self._n:
            raise IndexError("index out of range")
        return self._a[i]

    def __setitem__(self, i, value):
        if not 0 <= i < self._n:
            raise IndexError("index out of range")
        self._a[i] = value

    def _resize(self, new_cap):
        new = [None] * new_cap
        for i in range(self._n):         # the expensive part: copy every item
            new[i] = self._a[i]
        self.copies += self._n
        self._a = new
        self._cap = new_cap

    def append(self, value):
        if self._n == self._cap:         # full: make room first
            self._resize(2 * self._cap)
        self._a[self._n] = value
        self._n += 1

    def __iter__(self):
        for i in range(self._n):
            yield self._a[i]

    def __repr__(self):
        return f"DynamicArray({list(self)}, capacity={self._cap})"

d = DynamicArray()
for x in range(10):
    d.append(x * x)
    print(f"after append({x*x:2}): size={len(d):2}, capacity={d._cap:2}, total copies={d.copies}")
print(d)
print(d[3], len(d))
```

Look at the capacity column: 1, 2, 4, 4, 8, 8, 8, 8, 16, 16. Most appends do one write and
nothing else; a few trigger a resize that copies everything. Those occasional expensive
appends are the ones we must account for.

The other operations follow directly from the layout:

| Operation | Cost | Why |
|---|---|---|
| `d[i]`, `d[i] = x` | $O(1)$ | address arithmetic |
| `append(x)` | $O(1)$ amortised, $O(n)$ worst single call | occasional resize |
| `pop()` from the end | $O(1)$ amortised | nothing to shift |
| `insert(i, x)`, `delete(i)` | $O(n - i)$ | shift every later item by one slot |
| `x in d` | $O(n)$ | linear search |

Inserting at the front is the worst case: every item moves one slot right. You will write
`insert` in the exercises.

## Amortised analysis: the aggregate method

The worst case of a single `append` is $\Theta(n)$, because of the copy. If we stopped there,
we would conclude that $n$ appends cost $O(n^2)$. That bound is true but far too pessimistic:
expensive appends are rare, and each one is followed by many cheap ones.

**Amortised analysis** bounds the **total** cost of a whole sequence of operations, and
spreads it evenly. If any sequence of $m$ operations costs at most $T(m)$, the **amortised
cost** per operation is $T(m)/m$. This is a guarantee about every sequence, worst case
included. It is **not** an average over random inputs, and no probability is involved.

The simplest technique is the **aggregate method**: add up the cost of the whole sequence
directly. Count one unit for each item written by `append` and one for each item copied by a
resize.

Starting from capacity 1, resizes happen when the size reaches 1, 2, 4, 8, ..., and the resize
at size $2^k$ copies $2^k$ items. After $n$ appends, the largest resize copied fewer than $n$
items, so the total copying is

$$1 + 2 + 4 + \dots + 2^k < 2^{k+1} \le 2n, \quad\text{where } 2^k < n.$$

Add the $n$ ordinary writes, and the total cost of $n$ appends is less than $3n$. Divided by
$n$, that is fewer than 3 units per append: $O(1)$ amortised. Let's check it by measurement.

```python run
class CountingArray:
    """Just the bookkeeping of a doubling array: no data, only costs."""
    def __init__(self):
        self.n, self.cap, self.cost = 0, 1, 0
    def append(self):
        if self.n == self.cap:
            self.cost += self.n          # copy every item
            self.cap *= 2
        self.cost += 1                   # write the new item
        self.n += 1

for n in [10, 100, 1000, 10_000, 100_000, 1_000_000]:
    arr = CountingArray()
    for _ in range(n):
        arr.append()
    print(f"n = {n:>9,}: total cost = {arr.cost:>9,}, per append = {arr.cost / n:.3f}")
```

The cost per append stays below 3 however large $n$ grows. It wobbles between 2 and 3
depending on how close $n$ is to the last power of two.

:::example Why doubling and not "add 100 slots"?
**Problem.** A programmer argues that doubling wastes memory, and proposes growing the array
by a fixed 100 slots each time. Compare the total copying cost for $n$ appends.

**Plan.** Find when resizes happen and how much each copies, then sum.

**Solution.**

1. With "add $k$" growth, the capacities are $k, 2k, 3k, \dots$, so a resize happens when the
   size reaches each multiple of $k$, and the $j$-th resize copies $jk$ items.
2. For $n$ appends there are about $n/k$ resizes, so the copying totals
   $$k(1 + 2 + \dots + n/k) \approx k \cdot \frac{(n/k)^2}{2} = \frac{n^2}{2k}.$$
3. That is $\Theta(n^2)$ in total and $\Theta(n)$ amortised per append. The constant $k$ only
   divides it: with $k = 100$ and $n = 10^6$, about $5 \times 10^9$ copies.
4. With doubling, the total is under $2n = 2 \times 10^6$.

```python run
def total_copies(n, grow, start=1):
    """Items copied while appending n items, if a full array of capacity c grows to grow(c)."""
    cap, copies = start, 0
    for size in range(n):            # size = items stored before this append
        if size == cap:
            copies += size
            cap = grow(cap)
    return copies

n = 100_000
print("double:  ", total_copies(n, lambda c: 2 * c))
print("x1.5:    ", total_copies(n, lambda c: c + c // 2 + 1))
print("add 100: ", total_copies(n, lambda c: c + 100, start=100))
```

**Check.** For $n = 10^5$, the formula $n^2/(2k)$ predicts $10^{10}/200 = 5 \times 10^7$ for
"add 100", and the program prints a number very close to that (it is a little below because
the last capacity jump is not counted). Doubling copies about $1.3 \times 10^5$, less than
$2n$. The lesson: the growth must be **proportional** to the current size, by any factor
greater than 1. A factor $r$ gives total copying of about $n \cdot \frac{r}{r-1}$ at most:
$2n$ for $r = 2$, $3n$ for $r = 1.5$.
:::

## Two more proofs: the accounting and potential methods

The aggregate method needs a neat closed form for the total. Two other techniques reason one
operation at a time, which scales to more complicated structures.

**The accounting method** (or banker's method). Charge each operation a fixed fee, its
**amortised cost**. When the fee is more than the real cost, the surplus is stored as
**credit** on the data structure; when an operation costs more than its fee, it pays the
difference out of stored credit. If the credit never goes negative, the total fees bound the
total real cost.

For the doubling array, charge **3 coins** per append:

* 1 coin pays for writing the new item;
* 2 coins are left on that new item as credit.

Just after a resize to capacity $2c$, the array holds $c$ items and no credit is needed. Before
the next resize, $c$ more items are appended, each leaving 2 coins: $2c$ coins in total. The
next resize copies $2c$ items, costing exactly $2c$ coins. The credit never runs out, so $n$
appends cost at most $3n$.

**The potential method** stores the credit as a single number computed from the state, called
the **potential** $\Phi$. The amortised cost of an operation is its real cost plus the change in
potential:

$$\hat{c} = c_{\text{real}} + \Phi_{\text{after}} - \Phi_{\text{before}}.$$

Summed over a sequence, the potentials telescope, so the total amortised cost equals the total
real cost plus $\Phi_{\text{end}} - \Phi_{\text{start}}$. As long as $\Phi$ starts at 0 and never
goes negative, the amortised costs bound the real costs.

For the doubling array choose $\Phi = 2n - c$ (twice the size, minus the capacity). After the
first append the array is always at least half full, so $\Phi \ge 0$.

* **Append without a resize:** real cost 1; $n$ goes up by 1, so $\Phi$ rises by 2.
  Amortised cost $1 + 2 = 3$.
* **Append with a resize** from capacity $c$ when $n = c$: real cost $c + 1$ (copy $c$, write 1).
  Before, $\Phi = 2c - c = c$. After, $n = c + 1$ and capacity $2c$, so
  $\Phi = 2(c + 1) - 2c = 2$. Amortised cost $(c + 1) + (2 - c) = 3$.

Both cases cost 3: the potential falls by just enough during a resize to pay for the copy.

:::definition Amortised cost
An operation has **amortised cost** $\hat{c}$ if every sequence of $m$ operations, starting from
an empty structure, has total real cost at most $\sum \hat{c} = m\hat{c}$ (plus a constant).
Amortised bounds are worst-case guarantees over **sequences**; they say nothing about how long
any single operation takes.
:::

That last sentence matters in practice. A video game or a pacemaker that needs every step to
finish within a few microseconds cannot accept an occasional $\Theta(n)$ pause, even if the
average is excellent. Such **real-time** systems use structures with **worst-case** bounds,
for example arrays that copy a few old items during each append instead of all at once.

## Shrinking without thrashing

If a program appends a million items and then pops almost all of them, a doubling array still
holds a million slots. To give memory back we can **shrink**: allocate a smaller array and copy
the remaining items. The obvious rule, "halve the capacity when the array becomes half full",
has a nasty flaw.

:::example Thrashing at the boundary
**Problem.** An array grows by doubling when full and halves when its size falls to half the
capacity. It holds 8 items in capacity 8. The program then alternates `append`, `pop`,
`append`, `pop`, ... Find the cost of each operation.

**Solution.**

1. `append`: the array is full, so it resizes to 16 and copies 8 items. Size 9, capacity 16.
2. `pop`: size 8 is now half of 16, so it shrinks to 8 and copies 8 items. Size 8, capacity 8.
3. `append`: full again, so it grows to 16 and copies 8 items.
4. Every single operation copies $n/2$ or more items: $\Theta(n)$ each, forever.

**Fix.** Leave a gap between the grow and shrink thresholds. Grow when full, but shrink only
when the array is **a quarter full**, and then halve. After a shrink the array is half full,
so it takes at least $c/4$ more operations to reach either threshold again, and those
operations pay for the next copy.

```python run
def cost_of_pattern(shrink_when):
    """Copies made by 1000 append/pop pairs right at the boundary."""
    n, cap, copies = 8, 8, 0
    for _ in range(1000):
        if n == cap:                         # append
            copies += n; cap *= 2
        n += 1
        n -= 1                               # pop
        if cap > 1 and n <= cap * shrink_when:
            copies += n; cap //= 2
    return copies

print("shrink at 1/2 full:", cost_of_pattern(0.5), "items copied")
print("shrink at 1/4 full:", cost_of_pattern(0.25), "items copied")
```

**Check.** With the half-full rule, each of the 1000 rounds copies 16 items: 16,000 copies.
With the quarter-full rule, the array grows once to capacity 16 and then never resizes again:
8 copies.
:::

With the quarter rule, a potential argument shows that any mix of appends and pops costs
$O(1)$ amortised each. You will implement this `pop` in the exercises.

## Python's `list` is a dynamic array

CPython's `list` is exactly this structure, written in C. It stores an array of pointers to
objects, and when it runs out of room it over-allocates. In recent versions the new capacity
is roughly the needed size plus an eighth, plus a small constant: a growth factor near 1.125
rather than 2. That uses less spare memory, and the analysis above still applies: any factor
greater than 1 gives $O(1)$ amortised appends, with a larger constant. You can watch the jumps
with `sys.getsizeof`, which reports the bytes the list object uses, including its spare slots:

```python run
import sys

a = []
last = sys.getsizeof(a)
print(f"len  0: {last} bytes")
for i in range(1, 65):
    a.append(i)
    size = sys.getsizeof(a)
    if size != last:                       # the underlying array was reallocated
        print(f"len {i:2}: {size} bytes")
        last = size
```

The exact numbers depend on your Python version and machine (each pointer is 8 bytes on a
64-bit system), but the pattern is the point: the size jumps only now and then, and the jumps
grow with the list. Other languages make different trade-offs: Java's `ArrayList` grows by
about 1.5 times, and C++ `std::vector` implementations typically grow by 1.5 or 2.

Knowing the layout tells you the cost of every list method without memorising a table:

| Python | What happens inside | Cost |
|---|---|---|
| `a[i]`, `a[i] = x`, `len(a)` | address arithmetic, stored size | $O(1)$ |
| `a.append(x)`, `a.pop()` | write or clear the last slot | $O(1)$ amortised |
| `a.insert(0, x)`, `a.pop(0)` | shift every item | $O(n)$ |
| `a.insert(i, x)`, `a.pop(i)`, `del a[i]` | shift items after `i` | $O(n - i)$ |
| `x in a`, `a.index(x)`, `a.remove(x)` | linear search | $O(n)$ |
| `a + b`, `a[i:j]`, `a.copy()` | build a new array | $O(\text{length of result})$ |
| `a.extend(b)` | resize once if needed, copy `b` in | $O(\text{len}(b))$ amortised |

The line that bites most often is `pop(0)`. A program that treats a list as a queue, adding at
the back and removing from the front, does $\Theta(n)$ work per removal. Lesson 3 shows the
right tool for that job.

```python run
import time

def drain(n, front):
    a = list(range(n))
    t = time.perf_counter()
    while a:
        a.pop(0) if front else a.pop()
    return time.perf_counter() - t

for n in [20_000, 40_000, 80_000]:
    print(f"n = {n:>6}: pop() {drain(n, False)*1000:7.2f} ms   pop(0) {drain(n, True)*1000:7.2f} ms")
```

Doubling $n$ roughly doubles the time for `pop()` (linear in total) but roughly quadruples it
for `pop(0)` (quadratic in total), once $n$ is large enough for the growth to show.

:::warning Common mistakes
1. **Confusing amortised with average.** "Append is $O(1)$ amortised" holds for **every**
   sequence of appends, not just typical ones. "Hash table lookup is $O(1)$ on average" (lesson 4)
   is a different kind of statement, about random behaviour.
2. **Thinking amortised means every call is fast.** One append can still take $\Theta(n)$. If
   you need a hard limit on every operation, amortised bounds are not enough.
3. **Growing by a constant amount.** Adding 10, 100 or 1000 slots per resize makes $n$ appends
   cost $\Theta(n^2)$. The growth must be proportional to the size.
4. **Shrinking at half full.** Use a gap (grow when full, shrink at a quarter) or a sequence
   of operations at the boundary costs $\Theta(n)$ each.
5. **Mixing up size and capacity.** Bounds checks use the size $n$; the slots between $n$ and
   $c$ hold no valid data. An `__getitem__` that checks against the capacity returns garbage.
6. **Treating `list.pop(0)` and `list.insert(0, x)` as cheap.** They shift the whole list.
:::

:::quiz Quick check
- q: "A doubling dynamic array starts with capacity 1. How many items in total are copied during resizes while appending 17 items?"
  options: ["16", "17", "31", "32"]
  answer: C
  solution: |
    1. Resizes happen when an append finds the array full: at sizes 1, 2, 4, 8 and 16.
    2. Each copies the current size: $1 + 2 + 4 + 8 + 16 = 31$.
    3. So the answer is **C**. It is below $2n = 34$, as the aggregate bound promises. 16 and 32 are capacities, not copy counts; 17 counts appends.
- q: "Which statements about amortised cost are true? Select all that apply."
  type: multi
  options: ["It bounds the total cost of every sequence of operations", "It is an average over random inputs", "A single operation may cost much more than its amortised cost", "If append is $O(1)$ amortised, then no append ever takes more than constant time"]
  answer: [A, C]
  solution: |
    1. A is the definition: $m$ operations cost at most $m$ times the amortised cost.
    2. B is false: no probability is involved. It is a worst-case guarantee about sequences.
    3. C is true: a resizing append copies $n$ items, far more than 3 units.
    4. D is false for exactly the reason in C.
- q: "A dynamic array grows by adding 50 slots whenever it is full. What is the total cost of $n$ appends?"
  options: ["$\\Theta(n)$", "$\\Theta(n \\log n)$", "$\\Theta(n^2)$", "$\\Theta(n/50)$"]
  answer: C
  solution: |
    1. Resizes happen at sizes 50, 100, 150, ..., about $n/50$ of them.
    2. The $j$-th copies $50j$ items, so the total is about $50 \cdot \frac{(n/50)^2}{2} = n^2/100$.
    3. That is $\Theta(n^2)$: **C**. The constant 50 divides the total but does not change its growth rate.
- q: "In the potential method for a doubling array we used $\\Phi = 2n - c$. What is the amortised cost of an append that triggers a resize from capacity 8?"
  options: ["9", "3", "1", "11"]
  answer: B
  solution: |
    1. Before: $n = c = 8$, so $\Phi = 16 - 8 = 8$.
    2. Real cost: copy 8 items and write 1, so 9.
    3. After: $n = 9$, $c = 16$, so $\Phi = 18 - 16 = 2$.
    4. Amortised cost $= 9 + (2 - 8) = 3$: **B**. Option A is the real cost, ignoring the potential.
:::

## Exercises

:::exercise [easy] Negative indices
Python lets you write `a[-1]` for the last item. Make `__getitem__` and `__setitem__` of this
dynamic array accept indices from `-len(d)` to `len(d) - 1`, and raise `IndexError` for
anything else.

```python starter
class DynamicArray:
    def __init__(self):
        self._n, self._cap = 0, 1
        self._a = [None]

    def __len__(self):
        return self._n

    def append(self, value):
        if self._n == self._cap:
            new = [None] * (2 * self._cap)
            for i in range(self._n):
                new[i] = self._a[i]
            self._a, self._cap = new, 2 * self._cap
        self._a[self._n] = value
        self._n += 1

    def __getitem__(self, i):
        # your code here
        pass

    def __setitem__(self, i, value):
        # your code here
        pass
```

```python tests
d = DynamicArray()
for x in [10, 20, 30]:
    d.append(x)
assert d[0] == 10 and d[2] == 30
assert d[-1] == 30, "d[-1] should be the last item"
assert d[-3] == 10, "d[-3] should be the first item"
d[-2] = 99
assert d[1] == 99, "setting d[-2] should change index 1"
for bad in [3, -4, 100]:
    try:
        d[bad]
        assert False, f"d[{bad}] should raise IndexError"
    except IndexError:
        pass
try:
    d[3] = 1
    assert False, "d[3] = 1 should raise IndexError (slot 3 is spare capacity, not data)"
except IndexError:
    pass
```

:::solution
```python
class DynamicArray:
    def __init__(self):
        self._n, self._cap = 0, 1
        self._a = [None]

    def __len__(self):
        return self._n

    def append(self, value):
        if self._n == self._cap:
            new = [None] * (2 * self._cap)
            for i in range(self._n):
                new[i] = self._a[i]
            self._a, self._cap = new, 2 * self._cap
        self._a[self._n] = value
        self._n += 1

    def _index(self, i):
        if i < 0:
            i += self._n              # -1 becomes n - 1, -n becomes 0
        if not 0 <= i < self._n:
            raise IndexError("index out of range")
        return i

    def __getitem__(self, i):
        return self._a[self._index(i)]

    def __setitem__(self, i, value):
        self._a[self._index(i)] = value
```
A negative index counts from the end, so adding $n$ converts it. The check uses the **size**
`_n`, not the capacity: index 3 exists in the raw array (capacity 4) but holds no data. One
helper `_index` keeps the two methods consistent.
:::
:::

:::exercise [easy] How many resizes?
A doubling array starts at capacity 1. Write `resizes(n)` that returns how many times it
resizes while $n$ items are appended. Simulate it with a loop; then check that the answer
equals $\lceil \log_2 n \rceil$ for $n \ge 1$.

```python starter
def resizes(n):
    # your code here
    pass
```

```python tests
assert resizes(0) == 0
assert resizes(1) == 0, "the first item fits in the initial slot"
assert resizes(2) == 1
assert resizes(3) == 2
assert resizes(4) == 2
assert resizes(5) == 3
assert resizes(1024) == 10
assert resizes(1025) == 11
import math
for n in range(1, 2000):
    assert resizes(n) == math.ceil(math.log2(n)), f"wrong for n = {n}"
```

:::solution
```python
def resizes(n):
    cap, count = 1, 0
    for size in range(n):          # size = items already stored
        if size == cap:            # full: this append resizes
            cap *= 2
            count += 1
    return count
```
A resize happens whenever an append arrives at a full array, that is when the size is
1, 2, 4, ... For $n$ items the last append happens at size $n - 1$, so we count the powers of
two up to $n - 1$: there are $\lceil \log_2 n \rceil$ of them. Only a logarithmic number of
appends are expensive; that is why their cost spreads so thinly.
:::
:::

:::exercise [medium] Insert at any position
Add `insert(i, value)` for $0 \le i \le n$: it puts `value` at index `i` and moves the items
from `i` onwards one slot to the right. Grow the array first if it is full. Use only indexing on
the raw array (no `list.insert`).

```python starter
class DynamicArray:
    def __init__(self):
        self._n, self._cap = 0, 1
        self._a = [None]

    def __len__(self):
        return self._n

    def __getitem__(self, i):
        if not 0 <= i < self._n:
            raise IndexError("index out of range")
        return self._a[i]

    def _resize(self, new_cap):
        new = [None] * new_cap
        for i in range(self._n):
            new[i] = self._a[i]
        self._a, self._cap = new, new_cap

    def append(self, value):
        self.insert(self._n, value)

    def insert(self, i, value):
        # your code here
        pass
```

```python tests
d = DynamicArray()
for x in [1, 2, 3]:
    d.append(x)
d.insert(0, 0)
assert [d[k] for k in range(len(d))] == [0, 1, 2, 3], "insert at the front"
d.insert(2, 9)
assert [d[k] for k in range(len(d))] == [0, 1, 9, 2, 3], "insert in the middle"
d.insert(5, 7)
assert [d[k] for k in range(len(d))] == [0, 1, 9, 2, 3, 7], "insert at the end"
try:
    d.insert(10, 1)
    assert False, "insert beyond the end should raise IndexError"
except IndexError:
    pass
import random
ref, e = [], DynamicArray()
for _ in range(300):
    i, v = random.randint(0, len(ref)), random.random()
    ref.insert(i, v); e.insert(i, v)
assert [e[k] for k in range(len(e))] == ref, "random inserts should match list.insert"
```

:::hint
Shift from the **back**: copy slot $n-1$ to $n$, then $n-2$ to $n-1$, and so on down to `i`.
Shifting from the front would overwrite items before you have moved them.
:::

:::solution
```python
class DynamicArray:
    def __init__(self):
        self._n, self._cap = 0, 1
        self._a = [None]

    def __len__(self):
        return self._n

    def __getitem__(self, i):
        if not 0 <= i < self._n:
            raise IndexError("index out of range")
        return self._a[i]

    def _resize(self, new_cap):
        new = [None] * new_cap
        for i in range(self._n):
            new[i] = self._a[i]
        self._a, self._cap = new, new_cap

    def append(self, value):
        self.insert(self._n, value)

    def insert(self, i, value):
        if not 0 <= i <= self._n:          # i == n is allowed: insert at the end
            raise IndexError("insert position out of range")
        if self._n == self._cap:
            self._resize(2 * self._cap)
        for k in range(self._n, i, -1):    # k = n, n-1, ..., i+1
            self._a[k] = self._a[k - 1]
        self._a[i] = value
        self._n += 1
```
The loop moves $n - i$ items, so `insert` costs $O(n - i)$ plus the amortised resize: $O(1)$ at
the end, $O(n)$ at the front. Moving from the back means each item is copied into a slot that
has already been vacated.
:::
:::

:::exercise [medium] Pop and shrink
Add `pop()`, which removes and returns the last item (raise `IndexError` if empty). After
removing, if the capacity is more than 1 and the size is at most a quarter of the capacity,
halve the capacity. Keep the `copies` counter up to date in `_resize`.

```python starter
class DynamicArray:
    def __init__(self):
        self._n, self._cap = 0, 1
        self._a = [None]
        self.copies = 0

    def __len__(self):
        return self._n

    def _resize(self, new_cap):
        new = [None] * new_cap
        for i in range(self._n):
            new[i] = self._a[i]
        self.copies += self._n
        self._a, self._cap = new, new_cap

    def append(self, value):
        if self._n == self._cap:
            self._resize(2 * self._cap)
        self._a[self._n] = value
        self._n += 1

    def pop(self):
        # your code here
        pass
```

```python tests
d = DynamicArray()
for x in range(16):
    d.append(x)
assert d._cap == 16
assert d.pop() == 15 and d._cap == 16
for _ in range(11):
    d.pop()
assert len(d) == 4 and d._cap == 8, "4 items in 16 slots is a quarter: shrink to 8"
assert d.pop() == 3
try:
    e = DynamicArray()
    e.pop()
    assert False, "pop from an empty array should raise IndexError"
except IndexError:
    pass
# no thrashing at the boundary
f = DynamicArray()
for x in range(8):
    f.append(x)
before = f.copies
for _ in range(1000):
    f.append(0)
    f.pop()
assert f.copies - before <= 16, "alternating append/pop must not copy on every operation"
# empty out completely
while len(f):
    f.pop()
assert f._cap >= 1
```

:::solution
```python
class DynamicArray:
    def __init__(self):
        self._n, self._cap = 0, 1
        self._a = [None]
        self.copies = 0

    def __len__(self):
        return self._n

    def _resize(self, new_cap):
        new = [None] * new_cap
        for i in range(self._n):
            new[i] = self._a[i]
        self.copies += self._n
        self._a, self._cap = new, new_cap

    def append(self, value):
        if self._n == self._cap:
            self._resize(2 * self._cap)
        self._a[self._n] = value
        self._n += 1

    def pop(self):
        if self._n == 0:
            raise IndexError("pop from empty array")
        self._n -= 1
        value = self._a[self._n]
        self._a[self._n] = None            # drop the reference so it can be freed
        if self._cap > 1 and self._n <= self._cap // 4:
            self._resize(self._cap // 2)
        return value
```
Setting the vacated slot to `None` matters in Python: otherwise the raw array keeps the old
object alive (a small memory leak called **loitering**). Shrinking at a quarter and halving
leaves the array half full, so neither threshold can be reached again until a quarter of the
capacity's worth of operations has happened; those operations pay for the next copy.
:::
:::

:::exercise [hard] Any growth rule
Write `total_copies(n, grow, start=1)` returning the number of items copied while appending
$n$ items to an array of initial capacity `start` that, when full at capacity $c$, grows to
`grow(c)`. Then use it to find the smallest $n$ for which "add 1000 slots" growth (starting at
1000) copies more items in total than doubling (starting at 1).

```python starter
def total_copies(n, grow, start=1):
    # your code here
    pass

def crossover():
    # smallest n where add-1000 copies more than doubling
    pass
```

```python tests
double = lambda c: 2 * c
assert total_copies(1, double) == 0
assert total_copies(2, double) == 1
assert total_copies(17, double) == 31
assert total_copies(1000, double) == 1023
for n in [10, 1000, 54321]:
    assert total_copies(n, double) < 2 * n, "doubling copies fewer than 2n items"
assert total_copies(5000, lambda c: c + 1000, start=1000) == 10000, "1000+2000+3000+4000"
n0 = crossover()
assert total_copies(n0, lambda c: c + 1000, 1000) > total_copies(n0, double)
assert total_copies(n0 - 1, lambda c: c + 1000, 1000) <= total_copies(n0 - 1, double)
```

:::hint
`total_copies` is a loop over the size before each append, as in the lesson. For the crossover,
try `n = 1, 2, 3, ...` until the condition holds; it is a few thousand at most, so a simple loop
is fast enough.
:::

:::solution
```python
def total_copies(n, grow, start=1):
    cap, copies = start, 0
    for size in range(n):
        if size == cap:
            copies += size
            cap = grow(cap)
    return copies

def crossover():
    n = 1
    while total_copies(n, lambda c: c + 1000, 1000) <= total_copies(n, lambda c: 2 * c):
        n += 1
    return n
```
For small $n$, "add 1000" copies nothing at all while doubling has already copied a few
thousand items, so constant growth looks better. But its copies grow quadratically: by
$n = 2001$ it has copied $1000 + 2000 = 3000$ items, more than doubling's $2047$, and the gap
only widens from there (at $n = 10^5$ it is about 5 million against 131 thousand). Small tests can make a quadratic algorithm look good; asymptotics
tell you who wins in the end.
:::
:::

:::exercise [hard] The binary counter
A classic amortised analysis. A binary counter is a list of bits, least significant first
(`[1, 1, 0]` means 3). `increment(bits)` adds 1: it flips trailing 1s to 0 until it finds a 0,
which it flips to 1 (append a new bit if every bit was 1). It returns the number of bits it
flipped. A single increment can flip many bits (`0111...1` to `1000...0`), but show by running it
that $n$ increments from zero flip fewer than $2n$ bits in total, and write the accounting
argument in a comment.

```python starter
def increment(bits):
    # flip bits, return how many were flipped
    pass

def total_flips(n):
    bits = []
    return sum(increment(bits) for _ in range(n))
```

```python tests
b = []
assert increment(b) == 1 and b == [1]
assert increment(b) == 2 and b == [0, 1], "1 -> 2 flips two bits"
assert increment(b) == 1 and b == [1, 1]
assert increment(b) == 3 and b == [0, 0, 1], "3 -> 4 flips three bits (one is appended)"
c = [1, 1, 1, 1]
assert increment(c) == 5 and c == [0, 0, 0, 0, 1]
for n in [1, 7, 100, 1023, 1024, 5000]:
    assert total_flips(n) < 2 * n, f"total flips for n = {n} should be below 2n"
bits = []
for _ in range(37):
    increment(bits)
assert sum(bit << i for i, bit in enumerate(bits)) == 37, "counter value should be 37"
```

:::hint
Accounting: charge 2 coins per increment. An increment sets **exactly one** bit to 1; pay 1 coin
for that flip and leave the other on the bit. Every 1 bit then carries a coin. What pays for
flipping a 1 back to 0?
:::

:::solution
```python
def increment(bits):
    flips, i = 0, 0
    while i < len(bits) and bits[i] == 1:
        bits[i] = 0                 # carry: 1 -> 0
        flips += 1
        i += 1
    if i == len(bits):
        bits.append(1)              # grew a new bit (counted as a flip from 0)
    else:
        bits[i] = 1
    flips += 1
    return flips
    # Accounting argument: charge 2 coins per increment. Each increment sets exactly
    # one bit from 0 to 1; one coin pays for that flip and the other is stored on the
    # new 1 bit. Every 1 bit therefore always carries one coin, which pays for the day
    # it is reset to 0 by a carry. Credit never goes negative, so n increments cost at
    # most 2n flips: O(1) amortised, although one increment can flip log n bits.

def total_flips(n):
    bits = []
    return sum(increment(bits) for _ in range(n))
```
Bit 0 flips on every increment, bit 1 on every second, bit 2 on every fourth, so the total is
$n + n/2 + n/4 + \dots < 2n$: the aggregate method gives the same bound. The counter and the
doubling array share the same shape of argument: an occasional expensive step paid for by the
cheap steps that came before it.
:::
:::

:::summary
- An **array** stores items contiguously, so indexing is $O(1)$ by address arithmetic, but its **capacity** is fixed.
- A **dynamic array** keeps a size and a capacity; when full it allocates a larger array and copies everything across.
- Growing by a **constant factor** (2, 1.5, 1.125...) makes `append` $O(1)$ **amortised**: $n$ appends with doubling cost under $3n$. Growing by a constant **amount** costs $\Theta(n^2)$ in total.
- **Amortised cost** bounds the total cost of every sequence of operations. It is a worst-case guarantee, not an average, and a single operation can still be slow.
- Three proof techniques: **aggregate** (sum the whole sequence), **accounting** (charge fees and store credit), **potential** (credit as a function $\Phi$ of the state).
- To shrink safely, halve when **a quarter** full, not half full, or operations at the boundary thrash.
- Python's `list` is a dynamic array: `append`/`pop()` are cheap, but `insert(0, x)`, `pop(0)` and `x in a` are $O(n)$.
:::
