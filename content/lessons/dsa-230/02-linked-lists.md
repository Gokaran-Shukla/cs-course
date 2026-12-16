---
title: "Linked lists"
minutes: 70
objectives:
  - "Build singly and doubly linked lists from nodes and references"
  - "Insert and delete in $O(1)$ given the right node, and explain what sentinels simplify"
  - "Write the classic pointer algorithms: traversal, in-place reversal, finding the middle and detecting a cycle"
  - "Compare linked lists with dynamic arrays and choose between them, including the effects of memory layout"
---

A music app keeps your play queue as a list. You drag a song from position 3 to position
40,000, then delete one in the middle, then insert another at the front. With a dynamic
array, each of those moves shifts tens of thousands of items. Is there a way to store a
sequence so that rearranging it costs the same few steps however long it is? There is: stop
storing the items next to each other, and let each item point to the next. That idea, the
**linked list**, is the first **pointer-based** structure in this module, and the pointer
techniques you learn here reappear in trees, graphs and nearly every structure that follows.

## Nodes and references

A **node** is a small object holding one item and a **reference** (a pointer) to the next
node. A **singly linked list** is a chain of nodes; the list itself only remembers the first
one, the **head**. The last node's `next` is `None`, which marks the end.

```text
 head
  |
  v
+----+---+    +----+---+    +----+------+
| 12 | --+--->| 99 | --+--->| 37 | None |
+----+---+    +----+---+    +----+------+
 value next
```

In Python every variable already holds a reference to an object, so a node is just an object
with an attribute that refers to another node:

```python run
class Node:
    def __init__(self, value, next=None):
        self.value = value
        self.next = next

    def __repr__(self):
        return f"Node({self.value!r})"

# Build 12 -> 99 -> 37 by hand, from the back
head = Node(12, Node(99, Node(37)))

node = head
while node is not None:          # the standard traversal loop
    print(node.value, end=" -> ")
    node = node.next
print("None")
```

That `while node is not None: ... node = node.next` loop is the heartbeat of every
linked-list algorithm. Reading item $i$ means following $i$ references from the head, so
indexing costs $O(i)$: a linked list has **no random access**. In exchange, the nodes can live
anywhere in memory, and changing the order is a matter of changing a few references.

## A singly linked list class

Wrapping the head in a class lets us keep the size and offer familiar operations. Adding at
the front is the natural operation: make a new node whose `next` is the old head, then make it
the head. Two assignments, whatever the length.

```python run
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

class LinkedList:
    def __init__(self, items=()):
        self.head = None
        self._n = 0
        for x in reversed(list(items)):  # push in reverse so the order is kept
            self.push_front(x)

    def __len__(self):                   # O(1): we keep a counter
        return self._n

    def __iter__(self):
        node = self.head
        while node is not None:
            yield node.value
            node = node.next

    def __repr__(self):
        return "LinkedList([" + ", ".join(repr(v) for v in self) + "])"

    def push_front(self, value):         # O(1)
        self.head = Node(value, self.head)
        self._n += 1

    def pop_front(self):                 # O(1)
        if self.head is None:
            raise IndexError("pop from empty list")
        value = self.head.value
        self.head = self.head.next
        self._n -= 1
        return value

    def find(self, value):               # O(n): returns the node, or None
        node = self.head
        while node is not None and node.value != value:
            node = node.next
        return node

    def insert_after(self, node, value): # O(1) once you have the node
        node.next = Node(value, node.next)
        self._n += 1

    def remove(self, value):             # O(n): find the PREDECESSOR, then bypass
        if self.head is None:
            raise ValueError("value not in list")
        if self.head.value == value:
            self.head = self.head.next
            self._n -= 1
            return
        prev = self.head
        while prev.next is not None and prev.next.value != value:
            prev = prev.next
        if prev.next is None:
            raise ValueError("value not in list")
        prev.next = prev.next.next       # the removed node is no longer reachable
        self._n -= 1

songs = LinkedList(["intro", "verse", "chorus"])
songs.push_front("count-in")
songs.insert_after(songs.find("verse"), "bridge")
songs.remove("intro")
print(songs, len(songs))
print(songs.pop_front(), songs)
```

