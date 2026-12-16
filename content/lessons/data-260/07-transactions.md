---
title: "Transactions"
minutes: 90
objectives:
  - "Group statements into transactions with `BEGIN`, `COMMIT` and `ROLLBACK`, in SQL and from Python"
  - "Explain each of the ACID properties and what goes wrong without it"
  - "Describe how a write-ahead log makes transactions atomic and durable, and recover from a crash with one"
  - "Recognise the isolation anomalies (lost update, dirty read, non-repeatable read, phantom, write skew) in an interleaving"
  - "Test a schedule for conflict serializability, and explain locking, deadlock, snapshot isolation and the SQL isolation levels"
---

Two things happen at 09:00:00 on payday. Your employer's system moves your salary into
your account, and at the very same moment you pay for a coffee by card. Both programs
read your balance, both compute a new one, both write it back. If the coffee's write lands
second, it overwrites the balance *before* the salary arrived, and a month's pay vanishes.
Meanwhile, somewhere in the same data centre, a server loses power halfway through moving
money between two accounts: the money has left the first account but not yet reached the
second. Banks, airlines, shops and hospitals run millions of such operations per second on
shared data, on machines that crash, and almost never lose a penny. The tool that makes
this possible is the **transaction**, and this lesson explains both what it promises and
how databases keep the promise.

## Transactions in SQL

A **transaction** is a group of operations that the database treats as one indivisible
unit: either all of them take effect, or none do. In SQL you open one with `BEGIN`, end it
successfully with `COMMIT`, or cancel it with `ROLLBACK`, which undoes everything since
`BEGIN`.

Run the set-up box first:

```sql run
DROP TABLE IF EXISTS accounts;
CREATE TABLE accounts (
    id      INTEGER PRIMARY KEY,
    owner   TEXT NOT NULL,
    balance INTEGER NOT NULL CHECK (balance >= 0)    -- in whole riyals, never negative
);
INSERT INTO accounts VALUES (1, 'Amina', 100), (2, 'Sam', 50), (3, 'Lena', 0);
SELECT * FROM accounts;
```

A transfer is two updates that must happen together:

```sql run
BEGIN;
UPDATE accounts SET balance = balance - 30 WHERE id = 1;
UPDATE accounts SET balance = balance + 30 WHERE id = 2;
COMMIT;
SELECT id, owner, balance, (SELECT SUM(balance) FROM accounts) AS total FROM accounts;
```

The total is still 150: money moved but was neither created nor destroyed. Now a change of
mind. Inside a transaction you see your own changes, and `ROLLBACK` throws them all away:

```sql run
BEGIN;
UPDATE accounts SET balance = 0;              -- oops: no WHERE clause!
SELECT 'inside the transaction' AS moment, SUM(balance) AS total FROM accounts;
ROLLBACK;
SELECT 'after ROLLBACK' AS moment, SUM(balance) AS total FROM accounts;
```

Without `BEGIN`, SQLite (like most databases) runs in **autocommit** mode: each statement
is its own little transaction, committed as soon as it finishes. That is why the first
lessons never needed `BEGIN`.

:::note If a box says "cannot start a transaction within a transaction"
All SQL boxes on this page share one database. If a box stopped with an error after its
`BEGIN`, the transaction is still open. Run a box containing just `ROLLBACK;` to close it.
:::

From Python, the `sqlite3` module lets you control transactions yourself. With
`isolation_level=None` the module adds no automatic `BEGIN`s, so you write them, and
`try`/`except` decides between commit and rollback:

```python run
import sqlite3

conn = sqlite3.connect(":memory:", isolation_level=None)
conn.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER NOT NULL "
             "CHECK (balance >= 0))")
conn.execute("INSERT INTO accounts VALUES (1, 100), (2, 50)")

def transfer(src, dst, amount):
    conn.execute("BEGIN")
    try:
        conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, dst))
        conn.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, src))
        conn.execute("COMMIT")
        print(f"moved {amount}")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        print(f"refused to move {amount}: {e}")

transfer(1, 2, 70)
transfer(1, 2, 70)      # only 30 left: the CHECK fails on the second update
print(conn.execute("SELECT * FROM accounts").fetchall())
```

The second transfer had already credited account 2 when the debit failed. The rollback
removed that credit too, so the books still balance: 30 and 120.

## ACID

The guarantees a transaction gives are summarised by the acronym **ACID**, coined by Theo
Härder and Andreas Reuter in 1983:

| Property | Promise | Without it |
|---|---|---|
| **Atomicity** | all of the transaction's changes happen, or none do | a crash mid-transfer leaves money gone from one account and not arrived in the other |
| **Consistency** | a transaction takes the database from one valid state to another; all constraints hold at commit | negative balances, dangling foreign keys |
| **Isolation** | concurrent transactions do not see each other's partial work; the result is as if they ran one at a time | the lost salary in the introduction |
| **Durability** | once `COMMIT` returns, the changes survive crashes and power cuts | a confirmed booking disappears after a reboot |

Consistency is partly the database's job (enforcing the declared constraints) and partly
yours (a transfer program that subtracts 30 and adds 40 is consistent with every
constraint and still wrong). The other three are entirely the database's job, and the rest
of this lesson is about how it does them: atomicity and durability with a **log**,
isolation with **locks** or **versions**.

