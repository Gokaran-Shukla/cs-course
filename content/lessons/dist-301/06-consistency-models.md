---
title: "Consistency models"
minutes: 95
objectives:
  - "Describe executions as histories of operations with invocation and response times"
  - "Define linearizability and sequential consistency, and check small histories against them by search"
  - "Explain causal consistency and the session guarantees, and enforce read-your-writes with version tokens"
  - "Explain eventual consistency and build convergent replicated data types (CRDTs)"
  - "Use CAP and PACELC to reason about the trade-off between consistency, availability and latency"
---

You post a comment on a video, the page refreshes, and your comment is not there. You refresh again
and it appears. Then it disappears. Nothing was lost: your write went to one replica and your reads
were served by others that had not yet caught up. Whether that is a bug depends entirely on what the
system *promised*. A **consistency model** is that promise: a precise statement of which values a read
may return when many clients use replicated data at once. Lessons 4 and 5 built replication; this
lesson builds the vocabulary for saying exactly what it guarantees, and code that checks whether a
recorded execution kept the promise. Tools that do this, such as the Jepsen test suite, have found
consistency bugs in dozens of well-known databases.

## Histories: what clients can observe

Clients cannot see inside the system. They see only their own operations: when each one was
**invoked**, when its **response** arrived, and what it returned. A record of all clients' operations
is a **history**. For a single **register** (one variable, initially 0) a history looks like this:

```text
client A:  |--- write(1) ---|
client B:        |------ read() -> 1 ------|
client C:     |-- read() -> 0 --|
           0    2    5   8 10        15         time
```

Each operation occupies an **interval** from invocation to response. Two operations are **concurrent**
if their intervals overlap: neither finished before the other started. If operation $a$ responded
before $b$ was invoked, $a$ **precedes** $b$ in **real time**. Notice the difference from lesson 2:
there, "concurrent" meant "no causal path", in a world without a global clock; here we analyse the
history *as an external observer with a perfect clock would record it*, which is how testers judge a
system.

A consistency model is a set of allowed histories. The strongest models allow the fewest: the system
behaves almost like a single machine. Weaker models allow more histories, which lets the system be
faster and stay available during partitions, at the price of more surprises for programmers.

## Linearizability

The strongest common single-object model is **linearizability** (Maurice Herlihy and Jeannette Wing,
1990).

:::definition Linearizability
A history is **linearizable** if each operation can be assigned a single instant, its
**linearization point**, somewhere between its invocation and its response, such that the operations
taken in order of those instants form a correct sequential history of the object (for a register:
every read returns the most recently written value). Equivalently: there is a total order of the
operations that (1) respects real-time precedence and (2) is legal for the object.
:::

Informally: the system behaves as if there were one copy of the data, and every operation took effect
atomically at some moment while the client was waiting. Once any read has returned the new value,
every read that starts later must return it too.

In the history above, C's read of 0 overlaps the write, so it may take effect before the write; B's read
of 1 may take effect after. The order "C reads 0, A writes 1, B reads 1" respects real time, so the
history is linearizable. But change the times so that B's read finishes *before* C's read starts:

```text
client A:  |--- write(1) ---|
client B:                      |- read() -> 1 -|
client C:                                         |- read() -> 0 -|
```

Now B saw the new value and C, starting later, saw the old one. No order can put C's read before the
write (the write finished before C started), so this is **not** linearizable. This is exactly what a
quorum system without extra care can do (lesson 4): B's read quorum happened to include an updated
replica and C's did not.

Checking a history is a search: try to build the order one operation at a time, only ever choosing an
operation that no remaining operation must precede, and only if the object's rules accept it. This
backtracking search is the approach of Wing and Gong (1993), refined by tools such as Knossos (used by
Jepsen) and Porcupine (used to test the MIT 6.5840 labs). Worst-case time is exponential, so testers
keep histories short.

```python run
def linearizable(history, initial=0):
    """history: list of (label, op, value, start, end) with op 'w' or 'r'.
    Return a legal order of labels that respects real time, or None."""
    def search(remaining, state, order):
        if not remaining:
            return order
        for op in remaining:
            # op may go next only if no other remaining op finished before op started
            if any(p[4] < op[3] for p in remaining if p is not op):
                continue
            label, kind, value = op[0], op[1], op[2]
            if kind == "r" and value != state:
                continue                         # this read would return the wrong value here
            new_state = value if kind == "w" else state
            found = search([p for p in remaining if p is not op], new_state, order + [label])
            if found:
                return found
        return None
    return search(list(history), initial, [])

ok = [("A write 1", "w", 1, 0, 10),
      ("B read 1",  "r", 1, 5, 15),
      ("C read 0",  "r", 0, 2, 8)]
bad = [("A write 1", "w", 1, 0, 10),
       ("B read 1",  "r", 1, 12, 15),
       ("C read 0",  "r", 0, 16, 20)]
print("first history :", linearizable(ok))
print("second history:", linearizable(bad))
```

