---
title: "Indexes"
minutes: 90
objectives:
  - "Explain why a query without an index must scan the whole table, and estimate the cost in page reads"
  - "Describe how a B+ tree index finds a key or a range in a few page reads, and compute its height"
  - "Create indexes in SQL and read `EXPLAIN QUERY PLAN` to see whether they are used"
  - "Apply the leftmost-prefix rule, covering indexes and expression indexes, and recognise queries an index cannot help"
  - "Explain how a buffer pool caches pages, and weigh the costs of an index against its benefits"
---

A hospital's patient table has 50 million rows. A nurse types a patient number and the
record appears before she lifts her finger from the key. Without help, the database would
have to read every one of those 50 million rows to find the one she wants: at a few
hundred megabytes per second, that is many seconds per lookup, for every nurse, all day.
With an **index**, the same lookup reads four or five small blocks of the disk. The
difference, a factor of a million, is why indexes are the first thing a database engineer
reaches for when a system is slow, and why understanding them separates people who use
databases from people who can make them fast.

## The cost of looking

A database stores a table on disk in fixed-size blocks called **pages** (SQLite's default
is 4,096 bytes; PostgreSQL uses 8,192). Reading a page from disk is far slower than
anything the processor does with it, so database people measure the cost of a query in
**page reads**, not in comparisons.

If rows are about 100 bytes, a 4 KB page holds about 40 of them, and a table of a million
rows fills 25,000 pages. To answer `WHERE patient_no = 81723` without any help, the
database must read every page, because the matching row could be anywhere. That is a
**full table scan**: cost proportional to the size of the table, whatever the size of the
answer.

The fix is the idea behind every index you know, from the index at the back of a book to a
phone book: keep a separate structure, **sorted by the search key**, that says where each
row is. Sorted order lets you find a key by repeatedly halving the search space. The
next box compares the two in page reads, for a million rows stored 40 to a page:

```python run
import math

rows, per_page = 1_000_000, 40
pages = math.ceil(rows / per_page)
print(f"Table: {rows:,} rows in {pages:,} pages")
print(f"Full scan reads every page:            {pages:,} page reads")

# Binary search over a sorted file of the same pages
print(f"Binary search over sorted pages:       {math.ceil(math.log2(pages))} page reads")

# A B+ tree whose nodes are pages holding ~200 keys each (explained below)
fanout = 200
height = 1
while fanout ** height < rows:
    height += 1
print(f"B+ tree with fan-out {fanout}:              {height} page reads (+1 for the row itself)")
```

Binary search is already a huge improvement, but it jumps all over the file: 15 random
page reads. A **B+ tree** does better still by making each step choose among hundreds of
branches instead of two.

## B+ trees

A **B-tree**, invented by Rudolf Bayer and Edward McCreight in 1970, is a search tree whose
nodes are whole pages. Because a page holds hundreds of keys, each node has hundreds of
children, and the tree is extremely short and wide. Nearly every relational database uses
the variant called a **B+ tree**:

* **Leaf nodes** hold the keys in sorted order, each with a pointer to its row (or, in some
  designs, the row itself). The leaves are linked left to right, like a linked list.
* **Internal nodes** hold only **separator keys** and pointers to children. A separator
  says "keys smaller than me are to the left, keys at least as large are to the right".
* All leaves are at the same depth, so every lookup costs the same.
* Each node (except the root) is kept at least half full.

```text
                         [ 40 | 80 ]                    root (internal)
               /              |              \
      [ 10 | 25 ]        [ 50 | 65 ]        [ 90 ]      internal
      /   |    \          /   |   \          /   \
 [3 7]→[10 18]→[25 31]→[40 44]→[50 61]→[65 72]→[80 85]→[90 97]   leaves, linked
```

To **find** key 61: at the root, 61 is between 40 and 80, so take the middle child; there,
61 is between 50 and 65, so take the middle child; the leaf `[50 61]` contains it. Three
nodes, three page reads. To find a **range**, say 44 to 72, find 44, then walk right along
the linked leaves until a key exceeds 72. That walk is why B+ trees handle `BETWEEN`,
`<`, `>` and `ORDER BY` so well, and why a hash table, which scatters keys randomly, cannot.

The number of nodes visited is the **height** $h$. With fan-out $f$ (children per node) a
tree of height $h$ reaches $f^h$ leaves' worth of keys, so

$$ h \approx \lceil \log_f N \rceil. $$

With $f = 500$, four levels address $500^4 = 6.25 \times 10^{10}$ keys: four page reads find
any row in a table of tens of billions. In practice the root and the second level are
read so often that they stay in memory, so a lookup usually touches the disk only once or
twice.

