---
title: "Column stores"
minutes: 120
objectives:
  - "Compare row and column layouts by the bytes an analytical query must read"
  - "Implement run-length, dictionary, frame-of-reference, delta and bit-packed encodings, and choose a sort order that makes them effective"
  - "Skip data with zone maps and evaluate predicates directly on compressed columns"
  - "Explain vectorised execution with selection vectors, and how it compares with tuple-at-a-time and compiled execution"
  - "Describe how Parquet lays out a file in row groups, column chunks and pages"
---

A retailer's `sales` table has 2 billion rows and 100 columns, about 1.6 TB. An analyst asks for the total
sales amount in Europe in 2025. The query reads three columns: `region`, `year` and `amount`. A database
that stores each *row* contiguously (every system in data-360 did) must read all 1.6 TB from disk to find
those three columns, because they are interleaved with the other 97. A database that stores each *column*
contiguously reads only the three columns, about 48 GB, and because a column of `region` values is very
repetitive, it compresses that to well under 10 GB. Same data, same query, more than a hundred times less
I/O. That gap explains why every analytical database built since about 2005 stores columns: Vertica,
Redshift, BigQuery, Snowflake, ClickHouse, DuckDB, and the Parquet files of every data lake.

## Rows versus columns

A **row store** (the **n-ary storage model**, NSM) lays out each tuple's fields next to each other on a
page, the slotted pages of data-360's lesson 1. A **column store** (the **decomposition storage model**,
DSM) stores each column as its own sequence of values; the $i$-th values of all columns together form row
$i$. A third layout, **PAX** (Partition Attributes Across), keeps a page's rows together but stores them
column by column inside the page, a hybrid that Parquet's row groups follow at a larger scale.

| | Row store | Column store |
|---|---|---|
| Read one whole row | one page | one access per column |
| Insert or update one row | one page write | one write per column |
| Scan 3 of 100 columns | reads all 100 | reads 3 |
| Compression | mixed types per page, moderate | one type per column, excellent |
| Typical workload | **OLTP**: many small transactions on single rows | **OLAP**: few large queries scanning many rows |

Analytical (**OLAP**) queries scan millions of rows but touch few columns, so column stores win them by an
order of magnitude or more. Transactional (**OLTP**) work reads and writes whole rows one at a time, where
row stores win. Many systems keep both: new rows go to a small row-oriented **write store** (or delta
store), which is periodically merged into the compressed, read-optimised column store, the same
write-buffer-then-merge pattern as the LSM trees of data-360's lesson 3. C-Store (Mike Stonebraker and
colleagues, VLDB 2005), the research system behind Vertica, used exactly this design.

Even in memory, layout matters, because the CPU fetches 64-byte cache lines. Here one query runs on the
same data in both layouts:

```python run
import numpy as np, time

n, c = 300_000, 16
rng = np.random.default_rng(0)
rows = rng.integers(0, 100, size=(n, c), dtype=np.int32)       # row layout: row i is contiguous
cols = [np.ascontiguousarray(rows[:, j]) for j in range(c)]    # column layout: column j is contiguous

def q_rows():                     # SELECT SUM(c3) WHERE c7 = 5, on rows
    return int(rows[rows[:, 7] == 5, 3].sum())

def q_cols():                     # the same query on columns
    return int(cols[3][cols[7] == 5].sum())

for name, q in [("row layout", q_rows), ("column layout", q_cols)]:
    t = time.perf_counter()
    for _ in range(20):
        r = q()
    print(f"{name:14}: result {r}, {(time.perf_counter() - t) / 20 * 1000:6.2f} ms per query")
print(f"bytes a row store reads:                  {rows.nbytes:>12,}")
print(f"bytes a column store reads (2 of 16 cols): {cols[3].nbytes + cols[7].nbytes:>12,}")
```

Your timings will vary, but the column version is several times faster even though both are in memory:
reading column 7 from the row layout pulls in a whole 64-byte row per value, so the CPU moves eight times
the data it uses. On disk, the gap is the full ratio of bytes.

The price of columns is **tuple reconstruction**. A query that returns whole rows (`SELECT *`) must
gather values from every column and stitch them together by position. Column stores therefore delay
reconstruction for as long as possible, which is the subject of the third section.

## Compression: making columns small

Values in one column share a type and are often repetitive, sorted or clustered, so **lightweight
encodings** shrink them dramatically while staying cheap to decode (often a few CPU cycles per value, or
none at all, as we will see). The main ones are:

* **Run-length encoding (RLE)**: store a run of equal values as `(value, length)`. Excellent on sorted or
  clustered columns with few distinct values.
* **Dictionary encoding**: store each distinct value once in a **dictionary** and replace each value by
  its small integer **code**. Turns strings into integers; essential for low-cardinality text columns.
