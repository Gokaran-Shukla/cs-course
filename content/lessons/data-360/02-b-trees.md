---
title: "B+ trees"
minutes: 110
objectives:
  - "State the structural invariants of a B+ tree and check them in code"
  - "Insert into a B+ tree, splitting leaves (copy up) and internal nodes (push up), and trace the result by hand"
  - "Delete from a B+ tree by borrowing from or merging with a sibling"
  - "Explain fill factor, bulk loading and the right-most split, and estimate the height of a real index"
  - "Describe how real engines lay out nodes, compress keys and let many threads use one tree"
---

In data-260 you built a B+ tree in one go from sorted keys and watched a search touch only
three nodes out of thousands. But a real index is never built once and left alone. A web
shop's `orders` index receives a new key every few milliseconds, keys are deleted when
orders are archived, and thousands of queries read the tree while it changes. The tree
must stay balanced the whole time, every node must stay at least half full, and no reader
may ever see a half-finished change. This lesson builds the full data structure that does
this, the most important index structure in the history of databases, and then looks at
the engineering that makes it fast in practice.

## The invariants

A B+ tree stores keys (each with a value: a row, or a RID pointing to one) in **nodes**,
each node one page. We describe a node's size by its **capacity** $c$: the most keys a node
may hold. An **internal node** with $k$ keys has $k + 1$ children, so its **fan-out** is at
most $c + 1$. (Textbooks also talk about the **order** of a tree; definitions differ
between books by a factor of two or an off-by-one, so we will always say capacity.)

The structure is defined by its **invariants**, properties that every operation must
preserve:

1. **Sorted keys.** The keys inside every node are in increasing order.
2. **Separators.** In an internal node with keys $s_1 < s_2 < \dots < s_k$ and children
   $C_0, \dots, C_k$, every key $x$ in subtree $C_i$ satisfies $s_i \le x < s_{i+1}$ (with
   $s_0 = -\infty$, $s_{k+1} = +\infty$). Keys in internal nodes are **separators**: guides
   for the search, not data.
3. **Balance.** All leaves are at the same depth.
4. **Occupancy.** Every node except the root is at least half full: a leaf holds at least
   $\lceil c/2 \rceil$ keys, and an internal node has at least $\lceil (c+1)/2 \rceil$
   children. The root may hold as little as one key (or zero, if the tree is empty).
5. **Linked leaves.** Each leaf points to the next leaf in key order, so a range scan can
   walk sideways.

Every data entry lives in a leaf; that is what distinguishes a B+ tree from the original
B-tree, where internal nodes also hold data. Invariants 3 and 4 together give the height
bound. A tree of height $h$ (counting the leaf level) with full nodes holds up to
$c\,(c+1)^{h-1}$ keys, and even a minimally filled one holds at least
$2\lceil c/2\rceil \lceil (c+1)/2\rceil^{h-2}$ for $h \ge 2$. Either way,

$$ h = \Theta(\log_{c} N), $$

and because $c$ is in the hundreds, $h$ is tiny.

:::example How tall is a real index?
**Problem.** An index on a `BIGINT` column of a 1-billion-row table uses 8 KB pages. A leaf
entry is the 8-byte key, a 6-byte RID and a 4-byte slot (18 bytes); an internal entry is the
8-byte key, a 4-byte child page number and a 4-byte slot (16 bytes). Ignore page headers. If
nodes are on average 70% full, how many levels does the tree have, and how big are the
levels?

**Plan.** Work out average entries per leaf and per internal node, then count nodes level by
level from the bottom until one node remains.

**Solution.**

1. A full leaf holds $\lfloor 8192 / 18 \rfloor = 455$ entries; at 70% that is about 318.
2. A full internal node holds $\lfloor 8192 / 16 \rfloor = 512$ entries; at 70% about 358.
3. Leaves: $10^9 / 318 \approx 3{,}144{,}654$ pages (about 26 GB).
4. Level above: $3{,}144{,}654 / 358 \approx 8{,}784$ nodes (72 MB).
5. Next: $8{,}784 / 358 \approx 25$ nodes. Next: 1 node, the root.
6. Height 4: root, 25 nodes, 8,784 nodes, 3.1 million leaves.

**Check.** Everything above the leaves totals about 8,810 pages, roughly 72 MB, which fits
easily in a buffer pool. So a point lookup in a billion-row table typically costs **one**
random read (the leaf), plus one more for the row itself if the index is not clustered.
That calculation is the whole reason B+ trees have ruled databases for fifty years.
:::

## Insertion and splitting

To insert a key, search down to the leaf where it belongs and put it there in sorted
position. If the leaf now holds more than $c$ keys, it **overflows** and must **split**:

* **Leaf split (copy up).** Divide the $c + 1$ keys into two leaves, left half and right half.
  The first key of the new right leaf is **copied up** into the parent as the separator
  between them. It is *copied*, because the key's data must stay in the leaf.
* **Internal split (push up).** If the parent now has more than $c$ keys, it splits too:
  the middle key is **pushed up** to *its* parent and kept in neither half, because
  separators are only guides and the children of each half already have the right
  boundaries.
* **Root split.** If the root splits, a new root is created above it with one separator and
  two children. This is the *only* way the tree grows taller, and it adds a level everywhere
  at once, which is why all leaves stay at the same depth.

Here is the whole structure, with insertion, point search and range scan. The `levels`
method prints the tree one level per line, so you can watch splits happen.

