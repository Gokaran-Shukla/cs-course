---
title: "Implementing processes"
minutes: 100
objectives:
  - "Describe xv6's process table, the fields of `struct proc` and the locks that protect them"
  - "Explain how `swtch` switches between kernel threads by saving only the callee-saved registers"
  - "Trace the scheduler loop, `yield`, `sleep` and `wakeup`, and explain how they avoid lost wake-ups"
  - "Explain how the kernel implements `fork`, `exit` and `wait`, including zombies and re-parenting"
  - "Modify a kernel scheduler's policy and reason about its fairness"
---

In sys-241 you treated "switch to another process" as one step in a diagram. In xv6 it is a
function called `swtch`, written in 29 lines of assembly, and it does something that looks
impossible: process A calls `swtch`, and the call *returns in process B*. Later, B calls
`swtch`, and A's call finally returns, as if nothing had happened, with all its local variables
intact. Every multitasking system you have used rests on this trick. In this lesson you will
see exactly why it works, build it on a simulated register file, and then use it to implement
the scheduler, sleeping and waking, and the kernel side of `fork`, `exit` and `wait`.

## The process table

xv6 keeps every process in a fixed array, `struct proc proc[NPROC]` with `NPROC = 64`, defined
in `kernel/proc.c`. The structure, from `kernel/proc.h`:

```c
enum procstate { UNUSED, USED, SLEEPING, RUNNABLE, RUNNING, ZOMBIE };

struct proc {
  struct spinlock lock;

  // p->lock must be held when using these:
  enum procstate state;        // Process state
  void *chan;                  // If non-zero, sleeping on chan
  int killed;                  // If non-zero, have been killed
  int xstate;                  // Exit status to be returned to parent's wait
  int pid;                     // Process ID

  // wait_lock must be held when using this:
  struct proc *parent;         // Parent process

  // these are private to the process, so p->lock need not be held.
  uint64 kstack;               // Virtual address of kernel stack
  uint64 sz;                   // Size of process memory (bytes)
  pagetable_t pagetable;       // User page table
  struct trapframe *trapframe; // data page for trampoline.S
  struct context context;      // swtch() here to run process
  struct file *ofile[NOFILE];  // Open files
  struct inode *cwd;           // Current directory
  char name[16];               // Process name (debugging)
};
```

Compare this with the process control block of sys-241: the address space is `pagetable` and
`sz`; the saved user registers are in `trapframe` (lesson 2); the open files are `ofile`.
Two fields are new: `kstack` and `context`.

Every xv6 process has **two threads of execution**. Its **user thread** runs the program in
U-mode on the user stack. Its **kernel thread** runs kernel code on the process's own **kernel
stack** (one page, at `kstack`) whenever the process is inside a system call or trap handler.
When the process traps, the user thread's registers go into the trapframe and the kernel thread
starts on the kernel stack. `context` holds the saved registers of the *kernel* thread when it
is not running. A process can therefore be suspended in the middle of a system call, say while
`read` waits for the disk, with its kernel stack holding the half-finished C call chain.

The states are those of sys-241 with two extra ones: `UNUSED` marks a free slot and `USED` a
slot that has been allocated but is not ready to run yet.

```text
 UNUSED ──allocproc──▶ USED ──fork / userinit──▶ RUNNABLE ◀──────────┐
    ▲                                              │  ▲               │
    │ wait() frees                      scheduler  │  │ yield (timer) │ wakeup
    │                                              ▼  │               │
  ZOMBIE ◀──────────── exit ──────────────────── RUNNING ──sleep──▶ SLEEPING
```

Each `struct proc` has a spinlock, `p->lock`, protecting `state`, `chan`, `killed`, `xstate` and
`pid`. A single global lock, `wait_lock`, protects every `parent` field, because exit and wait
must look at a parent and its children together.

## `swtch`: the context switch

The scheduler and the processes switch between kernel threads with one function:

```text
# kernel/swtch.S
#   void swtch(struct context *old, struct context *new);
# Save current registers in old. Load from new.
.globl swtch
swtch:
        sd ra, 0(a0)
        sd sp, 8(a0)
        sd s0, 16(a0)
        sd s1, 24(a0)
        ...                     # s2 to s10
        sd s11, 104(a0)

        ld ra, 0(a1)
        ld sp, 8(a1)
        ld s0, 16(a1)
        ld s1, 24(a1)
        ...                     # s2 to s10
        ld s11, 104(a1)

        ret
```

```c
struct context {
  uint64 ra;
  uint64 sp;
  // callee-saved
  uint64 s0;
  uint64 s1;
  ...
  uint64 s11;
};
```

That is all: store 14 registers into `*old`, load 14 registers from `*new`, return. The magic is
in the last two loads before `ret`. `ret` jumps to the address in `ra`, and `ra` was just loaded
from `new`: it is the return address that the *other* thread saved when *it* last called
`swtch`. So `ret` returns into the other thread's call of `swtch`, and since `sp` was loaded too,
it is on the other thread's stack, with the other thread's callee-saved registers. From the
other thread's point of view, its call to `swtch` has simply returned.

Why only 14 registers, when a trap saves 31? Because `swtch` is called like any C function, and
the RISC-V **calling convention** (sys-240, lesson 3) splits the registers into two groups:

| Group | Registers | Rule |
|---|---|---|
| **Caller-saved** | `ra`, `t0`–`t6`, `a0`–`a7` | a called function may destroy them; a caller that needs them afterwards has already saved them on its stack |
| **Callee-saved** | `sp`, `s0`–`s11` | a called function must give them back unchanged |