## Atomicity and durability: the write-ahead log

The database's pages live on disk and are cached in the buffer pool (lesson 6). A change is
made to the cached page first and written to disk later. Two things can go wrong in a
crash: a committed transaction's changes may still be only in memory (durability broken),
or an uncommitted transaction's changes may already have reached disk (atomicity broken).

The standard solution is the **write-ahead log** (**WAL**): an append-only file that
records every change *before* the change is allowed onto the data pages. Each log record
says which transaction changed which item, with the **old value** (for undoing) and the
**new value** (for redoing). Two rules make it work:

1. **Write-ahead rule:** a changed page may be written to disk only after the log records
   describing the change are on disk.
2. **Commit rule:** a transaction is committed at the moment its **commit record** reaches
   the disk (the database forces it there with `fsync`). Only then does `COMMIT` return.

Appending to the end of a log is fast, sequential disk work, far cheaper than writing
scattered data pages, which can then be written lazily. After a crash, **recovery** reads
the log:

* **Undo** the changes of every transaction without a commit record, in reverse log
  order, so that uncommitted work that leaked onto disk is removed.
* **Redo** the changes of every transaction that has a commit record, in log order, so
  that committed work missing from the data pages is restored.

Here it is in Python. (Industrial algorithms such as ARIES are more elaborate: they redo
*everything* first, "repeating history", then undo the losers, and they log each undo step
too so that a crash *during* recovery is also safe. The simple version shows the idea.)

```python run
def recover(disk, log):
    """disk: the data as it was found after the crash.
    log: records ("write", tx, key, old, new) and ("commit", tx)."""
    data = dict(disk)
    committed = {rec[1] for rec in log if rec[0] == "commit"}
    for rec in reversed(log):                         # undo pass, backwards
        if rec[0] == "write" and rec[1] not in committed:
            _, tx, key, old, new = rec
            data[key] = old
    for rec in log:                                   # redo pass, forwards
        if rec[0] == "write" and rec[1] in committed:
            _, tx, key, old, new = rec
            data[key] = new
    return data

log = [
    ("write", "T1", "amina", 100, 70),
    ("write", "T1", "sam", 50, 80),
    ("commit", "T1"),                       # T1 committed: transfer 30 Amina -> Sam
    ("write", "T2", "sam", 80, 0),
    ("write", "T2", "lena", 0, 80),         # crash before T2's commit record
]
# On disk after the crash: T1's change to sam never reached the data pages,
# but T2's change to sam (uncommitted!) did.
disk = {"amina": 70, "sam": 0, "lena": 0}
print("on disk:     ", disk)
print("after recovery:", recover(disk, log))
```

Recovery gives Amina 70, Sam 80 and Lena 0: T1 fully applied, T2 fully undone, whatever
state the data pages happened to be in.

SQLite offers two journal designs. The default **rollback journal** copies each page's
*original* contents into a separate file before changing the page (an undo log); commit
deletes the journal, and after a crash a leftover journal is played back to restore the
old pages. **WAL mode** (`PRAGMA journal_mode = WAL`) appends the *new* pages to a
`-wal` file instead (a redo log), which lets readers keep reading the old data while a
writer works.

## Isolation: what goes wrong when transactions interleave

To be fast, a database runs many transactions at the same time, interleaving their
operations. The order in which the operations of several transactions actually happen is
called a **schedule**. Write $R_1(x)$ for "transaction 1 reads $x$" and $W_2(x)$ for
"transaction 2 writes $x$". A **serial** schedule runs one transaction completely, then
the next. Serial schedules are always safe; interleaved ones can produce **anomalies**:

| Anomaly | What happens | Example schedule |
|---|---|---|
| **Lost update** | two transactions read, then both write; one write overwrites the other | $R_1(x)\,R_2(x)\,W_1(x)\,W_2(x)$ |
| **Dirty read** | a transaction reads a value written by another that later rolls back | $W_1(x)\,R_2(x)\,\text{abort}_1$ |
| **Non-repeatable read** | reading the same item twice gives different values, because another transaction changed it in between | $R_1(x)\,W_2(x)\,\text{commit}_2\,R_1(x)$ |
| **Phantom** | running the same query twice returns new rows that another transaction inserted | `COUNT(*)` twice with an `INSERT` committed between |
| **Write skew** | two transactions read overlapping data, then update *different* items, together breaking a rule neither broke alone | the on-call doctors example below |

Python generators make good models of transactions: each `yield` is a point where the
scheduler may switch to another transaction.

```python run
def deposit(db, amount, name):
    balance = db["x"]          # read
    yield f"{name} read x = {balance}"
    db["x"] = balance + amount # write, based on the stale read
    yield f"{name} wrote x = {db['x']}"

def run(schedule, txs):
    """Run transactions step by step in the order given by schedule (a list of names)."""
    for name in schedule:
        print("  ", next(txs[name]))

db = {"x": 100}
print("Serial: T1 then T2")
run(["T1", "T1", "T2", "T2"],
    {"T1": deposit(db, 10, "T1"), "T2": deposit(db, 20, "T2")})
print("final x =", db["x"])

db = {"x": 100}
print("Interleaved: R1 R2 W1 W2")
run(["T1", "T2", "T1", "T2"],
    {"T1": deposit(db, 10, "T1"), "T2": deposit(db, 20, "T2")})
print("final x =", db["x"], " <- the deposit of 10 is lost")
```

