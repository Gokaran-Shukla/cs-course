---
title: "LSM trees"
minutes: 100
objectives:
  - "Define write, read and space amplification and compute them for a B+ tree and an LSM tree"
  - "Trace writes, deletes and reads through a memtable, a write-ahead log and a stack of SSTables"
  - "Size a Bloom filter for a target false-positive rate and explain why it makes point lookups cheap"
  - "Compare size-tiered and leveled compaction, and choose between a B+ tree and an LSM tree for a workload"
---

A fleet of 100,000 delivery vans reports its position every second. That is 100,000 inserts
per second, all day, into one table, with keys `(van_id, timestamp)` arriving in no useful
order across vans. Put that table in a B+ tree and each insert lands in a random leaf: read an
8 KB page, add 40 bytes, and sooner or later write the whole 8 KB page back. The disk spends
its life doing small random writes, which is exactly what storage hardware is worst at, and
an SSD wears out faster too. The systems that store messages, metrics, logs and event streams
at large scale, such as Google's Bigtable, Apache Cassandra, HBase, LevelDB and Meta's
RocksDB, use a different structure: the **log-structured merge tree** (**LSM tree**),
introduced by Patrick O'Neil and colleagues in 1996. Its big idea fits in a sentence: never
update anything in place; buffer writes in memory, write them out as sorted files, and merge
the files in the background.

## The cost of updating in place

Three numbers describe how a storage structure spends I/O. Each is a ratio, so smaller is
better and 1 is ideal.

* **Write amplification**: bytes written to storage ÷ bytes of data the application wrote.
* **Read amplification**: storage reads (or places searched) per lookup ÷ the minimum, one.
* **Space amplification**: bytes on storage ÷ bytes of live data.

For a B+ tree, read amplification is excellent: one search touches one path, and usually only
the leaf misses the buffer pool. Space amplification is moderate: leaves are about 70% full
(lesson 2), so about 1.4. Write amplification is the weak spot. Changing one 40-byte entry
dirties an 8 KB page; if that page is written back before another change to it arrives, the
disk wrote 8,192 bytes to record 40, an amplification of about 200. The log adds the change
again (lesson 7). When updates are spread across a table much larger than the buffer pool,
almost every insert costs a random page write.

Sequential writes, in contrast, are cheap, and they write each byte once. A pure log, where
every write is appended to the end of a file, has write amplification 1, but a lookup must
scan the whole log: terrible read amplification. The LSM tree sits between these extremes and
lets you tune where.

## Memtable, log and SSTables

An LSM tree has an in-memory part and an on-disk part.

1. **Writes** go to two places: appended to a **write-ahead log** on disk (sequential, for
   durability, exactly the idea of data-260 and lesson 7), and inserted into the **memtable**,
   a sorted in-memory structure, usually a skip list or a balanced tree. That is the whole cost
   of a write: one sequential append and one memory insert.
2. When the memtable reaches a size limit (64 MB is a common default), it is frozen and
   **flushed**: its entries are written out, in key order, as a new **SSTable** (**sorted
   string table**, a name from Bigtable). An SSTable is **immutable**: once written it is never
   changed. It contains data blocks of sorted key-value pairs, a small **index block** giving
   the first key of each data block (so a lookup reads one block, not the file), and a Bloom
   filter (next section). After the flush, the log for those entries can be discarded.
3. **Updates** are just writes of a newer version: the old version stays in an older SSTable
   until compaction removes it. **Deletes** are writes too: they store a special marker called
   a **tombstone**, which says "this key is deleted as of now" and hides older versions.
4. **Reads** search from newest to oldest: the memtable first, then SSTables from the most
   recent flush backwards. The first version found is the current one; if it is a tombstone,
   the key does not exist.
5. **Compaction** (later in this lesson) merges SSTables in the background so that reads
   do not have to check an ever-growing pile of files.

```text
  put / delete ──► write-ahead log (append)       get ──► memtable ──► SST 7 ──► SST 6 ──► ... (newest first)
               └─► memtable (sorted, in memory)                 first version found wins
                         │ full
                         ▼ flush (sequential write)
     disk:   [SST 7] [SST 6] [SST 5] ...  ──compaction──►  fewer, larger SSTables
```

Here is a working model. SSTables are sorted lists searched by binary search; `written`
counts entries written to disk, so we can measure write amplification.

