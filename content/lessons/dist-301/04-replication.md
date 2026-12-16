---
title: "Replication"
minutes: 90
objectives:
  - "Explain why systems replicate data and what it means for replicas to stay consistent"
  - "Compare synchronous and asynchronous leader-based replication and predict what a failover loses"
  - "Explain replicated state machines and why replicas must apply the same deterministic commands in the same order"
  - "Choose quorum sizes N, R and W, and compute fault tolerance and the probability of a stale read"
  - "Detect conflicting concurrent writes with version vectors instead of losing them to last-writer-wins"
---

In 2012 a large code-hosting company promoted a database replica to be the new leader after the old
leader stopped answering. The new leader was a few seconds behind. Some rows the old leader had
already handed out primary keys for were missing, the new leader reused those keys, and records in a
separate cache system ended up pointing at the wrong users' data. Nothing was "broken" in the usual
sense: every component did what it was designed to do. The problem was a replication design whose
promises nobody had spelled out. Copying data to several machines is easy. Keeping the copies the
same, while machines crash and the network misbehaves, and knowing exactly what you lose when you fail
over, is the subject of this lesson.

## Why replicate, and what can go wrong

**Replication** means keeping a copy of the same data on several machines, called **replicas**. We
do it for three reasons:

* **Durability and availability**: if one machine dies, the data survives and the service keeps
  running. Lesson 1 showed that at scale some machine is always dying.
* **Read throughput**: many replicas can serve reads in parallel.
* **Latency**: a replica near each group of users answers them quickly.

If the data never changed, replication would be trivial: copy it once. All the difficulty is in
**changes**. Every write must reach every replica, but messages are delayed, lost and reordered, and
replicas crash in the middle. The central questions are:

1. **Who accepts writes?** One leader, several leaders, or any replica?
2. **When is a write "done"?** When one replica has it, when a majority has it, or when all do?
3. **What does a read see?** Possibly an old value, and if so, how old?
4. **What happens to concurrent writes to the same item?** Which one wins, and is the other lost?

There are three main families of answers, and you will meet all three in real systems:

| Approach | Who accepts writes | Examples |
|---|---|---|
| **Single-leader** (primary-backup) | one leader; followers copy it | PostgreSQL and MySQL replication, Raft-based stores |
| **Multi-leader** | several leaders, one per site, that exchange changes | databases spanning data centres, offline-capable apps |
| **Leaderless** (quorum) | any replica; clients write to and read from several | Dynamo, Cassandra, Riak |

## Single-leader replication: synchronous or asynchronous?

With **single-leader replication**, one replica, the **leader** (or **primary**), accepts all writes.
It appends each write to its **replication log** and sends the log entries to the other replicas, the
**followers** (or **backups**), which apply them in the same order. Reads may go to the leader (always
up to date) or to followers (cheaper, possibly stale).

The key design choice is when the leader tells the client "OK":

* **Synchronous**: after the followers have confirmed they have the write. A confirmed write survives
  the leader's death, but every write waits for the slowest follower, and if a follower is down, writes
  stop.
* **Asynchronous**: immediately, shipping the write to followers in the background. Writes are fast
  and never blocked by followers, but if the leader dies, writes it confirmed but had not yet shipped
  are **lost**.
* **Semi-synchronous**: wait for *one* follower (or a majority), not all. A common compromise.

Let us watch both extremes. Ten client writes arrive at the leader, one every 5 time units. The
asynchronous leader confirms immediately and ships the log every 20 units; the synchronous leader
ships at once and confirms only when both followers acknowledge. At $t = 52$ the leader crashes, and
the follower with the longest log is promoted.