```python run
import bisect, random

class Leaf:
    def __init__(self, keys=None, vals=None):
        self.keys, self.vals, self.next = keys or [], vals or [], None

class Internal:
    def __init__(self, keys, kids):
        self.keys, self.kids = keys, kids

class BPlusTree:
    def __init__(self, cap=4):
        self.cap = cap                      # most keys a node may hold
        self.root = Leaf()
        self.splits = 0

    def search(self, key):
        node = self.root
        while isinstance(node, Internal):
            node = node.kids[bisect.bisect_right(node.keys, key)]
        i = bisect.bisect_left(node.keys, key)
        return node.vals[i] if i < len(node.keys) and node.keys[i] == key else None

    def insert(self, key, val):
        split = self._insert(self.root, key, val)
        if split:                           # the root split: grow a new root
            sep, right = split
            self.root = Internal([sep], [self.root, right])

    def _insert(self, node, key, val):
        """Insert below node. Return (separator, new right node) if node split."""
        if isinstance(node, Leaf):
            i = bisect.bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.vals[i] = val          # key exists: update in place
                return None
            node.keys.insert(i, key)
            node.vals.insert(i, val)
            if len(node.keys) <= self.cap:
                return None
            mid = len(node.keys) // 2
            right = Leaf(node.keys[mid:], node.vals[mid:])
            node.keys, node.vals = node.keys[:mid], node.vals[:mid]
            right.next, node.next = node.next, right      # keep the leaf chain
            self.splits += 1
            return right.keys[0], right                   # COPY UP
        i = bisect.bisect_right(node.keys, key)
        split = self._insert(node.kids[i], key, val)
        if split is None:
            return None
        sep, new_kid = split
        node.keys.insert(i, sep)
        node.kids.insert(i + 1, new_kid)
        if len(node.keys) <= self.cap:
            return None
        mid = len(node.keys) // 2
        up = node.keys[mid]
        right = Internal(node.keys[mid + 1:], node.kids[mid + 1:])
        node.keys, node.kids = node.keys[:mid], node.kids[:mid + 1]
        self.splits += 1
        return up, right                                  # PUSH UP (kept in neither half)

    def range(self, lo, hi):
        node = self.root
        while isinstance(node, Internal):
            node = node.kids[bisect.bisect_right(node.keys, lo)]
        while node:
            for k, v in zip(node.keys, node.vals):
                if k > hi:
                    return
                if k >= lo:
                    yield k, v
            node = node.next

    def levels(self):
        out, level = [], [self.root]
        while level:
            out.append(" ".join("[" + " ".join(map(str, n.keys)) + "]" for n in level))
            level = [k for n in level if isinstance(n, Internal) for k in n.kids]
        return out

    def stats(self):
        """(height, number of leaves, average leaf fill)."""
        h, node = 1, self.root
        while isinstance(node, Internal):
            node, h = node.kids[0], h + 1
        leaves = keys = 0
        while node:
            leaves, keys, node = leaves + 1, keys + len(node.keys), node.next
        return h, leaves, round(keys / (leaves * self.cap), 3)

t = BPlusTree(cap=3)
for k in [10, 20, 30, 40, 50, 60, 70, 25, 27, 26, 80]:
    t.insert(k, f"row{k}")
    print(f"insert {k:2d}:  " + "  ||  ".join(t.levels()))
print("search 26 ->", t.search(26), "| search 33 ->", t.search(33))
print("range 25..50 ->", [k for k, _ in t.range(25, 50)])

# How full do leaves end up? Insert 100,000 keys in two different orders.
for order in ("random", "ascending"):
    keys = list(range(100_000))
    if order == "random":
        random.seed(1)
        random.shuffle(keys)
    big = BPlusTree(cap=64)
    for k in keys:
        big.insert(k, k)
    h, leaves, fill = big.stats()
    print(f"{order:9s}: height {h}, {leaves} leaves, average leaf fill {fill}")
```

Read the trace line by line (the worked example below does this carefully). Then look at
the last two lines: inserting the same keys in random order leaves the leaves about 70%
full, while ascending order leaves them exactly half full and makes the tree a level taller.
The 70% is no accident: Andrew Yao showed in 1978 that random insertions give B-tree nodes
an expected occupancy of $\ln 2 \approx 69\%$. The 50% has a simpler cause: with ascending
keys, every new key goes into the right-most leaf, so each split leaves a half-full left
leaf that will never receive another key.

:::example Tracing splits with capacity 3
**Problem.** Trace the insertions `10 20 30 40 50 60 70 25 27 26 80` into an empty tree of
capacity 3, and check the result against the program.

**Plan.** Keep inserting into the right leaf; when a node reaches 4 keys, split it two and
two (`mid = 4 // 2 = 2`), copying up from a leaf and pushing up from an internal node.

**Solution.**

1. `10 20 30` fill the root leaf: `[10 20 30]`.
2. `40` overflows it: `[10 20 30 40]` splits into `[10 20]` and `[30 40]`; `30` is copied up
   into a new root: root `[30]`.
3. `50` joins `[30 40 50]`. `60` overflows it: `[30 40]` and `[50 60]`, copy up `50`: root
   `[30 50]`. `70` joins: `[50 60 70]`.
4. `25` goes left of 30: `[10 20 25]`. `27` overflows it: `[10 20 25 27]` splits into
   `[10 20]`, `[25 27]`, copy up `25`: root `[25 30 50]`, now full.
5. `26` joins `[25 26 27]`.
6. `80` overflows `[50 60 70 80]`: `[50 60]` and `[70 80]`, copy up `70`. The root becomes
   `[25 30 50 70]`, which overflows. Internal split: left keeps `[25 30]` (3 children), `50`
   is pushed up into a new root, right gets `[70]` (2 children).
7. Final tree, height 3:

```text
                         [50]
                /                   \
          [25 30]                   [70]
         /   |    \                /    \
  [10 20] [25 26 27] [30 40]  [50 60]  [70 80]
```

