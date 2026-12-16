---
title: "Booting and the kernel"
minutes: 90
objectives:
  - "Trace what a RISC-V machine does from power-on to the first instruction of a kernel"
  - "Explain the RISC-V privilege modes M, S and U and the control registers that switch between them"
  - "Read the boot code of the xv6 teaching kernel and say why each step comes in the order it does"
  - "Explain how the kernel creates the very first user process and starts the other CPU cores"
---

Press the power button and a processor starts with every register in a fixed state, no
operating system, no files, no processes, and no idea what is in memory. A few hundred
milliseconds later you see a shell prompt. Somewhere in between, a program had to set up the
stack it runs on, switch the processor into the right mode, build the page tables that every
later memory access goes through, start the other cores, and then conjure the first process
out of nothing, because every other process is made by `fork` and `fork` needs a parent. In
this lesson you follow that path instruction by instruction in **xv6**, a small Unix-like
teaching kernel for 64-bit RISC-V written at MIT by Russ Cox, Frans Kaashoek and Robert Morris.
xv6 is about 6,000 lines of C and assembly, small enough to read in a week, and the whole of
this module (and its project) is built around reading and extending it.

## From power-on to the first instruction

When a processor comes out of **reset**, its program counter is loaded with a fixed address,
the **reset vector**, chosen by the chip designer. Whatever is stored there runs first. On a
real board that is usually a tiny program in read-only memory (**ROM**), which loads a bigger
program, the **firmware**, from flash memory. The firmware initialises the hardware (memory
controllers, clocks), finds a **boot loader** on a disk or network, and the boot loader loads the
kernel. On a PC the firmware is **UEFI** (older machines used the **BIOS**); on RISC-V boards it
is commonly a chain such as U-Boot plus **OpenSBI**, a small resident program that stays in
memory after boot and offers services to the kernel through the **Supervisor Binary Interface**
(SBI).

xv6 runs on **QEMU**, a machine emulator, pretending to be a board called `virt`. QEMU skips
most of the chain. Its reset vector is at address `0x1000`, where it places a handful of
instructions that jump to `0x80000000`, the start of RAM. With the option `-bios none`, QEMU
loads the xv6 kernel itself at `0x80000000`, so the kernel's first instruction is the second
thing the machine ever runs.

```text
$ make qemu
qemu-system-riscv64 -machine virt -bios none -kernel kernel/kernel -m 128M -smp 3 -nographic \
    -drive file=fs.img,if=none,format=raw,id=x0 -device virtio-blk-device,drive=x0,bus=virtio-mmio-bus.0

xv6 kernel is booting

hart 2 starting
hart 1 starting
init: starting sh
$
```

`-smp 3` gives the machine three **harts** (RISC-V's word for a hardware thread, roughly a CPU
core). `-m 128M` gives it 128 MiB of RAM. The `virt` board's **memory map** says which
physical addresses are RAM and which are devices. Device registers live at fixed addresses, and
the kernel talks to a device by loading from and storing to them: this is **memory-mapped
I/O**.

```python run
# The physical memory map of QEMU's "virt" board, as xv6 uses it (kernel/memlayout.h).
MEMMAP = [
    (0x00001000, 0x00001000, "boot ROM (reset vector)"),
    (0x02000000, 0x00010000, "CLINT: core-local timer and software interrupts"),
    (0x0C000000, 0x00400000, "PLIC: platform interrupt controller"),
    (0x10000000, 0x00000100, "UART0: the serial console"),
    (0x10001000, 0x00001000, "VIRTIO0: the virtual disk"),
    (0x80000000, 128 << 20,  "RAM: the kernel is loaded at its start"),
]

def what_is(addr):
    for base, size, name in MEMMAP:
        if base <= addr < base + size:
            return f"{name} (offset {addr - base:#x})"
    return "nothing: an access here faults"

for a in [0x1000, 0x10000000, 0x10000005, 0x0C201004, 0x80000000, 0x87FFFFFF, 0x88000000, 0x0]:
    print(f"{a:#012x}  {what_is(a)}")
```

Writing a byte to `0x10000000` sends it out of the serial port: that is how every character of
`xv6 kernel is booting` reaches your terminal. Address `0x88000000` is just past the end of
128 MiB of RAM, and xv6 calls it `PHYSTOP`.

How does the kernel end up at exactly `0x80000000`? The **linker script** `kernel/kernel.ld`
tells the linker to place the code there and to start at the symbol `_entry`:

```text
OUTPUT_ARCH( "riscv" )
ENTRY( _entry )

SECTIONS
{
  . = 0x80000000;
  .text : {
    *(.text .text.*)
    . = ALIGN(0x1000);
    _trampoline = .;
    *(trampsec)
    . = ALIGN(0x1000);
    PROVIDE(etext = .);
  }
  ...
  PROVIDE(end = .);
}
```

The kernel is an ordinary **ELF** executable (Executable and Linkable Format, the file format
of Linux programs), and `ENTRY(_entry)` records `_entry` as its entry point. `etext` and `end`
are symbols the kernel uses later to find where its code ends and where free memory begins.

## Privilege modes and control registers

RISC-V defines three **privilege modes**. Each instruction runs in exactly one of them, and the
mode decides what it may touch.

| Mode | Name | Who runs there | May use |
|---|---|---|---|
| **M** | machine | firmware (OpenSBI), and xv6's first few instructions | everything, including physical memory protection |
| **S** | supervisor | the kernel | page tables, trap handling for S and U |
| **U** | user | ordinary programs | only ordinary instructions; anything else traps |

