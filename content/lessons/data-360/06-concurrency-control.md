---
title: "Concurrency control"
minutes: 110
objectives:
  - "Explain how a lock manager grants, queues and releases locks, and how strict two-phase locking uses it"
  - "Detect deadlocks with a waits-for graph, or prevent them with wait-die and wound-wait"
  - "Use intention locks for multiple granularities, and explain phantoms and next-key locking"
  - "Implement multiversion concurrency control with version chains, snapshot visibility and garbage collection"
  - "Compare pessimistic locking, optimistic validation and MVCC, and say which systems use which"
---

An online shop sells concert tickets. When sales open, 20,000 people press "buy" within a
minute, each one a transaction that reads the number of seats left, checks it, decrements it
and inserts an order. Meanwhile an analyst runs a ten-minute report over every order of the
year. The database must give each buyer the illusion of being alone (no seat sold twice, no
order lost), let the report see a consistent picture, and still sell thousands of tickets a
second. In data-260 you met the *rules* of this game: serializability, the isolation anomalies,
two-phase locking, deadlocks and snapshot isolation. This lesson builds the machinery that
enforces them: the lock manager, deadlock handling, locks on whole tables versus single rows,
and multiversion storage.

## Locks, latches and the lock manager

Two kinds of mutual exclusion live inside a database, and it helps to keep them apart.

| | **Latch** | **Lock** |
|---|---|---|
| Protects | an in-memory data structure (a buffer frame, a B+ tree node, the lock table itself) | a logical database object (a row, a key range, a table) |
| Held for | microseconds, a critical section | until commit or abort |
| Held by | a thread | a transaction |
| Deadlocks | avoided by coding discipline (a fixed latching order) | detected or prevented by the system |
| Seen by users | never | yes: waits, timeouts, deadlock errors |

Latches are the mutexes and reader-writer locks of sys-241, used in lesson 2's latch crabbing.
This lesson is about **locks**.

Every lock request goes to the **lock manager**, which keeps a **lock table**: a hash map from
resource id (say, `table 7, row 1207`) to an entry holding the **granted group** (which
transactions hold the lock, in which modes) and a **wait queue** of requests that could not be
granted yet. The basic modes are **shared** (`S`, for reading) and **exclusive** (`X`, for
writing), with the familiar compatibility rule: `S` is compatible with `S`, and `X` with
nothing. A request is granted when it is compatible with every lock held by *other*
transactions and nobody is queued ahead of it; otherwise it joins the queue (first in, first
out, so that a stream of readers cannot starve a writer forever). When a transaction commits or
aborts, the lock manager releases everything it holds and grants queued requests from the front
of each queue as long as they are compatible.

A transaction that already holds `S` and asks for `X` is making an **upgrade**. Upgrades jump
to the front of the queue (they already hold part of the resource), and they are a classic
source of deadlocks, as you are about to see.

## Strict two-phase locking in action

**Strict two-phase locking** (strict 2PL), from data-260, takes an `S` lock before each read and
an `X` lock before each write, and releases all locks only at commit or abort. Holding `X` locks
to the end means no other transaction can read an uncommitted value, and undoing an abort never
disturbs anyone else. Here is a lock manager and a small scheduler that runs transaction scripts
in round-robin, stepping each transaction forward when its next lock is granted, and resolving
deadlocks when nobody can move:

```python run
from collections import defaultdict, deque

COMPATIBLE = {("S", "S"): True, ("S", "X"): False, ("X", "S"): False, ("X", "X"): False}

class LockManager:
    def __init__(self):
        self.granted = defaultdict(dict)      # resource -> {tx: mode}
        self.waiting = defaultdict(deque)     # resource -> queue of (tx, mode), FIFO

    def request(self, tx, res, mode):
        """Grant the lock and return True, or queue the request and return False."""
        held = self.granted[res]
        if held.get(tx) == "X" or held.get(tx) == mode:
            return True                                   # already strong enough
        others = [m for t, m in held.items() if t != tx]
        upgrade = held.get(tx) == "S"                     # S -> X: may jump the queue
        if (upgrade or not self.waiting[res]) and all(COMPATIBLE[(m, mode)] for m in others):
            held[tx] = mode
            return True
        if (tx, mode) not in self.waiting[res]:
            if upgrade:
                self.waiting[res].appendleft((tx, mode))
            else:
                self.waiting[res].append((tx, mode))
        return False

    def holds(self, tx, res, mode):
        return self.granted[res].get(tx) in ((mode, "X") if mode == "S" else ("X",))

    def release_all(self, tx):
        """Strict 2PL: called only at commit or abort."""
        for res in list(self.granted):
            self.granted[res].pop(tx, None)
            self.waiting[res] = deque(r for r in self.waiting[res] if r[0] != tx)
            while self.waiting[res]:                      # wake waiters in FIFO order
                t, mode = self.waiting[res][0]
                others = [m for u, m in self.granted[res].items() if u != t]
                if not all(COMPATIBLE[(m, mode)] for m in others):
                    break
                self.waiting[res].popleft()
                self.granted[res][t] = mode

    def waits_for(self):
        edges = defaultdict(set)
        for res, queue in self.waiting.items():
            for t, _ in queue:
                edges[t] |= {u for u in self.granted[res] if u != t}
        return edges

def find_cycle(edges):
    def dfs(t, path):
        if t in path:
            return path[path.index(t):]
        for u in sorted(edges.get(t, ())):
            cycle = dfs(u, path + [t])
            if cycle:
                return cycle
        return None
    for t in sorted(edges):
        cycle = dfs(t, [])
        if cycle:
            return cycle
    return None

def run(scripts, db):
    """Round-robin strict-2PL scheduler. scripts: {tx: [("R", k) | ("W", k, value) | ("C",)]}"""
    lm, pc, undo, log = LockManager(), {t: 0 for t in scripts}, defaultdict(list), []
    announced = set()
    active = list(scripts)
    while active:
        progressed = False
        for tx in list(active):
            op = scripts[tx][pc[tx]]
            if op[0] == "C":
                lm.release_all(tx)
                log.append(f"{tx}: COMMIT, releases its locks")
                active.remove(tx)
                progressed = True
                continue
            mode = "S" if op[0] == "R" else "X"
            if not lm.request(tx, op[1], mode):
                if (tx, pc[tx]) not in announced:
                    announced.add((tx, pc[tx]))
                    log.append(f"{tx}: waits for {mode}({op[1]})")
                continue
            if op[0] == "R":
                log.append(f"{tx}: read {op[1]} = {db[op[1]]}")
            else:
                undo[tx].append((op[1], db[op[1]]))
                db[op[1]] = op[2]
                log.append(f"{tx}: write {op[1]} = {op[2]}")
            pc[tx] += 1
            progressed = True
        if not progressed:                                # everyone is waiting
            cycle = find_cycle(lm.waits_for())
            assert cycle, "nobody can move, yet there is no cycle"
            victim = max(cycle)                           # abort the youngest
            for k, old in reversed(undo[victim]):
                db[k] = old
            lm.release_all(victim)
            active.remove(victim)
            log.append(f"DEADLOCK {' -> '.join(cycle + [cycle[0]])}: abort {victim}, undo its writes")
    return log

db = {"A": 100, "B": 50}
print("--- T2 must wait for T1's exclusive lock: no dirty read ---")
for line in run({"T1": [("W", "A", 70), ("R", "B"), ("W", "B", 80), ("C",)],
                 "T2": [("R", "A"), ("C",)]}, db):
    print(line)

db = {"A": 100}
print("--- both read A, then both want to write it ---")
for line in run({"T1": [("R", "A"), ("W", "A", 70), ("C",)],
                 "T2": [("R", "A"), ("W", "A", 0), ("C",)]}, db):
    print(line)
print("final:", db)
```

The first run is the normal case: `T2` asks to read `A` while `T1` holds an exclusive lock on it,
so it waits, and when it is finally granted the lock it reads `70`, the committed value. It never
sees an uncommitted value.

The second run is the **upgrade deadlock**. Both transactions read `A` (two compatible `S` locks),
then both ask to upgrade to `X`. Each upgrade is blocked by the *other* transaction's `S` lock, so
each waits for the other: a cycle. This pattern, "read a row, then update it", is everywhere
(read the seat count, then decrement it), so databases offer ways out:

* `SELECT ... FOR UPDATE` takes the `X` lock at the read, so the second transaction waits at its
  read instead of deadlocking later.
* Some systems have an **update** mode `U`: compatible with readers' `S` locks, but not with
  another `U`, and upgradable to `X`. Only one would-be updater can hold it, so the deadlock
  cannot form.
* SQLite's `BEGIN IMMEDIATE`, from data-260, applies the same idea to the whole database file.

## Deadlocks: detect or prevent

There are two strategies.

**Detection.** Let transactions wait, and periodically (or whenever a request blocks) build the
**waits-for graph**, with an edge $T_i \to T_j$ when $T_i$ waits for a lock $T_j$ holds. A cycle
is a deadlock; abort one **victim** from the cycle. Systems choose the victim to waste as little
work as possible: the youngest transaction, the one holding fewest locks, or the one that has
written least. To avoid **starvation**, a transaction that has been chosen several times is
protected. PostgreSQL runs its deadlock check only after a request has waited for
`deadlock_timeout` (1 second by default), because most waits end on their own and searching the
graph is not free.

**Prevention.** Give every transaction a timestamp when it starts (older = smaller), and decide
at the moment a request would block, so that no cycle can ever form. Two schemes from Rosenkrantz,
Stearns and Lewis (1978):

| A requester $T_r$ wants a lock held by $T_h$ | $T_r$ older than $T_h$ | $T_r$ younger than $T_h$ |
|---|---|---|
| **Wait-die** (non-preemptive) | $T_r$ waits | $T_r$ dies (aborts, restarts later) |
| **Wound-wait** (preemptive) | $T_r$ wounds $T_h$ ($T_h$ aborts) | $T_r$ waits |