Note that the easy fix for this particular case is to let the database do the arithmetic,
`UPDATE accounts SET balance = balance + 10`, which reads and writes in one statement. But
the general problem remains whenever a program reads, thinks, then writes.

## Serializability

The gold standard of isolation is **serializability**: a schedule is acceptable if its
effect is the same as *some* serial schedule of the same transactions. Checking "same
effect" directly is hard, so databases use a stronger, easily tested condition.

Two operations **conflict** if they belong to different transactions, touch the same item,
and at least one is a write. Swapping two adjacent non-conflicting operations never changes
the outcome; swapping conflicting ones might. A schedule is **conflict serializable** if
non-conflicting swaps can turn it into a serial schedule. The test:

1. Draw a **precedence graph** with one node per transaction.
2. For each pair of conflicting operations, draw an edge from the transaction whose
   operation comes first to the one whose operation comes second.
3. The schedule is conflict serializable **if and only if the graph has no cycle**. Any
   topological order of the graph is an equivalent serial order.

For the lost update $R_1(x)\,R_2(x)\,W_1(x)\,W_2(x)$: $R_1(x)$ before $W_2(x)$ gives
$T_1 \to T_2$; $R_2(x)$ before $W_1(x)$ gives $T_2 \to T_1$. A cycle, so the schedule is not
serializable, as we saw.

:::example Is this schedule serializable?
**Problem.** Test $R_1(a)\;W_2(a)\;R_2(b)\;R_3(b)\;W_1(b)\;W_3(c)\;R_2(c)$.

**Plan.** List the conflicting pairs, draw the edges, look for a cycle.

**Solution.**

1. On item $a$: $R_1(a)$ then $W_2(a)$: edge $T_1 \to T_2$.
2. On item $b$: $R_2(b)$ then $W_1(b)$: edge $T_2 \to T_1$. ($R_3(b)$ then $W_1(b)$:
   edge $T_3 \to T_1$. Two reads never conflict.)
3. On item $c$: $W_3(c)$ then $R_2(c)$: edge $T_3 \to T_2$.
4. $T_1 \to T_2 \to T_1$ is a cycle.

```python run
import networkx as nx

schedule = [("T1", "R", "a"), ("T2", "W", "a"), ("T2", "R", "b"), ("T3", "R", "b"),
            ("T1", "W", "b"), ("T3", "W", "c"), ("T2", "R", "c")]
g = nx.DiGraph()
g.add_nodes_from(t for t, _, _ in schedule)
for i, (ti, oi, xi) in enumerate(schedule):
    for tj, oj, xj in schedule[i + 1:]:
        if ti != tj and xi == xj and "W" in (oi, oj):
            g.add_edge(ti, tj)
print("edges:", sorted(g.edges))
if nx.is_directed_acyclic_graph(g):
    print("serializable, equivalent to", list(nx.topological_sort(g)))
else:
    print("NOT serializable; cycle:", nx.find_cycle(g))
```

**Check.** The cycle between $T_1$ and $T_2$ means no serial order can respect both
"$T_1$ read $a$ before $T_2$ changed it" and "$T_2$ read $b$ before $T_1$ changed it".
If $W_1(b)$ were moved before $R_2(b)$, the second edge would reverse, the graph would be
acyclic, and the schedule would be equivalent to $T_3, T_1, T_2$.
:::

## How databases provide isolation

**Two-phase locking (2PL).** Before reading an item, a transaction takes a **shared lock**
(S) on it; before writing, an **exclusive lock** (X). Many transactions may share an S lock,
but an X lock excludes all others, so a transaction asking for a conflicting lock must
wait. The "two phases" rule: a transaction acquires locks in a growing phase and releases
them in a shrinking phase, and never acquires a lock after releasing one. Every schedule
that 2PL allows is conflict serializable. **Strict 2PL**, used in practice, holds every
lock until commit or rollback, which also prevents dirty reads.

Locking brings a new danger: **deadlock**. $T_1$ holds a lock on $a$ and waits for $b$;
$T_2$ holds $b$ and waits for $a$. Neither can ever proceed. Databases detect this by
keeping a **waits-for graph** (an edge $T_i \to T_j$ when $T_i$ waits for a lock $T_j$
holds) and looking for a cycle, then abort one transaction, the "victim", whose program
must retry.

```python run
def find_deadlock(waits_for):
    """Return a list of transactions forming a cycle, or None (depth-first search)."""
    state = {}                                   # missing: unvisited, 1: on path, 2: done
    def dfs(t, path):
        state[t] = 1
        path.append(t)
        for u in sorted(waits_for.get(t, ())):
            if state.get(u) == 1:                # back to a transaction on the path
                return path[path.index(u):]
            if u not in state:
                cycle = dfs(u, path)
                if cycle:
                    return cycle
        state[t] = 2
        path.pop()
        return None
    for t in sorted(waits_for):
        if t not in state:
            cycle = dfs(t, [])
            if cycle:
                return cycle
    return None

print(find_deadlock({"T1": {"T2"}, "T2": {"T3"}, "T3": set()}))          # a queue, no deadlock
print(find_deadlock({"T1": {"T2"}, "T2": {"T3"}, "T3": {"T1"}, "T4": {"T1"}}))
```

