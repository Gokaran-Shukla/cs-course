---
title: "Processes and system calls"
minutes: 85
objectives:
  - "Describe what a process is and what the kernel records about it"
  - "Trace a process through the states new, ready, running, blocked and zombie"
  - "Predict the behaviour of programs that use `fork`, `exec`, `exit` and `wait`"
  - "Explain file descriptors, and how `open`, `dup2`, `close` and `pipe` give a shell redirection and pipelines"
---

You type `ls -l | wc -l` into a terminal and press Enter. Two programs start, the output
of one flows straight into the other, and the shell waits until both have finished before
it shows its prompt again. The shell is an ordinary program running in user mode, so it
must have done all this through system calls. Which ones? On Unix the answer is a
famously odd pair: `fork`, which makes an exact copy of the calling process, and `exec`,
which replaces the program a process is running with a different one. In this lesson you
will see why splitting "start a program" into those two steps is a stroke of genius, and
you will trace the exact calls a shell makes for pipes and redirection, the heart of this
module's project.

## The process: a program in action

A **program** is a file of instructions on disk. A **process** is a program being run: the
kernel's abstraction of a running program. Run the same program twice and you get two
processes, each with its own state:

* its **address space**: the memory it can see, holding its code, global data, heap and
  stack (lesson 6 explains how each process gets a private one);
* its **registers**, including the **program counter** (PC, which instruction is next)
  and the stack pointer;
* its **open files**, recorded as a table of file descriptors (below);
* bookkeeping: a **process identifier** (**PID**), the PID of its **parent** (the process
  that created it), its user, its state, its scheduling priority, the time it has used.

The kernel keeps all of this in a **process control block** (PCB) for each process (Linux
calls its PCB `struct task_struct`, and it has well over a hundred fields), and the PCBs
together form the **process table**. When the kernel context switches away from a process
it saves the registers into the PCB; when it switches back it restores them, and the
process carries on as if nothing had happened.

```text
$ ps -o pid,ppid,stat,comm
    PID    PPID STAT COMMAND
   2817    2790 Ss   bash
   3502    2817 R+   ps
```

Here `ps` (PID 3502) is a child of the shell `bash` (PID 2817). Every process on a Unix
system has a parent, back to the first user process, `init` (PID 1, today usually
`systemd`), which the kernel starts at boot.

## Process states

At any instant a process is in one of a few **states**:

| State | Meaning |
|---|---|
| **Running** | executing on a CPU right now |
| **Ready** | could run, waiting for the scheduler to pick it |
| **Blocked** | waiting for an event (a disk read, a key press, a child to exit); it cannot run even if a CPU is free |
| **Zombie** | has exited, but its parent has not yet collected its exit status |

```text
            scheduled                 exit()
   READY ─────────────▶ RUNNING ─────────────▶ ZOMBIE ──▶ (gone, once the
     ▲  ◀───────────────   │                              parent calls wait)
     │   timer interrupt   │ waits for I/O or a child
     │                     ▼
     └──────────────── BLOCKED
          event happens
```

The arrows are the only legal moves. A blocked process never goes straight to running: when
its disk read completes, the interrupt handler marks it ready, and it runs when the scheduler
next picks it. This simulation walks a process through a typical life:

```python run
LEGAL = {
    ("new", "ready"): "created and admitted",
    ("ready", "running"): "the scheduler picks it",
    ("running", "ready"): "timer interrupt: its time slice is up",
    ("running", "blocked"): "it asks to read the disk and must wait",
    ("blocked", "ready"): "disk interrupt: the data has arrived",
    ("running", "zombie"): "it calls exit()",
    ("zombie", "gone"): "its parent calls wait()",
}

life = ["new", "ready", "running", "blocked", "ready", "running",
        "ready", "running", "zombie", "gone"]
for a, b in zip(life, life[1:]):
    print(f"{a:>8} -> {b:<8} {LEGAL.get((a, b), 'ILLEGAL!')}")
```

The scheduler's whole job (lesson 3) is to choose which ready process becomes running.

## `fork`: one process becomes two

A process creates a new process with the `fork` system call. The kernel makes a **child**
that is a near-exact copy of the **parent**: same code, a copy of all its memory, the same
open files, and (the crucial part) the same program counter. So after `fork` returns,
*two* processes are executing the same next line. The only difference is `fork`'s return
value: the parent gets the child's PID, the child gets 0, and -1 means failure.