```python run
import bisect, heapq

TOMBSTONE = object()            # marks a deleted key

class SSTable:
    """An immutable sorted run of (key, value) pairs."""
    def __init__(self, items):
        self.keys = [k for k, _ in items]
        self.vals = [v for _, v in items]
    def get(self, key):
        i = bisect.bisect_left(self.keys, key)
        if i < len(self.keys) and self.keys[i] == key:
            return True, self.vals[i]
        return False, None
    def __len__(self):
        return len(self.keys)

class LSMTree:
    def __init__(self, memtable_limit=4):
        self.limit = memtable_limit
        self.wal = []                   # append-only log (fsync'ed on a real disk)
        self.memtable = {}              # real engines: a skip list or balanced tree
        self.runs = []                  # SSTables, newest first
        self.written = 0                # entries written to SSTables

    def put(self, key, value):
        self.wal.append((key, value))
        self.memtable[key] = value
        if len(self.memtable) >= self.limit:
            self.flush()

    def delete(self, key):
        self.put(key, TOMBSTONE)        # a delete is a write

    def flush(self):
        run = SSTable(sorted(self.memtable.items()))
        self.runs.insert(0, run)
        self.written += len(run)
        self.memtable, self.wal = {}, []    # the log may go once the run is durable

    def get(self, key):
        probes = 0
        if key in self.memtable:
            v = self.memtable[key]
            return (None if v is TOMBSTONE else v), probes
        for run in self.runs:           # newest first: the first hit is the latest version
            probes += 1
            found, v = run.get(key)
            if found:
                return (None if v is TOMBSTONE else v), probes
        return None, probes

    def compact(self):
        """Merge every run into one, keeping the newest version, dropping tombstones."""
        def tagged(run, age):
            for k, v in zip(run.keys, run.vals):
                yield k, age, v                     # age 0 = newest run
        merged, last = [], None
        for k, age, v in heapq.merge(*(tagged(r, a) for a, r in enumerate(self.runs))):
            if k == last:
                continue                            # an older version of a key we kept
            last = k
            if v is not TOMBSTONE:
                merged.append((k, v))
        self.runs = [SSTable(merged)]
        self.written += len(merged)

def show(v):
    return "<tomb>" if v is TOMBSTONE else v

db = LSMTree(memtable_limit=3)
for k, v in [("ali", 1), ("bea", 2), ("cy", 3), ("ali", 10), ("dov", 4), ("bea", 20)]:
    db.put(k, v)
db.delete("cy")
print("memtable:", {k: show(v) for k, v in db.memtable.items()})
for i, r in enumerate(db.runs):
    print(f"SSTable {i} (0 = newest):", [(k, show(v)) for k, v in zip(r.keys, r.vals)])
for key in ["ali", "bea", "cy", "dov", "eve"]:
    value, probes = db.get(key)
    print(f"get({key!r}) -> {value!s:5}  SSTables searched: {probes}")
db.flush()
db.compact()
print("after compaction:", list(zip(db.runs[0].keys, db.runs[0].vals)))
print("entries written to disk in total:", db.written, "for", 7, "writes by the user")
```

Look at the two misses. `cy` was answered by the memtable: its tombstone hides the `3` still
sitting in the oldest SSTable. `eve` does not exist, and finding that out cost a search of
*every* SSTable. Absent keys are the worst case for an LSM tree, and the next section fixes
them. `compact` merges the sorted runs with `heapq.merge`, a $k$-way merge that streams
through all runs at once in key order; tagging each entry with its run's age makes the newest
version of each key come out first.

:::example Tracing an LSM tree by hand
**Problem.** A memtable flushes when it holds 2 keys. Starting empty, apply
`put(a,1) put(b,2) put(a,3) del(b) put(c,5) put(b,6)`. What is in the memtable and the
SSTables, what does `get(b)` return and how many SSTables does it search, and what does a full
compaction leave?

**Plan.** Apply each write to the memtable; whenever it holds 2 keys, write it out sorted as a
new, newest SSTable and empty it.

**Solution.**

1. `put(a,1)`, `put(b,2)`: the memtable `{a:1, b:2}` is full; flush SSTable **S1** = `[a:1, b:2]`.
2. `put(a,3)`, `del(b)`: memtable `{a:3, b:†}` (`†` = tombstone); flush **S2** = `[a:3, b:†]`.
3. `put(c,5)`, `put(b,6)`: memtable `{c:5, b:6}`; flush **S3** = `[b:6, c:5]`.
4. State: empty memtable; SSTables newest first S3, S2, S1.
5. `get(b)`: memtable misses; S3 has `b:6`. Answer 6 after searching **one** SSTable. The
   tombstone in S2 and the `2` in S1 are never seen.
6. Compaction merges S3, S2, S1 keeping the newest version of each key: `a:3` (from S2),
   `b:6` (from S3), `c:5` (from S3). Nothing is a tombstone, so the result is `[a:3, b:6, c:5]`.

**Check.** Replay the writes on an ordinary dictionary: `a` ends as 3, `b` was deleted then set
to 6, `c` is 5. Same answer. If the last write had been `del(a)` instead of `put(b,6)`,
compaction would have dropped `a` entirely, together with its older versions.
:::

