---
title: "The UNIX time-sharing system"
minutes: 110
objectives:
  - "Summarise the design of the 1974 UNIX paper: the file system, processes, the shell and pipes"
  - "Explain i-numbers, links and the separation of fork and exec, and model them in code"
  - "Reproduce in miniature why pipes speed up a chain of filters, and how much buffering matters"
  - "Critique UNIX's choices fifty years on, using later papers such as A fork() in the Road"
---

Open a terminal on a Linux server, a Mac or an Android phone's debugging shell and type
`ls | grep log | wc -l`. Three programs start, run at the same time, and pass data to each other
through the kernel without a single temporary file. The commands, the `|`, the idea that a
directory is a file of names, that a disk and a terminal are files too, that a new program is
started by copying a process and then replacing its code: all of it was described in an
eleven-page paper in 1974, about a system that ran on a minicomputer with 144 KiB of memory.
Almost every operating system you will use descends from it or was shaped by arguing with it.
Why did these ideas win, and which of them have aged badly? This lesson reads the paper the way
the previous lesson taught, rebuilds its central mechanisms in Python, and then puts it on trial
with a paper from 2019 that argues one of its most famous ideas should be retired.

## The paper and its context

Dennis M. Ritchie and Ken Thompson's *The UNIX Time-Sharing System* was presented at the fourth
SOSP in 1973 and published in Communications of the ACM in July 1974. It describes a system the
two had built, with a few colleagues, after their organisation withdrew from **Multics**, an
ambitious time-sharing system begun in the mid-1960s (described in F. J. Corbató and V. A.
Vyssotsky's *Introduction and Overview of the Multics System*, AFIPS Fall Joint Computer
Conference, 1965). Multics had a single-level store, rings of protection and dynamic linking; it
was powerful and large. UNIX started in 1969 on a spare PDP-7, moved to the PDP-11, and in 1973 was
rewritten in the new language C, which made it one of the first operating systems written mostly
in a high-level language.

A first pass gives the five Cs:

| | |
|---|---|
| **Category** | a system description with a short statistics section; no comparative evaluation |
| **Context** | Multics and earlier time-sharing systems; small, cheap minicomputers |
| **Correctness** | the claims are about simplicity and usefulness, backed by the system being in daily use |
| **Contributions** | a hierarchical file system with devices as files; processes created by `fork` and programs started by `exec`; a shell that is an ordinary user program; pipes |
| **Clarity** | exceptionally clear and short; it is still assigned reading because it can be read in an hour |

The claim card is unusual, because the claim is aesthetic as much as technical: *a small set of
general mechanisms, carefully chosen, gives a more powerful and convenient system than a large set
of special-purpose ones.* The evidence is the system itself and the community using it. As a
reader in this seminar, your job is to identify each general mechanism, understand what it
replaced, and ask which of its assumptions still hold.

## The file system: one tree of names and i-numbers

UNIX has three kinds of file. An **ordinary file** is a sequence of bytes with no structure
imposed by the system; records, lines and formats are the programs' business. A **directory**
is a file that maps names to files. A **special file** stands for a device: writing to
`/dev/tty` writes to a terminal. Devices therefore use the same names, the same protection and
the same `read` and `write` calls as files, so a program that copies files can copy to a tape
without knowing it.

The key implementation idea is the **i-number**. Each file is described by an **i-node** (index
node) holding its owner, protection bits, size, the addresses of its data blocks, and a **link
count**; the i-node is identified by its number. A directory entry is just a pair (name,
i-number). So the *name* of a file is not part of the file at all. That has three consequences:

1. **Links.** Several directory entries, in different directories, may name the same i-number.
   Each is a **link**; none is the "real" name. The link count says how many there are.
2. **Deletion is unlinking.** The `unlink` call removes a name. The file's storage is freed only
   when its link count reaches zero *and* no process still has it open; a program can unlink a
   temporary file right after opening it, and the space comes back automatically when it exits.
3. **One tree.** Every directory has entries `.` (itself) and `..` (its parent), so paths can be
   relative. Users may not make links to directories, which keeps the graph a tree apart from
   those two entries. The `mount` call grafts the tree on another disk onto a directory, so there
   is one name space however many disks there are; links cannot cross from one disk to another,
   because an i-number means nothing on a different disk.

The model below implements these rules: directories as dictionaries from names to i-numbers, and
an i-node table with link counts and open counts.

