---
title: "Data lakes and lakehouses"
minutes: 130
objectives:
  - "Explain the trade-offs between data warehouses and data lakes, and use partition layouts to prune data in a lake"
  - "Explain how table formats such as Delta Lake and Apache Iceberg build atomic, isolated tables from a log of immutable files"
  - "Detect conflicts between concurrent writers under optimistic concurrency control"
  - "Plan table maintenance: compaction, deletes, schema evolution and clustering for data skipping"
  - "Explain two-phase commit and how Spanner-style timestamps with commit wait give externally consistent transactions"
---

A company keeps two petabytes of Parquet files in cloud object storage: cheap, durable, and readable by
Spark, Trino, DuckDB and a dozen machine-learning tools. Every night a job recomputes yesterday's sales and
overwrites that day's folder. One night the job dies halfway: the folder now holds half the new files and
half the old ones, and the morning's reports double-count some sales and miss others. Another night an
analyst's query runs *while* the overwrite is happening and reads a mixture of both versions. A privacy
request arrives to delete every record of one customer, scattered across 40,000 files. None of this would
happen in a database, which has transactions. This lesson is about how a pile of files became a
transactional table, the **lakehouse**, and about the distributed transactions that databases spanning
continents use when a single atomic write is not enough.

## From warehouses to data lakes

A **data warehouse** (Teradata, Redshift, Snowflake, BigQuery) is an analytical database: data is loaded
into its own storage, in its own format, through its own SQL engine. It enforces a schema on write, offers
transactions, and is fast, because it controls the storage layout (lesson 3). It is also closed: other
tools reach the data only through the warehouse's engine, and storage is priced as part of the system.

A **data lake** stores raw and processed data as files in open formats (Parquet, ORC, JSON, CSV) in a
distributed file system or, today almost always, an **object store**: a flat, durable key-value store of
immutable objects with `PUT`, `GET`, `LIST` and `DELETE`, replicated by the provider, and an order of
magnitude cheaper per byte than warehouse storage. Any engine can read the files. The schema is applied on
read. The price is that an object store is not a file system:

* objects are immutable: there is no in-place update, only "write a new object";
* there is no atomic **rename**, and certainly no atomic change to *several* objects: the classic
  "write to a temporary folder, then rename it into place" commit is a copy followed by a delete;
* `LIST` on a prefix with millions of objects is slow (and on some stores used to be eventually
  consistent, so a just-written file might not appear);
* each request has high latency (tens of milliseconds), so thousands of small files are slow to read.

Lakes are organised with **Hive-style partitioning**: one folder per value of the partition columns, such
as `sales/date=2026-12-01/country=NO/part-00007.parquet`. A query with `WHERE date = '2026-12-01'` lists
and reads only matching folders, which is **partition pruning**.

```python run
paths = [f"sales/date=2026-12-{d:02}/country={c}/part-{i:05}.parquet"
         for d in range(1, 31) for c in ("NO", "SE", "DK") for i in range(4)]

def parse(path):
    return dict(seg.split("=", 1) for seg in path.split("/") if "=" in seg)

def prune(paths, **eq):
    return [p for p in paths if all(parse(p).get(k) == v for k, v in eq.items())]

hit = prune(paths, date="2026-12-24", country="NO")
print(f"{len(paths)} files in the table; the query reads {len(hit)}:")
for p in hit:
    print("  ", p)
print("parsed partition values:", parse(hit[0]))
```

Partitioning works for low-cardinality columns that queries filter on. Partition by something with
millions of values (a user id) and you get millions of tiny files, the **small files problem**: each file
costs a request, a footer read and a task, so reading a terabyte as one million 1 MB files can be a
hundred times slower than as 8,000 files of 128 MB. And nothing in the lake itself stops two jobs writing
the same folder, a crash leaving half a result, or a reader seeing a write in progress. Without
transactions and maintenance, a lake decays into a "data swamp".

## Table formats: a transaction log over immutable files

The fix, developed independently as **Delta Lake** (Michael Armbrust and colleagues, *Delta Lake:
High-Performance ACID Table Storage over Cloud Object Stores*, VLDB 2020), **Apache Iceberg** and **Apache
Hudi**, is a **table format**: a layer of metadata, stored in the same object store, that says exactly
which data files make up the table at each version. The idea:

1. Data files are **immutable**. Writers only create new files; they never modify one.
2. The table's state is the set of **live files**, defined by an ordered **log** of commits. Each commit
   lists actions such as "add file X (with its row count and per-column min/max statistics)" and "remove
   file Y".
3. A commit becomes visible by creating log entry $n+1$ **atomically**, with a *put-if-absent*
   (conditional write) on the object store, or a compare-and-swap of a pointer in a **catalog**. Exactly
   one writer can create entry $n+1$.
4. A reader picks the latest version, replays the log (starting from a periodic **checkpoint** that
   summarises earlier entries) and reads exactly the files live at that version. It sees a consistent
   **snapshot**, however many writers are active.

