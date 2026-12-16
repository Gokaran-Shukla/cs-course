---
title: "Implementing a file system"
minutes: 110
objectives:
  - "Describe the seven layers of xv6's file system and the on-disk layout that `mkfs` creates"
  - "Implement a buffer cache with reference counts and least-recently-used replacement"
  - "Explain how xv6's log makes multi-block updates atomic, and count what it costs"
  - "Map file offsets to disk blocks through direct, indirect and doubly indirect blocks"
  - "Trace path-name lookup through directories, and follow symbolic links safely"
---

You type `echo hi > notes.txt` into xv6's shell. To create that file the kernel must find a free
inode and mark it used, add a directory entry, allocate a data block and mark it used in the
bitmap, write the data, and update the inode's size and block list: at least five different disk
blocks, in a system where the power could fail between any two writes. sys-241 described inodes
and journaling from the outside. Here you open up a real implementation, xv6's file system, about
1,500 lines of C in seven tidy layers, and build models of each part. In the project you will
extend it to support files about 245 times larger than it allows today.

## Seven layers and a disk layout

xv6's file system is a stack of layers, each using only the one below it:

| Layer | Code | Provides |
|---|---|---|
| File descriptor | `file.c`, `sysfile.c` | `read`, `write`, `dup` on descriptors; pipes and devices look like files |
| Path name | `fs.c` (`namei`) | turns `/usr/bin/sh` into an inode |
| Directory | `fs.c` (`dirlookup`, `dirlink`) | a directory is a file of (name, inode number) entries |
| Inode | `fs.c` (`iget`, `bmap`, `readi`, `writei`) | files as numbered inodes with a size and a list of blocks |
| Logging | `log.c` | groups block writes into crash-atomic transactions |
| Buffer cache | `bio.c` | caches disk blocks in memory; one copy per block; locks |
| Disk | `virtio_disk.c` | reads and writes 1024-byte blocks on the virtual disk |

The disk is an array of **blocks** of `BSIZE = 1024` bytes. The tool `mkfs`, run when you build
xv6, writes an empty file system into `fs.img` with this layout:

```text
 block 0     1        2 ........ 31   32 ........ 44   45        46 ............ 1999
┌──────┬───────────┬─────────────────┬───────────────┬────────┬──────────────────────┐
│ boot │ superblock│   log (30)      │ inodes (13)   │ bitmap │ data blocks (1954)   │
└──────┴───────────┴─────────────────┴───────────────┴────────┴──────────────────────┘
```

The **superblock** records where each region starts:

```c
struct superblock {
  uint magic;        // Must be FSMAGIC
  uint size;         // Size of file system image (blocks)
  uint nblocks;      // Number of data blocks
  uint ninodes;      // Number of inodes.
  uint nlog;         // Number of log blocks
  uint logstart;     // Block number of first log block
  uint inodestart;   // Block number of first inode block
  uint bmapstart;    // Block number of first free map block
};
```

The sizes follow from a few constants: `FSSIZE = 2000` blocks in total, a log of `LOGSIZE = 30`
blocks, 200 inodes of 64 bytes each (16 per block), and one bit per block in the bitmap. The
run block below repeats `mkfs`'s arithmetic:

```python run
def layout(fssize=2000, ninodes=200, nlog=30, bsize=1024, inode_size=64):
    ipb = bsize // inode_size                  # inodes per block
    ninodeblocks = ninodes // ipb + 1
    nbitmap = fssize // (bsize * 8) + 1
    nmeta = 2 + nlog + ninodeblocks + nbitmap  # boot + super + log + inodes + bitmap
    return {"logstart": 2, "inodestart": 2 + nlog,
            "bmapstart": 2 + nlog + ninodeblocks, "datastart": nmeta,
            "nblocks": fssize - nmeta, "ninodeblocks": ninodeblocks, "nbitmap": nbitmap}

print(layout())
print("a 1 GiB image:", layout(fssize=1 << 20, ninodes=4096))
```

`mkfs` prints the same numbers when you build xv6:

```text
nmeta 46 (boot, super, log blocks 30 inode blocks 13, bitmap blocks 1) blocks 1954 total 2000
```

:::example Where are inode 37 and the bit for block 500?
**Problem.** Using the layout above, which disk block holds inode 37, at what byte offset, and
which block, byte and bit of the bitmap record whether data block 500 is free?

**Plan.** Use xv6's macros: `IBLOCK(i, sb) = i / IPB + sb.inodestart` with `IPB = 16`, and
`BBLOCK(b, sb) = b / BPB + sb.bmapstart` with `BPB = BSIZE * 8 = 8192` bits per bitmap block.

**Solution.**

1. Inode 37: block `37 / 16 + 32 = 2 + 32 = 34`; within it, inode `37 % 16 = 5`, at byte
   `5 × 64 = 320`.
2. Block 500: bitmap block `500 / 8192 + 45 = 45`. Within it, bit `500 % 8192 = 500`, which is
   byte `500 / 8 = 62`, bit `500 % 8 = 4` (xv6 tests it with `bp->data[bi/8] & (1 << (bi % 8))`).

**Check.** Inodes 32 to 47 share block 34, so changing inode 37 means reading and rewriting that
whole 1 KiB block. The bitmap has a bit for *every* block, including the metadata blocks 0–45,
which `mkfs` marks as in use so that `balloc` never hands them out.
:::

