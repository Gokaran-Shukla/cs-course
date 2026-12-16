---
title: "Heaps and priority queues"
minutes: 80
objectives:
  - "State the priority queue interface and compare its implementations on unsorted lists, sorted lists and heaps"
  - "Store a complete binary tree in an array and implement a binary heap with sift-up and sift-down"
  - "Build a heap in linear time, and use it for heapsort, top-k selection and merging sorted streams"
  - "Use Python's `heapq` correctly, including tie-breaking, max-heaps and changing priorities"
---

An emergency department does not treat patients in the order they arrive. A nurse gives each
new patient a priority, and whenever a doctor becomes free, the most urgent patient waiting is
seen next. New patients keep arriving, so the waiting list changes all the time. Your operating
system's scheduler, a network router that sends voice packets before e-mail, a game AI searching
for the shortest path and a simulator that always processes the next event in time all face the
same problem: **keep a changing collection, and repeatedly take out the smallest (or largest)
item**. A sorted list makes removal cheap but insertion slow; an unsorted list does the
opposite. The **binary heap** does both in $O(\log n)$ time, in about thirty lines of code, using
nothing but an ordinary array. This lesson shows you how.

## The priority queue

A **priority queue** is an abstract data type (lesson 3) holding items with **priorities**
(also called **keys**). Its operations are:

| Operation | Meaning |
|---|---|
| `push(x)` | add item `x` |
| `pop()` | remove and return the item with the **smallest** key |
| `peek()` | return the smallest item without removing it |
| `len(pq)` | number of items |

This is a **min**-priority queue. A **max**-priority queue removes the largest instead; everything
in this lesson works for both by flipping the comparisons. A stack and a queue are both special
cases: a queue is a priority queue whose key is the arrival time, a stack one whose key is minus
the arrival time.

The two obvious implementations each make one operation slow:

| Implementation | `push` | `pop` (min) | `peek` |
|---|---|---|---|
| Unsorted dynamic array | $O(1)$ amortised (append) | $O(n)$ (scan for the min) | $O(n)$ |
| Sorted dynamic array (largest first) | $O(n)$ (shift to insert) | $O(1)$ (pop the end) | $O(1)$ |
| **Binary heap** | $O(\log n)$ | $O(\log n)$ | $O(1)$ |

With $n = 10^6$ items, $\log_2 n \approx 20$, so a heap does about 20 steps where the others do up
to a million. The trick is to keep the items only **partly** sorted: just ordered enough that the
minimum is easy to find and the order is cheap to repair.

## A tree stored in an array

A **binary tree** is a structure of **nodes** in which each node has at most two **children**, a
left one and a right one. The top node is the **root**; a node with no children is a **leaf**.
The **depth** of a node is the number of edges from the root to it, and the **height** of the
tree is the largest depth. (Lesson 6 uses trees much more; here you need only these words.)

A binary tree is **complete** if every level is full except possibly the last, which is filled
from the left. A complete tree has no gaps, so you can number its nodes level by level, left to
right, starting at 0, and store node number $i$ in `a[i]`:

```text
                 a[0]
              /        \
          a[1]          a[2]
         /    \        /    \
      a[3]    a[4]  a[5]    a[6]
     /   \
  a[7]   a[8]
```

No pointers are needed: the positions are pure arithmetic. For the node at index $i$:

$$
\text{left}(i) = 2i + 1, \qquad \text{right}(i) = 2i + 2, \qquad \text{parent}(i) = \left\lfloor \frac{i - 1}{2} \right\rfloor .
$$

A complete tree with $n$ nodes has height $\lfloor \log_2 n \rfloor$, because level $d$ holds
$2^d$ nodes and the levels above the last hold $2^h - 1$ nodes in total. That logarithmic height
is where the $O(\log n)$ costs come from.

A **binary heap** (or just **heap**) is a complete binary tree stored this way that satisfies the
**heap property**: every node's key is less than or equal to the keys of its children. (That is a
**min-heap**; in a **max-heap** every node is at least as large as its children.) Following any
path down from the root, the keys never decrease, so **the minimum is always at the root**,
`a[0]`. Notice what the property does *not* say: nothing about left versus right, and nothing
about nodes in different branches. A heap is far from sorted.

```python run
a = [1, 3, 2, 7, 4, 5, 9, 8]

def left(i):   return 2 * i + 1
def right(i):  return 2 * i + 2
def parent(i): return (i - 1) // 2

# Print the tree level by level: level d holds indices 2**d - 1 .. 2**(d+1) - 2.
d = 0
while 2**d - 1 < len(a):
    print("level", d, ":", a[2**d - 1 : 2**(d + 1) - 1])
    d += 1

# Check the heap property: every non-root node is >= its parent.
ok = all(a[parent(i)] <= a[i] for i in range(1, len(a)))
print("min-heap?", ok)
print("children of a[1] =", a[1], "are", a[left(1)], "and", a[right(1)])
```

