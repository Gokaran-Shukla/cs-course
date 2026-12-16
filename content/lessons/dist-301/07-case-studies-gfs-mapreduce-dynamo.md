---
title: "Case studies: GFS, MapReduce, Dynamo"
minutes: 100
objectives:
  - "Describe the architecture of the Google File System and explain its leases, record append and relaxed consistency"
  - "Write MapReduce programs and explain how the framework partitions work and recovers from worker failures"
  - "Implement consistent hashing with virtual nodes and explain why it beats hashing modulo N"
  - "Explain how Dynamo combines preference lists, sloppy quorums, hinted handoff, vector clocks and Merkle-tree anti-entropy"
  - "Analyse each system's design choices in terms of the ideas from this module and the systems they inspired"
---

In the early 2000s Google had a problem no product could solve: store and process a copy of the whole
web, many terabytes and growing fast, on thousands of cheap PCs, several of which failed every day.
Amazon had a different one: on the busiest shopping day of the year, a customer must *always* be able
to add an item to their cart, even while servers, disks and network links fail. Their answers, three
papers published between 2003 and 2007, shaped the next twenty years of systems: the **Google File
System**, **MapReduce** and **Dynamo**. Each one is a set of deliberate trade-offs among the ideas in
this module: replication, failure detection, quorums, consistency models, clocks and retries. Reading
them is the best way to see those ideas working together at scale, and to learn to read a systems
design critically.

## The Google File System (2003)

Sanjay Ghemawat, Howard Gobioff and Shun-Tak Leung's *The Google File System* (SOSP 2003) starts from
observations about Google's workload rather than from POSIX:

* component failures are the norm, not the exception;
* files are huge (multi-gigabyte) and few, not many small ones;
* most writes **append** to the end of a file; random overwrites are rare;
* reads are mostly large and sequential; high sustained bandwidth matters more than low latency;
* many clients append to the same file concurrently (for example, as a producer-consumer queue).

**Architecture.** A GFS cluster has one **master** and many **chunkservers**. Files are split into
fixed-size **chunks** of **64 MB**, each identified by a 64-bit **chunk handle** and stored as an
ordinary Linux file on chunkservers, **replicated on three** chunkservers by default.

```text
                 (1) file name, chunk index
   client  ------------------------------------>  master
           <------------------------------------  (metadata in memory,
                 (2) chunk handle, replica         operation log on disk,
                     locations                     replicated)
      |
      | (3) read/write data directly
      v
  chunkserver   chunkserver   chunkserver   ...   (chunks as Linux files)
```

The master holds all **metadata** in memory: the namespace, the file-to-chunk mapping, and chunk
locations. It does **not** sit on the data path: clients ask it where a chunk lives, cache the answer,
and then talk to chunkservers directly. A single master keeps the design simple (it can make global
placement decisions with full knowledge) and the paper reports under 64 bytes of metadata per 64 MB
chunk, so memory is not the limit it might seem. Metadata changes go to an **operation log** that is
replicated on remote machines before the master replies, with periodic checkpoints for fast recovery
(the same write-ahead logging as sys-241's journal). Chunk *locations* are not persisted: the master
asks chunkservers what they hold at startup and through regular **heartbeats**, which also serve as
its failure detector.

**Mutations, leases and ordering.** To keep three replicas of a chunk identical, GFS uses a
single-leader scheme per chunk. The master grants one replica a **lease** (initially 60 seconds,
renewable) that makes it the **primary**. A write proceeds as follows:

1. The client pushes the data to all replicas, along a chain from nearest to farthest, so each machine's
   outgoing bandwidth is used once (pipelining, as in chain replication).
2. The client asks the primary to apply the write. The primary assigns it a **serial number** and
   applies it; all mutations to the chunk are ordered by the primary's serial numbers.
3. The primary forwards the write request to the secondaries, which apply mutations in serial-number
   order and reply.
4. If any replica fails, the client is told of an error and retries.

The lease prevents two primaries at once: the master will not grant a new lease until the old one has
expired, which relies on bounded clock drift between machines, a timing assumption to note (lesson 1).

**Record append and relaxed consistency.** GFS's signature operation is **record append**: the client
supplies only the data, and GFS appends it *atomically at least once* at an offset of GFS's choosing,
returning that offset. If an append fails on some replica, the client retries, so the record may
appear **twice** in some replicas, and a failed attempt may leave padding or garbage. GFS defines a
region as **consistent** if all clients see the same data whatever replica they read, and **defined**
if it is consistent and reflects one mutation entirely. Successful record appends leave defined
regions interspersed with inconsistent ones. Applications cope with that themselves: records carry
checksums to skip garbage and unique ids to drop duplicates. This is lesson 3's at-least-once delivery
plus application-level deduplication, pushed to the storage layer.

:::example Finding a byte and sizing the master
**Problem.** A client wants to read 1 MB starting at byte offset 200,000,000 of a file. Which chunk
indices does it ask the master about? A cluster stores 3 PB of data (before replication) in 64 MB
chunks; roughly how much master memory does chunk metadata need at 64 bytes per chunk?

**Plan.** Chunk index = offset // chunk size. The read may cross a chunk boundary, so compute the index
of the last byte too. For memory, count chunks and multiply.

**Solution.**

1. Chunk size $= 64 \times 2^{20} = 67{,}108{,}864$ bytes.
2. First byte: $200{,}000{,}000 // 67{,}108{,}864 = 2$ (offset 65,782,272 within chunk 2).
3. Last byte: $200{,}000{,}000 + 2^{20} - 1 = 201{,}048{,}575$, index $2$. One chunk suffices.
4. Chunks for 3 PB: $3 \times 2^{50} / 2^{26} = 3 \times 2^{24} \approx 50.3$ million.
5. Memory: $50.3\text{M} \times 64 \text{ B} \approx 3.2$ GB.

```python run
CHUNK = 64 * 2 ** 20
offset, length = 200_000_000, 2 ** 20
first, last = offset // CHUNK, (offset + length - 1) // CHUNK
print(f"chunks {first}..{last}, starting {offset % CHUNK:,} bytes into chunk {first}")
chunks = 3 * 2 ** 50 // CHUNK
print(f"{chunks:,} chunks -> about {chunks * 64 / 2 ** 30:.1f} GiB of metadata")
```

**Check.** Chunk 2 covers bytes 134,217,728 to 201,326,591, and our range 200,000,000 to 201,048,575
lies inside it. About 3 GB of RAM for three petabytes shows why a single in-memory master was
workable in 2003, and also why it eventually was not: GFS's successor, Colossus, distributes the
metadata, because the number of *files* (each with its own metadata), not just bytes, kept growing.
:::

## MapReduce (2004)

Jeffrey Dean and Sanjay Ghemawat's *MapReduce: Simplified Data Processing on Large Clusters* (OSDI
2004) let ordinary programmers run computations over terabytes on thousands of machines without
writing any distributed-systems code. The programmer writes two pure functions:

$$\text{map}(k_1, v_1) \to \text{list}(k_2, v_2), \qquad \text{reduce}(k_2, \text{list}(v_2)) \to \text{list}(v_2).$$

The framework does everything else: splits the input into $M$ pieces, runs map tasks on them, groups
all intermediate values by key (the **shuffle**), and runs $R$ reduce tasks. Intermediate key $k$ goes
to reduce partition $\text{hash}(k) \bmod R$, so every value for a key meets at one reducer.

```text
 input splits      map tasks            shuffle (by hash(key) mod R)       reduce tasks     output
 split 0  ----->  map ---> (k,v)... --+--> partition 0 ---> reduce 0 --->  out-0 (in GFS)
 split 1  ----->  map ---> (k,v)... --+--> partition 1 ---> reduce 1 --->  out-1 (in GFS)
 ...                                  ...
```

**Execution.** A **master** assigns tasks to idle **workers**. Map workers read their split (scheduled,
if possible, on a machine that holds a replica of it in GFS: **locality** saves network bandwidth),
write their output to $R$ files on **local disk**, and report the file locations to the master.
Reduce workers fetch their partition from every map worker, sort by key, and write final output to GFS.

**Fault tolerance by re-execution.** The master pings workers. If a worker fails:

* its in-progress tasks are reset to idle and rescheduled elsewhere;
* its **completed map** tasks are also re-executed, because their output was on the failed machine's
  local disk;
* its completed reduce tasks need no work, because their output is safely in GFS.