Notice the asymmetry in `remove`. To delete a node from a singly linked list you must change
its **predecessor's** `next`, but nodes do not know their predecessors. So `remove` walks with
`prev` one step behind, checking `prev.next`, and the head needs its own special case because
it has no predecessor at all. Special cases at the ends are the classic source of linked-list
bugs; the next section removes them.

Appending at the back is $O(n)$ in this class, because we must walk to the last node. Keeping
a second reference, a **tail** pointer, makes `push_back` $O(1)$, at the price of keeping
`tail` correct in every method that might change the last node. Removing the last node is still
$O(n)$ in a singly linked list, because finding the new tail means finding the old tail's
predecessor.

## Doubly linked lists and sentinels

In a **doubly linked list**, each node also has a `prev` reference. Now a node can unlink
itself in $O(1)$: its neighbours are right there.

```text
        +---------+     +------+     +------+     +------+
  ... <-| sentinel|<--->|  A   |<--->|  B   |<--->|  C   |<---> (back to sentinel)
        +---------+     +------+     +------+     +------+
```

The second trick in the picture is a **sentinel** (or **dummy node**): an extra node that holds
no item and sits at both ends, so the list is a ring. An empty list is a sentinel pointing to
itself. Because every real node always has a real `prev` and `next` (possibly the sentinel),
insertion and deletion have **no special cases** for the head, the tail or the empty list.

```python run
class DNode:
    __slots__ = ("value", "prev", "next")      # small, fixed attribute set
    def __init__(self, value=None):
        self.value = value
        self.prev = self.next = self

class DoublyLinkedList:
    def __init__(self, items=()):
        self._s = DNode()                       # sentinel: s.next is first, s.prev is last
        self._n = 0
        for x in items:
            self.push_back(x)

    def __len__(self):
        return self._n

    def __iter__(self):
        node = self._s.next
        while node is not self._s:
            yield node.value
            node = node.next

    def __repr__(self):
        return f"DoublyLinkedList({list(self)})"

    def _insert_between(self, value, before, after):   # the ONE insertion routine
        node = DNode(value)
        node.prev, node.next = before, after
        before.next = node
        after.prev = node
        self._n += 1
        return node

    def unlink(self, node):                             # the ONE deletion routine: O(1)
        node.prev.next = node.next
        node.next.prev = node.prev
        self._n -= 1
        return node.value

    def push_front(self, value): return self._insert_between(value, self._s, self._s.next)
    def push_back(self, value):  return self._insert_between(value, self._s.prev, self._s)

    def pop_front(self):
        if self._n == 0: raise IndexError("pop from empty list")
        return self.unlink(self._s.next)

    def pop_back(self):
        if self._n == 0: raise IndexError("pop from empty list")
        return self.unlink(self._s.prev)

d = DoublyLinkedList([2, 3])
d.push_front(1)
b = d.push_back(4)
print(d)
d.unlink(b)                # remove a node we hold a reference to: O(1)
print(d, d.pop_front(), d.pop_back(), d)
```

All four end operations are $O(1)$, and so is removing any node you hold a reference to. The
cost is memory: two references per item plus the node object itself. (`__slots__` tells Python
that `DNode` objects have exactly these three attributes, which makes each node noticeably
smaller than an ordinary object with a `__dict__`.)

:::example An LRU cache
**Problem.** A web server caches the results of its last `capacity` requests. When the cache is
full and a new result arrives, it evicts the **least recently used** (LRU) entry. Both `get`
and `put` must be $O(1)$.

**Plan.** A dict finds an entry by key in $O(1)$ (lesson 4 explains how). A doubly linked list
keeps entries in order of use: most recent at the front, least recent at the back. The dict maps
each key to its **node**, so we can unlink and move it to the front in $O(1)$.

**Solution.**

1. `get(key)`: look up the node in the dict; unlink it and push it to the front; return its value.
2. `put(key, value)`: if the key exists, update and move to the front. Otherwise, if full, pop
   the back node and delete its key from the dict; then push a new node at the front.