* **Bit-packing**: store integers in exactly the number of bits the largest one needs, rather than 32 or
  64. Codes from a dictionary of 10 values need only 4 bits.
* **Frame of reference (FOR)**: subtract the block's minimum (the **base**) from every value, then
  bit-pack the small offsets. Prices from 100 to 100,000 cents need 17 bits, not 64.
* **Delta encoding**: store differences between consecutive values. Sorted timestamps or ids become small
  deltas, which are then bit-packed.

These are often followed by a general-purpose compressor (LZ4, Snappy or Zstandard) over each block.
Here they are on a realistic order table:

```python run
import numpy as np

rng = np.random.default_rng(1)
n = 100_000
day = np.sort(rng.integers(19_000, 19_365, n))                  # order date, days since 1970
names = np.array(["NO", "SE", "DK", "FI", "IS", "DE", "FR", "ES", "IT", "PL"])
country = names[rng.zipf(1.6, n) % 10]
amount = rng.integers(100, 100_000, n)                          # in cents

def rle(col):
    starts = np.flatnonzero(np.r_[True, col[1:] != col[:-1]])
    lengths = np.diff(np.r_[starts, len(col)])
    return col[starts], lengths

def bits(x):
    return max(int(x).bit_length(), 1)

vals, lens = rle(day)
print(f"day     raw {n * 8:>9,} B | RLE {len(vals) * 12:>9,} B ({len(vals)} runs)"
      f" | delta + {bits(np.diff(day).max())}-bit packing {8 + n * bits(np.diff(day).max()) / 8:>9,.0f} B")

dictionary, codes = np.unique(country, return_inverse=True)
raw_c = sum(len(s) for s in country) + 4 * n                     # characters plus 4-byte offsets
w = bits(len(dictionary) - 1)
print(f"country raw {raw_c:>9,} B | dictionary + {w}-bit codes {sum(map(len, dictionary)) + n * w / 8:>9,.0f} B"
      f" | runs if left unsorted: {len(rle(codes)[0]):,}")

base = amount.min()
w = bits(amount.max() - base)
print(f"amount  raw {n * 8:>9,} B | frame of reference, {w}-bit offsets {8 + n * w / 8:>9,.0f} B")
```

The sorted date column collapses to 365 runs; the country column, which is not sorted, has tens of
thousands of short runs, so RLE would *grow* it, but dictionary encoding with 4-bit codes shrinks it by
a factor of about 12. **The sort order of the table decides how well each column compresses**, and it is
a design choice: C-Store let each **projection** (a copy of some columns) have its own sort order, and
modern systems let you declare a sort key or clustering key.

:::example Choosing a sort order
**Problem.** The order table above is queried mostly by country and date. Should rows be sorted by
`day`, by `(country, day)`, or left in arrival order? Measure the runs in each column under each choice.

**Plan.** Count RLE runs (fewer runs means better RLE and tighter zone maps) for `country` and `day`
under the three orders.

**Solution.**

1. Count the runs of each column after applying each candidate sort order.
2. Sorting by a low-cardinality column first turns that column into a handful of runs and leaves the next
   column sorted *within* each run.

```python run
import numpy as np
rng = np.random.default_rng(1)
n = 100_000
day = rng.integers(19_000, 19_365, n)
country = np.array(["NO", "SE", "DK", "FI", "IS", "DE", "FR", "ES", "IT", "PL"])[rng.zipf(1.6, n) % 10]

def runs(col):
    return int(1 + np.count_nonzero(col[1:] != col[:-1]))

orders = {"arrival order": np.arange(n),
          "by day": np.argsort(day, kind="stable"),
          "by (country, day)": np.lexsort((day, country))}
for name, idx in orders.items():
    print(f"{name:18}: country {runs(country[idx]):>6,} runs | day {runs(day[idx]):>6,} runs")
```

3. By `day`: the date column becomes 365 runs, but `country` stays scattered (about three rows in four start a
   new run).
4. By `(country, day)`: country becomes 10 runs, and day becomes at most 365 runs per country, about
   3,650 in total.

**Check.** `(country, day)` compresses both columns well and also clusters each country's rows into one
contiguous range, which the zone maps of the next section exploit. The trade-off: queries that filter on
date alone now find each day's rows in 10 places instead of one, and a second projection sorted by `day`
would serve them.
:::

## Skipping data and computing on compressed columns

The fastest data to process is data you never read. Column stores use three techniques.

**Zone maps.** For each block of a column (a few thousand values, or a Parquet page or row group), store
its minimum and maximum. A predicate such as `amount > 90000` skips every block whose maximum is at most
90,000 without reading it. Zone maps (also called min/max indexes, small materialised aggregates, or block
range indexes) are tiny and cost nothing to maintain on append-only data, but they only help when the
column is sorted or clustered: on random data every block spans nearly the whole range.

