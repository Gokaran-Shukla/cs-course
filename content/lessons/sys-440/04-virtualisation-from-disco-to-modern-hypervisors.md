---
title: "Virtualisation: from Disco to modern hypervisors"
minutes: 120
objectives:
  - "Explain Disco's argument for running commodity operating systems on a thin virtual machine monitor, and critique its evaluation"
  - "Compare binary translation, paravirtualisation and hardware-assisted virtualisation, and reproduce in miniature why early hardware support was not always faster"
  - "Explain ballooning, content-based page sharing and the idle memory tax from the ESX Server paper, and simulate each"
  - "Describe modern hypervisors (KVM, nested paging, virtio, microVMs) and the trade-off between VMs and containers"
---

In 1997, building an operating system for a new 64-processor machine took years, and the commodity
operating systems of the day ran badly on it. A team of three asked a strange question: what if,
instead of rewriting the operating system, we wrote a small program that sits *underneath* it and
makes the big machine look like many small ones? The idea was twenty-five years old, from the
mainframe era, and widely thought to be obsolete. Their paper, *Disco*, appeared at SOSP, its
authors founded a company to commercialise the idea, and within a decade virtual machines ran
most of the world's servers. Today every cloud instance, every serverless function and many phone
security features run inside a virtual machine. This lesson reads the papers that took
virtualisation from a research revival to infrastructure, asks what each one actually measured, and
reproduces their central results in miniature: the cost model that explains why the first hardware
support for virtualisation was often *slower* than software, and the memory-management tricks that
let one server pack many more virtual machines than its memory would seem to allow.

You met the mechanics in sys-341: trap-and-emulate, the Popek and Goldberg condition, shadow page
tables, two-stage translation and virtio. Here the questions are different: *why* each design was
chosen, what evidence supported it, and what it traded away.

## Disco: virtual machines return

Edouard Bugnion, Scott Devine and Mendel Rosenblum's *Disco: Running Commodity Operating Systems on
Scalable Multiprocessors* (SOSP 1997; ACM Transactions on Computer Systems, 1997) starts from a
problem of *software*, not hardware. Scalable shared-memory multiprocessors with **non-uniform memory
access** (**NUMA**, where each processor reaches its own node's memory faster than other nodes') were
arriving, but commodity operating systems were not ready for them: they did not scale to many
processors, did not place memory near the processors using it, and were not fault-tolerant across
nodes. Adapting an operating system with millions of lines of code takes years, and it falls behind
the hardware.

The insight: insert a thin **virtual machine monitor** between the hardware and the operating
system. Run several copies of a commodity operating system (IRIX, on MIPS processors), each in its
own small virtual machine that it can manage well, and let the monitor handle the global problems:
scalability, NUMA placement, fault containment. The monitor is small (about 13,000 lines of code), so it can keep up with the hardware. Specialised
operating systems for single applications can run alongside the general-purpose ones.

The mechanisms:

* **Virtual CPUs** with trap-and-emulate of privileged instructions (MIPS is classically
  virtualisable, so no binary translation is needed).
* **Physical-to-machine memory mapping**: each VM sees "physical" pages numbered from 0; Disco maps
  them to real **machine pages** with a per-VM table (the **pmap**). On MIPS the TLB is filled by
  software, so Disco intercepts TLB refills and inserts the composed mapping, caching recent ones
  in a large software **second-level TLB**.
* **NUMA management**: Disco watches which processors miss in the cache on which pages (the FLASH
  hardware counts this), and **migrates** a page to the node using it, or **replicates** read-only
  pages on several nodes, by changing machine mappings without the guest noticing.
* **Transparent page sharing**: VMs that read the same disk block (the operating system's code, a
  shared file) get the same machine page, mapped read-only and copied on write. A virtual network
  between VMs passes data by remapping pages instead of copying.

### Reproducing transparent sharing

Sharing is what makes "many small VMs" affordable: without it, eight copies of an operating system
use eight times the memory. Here is a miniature of the effect, in the style later used by ESX
Server (next section): each VM's pages are partly zero pages, partly pages of the same operating
system and libraries (drawn from a common pool), and partly private data. Pages are matched by a hash
of their contents, then compared in full, because a hash match is only a hint.

