---
title: "File system design: FFS, LFS and copy-on-write"
minutes: 120
objectives:
  - "Explain how the Fast File System's layout policies turned a few per cent of disk bandwidth into about half"
  - "Explain the log-structured file system, derive its write cost and reproduce its segment-cleaning result"
  - "Explain copy-on-write file systems (WAFL, ZFS, Btrfs) and how they give atomic updates and cheap snapshots"
  - "Compare journaling, soft updates, log structuring and copy-on-write as answers to crash consistency"
  - "Read a published disagreement between papers and design the experiment that would settle it"
---

In 1984 a team rewrote the UNIX file system and made it more than ten times faster on the same
disks. In 1991 another team argued that the right design was the opposite: never place blocks
carefully at all, just write everything into one long log. Three years later a file-server company
shipped a third design that never overwrites anything in place and can take a snapshot of a whole
disk in a second. Every file system you use today, from ext4 on a Linux server to APFS on a phone to
the translation layer inside your SSD, is a mixture of these three ideas. Each paper starts from a
belief about where the bottleneck is: seeks, small writes, or crash recovery. Read them in order and
you watch the field change its mind as the hardware changed. You will rebuild the central result of
each in a few dozen lines of Python, including the segment-cleaning experiment that made the
log-structured file system work.

## The disk the papers assumed

All three papers were written for **hard disks**: spinning platters read by a head on an arm. A
request costs a **seek** (moving the arm, several to tens of milliseconds), a **rotational delay**
(waiting for the sector to come under the head, half a revolution on average), and a **transfer**
(the data streaming past). For small requests, positioning dwarfs transfer, so the **effective
bandwidth** of a stream of requests of $b$ bytes is

$$
B_{\text{eff}} = \frac{b}{t_{\text{seek}} + t_{\text{rot}} + b / R},
$$

where $R$ is the disk's raw transfer rate. The whole history of disk file systems is the history of
making $b$ larger and the positioning terms smaller. The model below uses round numbers typical of
a 1980s disk: 3,600 revolutions per minute, a 28 ms average seek, a 4 ms short seek within nearby
cylinders, and 1.25 MB/s raw transfer.

```python run
RPM, RATE = 3600, 1.25e6
REV = 60 / RPM                       # seconds per revolution

def effective(block, seek_ms, rotation="random"):
    pos = seek_ms / 1000
    if rotation == "random":
        pos += REV / 2               # wait half a revolution on average
    elif rotation == "interleaved":
        pos += block / RATE          # skip one block's worth of rotation between blocks
    return block / (pos + block / RATE)

layouts = [
    ("512 B blocks, scattered on the disk", 512, 28, "random"),
    ("1 KiB blocks, scattered", 1024, 28, "random"),
    ("8 KiB blocks, same cylinder group", 8192, 4, "random"),
    ("8 KiB blocks, laid out rotationally", 8192, 0, "interleaved"),
    ("one huge sequential write (1 MiB)", 2**20, 28, "random"),
]
for name, b, s, rot in layouts:
    e = effective(b, s, rot)
    print(f"{name:40} {e / 1e3:8.1f} KB/s  {100 * e / RATE:5.1f}% of the disk")
```

The first two rows are where the original UNIX file system was: about 1 to 2% of the disk's
bandwidth. The last row is where a design that turns everything into large sequential transfers
can get. Each paper in this lesson picks a different route along this table.

## FFS: put related things close together

Marshall K. McKusick, William N. Joy, Samuel J. Leffler and Robert S. Fabry's *A Fast File System
for UNIX* (ACM Transactions on Computer Systems, 1984) describes the file system of 4.2BSD, the
ancestor of ext2, ext3 and ext4. Its problem statement is a measurement: the old file system, with
512-byte blocks scattered by a free list that became random as the disk aged, delivered only a few
per cent of the disk's bandwidth, and doubling the block size to 1,024 bytes helped only a little.

Its insight is that a file system should *know the disk's geometry* and place data so that things
used together are close together. The mechanisms:

* **Larger blocks** (4,096 or 8,192 bytes) so each positioning delay moves more data. To avoid
  wasting space on small files, a block can be split into **fragments** (for example eight
  512-byte fragments), and the tail of a small file occupies only the fragments it needs.
* **Cylinder groups**: the disk is divided into groups of adjacent cylinders, each with its own copy
  of the superblock, its own i-nodes, its own free-block bitmap and its own data blocks. Seeks
  within a group are short.
* **Allocation policies** that decide which group to use: i-nodes of files in the same directory go
  in the same group as the directory; a *new directory* goes in a group with many free i-nodes and
  few directories, spreading the tree across the disk; a file's data blocks go in its i-node's group;
  large files are deliberately spread across groups after a megabyte or so, so that one file cannot
  fill a group and destroy locality for everything else.
* **Rotational layout**: consecutive blocks of a file are placed with a gap so that, by the time the
  processor issues the next request, the next block is just arriving under the head.

The result was a file system that could use roughly half of the disk's bandwidth for large files,
more than ten times the old one. The fourth row of the table above reproduces that: with no seek and
a one-block rotational gap between blocks, effective bandwidth is exactly 50%.

:::example How much do fragments save?
**Problem.** A directory holds 10,000 files whose sizes are spread evenly between 0 and 8 KiB. With
8 KiB blocks and no fragments, and with 8 KiB blocks divisible into 1 KiB fragments, how much disk
space is used?