3. Each node stores `(key, value)` so that evicting from the back knows which dict key to delete.

```python run
class DNode:
    __slots__ = ("value", "prev", "next")
    def __init__(self, value=None):
        self.value = value
        self.prev = self.next = self

class DoublyLinkedList:                      # the class above, cut to what the cache needs
    def __init__(self):
        self._s, self._n = DNode(), 0
    def __len__(self):
        return self._n
    def __iter__(self):
        node = self._s.next
        while node is not self._s:
            yield node.value
            node = node.next
    def unlink(self, node):
        node.prev.next, node.next.prev = node.next, node.prev
        self._n -= 1
        return node.value
    def push_front(self, value):
        node, first = DNode(value), self._s.next
        node.prev, node.next = self._s, first
        self._s.next = first.prev = node
        self._n += 1
        return node
    def pop_back(self):
        return self.unlink(self._s.prev)

class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.order = DoublyLinkedList()      # front = most recently used
        self.where = {}                      # key -> node

    def get(self, key):
        if key not in self.where:
            return None
        node = self.where[key]
        k, v = self.order.unlink(node)
        self.where[key] = self.order.push_front((k, v))
        return v

    def put(self, key, value):
        if key in self.where:
            self.order.unlink(self.where.pop(key))
        elif len(self.order) == self.capacity:
            old_key, _ = self.order.pop_back()   # least recently used
            del self.where[old_key]
        self.where[key] = self.order.push_front((key, value))

cache = LRUCache(2)
cache.put("a", 1); cache.put("b", 2)
print(cache.get("a"))        # 1, and "a" becomes most recent
cache.put("c", 3)            # evicts "b", the least recently used
print(cache.get("b"), cache.get("c"), list(cache.order))
```

**Check.** After `put a`, `put b`, `get a`, the order from most to least recent is `a, b`, so
`put c` evicts `b`, and `get("b")` returns `None`. Every operation does a constant number of
dict operations and link changes: $O(1)$. (Each runnable box on this page is self-contained,
so the box repeats the parts of `DoublyLinkedList` that the cache uses.) Python's `functools.lru_cache` and
`collections.OrderedDict` are built on this same pairing of a hash table and a doubly linked
list.
:::

## Pointer algorithms: reverse, middle, cycle

Three short algorithms show the style of thinking linked lists demand: keep a few references,
and change links in an order that never loses part of the list.

**Reversing in place.** Walk the list once, turning each `next` reference around. Three
references are needed: `prev` (the reversed part so far), `node` (the current node) and `nxt`
(the rest, saved before we overwrite `node.next`).

```python run
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def build(items):
    head = None
    for x in reversed(items):
        head = Node(x, head)
    return head

def to_list(head):
    out = []
    while head:
        out.append(head.value)
        head = head.next
    return out

def reverse(head):
    prev = None
    node = head
    while node is not None:
        nxt = node.next      # 1. save the rest of the list
        node.next = prev     # 2. turn this link around
        prev = node          # 3. the reversed part now starts here
        node = nxt           # 4. move on
    return prev              # the old tail is the new head

print(to_list(reverse(build([1, 2, 3, 4, 5]))))
print(to_list(reverse(build([]))), to_list(reverse(build([7]))))
```

Trace it on `1 -> 2 -> 3`: after the first pass `1 -> None` with `prev = 1`; after the second
`2 -> 1 -> None`; after the third `3 -> 2 -> 1 -> None`. It is $O(n)$ time and $O(1)$ extra
space. If step 1 is forgotten, step 2 destroys the only reference to the rest of the list.

**Finding the middle in one pass.** Send two references down the list: `slow` moves one step
at a time and `fast` two. When `fast` reaches the end, `slow` is halfway. This
**slow and fast pointer** (or runner) technique needs no length count.

:::example Floyd's cycle detection
**Problem.** A bug has made some node's `next` point back to an earlier node, so traversal
never ends. Detect whether a linked list has a **cycle**, using $O(1)$ extra memory.