## The buffer cache

The **buffer cache** (`kernel/bio.c`) keeps copies of recently used blocks in memory (`NBUF = 30`
buffers in xv6) and has two jobs. It avoids slow disk reads, and, just as important, it
guarantees that there is **at most one copy of each block in memory**, so two processes changing
the same inode block cannot work on different copies and lose each other's update. Its interface
is three functions:

* `bread(dev, blockno)` returns a **locked** buffer holding the block's contents, reading the
  disk only if the block is not cached;
* `bwrite(b)` writes a locked buffer to disk;
* `brelse(b)` releases the lock and the reference.

Each buffer has a **sleep-lock** (a lock that sleeps instead of spinning, since a holder may wait
for the disk), a `valid` flag (contents have been read), and a reference count `refcnt` (how many
callers currently hold it). The buffers form a doubly linked list ordered by recent use:

```c
static struct buf*
bget(uint dev, uint blockno)
{
  struct buf *b;

  acquire(&bcache.lock);

  // Is the block already cached?
  for(b = bcache.head.next; b != &bcache.head; b = b->next){
    if(b->dev == dev && b->blockno == blockno){
      b->refcnt++;
      release(&bcache.lock);
      acquiresleep(&b->lock);
      return b;
    }
  }

  // Not cached.
  // Recycle the least recently used (LRU) unused buffer.
  for(b = bcache.head.prev; b != &bcache.head; b = b->prev){
    if(b->refcnt == 0) {
      b->dev = dev;
      b->blockno = blockno;
      b->valid = 0;
      b->refcnt = 1;
      release(&bcache.lock);
      acquiresleep(&b->lock);
      return b;
    }
  }
  panic("bget: no buffers");
}
```

`brelse` decrements `refcnt` and, when it reaches 0, moves the buffer to the front of the list
(most recently used). Recycling scans from the back, so it evicts the least recently used buffer
*that nobody is using*. A buffer with `refcnt > 0` is never recycled, even if it is the oldest:
someone holds a pointer to it. If every buffer is in use, xv6 panics; a production kernel would
sleep until one is released. `bcache.lock` protects the list and the identities of the buffers,
while each buffer's sleep-lock protects its contents: the classic split between a lock for "which
block is where" and a lock per object.

```python run
from collections import OrderedDict

class BufCache:
    def __init__(self, nbuf):
        self.nbuf = nbuf
        self.bufs = OrderedDict()        # blockno -> refcnt; front = most recently used
        self.reads = 0

    def bread(self, blockno):
        if blockno in self.bufs:
            self.bufs[blockno] += 1
            return "hit"
        if len(self.bufs) == self.nbuf:  # recycle the LRU buffer with refcnt 0
            victim = next((b for b in reversed(self.bufs) if self.bufs[b] == 0), None)
            if victim is None:
                raise RuntimeError("bget: no buffers")
            del self.bufs[victim]
        self.bufs[blockno] = 1
        self.bufs.move_to_end(blockno, last=False)
        self.reads += 1                  # valid == 0: read the disk
        return "miss"

    def brelse(self, blockno):
        self.bufs[blockno] -= 1
        if self.bufs[blockno] == 0:
            self.bufs.move_to_end(blockno, last=False)   # most recently used

c = BufCache(3)
for blk in [34, 46, 34, 47, 48, 34, 46]:
    r = c.bread(blk)
    c.brelse(blk)
    print(f"bread({blk}): {r:4}  cache (MRU first): {list(c.bufs)}")
print("disk reads:", c.reads)
```

Block 34, the inode block, is used again and again and stays cached, while 46 was the least
recently used when 48 arrived and had to go.

## The log: atomic multi-block updates

sys-241, lesson 8, showed why a crash between related writes leaves a file system inconsistent
and how **journaling** fixes it. xv6's logging layer is a complete, small journaling system
(redo logging of whole blocks). A system call that changes the file system brackets its work:

```c
  begin_op();
  ip = namei(path);         // ... any number of bread / modify / log_write / brelse
  ...
  end_op();
```

Inside the transaction, code never calls `bwrite`. Instead it calls **`log_write(b)`**, which
records the block number in the in-memory log header and **pins** the buffer in the cache (it
increments `refcnt`, so the changed block cannot be evicted before it is safely logged). If the
same block is logged twice in a transaction, it is recorded once: this is **absorption**, and it
is why allocating three data blocks costs only one logged copy of the bitmap block.

`end_op` decrements the count of outstanding operations; when the last one finishes, it commits:

```c
static void
commit()
{
  if (log.lh.n > 0) {
    write_log();     // Write modified blocks from cache to log
    write_head();    // Write header to disk -- the real commit
    install_trans(0); // Now install writes to home locations
    log.lh.n = 0;
    write_head();    // Erase the transaction from the log
  }
}
```

1. `write_log` copies each modified block from the cache into the log area on disk.
2. `write_head` writes the log header, which lists the block numbers: this single-block write is
   the **commit point**. Before it, the transaction does not exist on disk; after it, it does.
3. `install_trans` copies each logged block to its home location.
4. Writing the header again with `n = 0` erases the transaction.

At boot, `recover_from_log` reads the header; if `n > 0`, a transaction committed but may not have
been fully installed, so it installs it again (copying a block twice does no harm: the steps are
**idempotent**), then clears the header. A crash before step 2 loses the whole transaction; a
crash after it loses nothing. Either way, every system call's changes happen entirely or not at
all.