**Predicates on encoded values.** With an **order-preserving dictionary** (codes assigned in sorted order
of the values), `country = 'NO'` becomes `code == 4` and `country BETWEEN 'DE' AND 'FI'` becomes a range
of codes: integer comparisons on 4-bit codes instead of string comparisons. On an RLE column, a predicate
is evaluated once per *run*, and `SUM(amount) GROUP BY country` over a column sorted by country needs one
addition per run boundary from prefix sums. Daniel Abadi, Samuel Madden and Miguel Ferreira showed in
*Integrating Compression and Execution in Column-Oriented Database Systems* (SIGMOD 2006) that operating
directly on compressed data is a large part of why column stores are fast.

**Late materialisation.** Instead of building rows early, an operator produces a **position list** (or
bitmap) of matching row numbers; the next predicate reads its column only at those positions; values of
output columns are fetched only for the final survivors. Early materialisation would decode and copy
every column of every row that the first predicate passes.

```python run
import numpy as np, bisect
rng = np.random.default_rng(5)
n, B = 1_000_000, 4096
names = sorted(["NO", "SE", "DK", "FI", "IS", "DE", "FR", "ES", "IT", "PL"])
country = np.array(names)[np.sort(rng.integers(0, 10, n))]     # clustered by country
amount = rng.integers(100, 100_000, n)

# order-preserving dictionary: code = position in the sorted list of distinct values
codes = np.searchsorted(names, country).astype(np.uint8)
lo, hi = bisect.bisect_left(names, "DE"), bisect.bisect_right(names, "FI") - 1
print(f"country BETWEEN 'DE' AND 'FI'  ->  {lo} <= code <= {hi}")

# zone maps on the code column
blocks = [(s, codes[s:s + B].min(), codes[s:s + B].max()) for s in range(0, n, B)]
read = [s for s, mn, mx in blocks if mx >= lo and mn <= hi]
print(f"zone maps: read {len(read)} of {len(blocks)} blocks")

# late materialisation: positions first, then fetch amount only for the survivors
positions = np.concatenate([s + np.flatnonzero((codes[s:s + B] >= lo) & (codes[s:s + B] <= hi))
                            for s in read])
total = int(amount[positions].sum())
check = int(amount[(country >= "DE") & (country <= "FI")].sum())
print(f"{len(positions):,} matching rows, SUM(amount) = {total:,} (check: {check:,})")
```

Four of the ten countries (DE, DK, ES and FI) fall in the range, so about 60% of the blocks are skipped
outright, every remaining comparison is on one-byte codes, and the `amount` column is touched only at matching positions.

## Vectorised execution

Reading less data is half the story; the other half is processing it fast once it is in memory. The
iterator model of data-360's lesson 4 calls `next()` once per row per operator: for a filter, a projection
and an aggregate that is several virtual function calls per row, each a branch the CPU cannot predict
well, and none of the per-row work can use **SIMD** instructions (which apply one operation to 4 to 16
values at once). Peter Boncz, Marcin Zukowski and Niels Nes measured, in *MonetDB/X100: Hyper-Pipelining
Query Execution* (CIDR 2005), that a traditional engine spent most of its time on this interpretation
overhead rather than on the arithmetic.

**Vectorised execution** keeps the iterator model but makes each `next()` return a **vector** (a batch)
of about a thousand values per column. Each operator is a loop of **primitives**: tight, type-specialised
functions such as "compare a vector of 32-bit integers with a constant" that the compiler turns into SIMD
code. The interpretation cost is paid once per vector instead of once per value. A vector of about a
thousand values is large enough to amortise the overhead and small enough that all the vectors an
operator pipeline uses at once stay in the CPU's L1 or L2 cache.

Filters produce a **selection vector**: the positions within the current vector that passed. Later
operators read only those positions, so the data is not copied or compacted after every filter.

```python run
import time, numpy as np
rng = np.random.default_rng(2)
n = 200_000
price = rng.integers(1, 1000, n)
qty = rng.integers(1, 10, n)
disc = rng.integers(0, 30, n)
# query: SELECT SUM(price * qty) WHERE disc < 10

class Scan:                                   # tuple at a time: the iterator model
    def __init__(self):
        self.i = 0
    def next(self):
        if self.i == n:
            return None
        r = (price[self.i], qty[self.i], disc[self.i])
        self.i += 1
        return r

class Filter:
    def __init__(self, child):
        self.child = child
    def next(self):
        while (r := self.child.next()) is not None:
            if r[2] < 10:
                return r
        return None

def tuple_at_a_time():
    op, total = Filter(Scan()), 0
    while (r := op.next()) is not None:
        total += int(r[0]) * int(r[1])
    return total

def vector_at_a_time(V=1024):
    total = 0
    for s in range(0, n, V):
        p, q, d = price[s:s + V], qty[s:s + V], disc[s:s + V]
        sel = np.flatnonzero(d < 10)          # selection vector
        total += int((p[sel] * q[sel]).sum()) # primitives touch only selected positions
    return total

for f in (tuple_at_a_time, vector_at_a_time):
    t = time.perf_counter()
    r = f()
    dt = time.perf_counter() - t
    print(f"{f.__name__:16} total = {r:,}  {dt * 1000:8.1f} ms  ({dt / n * 1e9:8.1f} ns per row)")
```

