---
title: "Crash consistency and journaling"
minutes: 85
objectives:
  - "Explain why a crash in the middle of a file-system update can leave the disk inconsistent"
  - "Enumerate the possible crash states of an update and classify them"
  - "Explain how fsck repairs a file system and why it is slow"
  - "Trace data journaling and ordered (metadata) journaling, including recovery, and explain why write ordering matters"
---

Appending one block to a file looks like one operation to a program, but the previous
lesson showed that the file system must change three separate places on disk: the new
data block, the data bitmap (to mark the block used) and the file's inode (to point to it
and record the new size). A disk writes one block at a time, and may even write them in
a different order from the one requested. Now pull the power cord after the inode has been
written but before the data block has. When the machine restarts, the file's last block
points at whatever bytes happened to be lying in that block: perhaps part of someone
else's deleted email. Every file system must survive a power failure or kernel crash at
*any* instant without corrupting itself. This lesson shows how, with an idea, the
**journal**, that is also the foundation of every database.

## The crash-consistency problem

Name the three blocks of the append: the inode **I** (new version: points to the new block,
size increased), the bitmap **B** (new version: block marked used) and the data block
**D** (new contents). The file system's on-disk structures are **consistent** when they
agree with each other: every block an inode points to is marked used in the bitmap, every
block marked used is pointed to by some inode, link counts match directory entries, and so
on.

The write requests leave the page cache for the disk together. The disk (and its own
cache) may complete them in any order, so after a crash **any subset** of the three may have
reached the disk. There are $2^3 = 8$ subsets. Two are harmless by construction: none of
them, or all of them. Here are the other six.

| Written | What the disk now says | Verdict |
|---|---|---|
| D only | data written, but no inode points to it and the bitmap says free | consistent: as if the append never happened (the user loses the data, but the file system is fine) |
| I only | inode points to the block, bitmap says it is free | **inconsistent**; and the inode points at **garbage** (old contents) |
| B only | block marked used, but nothing points to it | **inconsistent**: a **space leak**, the block is lost forever |
| I and B | metadata agrees | consistent metadata, but the file contains **garbage** |
| I and D | inode points to the right data, bitmap says free | **inconsistent**: the block may be given to another file later |
| B and D | block used and written, but unreachable | **inconsistent**: a space leak |

The model below represents the disk as a dictionary, applies every subset of the three
writes to it, and classifies the result.

```python run
from itertools import combinations

def check(disk):
    if disk["I"] != disk["B"]:
        return "INCONSISTENT: inode and bitmap disagree"
    if disk["I"] == "v2" and disk["D"] != "new":
        return "GARBAGE: inode points at a block never written"
    return "consistent"

writes = {"I": "v2", "B": "v2", "D": "new"}            # the three writes of one append
for k in range(4):
    for done in combinations(writes, k):               # every subset that reached the disk
        disk = {"I": "v1", "B": "v1", "D": "old"}      # the state before the append
        for block in done:
            disk[block] = writes[block]
        print(f"written {', '.join(done) or '(nothing)':9} -> {check(disk)}")
```

What we want is for the update to be **atomic** with respect to crashes: after a crash, the
disk should show either the complete old state or the complete new state, never a mixture.
The disk only promises that a single **sector** (512 bytes) is written atomically. The rest
is up to the file system.

## Solution 1: check and repair afterwards (fsck)

The first approach, used by early Unix systems, was to let inconsistencies happen and fix
them at boot. The **file system checker**, `fsck`, scans the entire file system:

1. **Superblock**: sanity-check the sizes and counts.
2. **Free blocks**: walk every inode and every indirect block to find all blocks in use, and
   **rebuild the bitmaps** from that, trusting the inodes over the bitmaps.
3. **Inode state**: check each inode's type and fields; clear inodes that are corrupt.
4. **Link counts**: walk the entire directory tree from the root, count the references to
   each inode, and fix link counts that disagree. Inodes in use but referenced by no
   directory are moved to `lost+found`.
5. **Duplicates and bad pointers**: two inodes pointing to the same block, or pointers
   outside the disk, are cleared or copied.
6. **Directories**: check that `.` and `..` are right and every entry names an allocated
   inode.

