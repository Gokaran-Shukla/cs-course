---
title: "Multicore and cache coherence"
minutes: 120
objectives:
  - "Explain why processors became multicore and bound their speedup with Amdahl's law"
  - "State the coherence problem and the single-writer, multiple-reader invariant"
  - "Trace the MSI and MESI snooping protocols and count the bus traffic they generate"
  - "Explain directory-based coherence and why it scales beyond a shared bus"
  - "Recognise true and false sharing, and design locks that do not flood the interconnect"
---

Two threads each increment their *own* counter a hundred million times. The counters are separate
variables; the threads never touch each other's data; there are no locks. Running on two cores, the
program should take half the time of doing both jobs on one. Very often it takes *longer* than on one
core. Put 56 unused bytes between the two counters and the problem disappears. The cause is invisible
in the source code: the two counters share one 64-byte cache line, and the hardware that keeps the
cores' caches consistent passes that line back and forth between them millions of times. This lesson
explains that hardware, the **cache coherence protocol**, from its simplest form to the protocols in
today's servers with a hundred cores.

## Why multicore, and how much it can help

For three decades, each new chip generation ran faster at roughly the same power, because shrinking
transistors also let the supply voltage drop (**Dennard scaling**). Around 2005 the voltage could not
go much lower without transistors leaking too much current, so higher clock rates meant much higher
power, and lesson 1 showed that extracting more ILP was costing more power for less return. The
industry turned to **thread-level parallelism**: put several complete cores on one chip and let
software run several threads at once.

Most multicore chips are **shared-memory multiprocessors**: every core sees one address space, and a
load from any core to address $A$ should return the value most recently stored at $A$ by any core.
Each core has private L1 and usually L2 caches, and the cores share a last-level cache and memory.

How much faster can $n$ cores make a program? If a fraction $p$ of the work can be spread over the
cores and the rest is serial, **Amdahl's law** gives

$$ S(n) = \frac{1}{(1 - p) + p / n}, \qquad \lim_{n \to \infty} S(n) = \frac{1}{1 - p}. $$

```python run
def amdahl(p, n):
    return 1 / ((1 - p) + p / n)

for p in (0.5, 0.9, 0.95, 0.99):
    row = "  ".join(f"{amdahl(p, n):6.2f}" for n in (2, 4, 8, 16, 64, 1024))
    print(f"parallel {p:4.0%}: speedup on 2,4,8,16,64,1024 cores: {row}   limit {1 / (1 - p):.0f}")
```

Even a program that is 95% parallel cannot run more than 20 times faster on any number of cores. And
Amdahl's law is optimistic: it ignores the cost of communication between cores, which is where
coherence comes in. (Gustafson's law gives a more hopeful view for problems that *grow* with the
machine: with more cores you solve a bigger problem in the same time.)

## The coherence problem

Suppose cores 0 and 1 both read variable `x`, so both caches hold a copy of its line. Core 0 then
writes `x = 1` into its write-back cache. If core 1 reads `x` again, it hits in its own cache and
sees the old value, possibly forever. With private write-back caches, two cores can hold different
values for the same address.

A **coherence protocol** prevents that. A memory system is **coherent** if, for each memory location
separately:

1. **Write propagation**: a write by one core eventually becomes visible to the others.
2. **Write serialisation**: all cores see the writes to one location in the same order.

Most protocols guarantee this through a stronger, simple invariant, which you should remember above
everything else in this lesson:

:::definition The single-writer, multiple-reader (SWMR) invariant
At any moment, each cache line is either **writable by exactly one core**, or **readable by any
number of cores**, but never both. Additionally, the value read is always the value of the most
recent write (the **data-value invariant**).
:::

Coherence is about *one* location at a time. How writes to *different* locations appear to be ordered
is a separate question, the **memory consistency model** of the next lesson.

## Snooping and the MSI protocol

The classic way to keep the invariant is **snooping**. All caches are attached to a shared **bus**.
Every miss is broadcast on the bus, and every cache **snoops** (listens to) every transaction,
checking whether it holds the line being requested. Each line in each cache is in one of three
states:

| State | Meaning | May read | May write |
|---|---|---|---|
| **M** (Modified) | the only valid copy, dirty (newer than memory) | yes | yes |
| **S** (Shared) | a clean copy; others may have copies too | yes | no |
| **I** (Invalid) | not present (or stale) | no | no |

A core's own requests are **PrRd** (processor read) and **PrWr** (processor write). On the bus there
are three kinds of transaction: **BusRd** (I want to read this line), **BusRdX** (read exclusive: I
want to write it and have no copy), and **BusUpgr** (upgrade: I have it in S and want to write).

```text
 own requests                                   snooped requests from other cores
 I --PrRd / BusRd----------> S                  M --BusRd / Flush (send data)----> S
 I --PrWr / BusRdX---------> M                  M --BusRdX / Flush---------------> I
 S --PrWr / BusUpgr--------> M                  S --BusRdX or BusUpgr------------> I
 S, M --PrRd---------------> (hit, no bus)      S --BusRd------------------------> S
 M --PrWr------------------> (hit, no bus)
```