The log has room for 30 blocks, and several system calls may share one transaction (**group
commit**), so `begin_op` makes a caller wait if the new operation could overflow it, assuming
each operation writes at most `MAXOPBLOCKS = 10` blocks:

```c
    } else if(log.lh.n + (log.outstanding+1)*MAXOPBLOCKS > LOGSIZE){
      // this op might exhaust log space; wait for commit.
      sleep(&log, &log.lock);
```

A big `write` cannot fit in one transaction, so `filewrite` splits it into chunks of at most
`((MAXOPBLOCKS-1-1-2) / 2) * BSIZE = 3072` bytes, each in its own transaction. The arithmetic
reserves blocks for the inode, an indirect block, and two unaligned partial blocks, and allows
for the bitmap. The consequence: a large `write` is atomic chunk by chunk, not as a whole. After a
crash you may find the first 6 KiB of a 10 KiB write, but never a half-written chunk or a file
whose size disagrees with its blocks.

:::example What does the log cost?
**Problem.** A process writes 3 KiB to an empty file, in one transaction. Which blocks are
logged, and how many disk writes does the commit make, compared with writing in place without
a log?

**Plan.** List the blocks the write modifies, apply absorption, then count the four commit steps.

**Solution.**

1. Allocation: three data blocks, each marked in the **bitmap block** (block 45): three
   `log_write`s of block 45, absorbed into **one** entry.
2. The three **data blocks** themselves, each logged once.
3. The **inode block** holding the file's inode (new size, three block addresses): one entry.
4. So the log header lists 1 + 3 + 1 = **5 blocks**.
5. Commit: `write_log` 5 writes, `write_head` 1, `install_trans` 5, clear the header 1:
   **12 writes**.
6. Without a log: 5 writes (bitmap, three data blocks, inode), in some order.

```python run
def commit_cost(logged):
    distinct = list(dict.fromkeys(logged))     # absorption keeps the first occurrence
    return distinct, len(distinct) + 1 + len(distinct) + 1

writes = ["bitmap45", "data46", "bitmap45", "data47", "bitmap45", "data48", "inode34"]
blocks, cost = commit_cost(writes)
print("logged blocks:", blocks)
print("disk writes at commit:", cost, " vs in place:", len(blocks))
```

**Check.** Logging roughly doubles the writes (each block is written twice) plus two header
writes. Real journaling file systems cut this with **metadata-only** journaling (sys-241): ext4
in its default mode writes data blocks in place first and journals only the bitmap and inode
blocks, which here would make it 3 + (2 + 1 + 2 + 1) = 9 writes, and much less for big files.
:::

## Inodes and the blocks of a file

An inode on disk is a `struct dinode`, 64 bytes:

```c
#define NDIRECT 12
#define NINDIRECT (BSIZE / sizeof(uint))      // 256
#define MAXFILE (NDIRECT + NINDIRECT)         // 268 blocks

struct dinode {
  short type;           // File type: 0 free, T_DIR, T_FILE, T_DEVICE
  short major;          // Major device number (T_DEVICE only)
  short minor;          // Minor device number (T_DEVICE only)
  short nlink;          // Number of links to inode in file system
  uint size;            // Size of file (bytes)
  uint addrs[NDIRECT+1];   // Data block addresses
};
```

`addrs[0]` to `addrs[11]` are **direct** block numbers, the file's first 12 KiB. `addrs[12]` is
the number of a **singly indirect block**, a data block holding 256 more block numbers. So the
largest file is 12 + 256 = 268 blocks, **268 KiB**. A block number of 0 means "not allocated yet"
(block 0 is the boot block, never a data block).

In memory, the kernel keeps a table of `struct inode`, each a cached copy of a `dinode` plus a
reference count and a sleep-lock. `iget` finds or makes an in-memory inode (without reading it),
`ilock` locks it and reads it from disk if needed, `iupdate` writes it back (through the log),
and `iput` drops a reference; when the last reference goes and `nlink` is 0, `iput` frees the
file's blocks and the inode itself. That is how a file deleted while still open lives on until
it is closed, as in sys-241.

The heart of the inode layer is `bmap(ip, bn)`, which returns the disk address of the file's
`bn`th block, allocating it (and the indirect block) if needed:

```c
static uint
bmap(struct inode *ip, uint bn)
{
  uint addr, *a;
  struct buf *bp;

  if(bn < NDIRECT){
    if((addr = ip->addrs[bn]) == 0){
      addr = balloc(ip->dev);
      if(addr == 0)
        return 0;
      ip->addrs[bn] = addr;
    }
    return addr;
  }
  bn -= NDIRECT;

  if(bn < NINDIRECT){
    // Load indirect block, allocating if necessary.
    if((addr = ip->addrs[NDIRECT]) == 0){
      addr = balloc(ip->dev);
      if(addr == 0)
        return 0;
      ip->addrs[NDIRECT] = addr;
    }
    bp = bread(ip->dev, addr);
    a = (uint*)bp->data;
    if((addr = a[bn]) == 0){
      addr = balloc(ip->dev);
      if(addr){
        a[bn] = addr;
        log_write(bp);
      }
    }
    brelse(bp);
    return addr;
  }

  panic("bmap: out of range");
}
```

