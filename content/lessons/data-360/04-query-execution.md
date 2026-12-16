---
title: "Query execution"
minutes: 110
objectives:
  - "Describe how a SQL query becomes a tree of physical operators, and read SQLite's plans and bytecode"
  - "Implement operators in the iterator (Volcano) model and tell pipelined operators from blocking ones"
  - "Sort data larger than memory with external merge sort and compute its cost in page I/Os"
  - "Implement nested-loop, index nested-loop, sort-merge and hash joins and compare their costs"
  - "Explain why modern engines use vectorised or compiled execution"
---

You type a dozen words: "total spending per city for customers who ordered this year". The
engine has 10 million orders, 1 million customers, and perhaps 100 MB of memory to spare for
your query. SQL said *what* you want and nothing about *how*. Somewhere between your
`SELECT` and the answer, the engine built a small program out of building blocks such as
"scan", "filter", "hash join" and "sort", and ran it, streaming rows through it without ever
holding the whole table in memory. This lesson is about those building blocks: how they fit
together, how each one works, and what each one costs. The next lesson is about how the engine
chooses among the many possible programs.

## From SQL to a plan

A query passes through several stages before any row is touched:

1. The **parser** checks the grammar and builds a syntax tree.
2. The **binder** (or analyser) resolves names: which table is `orders`, what type is
   `amount`, does the user have permission?
3. The query is turned into a **logical plan**: a tree of relational-algebra operators from
   data-260, such as selection $\sigma$, projection $\pi$, join $\bowtie$ and grouping $\gamma$.
   It says what to compute, not how.
4. The **optimiser** (lesson 5) rewrites the logical plan and chooses a **physical plan**: for
   each logical operator, a concrete algorithm (a *hash* join or a *sort-merge* join? a full
   scan or an index lookup?), plus an order for the joins.
5. The **executor** runs the physical plan.

```text
 SELECT c.city, SUM(o.amount)               γ city, SUM(amount)              HashAggregate(city)
 FROM orders o JOIN customers c                     |                                |
   ON o.cust = c.id                         ⋈ o.cust = c.id                  HashJoin(o.cust = c.id)
 WHERE o.year = 2026                          /           \                    /              \
 GROUP BY c.city                     σ year=2026     customers        Filter(year=2026)   SeqScan(customers)
                                          |                                 |
                                       orders                          SeqScan(orders)
        SQL                          logical plan                       physical plan
```

You can ask SQLite for its physical plan. Run the set-up box first; it creates 2,000
customers and 50,000 orders.

```sql run
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT);
CREATE TABLE orders (id INTEGER PRIMARY KEY, cust INTEGER, year INTEGER, amount INTEGER);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 2000)
INSERT INTO customers SELECT i, 'cust' || i,
       CASE i % 4 WHEN 0 THEN 'Jeddah' WHEN 1 THEN 'Riyadh' WHEN 2 THEN 'Thuwal' ELSE 'Dammam' END
FROM n;
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 50000)
INSERT INTO orders SELECT i, (i * 7919) % 2000 + 1, 2020 + i % 7, (i * 37) % 500 + 5 FROM n;
SELECT (SELECT COUNT(*) FROM customers) AS customers, (SELECT COUNT(*) FROM orders) AS orders;
```

```sql run
EXPLAIN QUERY PLAN
SELECT c.city, SUM(o.amount) AS total
FROM orders o JOIN customers c ON o.cust = c.id
WHERE o.year = 2026
GROUP BY c.city
ORDER BY total DESC;
```

Read the `detail` column. SQLite scans `orders`, and for each order it searches `customers`
by its primary key (an **index nested-loop join**, below). `USE TEMP B-TREE FOR GROUP BY` means
it sorts the rows by city into a temporary B-tree so that each group's rows are adjacent, and
a second temporary B-tree does the `ORDER BY`. SQLite then compiles the plan into bytecode for
its virtual machine, the **VDBE**. You can see the program itself:

```sql run
EXPLAIN SELECT name FROM customers WHERE id BETWEEN 10 AND 12;
```

Look for the loop: `OpenRead` opens the table's B+ tree, `SeekGE` jumps to the first key at
least 10, then `Column` extracts the `name` field, `ResultRow` hands one row back to the caller,
and `Next` moves along the leaf and jumps back to the top of the loop. `Gt` ends the loop once
the key exceeds 12. Every query, however complicated, becomes a program like this.

## The iterator model

How do the operators of a physical plan talk to each other? The classic answer, used by
PostgreSQL, MySQL, SQL Server and Oracle, is the **iterator model**, also called the **Volcano
model** after Goetz Graefe's Volcano system (published 1994). Every operator offers the same
three methods:

* `open()`: prepare (allocate memory, open children);
* `next()`: return the next row, or a signal that there are no more;
* `close()`: release resources.

An operator's `next()` calls its children's `next()` as often as it needs. The root of the plan
is called repeatedly by the client, and rows are **pulled** up the tree one at a time. Because
every operator has the same interface, any operator can sit on top of any other, which is what
makes plans composable.

Python generators *are* iterators with `next()`, so they model the idea exactly. Here are six
operators, and two plans built from them:

```python run
import random

stats = {"rows read": 0}

def scan(table):
    for row in table:
        stats["rows read"] += 1
        yield row

def filter_(child, pred):
    for row in child:
        if pred(row):
            yield row

def project(child, cols):
    for row in child:
        yield {c: row[c] for c in cols}

def limit(child, n):
    if n <= 0:
        return
    for i, row in enumerate(child, 1):
        yield row
        if i == n:
            return                       # stop pulling: nothing below runs any more

def sort(child, key, reverse=False):
    rows = list(child)                   # BLOCKING: must see every row first
    rows.sort(key=lambda r: r[key], reverse=reverse)
    yield from rows

def hash_aggregate(child, group, col):
    groups = {}                          # BLOCKING: the last row may change any group
    for row in child:
        g = groups.setdefault(row[group], [0, 0])
        g[0] += 1
        g[1] += row[col]
    for k, (count, total) in groups.items():
        yield {group: k, "count": count, "sum": total}

random.seed(4)
orders = [{"id": i, "customer": random.randint(1, 50),
           "city": random.choice(["Jeddah", "Riyadh", "Thuwal"]),
           "amount": random.randint(5, 500)} for i in range(100_000)]

# SELECT id, amount FROM orders WHERE city = 'Thuwal' AND amount > 450 LIMIT 3
plan = limit(project(filter_(scan(orders),
                             lambda r: r["city"] == "Thuwal" and r["amount"] > 450),
                     ["id", "amount"]), 3)
print(list(plan))
print("rows pulled from the scan:", stats["rows read"], "of", len(orders))

# SELECT city, COUNT(*), SUM(amount) FROM orders GROUP BY city ORDER BY 3 DESC LIMIT 2
stats["rows read"] = 0
plan = limit(sort(hash_aggregate(scan(orders), "city", "amount"), "sum", reverse=True), 2)
for row in plan:
    print(row)
print("rows pulled from the scan:", stats["rows read"])
```

The first plan read only 135 of 100,000 rows. Nothing was ever "loaded": `limit` asked
`project` for a row, which asked `filter_`, which asked `scan` repeatedly until a row passed
the predicate. After the third result, `limit` simply stopped asking. This is
**pipelining**: rows flow through a chain of operators without being stored in between.

The second plan had to read everything. `hash_aggregate` cannot emit any group until it has
seen the last row (the last row might belong to any group), and `sort` cannot emit its first
row until it has seen every row (the smallest might come last). Such operators are
**blocking**, or **pipeline breakers**: they consume their entire input before producing
output, and they need memory (or disk) to hold it. A plan is a set of **pipelines** separated
by breakers. Hash joins are half-blocking: they block on the side used to build the hash table
and pipeline the other side.

The iterator model's weakness is overhead per row: each row costs several function calls
through a generic interface. When a whole database fits in memory, those calls dominate. Two
modern answers:

* **Vectorised execution** (MonetDB/X100, published by Boncz, Zukowski and Nes in 2005, and
  today DuckDB, Snowflake and ClickHouse): `next()` returns a **batch** of about 1,000 values
  per column instead of one row, and operators run tight loops over arrays, which CPUs execute
  very fast. You have used the same idea in numpy.
* **Query compilation** (HyPer, described by Thomas Neumann in 2011; Umbra; Spark's
  whole-stage code generation): the plan is compiled into machine code in which each pipeline
  becomes one tight loop, with no calls between operators at all. Data is **pushed** up from
  the scan rather than pulled from the top.

## Sorting more data than fits in memory

Sorting appears everywhere: `ORDER BY`, `GROUP BY` and `DISTINCT` by sorting, sort-merge joins,
and bulk-loading B+ trees. When the input is larger than the memory the query is allowed,
engines use **external merge sort**. Suppose the input has $N$ pages and the sort may use $B$
buffer pages.

* **Pass 0 (run generation).** Read $B$ pages at a time, sort them in memory and write them out
  as a sorted **run**. This makes $\lceil N/B \rceil$ runs.
* **Merge passes.** Use $B - 1$ pages as input buffers (one per run) and one as an output buffer.
  Merge $B - 1$ runs at a time into one longer run (the $k$-way merge you used for LSM
  compaction). Repeat until one run remains.

Every pass reads and writes every page once, so it costs $2N$ I/Os, and

$$ \text{passes} = 1 + \left\lceil \log_{B-1} \lceil N/B \rceil \right\rceil, \qquad
\text{cost} = 2N \times \text{passes}. $$

With realistic memory, two passes are enough for enormous inputs: with $B$ pages of memory,
two passes sort up to about $B(B-1)$ pages. For 8 KB pages and 100 MB of memory ($B = 12{,}800$),
that is over 1.3 TB.