**Check.** The program's last trace line matches. Notice that `50` appears in the root
*and* in a leaf (it was copied up from a leaf split, then pushed up from the internal split),
but `30` and `25` appear in one internal node and a leaf each. Every internal node has at
least $\lceil 4/2 \rceil = 2$ children, and every leaf at least $\lceil 3/2 \rceil = 2$ keys.
:::

## Deletion: borrowing and merging

Deletion mirrors insertion. Remove the key from its leaf. If the leaf still has at least
$\lceil c/2 \rceil$ keys, stop: the separators above may now mention a key that no longer
exists, but they are still correct *bounds*, so nothing needs to change. If the leaf
**underflows**, repair it with a sibling (a neighbouring leaf under the same parent):

1. **Borrow (redistribute).** If a sibling has more than the minimum, move one key across
   and update the separator between them in the parent.
2. **Merge.** Otherwise the leaf and its sibling together hold fewer than $c$ keys, so put
   them into one node and delete the separator between them from the parent.

A merge removes a key from the parent, so the parent may underflow in turn and borrow or
merge with *its* sibling. For internal nodes, borrowing **rotates** a key through the parent:
the parent's separator comes down into the underflowing node and the sibling's end key goes
up to replace it, with the sibling's end child moving across too. If the merging reaches the
root and leaves it with a single child, that child becomes the new root, and the tree shrinks
by one level, again everywhere at once.

Here is a borrow and then a merge, capacity 4 (minimum 2 keys per leaf):

```text
before:            [30 | 60]
             /         |          \
       [10 20]     [30 40 50]    [60 70]

delete 20 ->  [10] underflows; right sibling has 3 > 2 keys, so BORROW 30:
                   [40 | 60]
             /         |          \
       [10 30]      [40 50]      [60 70]       separator 30 -> 40

delete 50 ->  [40] underflows; left has 2, right has 2: no spare, so MERGE with left:
                     [60]
                /           \
        [10 30 40]        [60 70]               separator 40 removed from the parent
```

Many production systems simplify this. Merging is expensive, can cascade, and must be undone
if the next operation inserts into the same spot, so some engines merge only when a node is
nearly empty, and PostgreSQL's B-tree only removes a page once it is completely empty. A
table that has many rows deleted can therefore leave a sparse, bloated index, which is
one reason databases offer commands such as `REINDEX` and `VACUUM`. You will implement
borrowing and merging yourself in the exercises.

## Bulk loading, fill factor and the right-most split

Building an index on an existing table by inserting one key at a time is wasteful: every
insert descends the tree, and the tree ends up about 70% full. **Bulk loading** instead
sorts the keys (an external sort, lesson 4), packs them into leaves left to right, and builds
each internal level from the level below, as you did in data-260. It writes each page
exactly once, sequentially.

How full should the packed leaves be? A **fill factor** of 100% gives the smallest, shallowest
tree and the fastest scans, which is ideal for a table that is never modified. But the very
next insert into a full leaf splits it. For a table that keeps changing, leaving slack (say
70–90%) means most inserts find room without splitting. PostgreSQL's
`CREATE INDEX ... WITH (fillfactor = 90)` sets exactly this, and 90 is its default for
B-tree indexes.

Ascending inserts are the common case, not a curiosity: auto-incrementing ids and
timestamps always arrive in increasing order. The naive half-and-half split wastes half of
every leaf. Engines special-case it with the **right-most split**: when the key goes past the
end of the right-most leaf, leave the full leaf alone and start a new leaf with just the new
key. SQLite (whose source calls it "quick balance") and InnoDB both do this, and SQLite also
redistributes keys across three siblings during a normal split rather than two. You can see
the effect in a real engine:

```python run
import sqlite3, random

def build(order, n=20_000):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE kv (k INTEGER PRIMARY KEY, v TEXT) WITHOUT ROWID")
    keys = list(range(n))
    if order == "random":
        random.seed(7)
        random.shuffle(keys)
    with conn:
        conn.executemany("INSERT INTO kv VALUES (?, ?)", ((k, "x" * 40) for k in keys))
    before = conn.execute("PRAGMA page_count").fetchone()[0]
    conn.execute("VACUUM")                      # rebuild the file, packing every page
    after = conn.execute("PRAGMA page_count").fetchone()[0]
    return before, after

for order in ("ascending", "random"):
    before, after = build(order)
    print(f"{order:9s}: {before} pages as built, {after} after VACUUM "
          f"-> about {after / before:.0%} full")
```

`WITHOUT ROWID` makes SQLite store the table in a B+ tree keyed directly on `k`, so the page
count measures that tree. SQLite's smarter balancing keeps both orders near 85–90% full, far
better than our naive 50% and 70%; `VACUUM` rebuilds the database packed tight.

## Inside real B+ trees

The algorithm above is the skeleton. Production trees add several layers of engineering.

**Nodes are slotted pages.** Keys vary in length (think of an index on `email`), so a node is
laid out exactly like the slotted page of lesson 1, with sorted order kept in the *slot array*:
inserting a key in the middle shifts a few 2-byte slots, not the keys themselves. A binary
search over the slots finds a key in $O(\log c)$ comparisons. "Full" means "out of bytes",
not "has $c$ keys", so capacity varies from node to node.

**Key compression.** Neighbouring keys in a leaf share long prefixes
(`customer/000123/…`, `customer/000124/…`), so engines store the common **prefix** once per
node. In internal nodes, a separator need not be a real key at all, only something between
the last key on the left and the first on the right: to separate `"Peterson"` from `"Petrov"`,
the separator `"Petr"` is enough. This **suffix truncation** shrinks separators, which raises
fan-out and can remove a whole level from the tree.

