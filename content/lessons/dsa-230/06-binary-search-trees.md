---
title: "Binary search trees"
minutes: 80
objectives:
  - "State the binary search tree property and explain why an in-order traversal visits keys in sorted order"
  - "Implement search, insertion, minimum, floor, ceiling and range queries on a binary search tree"
  - "Delete keys correctly in all three cases, including Hibbard deletion with the successor"
  - "Explain why every operation costs time proportional to the height, and how insertion order decides the height"
---

A hash table (lesson 4) finds a key in expected constant time, but it has forgotten the order of
its keys. Ask it "which is the first train leaving after 14:37?", "how many orders were placed
between 9:00 and 10:00?" or "what is the smallest key?" and it must scan everything. A sorted
array answers those questions quickly with binary search (dsa-130), but inserting into it shifts
up to $n$ items. You want both: fast insertion **and** fast ordered queries. The **binary search
tree** gives you that by storing the binary search itself as a structure: each node is a
"middle" element, with smaller keys on its left and larger keys on its right. It is the basis of
the ordered maps in Java (`TreeMap`), C++ (`std::map`) and many databases, and the starting point
for the balanced trees of lesson 7.

## Binary trees and the search-tree property

You met binary trees in lesson 5. Recall: a **binary tree** is either **empty**, or a **node**
holding a key, a **left subtree** and a **right subtree**, each of which is again a binary tree.
This recursive definition is why recursive code on trees is so natural. The node at the top is
the **root**, a node whose subtrees are both empty is a **leaf**, the **depth** of a node is the
number of edges from the root down to it, and the **height** of a tree is the greatest depth of any
node (by convention, a single node has height 0 and the empty tree height $-1$).

A **binary search tree** (**BST**) is a binary tree whose keys can be compared, satisfying the
**BST property**: for **every** node $x$,

* every key in $x$'s left subtree is **less than** $x$'s key, and
* every key in $x$'s right subtree is **greater than** $x$'s key.

(We assume distinct keys, as in a map; inserting an existing key replaces its value.) Here is a BST
built by inserting 50, 30, 70, 20, 40, 60, 80, 35 in that order:

```text
            50
          /    \
        30      70
       /  \    /  \
     20   40  60   80
         /
       35
```

Note the word *every*. It is not enough that each node is larger than its left **child**: 35 is in
the left subtree of 50, so it must be less than 50, and it is in the right subtree of 30, so it
must be greater than 30.

The property has a beautiful consequence. An **in-order traversal** visits the left subtree, then
the node, then the right subtree, recursively. Everything on the left is smaller and everything on
the right is larger, so **an in-order traversal visits the keys in sorted order**: 20, 30, 35, 40,
50, 60, 70, 80. A BST is a sorted list that has been folded into a tree.

## Search and insertion

To **search** for key $k$, start at the root and compare. Equal: found. Smaller: the key can only
be in the left subtree, so go left. Larger: go right. If you fall off the tree (reach an empty
subtree), the key is not there. Each comparison discards a whole subtree, exactly as binary search
discards half of an array.

To **insert** key $k$, search for it. If you find it, replace its value. Otherwise the search ends
at an empty spot, and that is precisely where $k$ belongs: hang a new leaf there. The new leaf does
not disturb any other node, so the BST property still holds.

The class below stores key-value pairs, so it is an ordered **map**. The loops are iterative,
because Python limits recursion depth to about 1,000 and a badly shaped tree can be that deep.

