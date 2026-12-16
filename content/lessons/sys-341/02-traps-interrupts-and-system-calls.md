---
title: "Traps, interrupts and system calls"
minutes: 100
objectives:
  - "Classify traps into exceptions, system calls and interrupts, and decode the RISC-V `scause` register"
  - "Describe exactly what the hardware does on a trap and what the kernel's trap code must do itself"
  - "Follow a system call in xv6 from the user-space stub through the trampoline, `usertrap` and `syscall` and back"
  - "Add a new system call to xv6, with safe handling of user pointers"
  - "Explain how device and timer interrupts reach the kernel and when it must turn interrupts off"
---

In sys-241 you learnt that a system call is the only door into the kernel: the program puts a
number in a register and executes a trap instruction. That sentence hides a lot. At the moment
of the trap, all 32 of the program's registers hold values the program will expect to find
again. The stack pointer points into user memory that the kernel must not trust. The page table
is the user's, which (in xv6) does not even map the kernel. And interrupts may fire at any
moment, including halfway through all of this. Yet when `write` returns, every register except
the result must be exactly as it was, down to the last bit. This lesson takes you through the
roughly 100 instructions xv6 uses to do that, and then shows you how to add a system call of
your own, the first lab of this module's project.

## Three kinds of trap

A **trap** is any event that makes the processor stop what it is doing and jump to a handler in
a more privileged mode. There are three kinds:

* An **exception** is caused by the instruction that is running: an illegal instruction, a load
  from an unmapped address (a **page fault**), a misaligned access, a breakpoint.
* A **system call** is an exception caused on purpose by the instruction `ecall` (environment
  call). RISC-V counts it as an exception, with its own cause code.
* An **interrupt** is caused by something outside the instruction stream: a timer going off, a
  disk finishing a read, a key arriving at the serial port. It is **asynchronous**: it has no
  connection to the instruction that happens to be running.

On a trap into S-mode the hardware records why in the CSR **`scause`**. Its top bit (bit 63) is
1 for an interrupt and 0 for an exception; the remaining bits hold the **cause code**. It also
records the trapping instruction's address in **`sepc`** and any extra information in
**`stval`** (for a page fault, the faulting address).

| Interrupt? | Code | Meaning |
|---|---|---|
| 1 | 1 | supervisor software interrupt (one hart poking another) |
| 1 | 5 | supervisor timer interrupt |
| 1 | 9 | supervisor external interrupt (a device, via the PLIC) |
| 0 | 2 | illegal instruction |
| 0 | 3 | breakpoint (`ebreak`) |
| 0 | 5 | load access fault |
| 0 | 7 | store access fault |
| 0 | 8 | environment call from U-mode (a system call) |
| 0 | 9 | environment call from S-mode |
| 0 | 12 | instruction page fault |
| 0 | 13 | load page fault |
| 0 | 15 | store page fault |

```python run
INTERRUPTS = {1: "supervisor software", 5: "supervisor timer", 9: "supervisor external"}
EXCEPTIONS = {0: "instruction address misaligned", 1: "instruction access fault",
              2: "illegal instruction", 3: "breakpoint", 4: "load address misaligned",
              5: "load access fault", 6: "store address misaligned", 7: "store access fault",
              8: "ecall from U-mode", 9: "ecall from S-mode", 12: "instruction page fault",
              13: "load page fault", 15: "store page fault"}

def decode(scause):
    is_interrupt = scause >> 63
    code = scause & ((1 << 63) - 1)
    table = INTERRUPTS if is_interrupt else EXCEPTIONS
    kind = "interrupt" if is_interrupt else "exception"
    return kind, table.get(code, f"reserved code {code}")

for s in [8, 0xd, 0xf, 2, 0x8000000000000005, 0x8000000000000009]:
    print(f"scause = {s:#018x} -> {decode(s)}")
```

:::example Reading a crash report
**Problem.** A user program on xv6 dies and the kernel prints:

```text
usertrap(): unexpected scause 0xf pid=3
            sepc=0x16 stval=0x0
```

What happened, and where in the program?

**Plan.** Decode `scause`, then use `sepc` and `stval`.

**Solution.**

1. `0xf` has bit 63 clear, so it is an exception, code 15: a **store page fault**.
2. `stval = 0x0`: the faulting address was 0. The program stored through a null pointer, as in
   `*(int *)0 = 1;`.
3. `sepc = 0x16`: the store instruction is at address `0x16` in the program. The build leaves a
   disassembly, `user/<program>.asm`, in which you can find the C line that compiled to it.
4. `usertrap` found neither a system call nor a device interrupt, so it printed this and marked
   the process killed; it exits on its way out of `usertrap`.

**Check.** Why a *store* fault and not a load fault? In recent versions of xv6 a program's code
starts at virtual address 0, and `exec` maps the code pages readable and executable but not
writable. So `*(int *)0` would *read* the program's own first instruction without complaint,
and only a write faults. On Linux, page 0 is never mapped, so both a read and a write through a
null pointer fault. Whether a null dereference crashes depends on the address-space layout, not
on the C language.
:::

## What the hardware does, and what it leaves to you

When a trap is taken into S-mode, a RISC-V hart does exactly this, all in one step:

1. If it is an interrupt and the hart is in S-mode with interrupts disabled (the **`SIE`** bit
   of `sstatus` is 0), do nothing: the interrupt stays **pending** until they are enabled.
2. Copy `SIE` into **`SPIE`** ("previous interrupt enable") and clear `SIE`: interrupts are
   now off.
3. Write the current PC into `sepc`, the cause into `scause` and extra information into `stval`.
4. Record the mode it came from in **`SPP`** (0 for U, 1 for S) and switch to S-mode.
5. Set the PC to the address in **`stvec`**, the trap vector.

`sret` reverses steps 2 and 4: mode back to `SPP`, `SIE` back from `SPIE`, PC from `sepc`.

What the hardware does **not** do is just as important. It does not save any general-purpose
register, does not switch to a kernel stack, and does not change the page table. The first
instruction of the handler runs with every register still holding the user's values. RISC-V
leaves all this to software because different kernels want different things, and because a
minimal trap is fast. So the handler's first instructions must save the registers somewhere,
using no register it has not already saved: a neat puzzle.