Notice how the transitions enforce SWMR: to write, a core must get its copy into M, and every
transition into M sends a bus request that knocks every other copy down to I. When a core in M sees
a BusRd from another core, it supplies the dirty data (a **Flush**, writing it to memory and to the
requester) and drops to S. The bus itself serialises everything: whoever wins the bus first goes
first, which gives write serialisation for free.

This simulator implements MSI and its extension MESI (next section) for any number of cores. Lines are
64 bytes; to keep it short, caches are infinitely large, so the only misses are cold and coherence
misses.

```python run
from collections import Counter

class Snoop:
    """MSI or MESI snooping protocol on a bus; states per core per line ('I' if absent)."""
    def __init__(self, ncores, protocol="MSI", line=64):
        self.n, self.proto, self.line = ncores, protocol, line
        self.state = [dict() for _ in range(ncores)]
        self.stats = Counter()

    def st(self, core, l):
        return self.state[core].get(l, "I")

    def access(self, c, op, addr):
        l = addr // self.line
        s = self.st(c, l)
        others = [o for o in range(self.n) if o != c and self.st(o, l) != "I"]
        if op == "R":
            if s != "I":
                self.stats["hits"] += 1
                return "hit"
            self.stats["BusRd"] += 1
            for o in others:                       # every other copy ends up Shared
                if self.st(o, l) == "M":
                    self.stats["Flush"] += 1       # the owner supplies the dirty data
                self.state[o][l] = "S"
            self.state[c][l] = "E" if self.proto == "MESI" and not others else "S"
            return "BusRd"
        if s in ("M", "E"):                        # write hit (E -> M is silent)
            self.state[c][l] = "M"
            self.stats["hits"] += 1
            return "hit"
        kind = "BusUpgr" if s == "S" else "BusRdX"
        self.stats[kind] += 1
        for o in others:                           # invalidate every other copy
            if self.st(o, l) == "M":
                self.stats["Flush"] += 1
            del self.state[o][l]
            self.stats["invalidations"] += 1
        self.state[c][l] = "M"
        return kind

    def bus_transactions(self):
        return self.stats["BusRd"] + self.stats["BusRdX"] + self.stats["BusUpgr"]

trace = [(0, "R", 0x100), (1, "R", 0x100), (0, "W", 0x100), (1, "R", 0x100),
         (2, "W", 0x108), (0, "R", 0x100), (2, "R", 0x100)]
sim = Snoop(3, "MSI")
print("access         bus action   states of line 0x100 in cores 0,1,2")
for c, op, a in trace:
    action = sim.access(c, op, a)
    print(f"core {c} {op} {a:#x}  {action:10}   " + "  ".join(sim.st(k, a // 64) for k in range(3)))
print(dict(sim.stats))
```

Follow the states column: two readers share the line (S S I); core 0's write invalidates core 1
(M I I); core 1's read makes core 0 flush and both share (S S I); core 2 writes address 0x108, which
is *in the same line*, and so invalidates both (I I M) even though nobody else ever touched 0x108.

## MESI, MOESI and the cost of private data

Run MSI on a single core that reads a variable and then writes it: the read costs a BusRd and the
write a BusUpgr, although no other core has the line. Since most data in most programs is private
to one thread, that second transaction is wasted.

**MESI** adds a fourth state:

* **E** (Exclusive): the only copy, clean. A read miss enters E instead of S when no other cache
  answers the snoop (in hardware, a "shared" wire on the bus stays low). A later write moves E to M
  **silently**, with no bus transaction.

MESI (also called the Illinois protocol) is the basis of most real protocols. Two common extensions:

* **MOESI** (AMD) adds **O** (Owned): dirty but shared. When a core in M is snooped by a reader, it
  keeps the dirty data in O and supplies it to readers directly, instead of writing back to memory.
* **MESIF** (Intel) adds **F** (Forward): of several clean sharers, exactly one is designated to answer
  requests, so that a read is served by one cache rather than all or none.

:::example False sharing, measured
**Problem.** Two threads each do `counter += 1` a thousand times on their own counter. Count the bus
transactions when the counters are 8 bytes apart (same line) and when they are 64 bytes apart, under
MSI and MESI, and estimate the cost if each bus transaction takes 60 cycles and a hit 1 cycle.

**Plan.** `counter += 1` is a read then a write. Interleave the two threads' increments, as would happen
when they run at the same speed on two cores, and run the trace through the simulator.

**Solve.**