```python run
class Node:
    def __init__(self, key, value):
        self.key, self.value = key, value
        self.left = self.right = None

class BST:
    def __init__(self):
        self.root = None
        self.n = 0

    def __len__(self):
        return self.n

    def get(self, key, default=None):
        x = self.root
        while x is not None:
            if key < x.key:
                x = x.left
            elif key > x.key:
                x = x.right
            else:
                return x.value
        return default

    def put(self, key, value):
        if self.root is None:
            self.root = Node(key, value); self.n = 1
            return
        x = self.root
        while True:
            if key < x.key:
                if x.left is None:
                    x.left = Node(key, value); self.n += 1; return
                x = x.left
            elif key > x.key:
                if x.right is None:
                    x.right = Node(key, value); self.n += 1; return
                x = x.right
            else:
                x.value = value          # existing key: replace the value
                return

    def inorder(self):
        """Keys in sorted order, using an explicit stack instead of recursion."""
        out, stack, x = [], [], self.root
        while stack or x is not None:
            while x is not None:         # go as far left as possible
                stack.append(x)
                x = x.left
            x = stack.pop()              # visit the node
            out.append(x.key)
            x = x.right                  # then its right subtree
        return out

t = BST()
for k in [50, 30, 70, 20, 40, 60, 80, 35]:
    t.put(k, f"value {k}")
print("size:", len(t))
print("in order:", t.inorder())
print("get(35):", t.get(35), "  get(36):", t.get(36))
t.put(35, "new value")
print("after replacing:", t.get(35), " size still", len(t))
```

Both operations follow a single path from the root, so their cost is proportional to the length
of that path: at most $h + 1$ comparisons, where $h$ is the height of the tree. Remember that
phrase: **every BST operation costs $O(h)$**. Whether $h$ is small is the subject of the last two
sections.

## Ordered queries

Because the tree is ordered, it answers questions a hash table cannot, each in $O(h)$:

* **Minimum**: keep going left until there is no left child. **Maximum**: keep going right.
* **Floor** of $k$: the largest key $\le k$. **Ceiling** of $k$: the smallest key $\ge k$.
* **Successor** of a key: the next larger key (the ceiling of $k$ excluding $k$ itself).
* **Range query**: all keys between `lo` and `hi`, in $O(h + r)$ time when there are $r$ of them.

Floor works by the same comparisons as search. If $k$ is less than the node's key, the floor must be
in the left subtree. If $k$ is greater, this node **might** be the floor, but a larger candidate may
still be in the right subtree: remember the node as the best so far, then go right.

A range query is an in-order traversal that **prunes**: it only enters the left subtree if keys
there could be $\ge$ `lo`, and only the right subtree if keys there could be $\le$ `hi`.

The three classic **depth-first** traversals differ only in when they visit the node:

| Traversal | Order | Typical use |
|---|---|---|
| **In-order** | left, node, right | keys in sorted order |
| **Pre-order** | node, left, right | copying or saving a tree (the root comes first) |
| **Post-order** | left, right, node | deleting or measuring a tree (children before parent) |

A **level-order** (breadth-first) traversal visits the tree level by level with a queue (lesson 3).

:::example The next train
**Problem.** A timetable holds departure times as minutes after midnight: 06:15, 07:40, 09:05,
12:30, 14:50, 17:20, 21:00. A passenger arrives at 14:37. Find the next departure and the last
one they have just missed, and list every departure between 09:00 and 18:00.

**Plan.** Store the times in a BST. The next train is the **ceiling** of 14:37; the one just missed
is the **floor**. The list is a pruned range query.

**Solve.**

```python run
class Node:
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None

def insert(root, key):
    if root is None:
        return Node(key)
    x = root
    while True:
        side = "left" if key < x.key else "right"
        child = getattr(x, side)
        if child is None:
            setattr(x, side, Node(key)); return root
        x = child

def floor(x, k):
    best = None
    while x is not None:
        if k == x.key:
            return x.key
        if k < x.key:
            x = x.left
        else:
            best = x.key        # x.key < k: a candidate; look for a larger one
            x = x.right
    return best

def ceiling(x, k):
    best = None
    while x is not None:
        if k == x.key:
            return x.key
        if k > x.key:
            x = x.right
        else:
            best = x.key        # x.key > k: a candidate; look for a smaller one
            x = x.left
    return best

def range_keys(x, lo, hi, out):
    if x is None:
        return out
    if lo < x.key:
        range_keys(x.left, lo, hi, out)     # smaller keys might be in range
    if lo <= x.key <= hi:
        out.append(x.key)
    if x.key < hi:
        range_keys(x.right, lo, hi, out)    # larger keys might be in range
    return out

def hhmm(m): return f"{m // 60:02d}:{m % 60:02d}"
def mins(s): h, m = s.split(":"); return int(h) * 60 + int(m)

root = None
for s in ["12:30", "07:40", "17:20", "06:15", "09:05", "14:50", "21:00"]:
    root = insert(root, mins(s))

now = mins("14:37")
print("just missed:", hhmm(floor(root, now)))
print("next train :", hhmm(ceiling(root, now)))
print("09:00-18:00:", [hhmm(m) for m in range_keys(root, mins("09:00"), mins("18:00"), [])])
```

