---
title: "Kernel bypass, eBPF and modern I/O"
minutes: 120
objectives:
  - "Compute the per-packet and per-request time budget of modern devices and explain why the classic kernel I/O path cannot meet it"
  - "Reproduce receive livelock in miniature and explain how polling with quotas fixes it"
  - "Compare kernel-bypass designs (DPDK, Arrakis, IX, Shenango) and the trade-offs they make in protection, efficiency and tail latency"
  - "Explain batching interfaces (FlexSC, io_uring) and safe in-kernel extension with eBPF and its verifier"
---

A 100 Gb/s network card can deliver about 148 million minimum-sized packets per second: one every
6.7 nanoseconds, which is roughly 20 clock cycles of a fast processor core, less than one cache miss
to main memory. A modern NVMe SSD completes a read in around 10 microseconds and can do a million or
more per second. The UNIX I/O path you studied in sys-341, built when a disk took 30 milliseconds and
a network delivered a few thousand packets per second, spends microseconds per operation on system
calls, interrupts, copies, locks and scheduling. The kernel, once negligible, became the bottleneck.
Systems researchers answered in three ways: get the kernel out of the data path (**kernel bypass**),
cross into the kernel less often (**batching**), or move small, verified programs *into* the kernel
(**eBPF**). This lesson reads the papers behind each answer, and starts with a 1996 paper whose
central graph, a throughput curve that collapses to zero as load *increases*, you will reproduce in
twenty lines of Python.

## The time budget

The first step in reading any I/O paper is to compute the **budget**: how much time the system may
spend per packet or per request at full device speed. On Ethernet, each frame also occupies 20 bytes
of wire time for the preamble and the gap between frames, so the packet rate for frames of $b$ bytes
on a link of $L$ bits per second is $L / (8\,(b + 20))$.

```python run
def packets_per_second(gbps, frame_bytes):
    return gbps * 1e9 / (8 * (frame_bytes + 20))

print(f"{'link':>8} {'frame':>6} {'Mpps':>8} {'ns/packet':>10} {'cycles @3GHz':>13}")
for gbps in [1, 10, 40, 100, 400]:
    for frame in [64, 1500]:
        pps = packets_per_second(gbps, frame)
        print(f"{gbps:>5} Gb {frame:>6} {pps / 1e6:8.2f} {1e9 / pps:10.1f} {3e9 / pps:13.0f}")
```

Compare those budgets with typical costs on a modern server, measured in many papers: a system call
round trip costs on the order of 100 ns (more with security mitigations for speculative-execution
attacks), an interrupt and the scheduling that follows it a microsecond or more, a cache miss to DRAM
about 80 ns, and an acquisition of a contended lock far more. A design that pays even one system call
per minimum-sized packet cannot keep up with 10 Gb/s on one core. Every paper in this lesson removes
some of those costs; when you read one, list which.

:::example How many cores to forward 10 Gb/s?
**Problem.** A packet-forwarding application must keep up with a 10 Gb/s link carrying minimum-sized
packets. Through the kernel's socket interface it costs about 1.5 µs of processor time per packet
(a receive and a send system call, protocol processing and a wake-up). A kernel-bypass version that
polls a device ring and processes packets in batches of 32 costs about 60 ns per packet plus a 400 ns
fixed cost per batch. Both figures are illustrative but of the order reported in papers on the topic.
How many cores does each need?

**Plan.** Compute the packet rate, then the processor time per second each design needs, and divide by
one core's second.

**Solution.**

1. 64-byte frames at 10 Gb/s arrive at about 14.88 million per second (67.2 ns each).
2. Kernel path: $14.88\times10^6 \times 1.5\,\mu s \approx 22.3$ core-seconds per second, so 23 cores.
3. Bypass path: per packet $60 + 400/32 = 72.5$ ns, so $14.88\times10^6 \times 72.5$ ns $\approx 1.08$
   core-seconds per second, so 2 cores.

```python run
import math
pps = 10e9 / (8 * (64 + 20))
designs = {"kernel sockets": 1.5e-6, "bypass, batch 32": 60e-9 + 400e-9 / 32}
for name, per_packet in designs.items():
    load = pps * per_packet
    print(f"{name:>17}: {per_packet * 1e9:7.1f} ns/packet -> {load:5.2f} cores busy, "
          f"{math.ceil(load)} cores needed")
```

**Check.** The order-of-magnitude gap between the two is the headline of most bypass papers. Notice what
the arithmetic leaves out: the 23-core figure assumes perfect scaling across cores, which a shared kernel
stack does not achieve, and the 2-core figure assumes the two cores spin all the time, even when the link
is idle. Both omissions are things to check in a paper's evaluation.
:::

## Receive livelock

Jeffrey C. Mogul and K. K. Ramakrishnan's *Eliminating Receive Livelock in an Interrupt-Driven
Kernel* (USENIX 1996; ACM Transactions on Computer Systems, 1997) studied routers and servers built on
UNIX kernels. In those kernels, each arriving packet raises an **interrupt**. The interrupt handler,
which runs at the highest priority, copies the packet into a queue; later, lower-priority protocol
processing and then the application take packets from the queue. Under overload the queue fills and
packets are dropped, but only *after* the interrupt handler has spent time on them.

The result is **receive livelock**: as the input rate rises past what the system can process, the
processor spends more and more of its time in interrupt handlers taking in packets it will later drop,
and less in the processing that delivers them. Delivered throughput *falls* with offered load, and at
a high enough rate drops to zero though the processor is 100% busy. The system is alive but makes no
progress.