## The trampoline and the trapframe

xv6 solves the puzzle with two pages that every user page table maps at the top of the address
space:

```text
  MAXVA ┌──────────────────────┐
        │ trampoline (R X)     │  uservec / userret: same virtual address in
        ├──────────────────────┤  the user AND the kernel page table
        │ trapframe  (R W)     │  this process's saved registers
        ├──────────────────────┤
        │        ...           │
        │ user stack, heap,    │
        │ data, text           │
      0 └──────────────────────┘
```

The **trampoline** page holds the assembly `uservec` (trap entry) and `userret` (trap exit).
It is mapped at the same virtual address, `TRAMPOLINE`, in the kernel's page table and in
every process's page table. That matters because `uservec` switches `satp` from the user's table
to the kernel's in the middle of running: the next instruction is fetched through the *new*
table, so it must be at the same address in both. The trampoline page is mapped without the
`U` bit, so user code cannot read or run it.

The **trapframe** page, just below it, is a per-process area for the saved registers. Its layout
is `struct trapframe` in `kernel/proc.h`:

```c
struct trapframe {
  /*   0 */ uint64 kernel_satp;   // kernel page table
  /*   8 */ uint64 kernel_sp;     // top of process's kernel stack
  /*  16 */ uint64 kernel_trap;   // usertrap()
  /*  24 */ uint64 epc;           // saved user program counter
  /*  32 */ uint64 kernel_hartid; // saved kernel tp
  /*  40 */ uint64 ra;
  /*  48 */ uint64 sp;
  /*  56 */ uint64 gp;
  /*  64 */ uint64 tp;
  /*  72 */ uint64 t0;
  ...
  /* 112 */ uint64 a0;
  ...
  /* 280 */ uint64 t6;
};
```

Here is the start of `uservec`, abridged. `stvec` points here whenever the hart is in user mode.

```text
uservec:
        # save user a0 in sscratch so a0 can be used to get at TRAPFRAME.
        csrw sscratch, a0

        # each process has a separate p->trapframe memory area,
        # but it's mapped to the same virtual address
        # (TRAPFRAME) in every process's user page table.
        li a0, TRAPFRAME

        # save the user registers in TRAPFRAME
        sd ra, 40(a0)
        sd sp, 48(a0)
        ...                     # 28 more stores
        sd t6, 280(a0)

        # save the user a0 in p->trapframe->a0
        csrr t0, sscratch
        sd t0, 112(a0)

        ld sp, 8(a0)            # initialize kernel stack pointer, from p->trapframe->kernel_sp
        ld tp, 32(a0)           # make tp hold the current hartid, from p->trapframe->kernel_hartid
        ld t0, 16(a0)           # load the address of usertrap(), from p->trapframe->kernel_trap
        ld t1, 0(a0)            # fetch the kernel page table address, from p->trapframe->kernel_satp

        sfence.vma zero, zero   # wait for any previous memory operations to complete
        csrw satp, t1           # install the kernel page table
        sfence.vma zero, zero   # flush now-stale user entries from the TLB

        jr t0                   # jump to usertrap(), which does not return
```

The puzzle's solution is **`sscratch`**, a CSR with no hardware meaning, free for the kernel to
use. Stashing `a0` there frees one register, which then points at the trapframe; everything else
can be stored relative to it. The kernel fields that `usertrapret` wrote into the trapframe
before the process last entered user mode (`kernel_sp`, `kernel_satp`, ...) tell `uservec` where
the kernel stack is and which page table to load. `sfence.vma` flushes the TLB, since after
changing `satp` its cached translations belong to the wrong address space.

Then C takes over, in `usertrap` (`kernel/trap.c`):

```c
void
usertrap(void)
{
  int which_dev = 0;

  if((r_sstatus() & SSTATUS_SPP) != 0)
    panic("usertrap: not from user mode");

  // send interrupts and exceptions to kerneltrap(),
  // since we're now in the kernel.
  w_stvec((uint64)kernelvec);

  struct proc *p = myproc();

  // save user program counter.
  p->trapframe->epc = r_sepc();

  if(r_scause() == 8){
    // system call
    if(killed(p))
      exit(-1);

    // sepc points to the ecall instruction,
    // but we want to return to the next instruction.
    p->trapframe->epc += 4;

    // an interrupt will change sepc, scause, and sstatus,
    // so enable only now that we're done with those registers.
    intr_on();

    syscall();
  } else if((which_dev = devintr()) != 0){
    // ok
  } else {
    printf("usertrap(): unexpected scause 0x%lx pid=%d\n", r_scause(), p->pid);
    printf("            sepc=0x%lx stval=0x%lx\n", r_sepc(), r_stval());
    setkilled(p);
  }

  if(killed(p))
    exit(-1);

  // give up the CPU if this is a timer interrupt.
  if(which_dev == 2)
    yield();

  usertrapret();
}
```

Three details repay attention. `stvec` is changed at once to `kernelvec`, because a trap that
happens while running kernel code must not go to `uservec`, which assumes user registers and a
user page table. `sepc` is copied into the trapframe before interrupts are re-enabled, because
a nested trap would overwrite it. And `epc += 4` skips the 4-byte `ecall`: `sepc` points *at*
the `ecall`, and returning there would make the system call again, forever.

The way back is `usertrapret`, which sets `stvec` to `uservec`, fills the trapframe's kernel
fields for next time, clears `SPP` (so `sret` goes to U-mode), sets `SPIE` (so interrupts are on
in user mode), puts the saved `epc` into `sepc`, and jumps to `userret` in the trampoline.
`userret` switches `satp` to the user page table, reloads all 31 registers from the trapframe
(`a0` last, since it holds the trapframe address), and executes `sret`.

This model runs that whole round trip on a simulated register file. The kernel's C code is
modelled by a function that deliberately trashes registers, as compiled C code would:

```python run
REGS = ["ra", "sp", "gp", "tp"] + [f"t{i}" for i in range(7)] + \
       [f"s{i}" for i in range(12)] + [f"a{i}" for i in range(8)]

cpu = {r: 0 for r in REGS}
cpu.update(pc=0x40, mode="U", sepc=0, sscratch=0, satp="user")
trapframe = {}

def ecall():
    cpu["sepc"], cpu["mode"], cpu["pc"] = cpu["pc"], "S", "uservec"   # hardware's part
    # uservec: save everything, using sscratch to free a0 first
    cpu["sscratch"] = cpu["a0"]
    for r in REGS:
        trapframe[r] = cpu[r]
    trapframe["a0"] = cpu["sscratch"]
    cpu["satp"], cpu["sp"] = "kernel", 0x3fffffd000                  # kernel stack
    usertrap()

def usertrap():
    trapframe["epc"] = cpu["sepc"] + 4            # skip the ecall
    num = trapframe["a7"]
    for r in REGS:                                 # kernel C code uses registers freely
        cpu[r] = 0xDEAD
    trapframe["a0"] = SYSCALLS[num](trapframe)     # the result goes in the saved a0
    userret()

def userret():
    cpu["satp"] = "user"
    for r in REGS:
        cpu[r] = trapframe[r]
    cpu["sepc"] = trapframe["epc"]
    cpu["mode"], cpu["pc"] = "U", cpu["sepc"]     # sret

def sys_write(tf):
    print(f"  kernel: write(fd={tf['a0']}, buf={tf['a1']:#x}, n={tf['a2']})")
    return tf["a2"]

SYSCALLS = {16: sys_write}

# user program: a0..a2 = arguments, a7 = SYS_write, s3 = something it relies on
cpu.update(a0=1, a1=0x1000, a2=3, a7=16, s3=12345, sp=0x2ff0)
before = dict(cpu)
ecall()
changed = [r for r in REGS if cpu[r] != before[r]]
print("back in user mode at pc", hex(cpu["pc"]), "mode", cpu["mode"], "satp", cpu["satp"])
print("registers changed by the system call:", changed, "-> a0 =", cpu["a0"])
```

Only `a0` changed, to the return value, and the program resumes at `0x44`, after its `ecall`.
That is the contract a system call must keep.

## System calls: from stub to handler

A user program calls `write(fd, buf, n)` like any C function. The function it calls is a
three-instruction **stub** generated by the script `user/usys.pl`:

```text
.global write
write:
 li a7, SYS_write
 ecall
 ret
```

By the RISC-V calling convention the arguments are already in `a0`, `a1`, `a2`; the stub adds
the system-call number in `a7` (16 for `write` in `kernel/syscall.h`) and traps. After the round
trip above, `a0` holds the result and `ret` returns it to the caller.

In the kernel, `syscall()` in `kernel/syscall.c` dispatches through a table of function
pointers indexed by the number:

```c
static uint64 (*syscalls[])(void) = {
[SYS_fork]    sys_fork,
[SYS_exit]    sys_exit,
...
[SYS_write]   sys_write,
...
};

void
syscall(void)
{
  int num;
  struct proc *p = myproc();

  num = p->trapframe->a7;
  if(num > 0 && num < NELEM(syscalls) && syscalls[num]) {
    // Use num to lookup the system call function for num, call it,
    // and store its return value in p->trapframe->a0
    p->trapframe->a0 = syscalls[num]();
  } else {
    printf("%d %s: unknown sys call %d\n", p->pid, p->name, num);
    p->trapframe->a0 = -1;
  }
}
```

The bounds check matters: `a7` comes from the user, and without it a hostile program could make
the kernel call through an address outside the table.

Handlers take no C arguments. They fetch them from the trapframe with helpers: `argint(n, &x)`
reads argument `n` as an integer, `argaddr(n, &a)` as an address, and `argstr(n, buf, max)`
copies in a NUL-terminated string. An address from the user is only a number: it might point at
the kernel, at unmapped memory, or past the end of the process. So the kernel never dereferences
it directly. In xv6 it cannot anyway, because the kernel page table does not map user memory;
`copyin(pagetable, dst, srcva, len)` and `copyout(pagetable, dstva, src, len)` walk the
*user's* page table in software, check every page is mapped with the `U` bit, and copy through
the physical address. Linux takes the opposite approach (user memory is mapped while the kernel
runs) but brackets every access with checks, and RISC-V's `sstatus.SUM` bit and x86's SMAP
feature make an accidental kernel access to user memory fault. Either way, the rule is: **treat
every user pointer as hostile.**

Here is a small piece, `sys_sleep`, showing the style:

```c
uint64
sys_sleep(void)
{
  int n;
  uint ticks0;

  argint(0, &n);
  if(n < 0)
    n = 0;
  acquire(&tickslock);
  ticks0 = ticks;
  while(ticks - ticks0 < n){
    if(killed(myproc())){
      release(&tickslock);
      return -1;
    }
    sleep(&ticks, &tickslock);
  }
  release(&tickslock);
  return 0;
}
```

:::example Adding a system call: `getppid`
**Problem.** xv6 has `getpid` but no way to find your parent's PID. Add `getppid()`, returning
the parent's PID (0 if there is none), and a user program `ppid` that prints both.

**Plan.** A system call touches both sides of the boundary. The kernel needs a number, a handler
and a table entry; user space needs a declaration and a stub; and the new program must be added
to the build.

**Solution.**

1. **Number.** In `kernel/syscall.h`, add `#define SYS_getppid 22` (21 is the last one used).
2. **Table.** In `kernel/syscall.c`, declare `extern uint64 sys_getppid(void);` and add
   `[SYS_getppid] sys_getppid,` to `syscalls[]`.
3. **Handler.** The parent pointer `p->parent` is protected by the lock `wait_lock` in
   `kernel/proc.c` (a parent may exit and the child be re-parented concurrently), so put the
   logic there and declare `int getppid(void);` in `kernel/defs.h`:

```c
// kernel/proc.c
int
getppid(void)
{
  struct proc *p = myproc();
  int ppid = 0;
  acquire(&wait_lock);
  if(p->parent)
    ppid = p->parent->pid;
  release(&wait_lock);
  return ppid;
}

// kernel/sysproc.c
uint64
sys_getppid(void)
{
  return getppid();
}
```

4. **User side.** Add `int getppid(void);` to `user/user.h` and `entry("getppid");` to
   `user/usys.pl`, which generates the stub.
5. **Program.** Write `user/ppid.c` and add `$U/_ppid` to `UPROGS` in the `Makefile`:

```c
#include "kernel/types.h"
#include "user/user.h"

int
main(void)
{
  printf("my pid is %d, my parent's pid is %d\n", getpid(), getppid());
  exit(0);
}
```

```text
$ make qemu
...
init: starting sh
$ ppid
my pid is 3, my parent's pid is 2
```

**Check.** `init` is PID 1, the shell it forks is PID 2, and the shell forks PID 3 to run
`ppid`, whose parent is the shell: the output is right. If you forget step 4, the build fails at
link time with `undefined reference to 'getppid'`; if you forget step 2, the call returns -1
and the kernel prints `3 ppid: unknown sys call 22`.
:::

## Interrupts: timers and devices

Device interrupts on the `virt` board arrive through the **PLIC** (Platform-Level Interrupt
Controller). Each device has a source number (the UART is 10, the first virtio disk is 1). The
PLIC has a **priority** for each source, an **enable** bit per source per hart, and a
**threshold** per hart. When an enabled source with priority above the threshold is pending, the
PLIC raises the hart's external interrupt line, which appears as `scause` interrupt code 9. The
kernel then **claims** the interrupt (reads a PLIC register, which returns the highest-priority
pending source and clears its pending bit), handles the device, and **completes** it (writes the
source number back), after which that source may interrupt again.

xv6's `devintr()` returns 1 for a device interrupt, 2 for a timer interrupt and 0 for anything
else:

```c
int
devintr()
{
  uint64 scause = r_scause();

  if(scause == 0x8000000000000009L){
    // this is a supervisor external interrupt, via PLIC.
    int irq = plic_claim();
    if(irq == UART0_IRQ){
      uartintr();
    } else if(irq == VIRTIO0_IRQ){
      virtio_disk_intr();
    } else if(irq){
      printf("unexpected interrupt irq=%d\n", irq);
    }
    if(irq)
      plic_complete(irq);
    return 1;
  } else if(scause == 0x8000000000000005L){
    // timer interrupt.
    clockintr();
    return 2;
  } else {
    return 0;
  }
}
```

`clockintr` increments the global `ticks` counter, wakes processes sleeping in `sys_sleep`, and
schedules the next timer interrupt about a tenth of a second later. Back in `usertrap`, a return
value of 2 makes the process call `yield()`, giving up the CPU: this is the **preemption** from
sys-241, and it is the only reason a process in an infinite loop cannot keep the CPU forever.
(In xv6 versions before the `sstc` extension, the timer interrupt went to M-mode, and a small
M-mode handler forwarded it as a *software* interrupt, scause code 1.)

Traps can also happen while the kernel itself is running. Then `stvec` points at `kernelvec`,
which saves registers on the current kernel stack and calls `kerneltrap()`. Kernel traps are
always interrupts in a correct kernel: an exception in kernel code is a kernel bug, and
`kerneltrap` panics. If a timer interrupt arrives while a process's kernel thread is running,
`kerneltrap` also calls `yield()`.

Interrupts arriving at arbitrary moments create the same races as threads (sys-241, lesson 4).
Suppose kernel code holds a spinlock and an interrupt handler on the same hart tries to take
the same lock: the handler spins forever, because the code that would release the lock cannot
run until the handler returns. xv6's rule is therefore that **a hart holding any spinlock has
interrupts disabled**. `acquire` calls `push_off()`, which turns interrupts off and counts how
deeply nested the locks are; `release` calls `pop_off()`, which turns them back on only when the
count returns to zero, and only if they were on to begin with.

The hart decides whether to take an interrupt with a simple rule. An S-level interrupt is taken
when its bit is set in both **`sip`** (pending) and **`sie`** (enabled per source), and either the
hart is in U-mode, or it is in S-mode with `sstatus.SIE = 1`. If several are ready, the order is
external, then software, then timer.

```python run
SEI, SSI, STI = 9, 1, 5        # bit numbers in sip / sie
PRIORITY = [SEI, SSI, STI]     # highest first

def interrupt_to_take(mode, sstatus_sie, sie, sip):
    if mode == "S" and not sstatus_sie:
        return None                      # globally disabled in the kernel
    for bit in PRIORITY:
        if (sie >> bit) & 1 and (sip >> bit) & 1:
            return {SEI: "external", SSI: "software", STI: "timer"}[bit]
    return None

all_on = (1 << SEI) | (1 << SSI) | (1 << STI)
cases = [("U", 0, all_on, 1 << STI),            # user mode: SIE does not matter
         ("S", 0, all_on, 1 << STI),            # kernel with interrupts off: stays pending
         ("S", 1, all_on, (1 << STI) | (1 << SEI)),
         ("S", 1, 1 << STI, 1 << SEI)]          # disk pending but not enabled in sie
for mode, gie, sie, sip in cases:
    print(f"mode {mode}, SIE={gie}, sie={sie:#05x}, sip={sip:#05x} -> "
          f"{interrupt_to_take(mode, gie, sie, sip)}")
```

:::example A timer tick in the middle of a loop
**Problem.** A user process runs `for(;;) x++;`. Trace what happens when the timer fires.

**Plan.** Follow the hardware, `uservec`, `usertrap`, `devintr`, `yield`, and the return.

**Solution.**

1. The hart is in U-mode, so the pending timer interrupt is taken at once, between two
   instructions. Hardware: `sepc` = address of the next loop instruction, `scause` =
   `0x8000000000000005`, `SPP` = U, `SIE` cleared, PC = `stvec` = `uservec`.
2. `uservec` saves all registers in the trapframe, loads the kernel stack and page table and
   jumps to `usertrap`.