The C compiler, compiling the code that calls `swtch`, already assumes the caller-saved
registers die across the call and has saved whatever it needs on the stack. So `swtch` only has
to preserve what any function must: the callee-saved registers and the stack pointer, plus `ra`,
which it needs for its own return. A trap is different: it can strike between any two
instructions, when every register may be live, so `uservec` saves them all.

The model below runs two kernel threads, A and B, on one simulated register file. Each thread's
code is a list of "instructions", and `swtch` really does save and load the register file:

```python run
CALLEE = ["sp"] + [f"s{i}" for i in range(12)]

class Context:                                   # struct context
    def __init__(self, ra=None, sp=0):
        self.regs = {"ra": ra, "sp": sp, **{f"s{i}": 0 for i in range(12)}}

cpu = {"pc": None, "ra": None, "sp": 0, "t0": 0, "a0": 0,
       **{f"s{i}": 0 for i in range(12)}}

def swtch(old, new):
    for r in ["ra"] + CALLEE:            # sd r, off(a0)
        old.regs[r] = cpu[r]
    for r in ["ra"] + CALLEE:            # ld r, off(a1)
        cpu[r] = new.regs[r]
    cpu["pc"] = cpu["ra"]                # ret

ctx = {"A": Context(), "B": Context(ra=("B", 0), sp=0xB000)}   # B has never run

# Thread code: ("s", reg, value) sets a register, ("print", reg), ("swtch", to)
code = {
    "A": [("s", "s1", 111), ("swtch", "B"), ("print", "s1"), ("print", "sp"), ("done",)],
    "B": [("s", "s1", 222), ("print", "s1"), ("swtch", "A")],
}
cpu["sp"], cpu["pc"] = 0xA000, ("A", 0)
while True:
    who, i = cpu["pc"]
    op = code[who][i]
    if op[0] == "done":
        break
    if op[0] == "s":
        cpu[op[1]] = op[2]
        cpu["pc"] = (who, i + 1)
    elif op[0] == "print":
        print(f"  thread {who}: {op[1]} = {cpu[op[1]]:#x}" if op[1] == "sp"
              else f"  thread {who}: {op[1]} = {cpu[op[1]]}")
        cpu["pc"] = (who, i + 1)
    elif op[0] == "swtch":
        cpu["ra"] = (who, i + 1)         # the call instruction sets ra to the next line
        print(f"  thread {who} calls swtch -> {op[1]}")
        swtch(ctx[who], ctx[op[1]])
```

Thread A set `s1 = 111` and called `swtch`. B ran, set `s1 = 222` in the *same physical
register*, and switched back. A's call returned with `s1 = 111` and its own stack pointer,
because `swtch` saved them in A's context and restored them. Notice how B started: it had never
called `swtch`, so its context was prepared by hand with `ra` pointing at its first instruction
and `sp` at its stack. xv6's `allocproc` does exactly this for every new process:

```c
  // Set up new context to start executing at forkret,
  // which returns to user space.
  memset(&p->context, 0, sizeof(p->context));
  p->context.ra = (uint64)forkret;
  p->context.sp = p->kstack + PGSIZE;
```

The first `swtch` into a new process "returns" into `forkret`, which releases the process lock
and calls `usertrapret` (lesson 2) to enter user space for the first time. The very first call
to `forkret` also initialises the file system, which must sleep waiting for the disk and so
could not be done during boot (lesson 1).

## The scheduler

Each hart has a **scheduler thread** of its own, running on the boot stack it set up in
`entry.S`, with its saved context in `struct cpu`. Processes never switch directly to each
other: a process switches to its hart's scheduler, and the scheduler switches to the next
process. The scheduler is the last thing `main` calls:

```c
void
scheduler(void)
{
  struct proc *p;
  struct cpu *c = mycpu();

  c->proc = 0;
  for(;;){
    // The most recent process to run may have had interrupts
    // turned off; enable them to avoid a deadlock if all
    // processes are waiting.
    intr_on();

    for(p = proc; p < &proc[NPROC]; p++) {
      acquire(&p->lock);
      if(p->state == RUNNABLE) {
        // Switch to chosen process.  It is the process's job
        // to release its lock and then reacquire it
        // before jumping back to us.
        p->state = RUNNING;
        c->proc = p;
        swtch(&c->context, &p->context);

        // Process is done running for now.
        // It should have changed its p->state before coming back.
        c->proc = 0;
      }
      release(&p->lock);
    }
  }
}
```

A process gives up the CPU by calling `sched()`, usually through `yield()`:

```c
void
yield(void)
{
  struct proc *p = myproc();
  acquire(&p->lock);
  p->state = RUNNABLE;
  sched();
  release(&p->lock);
}

void
sched(void)
{
  int intena;
  struct proc *p = myproc();

  if(!holding(&p->lock))
    panic("sched p->lock");
  if(mycpu()->noff != 1)
    panic("sched locks");
  if(p->state == RUNNING)
    panic("sched running");
  if(intr_get())
    panic("sched interruptible");

  intena = mycpu()->intena;
  swtch(&p->context, &mycpu()->context);
  mycpu()->intena = intena;
}
```

Look at the locking, because it is unusual. `yield` acquires `p->lock` and switches away while
**holding** it. The scheduler's `swtch` returns, and the *scheduler* releases that lock. In the
other direction, the scheduler acquires `p->lock` and switches to `p` holding it; `p` releases
it (at the end of `yield`, or in `forkret` for a new process). The lock is handed across the
switch. This is deliberate: while the process's state says `RUNNABLE` but it is still running on
its own kernel stack, another hart's scheduler must not pick it, or two harts would run on one
stack at once. Holding `p->lock` across the switch closes that window. `sched`'s checks enforce
the rules: exactly one lock held (`p->lock`; holding any other lock across a switch invites
deadlock), state already changed from `RUNNING`, interrupts off.