A hart always starts in M-mode. Extra machine state lives in **control and status registers**
(**CSRs**), read and written with special instructions such as `csrr` (read) and `csrw` (write).
Each CSR name starts with the mode that owns it. The ones you need for booting:

| CSR | Holds |
|---|---|
| `mhartid` | this hart's number: 0, 1, 2, ... (read-only) |
| `mstatus` | status bits, including **MPP** (bits 12–11): the mode to return to on `mret` |
| `mepc` | the address to return to on `mret` |
| `medeleg`, `mideleg` | which exceptions and interrupts are **delegated** to S-mode instead of M-mode |
| `satp` | the root of the page table and the paging mode (0 means paging off) |
| `tp` | not a CSR but an ordinary register; xv6 keeps the hart ID there |

The key trick is that there is no instruction "switch to S-mode". Instead, the instruction
`mret` ("return from a machine-mode trap") does three things at once: it sets the mode to the
value in `mstatus.MPP`, sets the program counter to `mepc`, and restores the interrupt-enable
bit. It was designed for returning from a trap, but nothing stops you from using it when there
was no trap: fill in `MPP` and `mepc` and execute `mret`, and you "return" to a place you have
never been. Every kernel on RISC-V enters S-mode this way, and in lesson 2 you will see the
kernel enter U-mode by the same trick with `sret`.

The MPP field encodes the mode as 0 for U, 1 for S and 3 for M (2 is reserved). This model of
one hart shows exactly what `mret` does to its state:

```python run
MODES = {0: "U", 1: "S", 3: "M"}
MPP_SHIFT, MPP_MASK = 11, 3 << 11
MIE, MPIE = 1 << 3, 1 << 7

class Hart:
    def __init__(self, hartid):
        self.mode = "M"                    # every hart starts in machine mode
        self.pc = 0x80000000
        self.csr = {"mhartid": hartid, "mstatus": 0, "mepc": 0, "satp": 0,
                    "medeleg": 0, "mideleg": 0}

    def mret(self):
        st = self.csr["mstatus"]
        self.mode = MODES[(st & MPP_MASK) >> MPP_SHIFT]   # 1. mode <- MPP
        self.pc = self.csr["mepc"]                         # 2. pc   <- mepc
        st = (st | MIE) if st & MPIE else (st & ~MIE)      # 3. MIE  <- MPIE
        st |= MPIE                                         #    MPIE <- 1
        st &= ~MPP_MASK                                    #    MPP  <- U (0)
        self.csr["mstatus"] = st

h = Hart(0)
main_addr = 0x80000F2A                    # wherever the linker put main()
# What xv6's start() does, register by register:
st = h.csr["mstatus"]
st = (st & ~MPP_MASK) | (1 << MPP_SHIFT)  # MPP = S
h.csr["mstatus"] = st
h.csr["mepc"] = main_addr
h.csr["satp"] = 0                         # paging off for now
h.csr["medeleg"] = h.csr["mideleg"] = 0xFFFF   # hand all traps to S-mode
print(f"before mret: mode {h.mode}, pc {h.pc:#x}, mstatus {h.csr['mstatus']:#06x}")
h.mret()
print(f"after  mret: mode {h.mode}, pc {h.pc:#x}, mstatus {h.csr['mstatus']:#06x}")
```

After `mret` the hart is in S-mode and running `main`, and MPP has been reset to U. That reset
is deliberate: a second, accidental `mret` would land in the least privileged mode, never the
most.

## Inside xv6's boot code: `entry.S` and `start.c`

The first instructions are in `kernel/entry.S`. C code needs a stack, and at this moment nobody
has set one up, so the very first job is to point the **stack pointer** `sp` at some memory.
Each hart needs its own stack, because all the harts run this code at the same time.

```text
# kernel/entry.S: qemu jumps here, in machine mode, on every hart.
        .section .text
        .global _entry
_entry:
        # set up a stack for C.
        # stack0 is declared in start.c, with a 4096-byte stack per CPU.
        # sp = stack0 + (hartid * 4096)
        la sp, stack0
        li a0, 1024*4
        csrr a1, mhartid
        addi a1, a1, 1
        mul a0, a0, a1
        add sp, sp, a0
        # jump to start() in start.c
        call start
spin:
        j spin
```

The comment says `hartid * 4096`, but the code adds 1 to the hart ID before multiplying. Stacks
**grow downward**: a push stores below `sp`. So hart 0's stack occupies the bytes
`[stack0, stack0 + 4096)` and its `sp` must start at the *top*, `stack0 + 4096`. In C, `stack0`
is just an array: `__attribute__ ((aligned (16))) char stack0[4096 * NCPU];` with `NCPU = 8`.

:::example Where is each hart's boot stack?
**Problem.** The linker placed `stack0` at `0x80008a40`. Find the initial `sp` of harts 0, 1
and 2, and the range of addresses each hart's stack may use.

**Plan.** Follow the assembly: `sp = stack0 + 4096 * (hartid + 1)`. The stack runs from
`sp - 4096` up to (not including) `sp`.

**Solution.**

1. Hart 0: `sp = 0x80008a40 + 0x1000 = 0x80009a40`; stack `[0x80008a40, 0x80009a40)`.
2. Hart 1: `sp = 0x80008a40 + 0x2000 = 0x8000aa40`; stack `[0x80009a40, 0x8000aa40)`.
3. Hart 2: `sp = 0x80008a40 + 0x3000 = 0x8000ba40`; stack `[0x8000aa40, 0x8000ba40)`.