```python run
import heapq, random

class Net:
    def __init__(self, seed=1, delay=(1, 10)):
        self.rng = random.Random(seed); self.delay = delay
        self.now, self.queue, self.seq = 0, [], 0
        self.nodes, self.crashed = {}, set()
    def add(self, node):
        self.nodes[node.name] = node; node.net = self
    def _push(self, t, kind, dst, src, msg):
        self.seq += 1
        heapq.heappush(self.queue, (t, self.seq, kind, dst, src, msg))
    def send(self, src, dst, msg):
        if src not in self.crashed:
            self._push(self.now + self.rng.randint(*self.delay), "msg", dst, src, msg)
    def set_timer(self, name, after, msg):
        self._push(self.now + after, "timer", name, name, msg)
    def crash(self, name):
        self.crashed.add(name)
    def run(self, until):
        while self.queue and self.queue[0][0] <= until:
            t, _, kind, dst, src, msg = heapq.heappop(self.queue)
            self.now = t
            if dst in self.crashed:
                continue
            if kind == "msg":
                self.nodes[dst].on_message(src, msg)
            else:
                self.nodes[dst].on_timer(msg)
        self.now = until

class Leader:
    def __init__(self, name, followers, sync):
        self.name, self.followers, self.sync = name, followers, sync
        self.log, self.shipped, self.acks = [], 0, {}
        self.confirmed, self.waits = [], []      # writes the client was told are safe
    def on_timer(self, msg):
        if msg == "ship":                        # async: ship new entries every 20 units
            for f in self.followers:
                for i in range(self.shipped, len(self.log)):
                    self.net.send(self.name, f, (i + 1, self.log[i]))
            self.shipped = len(self.log)
            self.net.set_timer(self.name, 20, "ship")
            return
        self.log.append(msg)                     # a client write arrives
        index = len(self.log)
        if self.sync:                            # ship now, confirm after both acks
            self.acks[index] = (set(), self.net.now)
            for f in self.followers:
                self.net.send(self.name, f, (index, msg))
        else:                                    # confirm now, ship later
            self.confirmed.append(msg)
            self.waits.append(0)
    def on_message(self, src, index):            # a follower acknowledges an entry
        if not self.sync:
            return
        got, start = self.acks[index]
        got.add(src)
        if len(got) == len(self.followers):
            self.confirmed.append(self.log[index - 1])
            self.waits.append(self.net.now - start)

class Follower:
    def __init__(self, name):
        self.name, self.log, self.pending = name, [], {}
    def on_message(self, src, msg):
        index, write = msg
        self.pending[index] = write
        while len(self.log) + 1 in self.pending:       # apply strictly in log order
            self.log.append(self.pending.pop(len(self.log) + 1))
            self.net.send(self.name, src, len(self.log))

for sync in (False, True):
    net = Net(seed=5, delay=(1, 15))
    L = Leader("L", ["F1", "F2"], sync)
    F1, F2 = Follower("F1"), Follower("F2")
    for node in (L, F1, F2):
        net.add(node)
    for i in range(1, 11):
        net.set_timer("L", 5 * i, f"w{i}")      # client writes at t = 5, 10, ..., 50
    if not sync:
        net.set_timer("L", 20, "ship")
    net.run(until=52)
    net.crash("L")                               # the leader dies at t = 52
    net.run(until=300)
    new = max((F1, F2), key=lambda f: len(f.log))
    print("SYNCHRONOUS" if sync else "ASYNCHRONOUS")
    print("  client was told OK for :", L.confirmed)
    print(f"  promoted {new.name} holds   :", new.log)
    print("  acknowledged but LOST  :", [w for w in L.confirmed if w not in new.log])
    print(f"  mean wait for OK       : {sum(L.waits) / len(L.waits):.1f} time units")
```