**Plan.** Storing every visited node in a set works but uses $O(n)$ memory. Instead use the
slow and fast pointers: if there is no cycle, `fast` reaches `None`. If there is a cycle, both
pointers end up going round it, and each step the fast one gains one position on the slow one,
so it must eventually land exactly on it, like a faster runner lapping a slower one on a track.

**Solution.**

1. Start `slow` and `fast` at the head.
2. Repeat while `fast` and `fast.next` exist: move `slow` one step and `fast` two steps.
3. If they ever refer to the same node, report a cycle.
4. If the loop ends, `fast` fell off the end: no cycle.

```python run
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def build(items):
    head = None
    for x in reversed(items):
        head = Node(x, head)
    return head

def has_cycle(head):
    slow = fast = head
    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next
        if slow is fast:          # same node object, not just equal values
            return True
    return False

def middle(head):
    slow = fast = head
    while fast is not None and fast.next is not None:
        slow, fast = slow.next, fast.next.next
    return slow.value

head = build([1, 2, 3, 4, 5, 6, 7])
print("middle:", middle(head), " cycle?", has_cycle(head))

last = head
while last.next:
    last = last.next
last.next = head.next.next        # 7 now points back to 3
print("cycle?", has_cycle(head))
```

**Check.** Once both pointers are inside a cycle of length $L$, the gap between them shrinks by
exactly one each step, so they meet within $L$ steps; before that, `slow` enters the cycle
within $n$ steps. Total time $O(n)$, extra space $O(1)$. The test uses `is` because two
different nodes may hold equal values. This algorithm is due to Robert Floyd and is also called
the **tortoise and hare**. An exercise below extends it to find where the cycle starts.
:::

## Linked lists versus arrays in real machines

On paper the comparison is simple:

| Operation | Dynamic array | Singly linked (head + tail) | Doubly linked (sentinel) |
|---|---|---|---|
| Access item $i$ | $O(1)$ | $O(i)$ | $O(i)$ |
| Add/remove at front | $O(n)$ | $O(1)$ | $O(1)$ |
| Add at back | $O(1)$ amortised | $O(1)$ | $O(1)$ |
| Remove at back | $O(1)$ amortised | $O(n)$ | $O(1)$ |
| Insert/delete next to a node you hold | $O(n)$ | $O(1)$ after it | $O(1)$ |
| Search for a value | $O(n)$ | $O(n)$ | $O(n)$ |
| Extra memory per item | a few spare slots | 1 reference + node | 2 references + node |

In practice the dynamic array wins far more often than this table suggests, for two reasons.

1. **Memory locality.** Modern processors fetch memory in **cache lines** of about 64 bytes and
   prefetch the next ones when you read sequentially. Scanning an array streams through memory;
   scanning a linked list jumps to wherever each node happens to live, often missing the cache.
   The same $O(n)$ traversal can be many times slower.
2. **Overhead.** Each node is a separate object with its own header and references. A million
   small integers in linked nodes use several times the memory of an array of pointers.

Linked lists win when you **already hold a reference** to the place where the change happens
(as in the LRU cache), when you **splice** whole chains together in $O(1)$, when items must
never move in memory because other structures point to them, and in **persistent** (immutable)
structures, where many lists share a common tail, as in functional languages such as Haskell and
Lisp. Python's own `collections.deque` is a doubly linked list of fixed-size **blocks** of
items, which keeps most of the locality of an array while making both ends $O(1)$.

```python run
import time

class Node:
    __slots__ = ("value", "next")
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def front_inserts_list(n):
    a = []
    for i in range(n):
        a.insert(0, i)           # shifts everything: O(n) each
    return a

def front_inserts_linked(n):
    head = None
    for i in range(n):
        head = Node(i, head)     # two assignments: O(1) each
    return head

for n in [10_000, 40_000, 80_000]:
    t = time.perf_counter(); front_inserts_list(n); t1 = time.perf_counter() - t
    t = time.perf_counter(); front_inserts_linked(n); t2 = time.perf_counter() - t
    print(f"n = {n:>6}: list.insert(0) {t1*1000:7.1f} ms   linked push_front {t2*1000:6.1f} ms")
```