The heap property is equivalent to "every non-root node is at least its parent", which is the
easier test to code: one comparison per node.

## Push and pop: sift-up and sift-down

Both operations first keep the tree **complete** (the shape), then repair the **heap property**
(the order) along a single root-to-leaf path.

**Push.** Append the new item at the end of the array: the next free spot in the bottom level, so
the tree stays complete. It may now be smaller than its parent. If so, swap it with the parent,
and keep going up while it is smaller than its new parent. This is **sift-up** (also called
*bubble-up* or *swim*). It stops at the root at worst, after at most $h = \lfloor \log_2 n \rfloor$
swaps.

**Pop.** The minimum is `a[0]`. You cannot just delete it, because that leaves a hole at the top.
Instead, move the **last** item into the root (the tree stays complete) and remove the last slot.
The new root is probably too big. Swap it with its **smaller** child, and keep going down while it
is bigger than one of its children. This is **sift-down** (*bubble-down*, *sink*). Swapping with
the smaller child matters: that child becomes the parent of the other, so it must be the smaller
of the two.

```python run
class MinHeap:
    def __init__(self):
        self.a = []

    def __len__(self):
        return len(self.a)

    def peek(self):
        if not self.a:
            raise IndexError("peek from empty heap")
        return self.a[0]

    def push(self, x):
        self.a.append(x)
        self._sift_up(len(self.a) - 1)

    def pop(self):
        a = self.a
        if not a:
            raise IndexError("pop from empty heap")
        last = a.pop()            # remove the last slot
        if not a:                 # it was the only item
            return last
        top = a[0]
        a[0] = last               # move the last item to the root
        self._sift_down(0)
        return top

    def _sift_up(self, i):
        a = self.a
        while i > 0:
            p = (i - 1) // 2
            if a[i] < a[p]:
                a[i], a[p] = a[p], a[i]
                i = p
            else:
                break

    def _sift_down(self, i):
        a = self.a
        n = len(a)
        while True:
            smallest = i
            l, r = 2 * i + 1, 2 * i + 2
            if l < n and a[l] < a[smallest]:
                smallest = l
            if r < n and a[r] < a[smallest]:
                smallest = r
            if smallest == i:     # both children (if any) are >= a[i]: done
                return
            a[i], a[smallest] = a[smallest], a[i]
            i = smallest

h = MinHeap()
for x in [5, 3, 8, 1, 4, 2]:
    h.push(x)
    print("push", x, "->", h.a)
print("pop ->", h.pop(), " heap now", h.a)
print("all pops:", [h.pop() for _ in range(len(h))])
```

Popping everything returns the items in sorted order. That is the idea behind heapsort, below.

:::example Tracing a push and a pop
**Problem.** Starting from the empty heap, push 5, 3, 8, 1, 4, 2, then pop once. Show the array
after each step and check it against the program above.

**Plan.** For each push, append and sift up, comparing with the parent at index $(i-1)//2$. For the
pop, move the last item to the root and sift down, always towards the smaller child.

**Solve.**

1. Push 5: `[5]`.
2. Push 3: append at index 1; its parent `a[0] = 5` is bigger, swap: `[3, 5]`.
3. Push 8: index 2, parent 3 is smaller, stop: `[3, 5, 8]`.
4. Push 1: index 3, parent index 1 holds 5, swap: `[3, 1, 8, 5]`; now at index 1, parent 3, swap:
   `[1, 3, 8, 5]`. Two swaps: the new minimum rose all the way to the root.
5. Push 4: index 4, parent index 1 holds 3, stop: `[1, 3, 8, 5, 4]`.
6. Push 2: index 5, parent index 2 holds 8, swap: `[1, 3, 2, 5, 4, 8]`; at index 2, parent 1, stop.
7. Pop: remember the root 1, move the last item 8 to the root: `[8, 3, 2, 5, 4]`. Children of
   index 0 are 3 and 2; the smaller is 2 at index 2, swap: `[2, 3, 8, 5, 4]`. Index 2 has children
   at 5 and 6, both beyond the end, so stop. Return 1.

**Check.** The program printed exactly these arrays. Every parent is at most its children: in
`[2, 3, 8, 5, 4]`, 2 ≤ 3, 8; 3 ≤ 5, 4. Each operation touched only one path of length at most
$\lfloor \log_2 6 \rfloor = 2$.
:::

## Building a heap in linear time, and heapsort

Suppose you already have all $n$ items in a list. Pushing them one by one costs
$O(n \log n)$. There is a faster way, called **heapify** (Floyd, 1964): treat the list as a complete
tree that is out of order, and sift **down** every node that has children, from the last one up
to the root.

```python
def heapify(a):
    n = len(a)
    for i in range(n // 2 - 1, -1, -1):   # last node with a child is n//2 - 1
        sift_down(a, i, n)
```