```python run
import hashlib, random

def make_vm(rng, os_pool, n_pages=2000, zero=0.15, os_frac=0.35):
    pages = []
    for _ in range(n_pages):
        r = rng.random()
        if r < zero:
            pages.append(bytes(64))               # a zeroed page (64 bytes stand for 4 KiB)
        elif r < zero + os_frac:
            pages.append(rng.choice(os_pool))     # OS code, libraries, shared files
        else:
            pages.append(rng.randbytes(64))       # private application data
    return pages

def machine_pages_needed(vms):
    table = {}                                    # hash -> distinct contents with that hash
    machine = 0
    for pages in vms:
        for p in pages:
            bucket = table.setdefault(hashlib.sha1(p).digest()[:8], [])
            if p in bucket:                       # full comparison before sharing
                continue
            bucket.append(p)
            machine += 1
    return machine

rng = random.Random(7)
os_pool = [rng.randbytes(64) for _ in range(900)]
for n in [1, 2, 4, 8, 16]:
    vms = [make_vm(rng, os_pool) for _ in range(n)]
    guest = sum(len(v) for v in vms)
    m = machine_pages_needed(vms)
    print(f"{n:>2} VMs: guest pages {guest:6}  machine pages {m:6}  saved {100 * (1 - m / guest):5.1f}%")
```

The savings grow with the number of similar VMs and level off at the fraction of memory that is
private. The *shape* is what both Disco and ESX report: sharing pays most when many VMs run the same
software. The absolute percentages depend entirely on the mix of pages, which is the first thing to
ask about any paper's sharing numbers.

:::example A critique of Disco's evaluation
**Problem.** Write the weaknesses and questions part of a critique of Disco, with one experiment that
would address each.

**Plan.** Go through the claim card: the claims are scalability, NUMA performance and modest
overhead for *unmodified* commodity operating systems. For each, ask what the evidence was.

**Solution.**

1. *The hardware did not exist yet.* FLASH, the target machine, was not available, so most of the
   evaluation ran on the SimOS machine simulator. Simulators can miss effects (interrupt behaviour,
   memory-system contention) that dominate virtualisation overhead. *Experiment:* repeat the key
   overhead measurements on any real MIPS multiprocessor available, and validate the simulator against
   it on the same workloads.
2. *"Commodity, unmodified" was not quite true.* IRIX had to be changed in small ways: its kernel
   ran in an address segment that bypasses the TLB, which a monitor cannot intercept, so it was relinked
   to run in mapped space, and some device drivers and hints were added. *Question:* how large and how
   general are the required changes, and could the authors have applied them to a second OS?
3. *Short workloads.* Simulation limits runs to seconds of virtual time, so long-term effects (memory
   fragmentation, page-migration stability) are unmeasured. *Experiment:* a long-running server
   workload with periodic phase changes, measuring how much page migration oscillates.
4. *Sharing depends on workload similarity.* The memory savings come from VMs running the same OS and
   reading the same files. *Experiment:* VMs running different OS versions and different applications.

**Check.** None of these makes the paper wrong; they bound what it proved. History supports the
central claim strongly: the approach was commercialised successfully on ordinary x86 machines, a
platform the paper did not evaluate at all.
:::

## The x86 problem and three answers

Disco ran on MIPS, which satisfies the Popek and Goldberg condition. The x86 did not: some
sensitive instructions (such as `popf`, which silently ignores changes to the interrupt flag in user
mode) do not trap when run deprivileged. Three answers appeared, each described by a famous paper.

* **Binary translation** (the first commercial x86 hypervisors, late 1990s): the monitor translates the guest kernel's
  code on the fly into safe code, replacing sensitive instructions with calls into the monitor, and
  caches the translations. Guest user code runs directly.
* **Paravirtualisation**: Paul Barham and colleagues' *Xen and the Art of Virtualization* (SOSP 2003)
  modifies the guest kernel to call the hypervisor explicitly (**hypercalls**) instead of executing
  sensitive instructions, and to batch page-table updates. It gives up running unmodified operating
  systems in exchange for simplicity and speed; the paper reported overheads of a few per cent on
  standard benchmarks.
* **Hardware assistance** (Intel VT-x and AMD-V, from about 2005): a new processor mode for guests in
  which sensitive operations cause a **VM exit** to the hypervisor, with guest state saved in a control
  structure in memory.

You would expect hardware to win. Keith Adams and Ole Agesen's *A Comparison of Software and Hardware
Techniques for x86 Virtualization* (ASPLOS 2006) measured both and found that the first-generation
hardware was often *slower*. A VM exit and re-entry cost thousands of cycles on those processors, and
hardware assistance did nothing for memory virtualisation: the hypervisor still maintained shadow
page tables, so every guest page-table update and many page faults caused an exit. Binary
translation, by contrast, could turn a page-table write into a short inline call into the monitor,
far cheaper than an exit; but it paid for system calls, which in a translated guest must bounce
through the monitor, while hardware let guest system calls run without any exit.

That gives a cost model: overhead = sum over event types of (events per unit of work) x (extra cost
per event). Here is a miniature with *illustrative* costs in cycles (chosen to show the shape the
paper reports, not measured values), for four kinds of workload and three monitors, the third using
the later **nested paging** hardware (sold as RVI and EPT), which
removed shadow page tables at the price of more expensive TLB misses:

```python run
# extra cycles per event, illustrative
costs = {
    "binary translation":      {"syscall": 1500, "pte_write": 300,  "io_exit": 1500, "tlb_miss": 0},
    "hardware, shadow tables": {"syscall": 0,    "pte_write": 2500, "io_exit": 3500, "tlb_miss": 0},
    "hardware, nested paging": {"syscall": 0,    "pte_write": 0,    "io_exit": 3500, "tlb_miss": 120},
}
# events per million guest instructions, illustrative
workloads = {
    "compute-bound":     {"syscall": 2,   "pte_write": 2,   "io_exit": 0,   "tlb_miss": 200},
    "system-call heavy": {"syscall": 150, "pte_write": 5,   "io_exit": 5,   "tlb_miss": 300},
    "process creation":  {"syscall": 60,  "pte_write": 300, "io_exit": 5,   "tlb_miss": 2000},
    "I/O heavy":         {"syscall": 50,  "pte_write": 20,  "io_exit": 100, "tlb_miss": 300},
}

def overhead(events, cost):
    return sum(events[e] * cost[e] for e in events) / 1e6   # fraction of 1M cycles

print(f"{'workload':>18} " + " ".join(f"{name:>24}" for name in costs))
for w, ev in workloads.items():
    print(f"{w:>18} " + " ".join(f"{100 * overhead(ev, c):23.1f}%" for c in costs.values()))
```

The crossover is the paper's finding: hardware wins on system-call-heavy work, binary translation wins
on workloads that create processes and update page tables (the paper's examples included compiling
and forking benchmarks), and neither matters for pure computation. Nested paging, which arrived with
the next processor generation, removed the page-table exits, and exit latencies fell with each
generation; by around 2010 hardware assistance had become the default. A good reading habit follows:
a result about *first-generation* hardware is a statement about costs that may change, so record the
cost parameters, not only the winner.

The cost of nested paging is the **two-dimensional page walk** you computed in sys-341: with $g$
guest levels and $h$ host levels, a TLB miss can take $(g+1)(h+1) - 1$ memory references, 24 for
four levels each, against 4 natively. Ravi Bhargava, Benjamin Serebrin, Francesco Spadini and
Srilatha Manne's *Accelerating Two-Dimensional Page Walks for Virtualized Systems* (ASPLOS 2008)
showed how page-walk caches cut that cost, and large pages cut it further.

## Managing memory in a hypervisor

Carl A. Waldspurger's *Memory Resource Management in VMware ESX Server* (OSDI 2002) solves a problem
Disco left open: a server hosting many VMs should **overcommit** memory, promising the VMs more in
total than the machine has, because most VMs do not use all of theirs. But the hypervisor does not
know which guest pages matter; only the guest does. The paper introduces three mechanisms, each worth
knowing by name.

**Ballooning.** A small **balloon driver** inside each guest allocates pinned memory when the
hypervisor asks it to "inflate". The guest, now short of memory, uses its *own* replacement policy to
decide what to page out, and the hypervisor reclaims the machine pages behind the balloon. The
alternative, the hypervisor paging guest memory to disk itself, must choose victims blind, and risks
**double paging**: the hypervisor evicts a page that the guest then also chooses to page out, reading it
back in only to write it out again.

**Content-based page sharing.** Like Disco's sharing, but without modifying the guest or knowing which
pages came from the same disk block: ESX scans pages, hashes their contents, and shares any two pages
that turn out to be identical, copy-on-write. The simulation in the previous section is exactly this
algorithm.

**The idle memory tax.** Memory is divided by **shares**: a VM with twice the shares is entitled to twice
the memory. But pure proportional share lets an idle VM hoard memory that a busy VM needs. ESX charges
idle pages more. With $S$ shares, $P$ pages allocated, a fraction $f$ of them actively used, and a tax
rate $\tau$, the VM's **shares-per-page ratio** is

$$
\rho = \frac{S}{P\,\bigl(f + k\,(1-f)\bigr)}, \qquad k = \frac{1}{1-\tau},
$$

so an idle page costs $k$ times an active one. When memory must be reclaimed, ESX takes it from the VM
with the lowest $\rho$. With $\tau = 0$ this is plain proportional share; as $\tau \to 1$, idle memory
is reclaimed first. ESX estimates $f$ by **statistical sampling**: it periodically invalidates the
mappings of a small random sample of each VM's pages and counts how many are touched again.

:::example How much does the idle memory tax move?
**Problem.** Two VMs have equal shares and each wants 1,000 MB, but only 1,000 MB of machine memory
is free. One VM actively uses all its memory; the other actively uses only 100 MB. How is memory
divided with no tax, and with ESX's default tax rate of 75%?

**Plan.** Reclaim one megabyte at a time from the VM with the lowest $\rho$ until the total fits. In
the end the two VMs have (nearly) equal $\rho$, so we can also solve for that point directly.

**Solution.**