```python run
class MiniFS:
    def __init__(self):
        self.inodes = {}                     # inum -> dict(kind, nlink, nopen, data)
        self.next = 1
        self.root = self._alloc("dir")
        d = self.inodes[self.root]["data"]
        d["."] = d[".."] = self.root
        self.inodes[self.root]["nlink"] = 2  # "." and ".." of the root

    def _alloc(self, kind):
        inum, self.next = self.next, self.next + 1
        self.inodes[inum] = {"kind": kind, "nlink": 0, "nopen": 0,
                             "data": {} if kind == "dir" else ""}
        return inum

    def lookup(self, path):
        inum = self.root
        for part in [p for p in path.split("/") if p]:
            inum = self.inodes[inum]["data"][part]
        return inum

    def _parent(self, path):
        head, _, name = path.rstrip("/").rpartition("/")
        return self.lookup(head or "/"), name

    def mkdir(self, path):
        parent, name = self._parent(path)
        inum = self._alloc("dir")
        self.inodes[inum]["data"].update({".": inum, "..": parent})
        self.inodes[parent]["data"][name] = inum
        self.inodes[inum]["nlink"] = 2       # the parent's entry and its own "."
        self.inodes[parent]["nlink"] += 1    # the child's ".."
        return inum

    def create(self, path, text=""):
        parent, name = self._parent(path)
        inum = self._alloc("file")
        self.inodes[inum]["data"] = text
        self.inodes[parent]["data"][name] = inum
        self.inodes[inum]["nlink"] = 1
        return inum

    def link(self, old, new):
        inum = self.lookup(old)
        assert self.inodes[inum]["kind"] == "file", "no links to directories"
        parent, name = self._parent(new)
        self.inodes[parent]["data"][name] = inum
        self.inodes[inum]["nlink"] += 1

    def unlink(self, path):
        parent, name = self._parent(path)
        inum = self.inodes[parent]["data"].pop(name)
        self.inodes[inum]["nlink"] -= 1
        self._maybe_free(inum)

    def open(self, path):
        inum = self.lookup(path)
        self.inodes[inum]["nopen"] += 1
        return inum

    def close(self, inum):
        self.inodes[inum]["nopen"] -= 1
        self._maybe_free(inum)

    def _maybe_free(self, inum):
        ino = self.inodes[inum]
        if ino["nlink"] == 0 and ino["nopen"] == 0:
            del self.inodes[inum]
            print(f"   i-node {inum} freed")

fs = MiniFS()
fs.mkdir("/usr"); fs.mkdir("/usr/ken"); fs.mkdir("/usr/dmr")
paper = fs.create("/usr/ken/paper", "The UNIX Time-Sharing System")
fs.link("/usr/ken/paper", "/usr/dmr/draft")
print("i-number of both names:", fs.lookup("/usr/ken/paper"), fs.lookup("/usr/dmr/draft"))
print("link count:", fs.inodes[paper]["nlink"])
print("link count of /usr (2 + subdirectories):", fs.inodes[fs.lookup("/usr")]["nlink"])

f = fs.open("/usr/dmr/draft")
print("unlink both names while the file is open...")
fs.unlink("/usr/ken/paper"); fs.unlink("/usr/dmr/draft")
print("   still readable through the open file:", repr(fs.inodes[f]["data"]))
print("close it:")
fs.close(f)
print("path '..' from /usr/ken leads to:", fs.inodes[fs.lookup("/usr/ken/..")]["kind"],
      fs.lookup("/usr/ken/..") == fs.lookup("/usr"))
```

Notice how little code the rules need, and how many features fall out of them: aliases, safe
temporary files, relative paths and a single name space. That economy is the paper's argument.

## Processes: fork, exec and a shell that is just a program

A **process** in UNIX is the execution of an **image**: the program's code, its data and stack,
and its open files and current directory. Three calls manage processes:

* `fork()` creates a new process that is an exact copy of the caller. Both continue from the same
  point; `fork` returns the child's process ID in the parent and 0 in the child.
* `exec(file, args)` replaces the image of the calling process with a new program. Open files and
  the current directory survive.
* `wait()` suspends the parent until a child terminates; `exit(status)` terminates.

Separating creation (`fork`) from loading (`exec`) looks wasteful: why copy a process only to throw
the copy away? The paper's answer is the **shell**. Between `fork` and `exec` the child is running
*shell code*, so it can rearrange its own open files before the new program starts. To run
`ls > out`, the shell forks; the child closes file descriptor 1 (standard output), opens `out`,
which gets the lowest free descriptor, 1, and then `exec`s `ls`. The program `ls` never knows that
its output was redirected. No system call needs a "redirect output" parameter, because the shell
can do any setup in ordinary code. And because the shell is an ordinary program, not part of the
kernel, users could write their own.

```text
shell                         child (still running shell code)          ls
  |  fork() ------------------> |
  |                             | close(1)
  |                             | open("out")      -> fd 1
  |  wait()                     | exec("ls")  ----------------------> writes to fd 1 = out
  |  <-------------------------------------------------------------- exit(0)
```

:::example Why `cd` cannot be a program
**Problem.** Almost every command in UNIX is a separate program found in a directory such as
`/bin`. Explain, from the process model, why changing directory (`cd`) must be built into the shell.

**Plan.** Follow what would happen if `/bin/cd` existed and the shell ran it like any other
command.

**Solution.**

1. The shell forks a child, and the child `exec`s `/bin/cd dir`.
2. `/bin/cd` calls `chdir(dir)`. The current directory is part of the *calling process's* state,
   so the child's current directory changes.
3. The child exits. The shell's own current directory, a separate copy made at `fork`, is
   untouched.
4. So `cd` must be executed by the shell process itself: it is a **built-in** command.

**Check.** The same reasoning explains why setting a shell variable, `exit`, and `umask` are
built-ins, and why `export`ed environment variables reach children but changes in children never
come back. A child inherits copies of its parent's state; it can never change the parent's.
:::

## Pipes and filters

