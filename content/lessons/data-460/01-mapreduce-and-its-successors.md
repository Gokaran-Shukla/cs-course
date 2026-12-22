---
title: "MapReduce and its successors"
minutes: 120
objectives:
  - "Write MapReduce jobs as map, combine, partition and reduce functions, and estimate how much data each job shuffles"
  - "Diagnose partition skew and fix it with sampled range partitioning and key salting"
  - "Implement reduce-side and broadcast joins and choose between them from their costs"
  - "Explain why chains of MapReduce jobs are slow for iterative work, and how dataflow engines and Pregel remove the cost"
---

Yesterday your website wrote 10 TB of click logs. Your manager wants, by 9 am, the hundred pages with the
most *distinct* visitors in each country. One good server reads about 500 MB/s from disk, so just reading
the logs takes about 20,000 seconds: five and a half hours, before any computing. A thousand servers each
reading a thousandth of the logs finish the reading in 20 seconds. Reading in parallel is the easy part.
The hard part is that every click on page `/home` from Norway must end up on the *same* machine as every
other such click, wherever it was logged, so that someone can count the distinct visitors. Moving data so
that records with equal keys meet is called the **shuffle**, and it is the centre of every large-scale
data system. This lesson studies the shuffle through MapReduce, the system that made it routine, and the
engines that replaced it.

## The shape of a MapReduce job

You met MapReduce in dist-301 (lesson 7) as a case study in fault tolerance. Here we look at it as a
*programming model* and a *cost model*. A job has five phases; the programmer writes the first three
functions and the framework does everything else.

| Phase | Who | What happens |
|---|---|---|
| **map** | you | each input record becomes zero or more `(key, value)` pairs |
| **combine** | you (optional) | on the map machine, values with the same key are pre-reduced |
| **partition** | you (default: hash) | each key is assigned to one of $R$ reduce tasks |
| **shuffle and sort** | framework | each reduce task fetches its partition from every map task and merge-sorts it by key |
| **reduce** | you | each key and the list of all its values become output records |

A **combiner** is a reduce function run locally on each map task's output *before* the shuffle. For word
counting, a map task that sees the word `the` 40,000 times can send one pair `("the", 40000)` instead of
40,000 pairs `("the", 1)`. The sort inside the shuffle is exactly the external merge sort of data-360
(lesson 4): map tasks spill sorted runs to local disk, and reduce tasks merge the runs they fetch.

Here is a complete MapReduce engine in thirty lines. It counts how many records it shuffles, which is the
number that decides how fast a real job runs.

```python run
import zlib
from collections import defaultdict

def part(key, R):
    """A stable hash partitioner (Python's hash() of a str changes from run to run)."""
    return zlib.crc32(repr(key).encode()) % R

def run_job(splits, mapper, reducer, R=4, combiner=None, partitioner=part):
    stats = {"map_out": 0, "shuffled": 0, "reducer_load": [0] * R}
    partitions = [defaultdict(list) for _ in range(R)]
    for split in splits:                        # one map task per input split
        local = defaultdict(list)
        for record in split:
            for k, v in mapper(record):
                local[k].append(v)
                stats["map_out"] += 1
        for k, vs in local.items():             # spill: combine, then partition
            if combiner is not None:
                vs = list(combiner(k, vs))
            r = partitioner(k, R)
            partitions[r][k].extend(vs)
            stats["shuffled"] += len(vs)
            stats["reducer_load"][r] += len(vs)
    out = {}
    for p in partitions:                        # one reduce task per partition
        for k in sorted(p):                     # reducers see their keys in sorted order
            for result in reducer(k, p[k]):
                out[k] = result
    return out, stats

lines = ["the quick brown fox jumps over the lazy dog the dog sleeps",
         "the fox runs and the dog runs after the fox"]
splits = [[line] * 50 for line in lines]       # two map tasks, 50 copies of a line each

def wc_map(line):
    for w in line.split():
        yield w, 1

def wc_sum(word, counts):
    yield sum(counts)

for comb in (None, wc_sum):
    out, st = run_job(splits, wc_map, wc_sum, combiner=comb)
    print("with combiner   " if comb else "without combiner", "| the:", out["the"],
          "| map output:", st["map_out"], "| records shuffled:", st["shuffled"])
```

The combiner cut the shuffle from 1,100 records to 15 (one per distinct word per map task) without
changing the answer. On real text the saving is less dramatic but still large, because word frequencies
are heavily skewed.

**When is a combiner legal?** The framework may run it zero, one or several times, on any subset of a
key's values. So the combiner must be a function whose repeated, partial application does not change the
final result: the reduce must be **associative** and **commutative**, and the combiner's output must have
the same type as its input. Sum, count, min and max qualify. Mean does not: the mean of partial means is
wrong whenever the parts have different sizes. The fix is to carry a pair:

```python run
temps = [("Oslo", 2.0), ("Oslo", 4.0), ("Oslo", 9.0)]
# wrong: combine to a mean, then average the means
part_a, part_b = [2.0, 4.0], [9.0]
mean_of_means = (sum(part_a) / len(part_a) + sum(part_b) / len(part_b)) / 2
print("mean of partial means:", mean_of_means)
# right: combine to (sum, count) pairs, divide only in the reducer
pairs = [(sum(part_a), len(part_a)), (sum(part_b), len(part_b))]
s = sum(p[0] for p in pairs); n = sum(p[1] for p in pairs)
print("true mean:            ", s / n)
```

