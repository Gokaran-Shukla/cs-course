---
title: "Out-of-order execution"
minutes: 120
objectives:
  - "Describe Tomasulo's algorithm: reservation stations, tags, the common data bus and the register status table"
  - "Trace instructions through issue, execute, write-back and commit with a cycle-level model"
  - "Explain how a reorder buffer gives precise exceptions and recovery from mispredictions"
  - "Explain physical-register renaming with a free list, and load/store queues with store-to-load forwarding"
  - "Relate window size to latency hiding and memory-level parallelism with Little's law"
---

In 1967 IBM shipped the floating-point unit of the System/360 Model 91, a machine built for
scientific computing at places like NASA. It had only four floating-point registers, and its
divider took dozens of cycles. A simple pipeline would have spent most of its time stalled behind
that divider. Robert Tomasulo designed a scheme that let later, independent instructions run while
the divide was still grinding, renamed registers on the fly so that the tiny register file did not
serialise everything, and passed results directly from the unit that made them to every
instruction waiting for them. Half a century later, the core in your phone uses a direct
descendant of his algorithm to keep several hundred instructions in flight. This lesson builds that
machine, one cycle at a time, in Python.

## The problem: a stall blocks everything behind it

Lesson 1 showed that an in-order core loses most of its potential when one instruction waits for a
long-latency operand: every instruction behind it waits too, even those with nothing to do with it.

```text
fdiv.d f0, f2, f4      # 20 cycles
fadd.d f10, f0, f8     # must wait for f0
fsub.d f12, f8, f14    # independent, but stuck behind the fadd in an in-order pipeline
```

**Dynamic scheduling** lets the hardware run instructions in an order determined by when their
operands become available (**dataflow order**) rather than strictly program order. It needs three
things:

1. a place where decoded instructions can **wait** for their operands without blocking the others;
2. a way to **wake up** waiting instructions when the values they need are produced;
3. a way to avoid **WAR** and **WAW** hazards, since instructions now finish in any order.

Tomasulo's algorithm provides all three. A fourth requirement, that the program must still *appear*
to execute in order when something goes wrong (an exception, a mispredicted branch), was added two
decades later with the reorder buffer.

## Tomasulo's algorithm

The algorithm has four kinds of structure.

* **Reservation stations** (**RS**): a few slots in front of each kind of functional unit. A
  decoded instruction waits in an RS until all its operands are available, then starts executing.
* **Tags**: each source operand in an RS holds either its **value** or a **tag** naming the RS (in
  modern versions, the reorder buffer entry) that will produce it.
* **The register status table**: for each architectural register, the tag of the most recent
  in-flight instruction that will write it, or "none" if the register file holds the latest value.
  This *is* the register alias table of lesson 1: renaming happens here.
* **The common data bus** (**CDB**): when an instruction finishes, it broadcasts its tag and result
  on the bus. Every RS operand waiting for that tag captures the value; so does the register file
  (or the reorder buffer).

Each instruction goes through these steps:

1. **Issue.** Take the next instruction in program order. If an RS of the right kind is free, put it
   there. For each source register, look up the register status table: if no instruction is pending
   on it, copy the value from the register file; otherwise copy the *tag*. Then set the register
   status of the destination to this instruction's tag. (If no RS is free, issue stalls: a
   **structural** stall, the only one left.)
2. **Execute.** When all operands are values, start the functional unit.
3. **Write result.** Broadcast tag and value on the CDB. Waiting RS entries capture it; the RS is
   freed.

Why are WAR and WAW gone? Consider `fdiv.d f10, f0, f6` followed later by `fadd.d f6, f8, f2`.
The divide copied either the *value* of `f6` or the *tag* of its producer into its RS when it
issued. When the `fadd` later writes a new `f6`, the divide does not care: it never reads the
register file again. That is WAR solved. And because the register status table always points at
the *latest* writer, a slow older write can never overwrite a younger one in the eyes of later
readers: WAW solved. The tags play the role of physical register names.

## Adding the reorder buffer: commit in order

Tomasulo's original design wrote results to the register file as soon as they were ready, out of
program order. Suppose a load near the end of a long-running divide causes a page fault. The
operating system must see a **precise exception**: every instruction before the faulting one has
completed, and none after it has changed anything. Out-of-order write-back breaks that. So does
speculation past a branch (lesson 3): results from a wrong path must never reach the registers.

The fix is the **reorder buffer** (**ROB**), a circular queue with one entry per in-flight
instruction, in program order. Results go into the instruction's ROB entry, not the register file.
A fourth step is added:

4. **Commit** (also called **retire** or **graduate**). When the instruction at the *head* of the
   ROB has its result, copy the result to the register file (or, for a store, write memory) and
   free the entry. Commit is strictly in program order.

If the head instruction raised an exception, or was a mispredicted branch, the processor **flushes**
every younger entry: they never commit, so the architectural state is exactly as if execution had
stopped at that instruction. The tags are now ROB entry numbers. The machine looks like this:

```text
             in order                 out of order                   in order
  fetch -> decode -> rename/issue -> [ RS ] -> FU -> CDB --+--> ROB (head) -> commit -> registers
                          |              ^                 |      ^                    and memory
                          +-- ROB entry  +-- wake up <-----+      | results wait here
                              allocated       (tags)                until they reach the head
```

The model below follows these rules for every instruction, with one CDB, one reservation-station
group per kind of unit, a ROB of fixed size, and one instruction issued and committed per cycle.
Each functional unit is pipelined. Timing conventions: an instruction issued in cycle $I$ can start
executing in cycle $I + 1$ at the earliest; a result broadcast in cycle $W$ can be used by a waiting
instruction from cycle $W + 1$; the instruction commits in cycle $W + 1$ at the earliest, after every
older instruction. When several instructions want the CDB in the same cycle, the oldest wins.

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}
CLASS = {"int": "int", "branch": "int", "load": "mem", "store": "mem",
         "fadd": "fadd", "fmul": "fmul", "fdiv": "fmul"}     # mul and div share stations

def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op in LOADS:              kind, dst, srcs = "load", t[1], [t[3]]
    elif op in STORES:           kind, dst, srcs = "store", None, [t[1], t[3]]
    elif op.startswith("b"):     kind, dst, srcs = "branch", None, t[1:3]
    elif op.startswith(("fadd", "fsub")): kind, dst, srcs = "fadd", t[1], t[2:4]
    elif op.startswith("fmul"):  kind, dst, srcs = "fmul", t[1], t[2:4]
    elif op.startswith("fdiv"):  kind, dst, srcs = "fdiv", t[1], t[2:4]
    elif op.endswith("i"):       kind, dst, srcs = "int", t[1], [t[2]]
    else:                        kind, dst, srcs = "int", t[1], t[2:4]
    return kind, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def tomasulo(trace, rob_size=8, rs_per_class=2, width=1, cdbs=1, miss=100):
    """Cycle of Issue, Execute start-End, Write (CDB) and Commit for every instruction.
    Program-order processing is exact because every arbitration favours older instructions."""
    rows, last_writer, cdb_use = [], {}, {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        cls = CLASS[kind]
        # 1. issue: in order, `width` per cycle, needs a free ROB entry and a free RS
        t = rows[-1]["I"] if rows else 0
        if i >= width:
            t = max(t, rows[i - width]["I"] + 1)
        if i >= rob_size:
            t = max(t, rows[i - rob_size]["C"] + 1)          # entry freed at commit
        while sum(1 for r in rows if r["cls"] == cls and r["I"] <= t <= r["W"]) >= rs_per_class:
            t += 1                                           # RS freed after its write
        # 2. execute: once every operand has been broadcast (renaming via last_writer)
        x, waits = t + 1, []
        for s in srcs:
            if s in last_writer:
                p = last_writer[s]
                waits.append(p)
                x = max(x, rows[p]["W"] + 1)
        e = x + (miss if "miss" in ins else LAT[kind]) - 1
        # 3. write: `cdbs` broadcasts per cycle, oldest first (stores and branches skip it)
        w = e + 1
        if dst:
            while cdb_use.get(w, 0) >= cdbs:
                w += 1
            cdb_use[w] = cdb_use.get(w, 0) + 1
        # 4. commit: in program order, `width` per cycle, after the write
        c = max(w + 1, rows[-1]["C"] if rows else 0)
        if i >= width:
            c = max(c, rows[i - width]["C"] + 1)
        rows.append(dict(ins=ins, cls=cls, dst=dst, waits=waits, I=t, X=x, E=e, W=w, C=c))
        if dst:
            last_writer[dst] = i
    return rows

def table(rows):
    print(f"{'#':>2} {'instruction':22}{'issue':>6}{'execute':>10}{'write':>6}{'commit':>7}")
    for k, r in enumerate(rows):
        print(f"{k:2} {r['ins']:22}{r['I']:6}{r['X']:6}-{r['E']:<3}{r['W']:6}{r['C']:7}")

code = ["fld f6, 32(x2)",
        "fld f2, 44(x3)",
        "fmul.d f0, f2, f4",
        "fsub.d f8, f2, f6",
        "fdiv.d f10, f0, f6",
        "fadd.d f6, f8, f2"]
table(tomasulo(code))
```

This is the classic example from Hennessy and Patterson, translated to RISC-V. Notice:

* **Out-of-order execution.** The `fsub` (#3) starts executing in cycle 7, the same cycle as the
  older `fmul`, and the `fadd` (#5) executes in cycles 11 to 13, long before the older `fdiv` even
  starts (cycle 13).
* **WAR handled.** The `fadd` writes `f6` at cycle 14, but the `fdiv` that reads `f6` has not
  started yet. No problem: the `fdiv` captured the old `f6` from the first load's broadcast in
  cycle 5.
* **In-order commit.** The `fadd` has its result at cycle 14 but commits only at cycle 35, right
  after the `fdiv`. Until then its result lives in the ROB, invisible to the architectural state.

:::example A look inside the machine
**Problem.** Show the contents of the ROB, the reservation stations and the register status table at
the end of cycle 4 and at the end of cycle 14 for the code above, and explain every tag.

**Plan.** An instruction is in the ROB from its issue cycle to its commit cycle, and in its RS from
issue until it writes. A source operand shows a tag `#p` while its producer `p` has not yet
broadcast; after that it holds a value. The register status of a register is the latest issued,
uncommitted writer.

**Solve.**

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}
CLASS = {"int": "int", "branch": "int", "load": "mem", "store": "mem",
         "fadd": "fadd", "fmul": "fmul", "fdiv": "fmul"}