fsck has two deep problems. First, it cannot tell **garbage** from data: in the "I and B"
case the metadata is perfectly consistent, so fsck sees nothing wrong, and the file keeps
the garbage. Second, it is **slow**: it reads every inode and every directory on the disk,
so its run time grows with the size of the disk, not with the size of the damage. On a
multi-terabyte disk that can mean hours of downtime to repair what was perhaps three blocks
of damage. It is like searching your whole house for your keys when you know you dropped
them in the hallway.

## Solution 2: journaling (write-ahead logging)

The idea that replaced fsck comes from databases: **write-ahead logging**, called
**journaling** in file systems. Before changing the structures in place, first write a
short note describing what you are *about* to do, to a reserved area of the disk called the
**journal** (or log). If a crash happens during the real update, the note tells you exactly
what to redo, so recovery reads only the journal, not the whole disk. Linux's ext3 and ext4,
Windows' NTFS, Apple's older HFS+, IBM's JFS and SGI's XFS all journal.

In **data journaling**, appending a block becomes a **transaction** written in four steps:

1. **Journal write.** Write a transaction-begin block **TxB** (with a transaction ID and the
   final disk addresses of the blocks), then copies of I, B and D, to the journal.
2. **Journal commit.** Once those writes have **completed**, write a transaction-end block
   **TxE**. The transaction is now **committed**.
3. **Checkpoint.** Write I, B and D to their real, home locations on disk.
4. **Free.** Once the checkpoint is complete, mark the transaction's journal space as free
   (the journal is a **circular log**, reused over and over; the superblock of the journal
   records which transactions are still live).

```text
 journal:  [ TxB id=1 | I v2 | B v2 | D new ]  wait  [ TxE id=1 ]  wait   checkpoint I, B, D
           \______ step 1: may be issued together ___/  step 2         step 3
```

**Recovery** after a crash is simple. Scan the journal. A transaction with both TxB and a
valid TxE is committed: **replay** it by writing its blocks to their home locations, then
free it. A transaction without its TxE is ignored; since nothing of it was checkpointed, the
disk still holds the consistent old state. This is **redo logging**: replaying a committed
transaction twice (if the system crashes during recovery) is harmless, because it writes
the same values again.

Why the "wait" before writing TxE? Because the disk may reorder writes. If TxB, I, B, D and
TxE were all issued together, the disk might write TxE first and crash before writing D.
Recovery would then see a complete-looking transaction and replay garbage for D. The commit
block must not reach the disk before everything it vouches for. TxE fits in one sector, so
the disk writes it atomically. (ext4 offers a refinement: the commit block carries a
**checksum** of the transaction's contents, so all blocks can be issued at once, and
recovery replays only if the checksum matches.)

The model below runs a protocol as a list of **groups** of writes. Writes within a group are
issued together, so a crash may leave **any subset** of the group on disk; the next group
starts only after the previous one has completed (a **write barrier**). It crashes the system
at every possible point, runs recovery, and checks the result.

```python run
from itertools import combinations
from collections import Counter

def check(disk):
    if disk["I"] != disk["B"]:
        return "INCONSISTENT"
    if disk["I"] == "v2" and disk["D"] != "new":
        return "GARBAGE"
    return "consistent"

def apply(disk, write):
    where, value = write
    if where == "journal":
        disk["journal"] = disk["journal"] | {value}    # add a record to the journal
    elif where == "free-journal":
        disk["journal"] = frozenset()
    else:
        disk[where] = value                            # a write to a home location

def recover(disk):
    if ("TxE",) in disk["journal"]:                    # committed: replay it
        for rec in disk["journal"]:
            if rec[0] == "J":
                disk[rec[1]] = rec[2]
    disk["journal"] = frozenset()                      # uncommitted: discard it

def crash_everywhere(groups, journaled=True):
    outcomes = Counter()
    for g in range(len(groups)):                       # crash during group g ...
        for k in range(len(groups[g]) + 1):
            for part in combinations(groups[g], k):    # ... with any subset of it written
                disk = {"I": "v1", "B": "v1", "D": "old", "journal": frozenset()}
                for earlier in groups[:g]:
                    for w in earlier:
                        apply(disk, w)
                for w in part:
                    apply(disk, w)
                if journaled:
                    recover(disk)
                outcomes[check(disk)] += 1
    return dict(outcomes)

home = [("I", "v2"), ("B", "v2"), ("D", "new")]
log = [("journal", ("TxB",)), ("journal", ("J", "I", "v2")),
       ("journal", ("J", "B", "v2")), ("journal", ("J", "D", "new"))]
commit = [("journal", ("TxE",))]
free = [("free-journal", None)]

print("no journal:               ", crash_everywhere([home], journaled=False))
print("journal, wait before TxE: ", crash_everywhere([log, commit, home, free]))
print("journal, TxE sent at once:", crash_everywhere([log + commit, home, free]))
```