**Duplicate keys.** A secondary index on `city` has millions of entries for `'London'`.
Engines make every entry unique by appending the RID (or primary key) to the key, so
`('London', page 17, slot 3)` sorts in a definite place and can be found and deleted exactly.

**Clustered and secondary indexes.** In a **clustered** (index-organised) table, as in SQLite
and InnoDB, the leaves of the primary-key tree hold the rows themselves. A **secondary index**
then stores the primary key, so a lookup through it descends two trees. In a heap-file engine
such as PostgreSQL every index stores RIDs and points into the heap.

**Concurrency.** Many threads use one tree. To stop a reader from following a pointer into a
node that another thread is halfway through splitting, each node has a short-term
**latch** (a lightweight reader-writer lock held for microseconds; not the same as the
transaction *locks* of lesson 6). The classic protocol is **latch crabbing**: like a crab,
you grab the child's latch before letting go of the parent's. A writer may release all latches
above a node that is **safe**, meaning it cannot split (it is not full) on this insert, so
writers hold several latches only near the leaves. An optimistic variant assumes no split,
takes read latches down the tree and a write latch only on the leaf, and restarts in the rare
case that a split is needed. The **B-link tree** of Lehman and Yao (1981) goes further: each
node gets a right-link and a "high key", so a reader that arrives at a node just after it
split can notice that its key is now too big and simply move right, and splits never need to
hold the parent and child at once.

:::warning Common mistakes
- **Pushing up from a leaf, or copying up from an internal node.** A leaf split *copies* the
  separator (the data must stay in the leaf); an internal split *pushes* it (separators are
  only guides). Mixing them up loses data or duplicates separators.
- **Using the wrong `bisect` when descending.** With the convention "keys equal to a separator
  go right", descend with `bisect_right`. Using `bisect_left` sends a search for a key equal to
  the separator into the wrong child, where it is never found.
- **Forgetting the leaf chain on a split.** The new right leaf must take over the old leaf's
  `next` pointer, and the old leaf must point to the new one. Otherwise range scans silently
  skip or stop early.
- **Thinking separators must be existing keys.** After deletions, or with suffix truncation,
  a separator may be a value that is in no leaf. Only the bounds matter.
- **Assuming the tree splits at exactly $c$ keys.** Real nodes split when they run out of
  *bytes*; with variable-length keys, the number of keys per node varies.
- **Rebuilding indexes "for speed" by reflex.** A freshly packed index with fill factor 100%
  will split on the first wave of inserts. Packing helps read-only data most.
:::

:::quiz Quick check
- q: "A leaf of capacity 4 holding `[12 15 18 21]` receives key 16. With this lesson's split (`mid = len(keys) // 2`), what happens?"
  options: ["`16` is pushed up and kept in neither leaf", "`16` is copied up; the leaves are `[12 15]` and `[16 18 21]`", "`18` is copied up; the leaves are `[12 15 16]` and `[18 21]`", "`18` is pushed up; the leaves are `[12 15 16]` and `[21]`"]
  answer: B
  solution: |
    1. After inserting, the leaf holds 5 keys: `[12 15 16 18 21]`, one more than its capacity, so it splits.
    2. `mid = 5 // 2 = 2`: the left leaf keeps `[12 15]` and the right leaf gets `[16 18 21]`.
    3. A leaf split copies the right leaf's first key, `16`, up to the parent: **B**.
    4. A is wrong because leaf splits copy rather than push (16 is data and must stay in a leaf). C is what the *other* common convention, `mid = (len + 1) // 2`, gives; both conventions are valid, which is why you should always say which one you use. D pushes up from a leaf and loses the key 18.
- q: "Why does a B+ tree grow in height only at the root?"
  options: ["Because only the root may hold more than c keys", "Because a split adds a node beside the old one at the same level, and only a root split adds a new level, which lengthens every root-to-leaf path at once", "Because leaves are linked", "Because deletions shrink the tree from the leaves"]
  answer: B
  solution: |
    1. A leaf or internal split creates a sibling at the same depth, so no path gets longer.
    2. When the root itself splits, a new root is placed above it: every path gains one node at the same time.
    3. So all leaves stay at the same depth: **B**. A is false (no node may exceed c keys after an operation); C and D do not explain growth.
- q: "Which statements about fill factor are true? Select all that apply."
  type: multi
  options: ["A 100% fill factor gives the fewest pages for a read-only table", "A lower fill factor leaves room so that later inserts split less often", "Random inserts leave nodes about 69% full on average", "A lower fill factor always makes lookups faster"]
  answer: [A, B, C]
  solution: |
    1. A: packed nodes mean fewest leaves and possibly fewer levels. True.
    2. B: slack absorbs inserts without splitting. True.
    3. C: Yao's result, about ln 2. True.
    4. D: false: emptier nodes mean more pages, so scans read more and the tree may be taller.
- q: "In latch crabbing, when may an inserting thread release the latches it holds on the ancestors of a node?"
  options: ["Never before the insert finishes", "As soon as it reaches a node that is safe, that is, one that will not split on this insert", "As soon as it reaches any internal node", "Only after the transaction commits"]
  answer: B
  solution: |
    1. A split can propagate upwards only through full nodes.
    2. If the current node is not full, a split below it stops there, so nothing above it can change.
    3. So the ancestors' latches can be released: **B**. D confuses latches with transaction locks, which are held until commit under strict 2PL.
:::

## Exercises

:::exercise [easy] The minimum height
Write `min_height(n, leaf_cap, fanout)` returning the smallest height $h$ (counting the leaf
level, so a single leaf has height 1) of a B+ tree that can hold `n` keys, when each leaf holds
at most `leaf_cap` keys and each internal node has at most `fanout` children. For `n = 0`
return 1.