A **pipe** is a kernel buffer with a read end and a write end, created by `pipe()`; it looks to
both programs like an ordinary file. Pipes were added in 1973 at the urging of Doug McIlroy, who had
long argued that programs should be connected "like a garden hose". With pipes, the shell can run
`ls | pr -2 | lpr` by creating two pipes, forking three children and redirecting each child's
standard input and output to the right ends before `exec`. A program written to read standard input
and write standard output, transforming one into the other, is a **filter**; a chain of them is a
**pipeline**. The **UNIX philosophy** that grew from this, later summarised by McIlroy, is to write
programs that do one thing well and work together through text streams.

The paper's claim for pipes is practical: no temporary files to name and clean up, and the stages
run **concurrently**. The pipe's buffer is bounded; a writer that fills it is suspended until the
reader catches up, and a reader of an empty pipe waits for data. That makes pipes flow-controlled
automatically.

How much does concurrency buy, and does the size of the buffer matter? Here is a miniature. Three
filters each take on average 1 ms per chunk of data, but their times vary (an exponential
distribution, as if some chunks need more work). With temporary files, each filter runs to
completion before the next starts. With pipes they overlap, and a buffer of `B` chunks lets a fast
stage run ahead of a slow one.

```python run
import random

def run_pipeline(times, B):
    """times[i][j]: time stage i spends on chunk j. B: buffer slots between stages.
    Returns when the last stage finishes the last chunk."""
    k, n = len(times), len(times[0])
    S = [[0.0] * n for _ in range(k)]   # when stage i starts chunk j
    D = [[0.0] * n for _ in range(k)]   # when stage i puts chunk j into the next buffer
    for j in range(n):
        for i in range(k):
            ready_input = D[i - 1][j] if i > 0 else 0.0
            ready_self = D[i][j - 1] if j > 0 else 0.0
            S[i][j] = max(ready_input, ready_self)
            finish = S[i][j] + times[i][j]
            if i < k - 1 and j - B >= 0:
                finish = max(finish, S[i + 1][j - B])   # blocked: the buffer is full
            D[i][j] = finish
    return D[-1][-1]

random.seed(2)
n = 2000
times = [[random.expovariate(1.0) for _ in range(n)] for _ in range(3)]
seq = sum(sum(row) for row in times)
print(f"temporary files, one filter after another: {seq:8.0f} ms")
for B in [1, 2, 4, 16, 64]:
    t = run_pipeline(times, B)
    print(f"pipes with {B:>2}-chunk buffers: {t:8.0f} ms   speed-up {seq / t:4.2f}x")
```

Two results appear. First, overlapping three equal stages approaches a 3x speed-up: a pipeline runs
at the speed of its slowest stage, not the sum of all of them. Second, with variable work per
chunk, a one-chunk buffer loses a third of that gain, because a stage that is briefly slow blocks
the stage before it and starves the stage after it. Buffers absorb the bursts. That is why pipe
buffers were never one byte, and why later systems made them larger: Linux's default pipe buffer is
64 KiB.

:::example How long does a pipeline take?
**Problem.** `sort` is not a filter in the streaming sense: it cannot output its first line until
it has read its last. In `cat big | sort | uniq`, each of the three stages would take 10 seconds on
its own if run alone. Estimate the pipeline's running time and explain the result.

**Plan.** A streaming stage can overlap with its neighbours; a stage that must see all its input
first cannot.

**Solution.**

1. `cat` streams into `sort`; `sort` reads while `cat` produces, so the first 10 seconds overlap,
   apart from `sort`'s own work, which (for this estimate) is mostly done while reading.
2. `sort` produces no output until its input ends, so `uniq` cannot start working until about 10 s.
3. `uniq` then streams `sort`'s output, overlapping with `sort`'s output phase.
4. Total: roughly 20 seconds rather than the 30 of running them one after another, and rather
   than the 10 of a perfect pipeline.

**Check.** A **pipeline breaker** like `sort` splits the pipeline into phases that cannot overlap.
Query planners in databases use exactly this idea: operators such as hash-join build sides and sorts
are pipeline breakers, and the plan is scheduled as a sequence of pipelined segments between them.
:::

## Fifty years on: a critique

A critique of a 1974 paper should ask which assumptions still hold. Here is one, in the format of
lesson 1.

**What lasted.** The byte-stream file and the hierarchical name space are universal. File
descriptors as small integers that index a per-process table, inherited across `fork` and `exec`,
are still the interface of every Unix-like kernel. The shell as a user program, pipes and filters,
and writing the system in a portable high-level language all became standard. The paper's broader
lesson, that a few orthogonal mechanisms beat many special ones, is now a design principle.

**What strained.** *Everything is a file* stopped at the edges: networking arrived later with
sockets, which need calls (`connect`, `accept`, `setsockopt`) that are not `read` and `write`; and
devices grew a catch-all `ioctl` call that is the opposite of a uniform interface. Plan 9, a later
system by several of the same people (Rob Pike and colleagues, *Plan 9 from Bell Labs*, Computing
Systems, 1995), pushed the file idea much further: network connections, windows and processes all
appear as files in per-process name spaces, an idea that returned in Linux's namespaces and
`/proc`. The protection model, one owner and a few permission bits plus a **set-user-ID** bit that
lets a program run with its owner's rights (Ritchie patented the idea), proved too coarse for
modern needs, leading to capabilities, access-control lists and sandboxes.

