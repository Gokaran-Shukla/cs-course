---
title: "File systems"
minutes: 90
objectives:
  - "Explain files, directories, inodes and hard links, and use the Unix file API"
  - "Describe the on-disk layout of a simple file system: superblock, bitmaps, inode table, data blocks"
  - "Compute where an inode lives and how large a file its block pointers allow"
  - "Count the disk I/Os needed to open, read and create a file, and explain how caching reduces them"
---

Make a file, give it a second name with `ln`, then delete the first name with `rm`. The
file is still there under the second name, with all its contents. So `rm` does not delete
files, and a file's name is not part of the file. What, then, *is* a file, from the disk's
point of view? A disk only offers numbered blocks of bytes. Somehow the operating system
turns "block 70,214 holds 4,096 bytes" into `/home/you/thesis/chapter3.tex`, finds that
file among millions in a few microseconds, and grows it from 1 byte to gigabytes. This lesson
opens up a real (if simplified) file system and shows you every data structure involved,
then builds one in Python.

```text
$ echo hello > a
$ ln a b                     # a second name for the same file
$ ls -li a b
1844674 -rw-r--r-- 2 user user 6 Dec 16 10:00 a
1844674 -rw-r--r-- 2 user user 6 Dec 16 10:00 b
$ rm a
$ cat b
hello
$ stat -c 'inode %i, links %h' b
inode 1844674, links 1
```

## Files, directories and inodes

A file system offers two abstractions, the third great piece of lesson 1's trio,
**persistence**.

A **file** is a linear array of bytes that survives after programs end and after the
machine is switched off. The file system does not care what the bytes mean. Each file has
a low-level name, a number called its **inode number** (the `1844674` printed by `ls -i`
above). The **inode** ("index node") is the on-disk record that describes the file: its
size, owner, permissions, timestamps, how many names it has, and where its data blocks
are. The inode does **not** hold the file's name.

A **directory** is a special file whose contents are a list of **(name, inode number)**
pairs. Directories contain other directories, forming the **directory tree**, which starts
at the **root** directory `/`. A **path name** such as `/home/you/notes.txt` names a route
through the tree. Each directory also contains the entries `.` (itself) and `..` (its
parent).

So a name is just a directory entry pointing at an inode. That explains the shell session:

* `ln a b` (a **hard link**) adds a second directory entry, `b`, pointing to the same inode,
  and increases the inode's **link count** to 2. Neither name is "the original".
* `rm a` calls the system call `unlink("a")`: it removes the entry and decreases the link
  count. Only when the count reaches 0, **and** no process has the file open, does the file
  system free the inode and its blocks. This is why the call is named `unlink`, not
  `delete`.

A **symbolic link** (`ln -s a c`) is different: it is a small file whose contents are a
path name, `a`. Following it means looking up that path again. If `a` is removed, `c`
becomes a **dangling** link. Symbolic links can point to directories and across file
systems; hard links cannot.

## The file API

A process works with files through system calls you met in lesson 2:

```c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("notes.txt", O_CREAT | O_WRONLY | O_TRUNC, 0644);
    write(fd, "first line\n", 11);
    write(fd, "second line\n", 12);      /* continues at offset 11 */
    fsync(fd);                           /* force the data to the disk now */
    close(fd);

    char buf[64];
    fd = open("notes.txt", O_RDONLY);
    lseek(fd, 6, SEEK_SET);              /* move the offset to byte 6 */
    ssize_t n = read(fd, buf, sizeof buf - 1);
    buf[n] = '\0';
    printf("read %zd bytes: %s", n, buf);
    close(fd);
    return 0;
}
```

```text
$ ./fileapi
read 17 bytes: line
second line
```