This works because map and reduce are **deterministic** functions of their input: running a task twice
gives the same output, so re-execution is safe (lesson 3's idempotency again). Output files are
written under temporary names and atomically renamed on completion, so a duplicate execution of a
reduce task cannot produce a duplicate result. Near the end of a job, the master launches **backup
tasks** for the remaining in-progress tasks and takes whichever copy finishes first; the paper reports
that a large sort took 44% longer with backup tasks disabled: **stragglers** (a machine with a bad disk, say) otherwise
dominate the finishing time.

Here is a miniature MapReduce, with one worker crashing after it finished a map task:

```python run
import hashlib
from collections import defaultdict

def part(key, R):                       # a stable hash (Python's hash() of str varies per run)
    return int(hashlib.md5(key.encode()).hexdigest(), 16) % R

def map_fn(doc_id, text):
    for word in text.lower().split():
        yield word.strip(".,!?"), 1

def reduce_fn(word, counts):
    return sum(counts)

splits = ["the cat sat on the mat", "the dog sat", "a cat and a dog", "the end"]
M, R = len(splits), 2
workers = ["W1", "W2", "W3"]
local_disk = {w: {} for w in workers}            # worker -> {map task: R partitions}
done_by = {}                                     # map task -> worker that holds its output
runs = defaultdict(int)

def run_map(task, worker):
    runs[task] += 1
    parts = [defaultdict(list) for _ in range(R)]
    for k, v in map_fn(task, splits[task]):
        parts[part(k, R)][k].append(v)
    local_disk[worker][task] = parts
    done_by[task] = worker

for task in range(M):                            # round-robin scheduling
    run_map(task, workers[task % len(workers)])
print("map outputs held by:", done_by)

print("W2 crashes; its local disk is gone")
workers.remove("W2"); del local_disk["W2"]
for task, w in list(done_by.items()):
    if w == "W2":
        print(f"  re-executing completed map task {task} on {workers[0]}")
        run_map(task, workers[0])

result = {}
for r in range(R):                               # reduce: fetch partition r from every map output
    grouped = defaultdict(list)
    for task, w in done_by.items():
        for k, vs in local_disk[w][task][r].items():
            grouped[k].extend(vs)
    for k in sorted(grouped):
        result[k] = reduce_fn(k, grouped[k])
print("word counts:", result)
print("map task executions:", dict(runs))
```

The crash cost one re-executed map task and changed nothing in the answer. Notice what the design
avoided: no consensus, no replication of intermediate data, no distributed transactions. Pure functions
plus a master that tracks task state make failure handling almost trivial. The master itself was a
single point of failure; the paper simply restarts the job if it dies, a cheap choice when masters
rarely fail.

:::example Planning a MapReduce job
**Problem.** You want, for every word, the list of documents containing it (an **inverted index**),
from 10,000 documents. Define map and reduce, say what is shuffled, and say what happens if a reduce
worker crashes halfway.

**Plan.** The reduce key must be what we group by (the word); the value must carry what we collect
(the document id).

**Solution.**

1. `map(doc_id, text)` emits `(word, doc_id)` once for each *distinct* word in the document.
2. The shuffle groups by word: each reducer receives `(word, [doc_id, ...])` for its partition.
3. `reduce(word, doc_ids)` returns the sorted, deduplicated list.
4. A crashed reduce task is rescheduled on another worker, which fetches the same map outputs again
   and writes to a temporary file, renamed atomically when done. The half-written output of the
   crashed attempt is never renamed, so it never appears.

```python run
from collections import defaultdict

docs = {"d1": "red fish blue fish", "d2": "one fish two fish", "d3": "red sun"}

def map_fn(doc_id, text):
    for word in set(text.split()):            # each distinct word once per document
        yield word, doc_id

def reduce_fn(word, doc_ids):
    return sorted(set(doc_ids))

grouped = defaultdict(list)
for d, t in docs.items():
    for k, v in map_fn(d, t):
        grouped[k].append(v)
index = {w: reduce_fn(w, ids) for w, ids in sorted(grouped.items())}
for w, ids in index.items():
    print(f"{w:5} -> {ids}")
```

**Check.** `fish` appears in d1 and d2, `red` in d1 and d3: correct. Emitting each word once per
document (`set`) cuts the shuffle volume; a **combiner** (a local reduce run on each map worker before
the shuffle) achieves the same in general, and was a key optimisation in the paper for word counting.
:::

## Dynamo (2007)

Giuseppe DeCandia and colleagues' *Dynamo: Amazon's Highly Available Key-value Store* (SOSP 2007)
describes a store built for one overriding requirement: writes must succeed even during failures,
because a customer's "add to cart" must never be rejected. In CAP terms Dynamo chooses availability,
and accepts that replicas may diverge and that the application may have to merge versions. Its
techniques, nearly all of which you have met, are combined like this:

| Problem | Technique | Lesson |
|---|---|---|
| partitioning data across nodes | consistent hashing with virtual nodes | this one |
| high availability for writes | sloppy quorum and hinted handoff | 4 |
| versioning and conflicts | vector clocks, reconciliation on read | 2, 4 |
| recovering from permanent failures | anti-entropy with Merkle trees | 4 |
| membership and failure detection | gossip protocol | 1 |

**Consistent hashing.** How do you decide which node stores key $k$? The obvious
$\text{hash}(k) \bmod N$ is a disaster when $N$ changes: almost every key moves. **Consistent hashing**
(David Karger and colleagues, 1997) places nodes and keys on the same circle of hash values; each key
belongs to the first node clockwise from it. Adding a node takes over only the keys between it and its
predecessor, about $1/N$ of them. With one position per node, though, the arcs are very uneven, so each
physical node is given many positions, **virtual nodes** (tokens), which evens out the load and lets a
bigger machine take more tokens.

```python run
import hashlib, bisect
from collections import Counter

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

class Ring:
    def __init__(self, nodes, vnodes=1):
        self.vnodes, self.points = vnodes, []          # sorted list of (position, node)
        for n in nodes:
            self.add(n)
    def add(self, node):
        for v in range(self.vnodes):
            bisect.insort(self.points, (h(f"{node}#{v}"), node))
    def lookup(self, key):
        i = bisect.bisect(self.points, (h(key),))       # first point clockwise from the key
        return self.points[i % len(self.points)][1]

keys = [f"user:{i}" for i in range(20000)]
nodes = ["A", "B", "C", "D"]

before = {k: nodes[h(k) % 4] for k in keys}
after = {k: (nodes + ["E"])[h(k) % 5] for k in keys}
moved = sum(before[k] != after[k] for k in keys) / len(keys)
print(f"mod-N hashing, 4 -> 5 nodes : {moved:.1%} of keys move")

for vn in (1, 100):
    r = Ring(nodes, vn)
    b = {k: r.lookup(k) for k in keys}
    r.add("E")
    a = {k: r.lookup(k) for k in keys}
    moved = sum(b[k] != a[k] for k in keys) / len(keys)
    load = Counter(a.values())
    print(f"consistent hashing, {vn:3} vnodes: {moved:.1%} move; load after = "
          + ", ".join(f"{n}:{load[n] / len(keys):.0%}" for n in sorted(load)))
```

Modulo hashing moved about 80% of the keys (only keys with $\text{hash} \bmod 4 = \text{hash} \bmod 5$
stay put). Consistent hashing moved about 20%, the minimum possible for a fair share of five nodes. With
one token per node the load was wildly uneven (one node held 40% of the keys, another 1%); with 100
tokens each, every node holds close to its fair 20%.

**Replication and the preference list.** Each key is stored on the first $N$ **distinct physical**
nodes clockwise from it, its **preference list** (virtual nodes of the same machine are skipped). The
first is the key's **coordinator**. Reads and writes use quorums with configurable $N$, $R$ and $W$;
the paper's common setting is $(N, R, W) = (3, 2, 2)$.

**Sloppy quorums and hinted handoff.** A strict quorum would refuse writes when too many of the
preference list's nodes are unreachable. Dynamo instead uses the first $N$ *healthy* nodes on the
ring: if node B is down, the write that should have gone to B goes to the next node, say E, with a
**hint** saying "this belongs to B". When B recovers, E hands the data back (**hinted handoff**).
Writes almost never fail, but a read quorum may no longer overlap the write quorum (it may consult
B, which missed the write), so sloppy quorums give up even the overlap guarantee of lesson 4.

**Versions and reconciliation.** Every value carries a **vector clock** (lesson 2) of
(node, counter) pairs. A `get` returns all causally concurrent versions (**siblings**) together with a
**context**; the next `put` passes the context back, superseding what the client saw. This is exactly
the sibling store you built in lesson 4. For the shopping cart, Amazon merged siblings by taking the
union of items, which is why "deleted items can resurface" appears in the paper as a known, accepted
anomaly.

**Anti-entropy with Merkle trees.** Hinted handoff fails if the hint holder also dies. To repair
replicas in the background, each node keeps a **Merkle tree** per key range: leaves are hashes of
groups of keys, each inner node hashes its children. Two replicas compare root hashes; if they match,
the whole range is identical, otherwise they descend only into differing children. The number of hash
comparisons grows with the number of *differences*, not the size of the data.

**Membership and failure detection.** Nodes learn about each other through a **gossip** protocol:
every second each node exchanges its membership view with a random peer, so changes spread through the
cluster in a logarithmic number of rounds. Failure detection is local and soft: a node that does not
answer is treated as temporarily unreachable and routed around, which fits a design that never needs a
global agreement about who is alive.

:::aside What came next
These three papers spawned whole industries. **Hadoop** (HDFS and Hadoop MapReduce) re-implemented GFS
and MapReduce as open source. **Apache Spark** replaced MapReduce's disk-based shuffles with in-memory
datasets recovered by **lineage** (recomputing a lost partition from its inputs), the same
re-execution idea taken further. **Bigtable** (2006) built a sorted, sharded table on GFS; **Cassandra**
combined Bigtable's data model with Dynamo's ring, quorums and gossip; **Riak** followed Dynamo closely.
Amazon's later **DynamoDB** service, despite the name, moved to leader-based replication with Paxos per
partition. And Google's **Spanner** (2012) went the other way from Dynamo: globally linearizable
transactions, made practical by TrueTime's bounded clock uncertainty and Paxos groups. The pendulum
between "available and eventually consistent" and "strongly consistent" keeps swinging as hardware and
needs change.
:::

:::warning Common mistakes
1. **Using `hash() % N` to place data.** Almost every key moves when $N$ changes. Use consistent
   hashing (or rendezvous hashing) and a stable hash function: Python's built-in `hash` of a string
   changes between runs, so use `hashlib` for anything that must agree across machines.
2. **Counting virtual nodes as replicas.** Two tokens of the same machine on a preference list give one
   copy, not two. Skip to the next *physical* node.
3. **Assuming GFS record append is exactly-once.** It is at-least-once; readers must skip padding and
   duplicates.
4. **Writing nondeterministic map or reduce functions.** Re-execution and backup tasks assume a task's
   output depends only on its input. Randomness or calls to external services make retries change the
   result.
5. **Believing a sloppy quorum with $R + W > N$ is consistent.** Substitute nodes break the overlap
   argument; Dynamo is eventually consistent by design.
6. **Copying a design without its workload.** GFS's single master, 64 MB chunks and relaxed consistency
   suit huge append-mostly files; they are poor for millions of small files or databases. Read a paper's
   assumptions before its mechanisms.
:::

:::quiz Quick check
- q: "A GFS chunkserver holding completed map output of a running MapReduce job crashes. What must the MapReduce master do?"
  options: ["Nothing: GFS replicated the output three times", "Re-execute the map tasks that ran on that worker, because their output was on its local disk", "Re-execute every reduce task", "Abort the job"]
  answer: B
  solution: |
    1. Map output is written to the map worker's **local disk**, not to GFS, so it is not replicated.
    2. The reducers still need it, so the master resets those completed map tasks and runs them again elsewhere: **B**.
    3. A is wrong because intermediate data does not live in GFS. C is unnecessary: completed reduce output is in GFS. D is far too drastic.
- q: "A cluster uses consistent hashing with many virtual nodes and has 9 nodes. A 10th node joins. Roughly what fraction of keys move?"
  options: ["About 10%", "About 50%", "About 90%", "None"]
  answer: A
  solution: |
    1. With consistent hashing a new node takes over only its fair share of the keys.
    2. With 10 nodes the fair share is 1/10: about **10%**.
    3. C (90%) is what hash mod N would move. B and D have no basis.
- q: "Which Dynamo mechanisms keep writes succeeding while some replica nodes are down? Select all that apply."
  type: multi
  options: ["Sloppy quorums that use the next healthy nodes on the ring", "Hinted handoff", "Paxos-based leader election", "Vector clocks"]
  answer: [A, B]
  solution: |
    1. A: a sloppy quorum writes to the first N healthy nodes, so unreachable nodes do not block the write.
    2. B: hinted handoff is how those substitute writes later find their way back to the intended node.
    3. C: Dynamo deliberately avoids consensus; it has no leader.
    4. D: vector clocks detect conflicting versions; they do not by themselves keep writes available.
- q: "Why does GFS push data to replicas along a chain instead of from the client to all three at once?"
  options: ["To use each machine's outgoing bandwidth fully and avoid bottlenecks", "To order the mutations", "Because chunkservers cannot accept data from clients", "To implement leases"]
  answer: A
  solution: |
    1. Sending three copies from the client would split the client's outgoing bandwidth three ways.
    2. In a pipeline, each machine forwards the data once to the next as it arrives, so every link carries it once and transfer time is close to that of a single copy: **A**.
    3. Ordering (B) is the primary's job through serial numbers, separately from data flow. C is false, and leases (D) are about choosing the primary.
:::

## Exercises

:::exercise [easy] Locating bytes in GFS
Write `locate(offset, chunk_size=64 * 2**20)` returning `(chunk_index, offset_within_chunk)`, and
`chunks_spanned(offset, length, chunk_size=64 * 2**20)` returning the list of chunk indices that the
byte range `[offset, offset + length)` touches (empty if `length` is 0).

```python starter
def locate(offset, chunk_size=64 * 2**20):
    pass

def chunks_spanned(offset, length, chunk_size=64 * 2**20):
    pass
```

```python tests
C = 64 * 2 ** 20
assert locate(0) == (0, 0)
assert locate(C) == (1, 0)
assert locate(C - 1) == (0, C - 1)
assert locate(200_000_000) == (2, 200_000_000 - 2 * C)
assert chunks_spanned(0, C) == [0]
assert chunks_spanned(C - 10, 20) == [0, 1]
assert chunks_spanned(5, 0) == []
assert chunks_spanned(0, 3 * C + 1) == [0, 1, 2, 3]
assert chunks_spanned(10, 30, chunk_size=16) == [0, 1, 2]
```

:::solution
```python
def locate(offset, chunk_size=64 * 2**20):
    return offset // chunk_size, offset % chunk_size

def chunks_spanned(offset, length, chunk_size=64 * 2**20):
    if length == 0:
        return []
    first = offset // chunk_size
    last = (offset + length - 1) // chunk_size
    return list(range(first, last + 1))
```
Integer division gives the chunk, the remainder the position inside it. For a range, the last byte is
at `offset + length - 1`, not `offset + length`; forgetting the `- 1` makes a range that ends exactly
on a chunk boundary appear to touch the next chunk, and the client would ask the master about a chunk
it does not need.
:::
:::

:::exercise [easy] How bad is modulo hashing?
Write `fraction_moved(keys, n_old, n_new)` that places each key on node `h(key) % n` (using the given
`h`) before and after the change and returns the fraction of keys whose node number changes.

```python starter
import hashlib

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def fraction_moved(keys, n_old, n_new):
    pass
```

```python tests
keys = [f"k{i}" for i in range(10000)]
assert fraction_moved(keys, 4, 4) == 0
f = fraction_moved(keys, 4, 5)
assert 0.75 < f < 0.85, f
f2 = fraction_moved(keys, 10, 11)
assert f2 > 0.85, f2
assert abs(fraction_moved(keys, 2, 4) - 0.5) < 0.03, "doubling moves about half"
```

:::solution
```python
import hashlib

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def fraction_moved(keys, n_old, n_new):
    moved = sum(h(k) % n_old != h(k) % n_new for k in keys)
    return moved / len(keys)
```
A key stays only if `x % n_old == x % n_new`. Going from $n$ to $n+1$ nodes, that happens for about
$1/(n+1)$ of the keys, so about $n/(n+1)$ move: 80% for 4 to 5, 91% for 10 to 11. Doubling is a
special case where exactly half stay (`x % 4` is `x % 2` or `x % 2 + 2`). Consistent hashing moves
only about $1/(n+1)$ instead, which is the point of this lesson's section on Dynamo.
:::
:::

:::exercise [medium] A consistent-hashing ring
Implement `HashRing(vnodes)` with `add(node)`, `remove(node)` and `lookup(key)`. Node `n`'s tokens are
at positions `h(f"{n}#{v}")` for `v` in `range(vnodes)`; a key belongs to the node owning the first
token at a position greater than `h(key)`, wrapping around. Raise `KeyError` from `lookup` if the ring is
empty.

```python starter
import hashlib, bisect

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

class HashRing:
    def __init__(self, vnodes=50):
        pass

    def add(self, node):
        pass

    def remove(self, node):
        pass

    def lookup(self, key):
        pass
```

```python tests
r = HashRing(vnodes=50)
try:
    r.lookup("x")
except KeyError:
    pass
else:
    raise AssertionError("empty ring must raise KeyError")
for n in "ABCD":
    r.add(n)
keys = [f"key{i}" for i in range(5000)]
before = {k: r.lookup(k) for k in keys}
assert set(before.values()) == set("ABCD")
r.add("E")
after = {k: r.lookup(k) for k in keys}
moved = [k for k in keys if before[k] != after[k]]
assert all(after[k] == "E" for k in moved), "keys only move TO the new node"
assert 0.12 < len(moved) / len(keys) < 0.28, len(moved) / len(keys)
r.remove("E")
assert {k: r.lookup(k) for k in keys} == before, "removing E restores the old placement"
single = HashRing(vnodes=1); single.add("only")
assert single.lookup("anything") == "only"
```

:::hint
Keep a sorted list of `(position, node)`. `bisect.bisect(points, (h(key),))` gives the index of the
first token after the key's position (a one-element tuple sorts before any two-element tuple with the
same first element); use `% len(points)` to wrap. `remove` can rebuild the list without that node.
:::