The policy is plain **round robin** over the table. The inner loop resumes at the slot after the
process that just ran, so every runnable process gets a turn before any gets a second one, and
the timer interrupt calling `yield` (lesson 2) bounds each turn.

:::example Two processes, one hart
**Problem.** Processes A (slot 0) and B (slot 1) are both `RUNNABLE`, and nothing else is. Trace
the `swtch` calls on one hart through two timer ticks, saying where each call returns.

**Plan.** Follow the scheduler loop and `yield`, remembering that every `swtch` returns in the
thread that the new context belongs to.

**Solution.**

1. The scheduler (slot 0) acquires A's lock, sets A `RUNNING`, calls
   `swtch(&c->context, &A->context)`. It returns **in A**, wherever A last called `sched`
   (or in `forkret` if A is new). A releases its lock and returns to user space.
2. Timer tick: `usertrap` → `yield`: A acquires its lock, sets itself `RUNNABLE`, `sched` calls
   `swtch(&A->context, &c->context)`. It returns **in the scheduler**, just after step 1's call.
3. The scheduler sets `c->proc = 0`, releases A's lock, and moves to slot 1: B is `RUNNABLE`,
   so `swtch(&c->context, &B->context)` returns **in B**.
4. Next tick: B yields; `swtch` returns in the scheduler, which releases B's lock, scans slots 2
   to 63 (all `UNUSED`), wraps round to slot 0, finds A `RUNNABLE`, and switches to it. A's
   `swtch` from step 2 finally returns, inside `sched`, inside `yield`; A releases its lock and
   goes back to user space.

**Check.** Count the switches: each process-to-process change costs **two** `swtch` calls (into
the scheduler and out of it). The scheduler thread costs a little time, but it means a process
never runs on its own stack while picking its successor, and an idle hart has a stack to run on
when no process is runnable.
:::

## Sleeping and waking without losing wake-ups

A process that must wait, for a disk block, a pipe to fill, or a child to exit, should not spin;
it should **sleep** and let the hart run something else. xv6 gives the kernel two calls:
`sleep(chan, lk)` marks the current process `SLEEPING` on a **channel** `chan` (any address, used
only as a name) and switches away; `wakeup(chan)` marks every process sleeping on `chan`
`RUNNABLE`. They are the kernel's equivalent of a condition variable's wait and broadcast
(sys-241, lesson 5).

The danger is the **lost wake-up**. Consider a pipe reader:

```c
while(pi->nread == pi->nwrite)     // pipe empty?
    sleep(pi, ...);                // wait for a writer
```

If the writer adds data and calls `wakeup(pi)` *after* the reader has checked the condition but
*before* the reader has gone to sleep, the wakeup finds nobody sleeping and does nothing. The
reader then sleeps forever, with data in the pipe. The fix is the second argument, the
**condition lock** `lk` that protects the condition (for a pipe, `pi->lock`). The caller holds it
while checking, and `sleep` releases it only once the process is safely marked as sleeping:

```c
void
sleep(void *chan, struct spinlock *lk)
{
  struct proc *p = myproc();

  // Must acquire p->lock in order to
  // change p->state and then call sched.
  // Once we hold p->lock, we can be
  // guaranteed that we won't miss any wakeup
  // (wakeup locks p->lock),
  // so it's okay to release lk.
  acquire(&p->lock);
  release(lk);

  // Go to sleep.
  p->chan = chan;
  p->state = SLEEPING;

  sched();

  // Tidy up.
  p->chan = 0;

  // Reacquire original lock.
  release(&p->lock);
  acquire(lk);
}

void
wakeup(void *chan)
{
  struct proc *p;

  for(p = proc; p < &proc[NPROC]; p++) {
    if(p != myproc()){
      acquire(&p->lock);
      if(p->state == SLEEPING && p->chan == chan) {
        p->state = RUNNABLE;
      }
      release(&p->lock);
    }
  }
}
```

The writer must hold `lk` while it changes the condition and calls `wakeup`. Then there is no
window: either the writer runs entirely before the reader's check (and the reader sees the data
and does not sleep), or the reader holds `lk` or `p->lock` from the check until it is marked
`SLEEPING`, and the writer's `wakeup`, which needs `p->lock`, cannot look at the reader until
then. Because `wakeup` wakes *every* sleeper on the channel, and because something may change
between being woken and running, callers always re-check the condition in a `while` loop, just
as with condition variables.

:::example Watching a wake-up get lost
**Problem.** Show, with an explicit interleaving, that a `sleep` without a condition lock can
lose a wake-up, and that holding the lock prevents it.

**Plan.** Model the reader and writer as lists of atomic steps and run them in a chosen order,
with and without the lock.

**Solution.**

