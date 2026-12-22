---
title: "Disaggregated and memory-centric systems"
minutes: 150
objectives:
  - "Explain resource disaggregation and far memory, and the network latency and bandwidth they require"
  - "Predict an application's slowdown on far memory from its access pattern with an LRU simulation"
  - "Quantify why memory pooling saves capacity, and why the savings flatten with pool size"
  - "Compare page-granularity and object-granularity far memory, and CXL tiering with RDMA-based designs"
  - "Identify open problems in disaggregated memory, labelled by how settled they are"
---

Look at a large cluster's dashboards and you find a strange waste: machines whose cores are all rented
out while a third of their memory sits idle, next to machines with free cores and no memory left. Each
server is a fixed bundle of processors, memory and storage, sold as a unit, while the jobs placed on it
need those resources in every other proportion. Memory is the most expensive part of a modern server,
and it is also the resource whose capacity has grown most slowly per core. Could a machine borrow
memory from its neighbour, or from a shared pool, as easily as it reads a file over the network? This
lesson follows the decade of research that turned that question from an architect's dream into shipping
hardware, reproduces the key quantitative arguments in miniature, and maps what is still open.

## From servers to pools: resource disaggregation

**Resource disaggregation** means building a data centre from pools of separate resources (compute,
memory, storage, accelerators) joined by a fast network, instead of from servers that each bundle all
of them. Storage was disaggregated first, because disks and even flash are slow compared with a network
hop: Ana Klimovic, Heiner Litz and Christos Kozyrakis's *ReFlex: Remote Flash ≈ Local Flash* (ASPLOS
2017) showed remote flash served with nearly local performance (**Established**: remote block storage is
the default in public clouds). Memory is the hard case, because a local DRAM access takes about 100 ns,
and every extra microsecond is ten times that.

Peter X. Gao and colleagues' *Network Requirements for Resource Disaggregation* (OSDI 2016) asked what
the network must provide for memory disaggregation to be tolerable. Running a set of data-centre
applications with part of their memory remote, they estimated that keeping the slowdown to within a few
per cent needs links of about 40 to 100 Gb/s and end-to-end latency of a few microseconds, numbers that
were at the edge of what RDMA networks offered (**Established** as an order-of-magnitude result; the
exact thresholds depend on the workload). The argument is simple enough to make yourself, as the first
worked example shows.

Yizhou Shan, Yutong Huang, Yilun Chen and Yiying Zhang's *LegoOS: A Disseminated, Distributed OS for
Hardware Resource Disaggregation* (OSDI 2018) asked what the *operating system* should look like. Its
answer, the **splitkernel**, runs a separate small kernel on each hardware component (a processor
component with a small local cache, a memory component that manages virtual memory, a storage component)
and has them communicate by network messages. It is the clearest statement of the full vision
(**Speculative** as a deployment model: no production system runs this way; its ideas live on in
partial designs).

The deployed path has been more incremental: keep servers, but let them use **far memory**, memory that
is slower than local DRAM but faster than storage, reached over RDMA, a coherent interconnect, or even
local compression.

| System | Far memory is | Interface | Key idea |
|---|---|---|---|
| Infiniswap (NSDI 2017) | other servers' DRAM via RDMA | kernel swap device | swap pages to remote slabs chosen with power-of-two choices |
| Software-defined far memory (ASPLOS 2019) | compressed local DRAM (zswap) | kernel, transparent | find cold pages with a control loop and compress them |
| Fastswap (EuroSys 2020) | remote DRAM via RDMA | kernel swap, optimised | fast page-fault path; asks whether far memory improves cluster throughput |
| AIFM (OSDI 2020) | remote DRAM via TCP | application library | object-granularity remoteable pointers and a runtime that evacuates cold objects |
| Carbink (OSDI 2022) | remote DRAM | runtime library | fault tolerance with erasure coding instead of replication |
| Pond and TPP (ASPLOS 2023) | CXL-attached DRAM | hardware load/store | pooled or tiered memory with no page faults at all |

The full titles: Juncheng Gu and colleagues, *Efficient Memory Disaggregation with Infiniswap*; Andres
Lagar-Cavilla and colleagues, *Software-Defined Far Memory in Warehouse-Scale Computers*; Emmanuel Amaro
and colleagues, *Can Far Memory Improve Job Throughput?*; Zhenyuan Ruan, Malte Schwarzkopf, Marcos K.
Aguilera and Adam Belay, *AIFM: High-Performance, Application-Integrated Far Memory*; Yang Zhou and
colleagues, *Carbink: Fault-Tolerant Far Memory*; Huaicheng Li and colleagues, *Pond: CXL-Based Memory
Pooling Systems for Cloud Platforms*; and Hasan Al Maruf and colleagues, *TPP: Transparent Page Placement
for CXL-Enabled Tiered-Memory*.