With the barrier, every one of the crash points recovers to a consistent state. Without it,
some crash points let TxE reach the disk before the journal's copy of I, B or D, and recovery
faithfully replays a broken transaction.

:::example Recovering from a crash
**Problem.** The journal holds, in order: TxB 7, I(v2), B(v2), D(new), TxE 7, TxB 8,
I(v3), B(v3). The home locations hold I v1, B v1, D old. What does recovery do, and what is
the final state?

**Plan.** Scan the journal transaction by transaction. Replay each one with a valid TxE, in
order; discard any without.

**Solution.**

1. Transaction 7 has TxB and TxE: it committed. Replay: write I v2, B v2 and D new to their
   home locations. (The crash must have happened before or during its checkpoint; it does not
   matter which, since replay writes the same values.)
2. Transaction 8 has TxB but no TxE: it never committed. Discard it. Its home locations
   were never touched, because checkpointing only starts after the commit.
3. Free the journal. Final state: I v2, B v2, D new: exactly the state after transaction 7,
   as if transaction 8 had never started.

**Check.** The rule "checkpoint only after commit" is what makes discarding safe:
an uncommitted transaction has, by construction, changed nothing outside the journal. The
user loses transaction 8's append, which is allowed; the file system never sees half of it.
:::

## Ordered (metadata) journaling

Data journaling writes every data block **twice**: once to the journal and once home. For
a workload that writes large files that halves the disk's write bandwidth. Since user data
is the bulk of what gets written, most file systems journal only **metadata** (inodes,
bitmaps, directories) and write the data block once, directly to its home location. But
*when* must the data be written?

If the data were written after the metadata committed, a crash could leave a committed
inode pointing at a block that was never written: the garbage case again, now with
journaling's blessing. So **ordered journaling** (ext3's and ext4's default mode, `data=ordered`)
adds one rule: **write the data block to its home location before committing the metadata
that points to it.**

| Step | Write | May overlap with |
|---|---|---|
| 1 | data D to its home location | step 2 |
| 2 | journal: TxB, I, B | step 1 |
| 3 | journal: TxE (after 1 and 2 complete) | |
| 4 | checkpoint I and B to their home locations | |
| 5 | free the transaction in the journal | |

This is an instance of a principle that runs through all of systems: **write the pointed-to
object before the object that points to it.** A crash then can leave an unused block
written (harmless) but never a pointer to an unwritten block.

```python run
from itertools import combinations
from collections import Counter

def check(disk):
    if disk["I"] != disk["B"]:
        return "INCONSISTENT"
    if disk["I"] == "v2" and disk["D"] != "new":
        return "GARBAGE"
    return "consistent"

def apply(disk, write):
    where, value = write
    if where == "journal":
        disk["journal"] = disk["journal"] | {value}
    elif where == "free-journal":
        disk["journal"] = frozenset()
    else:
        disk[where] = value

def recover(disk):
    if ("TxE",) in disk["journal"]:
        for rec in disk["journal"]:
            if rec[0] == "J":
                disk[rec[1]] = rec[2]
    disk["journal"] = frozenset()

def crash_everywhere(groups):
    outcomes = Counter()
    for g in range(len(groups)):
        for k in range(len(groups[g]) + 1):
            for part in combinations(groups[g], k):
                disk = {"I": "v1", "B": "v1", "D": "old", "journal": frozenset()}
                for earlier in groups[:g]:
                    for w in earlier:
                        apply(disk, w)
                for w in part:
                    apply(disk, w)
                recover(disk)
                outcomes[check(disk)] += 1
    return dict(outcomes)

data = [("D", "new")]
meta_log = [("journal", ("TxB",)), ("journal", ("J", "I", "v2")), ("journal", ("J", "B", "v2"))]
commit = [("journal", ("TxE",))]
meta_home = [("I", "v2"), ("B", "v2")]
free = [("free-journal", None)]

print("ordered: data with the log, then commit:",
      crash_everywhere([data + meta_log, commit, meta_home, free]))
print("writeback: data written after commit:   ",
      crash_everywhere([meta_log, commit, meta_home + data, free]))
```