```python run
from collections import Counter

class Snoop:
    def __init__(self, ncores, protocol="MSI", line=64):
        self.n, self.proto, self.line = ncores, protocol, line
        self.state = [dict() for _ in range(ncores)]
        self.stats = Counter()
    def st(self, core, l):
        return self.state[core].get(l, "I")
    def access(self, c, op, addr):
        l = addr // self.line
        s = self.st(c, l)
        others = [o for o in range(self.n) if o != c and self.st(o, l) != "I"]
        if op == "R":
            if s != "I":
                self.stats["hits"] += 1
                return "hit"
            self.stats["BusRd"] += 1
            for o in others:
                if self.st(o, l) == "M":
                    self.stats["Flush"] += 1
                self.state[o][l] = "S"
            self.state[c][l] = "E" if self.proto == "MESI" and not others else "S"
            return "BusRd"
        if s in ("M", "E"):
            self.state[c][l] = "M"
            self.stats["hits"] += 1
            return "hit"
        kind = "BusUpgr" if s == "S" else "BusRdX"
        self.stats[kind] += 1
        for o in others:
            if self.st(o, l) == "M":
                self.stats["Flush"] += 1
            del self.state[o][l]
            self.stats["invalidations"] += 1
        self.state[c][l] = "M"
        return kind
    def bus_transactions(self):
        return self.stats["BusRd"] + self.stats["BusRdX"] + self.stats["BusUpgr"]

def two_counters(addr0, addr1, iters=1000):
    tr = []
    for _ in range(iters):
        tr += [(0, "R", addr0), (0, "W", addr0), (1, "R", addr1), (1, "W", addr1)]
    return tr

for gap in (8, 64):
    for proto in ("MSI", "MESI"):
        sim = Snoop(2, proto)
        for c, op, a in two_counters(0, gap):
            sim.access(c, op, a)
        bus = sim.bus_transactions()
        cycles = bus * 60 + sim.stats["hits"]
        print(f"counters {gap:2} bytes apart, {proto:4}: {bus:5} bus transactions, "
              f"{sim.stats['hits']:5} hits, about {cycles:7,} cycles")
```

1. Same line: every increment misses. Each thread's read finds the line in the other core's M state
   (BusRd plus a flush), and its write must invalidate the other's copy (BusUpgr): two transactions
   per increment, about 4,000 in total, around 240,000 cycles.
2. Separate lines: after the first touch, each core keeps its line in M and every access hits. MSI
   needs 4 transactions in total, MESI only 2.

**Check.** The two versions run the same instructions, yet differ by a factor of about 60 in time.
These are **coherence misses**, a fourth "C" to add to the compulsory, capacity and conflict misses
of sys-240. They come in two kinds: **true sharing**, when cores really communicate through the same
word (unavoidable, though it can be reduced), and **false sharing**, when they only share a line.
The fix for false sharing is layout: pad or align per-thread data to the line size (C++17 even names
the constant `std::hardware_destructive_interference_size`).
:::

## Directories: coherence without a bus

A bus is a broadcast medium: every miss interrupts every cache, and only one transaction can happen at
a time. That works for a handful of cores and fails long before a hundred. Large multicores and
multi-socket servers use **directory-based coherence** over a point-to-point network (a mesh or ring).

* Each line has a **home node**, determined by its address, which keeps a **directory entry**: the
  line's state (uncached, shared, or modified) and which cores have copies, often as a **bit vector**
  with one bit per core.
* A miss sends a request to the home only. The home knows exactly who to contact: it forwards the
  request to the owner of a modified line, or sends invalidations only to the actual sharers, and the
  requester counts the acknowledgements before it may write.

A typical write to a line shared by $k$ other cores costs a request, $k$ invalidations, $k$
acknowledgements and a data or permission reply: $2 + 2k$ messages, rather than a broadcast to all
$n$ cores. The price is directory storage (a full bit vector is $n$ bits per line, so large systems use
coarser or limited-pointer formats) and latency, because a miss to a line modified elsewhere now takes
three network hops: requester to home, home to owner, owner to requester. On multi-socket servers
this is part of why memory is **NUMA** (non-uniform memory access): lines whose home is on another
socket cost more to reach.

:::example Counting directory messages
**Problem.** A 16-core chip uses a directory. Cores 1 to 8 read a shared table entry, then core 0
writes it, then core 3 reads it again. How many network messages are needed, compared with a bus
broadcast that interrupts all 15 other cores on every miss?

**Plan.** Use the message counts of the protocol above: a read miss to an uncached or shared line costs
2 messages (request, data); a write to a shared line costs $2 + 2k$; a read of a line modified elsewhere
costs 4 (request, forward, data to requester, update to home).

**Solve.**

1. Eight read misses to a shared (or initially uncached) line: $8 \times 2 = 16$ messages.
2. Core 0 writes with 8 other sharers: $2 + 2 \times 8 = 18$ messages; the line becomes modified,
   owned by core 0.
3. Core 3 reads a line modified by core 0: 4 messages; the line becomes shared by cores 0 and 3.
4. Total: $16 + 18 + 4 = 38$ messages.
5. A broadcast protocol sends each of the 10 misses to all 15 other cores: 150 snoops, almost all of
   them by caches that do not have the line.

**Check.** The directory's traffic is proportional to the number of *actual sharers*, and the snoop
broadcast's to the number of *cores*. With read-mostly data shared by a few cores, which is the common
case, the directory wins by a wide margin as $n$ grows. One of the exercises asks you to build this
directory and check these counts.
:::

## Synchronisation and coherence traffic

Threads coordinate through shared variables, and the coherence protocol is what makes those
coordination variables work. Every instruction set provides **atomic read-modify-write** operations:
x86's `lock`-prefixed instructions and `xchg`, Arm's and RISC-V's **load-reserved / store-conditional**
(`lr.w` / `sc.w`) and atomic memory operations (`amoswap.w`, `amoadd.w`). An atomic operation needs the
line in the M state for its whole duration, so that no other core can touch it in between.