**What is now contested: `fork`.** Andrew Baumann, Jonathan Appavoo, Orran Krieger and Timothy
Roscoe's *A fork() in the Road* (HotOS 2019) argues that `fork` was a clever hack for a small
machine and has become a liability:

* It **does not compose**: in a multi-threaded process the child gets only the calling thread, so
  locks held by other threads stay locked forever in the child; buffered output can be flushed twice.
* It is **insecure by default**: the child inherits everything, including secrets and open files,
  unless each is explicitly closed, and it shares the parent's address-space layout, which weakens
  address randomisation.
* It is **slow for big processes**: even with copy-on-write, the kernel must copy the page tables
  and mark every page read-only, so the cost grows with the parent's memory size, and a later write
  by either process triggers a copy.
* It **forces overcommit**: the kernel cannot know whether the child will touch its copy, so it
  either reserves memory for a full copy or promises memory it may not have.

Their alternative is a `spawn`-style call (such as `posix_spawn`) that creates a process and loads
a program in one step, with explicit lists of what to inherit. Here is a miniature of the
performance argument, with illustrative constants (the *shape* is the point, not the values): `fork`
pays per page-table entry; `spawn` pays only for the new, small program.

```python run
PAGE = 4096
BASE_FORK_US = 30         # fixed cost of creating a process (illustrative)
PER_PTE_NS = 25           # copying one page-table entry and marking it read-only (illustrative)
EXEC_US = 150             # loading a small program (illustrative)

def fork_exec_us(parent_bytes, page=PAGE):
    ptes = parent_bytes // page
    return BASE_FORK_US + ptes * PER_PTE_NS / 1000 + EXEC_US

def spawn_us(parent_bytes):
    return BASE_FORK_US + EXEC_US          # never copies the parent's mappings

print(f"{'parent size':>12} {'fork+exec':>12} {'spawn':>9} {'fork+exec, 2 MiB pages':>24}")
for mib in [1, 16, 256, 1024, 8192, 65536]:
    b = mib * 2**20
    print(f"{mib:>8} MiB {fork_exec_us(b):>10.0f}us {spawn_us(b):>7.0f}us "
          f"{fork_exec_us(b, page=2 * 2**20):>22.0f}us")
```

For a small shell, the difference is invisible, which is why `fork` seemed free in 1974. For a
64 GiB database or language runtime that launches a helper program, `fork` costs hundreds of
milliseconds in this model and grows linearly, while `spawn` stays flat. Large pages hide the effect by shrinking
the page tables, at other costs. The HotOS paper reports measurements on a real Linux machine with
this shape; reproducing that figure is a good project.

**Verdict.** The UNIX paper's mechanisms were right for its assumptions (small memories, single
threads, trusted users, a few devices), and the *style* of design has outlived the assumptions. The
lesson for reading any classic paper is the same: credit the insight, then check the assumptions one
by one against today's machines.

:::warning Common mistakes
1. **Thinking a file has a name.** The name belongs to a directory entry; a file (i-node) may have
   several names or none. `rm` removes a name, not necessarily a file.
2. **Expecting `unlink` to free space immediately.** If any process has the file open, the space
   stays in use until the last close. A disk that is "full" after deleting a huge log file usually has
   a process still writing to it.
3. **Leaving pipe ends open.** A reader sees end-of-file only when *every* write end is closed,
   including copies inherited by other children and the one the shell itself holds. A forgotten write
   end makes a pipeline hang forever.
4. **Assuming `fork` copies memory.** Modern kernels share pages copy-on-write; what `fork` copies
   is page tables and kernel state, which is still proportional to the address-space size.
5. **Reading old numbers as if they were new.** The paper's statistics describe a PDP-11 with
   kilobytes of memory. Judge the design by its assumptions, and say which have changed.
:::

:::quiz Quick check
- q: "A file has link count 2 and is open in one process. Both names are unlinked. What happens?"
  options: ["The space is freed at once", "The space is freed when the process closes the file (or exits)", "The second unlink fails", "The file becomes a directory entry with no name and is kept forever"]
  answer: B
  solution: |
    1. Each `unlink` lowers the link count: 2, then 1, then 0.
    2. Storage is freed only when the link count is zero **and** no process has the file open.
    3. The open file keeps it alive until it is closed or the process exits: **B**.
    4. A ignores the open count; C is wrong because unlinking a name is always allowed with write permission on the directory; D is wrong because the last close frees it.
- q: "Why does the shell redirect output between `fork` and `exec`, rather than asking the kernel to start a program with redirected output?"
  options: ["Because `exec` cannot accept arguments", "Because the child runs shell code before `exec`, so ordinary calls like `close` and `open` can arrange its files, and open files survive `exec`", "Because only the kernel may open files", "Because redirection must happen after the program starts"]
  answer: B
  solution: |
    1. After `fork`, the child is still running the shell's code.
    2. It can close descriptor 1 and open the target file, which takes descriptor 1.
    3. `exec` keeps open files, so the new program writes to the redirected descriptor without knowing it: **B**.
    4. A is false (exec takes arguments). C is false (any process can open files). D is backwards: it must happen before the program runs.
