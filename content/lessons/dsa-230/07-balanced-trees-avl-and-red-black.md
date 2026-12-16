---
title: "Balanced trees: AVL and red-black"
minutes: 90
objectives:
  - "Explain what a balance condition is and why it guarantees logarithmic height"
  - "Perform left and right rotations and show that they preserve the binary search tree order"
  - "Implement AVL insertion with the four rebalancing cases, and prove the AVL height bound with Fibonacci numbers"
  - "State the red-black properties, implement left-leaning red-black insertion, and compare AVL and red-black trees"
---

A bank logs every transaction with a timestamp and stores the log in a binary search tree so it
can answer "all transactions between 10:00 and 10:05" quickly. Timestamps only ever increase, so
every new key is the largest so far, and lesson 6 showed what that does: the tree becomes a path,
and after a million transactions a search takes a million steps. Shuffling the data first is not
an option when it arrives in real time. What you need is a tree that **repairs its own shape** as
keys arrive, cheaply, so that its height stays $O(\log n)$ whatever the insertion order. Such
trees are called **self-balancing** or **balanced** search trees. This lesson builds the two most
famous ones: the **AVL tree** (Adelson-Velsky and Landis, 1962), the first ever invented, and the
**red-black tree** (Guibas and Sedgewick, 1978), which sits inside Java's `TreeMap`, the usual C++
`std::map` implementations and the Linux kernel.

## Balance conditions and rotations

A perfectly balanced tree, with every level full, is too rigid to maintain: inserting one key can
force almost every node to move. The trick is to ask for **less**: a **balance condition** is a
local rule, checkable at each node, that is

1. **strong enough** to force height $O(\log n)$, and
2. **weak enough** that an insertion or deletion can restore it by changing only $O(\log n)$ nodes.

Both trees in this lesson repair their condition with one basic operation, the **rotation**. A
rotation changes the shape of a small piece of the tree, three links, while keeping the in-order
sequence of keys, and therefore the BST property, exactly the same:

```text
          y          rotate_right(y)          x
         / \         -------------->         / \
        x   C                               A   y
       / \           <--------------           / \
      A   B          rotate_left(x)           B   C
```

Here $A$, $B$ and $C$ are whole subtrees (possibly empty). Before and after, the in-order sequence
is $A, x, B, y, C$: every key in $B$ is between $x$ and $y$, and $B$ stays between them. What
changes is the **depth**: in a right rotation, $A$ moves up one level and $C$ moves down one level.
So a rotation moves weight from a heavy side to a light side, in $O(1)$ time.

```python run
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def rotate_right(y):
    x = y.left
    y.left = x.right       # B moves across
    x.right = y
    return x               # x is the new root of this subtree

def rotate_left(x):
    y = x.right
    x.right = y.left
    y.left = x
    return y

def inorder(t):  return [] if t is None else inorder(t.left) + [t.key] + inorder(t.right)
def height(t):   return -1 if t is None else 1 + max(height(t.left), height(t.right))

# A left-leaning chain 3 -> 2 -> 1
t = Node(3, Node(2, Node(1)))
print("before:", inorder(t), " root", t.key, " height", height(t))
t = rotate_right(t)
print("after: ", inorder(t), " root", t.key, " height", height(t),
      " children", t.left.key, t.right.key)
```

The rotation took a path of height 2 to a balanced tree of height 1, and the in-order sequence did
not change. Notice that a rotation function **returns** the new subtree root: the caller must store
it in the parent's link, exactly as with recursive insertion in lesson 6.

## AVL trees: the height-balance condition

The **balance factor** of a node is the height of its left subtree minus the height of its right
subtree (with the empty tree having height $-1$). An **AVL tree** is a BST in which **every node has
balance factor $-1$, $0$ or $+1$**: the two subtrees of any node differ in height by at most one.

Why does this force logarithmic height? Ask the opposite question: what is the **fewest** nodes
$N(h)$ an AVL tree of height $h$ can have? Such a tree has a root and two subtrees. To be as sparse
as possible, one subtree has height $h-1$ (it must, for the whole tree to have height $h$) and the
other the smallest height allowed, $h-2$; each of them is itself as sparse as possible. So

$$
N(0) = 1, \qquad N(1) = 2, \qquad N(h) = N(h-1) + N(h-2) + 1 .
$$

| $h$ | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 10 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|
| $N(h)$ | 1 | 2 | 4 | 7 | 12 | 20 | 33 | 54 | 232 | 28,656 |

This is the Fibonacci recurrence in disguise: $N(h) = F_{h+3} - 1$, where $F_1 = F_2 = 1$. Fibonacci
numbers grow like $\varphi^k$ with the golden ratio $\varphi \approx 1.618$, so $N(h)$ grows
exponentially in $h$, and turning that around, an AVL tree with $n$ nodes has height

$$
h \;<\; 1.44 \log_2 (n + 2) .
$$

The worst AVL tree is at most 44% taller than a perfect one. With a million keys, that is a height
of at most 27, against 19 for a perfect tree and 999,999 for a degenerate one.

## AVL insertion: four cases

Insert as in a plain BST, then walk back up the path to the root. At each node, recompute its
height from its children and check its balance factor. The first node found with balance factor
$\pm 2$ is fixed by one of four cases, named by the path from that node to the newly inserted key:

| Case | Node is | Its heavy child leans | Fix |
|---|---|---|---|
| **Left-left** | left-heavy ($+2$) | left (or level) | `rotate_right(node)` |
| **Right-right** | right-heavy ($-2$) | right (or level) | `rotate_left(node)` |
| **Left-right** | left-heavy ($+2$) | right ($-1$) | `rotate_left(node.left)`, then `rotate_right(node)` |
| **Right-left** | right-heavy ($-2$) | left ($+1$) | `rotate_right(node.right)`, then `rotate_left(node)` |

The two-step fixes are called **double rotations**. Why is a single rotation not enough for
left-right? Rotating right moves the left child's **right** subtree ($B$ in the diagram) across to
the other side at the **same** depth, so if $B$ is the tall part, the tree is just as unbalanced as
before, mirrored. The first rotation turns the left-right shape into a left-left shape, which the
second rotation then fixes.

Each node stores its own height, so balance factors cost $O(1)$, and the rotations must update the
heights of the two nodes they move, lower node first.

```python run
class Node:
    def __init__(self, key):
        self.key, self.left, self.right, self.height = key, None, None, 0

def h(x):       return -1 if x is None else x.height
def update(x):  x.height = 1 + max(h(x.left), h(x.right))
def bf(x):      return h(x.left) - h(x.right)

def rotate_right(y):
    x = y.left
    y.left, x.right = x.right, y
    update(y); update(x)          # y is now below x: update it first
    return x

def rotate_left(x):
    y = x.right
    x.right, y.left = y.left, x
    update(x); update(y)
    return y

def rebalance(x):
    update(x)
    if bf(x) > 1:                         # left-heavy
        if bf(x.left) < 0:                # left-right: make it left-left
            x.left = rotate_left(x.left)
        return rotate_right(x)
    if bf(x) < -1:                        # right-heavy
        if bf(x.right) > 0:               # right-left: make it right-right
            x.right = rotate_right(x.right)
        return rotate_left(x)
    return x

def insert(x, key):
    if x is None:
        return Node(key)
    if key < x.key:
        x.left = insert(x.left, key)
    elif key > x.key:
        x.right = insert(x.right, key)
    else:
        return x                          # already present
    return rebalance(x)                   # fix this node on the way back up

def is_avl(x):
    """Return True if every node is balanced and stores the right height."""
    if x is None: return True
    return (abs(bf(x)) <= 1 and x.height == 1 + max(h(x.left), h(x.right))
            and is_avl(x.left) and is_avl(x.right))

root = None
for k in range(1, 1001):                  # sorted input: the worst case for a plain BST
    root = insert(root, k)
print("1000 sorted keys -> AVL height", root.height, " valid:", is_avl(root))

import random
random.seed(3)
root = None
keys = random.sample(range(10**6), 100_000)
for k in keys:
    root = insert(root, k)
print("100,000 random keys -> AVL height", root.height, " valid:", is_avl(root))
```

The sorted keys that made lesson 6's tree a path of height 999 give an AVL tree of height 9, the
best possible for 1,000 keys. The recursion is safe here because its depth is the tree's height,
which is now guaranteed to be small.

:::example Tracing AVL insertions
**Problem.** Insert 10, 20, 30, 25, 28 into an empty AVL tree. Show the tree after each insertion
and name every rotation.

**Plan.** After each plain BST insertion, walk up from the new leaf, recompute balance factors, and
apply the case table at the first node with balance factor $\pm 2$.

**Solve.**

1. Insert 10, then 20 (right of 10). Balance factor of 10 is $-1 - 0 = -1$: fine.
2. Insert 30 (right of 20). Now 10 has balance factor $-1 - 1 = -2$, and its right child 20 leans
   right: **right-right**. `rotate_left(10)` gives root 20 with children 10 and 30.
3. Insert 25: right of 20, left of 30. Balance factors: 30 is $+1$, 20 is $0 - 1 = -1$. Fine.
4. Insert 28: right of 20, left of 30, right of 25. Walking up: 25 is $-1$; 30 has left height 1
   and right height $-1$, so $+2$. Its left child 25 leans **right**: **left-right**.
5. `rotate_left(25)` makes 28 the left child of 30 with 25 as its left child (now a left-left
   shape), then `rotate_right(30)` makes 28 the root of that subtree with children 25 and 30.
6. Final tree: 20 at the root, left child 10, right child 28 with children 25 and 30.

```python run
class Node:
    def __init__(self, key):
        self.key, self.left, self.right, self.height = key, None, None, 0
def h(x): return -1 if x is None else x.height
def update(x): x.height = 1 + max(h(x.left), h(x.right))
def bf(x): return h(x.left) - h(x.right)
log = []
def rotate_right(y):
    log.append(f"rotate_right({y.key})")
    x = y.left; y.left, x.right = x.right, y; update(y); update(x); return x
def rotate_left(x):
    log.append(f"rotate_left({x.key})")
    y = x.right; x.right, y.left = y.left, x; update(x); update(y); return y
def rebalance(x):
    update(x)
    if bf(x) > 1:
        if bf(x.left) < 0: x.left = rotate_left(x.left)
        return rotate_right(x)
    if bf(x) < -1:
        if bf(x.right) > 0: x.right = rotate_right(x.right)
        return rotate_left(x)
    return x
def insert(x, key):
    if x is None: return Node(key)
    if key < x.key: x.left = insert(x.left, key)
    elif key > x.key: x.right = insert(x.right, key)
    return rebalance(x)
def shape(x):
    if x is None: return "."
    if x.left is None and x.right is None: return str(x.key)
    return f"{x.key}({shape(x.left)} {shape(x.right)})"

root = None
for k in [10, 20, 30, 25, 28]:
    log.clear()
    root = insert(root, k)
    print(f"insert {k:>2}: {shape(root):<22} rotations: {log}")
```