```python starter
def min_height(n, leaf_cap, fanout):
    pass
```

```python tests
assert min_height(0, 100, 100) == 1
assert min_height(100, 100, 100) == 1
assert min_height(101, 100, 100) == 2
assert min_height(10_000, 100, 100) == 2
assert min_height(10_001, 100, 100) == 3
assert min_height(10**9, 455, 512) == 4
assert min_height(10**9, 318, 358) == 4
```

:::solution
```python
def min_height(n, leaf_cap, fanout):
    h, capacity = 1, leaf_cap
    while capacity < n:
        capacity *= fanout
        h += 1
    return h
```
A height-1 tree is one leaf holding `leaf_cap` keys; each extra level multiplies the number
of leaves by `fanout`. We grow the height until the capacity $\text{leaf\_cap} \times
\text{fanout}^{h-1}$ reaches `n`. Using integers avoids the rounding errors that
`math.log` can give exactly at powers of the fan-out.
:::
:::

:::exercise [easy] Copy up or push up
Write `split_leaf(keys)` and `split_internal(keys)`. Each receives the sorted keys of an
overflowing node (length at least 2 for leaves, 3 for internal nodes) and splits at
`mid = len(keys) // 2`. `split_leaf` returns `(left, separator, right)` where the separator is
copied up; `split_internal` returns `(left, separator, right)` where it is pushed up.

```python starter
def split_leaf(keys):
    pass

def split_internal(keys):
    pass
```

```python tests
assert split_leaf([10, 20, 30, 40]) == ([10, 20], 30, [30, 40])
assert split_leaf([12, 15, 16, 18, 21]) == ([12, 15], 16, [16, 18, 21])
assert split_internal([25, 30, 50, 70]) == ([25, 30], 50, [70])
assert split_internal([1, 2, 3, 4, 5]) == ([1, 2], 3, [4, 5])
assert split_leaf(["a", "b"]) == (["a"], "b", ["b"])
```

:::solution
```python
def split_leaf(keys):
    mid = len(keys) // 2
    return keys[:mid], keys[mid], keys[mid:]

def split_internal(keys):
    mid = len(keys) // 2
    return keys[:mid], keys[mid], keys[mid + 1:]
```
The only difference is whether `keys[mid]` stays in the right half. In a leaf it must, because
it is real data; the parent receives a copy. In an internal node it is only a guide, and its
two halves already separate correctly around it, so it moves up and appears once.
:::
:::

:::exercise [medium] A range scan that stops early
Trees here are dicts: an internal node is `{"leaf": False, "keys": [...], "kids": [...]}` and a
leaf is `{"leaf": True, "keys": [...], "vals": [...], "next": leaf or None}`. Write
`range_scan(root, lo, hi)` returning `(results, leaves_read)`, where `results` is the list of
`(key, value)` with `lo <= key <= hi` in key order and `leaves_read` is the number of leaves
whose keys you examined. Descend once to the first relevant leaf, then follow `next` links,
and stop as soon as you see a key above `hi`.

```python starter
import bisect

def range_scan(root, lo, hi):
    pass
```

```python tests
def build(pairs, cap):
    leaves = []
    for i in range(0, len(pairs), cap):
        ch = pairs[i:i + cap]
        leaves.append({"leaf": True, "keys": [k for k, _ in ch], "vals": [v for _, v in ch], "next": None, "min": ch[0][0]})
    for a, b in zip(leaves, leaves[1:]):
        a["next"] = b
    level = leaves
    while len(level) > 1:
        up = []
        for i in range(0, len(level), cap + 1):
            kids = level[i:i + cap + 1]
            up.append({"leaf": False, "kids": kids, "keys": [k["min"] for k in kids[1:]], "min": kids[0]["min"]})
        level = up
    return level[0]

root = build([(k, k * k) for k in range(0, 100, 2)], cap=4)     # keys 0, 2, ..., 98
res, n = range_scan(root, 10, 20)
assert res == [(10, 100), (12, 144), (14, 196), (16, 256), (18, 324), (20, 400)], res
assert n == 2, f"keys 10..20 lie in leaves [8 10 12 14] and [16 18 20 22]: read 2 leaves, got {n}"
res, n = range_scan(root, 11, 11)
assert res == [] and n == 1
res, n = range_scan(root, -5, 3)
assert res == [(0, 0), (2, 4)] and n == 1
res, n = range_scan(root, 95, 1000)
assert res == [(96, 9216), (98, 9604)] and n == 2, "95 belongs before separator 96, so the scan starts one leaf early"
res, n = range_scan(root, 0, 98)
assert len(res) == 50 and n == 13
```

:::hint
Descend with `bisect.bisect_right(node["keys"], lo)`. In the leaf loop, return as soon as a key
exceeds `hi`; count a leaf when you start examining it.
:::

:::solution
```python
import bisect

def range_scan(root, lo, hi):
    node = root
    while not node["leaf"]:
        node = node["kids"][bisect.bisect_right(node["keys"], lo)]
    results, leaves_read = [], 0
    while node is not None:
        leaves_read += 1
        for k, v in zip(node["keys"], node["vals"]):
            if k > hi:
                return results, leaves_read
            if k >= lo:
                results.append((k, v))
        node = node["next"]
    return results, leaves_read
```
The descent costs one node per level and lands in the leaf that would contain `lo`. After
that the scan reads only leaves that overlap `[lo, hi]`, and it stops at the first key above
`hi`. With four keys per leaf the leaves are `[0 2 4 6] [8 10 12 14] [16 18 20 22] …`, so the
range `10..20` reads exactly two leaves: the second one also reveals `22`, which ends the scan
without touching a third. In general a range scan costs the height, plus the leaves holding
matches, plus at most one extra leaf, which is why B+ trees are so good at `BETWEEN`.
:::
:::