```text
 sales/
   _delta_log/00000000000000000000.json   {"add": "date=12-01/a.parquet", "stats": ...}
   _delta_log/00000000000000000001.json   {"add": "date=12-02/b.parquet"}
   _delta_log/00000000000000000002.json   {"remove": "date=12-01/a.parquet"}, {"add": "date=12-01/c.parquet"}
   date=12-01/a.parquet      (removed in version 2, still on disk for time travel)
   date=12-01/c.parquet
   date=12-02/b.parquet
   date=12-02/zz-orphan.parquet   (written by a job that crashed before committing: invisible)
```

The ACID properties follow. **Atomicity**: a commit's files appear all at once, when its log entry
appears; files written by a crashed job are never referenced. **Isolation**: readers see whole snapshots
(snapshot isolation, data-360's lesson 6). **Durability**: the object store's. And **time travel** is free:
reading "the table as of version 17" just replays the log to entry 17, as long as the removed files have
not yet been physically deleted.

Iceberg arranges the same idea as a tree: a table **metadata file** lists **snapshots**; each snapshot
points to a **manifest list**, which points to **manifests**, which list data files with their statistics.
A commit writes new metadata and then atomically swaps the catalog's pointer from the old metadata file to
the new one. The tree lets a reader skip whole manifests by their partition ranges without listing any
folder.

```python run
import json
store = {}                                          # an object store: key -> bytes

def put_if_absent(key, data):
    if key in store:
        return False
    store[key] = data
    return True

def latest_version(table):
    vs = [int(k.rsplit("/", 1)[1][:-5]) for k in store if k.startswith(f"{table}/_log/")]
    return max(vs, default=-1)

def commit(table, actions, read_version):
    return put_if_absent(f"{table}/_log/{read_version + 1:05}.json", json.dumps(actions).encode())

def snapshot(table, version=None):
    version = latest_version(table) if version is None else version
    live = set()
    for v in range(version + 1):
        for a in json.loads(store[f"{table}/_log/{v:05}.json"]):
            if "add" in a:
                live.add(a["add"])
            else:
                live.discard(a["remove"])
    return sorted(live)

# writer 1: append two files, then commit
store["sales/date=12-01/a.parquet"] = b"rows..."
store["sales/date=12-01/b.parquet"] = b"rows..."
print("commit v0:", commit("sales", [{"add": "date=12-01/a.parquet"}, {"add": "date=12-01/b.parquet"}],
                           latest_version("sales")))
# writer 2 crashes after writing a data file but before committing
store["sales/date=12-01/orphan.parquet"] = b"half a result"
# writer 3: overwrite partition 12-01 atomically (remove the old files, add a new one)
store["sales/date=12-01/c.parquet"] = b"recomputed rows..."
print("commit v1:", commit("sales", [{"remove": "date=12-01/a.parquet"}, {"remove": "date=12-01/b.parquet"},
                                     {"add": "date=12-01/c.parquet"}], latest_version("sales")))
print("objects in the store:", sorted(k for k in store if "_log" not in k))
print("table now:           ", snapshot("sales"))
print("table as of v0:      ", snapshot("sales", 0))
print("a stale writer trying to create v1 again:", commit("sales", [{"add": "x.parquet"}], 0))
```

The orphan file sits in the store but is in no snapshot; the overwrite replaced both old files in one step,
so no reader can see a mixture; and the stale writer's attempt to create version 1 fails because the entry
already exists. That last case is where concurrency control begins.

## Optimistic concurrency between writers

Table formats use **optimistic concurrency control** (data-360's lesson 6): writers do their work without
locks, then try to commit, and check for conflicts at commit time.

1. Read the table at version $v$; remember what you read (the **read set**: which partitions or files
   your result depends on).
2. Write your new data files.
3. Try to create log entry $v+1$. If it succeeds, you are done.
4. If another writer created $v+1$ first, read the commits made since $v$. If none of them touched what
   you read or remove, your work is still valid: try again at the next version (no data is rewritten,
   only the small log entry). Otherwise, **abort** and redo the work.

What counts as a conflict depends on the operation. Two **blind appends** (adding files without reading
the table) never conflict. A job that overwrote partition `date=12-01` conflicts with any concurrent commit
that added or removed files in that partition, because its result was computed from data that has since
changed. Two jobs that both remove the same file (say, a compaction and a delete) conflict, because
applying both would lose one of their changes.

:::example A delete races a compaction
**Problem.** At version 10, partition `date=12-01` has files `f1`, `f2` and `f3`. A compaction job reads
the partition and plans to replace all three with one file `c1`. Meanwhile, a privacy-deletion job reads
`f2`, finds one customer's rows in it, and plans to replace `f2` with `f2b` (the same rows without that
customer). The deletion commits version 11 first. What happens to the compaction, and why is that right?

**Plan.** Apply the commit-time check: does any commit after version 10 touch the files the compaction
removes?

**Solution.**

1. The compaction tries to create version 11 and fails: it already exists.
2. It reads version 11: `remove f2, add f2b`. The compaction also removes `f2`: a conflict.
3. If it committed anyway (`remove f1, f2, f3; add c1`), the table would contain `c1`, which was built
   from the *old* `f2` and still holds the deleted customer's rows. The deletion would be silently undone.
4. So the compaction aborts and retries from version 11, compacting `f1`, `f2b` and `f3`.

**Check.** An append committed at version 11 instead (adding `f4` in another partition) would not
conflict, and the compaction would simply commit as version 12 without rewriting anything. Systems usually
give priority to the user's operation and let background maintenance retry, which is why compaction jobs
are written to be cheap to abort.
:::

## Maintaining a lakehouse

Immutable files and a log make tables safe; keeping them fast takes maintenance.

**Compaction.** Streaming and frequent small writes produce many small files. A compaction job
**bin-packs** small files of a partition into files near a target size (128 MB to 1 GB) and commits
"remove the small files, add the big ones". Readers are never disturbed: they keep reading whichever
snapshot they started with.

**Deletes and updates.** A row-level change can be applied in two ways.

* **Copy-on-write**: rewrite every file that contains an affected row. Reads stay fast; a change to one
  row of a 1 GB file rewrites 1 GB.
* **Merge-on-read**: write a small **delete file** or **deletion vector** (a bitmap of deleted row
  positions in a data file) and, for updates, the new rows; readers merge them on the fly. Writes are
  cheap, reads get slower until a compaction folds the deletes in.

**Physical deletion.** Removed files stay in the store for time travel and for readers still using old
snapshots. A **vacuum** (or snapshot expiry) job eventually deletes files that no snapshot in the retention
window references. Until it runs, "deleted" data is still on disk, which matters for privacy requests.

**Schema evolution.** Adding, renaming or dropping columns is a metadata commit, without rewriting data.
Iceberg tracks columns by **id** rather than by name, so renaming a column and then adding a new column
with the old name never confuses old files with new ones.

**Data skipping and clustering.** Each `add` action records per-column min/max statistics of its file, so
a query can skip files from the log alone: lesson 3's zone maps at file granularity, with no folder
listing. They work only if each file covers a narrow range of the filtered columns. Sorting by one column
helps queries on that column only; **Z-ordering** (sorting by a **Morton code** that interleaves the bits
of several columns) keeps files narrow in several dimensions at once.

```python run
import random

def plan_compaction(files, target):
    """First-fit decreasing bin packing of small files into bins of at most `target` MB."""
    bins = []
    for name, size in sorted(files, key=lambda f: -f[1]):
        for b in bins:
            if b["size"] + size <= target:
                b["files"].append(name); b["size"] += size
                break
        else:
            bins.append({"files": [name], "size": size})
    return bins

rng = random.Random(4)
small = [(f"part-{i:04}.parquet", round(rng.uniform(0.5, 30), 1)) for i in range(400)]
bins = plan_compaction(small, 128)
print(f"{len(small)} small files, {sum(s for _, s in small):.0f} MB in total")
sizes = sorted(round(b["size"]) for b in bins)
print(f"compacted into {len(bins)} files: {sizes.count(128)} of about 128 MB, the smallest {sizes[0]} MB")
print(f"per-file overhead before: {len(small)} footers and requests, after: {len(bins)}")
```

:::example Reading a table as of a version, in SQL
**Problem.** A table's log is stored as rows `(version, action, path)`. Write one SQL query that returns
the live files at any version `:v`, and use it to see what a compaction and an update did.

**Plan.** A file is live at version $v$ if it was added at or before $v$ and not removed at or before $v$.

**Solution.**

```python run
import sqlite3
con = sqlite3.connect(":memory:")
con.execute("CREATE TABLE log(version INT, action TEXT, path TEXT)")
commits = [
    [("add", "date=12-01/p0.parquet"), ("add", "date=12-01/p1.parquet")],          # v0: initial load
    [("add", "date=12-02/p0.parquet")],                                             # v1: append
    [("remove", "date=12-01/p0.parquet"), ("remove", "date=12-01/p1.parquet"),
     ("add", "date=12-01/compacted.parquet")],                                      # v2: compaction
    [("remove", "date=12-02/p0.parquet"), ("add", "date=12-02/p0-v2.parquet")],     # v3: update (copy-on-write)
]
for v, actions in enumerate(commits):
    con.executemany("INSERT INTO log VALUES (?, ?, ?)", [(v, a, p) for a, p in actions])

AS_OF = """
SELECT a.path FROM log a
WHERE a.action = 'add' AND a.version <= :v
  AND NOT EXISTS (SELECT 1 FROM log r
                  WHERE r.action = 'remove' AND r.path = a.path AND r.version <= :v)
ORDER BY a.path"""
for v in range(len(commits)):
    print(f"as of v{v}:", [p for (p,) in con.execute(AS_OF, {"v": v})])
```

1. Versions 0 and 1 add files.
2. Version 2's compaction removes both files of `12-01` and adds one: the partition's *content* is
   unchanged, but now in one file.
3. Version 3's update replaces one file of `12-02` by a rewritten copy.

**Check.** Querying with `:v = 1` still lists the two original files of `12-01`, which is time travel. It
works only until a vacuum physically deletes `p0.parquet` and `p1.parquet`; after that, the log still
mentions them but the data is gone. Real table formats store this log in files and keep periodic
checkpoints so that readers need not replay thousands of entries.
:::

## Transactions across machines: two-phase commit and global timestamps

A table format commits by a single atomic write to one place. That is enough for one table in one store,
but not for a database whose rows are **sharded** across many machines, each a replicated state machine
as in dist-301, where one transaction may update rows on several shards, or for a catalog offering
multi-table transactions. Two problems arise: committing atomically across shards, and giving readers a
consistent snapshot across shards.

**Two-phase commit (2PC).** A **coordinator** asks every **participant** shard to **prepare**: make the
transaction's changes durable but invisible, hold its locks, and vote yes or no. If all vote yes, the
coordinator logs the decision and tells everyone to **commit**; otherwise everyone aborts. Its weakness: a
participant that voted yes may not decide alone, so if the coordinator crashes after the votes and before
announcing the decision, prepared participants **block**, holding locks, until it recovers. Systems such as
Spanner remove the single point of failure by making the coordinator and each participant a Paxos- or
Raft-replicated group, so "the coordinator" survives the loss of machines.

```python run
def two_phase_commit(votes, coordinator_crashes_after_votes=False):
    log = []
    prepared = [p for p, v in votes.items() if v == "yes"]
    log.append(f"prepare -> votes {votes}")
    if coordinator_crashes_after_votes:
        log.append(f"coordinator crashed: {prepared} are prepared, hold their locks and must WAIT")
        return log
    decision = "commit" if len(prepared) == len(votes) else "abort"
    log.append(f"decision logged: {decision}; sent to all participants")
    return log

for case in [({"shard1": "yes", "shard2": "yes"}, False),
             ({"shard1": "yes", "shard2": "no"}, False),
             ({"shard1": "yes", "shard2": "yes"}, True)]:
    print("\n".join(two_phase_commit(*case)), end="\n\n")
```

**Consistent snapshots across shards.** Snapshot reads need a timestamp order that every shard agrees
on, and users expect **external consistency** (linearisability for transactions, dist-301's lesson 6): if
transaction $T_1$ commits before $T_2$ starts, in real time, then $T_1$'s timestamp is smaller, so any
snapshot that includes $T_2$ also includes $T_1$. With ordinary clocks this fails: dist-301 showed that
physical clocks drift and that NTP leaves errors of milliseconds or more, so a fast clock on one shard
can give $T_1$ a *larger* timestamp than a slow clock gives $T_2$.

Spanner (James Corbett and colleagues, *Spanner: Google's Globally-Distributed Database*, OSDI 2012)
solves this with **TrueTime**: an API whose `now()` returns an *interval* $[\text{earliest},
\text{latest}]$ guaranteed to contain the true time, kept narrow (an uncertainty $\varepsilon$ of a few
milliseconds) by GPS receivers and atomic clocks in every data centre. A transaction:

1. takes its locks and chooses commit timestamp $s = \text{TT.now().latest}$;
2. performs **commit wait**: it does not release locks or report success until
   $\text{TT.now().earliest} > s$, that is, until $s$ is certainly in the past everywhere.

Any transaction that starts after this one finishes must therefore obtain a later timestamp. The cost is
the wait, about $2\varepsilon$ per commit, which is why Spanner invested in making $\varepsilon$ small.
A read-only transaction at timestamp $t$ is then a lock-free **snapshot read**: each shard returns the
versions with timestamps up to $t$ (multi-version storage, as in MVCC).

```python run
import random
rng = random.Random(2)
EPS = 0.004                                              # clock uncertainty: 4 ms

def run(commit_wait, trials=10_000):
    violations = 0
    for _ in range(trials):
        off_a, off_b = rng.uniform(-EPS, EPS), rng.uniform(-EPS, EPS)   # each server's clock error
        t = rng.uniform(0, 100)                          # true time T1 starts committing on server A
        if commit_wait:
            s1 = (t + off_a) + EPS                       # TT.now().latest on A
            done1 = s1 + EPS - off_a                     # true time at which A's TT.now().earliest > s1
            done1 = max(done1, t)
        else:
            s1 = t + off_a                               # plain local clock
            done1 = t
        t2 = done1 + 0.0001                              # T2 starts on server B just after T1 finished
        s2 = (t2 + off_b) + EPS if commit_wait else t2 + off_b
        violations += s2 <= s1
    return violations

print("no commit wait:  ", run(False), "of 10,000 transaction pairs got timestamps out of real-time order")
print("TrueTime + wait: ", run(True), "of 10,000")
print(f"price: each commit waits about 2 x {EPS * 1000:.0f} ms = {2 * EPS * 1000:.0f} ms")
```

Systems without atomic clocks use other routes to a single timestamp order: a central **timestamp
oracle** that hands out increasing numbers (Percolator, Daniel Peng and Frank Dabek, OSDI 2010, and TiDB),
or **hybrid logical clocks** that combine physical time with a Lamport counter, accepting a slightly
weaker guarantee or an occasional retry (CockroachDB). Lakehouse catalogs that coordinate commits across
several tables are an active area, borrowing exactly these techniques.

:::warning Common mistakes
- **Overwriting files in place on an object store.** Readers can see a half-written state and crashed jobs
  leave partial results. Write new files and commit them through the table format.
- **Partitioning by a high-cardinality column.** It creates millions of small files and folders; partition
  by coarse columns (date, region) and cluster by fine ones within partitions.
- **Running vacuum with a short retention.** It deletes files that long-running queries or time-travel
  reads still need, and they fail. Keep retention longer than your longest query.
- **Assuming a delete removes the data.** With merge-on-read and time travel, the bytes remain until
  compaction and vacuum run; privacy deletion needs both.
- **Retrying a conflicting commit blindly.** On conflict, the writer must check *what* changed; only
  commits that do not overlap its read set may be retried without redoing the work.
- **Trusting wall clocks for ordering across machines.** Timestamps from unsynchronised clocks can order a
  later transaction before an earlier one; use an oracle, hybrid logical clocks, or bounded uncertainty
  with commit wait.
:::

:::quiz Quick check
- q: "How does a table format such as Delta Lake make a commit of several new data files atomic on an object store without atomic rename?"
  options: ["It locks the folder while writing", "It writes the data files first, then makes them visible all at once by atomically creating the next log entry that lists them", "It renames the files one at a time very quickly", "It replicates every file to three regions"]
  answer: B
  solution: |
    1. Data files are written first, under new names; nothing references them yet, so readers ignore them.
    2. A single conditional write (put-if-absent of log entry n+1, or a compare-and-swap of a catalog pointer) makes the whole set visible at once.
    3. So **B**. Object stores offer no folder locks (A) or atomic renames (C); replication (D) gives durability, not atomicity.
- q: "Two writers start at version 5. Which pairs of operations can both commit without either redoing its work? Select all that apply."
  type: multi
  options: ["Two blind appends to the same partition", "An append to partition `date=12-01` and a compaction of partition `date=12-02`", "A compaction and a row-level delete that both remove the same file", "An overwrite of partition `date=12-01` computed from its old contents, and an append to `date=12-01`"]
  answer: [A, B]
  solution: |
    1. A: appends read nothing, so neither invalidates the other; the second simply commits at version 7.
    2. B: the operations touch different partitions and different files.
    3. C: both remove the same file; applying both would undo one change (for example resurrect deleted rows). Conflict.
    4. D: the overwrite read the partition, and the append changed it; committing the overwrite would discard the appended rows. Conflict.
- q: "In Spanner, a transaction picks commit timestamp s = TT.now().latest. Why must it wait until TT.now().earliest > s before reporting success?"
  options: ["To give replicas time to apply the write", "So that any transaction starting after it finishes is guaranteed to pick a larger timestamp, giving external consistency", "To batch commits for throughput", "Because two-phase commit requires two rounds"]
  answer: B
  solution: |
    1. Once TT.now().earliest > s, the true time is certainly after s on every machine.
    2. A transaction that starts later reads TT.now().latest, which is at least the true time, so its timestamp exceeds s.
    3. Timestamp order therefore matches real-time order: **B**. Replication (A) happens via Paxos before this; batching (C) and 2PC rounds (D) are unrelated to the wait.
- q: "In two-phase commit, a participant has voted yes and the coordinator then becomes unreachable. What may the participant do on its own?"
  options: ["Commit, since it voted yes", "Abort, since it has heard nothing", "Nothing: it must keep the transaction prepared, holding its locks, until it learns the decision", "Ask the client to decide"]
  answer: C
  solution: |
    1. Having voted yes, the participant promised to commit if asked; other participants may have voted no, so committing alone (A) could break atomicity.
    2. The coordinator may already have decided commit and told others, so aborting alone (B) could break atomicity too.
    3. It must wait, blocked with its locks held: **C**. This blocking is 2PC's main weakness, which replicating the coordinator with consensus removes.
:::

## Exercises

:::exercise [easy] Partition pruning
Write `prune(paths, **filters)` returning the paths, in their original order, whose Hive-style partition
segments (`name=value` folders) match every equality filter. A path with no segment for a filtered column
does not match.

```python starter
def prune(paths, **filters):
    pass
```

```python tests
ps = ["t/date=2026-12-01/country=NO/a.parquet", "t/date=2026-12-01/country=SE/b.parquet",
      "t/date=2026-12-02/country=NO/c.parquet", "t/misc/d.parquet"]
assert prune(ps, country="NO") == [ps[0], ps[2]]
assert prune(ps, date="2026-12-01", country="SE") == [ps[1]]
assert prune(ps) == ps, "no filters: everything"
assert prune(ps, country="DK") == []
assert prune(["t/k=a=b/x.parquet"], k="a=b") == ["t/k=a=b/x.parquet"], "split only at the first ="
```

:::solution
```python
def prune(paths, **filters):
    out = []
    for p in paths:
        parts = dict(seg.split("=", 1) for seg in p.split("/") if "=" in seg)
        if all(parts.get(k) == v for k, v in filters.items()):
            out.append(p)
    return out
```
Partition values live in the path, so pruning needs no file to be opened: a list of names is enough. Table
formats go further and record partition values and column statistics in the log, so that even the listing
is unnecessary. Splitting with `split("=", 1)` keeps any `=` inside the value.
:::
:::

:::exercise [easy] Replaying a log
The log is a list of commits; commit `v` is a list of `(action, path)` pairs with action `"add"` or
`"remove"`. Write `live_files(log, version)` returning the sorted list of files live after commit
`version` (commits `0` to `version` applied in order; `version=None` means all of them).

```python starter
def live_files(log, version=None):
    pass
```

```python tests
log = [[("add", "a"), ("add", "b")],
       [("add", "c")],
       [("remove", "a"), ("remove", "b"), ("add", "ab")],
       [("remove", "c"), ("add", "c2")]]
assert live_files(log) == ["ab", "c2"]
assert live_files(log, 0) == ["a", "b"]
assert live_files(log, 1) == ["a", "b", "c"]
assert live_files(log, 2) == ["ab", "c"]
assert live_files([], None) == []
```

:::solution
```python
def live_files(log, version=None):
    if version is None:
        version = len(log) - 1
    live = set()
    for commit in log[:version + 1]:
        for action, path in commit:
            if action == "add":
                live.add(path)
            else:
                live.discard(path)
    return sorted(live)
```
A table version is a fold over its log: start empty and apply each commit's actions in order. Time travel
is the same fold stopped early. Real readers start from the newest checkpoint at or before the version they
want and replay only the entries after it.
:::
:::

:::exercise [medium] Planning a compaction
Write `plan_compaction(files, target, small)` for one partition. `files` is a list of `(name, size)`. Only
files smaller than `small` are compacted. Pack them with **first-fit decreasing**: sort by size, largest
first (ties by name), and put each file into the first bin whose total would stay at most `target`,
opening a new bin if none fits. Return the list of bins, each a list of names, keeping only bins with at
least two files (rewriting a single file gains nothing).

```python starter
def plan_compaction(files, target, small):
    pass
```

```python tests
files = [("a", 60), ("b", 50), ("c", 40), ("d", 30), ("e", 300), ("f", 10)]
assert plan_compaction(files, 128, 100) == [["a", "b", "f"], ["c", "d"]]
assert plan_compaction([("x", 500), ("y", 400)], 128, 100) == [], "nothing small"
assert plan_compaction([("x", 90), ("y", 90)], 128, 100) == [], "they do not fit together"
assert plan_compaction([("p", 5), ("q", 5), ("r", 5)], 128, 100) == [["p", "q", "r"]]
```

:::hint
Keep each bin as `[total, [names]]` while packing and strip the totals at the end. `sorted(..., key=lambda
f: (-f[1], f[0]))` gives largest first with ties broken by name.
:::

:::solution
```python
def plan_compaction(files, target, small):
    candidates = sorted((f for f in files if f[1] < small), key=lambda f: (-f[1], f[0]))
    bins = []
    for name, size in candidates:
        for b in bins:
            if b[0] + size <= target:
                b[0] += size
                b[1].append(name)
                break
        else:
            bins.append([size, [name]])
    return [names for total, names in bins if len(names) >= 2]
```
First-fit decreasing places big files first, when there is still room, and fills the gaps with small ones;
it never uses more than about 22% more bins than the optimum, which is plenty for compaction. Large
files are left alone (they are already efficient to read), and a bin with one file would rewrite data for
no benefit. The resulting commit removes every file in each bin and adds one file per bin.
:::
:::

:::exercise [medium] Optimistic commits
Write a class `Table` with a list `log` of commits. Each commit is a dict with keys `"adds"` and
`"removes"` (lists of paths of the form `"partition/file"`). `commit(read_version, read_partitions, adds,
removes)` checks every commit made after `read_version` (that is, `log[read_version + 1:]`; `read_version`
is `-1` for an empty table) and raises `Conflict` if any of them removed a path this commit also removes,
or added or removed any path in a partition listed in `read_partitions`. Otherwise it appends the commit
and returns its version number.

```python starter
class Conflict(Exception):
    pass

class Table:
    def __init__(self):
        self.log = []

    def commit(self, read_version, read_partitions, adds, removes):
        pass
```

```python tests
t = Table()
assert t.commit(-1, [], ["d1/f1", "d1/f2", "d1/f3"], []) == 0
assert t.commit(0, [], ["d2/g1"], []) == 1
assert t.commit(0, [], ["d1/f4"], []) == 2, "blind appends never conflict"
assert t.commit(2, ["d1"], ["d1/f2b"], ["d1/f2"]) == 3, "a delete in d1, read at version 2"
try:
    t.commit(2, ["d1"], ["d1/c1"], ["d1/f1", "d1/f2", "d1/f3"])
    assert False, "the compaction read d1 at version 2 and removes f2, which version 3 also removed"
except Conflict:
    pass
assert t.commit(3, ["d1"], ["d1/c1"], ["d1/f1", "d1/f2b", "d1/f3", "d1/f4"]) == 4, "retry from v3 works"
try:
    t.commit(1, ["d1"], ["d1/x"], [])
    assert False, "d1 changed after version 1"
except Conflict:
    pass
assert t.commit(1, ["d2"], ["d2/g2"], []) == 5, "only d1 changed since version 1"
```

:::hint
A path's partition is `path.split("/")[0]`. For each later commit, build the set of partitions it touched
(from both adds and removes) and the set of paths it removed, and compare with this commit's read
partitions and removes.
:::

:::solution
```python
class Conflict(Exception):
    pass

class Table:
    def __init__(self):
        self.log = []

    def commit(self, read_version, read_partitions, adds, removes):
        reads = set(read_partitions)
        mine = set(removes)
        for later in self.log[read_version + 1:]:
            touched = {p.split("/")[0] for p in later["adds"] + later["removes"]}
            if touched & reads:
                raise Conflict("a partition this transaction read has changed")
            if mine & set(later["removes"]):
                raise Conflict("a file this transaction removes was already removed")
        self.log.append({"adds": list(adds), "removes": list(removes)})
        return len(self.log) - 1
```
The check runs only against commits the writer has not seen, and only compares small metadata: no data
file is read again. Blind appends have empty read sets and remove nothing, so they always pass, which is
why many writers can append to one table concurrently. In a real table format the append to `log` is the
conditional write of entry `len(log)`; if another writer wins that race, the loser runs the same check
against the winner's commit and tries again.
:::
:::

:::exercise [hard] Z-order clustering for data skipping
Write `zorder(x, y, bits)` returning the Morton code of non-negative integers `x` and `y` below
`2 ** bits`: bit `i` of `x` goes to bit `2i` of the result and bit `i` of `y` to bit `2i + 1`. Then write
`files_read(points, order_key, per_file, box)`: sort the points by `order_key(point)`, cut them into files
of `per_file` points, record each file's min and max of `x` and of `y`, and return how many files a query
for the rectangle `box = (x_lo, x_hi, y_lo, y_hi)` (inclusive) must read, that is, files whose ranges
overlap the box in both dimensions.

```python starter
def zorder(x, y, bits):
    pass

def files_read(points, order_key, per_file, box):
    pass
```

```python tests
assert zorder(0, 0, 4) == 0
assert zorder(1, 0, 4) == 1 and zorder(0, 1, 4) == 2 and zorder(1, 1, 4) == 3
assert zorder(2, 0, 4) == 4 and zorder(3, 5, 4) == 0b100111
import random
rng = random.Random(8)
pts = [(rng.randrange(1024), rng.randrange(1024)) for _ in range(20_000)]
by_x = files_read(pts, lambda p: p, 200, (100, 140, 0, 1023))          # a query on x only
by_x_y = files_read(pts, lambda p: p, 200, (0, 1023, 500, 540))        # a query on y only
z_x = files_read(pts, lambda p: zorder(p[0], p[1], 10), 200, (100, 140, 0, 1023))
z_y = files_read(pts, lambda p: zorder(p[0], p[1], 10), 200, (0, 1023, 500, 540))
assert by_x <= 6 and by_x_y == 100, "sorting by x helps x queries only"
assert z_x < 30 and z_y < 30, (z_x, z_y)
assert files_read(pts, lambda p: p, 200, (2000, 3000, 0, 10)) == 0
```

:::hint
Build the code bit by bit: `for i in range(bits): z |= ((x >> i) & 1) << (2 * i) | ((y >> i) & 1) << (2 * i + 1)`.
For the files, slice the sorted list in steps of `per_file`.
:::

:::solution
```python
def zorder(x, y, bits):
    z = 0
    for i in range(bits):
        z |= ((x >> i) & 1) << (2 * i)
        z |= ((y >> i) & 1) << (2 * i + 1)
    return z

def files_read(points, order_key, per_file, box):
    x_lo, x_hi, y_lo, y_hi = box
    pts = sorted(points, key=order_key)
    count = 0
    for s in range(0, len(pts), per_file):
        chunk = pts[s:s + per_file]
        xs = [p[0] for p in chunk]
        ys = [p[1] for p in chunk]
        if max(xs) >= x_lo and min(xs) <= x_hi and max(ys) >= y_lo and min(ys) <= y_hi:
            count += 1
    return count
```
Sorting by `x` makes each file a narrow strip of `x` values covering all `y`, so an `x` query reads a
handful of files and a `y` query reads all 100. Interleaving the bits makes each file a small square-ish
block of the plane (the Z-order curve visits a quadrant fully before moving to the next), so both kinds of
query skip most files, though neither as well as a dedicated sort. That compromise is what `OPTIMIZE ...
ZORDER BY (x, y)` in Delta Lake and similar clustering commands in other formats buy; Hilbert curves keep
neighbouring files even more compact.
:::
:::

:::exercise [hard] Commit wait and external consistency
Servers have clock offsets: server `k` reads `true_time + offsets[k]`, and every offset lies within
`[-eps, eps]`. TrueTime on a server returns `(local - eps, local + eps)`. Write
`commit(server, t_start, offsets, eps, wait)` for a transaction that is ready to commit at true time
`t_start` on `server`: its timestamp is `TT.now().latest` read at `t_start`; with `wait=True` it finishes
at the earliest true time at which that server's `TT.now().earliest` exceeds the timestamp (but never
before `t_start`); with `wait=False` it finishes at `t_start` and its timestamp is the plain local clock
reading instead. Return `(timestamp, finish_true_time)`. Then write `externally_consistent(txns)` which,
given a list of `(timestamp, start_true_time, finish_true_time)`, returns `True` if every transaction that
finished before another started has a smaller timestamp.

```python starter
def commit(server, t_start, offsets, eps, wait):
    pass

def externally_consistent(txns):
    pass
```

```python tests
offs = [0.003, -0.003]
ts, fin = commit(0, 10.0, offs, 0.004, True)
assert abs(ts - 10.007) < 1e-12 and abs(fin - 10.008) < 1e-12, (ts, fin)
ts, fin = commit(1, 10.0, offs, 0.004, False)
assert abs(ts - 9.997) < 1e-12 and fin == 10.0
import random
rng = random.Random(6)
for wait in (True, False):
    txns = []
    for _ in range(2000):
        k = rng.randrange(2)
        t = rng.uniform(0, 1)
        s, f = commit(k, t, offs, 0.004, wait)
        txns.append((s, t, f))
    ok = externally_consistent(txns)
    assert ok == wait, f"commit wait {wait}: consistent should be {wait}"
assert externally_consistent([(1, 0, 1), (2, 2, 3)]) and not externally_consistent([(5, 0, 1), (2, 2, 3)])
```

:::hint
With `wait=True`, `TT.now().earliest` at true time `t` on the server is `t + offset - eps`; solve
`t + offset - eps = timestamp` for `t`. For the checker, sort transactions by finish time and keep, while
sweeping by start time, the largest timestamp of those already finished; an `O(n^2)` double loop is also
acceptable here.
:::

:::solution
```python
def commit(server, t_start, offsets, eps, wait):
    local = t_start + offsets[server]
    if not wait:
        return local, t_start
    ts = local + eps                                   # TT.now().latest
    finish = ts - offsets[server] + eps                # true time when TT.now().earliest == ts
    return ts, max(finish, t_start)

def externally_consistent(txns):
    by_finish = sorted(txns, key=lambda t: t[2])
    by_start = sorted(txns, key=lambda t: t[1])
    best, i = float("-inf"), 0
    for ts, start, finish in by_start:
        while i < len(by_finish) and by_finish[i][2] < start:
            best = max(best, by_finish[i][0])          # largest timestamp among finished ones
            i += 1
        if best >= ts:
            return False
    return True
```
Because every clock is within `eps` of the truth, `TT.now().latest` is never below the true time, and once
the server's `TT.now().earliest` passes the timestamp, the true time is past it too. So a transaction that
starts after another *finishes* reads a `latest` that is at least the true time, which already exceeds the
earlier timestamp. Without the wait, a server whose clock runs 3 ms fast hands out timestamps that a
transaction on the slow server, starting a millisecond later, undercuts. The test's first case shows the
cost: the commit took 8 ms of waiting, $2\varepsilon$, which is why shrinking $\varepsilon$ was worth
installing atomic clocks.
:::
:::

:::summary
- A **data lake** stores open-format files in cheap **object storage** readable by any engine; it lacks
  atomic multi-file changes, isolation and fast listing, and suffers from **small files**.
- **Hive-style partitioning** lets queries prune folders; partition by coarse, frequently filtered columns.
- **Table formats** (Delta Lake, Iceberg, Hudi) define a table as the live files of a **log of commits**
  over **immutable** data files; an atomic conditional write of the next log entry gives atomic commits,
  **snapshot isolation** and **time travel**.
- Writers use **optimistic concurrency**: commit, and on losing the race, check later commits against
  your read set and removed files; blind appends never conflict.
- Maintenance keeps tables fast: **compaction**, **copy-on-write** or **merge-on-read** deletes,
  **vacuum**, id-based **schema evolution**, and **clustering** (including **Z-order**) for data skipping.
- Across shards, **two-phase commit** gives atomicity (and blocks if the coordinator fails, unless it is
  replicated); **TrueTime with commit wait**, a **timestamp oracle** or **hybrid logical clocks** give a
  global timestamp order for **externally consistent** transactions and snapshot reads.
:::