1. With $\tau = 0$, $k = 1$ and $\rho = S/P$: equal shares give equal pages, 500 MB each.
2. With $\tau = 0.75$, $k = 4$. The busy VM has $f = 1$, so $\rho_{\text{busy}} = S / P_b$. The idle
   VM has $f = 100/P_i$, so $P_i(f + 4(1-f)) = 4P_i - 300$ and $\rho_{\text{idle}} = S/(4P_i - 300)$.
3. Equal ratios need $P_b = 4P_i - 300$; with $P_b + P_i = 1000$, $5P_i = 1300$, so $P_i = 260$ and
   $P_b = 740$.

```python run
def allocate(vms, memory, tau, step=1):
    """vms: name -> (shares, demand, active). Reclaim from the lowest shares-per-page ratio."""
    k = 1 / (1 - tau)
    alloc = {n: d for n, (s, d, a) in vms.items()}
    def rho(n):
        s, d, a = vms[n]
        P = alloc[n]
        f = min(1.0, a / P)
        return s / (P * (f + k * (1 - f)))
    while sum(alloc.values()) > memory:
        victim = min((n for n in alloc if alloc[n] > step), key=rho)
        alloc[victim] -= step
    return alloc

vms = {"busy": (1000, 1000, 1000), "idle": (1000, 1000, 100)}
for tau in [0.0, 0.25, 0.5, 0.75, 0.9]:
    a = allocate(vms, 1000, tau)
    print(f"tax {tau:4.2f}: busy VM gets {a['busy']:4} MB, idle VM gets {a['idle']:4} MB")
```

**Check.** The simulation gives 740 and 260 at 75%, matching the algebra, and shows the tax as a
dial between pure proportional share and pure working-set allocation. The idle VM keeps more than its
100 MB working set because the tax is not infinite: shares still mean something.
:::

## Modern hypervisors

The designs above now sit inside a handful of production systems.

**KVM.** Avi Kivity and colleagues' *kvm: the Linux Virtual Machine Monitor* (Ottawa Linux Symposium,
2007) made the Linux kernel itself a hypervisor: a kernel module drives VT-x or AMD-V, each virtual CPU is
an ordinary Linux thread, and guest memory is ordinary process memory, so Linux's scheduler, memory
manager and drivers are reused rather than rewritten. A user-space program (originally QEMU) emulates
devices. This is the opposite of Disco's "thin monitor below everything": it argues that the hard parts
of a hypervisor are the parts an operating system already has.

**Paravirtual and direct I/O.** Devices are the main remaining source of exits. **virtio** (from sys-341)
uses shared-memory rings so a guest batches many requests per exit; **SR-IOV** network cards present
many virtual functions, one of which is handed directly to a guest, with an **IOMMU** translating and
restricting its DMA, so data moves with no hypervisor involvement at all.

**MicroVMs.** Alexandru Agache and colleagues' *Firecracker: Lightweight Virtualization for Serverless
Applications* (NSDI 2020) builds a monitor on KVM for serverless functions: a minimal device model (a
few virtio devices, a serial console) written in a memory-safe language, so that each function gets
the isolation of a VM while booting in a fraction of a second with a few MiB of overhead, and thousands
can share a host. The argument, that a VM's hardware-enforced boundary is a smaller attack surface than
the whole Linux system-call interface that containers share, connects to sys-341's lesson on containers.
Filipe Manco and colleagues' *My VM is Lighter (and Safer) than your Container* (SOSP 2017) made the
same point from the other side, booting minimal VMs in milliseconds.

**Confidential computing.** AMD SEV and Intel TDX encrypt a VM's memory so that even the hypervisor
cannot read it, turning the trust relationship of the last fifty years upside down: the guest no
longer trusts the monitor. This is an active research area, with attacks on and defences of these
designs appearing at every security and systems conference.

:::warning Common mistakes
1. **"Hardware virtualisation is always faster."** Not for first-generation hardware on page-table and
   process-heavy workloads, as Adams and Agesen showed; performance depends on exit costs, which changed
   with every processor generation.
2. **Confusing paravirtualisation with hardware assistance.** Paravirtualisation changes the *guest*
   to call the hypervisor; hardware assistance changes the *processor* so an unmodified guest traps.
   Modern systems combine both (hardware CPU virtualisation, paravirtual virtio devices).
3. **Treating a hash match as proof of identical pages.** Hashes collide; sharing must compare full
   contents before mapping two pages to one, or a guest's data could silently change.
4. **Overlooking side channels of sharing.** Shared pages leak information: a VM can tell whether
   another VM holds a page by timing a write to its own copy (copy-on-write makes it slow). Many clouds
   disable cross-VM sharing for this reason.
5. **Applying proportional share without a tax.** Pure share-based allocation lets idle VMs hoard
   memory; it is fair on paper and wasteful in practice.
6. **Forgetting what an evaluation ran on.** Disco was measured largely on a simulator and early x86
   comparisons on first-generation hardware; note the platform when you quote a number.