- q: "Which of these are arguments made in A fork() in the Road against fork? Select all that apply."
  type: multi
  options: ["Its cost grows with the parent's address-space size", "It interacts badly with multiple threads", "It cannot be used to start a shell", "By default the child inherits everything, which is insecure"]
  answer: [A, B, D]
  solution: |
    1. A: page tables must be copied and pages marked copy-on-write, so the cost grows with memory size.
    2. B: only the calling thread is copied, leaving other threads' locks held forever in the child.
    3. D: inheritance is opt-out, so secrets and file descriptors leak unless explicitly closed.
    4. C is false: shells use fork every day; the paper argues it is a poor default, not unusable.
- q: "Three streaming filters each take 1 ms per chunk on average, with highly variable times. Compared with running them one after another using temporary files, a pipeline with tiny one-chunk buffers is:"
  options: ["exactly 3 times faster", "somewhat faster, but noticeably less than 3 times, and larger buffers help", "slower, because of context switches", "the same speed"]
  answer: B
  solution: |
    1. Overlapping three equal stages can at best divide the time by 3.
    2. With variable times, a slow chunk in one stage blocks the stage before it when the buffer is full and starves the stage after it.
    3. Larger buffers absorb these bursts and approach the 3x limit, as the lesson's simulation shows: **B**.
:::

## Exercises

:::exercise [easy] Directory link counts
A directory tree is given as nested dictionaries: a key whose value is a dict is a subdirectory, and
a key whose value is `None` is an ordinary file. Write `link_counts(tree)` returning a dict from each
directory's path (`"/"` for the root, `"/a"`, `"/a/b"`, ...) to its link count in a traditional UNIX
file system.

```python starter
def link_counts(tree, path="/"):
    pass
```

```python tests
t = {"usr": {"ken": {}, "dmr": {"src": {}}}, "etc": {}, "motd": None}
c = link_counts(t)
assert c["/"] == 4, c["/"]            # ".", "..", plus usr/.. and etc/..
assert c["/usr"] == 4, c["/usr"]
assert c["/usr/ken"] == 2
assert c["/usr/dmr"] == 3
assert c["/etc"] == 2
assert "/motd" not in c, "files are not directories"
assert link_counts({}) == {"/": 2}
```

:::solution
```python
def link_counts(tree, path="/"):
    subdirs = [name for name, v in tree.items() if isinstance(v, dict)]
    result = {path: 2 + len(subdirs)}
    for name in subdirs:
        child = (path.rstrip("/") + "/" + name)
        result.update(link_counts(tree[name], child))
    return result
```
A directory is named by its parent's entry (or, for the root, by its own `..`) and by its own `.`:
that is the 2. Each subdirectory's `..` entry is one more link to it. So the link count is
2 + (number of subdirectories), and old tools used `nlink - 2` to count subdirectories without
reading the directory. Files contribute nothing, because they have no `..`.
:::
:::

:::exercise [easy] Resolve a path
Directories are given as `dirs`, a dict from i-number to a dict of `{name: i-number}`; every
directory has `"."` and `".."`; i-numbers not in `dirs` are ordinary files. Write
`resolve(dirs, path, cwd=1)` returning the i-number for `path`. Absolute paths start at i-number 1;
relative paths start at `cwd`. Raise `FileNotFoundError` for a missing name and
`NotADirectoryError` when a path tries to go *through* a file.

```python starter
def resolve(dirs, path, cwd=1):
    pass
```

```python tests
dirs = {
    1: {".": 1, "..": 1, "usr": 2, "etc": 3},
    2: {".": 2, "..": 1, "ken": 4},
    3: {".": 3, "..": 1, "passwd": 10},
    4: {".": 4, "..": 2, "notes": 11},
}
assert resolve(dirs, "/") == 1
assert resolve(dirs, "/usr/ken/notes") == 11
assert resolve(dirs, "../../etc/passwd", cwd=4) == 10
assert resolve(dirs, "notes", cwd=4) == 11
assert resolve(dirs, "/..//usr/./ken/") == 4
try:
    resolve(dirs, "/usr/bob"); raise AssertionError("expected FileNotFoundError")
except FileNotFoundError:
    pass
try:
    resolve(dirs, "/etc/passwd/x"); raise AssertionError("expected NotADirectoryError")
except NotADirectoryError:
    pass
```

:::solution
```python
def resolve(dirs, path, cwd=1):
    inum = 1 if path.startswith("/") else cwd
    for part in path.split("/"):
        if part == "":
            continue                        # leading, trailing or doubled slashes
        if inum not in dirs:
            raise NotADirectoryError(part)
        if part not in dirs[inum]:
            raise FileNotFoundError(part)
        inum = dirs[inum][part]
    return inum
```
This is the loop the kernel's `namei` runs: start at the root or the current directory, and for each
component look the name up in the current directory to get the next i-number. `.` and `..` need no
special case because they are real entries, and the root's `..` points to itself, so `/..` is `/`.
Empty components come from repeated or trailing slashes and are skipped.
:::
:::