:::example Is this history linearizable?
**Problem.** Two writers and two readers use a register that starts at 0:

| Operation | Interval | Result |
|---|---|---|
| A: write(1) | 0 to 4 | ok |
| B: write(2) | 2 to 7 | ok |
| C: read | 5 to 9 | 1 |
| D: read | 8 to 12 | 2 |

Decide whether it is linearizable, and if so give a linearization.

**Plan.** List the real-time precedences, then look for an order consistent with them in which each
read returns the latest write.

**Solution.**

1. Precedences: A (ends 4) precedes C (starts 5) and D (starts 8). B (ends 7) precedes D (starts 8).
   A and B overlap; B and C overlap; C and D overlap.
2. C returns 1, so in the order C must come after A and before B's write of 2 is in effect. So
   B goes after C.
3. D returns 2, so D comes after B.
4. Candidate order: A write(1), C read 1, B write(2), D read 2. Check real time: A before C (yes),
   B before D (yes); C before B is allowed because they overlap.

```python run
def linearizable(history, initial=0):
    def search(remaining, state, order):
        if not remaining:
            return order
        for op in remaining:
            if any(p[4] < op[3] for p in remaining if p is not op):
                continue
            if op[1] == "r" and op[2] != state:
                continue
            found = search([p for p in remaining if p is not op],
                           op[2] if op[1] == "w" else state, order + [op[0]])
            if found:
                return found
        return None
    return search(list(history), initial, [])

h = [("A write 1", "w", 1, 0, 4), ("B write 2", "w", 2, 2, 7),
     ("C read 1", "r", 1, 5, 9), ("D read 2", "r", 2, 8, 12)]
print(linearizable(h))
h_bad = [("A write 1", "w", 1, 0, 4), ("B write 2", "w", 2, 2, 7),
         ("C read 2", "r", 2, 5, 9), ("D read 1", "r", 1, 10, 12)]
print(linearizable(h_bad))
```

**Check.** The checker finds the same order. The variant where C reads 2 and then D, starting after C
finished, reads 1 is not linearizable: once 2 has been read, 1 could only be read again if something
wrote 1 afterwards, and A's write finished before C even started.
:::

Linearizability is what lets you build things like locks, leader election and unique-username
checks on top of a store: "create the user if absent" must not succeed for two clients. Raft-based
stores such as etcd provide it, as long as reads also go through the leader and the leader confirms it
is still leader. Its costs: every operation needs coordination with a majority, so latency is at least
a round trip, and a node cut off from the majority cannot serve requests at all.

:::aside Linearizability is not serializability
**Serializability** is a property of *transactions* (groups of operations on many objects): the
outcome equals *some* serial order of the transactions, which need not respect real time.
**Linearizability** is a property of single *operations* on *one object*, and it must respect real
time. A database can be serializable without being linearizable (an old snapshot can be serializable),
and a linearizable key-value store says nothing about multi-key transactions. Their combination,
**strict serializability**, is what Spanner provides.
:::

## Sequential consistency

**Sequential consistency** (Lamport, 1979) drops the real-time requirement but keeps per-client order:
a history is sequentially consistent if there is a legal total order of all operations that keeps each
client's own operations in the order that client issued them. Operations by *different* clients may be
reordered freely, even if one finished long before the other started.

The non-linearizable history from the previous section, B reads 1 and later C reads 0, *is*
sequentially consistent: the order "C read 0, A write 1, B read 1" keeps each client's (single)
operation in order. Sequential consistency lets a slow replica serve C an old value, as long as C, once
it has seen a value, never goes backwards, and all clients agree on one order of writes. Multiprocessor
memory models are described in these terms: sys-241's threads assumed sequential consistency, and real
CPUs give even less unless you use fences.

## Causal consistency and session guarantees

Weaker still, and far cheaper, is **causal consistency**: every client sees causally related
operations (in the happens-before sense of lesson 2) in causal order, while concurrent operations may
be seen in different orders by different clients. If Alice posts a question and Bob, having read it,
posts an answer, nobody may see the answer without the question; but two unrelated posts can appear in
either order. Causal consistency is the strongest model known to remain available during network
partitions, which makes it attractive for geo-replicated systems. It is implemented by tracking
dependencies with vector clocks or explicit dependency lists, exactly like the causal delivery
exercise of lesson 2.

In practice, users notice violations of their *own* view first. Douglas Terry and colleagues (1994)
named four **session guarantees** that a system can provide to each client session:

| Guarantee | Promise | Violation looks like |
|---|---|---|
| **Read your writes** | a read reflects all earlier writes by the same session | your comment vanishes after refresh |
| **Monotonic reads** | successive reads never go back in time | a comment appears, then disappears |
| **Monotonic writes** | a session's writes are applied in the order issued | your profile shows your old photo after your new one |
| **Writes follow reads** | a write is ordered after the writes the session had read | an answer stored before the question it replies to |

They are cheap to provide with a **version token**: the session remembers the highest version it has
written or read, and a replica answers only if it has reached that version (otherwise it waits, or the
client tries another replica). The simulation below has a leader and two followers that apply writes
with random lag; a client writes and immediately reads from a random replica.

```python run
import random

class Replica:
    def __init__(self):
        self.version, self.value = 0, None
    def apply(self, version, value):
        if version > self.version:
            self.version, self.value = version, value

def experiment(use_token, trials=2000, seed=1):
    rng = random.Random(seed)
    leader, followers = Replica(), [Replica(), Replica()]
    pending = []                                  # (arrival_step, follower, version, value)
    violations = 0
    for step in range(trials):
        for item in [p for p in pending if p[0] <= step]:   # deliver due replication messages
            item[1].apply(item[2], item[3])
            pending.remove(item)
        v = leader.version + 1                    # the session writes a new comment
        leader.apply(v, f"comment {v}")
        for f in followers:
            pending.append((step + rng.randint(0, 3), f, v, f"comment {v}"))
        token = v                                 # highest version this session has written
        candidates = [leader] + followers
        rng.shuffle(candidates)
        if use_token:                             # only replicas that have caught up may answer
            candidates = [r for r in candidates if r.version >= token]
        if candidates[0].value != f"comment {v}":
            violations += 1
    return violations / trials

print(f"read-your-writes violations without a token: {experiment(False):.1%}")
print(f"read-your-writes violations with a token   : {experiment(True):.1%}")
```

Without the token, a large fraction of reads miss the session's own latest write. With it, none do,
and the cost is only that some replicas are skipped. The leader is always eligible, so the read never
blocks here; in a real system a lagging replica might wait briefly instead.

## Eventual consistency and CRDTs

The weakest useful model is **eventual consistency**: if no new writes arrive, all replicas eventually
return the same value. It says nothing about what you read in the meantime, and nothing about *which*
value they converge to. Dynamo-style stores (lesson 7) offer it by default.

"Eventually the same" still needs a rule for merging concurrent updates. Last-writer-wins loses
updates (lesson 4). **Conflict-free replicated data types (CRDTs)**, formalised by Marc Shapiro and
colleagues in 2011, are data types designed so that replicas can be updated independently, even during
a partition, and always merge to the same result without coordination. In the state-based form, each
replica holds a state, updates change it locally, and replicas periodically exchange states and
**merge** them. If merge is

* **commutative**: $\text{merge}(a, b) = \text{merge}(b, a)$,
* **associative**: $\text{merge}(a, \text{merge}(b, c)) = \text{merge}(\text{merge}(a, b), c)$,
* **idempotent**: $\text{merge}(a, a) = a$,

and every update only moves the state "upwards" in the order that merge defines, then replicas that
have received the same updates, in any order and any number of times, hold the same state. This is
called **strong eventual consistency**. The idempotence is what makes CRDTs perfect for unreliable
networks: duplicated or re-sent states do no harm.

The simplest CRDT is the **grow-only counter (G-Counter)**: one entry per replica; replica $i$
increments only its own entry; the value is the sum; merge takes the element-wise maximum (exactly like
a vector clock).

```python run
class GCounter:
    def __init__(self, n, i):
        self.i, self.counts = i, [0] * n
    def increment(self, k=1):
        self.counts[self.i] += k
    def value(self):
        return sum(self.counts)
    def merge(self, other):
        self.counts = [max(a, b) for a, b in zip(self.counts, other.counts)]

# Three data centres count video views. A partition separates DC 2 for a while.
dcs = [GCounter(3, i) for i in range(3)]
for _ in range(5): dcs[0].increment()
for _ in range(3): dcs[1].increment()
dcs[0].merge(dcs[1]); dcs[1].merge(dcs[0])            # DC 0 and DC 1 gossip
for _ in range(4): dcs[2].increment()                 # DC 2 counts alone during the partition
print("during the partition:", [d.value() for d in dcs])
dcs[2].merge(dcs[0]); dcs[0].merge(dcs[2]); dcs[1].merge(dcs[0])   # healed: gossip again
dcs[1].merge(dcs[1]); dcs[2].merge(dcs[0])                         # repeats do no harm
print("after healing       :", [d.value() for d in dcs])

# Compare a naive replicated integer with last-writer-wins: increments are lost.
naive = [0, 0, 0]
naive[0] += 5; naive[1] += 3; naive[2] += 4           # each replica counts locally
print("last-writer-wins would keep one replica's value, e.g.", naive[2], "instead of 12")
```