```python run
import heapq, random

def passes_needed(N, B):
    runs, passes = -(-N // B), 1
    while runs > 1:
        runs = -(-runs // (B - 1))       # merge B - 1 runs at a time
        passes += 1
    return passes

def external_sort(pages, B):
    """pages: list of pages (lists of keys). Returns (sorted pages, passes, page I/Os)."""
    size, io = len(pages[0]), 0
    runs = []
    for i in range(0, len(pages), B):                  # pass 0: sorted runs of B pages
        chunk = pages[i:i + B]
        io += 2 * len(chunk)                           # read and write each page
        keys = sorted(k for page in chunk for k in page)
        runs.append([keys[j:j + size] for j in range(0, len(keys), size)])
    passes = 1
    while len(runs) > 1:                               # merge passes
        new_runs = []
        for i in range(0, len(runs), B - 1):
            group = runs[i:i + B - 1]
            io += 2 * sum(len(r) for r in group)
            keys = list(heapq.merge(*([k for page in r for k in page] for r in group)))
            new_runs.append([keys[j:j + size] for j in range(0, len(keys), size)])
        runs = new_runs
        passes += 1
    return runs[0], passes, io

random.seed(1)
N, per_page = 1000, 10                                 # 1,000 pages of 10 keys
data = [[random.randint(0, 10**6) for _ in range(per_page)] for _ in range(N)]
for B in (3, 5, 11, 101, 1000):
    out, passes, io = external_sort(data, B)
    assert [k for p in out for k in p] == sorted(k for p in data for k in p)
    print(f"B={B:4d}: {passes:2d} passes (formula {passes_needed(N, B):2d}), {io:6d} page I/Os")
```

The jump from 3 buffers to 101 buffers cut the cost from 20,000 to 4,000 page I/Os; beyond
that, more memory changes nothing until the whole input fits (one pass, which is really just
"read, sort, write"). Real systems refine both phases. **Replacement selection** (an exercise)
produces runs about twice as long as memory in pass 0. Merge passes read and write several
pages at a time (**blocked I/O**) and **double-buffer**, reading the next block while merging
the current one.

:::example Planning a sort
**Problem.** A 20 GB table of 8 KB pages must be sorted with 64 MB of sort memory. How many
passes are needed and how many page I/Os does the sort cost? How much memory would make it a
two-pass sort?

**Plan.** Convert to pages, apply the pass formula, then solve $B(B-1) \ge N$.

**Solution.**

1. $N = 20 \times 2^{30} / 8192 = 2{,}621{,}440$ pages; $B = 64 \times 2^{20} / 8192 = 8{,}192$ pages.
2. Pass 0 makes $\lceil 2{,}621{,}440 / 8{,}192 \rceil = 320$ runs.
3. One merge pass merges up to 8,191 runs, so 320 runs become 1. Total **2 passes**.
4. Cost: $2N \times 2 = 10{,}485{,}760$ page I/Os, mostly sequential: about 80 GB of transfer.
5. Two passes need $B(B-1) \ge N$, so $B \gtrsim \sqrt{N} \approx 1{,}620$ pages, about 13 MB.

**Check.** `passes_needed(2_621_440, 8192)` returns 2. Notice how little memory a two-pass sort
needs: the square root of the input size. This square-root rule reappears in hash joins.
:::

## Join algorithms

Joins are where most query time goes, and where the choice of algorithm matters most. Join
$R$ (with $M$ pages and $p_R$ rows per page) with $S$ ($N$ pages) on $R.a = S.b$, with $B$
buffer pages. Costs count page I/Os and ignore writing the final result, which is the same for
every algorithm.

**Nested-loop join.** For each row of the **outer** relation $R$, scan the whole **inner**
relation $S$ and output matching pairs. It works for *any* join condition (even
`R.a < S.b`), but rescans $S$ for every row: $M + p_R \cdot M \cdot N$ I/Os. Scanning $S$ once
per outer *page* instead of per row gives $M + M \cdot N$.

**Block nested-loop join.** Use $B - 2$ buffers for a block of outer pages, one for the inner
page and one for output. Each block of $R$ is compared with each page of $S$, so $S$ is scanned
$\lceil M/(B-2) \rceil$ times: $M + \lceil M/(B-2) \rceil \cdot N$. With the smaller relation
as the outer and enough memory to hold it, this is $M + N$: one read of each.

**Index nested-loop join.** If $S$ has an index on $b$, look up each outer row's value in it:
$M + p_R \cdot M \cdot C$, where $C$ is the cost of one probe (a B+ tree descent plus fetching
the matches, often 1–4 I/Os, and close to 0 when the top of the index is cached). Excellent when
the outer side is small, as in SQLite's plan above.

**Sort-merge join.** Sort both inputs on the join key, then walk them together like the merge
step of merge sort: advance whichever side has the smaller key, and when the keys are equal,
output every pairing of the group of equal keys on the left with the group on the right. Cost:
the two sorts plus $M + N$ for the merge. If both inputs are already sorted (from an index, or
for a later `ORDER BY`), the sorts are free, which makes this join attractive.

**Hash join.** **Build** a hash table on the join key of the smaller input, then **probe** it
with each row of the larger input: $M + N$ when the build side fits in memory. When it does not,
the **Grace hash join** (from the Japanese GRACE database machine project of the 1980s) first
**partitions** both inputs with the same hash function $h_1$ into $B - 1$ partitions written to
disk. Matching rows land in partitions with the same number, so each pair of partitions can be
joined separately, with a second hash function $h_2$ for the in-memory table. Cost: $2(M + N)$
to partition plus $M + N$ to join, so $3(M + N)$, provided each partition of the build side fits
in memory, which needs about $B > \sqrt{M}$. If a partition is still too big (perhaps because
of skew), partition it again recursively.

Here are four of them on the same data, counting the inner-loop work:

```python run
import random
from collections import defaultdict

def nested_loop_join(R, S, rk, sk, steps):
    for r in R:                                   # outer
        for s in S:                               # inner: rescanned for every outer row
            steps[0] += 1
            if r[rk] == s[sk]:
                yield {**r, **s}

def index_nested_loop_join(R, S_index, rk, steps):
    for r in R:
        steps[0] += 1                             # one index probe per outer row
        for s in S_index.get(r[rk], ()):
            yield {**r, **s}

def sort_merge_join(R, S, rk, sk, steps):
    R = sorted(R, key=lambda r: r[rk])
    S = sorted(S, key=lambda s: s[sk])
    i = j = 0
    while i < len(R) and j < len(S):
        steps[0] += 1
        a, b = R[i][rk], S[j][sk]
        if a < b:
            i += 1
        elif a > b:
            j += 1
        else:                                     # equal keys: join the two groups
            j_end = j
            while j_end < len(S) and S[j_end][sk] == a:
                j_end += 1
                steps[0] += 1
            while i < len(R) and R[i][rk] == a:
                for s in S[j:j_end]:
                    yield {**R[i], **s}
                i += 1
                steps[0] += 1
            j = j_end

def hash_join(R, S, rk, sk, steps):
    table = defaultdict(list)
    for r in R:                                   # build: the smaller input
        table[r[rk]].append(r)
    for s in S:                                   # probe: stream the larger input
        steps[0] += 1
        for r in table.get(s[sk], ()):
            yield {**r, **s}

random.seed(2)
customers = [{"cid": c, "name": f"cust{c}"} for c in range(1, 501)]
orders = [{"oid": o, "cust": random.randint(1, 600), "amount": random.randint(5, 500)}
          for o in range(5000)]                   # some orders name unknown customers

index_on_cid = {cu["cid"]: [cu] for cu in customers}
results = {}
for name, run in [
        ("nested loop", lambda st: nested_loop_join(customers, orders, "cid", "cust", st)),
        ("index nested loop", lambda st: index_nested_loop_join(orders, index_on_cid, "cust", st)),
        ("sort-merge", lambda st: sort_merge_join(customers, orders, "cid", "cust", st)),
        ("hash", lambda st: hash_join(customers, orders, "cid", "cust", st))]:
    steps = [0]
    rows = list(run(steps))
    results[name] = sorted((r["oid"], r["cid"]) for r in rows)
    print(f"{name:18s}: {len(rows):5d} result rows, {steps[0]:9,d} inner-loop steps")
print("all four agree:", len({tuple(v) for v in results.values()}) == 1)
```

All four produce the same 4,176 rows; the nested loop does 2.5 million comparisons, the others
a few thousand (the sort-merge count leaves out the cost of the two sorts). On disk, the gap is
even larger, as the next example shows.

:::example Choosing a join algorithm
**Problem.** Join `orders` ($M = 1{,}000$ pages, 100 rows per page) with `customers` ($N = 500$
pages) on the customer id, with $B = 102$ buffer pages. Neither table is sorted on the key, and
there is no index. Compare the algorithms, at 0.1 ms per page I/O.

**Plan.** Apply each cost formula. For block nested loops try both outers.

**Solution.**

1. Row nested loop, `orders` outer: $1{,}000 + 100 \cdot 1{,}000 \cdot 500 = 50{,}001{,}000$
   I/Os, about **83 minutes**.
2. Page nested loop, `customers` outer: $500 + 500 \cdot 1{,}000 = 500{,}500$ I/Os, 50 s.
3. Block nested loop, `customers` outer: $500 + \lceil 500/100 \rceil \cdot 1{,}000 = 5{,}500$
   I/Os, 0.55 s. With `orders` outer: $1{,}000 + 10 \cdot 500 = 6{,}000$.
4. Sort-merge: both sorts take two passes ($\lceil 1000/102 \rceil = 10$ runs, merged in one
   pass), so $4 \cdot 1{,}000 + 4 \cdot 500$ for sorting plus $1{,}500$ for merging: $7{,}500$
   I/Os. Merging the last sort pass straight into the join (skipping the final write and
   re-read) brings it to $4{,}500$.
5. Grace hash join: $\sqrt{500} \approx 23 < 102$, so one partitioning pass suffices:
   $3 \cdot 1{,}500 = 4{,}500$ I/Os, 0.45 s.

**Check.** The best algorithm is about 11,000 times faster than the worst, on the same data
and hardware. Block nested loop is close behind here because `customers` nearly fits in
memory; with 1 GB of buffers it *would* fit, and block nested loop (which is then just a hash
join without the hashing) would cost $M + N = 1{,}500$.
:::

**Which join when?** Hash join is the default for large equi-joins without useful order. Sort-
merge wins when inputs are already sorted or the output must be sorted, and it degrades more
gracefully under memory pressure. Index nested loop wins when one side is small or highly
filtered and the other has an index on the join key: the typical "look up the customer for
these 20 orders" query. Plain nested loop is the only choice for arbitrary conditions such as
`R.start < S.time AND S.time < R.end`, and is fine when one side has a handful of rows.

:::warning Common mistakes
- **Thinking a query "loads" its tables.** In a pipelined plan, rows stream through one at a
  time; only blocking operators (sort, hash-table builds, aggregation) hold data.
