---
title: "Recovery and write-ahead logging"
minutes: 110
objectives:
  - "Explain the steal/no-steal and force/no-force policies and why most engines choose steal and no-force"
  - "Describe log sequence numbers, page LSNs, the write-ahead and commit rules, and group commit"
  - "Trace ARIES recovery: analysis, redo by repeating history, and undo with compensation log records"
  - "Explain fuzzy checkpoints and why recovery must survive a crash during recovery"
  - "Relate ARIES to SQLite's rollback journal and WAL mode, and to file-system journaling"
---

At 14:03:07.412 a cleaner unplugs the wrong server. At that instant the database had 40,000
pages in its buffer pool, 6,000 of them changed but not yet written; 300 transactions were
running; 12 had just been told "committed" and their changes existed only in memory; and the disk
had just finished writing a page that contained a change from a transaction that was *never* going
to commit. Five minutes later the machine boots, and the database must make exactly the committed
work durable and make every trace of the uncommitted work disappear, without knowing which pages
reached the disk. In data-260 you recovered a toy log with an undo pass and a redo pass; in
sys-241 you saw file systems solve a simpler version of this problem with journaling. This lesson
is about **ARIES** (Mohan, Haderle, Lindsay, Pirahesh and Schwarz, 1992), the recovery algorithm
behind IBM DB2, Microsoft SQL Server and many others, and the reasons for each of its parts.

## Buffer policies: steal and force

Recovery is hard because of two freedoms the buffer manager (lesson 1) would like to have.

* **Steal**: may the buffer manager write a dirty page to disk *before* the transaction that
  changed it commits? If yes (steal), a big transaction can change more pages than fit in memory,
  and eviction is free to choose any victim. But uncommitted data may then be on disk at a crash,
  so recovery needs **undo** information.
* **Force**: must every page a transaction changed be written to disk *at* commit? If yes (force),
  committed data is always on disk. But commit then waits for many random page writes, and a hot
  page changed by 1,000 transactions is written 1,000 times. With no-force, committed changes may
  be only in memory at a crash, so recovery needs **redo** information.

| | Force | No-force |
|---|---|---|
| **No-steal** | no undo, no redo; slow commits, memory-limited transactions | redo only |
| **Steal** | undo only | **undo and redo**: fastest, most flexible, most complex |