When a key is **inserted**, it goes into its leaf. If the leaf overflows, it **splits**
into two half-full leaves, and a new separator is inserted into the parent; if the parent
overflows it splits too, and so on up. Only when the root splits does the tree grow taller,
which is how it stays balanced without ever needing to be rebuilt. Deletion is the mirror
image, merging nodes that become less than half full.

Here is a small B+ tree in Python, built from sorted keys in one go (**bulk loading**, which
is how databases build an index on an existing table). It counts the nodes each search
visits:

```python run
import bisect

def bulk_load(pairs, fanout):
    """Build a B+ tree from (key, value) pairs sorted by key."""
    leaves = []
    for i in range(0, len(pairs), fanout):
        chunk = pairs[i:i + fanout]
        leaves.append({"leaf": True, "keys": [k for k, _ in chunk],
                       "vals": [v for _, v in chunk], "next": None,
                       "min": chunk[0][0]})
    for a, b in zip(leaves, leaves[1:]):
        a["next"] = b                                  # link the leaves
    level = leaves
    while len(level) > 1:                              # build internal levels upwards
        parents = []
        for i in range(0, len(level), fanout):
            kids = level[i:i + fanout]
            parents.append({"leaf": False, "kids": kids, "min": kids[0]["min"],
                            "keys": [k["min"] for k in kids[1:]]})   # separators
        level = parents
    return level[0]

def search(root, key):
    node, visits = root, 1
    while not node["leaf"]:
        node = node["kids"][bisect.bisect_right(node["keys"], key)]
        visits += 1
    i = bisect.bisect_left(node["keys"], key)
    found = i < len(node["keys"]) and node["keys"][i] == key
    return (node["vals"][i] if found else None), visits

# 100,000 patients, keyed by patient number (even numbers only), fan-out 50
pairs = [(n, f"patient #{n}") for n in range(0, 200_000, 2)]
root = bulk_load(pairs, fanout=50)
for key in (81_722, 81_723, 0, 199_998):
    print(key, search(root, key))
```

Every search visits 3 nodes: $50^3 = 125{,}000 \ge 100{,}000$. A linear scan would compare up
to 100,000 keys. (The model leaves out the disk, the splitting on insert and the
half-full rule, but the shape and the search are exactly those of the real thing.)

## Indexes in SQL

In SQL you never navigate an index yourself. You **create** it, and the query planner
decides when to use it. Run this set-up box first; it builds 100,000 sensor readings and
20,000 users using a **recursive CTE**, a query that generates the numbers 1, 2, 3, ...
(it may take a second):

```sql run
DROP TABLE IF EXISTS readings;
DROP TABLE IF EXISTS users;
CREATE TABLE readings (id INTEGER PRIMARY KEY, sensor INTEGER NOT NULL,
                       ts INTEGER NOT NULL, value REAL);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 100000)
INSERT INTO readings SELECT i, i % 50, i, (i * 37 % 1000) / 10.0 FROM n;
CREATE TABLE users (user_id INTEGER PRIMARY KEY, email TEXT NOT NULL, name TEXT);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 20000)
INSERT INTO users SELECT i, 'User' || i || '@Example.org', 'Name ' || i FROM n;
SELECT (SELECT COUNT(*) FROM readings) AS readings, (SELECT COUNT(*) FROM users) AS users;
```

`EXPLAIN QUERY PLAN` in front of a query shows the planner's strategy without running the
query. The `detail` column is the part to read:

```sql run
EXPLAIN QUERY PLAN
SELECT * FROM readings WHERE sensor = 7 AND ts BETWEEN 5000 AND 6000;
```

`SCAN readings` means a full table scan. Now create an index on the two columns and ask
again:

```sql run
CREATE INDEX IF NOT EXISTS idx_sensor_ts ON readings(sensor, ts);
EXPLAIN QUERY PLAN
SELECT * FROM readings WHERE sensor = 7 AND ts BETWEEN 5000 AND 6000;
```

`SEARCH readings USING INDEX idx_sensor_ts (sensor=? AND ts>? AND ts<?)` says that the
planner descends the index to the first entry with sensor 7 and `ts` at least 5000, then
walks along the leaves until `ts` passes 6000. The query results are identical either way;
only the speed changes. That is data independence again: you can add or drop indexes
without changing a single query.

Some indexes you get for free:

* In SQLite, the table itself is a B+ tree keyed on the `rowid`, which is the
  `INTEGER PRIMARY KEY` column if there is one. Lookups by `id` already show
  `SEARCH readings USING INTEGER PRIMARY KEY (rowid=?)`.