**Plan.** Without fragments every file rounds up to a whole block. With fragments, a file uses whole
blocks for its full blocks and then rounds the remainder up to whole fragments.

**Solution.**

1. Without fragments, each non-empty file uses one 8 KiB block: about 10,000 x 8 KiB = 80 MiB.
2. With 1 KiB fragments, a file of $s$ bytes uses $\lceil s / 1024 \rceil$ KiB; the average file
   is 4 KiB, so the average use is about 4.5 KiB: about 45 MiB in total.
3. The data itself is about 40 MiB, so the waste drops from about 50% of the space to about 11%.

```python run
import math, random
random.seed(0)
sizes = [random.randint(1, 8192) for _ in range(10_000)]
data = sum(sizes)
no_frag = sum(math.ceil(s / 8192) * 8192 for s in sizes)
frag = sum((s // 8192) * 8192 + math.ceil((s % 8192) / 1024) * 1024 for s in sizes)
print(f"data       {data / 2**20:6.1f} MiB")
print(f"no frags   {no_frag / 2**20:6.1f} MiB  waste {100 * (no_frag - data) / no_frag:4.1f}%")
print(f"1 KiB frags{frag / 2**20:6.1f} MiB  waste {100 * (frag - data) / frag:4.1f}%")
```

**Check.** The simulation agrees with the estimate. The price is complexity: when a small file grows,
its fragments may have to be copied into a new full block, which is why FFS tries to allocate
fragments where they can grow in place.
:::

## LFS: never seek for a write

Ten years later, Mendel Rosenblum and John K. Ousterhout's *The Design and Implementation of a
Log-Structured File System* (SOSP 1991; ACM Transactions on Computer Systems, 1992) began from two
technology trends. Memories were growing fast, so file caches would absorb most *reads*; disk
traffic would be dominated by *writes*. And processor speed was improving far faster than seek
time, so every seek was becoming relatively more expensive. Yet office and engineering workloads
create and update many small files, and FFS writes a new small file with several separate,
seek-separated writes (the i-node, the directory, its i-node, the data, the bitmaps).

The insight: **buffer all changes in memory and write them to disk in one long sequential
transfer**, data and metadata together, into a **log**. Nothing is ever updated in place.

* The disk is divided into large **segments** (512 KiB or 1 MiB). Writes fill one segment at a time.
* Because i-nodes move every time they are written, an **i-node map** records the current location
  of each i-node; the map itself is written to the log, and its location is recorded in a fixed
  **checkpoint region**.
* **Crash recovery** reads the latest checkpoint and **rolls forward** through the log written after
  it. There is no need to scan the whole disk.
* Old copies of overwritten blocks are garbage. A **segment cleaner** reads segments, copies their
  still-**live** blocks to the end of the log, and marks the segments clean for reuse.

The cleaner is the heart of the paper. Suppose the cleaner picks segments in which a fraction $u$ of
the blocks is live. To get one segment's worth of free space, it reads $1/(1-u)$ segments, writes
back $u/(1-u)$ segments of live data, and the free space then holds $1$ segment of new data. The
**write cost**, total disk traffic per byte of new data, is therefore

$$
\text{write cost} = \frac{\text{read} + \text{write live} + \text{write new}}{\text{write new}}
= \frac{\frac{1}{1-u} + \frac{u}{1-u} + 1}{1} = \frac{2}{1-u} \qquad (0 < u < 1).
$$

At $u = 0.8$ the write cost is 10: a tenth of the bandwidth goes to new data. FFS, with its seeks,
was estimated to have a write cost of 10 or more for small-file workloads, so LFS wins only if the
cleaner finds segments well below the disk's average utilisation. The key point is that $u$ here is
the utilisation of the *segments cleaned*, not of the disk, and a good cleaning policy can make them
very different.