:::

:::quiz Quick check
- q: "Why did Disco not need binary translation, while early x86 hypervisors did?"
  options: ["MIPS has no privileged instructions", "On MIPS every sensitive instruction traps when executed in user mode, so trap-and-emulate works; on x86 some sensitive instructions do not trap", "Disco modified every guest instruction", "MIPS processors had hardware virtualisation support"]
  answer: B
  solution: |
    1. Trap-and-emulate needs every sensitive instruction to be privileged (the Popek and Goldberg condition).
    2. MIPS satisfies it; x86 had instructions such as `popf` that behave differently in user mode without trapping: **B**.
    3. A is false; C describes paravirtualisation or translation, not Disco; D is false, since such support came much later.
- q: "Under an idle memory tax of 75%, how many times more does an idle page cost than an active one?"
  options: ["0.75", "1.75", "4", "7.5"]
  answer: C
  solution: |
    1. Idle pages cost $k = 1/(1-\tau)$ times active ones.
    2. With $\tau = 0.75$, $k = 1/0.25 = 4$: **C**.
    3. A and B misread the rate as the cost; D has no basis.
- q: "According to Adams and Agesen, which workloads ran relatively better under binary translation than under first-generation hardware assistance? Select all that apply."
  type: multi
  options: ["Workloads that create many processes and update page tables often", "Pure computation in user mode", "Workloads dominated by guest system calls", "Workloads causing many page faults handled through shadow page tables"]
  answer: [A, D]
  solution: |
    1. A and D: with shadow page tables, page-table updates and faults cause expensive VM exits under hardware assistance, while binary translation turns them into cheap inline calls.
    2. B: pure user-mode computation runs natively under both, so neither has an advantage.
    3. C: guest system calls run without exits under hardware assistance but bounce through the monitor under translation, so hardware wins there.
- q: "Why does ballooning usually beat the hypervisor paging guest memory out on its own?"
  options: ["The balloon driver compresses memory", "The guest knows which of its pages are least valuable and chooses them with its own policy, avoiding blind choices and double paging", "Ballooning needs no cooperation from the guest", "Ballooning frees memory instantly without any paging"]
  answer: B
  solution: |
    1. The hypervisor sees only machine pages, not which ones the guest considers cold.
    2. Inflating the balloon makes the guest choose, with its own replacement policy, what to give up: **B**.
    3. A is false (compression is a separate technique); C is false, since a driver in the guest is needed; D is false: the guest may have to page out to free memory for the balloon.
:::

## Exercises

:::exercise [easy] The two-dimensional walk
Write `walk_refs(g, h)` returning the worst-case number of memory references for a TLB miss with
`g`-level guest page tables and `h`-level host (nested) page tables, where `h = 0` means no
virtualisation. Then write `slowdown(g, h)` returning `walk_refs(g, h) / walk_refs(g, 0)`.

```python starter
def walk_refs(g, h):
    pass

def slowdown(g, h):
    pass
```

```python tests
assert walk_refs(4, 0) == 4
assert walk_refs(4, 4) == 24
assert walk_refs(5, 5) == 35
assert walk_refs(2, 3) == 11
assert slowdown(4, 4) == 6
```

:::solution
```python
def walk_refs(g, h):
    return (g + 1) * (h + 1) - 1

def slowdown(g, h):
    return walk_refs(g, h) / walk_refs(g, 0)
```
Each of the `g` guest page-table pointers is a guest-physical address that needs an `h`-level host
walk plus the read itself ($h + 1$ references), and the final guest-physical data address needs one
more host walk of `h` references: $g(h+1) + h = (g+1)(h+1) - 1$. Without nesting, `h = 0` and the
formula gives `g`. With five-level tables on both sides a miss costs 35 references, which is why page-walk
caches and large pages matter so much for virtualised workloads.
:::
:::

:::exercise [easy] Counting shared pages
Each VM is a list of page contents (hashable values). Write `machine_pages(vms)` returning how many
machine pages are needed if identical pages are shared across and within VMs, and `saving(vms)`
returning the fraction of guest pages saved, `1 - machine / guest`.

```python starter
def machine_pages(vms):
    pass

def saving(vms):
    pass
```

```python tests
vms = [["os1", "os2", "zero", "zero", "a"], ["os1", "os2", "zero", "b"]]
assert machine_pages(vms) == 5           # os1, os2, zero, a, b
assert abs(saving(vms) - (1 - 5 / 9)) < 1e-12
assert machine_pages([["x"], ["y"]]) == 2 and saving([["x"], ["y"]]) == 0
assert machine_pages([[0] * 100]) == 1, "zero pages within one VM share too"
```