The fix, now standard (Linux's networking stack adopted it as NAPI), has three parts: use interrupts
only to announce that work is waiting, then **disable them and poll** the device; process packets with
a **quota** per poll so that later stages and other tasks get the processor; and let **the device drop**
excess packets when its own ring buffer is full, at no processor cost. Here is a miniature: each
packet costs 4 microseconds of interrupt or driver work plus 12 of protocol processing.

```python run
import numpy as np

def delivered(rate, mode, c_int=4e-6, c_proc=12e-6, slot=10e-6, T=0.1, Q=32, ring=256, seed=0):
    rng = np.random.default_rng(seed)
    arrivals = rng.poisson(rate * slot, int(T / slot))   # Poisson arrivals per 10 us slot
    queue = done = 0
    carry = 0.0                                          # CPU time owed to or by the next slot
    for a in arrivals:
        budget = slot + carry
        if mode == "interrupt":
            budget -= a * c_int                          # interrupts preempt everything
            queue = min(Q, queue + a)                    # overflow dropped after work was done
            if budget < 0:
                carry = budget
                continue
            per = c_proc
        else:
            queue = min(ring, queue + a)                 # the device drops for free when full
            per = c_int + c_proc                         # driver work happens while polling
        n = min(queue, int(budget // per))
        queue -= n
        done += n
        carry = budget - n * per
    return done / T

print(f"{'offered pkt/s':>14} {'interrupt-driven':>17} {'polling':>9}")
for rate in [20e3, 40e3, 60e3, 80e3, 100e3, 150e3, 200e3, 250e3]:
    print(f"{rate:14,.0f} {delivered(rate, 'interrupt'):17,.0f} {delivered(rate, 'poll'):9,.0f}")
```

The table reproduces the shape of the paper's central figure. Both designs deliver everything up to
their capacity of $1/(4+12)\,\mu s = 62{,}500$ packets per second. Beyond it, the interrupt-driven
system's throughput falls, reaching zero when interrupts alone consume the whole processor at
$1/(4\,\mu s) = 250{,}000$ packets per second; the polling system stays flat at its maximum. In the
steady state the interrupt-driven curve follows $\min(\lambda, (1 - \lambda c_{\text{int}})/c_{\text{proc}})$,
which you can check against the table. The general lesson, which reappears in every overload-control
paper since: **drop work as early and as cheaply as possible**, before you have invested anything in it.

## Bypassing the kernel

If the kernel's per-packet costs are the problem, remove the kernel from the data path. Three
generations of designs do this, with different answers to the question of what happens to protection.

**User-space drivers.** DPDK (the Data Plane Development Kit, an open-source library) maps the network
card's registers and descriptor rings into one application's address space. A **poll-mode driver**
spins on the receive ring, processing packets in batches with no interrupts, no system calls, no copies
and no locks (each core owns its own queues). It is extremely fast, and it gives up a great deal: the
application owns the device exclusively, cores spin at 100% even when idle, and the kernel's network
stack, firewall and tools no longer see the traffic.

**The operating system as control plane.** Simon Peter and colleagues' *Arrakis: The Operating System
is the Control Plane* (OSDI 2014) keeps protection by using hardware virtualisation of devices:
**SR-IOV** network cards and storage controllers present many virtual devices, each with its own queues,
and the **IOMMU** confines their memory accesses. The kernel sets up and polices these virtual devices
(the **control plane**: naming, access control, resource limits), and each application then talks to
its own virtual device directly through a user-level library (the **data plane**). The paper reported
large reductions in latency and increases in throughput for a key-value store and a web cache compared
with Linux.

**Protected dataplanes.** Adam Belay and colleagues' *IX: A Protected Dataplane Operating System for High
Throughput and Low Latency* (OSDI 2014) runs the network stack in a separate protected **dataplane**,
using virtualisation hardware so that the dataplane runs with kernel privilege but separate from both
the Linux kernel and the application. Two ideas from IX recur everywhere: **run to completion**, where
a packet is taken from the ring and processed through the stack and the application's handler without
being queued between stages; and **adaptive batching**, where the system batches only when a backlog
has formed, so that batching improves throughput under load without adding latency when load is light.

**Efficiency and tails.** Spinning cores waste power and capacity when load is low, the main
practical objection to bypass. Amy Ousterhout and colleagues' *Shenango: Achieving High CPU Efficiency
for Latency-sensitive Datacenter Workloads* (NSDI 2019) dedicates one core to an **IOKernel** that
watches every application's queues and reallocates cores between applications at microsecond
granularity, so latency-sensitive applications get cores the moment a queue builds up and batch work
uses them otherwise.

Load balancing *inside* a server also matters for tails. If each core has its own queue (the natural
design for kernel bypass, which avoids sharing), a request can wait behind a long one on its core
while another core sits idle. George Prekas, Marios Kogias and Edouard Bugnion's *ZygOS: Achieving Low
Tail Latency for Microsecond-scale Networked Tasks* (SOSP 2017) adds work stealing to approximate a
single shared queue. Queueing theory calls the two designs **d-FCFS** (distributed first come, first
served: one queue per core) and **c-FCFS** (centralised: one queue for all cores).

:::example Why one queue beats eight
**Problem.** A server has 8 cores; requests arrive at random (Poisson) and need on average 10 µs each,
exponentially distributed. Compare the 99th-percentile latency of one shared queue with that of eight
per-core queues, with each request sent to a random core, at loads from 50% to 90%.

**Plan.** Simulate both. With one queue, each request starts on whichever core frees up first (keep the
cores' free times in a heap). With eight queues, it starts when its own core is free.

**Solution.**

```python run
import heapq, random

def p99(policy, load, k=8, n=40_000, mean=10.0, seed=0):
    rng = random.Random(seed)
    lam = load * k / mean                    # arrivals per microsecond
    t, lat, free = 0.0, [], [0.0] * k
    for _ in range(n):
        t += rng.expovariate(lam)
        s = rng.expovariate(1 / mean)
        if policy == "c-FCFS":               # one shared queue
            f = heapq.heappop(free)
            start = max(t, f)
            heapq.heappush(free, start + s)
        else:                                # d-FCFS: random core, its own queue
            c = rng.randrange(k)
            start = max(t, free[c])
            free[c] = start + s
        lat.append(start + s - t)
    lat.sort()
    return lat[int(0.99 * n)]

print(f"{'load':>5} {'c-FCFS p99 (us)':>16} {'d-FCFS p99 (us)':>16}")
for load in [0.5, 0.7, 0.8, 0.9]:
    print(f"{load:5.1f} {p99('c-FCFS', load):16.1f} {p99('d-FCFS', load):16.1f}")
```

**Check.** At every load the shared queue's p99 is lower, by about 2x at half load and 5x at 90%:
the gap widens with load.
This is a miniature of the motivation of ZygOS: partitioned queues are easy to make fast, but their
tails are those of eight separate single-server systems. The price of c-FCFS is synchronisation on the
shared queue, which at microsecond scale is exactly what bypass designs were trying to avoid. Work
stealing gets most of the tail benefit with little sharing.
:::

## Batching the boundary: FlexSC and io_uring

Not every application can own a device. A different line of work keeps the kernel in the data path but
crosses the user-kernel boundary less often. Livio Soares and Michael Stumm's *FlexSC: Flexible System
Call Scheduling with Exception-Less System Calls* (OSDI 2010) measured that the *direct* cost of a
system call (the mode switch) is only part of the story: the kernel's code and data evict the
application's state from caches, TLBs and branch predictors, an **indirect** cost that can be far
larger. FlexSC replaced the trap with **exception-less system calls**: the application writes requests
into shared memory pages and continues; kernel threads, possibly on other cores, pick them up and
write back results. Batching many calls per crossing, and keeping kernel and user work on different
cores, improved server throughput substantially in the paper's experiments.

Linux's **io_uring** interface (introduced in 2019, described by its author Jens Axboe in the design
note *Efficient IO with io_uring*) brought the same shape into a mainstream kernel. The application and
kernel share two ring buffers: a **submission queue** where the application places I/O requests and a
**completion queue** where the kernel places results. One `io_uring_enter` system call can submit and
reap many operations; in **SQPOLL** mode a kernel thread polls the submission queue, so a busy
application makes no system calls at all. Any operation (reads, writes, accepts, sends, opens) can be
submitted, and operations can be linked into chains.

The cost model of batching is simple: if each operation does $c_{\text{op}}$ of real work and each
crossing costs $c_{\text{sys}}$, then with batches of $B$ operations the cost per operation is
$c_{\text{op}} + c_{\text{sys}}/B$. Batching helps until $c_{\text{sys}}/B$ is small next to
$c_{\text{op}}$, after which only reducing $c_{\text{op}}$ helps. Note also what batching costs: an
operation that waits to fill a batch waits longer, which is why IX batches *adaptively*, only when work
is already queued.

## eBPF: programs inside the kernel

The third answer runs application logic *in* the kernel, safely. It began with Steven McCanne and Van
Jacobson's *The BSD Packet Filter: A New Architecture for User-level Packet Capture* (USENIX Winter
1993). Packet capture tools such as `tcpdump` want only some packets; copying every packet to user space
to discard most of them is wasteful. BPF lets the tool hand the kernel a small program in a simple
register-based bytecode, run on each packet, that says whether to keep it. The paper showed that a
register machine whose programs are control-flow graphs was much faster than the stack-based filter
machines used before.