```c
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/wait.h>

int main(void) {
    int x = 100;
    printf("parent: pid %d, x = %d\n", (int)getpid(), x);
    fflush(stdout);
    pid_t pid = fork();
    if (pid < 0) { perror("fork"); exit(1); }
    if (pid == 0) {                       /* child */
        x = x + 1;
        printf("child : pid %d, parent %d, x = %d\n", (int)getpid(), (int)getppid(), x);
        exit(7);
    }
    int status;                           /* parent */
    waitpid(pid, &status, 0);
    printf("parent: child %d exited with %d, my x is still %d\n",
           (int)pid, WEXITSTATUS(status), x);
    return 0;
}
```

```text
$ gcc -Wall -o forkdemo forkdemo.c && ./forkdemo
parent: pid 3302, x = 100
child : pid 3303, parent 3302, x = 101
parent: child 3303 exited with 7, my x is still 100
```

The child's `x = x + 1` did not change the parent's `x`: they are separate copies. (The
`fflush` matters: without it, the text `parent: ... x = 100` could still be sitting in the
C library's buffer at the fork, be copied into the child, and be printed twice when the
output goes to a file.) Without `waitpid`, the order of the child's and parent's lines
would depend on which one the scheduler ran first, and could differ from run to run.

### A fork-and-wait machine in Python

To watch `fork` work, here is a tiny kernel for a toy instruction set. Each process has a
PC and a dictionary of variables; `fork` copies both, exactly as the real one does. The
program is a line-by-line translation of the C program above, with `jz` ("jump if zero")
playing the role of `if (pid == 0)`.

```python run
class Proc:
    def __init__(self, pid, ppid, code, mem=None):
        self.pid, self.ppid, self.code = pid, ppid, code
        self.pc = 0                      # which instruction runs next
        self.mem = dict(mem or {})       # this process's private variables
        self.state = "ready"
        self.exit_code = None

class Kernel:
    def __init__(self, programs):
        self.programs = programs         # the "disk": name -> code
        self.procs = {}                  # the process table: pid -> Proc
        self.next_pid = 100

    def spawn(self, name):
        p = Proc(self.next_pid, 1, self.programs[name])
        self.procs[p.pid] = p
        self.next_pid += 1

    def step(self, p):
        op, *args = p.code[p.pc]
        p.pc += 1
        if op == "set":
            p.mem[args[0]] = args[1]
        elif op == "add":
            p.mem[args[0]] += args[1]
        elif op == "print":
            print(f"  [pid {p.pid}] " + args[0].format(**p.mem))
        elif op == "jz":                             # jump if zero
            if p.mem[args[0]] == 0:
                p.pc = args[1]
        elif op == "fork":
            child = Proc(self.next_pid, p.pid, p.code, p.mem)  # copy memory...
            child.pc = p.pc                                    # ...and the PC
            self.next_pid += 1
            self.procs[child.pid] = child
            p.mem[args[0]] = child.pid     # parent: fork returns the child's pid
            child.mem[args[0]] = 0         # child: fork returns 0
        elif op == "exec":
            p.code, p.pc, p.mem = self.programs[args[0]], 0, {}  # new program image
        elif op == "exit":
            p.state, p.exit_code = "zombie", args[0]
            parent = self.procs.get(p.ppid)
            if parent and parent.state == "blocked":
                parent.state = "ready"     # wake a parent sleeping in wait
        elif op == "wait":
            kids = [c for c in self.procs.values() if c.ppid == p.pid]
            dead = [c for c in kids if c.state == "zombie"]
            if dead:
                c = dead[0]
                p.mem[args[0]] = c.exit_code
                del self.procs[c.pid]      # reaped: the zombie is gone
            elif kids:
                p.state = "blocked"        # sleep until a child exits...
                p.pc -= 1                  # ...then run this wait again
            else:
                p.mem[args[0]] = -1        # no children at all: error ECHILD

    def run(self):
        while True:
            ready = [p for p in self.procs.values() if p.state == "ready"]
            if not ready:
                break
            for p in ready:                # one instruction each, in turn
                if p.state == "ready":
                    self.step(p)

programs = {
    "forkdemo": [
        ("set", "x", 100),                                  # 0
        ("print", "parent: x = {x}"),                       # 1
        ("fork", "pid"),                                    # 2
        ("jz", "pid", 7),                                   # 3: child jumps to 7
        ("wait", "status"),                                 # 4: parent only
        ("print", "parent: child exited with {status}, x is still {x}"),
        ("exit", 0),                                        # 6
        ("add", "x", 1),                                    # 7: child only
        ("print", "child : x = {x}"),                       # 8
        ("exit", 7),                                        # 9
    ],
}
k = Kernel(programs)
k.spawn("forkdemo")
k.run()
print("left in the process table:", {pid: p.state for pid, p in k.procs.items()})
```