Note how close the two are at small $n$: `list.insert` shifts with a fast C memory move, while
creating a node runs Python code. The linked list only pulls ahead once the quadratic growth of
the shifting takes over. Measure before you decide.

:::warning Common mistakes
1. **Losing the rest of the list.** Overwriting `node.next` before saving it (as in `reverse`)
   orphans every node after it. Save first, then relink.
2. **Forgetting the head and empty cases.** Deleting the first node, deleting from an empty
   list, and lists of length 1 all need care in a singly linked list. Test them every time, or
   use a sentinel.
3. **Stopping one node too late.** To delete a node you need its predecessor. Loops that test
   `node.next.value` must also check `node.next is not None` first.
4. **Comparing nodes with `==` when you mean `is`.** Cycle detection and "is this the same node"
   questions are about identity, not equal values.
5. **Not updating every reference.** In a doubly linked list each insertion changes four
   references and each deletion two; with a tail pointer, also check whether the tail changed.
   Draw the boxes and arrows before you write the code.
6. **Using a linked list for indexed access.** `get(i)` in a loop over `i` makes a simple scan
   $O(n^2)$. Iterate with the node references instead.
:::

:::quiz Quick check
- q: "In a singly linked list with only a head reference, which operations are $O(1)$? Select all that apply."
  type: multi
  options: ["Insert at the front", "Remove the front node", "Append at the back", "Remove the last node", "Insert after a node you already hold"]
  answer: [A, B, E]
  solution: |
    1. A: a new node pointing at the old head, then move the head: two assignments.
    2. B: move the head to `head.next`.
    3. C: we must walk to the last node first: $O(n)$. A tail pointer would make it $O(1)$.
    4. D: we need the second-to-last node, found only by walking: $O(n)$ even with a tail pointer.
    5. E: `node.next = Node(x, node.next)`: constant time.
- q: "What does this loop leave in `prev` for the list `1 -> 2 -> 3`, if the line `nxt = node.next` is moved to after `node.next = prev`?"
  code: |
    prev, node = None, head
    while node is not None:
        node.next = prev
        nxt = node.next
        prev = node
        node = nxt
  options: ["`3 -> 2 -> 1`", "`1 -> None`", "`1 -> 2 -> 3`", "An infinite loop"]
  answer: B
  solution: |
    1. First pass: `node` is 1. `1.next = None`, then `nxt = 1.next`, which is now `None`.
    2. `prev = 1`, `node = None`, so the loop ends.
    3. `prev` is the single node `1 -> None`; nodes 2 and 3 are lost: **B**.
    4. This is why the rest of the list must be saved **before** the link is overwritten.
- q: "Why does a sentinel node simplify a doubly linked list?"
  options: ["It makes search $O(1)$", "Every real node always has non-`None` neighbours, so insert and delete need no special cases", "It halves the memory used", "It keeps the list sorted"]
  answer: B
  solution: |
    1. With a sentinel at both ends, the first node's `prev` and the last node's `next` are the sentinel rather than `None`.
    2. So the same two or four reference updates work at the ends, in the middle and in an empty list: **B**.
    3. Search is still a linear walk (A); the sentinel costs one extra node (C); order is unaffected (D).
- q: "Floyd's cycle detection moves `slow` one step and `fast` two. Inside a cycle, by how much does the gap between them change each step?"
  options: ["It shrinks by 1", "It shrinks by 2", "It doubles", "It stays the same"]
  answer: A
  solution: |
    1. `fast` moves 2 and `slow` moves 1, so `fast` gains 1 position per step.
    2. Measured as how far `fast` is behind `slow` around the cycle, the gap shrinks by exactly 1, so it reaches 0 without skipping over it: **A**.
:::

## Exercises

:::exercise [easy] Length and indexing
Write `length(head)` returning the number of nodes, and `get(head, i)` returning the value at
index `i` (raise `IndexError` if `i` is out of range or negative).

```python starter
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def length(head):
    pass

def get(head, i):
    pass
```

