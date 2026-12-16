---
title: "What an operating system does"
minutes: 75
objectives:
  - "Describe the three jobs of an operating system: virtualisation, concurrency and persistence"
  - "Explain user mode and kernel mode, and why a CPU needs both"
  - "Trace a system call from a program, through the trap, into the kernel and back"
  - "Explain how a timer interrupt lets the kernel take the CPU back from any program"
  - "Measure and reason about the cost of crossing into the kernel"
---

Write the shortest C program you can think of, one that prints `hello`, and ask Linux to
list every request the program makes to the operating system. On the machine used to write
this lesson the answer was **34 requests**: to load the C library, to set up memory, to ask
whether the output is a terminal, and finally one request that really prints. Meanwhile the
same four processor cores were running a shell, a logger and dozens of other programs, none
of which could read your program's memory or stop it from running. Who arranges all that,
and how can one piece of software keep control of a machine whose processor is busy running
*other people's* code nearly all the time? This lesson answers both questions.

```c
#include <stdio.h>
int main(void) {
    printf("hello\n");
    return 0;
}
```

```text
$ gcc -o hello hello.c
$ strace -c ./hello          # count the system calls a program makes
hello
% time     seconds  usecs/call     calls    errors syscall
------ ----------- ----------- --------- --------- ----------------
  0.00    0.000000           0         1           read
  0.00    0.000000           0         1           write
  0.00    0.000000           0         2           close
  0.00    0.000000           0         3           fstat
  0.00    0.000000           0         8           mmap
  ...
  0.00    0.000000           0         1           execve
------ ----------- ----------- --------- --------- ----------------
100.00    0.000000           0        34         1 total
```

:::note How this module works
Your browser cannot create processes or threads, so this module does two things side by
side. Real C programs and shell commands appear in plain grey boxes with the output they
produced on a Linux machine; try them on your own Linux or macOS computer (on Windows, use
WSL). And every idea also comes as a small **Python simulation** you can run and change
right here: a toy kernel, a scheduler, a lock, a page table, a disk. The simulations are
simplified, but they behave the way the real thing does in exactly the respects that matter.
:::

## Three jobs: virtualisation, concurrency, persistence

An **operating system** (OS) is the software that sits between programs and the hardware,
and makes the hardware easy, safe and fair to use. Its core, the part that runs with full
control of the machine, is the **kernel**. Everything else you think of as "the OS" (the
shell, the window system, the settings app) is ordinary programs that ask the kernel for
help.

The textbook for this module, Remzi and Andrea Arpaci-Dusseau's *Operating Systems: Three
Easy Pieces*, organises an OS's work into three jobs.

| Job | The hardware has... | The OS gives each program... | Lessons |
|---|---|---|---|
| **Virtualisation** | a few CPU cores, one physical memory | its own (virtual) CPU and its own private memory | 2, 3, 6 |
| **Concurrency** | many things happening at once | tools to coordinate safely: threads, locks, condition variables | 4, 5 |
| **Persistence** | disks that store raw numbered blocks | files and directories that survive crashes | 7, 8 |

**Virtualisation** means turning one physical resource into many virtual ones, each of
which looks like the real thing. Your laptop may have 8 cores and 300 running programs;
each program is written as if it had a processor to itself. Each also believes it owns a
huge private memory starting at address 0, even though they all share one set of RAM chips.

Doing this well makes the OS three things at once:

* a **referee**, which shares resources between programs fairly and stops one program
  from harming another or the kernel;
* an **illusionist**, which hides the awkward facts of the hardware (too few cores, too
  little memory, disks that are slow and can fail) behind clean abstractions;
* the **glue**, which offers common services such as files, networking and windows so
  that every program does not have to reinvent them.

:::definition Abstraction, policy and mechanism
An **abstraction** is a simplified model that hides detail: a *file* hides disk blocks;
a *process* hides the sharing of a CPU. A **mechanism** is *how* the OS does something
(how it switches from one program to another); a **policy** is *which* choice it makes
(which program runs next). Keeping them apart lets you change the policy without
rewriting the mechanism. Lesson 3 is all policy; this lesson is mostly mechanism.
:::

## User mode and kernel mode

If programs could do anything the hardware allows, the referee would be powerless: a buggy
program could overwrite another's memory, reprogram the disk controller or switch off the
timer. So every modern processor has at least two **modes**, recorded in a bit inside the
CPU:

* In **kernel mode** (also called supervisor mode, or ring 0 on x86) every instruction is
  allowed.
* In **user mode** (ring 3 on x86), **privileged instructions** are forbidden: talking to
  devices directly, changing which memory a program can see, masking interrupts, changing
  the timer, halting the machine. If a user program tries one, the CPU does not execute it;
  it raises an **exception** that hands control to the kernel, which usually ends the program.

The kernel runs in kernel mode; your programs run in user mode. The memory the kernel uses
is called **kernel space**, and the rest is **user space**. Here is a toy CPU that enforces
the rule. Run it, then try changing which instructions are privileged.

```python run
PRIVILEGED = {"halt", "set_timer", "disk_io", "load_page_table"}

class Trap(Exception):
    """The CPU refuses an instruction and hands control to the kernel."""

class CPU:
    def __init__(self):
        self.mode = "kernel"          # the machine boots in kernel mode

    def execute(self, instr):
        if instr in PRIVILEGED and self.mode == "user":
            raise Trap(f"privileged instruction {instr!r} in user mode")
        print(f"  [{self.mode:6}] {instr}")

cpu = CPU()
print("The kernel sets things up, then drops to user mode:")
cpu.execute("load_page_table")
cpu.execute("set_timer")
cpu.mode = "user"

print("A user program runs:")
for instr in ["add", "load", "store", "disk_io", "add"]:
    try:
        cpu.execute(instr)
    except Trap as t:
        print("  TRAP:", t)
        print("  kernel: program killed (on Linux you would see 'Segmentation fault'")
        print("          or 'Illegal instruction')")
        break
```

The key point: the switch from user mode *up* to kernel mode can happen only in ways the
kernel arranged in advance. A program cannot just set the mode bit, because setting it is
itself a privileged instruction.

## System calls: the only door into the kernel

A program in user mode cannot touch the disk, the network or the screen. So how does
`hello` print anything? It asks the kernel, through a **system call**: a request for a
service that only the kernel may perform.

On real hardware a system call goes like this:

1. The program puts a **system-call number** in a register (on Linux x86-64, `write` is 1,
   `getpid` is 39, `exit` is 60) and the arguments in other registers.
2. It executes a special **trap instruction** (`syscall` on x86-64, `ecall` on RISC-V).
   The CPU saves the program's registers, switches to kernel mode and jumps to an address
   the kernel stored at boot time in the **trap table**. The program cannot choose where
   the jump lands; that is what makes the door safe.
3. The kernel's trap handler looks up the number in its **system-call table**, checks the
   arguments, and does the work.
4. A **return-from-trap** instruction restores the program's registers, switches back to
   user mode and resumes the program just after the trap, with the result in a register.

You rarely write the trap yourself: the C library wraps each system call in a function of
the same name. Both lines below make the same request; the second uses the generic
`syscall` wrapper, which is the bare trap with a number:

```c
#include <unistd.h>
#include <sys/syscall.h>
int main(void) {
    const char msg[] = "hello from a system call\n";
    write(1, msg, sizeof msg - 1);                  /* libc wrapper     */
    syscall(SYS_write, 1, "and again, raw\n", 15);  /* the bare trap    */
    return 0;
}
```

```text
$ gcc -o rawwrite rawwrite.c && ./rawwrite
hello from a system call
and again, raw
```

The `1` is a **file descriptor**, a small number the kernel gives a program to stand for an
open file; descriptor 1 is the program's standard output. And `printf` is not a system
call: it is a library function that formats text into a buffer and eventually calls
`write`. Running the hello program under `strace` (which prints every system call and its
result) shows the end of its life:

```text
$ strace ./hello
execve("./hello", ["./hello"], 0x7fffcfb98420 /* 197 vars */) = 0
brk(NULL)                               = 0x564f1eb6f000
...                                       (28 more lines loading the C library)
fstat(1, {st_mode=S_IFCHR|0666, st_rdev=makedev(0x1, 0x3), ...}) = 0
write(1, "hello\n", 6)                  = 6
exit_group(0)                           = ?
+++ exited with 0 +++
```

Now let's build the same machinery in Python. A user program is a **generator**: each
`yield` is a trap, carrying a system-call number and arguments, and the value sent back
into the generator is the system call's result. The kernel is a loop that runs the program
until it traps, switches mode, dispatches, and switches back.