:::solution
```python
import hashlib, bisect

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

class HashRing:
    def __init__(self, vnodes=50):
        self.vnodes = vnodes
        self.points = []

    def add(self, node):
        for v in range(self.vnodes):
            bisect.insort(self.points, (h(f"{node}#{v}"), node))

    def remove(self, node):
        self.points = [p for p in self.points if p[1] != node]

    def lookup(self, key):
        if not self.points:
            raise KeyError("empty ring")
        i = bisect.bisect(self.points, (h(key),))
        return self.points[i % len(self.points)][1]
```
Adding a node inserts its tokens; each token takes over only the arc between its predecessor and
itself, so every key that moves moves *to* the new node, and no key moves between old nodes. That is
the property the test checks, and it is what makes scaling a cluster cheap. Removal is the exact
inverse. A binary search makes each lookup $O(\log T)$ for $T$ tokens.
:::
:::

:::exercise [medium] MapReduce, the framework side
Write `mapreduce(inputs, map_fn, reduce_fn, R)` that runs a MapReduce job sequentially: `inputs` is a
dict from input key to value; `map_fn(k, v)` yields `(k2, v2)` pairs; intermediate pairs go to
partition `int(md5(k2).hexdigest(), 16) % R` (with `k2` converted by `str`); within each partition,
keys are processed in sorted order and `reduce_fn(k2, values)` returns the output value. Return
`(output, partitions)` where `output` is a dict from `k2` to the reduced value and `partitions` is a
list of length `R` giving the sorted keys each reducer handled. Then use it to compute, for a dict of
web pages `{url: list of linked urls}`, the number of **incoming** links of every linked url.