:::example How fast must the network be?
**Problem.** A key-value service performs one memory access every 1 µs of computation. With half its
memory remote, 2% of accesses miss in local memory and must fetch a 4 KiB page. What remote fetch latency
keeps the slowdown under 5%? How much bandwidth do the misses need?

**Plan.** Time per access is compute plus the expected miss cost. Bandwidth is misses per second times
the page size.

**Solution.**

1. Slowdown $= 1 + \dfrac{m \cdot L}{t}$ where $m$ is the miss rate, $L$ the fetch latency and $t$ the
   time per access. We need $0.02 L / 1\,\mu s \le 0.05$, so $L \le 2.5\,\mu s$.
2. Accesses per second: $10^6$; misses per second: $2\times10^4$; bytes per second:
   $2\times10^4 \times 4096 \approx 82$ MB/s, about 0.66 Gb/s per core.
3. A 32-core server with every core doing this needs about 21 Gb/s, before any prefetching or
   write-back traffic.

```python run
def slowdown(miss_rate, latency_us, time_per_access_us):
    return 1 + miss_rate * latency_us / time_per_access_us

for latency in [1, 2.5, 5, 10, 50]:
    print(f"fetch latency {latency:5.1f} us -> slowdown {slowdown(0.02, latency, 1.0):.3f}x")
cores, page = 32, 4096
gbps = cores * 0.02 * 1e6 * page * 8 / 1e9
print(f"bandwidth for {cores} cores: {gbps:.1f} Gb/s")
```

**Check.** A few microseconds of latency and tens of gigabits per second: exactly the range of the 2016
study. A 50 µs fetch (a typical TCP round trip through a kernel) would double the run time, which is why
early far-memory systems needed RDMA or kernel bypass, and why AIFM, which used TCP, had to work so hard
to avoid stalls.
:::

## Predicting slowdown: access patterns decide

The single most useful fact about far memory is that the slowdown depends far more on the application's
access pattern than on the hardware. The miniature below runs three access patterns over 2,000 pages with
an LRU-managed local memory of different sizes, and converts the miss rate into a slowdown with a 5 µs
remote fetch and 1 µs of work per access, which is roughly the setting of the kernel-swap systems.

```python run
import numpy as np
from collections import OrderedDict

def lru_hit_rate(trace, capacity, warmup):
    cache, hits = OrderedDict(), 0
    for i, page in enumerate(trace):
        if page in cache:
            hits += i >= warmup
            cache.move_to_end(page)
        else:
            cache[page] = True
            if len(cache) > capacity:
                cache.popitem(last=False)          # evict the least recently used page
    return hits / (len(trace) - warmup)

rng = np.random.default_rng(0)
PAGES, N, WARM = 2000, 60000, 30000
ranks = np.arange(1, PAGES + 1)
zipf = ranks ** -0.99
zipf /= zipf.sum()
traces = {"skewed (Zipf 0.99)": rng.permutation(PAGES)[rng.choice(PAGES, N, p=zipf)],
          "uniform random": rng.integers(0, PAGES, N),
          "repeated scan": np.tile(np.arange(PAGES), N // PAGES)}
WORK, REMOTE = 1.0, 5.0                            # microseconds

print(f"{'local memory':>12}" + "".join(f"{k:>24}" for k in traces))
for frac in [1.0, 0.75, 0.5, 0.25, 0.1]:
    cells = []
    for trace in traces.values():
        h = lru_hit_rate(trace, int(frac * PAGES), WARM)
        cells.append(f"{h:6.1%} hits, {(WORK + (1 - h) * REMOTE) / WORK:4.2f}x")
    print(f"{frac:12.0%}" + "".join(f"{c:>24}" for c in cells))
```

Three shapes appear, and each has a name in the literature.

* **Skewed** access degrades gracefully: with half the memory local it misses only about one access in
  eight and runs about 1.6 times slower, against 3.5 times for uniform access, because the hot pages fit.
  (These slowdowns are large because each access here does only 1 µs of work; a workload that computes
  more per access, or a faster fetch, shrinks them proportionally.) Most of the published far-memory success stories are skewed workloads, such as
  key-value stores with Zipf-like popularity (**Established**).
* **Uniform** access degrades linearly: every page is equally likely, so the hit rate equals the local
  fraction.
