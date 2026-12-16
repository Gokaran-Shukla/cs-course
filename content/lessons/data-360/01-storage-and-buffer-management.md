---
title: "Storage and buffer management"
minutes: 100
objectives:
  - "Explain why a database engine moves data in fixed-size pages, and estimate the cost of a query in page reads"
  - "Lay out variable-length records in a slotted page, and explain why record identifiers survive compaction"
  - "Encode a row as bytes with a fixed part and a variable part"
  - "Build a buffer pool with a page table, pin counts, dirty bits and clock replacement"
  - "Compare LRU, clock and LRU-K, and explain why databases manage their own memory instead of trusting the operating system"
---

Your laptop has 16 GB of memory and a 200 GB database on its SSD. You run a query that
joins three tables, and the answer arrives in a fraction of a second. Somewhere inside the
engine, a component decided which few megabytes of those 200 GB had to be in memory, read
them, kept the useful ones there for the next query, and quietly wrote the changed ones
back. That component is the **storage manager**, and it is the floor every other part of a
database stands on: indexes, query execution, transactions and recovery all speak to it in
one currency, the **page**. In data-260 you met pages and the buffer pool from the outside.
This lesson opens them up: how bytes sit inside a page, and how a buffer pool decides what
stays in memory.

## Why everything is a page

Storage devices are slow in a very particular way. Here are rough latencies on a modern
server; the exact numbers change every few years, but the ratios have stayed similar for
decades.

| Operation | Time | Relative to a memory read |
|---|---|---|
| Read from L1 cache | 1 ns | 0.01× |
| Read a word from main memory (DRAM) | 100 ns | 1× |
| Read 4 KB at random from an NVMe SSD | 20–100 µs | 200–1,000× |
| Read 4 KB at random from a spinning disk | 5–10 ms | 50,000–100,000× |
| Read 1 MB sequentially from an SSD | ~300 µs | |
| Read 1 MB sequentially from a spinning disk | ~5 ms | |

Two lessons follow. First, a trip to storage costs so much that what you fetch on each trip
should be big: once you have paid for the trip, bringing back 4 KB instead of 8 bytes is
nearly free. Second, **sequential** access (reading neighbouring blocks in order) is far
cheaper per byte than **random** access, dramatically so on spinning disks and still
noticeably on SSDs.

So a database divides its files into fixed-size **pages** (also called **blocks**),
typically 4 KB (SQLite's default), 8 KB (PostgreSQL) or 16 KB (MySQL's InnoDB). A page is
the unit of transfer between storage and memory: the engine never reads "row 17", it reads
"page 3 of the `orders` file", which happens to contain row 17. A page is identified by a
**page id**, often a pair (file number, page number), and its position in the file is
simply `page_number * page_size`. This is the same idea as the blocks of a file system in
sys-241: the database just takes control of the layout itself.

Because pages dominate the cost, database people count cost in **page I/Os** rather than in
CPU instructions. You can watch SQLite's pages directly:

```python run
import sqlite3, os

path = "pages_demo.db"
if os.path.exists(path):
    os.remove(path)
conn = sqlite3.connect(path)
print("page size:", conn.execute("PRAGMA page_size").fetchone()[0], "bytes")

conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT, score REAL)")
for batch in range(5):
    conn.executemany("INSERT INTO t (name, score) VALUES (?, ?)",
                     [(f"student-{i:06d}", i * 0.5) for i in range(20_000)])
    conn.commit()
    pages = conn.execute("PRAGMA page_count").fetchone()[0]
    rows = conn.execute("SELECT COUNT(*) FROM t").fetchone()[0]
    print(f"{rows:7d} rows -> {pages:5d} pages, file size {os.path.getsize(path):9,d} bytes,"
          f" about {rows / pages:5.1f} rows per page")
conn.close()
```

Each row here is roughly 30 bytes, so a 4 KB page holds around a hundred of them, and the
file size is exactly `page_count × page_size`.

:::example How many page reads does a full scan cost?
**Problem.** A `readings` table has 50 million rows of 120 bytes each, stored in 8 KB pages
with a 24-byte page header and 4 bytes of bookkeeping per row. How many page reads does
`SELECT AVG(value) FROM readings` cost, and roughly how long does it take on an SSD that
reads 2 GB/s sequentially?

**Plan.** Without an index, the query reads every page of the table once. Work out rows
per page, then pages, then bytes.

**Solution.**

1. Usable space per page: $8192 - 24 = 8168$ bytes.
2. Each row needs $120 + 4 = 124$ bytes, so a page holds $\lfloor 8168 / 124 \rfloor = 65$ rows.
3. Pages: $\lceil 50{,}000{,}000 / 65 \rceil = 769{,}231$ page reads.
4. Bytes: $769{,}231 \times 8192 \approx 6.3$ GB, so about $3$ seconds at 2 GB/s.

**Check.** $65 \times 124 = 8060 \le 8168$, and a 66th row would need $8184 > 8168$, so 65 is
right. If the same 769,231 pages were read *randomly* at 50 µs each, the scan would take
about 38 seconds: the order of the reads matters as much as their number.
:::

## Heap files and record identifiers