```python run
ENOSYS, EBADF = 38, 9           # Linux error numbers: "no such call", "bad descriptor"

class Kernel:
    def __init__(self):
        self.mode = "kernel"
        self.screen = []
        self.table = {1: self.sys_write, 39: self.sys_getpid, 60: self.sys_exit}
        self.traps = 0

    # --- system-call handlers (run in kernel mode) ---
    def sys_write(self, proc, fd, text):
        if fd != 1:
            return -EBADF        # errors are returned as negative numbers
        self.screen.append(text)
        return len(text)

    def sys_getpid(self, proc):
        return proc["pid"]

    def sys_exit(self, proc, code):
        proc["exit_code"] = code
        return 0

    # --- the trap handler ---
    def run(self, proc):
        program = proc["code"]
        result = None
        while "exit_code" not in proc:
            self.mode = "user"
            number, *args = program.send(result)     # run until the next trap
            self.mode = "kernel"                     # the trap switched modes
            self.traps += 1
            handler = self.table.get(number)
            result = -ENOSYS if handler is None else handler(proc, *args)
            print(f"  trap {self.traps}: call {number}{tuple(args)} -> {result!r}")
        return proc["exit_code"]

def hello():                       # a user program
    me = yield (39,)               # getpid()
    n = yield (1, 1, f"hello from process {me}\n")   # write(1, ...)
    bad = yield (1, 7, "lost?\n")  # write to a descriptor we never opened
    nope = yield (999,)            # a system call that does not exist
    yield (60, 0)                  # exit(0)

k = Kernel()
proc = {"pid": 42, "code": hello()}   # run() starts the generator with send(None)
print("exit code:", k.run(proc))
print("screen:", "".join(k.screen), end="")
```

Look at what the kernel does *not* trust: it checks the descriptor, and a made-up call
number gets the error `-ENOSYS` instead of crashing the kernel. A real kernel also checks
every pointer a program passes in, so that `write(1, address, 6)` cannot be used to print
the kernel's own secrets (exercise 3).

:::example Following one system call all the way down
**Problem.** A program calls `write(1, "hi\n", 3)`. List, in order, every change of mode
and every piece of code that runs, and say which parts the program cannot influence.

**Plan.** Walk the four steps above, separating user mode from kernel mode.

**Solution.**

1. *User mode.* The C library's `write` function puts 1 (the call number) in register
   `rax`, and 1, the string's address and 3 in the argument registers.
2. *User mode.* It executes `syscall`. The CPU saves the user program counter and flags,
   sets the mode bit to kernel, and jumps to the entry address the kernel installed at boot.
   **The program cannot influence where this jump goes.**
3. *Kernel mode.* The entry code saves the remaining registers on the kernel's own stack
   (not the program's: the program's stack pointer might be garbage).
4. *Kernel mode.* The dispatcher indexes the system-call table with `rax = 1` and calls the
   kernel's write handler, which checks that descriptor 1 is open for writing and that the
   3 bytes at the given address really lie in the program's memory, then copies them to the
   terminal's buffer. **The program cannot skip these checks.**
5. *Kernel mode.* The handler returns 3; the kernel puts it in `rax`, restores registers
   and executes the return-from-trap instruction (`sysret`), which sets the mode back to user.
6. *User mode.* The library function returns 3 to the caller.

**Check.** There are exactly two mode switches per system call (up at step 2, down at step
5), and every transfer into the kernel lands at an address the kernel chose. That is the
whole safety argument for system calls.
:::

### What a system call costs

Crossing into the kernel and back is much more expensive than a function call: registers
are saved and restored, and the CPU's pipelines and caches are disturbed. This C program
times a million loop iterations against a million calls to `getppid`, the cheapest system
call there is:

```text
$ gcc -O1 -o timesys timesys.c && ./timesys
loop iteration :    2.4 ns
getppid syscall:   85.2 ns
```

On this machine a system call costs about as much as 35 iterations of a simple loop (the
ratio varies with the processor and with security mitigations). That is why the C library
**buffers**: `printf` collects text and calls `write` once per line or once per few
kilobytes, not once per character. Exercise 4 asks you to build such a buffer.

## Taking control back: the timer interrupt