The parent tried to `wait` before the child had finished, so it **blocked**; the child's
`exit` woke it. At the end the parent itself is a zombie, because its own parent
(PID 1 in the simulation) never waited for it. On a real system `init` would reap it.

:::example How many lines does this print?
**Problem.** How many times does this program print `hello`, and how many processes run?

```c
int main(void) {
    for (int i = 0; i < 3; i++)
        fork();
    printf("hello from %d\n", (int)getpid());
    while (wait(NULL) > 0) ;
    return 0;
}
```

**Plan.** Track the number of processes through the loop. Each `fork` is executed by every
process that exists at that moment, and every child continues the loop from where its
parent was (the PC and `i` are copied).

**Solution.**

1. Before the loop: 1 process.
2. `i = 0`: the 1 process forks; now 2, both with `i = 0` about to increment.
3. `i = 1`: both fork; now 4.
4. `i = 2`: all 4 fork; now 8.
5. All 8 leave the loop and each prints once: **8 lines**, **8 processes**.

```text
$ ./forkloop | wc -l
8
```

**Check.** In general $n$ forks in a loop give $2^n$ processes: each fork doubles the
population. A **fork bomb** is exactly this with no loop limit, which is why systems cap
the number of processes per user (`ulimit -u`).
:::

## `exec`, `exit` and `wait`

`fork` gives you a copy of the *same* program. To run a *different* program, a process calls
one of the `exec` family (`execvp`, `execlp`, and others, all wrappers for the system call
`execve`). `exec` loads the new program from disk into the calling process, replacing its
code, data, heap and stack, and starts it at its first instruction. The PID stays the same,
and so do the open files. If `exec` succeeds it **never returns**, because the code that
called it no longer exists.

```c
pid_t pid = fork();
if (pid == 0) {
    char *argv[] = {"wc", "-l", "/etc/passwd", NULL};
    execvp(argv[0], argv);          /* only returns if it failed */
    perror("execvp");
    exit(127);                      /* 127: the shell's "command not found" */
}
int status;
waitpid(pid, &status, 0);
printf("wc finished, exit status %d\n", WEXITSTATUS(status));
```

```text
$ ./execdemo
58 /etc/passwd
wc finished, exit status 0
```

`argv` is the new program's argument list; by convention `argv[0]` is the program's own
name, and the list ends with `NULL`.

A process ends by calling `exit(code)` (returning from `main` does the same). The kernel
frees its memory and closes its files, but keeps a small record, its exit status and
usage statistics, until the parent asks for it with `wait` or `waitpid`. Between exiting
and being waited for, the process is a **zombie**:

```text
$ ./reapless        # forks a child that exits at once; the parent never waits
  PID STAT COMMAND
 3353 Z    [reapless] <defunct>
```

A few zombies are harmless, but a long-running server that never waits accumulates them
until the process table fills. If a parent exits before its children, the children become
**orphans** and are adopted by `init` (or a designated "subreaper"), which waits for them.

The `status` that `wait` returns packs several facts into one integer. On Linux, if the
child exited normally the exit code sits in bits 8 to 15 (so exit code 7 arrives as
$7 \times 256 = 1792$); if it was killed by a signal, the signal number sits in the low 7
bits. The macros `WIFEXITED`, `WEXITSTATUS` and `WTERMSIG` decode it (exercise 2).

:::example Running a program from the toy shell
**Problem.** Extend the simulation so that a "shell" runs another program, `wc`, as a
child and reports its exit status, the way `execdemo` does.

**Plan.** The shell forks. The child (where `pid == 0`) calls `exec`, which replaces its
code and variables with `wc`'s. The parent waits and prints the status.

**Solution.**