* **Scans** larger than local memory fall off a **cliff**: LRU evicts each page just before it is needed
  again, so the hit rate is zero for any memory smaller than the scan. This is the classic LRU pathology
  you met in sys-341, and it is why far-memory papers add prefetching for sequential patterns and why
  a scan-resistant policy matters.

Fastswap's question, *can far memory improve job throughput?*, adds the cluster view: a job that runs 20%
slower with half its memory remote may still raise total throughput, because the freed memory lets the
scheduler place another job. A slowdown curve like the one above is the input to that scheduling decision
(**Emerging**: shown in simulation and on small clusters; large-scale evidence is mostly unpublished).

## Pooling: why sharing saves memory, and why small pools suffice

Why bother? Because every server must be provisioned for its own **peak** demand, while a pool shared by
$k$ servers needs to cover only the peak of their **sum**, and peaks rarely coincide. This is **statistical
multiplexing**, the same argument that justifies packet switching. Pond, built for a public cloud, observed
that a sizeable share of memory was **stranded**: unallocated on servers whose cores were all rented, so
nobody could use it. A pool lets that memory follow demand.

The miniature simulates 64 servers hosting virtual machines that arrive at random, ask for 4 to 64 GB,
and stay for a random time. It compares provisioning every server for its own 99.9th-percentile demand with
provisioning each group of $k$ servers for the 99.9th percentile of the group's total.

```python run
import numpy as np

rng = np.random.default_rng(0)
SERVERS, HOURS, SKIP = 64, 24 * 35, 24 * 7         # five weeks; drop the first (empty) week
demand = np.zeros((SERVERS, HOURS))
for s in range(SERVERS):
    vms = []                                       # (size in GB, departure hour)
    for h in range(HOURS):
        vms = [v for v in vms if v[1] > h]
        for _ in range(rng.poisson(0.6)):
            size = rng.choice([4, 8, 16, 32, 64], p=[0.3, 0.3, 0.2, 0.15, 0.05])
            vms.append((size, h + 1 + int(rng.exponential(48))))
        demand[s, h] = sum(v[0] for v in vms)
demand = demand[:, SKIP:]

def provisioned(demand, k, q=99.9):
    return sum(np.percentile(demand[g:g + k].sum(axis=0), q) for g in range(0, len(demand), k))

base = provisioned(demand, 1)
print(f"mean demand {demand.mean():.0f} GB per server; per-server provisioning {base / SERVERS:.0f} GB")
for k in [1, 2, 4, 8, 16, 32, 64]:
    print(f"pool of {k:2d} servers: capacity needed {provisioned(demand, k) / base:6.1%} of per-server provisioning")
```

The savings grow quickly up to pools of 8 to 16 servers and then flatten, because the relative fluctuation
of a sum of $k$ independent demands shrinks like $1/\sqrt{k}$. That shape is the design argument for
**small pools**: Pond pooled memory across a rack-scale group of sockets rather than a whole data centre,
because a bigger pool needs longer, slower paths (more switch hops, more latency) for little extra saving.
The miniature overstates the absolute savings, because it pools all memory and treats servers as
independent; real deployments keep most memory local, and demands are correlated (a diurnal peak hits
everyone at once). Pond's measured savings were in the single-digit to low-double-digit per cent range
(**Emerging**; the exact figure depends on the fleet).

## CXL and tiered memory: far memory without page faults

**Compute Express Link** (**CXL**) is an interconnect standard built on the physical layer of PCI Express
that lets a processor issue ordinary loads and stores to memory attached to a device, with hardware cache
coherence. To software, CXL memory looks like a NUMA node with no processors: slower than local DRAM
(published measurements put the extra latency at roughly that of a cross-socket access or somewhat more)
but with no page fault and no network software path. CXL memory expanders are now available hardware
(**Established** as hardware; **Emerging** as a cloud deployment model).

