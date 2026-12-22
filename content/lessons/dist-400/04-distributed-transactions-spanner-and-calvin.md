---
title: "Distributed transactions: Spanner and Calvin"
minutes: 125
objectives:
  - "Define serializability and strict serializability (external consistency), and check histories against them by graph search and by exhaustive search"
  - "Explain how Spanner layers two-phase locking and two-phase commit over Paxos groups"
  - "Explain TrueTime and commit wait, prove that commit wait gives external consistency, and show by simulation what fails without it"
  - "Explain snapshot reads with MVCC and safe time"
  - "Explain how Calvin's deterministic ordering removes two-phase commit, and simulate deterministic locking"
---

A bank stores accounts in data centres on three continents. You transfer 100 from your savings account,
kept in Europe, to your current account, kept in Asia; the confirmation appears on your phone; you
immediately ask an auditing service in America for your total balance. If the audit reads the new
current account but the *old* savings account, you appear 100 richer; if it reads the old current
account and the new savings account, 100 poorer. Both are bugs, and the second one triggers an alert.
The database must make the transfer atomic across continents *and* make every later transaction,
anywhere, see it. Single-key linearizability (dist-301) is not enough: we need transactions over many
keys, ordered consistently with real time, across shards that are each replicated by consensus. This
lesson covers the two most influential answers: Google's **Spanner**, which uses tightly synchronised
clocks, and **Calvin**, which replaces clocks and two-phase commit with determinism.

## What we want: strict serializability

A **transaction** is a group of reads and writes that should appear to happen at a single point, all
or nothing. Two correctness conditions matter.

:::definition Serializability and strict serializability
A history of committed transactions is **serializable** if it is equivalent to *some* serial order:
running the transactions one at a time in that order gives every read the value it actually returned
and the same final state. It is **strictly serializable** if the serial order also respects real time:
whenever $T_1$ committed before $T_2$ started, $T_1$ precedes $T_2$ in the order. Google calls strict
serializability **external consistency**.
:::

Strict serializability is to transactions what linearizability is to single objects; restricted to
one-operation transactions on one key, the two coincide. A database can be serializable and still
break the bank example: a serial order that places the audit *before* the transfer is a valid
serial order, even though the audit started after you saw the confirmation. The "stale read"
anomaly is exactly a serializable but not strictly serializable history.

A practical test for serializability uses the **conflict graph**: one node per transaction, and an edge
$T_i \to T_j$ whenever an operation of $T_i$ precedes a conflicting operation of $T_j$ (same key, at
least one is a write). A schedule is **conflict-serializable** iff the graph is acyclic, and then any
topological order is an equivalent serial order.

```python run
def conflict_graph(schedule):
    """schedule: list of (txn, op, key) in execution order; op is 'r' or 'w'."""
    edges = set()
    for i, (ti, oi, ki) in enumerate(schedule):
        for tj, oj, kj in schedule[i + 1:]:
            if ti != tj and ki == kj and "w" in (oi, oj):
                edges.add((ti, tj))
    return edges

def serial_order(txns, edges):
    """Topological sort, or None if the conflict graph has a cycle."""
    indeg = {t: 0 for t in txns}
    for a, b in edges:
        indeg[b] += 1
    order, ready = [], sorted(t for t in txns if indeg[t] == 0)
    while ready:
        t = ready.pop(0)
        order.append(t)
        for a, b in sorted(edges):
            if a == t:
                indeg[b] -= 1
                if indeg[b] == 0:
                    ready.append(b)
    return order if len(order) == len(txns) else None

ok = [("T1", "r", "x"), ("T1", "w", "x"), ("T2", "r", "x"), ("T2", "w", "y"), ("T1", "w", "z")]
bad = [("T1", "r", "x"), ("T2", "r", "y"), ("T1", "w", "y"), ("T2", "w", "x")]   # write skew
for name, s in (("ok", ok), ("bad", bad)):
    e = conflict_graph(s)
    print(f"{name}: edges {sorted(e)} -> serial order {serial_order({t for t, _, _ in s}, e)}")
```

The second schedule is **write skew**: each transaction reads what the other writes, so the graph has
the cycle $T_1 \to T_2 \to T_1$ and no serial order explains it. (Snapshot isolation, the default of
several popular databases, allows exactly this anomaly.) Conflict graphs say nothing about real time;
for strict serializability you will write a search-based checker in the exercises.

## Spanner: two-phase commit over Paxos

**Spanner** (Corbett and colleagues, 2012) shards data into **tablets**. Each shard is replicated by a
**Paxos group** of typically 3 or 5 replicas spread across data centres; the group's long-lived leader
holds a **lock table** for two-phase locking and acts as the shard's **participant** in transactions.

A **read-write transaction** works as follows.

1. The client reads through the leaders of the shards involved, taking read locks (two-phase locking;
   deadlocks are prevented by **wound-wait**: an older transaction aborts a younger lock holder, a younger
   one waits).