```python run
class Proc:
    def __init__(self, pid, ppid, code, mem=None):
        self.pid, self.ppid, self.code = pid, ppid, code
        self.pc, self.mem, self.state, self.exit_code = 0, dict(mem or {}), "ready", None

def run(programs, first):
    procs, next_pid = {100: Proc(100, 1, programs[first])}, 101
    while any(p.state == "ready" for p in procs.values()):
        for p in [p for p in procs.values() if p.state == "ready"]:
            op, *a = p.code[p.pc]; p.pc += 1
            if op == "print":  print(f"  [pid {p.pid}] " + a[0].format(**p.mem))
            elif op == "jz":   p.pc = a[1] if p.mem[a[0]] == 0 else p.pc
            elif op == "exec": p.code, p.pc, p.mem = programs[a[0]], 0, {}
            elif op == "fork":
                c = Proc(next_pid, p.pid, p.code, p.mem); c.pc = p.pc
                procs[next_pid] = c; p.mem[a[0]] = next_pid; c.mem[a[0]] = 0
                next_pid += 1
            elif op == "exit":
                p.state, p.exit_code = "zombie", a[0]
                if p.ppid in procs and procs[p.ppid].state == "blocked":
                    procs[p.ppid].state = "ready"
            elif op == "wait":
                kids = [c for c in procs.values() if c.ppid == p.pid]
                dead = [c for c in kids if c.state == "zombie"]
                if dead:
                    p.mem[a[0]] = dead[0].exit_code; del procs[dead[0].pid]
                elif kids:
                    p.state, p.pc = "blocked", p.pc - 1

programs = {
    "shell": [
        ("fork", "pid"),                              # 0
        ("jz", "pid", 4),                             # 1: child goes to 4
        ("wait", "status"),                           # 2
        ("print", "shell: wc finished, exit status {status}"),  # 3 (then falls into 4!)
        ("exec", "wc"),                               # 4: child becomes wc
    ],
    "wc": [
        ("print", "58 /etc/passwd"),
        ("exit", 0),
    ],
}
run(programs, "shell")
```

**Check.** The child printed with `wc`'s code even though it was created as a copy of the
shell: `exec` replaced its program but kept its PID (101). Look closely at the shell's
code, though: after printing, the parent falls through into instruction 4 and *also*
becomes `wc`, printing a second line! The parent needed an `exit` (or a jump back to its
prompt loop) after line 3. This "falling into the child's code" bug is just as easy to
make in C, which is why the child branch should always end with `exec` followed by `exit`.
:::

## File descriptors, redirection and pipes

Each process has a **file-descriptor table**: a small array whose slots point to open files
(or terminals, pipes, network connections). A **file descriptor** is just an index into
that array. By convention every program starts with three open:

| fd | Name | Usually |
|---|---|---|
| 0 | standard input | the keyboard (terminal) |
| 1 | standard output | the terminal |
| 2 | standard error | the terminal |

Four system calls manage the table:

* `open(path, flags)` opens a file and puts it in the **lowest free slot**, returning
  that slot's number;
* `close(fd)` empties a slot;
* `dup2(old, new)` makes slot `new` point to the same open file as slot `old` (closing
  whatever `new` held before);
* `pipe(p)` creates a **pipe**, a kernel buffer with a write end and a read end, and puts
  the read end in `p[0]` and the write end in `p[1]`. Bytes written to `p[1]` can be read
  from `p[0]`; a reader blocks while the pipe is empty, a writer blocks while it is full
  (64 KiB on Linux), and a reader gets end-of-file once *every* write end is closed.

The table is copied by `fork` and **kept** by `exec`. That is the whole trick behind
redirection: the shell forks, the child rearranges its own descriptors, then calls `exec`.
The new program writes to fd 1 as always, never knowing that fd 1 is now a file. This is
how a shell runs `ls / > out.txt`:

```c
pid_t pid = fork();
if (pid == 0) {
    int fd = open("/tmp/sys241/out.txt", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    dup2(fd, 1);          /* fd 1 (stdout) now refers to the file */
    close(fd);            /* the copy in slot 1 keeps it open     */
    execlp("ls", "ls", "/", (char *)NULL);
    perror("execlp");
    exit(127);
}
waitpid(pid, NULL, 0);
```

```text
$ ./redirect
done; the listing went to out.txt
$ head -3 /tmp/sys241/out.txt
bin
bin.usr-is-merged
boot
```

And this is `printf 'b\na\nc\n' | sort`: one pipe, two children, each plugging one end of
the pipe into its standard input or output.

```c
int p[2];
pipe(p);                         /* p[0] read end, p[1] write end */
if (fork() == 0) {               /* writer */
    dup2(p[1], 1);
    close(p[0]); close(p[1]);
    execlp("printf", "printf", "b\\na\\nc\\n", (char *)NULL);
    exit(127);
}
if (fork() == 0) {               /* reader */
    dup2(p[0], 0);
    close(p[0]); close(p[1]);
    execlp("sort", "sort", (char *)NULL);
    exit(127);
}
close(p[0]); close(p[1]);        /* the parent must close both ends */
wait(NULL); wait(NULL);
```

```text
$ ./pipedemo
a
b
c
```

Here, then, is why Unix splits process creation into `fork` and `exec`: the code *between*
them runs in the child but still belongs to the shell, so the shell can redirect files,
connect pipes, change directory or drop privileges for the child, using ordinary system
calls, without the new program having to know anything about it. (Systems that start
programs with one call, such as Windows' `CreateProcess`, need a parameter for every such
option. POSIX also offers `posix_spawn`, a one-call version that is faster for very large
parents, because copying a huge address space costs time even with the copy-on-write trick
of lesson 6.)