In Python the gap is exaggerated, because each interpreted step costs far more than in a compiled engine;
in C++ engines the measured difference between tuple-at-a-time and vectorised execution is typically 10 to
50 times. The *shape* of the lesson is the same: pay the per-call overhead per vector, not per row.

The other route to the same goal is **query compilation**: generate machine code for each query so that a
whole pipeline (scan, filter, aggregate) becomes one loop with the row's values held in CPU registers.
Thomas Neumann's *Efficiently Compiling Efficient Query Plans for Modern Hardware* (VLDB 2011, the HyPer
system) made this practical, and Spark's whole-stage code generation (lesson 2) follows it. Timo Kersten
and colleagues compared the two head to head in *Everything You Always Wanted to Know About Compiled and
Vectorized Queries But Were Afraid to Ask* (VLDB 2018): compiled code wins on computation-heavy queries,
vectorised code on queries that wait on memory (such as large hash joins), and both beat tuple-at-a-time
interpretation by a wide margin. DuckDB, ClickHouse, Snowflake and Velox are vectorised; HyPer and Umbra
compile; several systems mix the two.

## File formats and real systems

On a data lake, the column store is a *file format*. **Apache Parquet**, derived from the nested record
encoding in Sergey Melnik and colleagues' *Dremel* (VLDB 2010), is the most common:

```text
 Parquet file
 +-----------------------------------------------------------+
 | "PAR1"                                                    |
 | row group 0  (e.g. 128 MB of rows)                        |
 |   column chunk: day      [page][page][page]...            |
 |   column chunk: country  [dictionary page][page][page]... |
 |   column chunk: amount   [page][page]...                  |
 | row group 1                                               |
 |   ...                                                     |
 | footer: schema, and for every row group and column chunk: |
 |   offsets, encodings, row counts, min / max / null count  |
 | footer length, "PAR1"                                     |
 +-----------------------------------------------------------+
```

* A **row group** holds a horizontal slice of the table (the PAX idea at file scale); within it, each
  column is a contiguous **column chunk**, split into **pages** of about 1 MB that are the unit of
  encoding and compression.
* The **footer** at the end holds the schema and per-chunk statistics. A reader first fetches the footer,
  then reads only the column chunks it needs from only the row groups whose min/max statistics can match:
  column pruning plus zone maps, before a single data page is read.
* Encodings include dictionary (falling back to plain when the dictionary grows too big), a hybrid of RLE
  and bit-packing for dictionary codes and for the **definition and repetition levels** that encode
  nulls and nested structures, and delta encodings for integers.

**ORC** is a similar format (stripes instead of row groups, with lightweight indexes every 10,000 rows).
**Apache Arrow** is the matching *in-memory* columnar format: a standard layout of column buffers that
engines in different languages can share without copying or converting, so that, say, a DuckDB result
becomes a pandas DataFrame at no cost.

Row stores borrow the idea too. A **covering index** is a narrow, sorted copy of a few columns, a little
like a C-Store projection: if it contains every column a query needs, the engine never reads the wide
table. SQLite shows the switch:

```python run
import sqlite3, random
con = sqlite3.connect(":memory:")
con.execute("CREATE TABLE sales(id INTEGER PRIMARY KEY, region TEXT, year INT, amount REAL, note TEXT)")
rng = random.Random(3)
con.executemany("INSERT INTO sales(region, year, amount, note) VALUES (?, ?, ?, ?)",
                [(rng.choice(["EU", "US", "APAC", "LATAM"]), rng.randint(2020, 2025),
                  rng.randint(1, 10_000) / 100, "x" * 200) for _ in range(50_000)])
q = "SELECT SUM(amount) FROM sales WHERE region = 'EU' AND year = 2025"
pages_table = con.execute("PRAGMA page_count").fetchone()[0]
print("plan without index:", con.execute("EXPLAIN QUERY PLAN " + q).fetchall()[0][3])
con.execute("CREATE INDEX narrow ON sales(region, year, amount)")
pages_index = con.execute("PRAGMA page_count").fetchone()[0] - pages_table
print("plan with index:   ", con.execute("EXPLAIN QUERY PLAN " + q).fetchall()[0][3])
print(f"table: {pages_table} pages, covering index: {pages_index} pages")
print("SUM(amount) =", round(con.execute(q).fetchone()[0], 2))
```