```python run
def run(schedule, use_lock):
    st = {"data": 0, "reader": "running", "lock": None}
    reader = ["check", "sleep"]              # if data == 0 then sleep
    writer = ["put", "wakeup"]
    pos = {"R": 0, "W": 0}
    for who in schedule:
        steps = reader if who == "R" else writer
        if pos[who] >= len(steps):
            continue
        step = steps[pos[who]]
        if use_lock and st["lock"] not in (None, who):
            print(f"  {who} wants the lock, held by {st['lock']}: waits")
            continue
        pos[who] += 1
        if step == "check":
            if use_lock: st["lock"] = "R"            # acquire(lk) before checking
            st["empty"] = st["data"] == 0
        elif step == "sleep":
            if st["empty"]:
                st["reader"] = "SLEEPING"
            if use_lock: st["lock"] = None           # sleep releases lk once asleep
        elif step == "put":
            if use_lock: st["lock"] = "W"
            st["data"] += 1
        elif step == "wakeup":
            if st["reader"] == "SLEEPING":
                st["reader"] = "RUNNABLE"
            if use_lock: st["lock"] = None
        print(f"  {who}: {step:6}  data={st['data']} reader={st['reader']}")
    return st["reader"]

order = ["R", "W", "W", "R", "W", "W"]
print("without the condition lock:")
print("  final:", run(order, use_lock=False))
print("with the condition lock:")
print("  final:", run(order, use_lock=True))
```

1. Without the lock: the reader checks (empty), the writer puts and wakes up (nobody is
   sleeping yet), then the reader sleeps. Final state `SLEEPING`, with data waiting: a lost
   wake-up.
2. With the lock: the reader holds the lock from its check until it is asleep, so the writer's
   `put` must wait; when it runs, its `wakeup` finds the reader sleeping and wakes it.

**Check.** The same schedule ends `RUNNABLE` with the lock. The lock does not make the steps
faster or fewer; it forbids exactly the interleaving in which the check and the sleep are
separated by the writer's whole update.
:::

## `fork`, `exit` and `wait` inside the kernel

Here is xv6's `fork`, slightly abridged:

```c
int
fork(void)
{
  int i, pid;
  struct proc *np;
  struct proc *p = myproc();

  if((np = allocproc()) == 0)              // a slot, a pid, a trapframe page,
    return -1;                             // an empty page table, a context

  if(uvmcopy(p->pagetable, np->pagetable, p->sz) < 0){   // copy user memory
    freeproc(np);
    release(&np->lock);
    return -1;
  }
  np->sz = p->sz;

  *(np->trapframe) = *(p->trapframe);      // same user registers...
  np->trapframe->a0 = 0;                   // ...except that fork returns 0

  for(i = 0; i < NOFILE; i++)              // share the open files
    if(p->ofile[i])
      np->ofile[i] = filedup(p->ofile[i]);
  np->cwd = idup(p->cwd);
  safestrcpy(np->name, p->name, sizeof(p->name));
  pid = np->pid;
  release(&np->lock);

  acquire(&wait_lock);
  np->parent = p;
  release(&wait_lock);

  acquire(&np->lock);
  np->state = RUNNABLE;
  release(&np->lock);

  return pid;                              // the parent's a0
}
```

Every claim from sys-241 is visible in the code. The child gets a copy of memory (`uvmcopy`,
which lesson 4 and the project turn into copy-on-write), a copy of the trapframe, so it resumes
at the same user instruction, with `a0 = 0`, so `fork` returns 0 there. The open-file table is
shared by reference (`filedup` increments a count). The parent's return value is the child's
PID, which `syscall()` puts in the parent's `a0`. When the scheduler first runs the child, its
context sends it to `forkret` and then to user space.

`exit(status)` closes the process's files, then, holding `wait_lock`, gives its children to
`init` (`reparent`), wakes its parent (which may be sleeping in `wait`, using the parent's
`struct proc` address as the channel), records `xstate`, becomes a `ZOMBIE`, and calls `sched()`,
never to return. It cannot free its own kernel stack and page table: it is still running on
them. That is the deeper reason zombies exist: *someone else* must clean up a process, and the
parent does it in `wait`.

`wait(addr)` scans the table for children. If one is a `ZOMBIE`, it copies the exit status to
user memory at `addr` (with `copyout`), frees the child's resources with `freeproc` (slot back
to `UNUSED`) and returns its PID. If there are children but none has exited, it calls
`sleep(p, &wait_lock)`, to be woken by a child's `exit`. If there are no children at all, it
returns -1.

:::aside Changing the policy
Round robin over a table is fair in turn-taking but blind to everything else. Real schedulers
add priorities (a priority field in `struct proc`, and the scheduler picks the runnable process
with the best one), feedback (the MLFQ of sys-241, lesson 3, lowering the priority of processes
that use up their slice), or proportional share (Linux's EEVDF scheduler, successor to CFS,
picks by virtual run time). On a multicore machine, scanning one global table under per-process
locks scales poorly; Linux keeps a **run queue per CPU** and moves processes between them to
balance load, trading perfect fairness for far less lock contention. The exercises below build a
small version of the scheduler so you can try policies of your own.
:::

:::warning Common mistakes
1. **Thinking `swtch` returns to its caller.** It returns to whoever's `ra` it loaded. When you
   read `sched`, remember that the line after `swtch` runs much later, possibly on a
   different hart.
2. **Saving too few registers in a trap, or too many in `swtch`.** Traps need all of them;
   `swtch` needs only `ra`, `sp` and `s0`–`s11`, because it is reached through a normal call.
3. **Holding a second lock across `sched`.** Another process on this hart may try to take it
   and spin forever with interrupts off. xv6 panics if more than `p->lock` is held.
4. **Calling `sleep` without the condition lock, or `wakeup` without holding it.** That
   reopens the lost-wake-up window.
5. **Using `if` instead of `while` around `sleep`.** `wakeup` wakes everyone on the channel,
   and the condition may be false again by the time you run.
6. **Freeing a process's stack in `exit`.** The process is still running on it. The parent
   frees it in `wait`; orphans are reaped by `init`.
7. **Forgetting to copy new per-process fields in `fork`.** If you add a field (a trace mask, a
   priority), decide whether the child inherits it, and copy it in `fork`.
:::