**Check.** The printout matches each step, with `.` for an empty subtree. In the final tree every
node has balance factor $-1$, $0$ or $+1$ (20 has left height 0 and right height 1), and the in-order
sequence is 10, 20, 25, 28, 30.
:::

**Deletion** uses the same `rebalance`, called at every node on the way back up from a Hibbard
deletion (lesson 6). One difference: after an insertion, a single (or double) rotation restores the
height the subtree had before, so at most one rebalancing is ever needed per insertion. After a
deletion, a rotation can **lower** the subtree's height, which may unbalance an ancestor, so
deletion may rotate at up to $O(\log n)$ nodes. It is still $O(\log n)$ in total. You will write it
in an exercise.

## Red-black trees

AVL trees are strictly balanced but somewhat fussy. Red-black trees use a looser condition that
needs fewer rotations on average. A **red-black tree** is a BST in which every node is coloured
**red** or **black**, the empty subtrees (written NIL) count as black leaves, and:

1. The **root** is black.
2. A red node has **no red child** (no two reds in a row on any path).
3. Every path from a node down to a NIL leaf passes through the **same number of black nodes**.
   This number, for paths from the root, is the tree's **black height**.

Why is the height logarithmic? By rule 3, the black nodes alone form a perfectly balanced
skeleton: a subtree of black height $b$ contains at least $2^b - 1$ nodes. By rule 2, red nodes can
at most **double** the length of a path, since at least half the nodes on any path are black. So a
tree of height $h$ has black height at least $h/2$, and $n \ge 2^{h/2} - 1$, which gives

$$
h \;\le\; 2 \log_2 (n + 1) .
$$

That bound is looser than AVL's $1.44 \log_2 n$, but still logarithmic.

The colours have a natural meaning. A **2-3 tree** is a search tree whose nodes hold one key (with
two children) or two keys (with three children), and in which all leaves are at the same depth: it
is perfectly balanced, by construction. Draw each two-key node as two binary nodes joined by a
**red link**, and you get a red-black tree:

```text
  2-3 tree node [E  J]           as a red-black tree:        J
     /    |    \                                            //  \       // = red link
    A     H     M                                          E     M
                                                          / \
                                                         A   H
```

Black links correspond to the links of the 2-3 tree, so every path has the same number of them:
that is rule 3. Red links never come two in a row, because a 2-3 node holds at most two keys: that
is rule 2.

**Left-leaning red-black trees** (Sedgewick, 2008) add one more rule: **red links lean left**, as in
the picture. Then each 2-3 tree has exactly one red-black representation, and insertion needs only
three local fixes, applied on the way back up the insertion path:

* a red **right** child with a black left child: `rotate_left`;
* a red left child with a red left grandchild (two reds in a row): `rotate_right`;
* **both** children red (a temporary 4-node): **flip colours**: both children become black and the
  node becomes red, passing a red link upwards.

A new key always arrives as a **red** leaf (it joins an existing 2-3 node), and the root is
recoloured black at the end. In this representation, the colour of a link is stored in the child
it points to, and rotations carry the colours along.

```python run
RED, BLACK = True, False

class Node:
    def __init__(self, key):
        self.key, self.left, self.right, self.color = key, None, None, RED

def is_red(x):
    return x is not None and x.color == RED

def rotate_left(h):
    x = h.right
    h.right, x.left = x.left, h
    x.color, h.color = h.color, RED       # x takes h's colour; h hangs on a red link
    return x

def rotate_right(h):
    x = h.left
    h.left, x.right = x.right, h
    x.color, h.color = h.color, RED
    return x

def flip_colors(h):
    h.color, h.left.color, h.right.color = RED, BLACK, BLACK

def put(h, key):
    if h is None:
        return Node(key)                  # new keys arrive red
    if key < h.key:
        h.left = put(h.left, key)
    elif key > h.key:
        h.right = put(h.right, key)
    if is_red(h.right) and not is_red(h.left):    h = rotate_left(h)
    if is_red(h.left) and is_red(h.left.left):    h = rotate_right(h)
    if is_red(h.left) and is_red(h.right):        flip_colors(h)
    return h

def insert(root, key):
    root = put(root, key)
    root.color = BLACK
    return root

def check(x):
    """Return the black height, or raise AssertionError if a rule is broken."""
    if x is None:
        return 1                                   # NIL leaves are black
    assert not is_red(x.right), f"red right link at {x.key}"
    assert not (is_red(x) and is_red(x.left)), f"two reds in a row at {x.key}"
    bl, br = check(x.left), check(x.right)
    assert bl == br, f"black heights differ at {x.key}"
    return bl + (0 if is_red(x) else 1)

def height(x):
    return -1 if x is None else 1 + max(height(x.left), height(x.right))

import math, random
for name, keys in [("sorted", list(range(1, 100_001))),
                   ("random", random.sample(range(10**7), 100_000))]:
    root = None
    for k in keys:
        root = insert(root, k)
    print(f"{name}: black height {check(root)}, height {height(root)},"
          f" bound 2*log2(n+1) = {2 * math.log2(len(keys) + 1):.1f}")
```

:::example Tracing a left-leaning red-black tree
**Problem.** Insert 1, 2, 3, 4, 5 into an empty left-leaning red-black tree. Show each tree, with
red nodes marked `*`, and the 2-3 tree it represents.