**eBPF** ("extended BPF", added to Linux from 2014) generalised the idea into a safe, general way to
extend the kernel. Programs in a 64-bit register bytecode are attached to **hooks**: network receive
before any allocation (**XDP**, the eXpress Data Path), sockets, traffic control, system-call entry,
tracepoints and kernel function entry for observability, security checks, and more. They keep state in
**maps** (hash tables, arrays, ring buffers) shared with user space, and call a fixed set of kernel
**helper** functions. Before loading, every program passes the **verifier**, which proves by static
analysis that it terminates (originally by forbidding backward jumps; bounded loops were allowed later),
never reads uninitialised registers, accesses memory only within proven bounds, and calls only allowed
helpers. Then it is compiled to native code. Toke Høiland-Jørgensen and colleagues' *The eXpress Data
Path: Fast Programmable Packet Processing in the Operating System Kernel* (CoNEXT 2018) showed that XDP
programs reach packet rates comparable to kernel-bypass frameworks while staying inside the kernel and
cooperating with its network stack: the efficiency of bypass without losing the kernel.

Here is a miniature BPF-like machine: four registers, a packet, and five instructions. The filter
accepts IPv4 TCP packets to port 80, assuming an Ethernet header and a 20-byte IP header. The verifier
shown checks only structure: every jump goes forward and stays inside the program, and the program
ends with `ret`, which together guarantee termination.

