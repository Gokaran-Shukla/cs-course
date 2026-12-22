---
title: "Spark"
minutes: 120
objectives:
  - "Explain resilient distributed datasets: lazy transformations, actions, lineage and recovery by recomputation"
  - "Split a Spark job into stages at its wide dependencies and predict its shuffles and tasks"
  - "Use caching, co-partitioning and broadcast to remove recomputation and shuffles from iterative jobs"
  - "Explain how Spark SQL's optimiser, code generation and adaptive query execution speed up DataFrame queries"
---

A data scientist trains a logistic-regression model on 100 GB of features: thirty passes of gradient descent
over the same data. On Hadoop MapReduce, each pass is a job that reads the 100 GB from the distributed file
system and writes its result back, so the same bytes are read from disk thirty times. Yet the cluster has
far more than 100 GB of memory in total. Why not load the data once, keep it in memory across the
cluster, and run all thirty passes against it? The obstacle is fault tolerance: memory is lost when a
machine dies, and MapReduce got its reliability precisely from writing everything to replicated disk.
Matei Zaharia and colleagues' answer, *Resilient Distributed Datasets* (NSDI 2012), was to remember *how*
each piece of data was computed instead of replicating the data itself. The resulting system, **Spark**,
ran iterative jobs up to 20 times faster than Hadoop in that paper and became the standard engine for
large-scale batch processing.

## RDDs: partitioned, immutable, and defined by their lineage

A **resilient distributed dataset (RDD)** is an immutable collection split into **partitions**, which can be
computed in parallel on different machines. You create one from storage (a file of 400 blocks gives 400
partitions) or from another RDD by a **transformation** such as `map`, `filter`, `flatMap`,
`reduceByKey` or `join`. Transformations are **lazy**: they only record what to do. An **action** such as
`collect`, `count` or `saveAsTextFile` asks for a result, and only then does Spark plan and run a job.

Each RDD knows its parents and the function that computes its partitions from theirs. This record is its
**lineage**. If a partition is lost, Spark recomputes it from its lineage, going back as far as needed
(at worst, to the input files, which the file system replicates). There is no need to replicate
intermediate data, and no need to log fine-grained updates, because RDDs are never updated in place:
every transformation produces a new RDD.

Here is a working model of RDDs. Each RDD records its parent and whether the dependency is narrow or wide,
and counts how often each partition is computed.

```python run
import zlib
from collections import defaultdict

def part(key, R):
    return zlib.crc32(repr(key).encode()) % R

COMPUTED = defaultdict(int)                 # (rdd id, partition) -> times computed

class RDD:
    count = 0
    def __init__(self, n, compute, parent=None, dep=None, label=""):
        RDD.count += 1
        self.id, self.n, self._compute = RDD.count, n, compute
        self.parent, self.dep, self.label = parent, dep, label
        self.store = None                   # None = not cached

    def partition(self, i):                 # compute (or fetch from cache) partition i
        if self.store is not None and i in self.store:
            return self.store[i]
        COMPUTED[(self.id, i)] += 1
        data = self._compute(i)
        if self.store is not None:
            self.store[i] = data
        return data

    def cache(self):
        self.store = {}
        return self

    # transformations: build a new RDD, compute nothing
    def map(self, f):
        return RDD(self.n, lambda i: [f(x) for x in self.partition(i)], self, "narrow", "map")
    def filter(self, p):
        return RDD(self.n, lambda i: [x for x in self.partition(i) if p(x)], self, "narrow", "filter")
    def flat_map(self, f):
        return RDD(self.n, lambda i: [y for x in self.partition(i) for y in f(x)], self, "narrow", "flatMap")
    def reduce_by_key(self, f, R):
        parent, files = self, {}
        def compute(i):
            if not files:                   # map side: write the shuffle files once
                for j in range(parent.n):
                    buckets = [{} for _ in range(R)]
                    for k, v in parent.partition(j):     # with map-side combining
                        b = buckets[part(k, R)]
                        b[k] = f(b[k], v) if k in b else v
                    files[j] = buckets
            acc = {}                        # reduce side: fetch bucket i of every map output
            for j in files:
                for k, v in files[j][i].items():
                    acc[k] = f(acc[k], v) if k in acc else v
            return sorted(acc.items())
        return RDD(R, compute, self, "wide", "reduceByKey")

    # actions: run a job
    def collect(self):
        return [x for i in range(self.n) for x in self.partition(i)]

    def lineage(self, depth=0):
        s = "  " * depth + f"#{self.id} {self.label} [{self.n} partitions]"
        if self.parent is not None:
            if self.dep == "wide":
                s += "\n" + "  " * depth + "  ---- shuffle (stage boundary) ----"
            s += "\n" + self.parent.lineage(depth + 1)
        return s

def parallelize(data, n):
    return RDD(n, lambda i: data[i::n], label="parallelize")

lines = parallelize(["to be or not to be", "that is the question",
                     "to see or not to see", "the end"], 3)
counts = (lines.flat_map(str.split).map(lambda w: (w, 1))
               .reduce_by_key(lambda a, b: a + b, 2))
print("after building the RDDs, partitions computed:", sum(COMPUTED.values()))
print(counts.lineage())
top = sorted(counts.collect(), key=lambda kv: (-kv[1], kv[0]))[:4]
print("collect() ran the job:", top)
print("partitions computed:", sum(COMPUTED.values()))
```