The second protocol is ext4's **writeback** mode (`data=writeback`), which puts no order on
data writes. Its metadata is always consistent (the model reports no INCONSISTENT state),
but after a crash a file may contain garbage. It is faster and is acceptable for some
workloads, such as scratch space.

:::example How many writes does each mode cost?
**Problem.** A transaction updates one inode and one bitmap block and writes 10 new data
blocks. Count the block writes (journal plus home locations) under data journaling and under
ordered journaling, treating TxB and TxE as one block each.

**Plan.** Count journal writes and checkpoint writes separately for each mode.

**Solution.**

1. Data journaling: journal TxB + 2 metadata + 10 data + TxE = 14 blocks; checkpoint 2 + 10 =
   12 blocks. Total **26**.
2. Ordered journaling: 10 data blocks straight home; journal TxB + 2 metadata + TxE = 4
   blocks; checkpoint 2 blocks. Total **16**.

**Check.** The difference, 10, is exactly the data written twice. As the data grows, data
journaling tends to twice the cost of writing the data, while ordered journaling's overhead
stays at a few metadata blocks per transaction. In practice file systems also **batch** many
operations into one transaction (ext4 commits every 5 seconds by default), so a block such
as a bitmap that is updated many times is journaled once.
:::

## Other approaches, and what applications must do

Journaling is not the only answer.

* **Soft updates** (McKusick and Ganger, in BSD) order *every* write so the disk is never
  inconsistent in a harmful way, except possibly for leaks, which a background fsck reclaims.
  It needs no journal, but the ordering rules for every kind of operation are intricate.
* **Copy-on-write** file systems (ZFS, btrfs, Apple's APFS, and before them the
  log-structured file system of Rosenblum and Ousterhout, 1991) **never overwrite** live
  data. A change is written to free space, together with new copies of every metadata block
  on the path up to the root; finally a single write switches the root pointer to the new
  tree. A crash before that write leaves the old tree intact; after it, the new one. Old
  trees can be kept cheaply as **snapshots**.
* **Checksums** of data and metadata (ZFS, btrfs) detect corruption that no ordering can
  prevent, such as a disk returning the wrong block.

All of these depend on the disk honouring order. Disks have volatile write caches and may
report a write as done when it is only in that cache; the file system therefore sends
explicit **flush** (or **force unit access**) commands as its barriers. A disk that ignores
them can defeat any scheme.

Finally, the file system protects **its own** structures, not your file's contents. A
program that overwrites `settings.json` in place can still leave half a file after a crash.
The safe pattern, used by editors and databases alike, combines the calls from the previous
lesson:

```c
int fd = open("settings.json.tmp", O_WRONLY | O_CREAT | O_TRUNC, 0644);
write(fd, data, len);            /* the complete new contents */
fsync(fd);                       /* make sure the data is on disk */
close(fd);
rename("settings.json.tmp", "settings.json");   /* atomic switch */
int dir = open(".", O_RDONLY);
fsync(dir);                      /* make the rename itself durable */
close(dir);
```

After a crash you find either the old file or the complete new one. Each step matters: a
study by Pillai and colleagues (2014) of widely used programs, including databases and version
control systems, found many that skipped one of them and could lose or corrupt data after a
crash.

:::warning Common mistakes
1. **Thinking a single `write` call is atomic on disk.** Appending one block changes at
   least three on-disk blocks, and the disk may write them in any order.
2. **Thinking fsck makes everything right.** It restores *metadata* consistency; it cannot
   tell that a consistent inode points at garbage.
3. **Writing the commit block together with the transaction.** Without a barrier (or a
   checksum), the disk may persist TxE before the blocks it vouches for.
4. **Checkpointing before commit.** Then an uncommitted transaction could have changed the
   home locations, and discarding it would leave a mixture.
5. **Forgetting that metadata journaling needs data ordering.** Data must reach its home
   before the metadata pointing to it commits, or files can contain garbage.