The simplest lock is a **test-and-set** (TAS) spin lock:

```c
while (atomic_exchange(&lock, 1) == 1) { /* spin */ }   // acquire
/* critical section */
lock = 0;                                                // release
```

Every spin is a *write*, so every waiting core keeps stealing the line in M from the others: the line
ping-pongs and the bus is saturated, slowing down even the lock holder. The **test-and-test-and-set**
(TTAS) lock spins on a plain read first:

```c
for (;;) {
    while (lock == 1) { }                         // spin on a local Shared copy: no traffic
    if (atomic_exchange(&lock, 1) == 0) break;    // only try the atomic when it looks free
}
```

Waiting cores spin on their own S copies, generating no traffic until the holder's release invalidates
them. Scalable locks go further: **ticket locks** give FIFO fairness, and **queue locks** such as the
MCS lock (Mellor-Crummey and Scott, 1991) make each waiter spin on its own cache line. An exercise
asks you to measure the difference between TAS and TTAS with the simulator.

:::warning Common mistakes
1. **Thinking coherence is about variables.** Coherence works on whole cache lines. Two variables in
   one line are coherent together, which is the root of false sharing.
2. **Confusing coherence with consistency.** Coherence orders the writes to *one* location; the order
   in which writes to *different* locations become visible is the consistency model (lesson 5).
3. **Forgetting the write to an S line.** A line in S cannot be written; even a core that already
   holds the data must send an upgrade and invalidate the others.
4. **Assuming E is visible to software.** MESI's E state only saves a transaction; programs behave the
   same under MSI and MESI, just more slowly under MSI.
5. **Spinning with atomic operations.** Waiting with a read-modify-write loop turns a lock into a
   coherence storm; spin with plain reads (TTAS) or use a queue lock.
6. **Applying Amdahl's law without communication.** The serial fraction is not the only limit; coherence
   misses and synchronisation can make extra cores slower, not faster.
:::

:::quiz Quick check
- q: "Under MSI, core 0 has line L in state M. Core 1 issues a read of L. What happens?"
  options: ["Core 1 reads memory; core 0 stays in M", "Core 0 flushes the dirty line, both end in S", "Core 0 invalidates its copy and core 1 gets M", "Core 1 must wait until core 0 evicts the line"]
  answer: B
  solution: |
    1. Core 1 misses and issues BusRd.
    2. Core 0 snoops the BusRd, sees that it holds the only, dirty copy, and supplies the data (Flush), writing memory too.
    3. A reader does not need exclusivity, so core 0 drops to S and core 1 enters S.
    4. A would let core 1 read a stale value; C gives a reader write permission; D is not how snooping works.
- q: "A single core reads a private variable and then writes it. How many bus transactions does this cost under MSI and under MESI?"
  options: ["MSI 2, MESI 1", "MSI 1, MESI 1", "MSI 2, MESI 2", "MSI 1, MESI 0"]
  answer: A
  solution: |
    1. MSI: the read miss is a BusRd into S; the write to an S line needs a BusUpgr. Two transactions.
    2. MESI: the read miss finds no other copies and enters E; the write moves E to M silently. One transaction.
    3. This saving on private data is the whole reason for the E state.
- q: "Which of these cause coherence misses? Select all that apply."
  type: multi
  options: ["Two threads incrementing different counters in the same 64-byte line", "A producer thread writing a value that a consumer thread then reads", "A single thread looping over an array larger than its cache", "Two threads only reading the same shared constant table"]
  answer: [A, B]
  solution: |
    1. A is false sharing: each write invalidates the other core's copy of the line.
    2. B is true sharing: the consumer's copy was invalidated by the producer's write, so it misses.
    3. C causes capacity misses, which happen with one core and no sharing.
    4. D: read-only sharing lets every core keep the line in S forever; after the cold misses, no coherence misses.
- q: "Why do large multicores use directories instead of snooping buses?"
  options: ["Directories need no extra storage", "A miss is sent only to the home node and the actual sharers, instead of being broadcast to every core", "Directories make every miss faster", "Snooping cannot implement MESI"]
  answer: B
  solution: |
    1. Snooping broadcasts every miss to all caches, which costs bandwidth and energy that grow with the number of cores.
    2. A directory tracks the sharers, so traffic grows with actual sharing.
    3. A is false: directories cost bits per line. C is false: a miss to a remotely modified line takes extra hops. D is false: MESI is a snooping protocol.
:::

## Exercises

:::exercise [easy] Amdahl's law
Write `speedup(p, n)` from Amdahl's law, and `cores_needed(p, target)` returning the smallest whole
number of cores giving a speedup of at least `target`, or `None` if the target is at or beyond the
limit $1/(1-p)$.

```python starter
def speedup(p, n):
    pass

def cores_needed(p, target):
    pass
```

```python tests
assert abs(speedup(0.9, 10) - 1 / (0.1 + 0.09)) < 1e-12
assert speedup(1.0, 8) == 8
assert speedup(0.0, 8) == 1
assert cores_needed(0.9, 5) == 9
assert cores_needed(0.9, 10) is None, "the limit is exactly 10: never reached"
assert cores_needed(0.95, 2) == 3
assert cores_needed(0.5, 1) == 1
```