def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op in LOADS:              kind, dst, srcs = "load", t[1], [t[3]]
    elif op in STORES:           kind, dst, srcs = "store", None, [t[1], t[3]]
    elif op.startswith("b"):     kind, dst, srcs = "branch", None, t[1:3]
    elif op.startswith(("fadd", "fsub")): kind, dst, srcs = "fadd", t[1], t[2:4]
    elif op.startswith("fmul"):  kind, dst, srcs = "fmul", t[1], t[2:4]
    elif op.startswith("fdiv"):  kind, dst, srcs = "fdiv", t[1], t[2:4]
    elif op.endswith("i"):       kind, dst, srcs = "int", t[1], [t[2]]
    else:                        kind, dst, srcs = "int", t[1], t[2:4]
    return kind, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def tomasulo(trace, rob_size=8, rs_per_class=2, width=1, cdbs=1, miss=100):
    rows, last_writer, cdb_use = [], {}, {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        cls = CLASS[kind]
        t = rows[-1]["I"] if rows else 0
        if i >= width:
            t = max(t, rows[i - width]["I"] + 1)
        if i >= rob_size:
            t = max(t, rows[i - rob_size]["C"] + 1)
        while sum(1 for r in rows if r["cls"] == cls and r["I"] <= t <= r["W"]) >= rs_per_class:
            t += 1
        x, waits = t + 1, []
        for s in srcs:
            if s in last_writer:
                p = last_writer[s]
                waits.append(p)
                x = max(x, rows[p]["W"] + 1)
        e = x + (miss if "miss" in ins else LAT[kind]) - 1
        w = e + 1
        if dst:
            while cdb_use.get(w, 0) >= cdbs:
                w += 1
            cdb_use[w] = cdb_use.get(w, 0) + 1
        c = max(w + 1, rows[-1]["C"] if rows else 0)
        if i >= width:
            c = max(c, rows[i - width]["C"] + 1)
        rows.append(dict(ins=ins, cls=cls, dst=dst, waits=waits, I=t, X=x, E=e, W=w, C=c))
        if dst:
            last_writer[dst] = i
    return rows

def snapshot(rows, c):
    print(f"--- end of cycle {c} ---")
    print("ROB, oldest first:")
    for k, r in enumerate(rows):
        if r["I"] <= c <= r["C"]:
            if c < r["X"]:    state = "waiting for operands"
            elif c <= r["E"]: state = "executing"
            elif c < r["W"]:  state = "finished, waiting for the CDB"
            elif c < r["C"]:  state = "result in ROB, waiting to commit"
            else:             state = "committing"
            print(f"  #{k} {r['ins']:20} {state}")
    print("Reservation stations (each operand: a value, or the tag #p of its producer):")
    for k, r in enumerate(rows):
        if r["I"] <= c <= r["W"]:
            ops = []
            for s in parse(r["ins"])[2]:
                p = next((p for p in r["waits"] if rows[p]["dst"] == s), None)
                ops.append(f"{s}=#{p}" if p is not None and rows[p]["W"] > c else f"{s}=value")
            print(f"  #{k} {r['cls']:5} " + ", ".join(ops))
    status = {r["dst"]: f"#{k}" for k, r in enumerate(rows)
              if r["dst"] and r["I"] <= c < r["C"]}
    print("Register status:", status, "\n")

code = ["fld f6, 32(x2)", "fld f2, 44(x3)", "fmul.d f0, f2, f4", "fsub.d f8, f2, f6",
        "fdiv.d f10, f0, f6", "fadd.d f6, f8, f2"]
rows = tomasulo(code)
snapshot(rows, 4)
snapshot(rows, 14)
```

1. **Cycle 4.** Both loads are executing. The `fmul` waits for `f2` (tag `#1`, the second load) but
   already holds the value of `f4`, which no in-flight instruction writes. The `fsub` waits for two
   tags, `#1` and `#0`. The `fdiv` waits for `#2` (the multiply) and `#0`. The register status table
   says where the next reader of each register must look: `f6` comes from `#0`, `f2` from `#1`, and
   so on. Registers that are not listed (`f4`, `x2`) are read from the register file.
2. **Cycle 14.** The `fsub` is committing, its result going into `f8` at last. The `fdiv` has all
   its values and is executing. The `fadd` finished and broadcast its result this very cycle; it
   sits in the ROB. The register status table now maps `f6` to `#5`: a new reader of `f6` must
   wait for the `fadd`, *not* the first load, even though the first load's value is the one the
   `fdiv` uses.

**Check.** The two views of `f6` at cycle 14 (the `fdiv` holding the old value, the status table
pointing at the new producer) are renaming at work: two versions of `f6` exist at the same time,
and every instruction sees the one that program order gives it.
:::

## Physical registers, free lists and recovery

Holding results in ROB entries and copying them to the register file at commit was the design of
the Pentium Pro and its successors for many years. Most modern cores (the MIPS R10000 pioneered it;
recent Intel, AMD, Apple and Arm cores all use it) instead keep **one large physical register
file** that holds both committed and in-flight values:

* The **RAT** maps each architectural register to a physical register.
* A **free list** holds the physical registers not currently in use.
* Renaming a destination takes a register from the free list and updates the RAT. The ROB entry
  records the architectural register and the *previous* physical register it was mapped to.
* At **commit**, that previous physical register is returned to the free list: no instruction
  issued after this one can need it, because they all see the new mapping, and every older reader
  has already committed.
* On a **flush** (exception or misprediction), walk the ROB from youngest to oldest, putting each
  previous mapping back in the RAT and returning each newly allocated register to the free list.
  Faster designs take a **checkpoint** of the RAT at every branch and restore it in one cycle.

Values are written once into a physical register and never move, which saves energy. The ROB then
holds only bookkeeping: register numbers, exception flags, the PC. A typical recent core has around
300 physical integer registers and a ROB of 300 to 600 entries. One exercise below asks you to build
this rename unit, including recovery.

## Memory: the load/store queue

Registers are easy to rename because their names are in the instruction. Memory addresses are only
known after the address calculation executes. Two instructions `sd x5, 0(x10)` and
`ld x6, 8(x11)` are dependent if and only if `x10 = x11 + 8` at run time. Out-of-order cores keep
memory instructions in a **load/store queue** (LSQ), in program order, alongside the ROB:

* **Stores** never write memory early. A store computes its address and data, waits in the
  **store queue**, and writes the cache only at commit, so a flush can simply discard it.
* **Loads** may execute out of order. A load compares its address with every *older* store still in
  the store queue. If the youngest older store to the same address has its data, the load takes it
  directly: **store-to-load forwarding**. If no older store matches, it reads the cache.
* The hard case: an older store whose address is **not yet known**. A conservative core makes the
  load wait. An aggressive core lets it go (**speculative memory disambiguation**), and when the
  store's address finally arrives it checks for loads that went too early to the same address; if
  it finds one, it flushes from that load onwards and replays. A **memory dependence predictor**
  (such as the **store sets** of Chrysos and Emer, 1998) learns which loads have collided with which
  stores before and makes only those wait.

:::note Why stores wait for commit
A store that wrote memory before commit could not be undone after a misprediction, and other cores
(lesson 4) could see a value that the program never really wrote. The store queue is therefore also
the reason a core can read its own recent writes before other cores see them, which is the root of
the TSO memory model in lesson 5.
:::

## How big a window? Latency hiding and memory-level parallelism

What does a ROB of 512 entries buy? When a load misses all the caches, it waits for DRAM, perhaps
100 to 300 cycles. While it waits, the core keeps issuing younger instructions until the ROB fills.
If some of those younger instructions are *other* loads that miss, their misses overlap with the
first one. This overlap of cache misses is called **memory-level parallelism** (**MLP**), and it is
often worth more than all the ILP among arithmetic instructions.

**Little's law** relates the three quantities: to sustain a throughput of $X$ instructions per cycle
while each spends $L$ cycles in the window, the window must hold

$$ N = X \times L $$

instructions. To keep issuing 4 instructions per cycle across a 100-cycle miss, the ROB needs about
400 entries. That is why ROB sizes have grown steadily: about 40 entries in the Pentium Pro, 192 in
Haswell, 512 in Golden Cove, and over 600 reported for Apple's M1 performance cores.

:::example Overlapping cache misses
**Problem.** A loop body has a load that misses (100 cycles) followed by 49 independent integer
instructions. The loop runs 8 times; the misses are to different lines and do not depend on each
other. On a 4-wide core (4 CDBs, 4 commits per cycle, plenty of reservation stations), how does the
running time depend on the ROB size?

**Plan.** Run the trace through the model for ROB sizes from 16 to 512. Predict first: with a small
ROB, the core can only reach the next miss after the current one commits, so misses happen one
after another, about $8 \times 100$ cycles. With a ROB large enough to hold several iterations (each
50 instructions), several misses are in flight at once.

**Solve.**

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}
CLASS = {"int": "int", "branch": "int", "load": "mem", "store": "mem",
         "fadd": "fadd", "fmul": "fmul", "fdiv": "fmul"}