The kernel has now handed the CPU to a user program and gone to sleep. The program runs at
full speed, directly on the hardware, which is what makes it fast. This arrangement is
called **limited direct execution**: *direct* because the program runs on the real CPU,
*limited* because of the mode bit. But it raises a worrying question. If the program never
makes a system call, say it is stuck in `while (1) {}`, how does the kernel ever get the CPU
back to run anything else?

Early systems (classic Mac OS, Windows 3.1) used **cooperative multitasking**: they trusted
programs to make system calls, or a special `yield` call, often enough. One buggy program
froze the whole machine.

Modern systems use **preemptive multitasking**. At boot, the kernel programs a hardware
**timer** to raise an **interrupt** every few milliseconds. An interrupt is like a trap,
except that it is caused by hardware rather than by the running program: the CPU stops the
program wherever it is, switches to kernel mode and jumps to the kernel's interrupt handler.
The handler can then decide to run a different program. Saving one program's registers and
restoring another's is called a **context switch**. Because only the kernel may program the
timer (it is a privileged instruction), no user program can switch it off.

The simulation below runs three programs. `spinner` is the stuck one: an infinite loop that
never makes a system call. Each `yield` is one instruction. First the kernel trusts
programs to cooperate; then it uses a timer.

```python run
def worker(name, steps):
    for i in range(steps):
        yield "work"                  # an ordinary instruction
    yield "exit"

def spinner():
    while True:
        yield "work"                  # while (1) {}: no system call, ever

def cooperative(progs, budget):
    """Switch only when a program makes a system call (here: exits)."""
    trace = []
    while progs and budget > 0:
        name, gen = progs.pop(0)
        while budget > 0:
            budget -= 1
            if next(gen) == "exit":
                break                 # the program gave the CPU back
            trace.append(name)
    return trace

def preemptive(progs, quantum, budget):
    """A timer interrupt fires every `quantum` instructions."""
    trace = []
    while progs and budget > 0:
        name, gen = progs.pop(0)
        for _ in range(quantum):      # run until the timer fires...
            budget -= 1
            if next(gen) == "exit":
                break
            trace.append(name)
        else:
            progs.append((name, gen)) # ...then context switch: back of the queue
    return trace

def fresh():
    return [("A", worker("A", 3)), ("S", spinner()), ("B", worker("B", 3))]

print("cooperative:", "".join(cooperative(fresh(), budget=20)))
print("preemptive :", "".join(preemptive(fresh(), quantum=2, budget=20)))
```

Under cooperation, `B` never runs: `S` holds the CPU until the budget runs out. With a
timer, `A` and `B` finish and the spinner merely gets its fair share. The only thing that
changed is the mechanism by which the kernel regains control.

:::example Counting mode switches
**Problem.** A machine runs two CPU-bound programs with a timer interrupt every 4 ms.
Neither makes system calls. How many times per second does the CPU enter the kernel, and
what fraction of time is lost if each entry plus context switch costs 5 µs?

**Plan.** Every interrupt enters the kernel once, whether or not it switches programs.
Then compare the cost with the time between interrupts.

**Solution.**

1. Interrupts per second: $1000 \text{ ms} / 4 \text{ ms} = 250$.
2. Each one causes one entry into the kernel and one return, and here (two runnable
   programs, round robin) one context switch: 250 switches per second.
3. Time lost per second: $250 \times 5\ \mu s = 1250\ \mu s = 1.25$ ms.
4. Fraction: $1.25 / 1000 = 0.125\%$. In general the overhead is $c/(q+c)$ for quantum $q$
   and switch cost $c$: here $5/(4000+5) \approx 0.12\%$.

**Check.** If the quantum were 10 µs instead, the overhead would be $5/15 = 33\%$: a third
of the machine wasted on switching. A short quantum makes the system responsive but
expensive; lesson 3 studies this trade-off.
:::

## How a kernel is organised

Everything so far happens in the kernel, so it is worth knowing what a kernel looks like.

* A **monolithic kernel** (Linux, the BSDs) puts the scheduler, memory manager, file
  systems, network stack and device drivers all in kernel mode, in one program. Calls
  between them are ordinary function calls, so it is fast, but a bug in any driver can
  crash the whole machine.
* A **microkernel** (seL4, QNX, MINIX 3) keeps only the minimum in kernel mode: address
  spaces, threads and message passing. File systems and drivers run as user-mode server
  programs. It is more robust (a crashed driver can be restarted) but every request costs
  extra messages and mode switches.