The covering index is a fraction of the table's size, and the query reads only the slice of it for
`('EU', 2025)`. A column store gives every column this narrowness, without having to predict the queries.

:::example How many bytes does the query read?
**Problem.** The opening's `sales` table: 2 billion rows, 100 columns of 8 bytes on average, stored as
Parquet sorted by `(region, date)`. The query `SUM(amount) WHERE region = 'EU' AND year = 2025` has four
regions (EU is a quarter of rows) and seven years of data evenly spread. Amounts fit in 24 bits with frame
of reference. Estimate the bytes read by a row store, a plain column store, and Parquet with pruning.

**Plan.** Multiply rows by bytes per value for the columns each layout reads, then apply the zone-map
skipping that the sort order allows.

**Solution.**

```python run
rows = 2_000_000_000
row_store = rows * 100 * 8
plain_columns = rows * 3 * 8
# Parquet: region and year are nearly free (RLE runs in sorted data; row-group statistics
# skip non-matching groups), so only the matching row groups' amount chunks are decoded.
fraction = (1 / 4) * (1 / 7)                   # EU rows of 2025, contiguous thanks to the sort
parquet = rows * fraction * 24 / 8             # 24-bit packed amounts in matching row groups
for name, b in [("row store", row_store), ("columns, uncompressed", plain_columns),
                ("Parquet, pruned + encoded", parquet)]:
    print(f"{name:26} {b / 1e9:9.1f} GB   ({b / row_store:9.4%} of the row store)")
```

1. The row store reads every byte: 1.6 TB.
2. Uncompressed columns read 3 of 100 columns: 48 GB.
3. Sorted by region then date, the EU 2025 rows sit in a contiguous range of row groups, which the footer
   statistics find; only those row groups' `amount` chunks are read and decoded: about 0.2 GB.

**Check.** The last figure ignores page headers, the footer and row groups that straddle a boundary, so
the real number is a little higher, but the ratio of thousands to one is genuine. It depends on the
**sort order**: in arrival order, every row group would contain some EU rows from 2025, and the pruned
estimate would rise back to about 7 GB (all `amount` chunks, plus the region and year columns).
:::

:::warning Common mistakes
- **`SELECT *` on a column store.** It reads and reconstructs every column, throwing away the advantage.
  Name the columns you need.
- **Ignoring sort order.** RLE and zone maps help only on sorted or clustered columns. On data in
  arrival order, a zone map on a random column skips nothing.
- **Many tiny files or row groups.** Each Parquet file has a footer to read, and each row group per-column
  overhead; thousands of 1 MB files are far slower than a few files of hundreds of megabytes (lesson 5
  returns to this "small files problem").
- **Single-row updates on a column store.** Updating one row touches one block per column and often
  rewrites whole compressed blocks. Batch writes; use the write store or a lakehouse merge.
- **Comparing raw sizes.** A dictionary-encoded column's cost is its codes *plus* its dictionary; a
  high-cardinality column (unique ids) gains nothing from a dictionary.
- **Assuming vectorised means SIMD everywhere.** Vectorisation removes interpretation overhead; SIMD is a
  bonus for primitives the compiler can vectorise. Branchy code over selection vectors may not use SIMD.
:::

:::quiz Quick check
- q: "A table has 50 columns of equal width. A query reads 2 of them and scans every row. Ignoring compression, roughly how many times fewer bytes does a column store read than a row store?"
  options: ["2", "25", "50", "100"]
  answer: B
  solution: |
    1. The row store must read all 50 columns of every row.
    2. The column store reads only 2 columns of every row.
    3. 50 / 2 = **25** times fewer bytes. 50 would be the ratio for a one-column query.
- q: "Which encodings would shrink a column of 10 million order timestamps, sorted ascending and mostly unique? Select all that apply."
  type: multi
  options: ["Delta encoding followed by bit-packing", "Run-length encoding", "Frame of reference on each block", "Dictionary encoding"]
  answer: [A, C]
  solution: |
    1. A: consecutive sorted timestamps differ by small amounts, so the deltas need few bits.
    2. B: mostly unique values give runs of length 1; RLE would roughly double the size.
    3. C: within a block, sorted values lie in a narrow range, so offsets from the block minimum are small.
    4. D: with mostly unique values the dictionary is as big as the column, and the codes come on top.