1. Inserting in the order shown makes 12:30 the root, with 07:40 and 17:20 as its children.
2. Ceiling of 14:37: at 12:30 we are larger, go right to 17:20; 14:37 is smaller, so 17:20 is a
   candidate; go left to 14:50, a better candidate; go left, which is empty. Answer 14:50.
3. Floor of 14:37: 12:30 is smaller, so it is a candidate; go right to 17:20 (too big), left to
   14:50 (too big), left: empty. Answer 12:30.
4. The range query never enters the subtree under 06:15: at 07:40 it sees that everything further left is before 09:00. It does visit 21:00, but only to reject it, and goes no further.

**Check.** In the sorted timetable, 14:37 falls between 12:30 and 14:50, and the departures from
09:00 to 18:00 are 09:05, 12:30, 14:50 and 17:20, as printed.
:::

## Deletion

Deleting is the one tricky operation, because removing a node can leave its children with no
parent. Find the node $z$ to delete, then:

1. **$z$ is a leaf.** Just remove it: set its parent's link to `None`.
2. **$z$ has one child.** Replace $z$ by that child: the parent now points to the child. Every key
   in the child's subtree was on the same side of every ancestor as $z$, so order is preserved.
3. **$z$ has two children.** Find $z$'s **successor** $s$, the minimum of $z$'s **right** subtree.
   Copy $s$'s key and value into $z$, then delete $s$ from the right subtree. Since $s$ is the
   smallest key larger than $z$'s, putting it in $z$'s place keeps everything on the left smaller
   and everything on the right larger. And $s$ has **no left child** (otherwise it would not be the
   minimum), so deleting it is case 1 or 2.

Case 3 is called **Hibbard deletion** (1962). The **predecessor** (maximum of the left subtree)
works just as well.

The recursive form is shortest: `delete(x, key)` returns the root of the subtree after deletion,
and each caller reattaches whatever it gets back.

```python run
class Node:
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None

def insert(x, key):
    if x is None: return Node(key)
    if key < x.key: x.left = insert(x.left, key)
    elif key > x.key: x.right = insert(x.right, key)
    return x

def delete(x, key):
    if x is None:
        return None                          # key not present: nothing changes
    if key < x.key:
        x.left = delete(x.left, key)
    elif key > x.key:
        x.right = delete(x.right, key)
    else:
        if x.left is None:  return x.right   # cases 1 and 2
        if x.right is None: return x.left
        s = x.right                          # case 3: find the successor
        while s.left is not None:
            s = s.left
        x.key = s.key                        # copy it up...
        x.right = delete(x.right, s.key)     # ...and delete it below
    return x

def show(x, indent=""):
    """Print the tree sideways: right subtree above, left below."""
    if x is None: return
    show(x.right, indent + "      ")
    print(indent + str(x.key))
    show(x.left, indent + "      ")

root = None
for k in [50, 30, 70, 20, 40, 60, 80, 35]:
    root = insert(root, k)
show(root)
print("---- delete 30 (two children) ----")
root = delete(root, 30)
show(root)
print("---- delete 50 (the root) ----")
root = delete(root, 50)
show(root)
```

:::example Tracing a deletion
**Problem.** In the tree from the start of the lesson, delete 30, then 50. Check that the result is
still a BST.

**Plan.** 30 and 50 both have two children, so use case 3 each time.

**Solve.**

1. Find 30: smaller than 50, go left. It has children 20 and 40.
2. Its successor is the minimum of its right subtree: from 40 go left to 35, which has no left
   child. So $s = 35$.
3. Copy 35 into the node that held 30, then delete 35 from that node's right subtree. 35 is a
   leaf (case 1), so 40's left link becomes `None`. The tree is now 50 with left subtree
   35(20, 40) and right subtree 70(60, 80).
4. Delete 50: its successor is the minimum of the right subtree, 60 (go right to 70, left to 60,
   no further). Copy 60 into the root and delete 60 below: it is a leaf. Result: root 60, left
   35(20, 40), right 70(–, 80).