3. `usertrap` saves `sepc` in `trapframe->epc`. `scause` is not 8, so it calls `devintr`, which
   recognises the timer, calls `clockintr` (incrementing `ticks`) and returns 2.
4. `which_dev == 2`, so `usertrap` calls `yield()`: the process becomes `RUNNABLE` and the hart
   switches to the scheduler, which may run other processes for a while (lesson 3).
5. Eventually the scheduler picks this process again; `yield` returns into `usertrap`, which
   calls `usertrapret`. `epc` was **not** incremented (this was not an `ecall`), so `sret` resumes
   at exactly the interrupted instruction.

**Check.** The loop never notices: all its registers come back from the trapframe and it
continues where it was. The only visible effect is time passing. Had `usertrap` added 4 to `epc`
for every trap, an interrupt would skip one instruction of the loop at random, a nightmare bug.
:::

:::warning Common mistakes
1. **Forgetting `epc += 4` for system calls** (the program makes the call again forever), or
   adding it for interrupts and faults (an instruction is skipped).
2. **Re-enabling interrupts before saving `sepc`, `scause` and `sstatus`.** A nested trap
   overwrites them. `usertrap` calls `intr_on()` only after it has copied what it needs.
3. **Dereferencing a user pointer in the kernel.** Always go through `copyin`, `copyout` or
   `argstr`, which check the user's page table. A pointer that points into the kernel is the
   classic privilege-escalation exploit.
4. **Trusting the system-call number.** Check it is in range and that the table slot is filled.
5. **Thinking the hardware saves registers.** On RISC-V it saves only the PC (in `sepc`) and a
   few status bits. Everything else is the trap code's job.
6. **Taking a spinlock with interrupts enabled.** If an interrupt handler on the same hart wants
   the same lock, the hart deadlocks with itself. Turn interrupts off for as long as any lock is
   held.
7. **Forgetting one of the files when adding a system call.** The number, the table entry, the
   handler, the user declaration, the stub and the `UPROGS` line must all be there.
:::

:::quiz Quick check
- q: "`scause` holds `0x000000000000000f` after a trap. What happened?"
  options: ["A timer interrupt", "A store page fault", "A system call from user mode", "An illegal instruction"]
  answer: B
  solution: |
    1. Bit 63 is 0, so it is an exception, not an interrupt (A is out).
    2. The code is `0xf` = 15, which is a **store page fault** (B): a store to a page that is unmapped or not writable.
    3. A system call is code 8 (C) and an illegal instruction is code 2 (D).
- q: "Which of these does the RISC-V hardware itself do when it takes a trap into S-mode? Select all that apply."
  type: multi
  options: ["Saves the PC in `sepc`", "Saves the 31 general-purpose registers", "Clears `sstatus.SIE`, disabling interrupts", "Switches `satp` to the kernel page table", "Jumps to the address in `stvec`"]
  answer: [A, C, E]
  solution: |
    1. The hardware writes `sepc` (A), copies SIE into SPIE and clears SIE (C), records SPP and the cause, and jumps to `stvec` (E).
    2. It does not save general-purpose registers (B): `uservec` stores them in the trapframe.
    3. It does not change `satp` (D): `uservec` loads the kernel page table, which is why the trampoline must be mapped at the same address in both tables.
- q: "Why is the trampoline page mapped at the same virtual address in the kernel page table and in every user page table?"
  options: ["To save memory", "Because `uservec` switches `satp` while running, so the next instruction is fetched through the new table and must be at the same address in both", "So user programs can call kernel functions directly", "Because the hardware requires `stvec` to point at the top of memory"]
  answer: B
  solution: |
    1. `uservec` executes `csrw satp, t1` and then continues with the next instruction.
    2. That instruction's address is translated through the new (kernel) table, so the code must be mapped there at the very same address. So **B**.
    3. C is wrong: the page is mapped without the `U` bit, so user code cannot execute it. A and D are not the reason: there is no such hardware rule.
- q: "In `usertrap`, why does xv6 call `intr_on()` only after copying `sepc` into the trapframe?"
  options: ["Interrupts cannot be enabled in S-mode", "A nested interrupt would overwrite `sepc`, `scause` and `sstatus` before the kernel saved them", "Because `syscall()` needs interrupts off", "To make system calls faster"]
  answer: B
  solution: |
    1. Any trap overwrites the single set of `sepc`, `scause` and `sstatus` registers.
    2. If an interrupt arrived before the kernel had saved the user's `sepc`, the return address would be lost. So the kernel saves first, then enables interrupts: **B**.
    3. A is false (the kernel runs with interrupts on most of the time); C is false (`syscall()` runs with interrupts on, so a long system call can be preempted).
:::

## Exercises

:::exercise [easy] Decode `scause`
Write `decode(scause)` returning a pair `(kind, code)` where `kind` is `"interrupt"` if bit 63 is
set and `"exception"` otherwise, and `code` is the value of the other 63 bits. Then write
`describe(scause)` returning `"syscall"` for an ecall from U-mode, `"page fault"` for codes
12, 13 and 15 (exceptions), `"timer"` for interrupt code 5, `"device"` for interrupt code 9, and
`"other"` for anything else.

```python starter
def decode(scause):
    pass

def describe(scause):
    pass
```

```python tests
assert decode(8) == ("exception", 8)
assert decode(0x8000000000000005) == ("interrupt", 5)
assert decode(0x8000000000000009) == ("interrupt", 9)
assert describe(8) == "syscall"
assert describe(9) == "other", "ecall from S-mode is not a user system call"
assert describe(13) == "page fault" and describe(15) == "page fault" and describe(12) == "page fault"
assert describe(0x8000000000000005) == "timer"
assert describe(0x8000000000000009) == "device"
assert describe(5) == "other", "exception 5 is a load access fault, not a timer"
assert describe(0x800000000000000d) == "other", "interrupt 13 is not a page fault"
```