* Every `UNIQUE` constraint and every other kind of primary key creates an index
  automatically, since checking uniqueness needs a fast lookup.

Foreign key columns, however, are **not** indexed automatically in SQLite or PostgreSQL,
even though joins use them constantly. Indexing them is usually your first job.

### Composite indexes and the leftmost-prefix rule

An index on `(sensor, ts)` is sorted by `sensor` first and, among equal sensors, by `ts`,
like a phone book sorted by surname, then first name. So it helps any query that fixes a
**leftmost prefix** of its columns:

| Condition | Uses `(sensor, ts)`? | Why |
|---|---|---|
| `sensor = 7` | yes | first column fixed |
| `sensor = 7 AND ts > 5000` | yes, fully | equality on the first, range on the next |
| `sensor > 40 AND ts = 5000` | partly | a range on `sensor` scatters the matching `ts` values |
| `ts = 5000` | no | like finding everyone called *Amina* in a phone book sorted by surname |

```sql run
EXPLAIN QUERY PLAN SELECT * FROM readings WHERE ts BETWEEN 5000 AND 6000;
```

The rule for building composite indexes follows: put columns tested with **equality**
first and the column tested with a **range** last.

### Covering indexes and sorting

An index entry holds its key columns plus the row's id. If a query needs only those
columns, the database can answer from the index alone, without visiting the table: a
**covering index**.

```sql run
EXPLAIN QUERY PLAN SELECT ts FROM readings WHERE sensor = 7;
```

An index also delivers rows **in order**, so a matching `ORDER BY` needs no sorting step.
Compare the two plans below: the second needs `USE TEMP B-TREE FOR ORDER BY`, meaning
SQLite must sort the rows itself.

```sql run
EXPLAIN QUERY PLAN SELECT * FROM readings WHERE sensor = 7 ORDER BY ts;
```

```sql run
EXPLAIN QUERY PLAN SELECT * FROM readings WHERE sensor = 7 ORDER BY value;
```

Putting these ideas together is the everyday work of index design:

:::example Designing the index for a dashboard query
**Problem.** A lab dashboard refreshes every few seconds with
`SELECT ts, value FROM readings WHERE sensor = 12 AND ts >= 90000 ORDER BY ts`
(the latest readings of one sensor). Design the best index for it.

**Plan.** Look at how each column is used: equality, range, sorting, or only output.
Order the index columns by the leftmost-prefix rule, and add output columns at the end to
make the index covering.

**Solution.**

1. `sensor` is tested with equality: it goes first.
2. `ts` has a range condition *and* is the sort key. Put it second: within one sensor the
   index is then sorted by `ts`, so the range is one contiguous slice and the rows come
   out already in `ORDER BY ts` order.
3. `value` is only output. Adding it as a third column makes the index **covering**, so
   the table is never touched.
4. Check the plan before and after:

```sql run
EXPLAIN QUERY PLAN
SELECT ts, value FROM readings WHERE sensor = 12 AND ts >= 90000 ORDER BY ts;
```

```sql run
CREATE INDEX IF NOT EXISTS idx_sensor_ts_value ON readings(sensor, ts, value);
EXPLAIN QUERY PLAN
SELECT ts, value FROM readings WHERE sensor = 12 AND ts >= 90000 ORDER BY ts;
```

**Check.** The plan changes from `SEARCH ... USING INDEX idx_sensor_ts` to
`SEARCH ... USING COVERING INDEX idx_sensor_ts_value (sensor=? AND ts>?)`, with no
`TEMP B-TREE` for sorting. The old index on `(sensor, ts)` is now redundant, since it is a
leftmost prefix of the new one, so in a real system you would drop it
(`DROP INDEX idx_sensor_ts`) and save its space and its cost on every insert.
:::

:::example Speeding up a login lookup
**Problem.** A web app logs users in with
`SELECT * FROM users WHERE lower(email) = lower(?)`, so that `Amina@X.org` and
`amina@x.org` match. With 20,000 users it is slow. Make it fast.

**Plan.** Check the plan, add an index, check again.

**Solution.**

1. The plan is a scan:

```sql run
EXPLAIN QUERY PLAN SELECT * FROM users WHERE lower(email) = 'user77@example.org';
```

2. An ordinary index on `email` does not help. The index is sorted by `email`, but the
   query asks about `lower(email)`, a different value whose order the index does not
   know:

```sql run
CREATE INDEX IF NOT EXISTS idx_email ON users(email);
EXPLAIN QUERY PLAN SELECT * FROM users WHERE lower(email) = 'user77@example.org';
```