**Check.** The sideways printout shows the same shapes (read it with your head tilted left). An
in-order traversal gives 20, 35, 40, 60, 70, 80: sorted, and exactly the original keys minus 30 and
50. Every step only walked down one path, so deletion is $O(h)$ too.
:::

Hibbard deletion has a known flaw: always taking the successor slowly skews a tree to the left
after many random insertions and deletions, so the height drifts upwards. Alternating between
successor and predecessor reduces this; balanced trees (lesson 7) remove the problem entirely.

## Shape decides everything

Every operation costs $O(h)$. How big is $h$? A tree with $n$ nodes has height at least
$\lfloor \log_2 n \rfloor$, because level $d$ holds at most $2^d$ nodes; that is the **best case**,
a nearly complete tree. The **worst case** is height $n - 1$: insert keys in sorted order and each
new key becomes the right child of the previous one. The "tree" is a linked list, and search is
linear.

```text
 insert 1,2,3,4,5          insert 3,1,4,2,5... in a good order
 1
  \                                 3
   2                              /   \
    \                            1     4
     3                            \     \
      \                            2     5
       4
        \
         5            height 4 vs height 2
```

What about keys in **random** order? A classic theorem says that a BST built from $n$ distinct keys
in random order has average node depth about $2 \ln n \approx 1.39 \log_2 n$, only 39% worse than
perfect. (The proof is the same as for the average cost of quicksort: the root plays the role of
the first pivot.) More precisely the average depth is $2 \ln n$ minus a constant of about 2.8, so
for moderate $n$ it comes out a little lower. The **height** is larger, growing like $4.3 \ln n$ for
very large $n$ (less at practical sizes), but still logarithmic. Let us measure.

```python run
import random
from collections import deque

class Node:
    __slots__ = ("key", "left", "right")
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None

def build(keys):
    root = None
    for k in keys:                      # iterative insert: safe for deep trees
        if root is None:
            root = Node(k); continue
        x = root
        while True:
            if k < x.key:
                if x.left is None: x.left = Node(k); break
                x = x.left
            else:
                if x.right is None: x.right = Node(k); break
                x = x.right
    return root

def height_and_avg_depth(root):
    """Breadth-first, so no recursion limit problems."""
    total, height, count = 0, -1, 0
    q = deque([(root, 0)])
    while q:
        x, d = q.popleft()
        if x is None: continue
        total += d; count += 1; height = max(height, d)
        q.append((x.left, d + 1)); q.append((x.right, d + 1))
    return height, total / count

import math
random.seed(1)
for n in [1_000, 10_000, 100_000]:
    keys = list(range(n))
    random.shuffle(keys)
    h, avg = height_and_avg_depth(build(keys))
    print(f"n={n:>7} random: height {h:>3}, avg depth {avg:5.1f}"
          f"  (log2 n = {math.log2(n):4.1f}, 1.39 log2 n = {1.39 * math.log2(n):4.1f})")

h, avg = height_and_avg_depth(build(range(2_000)))
print(f"n=   2000 sorted: height {h}, avg depth {avg:.1f}")
```

Random order gives an average depth close to $\log_2 n$ and a height a little over twice
$\log_2 n$; sorted order gives $n - 1$. Real data is often
**not** random: timestamps, auto-increment IDs and alphabetical imports all arrive sorted, the very
worst case. That is why production libraries never use a plain BST, and why the next lesson exists.

## Choosing an ordered structure

| Operation | Sorted array | Hash table | Plain BST | Balanced BST (lesson 7) |
|---|---|---|---|---|
| Search | $O(\log n)$ | $O(1)$ expected | $O(h)$ | $O(\log n)$ |
| Insert / delete | $O(n)$ | $O(1)$ expected | $O(h)$ | $O(\log n)$ |
| Min, max, floor, ceiling | $O(\log n)$ | $O(n)$ | $O(h)$ | $O(\log n)$ |
| Sorted iteration | $O(n)$ | $O(n \log n)$ (sort first) | $O(n)$ | $O(n)$ |
| Range query with $r$ results | $O(\log n + r)$ | $O(n)$ | $O(h + r)$ | $O(\log n + r)$ |