:::hint
Solve $1/((1-p) + p/n) \ge T$ for $n$: $n \ge pT / (1 - (1-p)T)$, valid when $(1 - p)T < 1$. Floating
point can make the formula land a hair above a whole number, so check the candidate with `speedup`
(or simply loop over $n$).
:::

:::solution
```python
import math

def speedup(p, n):
    return 1 / ((1 - p) + p / n)

def cores_needed(p, target):
    if (1 - p) * target >= 1 - 1e-12:               # tolerance: 0.1 * 10 is 0.9999...
        return None                                  # at or beyond the Amdahl limit
    n = max(1, math.ceil(p * target / (1 - (1 - p) * target) - 1e-9))
    while speedup(p, n) < target - 1e-12:             # guard against rounding
        n += 1
    return n
```
For $p = 0.9$, five times faster needs 9 cores, but ten times faster needs infinitely many. The
`(1 - p) * target >= 1` test (with a tiny tolerance for floating-point rounding) is the limit check: the serial part alone takes $(1-p)$ of the original
time, so the speedup can never reach $1/(1-p)$.
:::
:::

:::exercise [easy] The MSI state machine
Write `msi(state, event)` returning `(new_state, action)` for one cache's copy of a line under MSI.
`state` is `"M"`, `"S"` or `"I"`. Events are the cache's own `"PrRd"` and `"PrWr"`, and the snooped
`"BusRd"` and `"BusRdX"` (treat a snooped `"BusUpgr"` like `"BusRdX"`). `action` is the bus
transaction the cache issues (`"BusRd"`, `"BusRdX"`, `"BusUpgr"`), `"Flush"` when it must supply
dirty data, or `None`.

```python starter
def msi(state, event):
    pass
```

```python tests
assert msi("I", "PrRd") == ("S", "BusRd")
assert msi("I", "PrWr") == ("M", "BusRdX")
assert msi("S", "PrWr") == ("M", "BusUpgr")
assert msi("S", "PrRd") == ("S", None)
assert msi("M", "PrRd") == ("M", None) and msi("M", "PrWr") == ("M", None)
assert msi("M", "BusRd") == ("S", "Flush")
assert msi("M", "BusRdX") == ("I", "Flush")
assert msi("S", "BusRdX") == ("I", None) and msi("S", "BusUpgr") == ("I", None)
assert msi("S", "BusRd") == ("S", None)
assert msi("I", "BusRd") == ("I", None) and msi("I", "BusRdX") == ("I", None)
```

:::solution
```python
def msi(state, event):
    if event == "BusUpgr":
        event = "BusRdX"
    table = {
        ("I", "PrRd"): ("S", "BusRd"),   ("I", "PrWr"): ("M", "BusRdX"),
        ("S", "PrRd"): ("S", None),      ("S", "PrWr"): ("M", "BusUpgr"),
        ("M", "PrRd"): ("M", None),      ("M", "PrWr"): ("M", None),
        ("M", "BusRd"): ("S", "Flush"),  ("M", "BusRdX"): ("I", "Flush"),
        ("S", "BusRd"): ("S", None),     ("S", "BusRdX"): ("I", None),
        ("I", "BusRd"): ("I", None),     ("I", "BusRdX"): ("I", None),
    }
    return table[(state, event)]
```
A table is the natural representation: real protocol controllers are specified, verified and often
generated from exactly such tables. Every row preserves SWMR: the only way into M issues a request
that drives every other copy to I, and an M copy that sees any request gives up exclusivity and
supplies its dirty data. (Real protocols also have many **transient states** for requests that are
in flight; they are where most protocol bugs live.)
:::
:::

:::exercise [medium] Find the false sharing
Each thread's writes are given as a dictionary `{thread_id: [addresses written]}`. Write
`false_sharing(writes, line=64)` returning a sorted list of the cache-line numbers that are written by
at least two different threads *at different addresses only* (no address in that line is written by
more than one thread). Lines where two threads write the same address are true sharing and are not
reported.

```python starter
def false_sharing(writes, line=64):
    pass
```

```python tests
assert false_sharing({0: [0], 1: [8]}) == [0]
assert false_sharing({0: [0], 1: [64]}) == []
assert false_sharing({0: [0], 1: [0]}) == [], "same address: true sharing"
assert false_sharing({0: [0, 128], 1: [8, 136], 2: [200]}) == [0, 2]
assert false_sharing({0: [0, 8], 1: [16], 2: [8]}) == [], "address 8 is truly shared"
assert false_sharing({0: [0], 1: [40]}, line=32) == []
assert false_sharing({t: [t * 4] for t in range(16)}) == [0]
```

:::solution
```python
def false_sharing(writes, line=64):
    writers_of_addr, threads_of_line = {}, {}
    for t, addrs in writes.items():
        for a in addrs:
            writers_of_addr.setdefault(a, set()).add(t)
            threads_of_line.setdefault(a // line, set()).add(t)
    result = []
    for l, threads in threads_of_line.items():
        if len(threads) < 2:
            continue
        shared_addr = any(len(ts) > 1 for a, ts in writers_of_addr.items() if a // line == l)
        if not shared_addr:
            result.append(l)
    return sorted(result)
```
Tools like Intel VTune and Linux's `perf c2c` ("cache-to-cache") do exactly this from hardware event
samples: they find lines that bounce between cores (HITM events: hits on a line modified in another
cache) and then split them into offsets touched by each thread. The last test is the classic bug: an
array of 16 per-thread `int` counters, all in one line.
:::
:::