**Plan.** Insert each key as a red leaf, then apply the three fixes at each node on the way up, and
blacken the root.

**Solve.**

1. Insert 1: a single node, blackened: `1`. (2-3 tree: `[1]`.)
2. Insert 2: red right child of 1. At 1: red right, black left, so `rotate_left(1)`: 2 with red left
   child 1. Tree `2(1* .)`, the 3-node `[1 2]`.
3. Insert 3: red right child of 2. At 2: both children red, so flip colours: 1 and 3 black, 2 red,
   then the root is blackened. Tree `2(1 3)`: the 4-node `[1 2 3]` has been split into three
   2-nodes, and the tree grew one level at the top, which is the only way a 2-3 tree ever grows.
4. Insert 4: red right child of 3. At 3: red right, black left: `rotate_left(3)` gives 4 with red
   left child 3. Tree `2(1 4(3* .))`, the 2-3 tree `[2]` over `[1]` and `[3 4]`.
5. Insert 5: red right child of 4. At 4: both children red: flip, so 3 and 5 black, 4 red. Back at 2:
   red right child 4, black left child 1: `rotate_left(2)`: 4 at the top with red left child 2.
   Root blackened. Tree `4(2*(1 3) 5)`, the 2-3 tree `[2 4]` over `[1]`, `[3]`, `[5]`.

```python run
RED, BLACK = True, False
class Node:
    def __init__(self, key): self.key, self.left, self.right, self.color = key, None, None, RED
def is_red(x): return x is not None and x.color == RED
def rotate_left(h):
    x = h.right; h.right, x.left = x.left, h; x.color, h.color = h.color, RED; return x
def rotate_right(h):
    x = h.left; h.left, x.right = x.right, h; x.color, h.color = h.color, RED; return x
def flip_colors(h): h.color, h.left.color, h.right.color = RED, BLACK, BLACK
def put(h, key):
    if h is None: return Node(key)
    if key < h.key: h.left = put(h.left, key)
    elif key > h.key: h.right = put(h.right, key)
    if is_red(h.right) and not is_red(h.left): h = rotate_left(h)
    if is_red(h.left) and is_red(h.left.left): h = rotate_right(h)
    if is_red(h.left) and is_red(h.right): flip_colors(h)
    return h
def shape(x):
    if x is None: return "."
    s = str(x.key) + ("*" if is_red(x) else "")
    if x.left is None and x.right is None: return s
    return f"{s}({shape(x.left)} {shape(x.right)})"

root = None
for k in [1, 2, 3, 4, 5]:
    root = put(root, k); root.color = BLACK
    print(f"insert {k}: {shape(root)}")
```

**Check.** The printed trees match. In the last one, every path from the root to a NIL passes
through exactly two black nodes (4 and one of 1, 3 or 5), the only red node, 2, is a left child, and
it has no red child.
:::

## Choosing a balanced tree

| | AVL tree | Red-black tree |
|---|---|---|
| Balance condition | subtree heights differ by at most 1 | colour rules 1 to 3 |
| Worst-case height | $< 1.44 \log_2(n+2)$ | $\le 2 \log_2(n+1)$ |
| Search | $O(\log n)$, slightly faster (shorter paths) | $O(\log n)$ |
| Insert | $O(\log n)$, at most one single or double rotation | $O(\log n)$, at most two rotations |
| Delete | $O(\log n)$, up to $O(\log n)$ rotations | $O(\log n)$, at most three rotations |
| Extra data per node | a height (or a 2-bit balance factor) | one bit of colour |
| Typical use | lookup-heavy in-memory indexes | general-purpose ordered maps in standard libraries and kernels |

(The rotation counts for red-black trees are for the classic version in Cormen, Leiserson, Rivest
and Stein's *Introduction to Algorithms*; the left-leaning version is simpler to code but does a few
more rotations.) Both are fine choices; in practice the difference is small, and the constant
factors of your implementation matter more.

Other balanced designs are worth knowing by name:

* **B-trees** generalise 2-3 trees to nodes with hundreds of keys, so that one node fills a disk
  page. Almost every relational database and many file systems index their data with B-trees (or
  the B+-tree variant): a height of 3 or 4 covers billions of keys, and each level costs one disk
  read.
* **Treaps** and **skip lists** balance **randomly**: they give $O(\log n)$ **expected** time with
  very simple code. Redis uses skip lists for its sorted sets.