:::warning Common mistakes
1. **Forgetting that both processes continue after `fork`.** Code after the `if (pid == 0)`
   block runs in *both* unless the child branch ends with `exec` + `exit`. The fall-through
   bug in worked example 2 is the classic symptom.
2. **Expecting `exec` to return.** Any line after a successful `exec` never runs; if it
   does run, `exec` failed, so print an error and `exit`.
3. **Not closing unused pipe ends.** A reader sees end-of-file only when *every* write end
   is closed, including the copies the parent and the reader itself inherited. One stray
   open write end makes `sort` wait forever.
4. **Not waiting for children.** Every child that exits stays a zombie until waited for.
5. **Assuming an order between parent and child.** After `fork`, either may run first;
   use `wait` (or a pipe) when the order matters.
6. **Unflushed buffers before `fork`.** Text sitting in a `printf` buffer is copied into the
   child and printed twice. Call `fflush(stdout)` before forking.
:::

:::quiz Quick check
- q: "After `pid = fork();` succeeds, what is the value of `pid` in each process?"
  options: ["Both get the child's PID", "Parent: the child's PID; child: 0", "Parent: 0; child: the parent's PID", "Parent: 1; child: 0"]
  answer: B
  solution: |
    1. `fork` returns twice, once in each process.
    2. The parent needs to know which child it made (to wait for it later), so it receives the child's PID.
    3. The child can find its own PID with `getpid()` and its parent's with `getppid()`, so it just receives 0, which also lets the code tell the two apart. So **B**.
    4. C swaps the roles; D confuses the return value with a success flag; A would make the two processes impossible to tell apart.
- q: "Which of these does a process keep when it calls `execvp` successfully? Select all that apply."
  type: multi
  options: ["Its PID", "Its open file descriptors", "Its global variables", "Its stack"]
  answer: [A, B]
  solution: |
    1. `exec` replaces the program image: code, global data, heap and stack all come from the new program, so C and D are lost.
    2. The process itself continues, so its PID (A) is unchanged, as are its parent and its open file descriptors (B), unless a descriptor was marked close-on-exec.
    3. Keeping the descriptors is exactly what lets a shell set up redirection before `exec`. So **A and B**.
- q: "A process opens a file when descriptors 0, 1 and 2 are open and 3 is free. It then calls `close(1)` and `open(\"log.txt\", ...)`. What descriptor does the second `open` return?"
  options: ["`3`", "`1`", "`4`", "`0`"]
  answer: B
  solution: |
    1. The first `open` took the lowest free slot, 3.
    2. `close(1)` frees slot 1. Now the free slots are 1, 4, 5, ...
    3. `open` always returns the lowest free slot, so it returns **1**: the file has become standard output. (This is how shells did redirection before `dup2` existed.)
- q: "A child process has exited, but its parent is still running and has not called `wait`. What state is the child in?"
  options: ["Blocked", "Orphan", "Zombie", "Ready"]
  answer: C
  solution: |
    1. The child has finished, so it cannot be ready or blocked (A, D).
    2. Its parent is alive, so it is not an orphan (B); orphans are children whose parent has exited.
    3. The kernel keeps its exit status until the parent collects it: a **zombie**, C.
:::

## Exercises

:::exercise [easy] Legal lives
Write `valid_life(states)` that returns `True` if a list of states starts with `"new"` and
every consecutive pair is one of the legal transitions below, and `False` otherwise.

`new→ready`, `ready→running`, `running→ready`, `running→blocked`, `blocked→ready`,
`running→zombie`, `zombie→gone`.

```python starter
def valid_life(states):
    # your code here
    pass
```

```python tests
assert valid_life(["new", "ready", "running", "zombie", "gone"])
assert valid_life(["new", "ready", "running", "blocked", "ready", "running", "zombie"])
assert not valid_life(["new", "running"]), "must be scheduled from ready"
assert not valid_life(["new", "ready", "running", "blocked", "running"]), "blocked goes to ready first"
assert not valid_life(["ready", "running"]), "must start at new"
assert not valid_life([]), "an empty list is not a life"
assert valid_life(["new"])
```