:::example When does the log win?
**Problem.** On the 1980s disk of this lesson's first section, an update-in-place file system creates a
new 1 KiB file with five separate small writes (the file's data, its i-node, the directory block, the
directory's i-node and a bitmap), each needing a short 4 ms seek and an average rotational delay. LFS
writes the same changes sequentially but must clean. How full can the cleaned segments be before LFS
loses?

**Plan.** Express both designs as a write cost: total disk time divided by the time to transfer the new
data alone at full speed. Set LFS's $2/(1-u)$ equal to the update-in-place cost and solve for $u$.

**Solution.**

1. Each small write costs $4 + 8.33 + 0.82 \approx 13.2$ ms (seek, half a revolution at 3,600 rpm,
   transfer of 1 KiB at 1.25 MB/s).
2. Five of them take about 66 ms to store 1 KiB of new data, whose pure transfer takes 0.82 ms: a write
   cost of about 80.
3. LFS breaks even when $2/(1-u) = 80$, that is $u = 1 - 2/80 \approx 0.975$.

```python run
REV, RATE = 60 / 3600, 1.25e6
small_write = 0.004 + REV / 2 + 1024 / RATE
ffs_cost = 5 * small_write / (1024 / RATE)
u_even = 1 - 2 / ffs_cost
print(f"one small write: {small_write * 1000:.1f} ms; update-in-place write cost: {ffs_cost:.0f}")
print(f"LFS wins while cleaned segments are less than {u_even:.1%} live")
for u in [0.5, 0.8, 0.9, 0.95]:
    print(f"   cleaning at u = {u:.2f}: LFS write cost {2 / (1 - u):5.1f}")
```

**Check.** For small-file creation, LFS wins by a wide margin unless the cleaner is forced to clean
almost-full segments. That is the paper's case. The same arithmetic also shows where the case weakens:
an update-in-place system that **clusters** writes (sending the five blocks in one sorted batch) or a
workload of large sequential writes has a write cost close to 1, and then any cleaning at all makes LFS
lose. Keep this calculation in mind when you read the debate below.
:::

### Reproducing the cleaning result

The paper's most famous figure comes from a simulator: files of one block are overwritten at
random, either **uniformly** or with **hot-and-cold** locality (10% of the files receive 90% of the
writes). The **greedy** policy cleans the least-utilised segments. Surprisingly, with locality,
greedy did *worse* than with uniform writes: cold segments decay so slowly that they sit just above
the cleaning threshold for a long time, tying up free space. The fix is the **cost-benefit** policy:
clean the segment that maximises

$$
\frac{\text{benefit}}{\text{cost}} = \frac{(1-u) \cdot \text{age}}{1+u},
$$

where $1 + u$ is the cost (read the segment, write back its live part), $1 - u$ the space freed, and
**age** (time since the youngest block in the segment was written) estimates how long that space
will stay free. Cold segments are cleaned at higher utilisation because their free space is stable;
hot segments are left to decay further. The cleaner also sorts live blocks by age before writing
them out, so hot and cold data end up in different segments.

Here is a miniature of that simulator: 100 segments of 64 blocks, a fixed number of one-block files
set by the disk utilisation, overwrites at random, and a cleaner that runs whenever fewer than three
clean segments remain.

```python run
import random

def simulate(u, policy, hot=False, nseg=100, S=64, rounds=15, seed=1, batch=4):
    rng = random.Random(seed)
    nfiles = int(u * nseg * S)
    where = [-1] * nfiles                # segment holding each file's live copy
    mtime = [0] * nfiles
    seg_files = [[] for _ in range(nseg)]
    seg_live = [0] * nseg
    seg_age = [0] * nseg                 # mtime of the youngest block written into the segment
    free = list(range(nseg))
    state = {"cur": free.pop(), "fill": 0, "clock": 0}
    stats = {"new": 0, "read": 0, "moved": 0}

    def append(f, kind):
        if state["fill"] == S:
            state["cur"], state["fill"] = free.pop(), 0
            seg_age[state["cur"]] = 0
        cur = state["cur"]
        if where[f] >= 0:
            seg_live[where[f]] -= 1
        where[f] = cur
        seg_files[cur].append(f)
        seg_live[cur] += 1
        seg_age[cur] = max(seg_age[cur], mtime[f])
        state["fill"] += 1
        stats[kind] += 1

    def clean():
        busy = set(free) | {state["cur"]}
        cands = [s for s in range(nseg) if s not in busy]
        if policy == "greedy":
            cands.sort(key=lambda s: seg_live[s])
        else:                            # cost-benefit
            def score(s):
                us = seg_live[s] / S
                return (1 - us) * (state["clock"] - seg_age[s]) / (1 + us)
            cands.sort(key=score, reverse=True)
        live = []
        for s in cands[:batch]:
            if seg_live[s] > 0:
                stats["read"] += S       # must read the whole segment
            live += [f for f in seg_files[s] if where[f] == s]
            seg_files[s], seg_live[s] = [], 0
            free.append(s)
        live.sort(key=lambda f: mtime[f])   # age sort: groups cold data together
        for f in live:
            where[f] = -1
            append(f, "moved")

    for f in range(nfiles):              # fill the disk once
        state["clock"] += 1; mtime[f] = state["clock"]; append(f, "new")
    n_hot = max(1, nfiles // 10)
    for i in range(rounds * nfiles):
        if i == rounds * nfiles // 3:    # discard the warm-up period
            stats.update(new=0, read=0, moved=0)
        if len(free) < 3:
            clean()
        if hot:
            f = rng.randrange(n_hot) if rng.random() < 0.9 else rng.randrange(n_hot, nfiles)
        else:
            f = rng.randrange(nfiles)
        state["clock"] += 1; mtime[f] = state["clock"]
        append(f, "new")
    return (stats["new"] + stats["read"] + stats["moved"]) / stats["new"]

print(" disk u   2/(1-u)  uniform+greedy  hot+greedy  hot+cost-benefit")
for u in [0.2, 0.4, 0.6, 0.75, 0.85]:
    print(f"  {u:4.2f}  {2 / (1 - u):8.2f}  {simulate(u, 'greedy'):14.2f}"
          f"  {simulate(u, 'greedy', hot=True):10.2f}  {simulate(u, 'cb', hot=True):16.2f}")
```

Three shapes from the paper appear. All the measured write costs sit *below* the $2/(1-u)$ curve,
because the cleaner picks segments emptier than average. At high utilisation, greedy cleaning does
*worse* with locality than without it, the paper's surprise. And cost-benefit cleaning with age
sorting turns locality into an advantage, cutting the write cost substantially at 75% and 85%. The
paper explains the gain through the distribution of segment utilisations: under cost-benefit it
becomes **bimodal**, with cold segments nearly full and hot segments nearly empty when they are
cleaned. (Adding a histogram of `seg_live` at each call of `clean` to the simulator is a good way to
check this for yourself.)

Sprite LFS, the paper's implementation, used most of the disk's bandwidth for writing small files,
where FFS-style systems used only a small fraction of it.

## A published disagreement

LFS did not go unchallenged. Margo Seltzer, Keith Bostic, Marshall Kirk McKusick and Carl Staelin
built a log-structured file system for BSD (*An Implementation of a Log-Structured File System for
UNIX*, USENIX Winter 1993), and with colleagues compared it against an improved FFS in *File System
Logging Versus Clustering: A Performance Comparison* (Seltzer, Smith, Balakrishnan, Chang, McMains
and Padmanabhan, USENIX 1995). FFS had meanwhile gained **clustering**, writing adjacent dirty blocks
of a file in one large transfer (Larry McVoy and Steve Kleiman, *Extent-like Performance from a UNIX
File System*, USENIX Winter 1991). Their conclusion was that clustered FFS matched or beat LFS on many
workloads, and that the cleaner could cost LFS heavily on workloads such as transaction processing,
where random updates to a large, nearly full file leave segments with high utilisation. The LFS
authors disputed parts of the methodology, and the argument continued in public.

This is a good case study in reading papers against each other. Both sides were careful; they
reached different conclusions because they measured **different workloads** (small-file creation
versus random updates within large files), **different utilisations** (a fresh disk versus a full
one), and **different baselines** (FFS as of 1991 versus FFS with clustering). The lesson is not that
one side was wrong, but that a file-system claim is a claim about a workload and an operating point.

The ideas of LFS won anyway, in new places. Flash memory cannot overwrite a page in place and must
erase large blocks, so every SSD contains a log-structured **flash translation layer** with its own
cleaner, called **garbage collection**, and the LFS write cost reappears as **write amplification**.
Log-structured file systems for flash such as F2FS (Changman Lee and colleagues, *F2FS: A New File
System for Flash Storage*, FAST 2015) and the **log-structured merge-tree** of key-value stores
(Patrick O'Neil, Edward Cheng, Dieter Gawlick and Elizabeth O'Neil, *The Log-Structured Merge-Tree
(LSM-Tree)*, Acta Informatica, 1996) are direct descendants.

## Copy-on-write: never overwrite, and get snapshots for free

Dave Hitz, James Lau and Michael Malcolm's *File System Design for an NFS File Server Appliance*
(USENIX Winter 1994) describes **WAFL** (Write Anywhere File Layout). Like LFS it never overwrites a
block in place; unlike LFS it does not use a sequential log with a cleaner. Instead, the whole file
system is a **tree of blocks** rooted at one root i-node, and every update is **copy-on-write**
(**COW**, also called **shadowing**):

1. Write the new version of the changed data block to a free location.
2. The block that pointed to it must now point elsewhere, so write a new copy of *it* too, and so on
   up to the root.
3. Finally, atomically overwrite the single root pointer. Before that write, the old tree is intact;
   after it, the new tree is. There is no in-between state for a crash to expose.

Writing every changed path up to the root sounds expensive, but WAFL batches many updates into a
**consistency point** every few seconds, so each interior block is copied once for many changes, and
it is free to put all the new blocks wherever writing is cheapest. The great bonus is the
**snapshot**: to keep a read-only copy of the entire file system, keep the old root. The old and new
trees share every block that has not changed, so a snapshot costs almost nothing to create and grows
only as the live file system diverges from it. A block can be freed only when no tree (live or
snapshot) still refers to it, which WAFL tracks with a bitmap per snapshot; later systems use
reference counts.

ZFS (from 2005) and Btrfs (Ohad Rodeh, Josef Bacik and Chris Mason, *BTRFS: The Linux B-Tree
Filesystem*, ACM Transactions on Storage, 2013; built on Rodeh's *B-trees, Shadowing, and Clones*,
ACM Transactions on Storage, 2008) apply the same idea with checksums stored in parent pointers, so
that every block read is verified end to end, an idea straight from lesson 1.

```python run
class Node:
    count = 0                                # how many nodes were ever written
    def __init__(self, children=None, data=None):
        self.children, self.data = children, data
        Node.count += 1

def build(depth, values):
    if depth == 0:
        return Node(data=values.pop(0))
    return Node(children=[build(depth - 1, values), build(depth - 1, values)])

def write(node, depth, index, data):
    """Return a new root; only the path from the root to leaf `index` is copied."""
    if depth == 0:
        return Node(data=data)
    half = 2 ** (depth - 1)
    left, right = node.children
    if index < half:
        return Node(children=[write(left, depth - 1, index, data), right])
    return Node(children=[left, write(right, depth - 1, index - half, data)])

def reachable(roots):
    seen, stack = set(), list(roots)
    while stack:
        n = stack.pop()
        if id(n) not in seen:
            seen.add(id(n))
            stack.extend(n.children or [])
    return len(seen)

DEPTH = 10                                   # 1,024 data blocks
live = build(DEPTH, list(range(2 ** DEPTH)))
print("blocks in the initial tree:", reachable([live]))
snapshot = live                              # a snapshot is just the old root
before = Node.count
live = write(live, DEPTH, 7, "new data")
print("blocks written for one update:", Node.count - before, "(= depth + 1)")
print("blocks used by live tree + snapshot:", reachable([live, snapshot]))
for i in range(100):
    live = write(live, DEPTH, i * 10, f"v{i}")
print("after 100 more updates, live + snapshot use:", reachable([live, snapshot]),
      "blocks; live alone:", reachable([live]))
```

One update writes 11 blocks (the leaf and its 10 ancestors), and the snapshot costs exactly those 11
extra blocks. After 101 updates the two trees still share most of their blocks. The 11-block cost is
COW's **write amplification**; batching many updates per consistency point is what makes it
affordable, because updates share ancestors.

### Four answers to crash consistency

A file-system update touches several blocks, and a crash can leave some written and others not.
Every design in this lesson is also an answer to that problem:

| Approach | Idea | Cost | Example |
|---|---|---|---|
| **Journaling** (write-ahead logging) | write the changes to a log first, then in place; replay the log after a crash | metadata (or all data) written twice | ext4, XFS, NTFS; xv6's log in sys-341 |
| **Soft updates** | order the in-place writes carefully so the disk is always consistent apart from leaked space | complex dependency tracking | FreeBSD's FFS (Ganger, McKusick, Soules and Patt, ACM TOCS 2000) |
| **Log-structured** | the log *is* the file system; roll forward from a checkpoint | cleaning | Sprite LFS, F2FS |
| **Copy-on-write** | never overwrite; switch one root pointer atomically | write amplification, fragmentation of files that are updated in place | WAFL, ZFS, Btrfs, APFS |

None of them makes *applications* crash-safe automatically. Thanumalayan Sankaranarayana Pillai and
colleagues' *All File Systems Are Not Created Equal: On the Complexity of Crafting Crash-Consistent
Applications* (OSDI 2014) built a tool that explores the states an application's files can be left in
after a crash, and found crash-consistency bugs in widely used databases, version-control systems
and key-value stores, mostly from assumptions about the order in which the file system persists
operations that it does not guarantee.

:::warning Common mistakes
1. **Using the disk's utilisation in the LFS formula.** $2/(1-u)$ uses the utilisation of the
   segments *being cleaned*. A disk that is 80% full can have a write cost far below 10 if the cleaner
   finds nearly empty segments.
2. **Thinking a greedy cleaner is optimal.** It is not, under locality: it lets cold segments hoard
   free space. Benefit must account for how long freed space will stay free.
3. **Assuming copy-on-write means copying files.** COW copies *blocks on a path*, not files; a snapshot
   copies nothing until something changes.
4. **Forgetting that COW fragments files updated in place.** A database file rewritten randomly in a
   COW file system ends up scattered across the disk, so sequential scans become random reads; Btrfs
   lets you turn COW off per file for this reason.
5. **Comparing file systems without fixing the workload and the fill level.** A fresh, empty disk
   flatters every design; most differences appear only when the disk is nearly full and aged.
6. **Assuming FFS's geometry tricks still apply.** Modern disks hide their geometry, and SSDs have
   none; what survives is the principle of grouping related data, not the rotational layout.
:::

:::quiz Quick check
- q: "An LFS cleaner cleans segments that are 75% live. What is its write cost?"
  options: ["1.33", "4", "8", "2.67"]
  answer: C
  solution: |
    1. Write cost is $2/(1-u)$ with $u$ the utilisation of the cleaned segments.
    2. $2/(1-0.75) = 2/0.25 = 8$: **C**.
    3. A is $1/u$, B is $1/(1-u)$ (it forgets the reads), and D is $2/u$; none is the formula.
- q: "Why does LFS's cost-benefit policy include the age of a segment?"
  options: ["Older segments are more likely to be corrupted", "Free space reclaimed from cold (old, stable) data stays free longer, so it is worth cleaning cold segments at higher utilisation", "Age measures how full the segment is", "Younger segments are cheaper to read"]
  answer: B
  solution: |
    1. Cleaning a hot segment frees space that its own data would soon have freed anyway, since hot blocks are overwritten quickly.
    2. Cold data changes rarely, so space freed by compacting it stays free: the benefit is larger: **B**.
    3. A is irrelevant; C confuses age with utilisation $u$, which is a separate term; D is false, since every segment costs the same to read.
- q: "Which statements about copy-on-write file systems are true? Select all that apply."
  type: multi
  options: ["A snapshot can be taken by keeping the old root", "Updating one data block writes new copies of all its ancestors up to the root", "Old blocks can be freed as soon as they are overwritten", "Batching many updates into one consistency point reduces the cost of copying interior blocks"]
  answer: [A, B, D]
  solution: |
    1. A: the old root still describes the whole old tree, which is never overwritten.
    2. B: the parent must point to the new copy, so it is copied too, up to the root.
    3. C is false: a block may still be referenced by a snapshot; it can be freed only when no tree refers to it.
    4. D: updates in one batch share ancestors, so each interior block is copied once per batch.
- q: "FFS places a new directory in a cylinder group with many free i-nodes and few directories, but places a new file in its directory's group. Why the difference?"
  options: ["Directories are larger than files", "Files in one directory are often used together, so they should be close; spreading directories keeps any one group from filling up", "Cylinder groups can only hold one directory", "To speed up the free-block bitmap"]
  answer: B
  solution: |
    1. Locality: files in the same directory tend to be accessed together (think `ls -l` or compiling a project), so their i-nodes and data should share a group.
    2. If new directories also stayed in their parent's group, a deep tree would pile into one group and exhaust it; spreading directories balances the disk: **B**.
    3. A, C and D are not reasons given by the design.
:::

## Exercises

:::exercise [easy] Effective bandwidth
Write `effective_bandwidth(block, seek_ms, rpm, rate)` returning bytes per second for a stream of
`block`-byte requests that each pay a seek of `seek_ms`, an average rotational delay of half a
revolution, and a transfer at `rate` bytes per second. Then write `fraction(block, seek_ms, rpm,
rate)` returning the effective bandwidth as a fraction of `rate`.

```python starter
def effective_bandwidth(block, seek_ms, rpm, rate):
    pass

def fraction(block, seek_ms, rpm, rate):
    pass
```

```python tests
e = effective_bandwidth(512, 28, 3600, 1.25e6)
assert 13_500 < e < 14_200, e
assert abs(fraction(512, 28, 3600, 1.25e6) - e / 1.25e6) < 1e-12
assert fraction(2**30, 10, 7200, 2e8) > 0.99, "huge transfers approach the raw rate"
assert fraction(4096, 0, 15000, 1e8) < 0.03, "even with no seek, rotation hurts small blocks"
assert effective_bandwidth(8192, 4, 3600, 1.25e6) > effective_bandwidth(4096, 4, 3600, 1.25e6)
```

:::solution
```python
def effective_bandwidth(block, seek_ms, rpm, rate):
    rotation = 0.5 * 60 / rpm
    return block / (seek_ms / 1000 + rotation + block / rate)

def fraction(block, seek_ms, rpm, rate):
    return effective_bandwidth(block, seek_ms, rpm, rate) / rate
```
Positioning time is fixed per request while transfer time grows with the block, so the fraction
approaches 1 only when `block / rate` dwarfs seek plus rotation. The third test shows why even a fast
15,000 rpm disk with no seeks is hopeless for scattered 4 KiB requests: 2 ms of rotation against 41
microseconds of transfer. This one formula explains larger blocks (FFS), sequential logs (LFS) and
write batching (WAFL).
:::
:::

:::exercise [easy] Space with fragments
Write `space_used(sizes, block, frag)` returning the bytes of disk used by files of the given sizes
when each file uses whole blocks for its full blocks and whole fragments for its remainder (`frag`
divides `block`; pass `frag=block` for a system without fragments). An empty file uses no data space.

```python starter
def space_used(sizes, block, frag):
    pass
```

```python tests
assert space_used([0], 4096, 512) == 0
assert space_used([1], 4096, 512) == 512
assert space_used([1], 4096, 4096) == 4096
assert space_used([4096], 4096, 512) == 4096
assert space_used([5000], 4096, 1024) == 4096 + 1024
assert space_used([100, 9000], 8192, 1024) == 1024 + 8192 + 1024
```

:::solution
```python
def space_used(sizes, block, frag):
    total = 0
    for s in sizes:
        full, rest = divmod(s, block)
        total += full * block + -(-rest // frag) * frag
    return total
```
`divmod` splits a size into whole blocks and a remainder; `-(-rest // frag)` is integer ceiling
division, so a remainder of 1 byte uses one fragment and a remainder of 0 uses none. With `frag ==
block` the formula becomes ordinary rounding up to whole blocks. The saving is large exactly when
most files are small, the case FFS's authors measured.
:::
:::

:::exercise [medium] Choosing segments to clean
Each segment is a pair `(u, youngest)`: its live fraction and the time its youngest block was
written. Write `choose(segments, now, k, policy)` returning the indices of the `k` segments to clean,
best first, under `policy` `"greedy"` (lowest `u` first) or `"cost-benefit"` (highest
`(1 - u) * (now - youngest) / (1 + u)` first). Break ties by lower index. Then write
`write_cost(u)` giving $2/(1-u)$ for `0 < u < 1` and `1.0` for `u == 0` (an empty segment need not be
read).

```python starter
def choose(segments, now, k, policy):
    pass

def write_cost(u):
    pass
```

```python tests
segs = [(0.50, 990), (0.80, 100), (0.30, 999), (0.95, 0), (0.50, 500)]
assert choose(segs, 1000, 2, "greedy") == [2, 0]
assert choose(segs, 1000, 2, "cost-benefit") == [4, 1], choose(segs, 1000, 2, "cost-benefit")
assert choose(segs, 1000, 5, "cost-benefit") == [4, 1, 3, 0, 2]
assert choose([(0.5, 10), (0.5, 10)], 20, 2, "greedy") == [0, 1], "ties go to the lower index"
assert choose(segs, 1000, 0, "greedy") == []
assert abs(write_cost(0.8) - 10) < 1e-9 and write_cost(0.0) == 1.0
assert abs(write_cost(0.5) - 4) < 1e-9
```

:::hint
`sorted(range(len(segments)), key=...)` is stable, so equal keys keep index order. For "highest
first", sort by the negated score.
:::

:::solution
```python
def choose(segments, now, k, policy):
    if policy == "greedy":
        key = lambda i: segments[i][0]
    else:
        def key(i):
            u, youngest = segments[i]
            return -((1 - u) * (now - youngest) / (1 + u))
    return sorted(range(len(segments)), key=key)[:k]

def write_cost(u):
    return 1.0 if u == 0 else 2 / (1 - u)
```
In the test, greedy picks the two emptiest segments, 2 and 0, both written very recently: they are
hot, and would have emptied further on their own. Cost-benefit scores them at 1000:

| Segment | $u$ | age | score $(1-u)\,\text{age}/(1+u)$ |
|---|---|---|---|
| 0 | 0.50 | 10 | 3.3 |
| 1 | 0.80 | 900 | 100.0 |
| 2 | 0.30 | 1 | 0.5 |
| 3 | 0.95 | 1000 | 25.6 |
| 4 | 0.50 | 500 | 166.7 |

so it cleans segment 4 and then segment 1: older, fuller segments whose free space will stay free,
in the order 4, 1, 3, 0, 2. Segment 3 is the oldest of all but almost full, so cleaning it would copy
nearly a whole segment to gain very little.
:::
:::

:::exercise [medium] Critique a disagreement
Read the summary of the LFS-versus-FFS debate in this lesson. Write a short critique (about 200
words) addressed to *both* sides: what each comparison shows well, why they disagree, and the single
experiment you would run to resolve the question "for which workloads does a log-structured design
beat a clustered update-in-place design on a hard disk?"

:::solution
A model answer.

**What each side shows.** The LFS paper shows convincingly that sequential logging removes seeks from
small-file writes, and its simulator explains *why* cleaning can be cheap: locality plus cost-benefit
selection makes cleaned segments much emptier than the disk. The later comparison shows that an
update-in-place design with clustering closes most of the gap for large sequential I/O, and that
cleaning can dominate when random updates hit a large, nearly full file.

**Why they disagree.** The comparisons differ in three variables at once: the workload (small-file
creation versus random in-place updates), the disk utilisation and age, and the baseline (FFS before
or after clustering). Each paper is right about its own operating point.

**Resolving experiment.** Implement both designs in the same kernel on the same disk, and sweep two
axes as a grid: disk utilisation (40% to 90%) and workload mix (fraction of small-file creates versus
random 8 KiB overwrites of a large file, from 0 to 1), with a hot-and-cold skew parameter as a third
axis. Age each file system with a long warm-up before measuring. Report throughput and the cleaner's
share of disk time, and draw the boundary in that space where one design overtakes the other. The
result is a map of regimes, not a winner, which is the honest answer to the question.
:::
:::

:::exercise [hard] A copy-on-write store with snapshots
Write a class `CowStore(depth)` holding `2**depth` data blocks (initially all `None`) in a binary
tree. Methods: `write(i, value)` (copy-on-write, replacing the live root), `read(i, snap=None)` (read
from the live tree, or from snapshot `snap`), `snapshot()` (returns an integer snapshot id),
`delete(snap)`, and `blocks_in_use()` returning the number of distinct tree nodes reachable from the
live root and all remaining snapshots.

```python starter
class CowStore:
    def __init__(self, depth):
        pass

    def write(self, i, value):
        pass

    def read(self, i, snap=None):
        pass

    def snapshot(self):
        pass

    def delete(self, snap):
        pass

    def blocks_in_use(self):
        pass
```

```python tests
s = CowStore(3)                        # 8 leaves, 15 nodes
assert s.blocks_in_use() == 15
s.write(0, "a")
assert s.read(0) == "a" and s.read(1) is None
assert s.blocks_in_use() == 15, "without snapshots, old copies are garbage"
snap = s.snapshot()
s.write(0, "b")
assert s.read(0) == "b" and s.read(0, snap) == "a"
assert s.blocks_in_use() == 15 + 4, "one write after a snapshot copies depth + 1 nodes"
s.write(1, "c")
assert s.blocks_in_use() == 15 + 4 + 1, "the path is already private; only leaf 1 is new"
snap2 = s.snapshot()
s.write(7, "z")
assert s.read(7, snap2) is None and s.read(7) == "z"
s.delete(snap)
s.delete(snap2)
assert s.blocks_in_use() == 15
```

:::hint
Represent an interior node as a tuple `(left, right)` and a leaf as a one-item list `[value]`, so that
every write creates fresh objects and `id` tells shared nodes from copies. Keep snapshots as stored
roots in a dict. For `blocks_in_use`, count what is *reachable* from the live root and the snapshots
(a set of `id`s, as in the lesson), not what was ever created: copies that nothing refers to any more
are garbage.
:::

:::solution
```python
class CowStore:
    def __init__(self, depth):
        self.depth = depth
        self.root = self._build(depth)
        self.snaps = {}
        self.next_id = 0

    def _build(self, d):
        if d == 0:
            return [None]
        return (self._build(d - 1), self._build(d - 1))

    def _write(self, node, d, i, value):
        if d == 0:
            return [value]
        half = 2 ** (d - 1)
        left, right = node
        if i < half:
            return (self._write(left, d - 1, i, value), right)
        return (left, self._write(right, d - 1, i - half, value))

    def write(self, i, value):
        self.root = self._write(self.root, self.depth, i, value)

    def read(self, i, snap=None):
        node = self.root if snap is None else self.snaps[snap]
        for d in range(self.depth, 0, -1):
            half = 2 ** (d - 1)
            node = node[0] if i < half else node[1]
            i = i if i < half else i - half
        return node[0]

    def snapshot(self):
        self.next_id += 1
        self.snaps[self.next_id] = self.root
        return self.next_id

    def delete(self, snap):
        del self.snaps[snap]

    def blocks_in_use(self):
        seen, stack = set(), [self.root] + list(self.snaps.values())
        while stack:
            n = stack.pop()
            if id(n) in seen:
                continue
            seen.add(id(n))
            if isinstance(n, tuple):
                stack.extend(n)
        return len(seen)
```
A write rebuilds the path from the root to the leaf and shares every other subtree, so the new and
old roots differ in exactly `depth + 1` nodes. While a snapshot holds the old root, both versions
are reachable; once nothing refers to the old path, it is garbage. The second write after the snapshot
also creates `depth + 1` new nodes, but the ancestors it replaces were the live tree's private copies,
which become unreachable, so the count grows only by the one leaf that is now private. A real COW file
system cannot walk the whole tree to find garbage; it keeps reference counts (Btrfs) or per-snapshot
bitmaps (WAFL) and updates them as paths are copied.
:::
:::

:::exercise [hard] Design an experiment on crash consistency
An application saves a document by writing the new contents to `doc.tmp`, then calling
`rename("doc.tmp", "doc")`. Its authors claim this is crash-safe on every file system "because rename is
atomic". Design an experiment that tests the claim on two file systems (say ext4 in its default
journaling mode and a copy-on-write file system). Say what you would vary, how you would produce crash
states, what counts as a failure, and which outcome you expect and why.