Other standard CRDTs: a **PN-Counter** (increments and decrements: two G-Counters, value = P − N); a
**last-writer-wins register** (keep the value with the largest (timestamp, replica) pair: convergent,
though it drops concurrent writes by design); and the **OR-Set** (observed-remove set), in which each
add gets a unique tag and a remove deletes only the tags it has seen, so a concurrent add survives a
remove. Collaborative editors such as those built on the Automerge and Yjs libraries use sequence
CRDTs to let people edit the same document offline and merge later.

:::example Proving a merge is a valid CRDT merge
**Problem.** A **max-register** stores a number; `update(x)` sets it to `max(current, x)`, and merge
takes the maximum of two states. Show that merge is commutative, associative and idempotent, and check
on random cases that replicas receiving the same updates in different orders converge.

**Plan.** Use the properties of `max`, then confirm empirically with shuffled deliveries.

**Solution.**

1. Commutative: $\max(a, b) = \max(b, a)$.
2. Associative: $\max(a, \max(b, c)) = \max(\max(a, b), c)$, both equal the largest of the three.
3. Idempotent: $\max(a, a) = a$.
4. Updates only increase the state, so it moves upwards in the order.

```python run
import random
from functools import reduce

merge = max
rng = random.Random(0)
for trial in range(1000):
    a, b, c = (rng.randint(-50, 50) for _ in range(3))
    assert merge(a, b) == merge(b, a)
    assert merge(a, merge(b, c)) == merge(merge(a, b), c)
    assert merge(a, a) == a
    updates = [rng.randint(0, 100) for _ in range(6)]
    deliveries = [rng.sample(updates, len(updates)) + rng.choices(updates, k=3)  # shuffled, duplicated
                  for _ in range(3)]
    finals = [reduce(merge, d, 0) for d in deliveries]
    assert len(set(finals)) == 1
print("1000 random trials: all laws hold and all replicas converged")
```

**Check.** Every replica ends at the maximum of the updates, whatever the order or duplication. A
merge such as "add the two values" would fail idempotence ($a + a \ne a$), which is precisely why a
counter cannot simply add states and needs the per-replica entries of the G-Counter.
:::

## CAP, PACELC and choosing a model

The **CAP theorem** (conjectured by Eric Brewer in 2000, proved by Seth Gilbert and Nancy Lynch in
2002) states that a replicated system cannot be both **linearizable** (C) and **available** (A: every
request to a non-failed node gets a response) while the network is **partitioned** (P). The proof is
the history from the start of the lesson: during a partition, a node that cannot reach the others
must either answer from its possibly stale copy (giving up C) or refuse (giving up A). Partitions are
not optional, so the real choice is what to give up *when one happens*. Two cautions: CAP's "C" means
linearizability specifically, and its "A" means every node answers, which is stronger than "the service
is up".

Daniel Abadi's **PACELC** adds the everyday case: if there is a **P**artition, choose **A** or **C**;
**e**lse, choose between **L**atency and **C**onsistency. Even without failures, linearizability needs
coordination round trips, so systems trade consistency for speed all the time.

```text
          strict serializability
                  |
           linearizability            <- needs a majority: unavailable in a minority partition
                  |
         sequential consistency
                  |
          causal consistency           <- strongest that stays available in a partition
          /               \
  read-your-writes     monotonic reads ... (session guarantees)
                  |
        eventual consistency           <- CRDTs make it converge deterministically
```

| Need | Model |
|---|---|
| locks, leader election, unique constraints, bank balances | linearizable (consensus) |
| social feeds, comments, collaborative documents | causal plus session guarantees |
| counters, likes, shopping carts, presence | eventual with CRDTs |

:::warning Common mistakes
1. **Saying "consistent" without saying which model.** "Consistent" in ACID (invariants hold), in CAP
   (linearizable) and in "eventually consistent" are three different things.
2. **Assuming quorums are linearizable.** $R + W > N$ alone allows the "B reads new, then C reads old"
   history. Linearizable quorum reads need extra steps, such as having readers write back what they
   read before returning.
3. **Reading from followers in a consensus system and expecting linearizability.** Followers lag; so
   can a leader that has been partitioned away without knowing it.
4. **Treating sequential consistency as linearizability.** Sequential consistency allows a later read
   to return an older value, as long as each client's own order is respected.
5. **Writing a merge function that is not idempotent or commutative.** Adding states, appending lists
   or "keep mine" all break convergence under duplicated or reordered gossip. Test the three laws.