* **Splay trees** move every accessed key to the root with rotations. They guarantee $O(\log n)$
  **amortised** time (lesson 1's idea again) and are fast when some keys are accessed much more
  often than others.

:::warning Common mistakes
1. **Forgetting to store the rotation's result.** `rotate_left(x)` returns the new subtree root;
   writing it without `x.left = ...` or `return ...` silently detaches part of the tree.
2. **Updating heights in the wrong order.** After a rotation, the node that moved **down** must be
   updated first, because the new top's height depends on it.
3. **Using a single rotation for a zig-zag.** The left-right and right-left cases need a double
   rotation; a single rotation just mirrors the imbalance.
4. **Writing `<= 0` instead of `< 0` in the case test.** When the heavy child is level (balance factor
   0, which can happen after a deletion), a single rotation is correct; a double rotation there
   can leave a node with balance factor $\pm 2$.
5. **Treating red-black colours as decoration.** Every rotation and flip must carry the colours, and
   the root must be recoloured black after every insertion.
6. **Confusing "balanced" with "perfect".** Neither tree is perfectly balanced; they only guarantee
   height within a constant factor of $\log_2 n$, which is all that $O(\log n)$ needs.
:::

:::quiz Quick check
- q: "A right rotation at node $y$ with left child $x$ is performed. Which statements are true? Select all that apply."
  type: multi
  options: ["The in-order sequence of keys is unchanged", "$x$ becomes the root of the subtree", "$x$'s right subtree becomes $y$'s left subtree", "Every node's depth stays the same"]
  answer: [A, B, C]
  solution: |
    1. A: a rotation keeps the order $A, x, B, y, C$, so the BST property holds. True.
    2. B: $x$ moves up and $y$ becomes its right child. True.
    3. C: subtree $B$, between $x$ and $y$ in key order, moves from $x$'s right to $y$'s left. True.
    4. D is false: that is the whole point. $x$ and its left subtree $A$ move up one level, while $y$ and its right subtree $C$ move down one level.
- q: "What is the fewest number of nodes an AVL tree of height 4 can have?"
  options: ["5", "8", "12", "16"]
  answer: C
  solution: |
    1. Use $N(h) = N(h-1) + N(h-2) + 1$ with $N(0) = 1$, $N(1) = 2$.
    2. $N(2) = 2 + 1 + 1 = 4$, $N(3) = 4 + 2 + 1 = 7$, $N(4) = 7 + 4 + 1 = 12$: **C**.
    3. 5 (A) is a path, which is not an AVL tree; 16 (D) is one more than the 15 nodes of a perfect tree of height 3; 8 (B) is not on the sequence.
- q: "In an AVL tree, node $z$ has balance factor $+2$ after an insertion, and its left child has balance factor $-1$. Which fix is correct?"
  options: ["`rotate_right(z)`", "`rotate_left(z)`", "`rotate_left(z.left)` then `rotate_right(z)`", "`rotate_right(z.left)` then `rotate_left(z)`"]
  answer: C
  solution: |
    1. $+2$ means $z$ is left-heavy; the left child at $-1$ leans right. That is the **left-right** case.
    2. First `rotate_left(z.left)` turns it into a left-left shape, then `rotate_right(z)` balances it: **C**.
    3. A single `rotate_right` (A) only mirrors the imbalance. B and D are for right-heavy nodes.
- q: "A red-black tree has black height 10 (counting the black nodes on each root-to-NIL path, including the NIL). Which heights are possible for it, counting edges from the root to the deepest real node? Select all that apply."
  type: multi
  options: ["8", "12", "17", "25"]
  answer: [A, B, C]
  solution: |
    1. Each path from the root to a NIL has 10 black nodes including the NIL, so 9 black real nodes.
    2. With no red nodes, every path to a NIL has 9 real nodes, so the height is $9 - 1 = 8$: A is possible (the smallest).
    3. Reds cannot be adjacent, and the root is black, so at most one red can follow each of the 9 black real nodes: at most 18 real nodes on a path, height at most 17. So B and C are possible, and C is the maximum.
    4. D (25) would need two reds in a row somewhere, which rule 2 forbids.
:::

## Exercises

:::exercise [easy] Rotate left
Using the plain `Node` class from the starter, write `rotate_left(x)` that performs a left rotation
at `x` (whose right child is not `None`) and returns the new subtree root.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def rotate_left(x):
    pass
```

```python tests
def ino(t): return [] if t is None else ino(t.left) + [t.key] + ino(t.right)
A, B, C = Node(1), Node(3), Node(5)
t = Node(2, A, Node(4, B, C))
r = rotate_left(t)
assert r.key == 4, "the right child should become the root"
assert r.left.key == 2 and r.right is C
assert r.left.left is A and r.left.right is B, "B must move to the old root's right"
assert ino(r) == [1, 2, 3, 4, 5]
r = rotate_left(Node(1, None, Node(2, None, Node(3))))
assert r.key == 2 and r.left.key == 1 and r.right.key == 3
```

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def rotate_left(x):
    y = x.right
    x.right = y.left     # the middle subtree B changes parent
    y.left = x
    return y
```
It is the mirror image of `rotate_right`. The right child `y` moves up; `x` becomes its left child;
and `y`'s old left subtree, whose keys lie between `x` and `y`, becomes `x`'s right subtree. Three
links change, so the cost is $O(1)$, and the in-order sequence is unchanged.
:::
:::

:::exercise [easy] How tall can an AVL tree be?
Write `min_avl_nodes(h)`, the fewest nodes in an AVL tree of height `h` (with `min_avl_nodes(0) == 1`),
and `max_avl_height(n)`, the greatest height an AVL tree with `n >= 1` nodes can have. Use a loop,
not recursion without memoisation.

```python starter
def min_avl_nodes(h):
    pass

def max_avl_height(n):
    pass
```

```python tests
assert [min_avl_nodes(h) for h in range(8)] == [1, 2, 4, 7, 12, 20, 33, 54]
assert min_avl_nodes(20) == 28656
assert max_avl_height(1) == 0 and max_avl_height(2) == 1 and max_avl_height(3) == 1
assert max_avl_height(4) == 2 and max_avl_height(6) == 2 and max_avl_height(7) == 3
assert max_avl_height(10**6) == 27
import math
for n in [10, 100, 1000, 12345, 10**9]:
    assert max_avl_height(n) < 1.44 * math.log2(n + 2), n
```

:::hint
Iterate the recurrence $N(h) = N(h-1) + N(h-2) + 1$ with two variables. For `max_avl_height(n)`, keep
increasing `h` while `min_avl_nodes(h + 1) <= n`.
:::

:::solution
```python
def min_avl_nodes(h):
    a, b = 1, 2              # N(0), N(1)
    if h == 0:
        return a
    for _ in range(h - 1):
        a, b = b, a + b + 1
    return b

def max_avl_height(n):
    h, a, b = 0, 1, 2        # invariant: a = N(h), b = N(h + 1)
    while b <= n:
        h, a, b = h + 1, b, a + b + 1
    return h
```
An AVL tree of height $h$ needs at least $N(h)$ nodes, so a tree with $n$ nodes can have height $h$
only if $N(h) \le n$. The answer is the largest such $h$. The loop walks up the sequence, which grows
like Fibonacci numbers, so it takes only $O(\log n)$ steps. For a million keys the answer is 27,
because $N(27) = 832{,}039 \le 10^6 < N(28) = 1{,}346{,}268$.
:::
:::

:::exercise [medium] Is it an AVL tree?
Write `is_avl(x)` returning `True` when the tree rooted at `x` is a BST with distinct keys **and**
every node's subtrees differ in height by at most one. It must run in $O(n)$ time, so do not call a
separate height function at every node.

```python starter
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def is_avl(x):
    pass
```

```python tests
assert is_avl(None) and is_avl(Node(1))
assert is_avl(Node(20, Node(10), Node(28, Node(25), Node(30))))
assert not is_avl(Node(1, None, Node(2, None, Node(3)))), "a path of 3 is unbalanced"
assert not is_avl(Node(20, Node(10), Node(28, Node(30), Node(25)))), "balanced but not a BST"
t = Node(8, Node(4, Node(2, Node(1)), Node(6)), Node(12, Node(10), Node(14, None, Node(15))))
assert is_avl(t)
t2 = Node(8, Node(4, Node(2, Node(1, Node(0)))), Node(12))
assert not is_avl(t2), "node 4 has left height 2 and right height -1"
# speed: a large perfect tree must be checked quickly
def perfect(lo, hi):
    if lo > hi: return None
    m = (lo + hi) // 2
    return Node(m, perfect(lo, m - 1), perfect(m + 1, hi))
assert is_avl(perfect(1, 2**15 - 1))
```

:::hint
Write a helper that returns the subtree's height, or a special value (say `None`) meaning "not
valid", and pass down lower and upper key bounds as in lesson 6's `is_bst`. Each node is then
visited once.
:::

:::solution
```python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key, self.left, self.right = key, left, right

def is_avl(x):
    def check(x, lo, hi):
        """Height of the subtree, or None if it is not a valid AVL tree."""
        if x is None:
            return -1
        if (lo is not None and x.key <= lo) or (hi is not None and x.key >= hi):
            return None
        hl = check(x.left, lo, x.key)
        if hl is None:
            return None
        hr = check(x.right, x.key, hi)
        if hr is None or abs(hl - hr) > 1:
            return None
        return 1 + max(hl, hr)
    return check(x, None, None) is not None
```
Computing the height bottom-up in the same traversal that checks the balance makes the whole check
one post-order pass: $O(n)$. Calling a separate `height` at every node would recompute the same
heights again and again, $O(n \log n)$ even on a balanced tree and $O(n^2)$ on a path. The key
bounds catch trees that are balanced but out of order, as in the fourth test.
:::
:::

:::exercise [medium] Check a left-leaning red-black tree
Nodes have a `color` attribute, `RED` (`True`) or `BLACK` (`False`). Write `is_llrb(root)` returning
`True` when the tree is a valid left-leaning red-black tree: it is a BST with distinct keys, the root
is black (an empty tree is valid), no node has a red right child, no red node has a red left child,
and every path from the root to an empty subtree has the same number of black nodes.

```python starter
RED, BLACK = True, False

class Node:
    def __init__(self, key, color, left=None, right=None):
        self.key, self.color, self.left, self.right = key, color, left, right

def is_llrb(root):
    pass
```

```python tests
B, R = BLACK, RED
assert is_llrb(None)
assert is_llrb(Node(2, B, Node(1, R)))
assert not is_llrb(Node(2, R, Node(1, B))), "the root must be black"
assert not is_llrb(Node(1, B, None, Node(2, R))), "red links must lean left"
assert not is_llrb(Node(3, B, Node(2, R, Node(1, R)))), "two reds in a row"
assert not is_llrb(Node(2, B, Node(1, B))), "black heights differ: 2 on the left, 1 on the right"
good = Node(4, B, Node(2, R, Node(1, B), Node(3, B)), Node(5, B))
assert is_llrb(good)
bad_order = Node(4, B, Node(2, R, Node(3, B), Node(1, B)), Node(5, B))
assert not is_llrb(bad_order), "not a BST"
```

:::hint
As in the AVL check, write one recursive helper that returns the black height of a subtree (count
an empty subtree as 0 or 1, consistently) or `None` if a rule fails, and carries key bounds down.
Check the root's colour separately.
:::

:::solution
```python
RED, BLACK = True, False

class Node:
    def __init__(self, key, color, left=None, right=None):
        self.key, self.color, self.left, self.right = key, color, left, right

def is_red(x):
    return x is not None and x.color == RED

def is_llrb(root):
    def check(x, lo, hi):
        if x is None:
            return 0
        if (lo is not None and x.key <= lo) or (hi is not None and x.key >= hi):
            return None
        if is_red(x.right):
            return None
        if is_red(x) and is_red(x.left):
            return None
        bl = check(x.left, lo, x.key)
        br = check(x.right, x.key, hi)
        if bl is None or br is None or bl != br:
            return None
        return bl + (0 if is_red(x) else 1)
    if is_red(root):
        return False
    return check(root, None, None) is not None
```
Each rule is local except the black-height rule, which compares the two subtrees of every node; a
post-order pass that returns each subtree's black height checks it in $O(n)$. If every node's two
subtrees have equal black heights, then every root-to-empty path has the same number of black nodes.
:::
:::

:::exercise [hard] AVL deletion
The starter contains a working AVL tree (`h`, `update`, `bf`, the rotations, `rebalance` and
`insert`). Write `delete(x, key)` that deletes `key` from the AVL tree rooted at `x` and returns the
new root, keeping the tree balanced and every stored height correct. If the key is missing, nothing
changes.

```python starter
class Node:
    def __init__(self, key):
        self.key, self.left, self.right, self.height = key, None, None, 0

def h(x): return -1 if x is None else x.height
def update(x): x.height = 1 + max(h(x.left), h(x.right))
def bf(x): return h(x.left) - h(x.right)

def rotate_right(y):
    x = y.left; y.left, x.right = x.right, y; update(y); update(x); return x

def rotate_left(x):
    y = x.right; x.right, y.left = y.left, x; update(x); update(y); return y

def rebalance(x):
    update(x)
    if bf(x) > 1:
        if bf(x.left) < 0: x.left = rotate_left(x.left)
        return rotate_right(x)
    if bf(x) < -1:
        if bf(x.right) > 0: x.right = rotate_right(x.right)
        return rotate_left(x)
    return x

def insert(x, key):
    if x is None: return Node(key)
    if key < x.key: x.left = insert(x.left, key)
    elif key > x.key: x.right = insert(x.right, key)
    else: return x
    return rebalance(x)

def delete(x, key):
    pass
```

```python tests
def keys(x): return [] if x is None else keys(x.left) + [x.key] + keys(x.right)
def valid(x, lo=None, hi=None):
    if x is None: return True
    if (lo is not None and x.key <= lo) or (hi is not None and x.key >= hi): return False
    if x.height != 1 + max(h(x.left), h(x.right)): return False
    if abs(bf(x)) > 1: return False
    return valid(x.left, lo, x.key) and valid(x.right, x.key, hi)
root = None
for k in [20, 10, 30, 5, 15, 25, 35, 3, 7, 12]:
    root = insert(root, k)
root = delete(root, 35)
assert valid(root) and keys(root) == [3, 5, 7, 10, 12, 15, 20, 25, 30]
root = delete(root, 25)        # the root becomes left-heavy with a level left child
assert valid(root) and keys(root) == [3, 5, 7, 10, 12, 15, 20, 30]
assert root.key == 10, "a single right rotation at 20 should make 10 the root"
root = delete(root, 10)        # a node with two children
assert valid(root) and keys(root) == [3, 5, 7, 12, 15, 20, 30]
root = delete(root, 999)
assert keys(root) == [3, 5, 7, 12, 15, 20, 30]
import random
for trial in range(20):
    ks = random.sample(range(1000), 200); root = None
    for k in ks: root = insert(root, k)
    alive = set(ks)
    for k in random.sample(ks, 150):
        root = delete(root, k); alive.discard(k)
        assert valid(root), "tree unbalanced or heights wrong"
    assert keys(root) == sorted(alive)
```

:::hint
Copy lesson 6's recursive Hibbard deletion, but end every call that returns a non-empty subtree with
`return rebalance(x)` instead of `return x`. When a node has two children, copy the successor's key up
and delete the successor from the right subtree with the same function, so that the right subtree is
rebalanced too. The `< 0` test in `rebalance` already handles a level heavy child correctly.
:::

:::solution
```python
class Node:
    def __init__(self, key):
        self.key, self.left, self.right, self.height = key, None, None, 0

def h(x): return -1 if x is None else x.height
def update(x): x.height = 1 + max(h(x.left), h(x.right))
def bf(x): return h(x.left) - h(x.right)

def rotate_right(y):
    x = y.left; y.left, x.right = x.right, y; update(y); update(x); return x

def rotate_left(x):
    y = x.right; x.right, y.left = y.left, x; update(x); update(y); return y

def rebalance(x):
    update(x)
    if bf(x) > 1:
        if bf(x.left) < 0: x.left = rotate_left(x.left)
        return rotate_right(x)
    if bf(x) < -1:
        if bf(x.right) > 0: x.right = rotate_right(x.right)
        return rotate_left(x)
    return x

def insert(x, key):
    if x is None: return Node(key)
    if key < x.key: x.left = insert(x.left, key)
    elif key > x.key: x.right = insert(x.right, key)
    else: return x
    return rebalance(x)

def delete(x, key):
    if x is None:
        return None
    if key < x.key:
        x.left = delete(x.left, key)
    elif key > x.key:
        x.right = delete(x.right, key)
    else:
        if x.left is None:
            return x.right          # already a valid AVL subtree
        if x.right is None:
            return x.left
        s = x.right
        while s.left is not None:
            s = s.left
        x.key = s.key
        x.right = delete(x.right, s.key)
    return rebalance(x)
```
Deletion removes one node somewhere on a path, so only the nodes on that path can change height or
become unbalanced. Because the recursion unwinds along exactly that path, calling `rebalance` on the
way back fixes every node that needs it, from the bottom up. Unlike insertion, a rotation here can
shorten a subtree and unbalance an ancestor, which is why the check continues all the way to the
root. One subtle point: after a deletion the heavy child may have balance factor 0, and then a
**single** rotation is correct. The test `bf(x.left) < 0` (not `<= 0`) gets this right; with `<= 0`
the second deletion in the tests leaves the wrong root.
:::
:::

:::exercise [hard] Order statistics on an AVL tree
Extend the AVL tree so every node also stores `size`, the number of nodes in its subtree. Write
`update`, `rotate_left`, `rotate_right`, `rebalance` and `insert` so that both heights and sizes stay
correct, and `select(x, i)` returning the key of rank `i` (the `i`th smallest, counting from 0) in
$O(\log n)$. Inserting an existing key changes nothing.

```python starter
class Node:
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None
        self.height, self.size = 0, 1

def h(x):  return -1 if x is None else x.height
def sz(x): return 0 if x is None else x.size

def update(x):
    pass

def rotate_left(x):
    pass

def rotate_right(y):
    pass

def rebalance(x):
    pass

def insert(x, key):
    pass

def select(x, i):
    pass
```

```python tests
import random
def ok(x):
    if x is None: return True
    return (x.height == 1 + max(h(x.left), h(x.right)) and x.size == 1 + sz(x.left) + sz(x.right)
            and abs(h(x.left) - h(x.right)) <= 1 and ok(x.left) and ok(x.right))
root = None
for k in range(1, 1001):
    root = insert(root, k)
assert ok(root) and sz(root) == 1000 and h(root) == 9
assert select(root, 0) == 1 and select(root, 499) == 500 and select(root, 999) == 1000
root = insert(root, 500); assert sz(root) == 1000, "duplicate changed the size"
for _ in range(10):
    ks = random.sample(range(10**6), 500); root = None
    for k in ks: root = insert(root, k)
    assert ok(root), "heights or sizes are wrong after rotations"
    s = sorted(ks)
    for i in random.sample(range(500), 50):
        assert select(root, i) == s[i]
```

:::hint
`update` recomputes **both** fields from the children. The rotations from the lesson already call
`update` on the two moved nodes, lower one first, so once `update` handles size the rotations need
no other change. `select` is the same as in lesson 6's rank-and-select exercise.
:::

:::solution
```python
class Node:
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None
        self.height, self.size = 0, 1

def h(x):  return -1 if x is None else x.height
def sz(x): return 0 if x is None else x.size

def update(x):
    x.height = 1 + max(h(x.left), h(x.right))
    x.size = 1 + sz(x.left) + sz(x.right)

def rotate_left(x):
    y = x.right
    x.right, y.left = y.left, x
    update(x); update(y)
    return y

def rotate_right(y):
    x = y.left
    y.left, x.right = x.right, y
    update(y); update(x)
    return x

def rebalance(x):
    update(x)
    bal = h(x.left) - h(x.right)
    if bal > 1:
        if h(x.left.left) < h(x.left.right):
            x.left = rotate_left(x.left)
        return rotate_right(x)
    if bal < -1:
        if h(x.right.right) < h(x.right.left):
            x.right = rotate_right(x.right)
        return rotate_left(x)
    return x

def insert(x, key):
    if x is None:
        return Node(key)
    if key < x.key:
        x.left = insert(x.left, key)
    elif key > x.key:
        x.right = insert(x.right, key)
    else:
        return x
    return rebalance(x)

def select(x, i):
    if not 0 <= i < sz(x):
        raise IndexError("rank out of range")
    while True:
        t = sz(x.left)
        if i < t:
            x = x.left
        elif i > t:
            i -= t + 1
            x = x.right
        else:
            return x.key
```
Any field that is a function of a node's children (height, size, the sum of the keys, the maximum
of some value) can be **augmented** onto a balanced tree, because a rotation changes the children of
only two nodes, and recomputing those two, lower one first, restores the field everywhere. That is
how Cormen, Leiserson, Rivest and Stein build order-statistic trees and interval trees on top of
red-black trees, and it gives `select` in $O(\log n)$ **guaranteed**, not just on lucky inputs.
:::
:::

:::summary
- A **balanced** search tree keeps a local **balance condition** that forces height $O(\log n)$ and can be restored in $O(\log n)$ time after each update, whatever the insertion order.
- A **rotation** changes three links in $O(1)$, keeps the in-order sequence (so the BST property), and moves one side up a level and the other down.
- An **AVL tree** keeps every node's subtree heights within 1. The fewest nodes of height $h$ follow a Fibonacci recurrence, so $h < 1.44 \log_2(n+2)$.
- AVL insertion rebalances with four cases: **left-left** and **right-right** (single rotation), **left-right** and **right-left** (double rotation). Deletion uses the same fix at every node on the path.
- A **red-black tree** colours nodes so that the root is black, no red node has a red child, and all root-to-leaf paths have the same number of black nodes; hence $h \le 2 \log_2(n+1)$.
- Red-black trees encode **2-3 trees** with red links; the **left-leaning** version needs only rotate-left, rotate-right and colour flips on the way up.
- AVL trees are a little shorter (faster lookups); red-black trees do fewer rotations on updates and are the usual choice in standard libraries. **B-trees** extend the idea to disks.
- Fields computed from children, like **subtree size**, can be **augmented** onto balanced trees, giving guaranteed $O(\log n)$ rank and select.
:::