:::solution
```python
LEGAL = {("new", "ready"), ("ready", "running"), ("running", "ready"),
         ("running", "blocked"), ("blocked", "ready"), ("running", "zombie"),
         ("zombie", "gone")}

def valid_life(states):
    if not states or states[0] != "new":
        return False
    return all((a, b) in LEGAL for a, b in zip(states, states[1:]))
```
A set of pairs captures the state diagram exactly; `zip(states, states[1:])` walks the
consecutive pairs. The rule that blocked processes go to *ready*, not straight to running,
matters: when the event arrives, a CPU may be busy with someone else.
:::
:::

:::exercise [easy] Decode a wait status
Linux packs a child's fate into one integer `status`. If the low 7 bits (`status & 0x7f`)
are 0, the child exited normally and its exit code is `(status >> 8) & 0xff`. Otherwise it
was killed by a signal whose number is `status & 0x7f`. Write `decode(status)` returning
`("exited", code)` or `("killed", signal)`.

```python starter
def decode(status):
    # your code here
    pass
```

```python tests
assert decode(0) == ("exited", 0)
assert decode(7 * 256) == ("exited", 7), "exit(7) arrives as 1792"
assert decode(255 << 8) == ("exited", 255)
assert decode(9) == ("killed", 9), "SIGKILL is signal 9"
assert decode(11 | 0x80) == ("killed", 11), "0x80 is the core-dump flag, not part of the signal"
assert decode(15) == ("killed", 15)
```

:::solution
```python
def decode(status):
    sig = status & 0x7f
    if sig == 0:
        return ("exited", (status >> 8) & 0xff)
    return ("killed", sig)
```
This is what the C macros `WIFEXITED`, `WEXITSTATUS` and `WTERMSIG` compute. Only 8 bits
are kept for the exit code, which is why `exit(256)` looks like success to the parent.
Shells report a death by signal $s$ as exit status $128 + s$: run `sleep 100`, press
Ctrl+C (signal 2) and `echo $?` prints 130.
:::
:::

:::exercise [medium] A file-descriptor table
Write a class `FdTable` whose slots 0, 1 and 2 start out pointing to `"tty"`. Implement:
`open(name)`, which puts `name` in the lowest free slot and returns its number;
`close(fd)`, which frees the slot (raise `ValueError` if it is not open);
`dup2(old, new)`, which makes slot `new` hold what slot `old` holds and returns `new`
(raise `ValueError` if `old` is not open; if `old == new` just return `new`);
and `get(fd)`, which returns what the slot holds, or `None` if it is free.

```python starter
class FdTable:
    def __init__(self):
        pass

    def open(self, name):
        pass

    def close(self, fd):
        pass

    def dup2(self, old, new):
        pass

    def get(self, fd):
        pass
```

```python tests
t = FdTable()
assert [t.get(i) for i in range(3)] == ["tty", "tty", "tty"]
fd = t.open("out.txt")
assert fd == 3, "lowest free slot is 3"
assert t.dup2(fd, 1) == 1
t.close(fd)
assert t.get(1) == "out.txt", "stdout now goes to the file"
assert t.get(3) is None
t.close(0)
assert t.open("in.txt") == 0, "slot 0 is now the lowest free one"
assert t.open("a") == 3
t.dup2(3, 10)
assert t.get(10) == "a"
assert t.open("b") == 4
assert t.dup2(4, 4) == 4
try:
    t.close(7)
    assert False, "closing a free slot must raise ValueError"
except ValueError:
    pass
try:
    t.dup2(8, 1)
    assert False, "dup2 from a free slot must raise ValueError"
except ValueError:
    pass
assert t.get(1) == "out.txt", "a failed dup2 must not change anything"
```

:::hint
A dictionary from slot number to name is simplest. For `open`, try slot 0, 1, 2, ... until
you find one that is not a key.
:::

:::solution
```python
class FdTable:
    def __init__(self):
        self.slots = {0: "tty", 1: "tty", 2: "tty"}

    def open(self, name):
        fd = 0
        while fd in self.slots:
            fd += 1
        self.slots[fd] = name
        return fd

    def close(self, fd):
        if fd not in self.slots:
            raise ValueError(f"fd {fd} is not open")
        del self.slots[fd]

    def dup2(self, old, new):
        if old not in self.slots:
            raise ValueError(f"fd {old} is not open")
        self.slots[new] = self.slots[old]   # silently replaces what new held
        return new

    def get(self, fd):
        return self.slots.get(fd)
```
The first five lines of the test are the shell's redirection recipe: `open`, `dup2` onto
1, `close` the original. In a real kernel each slot points to an *open-file object*
holding the file offset, so after `dup2` both descriptors share one offset; lesson 7
returns to this.
:::
:::