6. **Assuming the file system makes application files crash-safe.** Use write-to-temporary,
   `fsync`, `rename`, and `fsync` the directory.
:::

:::quiz Quick check
- q: "Appending a block, the crash leaves the new inode and the new bitmap on disk, but not the data block. What is the state?"
  options: ["Inconsistent: fsck will report it", "Consistent metadata, but the file contains garbage", "A space leak", "Exactly the old state"]
  answer: B
  solution: |
    1. The inode points to the block and the bitmap marks it used, so the metadata agrees: nothing for fsck to notice (A is wrong).
    2. But the data block was never written, so it holds whatever was there before: **garbage** in the file, **B**.
    3. A leak (C) needs a block marked used that nothing points to; D would need none of the metadata written.
- q: "During recovery, the journal contains TxB 5 and the copies of its blocks but no TxE 5. What does recovery do?"
  options: ["Replays transaction 5", "Discards transaction 5", "Runs a full fsck", "Replays only the metadata blocks of transaction 5"]
  answer: B
  solution: |
    1. Without TxE, transaction 5 never committed.
    2. Checkpointing begins only after commit, so the home locations still hold the old, consistent state.
    3. Recovery **discards** it (B); the append is lost, but the file system is consistent.
    4. Replaying (A, D) could install a transaction that was never complete; a full fsck (C) is exactly what journaling avoids.
- q: "In ordered journaling, which writes must complete before TxE is written? Select all that apply."
  type: multi
  options: ["The data block, at its home location", "TxB and the journal copies of the metadata", "The checkpoint of the metadata to its home locations", "Freeing the previous transaction's journal space"]
  answer: [A, B]
  solution: |
    1. The commit vouches for the journal contents, so TxB and the metadata copies (B) must be on disk first.
    2. Ordered mode adds the data rule: the data block (A) must be at home before the metadata pointing to it commits.
    3. The checkpoint (C) happens *after* the commit, never before.
    4. Freeing older journal space (D) is unrelated to this transaction's commit.
    5. So **A and B**.
- q: "Why is fsck's running time a problem on large disks?"
  options: ["It must rewrite every block", "It scans all metadata on the disk, so its time grows with the disk's size rather than with the damage", "It runs only when the disk is full", "It needs a journal to work"]
  answer: B
  solution: |
    1. fsck has no record of what was being changed, so it must check every inode, every indirect block and every directory: time proportional to the size of the file system, **B**.
    2. It reads far more than it writes (A is wrong); it runs after an unclean shutdown regardless of how full the disk is (C); it needs no journal, it is the alternative to one (D).
:::

## Exercises

:::exercise [easy] Classify a crash
Write `classify(written)`, where `written` is a set containing some of `"inode"`,
`"bitmap"` and `"data"`: the writes of an append that reached the disk. Return `"ok"` if the
file system is consistent and the file holds no garbage, `"garbage"` if the metadata is
consistent but the inode points at an unwritten block, and `"inconsistent"` if the inode
and bitmap disagree.

```python starter
def classify(written):
    # your code here
    pass
```

```python tests
assert classify(set()) == "ok"
assert classify({"data"}) == "ok", "as if the append never happened"
assert classify({"inode", "bitmap", "data"}) == "ok"
assert classify({"inode", "bitmap"}) == "garbage"
assert classify({"inode"}) == "inconsistent"
assert classify({"bitmap"}) == "inconsistent", "a space leak"
assert classify({"inode", "data"}) == "inconsistent"
assert classify({"bitmap", "data"}) == "inconsistent"
```

:::solution
```python
def classify(written):
    if ("inode" in written) != ("bitmap" in written):
        return "inconsistent"
    if "inode" in written and "data" not in written:
        return "garbage"
    return "ok"
```
The inode and bitmap must agree (both new or both old); comparing the two booleans with
`!=` is an exclusive-or. If they agree and both are new, the data must be new too, or the
file contains garbage. Of the 8 subsets, 3 are fine, 1 is garbage and 4 are inconsistent.
:::
:::

:::exercise [easy] The cost of journaling
Write `journal_writes(n_meta, n_data, mode)` returning the total number of block writes for
one transaction, counting the journal (TxB and TxE as one block each) and the checkpoint.
`mode` is `"data"` (data journaling) or `"ordered"`.

