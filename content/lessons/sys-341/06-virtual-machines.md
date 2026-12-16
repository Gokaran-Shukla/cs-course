---
title: "Virtual machines"
minutes: 100
objectives:
  - "Explain what a virtual machine monitor must guarantee, and the difference between emulation and virtualisation"
  - "Implement trap-and-emulate for privileged instructions, and apply the Popek and Goldberg condition to an instruction set"
  - "Compare binary translation, paravirtualisation and hardware-assisted virtualisation, including RISC-V's hypervisor extension"
  - "Explain shadow page tables and two-stage (nested) translation, and compute the cost of a nested page walk"
  - "Describe how virtual devices work, from emulated registers to virtio queues"
---

Throughout this module xv6 has run inside QEMU. xv6 believes it owns the machine: it writes
`satp`, sets `stvec`, executes `sret`, and programs the interrupt controller. Yet it is really
just one process on your laptop, and you can run three copies at once. Every cloud server you
have ever used works the same way: the "machine" you rent is a **virtual machine** sharing a
physical computer with dozens of others, each running its own kernel, none able to see or harm
the others, and all running at nearly the speed of the bare hardware. How can a kernel, the most
privileged software there is, be fooled into running as a guest, safely and fast? This lesson
builds the answer from the trap mechanism you already know.

## What a virtual machine monitor must do

A **virtual machine** (**VM**) is an efficient, isolated duplicate of a real machine. The software
that creates it is the **virtual machine monitor** (**VMM**), or **hypervisor**; the operating
system inside is the **guest**, and the machine underneath is the **host**. In their 1974 paper
"Formal Requirements for Virtualizable Third Generation Architectures", Gerald Popek and Robert
Goldberg named three properties a VMM must have:

* **Equivalence** (fidelity): a program in the VM behaves as it would on the real machine, apart
  from timing and the amount of resources.
* **Resource control** (safety): the VMM keeps full control of the real hardware; a guest cannot
  touch anything it was not given.
* **Efficiency**: the vast majority of the guest's instructions run directly on the processor,
  without the VMM intervening.

The third property separates **virtualisation** from **emulation**. QEMU, as you have been using
it on a laptop with a different processor, is an emulator: it translates every RISC-V instruction
into host instructions, a technique called dynamic binary translation (QEMU's version is the Tiny
Code Generator, TCG). That gives equivalence and control, but costs a factor of several in speed.
A virtualiser runs guest code natively and steps in only when it must.

## Trap-and-emulate

The classic design runs the guest kernel **deprivileged**: in user mode, where the hardware
already prevents it from touching privileged state. The guest's ordinary instructions (loads,
adds, branches) run at full speed. When it executes a **privileged instruction** such as
`csrw satp` or `sret`, the hardware raises an illegal-instruction exception, which traps into the
VMM, running in the real supervisor (or hypervisor) mode. The VMM **emulates** the instruction's
effect on a **virtual CPU**: a data structure holding the guest's idea of its own privileged
registers and mode. Then it returns to the guest at the next instruction. The guest never knows.

For a RISC-V guest, the VMM's virtual CPU holds a virtual `sstatus`, `stvec`, `sepc`, `scause`,
`satp`, and a virtual mode (is the guest "in S-mode" or "in U-mode" right now?). Some examples:

| Guest does | Really happens | VMM emulates |
|---|---|---|
| `csrw stvec, a0` | illegal-instruction trap | `vcpu.stvec = a0` |
| `csrr a0, sstatus` | illegal-instruction trap | `a0 = vcpu.sstatus` |
| `sret` | illegal-instruction trap | virtual mode `= vcpu.SPP`; resume guest at `vcpu.sepc` |
| `ecall` in guest user code | trap to the VMM | **inject** the trap into the guest: set `vcpu.sepc`, `vcpu.scause = 8`, virtual mode S, resume at `vcpu.stvec` |
| `add a0, a0, a1` | runs natively | nothing |

The model below is a tiny VMM. The guest is a little kernel that installs a trap vector, drops to
"user mode" with `sret`, and handles a system call from its user program. Every privileged
instruction traps to the VMM and is emulated on the virtual CPU:

```python run
class VCPU:
    def __init__(self):
        self.regs = {"a0": 0, "a7": 0, "pc": 0}
        self.csr = {"stvec": 0, "sepc": 0, "scause": 0, "satp": 0}
        self.vmode = "S"                 # what the guest THINKS its mode is
        self.spp = "U"                   # guest's saved previous mode

PRIVILEGED = {"csrw", "csrr", "sret"}

def run_guest(program, steps=30):
    v, traps, log = VCPU(), 0, []
    for _ in range(steps):
        op, *args = program[v.regs["pc"]]
        if op == "halt":
            break
        if op in PRIVILEGED and v.vmode == "U":
            raise RuntimeError("guest user code ran a privileged instruction: inject a fault")
        if op in PRIVILEGED or op == "ecall":
            traps += 1                   # real hardware traps to the VMM here
        if op == "li":
            v.regs[args[0]] = args[1]; v.regs["pc"] += 1
        elif op == "addi":
            v.regs[args[0]] += args[1]; v.regs["pc"] += 1
        elif op == "csrw":               # emulate on the virtual CSR file
            v.csr[args[0]] = v.regs[args[1]]; v.regs["pc"] += 1
        elif op == "csrr":
            v.regs[args[0]] = v.csr[args[1]]; v.regs["pc"] += 1
        elif op == "sret":
            v.vmode, v.regs["pc"] = v.spp, v.csr["sepc"]
        elif op == "ecall":              # inject the trap into the guest kernel
            v.csr["sepc"], v.csr["scause"] = v.regs["pc"], 8
            v.spp, v.vmode, v.regs["pc"] = v.vmode, "S", v.csr["stvec"]
        elif op == "print":
            log.append(f"[guest {v.vmode}] {args[0]} a0={v.regs['a0']}")
            v.regs["pc"] += 1
    return traps, log

guest = {
    0: ("li", "a0", 100),        # guest kernel boot: stvec = 100
    1: ("csrw", "stvec", "a0"),
    2: ("li", "a0", 10),         # sepc = 10 (user program)
    3: ("csrw", "sepc", "a0"),
    4: ("sret",),                # "drop to user mode"
    10: ("li", "a0", 41),        # user program
    11: ("li", "a7", 1),
    12: ("ecall",),
    13: ("print", "back in user:"),
    14: ("halt",),
    100: ("print", "kernel got a syscall:"),   # guest trap handler
    101: ("addi", "a0", 1),
    102: ("csrr", "a7", "sepc"),
    103: ("addi", "a7", 1),
    104: ("csrw", "sepc", "a7"),
    105: ("sret",),
}
traps, log = run_guest(guest)
print("\n".join(log))
print("instructions that trapped to the VMM:", traps)
```