:::solution
```python
def decode(scause):
    kind = "interrupt" if scause >> 63 else "exception"
    return kind, scause & ((1 << 63) - 1)

def describe(scause):
    kind, code = decode(scause)
    if kind == "exception":
        if code == 8:
            return "syscall"
        if code in (12, 13, 15):
            return "page fault"
    else:
        if code == 5:
            return "timer"
        if code == 9:
            return "device"
    return "other"
```
The same number means different things for interrupts and exceptions (5 is a timer interrupt
*or* a load access fault), so the interrupt bit must be checked first. This is why `devintr`
compares the full 64-bit value, `0x8000000000000005L`, not just the low bits.
:::
:::

:::exercise [easy] Generate the stubs
`user/usys.pl` writes one assembly stub per system call. Write `stub(name)` returning the stub
for `name` as a string exactly like this (the number is written symbolically as `SYS_<name>`,
lines separated by `"\n"`, ending with a newline):

```text
.global write
write:
 li a7, SYS_write
 ecall
 ret
```

Then write `usys(names)` that joins the stubs for a list of names.

```python starter
def stub(name):
    pass

def usys(names):
    pass
```

```python tests
assert stub("write") == ".global write\nwrite:\n li a7, SYS_write\n ecall\n ret\n"
assert stub("getppid").splitlines()[2] == " li a7, SYS_getppid"
assert usys(["fork", "exit"]) == stub("fork") + stub("exit")
assert usys([]) == ""
assert usys(["trace"]).count("ecall") == 1
```

:::solution
```python
def stub(name):
    return f".global {name}\n{name}:\n li a7, SYS_{name}\n ecall\n ret\n"

def usys(names):
    return "".join(stub(n) for n in names)
```
Generating the stubs from one list keeps user space and the kernel in step: the same names
appear in `kernel/syscall.h`, so a mismatch shows up as a build error rather than a wrong call.
The stub needs no code for arguments because the C calling convention already put them in
`a0` to `a5`, exactly where the kernel's `argint` looks for them.
:::
:::

:::exercise [medium] A dispatcher with tracing
The first project lab adds `trace(mask)`: after it is called, every system call whose number's
bit is set in the process's mask is logged as `"<pid>: syscall <name> -> <return value>"`.
Write `syscall(proc, table, names, log)` where `proc` is a dict with keys `pid`, `mask` and
`tf` (the trapframe, a dict with `a0`..`a5` and `a7`), `table` maps numbers to handler
functions taking `proc` and returning an int, and `names` maps numbers to names. Set
`proc["tf"]["a0"]` to the result; unknown numbers (not in `table`, or not positive) give -1 and
append `"<pid>: unknown sys call <num>"` to `log`. Traced calls append their line to `log`
(unknown calls are never traced).

```python starter
def syscall(proc, table, names, log):
    pass
```

```python tests
def sys_getpid(p): return p["pid"]
def sys_trace(p):
    p["mask"] = p["tf"]["a0"]
    return 0
def sys_write(p): return p["tf"]["a2"]
table = {11: sys_getpid, 16: sys_write, 22: sys_trace}
names = {11: "getpid", 16: "write", 22: "trace"}
p = {"pid": 3, "mask": 0, "tf": {"a0": 0, "a1": 0, "a2": 0, "a7": 11}}
log = []
syscall(p, table, names, log)
assert p["tf"]["a0"] == 3 and log == [], "not traced yet"
p["tf"].update(a0=(1 << 16) | (1 << 22), a7=22)
syscall(p, table, names, log)
assert p["mask"] == (1 << 16) | (1 << 22)
assert log == ["3: syscall trace -> 0"], "trace itself is traced once its bit is set"
p["tf"].update(a0=1, a1=0x1000, a2=5, a7=16)
syscall(p, table, names, log)
assert p["tf"]["a0"] == 5 and log[-1] == "3: syscall write -> 5"
p["tf"]["a7"] = 11
syscall(p, table, names, log)
assert len(log) == 2, "getpid's bit is not in the mask"
p["tf"]["a7"] = 99
syscall(p, table, names, log)
assert p["tf"]["a0"] == -1 and log[-1] == "3: unknown sys call 99"
p["tf"]["a7"] = 0
syscall(p, table, names, log)
assert p["tf"]["a0"] == -1 and log[-1] == "3: unknown sys call 0"
```

:::hint
Read `num` from `a7` first. Call the handler, store its result in `a0`, *then* check the mask:
the handler may have changed the mask (as `trace` itself does). Test the bit with
`(mask >> num) & 1`.
:::

