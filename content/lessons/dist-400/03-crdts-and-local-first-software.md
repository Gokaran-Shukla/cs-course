---
title: "CRDTs and local-first software"
minutes: 120
objectives:
  - "Define state-based CRDTs as join-semilattices and prove the strong eventual consistency theorem"
  - "Check the semilattice laws and convergence of a merge function by exhaustive search on small state spaces"
  - "Design counters, registers and sets (PN-Counter, LWW-Register, OR-Set) and explain their semantics under concurrency"
  - "Explain operation-based and delta-state CRDTs and why operation-based ones need causal delivery"
  - "Implement the RGA sequence CRDT, and decide by search whether an invariant can be kept without coordination"
---

You are editing a shared document on a train. The tunnel cuts your connection for twenty minutes; you
keep typing. Your colleague, in an office, edits the same paragraph. When you come out of the tunnel
your laptop and the server exchange changes, and both copies must end up identical, with both of your
edits in a sensible place, without asking either of you to resolve a conflict and without a central
server deciding. Consensus (dist-301) is useless here: it needs a majority, and in the tunnel you are a
minority of one. **Conflict-free replicated data types** (CRDTs) solve exactly this problem. dist-301
introduced the G-Counter; this lesson builds the theory that makes CRDTs correct, the techniques for
designing new ones, the sequence CRDTs behind collaborative editors, and the limit of the whole idea:
which guarantees fundamentally need coordination.

## Strong eventual consistency as a theorem

The CAP proof (lesson 1) says an always-available replica must sometimes accept updates it cannot
coordinate. **Eventual consistency** promises only that replicas converge if updates stop, and says
nothing about *how*. CRDTs give a stronger, checkable promise.

:::definition Strong eventual consistency (SEC)
A replicated object is **strongly eventually consistent** if (1) every update delivered to a correct
replica is eventually delivered to all correct replicas (**eventual delivery**), and (2) any two
replicas that have delivered the same set of updates are in equal states (**strong convergence**),
with no rollback and no conflict resolution by consensus.
:::

The mathematical structure that makes SEC work is a semilattice.

:::definition Join-semilattice
A **partial order** $\le$ on a set $S$ is reflexive, antisymmetric and transitive. The **join** (least
upper bound) $a \sqcup b$ is the smallest element that is $\ge a$ and $\ge b$. $(S, \le)$ is a
**join-semilattice** if every pair has a join. Equivalently, a binary operation $\sqcup$ is the join of
some semilattice iff it is
$$\text{commutative: } a \sqcup b = b \sqcup a, \quad
\text{associative: } a \sqcup (b \sqcup c) = (a \sqcup b) \sqcup c, \quad
\text{idempotent: } a \sqcup a = a,$$
and then $a \le b \iff a \sqcup b = b$.
:::

A **state-based CRDT** (also called a convergent replicated data type, CvRDT) is: a set of states $S$
forming a join-semilattice, an initial state $s_0$, query functions, **update** functions that are
**inflationary** ($u(s) \ge s$), and **merge** $= \sqcup$. Replicas apply updates locally and
occasionally send their whole state to others, who merge it.

:::theorem SEC for state-based CRDTs (Shapiro, Preguiça, Baquero and Zawirski, 2011)
If states form a join-semilattice, merge is the join and every update is inflationary, then replicas
whose causal histories contain the same updates are in the same state. With eventual delivery, the
object is strongly eventually consistent.
:::