:::hint
Rename is atomic with respect to the *names*; what about the data blocks of `doc.tmp`? Pillai and
colleagues' OSDI 2014 paper studies exactly this kind of protocol.
:::

:::solution
A model answer.

**The hidden assumption.** `rename` atomically switches which i-node the name `doc` refers to, but
nothing in the protocol forces `doc.tmp`'s *data* to reach the disk before the rename does. If the
file system persists the rename first and the crash comes before the data blocks, `doc` can be empty
or contain garbage, and the old document is gone. The safe protocol calls `fsync` on `doc.tmp` before
the rename (and `fsync` on the directory after it).

**Producing crash states.** Rather than pulling power cords, record the block-level writes the file
system issues during the save (with a logging block device, as in the CrashMonkey and ALICE tools),
then construct every disk image that a crash could leave: every prefix of the write stream, and every
reordering allowed between flush or barrier commands. Mount each image, let the file system recover,
and read `doc`.

**Variables.** File system (ext4 default, ext4 with stricter data journaling, the COW file system),
with and without the `fsync` before the rename, document sizes (one block, many blocks), and whether
the old `doc` existed.

**Failure.** After recovery, `doc` must contain either the complete old version or the complete new
version. Anything else (empty, partial, a mixture) is a failure. Count failures per configuration.