Why does this work? Leaves are already tiny heaps. When you sift down node $i$, both its subtrees
are already heaps (they were processed earlier, since their indices are larger), and sift-down
turns "a root on top of two heaps" into one heap. By the time you reach index 0, the whole array
is a heap.

Why is it **linear**? Most nodes are near the bottom, where sift-down is short. About $n/2$ nodes
are leaves (no work), about $n/4$ have height 1 (at most 1 swap), $n/8$ have height 2 (at most 2
swaps), and so on. The total number of swaps is at most

$$
\sum_{h \ge 1} \frac{n}{2^{h+1}} \cdot h \;=\; \frac{n}{2} \sum_{h \ge 1} \frac{h}{2^{h}} \;=\; \frac{n}{2} \cdot 2 \;=\; n .
$$

Pushing one at a time is the opposite: most items arrive at the bottom and may climb the whole
height. The experiment below counts the swaps on the worst input for each method.

```python run
def sift_down(a, i, n, counter):
    while True:
        smallest, l, r = i, 2 * i + 1, 2 * i + 2
        if l < n and a[l] < a[smallest]: smallest = l
        if r < n and a[r] < a[smallest]: smallest = r
        if smallest == i:
            return
        a[i], a[smallest] = a[smallest], a[i]
        counter[0] += 1
        i = smallest

def heapify_swaps(items):
    a, c = list(items), [0]
    for i in range(len(a) // 2 - 1, -1, -1):
        sift_down(a, i, len(a), c)
    return c[0]

def push_all_swaps(items):
    a, c = [], 0
    for x in items:
        a.append(x)
        i = len(a) - 1
        while i > 0 and a[i] < a[(i - 1) // 2]:
            a[i], a[(i - 1) // 2] = a[(i - 1) // 2], a[i]
            i = (i - 1) // 2
            c += 1
    return c

for n in [1_000, 10_000, 100_000]:
    data = list(range(n, 0, -1))          # descending: worst case for a min-heap
    print(f"n={n:>7}: one-by-one pushes {push_all_swaps(data):>9} swaps,"
          f"  heapify {heapify_swaps(data):>7} swaps")
```

The pushes grow like $n \log_2 n$; heapify stays below $n$.

**Heapsort** sorts an array in place with a heap. Build a **max**-heap, so the largest item is at
`a[0]`. Swap it with the last item: the largest is now in its final place. Treat the array as one
item shorter, sift the new root down, and repeat. Each of the $n$ steps costs $O(\log n)$, so
heapsort runs in $O(n \log n)$ time in the **worst** case, using $O(1)$ extra space. It is not
**stable** (equal keys can change order), and in practice it is slower than quicksort or merge
sort because sift-down jumps around the array and makes poor use of the cache. Its value is the
guarantee: introsort, used by many C++ standard libraries, falls back to heapsort when quicksort
starts to go badly. You will write heapsort in an exercise.

## Python's `heapq`

Python has no heap class. The `heapq` module provides functions that treat an ordinary list as a
**min-heap**, using exactly the index arithmetic above:

| Function | Does | Cost |
|---|---|---|
| `heapq.heappush(h, x)` | push | $O(\log n)$ |
| `heapq.heappop(h)` | pop the smallest | $O(\log n)$ |
| `h[0]` | peek | $O(1)$ |
| `heapq.heapify(h)` | rearrange a list into a heap, in place | $O(n)$ |
| `heapq.heappushpop(h, x)` | push then pop, faster than both | $O(\log n)$ |
| `heapq.heapreplace(h, x)` | pop then push | $O(\log n)$ |
| `heapq.nsmallest(k, it)`, `nlargest(k, it)` | the $k$ smallest/largest | $O(n \log k)$ |
| `heapq.merge(*sorted_iterables)` | lazily merge sorted inputs | $O(\log k)$ per item |

Three habits make `heapq` safe to use:

* **Use tuples `(priority, item)`.** Tuples compare element by element, so the priority decides.
* **Add a tie-breaker.** If two priorities are equal, Python compares the items next. That may
  give an unwanted order, or crash if the items cannot be compared (dicts, custom objects). Put a
  counter in the middle: `(priority, count, item)`. Counts are unique, so items are never compared,
  and equal priorities come out first-in, first-out.
* **For a max-heap, negate the key**: push `(-priority, ...)` and negate again when you pop.

```python run
import heapq
from itertools import count

tasks = []                 # a list used as a heap
tie = count()              # 0, 1, 2, ...
for priority, name in [(2, "write report"), (1, "fix outage"), (3, "lunch"),
                       (1, "reply to boss"), (2, "review code")]:
    heapq.heappush(tasks, (priority, next(tie), name))

print("heap list:", tasks[:3], "...")
while tasks:
    priority, _, name = heapq.heappop(tasks)
    print(priority, name)

# A max-heap of scores by negation:
scores = [70, 95, 88, 61]
mx = [-s for s in scores]
heapq.heapify(mx)
print("best score:", -mx[0])
```