Programs can often avoid deadlock altogether by a simple discipline:

:::example Two transfers in opposite directions
**Problem.** At the same moment, T1 transfers 10 from account A to account B and T2
transfers 5 from B to A. Each transaction locks the account it debits, then the account
it credits, under strict 2PL. Trace what happens, and fix it.

**Plan.** Step through the lock requests in the order they arrive, keeping track of who
holds what and who waits for whom.

**Solution.**

1. T1 asks for X(A): granted. T2 asks for X(B): granted.
2. T1 asks for X(B): B is held by T2, so T1 waits. Waits-for edge T1 → T2.
3. T2 asks for X(A): A is held by T1, so T2 waits. Edge T2 → T1.
4. The waits-for graph has the cycle T1 → T2 → T1: deadlock. The database aborts one of
   them, say T2, which releases B; T1 finishes; T2's program must retry.
5. The fix: make every transaction lock accounts in **one global order**, for example by
   increasing account number, whatever the direction of the transfer. Then both T1 and T2
   ask for A first; whoever gets it also gets B, and the other simply waits its turn.

```python run
def lock_requests(debit, credit, ordered):
    first, second = (sorted([debit, credit]) if ordered else [debit, credit])
    return [first, second]

for ordered in (False, True):
    t1 = lock_requests("A", "B", ordered)       # T1: A -> B
    t2 = lock_requests("B", "A", ordered)       # T2: B -> A
    # Interleave: each takes its first lock, then asks for its second.
    held = {}
    waits = {}
    for tx, locks in (("T1", t1), ("T2", t2)):
        if locks[0] not in held:
            held[locks[0]] = tx
        else:
            waits[tx] = held[locks[0]]           # blocked on its very first lock
    for tx, locks in (("T1", t1), ("T2", t2)):
        if tx not in waits:
            owner = held.get(locks[1])
            if owner and owner != tx:
                waits[tx] = owner
    cycle = any(waits.get(waits.get(t)) == t for t in waits)
    print("ordered" if ordered else "unordered", "locks:", t1, t2,
          "| waits-for:", waits, "| deadlock:", cycle)
```

**Check.** Without ordering, each transaction waits for the other: a cycle. With
ordering, T2's very first request (for A) waits behind T1, so T2 holds nothing that T1
needs; the waits-for graph is a single edge, and T1 can finish. A cycle needs someone to
hold one lock while waiting for another *in the opposite order*, and a global order makes
that impossible.
:::

**Multiversion concurrency control (MVCC).** Instead of making readers wait for writers,
the database keeps several versions of each row. Each transaction reads from a
**snapshot**: the committed data as of the moment it started. Readers never block writers
and writers never block readers. Two concurrent transactions that write the *same* row
cannot both commit ("first committer wins"; the other is aborted). This scheme is
**snapshot isolation**, used by PostgreSQL, Oracle, MySQL's InnoDB and SQLite's WAL mode
for readers. It prevents dirty reads, non-repeatable reads and lost updates, but not
**write skew**:

```python run
# A hospital rule: at least one doctor must be on call.
db = {"alice": True, "bob": True}

def go_off_call(snapshot, me):
    """Runs against its own snapshot; returns the writes it wants to commit."""
    on_call = sum(snapshot.values())
    if on_call >= 2:                     # "someone else is still on call, so I may leave"
        return {me: False}
    return {}

snap1, snap2 = dict(db), dict(db)        # both start at the same moment
w1 = go_off_call(snap1, "alice")
w2 = go_off_call(snap2, "bob")
# First-committer-wins only rejects writes to the SAME item; these touch different rows.
assert not (w1.keys() & w2.keys())
db.update(w1)
db.update(w2)
print(db, "-> doctors on call:", sum(db.values()))
```

Each transaction saw two doctors and correctly concluded that it could leave; together
they left nobody. No serial order produces this (the second would have seen only one
doctor). PostgreSQL's `SERIALIZABLE` level adds **serializable snapshot isolation** (SSI),
which tracks such read–write dependencies and aborts one of the transactions.

### Isolation levels

Full serializability costs throughput, so SQL lets each transaction choose a weaker
**isolation level** and accept some anomalies. The SQL standard defines four, by the
anomalies they rule out:

| Level | Dirty read | Non-repeatable read | Phantom |
|---|---|---|---|
| `READ UNCOMMITTED` | possible | possible | possible |
| `READ COMMITTED` | prevented | possible | possible |
| `REPEATABLE READ` | prevented | prevented | possible |
| `SERIALIZABLE` | prevented | prevented | prevented |

Real systems vary. PostgreSQL's default is `READ COMMITTED`, its `REPEATABLE READ` is
snapshot isolation, and its `SERIALIZABLE` is true serializability via SSI. MySQL's InnoDB
defaults to `REPEATABLE READ`. SQLite allows only one writer at a time and gives
serializable transactions; `BEGIN IMMEDIATE` takes the write lock at the start rather than
at the first write, which avoids a common deadlock between two transactions that both read
and then try to write. Whatever the level, a program must be ready for a transaction to be
aborted (deadlock victim, serialization failure, busy database) and **retry it**.