Each `open` creates an entry in the kernel's **open file table** holding the file's
current **offset**: `read` and `write` start there and advance it, and `lseek` moves it
without any I/O. The file descriptor indexes the process's descriptor table, which points to
that entry (and after `fork` or `dup2`, two descriptors can share one entry and so one
offset, as lesson 2's shell relied on).

Two more calls matter for the next lesson. Writes normally go into memory first, and reach
the disk seconds later (see below). `fsync(fd)` forces a file's data and metadata to the
disk and returns only when they are there. `rename(old, new)` moves a name, replacing `new`
if it exists, and it is **atomic**: after a crash you find either the old file or the new
one under `new`, never a mixture. Editors save files with exactly these two calls: write
the new version to a temporary file, `fsync` it, then `rename` it over the old one.

## The on-disk layout

Now look underneath, at a deliberately small file system, the "very simple file system"
used in Remzi and Andrea Arpaci-Dusseau's *Operating Systems: Three Easy Pieces*, whose
design follows the classic Unix file systems. The disk is divided into **blocks** of
4 KiB, and our disk has just 64 of them:

```text
 block  0    1    2    3 ............ 7   8 ............................ 63
      ┌────┬────┬────┬────────────────┬──────────────────────────────────┐
      │ S  │ i  │ d  │  I  I  I  I  I │  D  D  D  D  ...  (56 blocks)     │
      └────┴────┴────┴────────────────┴──────────────────────────────────┘
       super inode data  inode table        data region
       block bitmap bitmap (5 blocks)
```

* The **data region** (blocks 8 to 63) holds file contents and directory contents.
* The **inode table** (blocks 3 to 7) holds the inodes. With 256-byte inodes, each 4 KiB
  block holds 16, so 5 blocks hold 80 inodes: at most 80 files and directories.
* Two **bitmaps** record which inodes and which data blocks are free: bit $i$ is 1 if inode
  (or data block) $i$ is in use. One 4 KiB bitmap block can track 32,768 objects, far more
  than we need.
* The **superblock** describes the file system as a whole: how many inodes and data
  blocks, where the inode table starts, and a "magic number" identifying the type of file
  system. It is read first when the file system is **mounted** (attached to the directory
  tree).

Given an inode number, the file system can compute where its inode is, with no searching:

$$\text{block} = \text{inodeStart} + \left\lfloor \frac{\text{inum} \times \text{inodeSize}}{\text{blockSize}} \right\rfloor,
\qquad \text{offset} = (\text{inum} \times \text{inodeSize}) \bmod \text{blockSize}$$

:::example Where is inode 32?
**Problem.** In the layout above (inode table starting at block 3, 256-byte inodes, 4 KiB
blocks), which block holds inode 32, at what byte offset? Disks are addressed in 512-byte
**sectors**; which sector must be read?

**Plan.** Use the formula, then convert the byte address to sectors.

**Solution.**

1. Byte position in the inode table: $32 \times 256 = 8192$.
2. Block: $3 + \lfloor 8192 / 4096 \rfloor = 3 + 2 = 5$; offset $8192 \bmod 4096 = 0$. Inode 32
   is the first inode of block 5.
3. Byte address on the disk: $5 \times 4096 + 0 = 20480$. Sector: $20480 / 512 = 40$.

**Check.** Each block holds 16 inodes, so block 3 has inodes 0 to 15, block 4 has 16 to 31,
and block 5 starts with 32. The file system reads sector 40 (in practice the whole 4 KiB
block, sectors 40 to 47) and picks out the first 256 bytes.
:::

## Inside the inode: finding a file's blocks

An inode holds the file's metadata (`stat` shows most of it):

| Field | Meaning |
|---|---|
| type | regular file, directory, symbolic link, ... |
| size | length in bytes |
| link count | number of directory entries naming it |
| owner, group, permissions | who may read, write, execute (`-rw-r--r--`) |
| times | last access (`atime`), modification (`mtime`), inode change (`ctime`) |
| block pointers | where the data is |

The interesting design question is the last one. A file can be 10 bytes or 10 GB, but the
inode has a fixed size. The classic Unix answer is the **multi-level index**: the inode
holds 12 **direct pointers** (block numbers of the file's first 12 blocks), then one
**indirect pointer** to a block that is entirely filled with further pointers, then one
**double indirect** pointer (to a block of pointers to blocks of pointers), and one
**triple indirect**.

```text
 inode ─┬─ direct 0 ─────────────────────▶ data
        ├─ ...                               (12 × 4 KiB = 48 KiB)
        ├─ direct 11 ────────────────────▶ data
        ├─ indirect ──▶ [1024 pointers] ─▶ data   (+ 4 MiB)
        ├─ double ────▶ [1024] ─▶ [1024] ─▶ data   (+ 4 GiB)
        └─ triple ────▶ [1024] ─▶ [1024] ─▶ [1024] ─▶ data   (+ 4 TiB)
```

With 4 KiB blocks and 4-byte block numbers, one block holds $4096 / 4 = 1024$ pointers.
The largest file is

$$(12 + 1024 + 1024^2 + 1024^3) \times 4\ \text{KiB} \approx 4\ \text{TiB}.$$

This shape is an **imbalanced tree**, and deliberately so. Measurements of real systems
(for example Agrawal and colleagues' five-year study of Windows desktop file systems, 2007)
keep finding that **most files are small** (a few KiB) while most *bytes* are in a few large
files. Small files are reached directly from the inode with no extra reads; only big files
pay for indirection, and for them one extra read per 4 MiB is cheap.

Newer file systems such as Linux's **ext4** use **extents** instead: an extent is a pair
(first block, length) describing a contiguous run, up to 32,768 blocks (128 MiB) in ext4. A
large file laid out contiguously needs only a few extents instead of thousands of pointers,
but this works well only if the allocator finds long runs of free blocks.

```python run
def max_file_bytes(direct, block, ptr_bytes, indirect_levels):
    per_block = block // ptr_bytes                 # pointers that fit in one block
    blocks = direct + sum(per_block ** k for k in indirect_levels)
    return blocks * block

def human(n):
    for unit in ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024

print("12 direct only          :", human(max_file_bytes(12, 4096, 4, [])))
print("+ single indirect       :", human(max_file_bytes(12, 4096, 4, [1])))
print("+ double indirect       :", human(max_file_bytes(12, 4096, 4, [1, 2])))
print("+ triple indirect       :", human(max_file_bytes(12, 4096, 4, [1, 2, 3])))
print("same with 1 KiB blocks  :", human(max_file_bytes(12, 1024, 4, [1, 2, 3])))
```

## Directories, path lookup and caching

A directory's data blocks hold its entries. In the simplest format each entry records the
inode number, the record length, the name length and the name; deleting an entry can leave
a gap that a later entry reuses. Large directories in real file systems use hash trees
(ext4's HTree) or B-trees (XFS, btrfs) so that looking up one name in a million does not
mean scanning them all.

To open `/foo/bar`, the file system must **walk the path** from the root, whose inode number
is well known (2 in the ext file systems). Each step reads an inode, then the directory's data
to find the next name.

:::example Counting the I/Os of `open` and `read`
**Problem.** With nothing cached, how many disk reads does `open("/foo/bar", O_RDONLY)`
need? Then how many I/Os does each `read()` of one 4 KiB block need?

**Plan.** Walk the path, one inode and one directory block at a time. Assume each directory
fits in one block.

**Solution.**

1. Read the root inode (number 2) to find where the root directory's data is.
2. Read the root directory's data block, find the entry `foo`, get its inode number.
3. Read `foo`'s inode.
4. Read `foo`'s data block, find `bar` and its inode number.
5. Read `bar`'s inode, check the permissions, set up the open file table entry.

That is **5 reads** for `open`, and the count grows by 2 for every extra level of the
path. Then each `read()` of a block needs: read `bar`'s inode (to find the block pointer),
read the data block, and **write** the inode to update its last-access time, `atime`:
**3 I/Os** to read one block.

**Check.** The cost of a lookup is proportional to the depth of the path, not to the size
of the disk. Writing an inode for every read is so wasteful that Linux mounts file systems
with `relatime` by default, which updates `atime` only occasionally.
:::

Creating a file is worse. `open("/foo/bar", O_CREAT | O_WRONLY)` must walk to `foo` (4
reads), read and write the **inode bitmap** to allocate an inode, write the new entry into
`foo`'s data, read and write `bar`'s new inode to initialise it, and write `foo`'s inode
(its size and modification time changed): about **10 I/Os**. Each `write()` that adds a new
block then needs about 5: read the inode, read and write the **data bitmap**, write the
data block, write the inode with the new pointer and size. Keep this list in mind; the next
lesson asks what happens if the power fails halfway through it.

At these counts, a disk would spend all its time on metadata. Two kinds of memory save it:

* The **page cache** (also called the buffer cache) keeps recently used disk blocks in
  spare RAM. The second `open` of a popular directory needs no I/O at all. Linux gives the
  page cache all memory that programs are not using, which is why `free` shows most memory
  as "buff/cache".
* **Write buffering**: `write` copies data into the page cache and returns at once; the
  kernel writes **dirty** blocks to disk later, typically within 5 to 30 seconds. This
  batches many updates into fewer I/Os, lets the disk scheduler order them, and sometimes
  avoids I/O entirely (a temporary file created and deleted within seconds never reaches
  the disk). The price is durability: if the power fails, the last few seconds of writes
  are lost, unless the program called `fsync`.

## A toy file system in Python

The model below has everything except the disk: inode and data bitmaps, an inode table and
data blocks (8 bytes each so the output stays readable). Directories keep their entries in
a dictionary on the inode, where a real file system would store them in data blocks.

```python run
BLOCK = 8                                   # tiny 8-byte blocks so the output is readable

class ToyFS:
    def __init__(self, n_inodes=8, n_blocks=16):
        self.inode_bitmap = [0] * n_inodes
        self.data_bitmap = [0] * n_blocks
        self.inodes = [None] * n_inodes
        self.blocks = [b""] * n_blocks
        self.root = self._new_inode("dir")      # inode 0 is the root directory

    def _alloc(self, bitmap):
        i = bitmap.index(0)                     # first free one (ValueError if none)
        bitmap[i] = 1
        return i

    def _new_inode(self, kind):
        inum = self._alloc(self.inode_bitmap)
        self.inodes[inum] = {"type": kind, "size": 0, "links": 1, "blocks": [], "entries": {}}
        return inum

    def lookup(self, path):                     # walk the path from the root
        inum = self.root
        for name in [p for p in path.split("/") if p]:
            node = self.inodes[inum]
            if node["type"] != "dir" or name not in node["entries"]:
                raise FileNotFoundError(path)
            inum = node["entries"][name]
        return inum

    def _parent(self, path):
        parts = [p for p in path.split("/") if p]
        return self.lookup("/" + "/".join(parts[:-1])), parts[-1]

    def create(self, path, kind="file"):
        dinum, name = self._parent(path)
        if name in self.inodes[dinum]["entries"]:
            raise FileExistsError(path)
        inum = self._new_inode(kind)
        self.inodes[dinum]["entries"][name] = inum
        return inum

    def write(self, path, data):                # replace the whole contents
        node = self.inodes[self.lookup(path)]
        for b in node["blocks"]:
            self.data_bitmap[b] = 0
        node["blocks"] = []
        for i in range(0, len(data), BLOCK):
            b = self._alloc(self.data_bitmap)
            self.blocks[b] = data[i:i + BLOCK]
            node["blocks"].append(b)
        node["size"] = len(data)

    def read(self, path):
        node = self.inodes[self.lookup(path)]
        return b"".join(self.blocks[b] for b in node["blocks"])[:node["size"]]

    def link(self, old, new):                   # a hard link: a new name, same inode
        inum = self.lookup(old)
        dinum, name = self._parent(new)
        self.inodes[dinum]["entries"][name] = inum
        self.inodes[inum]["links"] += 1

    def unlink(self, path):                     # remove a name; free on the last one
        dinum, name = self._parent(path)
        inum = self.inodes[dinum]["entries"].pop(name)
        node = self.inodes[inum]
        node["links"] -= 1
        if node["links"] == 0:
            for b in node["blocks"]:
                self.data_bitmap[b] = 0
            self.inode_bitmap[inum] = 0
            self.inodes[inum] = None

    def show(self, label):
        bits = lambda bm: "".join(map(str, bm))
        print(f"{label:30} inodes {bits(self.inode_bitmap)}  data {bits(self.data_bitmap)}")

fs = ToyFS()
fs.show("empty")
fs.create("/docs", "dir")
fs.create("/docs/hello.txt")
fs.write("/docs/hello.txt", b"Hello, file systems!")
fs.show("after writing 20 bytes")
print("inode of /docs/hello.txt:", fs.inodes[fs.lookup("/docs/hello.txt")])
fs.link("/docs/hello.txt", "/hi")
fs.unlink("/docs/hello.txt")
fs.show("after link, then unlink")
print("read /hi:", fs.read("/hi"))
fs.unlink("/hi")
fs.show("after unlinking the last name")
```

Trace the output against the lesson. Writing 20 bytes allocated an inode and three data
blocks (bits flip from 0 to 1 in both bitmaps). After `link` and `unlink` nothing was freed:
the inode still has one name, `/hi`. Only when the last name went did both bitmaps clear.
Notice too that "freeing" only clears bits; the old bytes stay in the blocks until they are
reused, which is why deleted files can often be recovered, and why secure deletion needs
more than `rm`.

:::warning Common mistakes
1. **Thinking the inode holds the file name.** Names live in directory entries; the inode
   holds everything else. One inode can have many names (hard links).
2. **Thinking `rm` erases data.** It unlinks a name. The blocks are freed only when the
   link count is 0 and no process has the file open, and even then the bytes remain until
   overwritten.
3. **Thinking `write` means the data is on disk.** It is in the page cache; call `fsync` if
   it must survive a crash.
4. **Forgetting the metadata I/O.** Reading one block of a file can mean reading inodes and
   directories all the way down the path, plus an inode write for `atime`.
5. **Counting pointer capacity wrongly.** A 4 KiB indirect block holds $4096 / 4 = 1024$
   pointers when block numbers are 4 bytes, not 4096.
6. **Confusing hard and symbolic links.** A hard link is another name for the same inode; a
   symbolic link is a separate file containing a path, which can dangle.
:::

:::quiz Quick check
- q: "A file has two hard links, `a` and `b`. A process has the file open through `a`. Another process runs `rm a` and `rm b`. When are the file's data blocks freed?"
  options: ["After `rm a`", "After `rm b`", "When the process that has it open closes it (after both `rm`s)", "Never, until the disk is reformatted"]
  answer: C
  solution: |
    1. `rm a` drops the link count from 2 to 1: the file still has a name (A is wrong).
    2. `rm b` drops it to 0, but a process still has the file open, so the kernel keeps it (B is wrong).
    3. When the last open descriptor is closed, the count of links and opens is zero and the inode and blocks are freed: **C**.
    4. D is wrong: freed blocks return to the bitmap and will be reused.
- q: "With 4 KiB blocks, 4-byte block pointers, 12 direct pointers and one single-indirect pointer (no double), what is the largest file?"
  options: ["`48 KiB`", "`4 MiB`", "`4144 KiB` (just over 4 MiB)", "`4 GiB`"]
  answer: C
  solution: |
    1. Direct: $12 \times 4$ KiB = 48 KiB.
    2. The indirect block holds $4096/4 = 1024$ pointers: $1024 \times 4$ KiB = 4096 KiB.
    3. Total $48 + 4096 = 4144$ KiB: **C**.
    4. A ignores the indirect block; B ignores the direct blocks; D would need a double-indirect block.
- q: "Which of these are stored in a file's inode? Select all that apply."
  type: multi
  options: ["The file's size", "The file's name", "The link count", "Pointers to the data blocks", "The current read offset of an open file"]
  answer: [A, C, D]
  solution: |
    1. Size (A), link count (C) and block pointers (D) are inode fields.
    2. The name (B) is in the directory entry, which is why one inode can have several names.
    3. The offset (E) belongs to an open file table entry in kernel memory, because two processes can read the same file at different positions.
    4. So **A, C and D**.
- q: "With nothing cached, how many disk reads does opening `/a/b/c` (read-only) need, if each directory fits in one block?"
  options: ["`3`", "`4`", "`6`", "`7`"]
  answer: D
  solution: |
    1. Root: read its inode and its data (2 reads), finding `a`.
    2. `a`: inode and data (2 more), finding `b`. `b`: inode and data (2 more), finding `c`.
    3. Finally read `c`'s inode (1): total $2 + 2 + 2 + 1 = 7$, **D**.
    4. A counts only the names; B counts only inodes; C forgets the final inode.
:::

## Exercises

:::exercise [easy] Find the inode
Write `inode_location(inum, inode_start, inode_size, block_size)` returning
`(block, offset)`: the disk block holding the inode and the byte offset within that block.

```python starter
def inode_location(inum, inode_start, inode_size, block_size):
    # your code here
    pass
```

```python tests
assert inode_location(32, 3, 256, 4096) == (5, 0)
assert inode_location(0, 3, 256, 4096) == (3, 0)
assert inode_location(17, 3, 256, 4096) == (4, 256)
assert inode_location(79, 3, 256, 4096) == (7, 3840), "the last inode of our 80"
assert inode_location(5, 10, 128, 1024) == (10, 640)
```

:::solution
```python
def inode_location(inum, inode_start, inode_size, block_size):
    pos = inum * inode_size                   # byte position within the inode table
    return (inode_start + pos // block_size, pos % block_size)
```
Because every inode has the same size and the table is contiguous, an inode number is really
an **index into an array** on disk. Finding inode 79 costs exactly the same as finding inode
0: one computation and one block read. This is why the inode number, not the name, is the
file's true identity.
:::
:::

:::exercise [easy] Maximum file size
Write `max_file_size(direct, block_size, ptr_size, levels)` returning the largest file in
bytes. `levels` lists the indirect pointers in the inode: `[1]` is one single-indirect
pointer, `[1, 2]` adds a double-indirect one, `[1, 1, 2]` would be two single and one double.

```python starter
def max_file_size(direct, block_size, ptr_size, levels):
    # your code here
    pass
```

```python tests
KiB = 1024
assert max_file_size(12, 4096, 4, []) == 48 * KiB
assert max_file_size(12, 4096, 4, [1]) == 4144 * KiB
assert max_file_size(12, 4096, 4, [1, 2, 3]) == (12 + 1024 + 1024**2 + 1024**3) * 4096
assert max_file_size(10, 1024, 4, [1, 2]) == (10 + 256 + 256**2) * 1024
assert max_file_size(12, 4096, 8, [1]) == (12 + 512) * 4096, "8-byte pointers halve the fan-out"
```

:::solution
```python
def max_file_size(direct, block_size, ptr_size, levels):
    fan_out = block_size // ptr_size
    blocks = direct + sum(fan_out ** level for level in levels)
    return blocks * block_size
```
A pointer at level $k$ reaches $(\text{block}/\text{ptr})^k$ data blocks: one block of
pointers at level 1, a block of pointers to blocks of pointers at level 2, and so on. Note
how much the block size matters: 1 KiB blocks with 4-byte pointers give a fan-out of only 256,
so the same inode reaches far less.
:::
:::

:::exercise [medium] Which block holds byte N?
An inode is a dict with `"direct"` (a list of 12 block numbers) and `"indirect"` (the block
number of the indirect block). `disk` maps a block number to its contents; an indirect block
is a list of block numbers. Write `block_of(offset, inode, disk, block_size)` returning
`(block_number, extra_reads)`: the disk block holding byte `offset` of the file, and how many
pointer blocks had to be read to find it (0 for a direct pointer, 1 via the indirect block).

```python starter
def block_of(offset, inode, disk, block_size):
    # your code here
    pass
```

```python tests
inode = {"direct": list(range(100, 112)), "indirect": 500}
disk = {500: list(range(1000, 1000 + 1024))}
assert block_of(0, inode, disk, 4096) == (100, 0)
assert block_of(4095, inode, disk, 4096) == (100, 0)
assert block_of(4096, inode, disk, 4096) == (101, 0)
assert block_of(12 * 4096 - 1, inode, disk, 4096) == (111, 0), "last direct byte"
assert block_of(12 * 4096, inode, disk, 4096) == (1000, 1), "first indirect byte"
assert block_of(20 * 4096 + 7, inode, disk, 4096) == (1008, 1)
```

:::hint
First turn the byte offset into a **logical block number** `offset // block_size` (block 0
of the file, block 1, ...). If that is below 12 it is a direct pointer; otherwise subtract 12
and index the indirect block.
:::

:::solution
```python
def block_of(offset, inode, disk, block_size):
    logical = offset // block_size
    if logical < len(inode["direct"]):
        return (inode["direct"][logical], 0)
    pointers = disk[inode["indirect"]]          # one extra read
    return (pointers[logical - len(inode["direct"])], 1)
```
There are two levels of numbering: the **logical** block number (position within the file)
and the **physical** block number (position on the disk). The inode is the map between them,
just as the page table maps virtual pages to physical frames in lesson 6, and the indirect
block plays the role of a second-level page table.
:::
:::

:::exercise [medium] Path lookup with an I/O count
Disk contents are given as `inodes` (inode number to a dict with `"type"` and, for
directories, `"entries"`: a dict of name to inode number). Write `lookup(path, inodes)`
returning `(inum, reads)`, where `reads` counts the simulated disk reads: one for each inode
read and one for each directory's data block read. Start at root inode 2 (the root inode
itself must be read). Return `(None, reads)` if a component is missing or a non-directory
appears in the middle of the path.

```python starter
def lookup(path, inodes):
    # your code here
    pass
```

```python tests
inodes = {2: {"type": "dir", "entries": {"foo": 11, "etc": 12}},
          11: {"type": "dir", "entries": {"bar": 13}},
          12: {"type": "dir", "entries": {}},
          13: {"type": "file"}}
assert lookup("/foo/bar", inodes) == (13, 5)
assert lookup("/", inodes) == (2, 1), "just the root inode"
assert lookup("/foo", inodes) == (11, 3)
assert lookup("/etc/passwd", inodes) == (None, 4), "read etc's data, name not there"
assert lookup("/foo/bar/baz", inodes) == (None, 5), "bar is a file, not a directory"
```

:::hint
Count 1 for reading the root inode. Then, for each name: if the current inode is not a
directory, fail; count 1 for reading its data block; if the name is missing, fail; move to
the named inode and count 1 for reading it.
:::

:::solution
```python
def lookup(path, inodes):
    inum, reads = 2, 1                        # read the root inode
    for name in [p for p in path.split("/") if p]:
        node = inodes[inum]
        if node["type"] != "dir":
            return (None, reads)
        reads += 1                            # read the directory's data block
        if name not in node["entries"]:
            return (None, reads)
        inum = node["entries"][name]
        reads += 1                            # read the next inode
    return (inum, reads)
```
Two reads per path component plus one for the root: the `/foo/bar` result matches the worked
example. This is why the kernel keeps a **directory entry cache** (the dentry cache on Linux)
of recent name-to-inode lookups: a hot path like `/usr/lib` is then resolved with no I/O.
:::
:::

:::exercise [hard] Links and unlinks with an open count
Extend the idea of the toy file system's link counting to the full Unix rule. Write a class
`Files` with methods `create(name)`, `link(old, new)`, `unlink(name)`, `open(name)` (returns
the inode number), `close(inum)` and `exists(inum)`. Names live in one flat directory; inode
numbers are allocated from 1 upwards (never reused, to keep it simple). An inode is freed only
when its link count **and** its count of open descriptors are both 0. `unlink` or `link` of a
missing name raises `FileNotFoundError`; creating or linking to an existing name raises
`FileExistsError`.

```python starter
class Files:
    def __init__(self):
        # your code here
        pass
```

```python tests
f = Files()
a = f.create("a")
f.link("a", "b")
f.unlink("a")
assert f.exists(a), "still named b"
fd = f.open("b")
f.unlink("b")
assert f.exists(a), "no names left, but it is still open"
f.close(fd)
assert not f.exists(a), "last close frees it"
c = f.create("c")
assert c != a and f.exists(c)
try:
    f.create("c"); assert False, "should raise FileExistsError"
except FileExistsError:
    pass
try:
    f.unlink("zzz"); assert False, "should raise FileNotFoundError"
except FileNotFoundError:
    pass
x, y = f.open("c"), f.open("c")
f.unlink("c")
f.close(x)
assert f.exists(c), "one descriptor still open"
f.close(y)
assert not f.exists(c)
```

:::hint
Keep `names` (name to inode number), `links` and `opens` (inode number to counts). Write a
helper `_maybe_free(inum)` that deletes the inode's records when both counts are 0, and call
it from `unlink` and `close`.
:::

:::solution
```python
class Files:
    def __init__(self):
        self.names, self.links, self.opens = {}, {}, {}
        self.next_inum = 1

    def create(self, name):
        if name in self.names:
            raise FileExistsError(name)
        inum = self.next_inum
        self.next_inum += 1
        self.names[name] = inum
        self.links[inum], self.opens[inum] = 1, 0
        return inum

    def link(self, old, new):
        if old not in self.names:
            raise FileNotFoundError(old)
        if new in self.names:
            raise FileExistsError(new)
        inum = self.names[old]
        self.names[new] = inum
        self.links[inum] += 1

    def unlink(self, name):
        if name not in self.names:
            raise FileNotFoundError(name)
        inum = self.names.pop(name)
        self.links[inum] -= 1
        self._maybe_free(inum)

    def open(self, name):
        if name not in self.names:
            raise FileNotFoundError(name)
        inum = self.names[name]
        self.opens[inum] += 1
        return inum

    def close(self, inum):
        self.opens[inum] -= 1
        self._maybe_free(inum)

    def exists(self, inum):
        return inum in self.links

    def _maybe_free(self, inum):
        if self.links[inum] == 0 and self.opens[inum] == 0:
            del self.links[inum], self.opens[inum]
```
Unix programs rely on this rule. A program can create a temporary file, open it, and
immediately unlink it: the file has no name, so nobody else can find it, and it disappears
automatically when the program exits, even if it crashes. It is also why deleting a huge log
file that a server still has open does not free any disk space until the server closes it.
:::
:::

:::exercise [hard] Allocate contiguous blocks
File systems try to place a file's blocks next to each other, so it can be read in one long
sequential transfer and described by few extents. Write `allocate(bitmap, n)`: find the
**first run of `n` consecutive free blocks** (0 bits) and allocate it; if no such run
exists, allocate the `n` lowest-numbered free blocks instead; if fewer than `n` blocks are
free, raise `MemoryError` and change nothing. Set the chosen bits to 1 in place and return
the list of block numbers. Also write `extents(blocks)` that turns a sorted list of block
numbers into a list of `(start, length)` extents.

```python starter
def allocate(bitmap, n):
    # your code here
    pass

def extents(blocks):
    # your code here
    pass
```

```python tests
bm = [1, 0, 0, 1, 0, 0, 0, 1, 0, 0]
assert allocate(bm, 3) == [4, 5, 6] and bm == [1, 0, 0, 1, 1, 1, 1, 1, 0, 0]
assert allocate(bm, 2) == [1, 2]
assert allocate(bm, 2) == [8, 9] and bm == [1] * 10
bm = [1, 0, 1, 0, 1, 0, 1, 1]
assert allocate(bm, 3) == [1, 3, 5], "no run of 3: fall back to scattered blocks"
assert bm == [1] * 8
try:
    allocate(bm, 1); assert False, "should raise MemoryError"
except MemoryError:
    pass
bm = [0, 0, 1, 0]
try:
    allocate(bm, 4); assert False
except MemoryError:
    assert bm == [0, 0, 1, 0], "nothing changes on failure"
assert extents([4, 5, 6, 9, 10, 20]) == [(4, 3), (9, 2), (20, 1)]
assert extents([]) == []
assert extents([7]) == [(7, 1)]
```

:::hint
Scan once, keeping the start and length of the current run of zeros; stop when the length
reaches `n`. For `extents`, start a new extent whenever a block is not one more than the
previous block.
:::

:::solution
```python
def allocate(bitmap, n):
    free = [i for i, bit in enumerate(bitmap) if bit == 0]
    if len(free) < n:
        raise MemoryError("disk full")
    chosen = None
    run_start, run_len = 0, 0
    for i, bit in enumerate(bitmap):
        if bit == 0:
            if run_len == 0:
                run_start = i
            run_len += 1
            if run_len == n:
                chosen = list(range(run_start, run_start + n))
                break
        else:
            run_len = 0
    if chosen is None:
        chosen = free[:n]                       # fragmented: take the lowest free blocks
    for b in chosen:
        bitmap[b] = 1
    return chosen

def extents(blocks):
    result = []
    for b in blocks:
        if result and b == result[-1][0] + result[-1][1]:
            start, length = result[-1]
            result[-1] = (start, length + 1)    # extends the current run
        else:
            result.append((b, 1))
    return result
```
The second test is **fragmentation** in action: there are enough free blocks, but no run
long enough, so the file is scattered over three extents and reading it needs three seeks on
a hard disk. Real allocators work hard to avoid this: ext4 reserves space ahead of a growing
file and delays choosing blocks until data is actually flushed (**delayed allocation**), so
it knows how big the run must be.
:::
:::

:::summary
- A **file** is an array of bytes identified by an **inode number**; its **inode** holds size, owner, permissions, times, link count and block pointers, but **not** its name.
- A **directory** is a file of (name, inode number) entries. A **hard link** is another entry for the same inode; `unlink` removes a name, and the file is freed when the link count and open count reach 0. A **symbolic link** is a file holding a path.
- A simple file system lays out a **superblock**, an **inode bitmap**, a **data bitmap**, an **inode table** and a **data region**. An inode's location is computed from its number.
- The **multi-level index** (12 direct, then single, double and triple indirect pointers) reaches about 4 TiB with 4 KiB blocks, while small files need no extra reads; ext4 uses **extents** instead.
- Opening a path reads an inode and a directory block per component; creating and appending also update bitmaps and inodes. The **page cache** and **write buffering** hide most of this I/O, at the cost of losing recent writes in a crash unless the program calls `fsync`.
:::