2. To commit, the client picks one participant group as **coordinator** and sends the buffered writes
   to all participants.
3. **Two-phase commit**: each non-coordinator participant takes write locks, chooses a **prepare
   timestamp**, logs a *prepare* record **through Paxos**, and sends the timestamp to the coordinator.
   The coordinator takes its own locks, chooses the commit timestamp $s$ (larger than all prepare
   timestamps and than any timestamp it has assigned), logs *commit* through Paxos, waits (see below),
   then tells participants and client.

Recall from dist-301 that two-phase commit **blocks** if the coordinator crashes after participants
prepared: they hold locks and cannot decide alone. Spanner's trick is that the coordinator and every
participant are *Paxos groups*, not single machines. A prepare or commit record is durable on a majority
of replicas, and if a leader dies another replica of the same group takes over with the same log. 2PC
still blocks if a whole group loses its majority, but that is the CAP price any linearizable system
pays.

Every committed transaction gets a **timestamp**, and Spanner keeps multiple versions of each key
(**MVCC**), so a read "at timestamp $t$" returns the latest version with timestamp $\le t$. Spanner's
central invariant is that timestamp order equals commit order in real time. That needs clocks.

## TrueTime and commit wait

Physical clocks drift (dist-301, lesson 2). Spanner does not pretend otherwise; its **TrueTime** API
exposes the uncertainty. GPS receivers and atomic clocks in every data centre feed time masters, and
each server polls them, so the error of a server's clock is bounded by a known, small $\varepsilon$
(typically a few milliseconds, growing slowly between polls).

| Call | Returns |
|---|---|
| `TT.now()` | an interval $[\textit{earliest}, \textit{latest}]$ guaranteed to contain the absolute time |
| `TT.after(t)` | true if $t$ has definitely passed: $t < \textit{earliest}$ |
| `TT.before(t)` | true if $t$ has definitely not arrived: $t > \textit{latest}$ |

Two rules turn bounded uncertainty into external consistency. Write $t_{\text{abs}}(e)$ for the absolute
time of an event $e$.

* **Start**: the coordinator chooses the commit timestamp $s_i \ge \texttt{TT.now().latest}$, computed
  when it receives the commit request $e_i^{\text{server}}$.
* **Commit wait**: the coordinator does not let anyone see the commit (release locks, reply to the
  client) until $\texttt{TT.after}(s_i)$ is true.

:::theorem External consistency of Spanner
If transaction $T_1$ commits before $T_2$ starts, in absolute time, then $s_1 < s_2$.
:::

:::proof
Let $e_1^{\text{commit}}$ be the moment $T_1$'s commit becomes visible and $e_2^{\text{start}}$ the
moment $T_2$ starts. Then
$$s_1 < t_{\text{abs}}(e_1^{\text{commit}}) \quad \text{(commit wait: } \texttt{TT.after}(s_1)
\text{ held, so } s_1 < \textit{earliest} \le t_{\text{abs}})$$
$$t_{\text{abs}}(e_1^{\text{commit}}) < t_{\text{abs}}(e_2^{\text{start}}) \quad \text{(assumption)}$$
$$t_{\text{abs}}(e_2^{\text{start}}) \le t_{\text{abs}}(e_2^{\text{server}}) \quad
\text{(causality: the commit request comes after the start)}$$
$$t_{\text{abs}}(e_2^{\text{server}}) \le s_2 \quad \text{(start rule: } s_2 \ge \textit{latest}
\ge t_{\text{abs}})$$
Chaining the inequalities gives $s_1 < s_2$. $\square$
:::

Since timestamps order transactions and reads at a timestamp see exactly the transactions below it,
the timestamp order is a serial order that respects real time: strict serializability.

The cost is the wait. After choosing $s \approx t + \varepsilon$, the coordinator must wait until its
clock's *earliest* exceeds $s$, about $2\varepsilon$ of real time. Spanner overlaps this wait with the
Paxos write of the commit record, so with $\varepsilon$ of a few milliseconds it is usually hidden. The
whole design rests on $\varepsilon$ being small *and* reliable: a clock outside its bound silently breaks
the guarantee.

:::example Finding the anomaly that commit wait prevents
**Problem.** Simulate two transactions: $T_1$ commits on server A, then, after its client sees the
commit, $T_2$ starts and commits on server B. Each server's clock is off by an unknown amount in
$[-\varepsilon, \varepsilon]$ and timestamps are $\texttt{TT.now().latest}$. How often is
$s_2 \le s_1$ (a stale order) without commit wait, and with it?

**Plan.** Draw random clock errors and timings; a server whose clock reads $t + \text{off}$ computes
$\textit{latest} = t + \text{off} + \varepsilon$ and $\textit{earliest} = t + \text{off} - \varepsilon$.
With commit wait, $T_1$ becomes visible only when A's *earliest* exceeds $s_1$.

**Solution.**