:::quiz Quick check
- q: "Why does xv6's `swtch` save only `ra`, `sp` and `s0`–`s11`, not all 31 registers?"
  options: ["The other registers are saved by the hardware", "`swtch` is called as an ordinary function, so by the calling convention the caller-saved registers are already dead or saved by the caller", "The other registers are not used by the kernel", "To leave room in `struct context` for the trapframe"]
  answer: B
  solution: |
    1. Code that calls `swtch` was compiled knowing that `t0`–`t6`, `a0`–`a7` may be destroyed by any call, so anything it needs from them is already on its stack.
    2. `swtch` must therefore preserve only what every function must preserve: `sp` and `s0`–`s11`, plus `ra` for its own return. So **B**.
    3. A is wrong: the hardware saves no general registers. C is wrong: compiled kernel code uses all of them. D is invented.
- q: "A process calls `yield()`. In which thread does its call to `swtch` return first?"
  options: ["In the same process, immediately", "In the hart's scheduler thread, just after the scheduler's own call to `swtch`", "In the next runnable process", "In `forkret`"]
  answer: B
  solution: |
    1. `sched` calls `swtch(&p->context, &mycpu()->context)`: the new context is the scheduler's.
    2. The scheduler's context was saved when *it* called `swtch` to run this process, so execution continues after that call, in the scheduler. So **B**.
    3. Processes never switch directly to one another in xv6 (C), and `forkret` (D) is only where a brand-new process starts.
- q: "Which of these could cause a lost wake-up in a kernel that uses `sleep(chan, lk)` and `wakeup(chan)`? Select all that apply."
  type: multi
  options: ["The waiter checks the condition without holding `lk`", "The waker changes the condition and calls `wakeup` without holding `lk`", "The waiter re-checks the condition in a `while` loop", "`sleep` releases `lk` only after acquiring `p->lock`"]
  answer: [A, B]
  solution: |
    1. A: if the check is not under `lk`, the waker can complete its update and `wakeup` between the check and the sleep.
    2. B: if the waker does not hold `lk`, it can run in that same window even though the waiter holds `lk`.
    3. C is the correct defence against spurious or stale wake-ups, not a cause of lost ones.
    4. D is exactly what makes `sleep` safe: `wakeup` needs `p->lock`, so it cannot run between the release of `lk` and the process being marked `SLEEPING`. So **A and B**.
- q: "Why can't an exiting xv6 process free its own kernel stack in `exit`?"
  options: ["Because the stack belongs to the parent", "Because it is still running on that stack until it switches to the scheduler", "Because kernel stacks are never freed", "Because `init` owns all stacks"]
  answer: B
  solution: |
    1. `exit` is C code running on the process's kernel stack, and it ends by calling `sched`, which also uses that stack.
    2. Freeing the stack before switching away would let another `kalloc` reuse the page under our feet. So the parent frees it in `wait`, via `freeproc`: **B**.
    3. A and D are wrong: each process owns its stack. C is wrong: `freeproc` does release per-process resources.
:::

## Exercises

:::exercise [easy] Legal xv6 transitions
Write `legal(old, new)` returning `True` for exactly these transitions of xv6's `procstate`:
`UNUSED→USED`, `USED→RUNNABLE`, `USED→UNUSED` (allocation failed), `RUNNABLE→RUNNING`,
`RUNNING→RUNNABLE`, `RUNNING→SLEEPING`, `SLEEPING→RUNNABLE`, `RUNNING→ZOMBIE`, `ZOMBIE→UNUSED`.
Then write `check(history)` that returns the index of the first illegal step in a list of states
(the index of the *second* state of the bad pair), or -1 if all steps are legal.

```python starter
def legal(old, new):
    pass

def check(history):
    pass
```

```python tests
assert legal("RUNNABLE", "RUNNING") and legal("ZOMBIE", "UNUSED")
assert not legal("SLEEPING", "RUNNING"), "a woken process must be scheduled first"
assert not legal("RUNNABLE", "SLEEPING"), "only a running process can go to sleep"
assert not legal("ZOMBIE", "RUNNABLE")
assert check(["UNUSED", "USED", "RUNNABLE", "RUNNING", "SLEEPING", "RUNNABLE",
              "RUNNING", "ZOMBIE", "UNUSED"]) == -1
assert check(["UNUSED", "USED", "RUNNING"]) == 2
assert check(["RUNNING", "SLEEPING", "RUNNING"]) == 2
assert check([]) == -1 and check(["UNUSED"]) == -1
```

:::solution
```python
LEGAL = {("UNUSED", "USED"), ("USED", "RUNNABLE"), ("USED", "UNUSED"),
         ("RUNNABLE", "RUNNING"), ("RUNNING", "RUNNABLE"), ("RUNNING", "SLEEPING"),
         ("SLEEPING", "RUNNABLE"), ("RUNNING", "ZOMBIE"), ("ZOMBIE", "UNUSED")}

def legal(old, new):
    return (old, new) in LEGAL

def check(history):
    for i in range(1, len(history)):
        if not legal(history[i - 1], history[i]):
            return i
    return -1
```
Only `RUNNING` processes can sleep, yield or exit, because each of those is a call the process
makes itself; everything else is done *to* a process by the scheduler, `wakeup`, `fork` or
`wait`. `sched` panics on violations of exactly these rules.
:::
:::

:::exercise [easy] `allocproc`
A process table is a list of dicts, each with at least a `"state"` key. Write
`allocproc(table, next_pid, kstacks)` that finds the **first** slot whose state is `"UNUSED"`,
sets its `state` to `"USED"`, its `pid` to `next_pid`, and its `context` to
`{"ra": "forkret", "sp": kstacks[i] + 4096}` where `i` is the slot's index; it returns the
pair `(i, next_pid + 1)`. If no slot is free it returns `(None, next_pid)` and changes nothing.