6. **Forgetting that CAP's availability is about every node.** A system that stays up by redirecting
   minority-side clients to the majority is choosing consistency, not availability, in CAP's sense.
:::

:::quiz Quick check
- q: "A write of 1 completes. Later, a read starts and returns the old value 0. Which models does this violate? Select all that apply."
  type: multi
  options: ["Linearizability", "Sequential consistency, if the reader is the client that wrote", "Sequential consistency, if the reader is a different client that never saw 1", "Eventual consistency"]
  answer: [A, B]
  solution: |
    1. A: linearizability respects real time; the write finished before the read began, so the read must see 1.
    2. B: if the same client wrote and then read, its own program order puts the write before the read, so sequential consistency requires 1 (this is also read-your-writes).
    3. C: a different client's read may be ordered before the write in sequential consistency, since real time is ignored across clients. Allowed.
    4. D: eventual consistency allows stale reads while replicas converge. Allowed.
- q: "Which merge functions make a valid state-based CRDT? Select all that apply."
  type: multi
  options: ["Set union", "Element-wise maximum of two vectors", "Sum of two integers", "Keep the state with the larger (timestamp, replica id)", "Concatenate two lists"]
  answer: [A, B, D]
  solution: |
    1. A: union is commutative, associative and idempotent: the G-Set.
    2. B: element-wise maximum has all three properties: the G-Counter and vector clocks.
    3. C: a + a ≠ a, so sum is not idempotent; a duplicated gossip message would double-count.
    4. D: picking the larger pair is a maximum under a total order: all three laws hold (the LWW register).
    5. E: concatenation is neither commutative nor idempotent.
- q: "During a partition, a node in the minority side receives a read for a key. Under CAP, what are its options?"
  options: ["Answer from its local copy, giving up linearizability", "Refuse to answer, giving up availability", "Either of the above, but not both linearizability and availability", "Forward the request to the majority side"]
  answer: C
  solution: |
    1. The node cannot reach the majority, so it cannot know whether newer writes exist.
    2. Answering locally may return stale data (not linearizable); refusing keeps linearizability but is not available.
    3. CAP says it cannot have both: **C**. D is impossible: the partition means it cannot reach the majority.
- q: "Which technique gives read-your-writes cheaply in a leader-follower system?"
  options: ["Vector clocks on every value", "The client remembers the version of its last write and reads only from replicas at least that new", "Two-phase commit on every read", "Making every write synchronous to all followers"]
  answer: B
  solution: |
    1. Read-your-writes concerns one session's own writes, so the session can carry a token: the version of its latest write.
    2. A replica that has applied that version can answer correctly; others are skipped or wait. This is **B**, and costs almost nothing.
    3. D would also work but makes every write slow. A and C are unnecessary machinery for this guarantee.
:::

## Exercises

:::exercise [easy] Which guarantee broke?
For each scenario, give the session guarantee it violates, using exactly one of `"read-your-writes"`,
`"monotonic-reads"`, `"monotonic-writes"`, `"writes-follow-reads"`.

1. You change your display name, reload, and see the old name.
2. A message thread shows 5 replies; you reload and see 3.
3. You set a document's title to "Draft", then to "Final"; another user's view ends with "Draft".
4. You read a question and post an answer; on another replica your answer is visible but the question
   is not.

```python starter
broken = {1: "", 2: "", 3: "", 4: ""}
```

```python tests
allowed = {"read-your-writes", "monotonic-reads", "monotonic-writes", "writes-follow-reads"}
assert all(v in allowed for v in broken.values()), "use the four allowed names"
assert broken[1] == "read-your-writes"
assert broken[2] == "monotonic-reads"
assert broken[3] == "monotonic-writes"
assert broken[4] == "writes-follow-reads"
```

:::solution
```python
broken = {1: "read-your-writes", 2: "monotonic-reads",
          3: "monotonic-writes", 4: "writes-follow-reads"}
```
1. Your own write is missing from your own read: read-your-writes.
2. Your second read is older than your first: monotonic reads.
3. Your two writes were applied out of order: monotonic writes.
4. Your write (the answer) was applied where the write it depended on (the question you had read) was
   not: writes-follow-reads, the session form of causal consistency.
:::
:::

:::exercise [easy] A grow-only counter
Implement `GCounter(n, i)` for replica `i` of `n`, with `increment(k=1)` (raise `ValueError` for
negative `k`), `value()` and `merge(other)` (in place). Also make `state()` return the list of counts.

```python starter
class GCounter:
    def __init__(self, n, i):
        pass

    def increment(self, k=1):
        pass

    def value(self):
        pass

    def merge(self, other):
        pass

    def state(self):
        pass
```