def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op in LOADS:              kind, dst, srcs = "load", t[1], [t[3]]
    elif op in STORES:           kind, dst, srcs = "store", None, [t[1], t[3]]
    elif op.startswith("b"):     kind, dst, srcs = "branch", None, t[1:3]
    elif op.startswith(("fadd", "fsub")): kind, dst, srcs = "fadd", t[1], t[2:4]
    elif op.startswith("fmul"):  kind, dst, srcs = "fmul", t[1], t[2:4]
    elif op.startswith("fdiv"):  kind, dst, srcs = "fdiv", t[1], t[2:4]
    elif op.endswith("i"):       kind, dst, srcs = "int", t[1], [t[2]]
    else:                        kind, dst, srcs = "int", t[1], t[2:4]
    return kind, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def tomasulo(trace, rob_size=8, rs_per_class=2, width=1, cdbs=1, miss=100):
    rows, last_writer, cdb_use = [], {}, {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        cls = CLASS[kind]
        t = rows[-1]["I"] if rows else 0
        if i >= width:
            t = max(t, rows[i - width]["I"] + 1)
        if i >= rob_size:
            t = max(t, rows[i - rob_size]["C"] + 1)
        while sum(1 for r in rows if r["cls"] == cls and r["I"] <= t <= r["W"]) >= rs_per_class:
            t += 1
        x, waits = t + 1, []
        for s in srcs:
            if s in last_writer:
                p = last_writer[s]
                waits.append(p)
                x = max(x, rows[p]["W"] + 1)
        e = x + (miss if "miss" in ins else LAT[kind]) - 1
        w = e + 1
        if dst:
            while cdb_use.get(w, 0) >= cdbs:
                w += 1
            cdb_use[w] = cdb_use.get(w, 0) + 1
        c = max(w + 1, rows[-1]["C"] if rows else 0)
        if i >= width:
            c = max(c, rows[i - width]["C"] + 1)
        rows.append(dict(ins=ins, cls=cls, dst=dst, waits=waits, I=t, X=x, E=e, W=w, C=c))
        if dst:
            last_writer[dst] = i
    return rows

trace = []
for g in range(8):
    trace.append(f"fld f{g + 1}, {64 * g}(x9)   # miss")
    trace += [f"addi x{5 + k % 20}, x{5 + k % 20}, 1" for k in range(49)]

print(" ROB   cycles   IPC   misses overlapping with the first")
for rob in (16, 32, 64, 128, 256, 512):
    rows = tomasulo(trace, rob_size=rob, rs_per_class=rob, width=4, cdbs=4)
    first_done = rows[0]["W"]
    overlap = sum(1 for r in rows[1:] if "miss" in r["ins"] and r["X"] < first_done)
    print(f"{rob:4} {rows[-1]['C']:8} {len(trace) / rows[-1]['C']:5.2f}   {overlap}")
```

1. ROB of 16 or 32: about 900 cycles, IPC under 0.5. The window fills long before the next miss is
   reached, so the eight misses are serialised.
2. ROB of 64: the window just reaches the next iteration's load, so pairs of misses overlap; the time
   halves.
3. ROB of 512: the whole trace fits; all eight misses are in flight together, and the time is about
   one miss latency plus the time to commit 400 instructions at 4 per cycle: about 200 cycles.

**Check.** Little's law agrees: to cover a 100-cycle miss at 4 instructions per cycle you need about
400 entries, and the gain flattens out between 256 and 512. Notice also that no amount of window
helps if the second load's *address* depended on the first load's value (a linked-list walk, or
**pointer chasing**): then the misses can never overlap. That is why linked data structures are so
slow on modern hardware, and why the project for this module uses pointer chasing to measure
latency.
:::

:::warning Common mistakes
1. **Thinking out-of-order means out-of-order commit.** Instructions *execute* out of order but
   *commit* in order. Architectural registers and memory are only changed at commit.
2. **Reading a source from the register file when a writer is in flight.** At issue, a source whose
   register status is busy must take the *tag* (or the ROB value if already written), never the
   stale register-file value.
3. **Freeing a physical register when its own instruction commits.** It is the *previous* mapping of
   the destination that is freed when the new writer commits; the new register is still the current
   value.
4. **Letting stores write memory before commit.** A store goes to the store queue and writes memory
   only at commit; otherwise a flush cannot undo it.
5. **Forwarding from the wrong store.** A load must forward from the *youngest older* store to its
   address, not the oldest, and must not use stores younger than itself.
6. **Expecting a big window to hide dependent misses.** MLP needs independent misses; pointer chasing
   serialises them whatever the ROB size.
:::

:::quiz Quick check
- q: "In Tomasulo's algorithm, what does a reservation-station operand hold if the instruction producing it has issued but not yet written its result?"
  options: ["The stale value from the register file", "The tag of the producing instruction (its RS or ROB entry)", "Nothing; the instruction cannot issue", "The address of the register"]
  answer: B
  solution: |
    1. At issue, the register status table says the register is being produced by an in-flight instruction.
    2. The operand therefore records that instruction's tag and waits for it on the CDB.
    3. A would read a value that is about to be replaced (a RAW error); C describes an in-order pipeline that stalls at issue; D is meaningless here.
- q: "Why does a reorder buffer make exceptions precise?"
  options: ["It executes instructions in program order", "It writes results to architectural state only at commit, in program order, so younger instructions can be discarded", "It prevents instructions from causing exceptions", "It doubles the number of registers"]
  answer: B
  solution: |
    1. A precise exception needs every older instruction completed and no younger one visible.
    2. With a ROB, younger instructions may have executed, but their results are only in the ROB; on the exception they are flushed.
    3. Execution is still out of order (A is wrong); exceptions still happen (C); register count is unrelated (D).
- q: "A load is in the load queue. The store queue holds, oldest first, `sd` to address 100 (data ready), `sd` to address 200 (data ready), `sd` to an address not yet computed. The load reads address 100. Which statements are true? Select all that apply."
  type: multi
  options: ["A conservative core makes the load wait for the third store's address", "A speculative core may forward the first store's data now, and must check later when the third store's address is known", "The load should forward from the store to address 200, because it is younger", "The load can safely read the cache directly, ignoring the stores"]
  answer: [A, B]
  solution: |
    1. The third store is older than the load and might write address 100, so the load's true value is unknown.
    2. Conservative policy: wait (A true). Speculative policy: use the youngest known match, the store to 100, and verify when the unknown address resolves (B true).
    3. C is wrong: the store to 200 is a different address. D is wrong: the cache does not yet hold the stores' data, which only reaches memory at commit.
- q: "A core issues 6 instructions per cycle, and a typical L2 miss costs 50 cycles. Roughly how many ROB entries are needed to keep issuing at full rate across one miss?"
  options: ["56", "100", "300", "3000"]
  answer: C
  solution: |
    1. Little's law: entries = throughput × latency.
    2. $6 \times 50 = 300$ instructions must be held while the missing load blocks commit.
    3. A adds instead of multiplying; B and D are off by factors of 3 and 10.
:::

## Exercises

:::exercise [easy] In-order commit
Each instruction, in program order, has the cycle `w` at which its result was written. An instruction
commits at least one cycle after its write, never before an older instruction, and at most `width`
instructions commit per cycle. Write `commit_cycles(writes, width)` returning the commit cycle of each
instruction (the same rule as the lesson's model).

```python starter
def commit_cycles(writes, width=1):
    pass
```

```python tests
assert commit_cycles([5, 6, 12, 10, 33, 14]) == [6, 7, 13, 14, 34, 35]
assert commit_cycles([1, 1, 1, 1], width=2) == [2, 2, 3, 3]
assert commit_cycles([10, 2, 3], width=4) == [11, 11, 11]
assert commit_cycles([]) == []
```

:::solution
```python
def commit_cycles(writes, width=1):
    out = []
    for i, w in enumerate(writes):
        c = w + 1
        if out:
            c = max(c, out[-1])              # never before an older instruction
        if i >= width:
            c = max(c, out[i - width] + 1)   # at most `width` in one cycle
        out.append(c)
    return out
```
The first test is the lesson's example: the `fadd` written at 14 commits at 35, behind the divide.
The `width` rule says the instruction `width` places earlier must have committed in an earlier cycle,
which allows exactly `width` commits per cycle.
:::
:::

:::exercise [easy] Sizing the window
Write `window_needed(ipc, latency)` returning the number of in-flight instructions needed to sustain
`ipc` across `latency` cycles (Little's law, rounded up to a whole number), and
`max_ipc(window, latency)` returning the best IPC a window of that size can sustain while a load of
that latency blocks commit.

```python starter
def window_needed(ipc, latency):
    pass

def max_ipc(window, latency):
    pass
```

```python tests
assert window_needed(4, 100) == 400
assert window_needed(6, 50) == 300
assert window_needed(2.5, 3) == 8
assert max_ipc(512, 200) == 2.56
assert max_ipc(192, 100) == 1.92
```

:::solution
```python
import math

def window_needed(ipc, latency):
    return math.ceil(ipc * latency)

def max_ipc(window, latency):
    return window / latency
```
Little's law, $N = X \times L$, holds for any stable system: the average number in the system equals
arrival rate times time spent. While a load that misses sits at the head of the ROB, the window can
hold at most `window` instructions, so over the `latency` cycles at most `window` instructions issue.
A 512-entry ROB facing a 200-cycle DRAM miss can sustain only about 2.6 instructions per cycle unless
other misses overlap: one reason for hardware prefetchers.
:::
:::

:::exercise [medium] Arbitrating the CDB
Instructions in program order have finished executing; `ready[i]` is the earliest cycle in which
instruction `i` could broadcast. There are `buses` common data buses, each carrying one result per
cycle, and in each cycle the oldest waiting instructions win. Write `cdb_schedule(ready, buses)`
returning the cycle in which each instruction actually broadcasts.

```python starter
def cdb_schedule(ready, buses=1):
    pass
```

```python tests
assert cdb_schedule([5, 5, 5]) == [5, 6, 7]
assert cdb_schedule([7, 5, 5]) == [7, 5, 6]
assert cdb_schedule([5, 5, 5, 5], buses=2) == [5, 5, 6, 6]
assert cdb_schedule([3, 1, 1, 1]) == [3, 1, 2, 4], "the old instruction takes cycle 3 when it is ready"
assert cdb_schedule([]) == []
```

:::hint
Either simulate cycle by cycle (at each cycle, pick the oldest `buses` waiting instructions), or use
the trick from the lesson's model: because the oldest always wins, an instruction is only ever
delayed by *older* ones, so you can process them in program order, giving each the first cycle at
or after `ready[i]` that older instructions have not already filled.
:::

:::solution
```python
def cdb_schedule(ready, buses=1):
    used, out = {}, []
    for r in ready:                        # program order = priority order
        w = r
        while used.get(w, 0) >= buses:
            w += 1
        used[w] = used.get(w, 0) + 1
        out.append(w)
    return out
```
Processing in program order is exact because a younger instruction can never take a cycle that an
older ready one wanted: in the fourth test, instruction 0 is ready at 3 and gets cycle 3, so
instruction 3, ready since cycle 1 but blocked by instructions 1 and 2 at cycles 1 and 2, must wait
until cycle 4. Real cores have several result buses (one per execution port) precisely because one
bus would cap IPC at 1.
:::
:::

:::exercise [medium] Store-to-load forwarding
The store queue is a list of older stores, oldest first, each `(address, value)` where `address` is
`None` if not yet computed. Write `load_result(store_queue, addr, memory)` that returns what a
*conservative* load to `addr` does:

* scanning from the youngest store towards the oldest, if it meets a store with an unknown address
  before any match, return `("wait", None)`;
* if it meets a store with the same address, return `("forward", value)`;
* if no store matches (and none is unknown), return `("cache", memory.get(addr, 0))`.

```python starter
def load_result(store_queue, addr, memory):
    pass
```

```python tests
mem = {100: 1, 200: 2}
assert load_result([], 100, mem) == ("cache", 1)
assert load_result([(100, 7)], 100, mem) == ("forward", 7)
assert load_result([(100, 7), (100, 9)], 100, mem) == ("forward", 9), "youngest older store wins"
assert load_result([(100, 7), (None, 0)], 100, mem) == ("wait", None)
assert load_result([(None, 0), (100, 7)], 100, mem) == ("forward", 7), "a younger match hides the unknown one"
assert load_result([(200, 5)], 100, mem) == ("cache", 1)
assert load_result([(200, 5)], 300, mem) == ("cache", 0)
```

:::solution
```python
def load_result(store_queue, addr, memory):
    for st_addr, value in reversed(store_queue):   # youngest older store first
        if st_addr is None:
            return ("wait", None)                    # it might be our address
        if st_addr == addr:
            return ("forward", value)                # the value the load must see
    return ("cache", memory.get(addr, 0))
```
Scanning from the youngest store finds the *most recent* write to the address, which is what program
order says the load should see. An unknown address older than that match cannot matter, because the
match overwrites whatever it wrote; an unknown address younger than every match might be the true
source, so the conservative load waits. Real hardware does this comparison for all entries in
parallel with a content-addressable memory and a priority selector, which is why store queues are
small (a few dozen entries) and expensive.
:::
:::

:::exercise [hard] A rename unit with recovery
Build the physical-register rename unit of a modern core. `RenameUnit(arch_regs, n_phys)` maps
`arch_regs[k]` to physical register `k` initially; physical registers `len(arch_regs)` to
`n_phys - 1` start on the free list, in increasing order. Methods:

* `rename(dst, srcs)`: map the sources through the RAT (before changing it). If `dst` is not `None`,
  take the first register from the free list (return `None` and change nothing if the list is
  empty), and update the RAT. Append a ROB entry `(dst, new, old)` (`(None, None, None)` if no
  destination). Return `(new, [source physical registers])`.
* `commit()`: remove the oldest ROB entry and return its `old` register to the end of the free list.
* `squash(n)`: undo the `n` youngest ROB entries, youngest first: restore the RAT and put `new` back
  on the free list.

```python starter
class RenameUnit:
    def __init__(self, arch_regs, n_phys):
        pass

    def rename(self, dst, srcs):
        pass

    def commit(self):
        pass

    def squash(self, n):
        pass
```

```python tests
ru = RenameUnit(["x1", "x2", "x3"], 6)
assert ru.rat == {"x1": 0, "x2": 1, "x3": 2} and ru.free == [3, 4, 5]
assert ru.rename("x1", ["x1", "x2"]) == (3, [0, 1])
assert ru.rename("x2", ["x1"]) == (4, [3])
assert ru.rename(None, ["x2", "x3"]) == (None, [4, 2])          # a store or branch
assert ru.rename("x1", ["x1"]) == (5, [3])
assert ru.rename("x3", []) is None, "free list empty: stall"
assert len(ru.rob) == 4
ru.commit()                      # first instruction commits: old mapping of x1 (0) is freed
assert ru.free == [0]
ru.squash(2)                     # undo 'x1 -> 5' and the store
assert ru.rat == {"x1": 3, "x2": 4, "x3": 2}, ru.rat
assert sorted(ru.free) == [0, 5]
assert len(ru.rob) == 1
ru.commit()
assert sorted(ru.free) == [0, 1, 5]
assert sorted(set(ru.rat.values()) | set(ru.free)) == [0, 1, 2, 3, 4, 5], "no register lost"
```

:::hint
Store `self.rat` (a dictionary), `self.free` (a list) and `self.rob` (a list of tuples, oldest
first). In `squash`, pop entries from the end of `self.rob`; for each with a destination, set
`self.rat[dst] = old` and add `new` back to the free list. Check that you map sources *before*
updating the RAT in `rename`.
:::

:::solution
```python
class RenameUnit:
    def __init__(self, arch_regs, n_phys):
        self.rat = {r: k for k, r in enumerate(arch_regs)}
        self.free = list(range(len(arch_regs), n_phys))
        self.rob = []                                    # (dst, new, old), oldest first

    def rename(self, dst, srcs):
        if dst is not None and not self.free:
            return None                                  # stall: no physical register
        phys_srcs = [self.rat[s] for s in srcs]          # read the RAT first
        if dst is None:
            self.rob.append((None, None, None))
            return (None, phys_srcs)
        new, old = self.free.pop(0), self.rat[dst]
        self.rat[dst] = new
        self.rob.append((dst, new, old))
        return (new, phys_srcs)

    def commit(self):
        dst, new, old = self.rob.pop(0)
        if dst is not None:
            self.free.append(old)                        # nobody can need the old value now

    def squash(self, n):
        for _ in range(n):
            dst, new, old = self.rob.pop()               # youngest first
            if dst is not None:
                self.rat[dst] = old                      # undo the mapping
                self.free.append(new)                    # the wrong-path value is garbage
```
The last test checks the invariant that keeps the machine alive: every physical register is either
mapped in the RAT, on the free list, or held as an `old` value by an uncommitted ROB entry. Losing
one would leak registers until the core deadlocks; real designs verify this property formally.
Squashing youngest-first matters: if two squashed instructions both wrote `x1`, undoing the younger
first restores the older's mapping, and then undoing the older restores the original.
:::
:::

:::exercise [hard] Speculating past unknown store addresses
Memory instructions are given in program order as `(kind, addr, ready)`: `kind` is `"st"` or `"ld"`,
`addr` the address, and `ready` the cycle in which the address becomes known. Write
`disambiguate(ops, policy)` returning `(times, violations)`: `times` lists, for each load in order,
the cycle in which it reads its value, and `violations` counts loads that read too early.

* `"conservative"`: a load reads at the later of its own `ready` and the `ready` of every older store.
  It never violates.
* `"speculative"`: a load reads at its own `ready`. It is a violation if the youngest older store to
  the same address has `ready` greater than the load's `ready` (the load missed a value it should
  have seen and must be replayed). Violating loads still report their speculative time.

```python starter
def disambiguate(ops, policy):
    pass
```

```python tests
ops = [("st", 100, 10), ("ld", 200, 2), ("ld", 100, 3), ("st", 300, 1), ("ld", 300, 4)]
assert disambiguate(ops, "conservative") == ([10, 10, 10], 0)
assert disambiguate(ops, "speculative") == ([2, 3, 4], 1)
assert disambiguate([("ld", 5, 1)], "speculative") == ([1], 0)
ops2 = [("st", 8, 9), ("st", 8, 2), ("ld", 8, 5)]
assert disambiguate(ops2, "speculative") == ([5], 0), "the youngest older store resolved in time"
assert disambiguate(ops2, "conservative") == ([9], 0)
```

:::hint
Walk the list once, remembering all older stores seen so far as `(addr, ready)` pairs. For a load,
the conservative time is `max` of its ready and every remembered store's ready. For the speculative
check, search the remembered stores from the youngest for one with the same address.
:::

:::solution
```python
def disambiguate(ops, policy):
    stores, times, violations = [], [], 0
    for kind, addr, ready in ops:
        if kind == "st":
            stores.append((addr, ready))
            continue
        if policy == "conservative":
            times.append(max([ready] + [r for _, r in stores]))
        else:
            times.append(ready)
            source = next((r for a, r in reversed(stores) if a == addr), None)
            if source is not None and source > ready:
                violations += 1               # read before its true producer was known
    return times, violations
```
On the example, the conservative core holds every load until cycle 10 because one old store's address
is slow, although only one load (to address 100) really depends on it. The speculative core runs all
three early and pays one replay. Which wins depends on how often violations happen and how much a
replay costs, which is exactly why real cores use a memory dependence predictor: speculate by default,
but make loads that have violated before wait for the stores they collided with.
:::
:::

:::summary
- **Dynamic scheduling** executes instructions in dataflow order. **Tomasulo's algorithm** holds waiting instructions in **reservation stations**, names pending values by **tags**, broadcasts results on the **common data bus**, and renames registers through the **register status table**, removing WAR and WAW hazards.
- The **reorder buffer** keeps instructions in program order and **commits** them in order, so exceptions are **precise** and wrong-path work can be **flushed**.
- Modern cores rename into a large **physical register file** with a **RAT** and a **free list**; the previous mapping is freed when the new writer commits, and recovery walks the ROB or restores a checkpoint.
- The **load/store queue** keeps stores until commit, **forwards** store data to younger loads, and speculates on unknown store addresses with replay and **memory dependence prediction**.
- By **Little's law**, the window must hold throughput × latency instructions; big windows give **memory-level parallelism** by overlapping independent misses, but cannot help dependent ones (pointer chasing).
:::