Within a transaction, a **savepoint** marks a point you can roll back to without
abandoning the whole transaction:

```sql run
BEGIN;
UPDATE accounts SET balance = balance + 5 WHERE id = 3;
SAVEPOINT before_bonus;
UPDATE accounts SET balance = balance + 1000 WHERE id = 3;
ROLLBACK TO before_bonus;       -- undo only the bonus
COMMIT;
SELECT owner, balance FROM accounts WHERE id = 3;
```

:::warning Common mistakes
1. **Forgetting the transaction.** Two separate autocommitted `UPDATE`s are not atomic: a
   crash or an error between them leaves half a transfer.
2. **Reading, computing in the program, then writing**, which invites lost updates. Do the
   arithmetic in the `UPDATE` (`SET balance = balance - 30`), or lock the row first.
3. **Catching an error and committing anyway.** After a failure inside a transaction,
   `ROLLBACK`, and decide in the program whether to retry.
4. **Long transactions.** A transaction that waits for user input holds its locks (or its
   old snapshot) the whole time, blocking or slowing everyone else. Keep transactions
   short and never wait for a person inside one.
5. **Assuming the default level is serializable.** In PostgreSQL and many others it is
   not; write skew and non-repeatable reads are possible unless you ask for more.
6. **Not retrying aborted transactions.** Deadlock victims and serialization failures
   are normal events in a busy database, not bugs; the right response is to run the
   transaction again.
:::

:::quiz Quick check
- q: "A transfer debits one account, then the server loses power before the credit. After restart, the debit has been undone. Which ACID property is at work?"
  options: ["Atomicity", "Consistency", "Isolation", "Durability"]
  answer: A
  solution: |
    1. The transaction did not commit, so none of its changes may survive.
    2. Undoing the partial debit enforces all-or-nothing: **atomicity**.
    3. Durability is about *committed* changes surviving; isolation is about concurrent transactions; consistency is about constraints holding.
- q: "In the log `W1(x: 5→7), W2(y: 1→2), C1, W2(x: 7→9)` (C1 = commit of T1), the system crashes. What values does recovery produce?"
  options: ["x = 9, y = 2", "x = 7, y = 1", "x = 5, y = 1", "x = 7, y = 2"]
  answer: B
  solution: |
    1. T2 has no commit record, so its writes are undone in reverse order: x goes back from 9 to 7, and y from 2 to 1.
    2. T1 has a commit record, so its write is redone: x = 7.
    3. Result **x = 7, y = 1**. A keeps uncommitted work; C undoes committed work; D undoes only part of T2.
- q: "Which anomalies are shown? Select all that apply. Schedule: `R1(x) W2(x) C2 R1(x)`, where T1 reads two different values of x."
  type: multi
  options: ["Non-repeatable read", "Dirty read", "The schedule is not conflict serializable", "Lost update"]
  answer: [A, C]
  solution: |
    1. T1 reads x twice and T2 changed and committed x in between: a **non-repeatable read** (A).
    2. T2 committed before T1's second read, so nothing read was uncommitted: not a dirty read (B).
    3. Edges: R1(x) before W2(x) gives T1 → T2; W2(x) before the second R1(x) gives T2 → T1. A cycle, so not conflict serializable (C).
    4. T1 writes nothing, so no update is lost (D).
- q: "Under snapshot isolation, two transactions each read both doctors' rows and each updates a *different* row. What happens?"
  options: ["The second to commit is aborted because they conflict", "Both commit, and the result may break a rule neither broke alone (write skew)", "Both wait forever (deadlock)", "The second sees the first's change in its snapshot"]
  answer: B
  solution: |
    1. Snapshot isolation aborts a transaction only when two concurrent transactions write the *same* item.
    2. Here they write different rows, so both commit.
    3. Each decided based on a snapshot that did not include the other's change, so together they can break the rule: **write skew**. D is wrong because a snapshot never changes during the transaction.
:::

## Exercises

:::exercise [easy] A transfer in SQL
The starter resets an `accounts` table. Add a transaction that moves 30 from Amina
(account 1) to Lena (account 3).

```sql starter
DROP TABLE IF EXISTS accounts;
CREATE TABLE accounts (id INTEGER PRIMARY KEY, owner TEXT NOT NULL,
                       balance INTEGER NOT NULL CHECK (balance >= 0));
INSERT INTO accounts VALUES (1, 'Amina', 100), (2, 'Sam', 50), (3, 'Lena', 0);
-- your transaction here

SELECT * FROM accounts;
```

```sql tests
DROP TABLE IF EXISTS temp.checks;
CREATE TEMP TABLE checks (
  a CONSTRAINT "Amina should have 70" CHECK (a IS 1),
  b CONSTRAINT "Lena should have 30" CHECK (b IS 1),
  c CONSTRAINT "Sam should still have 50 and the total must stay 150" CHECK (c IS 1)
);
INSERT INTO checks SELECT
  (SELECT balance FROM accounts WHERE id = 1) = 70,
  (SELECT balance FROM accounts WHERE id = 3) = 30,
  (SELECT balance FROM accounts WHERE id = 2) = 50 AND (SELECT SUM(balance) FROM accounts) = 150;
```