```python tests
h = Node("a", Node("b", Node("c")))
assert length(h) == 3 and length(None) == 0
assert get(h, 0) == "a" and get(h, 2) == "c"
for bad in [3, -1, 10]:
    try:
        get(h, bad)
        assert False, f"get(h, {bad}) should raise IndexError"
    except IndexError:
        pass
try:
    get(None, 0)
    assert False, "get on an empty list should raise IndexError"
except IndexError:
    pass
```

:::solution
```python
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def length(head):
    count = 0
    while head is not None:
        count += 1
        head = head.next
    return count

def get(head, i):
    if i < 0:
        raise IndexError("negative index")
    node = head
    for _ in range(i):
        if node is None:
            break
        node = node.next
    if node is None:
        raise IndexError("index out of range")
    return node.value
```
Both are the standard traversal loop. `get` follows `i` references, so it is $O(i)$: this is the
missing random access. Reassigning the parameter `head` inside `length` is safe because it only
changes the local name, not the caller's list.
:::
:::

:::exercise [easy] Build from and back to a Python list
Write `from_list(items)` returning the head of a linked list with the same items in the same
order (or `None` for an empty list), and `to_list(head)` doing the reverse. Both must be $O(n)$.

```python starter
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def from_list(items):
    pass

def to_list(head):
    pass
```

```python tests
assert from_list([]) is None
assert to_list(None) == []
assert to_list(from_list([1, 2, 3])) == [1, 2, 3], "order must be preserved"
h = from_list("xyz")
assert h.value == "x" and h.next.value == "y" and h.next.next.next is None
big = list(range(100_000))
assert to_list(from_list(big)) == big
```

:::solution
```python
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def from_list(items):
    head = None
    for x in reversed(list(items)):   # push to the front, back to front
        head = Node(x, head)
    return head

def to_list(head):
    out = []
    while head is not None:
        out.append(head.value)
        head = head.next
    return out
```
Pushing to the front reverses the order, so we push the items back to front. Appending to the
end instead would need a tail reference; walking to the end for every item would make the
build $O(n^2)$.
:::
:::

:::exercise [medium] Remove every match
Write `remove_all(head, value)` that removes every node whose value equals `value` and returns
the (possibly new) head. Do it in one pass, $O(n)$ time and $O(1)$ extra space.

```python starter
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def remove_all(head, value):
    pass
```

```python tests
def from_list(items):
    head = None
    for x in reversed(items):
        head = Node(x, head)
    return head
def to_list(h):
    out = []
    while h:
        out.append(h.value); h = h.next
    return out
assert to_list(remove_all(from_list([1, 2, 1, 3, 1]), 1)) == [2, 3]
assert to_list(remove_all(from_list([1, 1, 1]), 1)) == [], "removing everything gives an empty list"
assert to_list(remove_all(from_list([2, 3]), 9)) == [2, 3]
assert remove_all(None, 5) is None
assert to_list(remove_all(from_list([5, 5, 2, 5]), 5)) == [2], "matches at the head and the tail"
```

:::hint
Two ways. Either first skip matching nodes at the head, then walk with `prev`; or create a
temporary dummy node `Node(None, head)` in front of the list, so the head is no longer a
special case, and return `dummy.next` at the end.
:::

:::solution
```python
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def remove_all(head, value):
    dummy = Node(None, head)          # a temporary sentinel before the head
    prev = dummy
    while prev.next is not None:
        if prev.next.value == value:
            prev.next = prev.next.next    # bypass; do NOT advance prev
        else:
            prev = prev.next
    return dummy.next
```
The dummy node plays the role of a sentinel: every real node now has a predecessor, so the
head needs no special case. The key detail is **not** advancing `prev` after a removal, because
the new `prev.next` has not been checked yet; advancing would skip one of two adjacent matches.
:::
:::

:::exercise [medium] Merge two sorted lists
Given the heads of two linked lists, each sorted in ascending order, return the head of one
sorted list containing all their nodes. Reuse the existing nodes (create at most one dummy
node); it should run in $O(m + n)$.

```python starter
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def merge(a, b):
    pass
```