**Expected outcome.** Without `fsync`, failures should appear on file systems that delay data
allocation; some file systems add heuristics that flush data before a rename over an existing file,
which may hide the bug for this exact pattern but not for others. With `fsync` before the rename,
no failures should appear on any of them. Either way, the experiment tests a claim about guarantees,
which is exactly what a single "it never lost my data" anecdote cannot do.
:::
:::

## Reading list

* Marshall K. McKusick, William N. Joy, Samuel J. Leffler and Robert S. Fabry, *A Fast File System for
  UNIX*, ACM Transactions on Computer Systems, 1984.
* Mendel Rosenblum and John K. Ousterhout, *The Design and Implementation of a Log-Structured File
  System*, SOSP 1991 (extended in ACM Transactions on Computer Systems, 1992).
* Margo Seltzer, Keith Bostic, Marshall Kirk McKusick and Carl Staelin, *An Implementation of a
  Log-Structured File System for UNIX*, USENIX Winter 1993.
* Margo Seltzer, Keith A. Smith, Hari Balakrishnan, Jacqueline Chang, Sara McMains and Venkata
  Padmanabhan, *File System Logging Versus Clustering: A Performance Comparison*, USENIX 1995.
* Dave Hitz, James Lau and Michael Malcolm, *File System Design for an NFS File Server Appliance*,
  USENIX Winter 1994.