```python starter
import hashlib
from collections import defaultdict

def mapreduce(inputs, map_fn, reduce_fn, R):
    pass

def inlinks(pages):
    pass
```

```python tests
def wc_map(k, v):
    for w in v.split():
        yield w, 1
out, parts = mapreduce({"a": "x y x", "b": "y z"}, wc_map, lambda k, vs: sum(vs), 3)
assert out == {"x": 2, "y": 2, "z": 1}
assert sorted(k for p in parts for k in p) == ["x", "y", "z"] and len(parts) == 3
assert all(p == sorted(p) for p in parts)
pages = {"home": ["about", "blog"], "blog": ["home", "about"], "about": ["home"], "x": []}
assert inlinks(pages) == {"about": 2, "blog": 1, "home": 2}
_, parts2 = mapreduce({"a": "x y x", "b": "y z"}, wc_map, lambda k, vs: sum(vs), 3)
assert parts == parts2, "partitioning must be deterministic"
```

:::hint
Build `buckets = [defaultdict(list) for _ in range(R)]`, fill them in the map phase, then for each
bucket iterate over `sorted(bucket)`. For in-links, map each page to `(target, 1)` for every target.
:::

:::solution
```python
import hashlib
from collections import defaultdict

def mapreduce(inputs, map_fn, reduce_fn, R):
    buckets = [defaultdict(list) for _ in range(R)]
    for k, v in inputs.items():
        for k2, v2 in map_fn(k, v):
            r = int(hashlib.md5(str(k2).encode()).hexdigest(), 16) % R
            buckets[r][k2].append(v2)
    output, partitions = {}, []
    for b in buckets:
        keys = sorted(b)
        partitions.append(keys)
        for k2 in keys:
            output[k2] = reduce_fn(k2, b[k2])
    return output, partitions

def inlinks(pages):
    def m(url, links):
        for target in links:
            yield target, 1
    out, _ = mapreduce(pages, m, lambda k, vs: sum(vs), 4)
    return out
```
Hashing the key decides the reducer, so all values for one key meet in one place, and each reducer's
work is independent: that is what lets $R$ machines reduce in parallel. Reversing the link graph is
one of the paper's own examples; PageRank was computed with chains of such jobs. Only pages that are
linked *to* appear in the output, since a page with no in-links emits nothing.
:::
:::