## Bloom filters: skipping SSTables that cannot help

A point lookup for a key that is absent, or that lives in an old SSTable, must look in every
newer SSTable first. Each look is an index-block lookup plus a data-block read. To avoid most
of them, every SSTable carries a **Bloom filter** (Burton Bloom, 1970): a compact bit array
that answers "is this key in the file?" with either **definitely not** or **probably yes**.

A Bloom filter has $m$ bits, all initially 0, and $k$ hash functions. To **add** a key, hash it
$k$ ways and set those $k$ bits. To **query** a key, check its $k$ bits: if any is 0, the key was
never added (no false negatives, ever); if all are 1, it was probably added, but the bits might
have been set by other keys, a **false positive**. With $n$ keys added, the false-positive
rate is approximately

$$ p \approx \left(1 - e^{-kn/m}\right)^k, $$

which is smallest when $k = \frac{m}{n}\ln 2$. At that $k$, about $1.44 \log_2(1/p)$ bits per
key give false-positive rate $p$: **10 bits per key give about 1%**, regardless of how big the
keys themselves are. A filter for an SSTable of a million keys is about 1.2 MB and lives in
memory.

```python run
import hashlib, math

class BloomFilter:
    def __init__(self, m_bits, k):
        self.m, self.k = m_bits, k
        self.bits = bytearray((m_bits + 7) // 8)

    def _positions(self, key):
        # "Double hashing": two hashes h1, h2 give k positions h1 + i*h2.
        d = hashlib.sha256(str(key).encode()).digest()
        h1 = int.from_bytes(d[:8], "little")
        h2 = int.from_bytes(d[8:16], "little") | 1      # odd, so the positions differ
        return [(h1 + i * h2) % self.m for i in range(self.k)]

    def add(self, key):
        for p in self._positions(key):
            self.bits[p // 8] |= 1 << (p % 8)

    def might_contain(self, key):
        return all(self.bits[p // 8] >> (p % 8) & 1 for p in self._positions(key))

n = 10_000
present = [f"user:{i}" for i in range(n)]
absent = [f"user:{i}" for i in range(n, n + 50_000)]
print("bits/key  k   measured FP   predicted FP")
for bits_per_key in (4, 8, 10, 16):
    m = bits_per_key * n
    k = max(1, round(bits_per_key * math.log(2)))
    bf = BloomFilter(m, k)
    for key in present:
        bf.add(key)
    assert all(bf.might_contain(key) for key in present)      # never a false negative
    fp = sum(bf.might_contain(key) for key in absent) / len(absent)
    predicted = (1 - math.exp(-k * n / m)) ** k
    print(f"{bits_per_key:8d} {k:3d}   {fp:10.4f}   {predicted:12.4f}")
```

The measurements match the formula closely. With 10 bits per key, a lookup that must pass
twenty SSTables wastes a block read in only about $20 \times 0.008 \approx 0.16$ of them on
average. Bloom filters do nothing for **range** queries, though: a filter can say whether
`user:42` is present, not whether anything lies between `user:40` and `user:50`. A range scan
must open every SSTable whose key range overlaps and merge them, which is why compaction
matters so much.

:::example Sizing the filters for a real store
**Problem.** A store holds 2 billion keys across its SSTables. Point lookups for absent keys are
common, and the operators want each SSTable's filter to have a 0.1% false-positive rate. How
much memory do the filters need, and how many hash functions should they use?

**Plan.** Use the optimal formulas: bits per key $= -\ln p / (\ln 2)^2$, then $k =
(\text{bits per key}) \cdot \ln 2$.

**Solution.**

1. $-\ln(0.001) = 6.908$ and $(\ln 2)^2 = 0.4805$, so bits per key $= 6.908 / 0.4805 \approx 14.38$.
2. Memory: $2 \times 10^9 \times 14.38 \approx 2.88 \times 10^{10}$ bits $\approx 3.6$ GB.
3. Hash functions: $k = 14.38 \times 0.693 \approx 9.97$, so 10.

**Check.** At 1% the cost would be 9.59 bits per key, 2.4 GB: each tenfold improvement in $p$
costs about 4.8 more bits per key ($1.44 \log_2 10$). Engines also let you give the *last*
level, which holds most of the data, fewer bits, because a lookup that reaches the last level
usually finds its key there anyway (an idea published as the Monkey design by Dayan, Athanassoulis
and Idreos, 2017).
:::

## Compaction

Every flush adds an SSTable, and every update and delete leaves stale versions behind.
Without merging, reads would slow down forever and the disk would fill with garbage.
**Compaction** merges several SSTables into new ones with a $k$-way merge, keeping only the
newest version of each key. Because the inputs are sorted, the merge is one sequential pass:
it reads each input once and writes the output once.