Python has no built-in BST. If you need ordered queries, use the `bisect` module on a sorted list
when the data changes rarely, or the third-party `sortedcontainers` package (its `SortedList` and
`SortedDict`), which in practice beats tree implementations in Python. When you only need lookups
by exact key, a `dict` is faster than any tree.

:::warning Common mistakes
1. **Checking only parent and child.** "Left child smaller, right child larger" at every node is
   not the BST property. The tree 10 with left child 5, whose right child is 12, passes the local
   test but 12 sits in 10's left subtree. Validate with lower and upper bounds passed down the tree.
2. **Forgetting to reattach after recursive insert or delete.** `insert(x.left, key)` without
   `x.left = ...` loses the new node when `x.left` was `None`.
3. **Using the wrong successor.** In deletion, the successor is the minimum of the **right
   subtree**, not the right child itself.
4. **Assuming $O(\log n)$.** A plain BST is $O(h)$, and $h$ can be $n - 1$ for sorted input.
5. **Recursing on deep trees in Python.** A degenerate tree of a few thousand nodes overflows
   Python's recursion limit (`RecursionError`). Use loops or an explicit stack for code that may
   meet unbalanced trees.
6. **Mixing up height conventions.** Some books count nodes (a leaf has height 1), others edges (a
   leaf has height 0). State which one you use.
:::

:::quiz Quick check
- q: "Keys 8, 3, 10, 1, 6, 14, 4 are inserted into an empty BST in that order. What is the pre-order traversal?"
  options: ["1, 3, 4, 6, 8, 10, 14", "8, 3, 1, 6, 4, 10, 14", "8, 3, 10, 1, 6, 14, 4", "1, 4, 6, 3, 14, 10, 8"]
  answer: B
  solution: |
    1. Build the tree: 8 is the root; 3 goes left; 10 right; 1 left of 3; 6 right of 3; 14 right of 10; 4 left of 6.
    2. Pre-order visits node, then left subtree, then right subtree: 8, then the subtree of 3 (3, 1, 6, 4), then the subtree of 10 (10, 14).
    3. So **B**. A is the in-order (sorted) traversal, C is the insertion order (which is the level order here), and D is the post-order.
- q: "Which statements about a BST with $n$ distinct keys and height $h$ are true? Select all that apply."
  type: multi
  options: ["Search costs $O(h)$", "$h$ is always at most $\\log_2 n$", "An in-order traversal lists the keys in sorted order", "Inserting keys in increasing order produces height $n - 1$"]
  answer: [A, C, D]
  solution: |
    1. A: search follows one root-to-leaf path, at most $h + 1$ nodes. True.
    2. B: false. $\lfloor \log_2 n \rfloor$ is the **minimum** possible height; the height can be as large as $n - 1$.
    3. C: true, by the BST property: everything left of a node is smaller, everything right is larger.
    4. D: true. Each new key is larger than all before it, so it becomes the right child of the previous one, giving a path.
- q: "In the tree built from 50, 30, 70, 20, 40, 60, 80, 35, which key replaces 50 when 50 is deleted by Hibbard deletion?"
  options: ["30", "40", "60", "70"]
  answer: C
  solution: |
    1. 50 has two children, so it is replaced by its successor, the minimum of its right subtree.
    2. From 70 go left to 60; 60 has no left child, so the successor is **60** (C).
    3. 70 is the right child, not the minimum of the right subtree (D). 40 is the predecessor (the maximum of the left subtree), which also works but is not what Hibbard's successor rule picks (B). 30 is the left child (A).
- q: "What is the floor of 45 in the tree built from 50, 30, 70, 20, 40, 60, 80, 35?"
  options: ["40", "50", "35", "There is none"]
  answer: A
  solution: |
    1. At 50: 45 < 50, so the floor is in the left subtree; go left.
    2. At 30: 45 > 30, so 30 is a candidate; go right.
    3. At 40: 45 > 40, so 40 is a better candidate; go right: empty.
    4. The floor is **40** (A). 50 is the ceiling (B); 35 is smaller than 40 (C).
:::

## Exercises

All exercises use this node class, which is already in the starter code:

```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right
```