```python tests
a, b = GCounter(2, 0), GCounter(2, 1)
a.increment(); a.increment(3); b.increment(2)
assert a.value() == 4 and b.value() == 2
a.merge(b)
assert a.value() == 6 and a.state() == [4, 2]
a.merge(b); a.merge(a)
assert a.value() == 6, "merging again must not double-count"
b.merge(a)
assert b.state() == [4, 2]
try:
    a.increment(-1)
except ValueError:
    pass
else:
    raise AssertionError("a G-Counter cannot go down")
```

:::solution
```python
class GCounter:
    def __init__(self, n, i):
        self.i = i
        self.counts = [0] * n

    def increment(self, k=1):
        if k < 0:
            raise ValueError("G-Counter only grows")
        self.counts[self.i] += k

    def value(self):
        return sum(self.counts)

    def merge(self, other):
        self.counts = [max(a, b) for a, b in zip(self.counts, other.counts)]

    def state(self):
        return list(self.counts)
```
Each replica owns one entry, so entries never conflict: the maximum of two copies of entry $j$ is
simply the newer copy of replica $j$'s count. Merging is idempotent, which is why merging the same
state twice changes nothing. A negative increment would break the "only moves upwards" requirement:
a merge with an older state would undo it.
:::
:::

:::exercise [medium] A counter that can go down
Build `PNCounter(n, i)` from two G-Counter-style lists, `p` (increments) and `n_` (decrements), with
`increment(k=1)`, `decrement(k=1)`, `value()` and `merge(other)`. Then write
`converges(ops, orders)` that checks convergence: `ops` is a list of `(replica, "inc" or "dec", k)`
applied at the given replicas of a 3-replica system; afterwards, for each order in `orders` (a list of
replica indices), a fresh observer counter merges the replicas' final states in that order. Return
`True` if every observer gets the same value.

```python starter
class PNCounter:
    def __init__(self, n, i):
        pass

    def increment(self, k=1):
        pass

    def decrement(self, k=1):
        pass

    def value(self):
        pass

    def merge(self, other):
        pass

def converges(ops, orders):
    pass
```

```python tests
a, b = PNCounter(2, 0), PNCounter(2, 1)
a.increment(5); b.decrement(2); a.decrement(1)
a.merge(b); b.merge(a)
assert a.value() == 2 and b.value() == 2
b.merge(a); b.merge(b)
assert b.value() == 2, "idempotent"
ops = [(0, "inc", 3), (1, "dec", 1), (2, "inc", 4), (0, "dec", 2), (1, "inc", 1)]
assert converges(ops, [[0, 1, 2], [2, 1, 0], [1, 1, 0, 2, 2]])
assert PNCounter(3, 0).value() == 0
assert not converges([(0, "inc", 1)], [[0], [1]]), "an observer that missed replica 0 differs"
```

:::hint
The value is `sum(p) - sum(n_)`; merge takes the element-wise maximum of both lists separately. For
`converges`, build three replicas, apply the ops, then for each order create `PNCounter(3, 0)` as the
observer (it never updates itself) and merge.
:::

:::solution
```python
class PNCounter:
    def __init__(self, n, i):
        self.i = i
        self.p = [0] * n
        self.n_ = [0] * n

    def increment(self, k=1):
        self.p[self.i] += k

    def decrement(self, k=1):
        self.n_[self.i] += k

    def value(self):
        return sum(self.p) - sum(self.n_)

    def merge(self, other):
        self.p = [max(a, b) for a, b in zip(self.p, other.p)]
        self.n_ = [max(a, b) for a, b in zip(self.n_, other.n_)]

def converges(ops, orders):
    reps = [PNCounter(3, i) for i in range(3)]
    for r, kind, k in ops:
        (reps[r].increment if kind == "inc" else reps[r].decrement)(k)
    values = set()
    for order in orders:
        obs = PNCounter(3, 0)
        for r in order:
            obs.merge(reps[r])
        values.add(obs.value())
    return len(values) == 1
```
A single integer per replica cannot be merged by maximum once it can go down: the maximum would
ignore decrements. Splitting the history into two grow-only parts keeps every part monotonic, so the
max-merge stays correct, and the value is their difference. This "compose CRDTs from CRDTs" pattern
is how richer types are built.
:::
:::

:::exercise [medium] Sequential consistency by search
Each client's operations on a register (initially 0) are given in program order, with no timing
information: `history` is a dict from client to a list of `("w", v)` or `("r", v)`. Write
`sequential_order(history)` that returns a legal interleaving as a list of `(client, op)` pairs that
keeps each client's order, or `None` if the history is not sequentially consistent.

```python starter
def sequential_order(history):
    pass
```