The guest kernel and its user program behave exactly as on real hardware, and the VMM was
involved only for the 6 privileged instructions and the `ecall`. On the real machine, those
traps cost hundreds of cycles each, which is why the techniques later in the lesson try to
avoid them.

### The Popek and Goldberg condition

Trap-and-emulate works only if *every* instruction that could reveal or change the fact that the
guest is deprivileged actually traps. Popek and Goldberg made this precise. A **sensitive**
instruction either changes privileged machine state (control-sensitive) or behaves differently
depending on it (behaviour-sensitive). A **privileged** instruction traps when executed in user
mode. Their theorem: **a VMM can be built for a machine if its sensitive instructions are a
subset of its privileged instructions.**

The x86 architecture famously failed the test. John Robin and Cynthia Irvine counted 17 sensitive
but unprivileged instructions in 2000. The best-known is `POPF`, which loads the flags register,
including the interrupt-enable flag `IF`. In kernel mode it can change `IF`; in user mode it
silently ignores that bit instead of trapping. A deprivileged guest kernel that executes `POPF`
to disable interrupts sees no error, and the VMM never finds out: equivalence is broken. Others,
such as `SGDT` (store the descriptor-table register), simply reveal privileged state to user mode.

:::example Is this instruction set virtualisable?
**Problem.** A processor has these instructions. Can a trap-and-emulate VMM be built for it? If
not, which instructions are to blame?

| Instruction | Effect | In user mode |
|---|---|---|
| `ADD` | adds registers | runs |
| `LOADPT r` | sets the page-table base | traps |
| `READMODE r` | copies the current mode into `r` | runs |
| `SETIE r` | sets interrupt-enable from `r` | ignored silently |
| `IRET` | returns from interrupt | traps |

**Plan.** Mark each instruction sensitive or not, and privileged (traps in user mode) or not.
Any sensitive instruction that is not privileged breaks the theorem's condition.

**Solution.**

1. `ADD`: not sensitive. Fine.
2. `LOADPT`: sensitive (changes translation), privileged. Fine: the VMM emulates it.
3. `READMODE`: behaviour-sensitive (its result reveals the real mode: a deprivileged guest kernel
   would read "user"), and it does not trap. **Breaks the condition.**
4. `SETIE`: control-sensitive (it changes interrupt enabling), but silently ignored in user mode,
   like x86's `POPF`. **Breaks the condition.**
5. `IRET`: sensitive and privileged. Fine.

**Check.** The answer is no: `READMODE` and `SETIE` are the culprits. RISC-V was designed to pass
this test: every instruction that reads or writes a CSR beyond the user ones, and `sret`, `mret`,
`sfence.vma` and `wfi`, trap when executed with insufficient privilege, and no instruction
reveals the current mode without trapping.
:::

## Three ways round the problem, and hardware help

When an architecture fails the condition, or when trapping is too slow, there are three
approaches, and the industry used all three in turn.

**Binary translation.** VMware's first product (1999) scanned guest *kernel* code just before
running it and replaced each problem instruction with a call into the VMM, caching the translated
blocks. Guest *user* code ran unmodified. This is QEMU's technique applied only where needed.

**Paravirtualisation.** The Xen project (in the 2003 paper "Xen and the Art of Virtualization")
modified the guest kernel's source so that it never executes problem instructions: instead it
makes explicit **hypercalls** to the hypervisor, like system calls one level down. "Please update
my page table entry", "please disable my virtual interrupts". This is fast and needs no special
hardware, but the guest must be modified, which ruled out closed-source kernels.

**Hardware-assisted virtualisation.** Intel VT-x (2005) and AMD-V (2006) added a new dimension to
the processor: **guest mode** (VMX non-root) alongside the normal **host mode** (VMX root), each
with its own full set of privilege levels. The guest kernel really runs in kernel mode, but in
guest mode, so `POPF` works as it should and only the operations the hypervisor chooses cause a
**VM exit** to the hypervisor, which later resumes the guest with a **VM entry**. The guest state
is kept in a memory structure (the VMCS on Intel).

RISC-V's **hypervisor extension** (H), ratified in 2021, does the same thing in RISC-V's style.
With it, S-mode becomes **HS-mode**, where a hypervisor (or an ordinary kernel) runs, and two new
modes appear for guests: **VS-mode** for the guest kernel and **VU-mode** for guest user code.