:::exercise [medium] Check the invariants
Using the same dict format, write `is_valid(root, cap)` that returns `True` only if all of
these hold: keys in every node strictly increasing; every internal node has `len(keys) + 1`
children; every key in child `i` lies between the separators around it (`keys[i-1] <= x <
keys[i]`); all leaves at the same depth; every non-root leaf has between `ceil(cap/2)` and
`cap` keys and every non-root internal node between `ceil((cap+1)/2)` and `cap + 1` children;
the root has at most `cap` keys; and following `next` from the left-most leaf visits exactly
the leaves in left-to-right order.

```python starter
import math

def is_valid(root, cap):
    pass
```

```python tests
def L(*ks):
    return {"leaf": True, "keys": list(ks), "vals": list(ks), "next": None}
def I(keys, kids):
    return {"leaf": False, "keys": keys, "kids": kids}
def chain(*leaves):
    for a, b in zip(leaves, leaves[1:]):
        a["next"] = b

a, b, c = L(10, 20), L(30, 40, 50), L(60, 70)
chain(a, b, c)
assert is_valid(I([30, 60], [a, b, c]), 4) is True
assert is_valid(L(), 4) is True, "an empty root leaf is valid"
assert is_valid(L(5), 4) is True, "the root may be under-full"

a, b, c = L(10, 20), L(30, 40, 50), L(60, 70)
chain(a, b)                                 # chain broken
assert is_valid(I([30, 60], [a, b, c]), 4) is False

a, b, c = L(10, 20), L(30, 40, 65), L(60, 70)
chain(a, b, c)                              # 65 is in the wrong child
assert is_valid(I([30, 60], [a, b, c]), 4) is False

a, b, c = L(10), L(30, 40, 50), L(60, 70)
chain(a, b, c)                              # under-full leaf
assert is_valid(I([30, 60], [a, b, c]), 4) is False

a, b, c, d = L(10, 20), L(30, 40), L(50, 60), L(70, 80)
chain(a, b, c, d)
assert is_valid(I([50], [I([30], [a, b]), I([70], [c, d])]), 3) is True
assert is_valid(I([50], [I([30], [a, b]), c]), 3) is False, "leaves at different depths"

a, b = L(20, 10), L(30, 40)
chain(a, b)
assert is_valid(I([30], [a, b]), 4) is False, "keys out of order"
```

:::hint
Write a recursive helper `check(node, low, high, depth)` that returns the depth of the leaves
below `node` (or raises/returns a flag on failure) and appends each leaf to a list in
left-to-right order. Then compare that list with the list you get by following `next`.
:::

:::solution
```python
import math

def is_valid(root, cap):
    leaves = []

    def check(node, low, high, is_root):
        keys = node["keys"]
        if any(a >= b for a, b in zip(keys, keys[1:])):
            return None
        if any((low is not None and k < low) or (high is not None and k >= high) for k in keys):
            return None
        if node["leaf"]:
            if not is_root and not (math.ceil(cap / 2) <= len(keys) <= cap):
                return None
            if is_root and len(keys) > cap:
                return None
            leaves.append(node)
            return 1
        kids = node["kids"]
        if len(kids) != len(keys) + 1:
            return None
        if not is_root and not (math.ceil((cap + 1) / 2) <= len(kids) <= cap + 1):
            return None
        if is_root and len(keys) > cap:
            return None
        bounds = [low] + keys + [high]
        depths = set()
        for i, kid in enumerate(kids):
            d = check(kid, bounds[i], bounds[i + 1], False)
            if d is None:
                return None
            depths.add(d)
        return depths.pop() + 1 if len(depths) == 1 else None

    if check(root, None, None, True) is None:
        return False
    node, walked = leaves[0], []
    while node is not None and len(walked) <= len(leaves):
        walked.append(node)
        node = node["next"]
    return len(walked) == len(leaves) and all(x is y for x, y in zip(walked, leaves))
```
The helper carries the bounds a subtree must respect (from the separators of all its
ancestors, not just its parent: a key can be in the right place relative to its parent but
wrong relative to its grandparent). It returns the leaf depth, so different depths among
siblings are caught. Collecting the leaves during the recursion gives the true left-to-right
order to compare with the `next` chain, compared by identity (`is`) since two leaves can have
equal contents. Checkers like this are how real B-tree code is tested: run random operations,
then assert the invariants after each one.
:::
:::

:::exercise [hard] The right-most split
Ascending inserts leave our tree half full. Change the leaf split in the `BPlusTree` class from
this lesson so that when the new key is the largest key in a leaf that has **no `next`
leaf** (the right-most leaf), the full leaf keeps its first `cap` keys and the new right leaf
gets only the new key. Every other split stays half and half. Write the class as
`FastAppendTree`.

