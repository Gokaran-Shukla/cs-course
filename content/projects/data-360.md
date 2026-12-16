---
title: "Project: A key-value store with a B+ tree and crash recovery"
---

Every lesson in this module took one part of a database engine apart: pages and the
buffer pool, B+ trees, the log and recovery. In this project you put the parts back
together into a storage engine of your own: a persistent **key-value store** whose data
lives in a single file of 4 KB pages, indexed by a B+ tree, with a write-ahead log that
lets it survive being killed at *any* instant. It is a small cousin of the engines inside
SQLite, Berkeley DB, LMDB and the B-tree storage of MySQL's InnoDB, and it is the best way
to find out whether you really understand them, because a crash test is merciless. Budget
a week or two. A reference design and a complete reference solution are at the end,
folded away.

## What you'll build

A Python class `KV` with a small API:

```text
>>> db = KV(OSFile("shop.db"), OSFile("shop.wal"))
>>> db.put(b"user:0042", b'{"name": "Amina", "city": "Leeds"}')   # one-operation transaction
>>> db.begin()
>>> db.put(b"stock:apple", b"17")
>>> db.put(b"stock:fig", b"3")
>>> db.delete(b"stock:pear")
True
>>> db.commit()                       # durable once this returns
>>> db.get(b"user:0042")
b'{"name": "Amina", "city": "Leeds"}'
>>> list(db.scan(b"stock:", b"stock;"))   # all keys starting with "stock:"
[(b'stock:apple', b'17'), (b'stock:fig', b'3')]
```

Kill the Python process at any moment (`kill -9`, or pull the plug on a laptop) and open
the files again: every transaction whose `commit()` returned is there, with all its
changes, and no trace remains of any transaction that had not committed. That promise is
the whole project. The B+ tree makes it fast; the log makes it true.

## Specification

Your store must:

1. Keep all data in one **data file** made of fixed-size **pages** of 4,096 bytes, and read
   and write it only a whole page at a time. Page 0 is a **meta page** holding a magic
   number, the page number of the B+ tree's root and the number of pages in use.
2. Cache pages in a **buffer pool** with a fixed number of frames (make it small, such as 4
   to 16, so that eviction happens constantly in your tests), with dirty flags and an
   eviction policy (LRU or clock).
3. Index the keys with a **B+ tree** stored in those pages: keys and values are byte
   strings (keys up to 64 bytes, values up to 1,024 bytes), leaves are chained left to
   right, and inserts split leaves (copying the separator up) and internal nodes (pushing
   the middle key up), growing a new root when the root splits. Deletes may leave leaves
   under-full; merging is a stretch goal.
4. Offer `get`, `put` (insert or overwrite), `delete` and an ordered range `scan(lo, hi)`
   that walks the leaf chain, plus `begin`, `commit` and `abort`. A `put` or `delete`
   outside `begin`/`commit` runs as a transaction of its own. One transaction runs at a
   time (a single writer); concurrency is a stretch goal.
5. Write every change to a page into an append-only **write-ahead log** first. Each log
   record has an **LSN**, the transaction id, the page number and enough information to
   redo and to undo the change; each page stores the LSN of the last change applied to it
   (its **pageLSN**). Each record carries a checksum, so that a record torn by a crash is
   recognised and treated as the end of the log.
6. Obey the **WAL rule** (a dirty page may be written to the data file only after the log
   is durable up to its pageLSN) and the **commit rule** (`commit()` returns only after the
   commit record is durable). Use **steal** and **no-force**: dirty pages of a running
   transaction may be evicted, and committing does not write data pages.
7. **Recover** on opening: read the log up to its last valid record, find the transactions
   that never committed, **redo** every logged change whose LSN is above the page's pageLSN
   (repeating history), then **undo** the uncommitted transactions' changes in reverse,
   logging the undo too. A crash *during* recovery must be survivable in the same way.
8. **Checkpoint** when the log passes a size limit: with no transaction running, write
   every dirty page, make the data file durable, and only then start a fresh, empty log.
9. Work through a small file interface (`read`, `write`, `fsync`, `size`, `truncate`, and an
   atomic `reset`), with one version on real files and one in memory that can simulate a
   crash by forgetting writes that were never `fsync`ed. All your crash tests use the
   in-memory one.