```python starter
def journal_writes(n_meta, n_data, mode):
    # your code here
    pass
```

```python tests
assert journal_writes(2, 10, "data") == 26
assert journal_writes(2, 10, "ordered") == 16
assert journal_writes(3, 0, "data") == journal_writes(3, 0, "ordered") == 8, "no data: same cost"
assert journal_writes(2, 1000, "data") == 2006
assert journal_writes(2, 1000, "ordered") == 1006
```

:::solution
```python
def journal_writes(n_meta, n_data, mode):
    if mode == "data":
        journal = 2 + n_meta + n_data        # TxB, everything, TxE
        checkpoint = n_meta + n_data
        return journal + checkpoint
    else:
        journal = 2 + n_meta                 # only metadata is journaled
        checkpoint = n_meta
        return n_data + journal + checkpoint # data written once, straight home
```
Data journaling costs $2(n_\text{meta} + n_\text{data}) + 2$ and ordered journaling
$n_\text{data} + 2n_\text{meta} + 2$. For 1,000 data blocks that is 2,006 against 1,006: data
journaling nearly doubles the I/O, which is why ordered mode is the usual default.
:::
:::

:::exercise [medium] A tiny fsck
A file system is described by `inodes`, mapping each inode number to the list of block
numbers it points to, and `bitmap`, a list of 0/1 for each block. Write `fsck(inodes, bitmap)`
returning `(fixed_bitmap, problems)`. Rebuild the bitmap from the inodes (trust the inodes).
`problems` is a sorted list of strings: `"leak N"` for a block marked used that no inode
points to, `"unmarked N"` for a block an inode points to that is marked free, and
`"duplicate N"` for a block pointed to by more than one inode (each block reported once).

```python starter
def fsck(inodes, bitmap):
    # your code here
    pass
```

```python tests
fixed, probs = fsck({1: [0, 1], 2: [3]}, [1, 1, 0, 1])
assert fixed == [1, 1, 0, 1] and probs == [], "a healthy file system"
fixed, probs = fsck({1: [0, 1]}, [1, 1, 1, 0])
assert fixed == [1, 1, 0, 0] and probs == ["leak 2"]
fixed, probs = fsck({1: [0], 2: [2]}, [1, 0, 0, 0])
assert fixed == [1, 0, 1, 0] and probs == ["unmarked 2"]
fixed, probs = fsck({1: [0, 2], 2: [2, 3], 3: [2]}, [1, 0, 1, 0])
assert fixed == [1, 0, 1, 1]
assert probs == ["duplicate 2", "unmarked 3"], probs
```

:::hint
Count references per block with a dictionary or a list of counters. Then, for each block,
compare `count > 0` with the old bit, and report `count > 1` as a duplicate.
:::

:::solution
```python
def fsck(inodes, bitmap):
    refs = [0] * len(bitmap)
    for blocks in inodes.values():
        for b in blocks:
            refs[b] += 1
    fixed = [1 if r > 0 else 0 for r in refs]
    problems = []
    for b in range(len(bitmap)):
        if bitmap[b] == 1 and refs[b] == 0:
            problems.append(f"leak {b}")
        if bitmap[b] == 0 and refs[b] > 0:
            problems.append(f"unmarked {b}")
        if refs[b] > 1:
            problems.append(f"duplicate {b}")
    return fixed, sorted(problems)
```
This is fsck's free-block pass in miniature, and it shows the cost: it touches **every**
inode's pointers and **every** bitmap bit, however little was damaged. A real fsck fixes a
duplicate by giving one of the inodes its own copy of the block; that choice cannot be made
automatically with confidence, which is why fsck sometimes asks the administrator.
:::
:::

:::exercise [medium] Replay a journal
The journal is a list of records: `("TxB", tid)`, `("write", tid, address, value)` and
`("TxE", tid)`. A transaction is committed if both its TxB and its TxE appear. Write
`recover(journal, disk)` that replays the writes of committed transactions into `disk` (a
dict from address to value), **in journal order**, ignores uncommitted ones, and returns
the list of committed transaction IDs in the order they were replayed.

```python starter
def recover(journal, disk):
    # your code here
    pass
```