:::exercise [medium] Spin locks and bus traffic
Using the `Snoop` simulator from the lesson (in the starter), write `spin_trace(k, rounds, kind)`
returning a trace for this scenario: core 0 acquires the lock (a write to address 0), then for each of
`rounds` rounds, each waiting core `1..k` in order makes one attempt, and finally core 0 releases the
lock (a write to address 0). For `kind == "TAS"` an attempt is an atomic exchange, modelled as a write
`(core, "W", 0)`. For `"TTAS"` an attempt is a read `(core, "R", 0)` (the lock is seen held, so no
exchange follows). Then write `traffic(k, rounds, kind)` that runs the trace through `Snoop(k + 1,
"MESI")` and returns the number of bus transactions.

```python starter
from collections import Counter

class Snoop:
    def __init__(self, ncores, protocol="MSI", line=64):
        self.n, self.proto, self.line = ncores, protocol, line
        self.state = [dict() for _ in range(ncores)]
        self.stats = Counter()
    def st(self, core, l):
        return self.state[core].get(l, "I")
    def access(self, c, op, addr):
        l = addr // self.line
        s = self.st(c, l)
        others = [o for o in range(self.n) if o != c and self.st(o, l) != "I"]
        if op == "R":
            if s != "I":
                self.stats["hits"] += 1
                return "hit"
            self.stats["BusRd"] += 1
            for o in others:
                if self.st(o, l) == "M":
                    self.stats["Flush"] += 1
                self.state[o][l] = "S"
            self.state[c][l] = "E" if self.proto == "MESI" and not others else "S"
            return "BusRd"
        if s in ("M", "E"):
            self.state[c][l] = "M"
            self.stats["hits"] += 1
            return "hit"
        kind = "BusUpgr" if s == "S" else "BusRdX"
        self.stats[kind] += 1
        for o in others:
            if self.st(o, l) == "M":
                self.stats["Flush"] += 1
            del self.state[o][l]
            self.stats["invalidations"] += 1
        self.state[c][l] = "M"
        return kind
    def bus_transactions(self):
        return self.stats["BusRd"] + self.stats["BusRdX"] + self.stats["BusUpgr"]

def spin_trace(k, rounds, kind):
    pass

def traffic(k, rounds, kind):
    pass
```

```python tests
assert spin_trace(2, 1, "TAS") == [(0, "W", 0), (1, "W", 0), (2, "W", 0), (0, "W", 0)]
assert spin_trace(1, 2, "TTAS") == [(0, "W", 0), (1, "R", 0), (1, "R", 0), (0, "W", 0)]
assert traffic(4, 100, "TAS") == 1 + 400 + 1
assert traffic(4, 100, "TTAS") == 1 + 4 + 1
assert traffic(8, 1000, "TAS") > 100 * traffic(8, 1000, "TTAS")
```

:::solution
```python
from collections import Counter

class Snoop:
    def __init__(self, ncores, protocol="MSI", line=64):
        self.n, self.proto, self.line = ncores, protocol, line
        self.state = [dict() for _ in range(ncores)]
        self.stats = Counter()
    def st(self, core, l):
        return self.state[core].get(l, "I")
    def access(self, c, op, addr):
        l = addr // self.line
        s = self.st(c, l)
        others = [o for o in range(self.n) if o != c and self.st(o, l) != "I"]
        if op == "R":
            if s != "I":
                self.stats["hits"] += 1
                return "hit"
            self.stats["BusRd"] += 1
            for o in others:
                if self.st(o, l) == "M":
                    self.stats["Flush"] += 1
                self.state[o][l] = "S"
            self.state[c][l] = "E" if self.proto == "MESI" and not others else "S"
            return "BusRd"
        if s in ("M", "E"):
            self.state[c][l] = "M"
            self.stats["hits"] += 1
            return "hit"
        kind = "BusUpgr" if s == "S" else "BusRdX"
        self.stats[kind] += 1
        for o in others:
            if self.st(o, l) == "M":
                self.stats["Flush"] += 1
            del self.state[o][l]
            self.stats["invalidations"] += 1
        self.state[c][l] = "M"
        return kind
    def bus_transactions(self):
        return self.stats["BusRd"] + self.stats["BusRdX"] + self.stats["BusUpgr"]

def spin_trace(k, rounds, kind):
    op = "W" if kind == "TAS" else "R"
    tr = [(0, "W", 0)]                                 # acquire
    for _ in range(rounds):
        tr += [(c, op, 0) for c in range(1, k + 1)]    # every waiter tries once
    tr.append((0, "W", 0))                             # release
    return tr

def traffic(k, rounds, kind):
    sim = Snoop(k + 1, "MESI")
    for c, op, a in spin_trace(k, rounds, kind):
        sim.access(c, op, a)
    return sim.bus_transactions()
```
With TAS, every attempt is a write by a different core from the last one, so every attempt is a BusRdX
that steals the line: $k \times$ rounds transactions, plus the acquire and the release. With TTAS,
each waiter misses once (BusRd) and then spins on its own Shared copy for free; the release is one
transaction (a BusRdX, because the waiters' reads took core 0's copy from M to S and the release must
invalidate them all). The real cost of TAS is even worse than the count: every transaction also
delays the lock holder's own memory accesses, so the critical section itself runs slower.
:::
:::