`readi` and `writei` loop over the bytes requested, call `bmap` for each block touched, and copy
between the buffer and the destination with `either_copyout` or `either_copyin` (which copy to
user or kernel memory as needed, using `copyout` from lesson 4).

The project's **large files** lab removes the 268 KiB limit. Give up one direct block to make
room for a **doubly indirect** block: `addrs[11]` points to a block of 256 indirect-block numbers,
each pointing to 256 data blocks. Then a file can have $11 + 256 + 256 \times 256 = 65{,}803$
blocks, about 64 MiB, while `struct dinode` stays 64 bytes. The lab's test program writes exactly
that many:

```text
$ bigfile
..................................................................................................
wrote 65803 blocks
bigfile done; ok
```

```python run
NDIRECT, NIND = 11, 256

def where(bn):
    """Which pointers lead to the file's block bn, with a doubly indirect block."""
    if bn < NDIRECT:
        return f"addrs[{bn}]"
    bn -= NDIRECT
    if bn < NIND:
        return f"addrs[{NDIRECT}] -> indirect[{bn}]"
    bn -= NIND
    if bn < NIND * NIND:
        return f"addrs[{NDIRECT + 1}] -> double[{bn // NIND}] -> indirect[{bn % NIND}]"
    raise ValueError("beyond the maximum file size")

for bn in [0, 10, 11, 266, 267, 268, 523, 65802]:
    print(f"block {bn:5}: {where(bn)}")
print("max blocks:", NDIRECT + NIND + NIND * NIND)
```

Reading block 65,802 costs three disk reads (doubly indirect block, indirect block, data block) on
a cold cache, against one for block 0. Files are mostly read from the start and their index blocks
stay cached, so the cost is small in practice. Real file systems go further: ext4 replaces block
lists with **extents** (start block, length) so a 1 GiB contiguous file needs a handful of entries
instead of 262,144 block numbers.

## Directories and path names

A directory is an inode of type `T_DIR` whose data is an array of 16-byte entries:

```c
#define DIRSIZ 14

struct dirent {
  ushort inum;           // 0 means the entry is free
  char name[DIRSIZ];     // not NUL-terminated if exactly 14 characters
};
```

`dirlookup(dp, name, &off)` reads the entries one by one with `readi` and returns the inode for
`name`; `dirlink(dp, name, inum)` writes a new entry into the first free slot or at the end. Every
directory contains `.` (itself) and `..` (its parent), written by `create` when the directory is
made; the root's `..` points to the root itself.

`namei(path)` walks a path one element at a time, using `skipelem`, which peels off the next
element and skips any run of slashes:

```c
// Examples:
//   skipelem("a/bb/c", name) = "bb/c", setting name = "a"
//   skipelem("///a//bb", name) = "bb", setting name = "a"
//   skipelem("a", name) = "", setting name = "a"
//   skipelem("", name) = skipelem("////", name) = 0
```

A path starting with `/` begins at the root inode (inode 1); any other starts at the process's
current directory, `p->cwd`. For each element, `namex` locks the current directory, checks it is
a directory, looks the element up, **unlocks the current directory**, and only then locks the
next one. Holding at most one directory lock at a time avoids a deadlock that would otherwise
happen on `..`: looking up `..` from `/a` would lock `/a` and then try to lock `/`, while another
process looking up `a` from `/` holds `/` and wants `/a`. Each lookup costs reads of the directory
inode (usually cached) and of the directory's data blocks.

Above all this, the file-descriptor layer gives each open file a `struct file` with a reference
count, a read/write offset and a pointer to the inode (or pipe, or device). `p->ofile[fd]` points
to one, `dup` and `fork` share it (so parent and child share an offset, as sys-241 promised), and
`fileread` and `filewrite` call `readi` and `writei` under the inode lock.

The second half of the project's file-system lab adds **symbolic links**: an inode of a new type
`T_SYMLINK` whose data is a path name. `open` follows the link by looking up that path (relative
links are interpreted relative to the directory containing the link), unless the caller passes
`O_NOFOLLOW`, and gives up after a fixed depth (10 in the lab) so that a cycle of links
(`a -> b`, `b -> a`) fails with an error instead of looping forever.

:::warning Common mistakes
1. **Calling `bwrite` inside a transaction.** All writes go through `log_write`; a direct `bwrite`
   updates the home location before the commit and breaks atomicity.
2. **Forgetting `begin_op`/`end_op`** around code that may write, including code that only
   *might* free blocks: `iput` can truncate a file, so even `close` needs a transaction.
3. **Holding a buffer too long or releasing it twice.** Each `bread` must be matched by exactly
   one `brelse`; leaking references eventually panics with `bget: no buffers`.
4. **Off-by-one errors in `bmap`.** Subtract `NDIRECT` before indexing the indirect block, and
   subtract the indirect range again before the doubly indirect one; check against the exact
   maximum, 65,803 blocks, with the lab's test.
5. **Freeing only the top-level blocks in `itrunc`.** With a doubly indirect block you must free
   every data block, every indirect block it points to, and the doubly indirect block itself,
   or blocks leak (`usertests` checks the free-block count).
6. **Locking two directories during path lookup.** Release the current directory before locking
   the next, or `..` lookups deadlock.
7. **Following symbolic links without a depth limit.** A link cycle must produce an error.
:::