:::solution
```python
def machine_pages(vms):
    return len({p for vm in vms for p in vm})

def saving(vms):
    guest = sum(len(vm) for vm in vms)
    return 1 - machine_pages(vms) / guest
```
Sharing keeps one machine page per distinct content, so the count is the size of the set of all
pages. Real systems cannot build that set directly: they hash pages, keep a table of hashes, compare
full contents on a match, and mark shared pages copy-on-write. Zero pages are typically the largest
single win, which is why many hypervisors special-case them.
:::
:::

:::exercise [medium] The idle memory tax
Write `allocate(vms, memory, tau)` as in the worked example: `vms` maps a name to
`(shares, demand, active)` in MB; start each VM at its demand and repeatedly take 1 MB from the VM with
the lowest shares-per-page ratio (only from VMs holding more than 1 MB), breaking ties by name, until
the total is at most `memory`. Return the dict of allocations.

```python starter
def allocate(vms, memory, tau):
    pass
```

```python tests
two = {"busy": (1000, 1000, 1000), "idle": (1000, 1000, 100)}
assert allocate(two, 1000, 0.0) == {"busy": 500, "idle": 500}
a = allocate(two, 1000, 0.75)
assert a == {"busy": 740, "idle": 260}, a
assert allocate(two, 5000, 0.75) == {"busy": 1000, "idle": 1000}, "no pressure, no reclaim"
three = {"a": (2000, 900, 900), "b": (1000, 900, 900), "c": (1000, 900, 900)}
r = allocate(three, 1200, 0.5)
assert r == {"a": 600, "b": 300, "c": 300}, r
```

:::hint
Compute `f = min(1, active / P)` from the *current* allocation `P` inside the ratio. With ties broken
by name, `min(names, key=lambda n: (rho(n), n))` does the job.
:::

:::solution
```python
def allocate(vms, memory, tau):
    k = 1 / (1 - tau)
    alloc = {n: d for n, (s, d, a) in vms.items()}

    def rho(n):
        s, d, a = vms[n]
        P = alloc[n]
        f = min(1.0, a / P)
        return s / (P * (f + k * (1 - f)))

    while sum(alloc.values()) > memory:
        names = [n for n in alloc if alloc[n] > 1]
        victim = min(names, key=lambda n: (rho(n), n))
        alloc[victim] -= 1
    return alloc
```
Taking from the lowest ratio means taking from whoever has the most memory per share, after charging
idle memory extra. With all memory active (the three-VM test), the tax has no effect and memory is
divided in proportion to shares, 2:1:1. Recomputing `f` as the allocation shrinks matters: as an idle
VM loses idle pages, its active fraction rises and it becomes more expensive to squeeze further, so the
process converges instead of stripping it to its working set.
:::
:::

:::exercise [medium] Which monitor wins?
`costs` maps a monitor's name to a dict of extra cycles per event; `events` maps event types to counts
per million instructions. Write `overhead(events, cost)` returning the fractional overhead (extra
cycles divided by one million), `winner(events, costs)` returning the name of the monitor with the
least overhead, and `crossover(base, extra_event, costs, a, b, limit=10000)` returning the smallest
integer count `n` of `extra_event` added to `base` at which monitor `a`'s overhead becomes strictly
lower than monitor `b`'s (or `None` if it never does up to `limit`).

```python starter
def overhead(events, cost):
    pass

def winner(events, costs):
    pass

def crossover(base, extra_event, costs, a, b, limit=10000):
    pass
```

```python tests
costs = {"bt": {"syscall": 1500, "pte": 300}, "hw": {"syscall": 0, "pte": 2500}}
assert abs(overhead({"syscall": 100, "pte": 0}, costs["bt"]) - 0.15) < 1e-12
assert winner({"syscall": 100, "pte": 10}, costs) == "hw"
assert winner({"syscall": 10, "pte": 100}, costs) == "bt"
n = crossover({"syscall": 100, "pte": 0}, "pte", costs, "bt", "hw")
assert n == 69, n          # 150000 + 300n < 2500n  <=>  n > 68.18
assert crossover({"syscall": 0, "pte": 0}, "syscall", costs, "bt", "hw") is None
```

:::solution
```python
def overhead(events, cost):
    return sum(count * cost[e] for e, count in events.items()) / 1e6

def winner(events, costs):
    return min(costs, key=lambda name: overhead(events, costs[name]))

def crossover(base, extra_event, costs, a, b, limit=10000):
    for n in range(limit + 1):
        ev = dict(base)
        ev[extra_event] = ev.get(extra_event, 0) + n
        if overhead(ev, costs[a]) < overhead(ev, costs[b]):
            return n
    return None
```
The model is linear, so each monitor's overhead is a straight line in any one event count and the
crossover is where two lines meet: binary translation's 150,000 cycles of system-call overhead are paid
back by saving 2,200 cycles on each page-table write after 68.2 writes. This is how to read
Adams and Agesen's paper quantitatively: the winner is decided by the *mix* of events and by the *costs*,
and when a new processor generation halves the exit cost, you can recompute every conclusion.
:::
:::