Building the chain computed nothing; `collect()` triggered the whole job. The lineage reads bottom-up, like a
query plan: parallelize, flatMap, map, then a shuffle into `reduceByKey`.

:::note What Spark code looks like
In real Spark (here PySpark, Spark's Python API) the same job is:

```text
counts = (sc.textFile("logs/")                       # RDD, one partition per file block
            .flatMap(lambda line: line.split())
            .map(lambda w: (w, 1))
            .reduceByKey(lambda a, b: a + b, 200))   # 200 reduce partitions
counts.saveAsTextFile("out/")                        # the action that runs the job
```

The functions you pass are serialised and shipped to the machines (**executors**) that run the tasks.
Your program itself, the **driver**, builds the lineage and schedules the work.
:::

## Narrow and wide dependencies, stages and tasks

Spark's scheduler classifies each dependency between an RDD and its parent.

* A **narrow dependency**: each parent partition is used by at most one child partition (map, filter,
  flatMap, union, and `coalesce`, which merges a few neighbouring partitions). A child partition can be
  computed on one machine from local data, and many narrow steps can be **pipelined** into one pass.
* A **wide** (or **shuffle**) **dependency**: a child partition needs data from many parent partitions
  (`reduceByKey`, `groupByKey`, `distinct`, `repartition`, `sortByKey`, most joins). It requires a
  shuffle.

The **DAG scheduler** walks back from the RDD of the action and cuts the lineage graph at every wide
dependency. Each piece is a **stage**, the same fused stage you met in lesson 1. A stage runs as one
**task** per partition of its last RDD; each task pipelines every narrow transformation in the stage. A stage
that feeds a shuffle is a **shuffle map stage**: its tasks write their output, sorted and partitioned by
key, to local disk as **shuffle files**. The next stage's tasks fetch their partition from those files.
Stages run in dependency order, and stages that do not depend on each other can run at the same time.

One important exception: a `join` of two RDDs that are already partitioned the same way (same
**partitioner**: same hash function and number of partitions) is *narrow*. Partition $i$ of the result
needs only partition $i$ of each input. Spark tracks each RDD's partitioner for exactly this reason.

:::example Counting stages and tasks
**Problem.** Predict the stages, the tasks in each, and the shuffles for this job:

```text
logs   = sc.textFile("logs/")              # 400 blocks -> 400 partitions
counts = logs.map(parse).reduceByKey(add, 100)     # hash-partitioned into 100
users  = sc.textFile("users/").map(to_pair)        # 20 partitions, no partitioner
joined = counts.join(users)                        # uses counts' partitioner
result = joined.filter(is_active).collect()
```

**Plan.** Find the wide dependencies; each one starts a new stage. Then each stage has one task per
partition of its last RDD.

**Solution.**

1. `reduceByKey` is wide: `logs` and its `map` form stage 0, a shuffle map stage with 400 tasks.
2. `join` adopts the partitioner of `counts` (hash, 100 partitions), so the dependency on `counts` is
   narrow, but `users` has no partitioner, so its dependency is wide: `users` with its `map` forms stage 1,
   a shuffle map stage with 20 tasks.
3. The reduce side of `reduceByKey`, the `join` and the `filter` are pipelined into stage 2, which has
   100 tasks.

```python run
# A lineage graph: rdd -> list of (parent, dependency type); partitions per rdd
deps = {"logs": [], "logs.map": [("logs", "narrow")],
        "counts": [("logs.map", "wide")],
        "users": [], "users.map": [("users", "narrow")],
        "joined": [("counts", "narrow"), ("users.map", "wide")],
        "result": [("joined", "narrow")]}
parts = {"logs": 400, "logs.map": 400, "counts": 100, "users": 20, "users.map": 20,
         "joined": 100, "result": 100}

stages = []                               # list of (last rdd, member rdds)
def build_stage(last):
    members, todo, parents = [], [last], []
    while todo:
        r = todo.pop()
        members.append(r)
        for p, kind in deps[r]:
            if kind == "narrow":
                todo.append(p)            # same stage: pipelined
            else:
                parents.append(p)         # stage boundary
    for p in reversed(parents):
        build_stage(p)                    # parent stages first
    stages.append((last, members))

build_stage("result")
for i, (last, members) in enumerate(stages):
    print(f"stage {i}: {parts[last]:3} tasks, rdds {sorted(members)}")
print("shuffles:", sum(kind == "wide" for d in deps.values() for _, kind in d))
print("total tasks:", sum(parts[last] for last, _ in stages))
```

**Check.** Three stages with 400, 20 and 100 tasks; two shuffles (the logs and the users), not three:
`counts` is not shuffled again for the join because it is already partitioned correctly. Had you written
`reduceByKey(add)` with a different number of partitions than the join's, or joined on a different key,
`counts` would have been shuffled a second time.
:::

## Fault tolerance by lineage

When an executor dies, Spark loses the cached partitions and the shuffle files it held. Recovery follows
the lineage:

* A lost partition behind **narrow** dependencies is recomputed from the corresponding parent partitions
  only, on any machine, in parallel with recomputing other lost partitions.
* A lost partition behind a **wide** dependency needs its bucket from *every* map task of the parent
  stage. If those shuffle files survived (they are on other machines, or on an **external shuffle
  service** that outlives executors), only the reduce task reruns. If some were lost too, Spark reruns the
  map tasks that produced them, which may in turn need their own lost inputs.
* Tasks are deterministic functions of their inputs, so rerunning a task gives the same result and
  duplicates are harmless, exactly as in MapReduce.

This is cheap for short lineages and expensive for long ones: after 100 iterations of an algorithm, a lost
partition may need 100 steps of recomputation, and through shuffles that can mean recomputing much of
the dataset. **Checkpointing** (`rdd.checkpoint()`) writes an RDD to reliable storage and truncates its
lineage, which an iterative program does every few iterations.

```python run
# Cost of recovering one lost partition after k iterations, narrow chain vs. a shuffle each iteration
P = 100                      # partitions
def narrow_cost(k):
    return k                 # one partition per step back down the chain
def wide_cost(k, checkpoint_every=None):
    # each step back through a shuffle needs every partition of the previous iteration,
    # which (if lost from memory) needs every partition of the one before, and so on
    depth = k if checkpoint_every is None else k % checkpoint_every
    return 1 + P * depth
for k in (5, 25, 50):
    print(f"after {k:2} iterations: narrow chain {narrow_cost(k):3} tasks | "
          f"shuffle per iteration {wide_cost(k):5} tasks | "
          f"with a checkpoint every 10 {wide_cost(k, 10):4} tasks")
```

These are worst cases, where nothing else survived in memory; in practice cached partitions on healthy
machines stop the recursion early. The principle stands: lineage makes recovery free when nothing fails
and proportional to the lost work when something does, and checkpoints bound the worst case.

## Caching, co-partitioning and broadcast

Three tools turn Spark's model into speed.

**Caching.** `rdd.cache()` (or `persist(level)`) keeps partitions in executor memory after the first
action computes them, so later actions reuse them. Without it, every action recomputes the RDD from its
lineage: a training loop over an uncached RDD rereads and reparses the input on every iteration. Storage
levels trade memory for CPU: deserialised objects (fast, large), serialised bytes (compact, costs
decoding), or memory with spill to disk.

**Co-partitioning.** If an RDD will be joined repeatedly, partition it once with `partitionBy` and cache
it; then every join with a dataset that uses the same partitioner is narrow. PageRank is the classic case:
the link table is big and never changes, the ranks change every iteration.

**Broadcast variables.** `sc.broadcast(value)` ships a read-only value (a lookup table, model weights) to
each executor once, instead of once per task inside every closure. A broadcast hash join is built on it.
(Its counterpart, **accumulators**, collect counters from tasks to the driver; updates made in
transformations may be applied more than once when tasks rerun, so trust them only inside actions.)

:::example Removing the shuffle of the link table from PageRank
**Problem.** PageRank in Spark joins `links` (node, out-links) with `ranks` (node, rank) each iteration,
then emits contributions and sums them with `reduceByKey`. How much data does each iteration shuffle with
and without co-partitioning `links`?

**Plan.** Simulate both strategies on a random graph and count shuffled records: a link list counts as
its number of edges, a rank as one record, and contributions after map-side combining as one record per
(map partition, destination) pair.

**Solution.**

1. Without a partitioner, `links.join(ranks)` shuffles *both* sides every iteration, then
   `reduceByKey` shuffles the contributions.
2. With `links = links.partitionBy(P).cache()`, and ranks produced by `reduceByKey` with the same
   partitioner (`mapValues` keeps it), the join is narrow: only contributions move.

```python run
import random, zlib
def part(k, P): return zlib.crc32(str(k).encode()) % P

rng = random.Random(1)
N, P = 3000, 8
links = {v: rng.sample(range(N), 10) for v in range(N)}
edges = sum(len(o) for o in links.values())

def contributions_shuffled():
    # after map-side combining: one record per (source partition, destination)
    return len({(part(v, P), d) for v, out in links.items() for d in out})

c = contributions_shuffled()
plain = edges + N + c          # shuffle links, shuffle ranks, shuffle contributions
copart = c                     # links stay put; ranks and links are co-partitioned
print(f"{N} nodes, {edges} edges, {P} partitions")
print(f"per iteration, no partitioner:  {plain:6} records shuffled")
print(f"per iteration, co-partitioned:  {copart:6} records shuffled")
print(f"over 30 iterations saved: {30 * (plain - copart):,} records")
```

**Check.** The link table (30,000 edge records) moved every iteration in the plain version and never in
the co-partitioned one. The contributions still move, because a node's rank depends on other partitions'
nodes; that shuffle is inherent to the algorithm. The RDD paper reports a large speed-up for PageRank
from this one change.
:::

## DataFrames, Catalyst and Tungsten

RDDs hold arbitrary objects and run arbitrary functions, so Spark cannot see inside them: it cannot know
that a `filter` only reads one field, or reorder it before a `join`. Spark SQL (Michael Armbrust and
colleagues, SIGMOD 2015) added **DataFrames**: distributed tables with a **schema**, manipulated by
relational operators or by SQL. Because the operations are declarative, an optimiser can rewrite them.

The **Catalyst** optimiser turns a query into a tree of logical operators and applies rules, the same ideas
as data-360's lesson 5 at cluster scale:

* **predicate pushdown**: move filters below joins and into the scan, ideally into the file reader so
  that whole files or row groups are skipped (lesson 3 explains how column files make this possible);
* **column pruning**: read only the columns the query uses;
* **constant folding** and simplification of expressions;
* **join selection**: if one side's estimated size is below a threshold (10 MB by default), use a
  **broadcast hash join**; otherwise a **sort-merge join** with a shuffle of both sides.

Here is predicate pushdown as a rewrite rule on a plan tree, with a count of the rows entering the join:

```python run
import random
rng = random.Random(0)
orders = [{"order_id": i, "user_id": rng.randrange(1000), "amount": rng.randrange(1, 500),
           "status": rng.choice(["paid", "paid", "paid", "refunded", "open"])} for i in range(20000)]
users = [{"user_id": u, "country": rng.choice(["NO", "SE", "DK", "FI", "IS"])} for u in range(1000)]
tables = {"orders": orders, "users": users}
columns = {"orders": set(orders[0]), "users": set(users[0])}

def cols_of(plan):
    kind = plan[0]
    if kind == "scan":   return columns[plan[1]]
    if kind == "filter": return cols_of(plan[3])
    if kind == "join":   return cols_of(plan[2]) | cols_of(plan[3])

def push_down(plan):
    """Move each equality filter as far down as its column allows."""
    kind = plan[0]
    if kind == "scan":
        return plan
    if kind == "join":
        return ("join", plan[1], push_down(plan[2]), push_down(plan[3]))
    _, col, val, child = plan                      # a filter
    child = push_down(child)
    if child[0] == "join":
        _, key, left, right = child
        if col in cols_of(left):
            return ("join", key, push_down(("filter", col, val, left)), right)
        if col in cols_of(right):
            return ("join", key, left, push_down(("filter", col, val, right)))
    return ("filter", col, val, child)

rows_into_joins = 0
def run(plan):
    global rows_into_joins
    kind = plan[0]
    if kind == "scan":
        return tables[plan[1]]
    if kind == "filter":
        return [r for r in run(plan[3]) if r[plan[1]] == plan[2]]
    left, right = run(plan[2]), run(plan[3])       # hash join on plan[1]
    rows_into_joins += len(left) + len(right)
    index = {}
    for r in right:
        index.setdefault(r[plan[1]], []).append(r)
    return [{**l, **r} for l in left for r in index.get(l[plan[1]], [])]

def show(plan, d=0):
    if plan[0] == "scan":   return "  " * d + f"scan {plan[1]}"
    if plan[0] == "filter": return "  " * d + f"filter {plan[1]} = {plan[2]!r}\n" + show(plan[3], d + 1)
    return "  " * d + f"join on {plan[1]}\n" + show(plan[2], d + 1) + "\n" + show(plan[3], d + 1)

query = ("filter", "status", "refunded",
         ("filter", "country", "NO",
          ("join", "user_id", ("scan", "orders"), ("scan", "users"))))
for name, plan in [("as written", query), ("optimised", push_down(query))]:
    rows_into_joins = 0
    result = run(plan)
    print(f"--- {name}: {len(result)} result rows, {rows_into_joins} rows into the join")
    print(show(plan))
```

The answer is identical, and the join handles about a fifth of the rows. On a cluster, those rows are
the ones the join would shuffle.

**Tungsten** is Spark SQL's execution layer. It stores rows in a compact binary format outside the Java
heap (no per-object overhead, no garbage-collection pauses) and uses **whole-stage code generation**: the
operators of a stage are compiled into a single loop with no virtual function call per row, the
compiled-execution idea from data-360's lesson 4. Lesson 3 compares this with the other route to fast
execution, vectorisation.

**Adaptive query execution (AQE)**, on by default since Spark 3.2 (added in 3.0), re-optimises the plan
at each stage boundary, when real sizes are known instead of estimated. After a shuffle map stage it
knows the exact size of every shuffle partition, so it can:

* **coalesce** many tiny partitions into fewer tasks of a sensible size (the default of 200 shuffle
  partitions is wrong for most jobs, in one direction or the other);
* **switch** a planned sort-merge join to a broadcast join when one side turned out small;
* **split skewed partitions**: a partition much bigger than the median (by default, more than 5 times the
  median and over 256 MB) is split into several tasks, each joined with a copy of the matching partition
  of the other side. This is lesson 1's salting, done automatically.

:::warning Common mistakes
- **Thinking a transformation ran.** `rdd.map(f)` returns at once; errors in `f` appear only at the next
  action, often far away in the code. Timing a transformation measures nothing.
- **Forgetting to cache in a loop.** An uncached RDD used in every iteration is recomputed from its input
  every time. Conversely, caching everything evicts what matters; cache what is reused.
- **`collect()` on a big RDD.** It brings every record to the driver's memory. Use `take`, write the
  result to storage, or aggregate first.
- **`groupByKey` followed by a sum.** It shuffles every value and builds the whole list per key;
  `reduceByKey` (or `aggregateByKey`) combines on the map side first.
- **`coalesce(1)` before writing.** Coalesce is narrow, so it reduces the parallelism of the *whole
  stage*, not only the write: the stage's expensive work then runs in a single task. Use `repartition`
  (a shuffle) if the upstream work is heavy.
- **Side effects in transformations.** Tasks may rerun (failures, speculative copies), so a `map` that
  sends e-mails or increments an external counter may do so twice.
- **Python UDFs on DataFrames.** An opaque Python function is a black box to Catalyst (no pushdown) and
  forces rows to be copied between the JVM and Python. Prefer built-in column functions.
:::

:::quiz Quick check
- q: "Which of these Spark operations have a narrow dependency on their parent? Select all that apply."
  type: multi
  options: ["`filter`", "`reduceByKey`", "`coalesce(10)` on an RDD of 100 partitions", "`join` of two RDDs hash-partitioned the same way into 50 partitions", "`distinct`"]
  answer: [A, C, D]
  solution: |
    1. A: each output partition comes from exactly one input partition. Narrow.
    2. B: values for one key are spread over all input partitions, so it needs a shuffle. Wide.
    3. C: coalesce merges groups of about 10 neighbouring partitions without a shuffle. Narrow (each parent partition is used by exactly one child).
    4. D: with the same partitioner, partition i of the result needs only partition i of each input. Narrow.
    5. E: removing duplicates must bring equal records together, which needs a shuffle. Wide.
- q: "A job reads 300 partitions, does `map` then `reduceByKey(f, 50)` then `filter` then `saveAsTextFile`. How many stages and tasks run?"
  options: ["1 stage, 300 tasks", "2 stages: 300 tasks then 50 tasks", "3 stages: 300, 50 and 50 tasks", "2 stages: 300 tasks then 300 tasks"]
  answer: B
  solution: |
    1. The only wide dependency is reduceByKey, so there is one stage boundary: two stages.
    2. Stage 0 (read and map) has one task per input partition: 300.
    3. Stage 1 (reduce side, filter, save) is pipelined and has one task per partition of its last RDD: 50.
    4. So **B**. C invents an extra stage for filter, which is narrow and pipelined.
- q: "An executor holding some shuffle files of stage 0 dies while stage 1 is running. What does Spark do?"
  options: ["Restarts the whole job from the input", "Reruns only the stage 0 map tasks whose output was lost, then the affected stage 1 tasks", "Reads the lost shuffle files from their replicas", "Fails the job, because shuffle data is not fault tolerant"]
  answer: B
  solution: |
    1. Shuffle files are not replicated (C is wrong), but they are deterministic outputs of map tasks.
    2. The scheduler notices fetch failures, resubmits the lost map tasks of stage 0 (from their inputs, which are still available), and then reruns the stage 1 tasks that could not fetch their data.
    3. Rerunning everything (A) is unnecessary, and failing (D) is what lineage avoids. So **B**.
- q: "Why can Catalyst push a filter below a join in a DataFrame query, but Spark cannot do the same for an RDD `filter` whose function is an arbitrary Python lambda?"
  options: ["RDD filters are always wide", "Catalyst sees which columns the DataFrame filter reads; a lambda is opaque, so Spark cannot know which side of the join it depends on", "Lambdas cannot be serialised", "Pushdown only works in SQL text, not in code"]
  answer: B
  solution: |
    1. Moving a filter below a join is only valid if the filter reads columns from one side only.
    2. A DataFrame expression such as `col("country") == "NO"` names its columns, so the optimiser can check this.
    3. A lambda is a black box: Spark cannot inspect what it reads. So **B**. A is false (filter is narrow); C is false (lambdas are serialised all the time); D is false (the DataFrame API is optimised exactly like SQL).
:::

## Exercises

:::exercise [easy] Tasks per stage
Write `stage_tasks(n_input, ops)` returning the number of tasks in each stage of a job. `ops` is a list of
`(name, n)` pairs applied in order to an input of `n_input` partitions. `"map"`, `"filter"` and
`"flatMap"` (with `n = None`) are narrow and keep the partition count; `"coalesce"` is narrow and sets
the count to `min(n, current)`; `"reduceByKey"`, `"groupByKey"`, `"repartition"` and `"sortByKey"` are
wide: they end the current stage and start a new one with `n` partitions. A stage has one task per
partition of its *last* RDD.

```python starter
def stage_tasks(n_input, ops):
    pass
```

```python tests
assert stage_tasks(100, [("map", None), ("filter", None)]) == [100]
assert stage_tasks(300, [("map", None), ("reduceByKey", 50), ("filter", None)]) == [300, 50]
assert stage_tasks(100, [("map", None), ("reduceByKey", 20), ("coalesce", 5)]) == [100, 5]
assert stage_tasks(100, [("coalesce", 1), ("repartition", 40)]) == [1, 40], "coalesce shrinks its whole stage"
assert stage_tasks(10, [("coalesce", 50)]) == [10], "coalesce cannot add partitions"
assert stage_tasks(8, [("groupByKey", 4), ("sortByKey", 16), ("map", None)]) == [8, 4, 16]
```

:::solution
```python
NARROW = {"map", "filter", "flatMap"}
WIDE = {"reduceByKey", "groupByKey", "repartition", "sortByKey"}

def stage_tasks(n_input, ops):
    stages = []
    current = n_input
    for name, n in ops:
        if name in NARROW:
            continue
        if name == "coalesce":
            current = min(n, current)
        elif name in WIDE:
            stages.append(current)          # the stage ends with its last RDD's partitions
            current = n
        else:
            raise ValueError(name)
    stages.append(current)
    return stages
```
Only wide operations create stage boundaries, so the partition count at the moment a stage ends decides
how many tasks it runs. The fourth test shows the `coalesce(1)` trap from the warning box: the first stage
runs as a single task, however heavy its work.
:::
:::

:::exercise [easy] Which parent partitions?
Write `parents_needed(kind, i, n_parent, n_child)`, returning the sorted list of parent partitions that
child partition `i` needs. `kind` is `"one_to_one"` (map, filter: partition `i` needs parent `i`),
`"coalesce"` (child `i` needs parents `i * n_parent // n_child` up to but not including
`(i + 1) * n_parent // n_child`) or `"shuffle"` (every parent partition).

```python starter
def parents_needed(kind, i, n_parent, n_child):
    pass
```

```python tests
assert parents_needed("one_to_one", 3, 10, 10) == [3]
assert parents_needed("coalesce", 0, 10, 3) == [0, 1, 2]
assert parents_needed("coalesce", 2, 10, 3) == [6, 7, 8, 9]
assert sorted(p for c in range(3) for p in parents_needed("coalesce", c, 10, 3)) == list(range(10)), "each parent used exactly once"
assert parents_needed("shuffle", 1, 4, 2) == [0, 1, 2, 3]
```

:::solution
```python
def parents_needed(kind, i, n_parent, n_child):
    if kind == "one_to_one":
        return [i]
    if kind == "coalesce":
        return list(range(i * n_parent // n_child, (i + 1) * n_parent // n_child))
    if kind == "shuffle":
        return list(range(n_parent))
    raise ValueError(kind)
```
This is exactly the question the recovery code asks when a partition is lost. For the two narrow kinds the
answer is a few partitions; for a shuffle it is all of them, which is why lost data behind a wide
dependency is expensive to rebuild unless the shuffle files survived.
:::
:::

:::exercise [medium] Caching and losing partitions
Complete the class `RDD`. `RDD(n, compute)` has `n` partitions; `compute(i)` returns partition `i` as a
list. `partition(i)` returns partition `i`: from the cache if the RDD is cached and holds it, otherwise
by calling `compute(i)`, adding 1 to `self.computed`, and storing it if cached. `cache()` turns caching on
and returns `self`; `lose(i)` deletes partition `i` from the cache (a dead executor); `map(f)` and
`filter(p)` return new RDDs whose partitions are computed from this RDD's `partition(i)`; `collect()`
returns all partitions concatenated in order.

```python starter
class RDD:
    def __init__(self, n, compute):
        self.n = n
        self.compute = compute
        self.computed = 0
        self.store = None

    def partition(self, i):
        pass

    def cache(self):
        pass

    def lose(self, i):
        pass

    def map(self, f):
        pass

    def filter(self, p):
        pass

    def collect(self):
        pass
```

```python tests
data = list(range(20))
base = RDD(4, lambda i: data[i * 5:(i + 1) * 5])
sq = base.map(lambda x: x * x)
ev = sq.filter(lambda x: x % 2 == 0)
assert base.computed == 0, "transformations are lazy"
assert ev.collect() == [x * x for x in data if x % 2 == 0]
assert base.computed == 4 and sq.computed == 4
ev.collect()
assert base.computed == 8, "without cache, a second action recomputes everything"
sq.cache()
sq.collect(); sq.collect(); ev.collect()
assert sq.computed == 12 and base.computed == 12, "computed once more while caching, then served from the cache"
sq.lose(2)
assert ev.collect() == [x * x for x in data if x % 2 == 0]
assert sq.computed == 13 and base.computed == 13, "only the lost partition is recomputed, from lineage"
```

:::hint
`map` can be `RDD(self.n, lambda i: [f(x) for x in self.partition(i)])`. Calling `self.partition(i)`
(not `self.compute(i)`) is what makes the child use the cache of its parent.
:::

:::solution
```python
class RDD:
    def __init__(self, n, compute):
        self.n = n
        self.compute = compute
        self.computed = 0
        self.store = None

    def partition(self, i):
        if self.store is not None and i in self.store:
            return self.store[i]
        self.computed += 1
        data = self.compute(i)
        if self.store is not None:
            self.store[i] = data
        return data

    def cache(self):
        if self.store is None:
            self.store = {}
        return self

    def lose(self, i):
        if self.store is not None:
            self.store.pop(i, None)

    def map(self, f):
        return RDD(self.n, lambda i: [f(x) for x in self.partition(i)])

    def filter(self, p):
        return RDD(self.n, lambda i: [x for x in self.partition(i) if p(x)])

    def collect(self):
        return [x for i in range(self.n) for x in self.partition(i)]
```
The child RDDs keep a reference to their parent (inside the lambda) rather than to its data: that
reference *is* the lineage. Caching stops the recomputation at `sq`, so later actions on `ev` cost only the
`filter`. When partition 2 of `sq` is lost, the next action finds it missing, recomputes it from `base`'s
partition 2 alone (a narrow dependency) and caches it again; the other three cached partitions are reused.
:::
:::

:::exercise [medium] Column pruning
Plans are tuples: `("scan", table)`, `("filter", col, value, child)`, `("join", key, left, right)` and
`("project", cols, child)` where `cols` is a list. `schemas` maps each table to its set of columns, and
column names are unique across tables except join keys, which appear in both. Write
`needed_columns(plan, schemas)` returning a dict from each scanned table to the set of its columns that
the query actually uses: those projected at the top (or all columns, if there is no project at the top),
those tested by filters, and join keys.

```python starter
def needed_columns(plan, schemas):
    pass
```

```python tests
schemas = {"orders": {"order_id", "user_id", "amount", "status", "note"},
           "users": {"user_id", "country", "name", "bio"}}
q = ("project", ["order_id", "country"],
     ("filter", "status", "paid",
      ("join", "user_id", ("scan", "orders"), ("scan", "users"))))
assert needed_columns(q, schemas) == {"orders": {"order_id", "user_id", "status"},
                                      "users": {"user_id", "country"}}
assert needed_columns(("scan", "users"), schemas) == {"users": {"user_id", "country", "name", "bio"}}
q2 = ("project", ["amount"], ("filter", "status", "open", ("scan", "orders")))
assert needed_columns(q2, schemas) == {"orders": {"amount", "status"}}
```

:::hint
Walk the tree top-down carrying the set of columns required from above. A `project` replaces the
required set with its `cols`; a `filter` adds its column; a `join` adds its key and passes the set to both
children; a `scan` keeps the intersection of the required set with its schema. Start with `None` to mean
"everything".
:::

:::solution
```python
def needed_columns(plan, schemas):
    out = {}
    def walk(node, required):
        kind = node[0]
        if kind == "scan":
            table = node[1]
            cols = schemas[table] if required is None else required & schemas[table]
            out[table] = out.get(table, set()) | set(cols)
        elif kind == "project":
            walk(node[2], set(node[1]))
        elif kind == "filter":
            walk(node[3], None if required is None else required | {node[1]})
        elif kind == "join":
            req = None if required is None else required | {node[1]}
            walk(node[2], req)
            walk(node[3], req)
        else:
            raise ValueError(kind)
    walk(plan, None)
    return out
```
Required columns flow from the top of the plan to the scans: each operator adds what it reads itself. For
the first query, `note`, `amount`, `name` and `bio` are never read, so a column store (lesson 3) never
loads them from disk: five of nine columns skipped before any data is touched. A filter or join above a
`None` (no projection) leaves everything required, which is why `SELECT *` defeats this optimisation.
:::
:::

:::exercise [hard] Adaptive coalescing and skew splitting
After a shuffle map stage, AQE knows the size of each shuffle partition. Write
`aqe_tasks(sizes, target, factor, threshold)` that plans the reduce tasks, walking the partitions in
order. A partition is **skewed** if its size is greater than `factor` times the median of `sizes`
(`statistics.median`) **and** greater than `threshold`. A skewed partition ends the current group and
becomes the task `("split", index, k)` with `k = ceil(size / target)`. Other partitions are grouped into
tasks `("coalesced", [indices])`: add a partition to the current group if the group's total plus its size
is at most `target`, otherwise close the group and start a new one. Close the last group at the end.

```python starter
import math, statistics

def aqe_tasks(sizes, target, factor, threshold):
    pass
```

```python tests
sizes = [10, 20, 5, 40, 30, 900, 15, 15, 60]
t = aqe_tasks(sizes, 64, 5, 256)
assert t == [("coalesced", [0, 1, 2]), ("coalesced", [3]), ("coalesced", [4]),
             ("split", 5, 15), ("coalesced", [6, 7]), ("coalesced", [8])], t
assert aqe_tasks([1] * 10, 64, 5, 256) == [("coalesced", list(range(10)))]
assert aqe_tasks([100, 1, 1], 64, 5, 50) == [("split", 0, 2), ("coalesced", [1, 2])], "100 > 5 x median 1 and > 50: skewed"
assert aqe_tasks([300, 1, 1], 64, 5, 256) == [("split", 0, 5), ("coalesced", [1, 2])]
assert aqe_tasks([300, 1, 1], 64, 5, 400) == [("coalesced", [0]), ("coalesced", [1, 2])], "under the threshold: not skewed"
```

:::hint
Compute the median once. Keep `group` (a list of indices) and `total`. Remember that a partition bigger
than `target` but not skewed still becomes a group on its own.
:::

:::solution
```python
import math, statistics

def aqe_tasks(sizes, target, factor, threshold):
    med = statistics.median(sizes)
    tasks, group, total = [], [], 0
    def close():
        nonlocal group, total
        if group:
            tasks.append(("coalesced", group))
        group, total = [], 0
    for i, s in enumerate(sizes):
        if s > factor * med and s > threshold:
            close()
            tasks.append(("split", i, math.ceil(s / target)))
            continue
        if group and total + s > target:
            close()
        group.append(i)
        total += s
    close()
    return tasks
```
Coalescing merges only *neighbouring* partitions, so a task reads a contiguous range of each map
output's shuffle file: one sequential read instead of many small ones. The skew rule needs both
conditions: "much bigger than typical" (relative) and "big in absolute terms" (so a 2 KB partition among
1 KB ones is left alone). In a join, each of the `k` pieces of a split partition is joined with a full copy
of the matching partition from the other side, which is correct because every matching row is still
present for each piece. The last two tests show the two rules working together: a 300-unit partition among
1-unit ones is split when the absolute threshold is 256, but left whole when it is 400.
:::
:::

:::exercise [hard] What must rerun after an executor dies?
A job's stages are given in dependency order as a dict `stages` from stage id to
`{"tasks": n, "parents": [stage ids]}`; the last stage in the dict is the final (result) stage, and every
other stage is a shuffle map stage. `outputs` maps each finished shuffle map stage to a list giving, for
each of its tasks, the executor holding that task's shuffle file. Executor `dead` has just died, and the
final stage must now run in full. Write `tasks_to_rerun(stages, outputs, dead)` returning a dict from
stage id to the sorted list of task indices that must run: all tasks of the final stage; for a shuffle map
stage whose output is needed, the tasks whose output was on `dead`. A stage's output is needed if a stage
that must run tasks reads it. Leave out stages with nothing to run.

```python starter
def tasks_to_rerun(stages, outputs, dead):
    pass
```

```python tests
stages = {0: {"tasks": 4, "parents": []},
          1: {"tasks": 2, "parents": []},
          2: {"tasks": 3, "parents": [0]},
          3: {"tasks": 2, "parents": [1, 2]}}
outputs = {0: ["e1", "e2", "e1", "e3"], 1: ["e2", "e3"], 2: ["e3", "e3", "e3"]}
assert tasks_to_rerun(stages, outputs, "e1") == {3: [0, 1]}, "stage 0 lost output, but stage 2 needn't rerun"
assert tasks_to_rerun(stages, outputs, "e3") == {0: [3], 1: [1], 2: [0, 1, 2], 3: [0, 1]}
assert tasks_to_rerun(stages, outputs, "e2") == {1: [0], 3: [0, 1]}
assert tasks_to_rerun(stages, outputs, "e9") == {3: [0, 1]}
```

:::hint
Work backwards from the final stage with a queue of stages that must run something. When a stage must run
some tasks, every parent's output is needed: add the parent's lost tasks, and, if there are any, queue the
parent too. A parent whose shuffle files all survived needs nothing, and neither do *its* parents.
:::

:::solution
```python
from collections import deque

def tasks_to_rerun(stages, outputs, dead):
    final = list(stages)[-1]
    rerun = {final: list(range(stages[final]["tasks"]))}
    queue = deque([final])
    while queue:
        s = queue.popleft()
        for p in stages[s]["parents"]:
            if p in rerun:
                continue
            lost = [i for i, ex in enumerate(outputs[p]) if ex == dead]
            if lost:
                rerun[p] = lost
                queue.append(p)
    return {s: sorted(t) for s, t in rerun.items()}
```
This is lineage-based recovery at the level of Spark's scheduler. In the first test, the dead executor
held output of stage 0, but stage 2 had already consumed it and stage 2's own output is safe, so nothing
before the final stage reruns: lineage only reaches back as far as data is actually missing. In the second
test, executor `e3` held all of stage 2's output; rerunning stage 2 needs stage 0's output, of which task
3's file was also on `e3`, so the damage cascades one level further. An external shuffle service that
keeps shuffle files alive when an executor dies would make all of these lists, except the final stage's,
empty.
:::
:::

:::summary
- An **RDD** is an immutable, partitioned collection defined by its **lineage**; **transformations** are
  lazy and **actions** run jobs; lost partitions are recomputed rather than replicated.
- **Narrow** dependencies (map, filter, coalesce, co-partitioned joins) are pipelined within a **stage**;
  **wide** ones need a shuffle and start a new stage. A stage has one **task** per partition of its last RDD.
- Recovery reruns only the tasks whose outputs are missing; long lineages through shuffles are bounded with
  **checkpoints**.
- **Caching** reuses data across actions and iterations; **co-partitioning** turns repeated joins into
  narrow dependencies; **broadcast variables** ship read-only data to each executor once.
- **DataFrames** expose structure to the **Catalyst** optimiser (pushdown, pruning, join selection), and
  **Tungsten** executes stages as compact generated code over binary rows.
- **Adaptive query execution** re-plans at stage boundaries from real shuffle sizes: coalescing small
  partitions, switching to broadcast joins and splitting skewed partitions.
:::