```python run
def run(prog, pkt):
    regs = [0] * 4
    pc = 0
    while True:
        op = prog[pc]
        if op[0] == "mov":                 # ("mov", reg, constant)
            regs[op[1]] = op[2]
        elif op[0] == "ld":                # ("ld", reg, offset): load one packet byte
            regs[op[1]] = pkt[op[2]]
        elif op[0] == "jlt_len":           # ("jlt_len", n, skip): if len(pkt) < n, skip forward
            if len(pkt) < op[1]:
                pc += op[2]
        elif op[0] == "jne":               # ("jne", reg, constant, skip)
            if regs[op[1]] != op[2]:
                pc += op[3]
        elif op[0] == "ret":               # ("ret", reg): nonzero means accept
            return regs[op[1]]
        pc += 1

def verify_structure(prog):
    for pc, op in enumerate(prog):
        if op[0] in ("jlt_len", "jne"):
            if op[-1] < 0:
                return False, f"pc {pc}: backward jump (might loop forever)"
            if pc + 1 + op[-1] >= len(prog):
                return False, f"pc {pc}: jump past the end"
    if prog[-1][0] != "ret":
        return False, "the program must end with ret"
    return True, "ok"

http = [
    ("mov", 0, 0),          #  0  verdict = drop
    ("jlt_len", 38, 11),    #  1  shorter than 38 bytes -> 13
    ("ld", 1, 12),          #  2  EtherType, high byte
    ("jne", 1, 0x08, 9),    #  3
    ("ld", 1, 13),          #  4  EtherType, low byte (0x0800 = IPv4)
    ("jne", 1, 0x00, 7),    #  5
    ("ld", 1, 23),          #  6  IP protocol
    ("jne", 1, 6, 5),       #  7  6 = TCP
    ("ld", 1, 36),          #  8  destination port, high byte
    ("jne", 1, 0, 3),       #  9
    ("ld", 1, 37),          # 10  destination port, low byte
    ("jne", 1, 80, 1),      # 11
    ("mov", 0, 1),          # 12  accept
    ("ret", 0),             # 13
]
web = bytearray(60); web[12] = 0x08; web[23] = 6; web[37] = 80
dns = bytearray(60); dns[12] = 0x08; dns[23] = 17; dns[37] = 53
print("verifier:", verify_structure(http))
print("HTTP packet accepted:", run(http, web), "| UDP DNS packet accepted:", run(http, dns),
      "| 10-byte runt accepted:", run(http, bytes(10)))

no_check = [op for i, op in enumerate(http) if i != 1]     # drop the length check
print("without the length check, verifier says:", verify_structure(no_check))
try:
    run(no_check, bytes(10))
except IndexError as e:
    print("   ...and the runt packet makes it read past the end:", e)
```

The structural verifier accepts the version without the length check, which then reads beyond the
end of a short packet. In Python that is an `IndexError`; in a kernel it is a read of arbitrary memory.
Classic BPF guarded against this by checking each load at run time; eBPF's verifier instead proves at
load time that every load is preceded, on *every* path, by a check that the packet is long enough, so
the compiled code needs no run-time checks. Writing that path-sensitive verifier is this lesson's hard
exercise.

The verifier is also eBPF's weakest point. It is a complex piece of kernel code that must be exactly
right, since a bug lets an unprivileged program read or write kernel memory; several such bugs have been
found and exploited, and unprivileged eBPF is now commonly disabled. Elazar Gershuni and colleagues'
*Simple and Precise Static Analysis of Untrusted Linux Kernel Extensions* (PLDI 2019) built an
alternative verifier on abstract interpretation, and verifying the verifier is an active research
topic.

:::warning Common mistakes
1. **Quoting throughput without the cores used.** A bypass system that spins on eight cores to beat
   Linux on two has shown a trade-off, not a speed-up. Ask for throughput per core and for efficiency at
   low load.
2. **Ignoring overload.** A design that is fast below capacity can collapse above it, as receive
   livelock shows. Always look at the curve past saturation.
3. **Comparing medians when tails differ.** Per-core queues and batching can leave the median almost
   unchanged while multiplying p99.
4. **Assuming batching is free.** Batches trade latency for throughput unless they form only when work
   is already waiting.
5. **Forgetting what bypass removes.** Firewalls, monitoring, fair sharing between applications and
   the kernel's protocol implementations all disappear from the bypassed path; a fair comparison counts
   what must be rebuilt.
6. **Treating the eBPF verifier as a proof of correctness.** It proves memory safety and termination,
   not that the program does what you meant, and the verifier itself can have bugs.
:::

:::quiz Quick check
- q: "In the receive-livelock model, each packet costs 4 microseconds of interrupt work and 12 of processing. At what offered rate does an interrupt-driven system deliver nothing at all?"
  options: ["62,500 packets/s", "83,333 packets/s", "250,000 packets/s", "Never; throughput only levels off"]
  answer: C
  solution: |
    1. Interrupts take priority, so at rate $\lambda$ they consume a fraction $\lambda \times 4\,\mu s$ of the processor.
    2. That fraction reaches 1 at $\lambda = 1/(4\,\mu s) = 250{,}000$ packets/s, leaving no time for processing: **C**.
    3. A is the capacity, where throughput peaks; B is $1/12\,\mu s$, the processing-only rate; D describes the polling design, not the interrupt-driven one.