:::exercise [medium] Critique Xen
Write the strengths, weaknesses and questions sections of a critique (about 200 words) of *Xen and the
Art of Virtualization* (Barham and colleagues, SOSP 2003), as if you were reviewing it in 2003. Its
claims: paravirtualisation gives near-native performance, Xen can host up to 100 VMs on a modern
server, and its overheads are far below those of full virtualisation with binary translation.

:::solution
A model answer.

**Strengths.** A clear design principle (expose a slightly different machine to get simplicity and
speed), a complete system with real guest ports, and a broad evaluation with standard macrobenchmarks
(including a database and a web workload) against native Linux, a commercial full-virtualisation
product and user-mode Linux, with careful explanation of where overheads arise (page-table updates are
batched and validated; I/O goes through shared-memory rings).

**Weaknesses.** (1) Guests must be modified: the port of Linux was small, but commercial operating
systems whose source is unavailable cannot be ported by the hypervisor's authors, which limits the
claim of generality; the Windows port mentioned was not complete enough to evaluate. (2) The full-virtualisation
baseline was a desktop product of the time, which may not represent the best that binary translation
could do on a server. (3) The "100 VMs" claim is a density
demonstration with light workloads; interference between busy VMs, the harder problem, is not studied
in depth.

**Questions.** How much of the advantage comes from paravirtualising the CPU and memory versus the I/O
path? An ablation that keeps paravirtual drivers but runs an unmodified kernel would separate them.
How does performance isolation behave when one VM is I/O-heavy and others are latency-sensitive? Report
tail latencies of a server VM next to a noisy neighbour.
:::
:::

:::exercise [hard] Ballooning versus blind swapping
A guest touches pages in the order given by `trace` (a list of page numbers). The machine can hold only
`capacity` of them. Write `lru_faults(trace, capacity)` counting faults when the *guest* chooses
victims with least-recently-used replacement (what ballooning allows), and
`random_faults(trace, capacity, seed=0)` counting faults when the *hypervisor* chooses victims uniformly
at random among resident pages, using `random.Random(seed)`, because it cannot see the guest's access
pattern. A fault is an access to a non-resident page; the first access to each page also counts.

```python starter
import random

def lru_faults(trace, capacity):
    pass

def random_faults(trace, capacity, seed=0):
    pass
```

```python tests
import random
assert lru_faults([1, 2, 3, 1, 2, 3], 3) == 3
assert lru_faults([1, 2, 3, 1, 2, 3], 2) == 6, "LRU's worst case: a loop just larger than memory"
assert lru_faults([1, 2, 1, 3, 1, 2], 2) == 4, lru_faults([1, 2, 1, 3, 1, 2], 2)
assert random_faults([1, 2, 3, 1, 2, 3], 3) == 3
g = random.Random(5)
hot = list(range(20)); cold = list(range(20, 2000))
trace = [g.choice(hot) if g.random() < 0.9 else g.choice(cold) for _ in range(20000)]
l = lru_faults(trace, 100)
r = random_faults(trace, 100)
assert l < r, (l, r)
assert random_faults(trace, 100, seed=1) == random_faults(trace, 100, seed=1)
```

:::hint
For LRU, a `collections.OrderedDict` keyed by page works: `move_to_end` on a hit, `popitem(last=False)`
to evict. For random replacement, keep resident pages in a list plus a set for fast membership; to evict,
pick a random index, swap that entry with the last one and pop.
:::

:::solution
```python
import random
from collections import OrderedDict

def lru_faults(trace, capacity):
    mem = OrderedDict()
    faults = 0
    for p in trace:
        if p in mem:
            mem.move_to_end(p)
            continue
        faults += 1
        if len(mem) == capacity:
            mem.popitem(last=False)
        mem[p] = True
    return faults

def random_faults(trace, capacity, seed=0):
    rng = random.Random(seed)
    pages, resident = [], set()
    faults = 0
    for p in trace:
        if p in resident:
            continue
        faults += 1
        if len(pages) == capacity:
            i = rng.randrange(len(pages))
            pages[i], pages[-1] = pages[-1], pages[i]
            resident.discard(pages.pop())
        pages.append(p)
        resident.add(p)
    return faults
```
With a hot set of 20 pages and 100 slots, LRU keeps the hot pages resident almost always, so nearly all
faults come from cold accesses. Random replacement evicts hot pages as readily as cold ones, so it
faults more. This is a miniature of the argument for ballooning in the ESX paper: the guest's own
policy uses information the hypervisor lacks. The second LRU test is a reminder that LRU is not always
good (a cyclic scan one page larger than memory faults on every access), but the guest's policy is
still informed by the guest's knowledge, and it can be changed by the guest; the hypervisor's blind
choice cannot be.
:::
:::