```python tests
def from_list(items):
    head = None
    for x in reversed(items):
        head = Node(x, head)
    return head
def to_list(h):
    out = []
    while h:
        out.append(h.value); h = h.next
    return out
assert to_list(merge(from_list([1, 4, 6]), from_list([2, 3, 7, 9]))) == [1, 2, 3, 4, 6, 7, 9]
assert to_list(merge(None, from_list([1, 2]))) == [1, 2]
assert to_list(merge(None, None)) == []
assert to_list(merge(from_list([1, 1, 2]), from_list([1, 3]))) == [1, 1, 1, 2, 3]
x = from_list([5])
y = from_list([4])
m = merge(x, y)
assert m is y and m.next is x, "the original nodes should be reused, not copied"
import random
p = sorted(random.sample(range(1000), 200)); q = sorted(random.sample(range(1000), 300))
assert to_list(merge(from_list(p), from_list(q))) == sorted(p + q)
```

:::hint
Keep a `tail` reference to the last node of the merged list, starting at a dummy node. Each step,
attach the smaller of the two front nodes to `tail.next` and advance in that list. When one list
runs out, attach the whole remainder of the other in one assignment.
:::

:::solution
```python
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def merge(a, b):
    dummy = Node(None)
    tail = dummy
    while a is not None and b is not None:
        if a.value <= b.value:           # <= keeps equal items from a first (stable)
            tail.next, a = a, a.next
        else:
            tail.next, b = b, b.next
        tail = tail.next
    tail.next = a if a is not None else b   # splice the leftover chain in O(1)
    return dummy.next
```
Each loop step moves one node, so the time is $O(m + n)$, and no new item nodes are created. The
final line shows a strength of linked lists: an entire remaining chain is attached with one
reference change, where an array would copy it. This merge is the heart of merge sort, which you
will meet in the next module, and merge sort is the usual way to sort a linked list.
:::
:::

:::exercise [hard] Where does the cycle start?
Write `cycle_start(head)` that returns the node where a cycle begins (the first node reached
twice when walking from the head), or `None` if there is no cycle, in $O(n)$ time and $O(1)$
extra space.

```python starter
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def cycle_start(head):
    pass
```

```python tests
def chain(n):
    nodes = [Node(i) for i in range(n)]
    for a, b in zip(nodes, nodes[1:]):
        a.next = b
    return nodes
ns = chain(10)
assert cycle_start(ns[0]) is None, "no cycle"
ns[-1].next = ns[4]
assert cycle_start(ns[0]) is ns[4], "cycle starts at node 4"
ns = chain(6); ns[-1].next = ns[0]
assert cycle_start(ns[0]) is ns[0], "the whole list is a cycle"
one = Node(1); one.next = one
assert cycle_start(one) is one
assert cycle_start(None) is None
for k in range(1, 30):
    ns = chain(30); ns[-1].next = ns[k]
    assert cycle_start(ns[0]) is ns[k], f"cycle starting at {k}"
```

:::hint
Run Floyd's algorithm until `slow` and `fast` meet. Then put one reference back at the head
and move both one step at a time; they meet at the start of the cycle. To see why, let $\mu$ be
the distance from the head to the cycle start and $L$ the cycle length: at the meeting point
`fast` has walked twice as far as `slow`, so the extra distance is a multiple of $L$.
:::

:::solution
```python
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def cycle_start(head):
    slow = fast = head
    while fast is not None and fast.next is not None:
        slow, fast = slow.next, fast.next.next
        if slow is fast:
            break
    else:
        return None                  # fast fell off the end: no cycle
    p = head
    while p is not slow:             # phase 2: both move one step at a time
        p, slow = p.next, slow.next
    return p
```
**Why it works.** Suppose they meet after `slow` has walked $k$ steps; `fast` has walked $2k$.
Both are at the same node, so the extra $k$ steps that `fast` took went round the cycle a whole
number of times: $k$ is a multiple of $L$. The meeting point is $k - \mu$ steps into the cycle.
Walking $\mu$ more steps from there brings `slow` to $k$ steps into the cycle, which, since $k$
is a multiple of $L$, is exactly the start. Meanwhile `p`, walking $\mu$ steps from the head,
also arrives at the start. So they meet there. The `while ... else` runs the `else` only when
the loop ends without `break`, that is, when there is no cycle.
:::
:::