:::quiz Quick check
- q: "In xv6 (`NDIRECT = 12`, `BSIZE = 1024`, 4-byte block numbers), what is the largest file size?"
  options: ["12 KiB", "256 KiB", "268 KiB", "64 MiB"]
  answer: C
  solution: |
    1. 12 direct blocks give 12 KiB (A).
    2. The indirect block holds 1024 / 4 = 256 block numbers: 256 KiB more.
    3. Total 12 + 256 = 268 blocks of 1 KiB = **268 KiB** (C). B forgets the direct blocks; D is the size *after* the doubly indirect lab.
- q: "Which statements about xv6's buffer cache are true? Select all that apply."
  type: multi
  options: ["There is at most one cached copy of each disk block", "A buffer with `refcnt > 0` may be recycled if it is the least recently used", "`log_write` increments a buffer's reference count so it stays cached until the commit", "`bread` returns the buffer locked"]
  answer: [A, C, D]
  solution: |
    1. A: `bget` first searches for an existing buffer, so a block is never cached twice.
    2. B is false: only buffers with `refcnt == 0` are recycled; others are in use.
    3. C: logged blocks are pinned, so the modified copy cannot be evicted before `write_log` copies it to the log.
    4. D: `bread` returns with the buffer's sleep-lock held; `brelse` releases it.
- q: "During `commit`, which single disk write is the commit point, after which the transaction survives a crash?"
  options: ["The last write of `write_log`", "The first `write_head`, which writes the header listing the logged blocks", "The last write of `install_trans`", "The second `write_head`, which sets `n = 0`"]
  answer: B
  solution: |
    1. Recovery looks only at the header: if it lists blocks, it installs them.
    2. Before the first `write_head`, the on-disk header says `n = 0`, so a crash loses the transaction cleanly, even if some log blocks were written (A).
    3. After it, recovery will install the blocks, so the transaction is durable: **B**.
    4. C and D happen after the commit point; a crash between them is handled by re-installing.
- q: "Why does `namex` unlock the current directory before locking the next one?"
  options: ["To make lookups faster", "To avoid a deadlock when one process looks up `..` while another looks up a child, each holding the lock the other needs", "Because directories cannot be locked twice", "Because `dirlookup` requires the directory to be unlocked"]
  answer: B
  solution: |
    1. Looking up `..` from `/a` goes from `/a` to `/`; looking up `a` from `/` goes from `/` to `/a`.
    2. If each held its current directory while locking the next, the two could each hold one lock and wait for the other: a deadlock. Holding at most one directory lock at a time rules it out: **B**.
    3. A is a side effect at best; C and D are false (`dirlookup` requires the directory to be *locked*).
:::

## Exercises

:::exercise [easy] Locate an inode and a bitmap bit
With `inodestart`, `bmapstart`, `BSIZE = 1024` and 64-byte inodes, write
`inode_loc(inum, inodestart)` returning `(block, byte_offset)` and
`bitmap_loc(b, bmapstart)` returning `(block, byte, bit)` for data block `b`.

```python starter
def inode_loc(inum, inodestart):
    pass

def bitmap_loc(b, bmapstart):
    pass
```

```python tests
assert inode_loc(37, 32) == (34, 320)
assert inode_loc(0, 32) == (32, 0)
assert inode_loc(16, 32) == (33, 0)
assert inode_loc(15, 32) == (32, 960)
assert bitmap_loc(500, 45) == (45, 62, 4)
assert bitmap_loc(0, 45) == (45, 0, 0)
assert bitmap_loc(8191, 45) == (45, 1023, 7)
assert bitmap_loc(8192, 45) == (46, 0, 0), "one bitmap block covers 8192 blocks"
```

:::solution
```python
def inode_loc(inum, inodestart):
    ipb = 1024 // 64
    return inodestart + inum // ipb, (inum % ipb) * 64

def bitmap_loc(b, bmapstart):
    bpb = 1024 * 8
    bit_in_block = b % bpb
    return bmapstart + b // bpb, bit_in_block // 8, bit_in_block % 8
```
These are `IBLOCK`, `BBLOCK` and the `bi/8`, `bi%8` arithmetic of `balloc` and `bfree`. Inode 0
exists on disk but is never used, so that an inode number of 0 can mean "empty" in a directory
entry.
:::
:::

:::exercise [easy] Maximum file sizes
Write `max_blocks(ndirect, levels, bsize=1024, ptr=4)` returning the largest number of blocks a
file can have with `ndirect` direct pointers followed by one pointer for each level of indirection
in `levels` (a list such as `[1, 2]` meaning one singly indirect and one doubly indirect pointer).
Each indirect block holds `bsize // ptr` pointers.

```python starter
def max_blocks(ndirect, levels, bsize=1024, ptr=4):
    pass
```

```python tests
assert max_blocks(12, [1]) == 268, "xv6 as shipped"
assert max_blocks(11, [1, 2]) == 65803, "the large-files lab"
assert max_blocks(12, [1, 2, 3], bsize=4096) == 12 + 1024 + 1024**2 + 1024**3, "classic ext2"
assert max_blocks(5, []) == 5
assert max_blocks(0, [1], bsize=512, ptr=8) == 64
```