**The cost model.** For a job with $M$ map tasks and $R$ reduce tasks, three quantities decide the running
time: the bytes read, the bytes **shuffled** (every one crosses the network, is written to and read from
local disk, and is sorted), and the bytes written to the distributed file system (each written three
times, once per replica). There is also a hidden count: each reduce task fetches one segment from each map
task, so a shuffle has $M \times R$ segments. With $M = 10{,}000$ and $R = 2{,}000$ that is twenty million
small reads, often only tens of kilobytes each, which is why later systems merge segments before the
fetch (Riffle, EuroSys 2018; the push-based shuffle Magnet, VLDB 2020).

## Partitioning and skew

The partitioner decides which reduce task gets each key. The default, $\text{hash}(k) \bmod R$, spreads
*keys* evenly, but a reduce task's work is proportional to the number of *records* it receives. Real keys
follow **heavy-tailed** distributions: a few pages, users or words account for a large share of records
(Zipf's law). A reduce task that receives a hot key runs long after the others finish, and the job's time
is the time of its slowest task. This uneven distribution of work is called **skew**, and the slow task a
**straggler**.

```python run
import zlib
from collections import Counter

def part(key, R):
    return zlib.crc32(repr(key).encode()) % R

# Zipf-like frequencies: key i appears about 100,000 / i times
counts = Counter({f"page{i}": 100_000 // i for i in range(1, 2001)})
total, R = sum(counts.values()), 16

def loads(assign):
    load = [0] * R
    for k, c in counts.items():
        for r, n in assign(k, c):
            load[r] += n
    return load

plain = loads(lambda k, c: [(part(k, R), c)])
print(f"{total:,} records, {len(counts)} keys, R = {R}")
print(f"hottest key alone: {counts['page1'] / total:.1%} of all records, ideal share per reducer {1/R:.1%}")
print(f"hash partitioning: max/mean load = {max(plain) / (total / R):.2f}")

# Salting: split each hot key into S sub-keys (key, 0) ... (key, S-1) in a first round
S = 16
hot = {k for k, c in counts.items() if c > total / (4 * R)}
def salted(k, c):
    if k not in hot:
        return [(part(k, R), c)]
    return [(part((k, s), R), c // S + (1 if s < c % S else 0)) for s in range(S)]
print(f"salting {len(hot)} hot keys into {S}: max/mean load = {max(loads(salted)) / (total / R):.2f}")
```

No partitioner can split a *single key's* records over several reducers if the reducer must see them all
at once. **Salting** changes the job instead: in a first round, append a salt $s \in \{0, \dots, S-1\}$ to
each hot key so that its records go to $S$ different reducers, each of which produces a partial result; a
second, much smaller round combines the $S$ partial results per key. This works for exactly the
operations a combiner can perform (counts, sums, distinct-count sketches), and it costs one extra round.

**Range partitioning** solves a different problem. If you want the *output* to be globally sorted, hash
partitioning is useless: each reducer's output is sorted, but the files cannot simply be concatenated.
Instead, choose $R - 1$ **split points** so that reducer $i$ receives keys between split $i-1$ and split
$i$. Good split points come from a **sample**: read a small random fraction of the input, sort it, and
take its quantiles. This is how Hadoop's TeraSort won the terabyte sort benchmark in 2008: sample, then
range-partition, then let each reducer sort its range.

```python run
import bisect, random

rng = random.Random(7)
data = [rng.lognormvariate(0, 2) for _ in range(200_000)]       # a very lopsided distribution
R = 8
sample = sorted(rng.sample(data, 2_000))                          # 1% sample
splits = [sample[i * len(sample) // R] for i in range(1, R)]
print("split points:", [round(s, 3) for s in splits])

load = [0] * R
for x in data:
    load[bisect.bisect_right(splits, x)] += 1
print("records per reducer:", load)
print(f"max/mean = {max(load) / (len(data) / R):.3f}")
naive = [0] * R                                                   # equal-width ranges instead
width = max(data) / R
for x in data:
    naive[min(int(x / width), R - 1)] += 1
print("equal-width ranges: ", naive)
```

Equal-width ranges put nearly everything on the first reducer; sampled quantiles give each reducer within
a few per cent of its fair share, from a 1% sample. Range partitioning cannot fix a single hot key either:
if one value makes up 30% of the data, some reducer receives at least 30%.

## Joins in MapReduce

Joins are where the shuffle earns its keep. Suppose `users(user_id, name, country)` and `clicks(user_id,
url)`, and you want each click with its user's country. There are two standard plans.

A **reduce-side join** (also called a **repartition join** or **shuffle join**) maps *both* inputs, tagging
each record with its source, using the join key as the shuffle key. Each reducer receives, for one key,
all users and all clicks with that key, and outputs their cross product. A **broadcast join** (or
**map-side join**) copies the *small* input in full to every map task, which loads it into a hash table
and streams the large input past it; there is no shuffle at all.

```python run
from collections import defaultdict

users = [(1, "Amina", "UK"), (2, "Bo", "SE"), (3, "Chen", "CN")]
clicks = [(1, "/home"), (3, "/cart"), (1, "/buy"), (4, "/home")]

# Reduce-side join: tag, shuffle on user_id, cross product in the reducer
groups = defaultdict(list)
for u in users:
    groups[u[0]].append(("U", u))
for c in clicks:
    groups[c[0]].append(("C", c))

def join_reduce(key, tagged):
    us = [r for t, r in tagged if t == "U"]
    cs = [r for t, r in tagged if t == "C"]
    for u in us:
        for c in cs:
            yield (u[1], u[2], c[1])

print("reduce-side:", sorted(r for k in sorted(groups) for r in join_reduce(k, groups[k])))

# Broadcast join: every map task gets the whole small table as a dict
small = {u[0]: u for u in users}
def broadcast_map(click):
    u = small.get(click[0])
    if u is not None:                       # inner join: drop clicks with no user
        yield (u[1], u[2], click[1])
print("broadcast:  ", sorted(r for c in clicks for r in broadcast_map(c)))
```

Both give the same answer; their costs differ completely. Let $|L|$ be the large input, $|S|$ the small
one, and $N$ the number of map tasks (or machines, if tasks on one machine share a copy).

| Plan | Network traffic | Memory per task | Skew on the join key |
|---|---|---|---|
| reduce-side | $|L| + |S|$ (both inputs shuffled) | one key's records at a time (with a secondary sort) | a hot key overloads one reducer |
| broadcast | $N \cdot |S|$ | all of $S$ in a hash table | harmless: no reducer, the hot key is spread over all map tasks |

The broadcast join wins when $N \cdot |S| \ll |L|$ and $S$ fits in a task's memory. A third plan, the
**sort-merge (bucketed) join**, avoids the shuffle when both inputs were *already* written partitioned and
sorted on the join key into the same number of buckets: map task $i$ simply merges bucket $i$ of each side.
Laying out data in advance so that later queries need no shuffle is a theme you will meet again in column
stores and lakehouses.

:::example Choosing a join plan
**Problem.** `clicks` is 10 TB; `users` is 2 GB. The cluster runs 500 machines. One bot account produced
30% of all clicks. Which join plan should you use, and why?

**Plan.** Compute the network traffic for each plan, then check memory and skew.

**Solution.**

1. Reduce-side join: shuffle $10\,\text{TB} + 2\,\text{GB} \approx 10\,\text{TB}$.
2. Broadcast join: send 2 GB to each of 500 machines: $500 \times 2\,\text{GB} = 1\,\text{TB}$, a tenth
   of the shuffle, and the large table never crosses the network.
3. Memory: a 2 GB table becomes perhaps 4 to 6 GB as an in-memory hash table (object and pointer
   overhead). That fits on a typical worker if the tasks on one machine share it.
4. Skew: in the reduce-side join, the bot's 3 TB of clicks all go to one reducer, which would run for
   hours while the others idle. In the broadcast join each map task handles its own slice of clicks, bot
   or not.

**Check.** Every criterion favours the broadcast join: ten times less traffic, no straggler. If `users`
grew to 200 GB, the broadcast would cost $500 \times 200\,\text{GB} = 100\,\text{TB}$ and would not fit in
memory, and you would switch to a reduce-side join with the bot's key salted (split its clicks over many
reducers and send a copy of the bot's single user row to each of them).
:::

## Pipelines and iteration: where MapReduce hurts

Real analyses are rarely one job. The distinct-visitors question from the opening needs two (first remove
duplicate `(country, page, user)` triples, then count per `(country, page)`), and a typical warehouse
query compiled by Hive or Pig became five to twenty chained jobs. Between jobs, MapReduce writes the full
intermediate result to the distributed file system, **replicated three times**, and the next job reads it
back. Each job also pays a start-up cost of seconds to tens of seconds for scheduling its tasks.

Iterative algorithms suffer most. PageRank on a graph needs 20 to 50 iterations; each is one MapReduce
job that reads the whole graph and the current ranks and writes the whole graph and the new ranks back.
The link structure never changes, yet it is written $3 \times$ per iteration. Here is PageRank expressed as
MapReduce rounds, counting what each round writes to the file system:

```python run
graph = {"a": ["b", "c"], "b": ["c"], "c": ["a"], "d": ["c"]}     # node -> out-links
N, d = len(graph), 0.85
ranks = {v: 1 / N for v in graph}
written = 0
for it in range(1, 31):
    # map: each node sends rank / outdegree to each neighbour, and re-emits its links
    shuffled = [(v, 0.0) for v in graph]                           # keep nodes with no in-links
    shuffled += [(dst, ranks[v] / len(out)) for v, out in graph.items() for dst in out]
    # reduce: new rank = (1 - d) / N + d * sum of contributions
    new = {v: (1 - d) / N for v in graph}
    for v, contrib in shuffled:
        new[v] += d * contrib
    ranks = new
    # the job writes ranks AND the unchanged link lists, three replicas each
    written += 3 * (len(graph) + sum(len(o) for o in graph.values()))
    if it in (1, 2, 5, 30):
        print(f"iteration {it:2}: " + "  ".join(f"{v}={r:.4f}" for v, r in sorted(ranks.items())))
print("records written to the file system over 30 rounds:", written)
print("of which the never-changing link structure:", 30 * 3 * sum(len(o) for o in graph.values()))
```

Scale this to a 1 TB web graph and 30 iterations: about 90 TB of replicated writes, almost all of them a
copy of data that did not change. Researchers measured iterative jobs on Hadoop spending most of their
time on this I/O and on job start-up, which is the gap the next generation of systems filled.

## The successors: dataflow graphs, vertex programs and fused stages

Three ideas replaced the chain of MapReduce jobs.

**1. A whole job as a dataflow graph.** Microsoft's **Dryad** (Isard and colleagues, EuroSys 2007)
let a job be any **directed acyclic graph (DAG)** of operators, with edges that may be files, TCP pipes or
shared memory. A ten-job Hive pipeline becomes one DAG, with intermediate data streamed or spilled to
local disk (not replicated) and one scheduling cost. Apache Tez brought DAGs to Hadoop, Apache Flink
(Carbone and colleagues, 2015) pipelines records between operators so that a batch job and a stream job
are the same program, and Spark (next lesson) adds in-memory caching across iterations.

**2. Deferred evaluation and fusion.** Google's **FlumeJava** (Chambers and colleagues, PLDI 2010) let
programmers write ordinary-looking code over parallel collections. Nothing runs until the result is
needed; the library then sees the whole plan and **fuses** consecutive operators that need no shuffle
into one task. An operator whose output partition depends on a single input partition (map, filter,
flat-map) is **narrow**; one that needs a shuffle (group by key, reduce by key, join) is **wide**. Each wide
operator ends a **stage**, and all the narrow operators in a stage run in one pass over the data, with no
intermediate result written anywhere.

```python run
class Dataset:
    """A lazy parallel collection: operations are recorded, not run."""
    def __init__(self, ops=()):
        self.ops = list(ops)
    def map(self, f):           return Dataset(self.ops + [("map", f)])
    def filter(self, p):        return Dataset(self.ops + [("filter", p)])
    def flat_map(self, f):      return Dataset(self.ops + [("flat_map", f)])
    def reduce_by_key(self, f): return Dataset(self.ops + [("reduce_by_key", f)])

    def stages(self):
        """Fuse narrow operators; each wide operator ends a stage."""
        stages, current = [], []
        for op in self.ops:
            current.append(op[0])
            if op[0] == "reduce_by_key":
                stages.append(current)
                current = []
        if current:
            stages.append(current)
        return stages

pipeline = (Dataset()
            .flat_map(str.split).map(str.lower).filter(lambda w: len(w) > 3)
            .map(lambda w: (w, 1)).reduce_by_key(lambda a, b: a + b)
            .filter(lambda kv: kv[1] >= 2).map(lambda kv: (kv[1], kv[0]))
            .reduce_by_key(lambda a, b: a + "," + b))
for i, s in enumerate(pipeline.stages()):
    print(f"stage {i}: {' -> '.join(s)}")
print("as chained MapReduce jobs: 2 jobs, with the result of the first written to the file system")
print("as a fused dataflow: 2 stages, each ending in a shuffle, nothing replicated in between")
```

You will write the executor for this plan in the exercises; Spark's scheduler is a grown-up version of it.

**3. Think like a vertex.** For graphs, Google's **Pregel** (Malewicz and colleagues, SIGMOD 2010) replaced
jobs with **supersteps** in the **bulk synchronous parallel (BSP)** model: in each superstep every active
vertex reads the messages sent to it in the previous superstep, updates its own state, and sends messages
along its edges; a global barrier separates supersteps. The graph stays in memory, partitioned across
workers, and only the messages move. PageRank becomes a five-line vertex program, and the link structure
is never rewritten. Fault tolerance comes from periodic checkpoints of vertex state rather than from
re-running whole jobs.

On top of all of these sit **declarative layers**: Hive (SQL), Pig Latin, and later Spark SQL, which compile
queries into plans for the engine underneath, applying the optimisations of data-360's lesson 5
(predicate pushdown, join ordering, choosing broadcast versus shuffle joins).

:::example Distinct visitors per page per country
**Problem.** From click records `(country, page, user)`, count the distinct users of each page in each
country. Design it as MapReduce jobs, and say why the obvious one-job plan is risky at scale.

**Plan.** The obvious plan shuffles on `(country, page)` and counts `len(set(users))` in the reducer.
The safer plan removes duplicates first.

**Solution.**

1. *One job:* map emits `((country, page), user)`; reduce builds a set of users. No combiner can shrink
   the shuffle much (a set of users is not much smaller than a list), and the reducer for the home page in
   the biggest country must hold millions of user ids in memory at once.
2. *Two jobs:* job 1 maps to key `(country, page, user)` with an empty value and reduces to one output
   per distinct triple; its combiner removes duplicates within each map task. Job 2 maps each triple to
   `((country, page), 1)` and sums, with a summing combiner.
3. In job 2 the combiner shrinks a hot page's millions of records to one per map task, so no reducer is
   overloaded. Job 1 spreads a hot page's users over many reducers, because the user is part of its key.

```python run
from collections import defaultdict
clicks = [("NO", "/home", "u1"), ("NO", "/home", "u1"), ("NO", "/home", "u2"),
          ("NO", "/cart", "u2"), ("SE", "/home", "u3"), ("SE", "/home", "u3")]
# job 1: distinct triples (the shuffle key is the whole triple)
triples = sorted(set(clicks))
# job 2: count per (country, page), with a summing combiner
counts = defaultdict(int)
for country, page, user in triples:
    counts[(country, page)] += 1
print(dict(counts))
# check against the one-job plan
one_job = defaultdict(set)
for country, page, user in clicks:
    one_job[(country, page)].add(user)
print({k: len(v) for k, v in one_job.items()})
```

**Check.** Both plans agree: `/home` in Norway has 2 distinct visitors. In a dataflow engine the two jobs
become one DAG with two shuffles and no replicated write in between. In lesson 4 you will meet
**HyperLogLog**, which estimates distinct counts in a few kilobytes per key and turns this into a single
pass with a mergeable combiner.
:::

:::warning Common mistakes
- **A combiner that is not a valid partial reduce.** Averaging, taking a median, or anything whose output
  type differs from its input type gives silently wrong answers, because the framework may apply it any
  number of times. Combine to a *summary* (sum and count, a sketch) and finish in the reducer.
- **Using Python's `hash()` (or any per-process randomised hash) to partition.** Two map tasks would
  send the same key to different reducers. Use a deterministic hash such as CRC32 or MurmurHash.
- **Expecting more reducers to cure skew.** More reducers split the *keys* more finely, but one hot key
  still lands on one reducer. Salt the key or use a broadcast join.
- **Equal-width range partitions.** Real data is lopsided; use sampled quantiles for split points.
- **Ignoring the $M \times R$ segment count.** Going from 200 to 20,000 reduce tasks multiplies the
  number of shuffle fetches by 100, each fetch smaller; past a point the job gets slower.
- **Broadcasting a table that is only small today.** Broadcast-join plans fail with out-of-memory errors
  when the "small" side grows. Engines guard this with a size threshold checked at run time.
:::

:::quiz Quick check
- q: "Which of these can safely be used as a combiner for the reduce function shown? Select all that apply."
  type: multi
  options: ["Reduce = max of values; combiner = max", "Reduce = sum of values; combiner = sum", "Reduce = mean of values; combiner = mean", "Reduce = number of distinct values; combiner = number of distinct values"]
  answer: [A, B]
  solution: |
    1. A combiner must be applicable any number of times to any subset of a key's values without changing the final answer, and must output values of the same kind as its input.
    2. A: the max of partial maxes is the max. Safe.
    3. B: the sum of partial sums is the sum. Safe.
    4. C: the mean of partial means is wrong when parts differ in size (2 and 4 averaged with 9 gives 6.0, not 5.0).
    5. D: a count is not a set: adding the distinct counts of two parts double-counts values that appear in both, and the reducer then receives numbers instead of values. Combine to the *set* (or a sketch) instead.
- q: "A job has 2,000 map tasks and 500 reduce tasks. How many map-output segments does the shuffle fetch?"
  options: ["2,500", "500", "1,000,000", "4,000,000"]
  answer: C
  solution: |
    1. Each reduce task fetches its partition from every map task.
    2. That is 2,000 segments per reduce task, times 500 reduce tasks.
    3. 2,000 × 500 = **1,000,000**. 2,500 adds instead of multiplying; 500 counts reduce tasks only.
- q: "Which conditions favour a broadcast join over a reduce-side join? Select all that apply."
  type: multi
  options: ["The smaller input fits comfortably in each task's memory", "Number of machines times the small input's size is far below the large input's size", "Both inputs are of similar, very large size", "The large input is badly skewed on the join key"]
  answer: [A, B, D]
  solution: |
    1. A: the broadcast side is loaded into a hash table in every task, so it must fit.
    2. B: broadcast traffic is N·|S|, reduce-side traffic is |L| + |S|; the broadcast wins when N·|S| is much smaller.
    3. C is the opposite situation: broadcasting a huge input to every machine costs far more than shuffling both once.
    4. D: a broadcast join has no reducers, so a hot key in the large input is spread across map tasks like any other key.
- q: "Why is iterative PageRank slow when written as a chain of MapReduce jobs?"
  options: ["The reduce function is not associative", "Every iteration writes the unchanged graph and the ranks to the replicated file system and pays job start-up", "MapReduce cannot handle graphs with cycles", "PageRank needs a global sort in each iteration"]
  answer: B
  solution: |
    1. Each iteration is a separate job whose output is materialised, three times replicated, before the next job can read it.
    2. The link structure does not change, yet it is written and re-read every iteration, and each job pays seconds of scheduling.
    3. A is false (summing contributions is associative). C is false (cycles are just data). D is false (only a group-by is needed). So **B**.
:::

## Exercises

:::exercise [easy] Average temperature with a combiner
Records are `(city, temperature)` pairs. Write `mapper(record)`, which yields `(city, (temp, 1))`;
`combiner(key, values)`, which receives a list of `(sum, count)` pairs and yields **one** `(sum, count)`
pair; and `reducer(key, values)`, which receives a list of `(sum, count)` pairs and yields the mean. The
result must be the same whether the framework runs the combiner zero, one or several times.

```python starter
def mapper(record):
    pass

def combiner(key, values):
    pass

def reducer(key, values):
    pass
```

```python tests
assert list(mapper(("Oslo", -3.5))) == [("Oslo", (-3.5, 1))]
assert list(combiner("Riyadh", [(20.0, 1), (22.0, 1), (30.0, 1)])) == [(72.0, 3)]
a = list(combiner("x", [(1.0, 1), (2.0, 1)]))
b = list(combiner("x", [(9.0, 1)]))
assert list(reducer("x", a + b)) == [4.0], "combined once per split"
assert list(reducer("x", list(combiner("x", a + b)))) == [4.0], "combined twice"
assert list(reducer("x", [(1.0, 1), (2.0, 1), (9.0, 1)])) == [4.0], "never combined"
```

:::solution
```python
def mapper(record):
    city, temp = record
    yield city, (temp, 1)

def combiner(key, values):
    yield (sum(s for s, n in values), sum(n for s, n in values))

def reducer(key, values):
    total = sum(s for s, n in values)
    count = sum(n for s, n in values)
    yield total / count
```
The value travelling through the shuffle is a *summary* `(sum, count)`, not a mean. Adding sums and
counts is associative and commutative, so it does not matter how the framework groups the values or how
often it combines them; the division happens exactly once, in the reducer.
:::
:::

:::exercise [easy] The reduce side of a repartition join
In a reduce-side join, each reducer receives a key and a list of tagged rows: `("L", row)` from the left
input and `("R", row)` from the right, in any order. Write `join_reduce(key, tagged)` that returns a list
of `(left_row, right_row)` pairs for an inner join, with left rows in their arrival order in the outer
loop and right rows in their arrival order in the inner loop.

```python starter
def join_reduce(key, tagged):
    pass
```

```python tests
t = [("R", "c1"), ("L", "u1"), ("R", "c2"), ("L", "u1b")]
assert join_reduce(7, t) == [("u1", "c1"), ("u1", "c2"), ("u1b", "c1"), ("u1b", "c2")]
assert join_reduce(8, [("L", "only-left")]) == [], "inner join: no partner, no output"
assert join_reduce(9, [("R", "x"), ("R", "y")]) == []
assert join_reduce(1, [("L", "a"), ("R", "b")]) == [("a", "b")]
```

:::solution
```python
def join_reduce(key, tagged):
    lefts = [row for tag, row in tagged if tag == "L"]
    rights = [row for tag, row in tagged if tag == "R"]
    return [(l, r) for l in lefts for r in rights]
```
The shuffle guarantees that every row with this key, from both inputs, is in `tagged`, so the reducer
only has to separate the two sides and form their cross product. Real implementations avoid holding both
lists in memory with a **secondary sort**: the framework sorts each key's values so that all `L` rows
arrive first; the reducer buffers only those and streams the `R` rows past them.
:::
:::

:::exercise [medium] Range partitioning from a sample
Write `choose_splits(sample, R)` that sorts the sample and returns the `R - 1` split points
`s[i * len(s) // R]` for `i = 1 .. R-1`, and `range_partition(key, splits)` that returns the reduce task
for `key`: the number of split points that are `<= key`. Keys in partition `i` must all be smaller than
keys in partition `i + 1`, so concatenating the partitions in order gives a sorted whole.

```python starter
import bisect

def choose_splits(sample, R):
    pass

def range_partition(key, splits):
    pass
```

```python tests
import random
assert choose_splits([5, 1, 4, 2, 3, 6, 8, 7], 4) == [3, 5, 7]
sp = [3, 5, 7]
assert [range_partition(k, sp) for k in [0, 3, 4, 5, 6, 7, 100]] == [0, 1, 1, 2, 2, 3, 3]
rng = random.Random(3)
data = [rng.expovariate(1.0) ** 3 for _ in range(50_000)]
sp = choose_splits(rng.sample(data, 1000), 10)
assert len(sp) == 9 and sp == sorted(sp)
parts = [[] for _ in range(10)]
for x in data:
    parts[range_partition(x, sp)].append(x)
for i in range(9):
    if parts[i] and parts[i + 1]:
        assert max(parts[i]) < min(parts[i + 1]) or max(parts[i]) == min(parts[i + 1]) == sp[i], "partitions must be ordered"
loads = [len(p) for p in parts]
assert max(loads) < 1.35 * len(data) / 10, f"badly balanced: {loads}"
```

:::hint
`bisect.bisect_right(splits, key)` counts the split points that are less than or equal to `key`.
:::

:::solution
```python
import bisect

def choose_splits(sample, R):
    s = sorted(sample)
    return [s[i * len(s) // R] for i in range(1, R)]

def range_partition(key, splits):
    return bisect.bisect_right(splits, key)
```
Sorting the sample and taking its quantiles estimates the quantiles of the whole input, so each range
receives about a fraction $1/R$ of the data however lopsided the distribution (here a cubed exponential,
where equal-width ranges would put almost everything in the first). `bisect_right` gives a key equal to a
split point the higher partition, so partition `i` holds keys in $[s_{i-1}, s_i)$ and the ranges never
overlap. With a 1,000-record sample the quantile estimates are accurate to a few per cent, which is why
the test tolerates up to 35% imbalance.
:::
:::

:::exercise [medium] Salting a hot key
Write `salted_counts(keys, hot, S, R)` that counts occurrences of each key in two rounds and reports the
heaviest reducer load in round 1. In round 1, the record at position `i` with key `k` gets the shuffle key
`(k, i % S)` if `k` is in the set `hot`, and `(k, 0)` otherwise; it goes to reducer `part(shuffle_key, R)`
using the given `part`, and each reducer counts its shuffle keys. In round 2, the partial counts are summed
per original key. Return `(counts, max_load)`, where `counts` is a dict and `max_load` is the largest
number of records any round-1 reducer received.

```python starter
import zlib

def part(key, R):
    return zlib.crc32(repr(key).encode()) % R

def salted_counts(keys, hot, S, R):
    pass
```

```python tests
from collections import Counter
keys = ["a"] * 6000 + [f"k{i % 300}" for i in range(6000)]
c1, load1 = salted_counts(keys, {"a"}, 1, 8)
c8, load8 = salted_counts(keys, {"a"}, 8, 8)
assert c1 == dict(Counter(keys)) and c8 == dict(Counter(keys)), "salting must not change the answer"
assert load1 >= 6000, "unsalted, the hot key's reducer gets all 6000 of its records"
assert load8 < 0.6 * load1, f"salting should spread the hot key: {load8} vs {load1}"
assert salted_counts([], {"a"}, 4, 4) == ({}, 0)
```

:::hint
Keep two dictionaries: one for round-1 partial counts keyed by shuffle key, and a list of `R` load
counters. Round 2 is a loop over the partial counts that adds `count` to `counts[shuffle_key[0]]`.
:::

:::solution
```python
import zlib
from collections import defaultdict

def part(key, R):
    return zlib.crc32(repr(key).encode()) % R

def salted_counts(keys, hot, S, R):
    load = [0] * R
    partial = defaultdict(int)                       # round 1, keyed by (key, salt)
    for i, k in enumerate(keys):
        sk = (k, i % S) if k in hot else (k, 0)
        load[part(sk, R)] += 1
        partial[sk] += 1
    counts = defaultdict(int)                        # round 2: sum the S partial counts
    for (k, salt), c in partial.items():
        counts[k] += c
    return dict(counts), max(load, default=0)
```
Without salting, all 6,000 records of `"a"` meet at one reducer, which therefore does at least half of
the whole job's work. With `S = 8` they are spread over up to eight shuffle keys, and the hash sends those
to several different reducers. Round 2 handles only one record per (key, salt) pair, a tiny job. Salting
with the position `i % S` is deterministic, so a re-executed map task produces exactly the same output,
which MapReduce's fault tolerance requires; a random salt would break that.
:::
:::

:::exercise [hard] PageRank as MapReduce rounds
Write `pr_map(node, rank, outlinks)`, which yields `(node, 0.0)` (so that every node appears in the
reduce, even with no in-links) followed by `(dst, rank / len(outlinks))` for each `dst` in `outlinks`;
`pr_reduce(node, contribs, N, d)`, which returns $(1-d)/N + d \sum \text{contribs}$; and
`pagerank(graph, d=0.85, iters=50)`, which starts every rank at $1/N$ and runs `iters` rounds of map,
shuffle (group by key) and reduce. Every node in `graph` has at least one out-link.

```python starter
from collections import defaultdict

def pr_map(node, rank, outlinks):
    pass

def pr_reduce(node, contribs, N, d):
    pass

def pagerank(graph, d=0.85, iters=50):
    pass
```

```python tests
import numpy as np
assert list(pr_map("a", 0.5, ["b", "c"])) == [("a", 0.0), ("b", 0.25), ("c", 0.25)]
assert abs(pr_reduce("x", [0.1, 0.2], 4, 0.85) - (0.15 / 4 + 0.85 * 0.3)) < 1e-12
g = {"a": ["b", "c"], "b": ["c"], "c": ["a"], "d": ["c", "a", "b"]}
r = pagerank(g, 0.85, 100)
nodes = sorted(g)
idx = {v: i for i, v in enumerate(nodes)}
M = np.zeros((4, 4))
for v, out in g.items():
    for w in out:
        M[idx[w], idx[v]] += 1 / len(out)
x = np.full(4, 0.25)
for _ in range(100):
    x = 0.15 / 4 + 0.85 * M @ x
for v in nodes:
    assert abs(r[v] - x[idx[v]]) < 1e-9, (v, r[v], x[idx[v]])
assert abs(sum(r.values()) - 1) < 1e-9
assert abs(r["d"] - (1 - 0.85) / 4) < 1e-12, "a node with no in-links keeps only the teleport share"
```

:::hint
One round: collect every pair from `pr_map` over all nodes into a `defaultdict(list)` (that is the
shuffle), then build the new rank dictionary with `pr_reduce` for each key. Emitting `(node, 0.0)` is what
keeps node `d`, which nobody links to, in the output.
:::

:::solution
```python
from collections import defaultdict

def pr_map(node, rank, outlinks):
    yield node, 0.0
    share = rank / len(outlinks)
    for dst in outlinks:
        yield dst, share

def pr_reduce(node, contribs, N, d):
    return (1 - d) / N + d * sum(contribs)

def pagerank(graph, d=0.85, iters=50):
    N = len(graph)
    ranks = {v: 1 / N for v in graph}
    for _ in range(iters):
        groups = defaultdict(list)                       # the shuffle
        for v, out in graph.items():
            for k, c in pr_map(v, ranks[v], out):
                groups[k].append(c)
        ranks = {v: pr_reduce(v, cs, N, d) for v, cs in groups.items()}
    return ranks
```
The map distributes each node's rank equally along its out-links; the shuffle collects, per node, the
contributions of its in-neighbours; the reduce applies the damping formula. This is one step of the power
iteration $x \leftarrow (1-d)/N + d M x$, which the test computes directly with NumPy. In a real
MapReduce job the map would also re-emit the node's link list, so that the next job could read it, which
is exactly the repeated rewriting that Pregel and Spark's caching avoid. (With nodes that have no
out-links you would also have to redistribute their rank, or it leaks out of the system.)
:::
:::