- q: "Zone maps on the `price` column skip almost nothing for `price > 990`. What is the most likely reason?"
  options: ["The blocks are too small", "The column is not sorted or clustered, so every block contains both small and large prices", "Zone maps only work on strings", "The predicate needs a dictionary"]
  answer: B
  solution: |
    1. A block is skipped only if its maximum is at most 990.
    2. If prices are scattered in arrival order, almost every block of a few thousand rows contains some price above 990, so its maximum is above 990 and it must be read.
    3. Sorting or clustering by price (or a correlated column) is what makes zone maps effective: **B**. Smaller blocks (A) help only a little on random data.
- q: "Why does a vectorised engine use vectors of about a thousand values rather than one value or a whole column?"
  options: ["One value pays interpretation overhead per row; a whole column's intermediates do not fit in the CPU cache", "Because disks transfer 1,000 values at a time", "SIMD registers hold exactly 1,000 values", "It is required by the SQL standard"]
  answer: A
  solution: |
    1. One value per call is the tuple-at-a-time model: per-call overhead dominates.
    2. A whole column per call (the original MonetDB approach) materialises huge intermediate results in main memory, so every operator waits on memory.
    3. About a thousand values amortises the overhead while keeping each operator's vectors in L1 or L2 cache: **A**. SIMD registers hold 4 to 16 values, not 1,000 (C).
:::

## Exercises

:::exercise [easy] Run-length encoding
Write `rle_encode(values)`, which returns a list of `(value, run_length)` pairs, and `rle_decode(runs)`,
which turns such a list back into the original list.

```python starter
def rle_encode(values):
    pass

def rle_decode(runs):
    pass
```

```python tests
assert rle_encode(["a", "a", "b", "a", "a", "a"]) == [("a", 2), ("b", 1), ("a", 3)]
assert rle_encode([]) == []
assert rle_decode([("x", 3), ("y", 1)]) == ["x", "x", "x", "y"]
import random
rng = random.Random(0)
data = sorted(rng.choice("abcd") for _ in range(1000))
assert rle_decode(rle_encode(data)) == data
assert len(rle_encode(data)) == 4, "sorted data with 4 distinct values gives 4 runs"
```

:::solution
```python
def rle_encode(values):
    runs = []
    for v in values:
        if runs and runs[-1][0] == v:
            runs[-1] = (v, runs[-1][1] + 1)
        else:
            runs.append((v, 1))
    return runs

def rle_decode(runs):
    out = []
    for v, n in runs:
        out.extend([v] * n)
    return out
```
Each value either extends the current run or starts a new one. Sorting the 1,000 values first leaves only
one run per distinct value, which is why sort order matters so much for RLE.
:::
:::

:::exercise [easy] Frame of reference
Write `for_encode(values)` returning `(base, width, offsets)`: `base` is the minimum, `offsets` are the
values minus `base`, and `width` is the number of bits needed for the largest offset (`int.bit_length`),
but at least 1. Also write `for_bytes(n, width)`, the bytes needed to store `n` offsets of `width` bits,
rounded up to a whole byte, plus 8 bytes for the base.

```python starter
def for_encode(values):
    pass

def for_bytes(n, width):
    pass
```

```python tests
assert for_encode([1000, 1003, 1001]) == (1000, 2, [0, 3, 1])
assert for_encode([7, 7, 7]) == (7, 1, [0, 0, 0]), "all equal still needs 1 bit per value"
assert for_encode([100, 100_000])[1] == 17
assert for_bytes(3, 2) == 9
assert for_bytes(100_000, 17) == 212_508
```

:::solution
```python
def for_encode(values):
    base = min(values)
    offsets = [v - base for v in values]
    width = max(max(offsets).bit_length(), 1)
    return base, width, offsets

def for_bytes(n, width):
    return 8 + (n * width + 7) // 8
```
Subtracting the base turns large numbers that lie close together into small numbers, and bit-packing
then spends only as many bits as the *spread* of the values needs. Real formats do this per block of a few
thousand values, so a block of nearby values gets a small width even if the column as a whole spans a
wide range.
:::
:::

:::exercise [medium] Range predicates on dictionary codes
Write `dict_encode(values)` returning `(dictionary, codes)`, where `dictionary` is the sorted list of
distinct values and each code is the value's position in it (an order-preserving dictionary). Then write
`select_range(dictionary, codes, lo, hi)` returning the list of row positions whose value `v` satisfies
`lo <= v <= hi`, by translating the bounds into codes once and comparing only integer codes.

```python starter
import bisect

def dict_encode(values):
    pass

def select_range(dictionary, codes, lo, hi):
    pass
```

```python tests
d, c = dict_encode(["pear", "apple", "fig", "apple", "kiwi"])
assert d == ["apple", "fig", "kiwi", "pear"] and c == [3, 0, 1, 0, 2]
assert select_range(d, c, "b", "kz") == [2, 4], "fig and kiwi"
assert select_range(d, c, "apple", "apple") == [1, 3]
assert select_range(d, c, "q", "z") == []
import random
rng = random.Random(1)
vals = ["".join(rng.choice("abc") for _ in range(3)) for _ in range(500)]
d, c = dict_encode(vals)
assert select_range(d, c, "abc", "bca") == [i for i, v in enumerate(vals) if "abc" <= v <= "bca"]
```