:::solution
```python
def syscall(proc, table, names, log):
    tf = proc["tf"]
    num = tf["a7"]
    if num > 0 and num in table:
        ret = table[num](proc)
        tf["a0"] = ret
        if (proc["mask"] >> num) & 1:
            log.append(f"{proc['pid']}: syscall {names[num]} -> {ret}")
    else:
        log.append(f"{proc['pid']}: unknown sys call {num}")
        tf["a0"] = -1
```
In the real lab the mask lives in `struct proc`, is set by `sys_trace`, and must be copied by
`fork` to the child (so `trace 32 grep hello README` traces `grep`, which is a child of the
shell's child). Note that we must read `a7` *before* calling the handler: the result overwrites
`a0`, and a handler such as `exec` replaces the whole trapframe.
:::
:::

:::exercise [medium] Never trust a user pointer
Model user memory as a `bytearray` `mem` of size `sz` (valid user addresses are `0` to `sz - 1`).
Write `fetchstr(mem, sz, addr, maxlen)` that returns the NUL-terminated string at `addr`
(decoded as ASCII, without the NUL) or -1 if any byte it would read lies outside user memory or
no NUL appears within `maxlen` bytes. Write `copyout(mem, sz, dst, data)` that copies the bytes
`data` to `dst` and returns 0, or returns -1 **without writing anything** if any part would fall
outside user memory. Be careful with huge and negative addresses.

```python starter
def fetchstr(mem, sz, addr, maxlen):
    pass

def copyout(mem, sz, dst, data):
    pass
```

```python tests
mem = bytearray(b"/init\x00hello\x00" + b"x" * 20)
sz = len(mem)
assert fetchstr(mem, sz, 0, 64) == "/init"
assert fetchstr(mem, sz, 6, 64) == "hello"
assert fetchstr(mem, sz, 12, 64) == -1, "runs off the end of user memory without a NUL"
assert fetchstr(mem, sz, 0, 3) == -1, "no NUL within maxlen"
assert fetchstr(mem, sz, 0, 6) == "/init", "the NUL is the 6th byte"
assert fetchstr(mem, sz, sz, 10) == -1
assert fetchstr(mem, sz, -1, 10) == -1, "negative addresses are not user memory"
assert fetchstr(mem, sz, 2**64 - 1, 10) == -1
before = bytes(mem)
assert copyout(mem, sz, sz - 2, b"abc") == -1 and bytes(mem) == before, "no partial writes"
assert copyout(mem, sz, 2**64 - 2, b"abc") == -1, "an address that wraps around"
assert copyout(mem, sz, -2, b"ab") == -1
assert copyout(mem, sz, 6, b"HELLO") == 0 and fetchstr(mem, sz, 6, 64) == "HELLO"
assert copyout(mem, sz, sz - 3, b"end") == 0 and mem[-3:] == b"end"
assert copyout(mem, sz, 0, b"") == 0
```

:::hint
For `copyout`, check `0 <= dst` and `dst + len(data) <= sz` before writing. In C you would have
to worry that `dst + len` overflows a 64-bit integer and wraps to a small number; Python integers
do not wrap, but the test with `2**64 - 2` checks you are not relying on a wrap-around.
:::

:::solution
```python
def fetchstr(mem, sz, addr, maxlen):
    if addr < 0:
        return -1
    out = bytearray()
    for i in range(maxlen):
        a = addr + i
        if a >= sz:
            return -1
        if mem[a] == 0:
            return out.decode("ascii")
        out.append(mem[a])
    return -1

def copyout(mem, sz, dst, data):
    n = len(data)
    if dst < 0 or dst > sz or n > sz - dst:
        return -1
    mem[dst:dst + n] = data
    return 0
```
Writing the bound as `n > sz - dst` (after checking `dst <= sz`) is the C-safe form: `dst + n`
can overflow when a hostile program passes an address near $2^{64}$, wrapping to a small value
that passes a naive `dst + n <= sz` check. xv6's real `copyout` also checks each page in the
user's page table, since user memory need not be contiguous. Checking everything before
writing anything means a failed call leaves no half-written data behind.
:::
:::

:::exercise [hard] Make the round trip exact
Complete a model of xv6's trap path on a simulated register file. `cpu` is a dict with the 31
registers in `REGS` plus `pc`, `mode`, `sepc` and `sscratch`. Write `uservec(cpu, tf)`, which saves
every register of `REGS` into the trapframe dict `tf` (using `sscratch` the way xv6 does: only
`a0` may be stashed there before `tf` is "in hand"), and `userret(cpu, tf)`, which restores them,
sets `sepc` from `tf["epc"]` and performs `sret` (mode `"U"`, `pc = sepc`). The provided `trap`
function plays the hardware and `usertrap`, and trashes registers like real kernel code. Your
two functions must make every system call invisible except for `a0` and the PC.

```python starter
REGS = ["ra", "sp", "gp", "tp"] + [f"t{i}" for i in range(7)] + \
       [f"s{i}" for i in range(12)] + [f"a{i}" for i in range(8)]

def uservec(cpu, tf):
    pass

def userret(cpu, tf):
    pass

def trap(cpu, tf, handlers):
    """Hardware + usertrap. Provided: do not change."""
    is_syscall = cpu["pending"] is None
    cpu["sepc"], cpu["mode"] = cpu["pc"], "S"
    uservec(cpu, tf)
    tf["epc"] = cpu["sepc"]
    for r in REGS:
        cpu[r] = -7                       # kernel code reuses every register
    if is_syscall:
        tf["epc"] += 4
        tf["a0"] = handlers[tf["a7"]](tf)
    cpu["pending"] = None
    userret(cpu, tf)
```

```python tests
import random
def fresh():
    cpu = {r: random.randrange(1, 10**9) for r in REGS}
    cpu.update(pc=0x100, mode="U", sepc=0, sscratch=0, pending=None)
    return cpu
handlers = {1: lambda tf: tf["a0"] + tf["a1"], 2: lambda tf: 0}
cpu, tf = fresh(), {}
cpu.update(a0=40, a1=2, a7=1)
before = dict(cpu)
trap(cpu, tf, handlers)
assert cpu["mode"] == "U" and cpu["pc"] == 0x104, "return after the ecall"
assert cpu["a0"] == 42, "the result is in a0"
for r in REGS:
    if r != "a0":
        assert cpu[r] == before[r], f"register {r} was not restored"
cpu2, tf2 = fresh(), {}
cpu2["pending"] = "timer"
before2 = dict(cpu2)
trap(cpu2, tf2, handlers)
assert cpu2["pc"] == 0x100, "an interrupt resumes at the same instruction"
for r in REGS:
    assert cpu2[r] == before2[r], f"interrupt changed {r}"
```

:::hint
`uservec` order: first copy `a0` into `cpu["sscratch"]`; then store every register in `tf`;
finally store `sscratch` (the real user `a0`) into `tf["a0"]`. In this model `tf` is a Python
dict you already hold, so the `sscratch` step looks unnecessary, but do it in xv6's order: in
the real code, `a0` is overwritten with the trapframe's address before the stores. `userret`
must restore *every* register, then set `sepc`, mode and `pc`.
:::

:::solution
```python
REGS = ["ra", "sp", "gp", "tp"] + [f"t{i}" for i in range(7)] + \
       [f"s{i}" for i in range(12)] + [f"a{i}" for i in range(8)]

def uservec(cpu, tf):
    cpu["sscratch"] = cpu["a0"]          # csrw sscratch, a0
    cpu["a0"] = "TRAPFRAME"              # li a0, TRAPFRAME (a0 now addresses tf)
    for r in REGS:
        if r != "a0":
            tf[r] = cpu[r]               # sd r, off(a0)
    tf["a0"] = cpu["sscratch"]           # csrr t0, sscratch; sd t0, 112(a0)

def userret(cpu, tf):
    for r in REGS:
        cpu[r] = tf[r]                   # ld r, off(a0) for every register (a0 last)
    cpu["sepc"] = tf["epc"]              # csrw sepc (usertrapret)
    cpu["mode"], cpu["pc"] = "U", cpu["sepc"]   # sret

def trap(cpu, tf, handlers):
    """Hardware + usertrap. Provided: do not change."""
    is_syscall = cpu["pending"] is None
    cpu["sepc"], cpu["mode"] = cpu["pc"], "S"
    uservec(cpu, tf)
    tf["epc"] = cpu["sepc"]
    for r in REGS:
        cpu[r] = -7
    if is_syscall:
        tf["epc"] += 4
        tf["a0"] = handlers[tf["a7"]](tf)
    cpu["pending"] = None
    userret(cpu, tf)
```
The tests check both directions of the contract: a system call changes exactly `a0` and moves
the PC past the `ecall`; an interrupt changes nothing at all. Saving *all* registers, not just
the callee-saved ones, is essential here, unlike in a function call: an interrupt can strike
between any two instructions, so the user code has no chance to save its caller-saved
registers first. (Contrast lesson 3's context switch, which happens at a function call and so
saves only the callee-saved registers.)
:::
:::

:::exercise [hard] A tiny PLIC
Model the PLIC for one hart. `Plic(priorities)` takes a dict from source number to priority
(0 means "never interrupts"). Implement `enable(src)`, `set_threshold(t)`, `raise_irq(src)` (mark
pending), `line()` (True when some enabled, pending, not-in-service source has priority **greater
than** the threshold), `claim()` (return that source with the highest priority, ties broken by the
**lowest** source number, clear its pending bit and mark it in service; return 0 if none), and
`complete(src)` (it is no longer in service). A source that is in service may become pending
again but is not claimable until completed.

```python starter
class Plic:
    def __init__(self, priorities):
        pass

    def enable(self, src):
        pass

    def set_threshold(self, t):
        pass

    def raise_irq(self, src):
        pass

    def line(self):
        pass

    def claim(self):
        pass

    def complete(self, src):
        pass
```

```python tests
p = Plic({1: 1, 10: 1, 3: 5, 7: 0})
for s in (1, 10, 3, 7):
    p.enable(s)
assert not p.line() and p.claim() == 0
p.raise_irq(10); p.raise_irq(1)
assert p.line()
assert p.claim() == 1, "equal priority: lowest source number first"
assert p.claim() == 10
assert p.claim() == 0 and not p.line()
p.raise_irq(10)
assert p.claim() == 0, "10 is still in service"
p.complete(10)
assert p.claim() == 10, "pending again after completion"
p.complete(10); p.complete(1)
p.raise_irq(1); p.raise_irq(3)
assert p.claim() == 3, "higher priority wins"
p.complete(3)
p.set_threshold(1)
assert not p.line(), "priority 1 is not above threshold 1"
assert p.claim() == 0
p.set_threshold(0)
assert p.claim() == 1
p.complete(1)
p.raise_irq(7)
assert not p.line(), "priority 0 never interrupts"
q = Plic({4: 2})
q.raise_irq(4)
assert not q.line(), "not enabled"
q.enable(4)
assert q.line() and q.claim() == 4
```

:::hint
Keep three sets: `enabled`, `pending` and `in_service`. A source is a candidate if it is in
`enabled` and `pending`, not in `in_service`, and its priority exceeds the threshold. Pick with
`min(candidates, key=lambda s: (-prio[s], s))`.
:::

:::solution
```python
class Plic:
    def __init__(self, priorities):
        self.prio = dict(priorities)
        self.enabled, self.pending, self.in_service = set(), set(), set()
        self.threshold = 0

    def enable(self, src):
        self.enabled.add(src)

    def set_threshold(self, t):
        self.threshold = t

    def raise_irq(self, src):
        self.pending.add(src)

    def _candidates(self):
        return [s for s in self.pending
                if s in self.enabled and s not in self.in_service
                and self.prio.get(s, 0) > self.threshold]

    def line(self):
        return bool(self._candidates())

    def claim(self):
        c = self._candidates()
        if not c:
            return 0
        src = min(c, key=lambda s: (-self.prio[s], s))
        self.pending.discard(src)
        self.in_service.add(src)
        return src

    def complete(self, src):
        self.in_service.discard(src)
```
The claim/complete handshake is what lets a driver run with interrupts enabled without being
re-entered by its own device: until the driver writes the completion, the PLIC will not hand that
source out again, even if the device raises it. xv6's `devintr` does exactly claim, handle,
complete. The threshold lets a hart ignore low-priority devices while doing urgent work.
:::
:::

:::summary
- A **trap** is an exception, a system call (`ecall`, exception code 8 from U-mode) or an asynchronous **interrupt**; `scause` says which (bit 63 set for interrupts), `sepc` where, `stval` what address.
- On a trap the hardware only saves the PC, records the old mode and interrupt-enable bit, disables interrupts and jumps to `stvec`. Saving registers, switching stacks and switching page tables are software's job.
- xv6 enters the kernel through `uservec` on the **trampoline** page (mapped at the same address in every page table), which saves all 31 registers in the per-process **trapframe** using `sscratch`, loads the kernel stack and page table and calls `usertrap`. `usertrapret` and `userret` reverse it and end with `sret`.
- `syscall()` dispatches on `a7` through a bounds-checked table; handlers fetch arguments from the trapframe with `argint`, `argaddr` and `argstr`, return a value into `a0`, and touch user memory only through `copyin` and `copyout`. System calls add 4 to the saved PC; interrupts do not.
- Adding a system call means a number, a table entry, a handler, a user declaration, a stub and (for a test program) a build entry.
- Device interrupts arrive through the PLIC with claim and complete; timer interrupts drive `ticks` and preemption through `yield`. A hart holding a spinlock keeps interrupts off (`push_off`/`pop_off`) to avoid deadlocking with its own handlers.
:::