"fix outage" and "reply to boss" both have priority 1; the counter keeps them in arrival order.
Without it, the comparison falls through to the items, and if they are not comparable Python
raises an error. This block is meant to fail:

```python run expect-error
import heapq
h = []
heapq.heappush(h, (1, {"name": "a"}))
heapq.heappush(h, (1, {"name": "b"}))    # equal priorities: compares the dicts -> TypeError
```

**Top $k$ of a stream.** To find the $k$ largest of $n$ items, you do not need to sort all $n$.
Keep a **min**-heap of the best $k$ seen so far. Its root is the weakest of them, the bar a new
item must beat. For each new item larger than the root, replace the root. That costs
$O(n \log k)$ time and only $O(k)$ memory, so it works on a stream too big to store.
`heapq.nlargest` does this for you.

:::example The k loudest earthquakes in a stream
**Problem.** A sensor network reports earthquake magnitudes one at a time, millions per year. Keep
the 3 largest seen so far, using memory for only 3 numbers.

**Plan.** Use a min-heap of size at most 3. While it has fewer than 3 items, push. Afterwards, if a
new magnitude beats the root (the smallest of the top 3), `heapreplace` pops the root and pushes the
newcomer in one $O(\log k)$ step.

**Solve.**

```python run
import heapq, random

def top_k(stream, k):
    h = []
    for x in stream:
        if len(h) < k:
            heapq.heappush(h, x)
        elif x > h[0]:
            heapq.heapreplace(h, x)   # pop the weakest, push x
    return sorted(h, reverse=True)

random.seed(7)
readings = [round(random.expovariate(1.0) + 2, 2) for _ in range(100_000)]
print("heap answer  :", top_k(readings, 3))
print("sort answer  :", sorted(readings, reverse=True)[:3])
print("heapq.nlargest:", heapq.nlargest(3, readings))
```

1. The first three readings fill the heap.
2. Each later reading is compared with `h[0]`, one comparison for most readings, since few beat the
   current top 3.
3. A reading that does beat it costs one `heapreplace`, $O(\log 3)$.

**Check.** All three methods agree. The heap method used memory for 3 numbers, while sorting needed
all 100,000 in memory and $O(n \log n)$ time.
:::

**Merging $k$ sorted lists.** Put the first item of each list in a min-heap, tagged with which list
it came from. Pop the smallest, output it, and push the next item from the same list. Each of the
$N$ items in total costs $O(\log k)$, so the merge is $O(N \log k)$. This is how databases and
external sorting merge sorted runs that do not fit in memory; `heapq.merge` does it lazily.

## Changing priorities

Some algorithms need to **change** the priority of an item already in the queue. Dijkstra's
shortest-path algorithm (in the graphs module) lowers a vertex's distance when it finds a shorter
route; a scheduler raises the priority of a task that has waited too long. A plain heap cannot
find an item quickly: it is not sorted, so locating it is an $O(n)$ scan. Two standard solutions:

1. **Lazy deletion.** Do not touch the old entry. Push a new entry with the new priority, and
   remember (in a dict) which entry is current. When you pop an entry that is out of date, throw
   it away and pop again. Simple, and $O(\log n)$ per operation, at the price of some stale entries
   in the heap.
2. **An indexed heap.** Keep a dict `pos` from each item to its index in the array, and update it
   on every swap. Then `decrease_key(item, p)` looks up the position in $O(1)$, lowers the key and
   sifts up in $O(\log n)$. More code, no stale entries. You will build one in an exercise.

```python run
import heapq
from itertools import count

class LazyPQ:
    def __init__(self):
        self.heap, self.current, self.tie = [], {}, count()

    def push_or_update(self, item, priority):
        entry = (priority, next(self.tie), item)
        self.current[item] = entry           # the newest entry is the valid one
        heapq.heappush(self.heap, entry)

    def pop(self):
        while self.heap:
            entry = heapq.heappop(self.heap)
            priority, _, item = entry
            if self.current.get(item) is entry:   # skip stale entries
                del self.current[item]
                return item, priority
        raise IndexError("pop from empty priority queue")

    def __len__(self):
        return len(self.current)

pq = LazyPQ()
for item, p in [("A", 5), ("B", 3), ("C", 8)]:
    pq.push_or_update(item, p)
pq.push_or_update("C", 1)        # C becomes the most urgent
print("items:", len(pq), " heap entries:", len(pq.heap))
while len(pq):
    print(pq.pop())
```

The heap held four entries for three items; the stale `("C", 8)` entry was skipped when it surfaced.

:::warning Common mistakes
1. **Thinking a heap is sorted.** Only the root is guaranteed to be the minimum. `h[1]` is **not**
   necessarily the second smallest (it could be `h[2]`), and printing a heap list does not show the
   items in order. Pop repeatedly, or use `sorted(h)`.
2. **Off-by-one index formulas.** With 0-based arrays the children are $2i+1$ and $2i+2$. The
   formulas $2i$ and $2i+1$ are for 1-based arrays (as in many textbooks, which leave `a[0]`
   unused). Mixing the two silently corrupts the heap.