```python tests
h = {"A": [("w", 1)], "B": [("r", 1)], "C": [("r", 0)]}
order = sequential_order(h)
assert order is not None and len(order) == 3
h2 = {"A": [("w", 1), ("w", 2)], "B": [("r", 2), ("r", 1)]}
assert sequential_order(h2) is None, "B cannot see 2 and then 1"
h3 = {"A": [("w", 1), ("r", 2)], "B": [("w", 2), ("r", 1)]}
assert sequential_order(h3) is None, "the classic store-buffer outcome is not sequentially consistent"
h4 = {"A": [("w", 1), ("r", 1)], "B": [("w", 2), ("r", 2)]}
o4 = sequential_order(h4)
assert o4 is not None
state = 0
for client, (kind, v) in o4:
    if kind == "w":
        state = v
    else:
        assert v == state, "every read in your order must return the latest write"
```

:::hint
Recursive search with a position per client: at each step try every client whose next operation is
legal in the current state (a read must match the state), advance that client, recurse, and undo on
failure.
:::

:::solution
```python
def sequential_order(history):
    clients = list(history)

    def search(pos, state, order):
        if all(pos[c] == len(history[c]) for c in clients):
            return order
        for c in clients:
            if pos[c] == len(history[c]):
                continue
            kind, v = history[c][pos[c]]
            if kind == "r" and v != state:
                continue
            pos[c] += 1
            found = search(pos, v if kind == "w" else state, order + [(c, (kind, v))])
            pos[c] -= 1
            if found is not None:
                return found
        return None

    return search({c: 0 for c in clients}, 0, [])
```
The search explores only interleavings that respect each client's program order, which is exactly
the definition. History `h3` is a single-register cousin of the "store buffer" litmus test used for
multiprocessor memory models. A's read of 2 must come after A's own write and needs B's write to be
the latest, so the order must contain w1 then w2 then A's read. B's read of 1 likewise needs w2 then
w1 then B's read. The two writes cannot each come after the other, so no interleaving works. Real
x86 processors can produce the two-variable version of this outcome, because each core's store buffer
lets its read overtake its own earlier write; that is why they are not sequentially consistent
without fence instructions.
:::
:::

:::exercise [hard] A linearizability checker for compare-and-set
Extend the checker to a register with three operations: `("w", v)` writes `v`; `("r", v)` reads and
returned `v`; `("cas", (expected, new), ok)` compares the register with `expected`, and if equal sets
it to `new`, returning `ok=True`, otherwise leaves it and returns `ok=False`. Each history entry is
`(label, op, arg, result, start, end)` where `result` is `None` for writes, the value for reads and the
boolean for CAS (for reads, `arg` is `None`). Write `linearizable_cas(history, initial=0)` returning a
legal real-time-respecting order of labels, or `None`.

```python starter
def linearizable_cas(history, initial=0):
    pass
```

```python tests
h = [("A cas 0->1 ok", "cas", (0, 1), True, 0, 5),
     ("B cas 0->2 ok", "cas", (0, 2), True, 1, 6)]
assert linearizable_cas(h) is None, "two overlapping CAS(0, x) cannot both succeed"
h = [("A cas 0->1 ok", "cas", (0, 1), True, 0, 5),
     ("B cas 0->2 no", "cas", (0, 2), False, 1, 6),
     ("C read 1", "r", None, 1, 7, 9)]
assert linearizable_cas(h) == ["A cas 0->1 ok", "B cas 0->2 no", "C read 1"]
h = [("A write 5", "w", 5, None, 0, 2),
     ("B cas 5->6 ok", "cas", (5, 6), True, 3, 4),
     ("C read 5", "r", None, 5, 5, 6)]
assert linearizable_cas(h) is None, "C started after B's successful CAS finished"
h = [("A write 5", "w", 5, None, 0, 2),
     ("B cas 5->6 ok", "cas", (5, 6), True, 3, 8),
     ("C read 5", "r", None, 5, 5, 6)]
assert linearizable_cas(h) is not None, "now C overlaps B and may go first"
h = [("A cas 0->1 no", "cas", (0, 1), False, 0, 1)]
assert linearizable_cas(h) is None, "CAS on the initial value 0 must succeed"
assert linearizable_cas([]) == []
```

:::hint
Keep the search from the lesson. Write a helper `step(state, op, arg, result)` returning the new state,
or a sentinel (for example a unique `object()`) if the operation's recorded result is impossible in
that state.
:::