:::exercise [hard] An executor for fused stages
Using the plan format of the `Dataset` example, operations are tuples `("map", f)`, `("filter", p)`,
`("flat_map", f)` and `("reduce_by_key", f)`, where `f` in `reduce_by_key` combines two values. The given
`plan_stages(ops)` splits the operations into stages, each ending at a `reduce_by_key` (the last stage
may have none). Write `execute(ops, partitions, R)`: for each stage, run its narrow operations on each
partition **in a single pass** (process one record through the whole chain before the next), then, if the
stage ends with `reduce_by_key`, hash-partition the `(key, value)` pairs into `R` partitions with
`part(key, R)` and reduce each key's values with `f`. Return the final list of partitions (a list of
lists), and the number of shuffles performed.

```python starter
import zlib
from functools import reduce

def part(key, R):
    return zlib.crc32(repr(key).encode()) % R

def plan_stages(ops):
    stages, current = [], []
    for op in ops:
        current.append(op)
        if op[0] == "reduce_by_key":
            stages.append(current)
            current = []
    if current:
        stages.append(current)
    return stages

def execute(ops, partitions, R):
    pass
```

```python tests
from collections import Counter
text = [["the cat sat", "on the mat"], ["The Dog sat", "the end"], ["a cat and a dog"]]
ops = [("flat_map", str.split), ("map", str.lower), ("map", lambda w: (w, 1)),
       ("reduce_by_key", lambda a, b: a + b),
       ("filter", lambda kv: kv[1] >= 2), ("map", lambda kv: (kv[1], kv[0])),
       ("reduce_by_key", lambda a, b: min(a, b))]
parts, shuffles = execute(ops, text, 3)
assert shuffles == 2
assert len(parts) == 3
assert sorted(x for p in parts for x in p) == [(2, "a"), (4, "the")], "count -> alphabetically first word with that count"
for i, p in enumerate(parts):
    for k, v in p:
        assert part(k, 3) == i, "records must sit in the partition their key hashes to"
p2, s2 = execute([("map", lambda x: x * 2), ("filter", lambda x: x > 4)], [[1, 2, 3], [4]], 2)
assert s2 == 0 and p2 == [[6], [8]], "no shuffle: partitions keep their place"
words = [w.lower() for part_ in text for line in part_ for w in line.split()]
p3, _ = execute(ops[:4], text, 4)
assert dict(x for p in p3 for x in p) == dict(Counter(words))
```