3. **Swapping with the wrong child in sift-down.** You must swap with the **smaller** child (larger
   in a max-heap); otherwise the new parent is bigger than its other child.
4. **Comparing items on ties.** `heappush(h, (p, item))` compares `item`s when priorities are
   equal, which raises `TypeError` for dicts and many objects. Use `(p, count, item)`.
5. **Changing a priority in place.** Editing a key inside the heap list without sifting breaks the
   heap property; later pops return wrong answers with no error. Use lazy deletion or an indexed
   heap.
6. **Using `heapq` functions on a list that is not a heap.** `heappop` on an ordinary list returns
   `a[0]`, not the minimum. Call `heapq.heapify` first.
:::

:::quiz Quick check
- q: "In a 0-based array heap, which indices hold the children and the parent of the node at index 4?"
  options: ["Children 8 and 9, parent 2", "Children 9 and 10, parent 1", "Children 9 and 10, parent 2", "Children 8 and 9, parent 1"]
  answer: B
  solution: |
    1. Children are at $2i + 1 = 9$ and $2i + 2 = 10$.
    2. The parent is at $\lfloor (4 - 1)/2 \rfloor = \lfloor 1.5 \rfloor = 1$.
    3. So **B**. Children 8 and 9 (A, D) come from the 1-based formulas $2i$ and $2i+1$; parent 2 is $4/2$, also 1-based.
- q: "Which of these arrays are valid min-heaps? Select all that apply."
  type: multi
  options: ["`[1, 2, 3, 4, 5]`", "`[1, 5, 2, 6, 7, 3]`", "`[2, 1, 3]`", "`[1, 3, 2, 4, 2]`"]
  answer: [A, B]
  solution: |
    1. Check every non-root node against its parent at index $(i-1)//2$.
    2. A: parents of 2, 3 are 1; parents of 4, 5 are 2. Sorted arrays are always heaps. Valid.
    3. B: 5 and 2 have parent 1; 6 and 7 have parent 5; 3 has parent 2. Valid, even though it is not sorted.
    4. C: 1 at index 1 has parent 2, and 1 < 2. Invalid.
    5. D looks fine near the top, but index 4 holds 2 and its parent, index 1, holds 3. Since 2 < 3, D is invalid. Checking only the first few levels is a common slip.
    6. So the answer is **A and B**.
- q: "What is the running time of building a heap from an unordered list of $n$ items with bottom-up heapify?"
  options: ["$O(\\log n)$", "$O(n)$", "$O(n \\log n)$", "$O(n^2)$"]
  answer: B
  solution: |
    1. Bottom-up heapify sifts down each internal node; a node at height $h$ costs at most $h$ swaps.
    2. About $n/2^{h+1}$ nodes have height $h$, and $\sum_h h\, n / 2^{h+1} = n$.
    3. So the total is $O(n)$: **B**. $O(n \log n)$ (C) is the cost of pushing items one at a time, an upper bound but not tight for heapify.
- q: "Why do programs push `(priority, count, item)` instead of `(priority, item)` onto a `heapq` heap?"
  options: ["Because `heapq` requires tuples of length 3", "So that equal priorities never cause the items themselves to be compared", "To make `heappop` run in $O(1)$", "To turn the min-heap into a max-heap"]
  answer: B
  solution: |
    1. Tuples compare left to right; when priorities tie, the next element is compared.
    2. A unique, increasing count settles every tie, so items are never compared (they may not even support `<`), and ties come out in arrival order: **B**.
    3. `heapq` accepts any comparable values (A is false); costs are unchanged (C); negating the priority is how you get a max-heap (D).
- q: "You need the 10 largest of $n = 10^7$ numbers arriving as a stream. Using a min-heap of size 10, what is the running time?"
  options: ["$O(n)$ comparisons but $O(n)$ memory", "$O(n \\log 10)$, that is $O(n)$, with $O(10)$ memory", "$O(n \\log n)$", "$O(10 \\log n)$"]
  answer: B
  solution: |
    1. Each of the $n$ items is compared with the heap's root; at most one `heapreplace`, $O(\log k)$, follows.
    2. Total $O(n \log k)$ with $k = 10$, which is $O(n)$, and the heap never holds more than 10 items: **B**.
    3. Sorting would be $O(n \log n)$ (C) and would need all items in memory (A). D ignores the need to look at every item.
:::

## Exercises

:::exercise [easy] Is it a heap?
Write `is_min_heap(a)` that returns `True` if the list `a` satisfies the min-heap property (an
empty list and a one-item list are heaps).

```python starter
def is_min_heap(a):
    pass
```