The simplest way to store a table is a **heap file**: an unordered collection of pages, each
holding some rows. New rows go wherever there is room. To know where there is room without
reading every page, the engine keeps a small **free-space map** (PostgreSQL's is literally
called that): a few bits per page saying roughly how full it is.

Every row stored in a heap file gets a **record identifier** (**RID**, PostgreSQL calls it a
`ctid`): the pair **(page id, slot number)**. Indexes store RIDs, so an index entry for
customer 42 says "look in page 1,207, slot 5". That makes a promise necessary: **a row's RID
must not change** while indexes point to it, even if the row moves around inside its page.
The slotted page keeps that promise.

(Not every engine uses heap files. SQLite and InnoDB store each table *inside* a B+ tree
ordered by primary key, a **clustered** or **index-organised** table, and secondary indexes
store the primary key instead of a RID. Lesson 2 builds those trees; the page layout below is
used inside their nodes too.)

## The slotted page

Rows have different lengths: a `TEXT` column might hold 3 bytes or 3,000. The standard
layout for variable-length records is the **slotted page**:

```text
 offset 0                                                           offset 4095
 +--------+--------+--------+--------+---------------+--------+--------+--------+
 | header | slot 0 | slot 1 | slot 2 |  free space   | rec 2  | rec 1  | rec 0  |
 +--------+--------+--------+--------+---------------+--------+--------+--------+
            the slot array grows  -->               <--  records grow
```

* The **header** records how many slots there are and where the free space ends.
* The **slot array** (or *line pointer array*) grows forward from the header. Slot $i$ holds
  the **offset** and **length** of record $i$.
* **Records** are written from the end of the page backwards.
* The page is full when the two meet in the middle.

The crucial trick is the extra level of indirection. An index points to *(page, slot)*, never
to a byte offset. When a record is deleted, its slot is marked empty and its bytes become a
**hole**. Later, the page can be **compacted**: live records are slid together towards the
end, and only their slots' offsets change. Every RID still works. The same trick lets a
record grow in place: if it no longer fits, it is moved elsewhere in the page and its slot
updated. (If it no longer fits on the page at all, it moves to another page and leaves a
**forwarding address** in its old slot, so the RID still resolves.)

Here is a real slotted page built on a `bytearray`, the way a C engine would lay it out,
using Python's `struct` module to pack little-endian 16-bit integers:

```python run
import struct

HEADER = struct.Struct("<HH")   # number of slots, offset where free space ends
SLOT = struct.Struct("<HH")     # record offset, record length (offset 0 = empty slot)

class SlottedPage:
    def __init__(self, size=4096):
        self.size = size
        self.data = bytearray(size)
        HEADER.pack_into(self.data, 0, 0, size)

    def _header(self):
        return HEADER.unpack_from(self.data, 0)

    def _slot(self, i):
        return SLOT.unpack_from(self.data, HEADER.size + i * SLOT.size)

    def _set_slot(self, i, off, length):
        SLOT.pack_into(self.data, HEADER.size + i * SLOT.size, off, length)

    def contiguous_free(self):
        n, free_end = self._header()
        return free_end - (HEADER.size + n * SLOT.size)

    def total_free(self):
        n, _ = self._header()
        live = sum(self._slot(i)[1] for i in range(n) if self._slot(i)[0] != 0)
        return self.size - HEADER.size - n * SLOT.size - live

    def insert(self, rec):
        n, free_end = self._header()
        empty = [i for i in range(n) if self._slot(i)[0] == 0]
        slot = empty[0] if empty else n
        need = len(rec) + (0 if empty else SLOT.size)
        if need > self.total_free():
            return None                               # page full: try another page
        if need > self.contiguous_free():
            self.compact()                            # enough room, but in holes
            n, free_end = self._header()
        off = free_end - len(rec)
        self.data[off:off + len(rec)] = rec
        self._set_slot(slot, off, len(rec))
        HEADER.pack_into(self.data, 0, max(n, slot + 1), off)
        return slot

    def get(self, slot):
        off, length = self._slot(slot)
        return None if off == 0 else bytes(self.data[off:off + length])

    def delete(self, slot):
        self._set_slot(slot, 0, 0)                    # bytes stay: a hole until compaction

    def compact(self):
        n, _ = self._header()
        end = self.size
        for i in range(n):
            off, length = self._slot(i)
            if off != 0:
                rec = bytes(self.data[off:off + length])
                end -= length
                self.data[end:end + length] = rec
                self._set_slot(i, end, length)        # only the offset changes
        HEADER.pack_into(self.data, 0, n, end)

page = SlottedPage(size=64)                           # a tiny page so we can see it fill
a = page.insert(b"alice:91")
b = page.insert(b"bob:77")
c = page.insert(b"carmen:88")
print("slots:", a, b, c, " contiguous free:", page.contiguous_free())
page.delete(b)
print("after deleting slot 1: contiguous", page.contiguous_free(), "total", page.total_free())
d = page.insert(b"dimitri-papadopoulos-ii:65")       # reuses slot 1, forces compaction
print("new record went to slot", d, "| contiguous free now", page.contiguous_free())
for s in range(3):
    print(s, page.get(s), "at offset", page._slot(s)[0])
```