:::exercise [hard] A directory protocol
Implement a full-map directory for MSI with this message accounting. The directory entry of a line is
`(state, sharers)`, state `"U"` (uncached), `"S"` or `"M"`, with `sharers` a set of cores (for `"M"`, the
single owner). For an access by core `c`:

* **Read**: if `c` is in `sharers` (state S or M): 0 messages. If state U or S: 2 messages
  (request, data); add `c`, state S. If state M with owner `o`: 4 messages (request, forward to owner,
  data to requester, copy to home); state S with sharers `{o, c}`.
* **Write**: if state M and owner `c`: 0. If state U: 2 messages; state M, owner `c`. If state S:
  $2 + 2k$ messages where $k$ is the number of sharers other than `c` (request, grant with data, an
  invalidation and an acknowledgement per other sharer); state M, owner `c`. If state M with owner
  `o != c`: 4 messages (request, forward, data to requester, acknowledgement to home); owner `c`.

Write `class Directory` with `access(core, op, addr)` returning the messages for that access, and a
`total` attribute, with 64-byte lines.

```python starter
class Directory:
    def __init__(self, line=64):
        pass

    def access(self, core, op, addr):
        pass
```

```python tests
d = Directory()
assert sum(d.access(c, "R", 0x40) for c in range(1, 9)) == 16
assert d.access(0, "W", 0x40) == 18
assert d.access(3, "R", 0x48) == 4, "same line, modified by core 0"
assert d.total == 38
assert d.access(3, "R", 0x40) == 0 and d.access(0, "R", 0x40) == 0
assert d.access(0, "W", 0x40) == 4, "one other sharer: 2 + 2*1"
assert d.access(0, "W", 0x44) == 0
assert d.access(5, "W", 0x40) == 4
e = Directory()
assert e.access(2, "W", 0) == 2 and e.access(2, "R", 0) == 0 and e.access(2, "W", 0) == 0
assert e.access(1, "R", 4096) == 2 and e.access(1, "W", 4096) == 2, "upgrade with no other sharers"
```

:::hint
Keep a dictionary from line number to `[state, set_of_cores]`, defaulting to `["U", set()]`. Handle the
read and write cases in the order listed; for the S-state write, count the sharers other than `c`
before replacing the set with `{c}`.
:::

:::solution
```python
class Directory:
    def __init__(self, line=64):
        self.line, self.dir, self.total = line, {}, 0

    def access(self, core, op, addr):
        entry = self.dir.setdefault(addr // self.line, ["U", set()])
        state, sharers = entry
        if op == "R":
            if core in sharers:
                msgs = 0                                  # hit in S or M
            elif state in ("U", "S"):
                msgs = 2
                entry[0], entry[1] = "S", sharers | {core}
            else:                                         # M, owned by someone else
                msgs = 4
                entry[0], entry[1] = "S", sharers | {core}
        else:
            if state == "M" and core in sharers:
                msgs = 0
            elif state == "U":
                msgs = 2
            elif state == "S":
                msgs = 2 + 2 * len(sharers - {core})      # invalidate and collect acks
            else:
                msgs = 4                                  # take it from the owner
            entry[0], entry[1] = "M", {core}
        self.total += msgs
        return msgs
```
The first four tests reproduce the worked example: 38 messages where a snooping bus would interrupt
every core on every miss. Notice the $2 + 2k$ term: writes to widely shared data are expensive even
with a directory, which is why software keeps frequently written data private and shares mostly
read-only data. Real directory protocols have many more cases (evictions, races between requests,
transient states, negative acknowledgements); the textbook *A Primer on Memory Consistency and Cache
Coherence* by Nagarajan, Sorin, Hill and Wood walks through them table by table.
:::
:::

:::exercise [hard] MSI against MESI on real-looking traffic
Write `compare(trace, ncores)` that runs a trace through both protocols (the lesson's `Snoop`, in the
starter) and returns a dictionary `{"MSI": n1, "MESI": n2}` of bus transactions. Then write
`private_trace(ncores, n)` in which each core does `n` read-then-write pairs to its own line (core `c`
uses addresses `c * 64`), interleaved round-robin, and `shared_trace(ncores, n)` in which, `n` times,
core 0 writes address 0 and then every other core reads it. Explain from the results when the E
state helps.