```python tests
assert is_min_heap([]) is True
assert is_min_heap([7]) is True
assert is_min_heap([1, 2, 3, 4, 5]) is True
assert is_min_heap([1, 5, 2, 6, 7, 3]) is True
assert is_min_heap([2, 1, 3]) is False, "1 is smaller than its parent 2"
assert is_min_heap([1, 3, 2, 4, 2]) is False, "index 4 holds 2 but its parent (index 1) holds 3"
assert is_min_heap([1, 1, 1]) is True, "equal keys are allowed"
import heapq, random
for _ in range(50):
    h = [random.randint(0, 20) for _ in range(random.randint(0, 30))]
    heapq.heapify(h)
    assert is_min_heap(h), f"heapify produced a heap but you said no: {h}"
```

:::solution
```python
def is_min_heap(a):
    return all(a[(i - 1) // 2] <= a[i] for i in range(1, len(a)))
```
Every node except the root has exactly one parent, at index $(i-1)//2$. The heap property holds
exactly when every such pair is in order, so one pass of $n-1$ comparisons decides it. Using `<=`
rather than `<` allows equal keys, which heaps permit.
:::
:::

:::exercise [easy] The kth largest
Write `kth_largest(nums, k)` returning the $k$th largest value in `nums` (with `k = 1` the
maximum), using a min-heap of at most `k` items from `heapq`. Do not sort `nums`.

```python starter
import heapq

def kth_largest(nums, k):
    pass
```

```python tests
assert kth_largest([3, 2, 1, 5, 6, 4], 2) == 5
assert kth_largest([3, 2, 3, 1, 2, 4, 5, 5, 6], 4) == 4, "duplicates count separately"
assert kth_largest([7], 1) == 7
import random
for _ in range(100):
    nums = [random.randint(-50, 50) for _ in range(random.randint(1, 40))]
    k = random.randint(1, len(nums))
    assert kth_largest(nums, k) == sorted(nums, reverse=True)[k - 1], (nums, k)
```

:::hint
Keep the $k$ largest seen so far in a min-heap; its root `h[0]` is the smallest of them, which is
the $k$th largest overall once every item has been seen.
:::

:::solution
```python
import heapq

def kth_largest(nums, k):
    h = []
    for x in nums:
        if len(h) < k:
            heapq.heappush(h, x)
        elif x > h[0]:
            heapq.heapreplace(h, x)
    return h[0]
```
The heap always holds the $k$ largest items seen so far. A new item enters only if it beats the
weakest of them (the root), which it replaces. At the end the root is the smallest of the top $k$,
which is the answer. Time $O(n \log k)$, memory $O(k)$.
:::
:::

:::exercise [medium] Heapsort in place
Write `heapsort(a)` that sorts the list `a` in place into **ascending** order using a **max**-heap
built inside `a` itself, and returns `None`. Do not use `heapq`, `sorted` or `list.sort`.

```python starter
def heapsort(a):
    pass
```

```python tests
import random
for n in list(range(0, 12)) + [50, 333]:
    data = [random.randint(-100, 100) for _ in range(n)]
    b = list(data)
    assert heapsort(b) is None, "sort in place and return None"
    assert b == sorted(data), f"wrong result for {data}"
b = list(range(20, 0, -1)); heapsort(b); assert b == list(range(1, 21))
b = [5, 5, 5, 1, 1]; heapsort(b); assert b == [1, 1, 5, 5, 5]
```

:::hint
Write `sift_down(a, i, n)` for a max-heap occupying `a[0:n]` (swap with the **larger** child).
Build the heap by sifting down `i = n//2 - 1, ..., 0`. Then for `end` from `n - 1` down to 1, swap
`a[0]` with `a[end]` and sift down index 0 within `a[0:end]`.
:::

:::solution
```python
def heapsort(a):
    def sift_down(i, n):
        while True:
            largest, l, r = i, 2 * i + 1, 2 * i + 2
            if l < n and a[l] > a[largest]:
                largest = l
            if r < n and a[r] > a[largest]:
                largest = r
            if largest == i:
                return
            a[i], a[largest] = a[largest], a[i]
            i = largest

    n = len(a)
    for i in range(n // 2 - 1, -1, -1):     # build a max-heap in O(n)
        sift_down(i, n)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]          # the max goes to its final place
        sift_down(0, end)                    # repair the heap a[0:end]
```
After building the max-heap, `a[0]` is the largest item; swapping it to `a[end]` puts it in its
final position, and the heap shrinks by one. The new root breaks the heap property only at the
top, so one sift-down repairs it. That is $n - 1$ sift-downs of $O(\log n)$ each: $O(n \log n)$ in
the worst case and $O(1)$ extra space.
:::
:::

:::exercise [medium] Merge k sorted lists
Write `merge_k(lists)` that merges a list of sorted lists into one sorted list in
$O(N \log k)$ time, where $N$ is the total number of items and $k$ the number of lists. Use
`heapq.heappush`/`heappop` (not `heapq.merge` and not `sorted`). Some lists may be empty.

```python starter
import heapq

def merge_k(lists):
    pass
```