* Gregory R. Ganger, Marshall Kirk McKusick, Craig A. N. Soules and Yale N. Patt, *Soft Updates: A
  Solution to the Metadata Update Problem in File Systems*, ACM Transactions on Computer Systems, 2000.
* Ohad Rodeh, Josef Bacik and Chris Mason, *BTRFS: The Linux B-Tree Filesystem*, ACM Transactions on
  Storage, 2013.
* Thanumalayan Sankaranarayana Pillai and colleagues, *All File Systems Are Not Created Equal: On the
  Complexity of Crafting Crash-Consistent Applications*, OSDI 2014.

:::summary
- On a hard disk, **effective bandwidth** is set by positioning time per request; every design here
  makes transfers larger or positioning rarer.
- **FFS** uses larger blocks with **fragments**, **cylinder groups** and placement policies that keep
  related data close, raising bandwidth from a few per cent to about half.
- **LFS** writes everything sequentially into **segments** and reclaims space with a **cleaner**; its
  write cost is $2/(1-u)$ for the utilisation $u$ of cleaned segments, and **cost-benefit** cleaning with
  age sorting exploits locality where greedy cleaning fails.
- The LFS-versus-FFS debate shows that file-system results depend on workload, fill level and
  baseline; LFS's ideas live on in SSDs, F2FS and LSM-trees.
- **Copy-on-write** file systems (WAFL, ZFS, Btrfs) never overwrite: an update copies its path to the
  root, a single root switch makes it atomic, and keeping an old root is a free **snapshot**.
- Journaling, soft updates, log structuring and COW are four answers to crash consistency; none of
  them makes applications crash-safe without careful use of `fsync`.
:::