```python run
import random

def simulate(commit_wait, eps=5.0, trials=20000, seed=1):
    rng = random.Random(seed)
    bad, example = 0, None
    for _ in range(trials):
        t1 = rng.uniform(0, 100)                        # absolute time of T1's commit request
        offA, offB = rng.uniform(-eps, eps), rng.uniform(-eps, eps)
        s1 = t1 + offA + eps                            # TT.now().latest on server A
        visible = t1
        if commit_wait:                                 # wait until A's earliest > s1
            visible = max(visible, s1 - offA + eps + 1e-9)
        t2_start = visible + rng.uniform(0, 3)          # client starts T2 after seeing T1
        t2 = t2_start + rng.uniform(0, 1)               # T2's commit request reaches server B
        s2 = t2 + offB + eps
        if s2 <= s1:
            bad += 1
            example = dict(s1=round(s1, 2), s2=round(s2, 2), offA=round(offA, 2), offB=round(offB, 2))
    return bad, example

for cw in (False, True):
    bad, ex = simulate(cw)
    print(f"commit wait {cw!s:5}: {bad} of 20000 pairs ordered wrongly; example {ex}")
```

1. Without commit wait about a third of the pairs get $s_2 \le s_1$: whenever B's clock runs behind A's
   by more than the gap between the two commits.
2. With commit wait, none do.

**Check.** In the printed example A's clock is about right and B's is about 4 ms slow, so $T_2$, which
really started later, gets the smaller timestamp. A snapshot read at a timestamp between $s_2$ and $s_1$
would see $T_2$ but not $T_1$: the audit anomaly from the hook. The proof says commit wait makes this
impossible whatever the clock errors, as long as they stay within $\varepsilon$.
:::

## Lock-free snapshot reads and safe time

Most transactions only read, and Spanner makes them cheap: a **read-only transaction** takes no locks.
It picks a timestamp $s_{\text{read}} = \texttt{TT.now().latest}$ and reads every key's latest version
at or below it. External consistency follows from the same argument as above: any transaction that
committed before the read started has a smaller timestamp.

A replica may serve a read at $t$ only if it is sure no transaction with timestamp $\le t$ is still to
arrive. Each replica tracks a **safe time**
$$t_{\text{safe}} = \min\left(t^{\text{Paxos}}_{\text{safe}},\ t^{\text{TM}}_{\text{safe}}\right),$$
where $t^{\text{Paxos}}_{\text{safe}}$ is the timestamp of the highest applied Paxos write (later
writes will have larger timestamps) and $t^{\text{TM}}_{\text{safe}}$ is just below the smallest
prepare timestamp of any transaction prepared but not yet committed at this replica (it may commit
with any timestamp at or above that). If $t \le t_{\text{safe}}$ the replica answers; otherwise it waits.
So any replica, not only the leader, can serve consistent reads, which is what makes Spanner's
read-heavy workloads scale. You will write the MVCC lookup itself in an exercise.

Spanner's ideas spread. **CockroachDB** runs without atomic clocks: it uses **hybrid logical clocks**
(physical time plus a logical counter) and an *uncertainty interval*: a read that finds a version
inside its uncertainty window restarts at a higher timestamp, trading commit wait for occasional read
restarts and offering serializability with real-time guarantees only for causally related operations.
Systems built on Google's Percolator design use a central **timestamp oracle** instead of clocks.

:::example A latency budget for a global transaction
**Problem.** A Spanner-style database has three shards, each a Paxos group with replicas in three
regions, leaders in Europe, Asia and America. Round-trip times: within a region 1 ms, Europe to Asia
150 ms, Europe to America 80 ms, Asia to America 120 ms. A Paxos write by a leader needs a majority
(itself plus the nearest other replica). $\varepsilon = 4$ ms. Estimate the commit latency of a
transaction writing all three shards with the European leader as coordinator, from the client's commit
request (client in Europe) to the reply.

**Plan.** Add up the critical path: coordinator to participants, their prepare Paxos writes, prepare
replies, the coordinator's commit Paxos write overlapped with commit wait, reply to the client.

**Solution.**

1. The coordinator sends prepare to Asia and America: one-way 75 ms and 40 ms.
2. Each participant logs a prepare record through Paxos. Its nearest other replica is one of the other
   two regions: Asia's nearest is America (120 ms round trip), America's is Europe (80 ms).
3. Prepare replies return: 75 ms from Asia, 40 ms from America. The slowest participant decides.
4. The coordinator logs commit through Paxos (nearest replica America, 80 ms) while doing commit wait
   ($2\varepsilon = 8$ ms, hidden inside the 80 ms).
5. Reply to the client: about 1 ms.