:::exercise [hard] Reverse in groups
Write `reverse_groups(head, k)` that reverses every consecutive group of `k` nodes and leaves a
final group shorter than `k` as it is. For `1 -> 2 -> 3 -> 4 -> 5` and `k = 2` the result is
`2 -> 1 -> 4 -> 3 -> 5`. Use $O(1)$ extra space (no Python lists of nodes).

```python starter
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def reverse_groups(head, k):
    pass
```

```python tests
def from_list(items):
    head = None
    for x in reversed(items):
        head = Node(x, head)
    return head
def to_list(h):
    out = []
    while h:
        out.append(h.value); h = h.next
    return out
assert to_list(reverse_groups(from_list([1, 2, 3, 4, 5]), 2)) == [2, 1, 4, 3, 5]
assert to_list(reverse_groups(from_list([1, 2, 3, 4, 5]), 3)) == [3, 2, 1, 4, 5]
assert to_list(reverse_groups(from_list([1, 2, 3, 4, 5, 6]), 3)) == [3, 2, 1, 6, 5, 4]
assert to_list(reverse_groups(from_list([1, 2, 3]), 1)) == [1, 2, 3]
assert to_list(reverse_groups(from_list([1, 2]), 5)) == [1, 2], "a short last group stays"
assert reverse_groups(None, 3) is None
items = list(range(23))
expected = []
for s in range(0, 23, 4):
    g = items[s:s + 4]
    expected += g[::-1] if len(g) == 4 else g
assert to_list(reverse_groups(from_list(items), 4)) == expected
```

:::hint
Use a dummy node and a reference `group_prev` to the node just before the current group. First
walk `k` steps from `group_prev` to check the group is complete (stop if not). Then reverse the
`k` nodes with the three-reference loop, and reconnect: `group_prev.next` must point to the
group's new first node, and the group's old first node (now its last) must point to whatever
followed the group. That old first node becomes the next `group_prev`.
:::

:::solution
```python
class Node:
    def __init__(self, value, next=None):
        self.value, self.next = value, next

def reverse_groups(head, k):
    dummy = Node(None, head)
    group_prev = dummy
    while True:
        # 1. find the k-th node after group_prev; stop if the group is short
        kth = group_prev
        for _ in range(k):
            kth = kth.next
            if kth is None:
                return dummy.next
        after = kth.next                 # first node after this group
        # 2. reverse the group, pointing its first node at `after`
        first = group_prev.next
        prev, node = after, first
        while node is not after:
            nxt = node.next
            node.next = prev
            prev, node = node, nxt
        # 3. reconnect: prev is now the group's first node (old kth)
        group_prev.next = prev
        group_prev = first               # the old first node is now the group's last
```
Starting the inner reversal with `prev = after` (instead of `None`) is the neat trick: the
group's old first node ends up pointing at the rest of the list, so only one more link
(`group_prev.next`) needs fixing. Each node is visited a constant number of times (once in the
check, once in the reversal), so the whole thing is $O(n)$ time and $O(1)$ space.
:::
:::

:::summary
- A **linked list** is a chain of **nodes**, each holding a value and a reference to the next node; the list keeps the **head** (and perhaps a **tail**).
- There is no random access: reaching index $i$ costs $O(i)$. But inserting or deleting next to a node you hold is $O(1)$, because only references change.
- In a singly linked list, deletion needs the **predecessor**. A **doubly linked list** stores `prev` too, so any node can be unlinked in $O(1)$.
- A **sentinel** (dummy) node removes the special cases at the ends and for the empty list; a temporary dummy node helps in singly linked algorithms too.
- Classic pointer algorithms: in-place **reversal** (save `next` before relinking), **slow and fast pointers** for the middle, and **Floyd's** cycle detection in $O(1)$ space.
- Dynamic arrays usually win in practice thanks to **cache locality** and lower overhead. Linked lists win for $O(1)$ splicing and removal at known positions, as in an **LRU cache** (dict + doubly linked list).
:::