Tombstones need care. A tombstone may be dropped only when the merge includes **every**
older SSTable that could still hold a version of its key; otherwise the older version would
come back to life. In practice tombstones are dropped only when compacting into the last
(oldest) level.

The **compaction policy** decides which SSTables to merge, and when. The two classic designs:

* **Size-tiered** (Cassandra's default, and the original Bigtable design): SSTables are grouped
  into tiers of similar size. When a tier has $T$ tables, merge them into one table about $T$
  times bigger, which joins the next tier. Each entry is rewritten once per tier, so write
  amplification is about the number of tiers, $O(\log_T N)$: low. But there may be up to $T$
  tables per tier to search, and during a merge the old and new copies coexist, so space
  amplification can reach 2 or more.
* **Leveled** (LevelDB, RocksDB's default): the disk is organised into levels $L_1, L_2, \dots$
  where each level is one sorted run (split into many small SSTables with disjoint key ranges)
  and is $T$ times bigger than the one above, typically $T = 10$. When a level overflows, some of
  its data is merged into the overlapping part of the next level. A lookup checks at most one
  SSTable per level, so read amplification and space amplification are low (about 1.1 with
  $T = 10$, since 90% of the data is in the last level). The price is write amplification:
  merging into a level $T$ times bigger rewrites up to $T$ times as much data, so each entry is
  rewritten about $T$ times per level, $O(T \log_T N)$ in total, often 10–30 in practice.

The model below measures size-tiered compaction: each flush is one unit, and $T$ equal runs
merge into one.

```python run
def tiered(n_flushes, T):
    levels, written, worst_runs = [[]], 0, 0
    for _ in range(n_flushes):
        levels[0].append(1)
        written += 1                                  # the flush itself
        i = 0
        while len(levels[i]) == T:                    # T runs of similar size: merge them
            size = sum(levels[i])
            written += size
            levels[i] = []
            if i + 1 == len(levels):
                levels.append([])
            levels[i + 1].append(size)
            i += 1
        worst_runs = max(worst_runs, sum(len(l) for l in levels))
    return written / n_flushes, worst_runs

for T in (2, 4, 10):
    wa, runs = tiered(10_000, T)
    print(f"size-tiered, T={T:2d}: write amplification {wa:5.2f}, up to {runs:2d} runs to search")
```

A larger $T$ means fewer tiers and less rewriting, but more runs to search. This is a
genuine trade-off, sometimes summarised as the **RUM conjecture** (Athanassoulis and
colleagues, 2016): an access method can optimise at most two of **R**ead, **U**pdate and
**M**emory (space) overhead at the expense of the third. You will measure leveled compaction
in the exercises and see the other side of the trade.

## B+ tree or LSM tree?

| | B+ tree | LSM tree |
|---|---|---|
| Writes | in place, random page writes; high write amplification | sequential appends and merges; low write amplification (tiered) to moderate (leveled) |
| Point reads | one path, very predictable | memtable + one SSTable per level, Bloom filters skip most |
| Range scans | excellent: walk the linked leaves | merge every overlapping run; good after compaction |
| Space | ~70% full pages | stale versions until compaction; low with leveled |
| Latency | steady | background compaction competes for I/O and can cause stalls |
| Deletes | immediate | tombstones linger until compaction |
| Used by | PostgreSQL, MySQL/InnoDB, SQLite, Oracle, SQL Server | RocksDB, LevelDB, Cassandra, HBase, ScyllaDB, CockroachDB's storage |

Rules of thumb: write-heavy workloads (ingestion, logging, time series, messaging) and flash
storage, where writes wear out the device, favour LSM trees. Read-heavy, scan-heavy, or
latency-sensitive workloads with steady performance needs favour B+ trees. Many modern systems
blur the line: B+ trees that buffer writes in their nodes (the B$^\varepsilon$ tree, as in the
Tokutek engine), and LSM trees that keep their newest data in a B+ tree.

:::warning Common mistakes
- **Searching SSTables oldest first.** The newest version wins. Search the memtable, then
  SSTables from newest to oldest, and stop at the first version found, even if it is a
  tombstone.
- **Treating a tombstone as "not found, keep looking".** A tombstone means *deleted*: return
  "absent" immediately. Continuing the search resurrects an older value.
- **Dropping tombstones too early.** A compaction that does not include all older data must
  keep tombstones, or deleted keys come back. This bug has appeared in real systems.
- **Expecting Bloom filters to help range scans.** They answer membership of one exact key
  only.
- **Forgetting the write-ahead log.** The memtable is in memory; without the log, a crash
  loses every write since the last flush.
- **Counting only foreground writes.** An LSM tree's cheap writes are paid for later by
  compaction. Measure total bytes written over time, not just the cost of `put`.
:::

:::quiz Quick check
- q: "An LSM tree has the memtable `{k: tombstone}` and an SSTable containing `k: 7`. What does `get(k)` return?"
  options: ["7", "Not found", "The tombstone object", "It depends on which SSTable is newer"]
  answer: B
  solution: |
    1. Reads start with the memtable, the newest data.
    2. The memtable holds a tombstone for `k`, meaning it was deleted after the SSTable was written.
    3. The search stops there and reports the key as absent: **B**.
    4. A ignores the deletion (the bug of reading too far). C exposes an internal marker. D is wrong because the memtable is always newer than every SSTable.
- q: "A Bloom filter answers 'probably yes' for key `x`. What do you know?"
  options: ["`x` was definitely added", "`x` was definitely not added", "`x` was probably added, but it may be a false positive", "The filter is full and must be rebuilt"]
  answer: C
  solution: |
    1. All of `x`'s k bits are set, which happens if `x` was added.
    2. But other keys could have set those same bits, so this can be a false positive.
    3. Only a 0 bit gives certainty (definitely not added). So **C**.
- q: "Which statements compare leveled and size-tiered compaction correctly? Select all that apply."
  type: multi
  options: ["Leveled usually has higher write amplification", "Leveled usually has lower read amplification for point lookups", "Size-tiered usually has lower space amplification", "Both rely on merging sorted runs sequentially"]
  answer: [A, B, D]
  solution: |
    1. A: leveled rewrites data about T times per level to keep one run per level, so its write amplification is higher. True.
    2. B: one run per level means at most one SSTable per level to check. True.
    3. C: false; size-tiered can hold several stale copies plus merge outputs, so its space amplification is *higher*.
    4. D: both use k-way merges of sorted inputs. True.
- q: "With the optimal number of hash functions, about how many bits per key does a Bloom filter need for a 1% false-positive rate?"
  options: ["1", "About 4.8", "About 9.6", "About 64"]
  answer: C
  solution: |
    1. Bits per key = ln(1/p) / (ln 2)^2 = ln(100) / 0.4805 = 4.605 / 0.4805.
    2. That is about **9.6**: C.
    3. 4.8 is the extra cost of each further factor of 10; 64 would be storing a hash of each key; 1 bit per key gives a false-positive rate of about 62%.
:::

## Exercises

:::exercise [easy] Reading through the layers
Write `lsm_get(memtable, runs, key)`. `memtable` is a dict and `runs` a list of dicts, **newest
first**. Values equal to the string `"<TOMB>"` are tombstones. Return the current value of
`key`, or `None` if it is absent or deleted.

```python starter
TOMB = "<TOMB>"

def lsm_get(memtable, runs, key):
    pass
```

```python tests
runs = [{"a": 3, "b": TOMB}, {"a": 1, "b": 2, "c": 9}]
assert lsm_get({}, runs, "a") == 3, "the newest version wins"
assert lsm_get({}, runs, "b") is None, "a tombstone hides older versions"
assert lsm_get({}, runs, "c") == 9
assert lsm_get({}, runs, "z") is None
assert lsm_get({"c": TOMB}, runs, "c") is None
assert lsm_get({"b": 5}, runs, "b") == 5, "the memtable is newer than every SSTable"
assert lsm_get({}, [], "a") is None
```

:::solution
```python
TOMB = "<TOMB>"

def lsm_get(memtable, runs, key):
    for layer in [memtable] + runs:
        if key in layer:
            v = layer[key]
            return None if v == TOMB else v
    return None
```
The memtable and the runs form one list ordered from newest to oldest, so a single loop
searches them. We stop at the **first** layer containing the key, whatever its value: a
tombstone there means "deleted", and continuing would wrongly find an older value.
:::
:::

:::exercise [easy] Sizing a Bloom filter
Write `bloom_params(n, p)` returning `(m, k)`: the number of bits `m` (rounded **up** to a whole
number) and the number of hash functions `k` (rounded to the nearest whole number, at least 1)
for an optimally configured Bloom filter holding `n` keys with false-positive rate `p`. Use
$m = -n \ln p / (\ln 2)^2$ and $k = (m/n) \ln 2$, computing `k` from the unrounded `m`.

```python starter
import math

def bloom_params(n, p):
    pass
```

```python tests
assert bloom_params(1000, 0.01) == (9586, 7)
assert bloom_params(2_000_000_000, 0.001) == (28755175133, 10)
assert bloom_params(1, 0.5) == (2, 1)
m, k = bloom_params(10_000, 0.0001)
assert k == 13 and 191_000 < m < 192_000
```

:::solution
```python
import math

def bloom_params(n, p):
    m = -n * math.log(p) / math.log(2) ** 2
    k = max(1, round(m / n * math.log(2)))
    return math.ceil(m), k
```
The bit count grows with $\ln(1/p)$, so each halving of $p$ costs the same fixed number of bits
per key (about 1.44). The optimal $k$ makes each bit about 50% likely to be set when the filter
is full, which is where the filter carries the most information per bit.
:::
:::

:::exercise [medium] Merge sorted runs
Write `merge_runs(runs, drop_tombstones)`. `runs` is a list of sorted lists of `(key, value)`
pairs, **newest first**, with no duplicate keys inside one run. Return one sorted list holding,
for each key, only the newest version. If `drop_tombstones` is true, leave out keys whose newest
version is the tombstone `"<TOMB>"`; otherwise keep the tombstones. Do it in one streaming pass
(for example with `heapq.merge`), not by building a dict.

```python starter
import heapq

TOMB = "<TOMB>"

def merge_runs(runs, drop_tombstones):
    pass
```

```python tests
r_new = [("a", 3), ("b", TOMB), ("d", 4)]
r_old = [("a", 1), ("b", 2), ("c", 9)]
assert merge_runs([r_new, r_old], True) == [("a", 3), ("c", 9), ("d", 4)]
assert merge_runs([r_new, r_old], False) == [("a", 3), ("b", TOMB), ("c", 9), ("d", 4)]
assert merge_runs([r_old, r_new], True) == [("a", 1), ("b", 2), ("c", 9), ("d", 4)], "order of runs = age"
assert merge_runs([], True) == []
assert merge_runs([[("x", 1)]], True) == [("x", 1)]
assert merge_runs([[("k", TOMB)], [("k", 1)], [("k", 0)]], True) == []
```

:::hint
Tag each pair with its run's position: `(key, age, value)` with `age = 0` for the newest run.
`heapq.merge` then yields equal keys youngest first. Keep a `last_key` and skip repeats.
:::

:::solution
```python
import heapq

TOMB = "<TOMB>"

def merge_runs(runs, drop_tombstones):
    def tagged(run, age):
        for k, v in run:
            yield k, age, v
    out, last = [], object()
    for k, age, v in heapq.merge(*(tagged(r, a) for a, r in enumerate(runs))):
        if k == last:
            continue
        last = k
        if drop_tombstones and v == TOMB:
            continue
        out.append((k, v))
    return out
```
`heapq.merge` keeps one entry from each run in a heap, so merging $r$ runs of $N$ entries in
total costs $O(N \log r)$ time and only $O(r)$ memory: it streams. Sorting tuples by
`(key, age)` puts the newest version of each key first, so "skip the rest of this key" keeps
the right version. `last` starts as a fresh `object()` so it cannot equal any real key.
Whether tombstones may be dropped is the caller's decision, because only the caller knows
whether older runs exist outside this merge.
:::
:::

:::exercise [medium] Build a Bloom filter
Write `class Bloom` with `__init__(self, m, k)`, `add(key)` and `might_contain(key)`. Derive
the `k` bit positions of a key by double hashing from `hashlib.sha256(str(key).encode())`: take
`h1` and `h2` from the first and second 8 bytes (little-endian), force `h2` odd, and use
`(h1 + i * h2) % m` for `i` in `range(k)`. Store the bits in an `int` or a `bytearray`.

```python starter
import hashlib

class Bloom:
    def __init__(self, m, k):
        pass

    def add(self, key):
        pass

    def might_contain(self, key):
        pass
```

```python tests
import math
b = Bloom(1000, 7)
words = [f"w{i}" for i in range(100)]
for w in words:
    b.add(w)
assert all(b.might_contain(w) for w in words), "a Bloom filter never gives a false negative"
fp = sum(b.might_contain(f"x{i}") for i in range(20000)) / 20000
assert fp < 0.03, f"10 bits per key with k=7 should give about 0.8% false positives, got {fp:.3f}"
empty = Bloom(64, 3)
assert not empty.might_contain("anything"), "an empty filter contains nothing"
tiny = Bloom(8, 4)
for i in range(50):
    tiny.add(i)
assert tiny.might_contain("never added"), "an overfull filter says yes to everything"
```

:::hint
With a `bytearray` of `(m + 7) // 8` bytes, bit `p` lives in byte `p // 8` at position `p % 8`.
Set it with `|= 1 << (p % 8)` and test it with `>> (p % 8) & 1`.
:::

:::solution
```python
import hashlib

class Bloom:
    def __init__(self, m, k):
        self.m, self.k = m, k
        self.bits = bytearray((m + 7) // 8)

    def _positions(self, key):
        d = hashlib.sha256(str(key).encode()).digest()
        h1 = int.from_bytes(d[:8], "little")
        h2 = int.from_bytes(d[8:16], "little") | 1
        return [(h1 + i * h2) % self.m for i in range(self.k)]

    def add(self, key):
        for p in self._positions(key):
            self.bits[p // 8] |= 1 << (p % 8)

    def might_contain(self, key):
        return all(self.bits[p // 8] >> (p % 8) & 1 for p in self._positions(key))
```
Double hashing (Kirsch and Mitzenmacher, 2006) shows that two good hashes combined as
$h_1 + i h_2$ are as good as $k$ independent ones, so one cryptographic hash per key is enough.
Making $h_2$ odd guarantees the $k$ positions are distinct when $m$ is a power of two. The last
test shows what happens when you add far more keys than the filter was sized for: every bit
becomes 1 and the filter becomes useless, which is why each SSTable gets a filter sized for
its own key count when it is written.
:::
:::

:::exercise [hard] Leveled versus tiered compaction
Write `write_amp(n_flushes, T, policy)` returning `(write_amplification, runs)` for these two
simplified policies. Each flush produces one unit of new data; all keys are distinct.

* `"tiered"`: level 0 receives each flushed unit as a new run (write 1). Whenever a level holds
  `T` runs, merge them into one run appended to the next level (write the merged size). `runs`
  is the total number of runs at the end.
* `"leveled"`: level $i \ge 1$ is a single run with capacity $T^i$ units. A flush merges the new
  unit into level 1 (write the size of level 1 after merging). Then, for $i = 1, 2, \dots$, while
  level $i$ holds **more than** $T^i$ units, merge all of it into level $i+1$ (write the size of
  level $i+1$ after merging) and empty level $i$. `runs` is the number of non-empty levels.

Write amplification is total units written ÷ `n_flushes`.

```python starter
def write_amp(n_flushes, T, policy):
    pass
```

```python tests
assert write_amp(8, 2, "tiered") == (4.0, 1)
assert write_amp(8, 2, "leveled") == (3.75, 2)
assert write_amp(3, 2, "leveled") == (3.0, 1)
wa_t, runs_t = write_amp(1000, 10, "tiered")
wa_l, runs_l = write_amp(1000, 10, "leveled")
assert (wa_t, runs_t) == (4.0, 1)
assert abs(wa_l - 16.39) < 1e-9 and runs_l == 2
wa_t, runs_t = write_amp(10_000, 10, "tiered")
wa_l, runs_l = write_amp(10_000, 10, "leveled")
assert wa_l > 4 * wa_t, "leveled rewrites far more"
assert runs_l <= 4, "leveled keeps at most one run per level"
```

:::hint
For leveled, keep `sizes = [0, 0]` (index 0 unused) and append zeros as new levels appear. Trace
`write_amp(8, 2, "leveled")` by hand first: the writes are 1, 2, 3+3, 1, 2, 3+6+6, 1, 2, for a
total of 30.
:::

:::solution
```python
def write_amp(n_flushes, T, policy):
    written = 0
    if policy == "tiered":
        levels = [[]]
        for _ in range(n_flushes):
            levels[0].append(1)
            written += 1
            i = 0
            while len(levels[i]) == T:
                size = sum(levels[i])
                written += size
                levels[i] = []
                if i + 1 == len(levels):
                    levels.append([])
                levels[i + 1].append(size)
                i += 1
        runs = sum(len(level) for level in levels)
    else:
        sizes = [0, 0]
        for _ in range(n_flushes):
            sizes[1] += 1
            written += sizes[1]
            i = 1
            while sizes[i] > T ** i:
                if i + 1 == len(sizes):
                    sizes.append(0)
                sizes[i + 1] += sizes[i]
                written += sizes[i + 1]
                sizes[i] = 0
                i += 1
        runs = sum(1 for s in sizes if s > 0)
    return written / n_flushes, runs
```
In the tiered model each unit is written once when flushed and once per merge it takes part
in, about $1 + \log_T(\text{flushes})$ times: 4 for 1,000 flushes with $T = 10$. In the leveled
model, every flush rewrites the whole of level 1, and every overflow rewrites the whole of the
next level, so a unit is copied many times while a level fills up: about 16 times here.
In return, the leveled store ends with one run per level (2 here), while a tiered store can
hold up to $T - 1$ runs per tier between merges (36 at worst in the lesson's run). Real leveled
engines reduce the cost by splitting each level into many small SSTables and merging only the
overlapping ones, but the shape of the trade-off is the same: low write amplification or few
runs to read, not both.
:::
:::

:::exercise [hard] A complete mini LSM tree
Write `class MiniLSM` with:

* `__init__(self, limit)`: the memtable flushes automatically as soon as it holds `limit` keys;
* `put(key, value)`, `delete(key)` and `get(key)` (returning `None` if absent);
* `scan(lo, hi)`: a sorted list of the live `(key, value)` pairs with `lo <= key <= hi`, merged
  across the memtable and every run;
* `flush()` and `compact()` (merge all runs into one, dropping tombstones; the memtable is left
  alone);
* an attribute `runs`: the list of runs, newest first (each a sorted list of pairs).

```python starter
import heapq

class MiniLSM:
    def __init__(self, limit):
        pass
```

```python tests
db = MiniLSM(limit=3)
for i, k in enumerate(["m", "c", "x", "a", "q", "c", "z"]):
    db.put(k, i)
assert len(db.runs) == 2, f"two automatic flushes expected, got {len(db.runs)}"
assert db.get("c") == 5 and db.get("m") == 0 and db.get("z") == 6 and db.get("b") is None
db.delete("m")
assert db.get("m") is None
assert db.scan("a", "q") == [("a", 3), ("c", 5), ("q", 4)], db.scan("a", "q")
assert db.scan("d", "w") == [("q", 4)]
db.flush()
db.compact()
assert len(db.runs) == 1
assert db.runs[0] == [("a", 3), ("c", 5), ("q", 4), ("x", 2), ("z", 6)], db.runs[0]
db.put("m", "back")
assert db.get("m") == "back" and db.scan("l", "n") == [("m", "back")]
assert db.scan("zz", "zzz") == []
```

:::hint
Store tombstones as a private sentinel object. For `scan`, turn the memtable into a sorted run
of its items and treat it as the newest run; then reuse the merge from the previous exercise,
filtering by `lo <= key <= hi` (you may stop once a key exceeds `hi`).
:::

:::solution
```python
import heapq

class MiniLSM:
    _TOMB = object()

    def __init__(self, limit):
        self.limit = limit
        self.mem = {}
        self.runs = []

    def put(self, key, value):
        self.mem[key] = value
        if len(self.mem) >= self.limit:
            self.flush()

    def delete(self, key):
        self.put(key, self._TOMB)

    def flush(self):
        if self.mem:
            self.runs.insert(0, sorted(self.mem.items()))
            self.mem = {}

    def get(self, key):
        if key in self.mem:
            v = self.mem[key]
            return None if v is self._TOMB else v
        for run in self.runs:
            for k, v in run:                      # a real engine binary-searches
                if k == key:
                    return None if v is self._TOMB else v
        return None

    def _merged(self, runs):
        def tagged(run, age):
            for k, v in run:
                yield k, age, v
        last = object()
        for k, age, v in heapq.merge(*(tagged(r, a) for a, r in enumerate(runs)),
                                     key=lambda t: (t[0], t[1])):
            if k == last:
                continue
            last = k
            yield k, v

    def scan(self, lo, hi):
        out = []
        for k, v in self._merged([sorted(self.mem.items())] + self.runs):
            if k > hi:
                break
            if k >= lo and v is not self._TOMB:
                out.append((k, v))
        return out

    def compact(self):
        merged = [(k, v) for k, v in self._merged(self.runs) if v is not self._TOMB]
        self.runs = [merged] if merged else []
```
The memtable is just the newest run, so `scan` and `get` treat it that way. The merge needs
`key=lambda t: (t[0], t[1])` because values can be of mixed types (an `int` and the tombstone
`object` cannot be compared), and without the key function `heapq.merge` would compare whole
tuples and could reach the values when two keys and ages tie (they never do here, but being
explicit is safer). Compaction drops tombstones because it merges *all* runs: no older copy of
a deleted key survives anywhere else. The final `put("m", "back")` shows that a key deleted and
compacted away can be written again normally.
:::
:::

:::summary
- **Write, read and space amplification** measure how a storage structure spends I/O; B+ trees are good at reads but pay heavily for random small writes.
- An **LSM tree** sends writes to a **write-ahead log** and an in-memory **memtable**, then flushes the memtable as an immutable, sorted **SSTable**; nothing is updated in place.
- Updates write new versions and deletes write **tombstones**; reads search the memtable then SSTables newest first and stop at the first version found.
- Per-SSTable **Bloom filters** answer "definitely not here" for most absent keys; about 10 bits per key give a 1% false-positive rate, and $k = (m/n)\ln 2$ hash functions are optimal.
- **Compaction** merges sorted runs sequentially, keeping the newest versions and dropping tombstones only when no older data remains.
- **Size-tiered** compaction has low write amplification but more runs and more space; **leveled** compaction has few runs and little wasted space but rewrites data about $T$ times per level (the RUM trade-off).
- LSM trees suit write-heavy workloads and flash; B+ trees suit read-heavy, scan-heavy and latency-sensitive ones.
:::