```python run
stack0, SIZE = 0x80008a40, 4096
for hartid in range(3):
    sp = stack0 + SIZE * (hartid + 1)
    print(f"hart {hartid}: sp = {sp:#x}, stack = [{sp - SIZE:#x}, {sp:#x})")
```

**Check.** The ranges touch but never overlap, and each `sp` is the top of its own range. Had
the code used `hartid * 4096`, hart 0's `sp` would be `stack0` itself, and its first push would
write *below* the array, over whatever variable the linker put there: a bug that corrupts
memory silently. These boot stacks are tiny (4 KiB) and are used only until each hart's
scheduler starts running processes on their own kernel stacks (lesson 3).
:::

`entry.S` calls `start()` in `kernel/start.c`, still in M-mode. Its job is to configure the
things only M-mode can configure, and then drop to S-mode for good:

```c
void
start()
{
  // set M Previous Privilege mode to Supervisor, for mret.
  unsigned long x = r_mstatus();
  x &= ~MSTATUS_MPP_MASK;
  x |= MSTATUS_MPP_S;
  w_mstatus(x);

  // set M Exception Program Counter to main, for mret.
  w_mepc((uint64)main);

  // disable paging for now.
  w_satp(0);

  // delegate all interrupts and exceptions to supervisor mode.
  w_medeleg(0xffff);
  w_mideleg(0xffff);
  w_sie(r_sie() | SIE_SEIE | SIE_STIE | SIE_SSIE);

  // configure Physical Memory Protection to give supervisor mode
  // access to all of physical memory.
  w_pmpaddr0(0x3fffffffffffffull);
  w_pmpcfg0(0xf);

  // ask for clock interrupts.
  timerinit();

  // keep each CPU's hartid in its tp register, for cpuid().
  int id = r_mhartid();
  w_tp(id);

  // switch to supervisor mode and jump to main().
  asm volatile("mret");
}
```

The `r_` and `w_` functions are one-line wrappers around `csrr` and `csrw` in `kernel/riscv.h`.
Four of these steps deserve a comment.

* **Delegation.** Without `medeleg` and `mideleg`, every trap (a page fault, a system call, a
  timer tick) would go to M-mode. Setting all the low 16 bits hands them to S-mode, so the
  kernel's own trap handler sees them (lesson 2).
* **Physical memory protection** (**PMP**) is M-mode's way of fencing off memory from S and U.
  Out of reset, S-mode may access nothing; this pair of writes opens all of physical memory.
* **The timer.** RISC-V's timer is a machine-level device. `timerinit` arranges for timer
  interrupts to reach S-mode, where the scheduler uses them to take the CPU back from a process
  (older xv6 versions did this with a small M-mode handler; newer ones use the `sstc` extension,
  which gives S-mode its own timer compare register, `stimecmp`).
* **`tp`.** Once in S-mode the kernel cannot read `mhartid` (it is an M-mode CSR), so `start`
  copies the ID into `tp`. `cpuid()` simply returns `tp`, and the kernel is careful never to
  let a user program change it while in the kernel.

## `main`: bringing up the kernel in the right order

`main` in `kernel/main.c` runs on every hart, in S-mode, with paging still off. Hart 0 does the
one-time setup; the others wait for it.

```c
volatile static int started = 0;

void
main()
{
  if(cpuid() == 0){
    consoleinit();
    printfinit();
    printf("\nxv6 kernel is booting\n\n");
    kinit();         // physical page allocator
    kvminit();       // create kernel page table
    kvminithart();   // turn on paging
    procinit();      // process table
    trapinit();      // trap vectors
    trapinithart();  // install kernel trap vector
    plicinit();      // set up interrupt controller
    plicinithart();  // ask PLIC for device interrupts
    binit();         // buffer cache
    iinit();         // inode table
    fileinit();      // file table
    virtio_disk_init(); // emulated hard disk
    userinit();      // first user process
    __sync_synchronize();
    started = 1;
  } else {
    while(started == 0)
      ;
    __sync_synchronize();
    printf("hart %d starting\n", cpuid());
    kvminithart();    // turn on paging
    trapinithart();   // install kernel trap vector
    plicinithart();   // ask PLIC for device interrupts
  }

  scheduler();
}
```

The order is not arbitrary. Each step uses something an earlier step built:

* `kinit` makes a list of free 4096-byte pages from `end` to `PHYSTOP`. Everything after it
  that needs memory calls `kalloc`, so it must come first.
* `kvminit` builds the kernel's page table, which needs pages from `kalloc`. `kvminithart` writes
  that table's address into `satp`, switching paging on. From the next instruction on, every
  address goes through the page table, so the table had better map the code that is running.
  It does: xv6 maps the kernel's code and RAM at the same virtual addresses as their physical
  ones (a **direct map**), so turning paging on changes nothing visible (lesson 4).
* `procinit` allocates a kernel stack for each process slot, which needs both `kalloc` and the
  kernel page table.
* `binit`, `iinit` and `fileinit` set up the buffer cache, the in-memory inode table and the open
  file table (lesson 5); `virtio_disk_init` talks to the disk device.
* `userinit` creates the first process. Then `started = 1` releases the other harts.

`__sync_synchronize()` is a **memory fence**: an instruction (`fence` on RISC-V) that forces all
of hart 0's earlier stores to become visible to other harts before any later one. Without it,
the processor or compiler could make `started = 1` visible before, say, the kernel page table is
completely written, and hart 1 would switch on paging with a half-built table. The other harts
need only the *per-hart* steps: each hart has its own `satp`, its own trap vector register and
its own interrupt-controller settings, so each must run `kvminithart`, `trapinithart` and
`plicinithart` itself. Then every hart enters `scheduler()` and never returns.