The asynchronous leader answered every write instantly, and then lost `w9` and `w10` forever:
the client was told they were safe, but they existed only on a machine that died before shipping
them. The synchronous leader lost nothing it confirmed, but each confirmation took about 20 time units,
and only five writes were confirmed before the crash. (The other five survived anyway, but their
clients never heard so, and will retry: lesson 3's request ids make that safe.) Notice also that
`w6` was confirmed before `w5`: acknowledgements, like all messages, can be reordered.

:::example What does a failover lose?
**Problem.** An asynchronous leader has log `[a, b, c, d, e]` and has confirmed all five to clients.
Follower F1 holds `[a, b, c]`, follower F2 holds `[a, b, c, d]`. The leader crashes. Which follower
should be promoted, which confirmed writes are lost, and what must happen to the old leader if it
comes back?

**Plan.** Promote the most up-to-date follower to lose as little as possible. Anything confirmed but
absent from the new leader's log is lost. The returning old leader holds entries the new history does
not contain.

**Solution.**

1. F2's log is longer, so promote F2. F1 must then copy `d` from F2 so the followers agree.
2. Confirmed but missing from F2: `e`. One acknowledged write is lost.
3. When the old leader restarts, its log `[a, b, c, d, e]` disagrees with the new history. It must
   **discard** `e` and become a follower of F2. If it instead resumed as leader, there would be two
   leaders accepting writes: **split brain**.

**Check.** Had F1 been promoted, `d` and `e` would both be lost, and F2 would have to discard `d`,
which it already held. Promoting the longest log is right, but it only works if every node agrees
which node is leader now, and if the old leader can be stopped from acting on stale authority. Doing
that safely is a consensus problem, the subject of the next lesson. In practice, systems fence off an
old leader using a **term** or **epoch** number that increases with every failover: messages from an
older epoch are rejected.
:::

## Replicated state machines

Why does applying "the same log in the same order" keep replicas identical? Because of an idea
that unifies most of replication: the **replicated state machine**. Model the service as a
**deterministic state machine**: a state (say, a key-value dictionary) and commands that change it,
where the same command applied to the same state always produces the same new state. Then:

> If every replica starts in the same state and applies the same commands in the same order, every
> replica passes through exactly the same sequence of states.

So the whole replication problem shrinks to *agreeing on the order of a log of commands*. The leader
decides the order; followers apply it. Fred Schneider's 1990 tutorial *Implementing Fault-Tolerant
Services Using the State Machine Approach* made this the standard way to think about it.

The word *deterministic* is load-bearing. Ship a command like `INSERT ... VALUES (NOW(), RANDOM())`
to three replicas and each computes a different time and random number. Real systems therefore ship
either the *results* (row-based or "logical" replication), or commands with every nondeterministic
value already filled in by the leader.

```python run
import random, time

def apply(state, cmd, rng):
    op = cmd[0]
    if op == "set":
        state[cmd[1]] = cmd[2]
    elif op == "add":
        state[cmd[1]] = state.get(cmd[1], 0) + cmd[2]
    elif op == "set_random":                    # nondeterministic!
        state[cmd[1]] = rng.randint(1, 100)
    return state

deterministic = [("set", "x", 1), ("add", "x", 5), ("set", "y", 7), ("add", "y", -2)]
risky = deterministic + [("set_random", "token")]

for log in (deterministic, risky):
    replicas = [{} for _ in range(3)]
    for i, state in enumerate(replicas):
        rng = random.Random(i)                  # each machine has its own randomness
        for cmd in log:
            apply(state, cmd, rng)
    same = all(r == replicas[0] for r in replicas)
    print("identical" if same else "DIVERGED ", replicas)

# The fix: the leader resolves nondeterminism once and ships the result.
leader_rng = random.Random(42)
fixed = deterministic + [("set", "token", leader_rng.randint(1, 100))]
replicas = [{} for _ in range(3)]
for state in replicas:
    for cmd in fixed:
        apply(state, cmd, None)
print("identical" if all(r == replicas[0] for r in replicas) else "DIVERGED ", replicas[0])
```

:::aside Chain replication
A different arrangement, **chain replication** (van Renesse and Schneider, 2004), puts the replicas in
a line. Writes enter at the **head** and flow down the chain; the **tail** sends the reply, so a write
is confirmed only when every replica has it, and reads go to the tail, which only ever holds fully
replicated data. It gives strong consistency with high throughput, and each replica sends to only one
other. Microsoft's Azure Storage and several research systems (CRAQ, FAWN-KV) build on it.
:::

## Leaderless replication and quorums

A leader is a bottleneck and, while it is being replaced, a single point of unavailability.
**Leaderless replication** removes it: a client sends each write to all $N$ replicas of an item and
considers it successful once $W$ of them acknowledge; it sends each read to replicas and waits for $R$
replies. Each stored value carries a **version** number, and the reader returns the value with the
highest version among its $R$ replies.

The key fact is an overlap argument. If

$$R + W > N,$$

then any set of $R$ replicas and any set of $W$ replicas share at least one replica (there are not
enough replicas to keep them apart). So every read quorum includes at least one replica holding the
latest successful write, and the highest version wins. Sets of nodes chosen like this are called
**quorums**, and the condition is the **quorum condition**.

Quorum sizes also set fault tolerance: writes succeed while at least $W$ replicas are reachable, so
they tolerate $N - W$ failures; reads tolerate $N - R$. A common choice is $N = 3$, $R = W = 2$:
both tolerate one failure, and $2 + 2 > 3$.

When $R + W \le N$, the read set may miss every replica with the new value. If the write reached
exactly $W$ random replicas and the read asks $R$ random replicas, the read is stale only if all $R$
come from the $N - W$ that missed the write:

$$P(\text{stale}) = \binom{N-W}{R}\Big/\binom{N}{R}.$$

```python run
import random
from math import comb

def trial(n, r, w, rng):
    replicas = [(0, "old")] * n                 # (version, value) on each replica
    for i in rng.sample(range(n), w):           # the write reaches W random replicas
        replicas[i] = (1, "new")
    answers = [replicas[i] for i in rng.sample(range(n), r)]   # read R random replicas
    return max(answers)[1]                      # highest version wins

rng = random.Random(0)
print(" N  R  W  R+W>N   stale reads (simulated)   formula")
for n, r, w in [(3, 2, 2), (3, 1, 3), (3, 1, 1), (5, 2, 2), (5, 1, 2), (5, 3, 3)]:
    runs = 20000
    stale = sum(trial(n, r, w, rng) == "old" for _ in range(runs)) / runs
    formula = comb(n - w, r) / comb(n, r)
    print(f"{n:2} {r:2} {w:2}  {str(r + w > n):5}   {stale:10.3f}              {formula:.3f}")
```

With $R + W > N$ no read was stale. With $R = W = 1$ on three replicas, two reads in three returned
the old value. Peter Bailis and colleagues called this kind of analysis **probabilistically bounded
staleness** (2012) and showed that, because replicas usually catch up within milliseconds, partial
quorums are often "consistent enough" in practice. That is a trade-off, not a guarantee.

Two background mechanisms help replicas that missed a write catch up:

* **Read repair**: when a read sees an older version on some replica, the client (or coordinator)
  writes the newest version back to it.
* **Anti-entropy**: a background process compares replicas and copies missing data. Comparing whole
  datasets is expensive, so systems compare **Merkle trees** (hash trees) and transfer only the parts
  whose hashes differ. Lesson 7 shows this in Dynamo.

:::warning Quorums are subtler than the inequality
$R + W > N$ guarantees overlap, but not that reads behave like a single copy. A write that failed
(fewer than $W$ acknowledgements) may still have reached some replicas and be returned by later reads.
Two concurrent writes can each reach $W$ replicas in different orders. A replica that crashes and loses
data can make a quorum overlap only at a replica that no longer has the value. And **sloppy quorums**
(lesson 7), which accept writes on substitute nodes during failures, break the overlap entirely. For
truly single-copy behaviour you need consensus (lesson 5) or extra rounds of messages.
:::

:::example Choosing N, R and W
**Problem.** You run 5 replicas. List the quorum configurations with $R + W > N$ and $R, W \ge 1$
that minimise $R + W$, give each one's read and write fault tolerance, and recommend one for a
read-heavy workload that must keep accepting writes when two replicas are down.

**Plan.** With $N = 5$, the smallest overlapping total is $R + W = 6$. Tolerance is $N - R$ for reads
and $N - W$ for writes.

**Solution.**

1. Pairs with $R + W = 6$: $(R, W) = (1,5), (2,4), (3,3), (4,2), (5,1)$.
2. Tolerances (reads, writes): $(4,0), (3,1), (2,2), (1,3), (0,4)$.
3. "Writes survive two failures" needs $N - W \ge 2$, so $W \le 3$, hence $R \ge 3$.
4. For a read-heavy workload we want the smallest such $R$: choose $R = W = 3$, which tolerates two
   failures for both reads and writes.

```python run
n = 5
print(" R  W   reads tolerate  writes tolerate")
for r in range(1, n + 1):
    w = n + 1 - r
    print(f"{r:2} {w:2}   {n - r:8}       {n - w:8}")
```

**Check.** $3 + 3 = 6 > 5$, so every read overlaps every write. With two replicas down, three remain,
enough for both a read quorum and a write quorum. Had we picked $R = 2$ to make reads cheaper, $W$
would be 4 and writes would fail as soon as two replicas were down.
:::

## Conflicts: when two writes race

In multi-leader and leaderless systems, two clients can write the same item at nearly the same
time through different replicas. Some replicas see write A then B, others B then A. Unless every
replica resolves the conflict the same way, they diverge for ever.

The simplest resolution is **last writer wins (LWW)**: attach a timestamp to every write and keep the
one with the larger timestamp everywhere. Replicas then converge, but one of the two writes is
silently thrown away, and with skewed clocks (lesson 2) it may be the one that really happened later.

```python run
# Two shoppers update a shared basket at almost the same moment, through different replicas.
# Each reads the basket, adds an item, and writes the whole basket back with its local clock.
basket = {"items": ["bread"], "ts": 100}

alice = {"items": basket["items"] + ["milk"], "ts": 205}   # Alice's clock is 40 ms fast
bob   = {"items": basket["items"] + ["eggs"], "ts": 180}   # Bob wrote 15 ms later in real time

replica1 = max([alice, bob], key=lambda v: v["ts"])        # last writer wins
replica2 = max([bob, alice], key=lambda v: v["ts"])
print("replica 1:", replica1["items"])
print("replica 2:", replica2["items"])
print("eggs were lost even though Bob wrote last:", "eggs" not in replica1["items"])
```

The replicas agree, but the eggs vanished. LWW is acceptable when each key is written once (an
immutable log, a cache), or when losing a concurrent write is genuinely harmless. Otherwise the system
must **detect** concurrency and keep both versions. That is exactly what vector clocks do: attach a
**version vector** (one counter per replica) to each value; if one version's vector dominates the
other's, keep the newer; if they are concurrent, keep both as **siblings** and let the application
(or the next writer) merge them, for example by taking the union of the baskets. You will implement
this in the hardest exercise, and lesson 6 shows data types (CRDTs) that merge automatically.

:::warning Common mistakes
1. **Believing asynchronous replication is durable.** An asynchronously replicated write that the
   leader confirmed can be lost on failover. Know which writes your system can lose, and tell users.
2. **Promoting a follower without fencing the old leader.** If the old leader comes back believing it
   is still leader, you get split brain. Use terms or epochs, and reject messages from old ones.
3. **Nondeterministic commands in a replicated log.** `NOW()`, random numbers, iteration order of a
   hash map, or reading local files all make replicas diverge. Resolve them on the leader.
4. **Treating $R + W > N$ as "linearizable".** Overlap is necessary, not sufficient: failed writes,
   concurrent writes and sloppy quorums all break the single-copy illusion.
5. **Last-writer-wins on data that is updated concurrently.** It silently discards writes, and with
   clock skew it may keep the older one.
6. **Reading from a follower and expecting your own write.** A user who writes to the leader and then
   reads from a lagging follower sees their change disappear. Lesson 6 calls the fix
   *read-your-writes* consistency.
:::

:::quiz Quick check
- q: "N = 3, W = 2, R = 2. How many replica failures can writes tolerate, and do reads always overlap writes?"
  options: ["1; yes", "2; yes", "1; no", "0; yes"]
  answer: A
  solution: |
    1. A write needs W = 2 acknowledgements out of 3 replicas, so it still succeeds with 3 − 2 = **1** replica down.
    2. R + W = 4 > 3 = N, so any 2 replicas read and any 2 written must share at least one: they overlap.
    3. So **A**. B overstates the tolerance; C is wrong about overlap; D undercounts.
- q: "An asynchronous leader confirmed writes 1 to 8, then crashed. The most up-to-date follower has writes 1 to 6. After failover, what has happened?"
  options: ["Nothing is lost, because the writes were confirmed", "Writes 7 and 8 are lost, although clients were told they succeeded", "Writes 1 to 6 are lost", "The follower must wait for the old leader to recover before accepting writes"]
  answer: B
  solution: |
    1. In asynchronous replication the leader confirms before followers have the write.
    2. Writes 7 and 8 existed only on the leader, which is gone. The new leader never had them: they are **lost**, despite the confirmation (B).
    3. A confuses "confirmed" with "replicated". C is wrong: the follower has 1 to 6. D would defeat the point of failover.
- q: "Which of these break the identical-replicas guarantee of a replicated state machine? Select all that apply."
  type: multi
  options: ["Replicas apply the same commands in different orders", "A command reads the local clock", "Commands are applied with a delay on some replicas", "A command picks a random number on each replica", "Two replicas run on different hardware"]
  answer: [A, B, D]
  solution: |
    1. The guarantee needs the same deterministic commands in the same order.
    2. A violates "same order". B and D violate determinism: each replica computes a different value.
    3. C only delays when a replica reaches each state; it still passes through the same states, so the guarantee (eventually identical) holds.
    4. E does not matter as long as the commands are deterministic.
- q: "Why can last-writer-wins lose a write that really happened later?"
  options: ["Because timestamps come from clocks that can be skewed", "Because it keeps both versions", "Because it requires R + W > N", "Because it only works with one replica"]
  answer: A
  solution: |
    1. LWW keeps the write with the largest timestamp.
    2. Timestamps come from physical clocks on different machines, which disagree (lesson 2). A machine with a fast clock can stamp an earlier write with a larger timestamp, so the genuinely later write is discarded: **A**.
    3. B describes sibling-keeping, the opposite of LWW. C and D are unrelated.
:::

## Exercises

:::exercise [easy] Quorum arithmetic
Write `quorum_info(n, r, w)` returning a dict with keys `"overlap"` (whether every read quorum meets
every write quorum), `"read_tolerance"` and `"write_tolerance"` (how many replica failures reads and
writes survive). Raise `ValueError` unless `1 <= r <= n` and `1 <= w <= n`.

```python starter
def quorum_info(n, r, w):
    pass
```

```python tests
assert quorum_info(3, 2, 2) == {"overlap": True, "read_tolerance": 1, "write_tolerance": 1}
assert quorum_info(3, 1, 1) == {"overlap": False, "read_tolerance": 2, "write_tolerance": 2}
assert quorum_info(5, 1, 5)["overlap"] is True
assert quorum_info(5, 3, 2)["overlap"] is False, "3 + 2 = 5 is not more than 5"
assert quorum_info(5, 4, 2)["write_tolerance"] == 3
for bad in [(3, 0, 2), (3, 2, 4)]:
    try:
        quorum_info(*bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"{bad} should be rejected")
```

:::solution
```python
def quorum_info(n, r, w):
    if not (1 <= r <= n and 1 <= w <= n):
        raise ValueError("quorum sizes must be between 1 and n")
    return {"overlap": r + w > n,
            "read_tolerance": n - r,
            "write_tolerance": n - w}
```
Two subsets of sizes $R$ and $W$ of an $N$-element set must intersect exactly when $R + W > N$:
otherwise you could put them side by side without sharing an element. An operation needing $Q$
replies still completes while $N - Q$ replicas are down.
:::
:::

:::exercise [easy] How stale can it get?
Write `p_stale(n, r, w)` returning the probability that a read of `r` random replicas misses a write
that reached exactly `w` random replicas (out of `n`), using the formula from the lesson. It must
return exactly `0` when the quorums overlap.

```python starter
from math import comb

def p_stale(n, r, w):
    pass
```

```python tests
assert p_stale(3, 2, 2) == 0
assert abs(p_stale(3, 1, 1) - 2 / 3) < 1e-12
assert abs(p_stale(5, 2, 2) - 0.3) < 1e-12
assert abs(p_stale(5, 1, 2) - 0.6) < 1e-12
assert abs(p_stale(10, 2, 3) - comb(7, 2) / comb(10, 2)) < 1e-12
```

:::solution
```python
from math import comb

def p_stale(n, r, w):
    if r + w > n:
        return 0
    return comb(n - w, r) / comb(n, r)
```
The read is stale only if all $R$ replicas it asks are among the $N - W$ that missed the write. There
are $\binom{N-W}{R}$ such read sets out of $\binom{N}{R}$ equally likely ones. When $R > N - W$,
$\binom{N-W}{R}$ is zero (Python's `comb` returns 0 too), which is the overlap condition again; the
explicit check just makes the intent clear.
:::
:::

:::exercise [medium] Who survives the failover?
Write `failover(leader_log, follower_logs, confirmed)`:

* `leader_log` is the crashed leader's log (a list), `follower_logs` a dict from follower name to its
  log (always a prefix of the leader's log), and `confirmed` the list of writes clients were told
  succeeded.
* Return `(new_leader, lost)`: the follower with the longest log (ties broken by the alphabetically
  first name), and the list of confirmed writes missing from its log, in log order.

```python starter
def failover(leader_log, follower_logs, confirmed):
    pass
```

```python tests
log = ["a", "b", "c", "d", "e"]
assert failover(log, {"F1": ["a", "b", "c"], "F2": ["a", "b", "c", "d"]}, log) == ("F2", ["e"])
assert failover(log, {"F1": log[:], "F2": log[:4]}, log) == ("F1", [])
assert failover(log, {"F2": ["a"], "F1": ["a"]}, ["a", "b"]) == ("F1", ["b"]), "tie: alphabetical"
assert failover(log, {"F1": ["a", "b"]}, ["a", "c", "b"]) == ("F1", ["c"]), "lost writes in log order"
```

:::hint
`min(follower_logs, key=lambda name: (-len(follower_logs[name]), name))` picks the longest log with
alphabetical tie-breaking. For "in log order", walk through `leader_log`.
:::

:::solution
```python
def failover(leader_log, follower_logs, confirmed):
    new = min(follower_logs, key=lambda name: (-len(follower_logs[name]), name))
    kept = set(follower_logs[new])
    lost = [w for w in leader_log if w in confirmed and w not in kept]
    return new, lost
```
Because every follower holds a prefix of the leader's log, the longest one contains every entry any
follower has, so promoting it loses the least. Everything after its end that the leader had already
confirmed is gone for good. Synchronous or semi-synchronous replication shrinks `lost` to nothing by
confirming only writes that some follower already holds.
:::
:::

:::exercise [medium] Read with repair
A quorum read collects replies `{replica: (version, value)}` from `R` replicas (a reply of `None`
means that replica has no value yet, which counts as version 0). Write `read_repair(replies)` returning
`(value, stale)`: the value with the highest version, and the sorted list of replicas whose reply was
older and therefore need the newest version written back. Raise `ValueError` if two replies have the
same version but different values.

```python starter
def read_repair(replies):
    pass
```

```python tests
v, stale = read_repair({"A": (3, "x"), "B": (2, "w"), "C": (3, "x")})
assert v == "x" and stale == ["B"]
v, stale = read_repair({"A": None, "B": (1, "hello")})
assert v == "hello" and stale == ["A"]
v, stale = read_repair({"A": (5, "z"), "B": (5, "z")})
assert v == "z" and stale == []
try:
    read_repair({"A": (4, "p"), "B": (4, "q")})
except ValueError:
    pass
else:
    raise AssertionError("conflicting values with one version must be reported")
```

:::hint
Replace `None` by `(0, None)`. Find the maximum version, check all replies with that version agree,
then list the replicas with a smaller version.
:::

:::solution
```python
def read_repair(replies):
    norm = {k: (v if v is not None else (0, None)) for k, v in replies.items()}
    top = max(ver for ver, _ in norm.values())
    values = {val for ver, val in norm.values() if ver == top}
    if len(values) != 1:
        raise ValueError("two different values carry the same version")
    value = values.pop()
    stale = sorted(k for k, (ver, _) in norm.items() if ver < top)
    return value, stale
```
Highest version wins because versions increase with every write to the item. Read repair piggybacks
on reads to heal replicas that missed writes, so frequently read data converges quickly; rarely read
data needs anti-entropy. The `ValueError` case is the conflict problem in miniature: if two writers
can produce the same version number, versions alone cannot tell you which is newer, and you need
version vectors.
:::
:::

:::exercise [hard] Quorums under crashes
Simulate leaderless replication with failures. Each replica is a dict with key `"up"` (bool) and
`"data"` (a dict from key to `(version, value)`). Write:

* `quorum_write(replicas, key, value, version, w, rng)`: visit replicas in the order given by
  `rng.sample(range(len(replicas)), len(replicas))`, store the value on each **up** replica visited
  until `w` have stored it, then stop. Return `True` if `w` replicas stored it, else `False` (the
  replicas that did store it keep it, just like a real failed write).
* `quorum_read(replicas, key, r, rng)`: visit replicas in a random order the same way, collect
  `(version, value)` from the first `r` **up** replicas (a replica without the key counts as
  `(0, None)`), and return the value with the highest version, or raise `RuntimeError` if fewer than
  `r` replicas are up.

```python starter
import random

def quorum_write(replicas, key, value, version, w, rng):
    pass

def quorum_read(replicas, key, r, rng):
    pass
```

```python tests
import random

def run(n, r, w, seed, steps=60):
    rng = random.Random(seed)
    reps = [{"up": True, "data": {}} for _ in range(n)]
    latest, stale_reads = None, 0
    for version in range(1, steps + 1):
        for rep in reps:                       # random crashes and recoveries
            rep["up"] = rng.random() > 0.2
        if quorum_write(reps, "k", f"v{version}", version, w, rng):
            latest = f"v{version}"
        try:
            if latest is not None and quorum_read(reps, "k", r, rng) != latest:
                stale_reads += 1
        except RuntimeError:
            pass
    return stale_reads

# With R + W > N every successful read sees the latest acknowledged write ...
assert all(run(3, 2, 2, s) == 0 for s in range(30)), "overlapping quorums must never be stale"
assert all(run(5, 3, 3, s) == 0 for s in range(30))
# Without overlap, stale reads happen:
assert sum(run(3, 1, 1, s) for s in range(30)) > 0, "R = W = 1 should give stale reads"
reps = [{"up": False, "data": {}} for _ in range(3)]
assert quorum_write(reps, "k", "x", 1, 2, random.Random(0)) is False
try:
    quorum_read(reps, "k", 1, random.Random(0))
except RuntimeError:
    pass
else:
    raise AssertionError("a read with no live replicas must raise")
```

:::hint
For the write: `stored = 0`, loop over the sampled order, skip replicas that are down, store and
count, `break` when `stored == w`. For the read, the same loop collects answers; afterwards check you
have `r` of them and return `max(answers)[1]`.
:::

:::solution
```python
import random

def quorum_write(replicas, key, value, version, w, rng):
    stored = 0
    for i in rng.sample(range(len(replicas)), len(replicas)):
        rep = replicas[i]
        if not rep["up"]:
            continue
        rep["data"][key] = (version, value)
        stored += 1
        if stored == w:
            break
    return stored == w

def quorum_read(replicas, key, r, rng):
    answers = []
    for i in rng.sample(range(len(replicas)), len(replicas)):
        rep = replicas[i]
        if not rep["up"]:
            continue
        answers.append(rep["data"].get(key, (0, None)))
        if len(answers) == r:
            break
    if len(answers) < r:
        raise RuntimeError("not enough replicas for a read quorum")
    return max(answers)[1]
```
Each read meets at least one replica that stored the latest acknowledged write, and versions only
increase, so the highest version it sees is never older than that write. The test counts any
difference from the latest *acknowledged* value as stale, which is fair here for a subtle reason: a
write fails only when fewer than $W$ replicas are up, and since $R = W$ in both overlapping cases, the
read in that same step fails too. With other sizes, a read could return the value of a *failed* write
that reached a single replica: newer than anything acknowledged, yet a value the client was told did
not succeed. Real systems must decide what such a half-written value means; this is one reason quorum
systems are not linearizable without extra work (lesson 6).
:::
:::

:::exercise [hard] Keep the siblings
Implement a single-key store that detects concurrent writes with version vectors, as Dynamo and Riak
do. Replica names are strings. The store holds a list of **siblings**: `(vector, value)` pairs, where
vectors are dicts from replica name to counter (a missing name means 0) and no sibling's vector
dominates another's.

* `get()` returns `(values, context)`: the sorted list of sibling values and a context vector equal to
  the element-wise maximum of all sibling vectors.
* `put(replica, value, context)`: the new version's vector is `context` with `replica`'s counter
  increased by one. Discard every sibling whose vector is less than or equal to the new vector; keep
  the others (they are concurrent with the new write); add the new version.

```python starter
class SiblingStore:
    def __init__(self):
        self.siblings = []

    def get(self):
        pass

    def put(self, replica, value, context):
        pass
```

```python tests
s = SiblingStore()
assert s.get() == ([], {})
s.put("A", "bread", {})
vals, ctx = s.get()
assert vals == ["bread"] and ctx == {"A": 1}
# Two clients read the same context and write concurrently via different replicas.
s.put("A", "bread+milk", ctx)
s.put("B", "bread+eggs", ctx)
vals, ctx2 = s.get()
assert vals == ["bread+eggs", "bread+milk"], vals
assert ctx2 == {"A": 2, "B": 1}, ctx2
# A client reads both, merges them and writes back: one sibling again.
s.put("A", "bread+eggs+milk", ctx2)
vals, ctx3 = s.get()
assert vals == ["bread+eggs+milk"] and ctx3 == {"A": 3, "B": 1}
# A write with an old context does not overwrite newer data.
s.put("C", "old view", {"A": 1})
assert sorted(s.get()[0]) == ["bread+eggs+milk", "old view"]
```

:::hint
Write a helper `leq(v, w)` that checks `v.get(k, 0) <= w.get(k, 0)` for every key in either dict. In
`put`, build `new = dict(context)`, then `new[replica] = new.get(replica, 0) + 1`, filter the
siblings with `leq`, and append.
:::

:::solution
```python
class SiblingStore:
    def __init__(self):
        self.siblings = []

    @staticmethod
    def leq(v, w):
        return all(v.get(k, 0) <= w.get(k, 0) for k in set(v) | set(w))

    def get(self):
        ctx = {}
        for vec, _ in self.siblings:
            for k, c in vec.items():
                ctx[k] = max(ctx.get(k, 0), c)
        return sorted(val for _, val in self.siblings), ctx

    def put(self, replica, value, context):
        new = dict(context)
        new[replica] = new.get(replica, 0) + 1
        self.siblings = [(vec, val) for vec, val in self.siblings
                         if not self.leq(vec, new)]
        self.siblings.append((new, value))
```
The context records what the writer had seen. A new write supersedes exactly the versions it had
seen (their vectors are at most the new one) and leaves alone versions it had not seen, which are
therefore concurrent. Unlike last-writer-wins, nothing is silently lost: both baskets survive until a
client merges them, and the merged write's context covers both, so it replaces them. The write with
the old context `{"A": 1}` produces `{"A": 1, "C": 1}`, which is concurrent with `{"A": 3, "B": 1}`,
so it becomes a sibling instead of destroying newer data.
:::
:::

:::summary
- **Replication** keeps copies on several machines for durability, availability, read throughput and
  latency; all the difficulty lies in propagating writes despite failures and concurrency.
- **Single-leader** replication orders all writes through one leader. **Synchronous** confirmation
  never loses a confirmed write but is slow and blocks on followers; **asynchronous** is fast but loses
  confirmed writes on failover. Failover must fence the old leader to avoid split brain.
- A **replicated state machine** stays identical everywhere if every replica applies the same
  *deterministic* commands in the same order, so replication reduces to agreeing on a log.
- **Leaderless** replication uses quorums: writes wait for $W$ acknowledgements, reads for $R$ replies,
  and $R + W > N$ makes every read overlap the latest write. Tolerance is $N - W$ for writes and
  $N - R$ for reads; partial quorums are stale with probability $\binom{N-W}{R}/\binom{N}{R}$.
- Read repair and anti-entropy bring lagging replicas up to date.
- Concurrent writes conflict. **Last writer wins** converges but silently loses writes; **version
  vectors** detect concurrency and keep **siblings** for the application to merge.
:::