```python starter
import bisect

class Leaf:
    def __init__(self, keys=None, vals=None):
        self.keys, self.vals, self.next = keys or [], vals or [], None

class Internal:
    def __init__(self, keys, kids):
        self.keys, self.kids = keys, kids

class FastAppendTree:
    def __init__(self, cap=4):
        self.cap = cap
        self.root = Leaf()

    def search(self, key):
        node = self.root
        while isinstance(node, Internal):
            node = node.kids[bisect.bisect_right(node.keys, key)]
        i = bisect.bisect_left(node.keys, key)
        return node.vals[i] if i < len(node.keys) and node.keys[i] == key else None

    def insert(self, key, val):
        split = self._insert(self.root, key, val)
        if split:
            sep, right = split
            self.root = Internal([sep], [self.root, right])

    def _insert(self, node, key, val):
        if isinstance(node, Leaf):
            i = bisect.bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.vals[i] = val
                return None
            node.keys.insert(i, key)
            node.vals.insert(i, val)
            if len(node.keys) <= self.cap:
                return None
            mid = len(node.keys) // 2          # change the choice of mid here
            right = Leaf(node.keys[mid:], node.vals[mid:])
            node.keys, node.vals = node.keys[:mid], node.vals[:mid]
            right.next, node.next = node.next, right
            return right.keys[0], right
        i = bisect.bisect_right(node.keys, key)
        split = self._insert(node.kids[i], key, val)
        if split is None:
            return None
        sep, new_kid = split
        node.keys.insert(i, sep)
        node.kids.insert(i + 1, new_kid)
        if len(node.keys) <= self.cap:
            return None
        mid = len(node.keys) // 2
        up = node.keys[mid]
        right = Internal(node.keys[mid + 1:], node.kids[mid + 1:])
        node.keys, node.kids = node.keys[:mid], node.kids[:mid + 1]
        return up, right

    def leaf_fill(self):
        node = self.root
        while isinstance(node, Internal):
            node = node.kids[0]
        leaves = keys = 0
        while node:
            leaves, keys, node = leaves + 1, keys + len(node.keys), node.next
        return keys / (leaves * self.cap)
```

```python tests
import random
t = FastAppendTree(cap=8)
for k in range(1, 10_001):
    t.insert(k, -k)
assert all(t.search(k) == -k for k in range(1, 10_001))
assert t.leaf_fill() > 0.99, f"ascending inserts should pack leaves, fill = {t.leaf_fill():.3f}"
t2 = FastAppendTree(cap=8)
keys = list(range(5000)); random.seed(3); random.shuffle(keys)
for k in keys:
    t2.insert(k, str(k))
assert all(t2.search(k) == str(k) for k in range(5000)), "random inserts must still work"
assert 0.6 < t2.leaf_fill() < 0.8, f"random inserts are unaffected, fill = {t2.leaf_fill():.3f}"
t3 = FastAppendTree(cap=4)
for k in [10, 20, 30, 40, 50]:
    t3.insert(k, k)
assert t3.root.keys == [50], "appending 50 to the full right-most leaf [10 20 30 40] starts a new leaf [50]"
t3.insert(5, 5)
assert t3.root.keys == [20, 50], "5 lands in a leaf that is not right-most: an ordinary half-and-half split"
assert [t3.search(k) for k in (5, 10, 20, 30, 40, 50)] == [5, 10, 20, 30, 40, 50]
```

:::hint
The condition is `node.next is None and i == len(node.keys) - 1` (checked after inserting the
key at position `i`). In that case use `mid = self.cap`. Should internal nodes get the same
treatment? Try it and measure; this exercise only requires leaves.
:::

:::solution
```python
import bisect

class Leaf:
    def __init__(self, keys=None, vals=None):
        self.keys, self.vals, self.next = keys or [], vals or [], None

class Internal:
    def __init__(self, keys, kids):
        self.keys, self.kids = keys, kids

class FastAppendTree:
    def __init__(self, cap=4):
        self.cap = cap
        self.root = Leaf()

    def search(self, key):
        node = self.root
        while isinstance(node, Internal):
            node = node.kids[bisect.bisect_right(node.keys, key)]
        i = bisect.bisect_left(node.keys, key)
        return node.vals[i] if i < len(node.keys) and node.keys[i] == key else None

    def insert(self, key, val):
        split = self._insert(self.root, key, val)
        if split:
            sep, right = split
            self.root = Internal([sep], [self.root, right])

    def _insert(self, node, key, val):
        if isinstance(node, Leaf):
            i = bisect.bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.vals[i] = val
                return None
            node.keys.insert(i, key)
            node.vals.insert(i, val)
            if len(node.keys) <= self.cap:
                return None
            if node.next is None and i == len(node.keys) - 1:
                mid = self.cap                     # append: keep the full leaf full
            else:
                mid = len(node.keys) // 2
            right = Leaf(node.keys[mid:], node.vals[mid:])
            node.keys, node.vals = node.keys[:mid], node.vals[:mid]
            right.next, node.next = node.next, right
            return right.keys[0], right
        i = bisect.bisect_right(node.keys, key)
        split = self._insert(node.kids[i], key, val)
        if split is None:
            return None
        sep, new_kid = split
        node.keys.insert(i, sep)
        node.kids.insert(i + 1, new_kid)
        if len(node.keys) <= self.cap:
            return None
        mid = len(node.keys) // 2
        up = node.keys[mid]
        right = Internal(node.keys[mid + 1:], node.kids[mid + 1:])
        node.keys, node.kids = node.keys[:mid], node.kids[:mid + 1]
        return up, right

    def leaf_fill(self):
        node = self.root
        while isinstance(node, Internal):
            node = node.kids[0]
        leaves = keys = 0
        while node:
            leaves, keys, node = leaves + 1, keys + len(node.keys), node.next
        return keys / (leaves * self.cap)
```
When the new key lands at the very end of the right-most leaf, a half-and-half split would
strand half a leaf that no future key will ever reach, because all future keys are larger.
Putting only the new key in the new leaf leaves every earlier leaf completely full. The new
right leaf holds a single key, which temporarily breaks the half-full rule for that one leaf;
it fills up with the very next inserts, and engines accept it. Random inserts almost never
hit the condition, so their behaviour is unchanged. Applying the same idea to internal nodes
packs them too and can save a level; SQLite's quick balance is exactly this optimisation for
its table trees.
:::
:::