:::exercise [easy] Height of a tree
Write `height(x)` returning the height of the tree rooted at `x`: $-1$ for the empty tree (`None`),
0 for a single node.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def height(x):
    pass
```

```python tests
assert height(None) == -1
assert height(Node(1)) == 0
assert height(Node(2, Node(1), Node(3))) == 1
t = Node(5, Node(3, Node(2, Node(1))), Node(8))
assert height(t) == 3, "the path 5-3-2-1 has 3 edges"
assert height(Node(1, None, Node(2, None, Node(3)))) == 2
```

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def height(x):
    if x is None:
        return -1
    return 1 + max(height(x.left), height(x.right))
```
The height of a node is one more than the taller of its subtrees. Choosing $-1$ for the empty tree
makes a leaf come out as $1 + \max(-1, -1) = 0$ with no special case. This is a **post-order**
computation: both children are measured before the parent.
:::
:::

:::exercise [easy] In-order traversal
Write `inorder(x)` returning the list of keys of the tree rooted at `x` in in-order (left, node,
right). Recursion is fine.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def inorder(x):
    pass
```

```python tests
assert inorder(None) == []
assert inorder(Node(7)) == [7]
t = Node(50, Node(30, Node(20), Node(40, Node(35))), Node(70, Node(60), Node(80)))
assert inorder(t) == [20, 30, 35, 40, 50, 60, 70, 80]
assert inorder(Node("m", Node("c"), Node("x"))) == ["c", "m", "x"]
```

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def inorder(x):
    if x is None:
        return []
    return inorder(x.left) + [x.key] + inorder(x.right)
```
The structure of the code mirrors the definition: everything left, then the node, then everything
right. On a BST this lists the keys in sorted order. (Concatenating lists costs more than appending
to one shared list; for large trees pass an `out` list down instead, or use the stack-based loop
from the lesson.)
:::
:::

:::exercise [medium] Is it a BST?
Write `is_bst(x)` that returns `True` if the tree rooted at `x` satisfies the BST property with
**distinct** keys (equal keys anywhere make it `False`). The empty tree is a BST.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def is_bst(x):
    pass
```

```python tests
assert is_bst(None) is True
assert is_bst(Node(1)) is True
assert is_bst(Node(2, Node(1), Node(3))) is True
assert is_bst(Node(10, Node(5, None, Node(12)))) is False, "12 is in the left subtree of 10"
assert is_bst(Node(10, None, Node(15, Node(8)))) is False, "8 is in the right subtree of 10"
assert is_bst(Node(2, Node(2))) is False, "duplicates are not allowed"
t = Node(50, Node(30, Node(20), Node(40, Node(35))), Node(70, Node(60), Node(80)))
assert is_bst(t) is True
```

:::hint
Pass down the open interval `(lo, hi)` that keys in the current subtree must lie in, starting
with `(None, None)` for "no limit". Going left, the current key becomes the new upper limit; going
right, the new lower limit.
:::

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def is_bst(x, lo=None, hi=None):
    if x is None:
        return True
    if lo is not None and x.key <= lo:
        return False
    if hi is not None and x.key >= hi:
        return False
    return is_bst(x.left, lo, x.key) and is_bst(x.right, x.key, hi)
```
Every key must be greater than **all** its ancestors it lies to the right of, and smaller than all
those it lies to the left of. Only the nearest such ancestor on each side matters, so two bounds
suffice. The local "compare with your children" test misses the case in the second and third
tests. An equivalent method checks that the in-order traversal is strictly increasing.
:::
:::

:::exercise [medium] Delete a key
Write `delete(x, key)` that deletes `key` from the BST rooted at `x` and returns the new root.
If the key is not present, the tree is unchanged. For a node with two children, use its
successor.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def delete(x, key):
    pass
```

```python tests
def insert(x, k):
    if x is None: return Node(k)
    if k < x.key: x.left = insert(x.left, k)
    elif k > x.key: x.right = insert(x.right, k)
    return x
def keys(x): return [] if x is None else keys(x.left) + [x.key] + keys(x.right)
def ok(x, lo=None, hi=None):
    return x is None or ((lo is None or x.key > lo) and (hi is None or x.key < hi)
                         and ok(x.left, lo, x.key) and ok(x.right, x.key, hi))