- q: "Which of these does Arrakis use to let applications access devices directly while staying protected? Select all that apply."
  type: multi
  options: ["SR-IOV virtual devices with per-application queues", "An IOMMU to restrict device memory accesses", "Running all applications in the kernel", "The kernel as a control plane that sets up and polices access"]
  answer: [A, B, D]
  solution: |
    1. A: SR-IOV gives each application its own virtual device and queues.
    2. B: the IOMMU confines each virtual device's DMA to its owner's memory.
    3. D: the kernel handles naming, access control and resource limits but not the per-packet data path.
    4. C is the opposite of the design: applications stay in user space.
- q: "A system call costs 200 ns of crossing overhead and each I/O operation does 1 microsecond of real work. With io_uring batches of 10, roughly how much time does each operation take?"
  options: ["1.02 microseconds", "1.2 microseconds", "3 microseconds", "0.12 microseconds"]
  answer: A
  solution: |
    1. Cost per operation is $c_{op} + c_{sys}/B = 1\,\mu s + 200\,ns / 10 = 1.02\,\mu s$: **A**.
    2. B is the cost without batching. C and D come from multiplying or dividing the wrong terms.
- q: "What does the eBPF verifier prove before a program is loaded? Select all that apply."
  type: multi
  options: ["It terminates", "It never reads uninitialised registers or memory out of bounds", "It computes the result its author intended", "It only calls permitted helper functions"]
  answer: [A, B, D]
  solution: |
    1. A, B and D are safety properties the verifier checks by exploring the program's paths.
    2. C is functional correctness, which the verifier does not and cannot check: a safe program can still be wrong.
:::

## Exercises

:::exercise [easy] The packet budget
Write `pps(gbps, frame_bytes, overhead=20)` returning packets per second on an Ethernet link, and
`budget_ns(gbps, frame_bytes)` returning nanoseconds per packet. Then write `cores_needed(gbps,
frame_bytes, ns_per_packet)` returning the whole number of cores needed if each packet costs
`ns_per_packet` of processor time and work spreads perfectly across cores.

```python starter
import math

def pps(gbps, frame_bytes, overhead=20):
    pass

def budget_ns(gbps, frame_bytes):
    pass

def cores_needed(gbps, frame_bytes, ns_per_packet):
    pass
```

```python tests
assert abs(pps(10, 64) - 14_880_952.38) < 1
assert abs(budget_ns(100, 64) - 6.72) < 1e-9
assert abs(budget_ns(10, 1500) - 1216.0) < 1e-9
assert cores_needed(10, 64, 300) == 5, cores_needed(10, 64, 300)
assert cores_needed(10, 1500, 300) == 1
assert cores_needed(100, 64, 67.2) == 10
```

:::solution
```python
import math

def pps(gbps, frame_bytes, overhead=20):
    return gbps * 1e9 / (8 * (frame_bytes + overhead))

def budget_ns(gbps, frame_bytes):
    return 1e9 / pps(gbps, frame_bytes)

def cores_needed(gbps, frame_bytes, ns_per_packet):
    return math.ceil(ns_per_packet / budget_ns(gbps, frame_bytes) - 1e-9)
```
A 64-byte frame occupies 84 bytes of wire time, 672 bits, so 10 Gb/s carries 14.88 million of them per
second, 67.2 ns each. If processing takes 300 ns, one core handles only a fifth of the traffic and you
need 5 cores (with perfect scaling, which needs per-core queues). The small `- 1e-9` stops
floating-point error from rounding an exact 10.000000001 up to 11. Large frames relax the budget by
twenty times, which is why papers that report only 1500-byte throughput hide per-packet costs.
:::
:::

:::exercise [easy] Amortising the crossing
Write `cost_per_op(c_op, c_sys, batch)` returning the time per operation when each crossing of cost
`c_sys` carries `batch` operations of cost `c_op`, and `ops_per_second(c_op, c_sys, batch)`. Then write
`min_batch(c_op, c_sys, within)` returning the smallest batch for which the cost per operation is at
most `within` times `c_op` (for example `within=1.05` means within 5% of the pure work).

```python starter
def cost_per_op(c_op, c_sys, batch):
    pass

def ops_per_second(c_op, c_sys, batch):
    pass

def min_batch(c_op, c_sys, within):
    pass
```

```python tests
assert abs(cost_per_op(1e-6, 2e-7, 10) - 1.02e-6) < 1e-15
assert abs(ops_per_second(1e-6, 2e-7, 1) - 1 / 1.2e-6) < 1e-6
assert min_batch(1e-6, 2e-7, 1.05) == 4
assert min_batch(1e-7, 1e-6, 1.10) == 100
assert min_batch(1e-6, 0, 1.0) == 1
```

:::solution
```python
def cost_per_op(c_op, c_sys, batch):
    return c_op + c_sys / batch

def ops_per_second(c_op, c_sys, batch):
    return 1 / cost_per_op(c_op, c_sys, batch)

def min_batch(c_op, c_sys, within):
    b = 1
    while cost_per_op(c_op, c_sys, b) > within * c_op * (1 + 1e-12):
        b += 1
    return b
```
The overhead fraction is $c_{\text{sys}} / (B\,c_{\text{op}})$, so the batch needed grows with the
ratio of crossing cost to work. For 1 µs operations a batch of 4 brings a 200 ns crossing within 5%;
for 100 ns operations (small cached reads, minimum-sized packets) with a 1 µs crossing, you need 100,
which is why bypass and SQPOLL-style designs, which remove the crossing altogether, matter most for the
smallest operations. The tolerance factor protects the loop from floating-point rounding at the exact
boundary.
:::
:::