```python tests
assert merge_k([]) == []
assert merge_k([[], []]) == []
assert merge_k([[1, 4, 7], [2, 5, 8], [3, 6, 9]]) == list(range(1, 10))
assert merge_k([[1, 1, 2], [1], [], [0, 3]]) == [0, 1, 1, 1, 2, 3]
import random
for _ in range(50):
    ls = [sorted(random.randint(0, 30) for _ in range(random.randint(0, 8)))
          for _ in range(random.randint(0, 6))]
    assert merge_k(ls) == sorted(x for l in ls for x in l), ls
```

:::hint
Push `(value, list_index, position)` for the first item of each non-empty list. When you pop
`(v, i, j)`, append `v` to the output and, if `lists[i]` has an item at `j + 1`, push it. The list
index also breaks ties, so values are the only thing ever compared first.
:::

:::solution
```python
import heapq

def merge_k(lists):
    h = [(l[0], i, 0) for i, l in enumerate(lists) if l]
    heapq.heapify(h)
    out = []
    while h:
        v, i, j = heapq.heappop(h)
        out.append(v)
        if j + 1 < len(lists[i]):
            heapq.heappush(h, (lists[i][j + 1], i, j + 1))
    return out
```
The heap always holds the next unused item of every list that still has items, at most $k$
entries. The smallest of those is the smallest item not yet output, because each list is sorted.
Every item is pushed and popped once, $O(\log k)$ each, so the total is $O(N \log k)$. Including
`i` in the tuple settles ties between equal values without any further comparison.
:::
:::

:::exercise [hard] Running median
Write a class `RunningMedian` with `add(x)` and `median()`. `median()` returns the median of all
numbers added so far: the middle one for an odd count, the mean of the two middle ones for an even
count (as a float). Each `add` must be $O(\log n)$ and `median` $O(1)$. Raise `ValueError` if
`median()` is called before any `add`.

```python starter
import heapq

class RunningMedian:
    def __init__(self):
        pass

    def add(self, x):
        pass

    def median(self):
        pass
```

```python tests
rm = RunningMedian()
try:
    rm.median()
    assert False, "median of nothing should raise ValueError"
except ValueError:
    pass
rm.add(5); assert rm.median() == 5
rm.add(15); assert rm.median() == 10.0
rm.add(1); assert rm.median() == 5
rm.add(3); assert rm.median() == 4.0
import random, statistics
rm = RunningMedian(); seen = []
for _ in range(300):
    x = random.randint(-1000, 1000)
    rm.add(x); seen.append(x)
    assert rm.median() == statistics.median(seen), (seen[-5:], rm.median())
```

:::hint
Keep the smaller half of the numbers in a **max**-heap `low` (store negatives) and the larger half
in a min-heap `high`, with every number in `low` at most every number in `high`, and
`len(low) == len(high)` or `len(low) == len(high) + 1`. The median is then `-low[0]`, or the mean of
`-low[0]` and `high[0]`.
:::