:::hint
`bisect_left(dictionary, lo)` is the first code whose value is `>= lo`; `bisect_right(dictionary, hi) - 1`
is the last code whose value is `<= hi`.
:::

:::solution
```python
import bisect

def dict_encode(values):
    dictionary = sorted(set(values))
    index = {v: i for i, v in enumerate(dictionary)}
    return dictionary, [index[v] for v in values]

def select_range(dictionary, codes, lo, hi):
    clo = bisect.bisect_left(dictionary, lo)
    chi = bisect.bisect_right(dictionary, hi) - 1
    return [i for i, code in enumerate(codes) if clo <= code <= chi]
```
Because codes are assigned in sorted order of the values, a range of values is a range of codes, and the
string comparisons happen only twice (two binary searches in the dictionary) instead of once per row. With
codes assigned in order of first appearance, an equality test would still work, but a range test would
need a lookup per row.
:::
:::

:::exercise [medium] Zone maps
Write `build_zone_map(col, B)` returning a list of `(min, max)` pairs, one per block of `B` consecutive
values (the last block may be shorter), and `scan_between(col, zone_map, B, lo, hi)` returning
`(positions, blocks_read)`: the sorted positions with `lo <= col[i] <= hi`, reading only blocks whose
range can overlap `[lo, hi]`, and how many blocks were read.

```python starter
def build_zone_map(col, B):
    pass

def scan_between(col, zone_map, B, lo, hi):
    pass
```

```python tests
col = [5, 1, 3, 10, 12, 11, 20, 25, 21, 2]
zm = build_zone_map(col, 3)
assert zm == [(1, 5), (10, 12), (20, 25), (2, 2)]
assert scan_between(col, zm, 3, 10, 11) == ([3, 5], 1)
assert scan_between(col, zm, 3, 2, 4) == ([2, 9], 2)
import random
rng = random.Random(2)
data = sorted(rng.randrange(10**6) for _ in range(100_000))
zm = build_zone_map(data, 1000)
pos, blocks = scan_between(data, zm, 1000, 250_000, 260_000)
assert pos == [i for i, v in enumerate(data) if 250_000 <= v <= 260_000]
assert blocks <= 3, "sorted data: only the blocks around the range"
rng.shuffle(data)
zm = build_zone_map(data, 1000)
assert scan_between(data, zm, 1000, 250_000, 260_000)[1] == 100, "shuffled data: nothing skipped"
```

:::solution
```python
def build_zone_map(col, B):
    return [(min(col[s:s + B]), max(col[s:s + B])) for s in range(0, len(col), B)]

def scan_between(col, zone_map, B, lo, hi):
    positions, read = [], 0
    for b, (mn, mx) in enumerate(zone_map):
        if mx < lo or mn > hi:
            continue                          # the block cannot contain a match
        read += 1
        start = b * B
        for i in range(start, min(start + B, len(col))):
            if lo <= col[i] <= hi:
                positions.append(i)
    return positions, read
```
A block can be skipped exactly when its range `[mn, mx]` does not overlap `[lo, hi]`. On sorted data a
narrow range touches one or two blocks; after shuffling, every block of 1,000 random values spans nearly
the whole domain, so all 100 blocks are read. Zone maps are free to keep, but they only pay off on data
laid out to match the predicates.
:::
:::

:::exercise [hard] Selection vectors
Write `vectorised_query(a, b, c, x, y, V)` computing `SUM(c) WHERE a < x AND b == y` over NumPy arrays,
`V` rows at a time. Within each vector, evaluate `a < x` on all rows to get a selection vector of
positions, then evaluate `b == y` **only at the selected positions**, then sum `c` at the surviving
positions. Return `(total, comparisons)`, where `total` is a Python `int` and `comparisons` counts every
element comparison performed (the vector's length for the first predicate, plus the selection vector's
length for the second).

```python starter
import numpy as np

def vectorised_query(a, b, c, x, y, V):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
n = 10_000
a = rng.integers(0, 100, n); b = rng.integers(0, 5, n); c = rng.integers(1, 1000, n)
for V in (1, 7, 1024, 50_000):
    total, comps = vectorised_query(a, b, c, 20, 3, V)
    assert total == int(c[(a < 20) & (b == 3)].sum()), V
    assert isinstance(total, int)
    assert comps == n + int((a < 20).sum()), f"evaluate b == y only on selected rows (V={V})"
assert vectorised_query(a[:0], b[:0], c[:0], 1, 1, 8) == (0, 0)
```