- **Forgetting duplicate keys in sort-merge join.** When both sides have several rows with
  the same key, every pair must be output. Advancing both cursors by one on a match loses rows.
- **Building the hash table on the larger input.** The build side must fit in memory; build on
  the smaller one (after filtering) and stream the larger one through.
- **Assuming more memory always helps.** A sort that needs two passes with 13 MB still needs two
  passes with 60 MB. Cost falls in steps, at the thresholds where a pass disappears.
- **Ignoring skew.** A hash partition for a very common key (say, a `NULL` or a default
  customer) can be far bigger than the others and overflow memory; real engines detect this
  and partition again or switch strategies.
- **Counting comparisons when I/O dominates**, or the reverse. On disk, count page I/Os; when
  everything is in memory, CPU work and cache misses become the cost.
:::

:::quiz Quick check
- q: "Which of these operators is blocking (a pipeline breaker)?"
  options: ["Filter", "Project", "Sort", "Limit"]
  answer: C
  solution: |
    1. Filter and project handle each row independently and can pass it on immediately.
    2. Limit passes rows on immediately and stops early.
    3. Sort cannot emit its first row until it has seen all rows, since the smallest may come last: **C**.
- q: "An external merge sort has N = 1,000,000 pages and B = 1,000 buffer pages. How many passes does it need?"
  options: ["1", "2", "3", "4"]
  answer: C
  solution: |
    1. Pass 0 makes ceil(1,000,000 / 1,000) = 1,000 runs.
    2. Each merge pass merges B - 1 = 999 runs at a time: 1,000 runs become ceil(1000/999) = 2 runs.
    3. One more pass merges those 2 into 1.
    4. Total: 1 + 2 = **3** passes. The tempting answer 2 forgets that one output buffer leaves only 999 inputs.
- q: "Which join algorithms can evaluate the condition `R.start < S.t AND S.t < R.end`? Select all that apply."
  type: multi
  options: ["Nested-loop join", "Block nested-loop join", "Hash join", "Index nested-loop join with a B+ tree index on `S.t`"]
  answer: [A, B, D]
  solution: |
    1. A and B test the condition on every pair, so they handle any predicate.
    2. C needs equality: hashing groups equal keys, not ranges. It cannot be used.
    3. D: for each R row, a B+ tree range scan on S.t finds the S rows between start and end. It works because B+ trees support ranges.
- q: "In a Grace hash join of R (build) and S, why must both inputs be partitioned with the same hash function?"
  options: ["To balance the partition sizes", "So that rows with equal keys land in partitions with the same number, and each partition pair can be joined on its own", "To make the output sorted", "Because the hash table needs it"]
  answer: B
  solution: |
    1. Two rows can join only if their keys are equal.
    2. Equal keys have equal hashes, so with the same function both rows go to partition number h(key).
    3. Then partition i of R only needs to meet partition i of S: **B**. Balance (A) depends on the data, not on using one function; hashing never sorts (C).
:::

## Exercises

:::exercise [easy] The cost of an external sort
Write `external_sort_cost(N, B)` returning `(passes, page_ios)` for an external merge sort of
`N >= 1` pages with `B >= 3` buffer pages: pass 0 makes runs of `B` pages, each merge pass
merges `B - 1` runs at a time, and every pass reads and writes every page. Use integer
arithmetic only.

```python starter
def external_sort_cost(N, B):
    pass
```

```python tests
assert external_sort_cost(1000, 3) == (10, 20000)
assert external_sort_cost(1000, 11) == (3, 6000)
assert external_sort_cost(1000, 101) == (2, 4000)
assert external_sort_cost(1000, 1000) == (1, 2000), "fits in memory: one pass"
assert external_sort_cost(1_000_000, 1000) == (3, 6_000_000), "1,000 runs need two merge passes with 999 inputs"
assert external_sort_cost(2_621_440, 8192) == (2, 10_485_760)
```

:::solution
```python
def external_sort_cost(N, B):
    runs = -(-N // B)
    passes = 1
    while runs > 1:
        runs = -(-runs // (B - 1))
        passes += 1
    return passes, 2 * N * passes
```
Simulating the run counts avoids `math.log`, whose floating-point result can land just above
or below a whole number exactly at the boundaries (such as 1,000 runs with 999-way merging,
where the answer changes). Each pass reads and writes all `N` pages, hence `2 * N * passes`.
:::
:::

:::exercise [easy] Pricing the joins
Write `join_costs(M, N, p_r, B)` returning a dict of page-I/O costs for joining outer `R`
(`M` pages, `p_r` rows per page) with inner `S` (`N` pages) using `B` buffer pages:
`"row_nl"` $= M + p_R M N$, `"page_nl"` $= M + MN$, `"block_nl"` $= M + \lceil M/(B-2) \rceil N$
and `"grace_hash"` $= 3(M + N)$.

```python starter
def join_costs(M, N, p_r, B):
    pass
```

```python tests
c = join_costs(1000, 500, 100, 102)
assert c == {"row_nl": 50_001_000, "page_nl": 501_000, "block_nl": 6_000, "grace_hash": 4_500}, c
c = join_costs(500, 1000, 80, 102)
assert c["block_nl"] == 5_500 and c["page_nl"] == 500_500
assert join_costs(10, 10, 1, 12)["block_nl"] == 20, "the outer fits in one block: read each once"
assert join_costs(11, 10, 1, 12)["block_nl"] == 31
```