Almost every serious engine chooses **steal + no-force** and pays with a more elaborate log.
(SQLite's rollback journal is a notable exception, discussed at the end.)

## The log: LSNs and the two rules

The log is a sequence of records, each identified by a **log sequence number** (**LSN**), a
number that increases with each record (in real systems, often the record's byte offset in the log).
The records that matter:

* **Update**: `(LSN, tx, prevLSN, page, offset, before-image, after-image)`. **prevLSN** points to the
  same transaction's previous record, so each transaction's records form a backwards linked list.
* **Commit**, **abort** and **end** (the transaction is completely finished, including any
  rollback).
* **Compensation log record** (**CLR**): written when an update is *undone*, during a rollback or
  during recovery. It describes the undo as a redo-only change, and carries **undoNextLSN**: the
  next record of this transaction still to be undone. CLRs are never undone themselves.
* **Checkpoint** records (next section).

Every page carries a **pageLSN**: the LSN of the latest log record whose change is reflected in the
page. The log manager tracks **flushedLSN**, the highest LSN already forced to disk. Two rules make
steal + no-force safe:

1. **Write-ahead rule (undo safety):** before a page is written to disk, all log records up to its
   pageLSN must be on disk: $\text{pageLSN} \le \text{flushedLSN}$. So any uncommitted change that
   reaches the disk has its before-image in the log.
2. **Commit rule (redo safety):** a transaction is committed when its commit record, and therefore
   all its earlier records, are on disk. `COMMIT` returns only after that `fsync`. So any committed
   change missing from the data pages has its after-image in the log.

Forcing the log at every commit costs one `fsync`, typically 0.1–10 ms. **Group commit** amortises
it: commits that arrive while a flush is in progress wait for the *next* flush and share it. One
`fsync` then makes dozens of transactions durable at once.

:::example How much does group commit help?
**Problem.** A database's log device completes an `fsync` in 2 ms. Transactions arrive steadily at
10,000 per second. Without group commit each commit needs its own `fsync`; with group commit, every
commit that arrives during one flush joins the next. What throughput and latency result?

**Plan.** Without batching, the device limits throughput to $1 / 2\text{ ms}$. With batching,
count how many commits arrive per flush.

**Solution.**

1. Without group commit: at most $1000 / 2 = 500$ commits per second. Arrivals at 10,000 per second
   pile up without limit: the system is overloaded and latency grows and grows.
2. With group commit: during each 2 ms flush, $10{,}000 \times 0.002 = 20$ commits arrive; the next
   flush carries all 20. The device still performs 500 flushes per second, but each carries 20
   commits: 10,000 commits per second, enough.
3. A commit waits for the end of the current flush (up to 2 ms, about 1 ms on average) and then its
   own flush (2 ms): about 3 ms on average, at most 4 ms.

**Check.** Throughput rose twentyfold at the cost of about 1 ms of extra latency. That trade is why
PostgreSQL, MySQL and every log-based store batch commits, and why a database on a device with a
slow `fsync` can still commit thousands of transactions per second.
:::

## Checkpoints

Without help, recovery would have to read the log from the very beginning. A **checkpoint** bounds
the work. A naive checkpoint stops all activity and flushes every dirty page, which can freeze the
system for minutes. ARIES uses a **fuzzy checkpoint** that stops nothing: it writes a checkpoint
record containing copies of two in-memory tables.

* The **transaction table** (or **active transaction table**, ATT): every running transaction,
  with its status and **lastLSN**, the LSN of its most recent record.
* The **dirty page table** (**DPT**): every page in the buffer pool whose memory copy differs from
  disk, with its **recLSN**: the LSN of the *first* change that made it dirty. Any change to the
  page older than its recLSN is certainly on disk already.

Pages are *not* flushed at the checkpoint; a background writer flushes dirty pages continuously,
which keeps recLSNs moving forward. After a crash, recovery starts from the last complete
checkpoint, and the log before $\min(\text{recLSN})$ and before the first record of the oldest
active transaction is never needed again, so it can be archived or recycled.

## ARIES recovery: analysis, redo, undo

ARIES recovers in three passes, built on three principles: **write-ahead logging**, **repeating
history during redo** (redo *everything*, including the losers' changes, to bring the database back
to its exact state at the crash) and **logging changes during undo** (CLRs make undo itself
recoverable).

1. **Analysis** (forwards from the last checkpoint). Start from the checkpoint's ATT and DPT. For
   every record: an update or CLR makes its transaction active (lastLSN = this LSN) and adds its page
   to the DPT if absent (recLSN = this LSN); a commit marks the transaction committed; an end removes
   it. At the end, the transactions still in the table without a commit are the **losers**.
2. **Redo** (forwards from $\min(\text{recLSN})$ in the DPT). Re-apply each update and CLR *unless*
   the change is certainly on the page already:
   * its page is not in the DPT, or
   * its LSN is below the page's recLSN, or
   * the page's on-disk **pageLSN is at least the record's LSN** (this check needs a page read; the
     first two do not).
   Redo sets the pageLSN, so a second redo of the same record is skipped: redo is **idempotent**.
3. **Undo** (backwards). Roll back all losers together: repeatedly take the largest LSN still to be
   undone among them. For an update, restore its before-image, write a CLR whose undoNextLSN is the
   update's prevLSN, and continue from prevLSN. For a CLR (written before an earlier crash), jump to
   its undoNextLSN: that work is already undone. When a transaction's chain is exhausted, write its
   end record.

Why redo the losers' changes only to undo them a moment later? Because it keeps every page in a
state that matches the log exactly, so undo can work with *logical* operations and fine-grained
locks (undo "remove key 42 from this B+ tree", wherever a split has since moved it), and because
it makes the algorithm simple and uniform. Here is ARIES in miniature, with a buffer pool that
steals pages, a log that is forced only at commit and when the write-ahead rule demands it, a
fuzzy checkpoint and a crash:

```python run
import copy

class DB:
    """A tiny steal/no-force database with an ARIES-style write-ahead log."""
    def __init__(self, disk=None, log=None):
        self.disk = disk if disk is not None else {}   # page -> {"lsn": pageLSN, "data": {...}}
        self.log = log if log is not None else []      # list of records (dicts)
        self.flushed = len(self.log)                   # records 0..flushed-1 are on disk
        self.buf = {}                                  # buffer pool: page -> page copy
        self.att = {}                                  # transaction table: tx -> lastLSN
        self.dpt = {}                                  # dirty page table: page -> recLSN

    # ---- the log ----
    def append(self, **rec):
        rec["lsn"] = len(self.log)
        self.log.append(rec)
        return rec["lsn"]

    def flush_log(self, upto):
        self.flushed = max(self.flushed, upto + 1)     # fsync records 0..upto

    # ---- pages ----
    def page(self, p):
        if p not in self.buf:
            self.buf[p] = copy.deepcopy(self.disk.get(p, {"lsn": -1, "data": {}}))
        return self.buf[p]

    def write_page(self, p):
        """Steal: may happen at any time, even for uncommitted changes."""
        pg = self.buf[p]
        self.flush_log(pg["lsn"])                      # THE write-ahead rule
        self.disk[p] = copy.deepcopy(pg)
        self.dpt.pop(p, None)

    def apply(self, p, key, value, lsn):
        pg = self.page(p)
        pg["data"][key] = value
        pg["lsn"] = lsn
        self.dpt.setdefault(p, lsn)                    # recLSN: first change since clean

    # ---- transactions ----
    def update(self, tx, p, key, value):
        before = self.page(p)["data"].get(key)
        lsn = self.append(type="update", tx=tx, prev=self.att.get(tx), page=p, key=key,
                          before=before, after=value)
        self.att[tx] = lsn
        self.apply(p, key, value, lsn)

    def commit(self, tx):
        lsn = self.append(type="commit", tx=tx, prev=self.att[tx])
        self.flush_log(lsn)                            # no-force: only the LOG is forced
        self.append(type="end", tx=tx, prev=lsn)
        del self.att[tx]

    def checkpoint(self):
        self.append(type="checkpoint", att=dict(self.att), dpt=dict(self.dpt))

    def crash(self):
        """Everything in memory is lost: only the disk pages and the flushed log survive."""
        return DB(copy.deepcopy(self.disk), copy.deepcopy(self.log[:self.flushed]))

    # ---- recovery ----
    def recover(self, trace=print):
        log = self.log
        # 1. Analysis: rebuild the transaction table and dirty page table.
        start = max((r["lsn"] for r in log if r["type"] == "checkpoint"), default=None)
        if start is not None:
            self.att, self.dpt = dict(log[start]["att"]), dict(log[start]["dpt"])
        status = {}
        for r in log[(start or 0):]:
            if r["type"] in ("update", "clr"):
                self.att[r["tx"]] = r["lsn"]
                self.dpt.setdefault(r["page"], r["lsn"])
            elif r["type"] == "commit":
                self.att[r["tx"]] = r["lsn"]
                status[r["tx"]] = "committed"
            elif r["type"] == "end":
                self.att.pop(r["tx"], None)
        losers = {t: last for t, last in self.att.items() if status.get(t) != "committed"}
        trace(f"analysis: dirty pages {self.dpt}, losers {losers}")
        # 2. Redo: repeat history from the oldest recLSN, for winners AND losers.
        redo_from = min(self.dpt.values(), default=len(log))
        redone = []
        for r in log[redo_from:]:
            if r["type"] not in ("update", "clr"):
                continue
            p = r["page"]
            if p not in self.dpt or r["lsn"] < self.dpt[p]:
                continue                               # the change is already on disk
            if self.page(p)["lsn"] >= r["lsn"]:
                continue                               # pageLSN says: already applied
            self.apply(p, r["key"], r["after"], r["lsn"])
            redone.append(r["lsn"])
        trace(f"redo from LSN {redo_from}: re-applied {redone}")
        # 3. Undo: roll back losers, newest change first, logging a CLR for each step.
        todo = dict(losers)                            # tx -> next LSN to look at
        while todo:
            t = max(todo, key=todo.get)                # the newest change of any loser
            r = log[todo[t]]
            if r["type"] == "update":
                clr = self.append(type="clr", tx=t, prev=self.att[t], page=r["page"],
                                  key=r["key"], after=r["before"], undo_next=r["prev"])
                self.att[t] = clr
                self.apply(r["page"], r["key"], r["before"], clr)
                trace(f"undo LSN {r['lsn']} ({t}: {r['key']} back to {r['before']}) -> CLR {clr}")
                nxt = r["prev"]
            elif r["type"] == "clr":
                nxt = r["undo_next"]                   # skip work undone before a crash
            else:
                nxt = r["prev"]
            if nxt is None:
                self.append(type="end", tx=t, prev=self.att[t])
                del todo[t]
            else:
                todo[t] = nxt
        self.flush_log(len(self.log) - 1)

    def state(self):
        out = {}
        for p in sorted(set(self.disk) | set(self.buf)):
            out.update(self.page(p)["data"])
        return out

def show(r):
    if r["type"] in ("update", "clr"):
        extra = f" undoNext={r['undo_next']}" if r["type"] == "clr" else f" {r['before']}->"
        return f"{r['lsn']:2d} {r['type']:6s} {r['tx']} {r['page']} {r['key']}{extra}{r['after']}"
    if r["type"] == "checkpoint":
        return f"{r['lsn']:2d} checkpoint  ATT={r['att']} DPT={r['dpt']}"
    return f"{r['lsn']:2d} {r['type']:6s} {r['tx']}"

db = DB()
for name, balance in [("amina", 100), ("sam", 50), ("lena", 0)]:
    db.update("T0", {"amina": "P1", "sam": "P2", "lena": "P3"}[name], name, balance)
db.commit("T0")
for p in ("P1", "P2", "P3"):
    db.write_page(p)                      # the initial balances are safely on disk
db.update("T1", "P1", "amina", 70)        # T1: transfer 30 from Amina to Sam
db.update("T1", "P2", "sam", 80)
db.commit("T1")
db.update("T2", "P2", "sam", 0)           # T2: will still be running at the crash
db.update("T2", "P3", "lena", 80)
db.write_page("P2")                       # steal: P2 now holds T2's uncommitted change
db.checkpoint()
db.update("T3", "P1", "amina", 60)        # T3 commits after the checkpoint
db.commit("T3")
db.update("T2", "P1", "amina", 1000)
db.write_page("P1")                       # steal again
db.update("T4", "P3", "lena", 5)          # never flushed: lost in the crash, harmlessly
for r in db.log:
    print(show(r))
print(f"CRASH: {db.flushed} of {len(db.log)} log records were on disk")
after = db.crash()
print("disk pages:", {p: (pg["lsn"], pg["data"]) for p, pg in sorted(after.disk.items())})
after.recover()
print("recovered:", after.state())
print("--- crash again straight after recovery, and recover again ---")
again = after.crash()
again.recover()
print("recovered:", again.state())
```

Follow the story. `T0` sets up the balances and they are written to disk. `T1` moves 30 from Amina
to Sam and commits; its changes are only in the buffer pool (no-force). `T2` starts changing
balances, and page `P2`, holding its uncommitted `sam = 0`, is stolen to disk. A fuzzy checkpoint
records the ATT and DPT. `T3` withdraws 10 from Amina and commits. `T2` sets Amina to 1,000 and that
page is stolen too, which forces the log up to LSN 15 first. `T4`'s record never reaches the disk.

* **Analysis** finds `T2` as the only loser (it has no commit), and the dirty pages `P1` (recLSN 5)
  and `P3` (recLSN 10).
* **Redo** starts at LSN 5. Most records are skipped: `P2`'s records because `P2` is not in the DPT,
  `P1`'s because its pageLSN (15) shows they are already applied. Only LSN 10 (`lena = 80` on `P3`,
  a loser's change) is re-applied: history is repeated, losers included.
* **Undo** rolls back `T2` from its newest change: LSN 15, then 10, then 9, each producing a CLR.

The result keeps exactly the committed work: Amina 60 (100, minus 30, minus 10), Sam 80, Lena 0.
The second run crashes again straight after recovery, before any page is written. The new analysis
sees `T2`'s end record, so there are no losers, and redo simply replays the CLRs: the same answer.
If the crash had come *in the middle* of undo, the CLRs already on disk would tell the next recovery
where to continue, through their undoNextLSN, and no change would ever be undone twice.

:::example Tracing ARIES by hand
**Problem.** No checkpoint has been taken. The log at the crash is:

```text
LSN 10  update T1 P5  x: 1 -> 2       prevLSN -
LSN 20  update T2 P3  y: 5 -> 6       prevLSN -
LSN 30  commit T1
LSN 40  update T2 P5  x: 2 -> 7       prevLSN 20
LSN 50  update T3 P1  z: 0 -> 4       prevLSN -
LSN 60  end    T1
```

On disk, `P5` has pageLSN 10 (`x = 2`), `P3` has pageLSN 20 (`y = 6`) and `P1` has never been
written (`z = 0`). Run the three passes.

**Plan.** Build the ATT and DPT from LSN 10, redo from the smallest recLSN with the three skip
tests, then undo the losers newest first, numbering new records 70, 80, …

**Solution.**

1. **Analysis.** ATT: `T1` added at 10, committed at 30, removed at 60. `T2`: lastLSN 40. `T3`:
   lastLSN 50. Losers: `T2`, `T3`. DPT: `P5` (recLSN 10), `P3` (20), `P1` (50).
2. **Redo** from LSN 10. LSN 10: pageLSN of `P5` is 10 ≥ 10, skip. LSN 20: `P3` pageLSN 20, skip.
   LSN 40: `P5` pageLSN 10 < 40, **redo** (`x = 7`, pageLSN 40). LSN 50: `P1` pageLSN below 50,
   **redo** (`z = 4`).
3. **Undo.** Largest LSN among losers: 50 (`T3`). Restore `z = 0`, write CLR 70 (undoNext none),
   then end `T3` (LSN 80). Next: 40 (`T2`): restore `x = 2`, CLR 90 (undoNext 20). Next: 20: restore
   `y = 5`, CLR 100 (undoNext none), end `T2` (LSN 110).
4. Final state: `x = 2` (T1's committed write), `y = 5`, `z = 0`.

**Check.** Only `T1` committed, and it changed only `x` from 1 to 2. The result keeps exactly that.
Notice that redo re-applied `x = 7`, a loser's write, only for undo to restore `x = 2`: repeating
history in action.
:::

## Logging in practice

**What to log.** Logging whole page images (**physical logging**) is simple but large. Logging
operations ("insert key 42") (**logical logging**) is small, but redo is ambiguous if a crash left
a multi-page operation half done. Most engines use **physiological logging**: physical to a page,
logical within it ("on page 1207, insert this record into slot 5"), which keeps records small and
each redo confined to one page. PostgreSQL also writes a **full-page image** the first time a page
changes after each checkpoint, to repair **torn pages** (an 8 KB page only half written because the
disk writes 4 KB sectors), the same problem that file-system journaling meets in sys-241.

**Rolling back without a crash.** An ordinary `ROLLBACK` uses the same machinery: follow the
transaction's prevLSN chain backwards, undo each update, write CLRs, write an end record.
`SAVEPOINT` and `ROLLBACK TO` just stop the walk part way.

**SQLite.** SQLite offers two simpler designs, both covered in data-260. The default **rollback
journal** is an undo log with *force*: before changing a page, its original
contents are copied to a journal file; at commit, every changed page is written to the database
file and `fsync`ed, then the journal is deleted. After a crash, a leftover journal is played back to
restore the old pages. **WAL mode** is the opposite: a no-force, redo-only log of whole new page
images. Commit appends the changed pages to the `-wal` file and syncs it; readers look for the newest
copy of a page in the WAL before the database file; a **checkpoint** copies pages from the WAL back
into the database file. You can watch it:

```python run
import sqlite3, os

path = "bank.db"
for suffix in ("", "-wal", "-shm", "-journal"):
    if os.path.exists(path + suffix):
        os.remove(path + suffix)
conn = sqlite3.connect(path, isolation_level=None)
conn.execute("PRAGMA locking_mode = EXCLUSIVE")      # lets WAL work without shared memory
mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()[0]
print("journal mode:", mode)
conn.execute("CREATE TABLE acct (id INTEGER PRIMARY KEY, balance INTEGER)")

def sizes(label):
    wal = os.path.getsize(path + "-wal") if os.path.exists(path + "-wal") else 0
    print(f"{label:28s} database file {os.path.getsize(path):7,d} bytes   WAL {wal:8,d} bytes")

sizes("after CREATE TABLE")
for i in range(1, 6):
    conn.execute("BEGIN")
    conn.executemany("INSERT INTO acct (balance) VALUES (?)", [(j,) for j in range(1000)])
    conn.execute("COMMIT")
    sizes(f"after transaction {i}")
print("checkpoint result:", conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone())
sizes("after the checkpoint")
print("rows:", conn.execute("SELECT COUNT(*) FROM acct").fetchone()[0])
conn.close()
```

While transactions commit, the database file does not change at all: every new page goes into the
WAL, about 4 KB per page plus a 24-byte frame header. The checkpoint copies the newest version of
each page into the database file and empties the WAL. (If this environment cannot use WAL mode, the
first line prints a different mode and the WAL stays empty.)

:::warning Common mistakes
- **Writing a page before its log records.** This breaks the write-ahead rule: after a crash, an
  uncommitted change sits on disk with no before-image to undo it. The buffer manager must check
  pageLSN ≤ flushedLSN before every page write.
- **Acknowledging a commit before the commit record is durable.** A `write` into the OS cache is not
  durable; only `fsync` (or an equivalent) is. Disks and cloud volumes that lie about flushing break
  this rule from below.
- **Redoing only winners.** ARIES redoes *all* changes, losers included, then undoes losers. Skipping
  losers in redo breaks the pageLSN bookkeeping that undo relies on.
- **Undoing a CLR.** CLRs are redo-only. Following undoNextLSN instead of prevLSN is what keeps a
  repeated crash from undoing the same change twice.
- **Thinking a checkpoint flushes everything.** A fuzzy checkpoint only records the ATT and DPT;
  recovery may still need log records from before it, back to the smallest recLSN.
- **Confusing ARIES's redo test.** A record is skipped if its page is not in the DPT, if its LSN is
  below the page's recLSN, or if the page's on-disk pageLSN is at least its LSN. The last test is the
  only one that needs a page read.
:::

:::quiz Quick check
- q: "A database uses steal and no-force. What must its log contain?"
  options: ["Only undo information (before-images)", "Only redo information (after-images)", "Both undo and redo information", "Neither, if it checkpoints often"]
  answer: C
  solution: |
    1. Steal: uncommitted changes may reach disk, so recovery must be able to undo them: before-images.
    2. No-force: committed changes may be missing from disk, so recovery must be able to redo them: after-images.
    3. So both: **C**. Checkpoints (D) shorten recovery but do not replace the information.
- q: "During redo, record LSN 70 updates page P9. The DPT says P9's recLSN is 50, and P9's on-disk pageLSN is 80. What happens?"
  options: ["Redo LSN 70: it is after the recLSN", "Skip it: the pageLSN shows the page already contains this change", "Undo it", "Recovery fails: the page is newer than the log record"]
  answer: B
  solution: |
    1. P9 is in the DPT and 70 ≥ recLSN 50, so the first two tests do not skip it.
    2. But the page on disk already reflects every change up to LSN 80, including 70.
    3. So the record is **skipped** (B). Applying it again could be wrong for non-idempotent (logical) operations, and D is a normal situation, not a failure.
- q: "Which statements about CLRs are true? Select all that apply."
  type: multi
  options: ["A CLR is written for each update undone during rollback or recovery", "A CLR is itself undone if the transaction is rolled back again", "A CLR's undoNextLSN tells recovery where to continue undoing", "CLRs are redone during the redo pass like any update"]
  answer: [A, C, D]
  solution: |
    1. A: true; undo steps are logged as CLRs.
    2. B: false; CLRs are redo-only and are never undone.
    3. C: true; undoNextLSN is the prevLSN of the update the CLR compensated.
    4. D: true; repeating history replays CLRs, restoring undo work that was lost in the crash.
- q: "Why does group commit raise throughput?"
  options: ["It skips the fsync for small transactions", "One fsync makes the commit records of many transactions durable at once", "It writes data pages instead of log records", "It delays checkpoints"]
  answer: B
  solution: |
    1. The cost of a commit is dominated by the log fsync.
    2. Commits that arrive during a flush wait and share the next one, so many transactions pay for one fsync: **B**.
    3. A would break durability; C and D are unrelated.
:::

## Exercises

:::exercise [easy] What does recovery need?
Write `recovery_needs(steal, force)` returning a pair of booleans `(needs_undo, needs_redo)`.

```python starter
def recovery_needs(steal, force):
    pass
```

```python tests
assert recovery_needs(True, False) == (True, True), "steal + no-force: both"
assert recovery_needs(False, True) == (False, False)
assert recovery_needs(True, True) == (True, False)
assert recovery_needs(False, False) == (False, True)
```

:::solution
```python
def recovery_needs(steal, force):
    return steal, not force
```
Undo is needed exactly when uncommitted changes can reach the disk, which is what *steal* allows.
Redo is needed exactly when committed changes can be missing from the disk, which is what
*no-force* allows. The two choices are independent, so the answer is simply the pair.
:::
:::

:::exercise [easy] Spot the broken rule
A list of events describes what a database did. `("flush", lsn)` means the log is now durable up to
and including `lsn` (the durable point never moves backwards); `("write_page", page_lsn)` writes a
page whose pageLSN is `page_lsn`; `("ack", lsn)` tells a client that the transaction whose commit
record is `lsn` has committed. Initially nothing is durable. Write `first_violation(events)`
returning the index of the first event that breaks the write-ahead rule or the commit rule, or
`None`.

```python starter
def first_violation(events):
    pass
```

```python tests
assert first_violation([("flush", 5), ("write_page", 5), ("ack", 4)]) is None
assert first_violation([("write_page", 3)]) == 0, "nothing is durable yet"
assert first_violation([("flush", 10), ("ack", 12), ("flush", 12)]) == 1, "ack before the commit record is durable"
assert first_violation([("flush", 7), ("flush", 3), ("write_page", 6)]) is None, "durability never goes backwards"
assert first_violation([]) is None
assert first_violation([("flush", 2), ("write_page", 2), ("write_page", 9), ("ack", 1)]) == 2
```

:::solution
```python
def first_violation(events):
    durable = -1
    for i, (kind, lsn) in enumerate(events):
        if kind == "flush":
            durable = max(durable, lsn)
        elif lsn > durable:
            return i
    return None
```
Both rules have the same shape: a page write and a commit acknowledgement are allowed only once the
log is durable up to the relevant LSN (the page's pageLSN, or the commit record). A flush to a lower
LSN changes nothing, because what is already on disk stays there.
:::
:::

:::exercise [medium] The analysis pass
Log records are dicts with `"lsn"` and `"type"` (`"update"`, `"clr"`, `"commit"`, `"end"` or
`"checkpoint"`); updates and CLRs have `"tx"` and `"page"`, commits and ends have `"tx"`, and a
checkpoint has `"att"` (`{tx: lastLSN}`) and `"dpt"` (`{page: recLSN}`). Write `analysis(log)`
returning `(losers, dpt)`: start from the copies in the **last** checkpoint (or empty tables), scan
the records after it, and return the transactions that are still active and not committed, with
their lastLSN, and the dirty page table.

```python starter
def analysis(log):
    pass
```

```python tests
log = [
    {"lsn": 0, "type": "update", "tx": "T1", "page": "P1"},
    {"lsn": 1, "type": "update", "tx": "T2", "page": "P2"},
    {"lsn": 2, "type": "checkpoint", "att": {"T1": 0, "T2": 1}, "dpt": {"P1": 0}},
    {"lsn": 3, "type": "update", "tx": "T2", "page": "P1"},
    {"lsn": 4, "type": "commit", "tx": "T1"},
    {"lsn": 5, "type": "update", "tx": "T3", "page": "P3"},
    {"lsn": 6, "type": "end", "tx": "T1"},
    {"lsn": 7, "type": "update", "tx": "T4", "page": "P2"},
    {"lsn": 8, "type": "commit", "tx": "T4"},
]
losers, dpt = analysis(log)
assert losers == {"T2": 3, "T3": 5}, losers
assert dpt == {"P1": 0, "P2": 7, "P3": 5}, dpt
assert analysis([]) == ({}, {})
clr_log = [{"lsn": 0, "type": "update", "tx": "T9", "page": "Q"},
           {"lsn": 1, "type": "clr", "tx": "T9", "page": "Q"}]
assert analysis(clr_log) == ({"T9": 1}, {"Q": 0})
```

:::hint
Keep `att` (tx → lastLSN) and a set of committed transactions. Commits update lastLSN and mark the
transaction committed; ends delete it. At the end, losers are the entries of `att` that are not
committed. `dpt.setdefault(page, lsn)` keeps the *first* LSN that dirtied a page.
:::

:::solution
```python
def analysis(log):
    att, dpt, start = {}, {}, 0
    for r in log:
        if r["type"] == "checkpoint":
            att, dpt, start = dict(r["att"]), dict(r["dpt"]), r["lsn"] + 1
    committed = set()
    for r in log[start:]:
        kind = r["type"]
        if kind in ("update", "clr"):
            att[r["tx"]] = r["lsn"]
            dpt.setdefault(r["page"], r["lsn"])
        elif kind == "commit":
            att[r["tx"]] = r["lsn"]
            committed.add(r["tx"])
        elif kind == "end":
            att.pop(r["tx"], None)
    losers = {t: lsn for t, lsn in att.items() if t not in committed}
    return losers, dpt
```
The checkpoint's tables were correct at the moment it was taken; replaying the later records brings
them up to the moment of the crash. `T2` was active in the checkpoint and never committed, so it is
a loser with lastLSN 3. `P2` was clean at the checkpoint (`T2`'s earlier change to it had been
flushed), so its recLSN is the first later change, 7. `T4` committed but has no end record: it is a
winner that only needs an end record written, not a loser. (The lists use positions as LSNs, so
`log[start:]` works; with byte-offset LSNs you would search for the checkpoint's position instead.)
:::
:::

:::exercise [medium] Which records does redo apply?
Write `redo_lsns(log, dpt, page_lsn)`. `log` is a list of dicts as in the previous exercise (only
`"update"` and `"clr"` records matter), `dpt` is the dirty page table from analysis and `page_lsn`
maps each page to its on-disk pageLSN (a missing page has pageLSN `-1`). Return the LSNs that ARIES
redo actually re-applies, in order, remembering that re-applying a record sets the page's pageLSN.

```python starter
def redo_lsns(log, dpt, page_lsn):
    pass
```

```python tests
log = [{"lsn": i, "type": t, "page": p} for i, (t, p) in enumerate([
    ("update", "P5"), ("update", "P3"), ("commit", None), ("update", "P5"),
    ("update", "P1"), ("end", None), ("clr", "P1"), ("update", "P8")])]
dpt = {"P5": 0, "P3": 1, "P1": 4}
assert redo_lsns(log, dpt, {"P5": 0, "P3": 1}) == [3, 4, 6]
assert redo_lsns(log, dpt, {"P5": 3, "P3": 1, "P1": 6}) == []
assert redo_lsns(log, {"P5": 3}, {}) == [3], "LSN 0 is below P5's recLSN"
assert redo_lsns(log, {}, {}) == []
```

:::solution
```python
def redo_lsns(log, dpt, page_lsn):
    if not dpt:
        return []
    current = dict(page_lsn)
    out = []
    for r in log:
        if r["lsn"] < min(dpt.values()) or r["type"] not in ("update", "clr"):
            continue
        p = r["page"]
        if p not in dpt or r["lsn"] < dpt[p]:
            continue
        if current.get(p, -1) >= r["lsn"]:
            continue
        out.append(r["lsn"])
        current[p] = r["lsn"]
    return out
```
`P8` changed at LSN 7 but is not in the dirty page table, which tells redo that the change is
already on disk, so it is skipped without even reading the page. The pageLSN test catches everything that was
written to disk after the dirty page table was last updated. Tracking `current` matters when a page
has several records: after redoing LSN 4 on `P1`, its pageLSN is 4, so LSN 6 still passes the test.
:::
:::

:::exercise [hard] Group commit with a delay
Simulate a log device. `arrivals` is a sorted list of times (ms) at which transactions ask to
commit. A flush takes `fsync_ms`; the device does one flush at a time. A flush for the oldest
waiting commit (arrival `a`) starts at `max(device_free, a + delay_ms)`, except that if `max_batch`
commits (counting from the oldest waiting one) have arrived before that, it starts as soon as the
`max_batch`-th of them has arrived (but never before the device is free). A flush carries every
waiting commit that arrived at or before its start, up to `max_batch` of them (no limit if `None`),
and they all complete when it finishes. Write `group_commit(arrivals, fsync_ms, max_batch=None,
delay_ms=0.0)` returning `(latencies, flushes)`: each commit's completion time minus its arrival,
in arrival order, and the number of flushes.

```python starter
def group_commit(arrivals, fsync_ms, max_batch=None, delay_ms=0.0):
    pass
```

```python tests
def close(a, b):
    return len(a) == len(b) and all(abs(x - y) < 1e-9 for x, y in zip(a, b))
arr = [0, 0.5, 1, 2.5, 3]
lat, f = group_commit(arr, 2)
assert close(lat, [2, 3.5, 3, 3.5, 3]) and f == 3, (lat, f)
lat, f = group_commit(arr, 2, max_batch=1)
assert close(lat, [2, 3.5, 5, 5.5, 7]) and f == 5, "no grouping: one flush each"
lat, f = group_commit(arr, 2, delay_ms=1)
assert close(lat, [3, 2.5, 2, 3, 2.5]) and f == 2, (lat, f)
lat, f = group_commit(arr, 2, max_batch=2, delay_ms=1)
assert close(lat, [2.5, 2, 3.5, 2, 3.5]) and f == 3, (lat, f)
assert group_commit([], 2) == ([], 0)
steady = [i * 0.1 for i in range(1000)]          # 10,000 commits per second
lat1, f1 = group_commit(steady, 2, max_batch=1)
latg, fg = group_commit(steady, 2)
assert f1 == 1000 and max(lat1) > 1000, "without grouping the queue explodes"
assert fg < 60 and max(latg) < 4.5, "with grouping, about 20 commits share each flush"
```

:::hint
Loop while commits remain: `i` is the oldest waiting commit. Compute the start time from the rules,
then advance `j` from `i` while `arrivals[j] <= start` and the batch is not full. Everything in
`i..j-1` finishes at `start + fsync_ms`; the device is free again at that moment.
:::

:::solution
```python
def group_commit(arrivals, fsync_ms, max_batch=None, delay_ms=0.0):
    n = len(arrivals)
    cap = max_batch or n or 1
    latencies, flushes, device_free, i = [], 0, 0.0, 0
    while i < n:
        start = max(device_free, arrivals[i] + delay_ms)
        if i + cap - 1 < n:                       # a full batch may arrive before the delay ends
            start = max(device_free, min(start, arrivals[i + cap - 1]))
        j = i
        while j < n and j - i < cap and arrivals[j] <= start:
            j += 1
        finish = start + fsync_ms
        latencies += [finish - arrivals[k] for k in range(i, j)]
        flushes += 1
        device_free, i = finish, j
    return latencies, flushes
```
Grouping turns a device that can do 500 flushes per second into one that commits 10,000
transactions per second, with each commit waiting at most about two flush times. A small deliberate
delay (PostgreSQL's `commit_delay`, MySQL's `binlog_group_commit_sync_delay`) collects bigger groups
when the load is light, at the price of latency; `max_batch` caps how long the first commit can be
held back once enough company has arrived. In the delayed test, the first flush waits until time 1
and carries three commits, so five commits need only two flushes.
:::
:::

:::exercise [hard] Recovery with logical increments
Here every page holds one integer counter, and the log records *operations*, not values:
`("inc", tx, page, amount)`, `("commit", tx)`, `("clr", tx, page, amount, undone_lsn)` and
`("end", tx)`; a record's LSN is its index in the log. `disk` maps pages to `(pageLSN, value)`
(missing pages are `(-1, 0)`). Increments are not idempotent, so redo must use pageLSNs. Write
`recover(disk, log)` returning `(pages, new_records)`:

1. **Redo** every `inc` and `clr` (adding its amount) whose LSN is greater than its page's pageLSN,
   setting the pageLSN.
2. **Losers** are transactions with an `inc` or `clr` but no `commit` and no `end`. Undo, from the
   highest LSN down, every loser `inc` that has no `clr` naming it: append
   `("clr", tx, page, -amount, lsn_of_the_inc)` (its own LSN is its position in `log +
   new_records`), and apply it to the page. Then append `("end", tx)` for each loser in sorted order.

Recovery must give the right answer even if it crashes part way and runs again on
`log + new_records[:k]` with the original `disk`.

```python starter
def recover(disk, log):
    pass
```

```python tests
import random
def simulate(seed):
    rng = random.Random(seed)
    pages = {p: (-1, 0) for p in "ABC"}
    disk = dict(pages)
    log, flushed = [], 0
    active = set()
    for _ in range(rng.randint(5, 40)):
        r = rng.random()
        if r < 0.55:
            tx = rng.choice(sorted(active)) if active and rng.random() < 0.7 else f"T{len(log)}"
            active.add(tx)
            page, amount = rng.choice("ABC"), rng.randint(-5, 9)
            log.append(("inc", tx, page, amount))
            pages[page] = (len(log) - 1, pages[page][1] + amount)
        elif r < 0.75 and active:
            tx = rng.choice(sorted(active))
            log.append(("commit", tx))
            flushed = len(log)
            active.discard(tx)
        else:
            page = rng.choice("ABC")
            flushed = max(flushed, pages[page][0] + 1)      # the write-ahead rule
            disk[page] = pages[page]
    crash_log = log[:rng.randint(flushed, len(log))]
    winners = {rec[1] for rec in crash_log if rec[0] == "commit"}
    expected = {p: 0 for p in "ABC"}
    for rec in crash_log:
        if rec[0] == "inc" and rec[1] in winners:
            expected[rec[2]] += rec[3]
    return disk, crash_log, expected

disk = {"A": (1, 5)}
log = [("inc", "T1", "A", 2), ("inc", "T2", "A", 3), ("commit", "T1")]
pages, new = recover(disk, log)
assert pages["A"][1] == 2, "T2's +3 is on disk and must be undone; T1's +2 stays"
assert new == [("clr", "T2", "A", -3, 1), ("end", "T2")], new
assert pages["A"][0] == 3, "the page now carries the CLR's LSN"
for seed in range(200):
    disk, log, expected = simulate(seed)
    pages, new = recover(disk, log)
    assert {p: pages.get(p, (-1, 0))[1] for p in "ABC"} == expected, f"seed {seed}"
    for k in range(len(new) + 1):                 # crash during recovery, after k new records
        pages2, _ = recover(disk, log + new[:k])
        assert {p: pages2.get(p, (-1, 0))[1] for p in "ABC"} == expected, f"seed {seed}, k={k}"
    assert recover(disk, log + new)[1] == [], "after a complete recovery nothing is left to undo"
```

:::hint
Collect `undone = {rec[4] for rec in log if rec[0] == "clr"}` and the finished transactions
(`commit` or `end`). The incs to undo are the losers' incs whose LSN is not in `undone`; sort them by
LSN, largest first. A CLR is itself redone in step 1 like an `inc`, which is what makes a second
recovery see the earlier undo work.
:::

:::solution
```python
def recover(disk, log):
    pages = dict(disk)
    for lsn, rec in enumerate(log):                      # redo: repeat history
        if rec[0] in ("inc", "clr"):
            page, amount = rec[2], rec[3]
            page_lsn, value = pages.get(page, (-1, 0))
            if lsn > page_lsn:
                pages[page] = (lsn, value + amount)
    finished = {rec[1] for rec in log if rec[0] in ("commit", "end")}
    undone = {rec[4] for rec in log if rec[0] == "clr"}
    losers = sorted({rec[1] for rec in log
                     if rec[0] in ("inc", "clr") and rec[1] not in finished})
    todo = [(lsn, rec) for lsn, rec in enumerate(log)
            if rec[0] == "inc" and rec[1] in losers and lsn not in undone]
    new = []
    for lsn, rec in sorted(todo, reverse=True):          # undo, newest first
        _, tx, page, amount = rec
        clr_lsn = len(log) + len(new)
        new.append(("clr", tx, page, -amount, lsn))
        _, value = pages.get(page, (-1, 0))
        pages[page] = (clr_lsn, value - amount)
    for tx in losers:
        new.append(("end", tx))
    return pages, new
```
With increments, applying a record twice gives a wrong answer, so the pageLSN test is essential: a
page on disk already contains every change up to its pageLSN and none after. Redo repeats history
for winners and losers alike, so after step 1 every page is exactly as it was at the crash; undo
then subtracts the losers' increments. Each undo is logged as a CLR naming the record it undid, and
because CLRs are redone like any other change, a recovery that crashes after writing some CLRs
redoes them next time and skips the increments they compensated, so nothing is undone twice. The
random tests check this for every possible crash point inside recovery, which is the property that
ARIES's CLRs and undoNextLSN exist to guarantee.
:::
:::

:::summary
- **Steal** (uncommitted pages may reach disk) requires undo; **no-force** (committed pages need not be written at commit) requires redo. Most engines choose steal + no-force for performance.
- Each log record has an **LSN**; each page records its **pageLSN**; update records chain through **prevLSN**. The **write-ahead rule** (pageLSN ≤ flushedLSN before a page write) and the **commit rule** (commit record durable before `COMMIT` returns) make recovery possible. **Group commit** shares each `fsync` among many transactions.
- **Fuzzy checkpoints** record the transaction table and dirty page table (with **recLSN**s) without stopping work or flushing pages.
- **ARIES**: **analysis** rebuilds the tables and finds the losers; **redo** repeats history from the smallest recLSN, skipping changes already on the page; **undo** rolls losers back newest first, writing **CLRs** whose undoNextLSN makes repeated crashes safe.
- Real systems use **physiological** logging and guard against torn pages; SQLite's rollback journal is an undo log with force, and its WAL mode is a redo log of page images with checkpoints.
:::