:::exercise [medium] Unlink while open
Write a class `Files` with methods `create(name)` (returns a new i-number), `link(old, new)`,
`unlink(name)`, `open(name)` (returns the i-number), `close(inum)`, and an attribute `freed`, a list
of i-numbers in the order they were freed. Names live in a single flat directory. An i-node is freed
exactly when its link count and its open count are both zero.

```python starter
class Files:
    def __init__(self):
        self.freed = []

    def create(self, name):
        pass

    def link(self, old, new):
        pass

    def unlink(self, name):
        pass

    def open(self, name):
        pass

    def close(self, inum):
        pass
```

```python tests
f = Files()
a = f.create("a")
f.link("a", "b")
f.unlink("a")
assert f.freed == [], "one name is left"
f.unlink("b")
assert f.freed == [a]
t = f.create("tmp")
fd = f.open("tmp")
f.unlink("tmp")
assert t not in f.freed, "still open"
try:
    f.open("tmp"); raise AssertionError("tmp has no name any more")
except KeyError:
    pass
f.close(t)
assert f.freed == [a, t]
x = f.create("x"); f.open("x"); f.open("x"); f.unlink("x"); f.close(x)
assert x not in f.freed, "one open remains"
f.close(x)
assert f.freed[-1] == x
assert f.create("y") not in (a, t, x), "i-numbers are not reused in this model"
```

:::hint
Keep `self.names` (name to i-number) and `self.inodes` (i-number to a two-item list
`[nlink, nopen]`). Write one helper that checks both counts and frees.
:::

:::solution
```python
class Files:
    def __init__(self):
        self.freed = []
        self.names = {}
        self.inodes = {}
        self.next = 1

    def create(self, name):
        inum, self.next = self.next, self.next + 1
        self.inodes[inum] = [1, 0]
        self.names[name] = inum
        return inum

    def link(self, old, new):
        inum = self.names[old]
        self.names[new] = inum
        self.inodes[inum][0] += 1

    def unlink(self, name):
        inum = self.names.pop(name)
        self.inodes[inum][0] -= 1
        self._check(inum)

    def open(self, name):
        inum = self.names[name]
        self.inodes[inum][1] += 1
        return inum

    def close(self, inum):
        self.inodes[inum][1] -= 1
        self._check(inum)

    def _check(self, inum):
        nlink, nopen = self.inodes[inum]
        if nlink == 0 and nopen == 0:
            del self.inodes[inum]
            self.freed.append(inum)
```
Two independent reference counts protect an i-node: names in directories (on disk) and open files
(in memory). Freeing must be checked on *both* paths, after an unlink and after a close; forgetting
the check in `close` leaks every temporary file. A real kernel also has to handle a crash while an
unlinked file is open: on reboot such orphans must be found and freed, which is why ext4 keeps an
"orphan list".
:::
:::

:::exercise [medium] Timing a pipeline
`t[i][j]` is the time stage `i` needs for chunk `j`. With unbounded pipe buffers, stage `i` can start
chunk `j` once it has finished chunk `j - 1` and stage `i - 1` has finished chunk `j`. Write
`pipeline_time(t)` returning when the last stage finishes the last chunk, and `sequential_time(t)`
returning the time with temporary files (each stage processes all chunks before the next starts).

```python starter
def pipeline_time(t):
    pass

def sequential_time(t):
    pass
```

```python tests
t = [[1, 1, 1], [1, 1, 1]]
assert pipeline_time(t) == 4, pipeline_time(t)
assert sequential_time(t) == 6
slow_middle = [[1] * 5, [3] * 5, [1] * 5]
assert pipeline_time(slow_middle) == 1 + 5 * 3 + 1, pipeline_time(slow_middle)
assert pipeline_time([[2, 5, 1]]) == 8
uneven = [[3, 1], [1, 3]]
assert pipeline_time(uneven) == 7, pipeline_time(uneven)
```

:::hint
Fill a table `F[i][j]` of finish times: `F[i][j] = max(F[i-1][j], F[i][j-1]) + t[i][j]`, treating
missing neighbours as 0.
:::

:::solution
```python
def pipeline_time(t):
    k, n = len(t), len(t[0])
    F = [[0] * n for _ in range(k)]
    for i in range(k):
        for j in range(n):
            above = F[i - 1][j] if i > 0 else 0
            left = F[i][j - 1] if j > 0 else 0
            F[i][j] = max(above, left) + t[i][j]
    return F[-1][-1]

def sequential_time(t):
    return sum(sum(row) for row in t)
```
Each finish time is the later of "my input is ready" and "I am free", plus my own work. With equal
times, the result is the classic fill-then-stream formula: (number of stages + number of chunks - 1)
times the per-chunk time. With a slow middle stage, the pipeline runs at that stage's speed: 1 ms to
fill, 15 ms in the bottleneck, 1 ms to drain. The `uneven` case shows why the table is needed: neither
stage's total alone predicts the answer.
:::
:::

:::exercise [hard] Plumbing a pipeline
The starter models a kernel's per-process file descriptor tables. Write `run_pipeline(k, names)` that
the shell (process 0) uses to start one child per command, connected by pipes: child `i` reads from
the pipe written by child `i - 1` and writes to the pipe read by child `i + 1`; the first child keeps
the terminal as input and the last keeps it as output. Use only the kernel calls. When you return,
every child and the shell must have exactly descriptors 0, 1 and 2 open, and every pipe must have
exactly one reader and one writer. Return the list of child process IDs, in order.