:::solution
```python
def max_blocks(ndirect, levels, bsize=1024, ptr=4):
    n = bsize // ptr
    return ndirect + sum(n ** level for level in levels)
```
Each level of indirection multiplies the reach by the number of pointers per block. The ext2
example shows why a classic Unix inode with 12 direct pointers and single, double and triple
indirect blocks can address files of about 4 TiB with 4 KiB blocks, while the inode itself stays
tiny: the cost is paid only by files that are actually big.
:::
:::

:::exercise [medium] A buffer cache with reference counts
Implement `BufCache(nbuf)` with `bread(blockno)` and `brelse(blockno)` following xv6's rules:
a cached block gets `refcnt += 1`; otherwise the **least recently released** buffer with
`refcnt == 0` is recycled (a buffer never used yet counts as least recent of all), or
`RuntimeError("bget: no buffers")` is raised. `brelse` decrements `refcnt` and, at 0, makes the
buffer the most recently used. Count disk reads in `reads`, and give `cached()` returning the set
of cached block numbers.

```python starter
class BufCache:
    def __init__(self, nbuf):
        pass

    def bread(self, blockno):
        pass

    def brelse(self, blockno):
        pass

    def cached(self):
        pass
```

```python tests
c = BufCache(2)
c.bread(10); c.brelse(10)
c.bread(20); c.brelse(20)
c.bread(10); c.brelse(10)
assert c.reads == 2
c.bread(30); c.brelse(30)
assert c.cached() == {10, 30}, "20 was the least recently released"
assert c.reads == 3
c.bread(10)                     # held: refcnt 1
c.bread(40); c.brelse(40)       # must evict 30, not the held 10
assert c.cached() == {10, 40}
c.bread(40)
try:
    c.bread(50)
    assert False, "both buffers are in use"
except RuntimeError:
    pass
c.brelse(40); c.brelse(10)
c.bread(10); c.bread(10)        # two holders of one block
c.brelse(10)
c.bread(60); c.brelse(60)
assert c.cached() == {10, 60}, "10 still has a holder"
assert c.reads == 5
```

:::hint
Keep a list ordered from most to least recently released, and a dict `refcnt`. Pre-fill the list
with `nbuf` empty slots (`None`) at the back, so unused buffers are recycled first. To recycle,
scan from the back for an entry with count 0.
:::

:::solution
```python
class BufCache:
    def __init__(self, nbuf):
        self.order = [None] * nbuf          # front: most recently released
        self.refcnt = {}
        self.reads = 0

    def bread(self, blockno):
        if blockno in self.refcnt:
            self.refcnt[blockno] += 1
            return
        for i in range(len(self.order) - 1, -1, -1):
            b = self.order[i]
            if b is None or self.refcnt[b] == 0:
                if b is not None:
                    del self.refcnt[b]
                self.order[i] = blockno
                self.refcnt[blockno] = 1
                self.reads += 1
                return
        raise RuntimeError("bget: no buffers")

    def brelse(self, blockno):
        self.refcnt[blockno] -= 1
        if self.refcnt[blockno] == 0:
            self.order.remove(blockno)
            self.order.insert(0, blockno)

    def cached(self):
        return set(self.refcnt)
```
The recycled slot keeps its position in the list until it is released, just as xv6's `bget`
leaves the buffer where it is and `brelse` moves it to the head. A buffer in use is skipped no
matter how old it is, which is the whole point of `refcnt`: someone holds a pointer to its data.
:::
:::

:::exercise [medium] `bmap` with a doubly indirect block
Model an inode as a dict with `addrs` (a list of 13 block numbers, 0 meaning unallocated) and a
disk as a dict `blocks` mapping block numbers of indirect blocks to lists of 256 integers.
`balloc()` returns a fresh block number (for an indirect block you must also create its list of
256 zeros in `blocks`). Write `bmap(ip, bn, blocks, balloc)` for the lab's layout: `NDIRECT = 11`
direct pointers, `addrs[11]` singly indirect and `addrs[12]` doubly indirect. Allocate on demand,
return the data block number, and raise `ValueError` beyond 65,803 blocks.

```python starter
NDIRECT, NINDIRECT = 11, 256

def bmap(ip, bn, blocks, balloc):
    pass
```

```python tests
counter = [1000]
def balloc():
    counter[0] += 1
    return counter[0]
ip = {"addrs": [0] * 13}
blocks = {}
assert bmap(ip, 0, blocks, balloc) == 1001 and ip["addrs"][0] == 1001
assert bmap(ip, 0, blocks, balloc) == 1001, "already allocated"
d = bmap(ip, 11, blocks, balloc)          # first indirect block: allocates indirect + data
assert ip["addrs"][11] == 1002 and d == 1003 and blocks[1002][0] == 1003
assert bmap(ip, 266, blocks, balloc) == 1004 and blocks[1002][255] == 1004
d = bmap(ip, 267, blocks, balloc)         # first doubly indirect: double + indirect + data
assert ip["addrs"][12] == 1005 and blocks[1005][0] == 1006 and blocks[1006][0] == 1007 and d == 1007
d = bmap(ip, 267 + 256, blocks, balloc)   # second indirect block under the double
assert blocks[1005][1] == 1008 and blocks[1008][0] == 1009 and d == 1009
assert bmap(ip, 65802, blocks, balloc) == 1011
assert blocks[1005][255] == 1010 and blocks[1010][255] == 1011
try:
    bmap(ip, 65803, blocks, balloc)
    assert False, "65803 is one past the last block"
except ValueError:
    pass
```