:::solution
```python
def linearizable_cas(history, initial=0):
    BAD = object()

    def step(state, op, arg, result):
        if op == "w":
            return arg
        if op == "r":
            return state if result == state else BAD
        expected, new = arg
        if state == expected:
            return new if result is True else BAD
        return state if result is False else BAD

    def search(remaining, state, order):
        if not remaining:
            return order
        for e in remaining:
            if any(p[5] < e[4] for p in remaining if p is not e):
                continue
            nxt = step(state, e[1], e[2], e[3])
            if nxt is BAD:
                continue
            found = search([p for p in remaining if p is not e], nxt, order + [e[0]])
            if found is not None:
                return found
        return None

    return search(list(history), initial, [])
```
Compare-and-set is why linearizability matters: two clients racing to claim a lock with
`cas(free, me)` must not both succeed, and the first test shows the checker catching exactly that. The
search is the same as before; only the sequential specification (`step`) changed. Separating "search
over orders" from "the object's specification" is how real checkers such as Porcupine and Knossos are
built: you supply a model of the object, and they do the search.
:::
:::

:::exercise [hard] An observed-remove set
Implement a state-based OR-Set. `ORSet(replica)` has `add(x)`, which tags the element with a unique
tag `(replica, counter)`; `remove(x)`, which moves every tag of `x` that this replica currently sees
into a set of removed tags (tombstones); `contains(x)`; `elements()` (a sorted list); and
`merge(other)`, which takes the union of both add-tag sets and both tombstone sets. An element is
present if it has some add tag that is not a tombstone. Store adds as a set of `(element, tag)` pairs.

```python starter
class ORSet:
    def __init__(self, replica):
        pass

    def add(self, x):
        pass

    def remove(self, x):
        pass

    def contains(self, x):
        pass

    def elements(self):
        pass

    def merge(self, other):
        pass
```

```python tests
a, b = ORSet("a"), ORSet("b")
a.add("milk"); a.add("eggs")
b.merge(a)
assert b.elements() == ["eggs", "milk"]
# Concurrently: a removes milk while b adds milk again.
a.remove("milk")
b.add("milk")
a.merge(b); b.merge(a)
assert a.contains("milk") and b.contains("milk"), "the concurrent add wins over the remove"
assert a.elements() == b.elements() == ["eggs", "milk"]
# A remove that has seen every add really removes.
a.remove("milk")
b.merge(a)
assert not b.contains("milk") and b.elements() == ["eggs"]
# Merge laws on states.
c = ORSet("c"); c.add("x")
d = ORSet("d"); d.add("y"); d.remove("y")
c1 = ORSet("c"); c1.merge(c); c1.merge(d)
d1 = ORSet("d"); d1.merge(d); d1.merge(c)
assert c1.elements() == d1.elements() == ["x"]
c1.merge(c1)
assert c1.elements() == ["x"]
```

:::hint
State: `self.adds` (set of `(x, tag)`), `self.removed` (set of tags), `self.counter`. In `remove`,
collect the tags of `x` from `self.adds` and add them to `self.removed`. `contains` checks for an
`(x, tag)` in `adds` with `tag not in removed`.
:::

:::solution
```python
class ORSet:
    def __init__(self, replica):
        self.replica = replica
        self.counter = 0
        self.adds = set()          # (element, tag)
        self.removed = set()       # tags that have been removed

    def add(self, x):
        self.counter += 1
        self.adds.add((x, (self.replica, self.counter)))

    def remove(self, x):
        self.removed |= {tag for (e, tag) in self.adds if e == x}

    def contains(self, x):
        return any(e == x and tag not in self.removed for (e, tag) in self.adds)

    def elements(self):
        return sorted({e for (e, tag) in self.adds if tag not in self.removed})

    def merge(self, other):
        self.adds |= other.adds
        self.removed |= other.removed
```
Because removes delete only the tags they have *observed*, an add that the remover had not seen (a
concurrent add, with a fresh tag) survives the merge: "add wins". Both parts of the state are
grow-only sets merged by union, so merge is commutative, associative and idempotent, and replicas
converge. The cost is that tombstones accumulate for ever; production systems garbage-collect them
once every replica is known to have seen them, which needs some coordination after all.
:::
:::

:::summary
- A **consistency model** is a promise about which **histories** (operations with invocation and
  response times and results) a replicated system may produce.
- **Linearizability**: there is an order of operations that respects real time and the object's
  sequential rules, as if one copy existed and each operation took effect at an instant while the
  client waited. Check small histories by backtracking search over orders.
- **Sequential consistency** keeps each client's program order but not real time across clients;
  **causal consistency** orders only causally related operations; **session guarantees**
  (read-your-writes, monotonic reads, monotonic writes, writes-follow-reads) fix what users notice and
  are cheap with version tokens.
- **Eventual consistency** only promises convergence; **CRDTs** guarantee it with merges that are
  commutative, associative and idempotent (G-Counter, PN-Counter, LWW register, OR-Set).
- **CAP**: during a partition, choose linearizability or availability. **PACELC**: otherwise, choose
  latency or consistency. Pick the weakest model that keeps your application correct.
:::