```python starter
class Pipe:
    def __init__(self):
        self.readers = 0
        self.writers = 0

class Kernel:
    def __init__(self):
        tty = ("tty", None)
        self.procs = {0: {0: tty, 1: tty, 2: tty}}   # pid -> {fd: (object, end)}
        self.programs = {}
        self.pipes = []
        self.next_pid = 1

    def _count(self, entry, delta):
        obj, end = entry
        if isinstance(obj, Pipe):
            if end == "r":
                obj.readers += delta
            else:
                obj.writers += delta

    def _lowest_free(self, pid):
        fd = 0
        while fd in self.procs[pid]:
            fd += 1
        return fd

    def pipe(self, pid):
        p = Pipe()
        self.pipes.append(p)
        r = self._lowest_free(pid); self.procs[pid][r] = (p, "r"); p.readers += 1
        w = self._lowest_free(pid); self.procs[pid][w] = (p, "w"); p.writers += 1
        return r, w

    def fork(self, pid):
        child = self.next_pid; self.next_pid += 1
        self.procs[child] = dict(self.procs[pid])
        for entry in self.procs[child].values():
            self._count(entry, +1)
        return child

    def dup2(self, pid, old, new):
        if old == new:
            return
        if new in self.procs[pid]:
            self.close(pid, new)
        self.procs[pid][new] = self.procs[pid][old]
        self._count(self.procs[pid][new], +1)

    def close(self, pid, fd):
        self._count(self.procs[pid].pop(fd), -1)

    def exec(self, pid, name):
        self.programs[pid] = name


def run_pipeline(k, names):
    pass
```

```python tests
k = Kernel()
pids = run_pipeline(k, ["ls", "grep x", "wc -l"])
assert len(pids) == 3 and [k.programs[p] for p in pids] == ["ls", "grep x", "wc -l"]
assert sorted(k.procs[0]) == [0, 1, 2], f"the shell must close its pipe ends: {sorted(k.procs[0])}"
for p in pids:
    assert sorted(k.procs[p]) == [0, 1, 2], f"child {p} has extra descriptors {sorted(k.procs[p])}"
assert len(k.pipes) == 2
for pp in k.pipes:
    assert (pp.readers, pp.writers) == (1, 1), "each pipe needs exactly one reader and one writer"
assert k.procs[pids[0]][0][0] == "tty" and k.procs[pids[2]][1][0] == "tty"
assert k.procs[pids[0]][1] == (k.pipes[0], "w") and k.procs[pids[1]][0] == (k.pipes[0], "r")
assert k.procs[pids[1]][1] == (k.pipes[1], "w") and k.procs[pids[2]][0] == (k.pipes[1], "r")
k2 = Kernel()
one = run_pipeline(k2, ["date"])
assert k2.procs[one[0]][1][0] == "tty" and k2.pipes == []
```

:::hint
Loop over the commands, remembering the read end of the previous pipe. For every command except the
last, make a new pipe *before* forking. In the child: `dup2` the previous read end onto 0 and the new
write end onto 1, then close every descriptor above 2, then `exec`. In the shell, after the fork:
close the previous read end and the new write end; keep only the new read end for the next child.
:::

:::solution
The `Pipe` and `Kernel` classes are unchanged from the starter; they are repeated here so the
solution runs on its own.

```python
class Pipe:
    def __init__(self):
        self.readers = 0
        self.writers = 0

class Kernel:
    def __init__(self):
        tty = ("tty", None)
        self.procs = {0: {0: tty, 1: tty, 2: tty}}   # pid -> {fd: (object, end)}
        self.programs = {}
        self.pipes = []
        self.next_pid = 1

    def _count(self, entry, delta):
        obj, end = entry
        if isinstance(obj, Pipe):
            if end == "r":
                obj.readers += delta
            else:
                obj.writers += delta

    def _lowest_free(self, pid):
        fd = 0
        while fd in self.procs[pid]:
            fd += 1
        return fd

    def pipe(self, pid):
        p = Pipe()
        self.pipes.append(p)
        r = self._lowest_free(pid); self.procs[pid][r] = (p, "r"); p.readers += 1
        w = self._lowest_free(pid); self.procs[pid][w] = (p, "w"); p.writers += 1
        return r, w

    def fork(self, pid):
        child = self.next_pid; self.next_pid += 1
        self.procs[child] = dict(self.procs[pid])
        for entry in self.procs[child].values():
            self._count(entry, +1)
        return child

    def dup2(self, pid, old, new):
        if old == new:
            return
        if new in self.procs[pid]:
            self.close(pid, new)
        self.procs[pid][new] = self.procs[pid][old]
        self._count(self.procs[pid][new], +1)

    def close(self, pid, fd):
        self._count(self.procs[pid].pop(fd), -1)

    def exec(self, pid, name):
        self.programs[pid] = name



def run_pipeline(k, names):
    pids = []
    prev_r = None
    for i, name in enumerate(names):
        last = i == len(names) - 1
        if not last:
            r, w = k.pipe(0)
        child = k.fork(0)
        # --- this part runs in the child, between fork and exec ---
        if prev_r is not None:
            k.dup2(child, prev_r, 0)
        if not last:
            k.dup2(child, w, 1)
        for fd in [fd for fd in k.procs[child] if fd > 2]:
            k.close(child, fd)
        k.exec(child, name)
        pids.append(child)
        # --- back in the shell ---
        if prev_r is not None:
            k.close(0, prev_r)
        if not last:
            k.close(0, w)
            prev_r = r
    return pids
```
This is exactly the dance a real shell performs. The subtle part is closing: every `fork` copies
*all* the shell's descriptors into the child, so a child inherits ends of pipes it has nothing to do
with. If the third child kept a copy of the first pipe's write end, the second child would never see
end-of-file on its input, and the pipeline would hang. The tests check the invariant that prevents
this: one reader and one writer per pipe once everything is running. The model also shows the
HotOS critique in small: the child inherits everything by default, and correctness depends on
closing what it should not have.
:::
:::