:::exercise [medium] The livelock curve, analytically
In the steady-state model, interrupts cost `c_int` per arriving packet and take priority; processing
costs `c_proc` per delivered packet. Write `interrupt_tput(rate, c_int, c_proc)` returning
`min(rate, max(0, (1 - rate * c_int) / c_proc))`, `polling_tput(rate, c_int, c_proc)` returning
`min(rate, 1 / (c_int + c_proc))`, and `mlfrr(c_int, c_proc)` returning the **maximum loss-free receive
rate**: the highest rate at which the interrupt-driven system still delivers every packet.

```python starter
def interrupt_tput(rate, c_int, c_proc):
    pass

def polling_tput(rate, c_int, c_proc):
    pass

def mlfrr(c_int, c_proc):
    pass
```

```python tests
ci, cp = 4e-6, 12e-6
assert abs(mlfrr(ci, cp) - 62_500) < 1e-6
assert interrupt_tput(50_000, ci, cp) == 50_000
assert abs(interrupt_tput(100_000, ci, cp) - 50_000) < 1e-6
assert interrupt_tput(300_000, ci, cp) == 0
assert abs(polling_tput(300_000, ci, cp) - 62_500) < 1e-6
assert interrupt_tput(62_500, ci, cp) == polling_tput(62_500, ci, cp)
```

:::hint
At the MLFRR, `rate == (1 - rate * c_int) / c_proc`. Solve for `rate`.
:::

:::solution
```python
def interrupt_tput(rate, c_int, c_proc):
    return min(rate, max(0.0, (1 - rate * c_int) / c_proc))

def polling_tput(rate, c_int, c_proc):
    return min(rate, 1 / (c_int + c_proc))

def mlfrr(c_int, c_proc):
    return 1 / (c_int + c_proc)
```
Solving $\lambda = (1 - \lambda c_{\text{int}})/c_{\text{proc}}$ gives
$\lambda (c_{\text{proc}} + c_{\text{int}}) = 1$, so the MLFRR is $1/(c_{\text{int}} + c_{\text{proc}})$: the
same capacity as polling. The two designs differ only *above* it: every extra arriving packet steals
$c_{\text{int}}$ from processing in the interrupt-driven design, so throughput falls with slope
$-c_{\text{int}}/c_{\text{proc}}$, while the polling design lets the device drop excess packets for free.
This analytic curve is what the lesson's simulation reproduced, and a good miniature always comes with
such a model to check it against.
:::
:::

:::exercise [medium] Tail latency under two queueing disciplines
Write `p99_latency(policy, load, k=4, n=20000, mean=10.0, seed=1)` simulating `k` cores with Poisson
arrivals and exponential service times of mean `mean`, where `policy` is `"c-FCFS"` (one shared queue)
or `"d-FCFS"` (each request goes to a core chosen uniformly at random and waits in its queue). Use
`random.Random(seed)`, drawing the inter-arrival time, then the service time, then (for d-FCFS) the core,
for each request in turn. Return the 99th-percentile latency (waiting plus service), taken as element
`int(0.99 * n)` of the sorted latencies.

```python starter
import heapq, random

def p99_latency(policy, load, k=4, n=20000, mean=10.0, seed=1):
    pass
```

```python tests
low_c = p99_latency("c-FCFS", 0.1)
assert 40 < low_c < 55, low_c                 # little waiting: about the p99 of service alone (46)
assert p99_latency("c-FCFS", 0.8) < p99_latency("d-FCFS", 0.8)
assert p99_latency("d-FCFS", 0.9) > 2 * p99_latency("c-FCFS", 0.9)
assert p99_latency("c-FCFS", 0.5, k=1) == p99_latency("c-FCFS", 0.5, k=1)
assert abs(p99_latency("c-FCFS", 0.5, k=1) - p99_latency("d-FCFS", 0.5, k=1)) < 30, "with one core the two disciplines coincide in distribution"
```

:::hint
Follow the worked example. For c-FCFS keep the cores' next-free times in a heap; for d-FCFS keep a
list indexed by core. The lower bound in the first test is the 99th percentile of an exponential
distribution with mean 10: $10 \ln 100 \approx 46$.
:::

:::solution
```python
import heapq, random

def p99_latency(policy, load, k=4, n=20000, mean=10.0, seed=1):
    rng = random.Random(seed)
    lam = load * k / mean
    t = 0.0
    lat = []
    free = [0.0] * k
    for _ in range(n):
        t += rng.expovariate(lam)
        s = rng.expovariate(1 / mean)
        if policy == "c-FCFS":
            start = max(t, heapq.heappop(free))
            heapq.heappush(free, start + s)
        else:
            c = rng.randrange(k)
            start = max(t, free[c])
            free[c] = start + s
        lat.append(start + s - t)
    lat.sort()
    return lat[int(0.99 * n)]
```
With one shared queue, a request waits only if *all* cores are busy, which at moderate load is rare;
with per-core queues, it waits whenever *its* core is busy, even if others are idle. At 90% load the
partitioned design's tail is several times worse. With a single core the two designs are the same
queue, which is a useful sanity check for any simulator: make the systems coincide and confirm the
results do too (here they draw random numbers in a different order, so they agree only in
distribution, hence the loose bound).
:::
:::

:::exercise [medium] Critique a kernel-bypass paper
A paper claims: *"Our user-space network stack serves 10x more requests per second than Linux for a
key-value store, at one fifth of the median latency."* The evaluation uses 64-byte GET requests over
10 Gb/s, one server with 16 cores all dedicated to the stack (busy polling), and Linux with its
default configuration. Write the weaknesses and the experiments you would request (about 200 words).