3. Index the **expression** itself:

```sql run
CREATE INDEX IF NOT EXISTS idx_email_lower ON users(lower(email));
EXPLAIN QUERY PLAN SELECT * FROM users WHERE lower(email) = 'user77@example.org';
```

**Check.** The plan now reads `SEARCH users USING INDEX idx_email_lower (<expr>=?)`. A
cleaner long-term design stores emails already in lower case, with a `CHECK` that enforces
it, so that a plain unique index on `email` works.
:::

## When an index cannot help

The planner can use an index only when the condition matches the index's sort order.
Common ways to defeat it:

* **A function or arithmetic on the column**: `WHERE sensor + 0 = 7`,
  `WHERE lower(email) = ...`, `WHERE substr(date, 1, 4) = '2026'`. Rewrite the condition
  (`date >= '2026-01-01' AND date < '2027-01-01'`) or index the expression.
* **A leading wildcard**: `LIKE '%@example.org'` could match anywhere in the sort order.
  Even `LIKE 'User7%'` scans in SQLite, because SQLite's `LIKE` ignores case while the
  index is case-sensitive; the case-sensitive `GLOB 'User7*'` can use the index.
* **`OR` across different columns**: `WHERE sensor = 7 OR ts = 5` needs an index for
  each side; with one missing, the planner scans.
* **Low selectivity**: if the condition matches a large fraction of the table, following
  the index costs *more* than scanning, as the next box shows.

The **selectivity** of a condition is the fraction of rows it matches. Following an index
costs a few reads to descend, plus roughly one page read per matching row, because the
matching rows are scattered over the table. A scan costs one read per page, but each page
gives 40 rows. So:

```python run
import math

def costs(n_rows, rows_per_page, selectivity, height=3):
    scan = math.ceil(n_rows / rows_per_page)
    index = height + math.ceil(selectivity * n_rows)   # one page per matching row
    return scan, index

n, per_page = 1_000_000, 40
for s in (0.0001, 0.001, 0.01, 0.025, 0.05, 0.2):
    scan, index = costs(n, per_page, s)
    better = "index" if index < scan else "scan"
    print(f"selectivity {s:<7} scan {scan:>7,}   index {index:>9,}   -> {better}")
```

With 40 rows per page, the index wins only while fewer than about 1 row in 40 matches.
Planners estimate selectivity from **statistics** about the data (in SQLite, gathered by
the `ANALYZE` command) and choose accordingly. This is why "add an index" is not always
the answer, and why the planner sometimes ignores one you made.

Indexes also have costs:

* **Space**: each index is another B+ tree, often a large fraction of the table's size.
* **Slower writes**: every `INSERT`, `DELETE`, and `UPDATE` of an indexed column must also
  update every index on the table. A table with ten indexes does eleven B+ tree updates per
  inserted row.

So index the columns your important queries filter, join and sort on, and no more.
The book *Use the Index, Luke!* by Markus Winand is an excellent, practical guide.

Here is the speed difference measured for real, from Python:

```python run
import sqlite3, time

conn = sqlite3.connect(":memory:")
conn.executescript("""
CREATE TABLE readings (id INTEGER PRIMARY KEY, sensor INTEGER, ts INTEGER, value REAL);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 200000)
INSERT INTO readings SELECT i, i % 50, i, (i * 37 % 1000) / 10.0 FROM n;
""")
query = "SELECT COUNT(*), AVG(value) FROM readings WHERE sensor = 7 AND ts BETWEEN 1000 AND 20000"

def timed(label):
    start = time.perf_counter()
    for _ in range(20):
        result = conn.execute(query).fetchone()
    ms = (time.perf_counter() - start) / 20 * 1000
    plan = conn.execute("EXPLAIN QUERY PLAN " + query).fetchall()[0][3]
    print(f"{label:14} {ms:8.3f} ms per query   {plan}")
    return ms, result

t1, r1 = timed("no index:")
conn.execute("CREATE INDEX idx ON readings(sensor, ts)")
t2, r2 = timed("with index:")
print("same answer:", r1 == r2, " speed-up: about", round(t1 / t2), "times")
```

## The buffer pool: keeping hot pages in memory

Reading from disk is slow, so a database keeps recently used pages in a region of memory
called the **buffer pool** (SQLite calls it the *page cache*). Before reading a page from
disk, the database looks in the pool; a **hit** costs nothing, a **miss** costs a disk
read and may force another page out. Which page to throw out is decided by a
**replacement policy**, most commonly **LRU** (least recently used) or a cheap
approximation of it called the *clock* algorithm.