This "what needs what" structure is a **dependency graph**, and a valid boot order is a
**topological order** of it: an order in which every step comes after everything it needs.
Here is a checker:

```python run
NEEDS = {
    "consoleinit": [],
    "printfinit": ["consoleinit"],
    "kinit": [],
    "kvminit": ["kinit"],
    "kvminithart": ["kvminit"],
    "procinit": ["kinit", "kvminit"],
    "trapinit": [],
    "trapinithart": ["trapinit"],
    "plicinit": [],
    "plicinithart": ["plicinit"],
    "binit": [],
    "iinit": [],
    "fileinit": [],
    "virtio_disk_init": ["kinit", "kvminithart"],
    "userinit": ["procinit", "kvminit", "kinit"],
}

def first_problem(order):
    done = set()
    for step in order:
        for need in NEEDS[step]:
            if need not in done:
                return f"{step} runs before {need}, which it needs"
        done.add(step)
    return "order is valid"

xv6 = ["consoleinit", "printfinit", "kinit", "kvminit", "kvminithart", "procinit",
       "trapinit", "trapinithart", "plicinit", "plicinithart", "binit", "iinit",
       "fileinit", "virtio_disk_init", "userinit"]
print("xv6 order:   ", first_problem(xv6))
broken = xv6[:]
broken.remove("kinit"); broken.insert(4, "kinit")   # move kinit after kvminit
print("broken order:", first_problem(broken))
```

## The first process

Every process in Unix is created by `fork` from a parent, so the first one must be made by hand.
`userinit` in `kernel/proc.c` takes a free slot in the process table, gives it a fresh page
table, and copies into its first page a tiny program called `initcode`, assembled from
`user/initcode.S`:

```text
# user/initcode.S: exec(init, argv)
.globl start
start:
        la a0, init
        la a1, argv
        li a7, SYS_exec
        ecall

# for(;;) exit();
exit:
        li a7, SYS_exit
        ecall
        jal exit

init:
  .string "/init\0"
argv:
  .long init
  .long 0
```

`userinit` then sets the saved user program counter to 0 (the start of that page) and the saved
user stack pointer to the top of the page, names the process `initcode`, and marks it
`RUNNABLE`. Nothing runs yet. When hart 0 reaches `scheduler()`, the scheduler finds this
runnable process and switches to it (lesson 3), and the return path into user mode (lesson 2)
starts `initcode` at address 0 in U-mode. Its only act is the system call `exec("/init")`,
which replaces it with the program `/init` from the file system. `/init` opens the console as
file descriptors 0, 1 and 2, then loops forever: `fork`, `exec("sh")` in the child, and `wait`
in the parent, restarting the shell whenever it exits. From here on, every process is a
descendant of `init`, made by the `fork` and `exec` you met in sys-241.

Why not load `/init` straight from disk in `userinit`? Because reading a file needs the file
system, which needs the disk driver, which needs interrupts, which needs a running scheduler:
far simpler to start a 40-byte program that asks for `/init` through the ordinary `exec` system
call, once everything is up.

:::example Tracing one hart from reset to `scheduler`
**Problem.** List, in order, every change of privilege mode and every change of `satp` that
hart 1 goes through, from reset until it first runs a user process.

**Plan.** Follow the code: `_entry`, `start`, `mret`, `main` (the `else` branch), `scheduler`,
then the switch to a process and the return to user mode.

**Solution.**

1. Reset: mode M, `satp = 0` (no paging), `pc = 0x1000`, then a jump to `0x80000000`.
2. `_entry`: sets `sp = stack0 + 2 * 4096`, calls `start`. Still M.
3. `start`: writes `satp = 0` (already 0), sets MPP = S and `mepc = main`, then `mret`:
   **M → S**.
4. `main`, else branch: spins on `started` until hart 0 sets it, fences, then `kvminithart`
   writes `satp` = kernel page table: **paging on**.
5. `scheduler()`: finds a `RUNNABLE` process and switches to its kernel thread (still S, kernel
   page table).
6. The return-to-user path writes `satp` = **that process's page table** and executes `sret`:
   **S → U**.

**Check.** Hart 1 never calls `kinit` or `userinit`: those are global, one-time steps, and
running them twice would, for example, put every free page on the free list twice. It does run
`kvminithart`, because `satp` is a per-hart register. Each later trap from user mode reverses
step 6 (U → S, kernel page table), and the hart never returns to M-mode, except briefly inside
firmware on machines that use OpenSBI.
:::

## How a kernel is organised

xv6 is a **monolithic kernel**: the file system, the process manager, the memory manager and the
device drivers all run in S-mode, in one address space, calling each other as ordinary C
functions. Linux, the BSDs and xv6 all work this way. It is fast (a file-system call is a
function call, not a message), but a bug in any driver can corrupt any kernel data.

A **microkernel** keeps only the minimum in privileged mode (address spaces, threads,
inter-process messages) and runs file systems and drivers as user-mode server processes. A
`read` becomes a message from the program to the file server, which sends a message to the disk
driver. Faults stay contained, and the seL4 microkernel has a machine-checked proof that its C
code meets its specification. The price is more mode switches and copies; decades of work, from
Jochen Liedtke's L4 onwards, have made those messages fast. Many real systems sit in between:
macOS's XNU combines the Mach microkernel with a BSD layer in one address space, and Linux moves
some work to user space (FUSE file systems, user-space drivers). A third design, the
**unikernel**, links one application directly with the library parts of an OS it needs into a
single image that runs in one address space, usually inside a virtual machine (lesson 6).