:::hint
Write a helper `slot(table_list, index, is_indirect)` that allocates the entry if it is 0 (and,
for an indirect block, creates its list of zeros), then returns it. Then: direct uses
`ip["addrs"]`; singly indirect goes through `addrs[11]`; for doubly indirect, subtract 11 + 256,
then index the double block with `bn // 256` and the indirect block with `bn % 256`.
:::

:::solution
```python
NDIRECT, NINDIRECT = 11, 256

def bmap(ip, bn, blocks, balloc):
    def slot(table, i, is_index_block):
        if table[i] == 0:
            table[i] = balloc()
            if is_index_block:
                blocks[table[i]] = [0] * NINDIRECT
        return table[i]

    if bn < 0:
        raise ValueError("negative block")
    if bn < NDIRECT:
        return slot(ip["addrs"], bn, False)
    bn -= NDIRECT
    if bn < NINDIRECT:
        ind = slot(ip["addrs"], NDIRECT, True)
        return slot(blocks[ind], bn, False)
    bn -= NINDIRECT
    if bn < NINDIRECT * NINDIRECT:
        dbl = slot(ip["addrs"], NDIRECT + 1, True)
        ind = slot(blocks[dbl], bn // NINDIRECT, True)
        return slot(blocks[ind], bn % NINDIRECT, False)
    raise ValueError("bmap: out of range")
```
In C each `blocks[...]` access is a `bread`, every modified index block needs a `log_write`, and
each `bread` needs its `brelse`, including on the paths that return early. The other half of the
lab is `itrunc`, which must walk the same tree to free every block; `usertests` catches the leak
if you forget the indirect blocks under the doubly indirect one.
:::
:::

:::exercise [hard] A log that survives crashes
Model xv6's log on a disk given as a dict `disk` (block number to value) with a log header
`disk["head"]` (a list of block numbers) and log slots `disk[("log", i)]`. Implement `Log` with:
`log_write(blockno, value)` (stage a change in memory, absorbing repeated writes to the same
block, the latest value winning); `commit(crash_after=None)`, which performs the four commit steps
as individual disk writes in order (each log slot, the header, each home block, the cleared
header) and, if `crash_after` is a number, stops after that many writes (simulating a power cut;
staged changes are then lost); and a function `recover(disk)` that installs any committed
transaction and clears the header.

```python starter
class Log:
    def __init__(self, disk):
        self.disk = disk
        self.staged = {}

    def log_write(self, blockno, value):
        pass

    def commit(self, crash_after=None):
        pass

def recover(disk):
    pass
```

```python tests
def fresh():
    return {"head": [], 34: "inode:empty", 45: "bitmap:free", 46: "data:old"}

full = 0
for k in range(0, 9):
    d = fresh()
    log = Log(d)
    log.log_write(45, "bitmap:used")
    log.log_write(46, "data:hi")
    log.log_write(34, "inode:size=2")
    log.log_write(45, "bitmap:used")          # absorbed
    log.commit(crash_after=k)
    recover(d)
    state = (d[34], d[45], d[46])
    assert state in [("inode:empty", "bitmap:free", "data:old"),
                     ("inode:size=2", "bitmap:used", "data:hi")], f"crash after {k}: torn {state}"
    assert d["head"] == []
    if state[0] == "inode:size=2":
        full += 1
        assert k >= 4, "nothing can be committed before the header write"
assert full == 5, "crashes after write 4, 5, ..., 8 all keep the transaction"
d = fresh()
log = Log(d)
log.log_write(46, "a"); log.log_write(46, "b")
log.commit()
assert d[46] == "b" and d["head"] == [] and log.staged == {}
assert recover(d) is None and d[46] == "b", "recovery on a clean log does nothing"
```

:::hint
Build the list of writes for a commit first, as `(key, value)` pairs: `(("log", i), value)` for
each staged block in order, `("head", [block numbers])`, `(blockno, value)` for each block, and
`("head", [])`. Then apply them one at a time, stopping after `crash_after` of them. Recovery
reads `disk["head"]`, copies `disk[("log", i)]` to block `head[i]`, then clears the header.
:::