:::solution
```sql
DROP TABLE IF EXISTS accounts;
CREATE TABLE accounts (id INTEGER PRIMARY KEY, owner TEXT NOT NULL,
                       balance INTEGER NOT NULL CHECK (balance >= 0));
INSERT INTO accounts VALUES (1, 'Amina', 100), (2, 'Sam', 50), (3, 'Lena', 0);
BEGIN;
UPDATE accounts SET balance = balance - 30 WHERE id = 1;
UPDATE accounts SET balance = balance + 30 WHERE id = 3;
COMMIT;
SELECT * FROM accounts;
```
`BEGIN` and `COMMIT` make the two updates one atomic unit. Writing `balance - 30` rather
than a computed number (`SET balance = 70`) keeps the update correct even if the balance
changed since you last looked.
:::
:::

:::exercise [easy] Make the Python transfer atomic
The starter's `transfer` runs in autocommit mode, so when the debit fails, the credit has
already been committed: money is created. Make it atomic: wrap the two updates in a
transaction, roll back on `sqlite3.IntegrityError`, and then raise
`ValueError("insufficient funds")`.

```python starter
import sqlite3

def make_bank():
    conn = sqlite3.connect(":memory:", isolation_level=None)   # autocommit: we control BEGIN
    conn.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER NOT NULL "
                 "CHECK (balance >= 0))")
    conn.execute("INSERT INTO accounts VALUES (1, 100), (2, 50)")
    return conn

def transfer(conn, src, dst, amount):
    conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, dst))
    conn.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, src))

def balances(conn):
    return dict(conn.execute("SELECT id, balance FROM accounts").fetchall())
```

```python tests
conn = make_bank()
transfer(conn, 1, 2, 40)
assert balances(conn) == {1: 60, 2: 90}, balances(conn)
try:
    transfer(conn, 1, 2, 500)
    assert False, "transferring 500 from an account holding 60 should raise ValueError"
except ValueError as e:
    assert "insufficient" in str(e)
assert balances(conn) == {1: 60, 2: 90}, f"the failed transfer must change nothing: {balances(conn)}"
assert not conn.in_transaction, "the transaction must be closed after a failure"
transfer(conn, 2, 1, 90)
assert balances(conn) == {1: 150, 2: 0}, "the connection must still work after a rollback"
```

:::solution
```python
import sqlite3

def make_bank():
    conn = sqlite3.connect(":memory:", isolation_level=None)
    conn.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, balance INTEGER NOT NULL "
                 "CHECK (balance >= 0))")
    conn.execute("INSERT INTO accounts VALUES (1, 100), (2, 50)")
    return conn

def transfer(conn, src, dst, amount):
    conn.execute("BEGIN")
    try:
        conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, dst))
        conn.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, src))
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        raise ValueError("insufficient funds")
    conn.execute("COMMIT")

def balances(conn):
    return dict(conn.execute("SELECT id, balance FROM accounts").fetchall())
```
The `CHECK (balance >= 0)` constraint detects the overdraft, but only the transaction
makes the credit disappear with it. Translating the low-level `IntegrityError` into a
`ValueError` with a clear message is good practice (prog-113): callers of `transfer` should
not need to know about SQL constraints. `conn.in_transaction` is `True` between `BEGIN` and
`COMMIT`/`ROLLBACK`, so the test can check that nothing was left open.
:::
:::

:::exercise [medium] Crash recovery
Write `recover(disk, log)` as in the lesson, but with three kinds of record:
`("write", tx, key, old, new)`, `("commit", tx)` and `("abort", tx)`. A transaction that
aborted before the crash has already been rolled back by the system, but its writes may or
may not have reached the disk, so undo it like any other uncommitted transaction. Return
the recovered data as a new dictionary; do not change `disk`. Undo first, then redo, as in
the lesson, and think about why that order matters for item `c` in the first test.

```python starter
def recover(disk, log):
    pass
```

```python tests
log = [("write", "T1", "a", 1, 2), ("write", "T2", "b", 10, 20), ("commit", "T1"),
       ("write", "T2", "a", 2, 3), ("write", "T3", "c", 0, 5), ("abort", "T3"),
       ("write", "T4", "c", 0, 7), ("commit", "T4")]
disk = {"a": 3, "b": 10, "c": 5}
assert recover(disk, log) == {"a": 2, "b": 10, "c": 7}, recover(disk, log)
assert disk == {"a": 3, "b": 10, "c": 5}, "do not modify the input"
assert recover({"x": 1}, []) == {"x": 1}
twice = [("write", "T1", "x", 0, 1), ("write", "T1", "x", 1, 2)]
assert recover({"x": 2}, twice) == {"x": 0}, "undo in reverse order restores the oldest value"
```