:::solution
```python
import heapq

class RunningMedian:
    def __init__(self):
        self.low = []    # max-heap of the smaller half, stored negated
        self.high = []   # min-heap of the larger half

    def add(self, x):
        # Push through low into high so the halves stay ordered...
        heapq.heappush(self.low, -x)
        heapq.heappush(self.high, -heapq.heappop(self.low))
        # ...then rebalance so low has the extra item when the count is odd.
        if len(self.high) > len(self.low):
            heapq.heappush(self.low, -heapq.heappop(self.high))

    def median(self):
        if not self.low:
            raise ValueError("median of no numbers")
        if len(self.low) > len(self.high):
            return -self.low[0]
        return (-self.low[0] + self.high[0]) / 2
```
Two invariants hold after every `add`: every item of `low` is at most every item of `high`
(pushing `x` into `low` and moving `low`'s maximum into `high` guarantees this), and `low` has
the same number of items as `high` or one more. So the middle of the sorted data sits at the tops
of the heaps. Each `add` does a constant number of heap operations, $O(\log n)$; `median` only
reads the roots.
:::
:::

:::exercise [hard] An indexed priority queue with decrease-key
Write a class `IndexedMinPQ` that stores **distinct** hashable items with numeric priorities in a
binary heap you write yourself (no `heapq`), together with a dict `pos` mapping each item to its
index in the heap array. Methods: `push(item, priority)`, `pop()` returning `(item, priority)` with
the smallest priority, `decrease_key(item, priority)` (the new priority is at most the old one),
`__contains__(item)` and `__len__()`. `pop` on an empty queue raises `IndexError`. All operations
except `__contains__` and `__len__` are $O(\log n)$.

```python starter
class IndexedMinPQ:
    def __init__(self):
        self.heap = []   # list of [priority, item]
        self.pos = {}    # item -> index in self.heap

    def push(self, item, priority):
        pass

    def pop(self):
        pass

    def decrease_key(self, item, priority):
        pass

    def __contains__(self, item):
        pass

    def __len__(self):
        pass
```

```python tests
pq = IndexedMinPQ()
for item, p in [("a", 5), ("b", 3), ("c", 8), ("d", 6)]:
    pq.push(item, p)
assert len(pq) == 4 and "c" in pq and "z" not in pq
pq.decrease_key("c", 1)
assert pq.pop() == ("c", 1)
assert "c" not in pq
assert pq.pop() == ("b", 3)
pq.decrease_key("d", 2)
assert pq.pop() == ("d", 2)
assert pq.pop() == ("a", 5)
assert len(pq) == 0
try:
    pq.pop(); assert False, "empty pop should raise IndexError"
except IndexError:
    pass
import random
pq = IndexedMinPQ(); model = {}
for step in range(2000):
    r = random.random()
    if r < 0.4:
        item = random.randint(0, 300)
        if item not in model:
            p = random.randint(0, 1000); pq.push(item, p); model[item] = p
    elif r < 0.7 and model:
        item = random.choice(list(model))
        p = model[item] - random.randint(0, 50)
        pq.decrease_key(item, p); model[item] = p
    elif model:
        item, p = pq.pop()
        assert p == min(model.values()) and model[item] == p, "popped the wrong item"
        del model[item]
    assert len(pq) == len(model)
    for it, i in pq.pos.items():
        assert pq.heap[i][1] == it, "pos is out of date"
```

:::hint
Write one helper `_swap(i, j)` that swaps two heap entries **and** updates `pos` for both items;
use it in sift-up and sift-down so `pos` can never fall out of date. `decrease_key` sets the new
priority at `pos[item]` and sifts up. In `pop`, swap the root with the last entry, remove the last
entry and its `pos`, then sift down from 0.
:::

:::solution
```python
class IndexedMinPQ:
    def __init__(self):
        self.heap = []   # list of [priority, item]
        self.pos = {}    # item -> index in self.heap

    def _swap(self, i, j):
        h = self.heap
        h[i], h[j] = h[j], h[i]
        self.pos[h[i][1]] = i
        self.pos[h[j][1]] = j

    def _up(self, i):
        while i > 0:
            p = (i - 1) // 2
            if self.heap[i][0] < self.heap[p][0]:
                self._swap(i, p)
                i = p
            else:
                return

    def _down(self, i):
        h, n = self.heap, len(self.heap)
        while True:
            s, l, r = i, 2 * i + 1, 2 * i + 2
            if l < n and h[l][0] < h[s][0]:
                s = l
            if r < n and h[r][0] < h[s][0]:
                s = r
            if s == i:
                return
            self._swap(i, s)
            i = s

    def push(self, item, priority):
        if item in self.pos:
            raise KeyError(f"{item!r} is already in the queue")
        self.heap.append([priority, item])
        self.pos[item] = len(self.heap) - 1
        self._up(len(self.heap) - 1)

    def pop(self):
        if not self.heap:
            raise IndexError("pop from empty priority queue")
        self._swap(0, len(self.heap) - 1)
        priority, item = self.heap.pop()
        del self.pos[item]
        if self.heap:
            self._down(0)
        return item, priority

    def decrease_key(self, item, priority):
        i = self.pos[item]
        if priority > self.heap[i][0]:
            raise ValueError("new priority is larger than the old one")
        self.heap[i][0] = priority
        self._up(i)

    def __contains__(self, item):
        return item in self.pos

    def __len__(self):
        return len(self.heap)
```
The key design decision is that **every** movement of an entry goes through `_swap`, which updates
`pos` for both entries it moves. With that single rule, `pos` is always correct, so
`decrease_key` finds its item in $O(1)$. Lowering a key can only break the heap property between
the item and its parent, so a sift-up repairs it in $O(\log n)$. This structure is exactly what
Dijkstra's and Prim's algorithms need to run in $O((V + E) \log V)$.
:::
:::

:::summary
- A **priority queue** supports `push` and `pop`-the-smallest. Unsorted and sorted arrays make one of them $O(n)$; a **binary heap** makes both $O(\log n)$ and `peek` $O(1)$.
- A heap is a **complete binary tree** stored in an array: children of $i$ at $2i+1$, $2i+2$, parent at $(i-1)//2$; height $\lfloor \log_2 n \rfloor$.
- The **heap property** (each parent at most its children) puts the minimum at the root but leaves the rest only partly ordered.
- **Push** appends and **sifts up**; **pop** moves the last item to the root and **sifts down**, swapping with the smaller child.
- **Bottom-up heapify** builds a heap in $O(n)$; **heapsort** sorts in place in $O(n \log n)$ worst case, but is not stable.
- Python's `heapq` treats a list as a min-heap. Push `(priority, count, item)` to break ties safely, and negate keys for a max-heap.
- Heaps give **top-$k$** in $O(n \log k)$ time and $O(k)$ memory, and **merge $k$ sorted lists** in $O(N \log k)$.
- To change priorities, use **lazy deletion** or an **indexed heap** with a position map and `decrease_key`.
:::