```python starter
def allocproc(table, next_pid, kstacks):
    pass
```

```python tests
table = [{"state": "RUNNABLE"}, {"state": "UNUSED"}, {"state": "UNUSED"}]
kst = [0x3fffff7000, 0x3fffff5000, 0x3fffff3000]
i, nxt = allocproc(table, 5, kst)
assert (i, nxt) == (1, 6)
assert table[1] == {"state": "USED", "pid": 5, "context": {"ra": "forkret", "sp": 0x3fffff6000}}
i, nxt = allocproc(table, nxt, kst)
assert (i, nxt) == (2, 7) and table[2]["pid"] == 6
assert allocproc(table, 7, kst) == (None, 7), "table full"
assert table[0] == {"state": "RUNNABLE"}
```

:::solution
```python
def allocproc(table, next_pid, kstacks):
    for i, p in enumerate(table):
        if p["state"] == "UNUSED":
            p["state"] = "USED"
            p["pid"] = next_pid
            p["context"] = {"ra": "forkret", "sp": kstacks[i] + 4096}
            return i, next_pid + 1
    return None, next_pid
```
The stack pointer starts at the top of the one-page kernel stack, and `ra = forkret` means the
first `swtch` into this process "returns" into `forkret`. In xv6 the kernel stacks sit at high
virtual addresses, each with an unmapped **guard page** below it, so a kernel stack overflow
faults instead of silently corrupting the neighbouring stack (lesson 4).
:::
:::

:::exercise [medium] `swtch` on a register file
`cpu` is a dict of registers including `ra`, `sp`, `s0`..`s11`, `t0`..`t6`, `a0`..`a7` and `pc`.
A context is a dict with keys `ra`, `sp`, `s0`..`s11`. Write `swtch(cpu, old, new)` that saves
the 14 context registers from `cpu` into `old`, loads them from `new` into `cpu`, and then
performs `ret` (`pc = ra`). It must not touch any other register in `cpu` or any other key.

```python starter
CTX = ["ra", "sp"] + [f"s{i}" for i in range(12)]

def swtch(cpu, old, new):
    pass
```

```python tests
cpu = {r: 0 for r in CTX + [f"t{i}" for i in range(7)] + [f"a{i}" for i in range(8)] + ["pc"]}
cpu.update(ra=0x80001234, sp=0xA000, s0=1, s5=55, t0=99, a0=7, pc=0x80002000)
A = {r: None for r in CTX}
B = {r: 0 for r in CTX}
B.update(ra=0x80003000, sp=0xB000, s0=2)
swtch(cpu, A, B)
assert A["ra"] == 0x80001234 and A["sp"] == 0xA000 and A["s5"] == 55
assert cpu["pc"] == 0x80003000 and cpu["sp"] == 0xB000 and cpu["s0"] == 2 and cpu["s5"] == 0
assert cpu["t0"] == 99 and cpu["a0"] == 7, "caller-saved registers are not swtch's business"
assert set(A) == set(CTX), "the context holds exactly the 14 registers"
cpu["ra"] = 0x80003010
cpu["s3"] = 333
swtch(cpu, B, A)
assert cpu["pc"] == 0x80001234 and cpu["sp"] == 0xA000 and cpu["s5"] == 55 and cpu["s0"] == 1
assert B["s3"] == 333 and B["ra"] == 0x80003010
```

:::hint
Two loops over `CTX`: first copy `cpu[r]` into `old[r]`, then `new[r]` into `cpu[r]`. Do the
saves completely before any load, in case `old` and `new` are the same context.
:::

:::solution
```python
CTX = ["ra", "sp"] + [f"s{i}" for i in range(12)]

def swtch(cpu, old, new):
    for r in CTX:
        old[r] = cpu[r]
    for r in CTX:
        cpu[r] = new[r]
    cpu["pc"] = cpu["ra"]
```
The second test shows the full round trip: thread B changes `s3`, switches back, and A gets its
own registers back while B's `s3` is safely in B's context. The `pc = ra` line is `ret`: the
return address comes from the *new* context, which is the entire trick.
:::
:::

:::exercise [medium] The kernel's `wait`
Write `kwait(table, pid)` for a process table given as a dict `pid -> {"state", "parent",
"xstate"}`. If the process `pid` has a child in state `"ZOMBIE"` (choose the one with the
smallest PID), remove that child from the table and return `(child_pid, xstate)`. If it has
children but none is a zombie, return `"sleep"`. If it has no children, return `-1`.
Then write `kexit(table, pid, status, init_pid=1)`: give all of `pid`'s children to `init_pid`,
set its `xstate` and state `"ZOMBIE"`, and return the parent's PID (whom `exit` must wake).

```python starter
def kwait(table, pid):
    pass

def kexit(table, pid, status, init_pid=1):
    pass
```

```python tests
t = {1: {"state": "SLEEPING", "parent": None, "xstate": 0},
     2: {"state": "RUNNING", "parent": 1, "xstate": 0},
     3: {"state": "RUNNABLE", "parent": 2, "xstate": 0},
     4: {"state": "RUNNABLE", "parent": 2, "xstate": 0}}
assert kwait(t, 2) == "sleep"
assert kwait(t, 3) == -1, "no children"
assert kexit(t, 4, 7) == 2
assert t[4]["state"] == "ZOMBIE" and t[4]["xstate"] == 7
assert kwait(t, 2) == (4, 7) and 4 not in t
assert kexit(t, 2, 0) == 1
assert t[3]["parent"] == 1, "orphan re-parented to init"
assert kwait(t, 1) == (2, 0)
assert kwait(t, 1) == "sleep", "init still has the adopted child 3"
kexit(t, 3, 9)
assert kwait(t, 1) == (3, 9)
assert kwait(t, 1) == -1
```