root = None
for k in [50, 30, 70, 20, 40, 60, 80, 35]:
    root = insert(root, k)
root = delete(root, 30)
assert keys(root) == [20, 35, 40, 50, 60, 70, 80] and ok(root)
assert root.left.key == 35, "30 should be replaced by its successor 35"
root = delete(root, 50); assert root.key == 60 and ok(root)
root = delete(root, 99); assert keys(root) == [20, 35, 40, 60, 70, 80]
assert delete(Node(1), 1) is None
import random
for _ in range(30):
    ks = random.sample(range(100), 30); root = None
    for k in ks: root = insert(root, k)
    alive = set(ks)
    for k in random.sample(ks, 20):
        root = delete(root, k); alive.discard(k)
        assert keys(root) == sorted(alive) and ok(root)
```

:::hint
Recurse left or right until you find the key, reattaching the returned subtree
(`x.left = delete(x.left, key)`). At the node: if one side is empty, return the other side.
Otherwise find the minimum of `x.right`, copy its key into `x`, and delete that key from `x.right`.
:::

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def delete(x, key):
    if x is None:
        return None
    if key < x.key:
        x.left = delete(x.left, key)
    elif key > x.key:
        x.right = delete(x.right, key)
    else:
        if x.left is None:
            return x.right
        if x.right is None:
            return x.left
        s = x.right
        while s.left is not None:
            s = s.left
        x.key = s.key
        x.right = delete(x.right, s.key)
    return x
```
Returning the new subtree root from every call means no special code is needed for deleting the
root or for updating a parent's link: each caller simply stores what it gets back. Returning the
other child handles both the leaf case (the other child is `None`) and the one-child case. The
successor has no left child, so the second `delete` ends in one of those easy cases. In a real map
you would copy the value along with the key.
:::
:::

:::exercise [hard] Rank and select
An **order-statistic tree** stores in every node the **size** of its subtree. Write
`insert(x, key)` (returns the new root and keeps sizes correct; inserting an existing key changes
nothing), `rank(x, key)` (the number of keys **less than** `key`, whether or not `key` is
present) and `select(x, i)` (the key of rank `i`, that is the `i`th smallest counting from 0;
raise `IndexError` if `i` is out of range). Each must run in $O(h)$.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right
        self.size = 1

def size(x):
    return 0 if x is None else x.size

def insert(x, key):
    pass

def rank(x, key):
    pass

def select(x, i):
    pass
```

```python tests
import random, bisect
root = None
for k in [50, 30, 70, 20, 40, 60, 80, 35]:
    root = insert(root, k)
assert size(root) == 8
root = insert(root, 40); assert size(root) == 8, "duplicates change nothing"
assert [select(root, i) for i in range(8)] == [20, 30, 35, 40, 50, 60, 70, 80]
assert rank(root, 20) == 0 and rank(root, 50) == 4 and rank(root, 45) == 4 and rank(root, 99) == 8
for bad in (-1, 8):
    try:
        select(root, bad); assert False, "out-of-range select should raise IndexError"
    except IndexError:
        pass
for _ in range(20):
    ks = random.sample(range(1000), 60); root = None
    for k in ks: root = insert(root, k)
    s = sorted(ks)
    for q in random.sample(range(-5, 1005), 40):
        assert rank(root, q) == bisect.bisect_left(s, q)
    assert [select(root, i) for i in range(len(s))] == s
