---
title: "Project: An end-to-end pipeline over a terabyte of public data"
---

Each lesson in this module took one layer of a modern data platform apart: the shuffle and its
successors, Spark's stages, columnar files, streams with watermarks, transactional tables over object
storage, and vector indexes. In this project you put the layers together on real data that is too big
for one laptop's memory: at least a terabyte (uncompressed) of a public dataset, taken from raw files to
clean, columnar, transactional tables, to answers that someone would actually want, refreshed
incrementally as new data arrives. Budget two to four weeks. You will run it on your own machine with an
external disk, on a small cluster, or on cloud machines, not in the browser; the runnable pieces on this
page are small models of the real thing. A reference design and a runnable miniature of the whole
pipeline are at the end, folded away.

## What you'll build

A pipeline with three layers of tables (often called **bronze**, **silver** and **gold**) and two ways of
updating them:

```text
 raw files            bronze                   silver                         gold
 (as published)  -->  raw records, as-is  -->  parsed, typed, cleaned,   -->  aggregates that answer
                      + ingest log             deduplicated; Parquet,         questions; small, fast,
                                               partitioned, in a table        refreshed incrementally
                                               format with a commit log
        batch backfill: process history in parallel (Spark, Flink, DuckDB, or your own engine)
        incremental:    process each new file as it arrives (a stream with event-time windows)
```

Choose one of these datasets (or another public one of similar size, with a recurring publication
schedule so that the incremental path has something to do):

* **Wikipedia pageview dumps**: hourly files of `project page_title view_count ...` lines for every
  Wikimedia project since 2015; a year is several terabytes uncompressed. Questions: trending articles per
  language, daily distinct articles viewed, seasonal patterns, the effect of news events.
* **GH Archive**: an hourly archive of every public GitHub event (pushes, stars, issues, pull requests)
  as JSON, since 2011; several terabytes. Questions: fastest-growing repositories, language trends,
  bot activity, time to first review.
* **NYC TLC trip records**: every yellow, green and for-hire vehicle trip in New York City since 2009,
  billions of rows. Questions: demand by zone and hour, airport trip durations, effects of pricing changes.
* **Common Crawl**: monthly web crawls of billions of pages; one crawl's WET (plain text) or WAT (metadata)
  files exceed a terabyte. Questions: language distribution of the web, link graphs between domains,
  near-duplicate detection.

The finished pipeline answers at least five concrete questions from the gold tables in seconds, and keeps
them current as new raw files are published.

## Specification

Your pipeline must:

1. **Ingest at least 1 TB of uncompressed source data** (measure it; see the estimate below) into a
   bronze layer that keeps the raw records and an **ingest log** recording, for each source file, its name,
   size, checksum and when it was ingested.
2. Build a **silver** table: parsed, typed, validated and deduplicated records, stored as **Parquet** (or
   ORC), **partitioned** by a coarse column such as date, with files of 128 MB to 1 GB, managed by a
   **table format** (Delta Lake, Apache Iceberg, Apache Hudi, or your own commit log as in lesson 5). Bad
   records go to a **quarantine** table with the reason, never silently dropped.
3. Make every ingest **atomic** and **idempotent**: a job killed at any moment leaves no partial data
   visible, and re-running ingest for a file already committed changes nothing.
4. Build at least three **gold** tables that answer your questions, including at least one **join** with a
   second dataset or dimension table, one **distinct count** (exact, and with HyperLogLog, with the error
   measured), and one **top-k** per group.
5. Provide an **incremental path**: when a new raw file arrives, update silver and gold without
   recomputing history. Treat arrivals as a **stream** with **event-time windows** and a **watermark**,
   and handle files that arrive late (republished, delayed or backfilled) with an explicit policy.
6. Run a **batch backfill** of the full history in parallel, and record, for each stage: wall time, data
   read, data shuffled, data written, number of tasks and the size of the largest task (to expose skew).
7. Include **data-quality checks** that run on every commit: row counts reconcile between layers (raw
   records = silver rows + quarantined rows), keys are unique where they should be, values lie in their
   expected ranges, and freshness (the newest event time) is within the expected delay.
8. Produce a short **report** (four to six pages) with the design, a diagram, the measurements from step 6,
   the answers to your questions, one optimisation you made and its measured effect, and what you would
   change at a hundred times the scale.

Before choosing hardware, estimate what you are dealing with. Download one source file, count its rows
and bytes, and scale. This miniature shows the arithmetic for hourly pageview files:

```python run
# Measured on one sample file (replace with your own measurements):
rows_per_hour = 9_500_000            # lines in one hourly file
bytes_per_row_raw = 45               # average line length, uncompressed
compression_raw = 4.5                # gzip ratio of the published files
bytes_per_row_parquet = 9            # after dictionary + delta encoding + Zstandard

hours = 24 * 365
raw = rows_per_hour * bytes_per_row_raw * hours
print(f"one year: {rows_per_hour * hours / 1e9:.0f} billion rows")
print(f"  raw, uncompressed:   {raw / 1e12:5.2f} TB")
print(f"  as published (gzip): {raw / compression_raw / 1e12:5.2f} TB to download")
print(f"  silver Parquet:      {rows_per_hour * bytes_per_row_parquet * hours / 1e12:5.2f} TB")
for disk_mb_s, cores in [(500, 8), (2000, 32)]:
    scan = raw / compression_raw / (disk_mb_s * 1e6)
    print(f"  reading the gzip files at {disk_mb_s} MB/s: {scan / 3600:4.1f} h "
          f"(decompressing and parsing on {cores} cores is usually the real limit)")
```

Your own numbers will differ; the point is to know, before you start, whether the job takes minutes or
days, which resource limits it, and how much storage each layer needs.

## Leads

**First step.** Download one day of your dataset and write the *whole* pipeline for that day on your
laptop, end to end, however crudely: parse, write Parquet, compute one gold answer. Then grow it in
milestones. Never scale up code you have not run end to end on a small sample: at a terabyte, every bug
costs hours.

### Milestone 1: sample, schema and expectations

Profile a sample before designing anything: field types, null rates, cardinalities, value ranges, and
the skew of the keys you will group by.