This is why the top levels of a B+ tree are effectively free: they are used by every
lookup, so they never get evicted. It also explains a famous weakness of LRU:

```python run
from collections import OrderedDict

def run(policy, capacity, accesses):
    pool, hits = OrderedDict(), 0
    for page in accesses:
        if page in pool:
            hits += 1
            pool.move_to_end(page)                  # now the most recently used
        else:
            if len(pool) >= capacity:
                if policy == "LRU":
                    pool.popitem(last=False)        # evict the least recently used
                else:                               # "MRU"
                    pool.popitem(last=True)         # evict the most recently used
            pool[page] = True
    return hits

lookups = [0, 1, 0, 2, 0, 1, 0, 3, 0, 1] * 10       # a hot root (0) and some inner pages
print("index lookups, LRU:", run("LRU", 3, lookups), "hits of", len(lookups))

scan = list(range(5)) * 10                          # scanning a 5-page table, 10 times
print("repeated scan, LRU:", run("LRU", 4, scan), "hits of", len(scan))
print("repeated scan, MRU:", run("MRU", 4, scan), "hits of", len(scan))
```

For lookups that keep returning to the same pages, LRU is excellent. But a scan of a table
one page larger than the pool makes LRU evict each page just before it is needed again:
zero hits. This is called **sequential flooding**. Real systems guard against it, for
example by giving scans a small private ring of buffers so that one big report cannot
flush every other user's hot pages.

:::warning Common mistakes
1. **Assuming an index is used.** Always check with `EXPLAIN QUERY PLAN`. A function on the
   column, a leading `%`, an `OR` or a type mismatch can silently disable it.
2. **Wrong column order in a composite index.** `(ts, sensor)` does not help
   `WHERE sensor = 7`. Equality columns first, range column last.
3. **Indexing everything.** Each index slows every write and takes space. Index what your
   important queries need.
4. **Forgetting foreign keys.** Joins on unindexed foreign keys become nested loops over the
   whole child table.
5. **Expecting an index to help a low-selectivity condition.** An index on a yes/no column
   rarely helps: half the table still matches.
6. **Measuring speed on tiny tables.** With 100 rows everything is instant; plans differ
   only at scale.
:::

:::quiz Quick check
- q: "A B+ tree has fan-out 100. What is the smallest height that can index 5,000,000 keys?"
  options: ["2", "3", "4", "23"]
  answer: C
  solution: |
    1. A tree of height h with fan-out 100 reaches $100^h$ keys.
    2. $100^3 = 1{,}000{,}000 < 5{,}000{,}000$, so 3 levels are not enough.
    3. $100^4 = 100{,}000{,}000 \ge 5{,}000{,}000$, so **4**. Option D is $\lceil \log_2 \rceil$, the height of a binary tree.
- q: "With an index on `(sensor, ts)`, which conditions can use the index to narrow the search? Select all that apply."
  type: multi
  options: ["`sensor = 3`", "`sensor = 3 AND ts > 100`", "`ts > 100`", "`sensor + 1 = 4`"]
  answer: [A, B]
  solution: |
    1. A fixes the first column: a leftmost prefix.
    2. B fixes the first column and gives a range on the second: the best case.
    3. C skips the first column; the matching entries are scattered across every sensor: no.
    4. D wraps the column in arithmetic; the index is sorted by `sensor`, not `sensor + 1`: no (rewrite it as `sensor = 3`).
- q: "What does `USING COVERING INDEX` in a query plan mean?"
  options: ["The index covers the whole table", "The query can be answered from the index alone, without reading table rows", "The index is unique", "SQLite created a temporary index"]
  answer: B
  solution: |
    1. Index entries contain the indexed columns and the row id.
    2. When every column the query needs is among them, the table itself need not be read.
    3. That is a covering index: **B**. It is about the query's columns, not uniqueness (C) or the size of the table (A).
- q: "A buffer pool holds 4 pages and uses LRU. A query scans pages 1, 2, 3, 4, 5 and then scans 1, 2, 3, 4, 5 again. How many hits are there in the second scan?"
  options: ["0", "1", "4", "5"]
  answer: A
  solution: |
    1. After the first scan the pool holds 2, 3, 4, 5 (page 1 was evicted to make room for 5).
    2. Page 1 misses and evicts the LRU page, 2. Page 2 then misses and evicts 3, and so on.
    3. Every access evicts the very page needed next: **0** hits. This is sequential flooding.
:::

## Exercises

The SQL exercise uses the tables from the set-up box in "Indexes in SQL".