```python tests
disk = {"I": "v1", "B": "v1", "D": "old"}
j = [("TxB", 7), ("write", 7, "I", "v2"), ("write", 7, "B", "v2"), ("write", 7, "D", "new"),
     ("TxE", 7), ("TxB", 8), ("write", 8, "I", "v3"), ("write", 8, "B", "v3")]
assert recover(j, disk) == [7]
assert disk == {"I": "v2", "B": "v2", "D": "new"}, "8 never committed"
disk = {"X": 0}
j = [("TxB", 1), ("write", 1, "X", 1), ("TxE", 1), ("TxB", 2), ("write", 2, "X", 2), ("TxE", 2)]
assert recover(j, disk) == [1, 2] and disk == {"X": 2}, "later transactions win"
assert recover(j, disk) == [1, 2] and disk == {"X": 2}, "replaying twice is harmless"
disk = {"X": 0}
assert recover([("write", 3, "X", 9), ("TxE", 3)], disk) == [] and disk == {"X": 0}, "no TxB"
```

:::hint
Two passes: first find the IDs that have both a TxB and a TxE; then go through the records
again in order and apply the writes whose transaction is in that set. Record each committed
ID when you reach its TxE.
:::

:::solution
```python
def recover(journal, disk):
    begun = {r[1] for r in journal if r[0] == "TxB"}
    ended = {r[1] for r in journal if r[0] == "TxE"}
    committed = begun & ended
    order = []
    for rec in journal:
        if rec[0] == "write" and rec[1] in committed:
            _, tid, addr, value = rec
            disk[addr] = value
        elif rec[0] == "TxE" and rec[1] in committed:
            order.append(rec[1])
    return order
```
Replaying in journal order matters when two transactions write the same block: the later
one must win, as it did before the crash. The third test shows **idempotence**: a redo log
writes final values, not increments, so if the machine crashes again during recovery,
running recovery again produces the same result.
:::
:::

:::exercise [hard] Which write orders are safe?
Without a journal, a file system could at least choose the **order** of the three writes of
an append and wait for each to finish before starting the next (so a crash leaves a
**prefix** of the order on disk). Write `bad_states(order)` that returns the sorted list of
distinct problems (`"garbage"` or `"inconsistent"`, found by the helper `problems`, which,
unlike the first exercise, reports both when both apply) over all crash points, for an order such as `["data", "bitmap", "inode"]`. Then write `safe_orders()`
returning the sorted list of orders (as tuples) that can **never** produce garbage, even if
they can produce inconsistency.

```python starter
from itertools import permutations

def problems(written):
    """The set of problems in one crash state (a state can have both)."""
    found = set()
    if ("inode" in written) != ("bitmap" in written):
        found.add("inconsistent")
    if "inode" in written and "data" not in written:
        found.add("garbage")
    return found

def bad_states(order):
    # your code here
    pass

def safe_orders():
    # your code here
    pass
```

```python tests
assert bad_states(["inode", "bitmap", "data"]) == ["garbage", "inconsistent"]
assert bad_states(["data", "bitmap", "inode"]) == ["inconsistent"]
assert bad_states(["data", "inode", "bitmap"]) == ["inconsistent"]
assert all(bad_states(list(p)) for p in permutations(["inode", "bitmap", "data"])), \
    "every order has some bad crash point"
assert safe_orders() == [("bitmap", "data", "inode"), ("data", "bitmap", "inode"),
                         ("data", "inode", "bitmap")]
```

:::hint
The crash points are the prefixes `order[:k]` for `k` from 0 to 3. An order is safe from
garbage exactly when no prefix contains `"inode"` without `"data"`. Before running it,
predict which three orders pass.
:::

:::solution
```python
from itertools import permutations

def problems(written):
    """The set of problems in one crash state (a state can have both)."""
    found = set()
    if ("inode" in written) != ("bitmap" in written):
        found.add("inconsistent")
    if "inode" in written and "data" not in written:
        found.add("garbage")
    return found

def bad_states(order):
    found = set()
    for k in range(len(order) + 1):
        found |= problems(set(order[:k]))     # the crash leaves a prefix on disk
    return sorted(found)

def safe_orders():
    return sorted(p for p in permutations(["inode", "bitmap", "data"])
                  if "garbage" not in bad_states(list(p)))
```
The safe orders are exactly those that write **data before inode**: "the pointed-to object
before the object that points to it", the rule ordered journaling enforces. But no order
avoids inconsistency, because the inode and the bitmap must change together and the disk can
only write one at a time. Some order of writes always passes through a state where one is
new and the other old. That is the fundamental reason a file system needs a journal (or
copy-on-write) to make a multi-block update atomic. Soft updates accept the least harmful
inconsistency, a leak (bitmap before inode), and reclaim leaks later.
:::
:::