:::hint
Write a helper `run_narrow(ops, records)` as a generator: for `map` apply the function, for `filter`
keep or drop, for `flat_map` loop over the results. Chain the generators (`stream = gen(op, stream)`) so
that each record flows through all operators before the next is read. For the shuffle, build `R`
dictionaries from key to list of values, then `functools.reduce(f, values)`.
:::

:::solution
```python
import zlib
from functools import reduce

def part(key, R):
    return zlib.crc32(repr(key).encode()) % R

def plan_stages(ops):
    stages, current = [], []
    for op in ops:
        current.append(op)
        if op[0] == "reduce_by_key":
            stages.append(current)
            current = []
    if current:
        stages.append(current)
    return stages

def apply_op(op, stream):
    kind, f = op
    if kind == "map":
        return (f(x) for x in stream)
    if kind == "filter":
        return (x for x in stream if f(x))
    if kind == "flat_map":
        return (y for x in stream for y in f(x))
    raise ValueError(kind)

def execute(ops, partitions, R):
    shuffles = 0
    for stage in plan_stages(ops):
        narrow = [op for op in stage if op[0] != "reduce_by_key"]
        wide = stage[-1] if stage[-1][0] == "reduce_by_key" else None
        out = []
        for p in partitions:                      # one task per partition
            stream = iter(p)
            for op in narrow:                     # fuse: a chain of lazy generators
                stream = apply_op(op, stream)
            out.append(list(stream))
        if wide is None:
            partitions = out
            continue
        shuffles += 1
        buckets = [{} for _ in range(R)]
        for p in out:
            for k, v in p:
                buckets[part(k, R)].setdefault(k, []).append(v)
        partitions = [[(k, reduce(wide[1], vs)) for k, vs in b.items()] for b in buckets]
    return partitions, shuffles
```
Chaining generators is operator fusion in miniature: each record is pulled through `flat_map`, `map` and
`map` before the next is read, so no intermediate list exists inside a stage. Only the stage boundary,
where the shuffle needs every record of a key, materialises data, and only into memory, not into a
replicated file. Spark's code generation (next lesson) takes the same idea further by compiling a stage's
fused operators into one tight loop.
:::
:::

:::summary
- A MapReduce job is map, optional **combine**, **partition**, **shuffle and sort**, and reduce; its cost
  is dominated by the bytes shuffled and the $M \times R$ shuffle segments.
- A combiner must be a valid partial reduce (associative, commutative, same type in and out); carry
  summaries such as `(sum, count)` rather than finished answers like means.
- **Skew** makes one reducer a straggler; **sampled range partitioning** balances ranges and gives a
  global sort, and **salting** splits a hot key over many reducers at the cost of an extra round.
- **Reduce-side joins** shuffle both inputs; **broadcast joins** copy the small input to every task, avoid
  the shuffle and are immune to skew in the large input, but need the small side to fit in memory.
- Chains of jobs materialise every intermediate result to replicated storage, which makes pipelines and
  iterative algorithms slow.
- The successors run a whole job as a **DAG** (Dryad, Tez, Flink), **fuse** narrow operators into stages
  separated by shuffles (FlumeJava, Spark), or keep a graph in memory and exchange messages in
  **supersteps** (Pregel).
:::