```text
        ┌───────────────────────── guest 1 ──┐ ┌─── guest 2 ──┐
  VU    │  guest user programs              │ │      ...      │
  VS    │  guest kernel (e.g. xv6)          │ │      ...      │
        └───────────────────────────────────┘ └───────────────┘
  HS    hypervisor (e.g. Linux with KVM)
  M     firmware (OpenSBI)
```

When a guest kernel in VS-mode executes `csrw satp` or `csrr sstatus`, the hardware silently
redirects the access to a **virtual supervisor CSR** (`vsatp`, `vsstatus`, `vstvec`, `vsepc`,
...), with no trap at all. Traps from VU-mode to the guest kernel can be delegated (through
`hedeleg` and `hideleg`) straight to VS-mode, so a guest's system calls never involve the
hypervisor. The hypervisor sees only what it must: accesses to devices it emulates, and faults in
the second stage of address translation, below.

## Virtualising memory

A guest kernel manages "physical" memory, but its physical memory is itself virtual: it is part
of the hypervisor's memory. So there are now three kinds of address:

* **guest virtual** (gVA): what a guest program uses;
* **guest physical** (gPA): what the guest kernel thinks is physical;
* **host physical** (hPA): real RAM.

The guest's page tables map gVA to gPA; the hypervisor maps gPA to hPA. The hardware must apply
both.

**Shadow page tables** were the software answer. The hypervisor builds, for each guest address
space, a **shadow** table mapping gVA directly to hPA, by composing the two, and points the real
`satp` at it. To keep it current it write-protects the guest's page-table pages, so every guest
PTE update traps and the hypervisor updates the shadow to match. Translation is as fast as
without virtualisation, but each guest page-table change, and each guest context switch, costs
traps and work: a `fork`-heavy guest suffers badly.