:::solution
```python
def join_costs(M, N, p_r, B):
    return {
        "row_nl": M + p_r * M * N,
        "page_nl": M + M * N,
        "block_nl": M + -(-M // (B - 2)) * N,
        "grace_hash": 3 * (M + N),
    }
```
Each nested-loop variant reads the outer once and the inner once per "unit" of the outer: per
row, per page, or per block of `B - 2` pages (one buffer is kept for the inner page and one for
output). The bigger the unit, the fewer inner scans. When the whole outer fits in one block,
block nested loop reads each relation exactly once.
:::
:::

:::exercise [medium] Volcano operators as classes
Real engines write operators as classes with `open`, `next` and `close`, where `next()` returns
a row or `None` at the end. `Scan` is given. Write `Filter(child, pred)`, `Project(child, cols)`
(rows are dicts; keep only `cols`) and `Limit(child, n)`. `Limit.next()` must not call its
child once it has returned `n` rows. `run(plan)` opens the plan, collects every row and closes
it.

```python starter
class Scan:
    def __init__(self, rows):
        self.rows = rows
        self.produced = 0
    def open(self):
        self.i = 0
    def next(self):
        if self.i == len(self.rows):
            return None
        self.i += 1
        self.produced += 1
        return self.rows[self.i - 1]
    def close(self):
        pass

class Filter:
    pass

class Project:
    pass

class Limit:
    pass

def run(plan):
    pass
```

```python tests
rows = [{"id": i, "x": i * i, "tag": "even" if i % 2 == 0 else "odd"} for i in range(1000)]
s = Scan(rows)
plan = Limit(Project(Filter(s, lambda r: r["tag"] == "odd" and r["x"] > 50), ["id"]), 3)
assert run(plan) == [{"id": 9}, {"id": 11}, {"id": 13}]
assert s.produced == 14, f"the scan should produce only rows 0..13, produced {s.produced}"
s2 = Scan(rows)
assert len(run(Filter(s2, lambda r: r["id"] < 10))) == 10 and s2.produced == 1000
s3 = Scan(rows)
assert run(Limit(s3, 0)) == [] and s3.produced == 0
assert run(Project(Scan([]), ["id"])) == []
```

:::hint
`Filter.next` loops: call `self.child.next()` until it gets a row that passes, or `None`.
`Limit` keeps a counter and returns `None` straight away once the counter reaches `n`, before
touching the child. Each `open` and `close` passes the call on to the child.
:::

:::solution
```python
class Scan:
    def __init__(self, rows):
        self.rows = rows
        self.produced = 0
    def open(self):
        self.i = 0
    def next(self):
        if self.i == len(self.rows):
            return None
        self.i += 1
        self.produced += 1
        return self.rows[self.i - 1]
    def close(self):
        pass

class Filter:
    def __init__(self, child, pred):
        self.child, self.pred = child, pred
    def open(self):
        self.child.open()
    def next(self):
        while True:
            row = self.child.next()
            if row is None or self.pred(row):
                return row
    def close(self):
        self.child.close()

class Project:
    def __init__(self, child, cols):
        self.child, self.cols = child, cols
    def open(self):
        self.child.open()
    def next(self):
        row = self.child.next()
        return None if row is None else {c: row[c] for c in self.cols}
    def close(self):
        self.child.close()

class Limit:
    def __init__(self, child, n):
        self.child, self.n = child, n
    def open(self):
        self.count = 0
        self.child.open()
    def next(self):
        if self.count >= self.n:
            return None
        row = self.child.next()
        if row is not None:
            self.count += 1
        return row
    def close(self):
        self.child.close()

def run(plan):
    plan.open()
    out = []
    while (row := plan.next()) is not None:
        out.append(row)
    plan.close()
    return out
```
Every operator has the same three methods, so any operator can be the child of any other: that
uniformity is the whole point of the Volcano design. `Filter.next` may call its child many
times per result, while `Limit` checks its counter *before* calling the child, which is what
lets a `LIMIT` stop the whole pipeline: the scan produced only rows 0 to 13, the last of which
was the third that passed. (The `:=` "walrus" operator assigns and tests in one expression.)
:::
:::

:::exercise [medium] Sort-merge join with duplicates
Write `merge_join(R, S)` where `R` and `S` are lists of `(key, payload)` pairs in any order.
Return a list of `(key, r_payload, s_payload)` for every pair of rows with equal keys, sorted by
key, then by the position of the `R` row in sorted `R`, then by the position of the `S` row in
sorted `S` (sort each input by key with a stable sort). Use the merge technique, not a dict.

```python starter
def merge_join(R, S):
    pass
```