* **Hybrid** designs (Windows NT, Apple's XNU) sit in between.

Whichever design, the boundary is the same: user programs reach the kernel's services only
through system calls, and the kernel regains control through traps and interrupts. The
kernel is not a process that "runs in the background"; it is code that runs *when something
enters it*: a system call, an exception, or an interrupt.

:::aside Interrupts, exceptions and traps
Terminology varies between books. In this module: an **interrupt** comes from a device
(timer, disk, network card) and is unrelated to the instruction being run; an
**exception** is caused by the current instruction going wrong (dividing by zero, touching
memory that is not mapped); a **trap** is an exception the program causes on purpose to make
a system call. All three use the same hardware path into the kernel: save state, switch to
kernel mode, jump through a table the kernel set up. The follow-on module sys-341 builds this
path for real in the xv6 teaching kernel.
:::

:::warning Common mistakes
1. **Thinking the kernel is always running.** It runs only when entered: on a system call,
   an exception or an interrupt. The rest of the time a user program owns the CPU.
2. **Confusing library functions with system calls.** `printf`, `malloc` and `fopen` are
   library code in user mode; they *use* system calls (`write`, `brk`/`mmap`, `openat`)
   when they need the kernel. One `printf` may make zero system calls (it only filled the
   buffer) or one.
3. **Believing a program can "become" the kernel.** Setting the mode bit is privileged.
   The only ways into kernel mode go through entry points the kernel chose.
4. **Forgetting that the timer is what makes preemption possible.** Without a timer
   interrupt, a program in an infinite loop owns the machine until it chooses to stop.
5. **Trusting arguments.** A kernel that uses a pointer from user mode without checking it
   lets any program read or write kernel memory. Every system call must validate its
   arguments.
:::

:::quiz Quick check
- q: "Which of these can a program running in user mode do *without* the kernel's help?"
  type: multi
  options: ["Add two numbers in registers", "Read a byte from the disk controller", "Call a function in its own code", "Change the timer interrupt interval"]
  answer: [A, C]
  solution: |
    1. Arithmetic in registers (A) and calling its own functions (C) are ordinary unprivileged instructions: they run directly on the CPU.
    2. Talking to a device (B) is privileged: the program must make a system call such as `read`.
    3. Programming the timer (D) is privileged too; if user programs could change it, one could switch off preemption and keep the CPU forever.
    4. So the answer is **A and C**.
- q: "A program executes `while (1) {}` and never makes a system call. On a modern OS, what lets the kernel run other programs?"
  options: ["The program's stack eventually overflows", "The hardware timer interrupt", "The C library calls `yield` inside loops", "Nothing: the machine freezes"]
  answer: B
  solution: |
    1. An empty loop uses no stack, so A is wrong.
    2. The C library does not insert calls into your loops, so C is wrong.
    3. The kernel programmed a timer at boot; when it fires, the CPU switches to kernel mode and runs the kernel's interrupt handler, which can switch to another program. So **B**.
    4. D describes cooperative multitasking, which modern systems do not rely on.
- q: "Why does a trap jump to an address stored in the kernel's trap table rather than one the program chooses?"
  options: ["Because it is faster", "So that the program cannot enter kernel mode at an arbitrary point, skipping the kernel's checks", "Because programs do not know any kernel addresses", "Because the trap table also holds the arguments"]
  answer: B
  solution: |
    1. If a program could choose where to land in kernel mode, it could jump past the argument checks straight to the code that, say, writes to disk.
    2. Fixing the entry point in a table that only the kernel can set (it is set by a privileged instruction at boot) makes every entry go through the kernel's own checking code. So **B**.
    3. A is not the reason; C is false in general (addresses can be learnt); D is wrong: arguments travel in registers.
- q: "A program prints 1,000 short lines with `printf` to a file. Roughly how many `write` system calls will it make?"
  options: ["Exactly 1,000, one per `printf`", "Far fewer, because the C library buffers output and writes it in large chunks", "Zero, because `printf` writes to the disk directly", "Exactly 1, at exit"]
  answer: B
  solution: |
    1. `printf` is a library function in user mode; it appends to a buffer.
    2. When output goes to a file (not a terminal), the buffer is flushed when it fills, typically every 4 KiB, and at exit. So the program makes a handful of `write` calls: **B**.
    3. A would be true only with buffering switched off; C is impossible from user mode; D is wrong because a large output fills the buffer several times.
:::

## Exercises

:::exercise [easy] Count the system calls
`strace` prints one line per system call, such as `write(1, "hello\n", 6) = 6`, plus
status lines beginning with `+++` or `---`. Write `count_syscalls(lines)` that returns a
dictionary mapping each system-call name to how many times it appears, ignoring the status
lines. The name is everything before the first `(`.

```python starter
def count_syscalls(lines):
    # your code here
    pass
```

```python tests
trace = [
    'execve("./hello", ["./hello"], 0x7ffc) = 0',
    'brk(NULL) = 0x5600',
    'mmap(NULL, 8192, PROT_READ, MAP_PRIVATE, -1, 0) = 0x7f00',
    'mmap(NULL, 4096, PROT_READ, MAP_PRIVATE, 3, 0) = 0x7f10',
    'write(1, "hello\\n", 6) = 6',
    'exit_group(0) = ?',
    '+++ exited with 0 +++',
]
got = count_syscalls(trace)
assert got == {"execve": 1, "brk": 1, "mmap": 2, "write": 1, "exit_group": 1}, got
assert count_syscalls([]) == {}, "an empty trace has no calls"
assert count_syscalls(["--- SIGCHLD {si_signo=SIGCHLD} ---"]) == {}, "signal lines are not calls"
```

:::solution
```python
def count_syscalls(lines):
    counts = {}
    for line in lines:
        if line.startswith("+++") or line.startswith("---"):
            continue
        name = line.split("(", 1)[0]
        counts[name] = counts.get(name, 0) + 1
    return counts
```
`split("(", 1)[0]` keeps the text before the first bracket, which is the call's name.
The status lines describe events (exit, signals), not requests, so they are skipped. Real
analysis tools such as `strace -c` do exactly this bookkeeping, plus timing.
:::
:::

:::exercise [easy] A system-call table
A kernel keeps a table from call numbers to handler functions. Write
`dispatch(table, number, args)` that calls `table[number](*args)` and returns its result,
or returns `-38` (`-ENOSYS`, "function not implemented") if the number is not in the table.
It must never raise an exception for an unknown number.

```python starter
def dispatch(table, number, args):
    # your code here
    pass
```

```python tests
table = {39: lambda: 1234, 1: lambda fd, text: len(text)}
assert dispatch(table, 39, ()) == 1234
assert dispatch(table, 1, (1, "hello")) == 5
assert dispatch(table, 999, ()) == -38, "unknown calls return -ENOSYS"
assert dispatch(table, -1, (1, 2)) == -38
assert dispatch({}, 0, ()) == -38
```

:::solution
```python
def dispatch(table, number, args):
    handler = table.get(number)
    if handler is None:
        return -38          # -ENOSYS
    return handler(*args)
```
The kernel must survive any number a program puts in the register, so it looks the number
up instead of indexing blindly. Linux returns errors as small negative numbers; the C
library turns `-38` into a return value of `-1` and sets `errno = 38`.
:::
:::

:::exercise [medium] Never trust a pointer
A program's memory is the bytes `memory[lo:hi]`; the kernel's memory lies outside that
range. Write `sys_write(memory, region, addr, count)` where `region = (lo, hi)`. It returns
the `count` bytes starting at `addr` (as a `bytes` slice of `memory`) if they lie entirely
inside the region, and `-14` (`-EFAULT`, "bad address") otherwise. Negative counts are
also `-EFAULT`; a count of 0 at a valid address returns `b""`.

```python starter
def sys_write(memory, region, addr, count):
    # your code here
    pass
```

```python tests
mem = b"KERNEL-SECRET" + b"hello, world" + b"MORE-KERNEL"
user = (13, 25)                       # "hello, world" lives at 13..24
assert sys_write(mem, user, 13, 5) == b"hello"
assert sys_write(mem, user, 20, 5) == b"world"
assert sys_write(mem, user, 0, 6) == -14, "address below the region"
assert sys_write(mem, user, 20, 6) == -14, "runs one byte past the end"
assert sys_write(mem, user, 25, 0) == b"", "an empty buffer right at the end is still inside"
assert sys_write(mem, user, 13, -1) == -14, "negative count"
assert sys_write(mem, user, 24, 0) == b""
assert sys_write(mem, user, 13, 12) == b"hello, world"
```

:::hint
The buffer covers addresses `addr` to `addr + count - 1`. It is safe when `addr >= lo` and
`addr + count <= hi`. Check `count < 0` first.
:::

:::solution
```python
def sys_write(memory, region, addr, count):
    lo, hi = region
    if count < 0 or addr < lo or addr + count > hi:
        return -14          # -EFAULT
    return memory[addr:addr + count]
```
Without the check, `sys_write(mem, user, 0, 13)` would hand the program the kernel's
secret. Real kernels perform the same test (Linux's `access_ok`) before copying from or to
user memory, and the copy itself is done by special routines that recover safely if the
page turns out to be missing.
:::
:::

:::exercise [medium] Buffer your output
Write a class `BufferedOut(capacity)` that imitates the C library's output buffer. Calling
`write(text)` appends `text` to an internal buffer; then, if the buffer holds `capacity` or
more characters, it is flushed. `flush()` performs **one** simulated system call with the
whole buffer by appending the buffer's contents to the list `self.syscalls`, then empties
the buffer; flushing an empty buffer makes no call.

```python starter
class BufferedOut:
    def __init__(self, capacity):
        self.capacity = capacity
        self.syscalls = []       # each entry = the text of one write() call
        # your code here

    def write(self, text):
        pass

    def flush(self):
        pass
```

```python tests
out = BufferedOut(10)
for ch in "abcdefghij":
    out.write(ch)
assert out.syscalls == ["abcdefghij"], out.syscalls
out.write("xyz")
assert out.syscalls == ["abcdefghij"], "3 characters stay buffered"
out.flush()
assert out.syscalls == ["abcdefghij", "xyz"]
out.flush()
assert len(out.syscalls) == 2, "flushing an empty buffer makes no call"
big = BufferedOut(4096)
for i in range(1000):
    big.write(f"line {i}\n")
big.flush()
assert len(big.syscalls) == 3, f"8890 characters need 3 calls, got {len(big.syscalls)}"
assert "".join(big.syscalls) == "".join(f"line {i}\n" for i in range(1000))
```

:::hint
Keep a list of pieces (or a string) and its length. After appending in `write`, compare the
length with `capacity` and call `self.flush()` if needed.
:::

:::solution
```python
class BufferedOut:
    def __init__(self, capacity):
        self.capacity = capacity
        self.syscalls = []
        self.buffer = ""

    def write(self, text):
        self.buffer += text
        if len(self.buffer) >= self.capacity:
            self.flush()

    def flush(self):
        if self.buffer:
            self.syscalls.append(self.buffer)
            self.buffer = ""
```
The 1,000 lines total 8,890 characters. Without a buffer they would cost 1,000 system
calls; with a 4 KiB buffer they cost 3 (two when the buffer passes 4,096 characters and a
final flush). At roughly 85 ns per call that is the difference between 85 µs and a quarter
of a microsecond of kernel entries. This is why `printf` output to a file can appear late if
a program crashes before flushing.
:::
:::

:::exercise [hard] Round robin with a timer
Programs are generators; each `next()` runs one instruction and a program ends when its
generator raises `StopIteration`. Write `round_robin(programs, quantum)` where `programs`
is a list of `(name, generator)` pairs. Run the first program for up to `quantum`
instructions (a timer interrupt then fires), move it to the back of the queue if it has not
finished, and continue until all are done. Return `(trace, switches)`: `trace` is the list
of names, one per instruction executed; `switches` counts how many times the CPU moved from
one program to a *different* one.

```python starter
def round_robin(programs, quantum):
    # your code here
    pass
```

```python tests
def prog(n):
    for _ in range(n):
        yield

trace, switches = round_robin([("A", prog(3)), ("B", prog(2))], 2)
assert "".join(trace) == "AABBA", trace
assert switches == 2, switches
trace, switches = round_robin([("A", prog(5))], 2)
assert "".join(trace) == "AAAAA" and switches == 0, "one program never switches"
trace, switches = round_robin([("A", prog(1)), ("B", prog(4)), ("C", prog(2))], 3)
assert "".join(trace) == "ABBBCCB", "".join(trace)
assert switches == 3, switches
trace, switches = round_robin([("A", prog(0)), ("B", prog(2))], 1)
assert "".join(trace) == "BB" and switches == 0, (trace, switches)
assert round_robin([], 4) == ([], 0)
```

:::hint
A program might finish in the *middle* of its quantum, so call `next()` inside
`try`/`except StopIteration`. For the switch count, remember the name of the last program
that executed an instruction, and count when a different name executes one; a program with
zero instructions never runs, so it causes no switch.
:::

:::solution
```python
def round_robin(programs, quantum):
    queue = list(programs)
    trace, switches, last = [], 0, None
    while queue:
        name, gen = queue.pop(0)
        finished = False
        for _ in range(quantum):
            try:
                next(gen)
            except StopIteration:
                finished = True
                break
            if last is not None and last != name:
                switches += 1
            last = name
            trace.append(name)
        if not finished:
            queue.append((name, gen))
    return trace, switches
```
A program that uses its whole quantum goes to the back of the queue even if it was about to
finish; it discovers that it has finished only when it is next given the CPU. In the second
test, `C` ran its two instructions and then `B` its last one. Real kernels behave the same
way: the timer cannot know a program is nearly done.
:::
:::

:::exercise [hard] Choosing a time slice
Each timer interrupt and context switch costs `c` microseconds. With quantum `q`, the
fraction of CPU time lost is $c/(q+c)$. With `n` programs taking turns, a program that has
just been interrupted waits $(n-1)(q+c)$ microseconds before it runs again. Write
`best_quantum(c, n, max_overhead, max_wait)` returning the **smallest whole number** `q >= 1`
whose overhead is at most `max_overhead`, provided that `q` also keeps the wait at most
`max_wait`; if it does not, no quantum satisfies both, so return `None`.

```python starter
def best_quantum(c, n, max_overhead, max_wait):
    # your code here
    pass
```

```python tests
assert best_quantum(5, 10, 0.01, 100_000) == 495, best_quantum(5, 10, 0.01, 100_000)
assert best_quantum(5, 10, 0.01, 1_000) is None, "no quantum is both cheap and responsive"
assert best_quantum(1, 2, 0.5, 10) == 1
assert best_quantum(2, 1, 0.1, 0) == 18, "with one program nobody waits"
assert best_quantum(10, 100, 0.001, 10**9) == 9990
```

:::hint
Solve $c/(q+c) \le m$ for $q$: it gives $q \ge c/m - c$. Take the smallest whole number at
least that big (and at least 1), but beware of floating-point rounding: check the candidate
and its neighbour directly with the original inequality. Overhead falls as $q$ grows while
the wait rises, so if the smallest acceptable $q$ makes the wait too long, every larger one
does too.
:::

:::solution
```python
import math

def best_quantum(c, n, max_overhead, max_wait):
    q = max(1, math.ceil(c / max_overhead - c))
    # guard against floating-point error in the formula
    while q > 1 and c / (q - 1 + c) <= max_overhead:
        q -= 1
    while c / (q + c) > max_overhead:
        q += 1
    if (n - 1) * (q + c) > max_wait:
        return None
    return q
```
For `c = 5`, `max_overhead = 0.01`: $q \ge 5/0.01 - 5 = 495$. With 10 programs the wait is
$9 \times 500 = 4500$ µs, fine for a 100 ms limit but not for 1 ms. This is the central
tension of time slicing: cheap switching wants long slices, responsiveness wants short
ones. Linux's default scheduler resolves it by aiming for a target latency (a few
milliseconds) shared among the runnable programs, with a minimum slice so the overhead
cannot explode when there are many.
:::
:::

:::summary
- An **operating system** makes hardware easy, safe and fair to use. Its three jobs are **virtualisation** (each program gets its own CPU and memory), **concurrency** (coordinating things that happen at once) and **persistence** (files that survive crashes).
- The CPU has **user mode** and **kernel mode**. Privileged instructions (devices, memory mapping, the timer) work only in kernel mode; user programs that try them trap into the kernel.
- A **system call** is the controlled way in: the program puts a call number and arguments in registers and executes a trap; the CPU jumps to the kernel's entry point from the **trap table**; the kernel checks the arguments, does the work, and returns from the trap.
- Library functions such as `printf` are not system calls; they **buffer** and make system calls such as `write` when needed, because each crossing costs tens to hundreds of nanoseconds.
- **Limited direct execution**: programs run directly on the CPU for speed, limited by the mode bit. A hardware **timer interrupt** lets the kernel take the CPU back from any program and **context switch** to another.
- Separate **mechanism** (how to switch) from **policy** (whom to run); the kernel only runs when entered by a system call, exception or interrupt.
:::