:::exercise [easy] Make the name lookup fast
The query `SELECT * FROM users WHERE name = 'Name 42'` scans the whole table. Create an
index (call it anything) that lets SQLite `SEARCH` instead, and confirm it with the
`EXPLAIN QUERY PLAN` line in the starter.

```sql starter
-- create your index here

EXPLAIN QUERY PLAN SELECT * FROM users WHERE name = 'Name 42';
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "users needs an index whose first column is name" CHECK (a IS 1)
);
INSERT INTO checks SELECT
  (SELECT COUNT(*) FROM pragma_index_list('users') AS il
     JOIN pragma_index_info(il.name) AS ii WHERE ii.seqno = 0 AND ii.name = 'name') >= 1;
```

:::solution
```sql
CREATE INDEX IF NOT EXISTS idx_users_name ON users(name);
EXPLAIN QUERY PLAN SELECT * FROM users WHERE name = 'Name 42';
```
The plan changes from `SCAN users` to `SEARCH users USING INDEX idx_users_name (name=?)`.
`IF NOT EXISTS` lets you run the box twice without an error. The tests look the index up
in SQLite's own description of the table (`pragma_index_list` and `pragma_index_info`)
and check that `name` is its first column, since only then can the index narrow a search
on `name`.
:::
:::

:::exercise [easy] How tall is the tree?
Write `btree_height(n, fanout)` returning the smallest height $h \ge 1$ with
$\text{fanout}^h \ge n$: the number of levels a B+ tree needs to index `n` keys. Use
integer arithmetic only (floating-point logarithms give wrong answers at exact powers).

```python starter
def btree_height(n, fanout):
    pass
```

```python tests
assert btree_height(1, 100) == 1
assert btree_height(100, 100) == 1
assert btree_height(101, 100) == 2
assert btree_height(1_000_000, 100) == 3, "exactly 100**3: three levels are enough"
assert btree_height(1_000_001, 100) == 4
assert btree_height(10**9, 500) == 4
assert btree_height(50_000_000, 2) == 26
```

:::solution
```python
def btree_height(n, fanout):
    h, reach = 1, fanout
    while reach < n:
        h += 1
        reach *= fanout
    return h
```
Each extra level multiplies the number of reachable keys by the fan-out. The loop stops at
the first power that reaches `n`. With `math.ceil(math.log(n, fanout))`, rounding can make
`math.log(1_000_000, 100)` come out as `3.0000000000000004`, and the ceiling would then give
4 instead of 3. Notice the last test: a binary tree needs 26 levels where a fan-out of 500
needs 3 or 4, which is the whole point of B-trees.
:::
:::

:::exercise [medium] The leftmost-prefix rule
Write `usable_columns(index_cols, eq_cols, range_col=None)` that returns how many leading
columns of a composite index can narrow a search, for a query with equality conditions on
the columns in `eq_cols` and at most one range condition on `range_col`. Walk the index
columns in order: each column with an equality condition counts and lets you continue; a
column with the range condition counts and then stops; any other column stops.

```python starter
def usable_columns(index_cols, eq_cols, range_col=None):
    pass
```

```python tests
idx = ["sensor", "ts", "value"]
assert usable_columns(idx, {"sensor"}) == 1
assert usable_columns(idx, {"sensor"}, "ts") == 2
assert usable_columns(idx, {"sensor", "ts"}, "value") == 3
assert usable_columns(idx, {"ts"}) == 0, "the first column is not fixed"
assert usable_columns(idx, set(), "sensor") == 1, "a range on the first column still helps"
assert usable_columns(idx, {"sensor", "value"}) == 1, "value cannot be used: ts is skipped"
assert usable_columns(idx, {"ts"}, "sensor") == 1, "after a range, later columns cannot narrow"
```

:::solution
```python
def usable_columns(index_cols, eq_cols, range_col=None):
    n = 0
    for col in index_cols:
        if col in eq_cols:
            n += 1
        elif col == range_col:
            n += 1
            break
        else:
            break
    return n
```
Equality on a prefix pins the search to one contiguous slice of the index, sorted by the
next column, so the next condition can narrow it further. A range on a column covers a
slice in which the *following* column is no longer sorted (within `sensor > 40` the `ts`
values restart for each sensor), so nothing after a range can be used. A gap stops
everything for the same reason. Real planners can sometimes still use later columns as a
filter inside the index, or try a "skip scan", but they cannot use them to jump.
:::
:::

:::exercise [medium] An LRU buffer pool
Write a class `BufferPool(capacity)` with a method `get(page)` that returns `True` on a
hit and `False` on a miss (the page is then loaded, evicting the least recently used page
if the pool is full), and attributes `hits` and `misses`.