In wait-die only older transactions ever wait for younger ones; in wound-wait only younger ones
wait for older ones. Either way every waits-for edge points the same way in timestamp order, so
there can be no cycle. A restarted transaction keeps its **original** timestamp, so it eventually
becomes the oldest and cannot be aborted again: no starvation. The price is aborts that were not
necessary, because a wait that would have ended harmlessly is treated as a possible deadlock.
The simplest scheme of all is a **lock timeout**: abort any transaction that has waited longer
than a limit (MySQL's `innodb_lock_wait_timeout` is 50 seconds by default).

:::example Wait-die versus wound-wait
**Problem.** Transactions $T_5$, $T_8$ and $T_9$ have timestamps 5, 8 and 9 (5 is oldest).
$T_8$ holds `X(A)`. Then $T_5$ requests `A`, and later $T_9$ requests `A`. What happens under
each scheme?

**Plan.** For each request, compare the requester's timestamp with the holder's.

**Solution.**

1. Wait-die, $T_5$ requests: $T_5$ (5) is older than holder $T_8$ (8), so $T_5$ **waits**.
2. Wait-die, $T_9$ requests: $T_9$ (9) is younger than $T_8$, so $T_9$ **dies**; it restarts later
   with timestamp 9.
3. Wound-wait, $T_5$ requests: $T_5$ is older, so it **wounds** $T_8$: $T_8$ aborts and releases
   `A`, and $T_5$ gets the lock.
4. Wound-wait, $T_9$ requests (now from $T_5$, the holder): $T_9$ is younger, so it **waits**.

**Check.** In wait-die the only waiting edge is $T_5 \to T_8$ (old waits for young); in
wound-wait the only one is $T_9 \to T_5$ (young waits for old). Neither can close a cycle.
Wound-wait aborted $T_8$ even though no deadlock existed: prevention trades unnecessary aborts
for never having to search for cycles.
:::

## Locking at many granularities, and phantoms

What should a lock cover? Locking single rows gives the most concurrency but costs a lock-table
entry per row: a transaction that updates every row of a 10-million-row table would need 10
million entries. Locking whole tables is cheap but serialises everyone. Real systems let each
transaction choose a **granularity**: database, table, page or row, arranged as a tree.

The difficulty: if $T_1$ holds `X` on row 1207 and $T_2$ asks for `S` on the whole table, the lock
manager must notice the conflict without scanning every row lock. The solution (Gray, Lorie,
Putzolu and Traiger, 1976) is **intention locks**. Before locking a node, a transaction places
an intention lock on every ancestor:

* **IS** (intention shared): "I will take `S` locks somewhere below";
* **IX** (intention exclusive): "I will take `X` locks somewhere below";
* **SIX** (shared + intention exclusive): "I read all of this, and will update some of it below",
  ideal for a scan that updates a few rows.

| held \ requested | IS | IX | S | SIX | X |
|---|---|---|---|---|---|
| **IS** | ✓ | ✓ | ✓ | ✓ | ✗ |
| **IX** | ✓ | ✓ | ✗ | ✗ | ✗ |
| **S** | ✓ | ✗ | ✓ | ✗ | ✗ |
| **SIX** | ✓ | ✗ | ✗ | ✗ | ✗ |
| **X** | ✗ | ✗ | ✗ | ✗ | ✗ |

Now $T_1$ holds `IX` on the table and `X` on the row, and $T_2$'s table-level `S` conflicts with
`IX` at the table itself: one check, no scanning. Two row-updaters both hold `IX` on the table,
which is compatible, so they proceed in parallel. When one transaction collects too many row
locks, the system performs **lock escalation**: it trades them for one table lock.

:::example Choosing intention locks
**Problem.** Table `seats` has pages, which hold rows. $T_1$ reads all of `seats` and will update
row 42 (on page 3). $T_2$ wants to read row 77 (on page 5). $T_3$ wants to update row 99 (on page
5). Which locks does each take, and who waits?

**Plan.** Lock top-down: intention locks on ancestors, the real lock at the target.

**Solution.**

1. $T_1$: `SIX` on the table (it reads everything and will write below), then `IX` on page 3, then
   `X` on row 42. Because `SIX` already covers reading, no `S` locks are needed on other rows.
2. $T_2$: `IS` on the table, `IS` on page 5, `S` on row 77. `IS` is compatible with `SIX`, so
   $T_2$ proceeds: reading row 77 cannot conflict with $T_1$, which only reads it.
3. $T_3$: needs `IX` on the table. `IX` conflicts with `SIX` ($T_1$ is reading every row,
   including row 99), so $T_3$ **waits** until $T_1$ finishes.

**Check.** Without intention locks, $T_3$ would lock row 99 and change it while $T_1$ believes it
is reading a stable table: exactly the conflict the table-level check catches.
:::

Locking existing rows still leaves a gap: rows that do not exist yet. $T_1$ runs
`SELECT COUNT(*) FROM seats WHERE row = 'K'` and locks the 12 matching rows; $T_2$ inserts a new
seat in row `K` (no existing row is locked, so nothing stops it) and commits; $T_1$ counts again
and gets 13. The new row is a **phantom** (data-260). To prevent phantoms, a transaction must lock
the *condition* it searched, not just the rows it found. General **predicate locks** are
expensive to check, so B+ tree engines lock **key ranges** instead: **next-key locking** (used by
InnoDB at `REPEATABLE READ` and above) locks each index entry the scan touches *and the gap
before it*, plus the gap after the last match. An insert into a locked gap must wait. Range
locks are why a scan through an index blocks inserts into the scanned range, but not elsewhere.

## Optimistic concurrency control

Locking is **pessimistic**: it assumes conflicts are likely and prevents them before they happen.
**Optimistic concurrency control** (OCC, Kung and Robinson, 1981) assumes they are rare. Each
transaction runs in three phases:

1. **Read phase**: execute freely, reading committed data and writing only to a private
   workspace, while recording its **read set** and **write set**.
2. **Validation phase**: at commit, check for conflicts with transactions that committed while it
   ran. In **backward validation**, $T$ fails if any transaction that committed after $T$ started
   wrote an item that $T$ read, because then $T$ may have read a stale value.
3. **Write phase**: if validation passed, install the writes; otherwise abort and retry.

OCC never waits and never deadlocks, which suits workloads with few conflicts, short
transactions and in-memory data, such as Microsoft's Hekaton engine and many distributed
databases. Under heavy contention, though, it wastes work: transactions run to the end and then
abort, again and again.

## Multiversion concurrency control

Locking makes readers and writers wait for each other; the ten-minute report from the hook
would block every ticket sale. **Multiversion concurrency control** (MVCC) keeps several
**versions** of each row so that a reader can always find the version that was current at the
moment it started. Each version is tagged with the commit timestamps (or transaction ids) that
created and superseded it, and the versions of a row form a **version chain**. A transaction
reads from its **snapshot**: the version of each row whose lifetime contains the snapshot's
timestamp. Writers create new versions instead of overwriting, so:

* readers never block writers and writers never block readers;
* writers still conflict with writers. Under **first-committer-wins**, a transaction cannot commit
  a write to a row if a transaction that committed after it started already wrote that row.
  (PostgreSQL applies the check earlier, at the moment of the write, which is called
  **first-updater-wins**.)

This is **snapshot isolation**. The store below keeps, for each key, a list of
`(value, begin_ts, end_ts)` versions, buffers each transaction's writes until commit, and has a
garbage collector:

```python run
from collections import defaultdict
INF = float("inf")

class MVCCStore:
    """Snapshot isolation: every version records the commit timestamps that bound its life."""
    def __init__(self):
        self.versions = defaultdict(list)     # key -> [(value, begin_ts, end_ts)], oldest first
        self.clock = 0                        # timestamp of the latest commit
        self.start = {}                       # active tx -> its snapshot timestamp
        self.writes = {}                      # active tx -> {key: value} not yet committed
        self.next_id = 0

    def begin(self):
        tx = f"T{self.next_id}"
        self.next_id += 1
        self.start[tx], self.writes[tx] = self.clock, {}
        return tx

    def read(self, tx, key):
        if key in self.writes[tx]:                       # read your own writes
            return self.writes[tx][key]
        ts = self.start[tx]
        for value, begin, end in self.versions[key]:
            if begin <= ts < end:                         # alive at my snapshot
                return value
        return None

    def write(self, tx, key, value):
        self.writes[tx][key] = value                      # buffered until commit

    def commit(self, tx):
        ts, writes = self.start.pop(tx), self.writes.pop(tx)
        if not writes:
            return f"{tx} committed (read-only: nothing to install)"
        for key in writes:                                # first committer wins
            if any(begin > ts for _, begin, _ in self.versions[key]):
                return f"{tx} ABORTED: {key!r} was changed by a transaction that committed after {tx} began"
        self.clock += 1
        for key, value in writes.items():
            chain = self.versions[key]
            if chain:
                v, b, _ = chain[-1]
                chain[-1] = (v, b, self.clock)            # close the old version
            chain.append((value, self.clock, INF))
        return f"{tx} committed at {self.clock}"

    def gc(self):
        """Drop versions that ended before the oldest active snapshot: nobody can see them."""
        horizon = min(self.start.values(), default=self.clock)
        removed = 0
        for key, chain in self.versions.items():
            keep = [v for v in chain if v[2] > horizon]
            removed += len(chain) - len(keep)
            chain[:] = keep
        return removed

db = MVCCStore()
t0 = db.begin(); db.write(t0, "stock", 10); print(db.commit(t0))
t1 = db.begin()                                   # a long report starts
t2 = db.begin(); db.write(t2, "stock", db.read(t2, "stock") - 3); print(db.commit(t2))
print("report T1 still sees stock =", db.read(t1, "stock"), "(its snapshot)")
t3 = db.begin()
print("new T3 sees stock =", db.read(t3, "stock"))
db.write(t1, "stock", db.read(t1, "stock") - 1)   # T1 now tries to sell one
print(db.commit(t1))
print("version chain:", db.versions["stock"])
print("versions removed by GC while T3 is active:", db.gc())
print(db.commit(t3))
print("versions removed by GC with no active transactions:", db.gc(), "->", db.versions["stock"])
```

Trace it: the report `T1` starts before `T2` sells three units, so `T1` keeps seeing `10` even
after `T2` commits; `T3` starts later and sees `7`. When `T1` then tries to write, its snapshot is
stale: someone committed a change to `stock` after `T1` began, so first-committer-wins aborts it.
That is exactly the lost update that snapshot isolation prevents.

Old versions must eventually be removed: **garbage collection**. A version whose lifetime ended
before the oldest active snapshot can never be read again. While `T3` was active, the version
`(10, 1, 2)` was invisible to everyone and could go. This is why long-running transactions hurt an
MVCC database: one transaction that stays open for hours pins every version created since it began,
and tables **bloat**.

Engines store versions differently:

* **PostgreSQL** keeps every version in the table itself. Each row version carries `xmin` (the id
  of the transaction that created it) and `xmax` (the id of the one that deleted or replaced it).
  A snapshot records which transaction ids were committed when it was taken, and a version is
  visible if its `xmin` is committed in the snapshot and its `xmax` is not. `VACUUM` reclaims dead
  versions. You can see the columns: `SELECT xmin, xmax, * FROM t`.
* **MySQL's InnoDB** and **Oracle** update the row in place and copy the *old* value into an
  **undo log**; a reader that needs an older version reconstructs it by following undo records.
  Garbage collection ("purge") trims the undo log.
* **SQLite** in WAL mode gives each reader a snapshot by remembering how much of the WAL file it may
  look at; there is a single writer at a time.

Snapshot isolation is not serializable: it allows **write skew** (data-260's doctors on call),
because the first-committer rule only compares *write* sets. **Serializable snapshot isolation**
(SSI, Cahill, Röhm and Fekete, 2008, implemented in PostgreSQL 9.1) additionally tracks
read-write dependencies between concurrent transactions and aborts one transaction whenever two
consecutive such dependencies form the "dangerous structure" that every non-serializable
snapshot-isolation execution contains.

| | Strict 2PL | OCC | MVCC (snapshot isolation) |
|---|---|---|---|
| Conflicts handled | before access (wait) | at commit (abort) | writers at commit or write; readers never |
| Readers block writers? | yes | no | no |
| Deadlocks | possible | impossible | only among writers that also lock |
| Serializable? | yes | yes | no, unless SSI is added |
| Best when | high contention, short transactions | rare conflicts | read-heavy mixes, long reads |

:::warning Common mistakes
- **Confusing latches with locks.** A latch protects a data structure for microseconds; a lock
  protects data for a whole transaction. Holding a latch across a disk read or a user wait is a
  serious bug.
- **Read then update without `FOR UPDATE`.** Two transactions that both read a row under `S` and
  then upgrade deadlock. Take the write lock at the read when you intend to write.
- **Releasing locks early.** Releasing an `X` lock before commit (non-strict 2PL) lets others read
  uncommitted data and can force cascading aborts.
- **Forgetting phantoms.** Locking the rows you found does not lock the rows that could appear;
  serializability needs range (next-key) or predicate locks.
- **Assuming MVCC means "no conflicts".** Concurrent writes to the same row still abort, and
  snapshot isolation still allows write skew.
- **Leaving transactions open.** Under MVCC, an idle open transaction prevents garbage collection;
  under locking, it blocks others. Both show up as mysterious slowdowns.
:::

:::quiz Quick check
- q: "Under wait-die, an older transaction requests a lock held by a younger one. What happens?"
  options: ["The older one waits", "The older one aborts", "The younger one is aborted", "Both abort"]
  answer: A
  solution: |
    1. Wait-die lets only older transactions wait; younger requesters die.
    2. Here the requester is older, so it **waits** (A).
    3. Aborting the younger holder (C) is what wound-wait does.
- q: "T1 holds IX on a table. Which table-level requests by T2 are granted immediately? Select all that apply."
  type: multi
  options: ["IS", "IX", "S", "X"]
  answer: [A, B]
  solution: |
    1. IX is compatible with IS and IX: other transactions may lock other rows below.
    2. S on the whole table would read rows T1 may be changing: conflict.
    3. X conflicts with everything.
    4. So **IS and IX** (A, B).
- q: "In the MVCC store of this lesson, a version is `(value, begin_ts=4, end_ts=9)`. Which snapshot timestamps see it?"
  options: ["4 to 9 inclusive", "4 to 8", "5 to 9", "Only 4"]
  answer: B
  solution: |
    1. A version is visible when begin ≤ ts < end.
    2. So ts = 4, 5, 6, 7, 8 see it; at 9 the replacing version (begin 9) is visible instead.
    3. Answer **4 to 8** (B).
- q: "Why can a long-running transaction slow down an MVCC database even if it only reads?"
  options: ["It holds S locks on everything it reads", "Garbage collection cannot remove versions that its old snapshot might still need, so dead versions accumulate", "It forces every writer to wait", "It disables the write-ahead log"]
  answer: B
  solution: |
    1. Under MVCC, readers take no locks (A is wrong) and do not block writers (C is wrong).
    2. But the GC horizon is the oldest active snapshot: versions newer than it, even if dead for everyone else, must be kept.
    3. Tables and indexes bloat, scans read more pages: **B**.
:::

## Exercises

:::exercise [easy] Intention-lock compatibility
Write `compatible(held, requested)` for the modes `"IS"`, `"IX"`, `"S"`, `"SIX"` and `"X"`,
following the table in this lesson, and `can_grant(held_modes, requested)` which returns `True`
when the request is compatible with every mode in the list `held_modes` (held by other
transactions).

```python starter
def compatible(held, requested):
    pass

def can_grant(held_modes, requested):
    pass
```

```python tests
modes = ["IS", "IX", "S", "SIX", "X"]
expected = {"IS": "1111 0", "IX": "1100 0", "S": "1010 0", "SIX": "1000 0", "X": "0000 0"}
for h in modes:
    row = expected[h].replace(" ", "")
    for r, bit in zip(modes, row):
        assert compatible(h, r) == (bit == "1"), f"compatible({h!r}, {r!r}) should be {bit == '1'}"
assert can_grant([], "X")
assert can_grant(["IS", "IX"], "IX")
assert not can_grant(["IS", "S"], "IX")
assert can_grant(["IS", "IS", "SIX"], "IS")
```

:::solution
```python
ORDER = ["IS", "IX", "S", "SIX", "X"]
MATRIX = [
    [1, 1, 1, 1, 0],   # IS
    [1, 1, 0, 0, 0],   # IX
    [1, 0, 1, 0, 0],   # S
    [1, 0, 0, 0, 0],   # SIX
    [0, 0, 0, 0, 0],   # X
]

def compatible(held, requested):
    return bool(MATRIX[ORDER.index(held)][ORDER.index(requested)])

def can_grant(held_modes, requested):
    return all(compatible(h, requested) for h in held_modes)
```
The matrix is symmetric, as compatibility must be. Reading it as intentions makes it memorable:
two "I will do something below" locks never conflict (conflicts are found lower down); `S`
conflicts with any intention to *write* below; `SIX` is `S` plus `IX`, so it is compatible only
with what both allow, which is just `IS`.
:::
:::

:::exercise [easy] Wait, die or wound?
Write `decide(scheme, requester_ts, holder_ts)` for a conflicting lock request, where a smaller
timestamp means older. Return `"wait"`, `"die"` (the requester aborts) or `"wound"` (the holder
aborts). `scheme` is `"wait-die"` or `"wound-wait"`.

```python starter
def decide(scheme, requester_ts, holder_ts):
    pass
```

```python tests
assert decide("wait-die", 5, 8) == "wait"
assert decide("wait-die", 9, 8) == "die"
assert decide("wound-wait", 5, 8) == "wound"
assert decide("wound-wait", 9, 5) == "wait"
assert decide("wait-die", 1, 2) == "wait" and decide("wound-wait", 2, 1) == "wait"
```

:::solution
```python
def decide(scheme, requester_ts, holder_ts):
    older = requester_ts < holder_ts
    if scheme == "wait-die":
        return "wait" if older else "die"
    return "wound" if older else "wait"
```
Both schemes favour the older transaction: in wait-die it is the only one allowed to wait, in
wound-wait it never waits at all. Because older transactions always win, a restarted transaction
that keeps its original timestamp grows relatively older over time and must eventually succeed.
:::
:::

:::exercise [medium] Is this version visible?
In a PostgreSQL-style store each row version has `xmin` (the transaction that created it) and
`xmax` (the transaction that deleted or replaced it, or `None`). A snapshot is a pair
`(xmax_s, in_progress)`: transaction ids `>= xmax_s` had not started when the snapshot was taken,
and `in_progress` is the set of ids that were running. A transaction id `t` "counts" for
transaction `me` if `t == me`, or if `t < xmax_s`, `t` is not in `in_progress` and `t` is in the
set `committed`. Write `visible(xmin, xmax, snapshot, committed, me)`: the version is visible when
its `xmin` counts and its `xmax` is `None` or does not count.

```python starter
def visible(xmin, xmax, snapshot, committed, me):
    pass
```

```python tests
committed = {100, 101, 103}
snap = (104, {102})                    # 102 still running when the snapshot was taken
me = 105
assert visible(100, None, snap, committed, me), "created by a committed tx, never deleted"
assert not visible(102, None, snap, committed, me), "creator was in progress"
assert not visible(106, None, snap, committed, me), "creator started after the snapshot"
assert not visible(100, 101, snap, committed, me), "deleted by a committed tx"
assert visible(100, 102, snap, committed, me), "the deleter had not committed in my snapshot"
assert visible(100, 103, snap, committed | {104}, me) is False
assert not visible(99, None, snap, committed, me), "99 aborted (not in committed)"
assert visible(105, None, snap, committed, me), "my own insert"
assert not visible(100, 105, snap, committed, me), "my own delete"
assert visible(100, 107, snap, committed | {107}, me), "deleted by a tx that started after my snapshot"
```

:::solution
```python
def visible(xmin, xmax, snapshot, committed, me):
    xmax_s, in_progress = snapshot

    def counts(t):
        return t == me or (t < xmax_s and t not in in_progress and t in committed)

    return counts(xmin) and (xmax is None or not counts(xmax))
```
A snapshot does not record a list of everything committed; it records a boundary (`xmax_s`) and
the exceptions below it (`in_progress`). Combined with the commit log (`committed`), that decides
every transaction id. The last test is the essence of MVCC: a row deleted by a later transaction
is still visible to an earlier snapshot, so the long report keeps seeing it.
:::
:::

:::exercise [medium] Optimistic validation
Each transaction is a tuple `(name, start, finish, reads, writes)` where `reads` and `writes` are
sets and all `start` and `finish` times are distinct. Transactions validate in order of `finish`.
Using backward validation, transaction `T` commits unless some transaction `U` that **already
committed** has `T.start < U.finish < T.finish` and `U.writes & T.reads` is non-empty. Write
`occ(transactions)` returning the list of committed names in validation order.

```python starter
def occ(transactions):
    pass
```

```python tests
txs = [("T1", 0, 5, {"a"}, {"a"}),
       ("T2", 1, 7, {"a", "b"}, {"b"}),     # read a, but T1 wrote a while T2 ran
       ("T3", 6, 9, {"a"}, {"c"}),          # started after T1 finished: fine
       ("T4", 2, 8, {"b"}, {"d"})]          # T2 wrote b, but T2 aborted, so it does not count
assert occ(txs) == ["T1", "T4", "T3"], occ(txs)
assert occ([]) == []
assert occ([("A", 0, 3, set(), {"x"}), ("B", 1, 4, {"y"}, {"x"})]) == ["A", "B"], "blind writes do not conflict in backward validation"
assert occ([("A", 0, 3, set(), {"x"}), ("B", 1, 4, {"x"}, set()), ("C", 2, 5, {"x"}, set())]) == ["A"]
```

:::hint
Sort by `finish`. Keep a list of committed transactions with their `finish` and `writes`. For each
`T`, look for a committed `U` whose finish lies strictly between `T.start` and `T.finish` and whose
writes intersect `T.reads`.
:::

:::solution
```python
def occ(transactions):
    committed = []                        # (finish, writes)
    names = []
    for name, start, finish, reads, writes in sorted(transactions, key=lambda t: t[2]):
        conflict = any(start < f < finish and (w & reads) for f, w in committed)
        if not conflict:
            committed.append((finish, writes))
            names.append(name)
    return names
```
A transaction that committed before `T` started cannot have invalidated anything `T` read: `T`
saw its writes. One that committed while `T` was running might have changed an item after `T`
read it, so an overlap between its write set and `T`'s read set means `T` may have computed with
stale data. Aborted transactions installed nothing, so they are left out of the check, which is
why `T4` survives even though it read `b` and the aborted `T2` wrote `b` while `T4` ran. In the last test, `C` is
aborted because `A` wrote `x` while `C` was running; `B` was aborted for the same reason.
:::
:::

:::exercise [hard] A lock manager with deadlock detection
Write `class LockTable` with:

* `request(tx, res, mode)` with modes `"S"` and `"X"`: return `True` if granted now. Grant when
  the request is compatible with all other holders and either the wait queue for `res` is empty
  or the request is an upgrade (the transaction holds `S` and asks for `X`). Re-requesting a mode
  you already hold, or `S` while holding `X`, returns `True`. Otherwise append the request to the
  queue (an upgrade goes to the **front**) and return `False`.
* `release_all(tx)`: drop all of `tx`'s locks and queued requests, then for each resource grant
  queued requests from the front for as long as each is compatible with the current holders.
* `holders(res)`: a dict `{tx: mode}`.
* `deadlock()`: return a sorted list of the transactions on some waits-for cycle, or `None`. A
  queued transaction waits for every *other* holder of that resource.

```python starter
from collections import defaultdict, deque

class LockTable:
    def __init__(self):
        pass
```

```python tests
lt = LockTable()
assert lt.request("T1", "A", "S") and lt.request("T2", "A", "S")
assert not lt.request("T3", "A", "X"), "X waits for the two readers"
assert not lt.request("T4", "A", "S"), "FIFO: a reader may not overtake the queued writer"
assert lt.deadlock() is None
lt.release_all("T1"); lt.release_all("T2")
assert lt.holders("A") == {"T3": "X"}, lt.holders("A")
lt.release_all("T3")
assert lt.holders("A") == {"T4": "S"}

lt = LockTable()
assert lt.request("T1", "A", "S") and lt.request("T2", "A", "S")
assert not lt.request("T1", "A", "X") and not lt.request("T2", "A", "X")
assert lt.deadlock() == ["T1", "T2"], "the upgrade deadlock"
lt.release_all("T2")
assert lt.holders("A") == {"T1": "X"}, "T1's upgrade is granted once T2 is gone"

lt = LockTable()
assert lt.request("T1", "A", "X") and lt.request("T2", "B", "X") and lt.request("T3", "C", "X")
assert not lt.request("T1", "B", "S") and not lt.request("T2", "C", "S")
assert lt.deadlock() is None
assert not lt.request("T3", "A", "X")
assert lt.deadlock() == ["T1", "T2", "T3"]
assert lt.request("T1", "A", "S"), "holding X covers S"
```

:::hint
Store `self.granted = defaultdict(dict)` and `self.queue = defaultdict(deque)`. For `deadlock`,
build `edges[t]` from every queued `(t, mode)` to the other holders, then run a depth-first search
that remembers the current path; when it reaches a transaction already on the path, the cycle is
the part of the path from there.
:::

:::solution
```python
from collections import defaultdict, deque

def _ok(a, b):
    return a == "S" and b == "S"

class LockTable:
    def __init__(self):
        self.granted = defaultdict(dict)
        self.queue = defaultdict(deque)

    def holders(self, res):
        return dict(self.granted[res])

    def request(self, tx, res, mode):
        held = self.granted[res]
        if held.get(tx) == "X" or held.get(tx) == mode:
            return True
        upgrade = held.get(tx) == "S"
        others = [m for t, m in held.items() if t != tx]
        if (upgrade or not self.queue[res]) and all(_ok(m, mode) for m in others):
            held[tx] = mode
            return True
        if (tx, mode) not in self.queue[res]:
            if upgrade:
                self.queue[res].appendleft((tx, mode))
            else:
                self.queue[res].append((tx, mode))
        return False

    def release_all(self, tx):
        for res in list(self.granted):
            self.granted[res].pop(tx, None)
            self.queue[res] = deque(r for r in self.queue[res] if r[0] != tx)
            while self.queue[res]:
                t, mode = self.queue[res][0]
                others = [m for u, m in self.granted[res].items() if u != t]
                if not all(_ok(m, mode) for m in others):
                    break
                self.queue[res].popleft()
                self.granted[res][t] = mode

    def deadlock(self):
        edges = defaultdict(set)
        for res, q in self.queue.items():
            for t, _ in q:
                edges[t] |= {u for u in self.granted[res] if u != t}

        def dfs(t, path):
            if t in path:
                return path[path.index(t):]
            for u in sorted(edges.get(t, ())):
                cycle = dfs(u, path + [t])
                if cycle:
                    return cycle
            return None

        for t in sorted(edges):
            cycle = dfs(t, [])
            if cycle:
                return sorted(cycle)
        return None
```
FIFO granting is what stops the queued writer `T3` from starving behind an endless stream of
readers: `T4`'s `S` request is compatible with the current holders but must still wait its turn.
Upgrades are the exception: they go to the front, because the upgrader already holds `S`, and
making it wait behind someone who needs `X` would deadlock immediately. The second test shows that
even so, two simultaneous upgraders deadlock, and the third builds a three-transaction cycle
through three resources. In a real system `deadlock()` would choose a victim from the cycle and
call `release_all` on it after rolling it back.
:::
:::

:::exercise [hard] MVCC with first-updater-wins and garbage collection
Write `class MVCC` implementing snapshot isolation with the **first-updater-wins** rule:

* `begin()` returns a new transaction id (any hashable value) whose snapshot is the latest commit
  timestamp;
* `read(tx, key)` returns `tx`'s own pending write if any, otherwise the committed version visible
  in its snapshot (or `None`);
* `write(tx, key, value)`: if another **active** transaction has a pending write to `key`, or a
  version of `key` was committed after `tx`'s snapshot, abort `tx` (discard its writes, end it) and
  return `False`; otherwise record the pending write and return `True`;
* `commit(tx)`: install `tx`'s writes as new versions with a new commit timestamp (a transaction
  with no writes installs nothing), end `tx`, and return `True`;
* `gc()`: remove every version that is not the newest version of its key and whose lifetime ended
  at or before the oldest active snapshot (or the latest commit timestamp if none is active), and
  return how many were removed; `count(key)` returns how many versions of `key` are stored.

```python starter
class MVCC:
    def __init__(self):
        pass
```

```python tests
db = MVCC()
t = db.begin(); assert db.write(t, "x", 1); assert db.commit(t)
r = db.begin()                                    # a reader with an old snapshot
a = db.begin(); b = db.begin()
assert db.write(a, "x", 2)
assert db.write(b, "x", 3) is False, "first updater wins: a already has a pending write to x"
assert db.read(a, "x") == 2, "read your own write"
assert db.read(r, "x") == 1
assert db.commit(a)
assert db.read(r, "x") == 1, "r still sees its snapshot"
c = db.begin()
assert db.read(c, "x") == 2
assert db.write(r, "x", 9) is False, "x changed after r's snapshot"
assert db.count("x") == 2
assert db.gc() == 1, "only c is active, and its snapshot no longer needs x = 1"
assert db.count("x") == 1 and db.read(c, "x") == 2
d = db.begin(); assert db.write(d, "y", "hello"); assert db.commit(d)
assert db.write(c, "y", "late") is False, "y was committed after c's snapshot"
e = db.begin()
assert db.read(e, "y") == "hello" and db.commit(e)
assert db.gc() == 0
```

:::hint
Keep `self.chains[key]` as a list of `[value, begin_ts, end_ts]`, `self.ts` as the latest commit
timestamp, `self.snap[tx]` and `self.pending[tx]` for active transactions. Aborting means deleting
`tx` from both dictionaries.
:::

:::solution
```python
INF = float("inf")

class MVCC:
    def __init__(self):
        self.chains = {}
        self.ts = 0
        self.snap = {}
        self.pending = {}
        self.next_id = 0

    def begin(self):
        self.next_id += 1
        tx = self.next_id
        self.snap[tx], self.pending[tx] = self.ts, {}
        return tx

    def read(self, tx, key):
        if tx in self.pending and key in self.pending[tx]:
            return self.pending[tx][key]
        ts = self.snap.get(tx, self.ts)
        for value, begin, end in self.chains.get(key, []):
            if begin <= ts < end:
                return value
        return None

    def _abort(self, tx):
        self.snap.pop(tx, None)
        self.pending.pop(tx, None)

    def write(self, tx, key, value):
        others_pending = any(key in p for t, p in self.pending.items() if t != tx)
        newer = any(begin > self.snap[tx] for _, begin, _ in self.chains.get(key, []))
        if others_pending or newer:
            self._abort(tx)
            return False
        self.pending[tx][key] = value
        return True

    def commit(self, tx):
        writes = self.pending.pop(tx)
        self.snap.pop(tx)
        if writes:
            self.ts += 1
            for key, value in writes.items():
                chain = self.chains.setdefault(key, [])
                if chain:
                    chain[-1][2] = self.ts
                chain.append([value, self.ts, INF])
        return True

    def gc(self):
        horizon = min(self.snap.values(), default=self.ts)
        removed = 0
        for key, chain in self.chains.items():
            keep = [v for v in chain[:-1] if v[2] > horizon] + chain[-1:]
            removed += len(chain) - len(keep)
            self.chains[key] = keep
        return removed

    def count(self, key):
        return len(self.chains.get(key, []))
```
First-updater-wins detects a write-write conflict at the moment of the second write instead of at
commit: `b` learns immediately that it cannot win and stops wasting work, which is how PostgreSQL
behaves (in PostgreSQL the second writer first *waits* to see whether the first commits or aborts;
here we abort at once to keep the model simple). The check against versions committed after the
snapshot catches the lost update: `r` read `x = 1` and must not overwrite the `2` it never saw.
Garbage collection keeps the newest version of every key, and any older version that some active
snapshot might still read. Once the reader `r` is gone, the version `x = 1` ended at timestamp 2,
which is at or before `c`'s snapshot, so nobody can ever see it again.
:::
:::

:::summary
- **Latches** protect in-memory structures for microseconds; **locks** protect data until commit. The **lock manager** keeps, per resource, a granted group and a FIFO wait queue, and grants compatible requests.
- **Strict 2PL** takes `S`/`X` locks before reads and writes and releases them at commit; "read then upgrade" causes **upgrade deadlocks**, avoided with `SELECT ... FOR UPDATE` or update locks.
- Deadlocks are **detected** with a waits-for graph (abort a victim) or **prevented** with timestamps: **wait-die** (old waits, young dies) and **wound-wait** (old wounds, young waits).
- **Intention locks** (IS, IX, SIX) make locking at several granularities cheap to check; **next-key (range) locking** in B+ trees prevents **phantoms**.
- **OCC** runs without locks and validates read sets against later writers at commit: no waiting, but wasted work under contention.
- **MVCC** keeps version chains so that readers read a **snapshot** and never block writers; writers conflict by first-committer- or first-updater-wins; **garbage collection** removes versions older than the oldest snapshot; **SSI** makes it serializable.
:::