:::exercise [hard] Design an experiment: microVMs versus containers
A team claims that *"microVMs give the isolation of virtual machines at the cost of containers: start-up
time and memory overhead are within 2x of a container."* Design an experiment to test this, naming the
systems compared, the workloads, what you measure (and with what statistics), the parameters you sweep,
and one experiment aimed at the claim's weakest point. Then say what result would support the claim and
what would refute it.

:::hint
"Start-up time" can be measured to several different points, and "memory overhead" depends on what is
shared between instances. Density (how many instances per host) and steady-state performance are part
of "cost" too.
:::

:::solution
A model answer.

**Systems.** A microVM monitor (Firecracker) on KVM, a conventional KVM/QEMU VM, a container runtime
(runc), and a sandboxed container runtime that interposes on system calls (gVisor), all on the same host
and kernel version.

**Workloads.** A minimal "hello" function, a Python function that imports a large library, and a small
HTTP server; each launched from a pre-built image or root file system.

**Start-up.** Measure three points: time until the process starts, time until the application prints
"ready", and time until it answers its first request. Launch each 1,000 times, report median and p99
with bootstrap confidence intervals, both one at a time and with 50 concurrent launches (start-up often
serialises on host locks).

**Memory.** Proportional set size per instance (so shared pages are divided fairly) while running 1, 10,
100 and 1,000 instances, with and without kernel same-page merging; also record the host's free memory to
catch overhead outside the processes.

**Density and performance.** The maximum number of idle instances before the host runs out of memory, and
throughput and p99 latency of the HTTP server at fixed load with 0 and 100 neighbours.

**Weakest point.** Concurrency and density: a single launch may be fast, but the claim fails if start-up
degrades sharply with concurrent launches or if per-instance memory does not shrink with sharing. Run the
1,000-instance test.

**Verdict rule.** Support: microVM medians within 2x of runc for start-up and memory across the sweep,
with p99 also within about 2x. Refute: any regime (high concurrency, large images, many instances) where
the gap exceeds 2x by more than the confidence intervals allow, which would turn the claim from "at the
cost of containers" into "at the cost of containers in the best case".
:::
:::

## Reading list

* Edouard Bugnion, Scott Devine and Mendel Rosenblum, *Disco: Running Commodity Operating Systems on
  Scalable Multiprocessors*, SOSP 1997.
* Paul Barham, Boris Dragovic, Keir Fraser, Steven Hand, Tim Harris, Alex Ho, Rolf Neugebauer, Ian
  Pratt and Andrew Warfield, *Xen and the Art of Virtualization*, SOSP 2003.
* Carl A. Waldspurger, *Memory Resource Management in VMware ESX Server*, OSDI 2002.
* Keith Adams and Ole Agesen, *A Comparison of Software and Hardware Techniques for x86
  Virtualization*, ASPLOS 2006.
* Ravi Bhargava, Benjamin Serebrin, Francesco Spadini and Srilatha Manne, *Accelerating
  Two-Dimensional Page Walks for Virtualized Systems*, ASPLOS 2008.
* Avi Kivity, Yaniv Kamay, Dor Laor, Uri Lublin and Anthony Liguori, *kvm: the Linux Virtual Machine
  Monitor*, Ottawa Linux Symposium, 2007.
* Alexandru Agache and colleagues, *Firecracker: Lightweight Virtualization for Serverless
  Applications*, NSDI 2020.
* Filipe Manco and colleagues, *My VM is Lighter (and Safer) than your Container*, SOSP 2017.
* For the historical background: R. J. Creasy, *The Origin of the VM/370 Time-Sharing System*, IBM
  Journal of Research and Development, 1981.

:::summary
- **Disco** revived virtual machines to run commodity operating systems on new NUMA multiprocessors:
  a thin monitor handles scalability, page migration and replication, and transparent page sharing;
  its evaluation ran largely on a simulator and needed small guest changes.
- On the x86, which is not classically virtualisable, three answers appeared: **binary translation**,
  **paravirtualisation** (Xen) and **hardware assistance** (VT-x, AMD-V).
- Adams and Agesen showed that first-generation hardware was often slower than binary translation,
  because VM exits were costly and shadow page tables remained; a per-event cost model reproduces the
  crossover. **Nested paging** later removed those exits at the cost of 2-D page walks.
- ESX Server introduced **ballooning** (let the guest choose what to give up), **content-based page
  sharing** (hash, compare, share copy-on-write) and the **idle memory tax**
  $\rho = S/(P(f + k(1-f)))$ with $k = 1/(1-\tau)$.
- Modern hypervisors reuse an OS kernel (**KVM**), avoid exits with **virtio** and **SR-IOV**, shrink to
  **microVMs** (Firecracker) for serverless isolation, and now protect guests from the hypervisor itself
  (confidential VMs).
- Always record the cost parameters behind a virtualisation result: they change with every hardware
  generation, and with them the winner.
:::