```python run
one_way = {("EU", "AS"): 75, ("EU", "AM"): 40, ("AS", "AM"): 60}
def ow(a, b):
    return 0.5 if a == b else one_way.get((a, b), one_way.get((b, a)))
paxos_rtt = {"EU": 80, "AS": 120, "AM": 80}            # round trip to the nearest other replica
eps = 4
participants = ["AS", "AM"]
prepare = max(ow("EU", p) + paxos_rtt[p] + ow(p, "EU") for p in participants)
commit = max(paxos_rtt["EU"], 2 * eps)                 # commit wait overlaps the Paxos write
total = prepare + commit + 2 * ow("EU", "EU")
print(f"prepare phase (slowest participant): {prepare} ms")
print(f"commit record + commit wait: {commit} ms")
print(f"total commit latency: about {total:.0f} ms")
```

**Check.** About 351 ms, dominated by the Asian participant's prepare (150 ms of travel and a 120 ms
Paxos round). Commit wait adds nothing visible. This is why global databases let you place a shard's
leader near its users and keep transactions within one region when possible: geography, not
algorithms, sets the floor.
:::

## Calvin: agree on the order first, then execute

Two-phase commit exists because participants can each decide, independently and
non-deterministically, to abort: a deadlock, a lock timeout, a crash. **Calvin** (Thomson, Diamond,
Weng, Ren, Shao and Abadi, 2012) removes the non-determinism instead.

1. **Sequencing layer.** Clients send transactions to sequencers. In each **epoch** (10 ms in the
   paper), the sequencers collect requests into a batch and replicate it through Paxos (or
   asynchronously). Concatenating batches in a fixed order gives **one global order** of all
   transactions, agreed before any of them runs.
2. **Deterministic scheduling.** Every partition's scheduler acquires locks for a transaction's whole
   **read set and write set** strictly in the global order. A transaction runs once it holds all its
   locks. Because locks are requested in one global order, there are no deadlocks and no lock-ordering
   races.
3. **Execution.** A transaction spanning partitions has each partition read its local keys and send
   them to the partitions that write; each partition then runs the transaction logic and applies its
   own writes.

Since every replica of every partition processes the *same input log* in the *same order* with a
deterministic scheduler, all replicas reach the same state, and the effect is the serial execution in
log order. No partition ever aborts on its own (a logical abort, such as "insufficient funds", is
computed identically everywhere), so **no commit protocol is needed**: the decision was made when the
order was agreed. Replication is also simpler: replicate the *input*, not the outputs.

The simulation compares "classic" replicas, each free to execute transactions in whatever serializable
order its locking happens to produce, with Calvin replicas that may run non-conflicting transactions in
any interleaving but must respect the global order between conflicting ones.

```python run
import random

TXNS = [   # name, read set, write set, logic
    ("t1", {"x"}, {"x"}, lambda r: {"x": r["x"] + 10}),
    ("t2", {"x", "y"}, {"y"}, lambda r: {"y": r["x"] * 2}),
    ("t3", {"y"}, {"x"}, lambda r: {"x": r["y"] - 1}),
    ("t4", {"z"}, {"z"}, lambda r: {"z": r["z"] + 5}),
    ("t5", {"x", "z"}, {"z"}, lambda r: {"z": r["z"] + r["x"]}),
]

def conflicts(a, b):
    return bool(a[2] & (b[1] | b[2])) or bool(b[2] & (a[1] | a[2]))

def calvin_replica(txns, seed):
    rng = random.Random(seed)
    db, done, pending, order = {"x": 1, "y": 1, "z": 1}, set(), list(range(len(txns))), []
    while pending:
        # deterministic locking: runnable once every earlier conflicting txn has finished
        runnable = [i for i in pending
                    if all(j in done for j in range(i) if conflicts(txns[i], txns[j]))]
        i = rng.choice(runnable)                     # threads race among runnable txns
        name, rs, ws, logic = txns[i]
        db.update(logic({k: db[k] for k in rs}))
        done.add(i); pending.remove(i); order.append(name)
    return db, order

def classic_replica(txns, seed):
    rng = random.Random(seed)
    db, perm = {"x": 1, "y": 1, "z": 1}, txns[:]
    rng.shuffle(perm)                                # some serial order chosen by lock races
    for name, rs, ws, logic in perm:
        db.update(logic({k: db[k] for k in rs}))
    return db, [t[0] for t in perm]

for kind, replica in (("classic", classic_replica), ("Calvin", calvin_replica)):
    finals = {}
    for seed in range(200):
        db, order = replica(TXNS, seed)
        finals.setdefault(tuple(sorted(db.items())), order)
    print(f"{kind}: {len(finals)} distinct final state(s) across 200 replicas")
    for state, order in list(finals.items())[:2]:
        print(f"    {dict(state)} via execution order {order}")
```

Every classic replica is serializable, yet they disagree with each other, which is why classic
replication must ship results or run consensus on each commit. Calvin replicas interleave differently
(`t4` may run first, since it conflicts with nothing before it) and still agree on every byte.

The price of determinism:

* **Read and write sets must be known before execution.** A transaction such as "give a raise to every
  employee in department D" depends on data it has not read yet. Calvin handles these with
  **optimistic lock location prediction** (OLLP): a cheap reconnaissance read guesses the sets, the
  transaction is sequenced with the guess, and if the guess turns out wrong at execution it is
  deterministically restarted.