```python starter
from collections import OrderedDict

class BufferPool:
    def __init__(self, capacity):
        pass

    def get(self, page):
        pass
```

```python tests
bp = BufferPool(2)
assert bp.get("A") is False and bp.get("B") is False
assert bp.get("A") is True, "A is in the pool"
assert bp.get("C") is False, "C evicts B, the least recently used"
assert bp.get("B") is False, "B was evicted"
assert bp.get("C") is True
assert (bp.hits, bp.misses) == (2, 4)
flood = BufferPool(3)
for p in [1, 2, 3, 4] * 5:
    flood.get(p)
assert flood.hits == 0, "sequential flooding: a 4-page scan through a 3-page LRU pool never hits"
```

:::solution
```python
from collections import OrderedDict

class BufferPool:
    def __init__(self, capacity):
        self.capacity = capacity
        self.pages = OrderedDict()       # oldest use first
        self.hits = 0
        self.misses = 0

    def get(self, page):
        if page in self.pages:
            self.pages.move_to_end(page)
            self.hits += 1
            return True
        if len(self.pages) >= self.capacity:
            self.pages.popitem(last=False)
        self.pages[page] = True          # "read it from disk"
        self.misses += 1
        return False
```
An `OrderedDict` remembers insertion order and can move a key to the end in constant
time, so the front is always the least recently used page. A real buffer pool also stores
the page's bytes, tracks whether it has been modified (a **dirty** page must be written
back before eviction) and "pins" pages that a query is using so they cannot be evicted
mid-use.
:::
:::

:::exercise [hard] Range search in a B+ tree
Using the `bulk_load` function from the lesson (in the starter), write
`range_search(root, lo, hi)` that returns `(values, visits)`: the values of all keys
with `lo <= key <= hi`, in key order, and the number of nodes visited. Descend once to
the leaf where `lo` would be, then follow the `next` links.

```python starter
import bisect

def bulk_load(pairs, fanout):
    leaves = []
    for i in range(0, len(pairs), fanout):
        chunk = pairs[i:i + fanout]
        leaves.append({"leaf": True, "keys": [k for k, _ in chunk],
                       "vals": [v for _, v in chunk], "next": None, "min": chunk[0][0]})
    for a, b in zip(leaves, leaves[1:]):
        a["next"] = b
    level = leaves
    while len(level) > 1:
        parents = []
        for i in range(0, len(level), fanout):
            kids = level[i:i + fanout]
            parents.append({"leaf": False, "kids": kids, "min": kids[0]["min"],
                            "keys": [k["min"] for k in kids[1:]]})
        level = parents
    return level[0]

def range_search(root, lo, hi):
    pass

root = bulk_load([(k, k * 10) for k in range(0, 1000, 5)], fanout=4)
print(range_search(root, 12, 31))
```

```python tests
vals, visits = range_search(root, 12, 31)
assert vals == [150, 200, 250, 300], vals
assert visits == 5, f"4 levels down to the leaf holding 15, then 1 more leaf: got {visits}"
vals, visits = range_search(root, 0, 0)
assert vals == [0] and visits == 4
assert range_search(root, 996, 2000)[0] == []
assert range_search(root, 500, 400)[0] == [], "empty range"
assert len(range_search(root, 0, 999)[0]) == 200
```

:::hint
Descend exactly as `search` does, with `bisect_right` on the separators, counting each
node. In the leaf, start at `bisect_left(keys, lo)`. Then loop: collect keys up to `hi`;
if you reach the end of the leaf, move to `next` (counting it) unless it is `None`; stop as
soon as a key exceeds `hi`.
:::

:::solution
```python
import bisect

def bulk_load(pairs, fanout):
    leaves = []
    for i in range(0, len(pairs), fanout):
        chunk = pairs[i:i + fanout]
        leaves.append({"leaf": True, "keys": [k for k, _ in chunk],
                       "vals": [v for _, v in chunk], "next": None, "min": chunk[0][0]})
    for a, b in zip(leaves, leaves[1:]):
        a["next"] = b
    level = leaves
    while len(level) > 1:
        parents = []
        for i in range(0, len(level), fanout):
            kids = level[i:i + fanout]
            parents.append({"leaf": False, "kids": kids, "min": kids[0]["min"],
                            "keys": [k["min"] for k in kids[1:]]})
        level = parents
    return level[0]

def range_search(root, lo, hi):
    node, visits = root, 1
    while not node["leaf"]:
        node = node["kids"][bisect.bisect_right(node["keys"], lo)]
        visits += 1
    out = []
    i = bisect.bisect_left(node["keys"], lo)
    while node is not None:
        while i < len(node["keys"]):
            if node["keys"][i] > hi:
                return out, visits
            out.append(node["vals"][i])
            i += 1
        node = node["next"]
        i = 0
        if node is not None:
            visits += 1
    return out, visits

root = bulk_load([(k, k * 10) for k in range(0, 1000, 5)], fanout=4)
```
The cost is the height plus the number of extra leaves the range spans: $O(\log_f N + k/f)$
page reads for $k$ results. That is why B+ trees, unlike hash indexes, serve `BETWEEN`,
`<` and `ORDER BY`. The 200 keys with fan-out 4 need 50 leaves, 13 nodes above them, then 4,
then 1: height 4.
:::
:::