:::hint
`sel = np.flatnonzero(a_chunk < x)` gives positions; `sel2 = sel[b_chunk[sel] == y]` filters them again
without touching unselected rows; `c_chunk[sel2].sum()` finishes.
:::

:::solution
```python
import numpy as np

def vectorised_query(a, b, c, x, y, V):
    total, comps = 0, 0
    for s in range(0, len(a), V):
        av, bv, cv = a[s:s + V], b[s:s + V], c[s:s + V]
        sel = np.flatnonzero(av < x)              # first predicate on the whole vector
        comps += len(av)
        comps += len(sel)                         # second predicate: one test per survivor
        sel = sel[bv[sel] == y]
        total += int(cv[sel].sum())
    return total, comps
```
The selection vector carries positions from one primitive to the next, so the second predicate touches
only the 20% of rows that passed the first, and `c` is read only for final survivors: late
materialisation inside a vector. The order of predicates matters for the same reason, and engines put the
most selective cheap predicate first. Converting the sum with `int()` avoids returning a NumPy scalar.
:::
:::

:::exercise [hard] Bit-packing
Write `bitpack(values, width)` that packs non-negative integers, each below `2 ** width`, into a `bytes`
object of `ceil(n * width / 8)` bytes: value `i` occupies stream bits `i * width` to `(i + 1) * width - 1`,
least significant bit first, and stream bit `k` is bit `k % 8` of byte `k // 8`. Raise `ValueError` if a
value does not fit. Write `bitunpack(data, width, n)` that recovers the `n` values.

```python starter
def bitpack(values, width):
    pass

def bitunpack(data, width, n):
    pass
```

```python tests
assert bitpack([1, 2, 3], 2) == bytes([0b00111001])
assert bitpack([5], 3) == bytes([5])
assert bitpack([255, 1], 8) == bytes([255, 1])
assert bitpack([1] * 9, 1) == bytes([255, 1])
assert bitunpack(bytes([0b00111001]), 2, 3) == [1, 2, 3]
import random
rng = random.Random(5)
for w in (1, 3, 7, 13, 31):
    vals = [rng.randrange(2 ** w) for _ in range(1001)]
    packed = bitpack(vals, w)
    assert len(packed) == (1001 * w + 7) // 8
    assert bitunpack(packed, w, 1001) == vals, w
try:
    bitpack([4], 2)
    assert False, "4 does not fit in 2 bits"
except ValueError:
    pass
assert bitpack([], 5) == b""
```

:::hint
Python integers have no size limit, so one simple approach builds one big integer: add `v << (i * width)`
for each value, then convert with `.to_bytes(length, "little")`. Unpacking reverses it with
`int.from_bytes(data, "little")`, a shift and a mask `(1 << width) - 1`.
:::

:::solution
```python
def bitpack(values, width):
    acc = 0
    for i, v in enumerate(values):
        if not 0 <= v < (1 << width):
            raise ValueError(f"{v} does not fit in {width} bits")
        acc |= v << (i * width)
    return acc.to_bytes((len(values) * width + 7) // 8, "little")

def bitunpack(data, width, n):
    acc = int.from_bytes(data, "little")
    mask = (1 << width) - 1
    return [(acc >> (i * width)) & mask for i in range(n)]
```
Little-endian byte order with least-significant-bit-first packing makes "bit `k` of the stream" equal to
"bit `k` of one big little-endian integer", so a single shift places each value. Real engines do the same
with 64-bit words and unrolled, SIMD-friendly loops specialised for each width (the "bit-packing kernels"
in Parquet and ORC readers), decoding tens of values per instruction. Packing 1,001 values of 13 bits
takes 1,627 bytes instead of 8,008 for 64-bit integers.
:::
:::

:::summary
- **Column stores** read only the columns a query needs; for analytical scans over wide tables this cuts
  I/O by one to two orders of magnitude, at the cost of slower single-row writes and **tuple
  reconstruction**.
- Columns compress well with lightweight encodings: **RLE**, **dictionary**, **bit-packing**, **frame of
  reference** and **delta**; the table's **sort order** decides how well they and zone maps work.
- **Zone maps** skip blocks whose min/max cannot match; **order-preserving dictionaries** turn predicates
  into integer comparisons; **late materialisation** passes positions instead of rows.
- **Vectorised execution** processes about a thousand values per operator call with tight primitives and
  **selection vectors**; **query compilation** fuses pipelines into register-resident loops; both beat
  tuple-at-a-time interpretation.
- **Parquet** files hold **row groups** of **column chunks** of **pages**, with a footer of schema and
  statistics that lets readers prune columns and row groups; **Arrow** is the shared in-memory columnar
  format.
:::