* **Latency of sequencing.** Every transaction waits for its epoch to be replicated, adding milliseconds
  even when it touches a single key.
* **No interactive transactions.** The whole transaction must be submitted at once, as a stored
  procedure, because the global order is fixed before it runs.
* **Head-of-line blocking.** A slow transaction delays every later conflicting one.

FaunaDB built a commercial database on Calvin's design. The broader lesson recurs across this module:
**agreeing on an order of inputs and executing deterministically** (state machine replication, Calvin,
blockchains in lesson 6) is often simpler than agreeing on outputs.

| | Spanner | Calvin | CockroachDB |
|---|---|---|---|
| Ordering | commit timestamps from TrueTime | global input log from sequencers | hybrid logical clock timestamps |
| Atomic commit | 2PC over Paxos groups | none needed (determinism) | parallel commits, a 2PC variant |
| Concurrency control | 2PL with wound-wait; lock-free snapshot reads | deterministic locking in log order | optimistic MVCC with read restarts |
| Guarantee | strict serializability | strict serializability | serializability, with linearizable single-key operations |
| Needs | bounded clock error $\varepsilon$ | read/write sets in advance | loosely synchronised clocks |

:::warning Common mistakes
1. **Treating serializable as strictly serializable.** Serializability allows a serial order that puts
   a later transaction first; the bank audit can legally see the past. Real-time order is an extra
   requirement.
2. **Thinking 2PC alone gives fault tolerance.** Plain 2PC blocks on a coordinator crash. Spanner's
   participants are Paxos groups; without that, a crashed coordinator holds locks indefinitely.
3. **Taking the timestamp from `TT.now().earliest`.** The start rule needs $s \ge$ *latest*; otherwise
   a later transaction on a server with a faster clock can get a smaller timestamp.
4. **Skipping commit wait "because the uncertainty is small".** Any wait shorter than the rule requires
   reintroduces the anomaly whenever clocks disagree by more than the gap between commits.
5. **Using Calvin for interactive or data-dependent transactions without OLLP.** Determinism needs the
   read and write sets up front.
6. **Confusing determinism with serial execution.** Calvin runs non-conflicting transactions in
   parallel; only conflicting ones follow the global order.
:::

:::quiz Quick check
- q: "Which history is serializable but NOT strictly serializable?"
  options: ["T1 writes x = 1 and commits; later T2 starts and reads x = 0 (the initial value)", "T1 and T2 overlap in time and each reads the other's write", "T1 writes x = 1 and commits; later T2 starts and reads x = 1", "T1 reads x = 0 while T2, overlapping it, writes x = 1"]
  answer: A
  solution: |
    1. A: the serial order T2, T1 explains the values (T2 reads the initial 0), so it is serializable; but T1 committed before T2 started, so real time demands T1 first, where T2 would read 1. Not strictly serializable.
    2. B is the write-skew-like cycle: not serializable at all.
    3. C and D are strictly serializable: C in order T1, T2; D in order T1 (the read), T2, which is allowed because they overlap.
- q: "Why does Spanner's coordinator wait until TT.after(s) before releasing the commit?"
  options: ["So that any transaction starting after the commit is visible gets a larger timestamp", "To give Paxos time to replicate the commit record", "To let participants release their read locks first", "To make clocks resynchronise"]
  answer: A
  solution: |
    1. Commit wait ensures s < absolute time of visibility; a later transaction's timestamp is at least the absolute time of its commit request, so it is larger.
    2. B is a different step, although the two are overlapped in practice. C and D are unrelated.
- q: "Which statements about Calvin are true? Select all that apply."
  type: multi
  options: ["Replicas agree on a global order of transactions before executing them", "Partitions never need a two-phase commit, because no partition aborts non-deterministically", "Read and write sets must be known before a transaction is sequenced", "Every transaction executes serially, one at a time, on each replica"]
  answer: [A, B, C]
  solution: |
    1. A: the sequencing layer fixes the order per epoch.
    2. B: deterministic locking avoids deadlocks, and logical aborts are computed identically everywhere, so there is nothing to vote on.
    3. C: locks are taken in order for the whole read and write set (OLLP handles unknown sets).
    4. D is false: non-conflicting transactions run concurrently; only conflicting ones follow the global order.
- q: "A Spanner replica has applied Paxos writes up to timestamp 100 and has a prepared, uncommitted transaction with prepare timestamp 95. Up to which timestamp can it serve snapshot reads?"
  options: ["Below 95", "Up to 100", "Up to 95 inclusive", "Any timestamp"]
  answer: A
  solution: |
    1. Safe time is the minimum of the Paxos safe time (100) and the transaction-manager safe time, which is just below the smallest prepare timestamp (95 - 1 in integer units).
    2. The prepared transaction may commit with timestamp 95 or more, so a read at 95 might miss it.
    3. So reads are safe only below 95. B ignores the prepared transaction; C includes the risky timestamp 95; D ignores both bounds.