| Design | In privileged mode | Example | Strength | Weakness |
|---|---|---|---|---|
| Monolithic | everything | Linux, xv6 | fast internal calls | one bug can corrupt all |
| Microkernel | messages, memory, threads | seL4, QNX | isolation, verifiability | message overhead |
| Hybrid | most services | XNU, Windows NT | a compromise | a compromise |
| Unikernel | one app plus its library OS | MirageOS | tiny, fast to boot | one application only |

:::warning Common mistakes
1. **Thinking the kernel "starts in kernel mode".** On RISC-V it starts in M-mode, which is
   *more* privileged than the kernel's S-mode; `start` exists only to configure M-mode state and
   leave it.
2. **Reading `mret` as "return".** It sets the mode from MPP and the PC from `mepc`. If you
   forget to set MPP, `mret` sends you to U-mode (or wherever the stale field points), and the
   next privileged instruction traps.
3. **Putting the stack pointer at the bottom of the stack.** Stacks grow down; `sp` starts at
   the highest address of its region. That is why `entry.S` multiplies by `hartid + 1`.
4. **Running one-time initialisation on every hart.** Global setup (`kinit`, `userinit`) runs
   once; per-hart registers (`satp`, `stvec`) must be set on every hart.
5. **Forgetting the fence.** Publishing "I'm done" with a plain store does not guarantee that
   other harts see your earlier stores first. A flag that releases other CPUs needs a fence (or
   an atomic store with release ordering).
6. **Turning paging on with a table that does not map the running code.** The instruction after
   `csrw satp` is fetched through the new table. Kernels either direct-map themselves or jump to
   a mapped address in the same breath.
:::

:::quiz Quick check
- q: "Which of these does RISC-V's `mret` instruction do? Select all that apply."
  type: multi
  options: ["Sets the privilege mode to the value in `mstatus.MPP`", "Sets the program counter to `mepc`", "Turns on paging", "Sets `mstatus.MPP` to U-mode afterwards"]
  answer: [A, B, D]
  solution: |
    1. `mret` reads the previous-privilege field MPP and switches to that mode (A).
    2. It jumps to the address in `mepc` (B).
    3. It then resets MPP to the least privileged mode, U (D), and copies MPIE into MIE.
    4. It does nothing to `satp`, so C is wrong: xv6 turns paging on later, in `kvminithart`, by writing `satp`.
- q: "In xv6, why does `entry.S` compute `sp = stack0 + 4096 * (hartid + 1)` rather than `stack0 + 4096 * hartid`?"
  options: ["Because hart IDs start at 1", "Because stacks grow downward, so `sp` must start at the top of each hart's 4096-byte region", "To leave a guard page between stacks", "Because hart 0 does not need a stack"]
  answer: B
  solution: |
    1. A push decrements `sp` and stores below it, so `sp` must start at the highest address of the region.
    2. Hart *h*'s region is `[stack0 + 4096h, stack0 + 4096(h+1))`, whose top is `stack0 + 4096(h+1)`. So **B**.
    3. A is wrong: hart IDs start at 0, which is exactly why the `+ 1` is needed. C is wrong: the regions are adjacent, with no gap. D is wrong: hart 0 runs C code and needs a stack like every other hart.
- q: "Which `main` steps do the secondary harts (not hart 0) run themselves?"
  options: ["`kinit`, `kvminit` and `userinit`", "`kvminithart`, `trapinithart` and `plicinithart`", "All of them, in the same order", "None: they go straight to `scheduler`"]
  answer: B
  solution: |
    1. Global structures (the free-page list, the kernel page table, the first process) must be built exactly once, by hart 0.
    2. But each hart has its own `satp`, its own trap-vector register `stvec` and its own interrupt-controller enable bits, so each must set them: `kvminithart`, `trapinithart`, `plicinithart`. So **B**.
    3. A would build the structures twice (corrupting the free list). C and D are wrong for the same two reasons.
- q: "Why does xv6 start the first user process with the tiny `initcode` program instead of loading `/init` from disk directly in `userinit`?"
  options: ["`/init` is too large to fit in memory", "Reading a file needs the disk driver, interrupts and a running scheduler, none of which are ready inside `userinit`; `initcode` asks for `/init` with the ordinary `exec` system call once they are", "User programs cannot be loaded from disk", "To save a page of memory"]
  answer: B
  solution: |
    1. `userinit` runs during boot, before `scheduler` starts and before the disk can deliver interrupts to a waiting process.
    2. Loading a program means reading a file, which sleeps waiting for the disk, which needs a process context and the scheduler.
    3. `initcode` is copied in with `memcpy` (no disk), and once it runs it uses the normal `exec` path, which works because the system is up. So **B**. The others are false: `/init` is small, user programs are loaded from disk all the time by `exec`, and memory is not the issue.
:::

## Exercises

:::exercise [easy] Boot stacks
Write `boot_sp(stack0, hartid, size=4096)` that returns the initial stack pointer that
`entry.S` gives a hart, and `stack_range(stack0, hartid, size=4096)` that returns the pair
`(low, high)` of the addresses the hart's stack may use (`low` included, `high` excluded).

```python starter
def boot_sp(stack0, hartid, size=4096):
    pass

def stack_range(stack0, hartid, size=4096):
    pass
```