```python starter
from collections import Counter

class Snoop:
    def __init__(self, ncores, protocol="MSI", line=64):
        self.n, self.proto, self.line = ncores, protocol, line
        self.state = [dict() for _ in range(ncores)]
        self.stats = Counter()
    def st(self, core, l):
        return self.state[core].get(l, "I")
    def access(self, c, op, addr):
        l = addr // self.line
        s = self.st(c, l)
        others = [o for o in range(self.n) if o != c and self.st(o, l) != "I"]
        if op == "R":
            if s != "I":
                self.stats["hits"] += 1
                return "hit"
            self.stats["BusRd"] += 1
            for o in others:
                if self.st(o, l) == "M":
                    self.stats["Flush"] += 1
                self.state[o][l] = "S"
            self.state[c][l] = "E" if self.proto == "MESI" and not others else "S"
            return "BusRd"
        if s in ("M", "E"):
            self.state[c][l] = "M"
            self.stats["hits"] += 1
            return "hit"
        kind = "BusUpgr" if s == "S" else "BusRdX"
        self.stats[kind] += 1
        for o in others:
            if self.st(o, l) == "M":
                self.stats["Flush"] += 1
            del self.state[o][l]
            self.stats["invalidations"] += 1
        self.state[c][l] = "M"
        return kind
    def bus_transactions(self):
        return self.stats["BusRd"] + self.stats["BusRdX"] + self.stats["BusUpgr"]

def compare(trace, ncores):
    pass

def private_trace(ncores, n):
    pass

def shared_trace(ncores, n):
    pass
```

```python tests
p = private_trace(4, 3)
assert p[:4] == [(0, "R", 0), (0, "W", 0), (1, "R", 64), (1, "W", 64)]
assert len(p) == 4 * 3 * 2
assert compare(p, 4) == {"MSI": 8, "MESI": 4}
s = shared_trace(3, 2)
assert s == [(0, "W", 0), (1, "R", 0), (2, "R", 0), (0, "W", 0), (1, "R", 0), (2, "R", 0)]
r = compare(shared_trace(4, 50), 4)
assert r["MSI"] == r["MESI"] == 50 * 4, r
```

:::solution
```python
from collections import Counter

class Snoop:
    def __init__(self, ncores, protocol="MSI", line=64):
        self.n, self.proto, self.line = ncores, protocol, line
        self.state = [dict() for _ in range(ncores)]
        self.stats = Counter()
    def st(self, core, l):
        return self.state[core].get(l, "I")
    def access(self, c, op, addr):
        l = addr // self.line
        s = self.st(c, l)
        others = [o for o in range(self.n) if o != c and self.st(o, l) != "I"]
        if op == "R":
            if s != "I":
                self.stats["hits"] += 1
                return "hit"
            self.stats["BusRd"] += 1
            for o in others:
                if self.st(o, l) == "M":
                    self.stats["Flush"] += 1
                self.state[o][l] = "S"
            self.state[c][l] = "E" if self.proto == "MESI" and not others else "S"
            return "BusRd"
        if s in ("M", "E"):
            self.state[c][l] = "M"
            self.stats["hits"] += 1
            return "hit"
        kind = "BusUpgr" if s == "S" else "BusRdX"
        self.stats[kind] += 1
        for o in others:
            if self.st(o, l) == "M":
                self.stats["Flush"] += 1
            del self.state[o][l]
            self.stats["invalidations"] += 1
        self.state[c][l] = "M"
        return kind
    def bus_transactions(self):
        return self.stats["BusRd"] + self.stats["BusRdX"] + self.stats["BusUpgr"]

def compare(trace, ncores):
    out = {}
    for proto in ("MSI", "MESI"):
        sim = Snoop(ncores, proto)
        for c, op, a in trace:
            sim.access(c, op, a)
        out[proto] = sim.bus_transactions()
    return out

def private_trace(ncores, n):
    tr = []
    for _ in range(n):
        for c in range(ncores):
            tr += [(c, "R", c * 64), (c, "W", c * 64)]
    return tr

def shared_trace(ncores, n):
    tr = []
    for _ in range(n):
        tr.append((0, "W", 0))
        tr += [(c, "R", 0) for c in range(1, ncores)]
    return tr
```
On private data MESI halves the traffic: each core's first read finds no other copy and enters E, so
its write needs no upgrade, while MSI pays a BusRd and a BusUpgr per core. On producer-consumer data
the E state never appears, because whenever the producer writes, the consumers hold copies, and both
protocols pay one transaction per write plus one per consumer read: $n \times$ `ncores`. The E state
optimises the common case of unshared data; it does nothing for real communication, whose cost only
software (batching, fewer shared writes) can reduce.
:::
:::

:::summary
- The end of Dennard scaling made chips **multicore**; **Amdahl's law** $S = 1/((1-p) + p/n)$ bounds the speedup by the serial fraction, before counting communication costs.
- Private write-back caches can hold different values for one address; a **coherence protocol** maintains the **single-writer, multiple-reader** invariant, giving write propagation and serialisation per location.
- **MSI** snooping: reads move a line to S, writes need M, and every move to M invalidates other copies; dirty owners **flush** on snooped requests. **MESI** adds **E** so private data needs no upgrade; MOESI and MESIF add owned and forwarding states.
- **Coherence misses** come from **true sharing** and **false sharing**; pad per-thread data to the line size.
- **Directories** track sharers at a home node and replace broadcasts with point-to-point messages ($2 + 2k$ for a write to a line with $k$ other sharers), scaling to many cores at the cost of storage and extra hops (NUMA).
- Atomic read-modify-write operations need the line in M; spin with reads (**TTAS**) or queue locks, not with atomics.
:::