:::

## Exercises

:::exercise [easy] TrueTime arithmetic
A server's clock reads `local` and TrueTime's error bound is `eps`. Write `tt_now(local, eps)`
returning `(earliest, latest)`, `commit_timestamp(local, eps)` (the start rule's smallest legal
timestamp) and `wait_until(s, eps)`, the smallest local clock reading at which `TT.after(s)` becomes
true (treat it as `s + eps`, the boundary).

```python starter
def tt_now(local, eps):
    pass

def commit_timestamp(local, eps):
    pass

def wait_until(s, eps):
    pass
```

```python tests
assert tt_now(100, 4) == (96, 104)
assert commit_timestamp(100, 4) == 104
assert wait_until(104, 4) == 108
local = 250
s = commit_timestamp(local, 7)
assert wait_until(s, 7) - local == 14, "commit wait is about 2 * eps of local time"
```

:::solution
```python
def tt_now(local, eps):
    return (local - eps, local + eps)

def commit_timestamp(local, eps):
    return tt_now(local, eps)[1]

def wait_until(s, eps):
    return s + eps
```
`TT.after(s)` holds when $s < \textit{earliest} = \textit{local} - \varepsilon$, so the boundary is
$\textit{local} = s + \varepsilon$. Starting from $s = \textit{local}_0 + \varepsilon$, that is
$2\varepsilon$ later on the local clock, which is why Spanner invests in shrinking $\varepsilon$.
:::
:::

:::exercise [easy] Snapshot reads with MVCC
`versions` maps each key to a list of `(commit_timestamp, value)` pairs in any order. Write
`read_at(versions, key, ts)` returning the value of the latest version with timestamp `<= ts`, or
`None` if there is none, and `snapshot(versions, ts)` returning a dict of every key's value at `ts`
(omitting keys with no visible version).

```python starter
def read_at(versions, key, ts):
    pass

def snapshot(versions, ts):
    pass
```

```python tests
v = {"savings": [(10, 500), (30, 400)], "current": [(10, 0), (30, 100)], "loan": [(40, 7)]}
assert read_at(v, "savings", 29) == 500
assert read_at(v, "savings", 30) == 400
assert read_at(v, "loan", 39) is None
assert read_at(v, "missing", 99) is None
assert snapshot(v, 20) == {"savings": 500, "current": 0}
assert sum(snapshot(v, 35).values()) == 500, "the transfer at 30 moved money, it did not create it"
```

:::solution
```python
def read_at(versions, key, ts):
    visible = [(t, val) for t, val in versions.get(key, []) if t <= ts]
    return max(visible)[1] if visible else None

def snapshot(versions, ts):
    out = {}
    for k in versions:
        val = read_at(versions, k, ts)
        if val is not None:
            out[k] = val
    return out
```
Because the transfer's two writes share one commit timestamp (30), every snapshot sees both or
neither: the total is 500 at any timestamp. That is what makes lock-free read-only transactions
consistent. (Comparing tuples with `max` compares timestamps first; timestamps of one key are unique.)
:::
:::

:::exercise [medium] Conflict serializability
Write `serializable_order(schedule)` that takes a schedule (a list of `(txn, op, key)` with `op` in
`"r"`, `"w"`) and returns a list of transaction names giving an equivalent serial order, or `None` if
the conflict graph has a cycle. When several transactions are ready, choose the alphabetically smallest
first, so the answer is unique.

```python starter
def serializable_order(schedule):
    pass
```

```python tests
assert serializable_order([("T1", "r", "x"), ("T2", "w", "x"), ("T2", "r", "y"), ("T3", "w", "y")]) == ["T1", "T2", "T3"]
assert serializable_order([("T1", "r", "x"), ("T2", "r", "y"), ("T1", "w", "y"), ("T2", "w", "x")]) is None
assert serializable_order([("T2", "w", "a"), ("T1", "r", "b")]) == ["T1", "T2"], "no conflicts: alphabetical"
assert serializable_order([("B", "w", "k"), ("A", "r", "k")]) == ["B", "A"]
assert serializable_order([("T1", "r", "x"), ("T2", "r", "x")]) == ["T1", "T2"], "reads do not conflict"
```

:::hint
Build edges for every pair of operations from different transactions on the same key where at least
one writes, directed from the earlier to the later. Then run Kahn's algorithm, keeping the ready set
sorted.
:::