:::solution
```python
def recover(disk, log):
    data = dict(disk)
    committed = {rec[1] for rec in log if rec[0] == "commit"}
    for rec in reversed(log):                # undo uncommitted work, backwards
        if rec[0] == "write" and rec[1] not in committed:
            data[rec[2]] = rec[3]
    for rec in log:                          # redo committed work, forwards
        if rec[0] == "write" and rec[1] in committed:
            data[rec[2]] = rec[4]
    return data
```
An aborted transaction never has a commit record, so it falls into the undo pass with the
transactions that were cut off by the crash. The order of the passes matters for `c`: T3
wrote it and aborted, *then* T4 wrote it and committed (with strict locking, T4 could only
touch `c` after T3 had finished). Redoing first would set `c` to 7 and then undoing T3 would
wrongly put back 0; undoing first and redoing second leaves T4's 7, the last committed
value. Undo must run **backwards**: if a transaction
wrote `x` twice (0 → 1 → 2), undoing forwards restores 0 and then 1, leaving the wrong
value 1; undoing backwards restores 1 and then 0, the true original. Real systems
also write **checkpoints** so that recovery need not read the log from the very beginning.
:::
:::

:::exercise [medium] Find the conflicts
A schedule is a list of `(tx, op, item)` triples, with `op` either `"R"` or `"W"`. Write
`precedence_edges(schedule)` returning the set of edges `(Ti, Tj)` of the precedence
graph: one edge for each pair of conflicting operations, from the transaction whose
operation comes first.

```python starter
def precedence_edges(schedule):
    pass
```

```python tests
lost_update = [("T1", "R", "x"), ("T2", "R", "x"), ("T1", "W", "x"), ("T2", "W", "x")]
assert precedence_edges(lost_update) == {("T1", "T2"), ("T2", "T1")}
reads = [("T1", "R", "x"), ("T2", "R", "x")]
assert precedence_edges(reads) == set(), "two reads never conflict"
same_tx = [("T1", "R", "x"), ("T1", "W", "x")]
assert precedence_edges(same_tx) == set(), "operations of one transaction never conflict"
ex = [("T1", "R", "a"), ("T2", "W", "a"), ("T2", "R", "b"), ("T3", "R", "b"),
      ("T1", "W", "b"), ("T3", "W", "c"), ("T2", "R", "c")]
assert precedence_edges(ex) == {("T1", "T2"), ("T2", "T1"), ("T3", "T1"), ("T3", "T2")}
```

:::solution
```python
def precedence_edges(schedule):
    edges = set()
    for i, (ti, oi, xi) in enumerate(schedule):
        for tj, oj, xj in schedule[i + 1:]:
            if ti != tj and xi == xj and (oi == "W" or oj == "W"):
                edges.add((ti, tj))
    return edges
```
The three conditions of a conflict are exactly the three tests in the `if`. Looking only
at later operations (`schedule[i + 1:]`) gives each edge its direction: from the earlier
operation's transaction to the later one's. The double loop is $O(n^2)$ in the length of
the schedule, fine for analysis; a real scheduler instead tracks, per item, the last
writer and the readers since then.
:::
:::

:::exercise [hard] A serial order, if one exists
Write `serial_order(schedule)` that returns an equivalent serial order of the
transactions (a list) if the schedule is conflict serializable, and `None` otherwise.
Build the precedence graph and sort it topologically with **Kahn's algorithm**: repeatedly
take a transaction with no incoming edges from those remaining; when several are ready,
take the smallest name first. Include every transaction that appears in the schedule. Do
not use `networkx`.

```python starter
def serial_order(schedule):
    pass
```

```python tests
assert serial_order([("T1", "R", "x"), ("T2", "R", "x"), ("T1", "W", "x"), ("T2", "W", "x")]) is None
assert serial_order([("T2", "R", "x"), ("T2", "W", "x"), ("T1", "R", "x")]) == ["T2", "T1"]
ok = [("T1", "R", "a"), ("T2", "W", "a"), ("T3", "R", "b"), ("T1", "W", "b"),
      ("T3", "W", "c"), ("T2", "R", "c")]
assert serial_order(ok) == ["T3", "T1", "T2"], serial_order(ok)
assert serial_order([("T2", "R", "x"), ("T1", "R", "y")]) == ["T1", "T2"], "no edges: sorted names"
three_cycle = [("T1", "W", "a"), ("T2", "R", "a"), ("T2", "W", "b"), ("T3", "R", "b"),
               ("T3", "W", "c"), ("T1", "R", "c")]
assert serial_order(three_cycle) is None
```

:::hint
Count the incoming edges of each transaction (its **in-degree**). Put every transaction
with in-degree 0 in a "ready" set. Remove the smallest ready transaction, append it to the
order, and decrease the in-degree of each transaction it points to, adding any that reach
0 to the ready set. If the order ends shorter than the number of transactions, the rest
are stuck on a cycle.
:::