This changes the software question from "how do I swap fast?" to "**which pages belong in which tier?**"
TPP, deployed in production for tiered memory, keeps the kernel's existing LRU lists, demotes cold pages
to the CXL node proactively so that fast memory always has free space, and promotes a page from the slow
tier only after it is seen to be hot (the kernel's NUMA-balancing hint faults sample accesses). Pond adds
a machine-learning model that predicts, when a virtual machine starts, how much of its memory it will
never touch ("untouched memory"), and places that part in the pool so the VM hardly notices.

Notice what CXL takes away and what it does not. It removes the software fault path that dominated the
RDMA systems. It does not remove the **granularity problem**: tiering policies still move 4 KiB pages,
while applications care about objects of tens of bytes.

:::example Why page granularity wastes far memory
**Problem.** An application stores 64-byte objects, 64 per 4 KiB page, placed without regard to
popularity. 5% of objects are hot. With page-granularity tiering, a page must stay in fast memory if it
holds any hot object. What fraction of pages must stay local? With object-granularity management (AIFM's
approach), what fraction of memory must stay local?

**Plan.** A page holds no hot object with probability $(1-h)^{n}$ for $n$ objects per page and hot fraction
$h$. Check by simulation.

**Solution.**

1. Fraction of pages with at least one hot object: $1 - 0.95^{64} \approx 96\%$.
2. Object granularity: exactly the hot objects, 5% of memory.
3. Simulate random placement to confirm.

```python run
import numpy as np
rng = np.random.default_rng(0)
objects, per_page, hot = 64 * 10000, 64, 0.05
is_hot = rng.random(objects) < hot
pages_with_hot = is_hot.reshape(-1, per_page).any(axis=1).mean()
print(f"analytic: {1 - (1 - hot) ** per_page:.1%} of pages hold a hot object")
print(f"simulated: {pages_with_hot:.1%}; object granularity needs {is_hot.mean():.1%} of memory local")
for per_page_ in [1, 4, 16, 64]:
    print(f"  {per_page_:2d} objects per page -> {1 - (1 - hot) ** per_page_:6.1%} of pages are hot")
```

**Check.** With small objects scattered across pages, page-level tiering can free almost nothing: nearly
every page is "hot". This is the **hotness dilution** argument behind AIFM's remoteable pointers, and
behind later work that compacts hot objects onto the same pages so that page-level hardware can work well.
It is also a reason to be wary of far-memory evaluations that use only workloads with large, uniformly
hot or cold objects.
:::

## Memory-centric computing: moving compute to the data

The other half of this lesson's title flips the question. Instead of moving data to the processor, move
computation to the memory. The motivation is the **memory wall**, named by Wm. A. Wulf and Sally A. McKee
in *Hitting the Memory Wall: Implications of the Obvious* (ACM SIGARCH Computer Architecture News, 1995):
processor speed grew much faster than memory bandwidth and latency, so data movement, not arithmetic,
dominates time and energy for data-intensive work (**Established**; today moving a word from DRAM costs
orders of magnitude more energy than an arithmetic operation on it).

**Processing-in-memory** (**PIM**) places simple processors inside or beside the DRAM chips, giving each
one enormous aggregate bandwidth to its own slice of memory. The first commercially available PIM system
was characterised by Juan Gómez-Luna and colleagues in *Benchmarking a New Paradigm: Experimental Analysis
and Characterization of a Real Processing-in-Memory System* (IEEE Access, 2022). Their finding is the one
you would predict from the roofline: workloads with low arithmetic intensity and little communication
between memory banks (streaming, simple reductions, some database operations) speed up a great deal, while
workloads that need much inter-bank communication or complex arithmetic do not (**Emerging**). The systems
questions are familiar: how to partition data, how to schedule work so that little crosses partitions, and
what programming model to give developers.

Between the extremes sit **SmartNICs** and computational storage, which run filters, compression or
key-value lookups next to the network or the flash. They follow the same rule: push down operations that
shrink data before it crosses the expensive boundary.

:::warning Common mistakes
1. **Quoting one slowdown number for far memory.** Slowdown is a curve against the local fraction, and its
   shape depends on the access pattern; always report the curve and the workload's skew.
2. **Ignoring cold-start misses.** Measure after a warm-up, or the first pass through memory looks like
   far-memory overhead.
3. **Forgetting scan cliffs.** LRU with a sequential scan larger than local memory gets zero hits; a single
   scan-heavy phase can ruin an average.
4. **Overstating pooling savings.** Savings come from uncorrelated peaks. Correlated demand (diurnal load,
   a popular VM type) erodes them; simulate with correlation before believing a number.
5. **Treating CXL memory as local memory.** It is coherent and load/store, but slower; placement policy
   still decides performance.
6. **Ignoring failure.** Memory on another machine fails independently of yours; a design without
   replication or erasure coding turns a remote crash into a local crash.
:::

## Open problems

| Open problem | Status | Lead |
|---|---|---|
| Fault tolerance for far memory at low cost | **Emerging** | Carbink uses erasure coding over spans of objects; model the trade-off between memory overhead, reconstruction latency and failure probability in a small simulator, then compare replication, erasure coding and checkpointing |
| Tiering policies for CXL memory that handle scans and phase changes | **Emerging** | Implement TPP's demote-proactively, promote-when-hot policy in a page-trace simulator; replay a memory trace from a public suite such as the SPEC CPU or GAP graph benchmarks (collected with a binary instrumentation tool) and find a workload where it thrashes |
| Object-granularity far memory for unmodified programs | **Speculative** | AIFM needs program changes; read about compiler-inserted remoteable pointers and garbage-collector-driven object placement; first milestone: a Python allocator simulator that groups objects by observed hotness and measures page-level hotness dilution before and after |
| Shared, coherent memory across hosts (multi-host CXL) | **Speculative** | What programming model fits memory shared by many hosts with partial failure? Start from FaRM (Aleksandar Dragojević and colleagues, *FaRM: Fast Remote Memory*, NSDI 2014) and design a lock or log that survives a host crash |
| Scheduling jobs with memory as a pooled resource | **Emerging** | Fastswap's cluster simulations treat far memory as a scheduling knob; build a cluster scheduler simulator where each job has a slowdown curve like the ones above, and measure throughput against pool size |
| PIM programming models | **Speculative** | Pick a database operator (selection, hash join) and model it on many small PIM cores with limited inter-bank bandwidth; find the selectivity at which PIM stops winning |

:::quiz Quick check
- q: "A workload misses local memory on 1% of accesses, does one access per 0.5 us of work, and remote fetches take 4 us. What is its slowdown?"
  options: ["1.04x", "1.08x", "1.02x", "1.80x"]
  answer: B
  solution: |
    1. Slowdown $= 1 + m L / t = 1 + 0.01 \times 4 / 0.5$.
    2. $0.04 / 0.5 = 0.08$, so the slowdown is **1.08x**, B.
    3. A forgets to divide by the 0.5 us of work per access; C halves the stall instead of doubling it; D uses a 10% miss rate instead of 1%, a tenfold error.
- q: "With LRU and a local memory holding 90% of the pages, a program repeatedly scans all pages in order. What is the steady-state hit rate?"
  options: ["90%", "About 45%", "0%", "100%"]
  answer: C
  solution: |
    1. LRU evicts the least recently used page, which in a cyclic scan is exactly the page that will be needed soonest.
    2. Every access therefore misses once the scan is larger than the cache: **0%**, C.
    3. A is what a uniform pattern would give; that intuition is exactly the trap.
- q: "Why do the capacity savings of memory pooling flatten as the pool grows?"
  options: ["Because CXL limits pools to 16 servers", "Because the relative fluctuation of a sum of independent demands shrinks like one over the square root of the number of servers", "Because larger pools have more page faults", "Because demand per server grows with the pool size"]
  answer: B
  solution: |
    1. The pool must cover the peak of the summed demand; the sum's standard deviation grows like $\sqrt{k}$ while its mean grows like $k$.
    2. So the headroom per server falls like $1/\sqrt{k}$: big gains early, small ones later, **B**.
    3. A confuses a design choice with the cause; C and D are not part of the argument.
- q: "Which statements about page-granularity tiering are true? Select all that apply."
  type: multi
  options: ["Small hot objects scattered across pages can make almost every page hot", "Compacting hot objects onto the same pages helps page-level policies", "Object-granularity management needs no runtime support", "CXL removes the page-fault path but not the granularity problem"]
  answer: [A, B, D]
  solution: |
    1. A: with 64 objects per page and 5% hot, about 96% of pages hold a hot object.
    2. B: grouping hot objects concentrates hotness, so fewer pages need fast memory.
    3. C is false: AIFM needs a runtime and smart pointers to track and move objects.
    4. D: CXL gives load/store access, but tiering still moves whole pages.
:::

## Exercises

:::exercise [easy] Slowdown and bandwidth
Write `slowdown(miss_rate, latency_us, time_per_access_us)` and
`bandwidth_gbps(cores, miss_rate, accesses_per_s, page_bytes)` returning the far-memory bandwidth in Gb/s
(1 Gb = $10^9$ bits) for that many cores.

```python starter
def slowdown(miss_rate, latency_us, time_per_access_us):
    pass

def bandwidth_gbps(cores, miss_rate, accesses_per_s, page_bytes):
    pass
```

```python tests
assert abs(slowdown(0.02, 2.5, 1.0) - 1.05) < 1e-12
assert slowdown(0, 100, 1) == 1
assert abs(bandwidth_gbps(1, 0.02, 1e6, 4096) - 0.65536) < 1e-9
assert abs(bandwidth_gbps(32, 0.02, 1e6, 4096) - 32 * 0.65536) < 1e-9
```

:::solution
```python
def slowdown(miss_rate, latency_us, time_per_access_us):
    return 1 + miss_rate * latency_us / time_per_access_us

def bandwidth_gbps(cores, miss_rate, accesses_per_s, page_bytes):
    return cores * miss_rate * accesses_per_s * page_bytes * 8 / 1e9
```
The slowdown adds the expected stall per access, $mL$, to the work per access. The bandwidth multiplies
misses per second by bytes per miss and converts bytes to bits. Both are first-order models: they ignore
prefetching (which hides latency) and write-backs of dirty pages (which add traffic).
:::
:::

:::exercise [easy] Hotness dilution
Write `hot_page_fraction(hot, per_page)` returning the expected fraction of pages that hold at least one
hot object, when each object is hot independently with probability `hot`, and
`local_memory_needed(hot, per_page, granularity)` returning the fraction of memory that must stay local:
`granularity` is `"page"` or `"object"`.

```python starter
def hot_page_fraction(hot, per_page):
    pass

def local_memory_needed(hot, per_page, granularity):
    pass
```

```python tests
assert abs(hot_page_fraction(0.05, 64) - (1 - 0.95 ** 64)) < 1e-12
assert abs(hot_page_fraction(0.05, 1) - 0.05) < 1e-12
assert abs(local_memory_needed(0.05, 64, "object") - 0.05) < 1e-12
assert local_memory_needed(0.05, 64, "page") > 0.9
assert abs(local_memory_needed(0.3, 1, "page") - local_memory_needed(0.3, 1, "object")) < 1e-12
```

:::solution
```python
def hot_page_fraction(hot, per_page):
    return 1 - (1 - hot) ** per_page

def local_memory_needed(hot, per_page, granularity):
    if granularity == "object":
        return hot
    return hot_page_fraction(hot, per_page)
```
A page is cold only if all its objects are cold, probability $(1-h)^n$. With one object per page the two
granularities coincide, which is a useful sanity check; the gap opens as objects get smaller than pages.
:::
:::

:::exercise [medium] An LRU hit-rate curve
Write `lru_hit_rate(trace, capacity, warmup=0)` exactly as in the lesson (hits counted only after the
first `warmup` accesses), and `hit_rate_curve(trace, capacities, warmup)` returning a list of hit rates.
Then confirm the scan cliff.

```python starter
from collections import OrderedDict

def lru_hit_rate(trace, capacity, warmup=0):
    pass

def hit_rate_curve(trace, capacities, warmup):
    pass
```

```python tests
scan = list(range(100)) * 20
assert hit_rate_curve(scan, [50, 99, 100, 150], 100) == [0.0, 0.0, 1.0, 1.0], "the scan cliff"
assert lru_hit_rate([1, 2, 1, 2, 3, 1], 2) == 2 / 6
assert lru_hit_rate([7] * 10, 1, warmup=1) == 1.0
import random
r = random.Random(0)
uni = [r.randrange(1000) for _ in range(40000)]
h = lru_hit_rate(uni, 500, 10000)
assert 0.45 < h < 0.55, h
```

:::hint
`OrderedDict.move_to_end(key)` marks a key as most recently used, and `popitem(last=False)` removes the
least recently used. Count a hit only when the access index is at least `warmup`, and divide by the number
of counted accesses.
:::

:::solution
```python
from collections import OrderedDict

def lru_hit_rate(trace, capacity, warmup=0):
    cache, hits = OrderedDict(), 0
    for i, page in enumerate(trace):
        if page in cache:
            hits += i >= warmup
            cache.move_to_end(page)
        else:
            cache[page] = True
            if len(cache) > capacity:
                cache.popitem(last=False)
    return hits / (len(trace) - warmup)

def hit_rate_curve(trace, capacities, warmup):
    return [lru_hit_rate(trace, c, warmup) for c in capacities]
```
For the trace `[1, 2, 1, 2, 3, 1]` with capacity 2: misses on 1 and 2, hits on 1 and 2, a miss on 3 that
evicts 1 (least recently used), then a miss on 1. Two hits in six. For the scan, any capacity below the
scan length gives zero hits and any capacity at or above it gives all hits after the first pass. A faster
implementation would compute the whole curve in one pass using **stack distances** (Mattson's algorithm),
because LRU is a stack algorithm: the hit rate at every capacity follows from how deep each access is in
the recency stack.
:::
:::

:::exercise [medium] Pooling with correlated demand
Write `pooled_capacity(demand, k, q)` where `demand` is a NumPy array of shape (servers, time): the sum,
over consecutive groups of `k` servers, of the `q`-th percentile of each group's total demand. Then write
`pooling_saving(demand, k, q)` returning `1 - pooled_capacity(demand, k, q) / pooled_capacity(demand, 1, q)`.

```python starter
import numpy as np

def pooled_capacity(demand, k, q):
    pass

def pooling_saving(demand, k, q):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
indep = rng.normal(100, 20, size=(16, 5000))
common = rng.normal(0, 20, size=5000)
corr = 100 + common + rng.normal(0, 2, size=(16, 5000))
assert pooling_saving(indep, 1, 99) == 0
assert pooling_saving(indep, 16, 99) > 0.2
assert pooling_saving(corr, 16, 99) < 0.05, "correlated peaks leave little to share"
same = np.tile(rng.normal(100, 20, size=5000), (4, 1))
assert abs(pooling_saving(same, 4, 99)) < 1e-9, "identical demands: no saving"
```

:::hint
Loop `g` over `range(0, servers, k)`, sum rows `g:g + k` along axis 0, and take `np.percentile` of that
time series.
:::

:::solution
```python
import numpy as np

def pooled_capacity(demand, k, q):
    return sum(np.percentile(demand[g:g + k].sum(axis=0), q) for g in range(0, len(demand), k))

def pooling_saving(demand, k, q):
    return 1 - pooled_capacity(demand, k, q) / pooled_capacity(demand, 1, q)
```
Independent demands with mean 100 and standard deviation 20 need about $100 + 2.33 \times 20$ each at the
99th percentile, but a pool of 16 needs $1600 + 2.33 \times 20\sqrt{16}$ in total, saving about a quarter.
When all servers share a common fluctuation, the sum's fluctuation grows like $k$ instead of $\sqrt{k}$,
and pooling saves almost nothing. Identical demands are the extreme case. Before trusting a pooling
proposal, measure the correlation of peaks in the real fleet.
:::
:::

:::exercise [hard] A two-tier placement policy
Simulate a CXL-style two-tier memory. Pages start in the slow tier. Write
`tiered(trace, fast_capacity, threshold)` that processes accesses in order and returns a tuple
`(fast_fraction, migrations)`: the fraction of accesses served from the fast tier, and the number of
page promotions. Policy: each page has an access counter; when a page in the slow tier reaches `threshold`
accesses (counting the current one), it is promoted to the fast tier *after* this access is served from
the slow tier, and its counter resets to 0. If the fast tier is full, first demote the fast-tier page that
was least recently accessed (its counter resets to 0). Accesses to fast-tier pages update their recency.

```python starter
from collections import OrderedDict

def tiered(trace, fast_capacity, threshold):
    pass
```

```python tests
f, m = tiered([1, 1, 1, 1], 1, 2)
assert (f, m) == (0.5, 1), (f, m)
f, m = tiered([1, 2, 1, 2, 1, 2, 1, 2], 1, 1)
assert m == 8 and f == 0.0, "threshold 1 with too little fast memory thrashes"
f, m = tiered([1, 2, 1, 2, 1, 2, 1, 2], 1, 3)
assert (f, m) == (1 / 8, 2), "a higher threshold migrates far less"
f, m = tiered([1, 1, 1, 2, 1, 1, 1], 1, 3)
assert (f, m) == (3 / 7, 1), "an occasional cold access does not evict the hot page"
import numpy as np
rng = np.random.default_rng(0)
p = np.arange(1, 501) ** -1.0; p /= p.sum()
tr = list(rng.choice(500, 20000, p=p))
f2, m2 = tiered(tr, 100, 2)
f8, m8 = tiered(tr, 100, 8)
assert f2 > 0.5 and f8 > 0.5
assert m8 < m2, "a higher threshold migrates less"
```

:::hint
Keep `fast = OrderedDict()` for recency and a dictionary of counters. For an access: if the page is in
`fast`, count a fast hit and `move_to_end`; otherwise increment its counter, and if the counter reaches the
threshold, demote with `popitem(last=False)` when full, insert the page, count a migration and reset the
counter.
:::

:::solution
```python
from collections import OrderedDict

def tiered(trace, fast_capacity, threshold):
    fast, count = OrderedDict(), {}
    fast_hits = migrations = 0
    for page in trace:
        if page in fast:
            fast_hits += 1
            fast.move_to_end(page)
            continue
        count[page] = count.get(page, 0) + 1
        if count[page] >= threshold:
            if len(fast) >= fast_capacity:
                victim, _ = fast.popitem(last=False)
                count[victim] = 0
            fast[page] = True
            count[page] = 0
            migrations += 1
    return fast_hits / len(trace), migrations
```
In the first test, page 1 is served slowly twice, promoted on the second access, then served fast twice:
half the accesses fast, one migration. In the second, two pages alternate with room for one: each access
promotes its page and demotes the other, so every access is slow and every access migrates, the tiering
version of thrashing. A threshold of 3 cuts the migrations from 8 to 2, and in the last small test a single
access to a cold page no longer evicts the hot one. On the skewed trace both thresholds serve most accesses
from fast memory, but the lower threshold pays far more migrations, and each migration copies a page and
updates page tables. TPP's design question is exactly this trade-off, plus demoting *before* the fast tier
is full so that promotions never wait.
:::
:::

:::exercise [hard] Design an evaluation for a memory pool
A team proposes a CXL memory pool shared by 16 servers and claims "30% less DRAM with under 5% slowdown".
Design the evaluation that would convince you. Say what you would measure, on which workloads, against
which baselines, and which results would make you reject the claim (about 250 words).

:::hint
The claim has two halves: capacity saved (a fleet-level, statistical claim) and slowdown (a per-workload
claim). Each needs its own evidence, and the two must be measured under the same placement policy.
:::

:::solution
A model answer.

**Capacity.** Replay a month of real VM placement and memory-usage traces from the target fleet (not
synthetic demand) and compute the DRAM needed at a fixed allocation-failure rate for per-server
provisioning and for pools of 2 to 32 servers. Report the correlation of demand peaks within a pool,
because correlated peaks erase savings. Include the memory kept local per server, which the pool cannot
replace.

**Slowdown.** Measure slowdown curves (slowdown against fraction of memory in the pool) for a suite with
different access patterns: a skewed key-value store, an in-memory database with scans, a graph analytics
job, a garbage-collected service, and a latency-sensitive web service where tail latency, not mean run
time, is the metric. Use the placement policy that the capacity study assumed.

**Baselines.** No pool; a NUMA remote socket (similar latency, a fair comparison point); and an
RDMA-based far-memory system, to show what CXL adds.

**Reject the claim if** the 30% holds only for uncorrelated synthetic demand; if any important workload
class exceeds 5% slowdown, especially on p99 latency, at the pool fraction needed for 30% savings; or if
the savings disappear once a realistic fraction of memory must stay local. Report failures of a pool
device and their blast radius as well: a failed pool affects 16 servers.
:::
:::

## Reading list

* Peter X. Gao and colleagues, *Network Requirements for Resource Disaggregation*, OSDI 2016.
* Juncheng Gu and colleagues, *Efficient Memory Disaggregation with Infiniswap*, NSDI 2017.
* Yizhou Shan, Yutong Huang, Yilun Chen and Yiying Zhang, *LegoOS: A Disseminated, Distributed OS for
  Hardware Resource Disaggregation*, OSDI 2018.
* Andres Lagar-Cavilla and colleagues, *Software-Defined Far Memory in Warehouse-Scale Computers*, ASPLOS
  2019.
* Emmanuel Amaro and colleagues, *Can Far Memory Improve Job Throughput?*, EuroSys 2020.
* Zhenyuan Ruan, Malte Schwarzkopf, Marcos K. Aguilera and Adam Belay, *AIFM: High-Performance,
  Application-Integrated Far Memory*, OSDI 2020.
* Yang Zhou and colleagues, *Carbink: Fault-Tolerant Far Memory*, OSDI 2022.
* Huaicheng Li and colleagues, *Pond: CXL-Based Memory Pooling Systems for Cloud Platforms*, ASPLOS 2023.
* Hasan Al Maruf and colleagues, *TPP: Transparent Page Placement for CXL-Enabled Tiered-Memory*, ASPLOS
  2023.
* Wm. A. Wulf and Sally A. McKee, *Hitting the Memory Wall: Implications of the Obvious*, ACM SIGARCH
  Computer Architecture News, 1995.
* Juan Gómez-Luna and colleagues, *Benchmarking a New Paradigm: Experimental Analysis and Characterization
  of a Real Processing-in-Memory System*, IEEE Access, 2022.

:::summary
- **Disaggregation** separates compute, memory and storage into pools; storage disaggregation is
  established, memory disaggregation needs microsecond latency and tens of gigabits per second.
- Far-memory **slowdown is a curve** set by the access pattern: skewed workloads degrade gracefully,
  uniform ones linearly, and scans larger than local memory fall off an LRU **cliff**.
- **Pooling** saves capacity through statistical multiplexing; savings flatten like $1/\sqrt{k}$ and
  shrink when peaks are correlated, which argues for small pools.
- **CXL** gives coherent load/store far memory without page faults, turning the problem into **tiering**
  policy; page granularity still suffers **hotness dilution**, which object-level systems such as AIFM
  avoid.
- **Memory-centric computing** (PIM, SmartNICs) moves low-intensity operations to the data, following the
  roofline.
- Open: cheap fault tolerance, robust tiering, transparent object-level far memory, and programming
  models for shared memory across hosts.
:::