Watch slot 2: `carmen:88` moved during compaction (its offset changed), but it is still slot
2, so any index entry pointing to *(this page, 2)* still finds it.

:::note Where the header bytes go in real engines
A real page header holds more: the page's own id, a checksum to detect torn or corrupted
writes, the **page LSN** used by recovery (lesson 7), and flags. PostgreSQL's header is
24 bytes and each line pointer is 4 bytes, the same shape as ours.
:::

## Encoding a row

What goes inside a record? The engine must turn a row such as `(42, 'Lena', 1250)` into
bytes and back again, a process called **serialisation**. A common layout puts the
**fixed-length** columns first, at known offsets, followed by an array of offsets for the
**variable-length** columns, followed by their bytes. A **null bitmap**, one bit per
column, says which columns are `NULL` so that they take no space at all.

```text
 | null bitmap | id (4 B) | balance (8 B) | end of name (2 B) | end of city (2 B) | name bytes | city bytes |
```

Because the fixed columns sit at fixed offsets, reading `balance` never requires parsing
`name`. That is why many engines reorder columns physically regardless of the order in
`CREATE TABLE`.

```python run
import struct

FIXED = struct.Struct("<Biq")          # null bitmap, id (int32), balance (int64)
OFFS = struct.Struct("<HH")            # end offsets of the two variable columns

def encode(row):
    id_, balance, name, city = row
    nulls = (name is None) << 0 | (city is None) << 1
    name_b = (name or "").encode("utf-8")
    city_b = (city or "").encode("utf-8")
    var_start = FIXED.size + OFFS.size
    ends = (var_start + len(name_b), var_start + len(name_b) + len(city_b))
    return FIXED.pack(nulls, id_, balance) + OFFS.pack(*ends) + name_b + city_b

def decode(rec):
    nulls, id_, balance = FIXED.unpack_from(rec, 0)
    name_end, city_end = OFFS.unpack_from(rec, FIXED.size)
    start = FIXED.size + OFFS.size
    name = None if nulls & 1 else rec[start:name_end].decode("utf-8")
    city = None if nulls & 2 else rec[name_end:city_end].decode("utf-8")
    return (id_, balance, name, city)

def read_balance(rec):                 # no parsing of the strings needed
    return struct.unpack_from("<q", rec, 5)[0]

for row in [(42, 1250, "Lena", "Thuwal"), (7, -30, "Søren", None)]:
    rec = encode(row)
    print(len(rec), "bytes:", rec.hex(" "))
    print("   decoded:", decode(rec), "| balance read directly:", read_balance(rec))
```

`Søren` takes 6 bytes because `ø` needs two bytes in UTF-8, which is one reason byte
lengths and character counts must never be confused. The `None` city costs zero bytes:
only its bit in the bitmap is set.

## The buffer manager

The **buffer manager** (or **buffer pool manager**) owns a fixed region of memory divided
into **frames**, each exactly one page in size. Every other component asks it for pages; no
one else touches the disk. Its data structures are small:

* A **page table**: a hash map from page id to the frame that holds it. (Not to be confused
  with the operating system's page table from sys-241, though the idea is the same.)
* For each frame: the page id it holds, a **pin count** and a **dirty bit**.

The interface has two main calls:

1. `fetch(page_id)`: if the page is in the pool (a **hit**), return its frame. On a
   **miss**, choose a **victim** frame, write its page back to disk *if it is dirty*, read
   the requested page into it, and update the page table. Either way, increase the frame's
   **pin count**.
2. `unpin(page_id, dirty)`: the caller is finished with the page for now. Decrease the pin
   count, and set the dirty bit if the caller changed the page.

A **pinned** frame (pin count above zero) is in use by someone, perhaps a query halfway
through reading its rows, so it must never be chosen as a victim. A **dirty** frame holds
changes that are not yet on disk, so evicting it costs a write first. Pin counts are
*counts*, not flags, because several queries may use the same page at once.

Which unpinned frame should be the victim? Real LRU needs a linked list updated on every
single access, which is costly when hundreds of threads touch pages millions of times a
second. Most engines use **clock** (also called *second chance*), the same approximation
you met for operating-system page replacement in sys-241: each frame has a **reference bit**,
set on every access. A "clock hand" sweeps round the frames; a frame with its bit set gets a
second chance (the bit is cleared and the hand moves on), and the first unpinned frame
found with its bit clear is the victim.

```python run
PAGE = 4096

class Disk:
    def __init__(self):
        self.pages, self.reads, self.writes = {}, 0, 0
    def read(self, pid):
        self.reads += 1
        return bytearray(self.pages.get(pid, bytes(PAGE)))
    def write(self, pid, data):
        self.writes += 1
        self.pages[pid] = bytes(data)

class Frame:
    def __init__(self):
        self.page_id, self.data, self.pins, self.dirty, self.ref = None, None, 0, False, False

class BufferPool:
    def __init__(self, disk, n_frames):
        self.disk = disk
        self.frames = [Frame() for _ in range(n_frames)]
        self.table = {}                          # page id -> frame index
        self.hand = 0
        self.hits = self.misses = 0

    def fetch(self, pid):
        if pid in self.table:
            self.hits += 1
            f = self.frames[self.table[pid]]
        else:
            self.misses += 1
            i = self._victim()
            f = self.frames[i]
            if f.page_id is not None:
                if f.dirty:
                    self.disk.write(f.page_id, f.data)   # write back before reuse
                del self.table[f.page_id]
            f.page_id, f.data, f.dirty = pid, self.disk.read(pid), False
            self.table[pid] = i
        f.pins += 1
        f.ref = True
        return f.data

    def unpin(self, pid, dirty=False):
        f = self.frames[self.table[pid]]
        assert f.pins > 0, f"unpin of page {pid} that is not pinned"
        f.pins -= 1
        f.dirty = f.dirty or dirty

    def _victim(self):
        for _ in range(2 * len(self.frames)):    # two sweeps are always enough
            f = self.frames[self.hand]
            i, self.hand = self.hand, (self.hand + 1) % len(self.frames)
            if f.page_id is None:
                return i                         # an empty frame: use it
            if f.pins > 0:
                continue                         # in use: never evict
            if f.ref:
                f.ref = False                    # second chance
            else:
                return i
        raise RuntimeError("buffer pool exhausted: every frame is pinned")

    def flush_all(self):
        for f in self.frames:
            if f.page_id is not None and f.dirty:
                self.disk.write(f.page_id, f.data)
                f.dirty = False

disk = Disk()
pool = BufferPool(disk, n_frames=3)
# A query updates page 1, reads 2 and 3, then comes back to 1: still cached.
for pid, change in [(1, True), (2, False), (3, False), (1, False), (4, False), (5, False)]:
    data = pool.fetch(pid)
    if change:
        data[0:5] = b"hello"
    pool.unpin(pid, dirty=change)
    print(f"page {pid}: pool holds {sorted(pool.table)}  disk reads={disk.reads} writes={disk.writes}")
print("hits:", pool.hits, "misses:", pool.misses)
print("page 1 on disk starts with", disk.pages[1][:5])

# Pin leak: three pages fetched and never unpinned exhaust the pool.
pool2 = BufferPool(Disk(), n_frames=3)
for pid in (10, 11, 12):
    pool2.fetch(pid)
try:
    pool2.fetch(13)
except RuntimeError as e:
    print("error:", e)
```

Notice when page 1 reached the disk: not when it was changed, but when it was evicted to
make room for page 4. (Clock evicted it even though it had just been used again: every
reference bit was set, so the sweep cleared them all and came back round to frame 0.) Writing changes lazily, at eviction or in a background "flusher",
saves many writes when a hot page is changed repeatedly. It also creates the central
problem of lesson 7: after a crash, what is on disk and what was only in memory?

:::example Tracing clock by hand
**Problem.** A pool has 3 frames, all empty, and the hand starts at frame 0. No page stays
pinned. Trace clock on the reference string `A B C A D B E`. Which accesses hit, and what
does the pool hold at the end?

**Plan.** Keep each frame's page and reference bit, and the hand position. On a miss, sweep
from the hand: clear set bits, take the first frame whose bit is clear.

**Solution.**

1. `A`, `B`, `C`: misses into empty frames 0, 1, 2. Frames: `A¹ B¹ C¹` (superscript = ref
   bit). The hand has wrapped back to 0.
2. `A`: hit, its bit is already 1. Frames `A¹ B¹ C¹`.
3. `D`: miss. Sweep: A has bit 1 → clear it, move on; B → clear; C → clear; back at A, bit 0
   → victim. Frames `D¹ B⁰ C⁰`, hand at 1.
4. `B`: hit, set its bit. Frames `D¹ B¹ C⁰`.
5. `E`: miss. Hand at 1: B has bit 1 → clear; hand at 2: C has bit 0 → victim. Frames
   `D¹ B⁰ E¹`, hand at 0.

Hits: the second `A` and the second `B` (2 of 7). Final pool: D, B, E.

**Check.** Exact LRU behaves differently. When `D` arrives, the order of last use is
B (oldest), C, A, so LRU evicts **B**, not A, and then misses on the next `B`. Clock gave A only one "second
chance", and since every bit was set, the sweep cleared them all and came back round to A:
clock is an approximation, and with all bits set it degenerates to FIFO. Run the class above
with `n_frames=3` on the same string to confirm.
:::

## Choosing victims well, and why not let the OS do it?

**Replacement policy.** LRU assumes that a page used recently will be used again soon.
That holds for the root of a B+ tree, but fails badly for a big table scan: each scanned page
is touched once, yet LRU happily evicts a hot index page to keep it. You saw this
**sequential flooding** in data-260. Engines fight it in three ways:

* **LRU-K** (O'Neil, O'Neil and Weikum, 1993) remembers the last $K$ access times of each
  page (usually $K = 2$) and evicts the page whose $K$-th most recent access is oldest. A
  page seen only once, like a scanned page, has an infinitely old second access, so it goes
  first. One access is chance; two is evidence.
* **Ring buffers for scans.** PostgreSQL gives a large sequential scan a small private ring
  of 256 KB, so it recycles its own frames instead of flushing everyone else's.
* **Hints from the query.** The query executor knows it is scanning, so it can tell the
  buffer manager to put those pages at the *cold* end of the list.

**Why not the operating system?** The OS already has a page cache, and `mmap` would let a
database pretend its whole file is in memory. Several databases tried it; most serious
engines avoid it, for reasons that follow from everything above:

1. **Write ordering.** The OS may write a dirty page to disk whenever it likes. Lesson 7 shows
   that a database must never let a changed page reach disk before the log record
   describing the change. With `mmap` it cannot stop the kernel.
2. **Eviction knowledge.** The OS sees only memory accesses; the database knows that this
   page is a scan page, that one is the root of an index, and that one is pinned by a
   running query.
3. **Stalls and errors.** A page fault blocks the thread invisibly, in the middle of
   whatever it was doing, and an I/O error arrives as a signal instead of an error code.
4. **Double buffering.** Reading through the OS cache *and* a buffer pool keeps two copies of
   every page. Engines open their files with direct I/O (`O_DIRECT` on Linux) to bypass the
   OS cache. (PostgreSQL is the famous exception: it relies on the OS cache as a second tier.)

The paper by Crotty, Leis and Pavlo, *Are You Sure You Want to Use MMAP in Your Database
Management System?* (CIDR 2022), measures these problems in detail.

:::warning Common mistakes
- **Forgetting to unpin.** Every `fetch` needs a matching `unpin`, on every path, including
  errors. A leaked pin makes the frame unevictable forever; leak enough and the pool
  reports that every frame is pinned. Real engines use a guard object (C++ RAII, Rust
  `Drop`, Python `with`) to make the unpin automatic.
- **Treating a RID as a byte address.** A RID is *(page, slot)*. Byte offsets change on every
  compaction; slot numbers do not.
- **Forgetting the slot array in space calculations.** Each record costs its own bytes *plus*
  a slot entry. A page of 4-byte slots and 10-byte records holds far fewer records than
  page size ÷ 10.
- **Confusing "dirty" with "pinned".** Dirty means "different from the disk copy, write it
  before evicting". Pinned means "in use, do not evict". A page can be either, both, or
  neither.
- **Counting CPU work instead of I/O.** Comparing keys in memory costs nanoseconds; one
  random page read costs tens of microseconds. A plan that does a million comparisons but
  ten fewer page reads may well be the faster one.
- **Confusing bytes with characters.** `len("Søren")` is 5 characters but 6 UTF-8 bytes.
  Space calculations need bytes.
:::

:::quiz Quick check
- q: "Why do indexes store RIDs as (page, slot) rather than (page, byte offset)?"
  options: ["Slot numbers take less space than offsets", "Records can move within a page during compaction without invalidating index entries", "Byte offsets cannot be stored in 16 bits", "The operating system requires slot numbers"]
  answer: B
  solution: |
    1. Compaction slides live records together, so their byte offsets change.
    2. Only the slot's stored offset is updated; the slot number stays the same.
    3. So an index entry naming the slot still finds the record: **B**.
    4. A is not the reason (both are small integers); C is false for typical page sizes; D is unrelated.
- q: "A frame has pin count 0 and its dirty bit set. What must happen if the clock hand chooses it as the victim?"
  options: ["Nothing: it cannot be evicted", "Its page must be written to disk before the frame is reused", "The page is discarded, since it is unpinned", "The pin count is increased first"]
  answer: B
  solution: |
    1. Pin count 0 means nobody is using it, so it *may* be evicted (A is wrong).
    2. Dirty means memory holds changes the disk copy lacks.
    3. Discarding it would lose those changes (C is wrong), so it is written back first: **B**.
    4. D confuses pinning with eviction.
- q: "Which are reasons database engines avoid relying on `mmap` and the OS page cache? Select all that apply."
  type: multi
  options: ["The OS may write a dirty page to disk before the log record describing the change", "The OS cannot read pages larger than 4 KB", "The database knows access patterns (scans, index roots) that the OS cannot see", "A page fault stalls a thread invisibly, and I/O errors arrive as signals"]
  answer: [A, C, D]
  solution: |
    1. A: the write-ahead rule needs control over when pages reach disk; the kernel's writeback ignores it. Correct.
    2. B: false; the OS reads and maps files of any size, and page size is not the problem.
    3. C: the buffer manager can treat scan pages and index roots differently; the kernel sees only memory touches. Correct.
    4. D: a fault blocks the thread mid-operation, and an I/O error becomes `SIGBUS`. Correct.
- q: "A heap file has 10,000 pages. A query reads every page once in order, then does it again. The buffer pool has 9,000 frames and uses exact LRU. How many of the second pass's reads hit?"
  options: ["9,000", "0", "1,000", "10,000"]
  answer: B
  solution: |
    1. After the first pass the pool holds the last 9,000 pages: pages 1,001 to 10,000.
    2. The second pass starts with page 1, a miss, which evicts the least recently used page, 1,001.
    3. Page 2 misses and evicts 1,002, and so on: each page is evicted just before it is needed.
    4. Every read misses: **0** hits. This is sequential flooding.
:::

## Exercises

:::exercise [easy] How many rows fit?
Write `rows_per_page(page_size, header, slot_size, row_size)` returning how many rows of
`row_size` bytes fit on one slotted page, and `pages_needed(n_rows, page_size, header,
slot_size, row_size)` returning how many pages a heap file of `n_rows` rows needs.

```python starter
def rows_per_page(page_size, header, slot_size, row_size):
    pass

def pages_needed(n_rows, page_size, header, slot_size, row_size):
    pass
```

```python tests
assert rows_per_page(8192, 24, 4, 120) == 65
assert rows_per_page(4096, 4, 4, 10) == 292, "each row costs 10 + 4 bytes"
assert rows_per_page(4096, 4, 4, 5000) == 0, "a row bigger than the page does not fit"
assert pages_needed(50_000_000, 8192, 24, 4, 120) == 769_231
assert pages_needed(65, 8192, 24, 4, 120) == 1
assert pages_needed(66, 8192, 24, 4, 120) == 2
assert pages_needed(0, 8192, 24, 4, 120) == 0
```

:::solution
```python
def rows_per_page(page_size, header, slot_size, row_size):
    return (page_size - header) // (row_size + slot_size)

def pages_needed(n_rows, page_size, header, slot_size, row_size):
    per_page = rows_per_page(page_size, header, slot_size, row_size)
    return -(-n_rows // per_page)          # ceiling division
```
Each row costs its own bytes **plus** one slot entry, and the header is paid once per page.
Floor division gives whole rows per page; the page count is a ceiling, because a partly
filled last page still costs a whole page. `-(-a // b)` is integer ceiling division without
floating-point rounding risk.
:::
:::

:::exercise [easy] Packing a RID
Many engines pack a RID into one 64-bit integer: the page number in the high 48 bits and
the slot number in the low 16 bits. Write `encode_rid(page, slot)` and `decode_rid(rid)`.
Raise `ValueError` if `slot` does not fit in 16 bits or `page` does not fit in 48 bits.

```python starter
def encode_rid(page, slot):
    pass

def decode_rid(rid):
    pass
```

```python tests
assert encode_rid(0, 0) == 0
assert encode_rid(1, 0) == 65536
assert encode_rid(3, 5) == 3 * 65536 + 5
assert decode_rid(encode_rid(1207, 5)) == (1207, 5)
assert decode_rid(encode_rid(2**48 - 1, 65535)) == (2**48 - 1, 65535)
for bad in [(0, 65536), (2**48, 0), (-1, 0)]:
    try:
        encode_rid(*bad)
        assert False, f"encode_rid{bad} should raise ValueError"
    except ValueError:
        pass
```

:::solution
```python
def encode_rid(page, slot):
    if not (0 <= slot < 1 << 16) or not (0 <= page < 1 << 48):
        raise ValueError("page or slot out of range")
    return (page << 16) | slot

def decode_rid(rid):
    return rid >> 16, rid & 0xFFFF
```
Shifting the page left by 16 bits leaves the low 16 bits free for the slot; `|` combines
them. Decoding shifts back and masks with `0xFFFF` (sixteen 1 bits). Sorting packed RIDs
sorts them by page first, which is useful: an engine that sorts the RIDs from an index
before fetching rows visits each page once, in file order (PostgreSQL's *bitmap heap scan*
does exactly this).
:::
:::

:::exercise [medium] Compact a page
A page is a `bytearray` and a list `slots` of `(offset, length)` pairs, with `None` for
deleted slots. Write `compact(page, slots)` that returns a **new** bytearray of the same
size and a **new** slot list, with every live record moved so that the records are packed
against the end of the page, slot 0's record last (at the very end), then slot 1's just before
it, and so on. Deleted slots stay `None`. Bytes outside the records may be anything.

```python starter
def compact(page, slots):
    pass
```

```python tests
page = bytearray(32)
page[28:32] = b"AAAA"; page[20:24] = b"CCCC"; page[24:28] = b"bbbb"
slots = [(28, 4), None, (20, 4)]
new, new_slots = compact(page, slots)
assert len(new) == 32
assert new_slots == [(28, 4), None, (24, 4)], new_slots
assert bytes(new[28:32]) == b"AAAA" and bytes(new[24:28]) == b"CCCC"
page2 = bytearray(b".." * 10)
page2[2:5] = b"xyz"; page2[10:12] = b"pq"
new2, s2 = compact(page2, [(2, 3), (10, 2), None])
assert s2 == [(17, 3), (15, 2), None]
assert bytes(new2[17:20]) == b"xyz" and bytes(new2[15:17]) == b"pq"
assert compact(bytearray(8), [None, None]) == (bytearray(8), [None, None])
```

:::solution
```python
def compact(page, slots):
    new = bytearray(len(page))
    new_slots = []
    end = len(page)
    for s in slots:
        if s is None:
            new_slots.append(None)
            continue
        off, length = s
        end -= length
        new[end:end + length] = page[off:off + length]
        new_slots.append((end, length))
    return new, new_slots
```
We walk the slots in order and place each live record just before the previous one, so
the record area ends up as one solid block at the end of the page and all the free space
is one contiguous gap in the middle. Only offsets change; the index of each entry in
`new_slots` (the slot number) is the same, which is what keeps RIDs valid. Copying into a
fresh buffer avoids overwriting a record we have not moved yet (doing it in place requires
moving records in order of decreasing offset).
:::
:::

:::exercise [medium] Clock evictions
Write `clock_evictions(n_frames, refs)` that simulates clock replacement (no pinning; the
hand starts at frame 0; empty frames are filled in order 0, 1, 2, …; a hit sets the
reference bit; a newly loaded page has its bit set; after choosing a victim the hand moves
one past it) and returns the list of pages evicted, in order.

```python starter
def clock_evictions(n_frames, refs):
    pass
```

```python tests
assert clock_evictions(3, list("ABCADBE")) == ["A", "C"], "see the worked example"
assert clock_evictions(3, list("ABC")) == []
assert clock_evictions(1, list("ABA")) == ["A", "B"]
assert clock_evictions(2, list("ABABAB")) == []
assert clock_evictions(3, list("ABCDABCD")) == ["A", "B", "C", "D", "A"], "a cyclic scan one page too big"
```

:::hint
Keep two lists, `pages` and `bits`, of length `n_frames`, a `hand`, and a dict from page to
frame. On a miss with no empty frame, loop: if `bits[hand]` is set, clear it and advance;
otherwise that frame is the victim.
:::

:::solution
```python
def clock_evictions(n_frames, refs):
    pages = [None] * n_frames
    bits = [False] * n_frames
    where = {}
    hand = 0
    evicted = []
    for p in refs:
        if p in where:
            bits[where[p]] = True
            continue
        while True:
            if pages[hand] is None or not bits[hand]:
                break
            bits[hand] = False
            hand = (hand + 1) % n_frames
        if pages[hand] is not None:
            evicted.append(pages[hand])
            del where[pages[hand]]
        pages[hand], bits[hand] = p, True
        where[p] = hand
        hand = (hand + 1) % n_frames
    return evicted
```
The loop always terminates: one full sweep clears every bit, so the second sweep finds a
victim. Empty frames count as immediate victims, and because the hand starts at 0 and moves
one step after each load, they fill in order. The last test shows clock's weakness on a
cyclic scan one page larger than the pool: like LRU, it evicts each page just before its
next use.
:::
:::

:::exercise [hard] LRU-2 beats LRU on a mixed workload
Write `lru_k_hits(capacity, refs, k)` that simulates **LRU-K** and returns the number of
hits. Keep, for every page ever seen (resident or not), the times of its last `k` accesses
(time = position in `refs`). On a miss with a full pool, evict the resident page whose
`k`-th most recent access is oldest; a page with fewer than `k` recorded accesses counts as
infinitely old, and ties among those are broken by the oldest *most recent* access. With
`k = 1` this is exactly LRU.

```python starter
def lru_k_hits(capacity, refs, k):
    pass
```

```python tests
hot = ["root", "inner"]
workload = []
for i in range(200):
    workload += hot + [f"scan{i}"]           # two hot index pages, then a scanned page
lru = lru_k_hits(3, workload, 1)
lru2 = lru_k_hits(3, workload, 2)
assert lru == 398, f"LRU should get 398 hits, got {lru}"
assert lru2 == 398, f"LRU-2 should also get 398 hits, got {lru2}"
workload2 = []
for i in range(100):
    workload2 += ["root", f"s{i}a", f"s{i}b", "inner", f"s{i}c"]
assert lru_k_hits(3, workload2, 1) == 0, "LRU is flooded by the scans"
assert lru_k_hits(3, workload2, 2) == 196, "LRU-2 keeps root and inner after their second use"
assert lru_k_hits(2, list("ABAB"), 2) == 2
assert lru_k_hits(1, list("AAB"), 1) == 1
```

:::hint
Store `history[page]` as a list of access times, keeping only the last `k`. A page's
"K-distance key" for eviction can be the tuple `(kth_time, last_time)`, where `kth_time` is
`-1` (older than any real time) when the page has fewer than `k` accesses; evict the resident
page with the smallest tuple. Record the current access in the history *after* choosing the
victim.
:::

:::solution
```python
def lru_k_hits(capacity, refs, k):
    history = {}
    resident = set()
    hits = 0
    for t, p in enumerate(refs):
        if p in resident:
            hits += 1
        else:
            if len(resident) >= capacity:
                def key(q):
                    h = history[q]
                    kth = h[-k] if len(h) >= k else -1
                    return (kth, h[-1])
                resident.remove(min(resident, key=key))
            resident.add(p)
        history.setdefault(p, []).append(t)
        history[p] = history[p][-k:]
    return hits
```
With `k = 1`, `h[-1]` is the last access, so the victim is the least recently used page:
plain LRU. With `k = 2`, a scanned page has only one access, so its key starts with `-1`
and it is evicted before any page that has been used twice. In `workload2` the scans touch
three new pages between consecutive uses of `root`, so LRU evicts `root` and `inner` every
time and gets no hits at all, while LRU-2 keeps both hot pages after their second use and
loses only the cold scan pages. Keeping history for non-resident pages matters: without it,
a page that comes back would be indistinguishable from a brand-new one. (Real
implementations forget history after a "retained information period" to bound memory.)
:::
:::

:::exercise [hard] A buffer pool with pins, dirty pages and LRU
Implement `class BufferPool` with:

* `__init__(self, capacity)`; the "disk" is a dict `self.disk` from page id to contents
  (missing pages read as `""`), and counters `self.reads` and `self.writes`;
* `fetch(pid)` returning the page's current contents and pinning it; on a miss, evict the
  **least recently used unpinned** page (writing it to `self.disk` first if dirty), and raise
  `RuntimeError` if every frame is pinned;
* `write(pid, contents)`: the page must be pinned; replace its in-memory contents and mark it dirty;
* `unpin(pid)`;
* `flush()`: write every dirty page to disk and mark it clean.

"Recently used" means the most recent `fetch`.

```python starter
class BufferPool:
    def __init__(self, capacity):
        self.capacity = capacity
        self.disk = {}
        self.reads = 0
        self.writes = 0

    def fetch(self, pid):
        pass

    def write(self, pid, contents):
        pass

    def unpin(self, pid):
        pass

    def flush(self):
        pass
```

```python tests
bp = BufferPool(2)
bp.disk = {1: "one", 2: "two", 3: "three"}
assert bp.fetch(1) == "one"; bp.write(1, "ONE"); bp.unpin(1)
assert bp.fetch(2) == "two"; bp.unpin(2)
assert bp.disk[1] == "one", "dirty page must not reach disk before eviction"
assert bp.fetch(3) == "three"; bp.unpin(3)          # evicts 1 (LRU), writing it back
assert bp.disk[1] == "ONE" and bp.writes == 1
assert bp.fetch(2) == "two"; bp.unpin(2)            # a hit
assert bp.reads == 3, f"expected 3 disk reads, got {bp.reads}"
assert bp.fetch(1) == "ONE"                          # evicts 3 (clean: no write); 1 stays pinned
assert bp.writes == 1
assert bp.fetch(2) == "two"                          # hit; now both frames pinned
try:
    bp.fetch(4)
    assert False, "should raise when every frame is pinned"
except RuntimeError:
    pass
bp.unpin(2)
assert bp.fetch(4) == "", "page 4 was never written: reads as empty"
bp.write(4, "four"); bp.write(1, "uno")
bp.flush()
assert bp.disk[4] == "four" and bp.disk[1] == "uno" and bp.writes == 3
bp.flush()
assert bp.writes == 3, "flush must not rewrite clean pages"
```

:::hint
An `OrderedDict` keyed by page id, holding `[contents, pins, dirty]`, gives LRU order:
`move_to_end` on every fetch, and scan from the front for the first entry with zero pins.
:::

:::solution
```python
from collections import OrderedDict

class BufferPool:
    def __init__(self, capacity):
        self.capacity = capacity
        self.disk = {}
        self.reads = 0
        self.writes = 0
        self.frames = OrderedDict()          # pid -> [contents, pins, dirty]

    def fetch(self, pid):
        if pid not in self.frames:
            if len(self.frames) >= self.capacity:
                victim = next((p for p, f in self.frames.items() if f[1] == 0), None)
                if victim is None:
                    raise RuntimeError("all frames pinned")
                contents, _, dirty = self.frames.pop(victim)
                if dirty:
                    self.disk[victim] = contents
                    self.writes += 1
            self.reads += 1
            self.frames[pid] = [self.disk.get(pid, ""), 0, False]
        f = self.frames[pid]
        f[1] += 1
        self.frames.move_to_end(pid)
        return f[0]

    def write(self, pid, contents):
        f = self.frames[pid]
        assert f[1] > 0, "write to an unpinned page"
        f[0] = contents
        f[2] = True

    def unpin(self, pid):
        f = self.frames[pid]
        assert f[1] > 0
        f[1] -= 1

    def flush(self):
        for pid, f in self.frames.items():
            if f[2]:
                self.disk[pid] = f[0]
                self.writes += 1
                f[2] = False
```
The `OrderedDict` keeps pages from least to most recently fetched, so the victim is the first
entry with no pins; pinned pages are skipped however old they are. A dirty victim is written
back before its frame is reused, and a clean victim is simply dropped (its disk copy is
already correct), which is why evicting page 3 cost no write. `flush` writes only dirty
pages and then clears their bits, so a second flush does nothing: real engines run a
background writer doing exactly this, so that evictions rarely have to wait for a write.
:::
:::

:::summary
- Storage is slow and favours large, sequential transfers, so a database moves data in fixed-size **pages** (4–16 KB) and measures cost in **page I/Os**.
- A **heap file** is an unordered set of pages; each row has a **RID** = (page id, slot number), which indexes store.
- A **slotted page** has a header, a slot array growing forward and records growing backward. Deleting leaves holes; **compaction** moves records but changes only slot offsets, so RIDs stay valid.
- Rows are **serialised** with fixed-length columns at fixed offsets, an offset array for variable-length columns and a null bitmap.
- The **buffer manager** maps page ids to **frames** with a page table, tracks **pin counts** (in use, never evict) and **dirty bits** (write back before eviction), and writes changes lazily.
- **Clock** approximates LRU cheaply; **LRU-K** and scan ring buffers resist **sequential flooding**.
- Engines manage their own buffer pool rather than trusting `mmap` and the OS, to control write ordering, use access-pattern knowledge and avoid hidden stalls.
:::