:::exercise [hard] Commit with a checksum
ext4 can skip the wait before the commit block by storing a **checksum** of the transaction
in it. Model this. The journal gets the records `("TxB",)`, the data records
`("J", address, value)` and `("TxE", checksum)`, all issued **at once**, so a crash may
leave **any subset** of them on disk. Write `checksum(records)` (any deterministic function
of the set of `J` records, for example `hash(tuple(sorted(records)))`) and
`recover(journal, disk)`, which replays the `J` records into `disk` only if TxB is present,
a TxE is present, and the checksum stored in TxE equals the checksum of the `J` records
actually found. The tests try every subset and require the disk to end up entirely old or
entirely new.

```python starter
from itertools import combinations

def checksum(records):
    # your code here
    pass

def recover(journal, disk):
    # your code here
    pass
```

```python tests
from itertools import combinations
J = [("J", "I", "v2"), ("J", "B", "v2"), ("J", "D", "new")]
records = [("TxB",)] + J + [("TxE", checksum(J))]
old = {"I": "v1", "B": "v1", "D": "old"}
new = {"I": "v2", "B": "v2", "D": "new"}
outcomes = []
for k in range(len(records) + 1):
    for part in combinations(records, k):
        disk = dict(old)
        recover(set(part), disk)
        assert disk in (old, new), f"mixed state after crash with {part}: {disk}"
        outcomes.append(disk == new)
assert sum(outcomes) == 1, "only the complete journal is replayed"
assert checksum(list(reversed(J))) == checksum(J), "the order of records must not matter"
```

:::hint
`checksum` must give the same value for the same set of records in any order, so sort them
first. In `recover`, collect the `J` records from the journal set, find the TxE record (if
any) and compare its second element with `checksum` of the collected `J` records.
:::

:::solution
```python
from itertools import combinations

def checksum(records):
    js = sorted(r for r in records if r[0] == "J")
    return hash(tuple(js))

def recover(journal, disk):
    if ("TxB",) not in journal:
        return
    commits = [r for r in journal if r[0] == "TxE"]
    if not commits:
        return
    found = [r for r in journal if r[0] == "J"]
    if commits[0][1] != checksum(found):
        return                               # some block of the transaction is missing
    for _, addr, value in found:
        disk[addr] = value
```
The checksum turns "TxE is on disk" into "TxE **and everything it describes** are on disk",
because a missing block changes the checksum of what is found. That lets the file system issue
the whole transaction at once and save one full disk round trip per commit, which is why ext4
adopted journal checksums. (A real system uses a proper checksum such as CRC32C over the block
contents, since Python's `hash` of strings changes between runs; within one run it is fine for
this model.)
:::
:::

:::summary
- An update such as appending a block changes several on-disk blocks (inode, bitmap, data), and a crash can leave **any subset** written: consistent, **inconsistent** (leaks, wrong bitmaps) or consistent but pointing at **garbage**.
- **fsck** scans everything after a crash and rebuilds consistent metadata, but it cannot detect garbage and its time grows with the size of the disk.
- **Journaling** (write-ahead logging) writes TxB and the blocks to a **journal**, waits, writes **TxE** to **commit**, then **checkpoints** to the home locations. Recovery replays committed transactions and discards the rest; replay is idempotent (**redo logging**).
- Ordering is essential: TxE must not reach the disk before the blocks it covers (use a **barrier** or a **checksum**), and checkpointing must come after commit.
- **Ordered journaling** journals only metadata but writes data home first: **the pointed-to object before the pointer**. Writeback mode drops this and can expose garbage.
- Alternatives include **soft updates** and **copy-on-write** file systems (ZFS, btrfs, APFS). Applications must protect their own files with write-to-temporary, `fsync`, `rename` and `fsync` of the directory.
:::