:::solution
```python
def serial_order(schedule):
    txs = sorted({t for t, _, _ in schedule})
    edges = set()
    for i, (ti, oi, xi) in enumerate(schedule):
        for tj, oj, xj in schedule[i + 1:]:
            if ti != tj and xi == xj and "W" in (oi, oj):
                edges.add((ti, tj))
    indeg = {t: 0 for t in txs}
    out = {t: [] for t in txs}
    for a, b in edges:
        indeg[b] += 1
        out[a].append(b)
    ready = [t for t in txs if indeg[t] == 0]
    order = []
    while ready:
        ready.sort()
        t = ready.pop(0)                 # smallest ready name
        order.append(t)
        for u in out[t]:
            indeg[u] -= 1
            if indeg[u] == 0:
                ready.append(u)
    return order if len(order) == len(txs) else None
```
A transaction with no incoming edges has no conflicting operation that must come *after*
another transaction's, so it can safely run first. Removing it may free others. If a cycle
exists, every transaction on it always has an incoming edge from another one on it, so
none ever becomes ready and the order comes out short. In `ok`, the edges are
$T_1 \to T_2$ (item $a$), $T_3 \to T_1$ (item $b$) and $T_3 \to T_2$ (item $c$), so the only
serial order is $T_3, T_1, T_2$.
:::
:::

:::exercise [hard] A lock manager
Write a class `LockManager` with:

* `acquire(tx, item, mode)` with `mode` `"S"` or `"X"`: grant the lock and return `True`
  if it is compatible with the locks other transactions hold on `item`; otherwise return
  `False` (the caller would wait). Shared locks are compatible with each other; an
  exclusive lock is compatible with nothing held by others. A transaction asking again
  for a lock it already holds gets `True`; a transaction holding `"S"` may **upgrade** to
  `"X"` only if no other transaction holds a lock on the item. Holding `"X"` also
  satisfies a request for `"S"`.
* `release_all(tx)`: release every lock of `tx` (strict 2PL releases at commit).
* `holders(item)`: a dictionary from transaction to mode for that item.

```python starter
class LockManager:
    def __init__(self):
        pass

    def acquire(self, tx, item, mode):
        pass

    def release_all(self, tx):
        pass

    def holders(self, item):
        pass
```

```python tests
lm = LockManager()
assert lm.acquire("T1", "x", "S") and lm.acquire("T2", "x", "S"), "shared locks are compatible"
assert not lm.acquire("T3", "x", "X"), "X conflicts with the S locks held by T1 and T2"
assert not lm.acquire("T1", "x", "X"), "T1 cannot upgrade while T2 also holds S"
lm.release_all("T2")
assert lm.acquire("T1", "x", "X"), "now T1 is the only holder and may upgrade"
assert lm.holders("x") == {"T1": "X"}
assert lm.acquire("T1", "x", "S"), "X already covers S"
assert lm.holders("x") == {"T1": "X"}, "asking for S must not downgrade an X lock"
assert not lm.acquire("T2", "x", "S"), "S conflicts with another transaction's X"
assert lm.acquire("T2", "y", "X")
lm.release_all("T1")
assert lm.holders("x") == {} and lm.acquire("T3", "x", "X")
assert lm.holders("y") == {"T2": "X"}
```

:::hint
Store `self.locks` as a dictionary from item to a dictionary `{tx: mode}`. In `acquire`,
first look at the *other* holders: if any holds `"X"`, refuse; if you want `"X"` and there
are any others at all, refuse. Otherwise record the stronger of the old and new modes.
:::

:::solution
```python
class LockManager:
    def __init__(self):
        self.locks = {}                          # item -> {tx: "S" or "X"}

    def acquire(self, tx, item, mode):
        held = self.locks.setdefault(item, {})
        others = {t: m for t, m in held.items() if t != tx}
        if any(m == "X" for m in others.values()):
            return False                         # someone else writes this item
        if mode == "X" and others:
            return False                         # writers need the item to themselves
        if held.get(tx) != "X":                  # never downgrade X to S
            held[tx] = mode
        return True

    def release_all(self, tx):
        for held in self.locks.values():
            held.pop(tx, None)

    def holders(self, item):
        return dict(self.locks.get(item, {}))
```
The whole compatibility matrix (S–S yes; S–X, X–S, X–X no) is in the two `if` tests, applied
only to *other* transactions, since a transaction never conflicts with itself. Upgrades are
a classic source of deadlock: if T1 and T2 both hold S on `x` and both ask for X, each waits
for the other. That is why systems offer "update" locks, or why SQLite has
`BEGIN IMMEDIATE`, which takes the write lock up front. A real lock manager also keeps a
**queue** of waiting requests per item, grants them fairly when locks are released, and
feeds the waits-for graph used for deadlock detection.
:::
:::

:::summary
- A **transaction** groups operations into one unit: `BEGIN`, then `COMMIT` to keep everything or `ROLLBACK` to undo everything. Without `BEGIN`, each statement autocommits.
- **ACID**: **atomicity** (all or nothing), **consistency** (constraints hold), **isolation** (as if alone), **durability** (committed means permanent).
- A **write-ahead log** records old and new values before data pages change; a transaction commits when its commit record is on disk. Recovery **redoes** committed transactions and **undoes** the rest, backwards.
- Interleaving causes **lost updates**, **dirty reads**, **non-repeatable reads**, **phantoms** and **write skew**.
- A schedule is **conflict serializable** if and only if its **precedence graph** is acyclic; a topological order gives the equivalent serial schedule.
- **Strict two-phase locking** guarantees serializability but can **deadlock** (cycles in the waits-for graph; a victim is aborted). **MVCC** gives each transaction a snapshot; **snapshot isolation** still allows write skew.
- SQL **isolation levels** trade anomalies for speed; defaults differ between systems, so know yours, keep transactions short and be ready to retry.
:::