:::exercise [hard] Scan or index?
Write `best_plan(n_rows, rows_per_page, selectivity, height, clustered=False)` returning
`(plan, cost)` where `plan` is `"index"` or `"scan"`, using this cost model in page reads:

* scan: `ceil(n_rows / rows_per_page)`;
* unclustered index (matching rows scattered over the table): `height + ceil(selectivity * n_rows)`;
* clustered index (table stored in index order, so matching rows sit together):
  `height + ceil(selectivity * n_rows / rows_per_page)`.

Choose the cheaper plan, preferring the scan on a tie. Then write
`crossover(n_rows, rows_per_page, height)` returning the largest number of matching rows
`m` for which the unclustered index is strictly cheaper than the scan.

```python starter
import math

def best_plan(n_rows, rows_per_page, selectivity, height, clustered=False):
    pass

def crossover(n_rows, rows_per_page, height):
    pass
```

```python tests
assert best_plan(1_000_000, 40, 0.0001, 3) == ("index", 103)
assert best_plan(1_000_000, 40, 0.1, 3) == ("scan", 25000)
assert best_plan(1_000_000, 40, 0.1, 3, clustered=True) == ("index", 2503), "clustered: 100,000 rows fill only 2,500 pages"
assert best_plan(1_000_000, 40, 1.0, 3, clustered=True) == ("scan", 25000), "all rows: the scan is cheaper"
assert best_plan(4000, 40, 0.02, 4) == ("index", 84)
assert best_plan(4000, 40, 0.024, 4) == ("scan", 100), "a tie (4 + 96 = 100 page reads each) goes to the scan"
assert crossover(1_000_000, 40, 3) == 24996
assert crossover(4000, 40, 4) == 95
```

:::hint
For `crossover`, the index costs `height + m` for `m` matching rows; you need the largest
`m` with `height + m < scan`. That is a one-line formula, no loop needed.
:::

:::solution
```python
import math

def best_plan(n_rows, rows_per_page, selectivity, height, clustered=False):
    scan = math.ceil(n_rows / rows_per_page)
    matches = selectivity * n_rows
    if clustered:
        index = height + math.ceil(matches / rows_per_page)
    else:
        index = height + math.ceil(matches)
    return ("index", index) if index < scan else ("scan", scan)

def crossover(n_rows, rows_per_page, height):
    scan = math.ceil(n_rows / rows_per_page)
    return scan - height - 1
```
For an unclustered index each matching row probably lives on a different page, so the
index loses as soon as the matches outnumber the table's pages, roughly when the
selectivity exceeds `1 / rows_per_page`. A **clustered** index keeps the matching rows
together, so it stays cheaper almost up to selecting the whole table. In SQLite the
`INTEGER PRIMARY KEY` is clustered (the table *is* that B+ tree), and every other index is
unclustered. (Real planners also account for caching and for the fact that sequential
reads are much faster than random ones, which pushes the crossover even lower.)
:::
:::

:::summary
- Without an index, a query must **scan** every page of a table; databases measure cost in **page reads**.
- A **B+ tree** keeps keys sorted in wide nodes (one page each) with linked leaves. Height is about $\log_f N$: three or four page reads even for billions of rows. Inserts split full nodes, keeping the tree balanced.
- `CREATE INDEX` builds one; `EXPLAIN QUERY PLAN` shows `SCAN` (no index) or `SEARCH ... USING INDEX`. Primary keys and `UNIQUE` columns are indexed automatically; foreign keys are not.
- A composite index serves a **leftmost prefix** of its columns: equality columns first, the range column last. A **covering index** answers a query without touching the table, and an index can also provide `ORDER BY` for free.
- Functions on columns, leading wildcards, `OR` across columns and low **selectivity** stop an index from helping; **expression indexes** handle the first.
- Every index costs space and slows writes.
- The **buffer pool** caches pages in memory with a policy such as LRU, which is ideal for index lookups but suffers **sequential flooding** on large scans.
:::