:::exercise [medium] Parse a command line
A shell must turn a line into commands before it can fork anything. Write `parse(line)`
for lines whose words are separated by spaces. Commands are separated by `|`. Within a
command, `< file` sets its input, `> file` its output (truncating) and `>> file` its
output (appending). Return a list of dictionaries, one per command, with keys `"argv"`
(list of words), `"in"` and `"out"` (file name or `None`) and `"append"` (a bool). Raise
`ValueError` for an empty command (such as `ls |`) or a redirection with no file name.

```python starter
def parse(line):
    # your code here
    pass
```

```python tests
assert parse("ls -l") == [{"argv": ["ls", "-l"], "in": None, "out": None, "append": False}]
r = parse("sort < names.txt | uniq -c > counts.txt")
assert r == [
    {"argv": ["sort"], "in": "names.txt", "out": None, "append": False},
    {"argv": ["uniq", "-c"], "in": None, "out": "counts.txt", "append": False},
], r
assert parse("echo hi >> log")[0]["append"] is True
assert parse("echo hi >> log")[0]["out"] == "log"
assert parse("  cat   a  ")[0]["argv"] == ["cat", "a"], "extra spaces are fine"
for bad in ["ls |", "| wc", "cat >", "sort <", "", "a | | b"]:
    try:
        parse(bad)
        assert False, f"{bad!r} should raise ValueError"
    except ValueError:
        pass
```

:::hint
Split the line on `|` first, then split each part into words with `.split()`. Walk the words
with an index; when you meet `<`, `>` or `>>`, the next word is the file name and both words
are consumed.
:::

:::solution
```python
def parse(line):
    commands = []
    for part in line.split("|"):
        words = part.split()
        cmd = {"argv": [], "in": None, "out": None, "append": False}
        i = 0
        while i < len(words):
            w = words[i]
            if w in ("<", ">", ">>"):
                if i + 1 >= len(words):
                    raise ValueError(f"missing file name after {w}")
                target = words[i + 1]
                if w == "<":
                    cmd["in"] = target
                else:
                    cmd["out"] = target
                    cmd["append"] = (w == ">>")
                i += 2
            else:
                cmd["argv"].append(w)
                i += 1
        if not cmd["argv"]:
            raise ValueError("empty command")
        commands.append(cmd)
    return commands
```
Splitting on `|` first is safe here because this little language has no quoting; a real
shell must tokenise character by character so that `echo "a|b"` is not split. Once the
line is parsed, the shell's job is mechanical: one `fork` per command, a `pipe` between
each neighbouring pair, and `open` + `dup2` for each redirection. That is this module's
project.
:::
:::

:::exercise [hard] Zombies and orphans
Simulate a process table. Process 1 (`init`) exists at the start. Events are tuples:
`("fork", parent, child)` creates a running child; `("exit", pid)` makes a process a
zombie, and any of its children (running or zombie) are re-parented to 1; `("wait", pid)`
reaps the zombie child of `pid` with the smallest PID, if it has one (otherwise nothing
happens). In addition, `init` reaps **all** of its zombie children immediately after
every event. Write `zombies(events)` returning the sorted list of zombie PIDs at the end.

```python starter
def zombies(events):
    # your code here
    pass
```

```python tests
assert zombies([("fork", 1, 2), ("fork", 2, 3), ("exit", 3)]) == [3], "nobody waited for 3"
assert zombies([("fork", 1, 2), ("fork", 2, 3), ("exit", 3), ("wait", 2)]) == []
assert zombies([("fork", 1, 2), ("fork", 2, 3), ("exit", 3), ("exit", 2)]) == [], \
    "3 is adopted by init and reaped; 2 is init's child and reaped"
ev = [("fork", 1, 2), ("fork", 2, 3), ("fork", 2, 4), ("exit", 4), ("exit", 3), ("wait", 2)]
assert zombies(ev) == [4], "wait reaps the smallest zombie PID, 3"
ev = [("fork", 1, 2), ("fork", 2, 3), ("fork", 3, 4), ("exit", 4), ("exit", 3)]
assert zombies(ev) == [3], "when 3 exits, its zombie child 4 goes to init and is reaped; 3 stays a zombie because 2 never waits"
assert zombies([("fork", 1, 5), ("fork", 5, 6), ("exit", 6), ("wait", 6)]) == [6], \
    "a process cannot reap itself"
```

:::hint
Keep two dictionaries: `parent[pid]` and `state[pid]` (`"running"` or `"zombie"`); delete a
process from both when it is reaped. Write a helper `reap_init()` that removes every zombie
whose parent is 1, and call it after each event.
:::