:::solution
```python
def serializable_order(schedule):
    txns = sorted({t for t, _, _ in schedule})
    edges = set()
    for i, (ti, oi, ki) in enumerate(schedule):
        for tj, oj, kj in schedule[i + 1:]:
            if ti != tj and ki == kj and "w" in (oi, oj):
                edges.add((ti, tj))
    indeg = {t: 0 for t in txns}
    for _, b in edges:
        indeg[b] += 1
    ready = sorted(t for t in txns if indeg[t] == 0)
    order = []
    while ready:
        t = ready.pop(0)
        order.append(t)
        for a, b in edges:
            if a == t:
                indeg[b] -= 1
                if indeg[b] == 0:
                    ready.append(b)
        ready.sort()
    return order if len(order) == len(txns) else None
```
An edge $T_i \to T_j$ records that any equivalent serial order must put $T_i$ first, because swapping two
conflicting operations changes what is read or what is finally written. A cycle means no order satisfies
every constraint; otherwise a topological order does.
:::
:::

:::exercise [medium] Who waits for whom in Calvin
Calvin's deterministic lock manager processes transactions in global order. Write `wait_for(txns)` where
each transaction is `(name, read_set, write_set)`; return a dict mapping each name to the set of names
of **earlier** transactions it conflicts with (it must wait for all of them). Then write
`ready_order(txns)`: a list of "waves", where wave 0 is the transactions that wait for nobody, wave 1
those whose waits are all in wave 0, and so on (names in each wave in global order).

```python starter
def wait_for(txns):
    pass

def ready_order(txns):
    pass
```

```python tests
T = [("t1", {"x"}, {"x"}), ("t2", {"x", "y"}, {"y"}), ("t3", {"y"}, {"x"}),
     ("t4", {"z"}, {"z"}), ("t5", {"x", "z"}, {"z"})]
w = wait_for(T)
assert w == {"t1": set(), "t2": {"t1"}, "t3": {"t1", "t2"}, "t4": set(), "t5": {"t1", "t3", "t4"}}, w
assert ready_order(T) == [["t1", "t4"], ["t2"], ["t3"], ["t5"]]
assert ready_order([("a", {"k"}, set()), ("b", {"k"}, set())]) == [["a", "b"]], "two reads share a lock"
```

:::solution
```python
def wait_for(txns):
    out = {}
    for i, (n, r, w) in enumerate(txns):
        out[n] = set()
        for m, r2, w2 in txns[:i]:
            if (w & (r2 | w2)) or (w2 & (r | w)):
                out[n].add(m)
    return out

def ready_order(txns):
    w = wait_for(txns)
    level = {}
    for n, _, _ in txns:                     # global order: waits are always earlier
        level[n] = 1 + max((level[m] for m in w[n]), default=-1)
    waves = [[] for _ in range(max(level.values()) + 1)]
    for n, _, _ in txns:
        waves[level[n]].append(n)
    return waves
```
Two operations conflict only if at least one writes, so shared reads proceed together. Because a
transaction only ever waits for earlier ones, the wait-for graph is acyclic by construction: there can
be no deadlock, which is why Calvin never aborts for scheduling reasons. The waves show the parallelism
available: `t1` and `t4` run together.
:::
:::

:::exercise [hard] A strict serializability checker
Each transaction is a dict with `"start"`, `"end"` (real times) and `"ops"`, a list of `("r", key,
value_read)` and `("w", key, value_written)` in program order. Write `strictly_serializable(txns,
initial)` that returns a serial order (list of indices) consistent with real time (if `a["end"] <
b["start"]`, `a` must come first) in which replaying every transaction serially from `initial` makes
every read return the recorded value, or `None` if none exists. Search over orders, pruning as early
as possible.

```python starter
def strictly_serializable(txns, initial):
    pass
```

```python tests
T1 = {"start": 0, "end": 2, "ops": [("w", "x", 1)]}
T2 = {"start": 3, "end": 4, "ops": [("r", "x", 0)]}             # starts after T1 ends, reads old value
assert strictly_serializable([T1, T2], {"x": 0}) is None
T2b = {"start": 1, "end": 4, "ops": [("r", "x", 0)]}            # overlaps T1: may go first
assert strictly_serializable([T1, T2b], {"x": 0}) == [1, 0]
transfer = {"start": 0, "end": 5, "ops": [("r", "s", 500), ("w", "s", 400), ("r", "c", 0), ("w", "c", 100)]}
audit_ok = {"start": 6, "end": 7, "ops": [("r", "s", 400), ("r", "c", 100)]}
audit_bad = {"start": 6, "end": 7, "ops": [("r", "s", 500), ("r", "c", 100)]}
assert strictly_serializable([transfer, audit_ok], {"s": 500, "c": 0}) == [0, 1]
assert strictly_serializable([transfer, audit_bad], {"s": 500, "c": 0}) is None
own = {"start": 0, "end": 1, "ops": [("w", "k", 5), ("r", "k", 5)]}
assert strictly_serializable([own], {"k": 0}) == [0], "a transaction reads its own writes"
```

:::hint
Depth-first search: keep the current database state and the set of placed transactions. A transaction
can be placed next if every transaction that ended before it started is already placed, and replaying
its operations on a copy of the state matches every read. Backtrack on failure.
:::