:::exercise [hard] Delete with borrow and merge
Implement deletion for a **two-level** tree in the dict format (an internal root whose
children are all leaves; leaves have `"keys"` only, no values or links). Write
`delete(root, key, cap)` which removes `key` (if present) and returns the root (which may now
be a leaf). If the leaf drops below `ceil(cap/2)` keys:

1. if its **left** sibling has more than the minimum, move the left sibling's last key into the
   leaf and set the separator between them to the leaf's new first key;
2. else if its **right** sibling has more than the minimum, move the right sibling's first key
   into the leaf and set the separator between them to the right sibling's new first key;
3. else merge: into the left sibling if there is one (removing the separator before the leaf),
   otherwise absorb the right sibling (removing the separator after the leaf).

If the root is left with one child, return that child.

```python starter
import bisect, math

def delete(root, key, cap):
    pass
```

```python tests
def L(*ks): return {"leaf": True, "keys": list(ks)}
def I(keys, kids): return {"leaf": False, "keys": keys, "kids": kids}
def shape(n):
    return n["keys"] if n["leaf"] else (n["keys"], [shape(k) for k in n["kids"]])

r = I([30, 60], [L(10, 20), L(30, 40, 50), L(60, 70)])
r = delete(r, 20, 4)              # borrow from the right
assert shape(r) == ([40, 60], [[10, 30], [40, 50], [60, 70]]), shape(r)
r = delete(r, 50, 4)              # merge into the left sibling
assert shape(r) == ([60], [[10, 30, 40], [60, 70]]), shape(r)
r = delete(r, 99, 4)              # absent: nothing changes
assert shape(r) == ([60], [[10, 30, 40], [60, 70]])
r = delete(r, 70, 4)              # borrow from the left
assert shape(r) == ([40], [[10, 30], [40, 60]]), shape(r)
r = delete(r, 10, 4)              # merge; root left with one child
assert shape(r) == [30, 40, 60], shape(r)
r2 = I([30], [L(10, 20), L(30, 40)])
r2 = delete(r2, 10, 4)            # left-most leaf: no left sibling, right has no spare -> absorb right
assert shape(r2) == [20, 30, 40], shape(r2)
r3 = I([20, 40], [L(5, 10), L(20, 30), L(40, 50, 55)])
r3 = delete(r3, 30, 4)            # left has no spare, right has a spare -> borrow right
assert shape(r3) == ([20, 50], [[5, 10], [20, 40], [50, 55]]), shape(r3)
```

:::hint
Find the child index with `i = bisect.bisect_right(root["keys"], key)`. The separator *before*
child `i` is `root["keys"][i - 1]` and the one *after* it is `root["keys"][i]`. When merging into
the left sibling, delete `root["keys"][i - 1]` and `root["kids"][i]`; when absorbing the right
sibling, delete `root["keys"][i]` and `root["kids"][i + 1]`.
:::

:::solution
```python
import bisect, math

def delete(root, key, cap):
    i = bisect.bisect_right(root["keys"], key)
    leaf = root["kids"][i]
    if key not in leaf["keys"]:
        return root
    leaf["keys"].remove(key)
    minimum = math.ceil(cap / 2)
    if len(leaf["keys"]) >= minimum:
        return root
    kids, seps = root["kids"], root["keys"]
    left = kids[i - 1] if i > 0 else None
    right = kids[i + 1] if i + 1 < len(kids) else None
    if left is not None and len(left["keys"]) > minimum:
        leaf["keys"].insert(0, left["keys"].pop())
        seps[i - 1] = leaf["keys"][0]
    elif right is not None and len(right["keys"]) > minimum:
        leaf["keys"].append(right["keys"].pop(0))
        seps[i] = right["keys"][0]
    elif left is not None:
        left["keys"].extend(leaf["keys"])
        del seps[i - 1]
        del kids[i]
    else:
        leaf["keys"].extend(right["keys"])
        del seps[i]
        del kids[i + 1]
    return kids[0] if len(kids) == 1 else root
```
Borrowing keeps both leaves at or above the minimum, and the separator must move to stay a
correct bound: after borrowing from the left, the leaf's new first key is smaller than the
old separator, so the separator drops to it; after borrowing from the right, the right
sibling's first key increased, so its separator rises. Merging is only chosen when both
neighbours are at the minimum, so the merged leaf holds at most
$(\lceil c/2\rceil - 1) + \lceil c/2\rceil \le c$ keys and fits. Removing a separator from the
root is safe here because the root may hold any number of keys; in a taller tree the parent
could underflow and you would repeat the same borrow-or-merge step one level up, with keys
rotating through the grandparent.
:::
:::

:::summary
- A B+ tree keeps keys sorted in page-sized nodes; internal nodes hold **separators**, all data lives in **linked leaves**, all leaves are at the same depth and non-root nodes are at least half full. Height is $\Theta(\log_c N)$: three or four levels for a billion keys.
- **Insert**: put the key in its leaf; an overflowing leaf splits and **copies up** its right half's first key; an overflowing internal node splits and **pushes up** its middle key; only a root split adds a level.
- **Delete**: an underflowing node **borrows** from a sibling (moving the separator) or **merges** with it (removing the separator), possibly cascading; many engines merge lazily.
- Random inserts leave nodes about 69% full ($\ln 2$); ascending inserts leave naive trees 50% full, which the **right-most split** fixes. **Bulk loading** with a chosen **fill factor** builds a packed tree in one sequential pass.
- Real nodes are **slotted pages** with **prefix compression** and **suffix-truncated** separators; duplicates are made unique by appending the RID; clustered tables keep rows in the leaves.
- Threads share a tree using short **latches** with **latch crabbing**, optimistic descent or **B-link** right-links.
:::