:::exercise [hard] Preference lists and sloppy quorums
Using the `HashRing` idea, write `preference_list(ring_points, key, n, down=())`. `ring_points` is a
sorted list of `(position, node)` tokens. Walk clockwise from the key's position (wrapping), collecting
**distinct physical nodes**. The first `n` distinct nodes form the key's **home** list. Return a list
of `(node, hint)` pairs of length `n` (or fewer if the ring has too few healthy nodes): for each home
node that is up, `(node, None)`; for each home node that is down, a substitute: the next distinct
healthy node further along the walk that is not a home node and not already used, paired with
`hint=` the down node's name. Keep the home order, substitutes taking the place of the node they stand
in for.

```python starter
import hashlib, bisect

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def build_ring(nodes, vnodes):
    return sorted((h(f"{n}#{v}"), n) for n in nodes for v in range(vnodes))

def preference_list(ring_points, key, n, down=()):
    pass
```

```python tests
ring = build_ring("ABCDE", 8)
for key in [f"cart:{i}" for i in range(200)]:
    pl = preference_list(ring, key, 3)
    nodes = [x for x, hint in pl]
    assert len(nodes) == 3 and len(set(nodes)) == 3, "three distinct physical nodes"
    assert all(hint is None for _, hint in pl)
key = "cart:42"
home = [x for x, _ in preference_list(ring, key, 3)]
sloppy = preference_list(ring, key, 3, down={home[1]})
assert sloppy[0] == (home[0], None) and sloppy[2] == (home[2], None)
sub, hint = sloppy[1]
assert hint == home[1] and sub not in home, "a substitute holds the write with a hint"
assert len(preference_list(ring, key, 3, down=set("ABCD"))) == 1, "only E is healthy"
# The walk order is the ring order: the first home node owns the key.
pos = h(key)
i = bisect.bisect(ring, (pos,))
assert home[0] == ring[i % len(ring)][1]
```