:::solution
```python
def zombies(events):
    parent = {1: 0}
    state = {1: "running"}

    def reap(pid):
        del parent[pid]
        del state[pid]

    def reap_init():
        for pid in [p for p in state if state[p] == "zombie" and parent[p] == 1]:
            reap(pid)

    for ev in events:
        if ev[0] == "fork":
            _, par, child = ev
            parent[child], state[child] = par, "running"
        elif ev[0] == "exit":
            pid = ev[1]
            state[pid] = "zombie"
            for c in parent:
                if parent[c] == pid:
                    parent[c] = 1          # orphans are adopted by init
        elif ev[0] == "wait":
            pid = ev[1]
            kids = sorted(c for c in state if parent[c] == pid and state[c] == "zombie")
            if kids:
                reap(kids[0])
        reap_init()
    return sorted(p for p in state if state[p] == "zombie")
```
Two rules keep a Unix system tidy: a parent must wait for its children, and when a parent
dies first, `init` inherits its children and waits for them. A zombie whose parent is
alive but never waits stays forever (until that parent exits), which is the bug in the
first test. Re-parenting happens to *every* child, including ones that are already zombies,
as in the fifth test.
:::
:::

:::exercise [hard] Counting outputs of fork
A straight-line program is a list of instructions: `"fork"`, `"exit_if_child"` (the process
ends if the most recent `fork` it executed returned 0 to it, that is, if it was created by
that fork) and `"print X"` (prints `X`). A newly created child continues from the
instruction after the `fork`, exactly like its parent. Write `outputs(program)` that runs
the program from one initial process and returns the **sorted** list of everything
printed.

```python starter
def outputs(program):
    # your code here
    pass
```

```python tests
assert outputs(["print A"]) == ["A"]
assert outputs(["fork", "print A"]) == ["A", "A"]
assert outputs(["fork", "fork", "fork", "print hi"]) == ["hi"] * 8
assert outputs(["print A", "fork", "print B"]) == ["A", "B", "B"]
assert outputs(["fork", "exit_if_child", "print P"]) == ["P"], "the child ends before printing"
assert outputs(["fork", "exit_if_child", "fork", "print B"]) == ["B", "B"]
assert outputs(["fork", "fork", "exit_if_child", "print X"]) == ["X", "X"], \
    "only processes whose LAST fork returned non-zero survive"
assert outputs([]) == []
```

:::hint
Represent a process as a pair `(pc, is_child)`, where `is_child` records what the most
recent fork returned to it. Keep a list of processes to run; when a process executes
`fork`, add a copy with the same next `pc` and `is_child = True`, and set its own flag to
`False`. Run each process to the end before starting the next: since the processes share
nothing, the order does not change what is printed, only the order of the lines.
:::

:::solution
```python
def outputs(program):
    printed = []
    todo = [(0, False)]                 # (program counter, created by last fork?)
    while todo:
        pc, is_child = todo.pop()
        while pc < len(program):
            ins = program[pc]
            pc += 1
            if ins == "fork":
                todo.append((pc, True))  # the child: same next instruction
                is_child = False         # the parent: fork returned the child's PID
            elif ins == "exit_if_child":
                if is_child:
                    break
            elif ins.startswith("print "):
                printed.append(ins[6:])
    return sorted(printed)
```
The child is a copy of the parent's *execution state*: it starts at the same `pc`, which is
why `fork` in a loop doubles the population each time. In the seventh test, the processes
whose last fork returned 0 (the two created by the second fork) exit; the original and the
child of the first fork were *parents* at the second fork, so they print. Sorting makes the
answer independent of scheduling, just as the real output's *order* depends on the
scheduler but its *content* does not.
:::
:::

:::summary
- A **process** is a running program: an address space, registers (including the PC), open files and bookkeeping, recorded in a **process control block**; the PCBs form the **process table**.
- A process is **running**, **ready**, **blocked** or a **zombie**. Blocked processes return to ready when their event happens; the scheduler moves ready ones to running.
- `fork` copies the calling process (memory, PC, open files); it returns the child's PID to the parent and 0 to the child. `n` forks in a loop make $2^n$ processes.
- `exec` replaces the program in the calling process, keeping its PID and open files, and does not return on success. `exit` ends a process; the parent collects its status with `wait`, until which it is a **zombie**. Orphans are adopted by `init`.
- A **file descriptor** indexes the process's descriptor table; `open` uses the lowest free slot, `dup2` copies a slot, `pipe` makes a connected read end and write end.
- Because descriptors survive `exec`, a shell implements `>`, `<` and `|` by forking, rearranging the child's descriptors, then calling `exec`: the reason Unix splits process creation into `fork` and `exec`.
:::