```python tests
assert boot_sp(0x80008a40, 0) == 0x80009a40, "hart 0 starts at the TOP of its stack"
assert boot_sp(0x80008a40, 2) == 0x8000ba40
assert boot_sp(0x1000, 3, size=0x100) == 0x1400
assert stack_range(0x80008a40, 1) == (0x80009a40, 0x8000aa40)
assert stack_range(0, 0) == (0, 4096)
for h in range(7):
    assert stack_range(0x8000, h)[1] == stack_range(0x8000, h + 1)[0], "stacks are adjacent"
    assert stack_range(0x8000, h)[1] == boot_sp(0x8000, h)
```

:::solution
```python
def boot_sp(stack0, hartid, size=4096):
    return stack0 + size * (hartid + 1)

def stack_range(stack0, hartid, size=4096):
    top = boot_sp(stack0, hartid, size)
    return (top - size, top)
```
The stack pointer starts at the high end of each hart's region because pushes move it
downward. The `+ 1` is what turns "start of region *h*" into "end of region *h*".
:::
:::

:::exercise [easy] The MPP field
`mstatus.MPP` is bits 12–11 of `mstatus`, holding 0 (U), 1 (S) or 3 (M); the value 2 is reserved.
Write `get_mpp(mstatus)` returning `"U"`, `"S"` or `"M"` (raise `ValueError` for 2), and
`set_mpp(mstatus, mode)` returning a new `mstatus` with MPP set to `mode` and every other bit
unchanged.

```python starter
def get_mpp(mstatus):
    pass

def set_mpp(mstatus, mode):
    pass
```

```python tests
assert get_mpp(0) == "U"
assert get_mpp(1 << 11) == "S"
assert get_mpp(3 << 11) == "M"
assert get_mpp(0x1888) == "M", "other bits must be ignored"
try:
    get_mpp(2 << 11)
    assert False, "2 is reserved"
except ValueError:
    pass
assert set_mpp(0, "S") == 0x800
assert set_mpp(0x1888, "S") == 0x0888, "clear the old field before setting the new one"
assert set_mpp(0x0088, "M") == 0x1888
assert set_mpp(0xFFFFFFFF, "U") == 0xFFFFE7FF
assert get_mpp(set_mpp(0xABCD, "S")) == "S"
```

:::solution
```python
def get_mpp(mstatus):
    v = (mstatus >> 11) & 3
    if v == 2:
        raise ValueError("MPP value 2 is reserved")
    return {0: "U", 1: "S", 3: "M"}[v]

def set_mpp(mstatus, mode):
    code = {"U": 0, "S": 1, "M": 3}[mode]
    return (mstatus & ~(3 << 11)) | (code << 11)
```
This is exactly `start.c`'s `x &= ~MSTATUS_MPP_MASK; x |= MSTATUS_MPP_S;`. The common bug is to
OR in the new value without clearing the field first: setting S (`01`) over M (`11`) would leave
`11`, still M.
:::
:::

:::exercise [medium] Check a boot order
Write `check_order(order, needs)` where `needs` maps each step to the list of steps it depends
on. Return a list of `(step, missing)` pairs, in the order you find them, for every dependency
that has not run before its step (a dependency that never runs at all also counts as missing).
Return `[]` for a valid order.

```python starter
def check_order(order, needs):
    pass
```

```python tests
needs = {"kinit": [], "kvminit": ["kinit"], "kvminithart": ["kvminit"],
         "procinit": ["kinit", "kvminit"], "userinit": ["procinit"]}
assert check_order(["kinit", "kvminit", "kvminithart", "procinit", "userinit"], needs) == []
assert check_order(["kvminit", "kinit", "kvminithart", "procinit", "userinit"], needs) == \
    [("kvminit", "kinit")]
assert check_order(["kinit", "procinit", "kvminit", "userinit"], needs) == [("procinit", "kvminit")]
assert check_order(["userinit"], needs) == [("userinit", "procinit")]
assert check_order([], needs) == []
assert check_order(["procinit"], needs) == [("procinit", "kinit"), ("procinit", "kvminit")]
```

:::hint
Keep a set of the steps that have run so far. For each step, check every one of its needs
against the set *before* adding the step itself.
:::

:::solution
```python
def check_order(order, needs):
    done, problems = set(), []
    for step in order:
        for need in needs.get(step, []):
            if need not in done:
                problems.append((step, need))
        done.add(step)
    return problems
```
A boot order is valid exactly when it is a topological order of the dependency graph: every
edge "A needs B" has B earlier than A. Checking costs one pass over the steps and their edges.
:::
:::

:::exercise [medium] Traps and returns between modes
Model a hart's mode changes. `Hart` has `mode` (`"U"`, `"S"` or `"M"`), `pc`, and CSRs in a
dict: `mepc`, `mcause`, `mtvec`, `MPP`, `sepc`, `scause`, `stvec`, `SPP`, `medeleg` (an int).
Implement:

* `trap(cause)`: if the hart is in U or S mode **and** bit `cause` of `medeleg` is set, the trap
  goes to S: `sepc = pc`, `scause = cause`, `SPP = mode` (`"U"` or `"S"`), mode S, `pc = stvec`.
  Otherwise it goes to M: `mepc = pc`, `mcause = cause`, `MPP = mode`, mode M, `pc = mtvec`.
* `mret()`: mode `= MPP`, `pc = mepc`, then `MPP = "U"`.
* `sret()`: mode `= SPP`, `pc = sepc`, then `SPP = "U"`.