:::hint
First produce the full clockwise walk of distinct physical nodes, starting at
`bisect.bisect(ring_points, (h(key),))` and going `len(ring_points)` steps with wrap-around. The home
list is the first `n` of that walk; the candidates for substitutes are the rest of the walk, in order,
filtered to healthy ones.
:::

:::solution
```python
import hashlib, bisect

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def build_ring(nodes, vnodes):
    return sorted((h(f"{n}#{v}"), n) for n in nodes for v in range(vnodes))

def preference_list(ring_points, key, n, down=()):
    start = bisect.bisect(ring_points, (h(key),))
    walk = []
    for step in range(len(ring_points)):
        node = ring_points[(start + step) % len(ring_points)][1]
        if node not in walk:
            walk.append(node)
    home, rest = walk[:n], walk[n:]
    spares = [x for x in rest if x not in down]
    result = []
    for node in home:
        if node not in down:
            result.append((node, None))
        elif spares:
            result.append((spares.pop(0), node))
    return result
```
Skipping repeated physical nodes is what makes "three replicas" mean three machines rather than three
tokens that might all live on one server. The substitutes come from further along the same walk, so
every node computes the same sloppy preference list from the same membership view, without
coordination. The hint records who should eventually hold the data; when the down node recovers, the
substitute sends it the hinted writes and deletes its copy.
:::
:::