:::solution
A model answer.

**Weaknesses.** (1) Resource accounting: the new stack spins 16 cores constantly; Linux's cores sleep
when idle. Throughput *per core actually used* and energy per request are missing, and at low load the
bypass system wastes most of its capacity. (2) Weak baseline: default Linux, without busy polling,
interrupt affinity, receive-side scaling tuned to the cores, or `SO_REUSEPORT`, is not Linux at its best;
an io_uring or XDP-based Linux server would be a stronger comparison. (3) Only the median is reported,
and only at one load, but key-value stores are judged by tail latency under load. (4) Only tiny GETs: no
SETs, no large values, no mix, so per-packet costs dominate and every cost Linux pays per packet is
magnified. (5) What was given up is not stated: isolation between applications, sharing the NIC,
firewalling and observability.

**Experiments.** Latency (p50, p99, p99.9) against offered load up to saturation for both systems with
open-loop load generation; the same comparison against tuned Linux and an XDP or io_uring variant;
throughput per core and requests per joule at 10%, 50% and 90% load; a workload with 1 KiB values and
10% SETs; and a test with a second application sharing the server, to show what happens when the
stack cannot own the machine.
:::
:::

:::exercise [hard] A path-sensitive verifier
Using the instruction set of the lesson's miniature (`mov`, `ld`, `jlt_len`, `jne`, `ret`), write
`verify(prog)` returning `(True, "ok")` or `(False, reason)`. The program must be rejected if, on *any*
path from instruction 0:

* a jump is backward or lands outside the program (reason containing `"jump"`),
* execution can run past the last instruction (reason containing `"end"`),
* a register is read (by `jne` or `ret`) before it was written on that path (reason containing
  `"uninitialised"`),
* an `ld` reads offset `off` when the path has not proven `len(pkt) > off`; a fall-through from
  `("jlt_len", n, skip)` proves `len(pkt) >= n`, and the jump branch proves nothing new (reason
  containing `"bounds"`).

```python starter
def verify(prog):
    pass
```

```python tests
http = [("mov", 0, 0), ("jlt_len", 38, 11), ("ld", 1, 12), ("jne", 1, 0x08, 9), ("ld", 1, 13),
        ("jne", 1, 0x00, 7), ("ld", 1, 23), ("jne", 1, 6, 5), ("ld", 1, 36), ("jne", 1, 0, 3),
        ("ld", 1, 37), ("jne", 1, 80, 1), ("mov", 0, 1), ("ret", 0)]
assert verify(http) == (True, "ok")
ok, why = verify([("mov", 0, 0), ("ld", 1, 12), ("ret", 0)])
assert not ok and "bounds" in why, why
ok, why = verify([("jlt_len", 20, 1), ("ld", 1, 30), ("mov", 0, 1), ("ret", 0)])
assert not ok and "bounds" in why, "a check for 20 bytes does not cover offset 30"
ok, why = verify([("ret", 0)])
assert not ok and "uninitialised" in why, why
ok, why = verify([("mov", 0, 1), ("jlt_len", 10, 1), ("mov", 2, 5), ("jne", 2, 5, 0), ("ret", 0)])
assert not ok and "uninitialised" in why, "r2 is unset on the jump path"
ok, why = verify([("mov", 0, 0), ("jne", 0, 1, -2), ("ret", 0)])
assert not ok and "jump" in why, why
ok, why = verify([("mov", 0, 0), ("jne", 0, 1, 5), ("ret", 0)])
assert not ok and "jump" in why, why
ok, why = verify([("mov", 0, 1), ("jlt_len", 4, 1), ("ret", 0), ("mov", 1, 2)])
assert not ok and "end" in why, why
assert verify([("mov", 0, 1), ("jlt_len", 5, 1), ("ld", 0, 4), ("ret", 0)]) == (True, "ok")
```

:::hint
Explore paths with a stack of states `(pc, min_len, initialised_registers)`, where the set of
registers is a `frozenset`. Because all jumps go forward, every path is finite; remember visited states
in a set so shared suffixes are not re-explored. Check a jump's target before following it. At each
`ret`, the path ends.
:::

:::solution
```python
def verify(prog):
    n = len(prog)
    stack = [(0, 0, frozenset())]
    seen = set()
    while stack:
        state = stack.pop()
        if state in seen:
            continue
        seen.add(state)
        pc, min_len, init = state
        if pc >= n:
            return False, "execution can run past the end of the program"
        op = prog[pc]
        kind = op[0]
        if kind == "mov":
            stack.append((pc + 1, min_len, init | {op[1]}))
        elif kind == "ld":
            if op[2] >= min_len:
                return False, f"pc {pc}: load at offset {op[2]} out of proven bounds ({min_len} bytes)"
            stack.append((pc + 1, min_len, init | {op[1]}))
        elif kind in ("jlt_len", "jne"):
            skip = op[-1]
            target = pc + 1 + skip
            if skip < 0 or target >= n:
                return False, f"pc {pc}: bad jump to {target}"
            if kind == "jne" and op[1] not in init:
                return False, f"pc {pc}: register r{op[1]} uninitialised"
            if kind == "jlt_len":
                stack.append((pc + 1, max(min_len, op[1]), init))   # length >= n here
                stack.append((target, min_len, init))                # nothing new learned
            else:
                stack.append((pc + 1, min_len, init))
                stack.append((target, min_len, init))
        elif kind == "ret":
            if op[1] not in init:
                return False, f"pc {pc}: register r{op[1]} uninitialised"
        else:
            return False, f"pc {pc}: unknown instruction"
    return True, "ok"
```
This is a tiny version of what the eBPF verifier does: **abstract interpretation** of every path,
tracking an abstract state (here, a lower bound on packet length and the set of written registers)
instead of concrete values. The fall-through of a length check *refines* the state; the jump branch
does not. Checking on every path, not just the likely one, is what lets the compiled program run with no
run-time bounds checks. The `seen` set keeps exploration from blowing up when paths merge; the real
verifier prunes states in a similar way, and still has to cap the total work it will do. Forward-only
jumps guarantee termination of both the program and the verifier, which is why early eBPF forbade
loops.
:::
:::