:::solution
```python
class Log:
    def __init__(self, disk):
        self.disk = disk
        self.staged = {}                       # dicts keep insertion order

    def log_write(self, blockno, value):
        self.staged[blockno] = value           # absorption: one entry per block

    def commit(self, crash_after=None):
        blocks = list(self.staged)
        writes = [(("log", i), self.staged[b]) for i, b in enumerate(blocks)]
        writes.append(("head", blocks))        # the commit point
        writes += [(b, self.staged[b]) for b in blocks]
        writes.append(("head", []))
        for n, (key, value) in enumerate(writes):
            if crash_after is not None and n >= crash_after:
                break
            self.disk[key] = value
        self.staged = {}

def recover(disk):
    for i, b in enumerate(disk["head"]):
        disk[b] = disk[("log", i)]
    disk["head"] = []
```
With three distinct blocks, the commit makes 3 + 1 + 3 + 1 = 8 writes, and the fourth is the
header. Every crash point gives one of exactly two states, never a mixture: that is atomicity.
Recovery is idempotent, so a crash *during* recovery is harmless: the next boot simply recovers
again. A real implementation must also make sure the log writes have reached the disk before the
header write (xv6's disk driver completes each write before returning, so the order holds); with
a disk that reorders writes, the kernel would need a cache **flush** or **barrier** between the
steps, which is exactly the bug class sys-241's crash-consistency lesson warned about.
:::
:::

:::exercise [hard] Path lookup with symbolic links
A file system is a dict `inodes` from inode number to either `{"type": "dir", "entries": {...}}`
(names to inode numbers, including `"."` and `".."`) or `{"type": "file"}` or
`{"type": "symlink", "target": "path"}`. The root is inode 1. Write `namei(inodes, path, cwd,
follow=True)` that returns the inode number for `path` (absolute if it starts with `/`, else
relative to directory inode `cwd`). Treat runs of slashes as one. Symbolic links in the middle of
a path are always followed; the last element is followed only if `follow` is true. A relative
target is resolved from the directory containing the link. Return -1 if a name is missing, if a
non-final element is not a directory, or if more than 10 links are followed in one lookup.

```python starter
def namei(inodes, path, cwd, follow=True):
    pass
```

```python tests
fs = {
    1: {"type": "dir", "entries": {".": 1, "..": 1, "usr": 2, "etc": 3, "lnk": 6, "loop1": 8}},
    2: {"type": "dir", "entries": {".": 2, "..": 1, "bin": 4}},
    3: {"type": "dir", "entries": {".": 3, "..": 1, "passwd": 5, "up": 7}},
    4: {"type": "dir", "entries": {".": 4, "..": 2, "sh": 9}},
    5: {"type": "file"},
    6: {"type": "symlink", "target": "/usr/bin"},
    7: {"type": "symlink", "target": "../usr"},
    8: {"type": "symlink", "target": "loop2"},
    9: {"type": "file"},
    10: {"type": "symlink", "target": "loop1"},
}
fs[1]["entries"]["loop2"] = 10
assert namei(fs, "/etc/passwd", 4) == 5
assert namei(fs, "//etc///passwd", 4) == 5, "runs of slashes"
assert namei(fs, "sh", 4) == 9, "relative to cwd"
assert namei(fs, "../../etc", 4) == 3
assert namei(fs, "/", 4) == 1
assert namei(fs, "/lnk/sh", 1) == 9, "a link in the middle is followed"
assert namei(fs, "/lnk", 1) == 4
assert namei(fs, "/lnk", 1, follow=False) == 6, "O_NOFOLLOW stops at the link itself"
assert namei(fs, "/etc/up/bin/sh", 1) == 9, "a relative target starts from the link's directory"
assert namei(fs, "/loop1", 1) == -1, "a cycle of links"
assert namei(fs, "/loop1", 1, follow=False) == 8
assert namei(fs, "/etc/passwd/x", 1) == -1, "passwd is not a directory"
assert namei(fs, "/nope", 1) == -1
```

:::hint
Split the path into a list of elements with `[e for e in path.split("/") if e]`. Keep a current
directory and a counter of links followed. Process elements from a work list; when the element
you looked up is a symlink that must be followed, increment the counter (fail above 10), and
replace it by the target's elements, restarting from the root if the target is absolute or from
the link's directory otherwise.
:::

:::solution
```python
def namei(inodes, path, cwd, follow=True):
    cur = 1 if path.startswith("/") else cwd
    work = [e for e in path.split("/") if e]
    links = 0
    if not work:
        return cur
    while work:
        name = work.pop(0)
        d = inodes[cur]
        if d["type"] != "dir" or name not in d["entries"]:
            return -1
        nxt = d["entries"][name]
        node = inodes[nxt]
        if node["type"] == "symlink" and (work or follow):
            links += 1
            if links > 10:
                return -1
            target = node["target"]
            work = [e for e in target.split("/") if e] + work
            if target.startswith("/"):
                cur = 1
            # else: stay in cur, the directory that contains the link
            if not work:
                return cur
            continue
        cur = nxt
    return cur
```
This is `namex` plus the symlink lab's rule. Expanding the target *in front of* the remaining
elements makes links in the middle of a path work naturally, and keeping a single counter for the
whole lookup catches cycles of any length. In xv6 itself the lab follows links in `sys_open`
(only the final element), reading the target with `readi`; the kernel must also release each
inode lock before looking up the next path, for the deadlock reason in the lesson.
:::
:::

:::summary
- xv6's file system has seven layers: descriptors, path names, directories, inodes, the log, the buffer cache and the disk. `mkfs` lays the disk out as boot block, superblock, log, inode blocks, free-block bitmap and data blocks.
- The **buffer cache** keeps one copy per block; `bread` returns a locked, reference-counted buffer, `brelse` releases it, and recycling picks the least recently used buffer with `refcnt == 0`.
- The **log** makes each transaction atomic: `log_write` stages and pins blocks (absorbing repeats); `commit` writes the log, then the header (the commit point), installs the blocks and clears the header; recovery re-installs idempotently. Large writes are split into transactions of at most 3 KiB.
- An inode holds 12 direct block numbers and one indirect block (268 KiB maximum); `bmap` maps a file block to a disk block, allocating on demand. A doubly indirect block raises the limit to 65,803 blocks.
- Directories are files of 16-byte (inode, name) entries; `namei` walks a path element by element with `skipelem`, holding at most one directory lock at a time. Symbolic links store a path and must be followed with a depth limit.
:::