```python tests
R = [(2, "r2"), (1, "r1"), (2, "r2b"), (5, "r5")]
S = [(2, "s2"), (3, "s3"), (2, "s2b"), (1, "s1"), (2, "s2c")]
assert merge_join(R, S) == [
    (1, "r1", "s1"),
    (2, "r2", "s2"), (2, "r2", "s2b"), (2, "r2", "s2c"),
    (2, "r2b", "s2"), (2, "r2b", "s2b"), (2, "r2b", "s2c")], merge_join(R, S)
assert merge_join([], S) == [] and merge_join(R, []) == []
assert merge_join([(1, "a")], [(2, "b")]) == []
import random
random.seed(9)
R = [(random.randint(0, 20), f"r{i}") for i in range(200)]
S = [(random.randint(0, 20), f"s{i}") for i in range(150)]
brute = sorted(((rk, rp, sp) for rk, rp in R for sk, sp in S if rk == sk))
assert sorted(merge_join(R, S)) == brute, "must find exactly the pairs a nested loop finds"
```

:::hint
When `R[i]` and `S[j]` have equal keys, find the end `j_end` of the group of equal keys in `S`.
Then, for every `R` row with that key, pair it with all of `S[j:j_end]`. Afterwards set
`j = j_end`. Do not advance both cursors by one.
:::

:::solution
```python
def merge_join(R, S):
    R = sorted(R, key=lambda t: t[0])
    S = sorted(S, key=lambda t: t[0])
    out, i, j = [], 0, 0
    while i < len(R) and j < len(S):
        a, b = R[i][0], S[j][0]
        if a < b:
            i += 1
        elif a > b:
            j += 1
        else:
            j_end = j
            while j_end < len(S) and S[j_end][0] == a:
                j_end += 1
            while i < len(R) and R[i][0] == a:
                for s in S[j:j_end]:
                    out.append((a, R[i][1], s[1]))
                i += 1
            j = j_end
    return out
```
Both cursors only move forward, so after sorting the merge costs one pass over each input
plus the size of the output. The group handling is what makes duplicates work: three `S` rows
with key 2 and two `R` rows with key 2 must give all $2 \times 3 = 6$ pairs. If both sides had
huge equal-key groups the output itself would be huge, and no algorithm could avoid that.
Python's `sorted` is stable, so rows with equal keys keep their original relative order, which
fixes the output order the tests expect.
:::
:::

:::exercise [hard] Longer runs with replacement selection
Pass 0 of an external sort normally produces runs exactly as long as memory. **Replacement
selection** does better. Keep a min-heap of `memory` records. Repeatedly pop the smallest record
and append it to the current run; then read the next input record. If it is at least as large
as the record just output, it can still join the current run, so push it tagged with the
current run number; otherwise tag it for the *next* run. A record tagged for the next run is
never popped before every current-run record, because the heap orders by `(run, key)`. When the
popped record's tag differs from the current run, the current run is finished.

Write `replacement_selection(keys, memory)` returning the list of runs (each a list).

```python starter
import heapq

def replacement_selection(keys, memory):
    pass
```

```python tests
import random
assert replacement_selection([5, 1, 4, 2, 8, 3, 9, 0, 7], 3) == [[1, 2, 4, 5, 8, 9], [0, 3, 7]]
assert replacement_selection([], 3) == []
assert replacement_selection(list(range(100)), 10) == [list(range(100))], "sorted input: one run"
assert [len(r) for r in replacement_selection(list(range(100, 0, -1)), 10)] == [10] * 10, "reverse order: runs of exactly memory"
random.seed(5)
data = [random.random() for _ in range(100_000)]
runs = replacement_selection(data, 1000)
assert all(r == sorted(r) for r in runs), "every run must be sorted"
assert sorted(x for r in runs for x in r) == sorted(data), "no record lost or duplicated"
avg = sum(map(len, runs)) / len(runs)
assert 1800 < avg < 2200, f"random input gives runs about twice memory on average, got {avg:.0f}"
```

:::hint
Fill the heap with the first `memory` keys as `(0, key)` pairs and `heapify` it. Use
`next(iterator, None)` to read the next key (keys are numbers, so check `is not None`).
:::

:::solution
```python
import heapq

def replacement_selection(keys, memory):
    it = iter(keys)
    heap = []
    for k in it:
        heap.append((0, k))
        if len(heap) == memory:
            break
    heapq.heapify(heap)
    runs, current, run_no = [], [], 0
    while heap:
        r, k = heapq.heappop(heap)
        if r != run_no:                      # the current run is exhausted
            runs.append(current)
            current, run_no = [], r
        current.append(k)
        nxt = next(it, None)
        if nxt is not None:
            heapq.heappush(heap, (r if nxt >= k else r + 1, nxt))
    if current:
        runs.append(current)
    return runs
```
A record smaller than the one just written cannot go into the current run (the run would stop
being sorted), so it waits for the next run; the `(run, key)` ordering keeps it out of the way.
Knuth's *The Art of Computer Programming*, Volume 3, shows the "snowplough" argument for why
random input gives runs of expected length $2 \times$ memory, which halves the number of runs
and can save a whole merge pass. Already-sorted input becomes a single run, and reverse-sorted
input is the worst case. Real engines often prefer a plain in-memory quicksort for pass 0
anyway, because it is cache-friendly; replacement selection's advantage is the long runs.
:::
:::

:::exercise [hard] A Grace hash join that copes with big partitions
Write `grace_hash_join(R, S, n_parts, mem_rows, level=0)` joining lists of `(key, payload)`
pairs on equal keys, with `R` as the build side. It returns `(results, max_build)`, where
`results` is a list of `(key, r_payload, s_payload)` (any order) and `max_build` is the largest
number of `R` rows held in one in-memory hash table.