:::exercise [hard] Design an experiment: io_uring versus epoll
A blog post claims that switching a network server from `epoll` with `read`/`write` calls to io_uring
"doubles throughput". Design an experiment to test the claim on one Linux server: say what you would
build, what you would vary, what you would measure, how you would make the comparison fair, and how you
would find out *why* any difference arises.

:::hint
Which costs does io_uring remove: system calls, copies, wake-ups? Which workloads make those costs
dominant, and which hide them? Remember speculative-execution mitigations change system-call costs.
:::

:::solution
A model answer.

**Build.** One echo-style server and one key-value server, each written three ways with the same
request-handling code: `epoll` plus `read`/`write`; io_uring with one `io_uring_enter` per batch of
completions; io_uring with SQPOLL (no system calls in the steady state). Same thread model (one thread
per core, pinned), same kernel version.

**Vary.** Message size (64 B to 64 KiB), number of connections (10 to 10,000), number of cores (1, 4,
16), offered load from 10% to saturation, and kernel boot options with speculative-execution mitigations
on and off (they change the cost of every system call).

**Measure.** Throughput at saturation, p50/p99 latency against load with an open-loop generator on
separate machines, CPU cycles per request, system calls per request (from tracing counters) and
context switches per request. Ten repetitions per point, with confidence intervals.

**Fairness.** Tune `epoll` too: edge-triggered mode, batching reads, busy polling if io_uring's SQPOLL
dedicates a core (and count that core in per-core throughput).

**Explaining the result.** If io_uring's advantage is mainly fewer system calls, it should be largest
for small messages, many connections and mitigations on, and should shrink at large messages, where
copying dominates. Correlate the speed-up with system calls saved per request across the sweep; profile
both servers to attribute cycles to syscall entry, copying and protocol processing. "Doubles throughput"
is supported only if it holds for the realistic message sizes, not just for 64-byte echoes on one core.
:::
:::

## Reading list

* Jeffrey C. Mogul and K. K. Ramakrishnan, *Eliminating Receive Livelock in an Interrupt-Driven
  Kernel*, USENIX 1996 (extended in ACM Transactions on Computer Systems, 1997).
* Steven McCanne and Van Jacobson, *The BSD Packet Filter: A New Architecture for User-level Packet
  Capture*, USENIX Winter 1993.
* Livio Soares and Michael Stumm, *FlexSC: Flexible System Call Scheduling with Exception-Less System
  Calls*, OSDI 2010.
* Simon Peter, Jialin Li, Irene Zhang, Dan R. K. Ports, Doug Woos, Arvind Krishnamurthy, Thomas
  Anderson and Timothy Roscoe, *Arrakis: The Operating System is the Control Plane*, OSDI 2014.
* Adam Belay, George Prekas, Ana Klimovic, Samuel Grossman, Christos Kozyrakis and Edouard Bugnion,
  *IX: A Protected Dataplane Operating System for High Throughput and Low Latency*, OSDI 2014.
* George Prekas, Marios Kogias and Edouard Bugnion, *ZygOS: Achieving Low Tail Latency for
  Microsecond-scale Networked Tasks*, SOSP 2017.
* Amy Ousterhout, Joshua Fried, Jonathan Behrens, Adam Belay and Hari Balakrishnan, *Shenango:
  Achieving High CPU Efficiency for Latency-sensitive Datacenter Workloads*, NSDI 2019.
* Toke Høiland-Jørgensen and colleagues, *The eXpress Data Path: Fast Programmable Packet Processing in
  the Operating System Kernel*, CoNEXT 2018.
* Jens Axboe, *Efficient IO with io_uring* (design note, 2019).
* Elazar Gershuni and colleagues, *Simple and Precise Static Analysis of Untrusted Linux Kernel
  Extensions*, PLDI 2019.

:::summary
- Modern devices leave a budget of nanoseconds per packet or microseconds per request; system calls,
  interrupts, copies and locks no longer fit in it.
- **Receive livelock**: interrupt-driven kernels spend overload capacity taking in packets they later
  drop, so throughput collapses; polling with quotas and dropping early in the device keeps it flat.
- **Kernel bypass** moves the data path out of the kernel: user-space poll-mode drivers (DPDK),
  hardware-virtualised devices with the kernel as **control plane** (Arrakis), protected dataplanes with
  run-to-completion and adaptive batching (IX), and fast core reallocation for efficiency (Shenango).
- Per-core queues are fast but have long tails; a shared queue (**c-FCFS**) or work stealing (ZygOS)
  cuts p99 latency.
- **Batching** the user-kernel boundary (FlexSC, io_uring) amortises crossing costs: cost per operation
  is $c_{\text{op}} + c_{\text{sys}}/B$.
- **eBPF** runs verified programs inside the kernel at hooks such as XDP; its **verifier** proves
  termination and memory safety by exploring every path, and is itself a critical, attackable component.
:::