:::exercise [hard] Anti-entropy with Merkle trees
Two replicas each hold a dict of keys to values. Keys are assigned to one of `2**depth` buckets by
`h(key) % 2**depth`. Write:

* `merkle(data, depth)` returning the tree as a list of levels: `levels[0]` is the list of
  `2**depth` leaf hashes (each the hash of the bucket's sorted `key=value` items joined by `;`, using
  `hexdigest` of MD5), and each higher level hashes pairs of children concatenated (`left + right`),
  until a single root.
* `diff_buckets(t1, t2)` returning `(sorted list of leaf indices that differ, number of node
  comparisons made)`, descending from the root and only exploring children of nodes whose hashes
  differ.

```python starter
import hashlib

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def md5hex(s):
    return hashlib.md5(s.encode()).hexdigest()

def merkle(data, depth):
    pass

def diff_buckets(t1, t2):
    pass
```

```python tests
a = {f"k{i}": f"v{i}" for i in range(1000)}
b = dict(a)
ta, tb = merkle(a, 6), merkle(b, 6)
assert len(ta) == 7 and len(ta[0]) == 64 and len(ta[-1]) == 1
assert diff_buckets(ta, tb) == ([], 1), "identical replicas: one comparison of the roots"
b["k17"] = "changed"
del b["k500"]
diffs, comparisons = diff_buckets(ta, merkle(b, 6))
expected = sorted({h("k17") % 64, h("k500") % 64})
assert diffs == expected, (diffs, expected)
assert comparisons <= 1 + 2 * 6 * 2, "only the paths to the differing leaves are explored"
c = dict(a); c["new-key"] = "x"
assert diff_buckets(ta, merkle(c, 6))[0] == [h("new-key") % 64]
```

:::hint
Build leaves first: put each `f"{k}={v}"` in its bucket, sort each bucket, and hash `";".join(...)`.
Then repeatedly hash pairs. For the diff, use a stack of `(level, index)` starting at the root
`(len(t) - 1, 0)`; count each comparison; if the hashes differ, either record a leaf (level 0) or push
the two children `(level - 1, 2 * index)` and `(level - 1, 2 * index + 1)`.
:::

:::solution
```python
import hashlib

def h(s):
    return int(hashlib.md5(s.encode()).hexdigest(), 16)

def md5hex(s):
    return hashlib.md5(s.encode()).hexdigest()

def merkle(data, depth):
    buckets = [[] for _ in range(2 ** depth)]
    for k, v in data.items():
        buckets[h(k) % 2 ** depth].append(f"{k}={v}")
    levels = [[md5hex(";".join(sorted(b))) for b in buckets]]
    while len(levels[-1]) > 1:
        prev = levels[-1]
        levels.append([md5hex(prev[i] + prev[i + 1]) for i in range(0, len(prev), 2)])
    return levels

def diff_buckets(t1, t2):
    diffs, comparisons = [], 0
    stack = [(len(t1) - 1, 0)]
    while stack:
        level, i = stack.pop()
        comparisons += 1
        if t1[level][i] == t2[level][i]:
            continue
        if level == 0:
            diffs.append(i)
        else:
            stack.append((level - 1, 2 * i))
            stack.append((level - 1, 2 * i + 1))
    return sorted(diffs), comparisons
```
Equal hashes at a node mean (with overwhelming probability) that everything below it is equal, so the
search prunes whole subtrees at once. Identical replicas cost one comparison however much data they
hold; a few differences cost about $2 \times \text{depth}$ comparisons each. Only the differing
buckets' keys then need to be exchanged. Dynamo keeps one tree per key range a node holds; Cassandra's
"repair" and Git's object hashes, and blockchains' transaction roots, use the same structure.
:::
:::

:::summary
- **GFS**: one master holding metadata in memory (operation log replicated), chunkservers holding
  64 MB chunks replicated three times, clients reading and writing data directly. A **lease** makes one
  replica primary and it orders mutations; data is pipelined along a chain. **Record append** is
  at-least-once, so GFS is **relaxed**: applications skip padding and duplicates.
- **MapReduce**: users write deterministic `map` and `reduce`; the framework splits input, shuffles by
  `hash(key) mod R` and handles failures by **re-execution** (completed map tasks too, since their
  output is on local disk), with **backup tasks** for stragglers and locality-aware scheduling.
- **Dynamo**: an always-writeable key-value store using **consistent hashing with virtual nodes**,
  **preference lists** of distinct physical nodes, quorums $(N, R, W)$, **sloppy quorums** with
  **hinted handoff**, **vector clocks** with client-side reconciliation, **Merkle-tree anti-entropy**
  and gossip membership. It is eventually consistent by design.
- Consistent hashing moves about $1/N$ of the keys when a node joins; modulo hashing moves almost all.
- Each design follows from its workload and its chosen trade-offs, and their descendants (Hadoop,
  Spark, Bigtable, Cassandra, DynamoDB, Spanner) moved those trade-offs as needs changed.
:::