```

:::hint
When inserting, add 1 to the size of every node on the path, but only if the key is new (check
first, or recompute `x.size = 1 + size(x.left) + size(x.right)` on the way back up). For `rank`:
if `key < x.key` the answer is in the left subtree; if greater, it is `size(x.left) + 1` plus the
rank in the right subtree. For `select`: compare `i` with `t = size(x.left)`.
:::

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right
        self.size = 1

def size(x):
    return 0 if x is None else x.size

def insert(x, key):
    if x is None:
        return Node(key)
    if key < x.key:
        x.left = insert(x.left, key)
    elif key > x.key:
        x.right = insert(x.right, key)
    x.size = 1 + size(x.left) + size(x.right)
    return x

def rank(x, key):
    r = 0
    while x is not None:
        if key < x.key:
            x = x.left
        elif key > x.key:
            r += size(x.left) + 1       # x and its whole left subtree are smaller
            x = x.right
        else:
            return r + size(x.left)
    return r

def select(x, i):
    if not 0 <= i < size(x):
        raise IndexError("rank out of range")
    while True:
        t = size(x.left)
        if i < t:
            x = x.left
        elif i > t:
            i -= t + 1                  # skip the left subtree and x itself
            x = x.right
        else:
            return x.key
```
The size field turns "how many keys are smaller?" into simple arithmetic along one path. Whenever
the search goes right, the node and its entire left subtree are smaller than the key, so their
count is added. `select` runs the same logic backwards. Recomputing `size` on the way back up from
the recursive insert keeps every size correct, even for duplicates. This is how databases answer
"what is the median?" or "which page of results starts at row 5,000?" in logarithmic time on a
balanced tree.
:::
:::

:::exercise [hard] Rebuild from pre-order
A BST with distinct keys is completely determined by its pre-order traversal. Write
`from_preorder(keys)` that rebuilds the tree in $O(n)$ time and returns its root (`None` for an
empty list).

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def from_preorder(keys):
    pass
```

```python tests
def pre(x): return [] if x is None else [x.key] + pre(x.left) + pre(x.right)
def ino(x): return [] if x is None else ino(x.left) + [x.key] + ino(x.right)
assert from_preorder([]) is None
r = from_preorder([8, 3, 1, 6, 4, 10, 14])
assert r.key == 8 and r.left.key == 3 and r.right.key == 10 and r.left.right.left.key == 4
assert pre(r) == [8, 3, 1, 6, 4, 10, 14] and ino(r) == [1, 3, 4, 6, 8, 10, 14]
import random
def ins(x, k):
    if x is None: return Node(k)
    if k < x.key: x.left = ins(x.left, k)
    else: x.right = ins(x.right, k)
    return x
for _ in range(50):
    t = None
    for k in random.sample(range(500), random.randint(1, 60)): t = ins(t, k)
    p = pre(t); r = from_preorder(p)
    assert pre(r) == p and ino(r) == sorted(p)
```

:::hint
The first key is the root. Read the keys left to right with a shared index, and write a helper
`build(hi)` that builds a subtree from the upcoming keys as long as they are less than `hi`. The
root's left subtree is `build(root.key)`; its right subtree is `build(hi)`. Each key is consumed
exactly once.
:::

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def from_preorder(keys):
    i = 0
    def build(hi):
        nonlocal i
        if i == len(keys) or (hi is not None and keys[i] > hi):
            return None
        x = Node(keys[i])
        i += 1
        x.left = build(x.key)     # keys smaller than x.key come next
        x.right = build(hi)       # then keys between x.key and hi
        return x
    return build(None)
```
In pre-order, a node is followed by its whole left subtree (all smaller keys) and then its whole
right subtree. So after creating a node, the next keys belong to its left subtree exactly as long
as they are smaller than it, and after that to its right subtree as long as they are below the
upper bound inherited from above. Each call either consumes one key or returns at once, so there
are at most $2n + 1$ calls: $O(n)$, compared with $O(n h)$ for inserting the keys one by one.
(This is also why pre-order is the natural format for saving a BST to a file.)
:::
:::

:::summary
- A **binary search tree** keeps, at every node, smaller keys in the left subtree and larger keys in the right subtree. An **in-order** traversal lists the keys in sorted order.
- **Search** and **insert** follow one path from the root; a new key becomes a leaf where the search falls off the tree.
- Ordered queries (min, max, **floor**, **ceiling**, successor, **range**) are easy in a BST and impossible to do quickly in a hash table.
- **Deletion** has three cases: leaf, one child (splice it out), two children (**Hibbard**: replace by the **successor**, the minimum of the right subtree).
- Every operation costs **$O(h)$**. The height ranges from $\lfloor \log_2 n \rfloor$ to $n - 1$; random insertion order gives average depth about $1.39 \log_2 n$, sorted order gives a path.
- Augmenting nodes with **subtree sizes** gives rank and select in $O(h)$.
- Because real data often arrives sorted, practical ordered maps use **balanced** trees (lesson 7).
:::