:::hint
Collect the children with a comprehension over `table.items()` filtered by `parent == pid`. In
`kexit`, re-parent before changing the state. Removing an entry from a dict while iterating over
it is an error, so find the zombie first, then `del`.
:::

:::solution
```python
def kwait(table, pid):
    kids = sorted(c for c, p in table.items() if p["parent"] == pid)
    if not kids:
        return -1
    for c in kids:
        if table[c]["state"] == "ZOMBIE":
            x = table[c]["xstate"]
            del table[c]                       # freeproc: the slot becomes UNUSED
            return (c, x)
    return "sleep"

def kexit(table, pid, status, init_pid=1):
    for c, p in table.items():
        if p["parent"] == pid:
            p["parent"] = init_pid             # reparent
    table[pid]["xstate"] = status
    table[pid]["state"] = "ZOMBIE"
    return table[pid]["parent"]               # wakeup(parent)
```
In xv6 all of this happens under `wait_lock`, because `wait` and `exit` read and write the
`parent` fields of several processes at once. Re-parenting matters for zombies too: if a
process exits leaving a zombie child, that zombie now belongs to `init`, whose endless `wait`
loop reaps it. Without re-parenting, zombies of dead parents would fill the table forever.
:::
:::

:::exercise [hard] A scheduler with sleep and wakeup
Simulate xv6's round-robin scheduler. `procs` is a list of `(pid, generator)` in table order.
Each generator yields **requests**: `"yield"` (timer tick: back to `RUNNABLE`), `("sleep", chan)`,
`("wakeup", chan)` (make every *other* process sleeping on `chan` runnable; the caller keeps
running, so take its next request at once) or `("exit",)`. A generator that finishes is treated
as exiting. Write `schedule(procs)` that returns the list of PIDs in the order they were given
the CPU. Like xv6, after a process gives up the CPU, the scan continues from the **next slot**,
wrapping round. Stop when no process is runnable (all exited or all asleep).

```python starter
def schedule(procs):
    pass
```

```python tests
def counter(n):
    for _ in range(n):
        yield "yield"

assert schedule([(1, counter(2)), (2, counter(1))]) == [1, 2, 1, 2, 1]
def waiter():
    yield ("sleep", "pipe")
    yield "yield"
def writer():
    yield "yield"
    yield ("wakeup", "pipe")
    yield "yield"
assert schedule([(1, waiter()), (2, writer())]) == [1, 2, 2, 1, 2, 1]
def lonely():
    yield ("sleep", "never")
assert schedule([(1, lonely()), (2, counter(0))]) == [1, 2], "stops when nothing is runnable"
def early():
    yield ("wakeup", "x")      # nobody sleeping yet: the wakeup is simply lost
    yield ("exit",)
def late():
    yield "yield"
    yield ("sleep", "x")
assert schedule([(1, late()), (2, early())]) == [1, 2, 1]
assert schedule([]) == []
```

:::hint
Keep `state[pid]` and `chan[pid]`. Use an index `i` into the table; repeatedly look at slots
`i, i+1, ...` (modulo the length) for a `RUNNABLE` one; if a full lap finds none, stop. When you
run a process, call `next()` on its generator in a loop until it yields `"yield"`, a sleep or an
exit (handling wakeups inside the loop), then set `i` to its slot + 1.
:::

:::solution
```python
def schedule(procs):
    n = len(procs)
    state = {pid: "RUNNABLE" for pid, _ in procs}
    chan = {}
    order, i = [], 0
    while True:
        for k in range(n):
            slot = (i + k) % n
            pid, gen = procs[slot]
            if state[pid] == "RUNNABLE":
                break
        else:
            return order                       # a full lap found nothing runnable
        order.append(pid)
        state[pid] = "RUNNING"
        while True:
            req = next(gen, ("exit",))
            if req == "yield":
                state[pid] = "RUNNABLE"
                break
            if req[0] == "sleep":
                state[pid], chan[pid] = "SLEEPING", req[1]
                break
            if req[0] == "exit":
                state[pid] = "ZOMBIE"
                break
            if req[0] == "wakeup":
                for other, _ in procs:
                    if other != pid and state[other] == "SLEEPING" and chan.get(other) == req[1]:
                        state[other] = "RUNNABLE"
        i = slot + 1
```
The fourth test is a lost wake-up at the level of the scheduler: process 2's `wakeup("x")`
happens before process 1 sleeps on `"x"`, so nothing is woken and process 1 sleeps forever. In
the kernel, the condition lock prevents this by making "check the condition, then sleep" atomic
with respect to "change the condition, then wake". Try adding a `priority` to each process and
picking the best runnable one instead of the next one: you will quickly meet **starvation**,
which MLFQ's periodic priority boost exists to fix.
:::
:::

:::exercise [hard] A multi-level feedback queue
xv6's round robin treats every process alike. Real schedulers favour short and interactive jobs
with a **multi-level feedback queue** (MLFQ): several round-robin queues, one per priority level,
with a longer time slice at each lower level. Write `mlfq(jobs, quanta=(1, 2, 4), boost=None)`
for CPU-bound jobs given as `(pid, arrival, burst)` (times in ticks). Return a dict
`pid -> completion time`. The rules:

1. A job that arrives enters the back of the level-0 queue. Jobs arriving at the same time enter
   in the order they are listed.
2. Run the job at the front of the highest non-empty level for `min(quanta[level], remaining)`
   ticks. If no job is queued, jump to the next arrival.
3. At the end of each slice, at time `t`: first admit every job with `arrival <= t`; then, if the
   job that ran is finished, record `t`; otherwise put it at the back of its queue, one level lower
   (but no lower than the last level) if it used its whole slice.
4. If `boost` is a number and `t` has reached the next boost time (first `boost`, then
   `2 * boost`, and so on; skip any boost times already passed), move every queued job to
   level 0, taking them from level 0's queue first, then level 1's, keeping each queue's order.

```python starter
def mlfq(jobs, quanta=(1, 2, 4), boost=None):
    pass
```

```python tests
assert mlfq([(1, 0, 3)]) == {1: 3}
assert mlfq([(1, 0, 4), (2, 0, 2)]) == {1: 6, 2: 5}
assert mlfq([(1, 0, 8), (2, 2, 1)]) == {1: 9, 2: 4}, "the short job overtakes the long one"
assert mlfq([(1, 5, 2), (2, 5, 1)]) == {1: 8, 2: 7}, "an idle CPU waits for arrivals"
assert mlfq([]) == {}
assert mlfq([(1, 0, 10), (2, 0, 10)], quanta=(2,)) == {1: 18, 2: 20}, "one level is round robin"
assert mlfq([(1, 0, 5), (2, 0, 5)], boost=3) == {1: 8, 2: 10}
stream = [(1, 0, 6)] + [(100 + i, i, 1) for i in range(1, 41)]
assert mlfq(stream)[1] == 46, "starved until the stream of short jobs ends"
assert mlfq(stream, boost=5)[1] == 31, "the boost gives it a tick every 5"
assert mlfq(stream, boost=10)[1] == 46
```

:::hint
Keep one `collections.deque` per level, a dict of remaining work and a dict of levels. Sort the
jobs by arrival (Python's sort is stable, so ties keep their order) and keep an index of the next
one to admit. Follow rule 3's order exactly: arrivals are admitted *before* the job that ran is
put back, which is what lets a newly arrived job run next.
:::

:::hint
The last test is the point of the exercise. With `boost=10`, the long job is lifted to level 0
four times before the stream ends, runs one tick each time, and is demoted again; it still needs
a sixth tick, so it finishes last. Real MLFQ schedulers therefore also count the total time a job
has used at a level, not just its last slice.
:::

:::solution
```python
from collections import deque

def mlfq(jobs, quanta=(1, 2, 4), boost=None):
    pending = sorted(jobs, key=lambda j: j[1])
    left = {pid: burst for pid, _, burst in jobs}
    level = {}
    queues = [deque() for _ in quanta]
    done, t, k = {}, 0, 0
    next_boost = boost

    def admit(now):
        nonlocal k
        while k < len(pending) and pending[k][1] <= now:
            pid = pending[k][0]
            level[pid] = 0
            queues[0].append(pid)
            k += 1

    admit(t)
    while len(done) < len(jobs):
        q = next((q for q in queues if q), None)
        if q is None:                                 # idle: jump to the next arrival
            t = pending[k][1]
            admit(t)
            continue
        pid = q.popleft()
        lv = level[pid]
        run = min(quanta[lv], left[pid])
        t += run
        left[pid] -= run
        admit(t)
        if left[pid] == 0:
            done[pid] = t
        else:
            if run == quanta[lv]:
                level[pid] = min(lv + 1, len(quanta) - 1)
            queues[level[pid]].append(pid)
        if boost is not None and t >= next_boost:
            everyone = [p for qq in queues for p in qq]
            for qq in queues:
                qq.clear()
            for p in everyone:
                level[p] = 0
                queues[0].append(p)
            while next_boost <= t:
                next_boost += boost
    return done
```
Without a boost, a long job that has sunk to a low level never runs while short jobs keep
arriving: that is **starvation**. The periodic boost bounds how long it waits, at the price of
letting it compete with interactive jobs again for a moment. To put this in xv6, you would add a
`level` and a `ticks_used` field to `struct proc`, choose the process in `scheduler()` by level
instead of by table position, demote in `usertrap` when a timer interrupt finds the process has
used its slice, and boost every so many ticks in `clockintr`.
:::
:::

:::summary
- xv6 keeps processes in a fixed table of `struct proc`; each has a user thread (registers saved in the **trapframe** on a trap) and a kernel thread (registers saved in `context` when switched out) with its own one-page **kernel stack**.
- `swtch(old, new)` saves `ra`, `sp` and `s0`–`s11` into `old` and loads them from `new`; its `ret` returns into the other thread's earlier call. Caller-saved registers need no saving because `swtch` is reached by a normal function call.
- A new process's context is set up by hand (`ra = forkret`, `sp` = top of its kernel stack), so its first switch-in lands in `forkret` and then `usertrapret`.
- Each hart runs a **scheduler thread**: round robin over the table, switching to a `RUNNABLE` process and back. `yield` and `sched` switch to it while holding `p->lock`, which the other side releases, so no two harts run one process.
- `sleep(chan, lk)` and `wakeup(chan)` let kernel code wait; the condition lock `lk`, released only after `p->lock` is held, prevents **lost wake-ups**, and callers re-check their condition in a `while` loop.
- `fork` copies memory and the trapframe (with `a0 = 0` for the child) and shares open files; `exit` re-parents children to `init`, wakes the parent and becomes a **zombie**; the parent's `wait` reaps it and frees its slot, stack and page table.
:::