```python starter
class Hart:
    def __init__(self):
        self.mode, self.pc = "M", 0x80000000
        self.csr = {"mepc": 0, "mcause": 0, "mtvec": 0x80000100, "MPP": "U",
                    "sepc": 0, "scause": 0, "stvec": 0x80001000, "SPP": "U",
                    "medeleg": 0}

    def trap(self, cause):
        pass

    def mret(self):
        pass

    def sret(self):
        pass
```

```python tests
h = Hart()
h.csr["MPP"], h.csr["mepc"] = "S", 0x80000400
h.mret()
assert (h.mode, h.pc, h.csr["MPP"]) == ("S", 0x80000400, "U")
h.csr["SPP"], h.csr["sepc"] = "U", 0x0
h.sret()
assert (h.mode, h.pc) == ("U", 0)
h.pc = 0x24
h.trap(8)                      # ecall from U, not delegated: goes to M
assert (h.mode, h.pc, h.csr["mepc"], h.csr["mcause"], h.csr["MPP"]) == \
    ("M", 0x80000100, 0x24, 8, "U")
h.mret()
assert (h.mode, h.pc) == ("U", 0x24)
h.csr["medeleg"] = 0xFFFF      # what xv6's start() does
h.trap(8)
assert (h.mode, h.pc, h.csr["sepc"], h.csr["scause"], h.csr["SPP"]) == \
    ("S", 0x80001000, 0x24, 8, "U"), "a delegated trap from U goes to S"
h.pc = 0x80002000
h.trap(13)                     # a page fault inside the kernel, delegated: stays in S
assert (h.mode, h.csr["SPP"], h.csr["sepc"]) == ("S", "S", 0x80002000)
h.sret()
assert (h.mode, h.pc, h.csr["SPP"]) == ("S", 0x80002000, "U")
h2 = Hart()
h2.csr["medeleg"] = 0xFFFF
h2.pc = 0x80000010
h2.trap(2)                     # in M-mode, delegation never applies
assert (h2.mode, h2.csr["MPP"]) == ("M", "M")
```

:::hint
Delegation can only move a trap *to* S-mode from S or U, never out of M: a trap never lowers the
privilege level. Test the bit with `(medeleg >> cause) & 1`.
:::

:::solution
```python
class Hart:
    def __init__(self):
        self.mode, self.pc = "M", 0x80000000
        self.csr = {"mepc": 0, "mcause": 0, "mtvec": 0x80000100, "MPP": "U",
                    "sepc": 0, "scause": 0, "stvec": 0x80001000, "SPP": "U",
                    "medeleg": 0}

    def trap(self, cause):
        c = self.csr
        if self.mode in ("U", "S") and (c["medeleg"] >> cause) & 1:
            c["sepc"], c["scause"], c["SPP"] = self.pc, cause, self.mode
            self.mode, self.pc = "S", c["stvec"]
        else:
            c["mepc"], c["mcause"], c["MPP"] = self.pc, cause, self.mode
            self.mode, self.pc = "M", c["mtvec"]

    def mret(self):
        self.mode, self.pc = self.csr["MPP"], self.csr["mepc"]
        self.csr["MPP"] = "U"

    def sret(self):
        self.mode, self.pc = self.csr["SPP"], self.csr["sepc"]
        self.csr["SPP"] = "U"
```
Traps and returns are mirror images: a trap saves "where I was" (pc and mode) into `xepc` and
`xPP` and jumps to the handler; the return restores them. That symmetry is why `mret` can be
used to *enter* S-mode during boot: the kernel just fakes the saved state. (Real hardware also
saves and restores the interrupt-enable bit; lesson 2 adds it.)
:::
:::

:::exercise [hard] Load an ELF image
A boot loader copies a kernel's **segments** into RAM. Each segment is a dict with `vaddr` (where
it goes), `data` (bytes from the file) and `memsz` (its size in memory, at least `len(data)`;
the extra bytes, such as the `.bss` section of zero-initialised globals, must be **zero-filled**).
Write `load(segments, entry, ram_base, ram_size)` that returns a `bytearray` of `ram_size` bytes
representing RAM starting at physical address `ram_base` (fill unused bytes with `0xAA`, as junk),
with every segment copied in. Raise `ValueError` if a segment does not fit inside RAM, if two
segments overlap, if `memsz < len(data)`, or if `entry` does not lie inside some segment.

```python starter
def load(segments, entry, ram_base, ram_size):
    pass
```

```python tests
ram = load([{"vaddr": 0x1000, "data": b"\x13\x00\x00\x00", "memsz": 4},
            {"vaddr": 0x1008, "data": b"AB", "memsz": 6}], entry=0x1000,
           ram_base=0x1000, ram_size=16)
assert ram == bytearray(b"\x13\x00\x00\x00" + b"\xaa" * 4 + b"AB" + b"\x00" * 4 + b"\xaa" * 2)
def bad(*args, **kw):
    try:
        load(*args, **kw)
    except ValueError:
        return True
    return False
seg = lambda v, d, m: {"vaddr": v, "data": d, "memsz": m}
assert bad([seg(0x0FFF, b"x", 1)], 0x0FFF, 0x1000, 16), "below RAM"
assert bad([seg(0x100F, b"xy", 2)], 0x100F, 0x1000, 16), "runs past the end of RAM"
assert bad([seg(0x1000, b"ab", 4), seg(0x1003, b"c", 1)], 0x1000, 0x1000, 16), "overlap via bss"
assert bad([seg(0x1000, b"abcd", 2)], 0x1000, 0x1000, 16), "memsz smaller than data"
assert bad([seg(0x1000, b"ab", 2)], 0x1004, 0x1000, 16), "entry outside every segment"
assert not bad([seg(0x1000, b"ab", 2), seg(0x1002, b"cd", 2)], 0x1003, 0x1000, 16), \
    "adjacent segments do not overlap"
```