* If `len(R) <= mem_rows`, or `level == 3` (give up partitioning further), build a hash table on
  `R` and probe it with `S`.
* Otherwise partition both inputs into `n_parts` lists using the given helper
  `part(level, key, n_parts)` (a different hash function at each level), and join each pair of
  partitions recursively with `level + 1`, skipping pairs where either side is empty.

```python starter
import hashlib

def part(level, key, n_parts):
    """Partition number of key at this level: a well-mixed hash, different per level."""
    d = hashlib.blake2b(repr((level, key)).encode(), digest_size=8).digest()
    return int.from_bytes(d, "little") % n_parts

def grace_hash_join(R, S, n_parts, mem_rows, level=0):
    pass
```

```python tests
import random
def brute(R, S):
    return sorted((rk, rp, sp) for rk, rp in R for sk, sp in S if rk == sk)
random.seed(11)
R = [(k, f"r{k}") for k in range(1000)]
S = [(random.randint(0, 1500), f"s{i}") for i in range(3000)]
res, mb = grace_hash_join(R, S, 4, 100)
assert sorted(res) == brute(R, S)
assert mb <= 100, f"every build table should fit in 100 rows, largest was {mb}"
small, mb2 = grace_hash_join(R[:50], S, 4, 100)
assert mb2 == 50 and sorted(small) == brute(R[:50], S), "small inputs need no partitioning"
skew = [(7, f"r{i}") for i in range(500)] + [(k, "x") for k in range(100)]
S2 = [(7, "s7"), (3, "s3"), (99, "s99"), (1000, "none")]
res3, mb3 = grace_hash_join(skew, S2, 4, 50)
assert sorted(res3) == brute(skew, S2), "skewed keys must still join correctly"
assert mb3 >= 500, "500 rows share key 7, so no partitioning can split them"
```

:::hint
Recursion does the work: the function joins small inputs directly and otherwise splits them
and calls itself on each pair of partitions, returning the concatenated results and the
maximum of the children's `max_build`. Why does `level == 3` matter? Try the skewed test
without it.
:::

:::solution
```python
import hashlib

def part(level, key, n_parts):
    d = hashlib.blake2b(repr((level, key)).encode(), digest_size=8).digest()
    return int.from_bytes(d, "little") % n_parts

def grace_hash_join(R, S, n_parts, mem_rows, level=0):
    if len(R) <= mem_rows or level == 3:
        table = {}
        for k, p in R:
            table.setdefault(k, []).append(p)
        results = [(k, rp, sp) for k, sp in S for rp in table.get(k, ())]
        return results, len(R)
    r_parts = [[] for _ in range(n_parts)]
    s_parts = [[] for _ in range(n_parts)]
    for k, p in R:
        r_parts[part(level, k, n_parts)].append((k, p))
    for k, p in S:
        s_parts[part(level, k, n_parts)].append((k, p))
    results, max_build = [], 0
    for rp, sp in zip(r_parts, s_parts):
        if rp and sp:
            out, mb = grace_hash_join(rp, sp, n_parts, mem_rows, level + 1)
            results += out
            max_build = max(max_build, mb)
    return results, max_build
```
Partitioning both sides with the same function at the same level sends equal keys to
partitions with the same number, so pairs of partitions can be joined independently. Using a
*different* function at each level (here, mixing in `level`) matters: rehashing a partition
with the same function would send every row back to a single partition. The functions must
also be well mixed and independent of each other. Python's built-in `hash((level, key))` looks
like it would do, but for small integer keys its values at different levels are correlated
modulo 4, and with it this test's largest build table stays at 179 rows however deep the
recursion goes; a cryptographic-quality hash such as BLAKE2 avoids that. Skipping a pair when
one side is empty is a free optimisation: no row there can find a partner. Skew is the limit of
the method: 500 rows with key 7 always land together, so the recursion must stop somewhere;
real engines then fall back to a block nested-loop join for that partition, or treat very
common keys specially.
:::
:::

:::summary
- A query is parsed, bound, turned into a **logical plan** of relational operators and then a **physical plan** of algorithms; `EXPLAIN QUERY PLAN` and `EXPLAIN` show SQLite's plan and its VDBE bytecode.
- In the **iterator (Volcano) model** every operator offers `open`/`next`/`close` and rows are pulled up the tree; **pipelined** operators stream rows, **blocking** ones (sort, aggregation, hash build) must consume their whole input first.
- **External merge sort** makes sorted runs of $B$ pages, then merges $B-1$ runs at a time; cost is $2N$ per pass, and about $\sqrt{N}$ pages of memory give a two-pass sort.
- Join algorithms: **nested loop** (any condition, costly), **block nested loop** ($M + \lceil M/(B-2)\rceil N$), **index nested loop** (small outer plus index), **sort-merge** (sorted inputs, handle duplicate groups) and **hash / Grace hash** ($3(M+N)$, build on the smaller side, partition with the same hash).
- The right algorithm can be thousands of times faster than the wrong one on the same data.
- **Vectorised** and **compiled** execution remove the per-row overhead of the iterator model in modern in-memory engines.
:::