:::exercise [hard] Critique and experiment: fork versus spawn
Write a short critique (about 200 words) of *A fork() in the Road* (Baumann, Appavoo, Krieger and
Roscoe, HotOS 2019), as you would for a programme committee: one strength, two weaknesses or
open questions, and then design an experiment that would test its performance claim on a modern
Linux machine. Specify what you would vary, what you would measure, and the shape of result that
would support or contradict the paper.

:::hint
HotOS is a workshop for position papers, so judge it as an argument. For the experiment, the
claim is that `fork` cost grows with the parent's memory while `posix_spawn` does not. What makes
"the parent's memory" precise: mapped, or touched? Small or large pages?
:::

:::solution
A model answer.

**Strength.** The paper turns folklore into a structured argument covering composability, security,
performance and hardware trends, and offers a concrete alternative (`posix_spawn` and cross-process
APIs), not just a complaint.

**Weaknesses and questions.** (1) Much of the argument is qualitative; the performance evidence is a
single microbenchmark, so it is unclear how often `fork`'s cost matters in real applications (shells,
build systems, preforking servers). (2) `fork` has uses that `spawn` does not cover: checkpointing a
process by forking it (as some databases do for snapshots), preforked servers that share warm state,
and fuzzers that fork from a snapshot. The paper should weigh these, or show replacements. (3) The
cost of `vfork` and `clone` with `CLONE_VM`, which avoid the copy, deserves comparison, since libraries
already use them to implement `posix_spawn`.

**Experiment.** A C program allocates `S` bytes and *touches* every page (so the pages are mapped),
for `S` from 1 MiB to 32 GiB in powers of 2. For each `S`, time 1,000 launches of `/bin/true` using
(a) `fork` + `exec`, (b) `vfork` + `exec`, (c) `posix_spawn`, measuring wall time from the call until
`waitpid` returns. Repeat with transparent huge pages on and off, and with a second thread holding a
lock to observe the composability problem. Pin to one core and report median and p99 with confidence
intervals.

**Expected shape.** If the paper is right, (a) grows linearly with `S` (with a far smaller slope
when huge pages are on), while (b) and (c) are flat. If (a) were flat, the page-table copy is not the
cost the paper claims; if (c) grew too, the library might be implementing `posix_spawn` with `fork`.
:::
:::

## Reading list

* Dennis M. Ritchie and Ken Thompson, *The UNIX Time-Sharing System*, Communications of the ACM, 1974
  (presented at SOSP 1973). A revised version appeared in the Bell System Technical Journal in 1978.
* F. J. Corbató and V. A. Vyssotsky, *Introduction and Overview of the Multics System*, AFIPS Fall
  Joint Computer Conference, 1965.
* Dennis M. Ritchie, *The Evolution of the Unix Time-sharing System* (1979; published 1984), a
  first-hand history.
* Rob Pike, Dave Presotto, Sean Dorward, Bob Flandrena, Ken Thompson, Howard Trickey and Phil
  Winterbottom, *Plan 9 from Bell Labs*, Computing Systems, 1995.
* Andrew Baumann, Jonathan Appavoo, Orran Krieger and Timothy Roscoe, *A fork() in the Road*,
  HotOS 2019.

:::summary
- The UNIX paper (Ritchie and Thompson, 1974) argues that a few general mechanisms beat many special
  ones, and proves it with a small system in daily use.
- Files are byte streams; directories map names to **i-numbers**; a file may have many **links**, and
  is freed when its link count and open count are both zero. Devices are **special files**; `mount`
  joins disks into one tree.
- `fork` copies a process, `exec` replaces its program; between them the child runs shell code, so
  redirection needs no special system call, and the **shell** is an ordinary program.
- **Pipes** connect **filters** into concurrent pipelines with automatic flow control; a pipeline runs
  at its slowest stage's speed, and buffers absorb variation between stages.
- Critiqued today: "everything is a file" stopped at sockets and `ioctl`; protection proved coarse;
  `fork` is argued (HotOS 2019) to be non-composable, insecure by default and slow for large processes.
- Read classic papers by their assumptions: credit the insight, then check each assumption against
  modern machines.
:::