How tall will your tree be? An internal entry costs 6 bytes plus its key, so the fan-out
depends on key length. This little calculation (lesson 2's arithmetic) is worth running
before you design the page format:

```python run
import math
PAGE, HEADER = 4096, 15                      # page size and node header in bytes
for key_len, value_len in [(8, 100), (16, 400), (64, 1024)]:
    fanout = (PAGE - HEADER) // (6 + key_len)
    per_leaf = (PAGE - HEADER) // (4 + key_len + value_len)
    for n in (10**6, 10**8):
        leaves = math.ceil(n / (per_leaf * 0.69))          # leaves are about 69% full
        height = 1 + math.ceil(math.log(leaves, fanout * 0.69))
        print(f"key {key_len:2} B, value {value_len:4} B, {n:>11,} keys: "
              f"fan-out {fanout:3}, {per_leaf:2} per leaf, height {height}")
```

Even a hundred million records with the longest keys and values sit only six pages from
the root, and short keys need four. The top levels are few pages and are used by every
lookup, so they stay in the buffer pool, and a lookup usually costs one or two disk reads.

## Leads

**First step.** Before any tree, write the two file classes and a `BufferPool` with
`get(page_id) -> bytearray`. Write a page, evict it by reading more pages than there are
frames, read it back. While you develop, count disk reads and writes in the pool: those
two counters are your best debugging tool for the whole project.

Then build one milestone at a time, and keep every earlier test passing. Recovery code
that is added at the end to a store designed without it never works; that is why the log
arrives in milestone 4, before the tree is finished being clever.

### Milestone 1: pages, files and the buffer pool

The in-memory file must remember two versions of its bytes: what the program sees and
what would survive a power cut.

:::hint
Keep `data` (current bytes), `durable` (bytes as of the last `fsync`) and a list of
`pending` writes since then. `fsync` copies `data` into `durable` and clears the list.
`crash(rng)` rebuilds the file from `durable` plus a random selection of the pending
writes: *any* subset for the data file (the disk may reorder page writes), but only a
*prefix* for the log, possibly with the last write cut short (a torn append). For the
buffer pool, an `OrderedDict` gives LRU for free (`move_to_end` on a hit, `popitem(last=False)`
to evict), as in lesson 1's exercise. A page read past the end of the file is all zeros.
:::

### Milestone 2: the node format and search

Decide how a leaf and an internal node are laid out in 4,096 bytes, and write
`encode(node) -> bytes` and `decode(bytes) -> node`, then `get` and `scan` over a tree that
you build by hand in a test.

:::hint
A fixed header first: pageLSN (8 bytes), node kind (1), number of keys (2), and a 4-byte
link that is the next leaf for a leaf and the left-most child for an internal node
(`struct.Struct("<QBHI")`). Then the entries, each length-prefixed: `<HH` key and value
lengths for a leaf, `<HI` key length and right child for an internal node. Lesson 1's
slotted page is the industrial version; a packed sorted list is enough here, because you
rewrite the whole node on each change. Decoding into Python lists and searching with
`bisect_right` (internal) and `bisect_left` (leaf) keeps the logic identical to lesson 2's
in-memory tree. Never hold a page's `bytearray` across a call that might evict it: decode
it at once.
:::

### Milestone 3: insert with splits

`put` descends to the leaf, inserts, and if the encoded node no longer fits in a page,
splits it and inserts a separator into the parent, recursively, growing a new root when
needed.

:::hint
Record the path of page numbers on the way down; you need the parents for the splits and
it saves parent pointers in the pages (which would all need updating on every split).
Split by *bytes*, not by count, because values vary in size: walk the entries summing
their sizes until you pass half. A leaf split copies the right half's first key up; an
internal split pushes its middle key up and keeps it in neither half (lesson 2's
copy-up/push-up). New pages come from the page counter in the meta page, and a root split
writes the meta page too. Test with random keys against a Python `dict`, with values big
enough to force a three-level tree, and check the invariants with lesson 2's `is_valid`
idea: sorted keys, separators bounding their subtrees, every leaf at the same depth.
:::

### Milestone 4: log every page change

Route every modification of a page through one function that appends a log record and
then changes the page, setting its pageLSN.

:::hint
The simplest correct record is **physical**: page number, byte offset and the old and new
bytes of the changed range. To find the range, compare the old and new page; a fast trick
is to XOR the two pages as big integers (`int.from_bytes`) and read the first and last
changed bytes off the result's highest and lowest set bits. Exclude the pageLSN field
itself from the comparison. Make the LSN the record's byte position in the log (plus a
base stored in the log's first 8 bytes), so that LSNs grow with the log for free, and
append a `zlib.crc32` of the record so that a torn tail is detected on reading. Keep the
current transaction's records in a list: `abort` walks it backwards writing the old bytes
back, *through the same logging function*.
:::

### Milestone 5: the WAL rule and the commit rule

Make the log durable at exactly the two moments when it must be, and no more often.

:::hint
The log needs `flush(upto)`: `fsync` only if the durable end is below `upto`. Call it in
the buffer pool just before writing a dirty page, with that page's pageLSN (the WAL rule),
and in `commit` after appending the commit record (the commit rule). Nowhere else: a store
that calls `fsync` after every record is correct but slow, and you will want to measure
the difference (lesson 7's group commit). Count `fsync` calls; with no-force, a commit of
a small transaction should cost exactly one.
:::

### Milestone 6: recovery

On opening, read the log, then analyse, redo and undo, as in lesson 7's mini ARIES.

:::hint
Analysis is one pass: a transaction with a `BEGIN` but no `COMMIT` or `ABORT` is a loser;
collect its update records. Redo is a second pass over *all* update records, including the
losers' (repeating history): fetch the page, and if its pageLSN is below the record's LSN,
copy the new bytes in and set the pageLSN. Undo applies each loser's old bytes in reverse
order through the normal logging function, then appends `ABORT` and flushes. Because undo
is logged as ordinary updates, a crash during recovery leaves a loser with some of its
undo done; the next recovery undoes everything again in reverse, including the undo, and
still ends at the right state. ARIES's compensation log records (CLRs) exist to avoid that
repeated work; adding them is a stretch goal. A torn record at the end of the log must be
cut off (`truncate`) before anything new is appended after it.
:::

### Milestone 7: checkpoints

Without checkpoints, the log grows forever and recovery reads all of it.

:::hint
With a single writer there is an easy *sharp* checkpoint between transactions: flush the
log, write every dirty page, `fsync` the data file, and only then replace the log by an
empty one whose base LSN continues from the old end (so that new LSNs are still above every
pageLSN on disk). Replacing must be atomic: on real files, write a new file, `fsync` it
and `os.replace` it over the old one. Think through a crash between the data-file `fsync`
and the replacement: the old log is still there, redo finds every pageLSN already high
enough and changes nothing. A fuzzy checkpoint that does not stop the world is a stretch
goal.
:::

## How to test

Ordinary tests check that the store gives the right answers; crash tests check that it
keeps its promise. You need both, and the second kind needs a file that can lose writes.
This is the idea in a dozen lines:

```python run
import random

class MemFile:
    def __init__(self):
        self.data, self.durable, self.pending = bytearray(), bytearray(), []
    def write(self, off, b):
        end = off + len(b)
        if len(self.data) < end: self.data.extend(bytes(end - len(self.data)))
        self.data[off:end] = b; self.pending.append((off, bytes(b)))
    def fsync(self):
        self.durable, self.pending = bytearray(self.data), []
    def crash(self, rng):
        d = bytearray(self.durable)
        for off, b in self.pending:
            if rng.random() < 0.5:                  # this write happened to reach the disk
                if len(d) < off + len(b): d.extend(bytes(off + len(b) - len(d)))
                d[off:off + len(b)] = b
        self.data, self.durable, self.pending = d, bytearray(d), []

rng = random.Random(1)
f = MemFile()
f.write(0, b"AAAA"); f.write(4, b"BBBB"); f.fsync()
f.write(0, b"aaaa"); f.write(4, b"bbbb")            # never synced
f.crash(rng)
print(bytes(f.data))
```

After the crash, one of the two unsynced writes survived and the other did not: exactly the
kind of half-done state a real power cut leaves, and the reason the log exists.

The main test is a loop that does random work, crashes at random moments and compares the
store with a Python `dict` that holds only what was committed:

```text
committed = {}
repeat many times:
    begin; apply 1 to 6 random puts and deletes, to the store and to a copy of committed
    then, at random: commit (and keep the copy), abort, or crash in the middle
    sometimes crash just after a commit too
    after a crash: data_file.crash(rng); log_file.crash(rng); reopen the store
    check: dict(store.scan()) == committed, and get() agrees for every key
```

Run it with many seeds, a buffer pool of only 3 or 4 frames (so that uncommitted pages are
evicted all the time) and a small checkpoint limit (so that checkpoints happen too). Then
add these cases on purpose:

| Test | What it catches |
|---|---|
| Crash in the middle of a transaction whose pages were evicted | missing undo (steal) |
| Crash just after `commit()` returned, before any page was written | missing redo (no-force), or a commit that did not flush |
| Crash during recovery, two or three times in a row | recovery that is not idempotent |
| A torn final log record | a checksum or length that is not checked |
| `abort`, then a crash | an abort that was not logged |
| Keys inserted in ascending order, then descending | split bugs that random keys miss |
| Values of 1 byte and of 1,024 bytes mixed | splitting by count instead of by bytes |
| Crash between a checkpoint's data `fsync` and its log reset | the order of a checkpoint's steps |
| A real file, a transaction left open, the files reopened by a second store | the code path on real files |

Finally, test the tests. Delete the `flush` in the WAL rule, then the one in the commit
rule, then the undo pass, one at a time: each mutation should make the crash test fail
within a few seeds. If it does not, your test does not crash at the right moments. (In
the reference solution, all three mutations fail fast. Deleting the pageLSN check in redo
does *not* fail, and that is correct rather than a weak test: replaying physical byte
images in LSN order is idempotent anyway. The check is what makes redo safe for *logical*
records such as "add 5 to this counter", as lesson 7's last exercise showed, and it saves
work.)

## Stretch goals

* **Merging on delete.** Borrow from a sibling or merge with it when a node falls below
  half full, as in lesson 2's last exercise, shrinking the tree when the root has one child.
  The crash test does not change: it will find your mistakes.
* **Compensation log records.** Write each undo step as a CLR whose *undo-next* pointer
  skips the record it compensates, so that a crash during recovery never repeats undo work,
  and show with a counter that the log no longer grows on repeated crashes.
* **Group commit.** Let several simulated clients commit in a batch with one `fsync`, and
  measure commits per second on your own disk against one `fsync` per commit.
* **Torn pages.** Real disks may tear a 4 KB write into pieces. Add a per-page checksum,
  make `MemFile.crash` tear page writes, and fix the damage with a full page image logged
  on the first change to a page after each checkpoint (PostgreSQL's `full_page_writes`).
* **Fuzzy checkpoints.** Log the dirty page table and the active transactions instead of
  stopping the world, and start redo from the smallest recLSN, as in ARIES.
* **Concurrency.** Allow several transactions at once with strict two-phase locking on keys
  (lesson 6's lock manager). Physical undo is then wrong, because another transaction may
  have moved your key to another page in a split: you need logical undo ("delete key k")
  and careful thought about structure changes. Read how ARIES handles this with nested top
  actions.
* **Benchmark it.** Compare your store with SQLite (a table `kv(k BLOB PRIMARY KEY, v BLOB)
  WITHOUT ROWID`) and Python's `dbm` module on a million random puts and gets, and explain
  the differences with your read and write counters.

:::challenge Build your own
Larger directions, from engineering to research. Each is open-ended; define your own first
milestone and keep the crash test as your safety net.

1. **An LSM-tree engine with the same API.** Replace the B+ tree by lesson 3's design: a
   memtable, a log for the memtable, immutable sorted runs with Bloom filters, and
   compaction. *Lead:* read the design notes of LevelDB (its documentation describes the
   table format and the compaction policy in a few pages) and the RocksDB wiki pages on
   leveled and universal compaction. First milestone: the same crash test passing, then a
   plot of write amplification (bytes written to disk divided by bytes put) for both
   engines on the same random workload.
2. **Copy-on-write instead of a log.** LMDB and the file systems ZFS and Btrfs never
   overwrite a page: a change writes new copies of the path from leaf to root, and commit
   atomically switches the meta page to the new root. *Lead:* read Howard Chu's papers and
   talks on LMDB's design, and lesson 1's critique of `mmap` by Crotty, Leis and Pavlo.
   First milestone: a copy-on-write version of your tree with two meta pages used
   alternately, passing the crash test with no log at all; then measure what it costs in
   page writes per `put` compared with your WAL design.
3. **Find real crash bugs.** The paper *All File Systems Are Not Created Equal* by
   Pillai and colleagues (OSDI 2014) and its tool ALICE showed that well-known systems,
   LevelDB among them, relied on file-system behaviour (such as the order in which writes
   reach the disk) that is not guaranteed. *Lead:* record every system call your store makes on real files (`strace`
   on Linux), then replay subsets and reorderings of them as the paper does. First
   milestone: show that your `reset` is unsafe without an `fsync` of the directory after
   `os.replace`, then fix it.
4. **Learned indexes.** Kraska and colleagues' *The Case for Learned Index Structures*
   (2018) predicts a key's position with a model instead of descending a tree. *Lead:*
   read the follow-up *ALEX: An Updatable Adaptive Learned Index* (Ding and colleagues,
   2020), which handles inserts. First milestone: for a read-mostly set of 64-bit integer
   keys, replace the internal levels of your tree by a two-stage linear model and compare
   page reads per lookup on the SOSD benchmark's datasets (such as its Facebook user ids and
   OpenStreetMap cell ids) against your B+ tree.
5. **Verify it.** Formal methods are used in industry on exactly this kind of code. *Lead:*
   read the paper by Newcombe and colleagues on how Amazon Web Services uses TLA+, and
   Leslie Lamport's *Specifying Systems*; for checking code directly, look at the
   property-based testing library Hypothesis and its stateful testing. First milestone: a
   Hypothesis state machine whose rules are `put`, `delete`, `commit`, `abort` and `crash`,
   which shrinks any failure to the shortest sequence that breaks your store.
:::

## Reference design and solution

Only open this after you have a store of your own that passes (or nearly passes) your crash
test. It is one good design among many: compare its choices with yours rather than its
wording.

:::solution Show the reference design and solution
**Design in brief.**

* **Pages.** Every page starts with the header `<QBHI`: pageLSN, kind (leaf, internal or
  meta), number of keys, and a link (next leaf, or left-most child). Leaf entries are
  `<HH` lengths then key and value; internal entries are `<HI` key length and right child,
  then the key. Page 0 holds the root's page number in its link field, then the magic
  number and the page count.
* **Log.** The log file starts with an 8-byte base LSN. A record is `<QIBIHH` (LSN,
  transaction, type, page, offset, length), the old bytes, the new bytes and a CRC-32; its
  LSN is the base plus its position in the file. Types are `BEGIN`, `UPDATE`, `COMMIT` and
  `ABORT`; undo is logged as ordinary `UPDATE` records followed by `ABORT`.
* **One door for every change.** `BufferPool.log_and_apply` diffs the new page against the
  old one, appends the physical record and applies it. The B+ tree never touches a page any
  other way, so everything it does (splits, new roots, the meta page) is logged without
  special cases.
* **Rules.** The pool calls `wal.flush(pageLSN)` before writing any dirty page; `commit`
  flushes after its record. A sharp checkpoint between transactions flushes all pages,
  `fsync`s the data file and resets the log with the next base LSN.
* **Recovery.** Analysis finds the losers, redo repeats history with the pageLSN test, undo
  rolls the losers back through the logged path. A missing magic number after recovery
  means a brand-new file, which is initialised in its own transaction.
* **Simplifications.** One writer at a time, no merging, no CLRs, whole 4 KB page writes
  assumed atomic, and keys and values small enough that any node split by bytes fits.

The code below is complete, uses only the standard library, and ends with the crash test
(400 transactions and some 40 to 100 crashes per seed). Copy it into a file and run it; for real
use, pass `OSFile("name.db")` and `OSFile("name.wal")`.

```python
import os, random, struct, zlib
from bisect import bisect_left, bisect_right
from collections import OrderedDict

PAGE = 4096
HDR = struct.Struct("<QBHI")        # pageLSN, kind, count, link (next leaf / child 0)
LEAF, INNER, META = 1, 2, 3
MAGIC = b"KV360v01"
MAX_KEY, MAX_VAL = 64, 1024
REC = struct.Struct("<QIBIHH")      # lsn, tx, type, page, offset, length
BEGIN, UPDATE, COMMIT, ABORT = 1, 2, 3, 4


# ---------------------------------------------------------------- files
class MemFile:
    """A file in memory whose unsynced writes can be lost in a simulated crash."""
    def __init__(self, append_only=False):
        self.data, self.durable, self.pending = bytearray(), bytearray(), []
        self.append_only = append_only
    def size(self): return len(self.data)
    def read(self, off, n): return bytes(self.data[off:off + n])
    def write(self, off, b):
        _put(self.data, off, b); self.pending.append((off, bytes(b)))
    def fsync(self):
        self.durable, self.pending = bytearray(self.data), []
    def truncate(self, n):                       # durable, used only at open
        del self.data[n:]; self.fsync()
    def reset(self, header):                     # atomic replace (temp file + rename)
        self.data, self.durable, self.pending = bytearray(header), bytearray(header), []
    def crash(self, rng):
        if self.append_only:                     # a log keeps a prefix, maybe torn
            k = rng.randint(0, len(self.pending))
            keep = self.pending[:k]
            if k < len(self.pending):
                off, b = self.pending[k]; keep.append((off, b[:rng.randrange(len(b))]))
        else:                                    # pages reach the disk in any order
            keep = [w for w in self.pending if rng.random() < 0.5]
        d = bytearray(self.durable)
        for off, b in keep: _put(d, off, b)
        self.data, self.durable, self.pending = d, bytearray(d), []

def _put(buf, off, b):
    if len(buf) < off: buf.extend(bytes(off - len(buf)))
    buf[off:off + len(b)] = b

class OSFile:
    """The same interface on a real file."""
    def __init__(self, path):
        self.path = path
        self.fh = open(path, "r+b" if os.path.exists(path) else "w+b")
    def size(self): self.fh.seek(0, 2); return self.fh.tell()
    def read(self, off, n): self.fh.seek(off); return self.fh.read(n)
    def write(self, off, b): self.fh.seek(off); self.fh.write(b)
    def fsync(self): self.fh.flush(); os.fsync(self.fh.fileno())
    def truncate(self, n): self.fh.truncate(n); self.fsync()
    def reset(self, header):
        tmp = self.path + ".tmp"
        with open(tmp, "wb") as t:
            t.write(header); t.flush(); os.fsync(t.fileno())
        self.fh.close(); os.replace(tmp, self.path)   # a full version also fsyncs the directory
        self.fh = open(self.path, "r+b")


# ---------------------------------------------------------------- write-ahead log
class WAL:
    def __init__(self, f):
        self.f = f
        if f.size() < 8: f.reset(struct.pack("<Q", 0))
        self.base = struct.unpack("<Q", f.read(0, 8))[0]
        self.pos = 8
        self.records = list(self._scan())        # stops at the first torn record
        f.truncate(self.pos)
        self.flushed = self.base + self.pos
    def _scan(self):
        data = self.f.read(0, self.f.size())
        while self.pos + REC.size + 4 <= len(data):
            lsn, tx, kind, pid, off, n = REC.unpack_from(data, self.pos)
            end = self.pos + REC.size + 2 * n + 4
            if end > len(data) or lsn != self.base + self.pos: return
            body = data[self.pos:end - 4]
            if zlib.crc32(body) != struct.unpack_from("<I", data, end - 4)[0]: return
            b = REC.size
            yield (lsn, tx, kind, pid, off, body[b:b + n], body[b + n:b + 2 * n])
            self.pos = end
    def end_lsn(self): return self.base + self.pos
    def append(self, tx, kind, pid=0, off=0, before=b"", after=b""):
        lsn = self.end_lsn()
        body = REC.pack(lsn, tx, kind, pid, off, len(before)) + before + after
        rec = body + struct.pack("<I", zlib.crc32(body))
        self.f.write(self.pos, rec); self.pos += len(rec)
        return lsn
    def flush(self, upto=None):
        if self.flushed < (self.end_lsn() if upto is None else upto + 1):
            self.f.fsync(); self.flushed = self.end_lsn()
    def restart(self):                            # after a checkpoint: drop old records
        self.base = self.end_lsn()
        self.f.reset(struct.pack("<Q", self.base))
        self.pos, self.flushed = 8, self.base + 8


# ---------------------------------------------------------------- buffer pool
class BufferPool:
    def __init__(self, f, wal, frames):
        self.f, self.wal, self.cap = f, wal, frames
        self.frames = OrderedDict()               # pid -> [bytearray, dirty]
        self.reads = self.writes = 0
    def get(self, pid):
        if pid in self.frames:
            self.frames.move_to_end(pid); return self.frames[pid][0]
        while len(self.frames) >= self.cap:
            old, (page, dirty) = self.frames.popitem(last=False)   # least recently used
            if dirty: self._write(old, page)
        page = bytearray(self.f.read(pid * PAGE, PAGE).ljust(PAGE, b"\0"))
        self.reads += 1
        self.frames[pid] = [page, False]
        return page
    def _write(self, pid, page):
        self.wal.flush(page_lsn(page))            # the WAL rule
        self.f.write(pid * PAGE, bytes(page)); self.writes += 1
    def apply(self, pid, off, data, lsn):
        page = self.get(pid)
        page[off:off + len(data)] = data
        struct.pack_into("<Q", page, 0, lsn)
        self.frames[pid][1] = True
    def log_and_apply(self, tx, pid, new):
        """Log the bytes of `new` that differ from the page, then apply them."""
        old = self.get(pid)
        x = int.from_bytes(old[8:], "big") ^ int.from_bytes(new[8:], "big")
        if x == 0: return
        first = 8 + (8 * (PAGE - 8) - x.bit_length()) // 8
        last = PAGE - ((x & -x).bit_length() - 1) // 8
        rec = (self.wal.end_lsn(), tx, UPDATE, pid, first,
               bytes(old[first:last]), bytes(new[first:last]))
        self.wal.append(*rec[1:])
        self.apply(pid, first, rec[6], rec[0])
        return rec
    def flush_all(self):
        for pid, fr in self.frames.items():
            if fr[1]: self._write(pid, fr[0]); fr[1] = False
        self.f.fsync()

def page_lsn(page): return struct.unpack_from("<Q", page, 0)[0]


# ---------------------------------------------------------------- B+ tree nodes
class Node:
    def __init__(self, kind, keys, vals, link=0):
        self.kind, self.keys, self.vals, self.link = kind, keys, vals, link
        # leaf: vals are values, link is the next leaf; inner: vals are children

    def encode(self):
        out = [HDR.pack(0, self.kind, len(self.keys),
                        self.link if self.kind == LEAF else self.vals[0])]
        if self.kind == LEAF:
            for k, v in zip(self.keys, self.vals):
                out += [struct.pack("<HH", len(k), len(v)), k, v]
        else:
            for k, c in zip(self.keys, self.vals[1:]):
                out += [struct.pack("<HI", len(k), c), k]
        return b"".join(out)

    @staticmethod
    def decode(b):
        _, kind, n, link = HDR.unpack_from(b, 0)
        p, keys, vals = HDR.size, [], []
        if kind == LEAF:
            for _ in range(n):
                kl, vl = struct.unpack_from("<HH", b, p); p += 4
                keys.append(bytes(b[p:p + kl])); vals.append(bytes(b[p + kl:p + kl + vl]))
                p += kl + vl
            return Node(LEAF, keys, vals, link)
        vals = [link]
        for _ in range(n):
            kl, c = struct.unpack_from("<HI", b, p); p += 6
            keys.append(bytes(b[p:p + kl])); vals.append(c); p += kl
        return Node(INNER, keys, vals)


# ---------------------------------------------------------------- the store
class KV:
    def __init__(self, data_file, log_file, frames=16, checkpoint_bytes=1 << 20):
        self.wal = WAL(log_file)
        self.bp = BufferPool(data_file, self.wal, frames)
        self.checkpoint_bytes = checkpoint_bytes
        self.tx, self.undo, self.next_tx = None, [], 1
        self.recover()
        if self.bp.get(0)[HDR.size:HDR.size + 8] != MAGIC:
            self.begin()
            self._write_meta(root=1, npages=2)
            self._write_node(1, Node(LEAF, [], [], 0))
            self.commit()

    # ----- pages
    def _meta(self):
        b = self.bp.get(0)
        root = HDR.unpack_from(b, 0)[3]
        npages = struct.unpack_from("<I", b, HDR.size + 8)[0]
        return root, npages
    def _write_meta(self, root, npages):
        page = HDR.pack(0, META, 0, root) + MAGIC + struct.pack("<I", npages)
        self._log(0, page)
    def _write_node(self, pid, node):
        b = node.encode()
        assert len(b) <= PAGE, "node too big"
        self._log(pid, b)
    def _log(self, pid, content):
        new = bytearray(PAGE); new[:len(content)] = content
        rec = self.bp.log_and_apply(self.tx, pid, new)
        if rec: self.undo.append(rec)             # kept in memory for abort
    def _node(self, pid): return Node.decode(self.bp.get(pid))
    def _alloc(self):
        root, n = self._meta(); self._write_meta(root, n + 1); return n

    # ----- transactions
    def begin(self):
        assert self.tx is None, "one writer at a time"
        self.tx, self.undo = self.next_tx, []
        self.next_tx += 1
        self.wal.append(self.tx, BEGIN)
    def commit(self):
        self.wal.append(self.tx, COMMIT)
        self.wal.flush()                          # the commit rule
        self.tx = None
        if self.wal.pos > self.checkpoint_bytes: self.checkpoint()
    def abort(self):
        self._rollback(self.tx, self.undo)
        self.tx = None
    def _rollback(self, tx, updates):
        self.tx = tx
        for lsn, _, _, pid, off, before, after in reversed(updates):
            new = bytearray(self.bp.get(pid)); new[off:off + len(before)] = before
            self.bp.log_and_apply(tx, pid, new)   # compensation, logged like any update
        self.wal.append(tx, ABORT)
        self.wal.flush()
    def _auto(self, fn, *args):
        if self.tx is not None: return fn(*args)
        self.begin()
        try: r = fn(*args)
        except BaseException: self.abort(); raise
        self.commit(); return r
    def checkpoint(self):
        assert self.tx is None
        self.bp.flush_all()                       # every page now on disk ...
        self.wal.restart()                        # ... so the old log is not needed

    # ----- recovery
    def recover(self):
        recs = self.wal.records
        active = {}
        for r in recs:                            # analysis
            tx, kind = r[1], r[2]
            self.next_tx = max(self.next_tx, tx + 1)
            if kind == BEGIN: active[tx] = []
            elif kind == UPDATE: active.setdefault(tx, []).append(r)
            else: active.pop(tx, None)
        for lsn, tx, kind, pid, off, before, after in recs:   # redo: repeat history
            if kind == UPDATE and page_lsn(self.bp.get(pid)) < lsn:
                self.bp.apply(pid, off, after, lsn)
        for tx, updates in active.items():        # undo the losers
            self._rollback(tx, updates)
        self.tx = None
        self.wal.records = []

    # ----- the B+ tree
    def _path(self, key):
        pid, path = self._meta()[0], []
        node = self._node(pid)
        while node.kind == INNER:
            path.append(pid)
            pid = node.vals[bisect_right(node.keys, key)]
            node = self._node(pid)
        return pid, node, path

    def get(self, key):
        _, leaf, _ = self._path(key)
        i = bisect_left(leaf.keys, key)
        return leaf.vals[i] if i < len(leaf.keys) and leaf.keys[i] == key else None

    def scan(self, lo=b"", hi=None):
        _, leaf, _ = self._path(lo)
        while True:
            for k, v in zip(leaf.keys, leaf.vals):
                if hi is not None and k >= hi: return
                if k >= lo: yield k, v
            if leaf.link == 0: return
            leaf = self._node(leaf.link)

    def put(self, key, val):
        assert len(key) <= MAX_KEY and len(val) <= MAX_VAL
        return self._auto(self._put, key, val)

    def delete(self, key):
        return self._auto(self._delete, key)

    def _delete(self, key):
        pid, leaf, _ = self._path(key)
        i = bisect_left(leaf.keys, key)
        if i < len(leaf.keys) and leaf.keys[i] == key:
            del leaf.keys[i], leaf.vals[i]      # no merging: leaves may become empty
            self._write_node(pid, leaf)
            return True
        return False

    def _put(self, key, val):
        pid, leaf, path = self._path(key)
        i = bisect_left(leaf.keys, key)
        if i < len(leaf.keys) and leaf.keys[i] == key: leaf.vals[i] = val
        else: leaf.keys.insert(i, key); leaf.vals.insert(i, val)
        if len(leaf.encode()) <= PAGE:
            self._write_node(pid, leaf); return
        sep, right = self._split(leaf)          # copy up the right leaf's first key
        rpid = self._alloc()
        right.link, leaf.link = leaf.link, rpid
        self._write_node(rpid, right); self._write_node(pid, leaf)
        while path:
            ppid = path.pop(); parent = self._node(ppid)
            j = bisect_right(parent.keys, sep)
            parent.keys.insert(j, sep); parent.vals.insert(j + 1, rpid)
            if len(parent.encode()) <= PAGE:
                self._write_node(ppid, parent); return
            sep, right = self._split(parent)    # push up the middle key
            rpid = self._alloc()
            self._write_node(rpid, right); self._write_node(ppid, parent)
            pid = ppid
        root = self._alloc()                    # the root split: the tree grows
        self._write_node(root, Node(INNER, [sep], [pid, rpid]))
        self._write_meta(root, self._meta()[1])

    @staticmethod
    def _split(node):
        if node.kind == LEAF:
            sizes = [4 + len(k) + len(v) for k, v in zip(node.keys, node.vals)]
        else:
            sizes = [6 + len(k) for k in node.keys]
        half, acc, m = sum(sizes) / 2, 0, 0
        while acc + sizes[m] <= half: acc += sizes[m]; m += 1
        m = max(1, min(m, len(node.keys) - 1))
        if node.kind == LEAF:
            right = Node(LEAF, node.keys[m:], node.vals[m:])
            del node.keys[m:], node.vals[m:]
            return right.keys[0], right
        sep = node.keys[m]
        right = Node(INNER, node.keys[m + 1:], node.vals[m + 1:])
        del node.keys[m:], node.vals[m + 1:]
        return sep, right


# ---------------------------------------------------------------- the crash test
def check(db, model):
    assert dict(db.scan()) == model
    for k, v in model.items(): assert db.get(k) == v

def crash_test(seed, steps=400, frames=4, checkpoint_bytes=60000):
    rng = random.Random(seed)
    data, log = MemFile(), MemFile(append_only=True)
    open_db = lambda: KV(data, log, frames=frames, checkpoint_bytes=checkpoint_bytes)
    db, committed, crashes = open_db(), {}, 0
    for step in range(steps):
        db.begin(); pending = dict(committed)
        for _ in range(rng.randint(1, 6)):
            k = b"key%04d" % rng.randrange(400)
            if rng.random() < 0.8:
                v = rng.randbytes(rng.randint(1, 400)); db.put(k, v); pending[k] = v
            else:
                db.delete(k); pending.pop(k, None)
        r = rng.random()
        if r < 0.1: db.abort()
        elif r < 0.93: db.commit(); committed = pending
        if r >= 0.93 or rng.random() < 0.05:       # crash mid-transaction, or after a commit
            for _ in range(rng.randint(1, 2)):      # sometimes crash during recovery too
                crashes += 1
                data.crash(rng); log.crash(rng)
                db = open_db()
            check(db, committed)
    check(db, committed)
    return crashes

if __name__ == "__main__":
    for seed in range(10):
        print("seed", seed, "passed with", crash_test(seed), "crashes")

```

How it fits together:

* `KV._log` is the only way the tree changes a page, and `BufferPool.log_and_apply` is the
  only way a page changes at all: that single door is what makes recovery possible.
* `BufferPool._write` is the only place a page reaches the data file, and its first line is
  the WAL rule. `commit`'s `flush` is the commit rule. Remove either and the crash test
  fails within a few seeds.
* `abort` and the undo pass of `recover` are the same function, `_rollback`, so the code
  that recovery depends on is exercised every time a transaction aborts normally.
* The page count lives in the meta page, so a split's allocation is logged and undone like
  everything else: a crashed transaction's new pages simply become unused again.
* After a checkpoint the log restarts with a base equal to the old end, so LSNs keep
  growing and every pageLSN on disk stays below every new record's LSN.
:::