:::proof
For each update event $e$ let $x_e$ be the state its origin replica had immediately after applying it.
The **causal history** $H(r)$ of a replica's current state is the set of update events that reached it,
directly or through merges. We show by induction on the replica's steps that its state is
$$s = s_0 \sqcup \bigsqcup_{e \in H(r)} x_e.$$
Initially $H = \varnothing$ and $s = s_0$. On a local update $e$ the new state is
$x_e = u(s) \ge s$, so $x_e = s \sqcup x_e = s_0 \sqcup \bigsqcup_{H} x \sqcup x_e$, and $e$ joins the
history. On a merge with a state $s'$ of history $H'$, the new state is $s \sqcup s'$, which by
associativity, commutativity and idempotence equals $s_0 \sqcup \bigsqcup_{e \in H \cup H'} x_e$: the
order and multiplicity of joins do not matter, and repeated updates count once. So the state is a
function of the *set* $H(r)$ alone, and equal histories give equal states. $\square$
:::

Read the proof backwards and you get the design rules. **Commutativity** makes the order of merges
irrelevant. **Associativity** makes the grouping irrelevant (gossip can go along any tree).
**Idempotence** makes duplicates harmless, so a network that re-sends states is fine.
**Inflation** guarantees a local update is never undone by a merge with an older state.

## Checking the laws by search

On a finite slice of the state space you can test all three laws exhaustively. Here is a checker,
applied to the G-Counter's element-wise maximum and to two merges that look reasonable and are not.

```python run
from itertools import product

def check_semilattice(states, merge):
    """Return None if merge is commutative, associative and idempotent on `states`,
    otherwise the first counterexample found."""
    for a in states:
        if merge(a, a) != a:
            return ("idempotence fails", a)
        for b in states:
            if merge(a, b) != merge(b, a):
                return ("commutativity fails", a, b)
            for c in states:
                if merge(a, merge(b, c)) != merge(merge(a, b), c):
                    return ("associativity fails", a, b, c)
    return None

states = list(product(range(3), repeat=2))           # G-Counter with 2 replicas, entries 0..2
merges = {
    "element-wise max": lambda a, b: tuple(map(max, a, b)),
    "element-wise sum": lambda a, b: tuple(x + y for x, y in zip(a, b)),
    "rounded average": lambda a, b: tuple((x + y) // 2 for x, y in zip(a, b)),
}
for name, m in merges.items():
    print(f"{name:17}: {check_semilattice(states, m) or 'a semilattice join'}")
```

Summing counts is the classic bug: merging the same state twice doubles it, so a re-sent message
corrupts the counter. Averaging is commutative and idempotent but not associative, so the result
depends on who gossips with whom first.

The laws are necessary; convergence is what we actually want. We can test it directly: give three
replicas some local updates, then try *every* order in which a fourth replica could receive their
states, with duplicates, and check that it always ends in the same state.

```python run
from itertools import permutations

def gmerge(a, b):
    return tuple(map(max, a, b))

def all_delivery_results(replica_states, merge, init):
    results = set()
    for order in permutations(replica_states + replica_states[:1]):   # include a duplicate
        s = init
        for x in order:
            s = merge(s, x)
        results.add(s)
    return results

r0 = (2, 0, 1)        # replica 0: two local increments, and it has merged one of replica 2's
r1 = (0, 1, 0)        # replica 1: one local increment
r2 = (1, 0, 3)        # replica 2: three local increments, and it has seen one of replica 0's
print("G-Counter outcomes:", all_delivery_results([r0, r1, r2], gmerge, (0, 0, 0)))
add = lambda a, b: tuple(x + y for x, y in zip(a, b))
print("sum-merge outcomes:", all_delivery_results([r0, r1, r2], add, (0, 0, 0)))
```

The G-Counter always reaches `(2, 1, 3)`, value 6. The summing merge reaches `(5, 1, 5)`: every
update that arrives twice, through the duplicate delivery or through an earlier merge, is counted
twice. In this lesson's exercises you will use exactly this "check every order"
technique, the CRDT version of model checking.

:::example Is last-writer-wins a CRDT?
**Problem.** A **last-writer-wins register** (LWW-Register) stores a value with a timestamp; merge keeps
the pair with the larger timestamp. Is this a CRDT? What goes wrong if two replicas write with the same
timestamp, and how is it fixed?

**Plan.** Model a state as `(timestamp, value)` and check the laws by search, first with merge comparing
timestamps only, then with a total order on `(timestamp, replica id)`.

**Solution.**

1. Merge by timestamp only, keeping the left argument on ties. With `a = (1, "x")` and
   `b = (1, "y")`, `merge(a, b) = a` but `merge(b, a) = b`: commutativity fails, and two replicas
   that exchange states end up holding different values for ever.
2. Fix: make timestamps unique and totally ordered by attaching the writer's replica id, and compare
   `(timestamp, replica)` pairs. Then merge is `max` on a total order, which is a semilattice join.

```python run
from itertools import product

def check(states, merge):
    for a, b, c in product(states, repeat=3):
        if merge(a, a) != a or merge(a, b) != merge(b, a) or \
           merge(a, merge(b, c)) != merge(merge(a, b), c):
            return (a, b, c)
    return None

ts_only = lambda a, b: a if a[0] >= b[0] else b
states1 = [(t, v) for t in range(3) for v in "xy"]
print("timestamp only    :", check(states1, ts_only))

with_id = lambda a, b: max(a, b)                     # compare (timestamp, replica, value)
states2 = [(t, r, f"{'xy'[r]}{t}") for t in range(3) for r in range(2)]
print("(timestamp, id)   :", check(states2, with_id))
```

**Check.** The first merge fails on a tie; the second passes every triple. LWW is a CRDT, but its
*semantics* are lossy: of two concurrent writes, one silently disappears. That is acceptable for a
profile picture and terrible for a shopping cart, which leads to richer designs.
:::

## A design toolkit: counters, registers and sets

Designing a CRDT means choosing what concurrent updates *should* mean, then finding a semilattice that
implements it. The standard catalogue:

| Type | State | Merge | Concurrency semantics |
|---|---|---|---|
| **G-Counter** | vector of per-replica counts | element-wise max | increments add up |
| **PN-Counter** | two G-Counters $P, N$; value $\sum P - \sum N$ | merge each | increments and decrements add up |
| **LWW-Register** | (timestamp, replica, value) | max | latest write wins, others lost |
| **MV-Register** | set of (version vector, value) | keep maximal elements | concurrent writes all kept; reader resolves |
| **G-Set** | set | union | add only |
| **2P-Set** | added set $A$, removed set $R$; member if in $A \setminus R$ | union both | remove is final: no re-add |
| **OR-Set** | set of (element, unique tag) and set of removed tags | union both | **add wins** over a concurrent remove |

The **observed-remove set** (OR-Set) is the workhorse. Every add creates a fresh unique **tag**.
A remove deletes only the tags it has **observed** at its replica. An add concurrent with a remove has
a tag the remove never saw, so the element survives: **add wins**. Compare it with the 2P-Set on a
shopping cart.

```python run
import uuid

class TwoPSet:
    def __init__(self):
        self.A, self.R = set(), set()
    def add(self, x): self.A.add(x)
    def remove(self, x): self.R.add(x)
    def merge(self, o): self.A |= o.A; self.R |= o.R
    def value(self): return self.A - self.R

class ORSet:
    def __init__(self, rid):
        self.rid, self.n = rid, 0
        self.adds, self.removed = set(), set()          # (element, tag) pairs, removed tags
    def add(self, x):
        self.n += 1
        self.adds.add((x, (self.rid, self.n)))           # unique tag: (replica, counter)
    def remove(self, x):
        self.removed |= {t for (e, t) in self.adds if e == x}   # only tags observed here
    def merge(self, o):
        self.adds |= o.adds; self.removed |= o.removed
    def value(self):
        return {e for (e, t) in self.adds if t not in self.removed}

for cls in (TwoPSet, ORSet):
    phone = cls("phone") if cls is ORSet else cls()
    laptop = cls("laptop") if cls is ORSet else cls()
    phone.add("milk"); laptop.merge(phone)               # both see milk
    phone.remove("milk")                                  # you remove it on the phone...
    laptop.add("milk")                                    # ...while your partner adds it again
    phone.merge(laptop); laptop.merge(phone)
    print(f"{cls.__name__:7}: phone {sorted(phone.value())}, laptop {sorted(laptop.value())}")
```

Both converge, as the theorem promises, but to different answers. The 2P-Set has lost your partner's
re-add for ever (and no later add can bring milk back). The OR-Set keeps it, which is what a shopping
cart should do. *Convergence is guaranteed by the lattice; meaning is your design choice.*

Two costs are visible in this code. The OR-Set's `removed` set grows without bound: these are
**tombstones**, and collecting them needs to know that every replica has seen the removal, which is
a coordination problem in disguise. And every merge ships whole states, which for a large set is
wasteful. The next section addresses the second.

## Operation-based and delta-state CRDTs

An **operation-based CRDT** (commutative replicated data type, CmRDT) broadcasts *operations* instead
of states. Each operation has a **prepare** step at its origin (which may read local state, for example
to collect the observed tags of a remove) and an **effect** step applied at every replica. Correctness
needs:

* **reliable causal delivery**: every operation is delivered exactly once to every replica, after all
  operations that causally precede it (dist-301, lesson 2), and
* **commutativity of concurrent effects**: effects of operations not related by happens-before
  commute.

Delivery exactly once matters because effects are usually not idempotent (an increment applied twice
counts twice). Causal order matters because the effect of a later operation may refer to an earlier one,
as when a remove names tags created by an add. If the network breaks causality, convergence breaks:

```python run
def apply(state, op):
    kind, elem, tags = op
    adds, removed = state
    if kind == "add":
        return adds | {(elem, t) for t in tags}, removed
    return adds - {(elem, t) for t in tags}, removed | set(tags)   # remove deletes observed tags

def value(state):
    return {e for e, t in state[0]}

add_op = ("add", "milk", ("t1",))
rem_op = ("remove", "milk", ("t1",))                  # prepared at a replica that had seen add_op

causal = apply(apply((set(), set()), add_op), rem_op)
print("causal order     :", value(causal))
# A naive remove that only deletes current pairs, applied before its add arrives:
def naive_apply(state, op):
    kind, elem, tags = op
    adds, _ = state
    if kind == "add":
        return adds | {(elem, t) for t in tags}, set()
    return adds - {(elem, t) for t in tags}, set()
reordered = naive_apply(naive_apply((set(), set()), rem_op), add_op)
print("reordered, naive :", value(reordered))
reordered_ok = apply(apply((set(), set()), rem_op), add_op)
adds, removed = reordered_ok
print("reordered, remembering removed tags:", {e for e, t in adds if t not in removed})
```

The naive version resurrects "milk" when the remove overtakes its add. Remembering removed tags fixes
this particular race, but in general op-based designs simply require causal delivery from the
messaging layer, which is why op-based systems carry version vectors on every message.

**Delta-state CRDTs** (Almeida, Shoker and Baquero, 2015) combine the two: an update produces a small
**delta**, a state that is itself an element of the lattice ($\delta \le$ the new state), and replicas
send deltas instead of whole states. Because deltas are lattice elements, they can be merged, batched,
duplicated and reordered freely, so they need no causal delivery, yet they cost about as much bandwidth
as operations. Automerge and many production key-value stores with CRDT types (Riak was an early
example) use ideas from all three families.

## Sequences: collaborative text with RGA

Text is the hardest common case: a sequence where users insert and delete characters concurrently at
arbitrary positions. Positions shift under concurrent edits, so "insert at index 5" means different
things at different replicas. Sequence CRDTs give every character a **unique identifier** and express
insertions relative to identifiers, not indices.

The **Replicated Growable Array** (RGA, Roh, Jeon, Kim and Lee, 2011) works as follows.

* Each character gets an id $(c, r)$: a Lamport counter $c$ (one more than the largest counter the
  replica has seen) and the replica id $r$. Ids are totally ordered, compared as pairs.
* An insert is `ins(ref, id, ch)`: put `ch` immediately after the character `ref` (or at the start if
  `ref` is `None`).
* A delete marks an id as a tombstone; the character stays in the structure but is not shown.
* **Ordering rule**: all characters inserted after the same `ref` are placed in *decreasing* order of
  id, each followed by its own descendants. Equivalently, the document is a tree where each character's
  children are the characters inserted right after it, and the text is a depth-first traversal that
  visits children from largest id to smallest.

Because a later insert after `ref` has a larger counter than anything its author had seen after `ref`,
it lands right after `ref`, exactly where the user typed it. Concurrent inserts at the same place are
ordered by id, the same way at every replica. Since the result depends only on the *set* of operations
(given that each insert arrives after its reference), all causal delivery orders converge. Let us
check that claim by brute force.

```python run
from itertools import permutations

def rga_text(ops):
    children, deleted = {}, set()
    for op in ops:
        if op[0] == "ins":
            _, ref, oid, ch = op
            children.setdefault(ref, []).append((oid, ch))
        else:
            deleted.add(op[1])
    out = []
    def walk(ref):
        for oid, ch in sorted(children.get(ref, []), reverse=True):
            if oid not in deleted:
                out.append(ch)
            walk(oid)
    walk(None)
    return "".join(out)

def causal_orders(ops):
    """All permutations in which every op comes after the op it refers to."""
    for perm in permutations(ops):
        seen, ok = set(), True
        for op in perm:
            ref = op[1]
            if ref is not None and ref not in seen:
                ok = False
                break
            if op[0] == "ins":
                seen.add(op[2])
        if ok:
            yield perm

# Alice (replica "a") and Bob ("b") both start from the text "ab" written by Alice.
base = [("ins", None, (1, "a"), "a"), ("ins", (1, "a"), (2, "a"), "b")]
alice = [("ins", (1, "a"), (3, "a"), "X"), ("ins", (3, "a"), (4, "a"), "Y")]   # types "XY" after 'a'
bob = [("ins", (1, "a"), (3, "b"), "1"), ("ins", (3, "b"), (4, "b"), "2"),     # types "12" after 'a'
       ("del", (2, "a"))]                                                       # and deletes 'b'
ops = base + alice + bob
outcomes = {rga_text(p) for p in causal_orders(ops)}
print("number of causal delivery orders checked:", sum(1 for _ in causal_orders(ops)))
print("distinct final texts:", outcomes)
```

Ninety delivery orders, one result: `a12XY`. Bob's run `12` and Alice's run `XY` stay intact
because each later character hangs off the previous one in the same run. Some older sequence CRDTs
(Logoot and LSEQ, which use dense fractional positions) can **interleave** such concurrent runs
character by character, producing gibberish like `a1X2Y`; Kleppmann, Gomes, Mulligan and Beresford
studied these anomalies in 2019, and the Fugue algorithm (Weidner and Kleppmann, 2023) is designed to
minimise them. Production libraries (Automerge, Yjs) use RGA-like or YATA-like list CRDTs with heavy
optimisation: run-length encoding of ids, compact binary formats and tombstone compaction.

:::example Shopping lists with conflicting quantities
**Problem.** A local-first shopping app stores, for each item, a quantity. Two family members, offline,
change the quantity of eggs from 6: one to 12, the other to 10. Compare three designs: an LWW-Register
per item, a PN-Counter per item (changes are increments and decrements), and a multi-value register.

**Plan.** Simulate each design from the same starting state with the two concurrent changes, merge,
and look at the result.

**Solution.**

1. **LWW-Register**: the later timestamp wins: 12 or 10, and the other change is silently lost.
2. **PN-Counter**: the first person's change is $+6$, the second's $+4$; merged value
   $6 + 6 + 4 = 16$. Both intentions count, and the sum is probably wrong ("buy 12" did not mean
   "buy 6 more on top of whatever others add").
3. **MV-Register**: keep both concurrent values, $\{12, 10\}$, and let the app show "12 or 10?". No
   intention is lost and no wrong number is invented, at the price of asking the user.

```python run
def lww(a, b): return max(a, b)                          # (timestamp, replica, value)
start = 6
x = lww((5, "mum", 12), (5, "dad", 10))
print("LWW-Register :", x[2], "(the other write is lost)")

P = {"mum": 6, "dad": 4}                                 # increments as a G-Counter of deltas
print("PN-Counter   :", start + sum(P.values()), "(both deltas applied)")

def mv_merge(a, b):
    """Keep values whose version vector is not dominated by another's."""
    allv = a | b
    def dominated(v1, v2):
        return v1 != v2 and all(v1.get(k, 0) <= v2.get(k, 0) for k in set(v1) | set(v2))
    return {(tuple(sorted(vv.items())), val) for vv, val in
            ((dict(t), val) for t, val in allv)
            if not any(dominated(vv, dict(t2)) for t2, _ in allv)}
mum = {(tuple(sorted({"mum": 1}.items())), 12)}
dad = {(tuple(sorted({"dad": 1}.items())), 10)}
print("MV-Register  :", sorted(v for _, v in mv_merge(mum, dad)), "(concurrent values kept)")
```

**Check.** All three converge. Which is *right* depends on what "set the quantity" means to users,
which is why CRDT design starts from semantics, not from code.
:::

## Local-first software, and what CRDTs cannot do

In 2019 Martin Kleppmann, Adam Wiggins, Peter van Hardenberg and Mark McGranaghan proposed
**local-first software**: applications where the primary copy of the data lives on the user's own
devices, synchronised through CRDTs, with servers as optional helpers. Their seven ideals are fast
(no network round trip for any edit), multi-device, offline, collaborative, long-lived (data outlives
the vendor), private (end-to-end encryption is easy when servers only relay) and user-controlled.
CRDTs are the enabling technology: they let any device accept any edit immediately, which is the
"AP" corner of CAP.

What they cannot do is maintain every invariant. Peter Bailis and colleagues formalised this in 2014
as **invariant confluence** (I-confluence): an invariant can be preserved without coordination iff,
whenever two states each satisfy it and are reachable by diverging from a common state, their merge
also satisfies it. "Each item appears once in the set" is I-confluent. "The account balance is never
negative" is not: two replicas each withdraw 70 from 100, each locally fine, and their merge is $-40$.
Such invariants need consensus, a reservation (escrow) scheme, or giving up the invariant. The last
exercise asks you to check I-confluence by search.

:::warning Common mistakes
1. **A merge that is not idempotent.** Summing, appending or counting in merge breaks as soon as a
   state is delivered twice. Test merge with `merge(a, a) == a` on every state.
2. **Ties in LWW.** Comparing timestamps alone makes merge non-commutative when two writes share a
   timestamp. Always break ties with a replica id.
3. **Using wall-clock time for LWW and expecting "latest" to mean latest.** Clocks drift (dist-301,
   lesson 2); a replica with a fast clock wins every conflict. Use hybrid logical clocks or accept the
   arbitrariness.
4. **Op-based CRDTs over a network without causal, exactly-once delivery.** Removes overtake adds and
   duplicates double-count.
5. **Forgetting tombstones.** Deleted elements of OR-Sets and sequences remain as metadata; without
   a garbage-collection protocol, documents grow for ever.
6. **Expecting convergence to mean correctness.** A 2P-Set converges and still loses a re-add. Design
   the semantics, then prove convergence, then test both.
:::

:::quiz Quick check
- q: "Which properties must a state-based CRDT's merge have? Select all that apply."
  type: multi
  options: ["Commutative", "Associative", "Idempotent", "Invertible (every merge can be undone)"]
  answer: [A, B, C]
  solution: |
    1. Commutativity, associativity and idempotence make merge the join of a semilattice, so the state depends only on the set of updates seen.
    2. D is not required, and in fact a join cannot be undone: merging is designed to be monotonic.
- q: "Two replicas of an OR-Set: replica 1 removes x (having observed tag t1) while replica 2 concurrently adds x with a new tag t2. After merging, is x in the set?"
  options: ["Yes, because t2 was never observed by the remove", "No, because remove wins", "Only at replica 2", "It depends on which merge happens first"]
  answer: A
  solution: |
    1. The remove deletes only the tags its replica had observed, here t1.
    2. The concurrent add created t2, which is not removed, so x is present after merging: add wins.
    3. C and D contradict strong convergence: both replicas reach the same state in any merge order.
- q: "Why do operation-based CRDTs usually need causal delivery while state-based ones do not?"
  options: ["An operation's effect may refer to earlier operations and is usually not idempotent", "Operations are larger than states", "State-based CRDTs use consensus", "Operation-based CRDTs cannot be commutative"]
  answer: A
  solution: |
    1. A remove may name tags created by an add; applied before that add, it does nothing and the add later resurrects the element.
    2. Effects like increment are not idempotent, so each operation must be delivered exactly once.
    3. A state already contains its whole causal history, so merging states needs no ordering. B is usually false; C and D are wrong.
- q: "Which invariant can be preserved by a CRDT without any coordination?"
  options: ["A set contains every element at most once", "A bank balance never goes below zero", "At most 10 seats are booked", "A username is unique across all accounts created concurrently"]
  answer: A
  solution: |
    1. A set union never duplicates an element, so merging two valid states stays valid: the invariant is I-confluent.
    2. B and C fail: two replicas can each stay within the limit and together exceed it.
    3. D fails: two replicas can each create the same username.
:::

## Exercises

:::exercise [easy] A max register
Write `merge(a, b)` for a **max register** whose state is an integer and whose value is the largest
integer ever written. Then write `is_semilattice(states, merge)` returning `True` if merge is
commutative, associative and idempotent on all of `states`.

```python starter
def merge(a, b):
    pass

def is_semilattice(states, merge):
    pass
```

```python tests
assert merge(3, 5) == 5 and merge(5, 3) == 5 and merge(4, 4) == 4
assert is_semilattice(range(6), merge)
assert not is_semilattice(range(4), lambda a, b: a + b)
assert not is_semilattice(range(4), lambda a, b: a), "keep-left is not commutative"
assert not is_semilattice(range(8), lambda a, b: (a + b + 1) // 2), "rounded average"
```

:::solution
```python
from itertools import product

def merge(a, b):
    return max(a, b)

def is_semilattice(states, merge):
    states = list(states)
    for a in states:
        if merge(a, a) != a:
            return False
    for a, b in product(states, repeat=2):
        if merge(a, b) != merge(b, a):
            return False
    for a, b, c in product(states, repeat=3):
        if merge(a, merge(b, c)) != merge(merge(a, b), c):
            return False
    return True
```
`max` on a total order is the simplest join. The checker tests each law on every combination, which is
cheap for small state spaces and catches the classic wrong merges: sums (not idempotent), keep-left
(not commutative) and averages (not associative).
:::
:::

:::exercise [easy] A PN-Counter
Implement a PN-Counter for `n` replicas: `PNCounter(n, i)` is replica `i`, with `increment()`,
`decrement()`, `value()` and `merge(other)` (in place).

```python starter
class PNCounter:
    def __init__(self, n, i):
        pass
    def increment(self):
        pass
    def decrement(self):
        pass
    def value(self):
        pass
    def merge(self, other):
        pass
```

```python tests
a, b, c = PNCounter(3, 0), PNCounter(3, 1), PNCounter(3, 2)
a.increment(); a.increment(); b.decrement(); c.increment(); c.decrement(); c.decrement()
a.merge(b); a.merge(b)            # a duplicate delivery must do no harm
b.merge(c); b.merge(a); c.merge(b); a.merge(c)
assert a.value() == b.value() == c.value() == 0, (a.value(), b.value(), c.value())
d = PNCounter(2, 0)
d.decrement()
assert d.value() == -1
d.increment(); d.increment()
assert d.value() == 1
```

:::solution
```python
class PNCounter:
    def __init__(self, n, i):
        self.i = i
        self.P = [0] * n
        self.N = [0] * n
    def increment(self):
        self.P[self.i] += 1
    def decrement(self):
        self.N[self.i] += 1
    def value(self):
        return sum(self.P) - sum(self.N)
    def merge(self, other):
        self.P = [max(x, y) for x, y in zip(self.P, other.P)]
        self.N = [max(x, y) for x, y in zip(self.N, other.N)]
```
A single vector with decrements would break inflation: a decremented entry would look *older* and be
overwritten by the max. Splitting into two grow-only counters keeps every update inflationary; the
product of two semilattices, merged component-wise, is again a semilattice.
:::
:::

:::exercise [medium] An LWW-Register that converges in every order
Implement `LWWRegister(replica)` with `set(value, timestamp)`, `get()` and `merge(other)`. Break
timestamp ties by replica name (larger name wins). The tests deliver states in every order, with
duplicates, and require identical results.

```python starter
class LWWRegister:
    def __init__(self, replica):
        pass
    def set(self, value, timestamp):
        pass
    def get(self):
        pass
    def merge(self, other):
        pass
```

```python tests
from itertools import permutations
import copy
def replica(name, value, ts):
    r = LWWRegister(name)
    r.set(value, ts)
    return r
rs = [replica("a", "red", 5), replica("b", "blue", 5), replica("c", "green", 3)]
outs = set()
for order in permutations(rs + rs[:1]):
    x = LWWRegister("z")
    for r in order:
        x.merge(r)
    outs.add(x.get())
assert outs == {"blue"}, outs
e = LWWRegister("q")
assert e.get() is None
e.set("v", 1); e.set("w", 0)
assert e.get() == "v", "an older local write must not override a newer one"
```

:::hint
Store the triple `(timestamp, replica, value)` (or `None` before the first write) and keep the larger
of two triples, comparing only the first two components so that values are never compared.
:::

:::solution
```python
class LWWRegister:
    def __init__(self, replica):
        self.replica = replica
        self.state = None                    # (timestamp, replica, value)
    def _better(self, s):
        if s is None:
            return False
        return self.state is None or (s[0], s[1]) > (self.state[0], self.state[1])
    def set(self, value, timestamp):
        s = (timestamp, self.replica, value)
        if self._better(s):
            self.state = s
    def get(self):
        return None if self.state is None else self.state[2]
    def merge(self, other):
        if self._better(other.state):
            self.state = other.state
```
Keying on `(timestamp, replica)` makes the order total and the merge a `max`, hence commutative,
associative and idempotent. Treating a local `set` as "merge with a new state" also gives the right
behaviour for a stale local write: it loses, as it would if it arrived from elsewhere.
:::
:::

:::exercise [medium] An observed-remove set
Implement a state-based OR-Set: `ORSet(rid)` with `add(x)`, `remove(x)`, `contains(x)`, `value()` (a
set) and `merge(other)`. Tags must be unique across replicas.

```python starter
class ORSet:
    def __init__(self, rid):
        pass
    def add(self, x):
        pass
    def remove(self, x):
        pass
    def contains(self, x):
        pass
    def value(self):
        pass
    def merge(self, other):
        pass
```

```python tests
a, b = ORSet("a"), ORSet("b")
a.add("milk"); b.merge(a)
a.remove("milk"); b.add("milk")              # concurrent remove and add
a.merge(b); b.merge(a)
assert a.value() == b.value() == {"milk"}, "add wins"
a.remove("milk"); b.merge(a)
assert not b.contains("milk"), "a remove that observed every tag removes the element"
c = ORSet("c")
c.add("x"); c.add("x"); c.remove("x")
assert c.value() == set()
c.add("x")
assert c.value() == {"x"}, "re-adding after a remove must work"
d = ORSet("d"); d.merge(c); d.merge(c)
assert d.value() == {"x"}
```

:::solution
```python
class ORSet:
    def __init__(self, rid):
        self.rid = rid
        self.counter = 0
        self.adds = set()          # (element, tag)
        self.removed = set()       # tags
    def add(self, x):
        self.counter += 1
        self.adds.add((x, (self.rid, self.counter)))
    def remove(self, x):
        self.removed |= {t for (e, t) in self.adds if e == x}
    def contains(self, x):
        return any(e == x and t not in self.removed for (e, t) in self.adds)
    def value(self):
        return {e for (e, t) in self.adds if t not in self.removed}
    def merge(self, other):
        self.adds |= other.adds
        self.removed |= other.removed
```
The state is a pair of grow-only sets merged by union, so it is a semilattice. Uniqueness of tags
(replica id plus a local counter) is what gives add-wins semantics: a remove can only cancel tags it
has seen. A 2P-Set would fail the re-add test.
:::
:::

:::exercise [hard] Build RGA
Implement `RGA(replica)` with `insert_after(ref, ch)` (returns the new character's id; `ref` is an id
or `None` for the start), `delete(id)`, `apply(op)` for a remote operation, `ops` (the list of
operations this replica generated, in order) and `text()`. Ids are `(counter, replica)` with counter one
more than the largest counter seen so far (local or remote). Ops are `("ins", ref, id, ch)` and
`("del", id)`. The tests replay operations in every causal order.

```python starter
class RGA:
    def __init__(self, replica):
        pass
    def insert_after(self, ref, ch):
        pass
    def delete(self, oid):
        pass
    def apply(self, op):
        pass
    def text(self):
        pass
```

```python tests
from itertools import permutations
a = RGA("a")
h = a.insert_after(None, "h"); i = a.insert_after(h, "i")
assert a.text() == "hi"
b = RGA("b")
for op in a.ops:
    b.apply(op)
x = a.insert_after(h, "X")          # concurrent inserts after 'h'
y = b.insert_after(h, "Y")
b.delete(i)
assert x[0] == y[0] == 3, "counters must exceed everything seen"
all_ops = a.ops + b.ops
def causal(perm):
    seen = set()
    for op in perm:
        ref = op[1]
        if ref is not None and ref not in seen:
            return False
        if op[0] == "ins":
            seen.add(op[2])
    return True
results = set()
for perm in permutations(all_ops):
    if causal(perm):
        r = RGA("z")
        for op in perm:
            r.apply(op)
        results.add(r.text())
assert results == {"hYX"}, results
```

:::hint
Keep `children[ref]` as a list of `(id, ch)` and a set of deleted ids. `text()` is a recursive walk from
`None`, visiting children sorted by id in decreasing order. Track `self.max_counter` and update it in
`apply` too, so that local ids exceed remote ones.
:::

:::solution
```python
class RGA:
    def __init__(self, replica):
        self.replica = replica
        self.max_counter = 0
        self.children = {}
        self.deleted = set()
        self.ops = []
    def apply(self, op):
        if op[0] == "ins":
            _, ref, oid, ch = op
            self.children.setdefault(ref, []).append((oid, ch))
            self.max_counter = max(self.max_counter, oid[0])
        else:
            self.deleted.add(op[1])
    def insert_after(self, ref, ch):
        oid = (self.max_counter + 1, self.replica)
        op = ("ins", ref, oid, ch)
        self.apply(op)
        self.ops.append(op)
        return oid
    def delete(self, oid):
        op = ("del", oid)
        self.apply(op)
        self.ops.append(op)
    def text(self):
        out = []
        def walk(ref):
            for oid, ch in sorted(self.children.get(ref, []), reverse=True):
                if oid not in self.deleted:
                    out.append(ch)
                walk(oid)
        walk(None)
        return "".join(out)
```
The concurrent inserts `X` = `(3, "a")` and `Y` = `(3, "b")` share a counter; the replica id breaks the
tie, so `Y` (larger) comes first after `h` at every replica. The deleted `i` stays in the tree as a
tombstone, so an operation that refers to it still has a place to attach. The text depends only on the
set of operations, so every causal order gives `hYX`.
:::
:::

:::exercise [hard] Invariant confluence by search
Write `i_confluent(start, updates, merge, invariant, depth)`. From `start`, explore every state
reachable by applying up to `depth` updates (each update is a function returning a new state, or `None`
if the replica's local check refuses it because the result would break the invariant). Return `None`
if, for every two reachable states `s1`, `s2` that satisfy the invariant, `merge(s1, s2)` satisfies it
too; otherwise return a counterexample `(s1, s2)`.

```python starter
def i_confluent(start, updates, merge, invariant, depth):
    pass
```

```python tests
# A bank account as a PN-Counter for 2 replicas: state (P0, P1, N0, N1); balance = P - N.
def bal(s): return s[0] + s[1] - s[2] - s[3]
def mk(i, kind, amt):
    def u(s):
        s = list(s)
        s[i if kind == "dep" else 2 + i] += amt
        return tuple(s) if bal(s) >= 0 else None     # local check: never go negative
    return u
upd = [mk(i, k, a) for i in (0, 1) for k in ("dep", "wd") for a in (30, 70)]
pn = lambda a, b: tuple(map(max, a, b))
cx = i_confluent((100, 0, 0, 0), upd, pn, lambda s: bal(s) >= 0, 2)
assert cx is not None and bal(pn(*cx)) < 0, "concurrent withdrawals can overdraw"
dep_only = [mk(i, "dep", a) for i in (0, 1) for a in (30, 70)]
assert i_confluent((100, 0, 0, 0), dep_only, pn, lambda s: bal(s) >= 0, 3) is None
# A grow-only set of user names with the invariant "at most 3 names": not I-confluent.
adds = [lambda s, x=x: (s | {x}) if len(s | {x}) <= 3 else None for x in "abcd"]
cx2 = i_confluent(frozenset(), adds, lambda a, b: a | b, lambda s: len(s) <= 3, 3)
assert cx2 is not None and len(cx2[0] | cx2[1]) > 3
```

:::hint
Compute the reachable set level by level (a breadth-first search to `depth` steps), skipping `None`
results. Then test every pair of reachable states that both satisfy the invariant. In this simple
model both replicas start from the common state `start`, so every reachable pair is a possible
divergence.
:::

:::solution
```python
def i_confluent(start, updates, merge, invariant, depth):
    reach, frontier = {start}, {start}
    for _ in range(depth):
        nxt = set()
        for s in frontier:
            for u in updates:
                t = u(s)
                if t is not None and t not in reach:
                    nxt.add(t)
        reach |= nxt
        frontier = nxt
    good = [s for s in reach if invariant(s)]
    for s1 in good:
        for s2 in good:
            if not invariant(merge(s1, s2)):
                return (s1, s2)
    return None
```
Each replica checks the invariant locally, and that is not enough: two withdrawals of 70 from 100 are
each fine and their merge has balance $-40$. Deposits only increase the balance, so any merge of valid
states is valid: deposits are I-confluent and need no coordination. "At most 3 names" fails for the same
reason as the overdraft. This is the test a designer runs before choosing CRDTs over consensus for each
invariant: the I-confluent ones go local-first, the rest need coordination or escrow.
:::
:::

:::summary
- **Strong eventual consistency**: replicas that have seen the same updates are in the same state,
  with no coordination. **State-based CRDTs** achieve it when states form a **join-semilattice**,
  merge is the join and updates are inflationary; the proof shows a state is the join of its history.
- Merge must be **commutative, associative and idempotent**; check the laws, and convergence over
  every delivery order, by exhaustive search on small state spaces.
- Convergence is free once the lattice is right; **semantics** are a design choice: LWW loses
  concurrent writes, the **OR-Set** makes adds win, the MV-Register keeps all concurrent values.
- **Op-based** CRDTs ship operations and need causal, exactly-once delivery; **delta-state** CRDTs ship
  small lattice elements and need neither.
- Sequence CRDTs such as **RGA** give characters unique ids and order concurrent inserts by id, so all
  causal orders give the same text; interleaving and tombstones are the practical problems.
- **Local-first software** keeps the primary copy on users' devices; invariants that are not
  **I-confluent** (non-negative balances, uniqueness, capacity limits) still need coordination.
:::