:::hint
Validate everything before copying anything. For overlap, sort the segments by `vaddr` and
compare each segment's end (`vaddr + memsz`) with the next one's start. Remember that the bss
part counts towards a segment's extent.
:::

:::solution
```python
def load(segments, entry, ram_base, ram_size):
    for s in segments:
        if s["memsz"] < len(s["data"]):
            raise ValueError("memsz smaller than file data")
        if s["vaddr"] < ram_base or s["vaddr"] + s["memsz"] > ram_base + ram_size:
            raise ValueError(f"segment at {s['vaddr']:#x} does not fit in RAM")
    ordered = sorted(segments, key=lambda s: s["vaddr"])
    for a, b in zip(ordered, ordered[1:]):
        if a["vaddr"] + a["memsz"] > b["vaddr"]:
            raise ValueError("segments overlap")
    if not any(s["vaddr"] <= entry < s["vaddr"] + s["memsz"] for s in segments):
        raise ValueError("entry point is not inside any segment")
    ram = bytearray(b"\xaa" * ram_size)
    for s in segments:
        off = s["vaddr"] - ram_base
        n = len(s["data"])
        ram[off:off + n] = s["data"]
        ram[off + n:off + s["memsz"]] = bytes(s["memsz"] - n)   # zero the bss
    return ram
```
This is what QEMU's `-kernel` option and xv6's own `exec` both do with ELF **program headers**
(`p_vaddr`, `p_filesz`, `p_memsz`). Zero-filling matters: C promises that uninitialised globals
start at 0, and RAM after reset holds junk, so a loader that skips the bss produces a kernel
whose globals (such as `started`) hold random values. xv6's `exec` makes the same checks for
user programs, because a malicious ELF file could otherwise ask for a segment that wraps around
the address space.
:::
:::

:::exercise [hard] Repair a boot order
Write `repair(order, needs)` that returns a valid order of the same steps, changing the given
order as little as possible in this sense: at each position, choose the **earliest** step in
the original order whose needs have all been placed already. Dependencies that are not in
`order` count as already satisfied. Raise `ValueError` if no valid order exists (a cycle).

```python starter
def repair(order, needs):
    pass
```

```python tests
needs = {"kinit": [], "kvminit": ["kinit"], "kvminithart": ["kvminit"],
         "procinit": ["kinit", "kvminit"], "userinit": ["procinit"], "binit": []}
good = ["kinit", "kvminit", "kvminithart", "procinit", "binit", "userinit"]
assert repair(good, needs) == good, "a valid order is left alone"
assert repair(["userinit", "procinit", "kvminit", "kinit", "binit"], needs) == \
    ["kinit", "kvminit", "procinit", "userinit", "binit"]
assert repair(["binit", "kvminithart", "kinit", "kvminit"], needs) == \
    ["binit", "kinit", "kvminit", "kvminithart"]
assert repair(["procinit"], needs) == ["procinit"], "missing dependencies count as done"
try:
    repair(["a", "b"], {"a": ["b"], "b": ["a"]})
    assert False, "a cycle has no valid order"
except ValueError:
    pass
```

:::hint
This is Kahn's topological sort with a tie-breaking rule. A simple version: repeat
`len(order)` times; scan the remaining steps in original order and take the first one whose
needs (restricted to steps in `order`) are all placed. If none qualifies, there is a cycle.
:::

:::solution
```python
def repair(order, needs):
    present = set(order)
    placed, result = set(), []
    remaining = list(order)
    while remaining:
        for i, step in enumerate(remaining):
            if all(d in placed or d not in present for d in needs.get(step, [])):
                result.append(step)
                placed.add(step)
                del remaining[i]
                break
        else:
            raise ValueError("dependency cycle: no valid order")
    return result
```
The scan costs $O(n^2)$ in the worst case, which is nothing for a boot sequence; a priority
queue keyed by original position gives $O((n + e)\log n)$. Real systems solve this exact
problem: Linux orders its built-in initialisation functions with numbered "initcall levels",
and systemd orders services at boot from `After=` and `Requires=` declarations, refusing (and
reporting) cycles.
:::
:::

:::summary
- At reset a processor jumps to a fixed **reset vector**; firmware or a boot loader then loads the kernel. QEMU's `virt` board, with `-bios none`, jumps straight to the xv6 kernel at `0x80000000`.
- RISC-V has three **privilege modes**: M (firmware), S (kernel) and U (user). Mode switches happen only through traps and the return instructions `mret` and `sret`, which restore the mode from `xPP` and the PC from `xepc`.
- xv6's `entry.S` gives each hart a boot stack (`sp` at the *top*, hence `hartid + 1`); `start.c` delegates traps to S-mode, opens memory with PMP, sets up the timer, stores the hart ID in `tp`, and uses `mret` to enter `main` in S-mode.
- `main` initialises in **dependency order**: page allocator, kernel page table, paging on, process table, traps, interrupts, buffer cache, inodes, files, disk, first process. Hart 0 does global setup; other harts wait on a flag published after a **memory fence**, then set their own per-hart registers.
- The first process is built by hand from the tiny `initcode` program, which calls `exec("/init")`; `init` then forks the shell. Every later process descends from it.
- Kernels are **monolithic** (xv6, Linux), **microkernels** (seL4), hybrids or unikernels, trading speed of internal calls against isolation.
:::