:::hint
Take a *stratified* sample (for example one hour from every week), not the first file, because formats
and volumes drift over the years. Load it into DuckDB or pandas and compute, for each column, the number
of distinct values and the share of the most frequent value (lesson 1's skew warning). Write down the
expected ranges now: they become the data-quality checks of milestone 6. Look for junk lines, encodings
(percent-encoded titles, mixed UTF-8), and schema changes between years.
:::

### Milestone 2: bronze and the ingest log

Make ingest of one source file a function that is safe to run twice and safe to kill.

:::hint
Name each output after its source file and a fresh unique id, write it completely, then commit by one
atomic step (a table-format commit, or lesson 5's put-if-absent log entry). The ingest log is the
idempotency key: before ingesting, check whether the file's name and checksum are already committed.
Simulate crashes: kill the process at random moments in a loop and check that the table never shows
partial results and that orphaned files are cleaned up by a vacuum step.
:::

### Milestone 3: silver, partitioned and columnar

Parse, type and clean into Parquet in a table format, choosing the partitioning, the file size and the
sort order inside each file.

:::hint
Partition by date (and perhaps a low-cardinality column such as language or vehicle type), never by a
high-cardinality key. Within each partition, sort by the columns your gold queries filter on, so that
lesson 3's row-group statistics can skip data, and check the effect by measuring how many row groups a
typical query reads. Aim for 128 MB to 1 GB files; if incremental ingest creates small files, schedule a
compaction (lesson 5) and make sure it cannot conflict destructively with ingest. Use dictionary encoding
for repeated strings and check compressed sizes per column with your Parquet library's metadata reader.
:::

### Milestone 4: gold tables and the backfill

Write the gold queries, run the backfill in parallel, and measure every stage.

:::hint
Write the gold logic once as DataFrame or SQL operations so that the same code serves the backfill and the
incremental path. In Spark, read the UI's stage table: tasks, shuffle read and write, the largest task's
duration. A largest task many times the median means skew: salt the hot key or use a broadcast join
(lesson 1), or let adaptive query execution split it (lesson 2). Check that filters are pushed into the
Parquet scan (the plan shows them as pushed filters) and that only the needed columns are read.
:::

### Milestone 5: the incremental path as a stream

Make new files flow through to gold without recomputing history, with a defined policy for late data.

:::hint
Treat each new raw file as a batch of events with event times. Keep gold aggregates keyed by window
(hour or day) and **upsert** them, so that reprocessing a window is idempotent. Choose a watermark from the
measured publication delays (how late do files actually arrive?) and handle files that arrive after their
window was finalised by recomputing that window's aggregates (cheap, because silver is partitioned by
event date). Spark Structured Streaming, Flink, or a small scheduler loop over the ingest log all work;
the guarantees are what matters, so write down which of lesson 4's guarantees you provide and why.
:::

### Milestone 6: data quality and observability

Make the pipeline tell you when it is wrong.

:::hint
Run checks as part of each commit, and refuse to publish a gold version that fails them. Reconcile counts
between layers; check uniqueness of keys with an exact count on silver and a HyperLogLog estimate on the
raw files; alert on freshness (newest event time versus wall-clock time) and on volume anomalies (today's
row count versus the same weekday's median). Keep a table of check results per version: it is also your
evidence in the report.
:::

### Milestone 7: an optimisation worth measuring

Pick the most expensive stage from your measurements and make it substantially cheaper.

:::hint
Candidates: a better sort order or Z-ordering for the dominant filter; replacing an exact distinct count
with HyperLogLog sketches stored per partition and merged at query time; a broadcast join for a small
dimension table; pre-aggregating hourly data into daily partial aggregates; dictionary-encoding a string
key before a shuffle. Measure before and after on the same data and hardware, three runs each, and report
the median with the spread.
:::

## How to test

Correctness at scale is checked against **independent computations on samples** and against
**invariants** that hold for any amount of data.

| Test | How | Expected |
|---|---|---|
| Parsing | a hand-written file with every kind of junk you found | each line in silver or quarantine, with reasons |
| Reconciliation | count raw records, silver rows, quarantine rows per file | raw = silver + quarantine, exactly |
| Idempotency | ingest the same file twice; run the whole pipeline twice | identical table versions' contents |
| Atomicity | kill ingest at random points 50 times, then read | never a partial file's rows; vacuum removes orphans |
| Gold answers | recompute each gold answer for one day in SQLite or pandas, from raw lines | identical results |
| Sketch accuracy | HyperLogLog versus exact distinct counts on 30 days | errors within about 3 standard errors |
| Late data | replay one day's files in shuffled order | gold equals the in-order result after the final watermark |
| Incremental = batch | process a week incrementally and as one backfill | identical gold tables |
| Time travel | read silver at an old version after a compaction | old contents, until vacuum |

The "incremental = batch" row is the most valuable single test: it checks the windows, the watermark
policy, the upserts and the idempotency at once.

## Stretch goals

* **Vector search leg.** Embed a text field (article titles and first paragraphs, repository
  descriptions, page text) with a small open sentence-embedding model, build an IVF-PQ or HNSW index
  (FAISS, or your own from lesson 6), and serve "find items similar to X that trended this week", a
  filtered search. Measure recall@10 against exact search and latency at the 50th and 99th percentiles.
* **Exactly-once streaming end to end.** Feed raw files through a log (Kafka or Redpanda), process with
  Flink or Spark Structured Streaming with checkpoints, and write to the table format with transactional
  commits; then kill workers during processing and prove that gold is unchanged.
* **A cost model.** Predict the backfill's run time and cost from per-stage measurements on 1% of the
  data, then check the prediction on 100%.
* **Your own engine.** Replace the engine for one gold table with your fused-stage executor from lesson 1's
  exercises, distributed over processes on one machine with a real shuffle through local files, and
  compare it with Spark.
* **Schema evolution in anger.** Your dataset's format changed over the years: handle every version with
  one silver schema, using the table format's column ids or explicit migrations.

:::challenge Build your own
A working pipeline is a laboratory for open questions in large-scale data systems. Each direction below
starts from this project and points at current research, with a concrete first step.

1. **Learned data layouts.** Sorting and Z-ordering serve some queries and not others; can the layout be
   learned from the query workload? *Lead:* read Zongheng Yang and colleagues' *Qd-tree: Learning Data
   Layouts for Big Data Analytics* (SIGMOD 2020) and Jialin Ding and colleagues' *Tsunami: A Learned
   Multi-dimensional Index for Correlated Data and Skewed Workloads* (VLDB 2021). *First milestone:* log the
   predicates of a few hundred queries on your silver table, build a greedy tree that splits rows into
   files to maximise skipped files for that log, and compare files read against date partitioning plus
   Z-ordering.
2. **Incremental view maintenance.** Your incremental path recomputes whole windows. Differential
   computation updates results from changes alone, even for joins and iterative queries. *Lead:* read Frank
   McSherry, Derek Murray, Rebecca Isaacs and Michael Isard's *Differential Dataflow* (CIDR 2013) and the
   DBSP paper by Mihai Budiu and colleagues (VLDB 2023). *First milestone:* maintain one gold join
   aggregate by processing insertions and deletions as signed deltas (+1/-1 multiplicities), and show that
   its output equals full recomputation after a random sequence of changes.
3. **Filtered vector search.** Real vector queries carry filters, and neither pre- nor post-filtering
   works well for all selectivities. *Lead:* read Siddharth Gollapudi and colleagues' *Filtered-DiskANN*
   (WWW 2023) and the ACORN paper by Liana Patel and colleagues (SIGMOD 2024). *First milestone:* on
   embeddings of your dataset's text with a categorical attribute, measure recall and latency of
   post-filtering, pre-filtering and filtering during the graph walk across selectivities from 50% to
   0.1%, and plot where each strategy wins.
4. **Approximate query processing.** Many gold answers are needed only to two significant figures.
   *Lead:* read Sameer Agarwal and colleagues' *BlinkDB* (EuroSys 2013) on answering queries from stratified
   samples with error bars, and Graham Cormode and colleagues' survey *Synopses for Massive Data* (2012).
   *First milestone:* build stratified samples of silver at 0.1% and 1%, answer your gold queries from
   them with bootstrap confidence intervals, and measure how often the intervals contain the true
   answer.
5. **Lakehouse metadata at scale.** With millions of files, the commit log and its statistics become the
   bottleneck of planning. *Lead:* read Michael Armbrust and colleagues' *Lakehouse: A New Generation of
   Open Platforms that Unify Data Warehousing and Advanced Analytics* (CIDR 2021) and the Delta Lake paper
   from lesson 5. *First milestone:* generate a table with a million small files in your own commit-log
   format, measure snapshot reconstruction time with and without periodic checkpoints, and design a
   checkpoint layout (for example, partitioned by date) that keeps planning under a second.
:::

## Reference design and solution

A complete terabyte-scale solution depends on the dataset and the hardware you choose, so the reference
here is a design plus a runnable miniature of the whole pipeline on synthetic hourly pageview files.
Compare your structure with it rather than its details.

:::solution Show the reference design and a runnable miniature
**Reference design (Wikipedia pageviews, one year).**

* **Bronze:** the published gzip files, untouched, in object storage under `raw/year=/month=/`, plus an
  ingest log table (file name, size, SHA-256, publication time, ingest time, status).
* **Silver:** a Delta Lake or Iceberg table `pageviews(date, hour, project, title, views)`, partitioned
  by `date`, sorted within each file by `(project, title)`, Zstandard-compressed Parquet with dictionary
  encoding on `project` and `title`, files of about 512 MB written by a daily compaction; ingest appends
  one file per source hour (a blind append, never in conflict) and a nightly compaction rewrites the
  day's files. A `quarantine` table keeps rejected lines with reasons.
* **Gold:** `daily_top(date, project, rank, title, views)` (top 100 per project, a window function over
  a group-by), `daily_distinct(date, project, exact_titles, hll_sketch)` (sketches stored as bytes so that
  weeks and months merge without rescanning), and `trending(date, project, title, ratio)`, which joins
  today's counts with a 28-day rolling baseline (a broadcast of the baseline for small projects; a
  shuffle join with salting of the few huge titles such as the main page for large ones).
* **Incremental path:** a scheduler polls for new hourly files, ingests each (idempotent through the ingest
  log), and recomputes the gold rows of that file's date with upserts; the watermark is "newest hour
  seen minus 3 hours" (measured publication delay), and a republished or late file simply triggers a
  recompute of its date, which is cheap because silver is partitioned by date.
* **Backfill:** the same gold code over all dates, in Spark with adaptive query execution, about 8,000
  input files, 200 to 2,000 shuffle partitions chosen by AQE, with the main page and special pages
  salted in the trending join.
* **Checks per commit:** per-file reconciliation, uniqueness of `(date, hour, project, title)` in silver,
  views greater than 0, freshness within 4 hours, and day-over-day volume within a factor of 2 of the
  weekday median.

**A runnable miniature.** The same architecture in about 150 lines: synthetic hourly files, a silver table
of immutable column files with an atomic, idempotent commit log, partition and column pruning, top-k and
HyperLogLog gold answers, reconciliation, a crash before commit, and a streaming leg with event-time
windows, a watermark and late corrections over shuffled arrivals.

```python run
import os, json, tempfile, hashlib, math
import numpy as np
from collections import defaultdict

ROOT = tempfile.mkdtemp()
PROJECTS = ["en", "de", "fr", "ja", "es"]

# ---------- the source: synthetic hourly pageview files (stand-ins for the real dumps) ----------
def source_file(day, hour, n=4000):
    """Lines 'project page views', like an hourly pageview dump."""
    rng = np.random.default_rng(day * 24 + hour)
    proj = rng.choice(PROJECTS, n, p=[0.5, 0.15, 0.15, 0.1, 0.1])
    page = rng.zipf(1.3, n) % 3000
    views = rng.integers(1, 50, n)
    lines = [f"{p} Page_{g} {v}" for p, g, v in zip(proj, page, views)]
    lines.insert(n // 2, "en Broken_line_without_count")          # real dumps have junk
    return f"pageviews-202612{day:02}-{hour:02}", lines

# ---------- the table: immutable column files + an atomic commit log ----------
def log_dir(table):
    d = os.path.join(ROOT, table, "_log")
    os.makedirs(d, exist_ok=True)
    return d

def commit(table, actions, read_version):
    """Create log entry read_version + 1 atomically (O_EXCL = put-if-absent)."""
    path = os.path.join(log_dir(table), f"{read_version + 1:06}.json")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(fd, "w") as f:
        json.dump(actions, f)
    return True

def version(table):
    return len(os.listdir(log_dir(table))) - 1

def snapshot(table, v=None):
    v = version(table) if v is None else v
    live, sources = {}, {}
    for i in range(v + 1):
        with open(os.path.join(log_dir(table), f"{i:06}.json")) as f:
            for a in json.load(f):
                if a["op"] == "add":
                    live[a["path"]] = a
                    sources[a["source"]] = a["path"]
                else:
                    live.pop(a["path"], None)
    return live, sources

ATTEMPTS = [0]

def write_columns(table, part, cols):
    """One immutable 'file' = a folder of .npy column arrays, under a name never used before."""
    ATTEMPTS[0] += 1
    rel = f"{part}/part-{ATTEMPTS[0]:05}"
    d = os.path.join(ROOT, table, rel)
    os.makedirs(d, exist_ok=True)
    for k, arr in cols.items():
        np.save(os.path.join(d, k + ".npy"), arr, allow_pickle=False)
    return rel

def read_columns(table, rel, names):
    return {k: np.load(os.path.join(ROOT, table, rel, k + ".npy")) for k in names}

# ---------- ingest: raw file -> silver partition, idempotent and atomic ----------
def ingest(fname, lines, crash_before_commit=False):
    _, sources = snapshot("silver")
    if fname in sources:
        return "skipped (already committed)"
    good = [l.split(" ") for l in lines]
    good = [g for g in good if len(g) == 3 and g[2].isdigit()]
    bad = len(lines) - len(good)
    day, hour = fname[10:18], fname[19:21]
    cols = {"project": np.array([PROJECTS.index(g[0]) for g in good], dtype=np.uint8),  # dictionary codes
            "page": np.array([g[1] for g in good]),
            "views": np.array([int(g[2]) for g in good], dtype=np.int32)}
    rel = write_columns("silver", f"date={day}/hour={hour}", cols)
    if crash_before_commit:
        return "crashed: data written, never committed"
    stats = {"rows": len(good), "rejected": bad, "views": int(cols["views"].sum())}
    while not commit("silver", [{"op": "add", "path": rel, "source": fname, "stats": stats}],
                     version("silver")):
        pass                                    # lost a race with another appender: retry (blind append)
    return f"committed {len(good)} rows, rejected {bad}"

# ---------- HyperLogLog for distinct pages ----------
class HLL:
    def __init__(self, p=12):
        self.p, self.reg = p, np.zeros(1 << p, dtype=np.uint8)
    def add_many(self, items):
        for x in items:
            v = int.from_bytes(hashlib.blake2b(x.encode(), digest_size=8).digest(), "big")
            j, w = v >> (64 - self.p), v & ((1 << (64 - self.p)) - 1)
            self.reg[j] = max(self.reg[j], (64 - self.p) - w.bit_length() + 1)
    def count(self):
        m = len(self.reg)
        e = 0.7213 / (1 + 1.079 / m) * m * m / np.sum(2.0 ** -self.reg.astype(float))
        z = int((self.reg == 0).sum())
        return m * math.log(m / z) if e <= 2.5 * m and z else e

# ---------- gold: daily top pages and distinct pages per project ----------
def gold(day):
    live, _ = snapshot("silver")
    parts = [p for p in live if p.startswith(f"date=202612{day:02}/")]        # partition pruning
    views, pages = defaultdict(int), defaultdict(set)
    sketches = defaultdict(HLL)
    for rel in parts:
        c = read_columns("silver", rel, ["project", "page", "views"])         # column pruning
        for pr, pg, v in zip(c["project"].tolist(), c["page"].tolist(), c["views"].tolist()):
            views[(PROJECTS[pr], pg)] += v
            pages[PROJECTS[pr]].add(pg)
        for code in np.unique(c["project"]):
            sketches[PROJECTS[code]].add_many(c["page"][c["project"] == code].tolist())
    top = sorted(((v, k) for k, v in views.items() if k[0] == "en"), reverse=True)[:3]
    return top, {p: (len(pages[p]), round(sketches[p].count())) for p in PROJECTS}

# ---------- run the pipeline ----------
arrivals = [(d, h) for d in (1, 2) for h in range(24)]
rng = np.random.default_rng(9)
tail = arrivals[30:]
rng.shuffle(tail)                                            # most of day 2 arrives out of order
arrivals[30:] = tail
raw_total = 0
for i, (d, h) in enumerate(arrivals):
    fname, lines = source_file(d, h)
    raw_total += sum(int(l.split()[2]) for l in lines if len(l.split()) == 3)
    msg = ingest(fname, lines, crash_before_commit=(i == 5))
    if i in (0, 5):
        print(fname, "->", msg)
    if i == 5:                                               # the restarted job ingests it again
        print(fname, "->", ingest(fname, lines))
print("re-running an old file:", ingest(*source_file(1, 0)))

live, _ = snapshot("silver")
silver_total = sum(a["stats"]["views"] for a in live.values())
on_disk = [os.path.relpath(d, os.path.join(ROOT, "silver")) for d, _, _ in os.walk(os.path.join(ROOT, "silver"))
           if os.path.basename(d).startswith("part-")]
print(f"silver table: version {version('silver')}, {len(live)} live files, "
      f"{len(on_disk)} on disk (orphans, invisible to readers: {sorted(set(on_disk) - set(live))})")
print("reconciliation, raw views == silver views:", raw_total == silver_total)
top, distinct = gold(1)
print("day 1, top en pages:", [(k[1], v) for v, k in top])
print("day 1, distinct pages per project (exact, HyperLogLog):", distinct)

# ---------- streaming leg: 6-hour event-time windows, watermark = newest hour seen - 2 ----------
acc, emitted, sink, max_seen, corrections = defaultdict(int), set(), {}, -1, 0
for d, h in arrivals:                                         # files arrive in the same shuffled order
    t = (d - 1) * 24 + h                                      # event time, in hours
    _, lines = source_file(d, h)
    w = t - t % 6
    acc[w] += sum(int(x[2]) for x in (l.split() for l in lines) if len(x) == 3)
    if w in emitted:                                          # late: upsert a corrected result
        sink[w] = acc[w]
        corrections += 1
    max_seen = max(max_seen, t)
    for w0 in sorted(acc):
        if w0 + 6 <= max_seen - 2 and w0 not in emitted:
            emitted.add(w0)
            sink[w0] = acc[w0]                                # on-time result (an idempotent upsert)
for w0 in sorted(acc):                                        # end of input: final watermark
    sink[w0] = acc[w0]
print(f"stream: {len(sink)} windows, {corrections} late corrections, "
      f"total matches batch: {sum(sink.values()) == raw_total}")
```

How it fits together:

* `commit` creates log entry `n + 1` with `O_EXCL`, the local-file equivalent of put-if-absent: of two
  writers racing for the same version, exactly one wins; the loser of a blind append simply retries at the
  next version.
* `ingest` writes column files under a never-reused name and only then commits. The simulated crash
  leaves `part-00006` on disk but in no snapshot, so readers never see it; a vacuum would delete it. The
  ingest log inside the commits (`source`) makes re-running a file a no-op.
* `gold` prunes partitions by path and reads only three column files per partition, then computes exact
  and HyperLogLog distinct counts side by side, which is how you measure the sketch's error in the report.
* The reconciliation line is the invariant of the "How to test" table: views in the raw lines equal
  views in silver, with junk lines rejected and counted.
* The streaming leg receives day 2's files out of order. Windows fire when the watermark (newest hour
  minus 2) passes their end, and each late file upserts a corrected total for its window; after the final
  watermark the stream's totals equal the batch totals, which is the "incremental = batch" test.
:::