:::solution
```python
def strictly_serializable(txns, initial):
    n = len(txns)
    def run(t, state):
        s = dict(state)
        for op, k, v in t["ops"]:
            if op == "r":
                if s.get(k) != v:
                    return None
            else:
                s[k] = v
        return s
    def dfs(order, placed, state):
        if len(order) == n:
            return order
        for i in range(n):
            if i in placed:
                continue
            if any(j not in placed and txns[j]["end"] < txns[i]["start"] for j in range(n)):
                continue                      # a real-time predecessor is still unplaced
            s2 = run(txns[i], state)
            if s2 is None:
                continue
            res = dfs(order + [i], placed | {i}, s2)
            if res:
                return res
        return None
    return dfs([], frozenset(), dict(initial))
```
The real-time rule is what separates this from plain serializability: `T2` reading the old value is
fine when it overlaps `T1` (order `[1, 0]`) and illegal when it starts after `T1` ended. The audit that
sees the new current account but the old savings account has no legal place at all. The search is
exponential in general (checking strict serializability is NP-complete), so tools such as the Jepsen
project's checkers prune aggressively, but on small histories exhaustive search is exact.
:::
:::

:::exercise [hard] Deterministic replicas
Write `calvin_execute(txns, db, seed)` where each transaction is `(name, read_set, write_set, logic)` and
`logic(reads)` returns a dict of writes (it must only write keys in its write set). Simulate a replica
whose threads pick, at random (using `random.Random(seed)`), any transaction that is runnable under
deterministic locking (every earlier conflicting transaction has finished), until all have run. Return
the final database (a new dict). The tests check that every seed gives the result of serial execution in
global order, and that the scheduler really does reorder non-conflicting transactions.

```python starter
import random

def calvin_execute(txns, db, seed):
    pass
```

```python tests
import random
def serial(txns, db):
    db = dict(db)
    for _, rs, ws, logic in txns:
        db.update(logic({k: db[k] for k in rs}))
    return db
rng = random.Random(7)
keys = list("abcdef")
for trial in range(150):
    txns = []
    for i in range(8):
        rs = set(rng.sample(keys, rng.randint(1, 3)))
        ws = set(rng.sample(keys, rng.randint(1, 2)))
        coef = rng.randint(1, 3)
        def logic(reads, ws=frozenset(ws), coef=coef):
            total = sum(reads.values())
            return {k: total * coef + 1 for k in ws}
        txns.append((f"t{i}", rs, ws, logic))
    db0 = {k: rng.randint(0, 5) for k in keys}
    expected = serial(txns, db0)
    for seed in range(5):
        assert calvin_execute(txns, db0, seed) == expected, (trial, seed)
    assert db0 == {k: db0[k] for k in keys}
```

:::hint
Keep a set `done` and a list `pending` of indices. A pending index `i` is runnable when every `j < i`
whose read or write set conflicts with `i`'s is in `done`. Pick one with `rng.choice` and run it on the
current state.
:::

:::solution
```python
import random

def calvin_execute(txns, db, seed):
    rng = random.Random(seed)
    db = dict(db)
    def conflict(a, b):
        return bool(a[2] & (b[1] | b[2])) or bool(b[2] & (a[1] | a[2]))
    done, pending = set(), list(range(len(txns)))
    while pending:
        runnable = [i for i in pending
                    if all(j in done for j in range(i) if conflict(txns[i], txns[j]))]
        i = rng.choice(runnable)
        _, rs, ws, logic = txns[i]
        db.update(logic({k: db[k] for k in rs}))
        done.add(i)
        pending.remove(i)
    return db
```
Why every interleaving gives the serial result: two transactions that do not conflict touch disjoint
written keys and neither reads what the other writes, so their order cannot change any read or the
final state (the commutativity of lesson 1 again). Conflicting ones always run in global order. So
every schedule the lock manager allows is equivalent to the serial order, on every replica, with no
communication between replicas at all.
:::
:::

:::summary
- **Strict serializability** (external consistency) is serializability plus real-time order; plain
  serializability allows stale reads such as the audit anomaly. Conflict graphs test serializability;
  real-time order needs a search.
- **Spanner** shards data into Paxos groups, uses **two-phase locking** and **two-phase commit**
  between groups; because participants are replicated, 2PC survives single-machine failures.
- **TrueTime** exposes clock uncertainty $\varepsilon$. Choosing $s \ge$ `TT.now().latest` and
  **commit wait** until `TT.after(s)` gives a proof that timestamp order respects real time, at a cost
  of about $2\varepsilon$, hidden behind Paxos.
- **MVCC** with **safe time** gives lock-free, externally consistent snapshot reads at any replica.
- **Calvin** agrees on a global order of inputs first and executes **deterministically**; no partition
  aborts on its own, so **no 2PC** is needed, at the cost of knowing read and write sets in advance and
  an epoch of sequencing latency.
- The shared lesson: agreeing on the order of inputs plus deterministic execution is often simpler
  than agreeing on outcomes.
:::