**Two-stage translation** (Intel's EPT, AMD's NPT, RISC-V's G-stage) is the hardware answer: the
MMU walks *both* tables itself. On RISC-V with H, `vsatp` holds the guest's first-stage (VS-stage)
root and `hgatp` holds the hypervisor's second-stage (G-stage) root, which uses a variant of Sv39
called Sv39x4 with two extra address bits. Guest page-table updates no longer trap. The price is a
much longer walk on a TLB miss, because every guest page-table entry lives at a guest physical
address, which must itself be translated through the G-stage before it can be read.

:::example The cost of a two-dimensional walk
**Problem.** With an $n$-level guest page table and an $m$-level host (G-stage) table, how many
memory references does one TLB miss cost, in the worst case, before the data itself is accessed?
Evaluate it for x86-64's four levels in both dimensions, and for Sv39 in both.

**Plan.** Each of the $n$ guest PTEs sits at a guest physical address, which needs an $m$-step
host walk *and* then the read of the PTE itself. The final guest physical address (of the data)
needs one more host walk of $m$ steps.

**Solution.**

1. Guest levels: $n \times (m + 1)$ references (an $m$-step host walk, then the read).
2. Final translation of the data's guest physical address: $m$ references.
3. Total: $n(m + 1) + m = nm + n + m = (n + 1)(m + 1) - 1$.
4. x86-64, $n = m = 4$: $5 \times 5 - 1 = $ **24** references, against 4 without
   virtualisation.
5. Sv39, $n = m = 3$: $4 \times 4 - 1 = $ **15**, against 3.

```python run
def nested_refs(n, m):
    guest_ptes = n * (m + 1)          # translate each guest PTE's address, then read it
    final = m                         # translate the data's guest-physical address
    return guest_ptes + final

for name, n, m in [("Sv39 on Sv39x4", 3, 3), ("x86-64 4-level", 4, 4), ("5-level x86", 5, 5)]:
    print(f"{name:15}: native {n:2} refs, nested {nested_refs(n, m):2} refs "
          f"(formula (n+1)(m+1)-1 = {(n + 1) * (m + 1) - 1})")
```

**Check.** For $n = 1, m = 1$ the formula gives 3: read the guest PTE (after translating its
address, 1 + 1) and translate the data address (1). Correct. This 6-fold increase on x86 is why
hypervisors back guest memory with **huge pages**: a 2 MiB G-stage page removes one level from
every host walk, and the TLB caches the combined gVA-to-hPA translation, so most accesses pay
nothing at all.
:::

## Virtualising devices

A guest's disk and network card are devices it accesses through memory-mapped registers and
interrupts. A hypervisor has three ways to provide them.

* **Emulation.** The hypervisor leaves the device's register addresses unmapped in the G-stage,
  so each guest access faults into the hypervisor (an "MMIO exit"), which decodes the instruction
  and plays the part of a real device model, for example an old, widely supported network card.
  Any unmodified guest works, but every register access costs a full exit.
* **Paravirtual devices.** The guest uses a driver for a device *designed* for VMs, which talks
  to the hypervisor through shared memory and needs very few exits. The standard is **virtio**,
  and you have been using it all along: xv6's disk driver, `virtio_disk.c`, drives a virtio block
  device that QEMU provides.
* **Passthrough.** The hypervisor gives a real device (or one virtual function of a device that
  supports **SR-IOV**, single-root I/O virtualisation) directly to the guest. An **IOMMU**
  translates the device's DMA addresses, the device equivalent of the G-stage, so the guest
  cannot program it to read another guest's memory. Near-native speed, but harder to share and to
  migrate.

A virtio device is driven through **virtqueues** in guest memory. A split virtqueue has three
parts: a **descriptor table** (each entry: buffer address, length, flags, next index; flag
`NEXT` chains descriptors, flag `WRITE` marks a buffer the device writes), an **available ring**
where the driver publishes the heads of descriptor chains it wants processed, and a **used ring**
where the device returns finished chains. Each ring has a free-running 16-bit index. The driver
adds requests and writes a "notify" register (one exit for a whole batch); the device processes
them and raises one interrupt. xv6 sends each disk request as a chain of three descriptors: a
header (read or write, sector number), the 1024-byte data buffer, and a one-byte status the device
fills in.

```python run
NEXT, WRITE = 1, 2
desc = [None] * 8                         # descriptor table: (what, length, flags, next)
avail, used = {"idx": 0, "ring": [0] * 8}, {"idx": 0, "ring": [0] * 8}

def driver_submit(head, chain):
    for i, (what, length, flags) in enumerate(chain):
        nxt = head + i + 1 if i < len(chain) - 1 else None
        desc[head + i] = (what, length, flags | (NEXT if nxt is not None else 0), nxt)
    avail["ring"][avail["idx"] % 8] = head
    avail["idx"] = (avail["idx"] + 1) & 0xFFFF   # 16-bit free-running index

def device_process(last_seen):
    while last_seen != avail["idx"]:
        head = avail["ring"][last_seen % 8]
        i, parts = head, []
        while i is not None:
            what, length, flags, nxt = desc[i]
            parts.append(f"{what}({length}{', device writes' if flags & WRITE else ''})")
            i = nxt if flags & NEXT else None
        print(f"  device: request at descriptor {head}: " + " -> ".join(parts))
        written = 1025 if "read" in desc[head][0] else 1    # bytes the device wrote
        used["ring"][used["idx"] % 8] = (head, written)
        used["idx"] = (used["idx"] + 1) & 0xFFFF
        last_seen = (last_seen + 1) & 0xFFFF
    return last_seen

driver_submit(0, [("header: read sector 46", 16, 0), ("data", 1024, WRITE), ("status", 1, WRITE)])
driver_submit(3, [("header: write sector 34", 16, 0), ("data", 1024, 0), ("status", 1, WRITE)])
print("driver notifies the device once for both requests")
seen = device_process(0)
print("used ring:", used["ring"][:used["idx"]], " -> one interrupt to the guest")
```

## Hypervisors in practice

A **type 1** (bare-metal) hypervisor runs directly on the hardware and hosts all operating
systems as guests (Xen, VMware ESXi, Microsoft Hyper-V). A **type 2** (hosted) hypervisor runs as
an application on an ordinary operating system (VirtualBox, VMware Workstation). Linux's **KVM**
blurs the line: it is a kernel module that turns Linux itself into a hypervisor, using VT-x, AMD-V
or the RISC-V H extension. A user-space program, typically QEMU, creates the VM through the
`/dev/kvm` device, supplies the guest's memory (ordinary memory of the QEMU process) and emulates
devices, and runs each virtual CPU in a loop like this (abridged, x86 flavour):

```c
for (;;) {
    ioctl(vcpu_fd, KVM_RUN, 0);            /* run the guest until something needs us */
    switch (run->exit_reason) {
    case KVM_EXIT_HLT:                     /* the guest halted */
        return 0;
    case KVM_EXIT_IO:                      /* the guest touched an I/O port */
        emulate_port_io(run);
        break;
    case KVM_EXIT_MMIO:                    /* the guest touched an emulated device */
        emulate_mmio(run->mmio.phys_addr, run->mmio.data, run->mmio.len, run->mmio.is_write);
        break;
    default:
        fprintf(stderr, "unhandled exit %d\n", run->exit_reason);
        return 1;
    }
}
```

Exits that the kernel module can handle itself (a G-stage fault on ordinary guest RAM, a timer)
never reach this loop. Because a VM is just a process plus some memory, it can be paused,
snapshotted, or **live-migrated** to another host: copy its memory while it keeps running, then
repeatedly copy the pages it dirtied in the meantime, and finally pause it briefly to copy the
last few pages and the CPU state (Christopher Clark and colleagues, "Live Migration of Virtual
Machines", 2005). Cloud providers use it to move customers off failing hardware without them
noticing. At the other extreme, **microVMs** such as Amazon's Firecracker strip the device model
down to a few virtio devices and boot a minimal Linux guest in around an eighth of a second, its
authors report, giving each serverless function the isolation of a VM at nearly the cost of a
container (next lesson).

:::warning Common mistakes
1. **Calling QEMU on its own a virtualiser.** Without KVM it emulates every instruction; with
   KVM (`-accel kvm`) it becomes the device-model half of a hypervisor.
2. **Thinking "privileged" and "sensitive" mean the same.** The whole point of Popek and Goldberg
   is the gap between them; an instruction that reveals the mode without trapping is enough to
   break trap-and-emulate.
3. **Forgetting to advance the guest's PC after emulating an instruction**, or advancing it after
   *injecting* a trap (the guest's handler, not the next instruction, runs next).
4. **Confusing the address spaces.** A guest page-table entry holds a *guest physical* address;
   the hypervisor must translate it before using it, and the G-stage maps gPA, not gVA.
5. **Counting a nested walk as $n + m$.** Every guest PTE address needs its own host walk:
   $(n + 1)(m + 1) - 1$.
6. **Assuming passthrough is free of risk.** Without an IOMMU, a guest that controls a DMA-capable
   device can read and write any physical memory, including the hypervisor's.
:::

:::quiz Quick check
- q: "According to Popek and Goldberg, when can a trap-and-emulate VMM be built for an architecture?"
  options: ["When all privileged instructions are sensitive", "When all sensitive instructions are privileged (trap in user mode)", "When the architecture has at least three privilege modes", "When the architecture has hardware page tables"]
  answer: B
  solution: |
    1. Trap-and-emulate runs the guest kernel deprivileged and relies on traps to catch everything that touches or reveals privileged state.
    2. That works exactly when every sensitive instruction traps in user mode, i.e. the sensitive instructions are a subset of the privileged ones: **B**.
    3. A reverses the subset. C and D are not part of the theorem (Popek and Goldberg's machine model had two modes and relocation registers).
- q: "Which of these happen when a guest kernel in RISC-V VS-mode executes `csrw satp, a0`?"
  options: ["The hart traps to the hypervisor, which emulates the write", "The write goes to `vsatp`, with no trap", "The write goes to the real `satp`, changing the hypervisor's address space", "The instruction is ignored"]
  answer: B
  solution: |
    1. With the H extension, supervisor CSR accesses made in VS-mode are redirected by the hardware to the virtual supervisor CSRs.
    2. So `satp` means `vsatp` there, and no trap occurs: **B**.
    3. A describes classic trap-and-emulate without hardware support. C would break isolation. D would break equivalence, like x86's `POPF`.
- q: "With 4-level guest page tables and 4-level nested (host) tables, how many memory references can a single TLB miss need before the data is accessed?"
  options: ["8", "16", "24", "25"]
  answer: C
  solution: |
    1. Each of the 4 guest PTE reads needs a 4-step host walk plus the read: 4 × 5 = 20.
    2. The data's guest physical address needs one more host walk: 4.
    3. Total 24 = (4+1)(4+1) − 1: **C**. A (n + m) forgets that each guest PTE address must be translated; D adds the data access itself.
- q: "Which statements about device virtualisation are true? Select all that apply."
  type: multi
  options: ["Emulated devices work with unmodified guest drivers but need an exit for every register access", "virtio lets a driver submit many requests with a single notification", "Passthrough needs an IOMMU to stop the guest's device from reaching other memory with DMA", "xv6 can only run under QEMU because it has no disk driver"]
  answer: [A, B, C]
  solution: |
    1. A: emulation catches each MMIO access by leaving it unmapped, so every access exits.
    2. B: virtio's rings let the driver publish a batch and notify once.
    3. C: the IOMMU translates and checks device DMA addresses.
    4. D is false: xv6 has a virtio block driver, `virtio_disk.c`; it runs on any machine (real or virtual) that provides a virtio disk.
:::

## Exercises

:::exercise [easy] Check the Popek and Goldberg condition
Each instruction is a dict with `name`, `sensitive` and `traps_in_user` (booleans). Write
`culprits(isa)` returning the sorted list of names of instructions that break the condition, and
`virtualisable(isa)` returning `True` when there are none.

```python starter
def culprits(isa):
    pass

def virtualisable(isa):
    pass
```

```python tests
isa = [{"name": "ADD", "sensitive": False, "traps_in_user": False},
       {"name": "LOADPT", "sensitive": True, "traps_in_user": True},
       {"name": "READMODE", "sensitive": True, "traps_in_user": False},
       {"name": "SETIE", "sensitive": True, "traps_in_user": False},
       {"name": "HALT", "sensitive": False, "traps_in_user": True}]
assert culprits(isa) == ["READMODE", "SETIE"]
assert not virtualisable(isa)
assert virtualisable(isa[:2] + isa[4:]), "trapping but harmless instructions are fine"
assert virtualisable([]) and culprits([]) == []
```

:::solution
```python
def culprits(isa):
    return sorted(i["name"] for i in isa if i["sensitive"] and not i["traps_in_user"])

def virtualisable(isa):
    return not culprits(isa)
```
An instruction that traps without being sensitive (like `HALT` here) is harmless: the VMM just
emulates it, at some cost. Only sensitive instructions that do *not* trap are fatal, because the
VMM never gets the chance to intervene.
:::
:::

:::exercise [easy] Shadow or nested?
Write `nested_refs(n, m)` returning the worst-case memory references for a two-stage TLB miss,
and `average_cost(refs, miss_rate, ref_cost=1)` returning the average translation cost per memory
access, `miss_rate × refs × ref_cost` (hits cost nothing extra). Then write
`nested_slowdown(n, m, miss_rate)` returning the ratio of the nested cost to the native cost (an
`n`-level walk) at the same miss rate.

```python starter
def nested_refs(n, m):
    pass

def average_cost(refs, miss_rate, ref_cost=1):
    pass

def nested_slowdown(n, m, miss_rate):
    pass
```

```python tests
assert nested_refs(4, 4) == 24 and nested_refs(3, 3) == 15 and nested_refs(1, 1) == 3
assert nested_refs(4, 3) == 19, "a 2 MiB host page removes one host level"
assert abs(average_cost(24, 0.01) - 0.24) < 1e-12
assert abs(average_cost(4, 0.01, ref_cost=100) - 4.0) < 1e-12
assert nested_slowdown(4, 4, 0.02) == 6.0
assert nested_slowdown(3, 3, 0.5) == 5.0
```

:::solution
```python
def nested_refs(n, m):
    return (n + 1) * (m + 1) - 1

def average_cost(refs, miss_rate, ref_cost=1):
    return miss_rate * refs * ref_cost

def nested_slowdown(n, m, miss_rate):
    return average_cost(nested_refs(n, m), miss_rate) / average_cost(n, miss_rate)
```
The slowdown of a miss does not depend on the miss rate, but its *impact* does: at a 1% miss rate
24 extra references add 0.24 references per access, which is why workloads with large, scattered
memory (databases, graph analytics) suffer most in VMs, and why huge pages matter so much there.
Shadow paging has the native cost of 4 on a miss, but pays instead on every guest page-table
update.
:::
:::

:::exercise [medium] Emulate a guest's privileged instructions
Write `emulate(vcpu, instr)`, the VMM's handler for one trapped guest instruction. `vcpu` is a
dict with `regs` (a dict), `csr` (a dict with `sstatus`, `stvec`, `sepc`, `scause`, `satp`),
`mode` (`"S"` or `"U"`, the guest's virtual mode), `spp` and `pc`. Instructions are tuples:

* `("csrw", csr, reg)`: in virtual S-mode write the virtual CSR; `pc += 4`.
* `("csrr", reg, csr)`: in virtual S-mode read it into the register; `pc += 4`.
* `("sret",)`: in virtual S-mode, `mode = spp`, `spp = "U"`, `pc = csr["sepc"]`.
* `("ecall",)`: from virtual U-mode, inject a system call: `sepc = pc`, `scause = 8`, `spp = "U"`,
  `mode = "S"`, `pc = stvec`. From virtual S-mode, return `"hypercall"` and change nothing.
* Any `csrw`, `csrr` or `sret` from virtual U-mode is an illegal instruction **for the guest**:
  inject it like an ecall but with `scause = 2`.

Return `"ok"` (or `"hypercall"`).

```python starter
def emulate(vcpu, instr):
    pass
```

```python tests
def fresh(mode="S"):
    return {"regs": {"a0": 0, "a1": 0}, "csr": {"sstatus": 0, "stvec": 0, "sepc": 0,
            "scause": 0, "satp": 0}, "mode": mode, "spp": "U", "pc": 0x80000000}
v = fresh()
v["regs"]["a0"] = 0x80001000
assert emulate(v, ("csrw", "stvec", "a0")) == "ok"
assert v["csr"]["stvec"] == 0x80001000 and v["pc"] == 0x80000004
assert emulate(v, ("csrr", "a1", "stvec")) == "ok" and v["regs"]["a1"] == 0x80001000
v["csr"]["sepc"] = 0x0
emulate(v, ("sret",))
assert v["mode"] == "U" and v["pc"] == 0
v["pc"] = 0x24
emulate(v, ("ecall",))
assert (v["mode"], v["pc"], v["csr"]["sepc"], v["csr"]["scause"], v["spp"]) == \
    ("S", 0x80001000, 0x24, 8, "U")
emulate(v, ("csrr", "a0", "sepc"))
assert v["regs"]["a0"] == 0x24
u = fresh("U")
u["csr"]["stvec"], u["pc"] = 0x80001000, 0x30
assert emulate(u, ("csrw", "satp", "a0")) == "ok"
assert u["csr"]["satp"] == 0, "guest user code must not change the guest's satp"
assert (u["mode"], u["csr"]["scause"], u["csr"]["sepc"], u["pc"]) == ("S", 2, 0x30, 0x80001000)
k = fresh("S")
assert emulate(k, ("ecall",)) == "hypercall" and k["pc"] == 0x80000000
```

:::hint
Handle the U-mode cases first with a helper `inject(vcpu, cause)`. Remember that injecting a trap
does **not** advance the PC by 4: the guest's `sepc` records the trapping instruction, and its own
handler decides (as xv6's `usertrap` does for system calls).
:::

:::solution
```python
def inject(v, cause):
    v["csr"]["sepc"] = v["pc"]
    v["csr"]["scause"] = cause
    v["spp"] = v["mode"]
    v["mode"] = "S"
    v["pc"] = v["csr"]["stvec"]

def emulate(vcpu, instr):
    op = instr[0]
    if vcpu["mode"] == "U":
        inject(vcpu, 8 if op == "ecall" else 2)
        return "ok"
    if op == "csrw":
        vcpu["csr"][instr[1]] = vcpu["regs"][instr[2]]
        vcpu["pc"] += 4
    elif op == "csrr":
        vcpu["regs"][instr[1]] = vcpu["csr"][instr[2]]
        vcpu["pc"] += 4
    elif op == "sret":
        vcpu["mode"], vcpu["spp"] = vcpu["spp"], "U"
        vcpu["pc"] = vcpu["csr"]["sepc"]
    elif op == "ecall":
        return "hypercall"
    return "ok"
```
This is the core of a trap-and-emulate hypervisor: one handler that applies an instruction to the
virtual CPU, and an injection routine that makes a virtual trap look exactly like a real one to
the guest. An `ecall` from the guest *kernel* is a call to the layer below it, which on RISC-V is
how a kernel asks SBI firmware for services; under a hypervisor it becomes a hypercall.
:::
:::

:::exercise [medium] Build a shadow page table
Single-level page tables are dicts from page number to page number. Write
`shadow(guest_pt, host_pt)` returning the composed table mapping guest virtual page to host
physical page for every guest mapping whose guest physical page the host maps. Then write
`translate(guest_pt, host_pt, gva, page=4096)` returning the host physical address, or
`"guest fault"` if the guest has no mapping (the guest kernel must handle it) or `"host fault"`
if the guest physical page is not backed (the hypervisor must handle it, for example by
allocating a page).

```python starter
def shadow(guest_pt, host_pt):
    pass

def translate(guest_pt, host_pt, gva, page=4096):
    pass
```

```python tests
guest = {0: 7, 1: 3, 2: 9}            # gVPN -> gPPN
host = {7: 100, 3: 205}               # gPPN -> hPPN (gPPN 9 not backed yet)
assert shadow(guest, host) == {0: 100, 1: 205}
assert translate(guest, host, 0x1234) == 205 * 4096 + 0x234
assert translate(guest, host, 0x0010) == 100 * 4096 + 0x10
assert translate(guest, host, 0x2000) == "host fault"
assert translate(guest, host, 0x5000) == "guest fault"
host[9] = 300
assert shadow(guest, host)[2] == 300
assert shadow({}, host) == {}
```

:::solution
```python
def shadow(guest_pt, host_pt):
    return {gv: host_pt[gp] for gv, gp in guest_pt.items() if gp in host_pt}

def translate(guest_pt, host_pt, gva, page=4096):
    gv, off = divmod(gva, page)
    if gv not in guest_pt:
        return "guest fault"
    gp = guest_pt[gv]
    if gp not in host_pt:
        return "host fault"
    return host_pt[gp] * page + off
```
The distinction between the two faults is the heart of memory virtualisation. A guest fault is
*injected* into the guest (its kernel handles it as a normal page fault); a host fault is handled
by the hypervisor invisibly, often because it allocates guest memory lazily, exactly like lesson 4's
lazy allocation one level down. A shadow table must be updated whenever *either* table changes,
which is why the hypervisor write-protects the guest's page-table pages.
:::
:::

:::exercise [hard] A virtio device
Implement the device side of a split virtqueue. The queue size is `Q` (a power of two).
`desc` is a list of dicts `{"addr", "len", "flags", "next"}` (flag `NEXT = 1`, `WRITE = 2`);
`avail = {"idx": int, "ring": list}`, `used = {"idx": int, "ring": list}`; indices are 16-bit and
wrap from 65535 to 0, and ring slots are `idx % Q`. `memory` is a dict from address to a
`bytearray`. Write `process(q, last_avail, memory, disk)` that handles every request published
since `last_avail`: each chain is a 16-byte header (read-only; `memory[addr]` holds
`bytes([type]) + sector.to_bytes(8, "little")` padded to 16, type 0 = read, 1 = write), a data
buffer, and a 1-byte status buffer (`WRITE`). A read copies `disk[sector]` (a bytes object of the
data buffer's length) into the data buffer and requires the data descriptor to have `WRITE`; a
write copies the buffer into `disk[sector]` and requires it not to. Write the status into the
**last** descriptor of the chain, if that descriptor has `WRITE`: 0 on success, 1 on a malformed
request (wrong flags, or a chain that is not three long); copy no data for a malformed request.
Append `(head, written)` to
the used ring, where `written` is the number of bytes the device wrote (data plus status for a
read, 1 for a write or an error). Return the new `last_avail`.

```python starter
NEXT, WRITE = 1, 2

def process(q, last_avail, memory, disk):
    pass
```

```python tests
Q = 4
def hdr(t, sector):
    return bytearray(bytes([t]) + sector.to_bytes(8, "little") + bytes(7))
memory = {0x100: hdr(0, 46), 0x200: bytearray(8), 0x300: bytearray(1),
          0x400: hdr(1, 34), 0x500: bytearray(b"inodeblk"), 0x600: bytearray(b"\xff")}
disk = {46: b"datablk!", 34: b"oldinode"}
desc = [{"addr": 0x100, "len": 16, "flags": NEXT, "next": 1},          # read: 0 -> 1 -> 2
        {"addr": 0x200, "len": 8, "flags": NEXT | WRITE, "next": 2},
        {"addr": 0x300, "len": 1, "flags": WRITE, "next": 0},
        {"addr": 0x400, "len": 16, "flags": NEXT, "next": 4},          # write: 3 -> 4 -> 5
        {"addr": 0x500, "len": 8, "flags": NEXT, "next": 5},
        {"addr": 0x600, "len": 1, "flags": WRITE, "next": 0}]
q = {"desc": desc, "Q": Q, "avail": {"idx": 2, "ring": [0, 3, 0, 0]},
     "used": {"idx": 0, "ring": [None] * Q}}
assert process(q, 0, memory, disk) == 2
assert bytes(memory[0x200]) == b"datablk!" and memory[0x300][0] == 0
assert disk[34] == b"inodeblk" and memory[0x600][0] == 0
assert q["used"]["idx"] == 2 and q["used"]["ring"][:2] == [(0, 9), (3, 1)]
# a malformed read: the data buffer is not marked WRITE
memory[0x200][:] = bytes(8)
desc[1]["flags"] = NEXT
q["avail"]["ring"][2] = 0
q["avail"]["idx"] = 3
assert process(q, 2, memory, disk) == 3
assert memory[0x300][0] == 1 and bytes(memory[0x200]) == bytes(8), "nothing copied"
assert q["used"]["ring"][2] == (0, 1)
# indices wrap at 16 bits
desc[1]["flags"] = NEXT | WRITE
q2 = {"desc": desc, "Q": Q, "avail": {"idx": 1, "ring": [0, 0, 0, 3]},
      "used": {"idx": 65535, "ring": [None] * Q}}
assert process(q2, 65535, memory, disk) == 1, "65535 + 1 wraps to 0, then 1"
assert q2["used"]["idx"] == 1
```

:::hint
Loop `while last_avail != q["avail"]["idx"]`. Collect the chain by following `next` while the
`NEXT` flag is set. Validate before copying anything. Increment indices with `(x + 1) & 0xFFFF`
and index rings with `% Q`. The test with `avail["idx"] = 1` and `last_avail = 65535` must process
two entries: slots 3 and 0.
:::

:::solution
```python
NEXT, WRITE = 1, 2

def process(q, last_avail, memory, disk):
    Q, desc = q["Q"], q["desc"]
    while last_avail != q["avail"]["idx"]:
        head = q["avail"]["ring"][last_avail % Q]
        chain, i = [], head
        while True:
            d = desc[i]
            chain.append(d)
            if not d["flags"] & NEXT or len(chain) == 4:
                break
            i = d["next"]
        written = 1
        ok = False
        if len(chain) == 3 and chain[2]["flags"] & WRITE and not chain[0]["flags"] & WRITE:
            h = memory[chain[0]["addr"]]
            kind, sector = h[0], int.from_bytes(h[1:9], "little")
            data = chain[1]
            if kind == 0 and data["flags"] & WRITE:
                memory[data["addr"]][:data["len"]] = disk[sector][:data["len"]]
                written, ok = data["len"] + 1, True
            elif kind == 1 and not data["flags"] & WRITE:
                disk[sector] = bytes(memory[data["addr"]][:data["len"]])
                ok = True
        if chain[-1]["flags"] & WRITE:
            memory[chain[-1]["addr"]][0] = 0 if ok else 1
        u = q["used"]
        u["ring"][u["idx"] % Q] = (head, written)
        u["idx"] = (u["idx"] + 1) & 0xFFFF
        last_avail = (last_avail + 1) & 0xFFFF
    return last_avail
```
Real devices are just this careful: the guest controls every byte of the descriptors, so a device
model (in QEMU or in hardware) must validate flags, lengths and chain shapes before touching
memory, and must never follow a chain forever. Bugs in exactly this code have been some of the
worst **VM escapes**, where a guest corrupts the hypervisor's memory through a malformed request.
The free-running 16-bit indices let the driver and the device each own one counter and compare
them without locks; `idx % Q` only works because `Q` is a power of two that divides 65,536.
:::
:::

:::exercise [hard] Live migration by pre-copy
A VM with `npages` pages is migrated by pre-copy. Round 1 sends every page. While round $k$ is
being sent, the guest dirties the pages in `dirty[k - 1]` (a list of sets, one per round; rounds
beyond the list dirty nothing). Each later round sends the pages dirtied during the previous round.
Pre-copy stops when the set to send next has at most `threshold` pages or `max_rounds` rounds have
been sent; then the VM is paused and that final set is sent (the **stop-and-copy**). Write
`migrate(npages, dirty, threshold, max_rounds)` returning `(rounds, total_sent, downtime_pages)`,
where `rounds` counts the pre-copy rounds, `total_sent` all pages sent including the final copy,
and `downtime_pages` the size of the final copy.

```python starter
def migrate(npages, dirty, threshold, max_rounds):
    pass
```

```python tests
assert migrate(1000, [set(range(100)), set(range(10)), set()], 20, 30) == (2, 1110, 10)
assert migrate(1000, [], 0, 30) == (1, 1000, 0), "an idle VM: one round, no downtime copy"
hot = set(range(500))
assert migrate(1000, [hot] * 50, 20, 5) == (5, 3500, 500), "a write-heavy VM never converges"
assert migrate(100, [set(range(50)), set(range(30)), set(range(25))], 25, 30) == (3, 205, 25), \
    "the stopping rule uses <= threshold"
```

:::hint
Keep `to_send = set(range(npages))` and a round counter `k = 0`. Loop: send `to_send` (add its
size to the total, increment `k`), set `to_send = dirty[k - 1]` if it exists, else the empty set;
stop when `len(to_send) <= threshold` or `k == max_rounds`. Then send `to_send` once more as the
final copy.
:::

:::solution
```python
def migrate(npages, dirty, threshold, max_rounds):
    to_send = set(range(npages))
    total, k = 0, 0
    while True:
        total += len(to_send)
        k += 1
        to_send = dirty[k - 1] if k - 1 < len(dirty) else set()
        if len(to_send) <= threshold or k == max_rounds:
            break
    total += len(to_send)
    return k, total, len(to_send)
```
In the third test the guest rewrites 500 pages in every round, so pre-copy cannot converge: after
5 rounds the migrator gives up and pauses the VM to copy 500 pages, a long downtime. Real systems
detect this and **throttle** the guest's CPU to slow its writing, or switch to **post-copy**:
move the CPU state first and fetch pages on demand from the old host, turning each first access
into a network page fault, a cousin of lesson 4's demand paging. (The last test accepts either of
two answers because the stopping rule is checked after the third round: with threshold 25 and 25
dirty pages, the loop stops and the final copy is 25 pages, giving `(3, 205, 25)`.)
:::
:::

:::summary
- A **VMM** (hypervisor) must provide **equivalence**, **resource control** and **efficiency**; an emulator like QEMU's TCG gives the first two but not the third.
- **Trap-and-emulate** runs the guest kernel deprivileged, lets privileged instructions trap, and applies their effects to a **virtual CPU**; guest traps are **injected** by faking `sepc`, `scause` and the mode.
- **Popek and Goldberg**: a machine is virtualisable if its sensitive instructions are a subset of its privileged ones. x86 was not (`POPF`), so VMware used **binary translation**, Xen **paravirtualisation** (hypercalls), and then Intel and AMD added **hardware support**. RISC-V passes the test, and its **H extension** adds HS, VS and VU modes with virtual supervisor CSRs.
- Memory needs gVA → gPA → hPA: **shadow page tables** compose them in software, trapping guest PTE updates; **two-stage translation** (EPT, NPT, G-stage with `hgatp`) does it in hardware at a TLB-miss cost of $(n+1)(m+1)-1$ references.
- Devices are **emulated** (an exit per register access), **paravirtual** (**virtio** queues: descriptors, available ring, used ring), or **passed through** with an IOMMU.
- Hypervisors are type 1 or type 2; KVM turns Linux into one with QEMU as the device model; VMs can be snapshotted and **live-migrated**, and microVMs like Firecracker make them nearly as light as containers.
:::
