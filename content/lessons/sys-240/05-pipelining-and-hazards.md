---
title: "Pipelining and hazards"
minutes: 100
objectives:
  - "Explain how pipelining improves throughput but not latency, and compute pipelined execution time"
  - "Describe the five-stage RISC-V pipeline and the role of the pipeline registers"
  - "Identify structural, data and control hazards in a sequence of instructions"
  - "Count stalls with and without forwarding, including the load-use hazard, and reorder code to avoid them"
  - "Explain static and dynamic branch prediction and compute the CPI of a pipeline"
---

At the end of the last lesson the single-cycle processor took 800 ps for every instruction,
although each of its five steps (fetch, register read, ALU, memory, write-back) needed at most
200 ps. While a load was using the data memory, the instruction memory, the register file and
the ALU sat idle. A laundry with a washer, a dryer and an ironing board does not wait for one
load of clothes to be ironed before starting the next wash. Why should a processor? This lesson
overlaps instructions the same way, finds the three things that can go wrong when you do, and
measures what each one costs. Every processor in your phone and laptop is built on these ideas.

## Throughput, latency and the ideal pipeline

**Pipelining** splits the work of each instruction into **stages** and starts a new
instruction every cycle, so that several instructions are in progress at once, each in a
different stage. Two measures matter:

* **Latency**: the time from start to finish of *one* instruction.
* **Throughput**: how many instructions finish per unit of time.

Pipelining does not make any single instruction faster (its latency even grows a little),
but it multiplies throughput. With $k$ stages and $n$ instructions, the first instruction
finishes after $k$ cycles and then one more finishes every cycle:

$$ \text{cycles} = k + (n - 1). $$

For large $n$ this approaches one instruction per cycle, so the speedup over doing one
instruction at a time approaches $k$. Two things keep real pipelines below that ideal:

1. **Unbalanced stages.** The clock period is set by the *slowest* stage. Stages of 200,
   100, 200, 200 and 100 ps give a 200 ps clock, and the 100 ps stages waste half their
   cycle.
2. **Pipeline register overhead.** Between stages sit **pipeline registers** that hold each
   instruction's intermediate results. Every register adds a fixed delay (its setup time and
   clock-to-output time), paid once per stage. Splitting into more and more stages makes
   this overhead an ever larger share of each cycle.

```python run
def pipelined_ps(n, stages_ps, overhead_ps):
    clock = max(stages_ps) + overhead_ps
    return (len(stages_ps) + n - 1) * clock, clock

stages = [200, 100, 200, 200, 100]          # IF, ID, EX, MEM, WB
single = 800                                # single-cycle period from last lesson
for n in (1, 5, 100, 1_000_000):
    t, clock = pipelined_ps(n, stages, overhead_ps=20)
    print(f"n = {n:>9,}: single-cycle {n * single:>13,} ps, pipelined {t:>13,} ps, "
          f"speedup {n * single / t:.2f}")
```

One instruction alone is *slower* in the pipeline (5 cycles of 220 ps = 1100 ps against
800 ps), but a long program approaches $800 / 220 \approx 3.6$ times faster. The ideal
would be 5; balance and overhead take the rest.

## The five-stage RISC-V pipeline

The classic RISC-V pipeline (the one in Patterson and Hennessy, and the ancestor of most
simple embedded cores) has five stages, one per unit of the single-cycle datapath:

| Stage | Name | Work |
|---|---|---|
| **IF** | Instruction fetch | read instruction memory at PC; compute PC + 4 |
| **ID** | Instruction decode | read registers; generate the immediate; decode control |
| **EX** | Execute | ALU operation or address calculation; branch comparison and target |
| **MEM** | Memory access | load or store data memory |
| **WB** | Write-back | write the result into the register file |

Between each pair of stages sits a pipeline register, named after the two stages it
separates: **IF/ID**, **ID/EX**, **EX/MEM**, **MEM/WB**. At each clock edge every
instruction moves one stage to the right, carrying its data *and its control signals* with
it. That second point matters: the control unit decodes an instruction once, in ID, and the
signals that later stages need (`MemWrite`, `RegWrite`, ...) travel along in the pipeline
registers, so that each stage acts on the signals of the instruction that is *in* it.
The destination register number travels too, all the way to WB; otherwise the register file
would write the result of a load into the `rd` of whatever instruction was being decoded at
that moment.

A **pipeline diagram** shows time across and instructions down:

```text
cycle:          1    2    3    4    5    6    7
add x1,x2,x3    IF   ID   EX   MEM  WB
sub x4,x5,x6         IF   ID   EX   MEM  WB
lw  x7,0(x8)              IF   ID   EX   MEM  WB
```

In cycle 3, three instructions are in flight. Read any column and you see the whole
datapath busy, each part on a different instruction.

## Hazards

A **hazard** is a situation where the next instruction cannot proceed in the next cycle
without producing a wrong result. There are three kinds.

**Structural hazards** happen when two instructions need the same hardware in the same
cycle. If instructions and data shared one memory with one port, a load in MEM and a fetch
in IF would collide every time. The five-stage design avoids this with separate instruction
and data memories (in real chips, separate instruction and data *caches*). The register file
is used by ID (read) and WB (write) in the same cycle; it is designed to write in the first
half of the cycle and read in the second, so that an instruction in ID sees the value being
written by WB in that same cycle.

**Data hazards** happen when an instruction needs a result that an earlier instruction has
not yet produced. In

```text
add x1, x2, x3
sub x4, x1, x5
```

`sub` reads `x1` in ID during cycle 3, but `add` writes `x1` in WB during cycle 5. This is a
**read after write** (RAW) dependency, the only kind that causes a hazard in this simple
in-order pipeline.

**Control hazards** happen at branches: the pipeline must fetch the next instruction before
it knows whether the branch is taken.

The simplest cure for any hazard is to **stall**: hold the waiting instruction (and the ones
behind it) in place, and send a **bubble**, an instruction that does nothing (a `nop`), into
the stage ahead. Stalls are always correct and always slow. The rest of this lesson is about
avoiding them.

## Data hazards and forwarding

Look again at `add` then `sub`. Without any extra hardware, `sub` must wait in ID until
cycle 5 (the cycle in which `add` writes back), a two-cycle stall. But the sum exists much
earlier: at the end of `add`'s EX stage, in cycle 3, it sits in the EX/MEM pipeline register.
**Forwarding** (also called **bypassing**) adds wires and muxes that feed a result from a
pipeline register straight back to the ALU inputs, so the next instruction can use it
before it is written to the register file:

```text
cycle:          1    2    3    4    5    6
add x1,x2,x3    IF   ID   EX ──┐MEM  WB
                               │ (EX/MEM.result -> ALU input)
sub x4,x1,x5         IF   ID   └>EX  MEM  WB
```

A **forwarding unit** compares the source registers of the instruction entering EX with the
destination registers in EX/MEM and MEM/WB; if one matches (and `RegWrite` is set, and the
register is not `x0`), it switches the ALU input mux to the forwarded value. The newer
match wins, because it holds the more recent value of the register.

Forwarding cannot travel backwards in time. A load's value only exists at the *end* of
its MEM stage, but an instruction right behind it needs the value at the *start* of its
EX stage, in the same cycle:

```text
cycle:          1    2    3    4    5    6    7
lw  x1,0(x2)    IF   ID   EX   MEM ─┐WB
                                    │
add x3,x1,x4         IF   ID   **   └>EX  MEM  WB      one bubble
```

This **load-use hazard** costs one stall cycle even with full forwarding. A **hazard
detection unit** in ID spots it (the instruction in EX is a load and its `rd` is a source of
the instruction in ID) and inserts the bubble. Compilers try to avoid it by **scheduling**:
moving an independent instruction into the slot after the load.

The model below follows these rules exactly. It works out, for each instruction, the cycle
it is fetched and the cycle it leaves ID, and draws the pipeline diagram (`**` marks a cycle
spent waiting).

```python run
# ---- a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) ----
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def timing(trace, forwarding=True, penalty=2):
    """Cycle in which each instruction is fetched (f) and leaves decode (d).
    A branch line ending in 'taken' redirects fetch `penalty` cycles late."""
    f, d, info = [], [], [parse(s) for s in trace]
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + penalty)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):                         # every earlier producer
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:   need = d[j] + 3     # read after its WB
                elif pop == "lw":    need = d[j] + 2     # load-use: 1 bubble
                else:                need = d[j] + 1     # forwarded EX -> EX
                di = max(di, need)
        f.append(fi)
        d.append(di)
    return f, d

def total_cycles(trace, **kw):
    f, d = timing(trace, **kw)
    return d[-1] + 4                               # last WB is at d + 3; count from 0

def diagram(trace, **kw):
    f, d = timing(trace, **kw)
    width = d[-1] + 4
    print(" " * 24 + "".join(f"{c:>4}" for c in range(width)))
    for s, fi, di in zip(trace, f, d):
        row = ["    "] * width
        row[fi] = "  IF"
        for c in range(fi + 1, di):
            row[c] = "  **"                        # stalled
        for k, name in enumerate(("  ID", "  EX", "  ME", "  WB")):
            row[di + k] = name
        print(f"{s[:24]:24}" + "".join(row))
    print(f"total cycles: {width}")

code = ["lw x1, 0(x2)",
        "add x3, x1, x4",        # load-use: needs x1 immediately
        "sub x5, x3, x6",        # needs x3 from the add: forwarded
        "sw x5, 4(x2)"]
print("With forwarding:")
diagram(code)
print("\nWithout forwarding:")
diagram(code, forwarding=False)
```

With forwarding there is one bubble (the load-use) and the four instructions take 9 cycles
instead of the ideal 8. Without forwarding, every dependent instruction waits for its
producer's write-back and the same code takes 14.

:::example Scheduling away a load-use stall
**Problem.** This code computes `a = b + e; c = b + f` with `b`, `e`, `f` at offsets 0, 8
and 16 from `x31`, storing `a` and `c` at offsets 24 and 32. How many cycles does it take
with forwarding, and can you reorder it to remove every stall?

```text
lw  x1, 0(x31)      # b
lw  x2, 8(x31)      # e
add x3, x1, x2      # a = b + e
sw  x3, 24(x31)
lw  x4, 16(x31)     # f
add x5, x1, x4      # c = b + f
sw  x5, 32(x31)
```

**Plan.** Find each load immediately followed by an instruction that uses its result; then
look for an independent instruction to put between them, without breaking any dependency.

**Solve.**

1. `lw x2` is immediately followed by `add x3, x1, x2`, which uses `x2`: a load-use stall.
2. `lw x4` is immediately followed by `add x5, x1, x4`: another stall.
3. So the 7 instructions take $7 + 4 + 2 = 13$ cycles.
4. `lw x4, 16(x31)` depends on nothing but `x31`. It can move up to right after `lw x2`.
   Is that safe? It now comes before `sw x3, 24(x31)`, but they access different addresses
   (offsets 16 and 24 from the same unchanged base), so the order does not matter.
5. Now `lw x4` separates `lw x2` from `add x3`, and `add x3`/`sw x3` separate `lw x4` from
   `add x5`. No load is followed directly by its user.

```python run
# ---- a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) ----
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def timing(trace, forwarding=True, penalty=2):
    """Cycle in which each instruction is fetched (f) and leaves decode (d).
    A branch line ending in 'taken' redirects fetch `penalty` cycles late."""
    f, d, info = [], [], [parse(s) for s in trace]
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + penalty)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):                         # every earlier producer
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:   need = d[j] + 3     # read after its WB
                elif pop == "lw":    need = d[j] + 2     # load-use: 1 bubble
                else:                need = d[j] + 1     # forwarded EX -> EX
                di = max(di, need)
        f.append(fi)
        d.append(di)
    return f, d

def total_cycles(trace, **kw):
    f, d = timing(trace, **kw)
    return d[-1] + 4                               # last WB is at d + 3; count from 0

def diagram(trace, **kw):
    f, d = timing(trace, **kw)
    width = d[-1] + 4
    print(" " * 24 + "".join(f"{c:>4}" for c in range(width)))
    for s, fi, di in zip(trace, f, d):
        row = ["    "] * width
        row[fi] = "  IF"
        for c in range(fi + 1, di):
            row[c] = "  **"                        # stalled
        for k, name in enumerate(("  ID", "  EX", "  ME", "  WB")):
            row[di + k] = name
        print(f"{s[:24]:24}" + "".join(row))
    print(f"total cycles: {width}")

original = ["lw x1, 0(x31)", "lw x2, 8(x31)", "add x3, x1, x2", "sw x3, 24(x31)",
            "lw x4, 16(x31)", "add x5, x1, x4", "sw x5, 32(x31)"]
scheduled = ["lw x1, 0(x31)", "lw x2, 8(x31)", "lw x4, 16(x31)", "add x3, x1, x2",
             "sw x3, 24(x31)", "add x5, x1, x4", "sw x5, 32(x31)"]
print("original :", total_cycles(original), "cycles")
print("scheduled:", total_cycles(scheduled), "cycles")
diagram(scheduled)
```

**Check.** 13 cycles become 11, the ideal $7 + 4$: the code is about 15% faster with exactly
the same instructions. Compilers do this routinely; it is called **instruction scheduling**,
and it is why compiled code often seems to do things in a strange order. Note the subtle
step 4: moving a load above a store is only safe if they cannot touch the same address.
:::

## Control hazards and branch prediction

In the five-stage pipeline a `beq` compares its registers in EX. By the time the pipeline
knows whether the branch is taken, it has already fetched the two instructions after it.
The simplest policy is **predict not taken**: keep fetching sequentially, and if the branch
turns out taken, **flush** (discard) the two wrong instructions and fetch from the target.
A taken branch then costs a **branch penalty** of 2 cycles; a not-taken branch costs nothing.

```python run
# ---- a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) ----
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def timing(trace, forwarding=True, penalty=2):
    """Cycle in which each instruction is fetched (f) and leaves decode (d).
    A branch line ending in 'taken' redirects fetch `penalty` cycles late."""
    f, d, info = [], [], [parse(s) for s in trace]
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + penalty)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):                         # every earlier producer
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:   need = d[j] + 3     # read after its WB
                elif pop == "lw":    need = d[j] + 2     # load-use: 1 bubble
                else:                need = d[j] + 1     # forwarded EX -> EX
                di = max(di, need)
        f.append(fi)
        d.append(di)
    return f, d

def total_cycles(trace, **kw):
    f, d = timing(trace, **kw)
    return d[-1] + 4                               # last WB is at d + 3; count from 0

def diagram(trace, **kw):
    f, d = timing(trace, **kw)
    width = d[-1] + 4
    print(" " * 24 + "".join(f"{c:>4}" for c in range(width)))
    for s, fi, di in zip(trace, f, d):
        row = ["    "] * width
        row[fi] = "  IF"
        for c in range(fi + 1, di):
            row[c] = "  **"                        # stalled
        for k, name in enumerate(("  ID", "  EX", "  ME", "  WB")):
            row[di + k] = name
        print(f"{s[:24]:24}" + "".join(row))
    print(f"total cycles: {width}")

loop_end = ["addi x5, x5, -1",
            "bne x5, x0, loop taken",   # taken: the two fetches after it are flushed
            "lw x6, 0(x10)"]            # the instruction at the target
diagram(loop_end)
```

Branches are frequent (about one instruction in six in typical integer code), so a 2-cycle
penalty on every taken branch would be expensive, and deeper pipelines resolve branches even
later, with penalties of 10 to 20 cycles. Three remedies:

1. **Resolve earlier.** Extra hardware in ID (a comparator and the target adder) can decide
   the branch one stage sooner, cutting the penalty to 1 cycle, at the cost of new data hazards
   for the comparison.
2. **Static prediction.** Predict by a fixed rule. "Backward branches taken, forward
   branches not taken" works well, because backward branches are usually loop bottoms.
3. **Dynamic prediction.** Learn each branch's behaviour as the program runs. A small table,
   the **branch history table**, indexed by low bits of the branch's address, keeps a
   prediction per branch. A **1-bit predictor** remembers the last outcome. A **2-bit
   predictor** keeps a saturating counter from 0 to 3 and predicts taken when it is 2 or 3; it
   must be wrong *twice* in a row to change its mind. To fetch the target without waiting for
   decode, processors also keep a **branch target buffer** (BTB), a cache mapping branch
   addresses to their targets.

Why two bits? Consider the branch at the bottom of an inner loop that runs 4 times, inside
an outer loop. Its outcomes are `T T T N` repeated. A 1-bit predictor is wrong twice per
inner loop run: at the exit (it predicts T, gets N) and again at the next entry (it predicts N,
gets T). A 2-bit counter drops only from 3 to 2 at the exit, still predicting taken, so it
is wrong once per run.

```python run
def predict(outcomes, kind):
    state, wrong = (1 if kind == "1-bit" else 2), 0     # start predicting taken
    for taken in outcomes:
        if kind == "always taken": guess = True
        elif kind == "1-bit":      guess = state == 1
        else:                      guess = state >= 2
        wrong += guess != taken
        if kind == "1-bit":
            state = int(taken)
        elif kind == "2-bit":
            state = min(state + 1, 3) if taken else max(state - 1, 0)
    return 1 - wrong / len(outcomes)

inner = [True, True, True, False]            # a loop branch: 4 iterations
patterns = {"loop of 4": inner * 50,
            "loop of 100": ([True] * 99 + [False]) * 5,
            "alternating": [True, False] * 100}
for name, outs in patterns.items():
    print(f"{name:12}", "  ".join(f"{k}: {predict(outs, k):.0%}"
                                 for k in ("always taken", "1-bit", "2-bit")))
```

The alternating pattern defeats all three simple predictors; modern processors use
**correlating** predictors that also look at the outcomes of *recent* branches (global
history), and their descendants, such as the TAGE family of predictors, reach well over 95%
accuracy on typical programs.

:::example The CPI of a real pipeline
**Problem.** A five-stage pipeline with forwarding runs a program in which 25% of
instructions are loads, and half of those are immediately followed by an instruction that
uses the loaded value. 15% of instructions are branches; the predictor is right 90% of the
time and a misprediction costs 2 cycles. The clock is 220 ps. What are the CPI and the time
per instruction, and how does it compare with the 800 ps single-cycle design? What if a
10-stage design had a 130 ps clock but a 2-cycle load-use penalty and a 5-cycle mispredict
penalty?

**Plan.** $\text{CPI} = 1 + \text{stall cycles per instruction}$, summing each source:
(fraction of instructions affected) × (penalty).

**Solve.**

```python run
def cpi(load_use, mispredict, load_use_penalty, branch_penalty):
    return 1 + load_use * load_use_penalty + mispredict * branch_penalty

load_use = 0.25 * 0.5            # instructions that hit a load-use stall
mispredict = 0.15 * (1 - 0.90)   # instructions that are mispredicted branches
for name, clock, lu, bp in (("5-stage", 220, 1, 2), ("10-stage", 130, 2, 5)):
    c = cpi(load_use, mispredict, lu, bp)
    t = c * clock
    print(f"{name:8}: CPI = {c:.3f}, time per instruction = {t:.0f} ps, "
          f"speedup over single-cycle = {800 / t:.2f}x")
```

1. Load-use stalls: $0.25 \times 0.5 = 0.125$ instructions per instruction, 1 cycle each.
2. Mispredictions: $0.15 \times 0.10 = 0.015$ per instruction, 2 cycles each: 0.03.
3. CPI $= 1 + 0.125 + 0.03 = 1.155$; time $= 1.155 \times 220 \approx 254$ ps, about 3.1
   times faster than single-cycle.
4. The 10-stage design: CPI $= 1 + 0.125 \times 2 + 0.015 \times 5 = 1.325$, time
   $= 1.325 \times 130 \approx 172$ ps.

**Check.** The deeper pipeline wins here, but by much less than its clock suggests: its
clock period is 41% shorter, its time per instruction only 32% shorter, because every hazard costs
more cycles. Push further and the gains vanish. This trade-off is why clock frequencies
stopped climbing in the mid-2000s: designs with 30 or more stages (Intel's Pentium 4) paid so
much for mispredictions and power that the industry went back to shorter pipelines and put
the transistors into doing more per cycle instead.
:::

:::aside Beyond one instruction per cycle
A **superscalar** processor fetches and issues several instructions per cycle (four to
eight in a modern laptop core), so its ideal CPI is below 1. An **out-of-order** processor
lets later independent instructions overtake a stalled one, finding the scheduling a
compiler could not do statically, and **register renaming** removes the false dependencies
(write-after-read and write-after-write) that would otherwise limit it. Speculative
execution past predicted branches is what made the Spectre attacks of 2018 possible: work
done on a wrong path is undone in registers, but leaves traces in the caches.
:::

:::warning Common mistakes
1. **Expecting pipelining to cut latency.** Each instruction still passes through every
   stage; a single instruction takes longer than in a single-cycle design. The gain is
   throughput.
2. **Forgetting the fill cycles.** $n$ instructions take $k + n - 1$ cycles, not $n$.
3. **Thinking forwarding removes every stall.** A load's result is ready only after MEM;
   the very next instruction that uses it still waits one cycle.
4. **Counting dependencies on `x0`.** Writes to `x0` are discarded, so nothing ever depends
   on them, and forwarding hardware must ignore `x0`.
5. **Reordering across a dependency.** Instruction scheduling must keep every RAW, WAR and WAW
   order, and the order of memory accesses that might touch the same address.
6. **Charging the branch penalty to every branch.** With predict-not-taken, only taken
   branches pay; with a predictor, only *mispredicted* ones.
:::

:::quiz Quick check
- q: "A 5-stage pipeline with no hazards runs 100 instructions. How many cycles does it take?"
  options: ["100", "104", "105", "500"]
  answer: B
  solution: |
    1. The first instruction needs 5 cycles to pass through all stages.
    2. After that one instruction finishes per cycle: 99 more cycles.
    3. Total $5 + 99 = 104 = k + n - 1$.
    4. A ignores the fill; C adds one too many; D is the unpipelined count.
- q: "With full forwarding, which sequences still need a stall? Select all that apply."
  type: multi
  options: ["`lw x1, 0(x2)` then `add x3, x1, x4`", "`add x1, x2, x3` then `sub x4, x1, x5`", "`lw x1, 0(x2)` then `addi x9, x9, 1` then `add x3, x1, x4`", "`lw x1, 0(x2)` then `beq x1, x0, L` (branch resolved in EX)"]
  answer: [A, D]
  solution: |
    1. A: the load's value is ready at the end of MEM, but `add` needs it at the start of EX in the same cycle: one stall.
    2. B: the sum is forwarded from EX/MEM to the ALU input: no stall.
    3. C: the independent `addi` fills the slot; by the time `add` is in EX, the loaded value is in MEM/WB and can be forwarded: no stall.
    4. D: the branch compares in EX, so it is a load-use hazard like A: one stall.
- q: "Why does a 2-bit branch predictor do better than a 1-bit predictor on a loop branch?"
  options: ["It remembers two branches instead of one", "It must be wrong twice in a row before it changes its prediction, so one loop exit does not flip it", "It predicts both outcomes at once", "It resolves the branch two stages earlier"]
  answer: B
  solution: |
    1. A 1-bit predictor flips at the loop exit, then is wrong again at the next loop entry: two mispredictions per run.
    2. The 2-bit saturating counter only weakens from 3 to 2 at the exit and still predicts taken next time: one misprediction per run.
    3. A, C and D describe things predictors do not do.
- q: "Which hazard does the five-stage pipeline avoid by having separate instruction and data memories?"
  options: ["A data hazard", "A control hazard", "A structural hazard", "A load-use hazard"]
  answer: C
  solution: |
    1. A structural hazard is a conflict over hardware: two instructions needing the same unit in the same cycle.
    2. With one memory, a load in MEM and a fetch in IF would collide; two memories (or two caches) remove the conflict.
    3. A and D are about values not yet produced; B is about not knowing the next PC.
:::

## Exercises

The pipeline exercises use the rules of this lesson's model: five stages; without stalls,
instruction $i$ is fetched in cycle $i$ (counting from 0); a branch line ending in `taken`
is taken.

:::exercise [easy] Pipelined time
Write `pipe_time(n, stages_ps, overhead_ps)` returning the time in ps to run `n`
instructions with no hazards, and `speedup(n, stages_ps, overhead_ps)` returning the
speedup over a non-pipelined design whose time per instruction is `sum(stages_ps)`.

```python starter
def pipe_time(n, stages_ps, overhead_ps):
    pass

def speedup(n, stages_ps, overhead_ps):
    pass
```

```python tests
assert pipe_time(1, [200, 100, 200, 200, 100], 20) == 1100
assert pipe_time(100, [200, 100, 200, 200, 100], 20) == 104 * 220
assert abs(speedup(100, [200, 100, 200, 200, 100], 20) - 80000 / 22880) < 1e-9
assert pipe_time(10, [100] * 4, 0) == 1300
assert abs(speedup(10**6, [100] * 4, 0) - 4) < 0.001, "balanced, no overhead: approaches k"
assert speedup(1, [50, 300], 10) < 1, "one instruction is slower when pipelined"
```

:::solution
```python
def pipe_time(n, stages_ps, overhead_ps):
    clock = max(stages_ps) + overhead_ps
    return (len(stages_ps) + n - 1) * clock

def speedup(n, stages_ps, overhead_ps):
    return n * sum(stages_ps) / pipe_time(n, stages_ps, overhead_ps)
```
The clock is set by the slowest stage plus the register overhead, and $n$ instructions take
$k + n - 1$ cycles. With balanced stages and no overhead the speedup tends to $k$; with
unbalanced stages, single instructions can even be slower than without a pipeline.
:::
:::

:::exercise [easy] Find the dependencies
Write `raw_deps(trace)` returning a list of `(i, j, reg)` triples: instruction `j` reads
register `reg`, and the most recent earlier instruction that writes `reg` is `i`. Ignore
`x0`. Use the `parse` helper given in the starter. List triples in order of `j`, and for the
same `j` in the order of its source operands; report each `(i, j, reg)` once.

```python starter
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def raw_deps(trace):
    # your code here
    pass
```

```python tests
t = ["add x1, x2, x3", "sub x4, x1, x5", "and x6, x1, x4", "or x1, x6, x6", "sw x1, 0(x4)"]
assert raw_deps(t) == [(0, 1, "x1"), (0, 2, "x1"), (1, 2, "x4"), (2, 3, "x6"),
                       (3, 4, "x1"), (1, 4, "x4")], raw_deps(t)
assert raw_deps(["addi x0, x0, 5", "add x1, x0, x0"]) == []
assert raw_deps(["lw x5, 0(x5)", "lw x5, 4(x5)"]) == [(0, 1, "x5")]
assert raw_deps(["add x1, x1, x1"]) == []
```

:::solution
```python
def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def raw_deps(trace):
    last_writer, out = {}, []
    for j, ins in enumerate(trace):
        op, dst, srcs = parse(ins)
        for r in srcs:
            if r in last_writer and (last_writer[r], j, r) not in out:
                out.append((last_writer[r], j, r))
        if dst:
            last_writer[dst] = j          # update *after* reading the sources
    return out
```
A dictionary from register to its latest writer is all you need. Updating it after reading
the sources matters: in `lw x5, 4(x5)` the source `x5` is the *old* value, from the earlier
instruction. This is exactly the bookkeeping that forwarding hardware does with comparators.
:::
:::

:::exercise [medium] Counting load-use stalls
With full forwarding, the only data stalls in the five-stage pipeline are load-use stalls:
one cycle whenever an instruction reads the destination register of a `lw` immediately
before it. Write `load_use_stalls(trace)` that counts them (no branches in these traces).
Use `parse` from the previous exercise (it is in the starter).

```python starter
def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def load_use_stalls(trace):
    # your code here
    pass
```

```python tests
assert load_use_stalls(["lw x1, 0(x2)", "add x3, x1, x4"]) == 1
assert load_use_stalls(["lw x1, 0(x2)", "addi x9, x9, 1", "add x3, x1, x4"]) == 0
assert load_use_stalls(["lw x1, 0(x31)", "lw x2, 8(x31)", "add x3, x1, x2", "sw x3, 24(x31)",
                        "lw x4, 16(x31)", "add x5, x1, x4", "sw x5, 32(x31)"]) == 2
assert load_use_stalls(["lw x0, 0(x2)", "add x3, x0, x0"]) == 0, "x0 is never a dependency"
assert load_use_stalls(["lw x1, 0(x2)", "lw x3, 0(x1)", "lw x4, 0(x3)"]) == 2, "pointer chasing"
assert load_use_stalls(["add x1, x2, x3", "sub x4, x1, x1"]) == 0
assert load_use_stalls([]) == 0
```

:::solution
```python
def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def load_use_stalls(trace):
    stalls = 0
    for prev, cur in zip(trace, trace[1:]):
        op, dst, _ = parse(prev)
        if op == "lw" and dst and dst in parse(cur)[2]:
            stalls += 1
    return stalls
```
Only adjacent pairs matter: an instruction two places after the load gets the value forwarded
from MEM/WB in time. The pointer-chasing case (each load's address comes from the previous
load) is the classic worst case: no amount of reordering helps when every instruction
depends on the one before, which is why linked lists are slow on pipelined machines.
:::
:::

:::exercise [medium] A 2-bit predictor
Write `mispredictions(outcomes, start=1)` for a single 2-bit saturating counter: states 0
to 3, predict taken when the state is 2 or 3, move up by one on a taken outcome (at most 3)
and down by one on a not-taken outcome (at least 0). `outcomes` is a list of booleans
(True = taken). Return the number of wrong predictions.

```python starter
def mispredictions(outcomes, start=1):
    # your code here
    pass
```

```python tests
assert mispredictions([]) == 0
assert mispredictions([True, True, True]) == 1, "starts weakly not-taken: first guess wrong"
assert mispredictions([True, True, True], start=3) == 0
assert mispredictions([True, True, True, False] * 10, start=3) == 10, "loop of 4: one miss per run"
assert mispredictions([True, False] * 6, start=0) == 6
assert mispredictions([True, False] * 6, start=2) == 6
assert mispredictions([False] * 5 + [True] * 5, start=3) == 4
```

:::hint
Keep `state` in a variable. For each outcome: the guess is `state >= 2`; count it if it
differs from the outcome; then update with `min(state + 1, 3)` or `max(state - 1, 0)`.
:::

:::solution
```python
def mispredictions(outcomes, start=1):
    state, wrong = start, 0
    for taken in outcomes:
        if (state >= 2) != taken:
            wrong += 1
        state = min(state + 1, 3) if taken else max(state - 1, 0)
    return wrong
```
Trace the last test: from state 3, five not-taken outcomes give guesses T, T, N, N, N (2
wrong) while the state falls 3, 2, 1, 0, 0, 0; then five taken give guesses N, N, T, T, T
(2 wrong). The two-step hysteresis costs two misses at every real change of behaviour, the
price paid for ignoring one-off blips.
:::
:::

:::exercise [hard] A pipeline timing model
Write `cycles(trace, forwarding=True)` returning the total number of cycles the five-stage
pipeline needs for `trace`, using these rules:

* Instruction $i$ is fetched one cycle after instruction $i-1$, unless $i-1$ is a taken
  branch (its text ends in `taken`): then $i$ is fetched 2 cycles after the cycle in which
  the branch was in ID (the two wrong fetches are flushed).
* Instruction $i$ leaves ID at least one cycle after it was fetched and at least one cycle
  after instruction $i-1$ left ID.
* Data hazards (`parse` gives the registers; ignore `x0`): with forwarding, an instruction
  reading the result of an earlier `lw` leaves ID at least 2 cycles after the load did, and
  results of other instructions add no delay. Without forwarding, an instruction reading any
  earlier instruction's result leaves ID at least 3 cycles after that instruction did.
* The answer is the cycle in which the last instruction finishes WB (3 cycles after it left
  ID), plus one, with the first fetch in cycle 0.

```python starter
def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def cycles(trace, forwarding=True):
    # your code here
    pass
```

```python tests
cases = [
    (["add x1, x2, x3", "sub x4, x5, x6"], 6, 6),
    (["add x1, x2, x3", "sub x4, x1, x6"], 6, 8),
    (["add x1, x2, x3", "addi x0, x0, 0", "sub x4, x1, x6"], 7, 8),
    (["lw x1, 0(x2)", "add x3, x1, x4"], 7, 8),
    (["lw x1, 0(x2)", "addi x9, x9, 1", "add x3, x1, x4"], 7, 8),
    (["lw x1, 0(x2)", "add x3, x1, x4", "sub x5, x3, x6", "sw x5, 4(x2)"], 9, 14),
    (["addi x5, x0, 0", "beq x5, x0, L taken", "addi x6, x6, 1"], 9, 11),
    (["addi x5, x0, 1", "beq x5, x0, L", "addi x6, x6, 1"], 7, 9),
    (["lw x1, 0(x10)", "beq x1, x0, L taken", "add x2, x2, x2"], 10, 11),
    (["lw x1, 0(x2)", "lw x3, 0(x1)", "sw x3, 0(x1)", "add x0, x3, x3", "add x4, x0, x0"], 11, 13),
    (["addi x1, x1, 1"], 5, 5),
]
for trace, fwd, nofwd in cases:
    assert cycles(trace) == fwd, f"{trace} with forwarding: expected {fwd}, got {cycles(trace)}"
    got = cycles(trace, forwarding=False)
    assert got == nofwd, f"{trace} without forwarding: expected {nofwd}, got {got}"
```

:::hint
Keep two lists, `f` (fetch cycle) and `d` (cycle leaving ID). For each instruction compute
`f[i]` from the previous one (and the branch rule), start `d[i]` at
`max(f[i] + 1, d[i-1] + 1)`, then raise it for every earlier producer of one of its sources.
It is safe to look at *all* earlier producers, not just the latest: an older writer's
constraint is always weaker than a newer one's.
:::

:::solution
```python
def parse(ins):
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def cycles(trace, forwarding=True):
    info = [parse(s) for s in trace]
    f, d = [], []
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + 2)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:
                    di = max(di, d[j] + 3)
                elif pop == "lw":
                    di = max(di, d[j] + 2)
        f.append(fi)
        d.append(di)
    return d[-1] + 4
```
Every rule is a lower bound, and the instruction proceeds at the earliest cycle that
satisfies all of them: that is what "stall until safe" means. The `+ 3` without forwarding
comes from reading the register file in the same cycle as the producer's WB (write first
half, read second half). Real simulators of pipelines, such as gem5's in-order CPU models,
work the same way at much greater detail.
:::
:::

:::exercise [hard] An instruction scheduler
Write `schedule(block)` that reorders a straight-line block of instructions (`add`, `sub`,
`mul`, `addi`, `lw`, `sw`; no branches) to take as few cycles as possible on the pipeline
with forwarding, **without changing what the block computes**. The timing model of this
lesson (`parse`, `timing`, `total_cycles`) is in the starter. The tests run your schedule and
the original on random register values and compare all registers and memory, then check the
cycle count.

```python starter
# ---- a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) ----
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def timing(trace, forwarding=True, penalty=2):
    """Cycle in which each instruction is fetched (f) and leaves decode (d).
    A branch line ending in 'taken' redirects fetch `penalty` cycles late."""
    f, d, info = [], [], [parse(s) for s in trace]
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + penalty)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):                         # every earlier producer
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:   need = d[j] + 3     # read after its WB
                elif pop == "lw":    need = d[j] + 2     # load-use: 1 bubble
                else:                need = d[j] + 1     # forwarded EX -> EX
                di = max(di, need)
        f.append(fi)
        d.append(di)
    return f, d

def total_cycles(trace, **kw):
    f, d = timing(trace, **kw)
    return d[-1] + 4                               # last WB is at d + 3; count from 0

def diagram(trace, **kw):
    f, d = timing(trace, **kw)
    width = d[-1] + 4
    print(" " * 24 + "".join(f"{c:>4}" for c in range(width)))
    for s, fi, di in zip(trace, f, d):
        row = ["    "] * width
        row[fi] = "  IF"
        for c in range(fi + 1, di):
            row[c] = "  **"                        # stalled
        for k, name in enumerate(("  ID", "  EX", "  ME", "  WB")):
            row[di + k] = name
        print(f"{s[:24]:24}" + "".join(row))
    print(f"total cycles: {width}")

def schedule(block):
    # your code here
    return list(block)
```

```python tests
# ---- a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) ----
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def timing(trace, forwarding=True, penalty=2):
    """Cycle in which each instruction is fetched (f) and leaves decode (d).
    A branch line ending in 'taken' redirects fetch `penalty` cycles late."""
    f, d, info = [], [], [parse(s) for s in trace]
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + penalty)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):                         # every earlier producer
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:   need = d[j] + 3     # read after its WB
                elif pop == "lw":    need = d[j] + 2     # load-use: 1 bubble
                else:                need = d[j] + 1     # forwarded EX -> EX
                di = max(di, need)
        f.append(fi)
        d.append(di)
    return f, d

def total_cycles(trace, **kw):
    f, d = timing(trace, **kw)
    return d[-1] + 4                               # last WB is at d + 3; count from 0

def diagram(trace, **kw):
    f, d = timing(trace, **kw)
    width = d[-1] + 4
    print(" " * 24 + "".join(f"{c:>4}" for c in range(width)))
    for s, fi, di in zip(trace, f, d):
        row = ["    "] * width
        row[fi] = "  IF"
        for c in range(fi + 1, di):
            row[c] = "  **"                        # stalled
        for k, name in enumerate(("  ID", "  EX", "  ME", "  WB")):
            row[di + k] = name
        print(f"{s[:24]:24}" + "".join(row))
    print(f"total cycles: {width}")

# ---- tests: a tiny interpreter checks the reordered block computes the same thing ----
import random
def execute(block, seed):
    rnd = random.Random(seed)
    regs = {f"x{i}": rnd.randint(-99, 99) for i in range(32)}
    regs["x0"] = 0
    mem = {}
    for s in block:
        t = s.replace(",", " ").replace("(", " ").replace(")", " ").split()
        op = t[0]
        if op == "lw":
            a = regs[t[3]] + int(t[2])
            v = mem.get(a, a * 7 % 101)
        elif op == "sw":
            mem[regs[t[3]] + int(t[2])] = regs[t[1]]
            continue
        elif op == "addi": v = regs[t[2]] + int(t[3])
        else: v = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b,
                   "mul": lambda a, b: a * b}[op](regs[t[2]], regs[t[3]])
        if t[1] != "x0":
            regs[t[1]] = v
    return regs, mem

def check(block, target):
    out = schedule(list(block))
    assert sorted(out) == sorted(block), "the schedule must contain exactly the same instructions"
    for seed in range(5):
        assert execute(out, seed) == execute(block, seed), f"reordering changed the result:\n{out}"
    got = total_cycles(out)
    assert got <= target, f"{got} cycles, can be done in {target}:\n{out}"

check(["lw x1, 0(x31)", "lw x2, 8(x31)", "add x3, x1, x2", "sw x3, 24(x31)",
       "lw x4, 16(x31)", "add x5, x1, x4", "sw x5, 32(x31)"], 11)
check(["lw x1, 0(x10)", "add x2, x1, x1", "lw x1, 4(x10)", "add x3, x1, x1",
       "addi x4, x5, 1", "addi x6, x7, 2"], 10)
check(["sw x1, 0(x10)", "lw x2, 0(x10)", "add x3, x2, x2", "addi x5, x5, 1"], 8)
check(["lw x5, 0(x9)", "lw x6, 4(x9)", "mul x7, x5, x6", "addi x9, x9, 8",
       "add x8, x8, x7", "addi x11, x11, -1"], 10)
check(["add x1, x2, x3", "sub x4, x1, x5"], 6)
```

:::hint
First build the dependency graph: `j` must stay after `i < j` if `i` writes a register `j`
reads (RAW), `j` writes a register `i` reads (WAR), both write the same register (WAW), or
both access memory, at least one is a store, and they *might* be the same address. Two
accesses with the same base register (not changed in between) and offsets at least 4 apart
cannot overlap. Then build the schedule one instruction at a time: among the instructions
whose predecessors are all placed, prefer one that adds no stall.
:::

:::solution
```python
# ---- a timing model of the classic 5-stage pipeline (IF ID EX MEM WB) ----
def parse(ins):
    """'lw x5, 8(x6)' -> ('lw', 'x5', ['x6']); x0 is never a real dependency."""
    t = ins.split("#")[0].replace(",", " ").replace("(", " ").replace(")", " ").split()
    op = t[0]
    if op == "lw":              dst, srcs = t[1], [t[3]]
    elif op == "sw":            dst, srcs = None, [t[1], t[3]]
    elif op.startswith("b"):    dst, srcs = None, [t[1], t[2]]
    elif op.endswith("i"):      dst, srcs = t[1], [t[2]]
    else:                       dst, srcs = t[1], [t[2], t[3]]
    return op, (None if dst == "x0" else dst), [s for s in srcs if s != "x0"]

def timing(trace, forwarding=True, penalty=2):
    """Cycle in which each instruction is fetched (f) and leaves decode (d).
    A branch line ending in 'taken' redirects fetch `penalty` cycles late."""
    f, d, info = [], [], [parse(s) for s in trace]
    for i, (op, dst, srcs) in enumerate(info):
        fi = 0 if i == 0 else f[-1] + 1
        if i and trace[i - 1].rstrip().endswith("taken"):
            fi = max(fi, d[-1] + penalty)
        di = fi + 1 if i == 0 else max(fi + 1, d[-1] + 1)
        for j in range(i):                         # every earlier producer
            pop, pdst, _ = info[j]
            if pdst and pdst in srcs:
                if not forwarding:   need = d[j] + 3     # read after its WB
                elif pop == "lw":    need = d[j] + 2     # load-use: 1 bubble
                else:                need = d[j] + 1     # forwarded EX -> EX
                di = max(di, need)
        f.append(fi)
        d.append(di)
    return f, d

def total_cycles(trace, **kw):
    f, d = timing(trace, **kw)
    return d[-1] + 4                               # last WB is at d + 3; count from 0

def diagram(trace, **kw):
    f, d = timing(trace, **kw)
    width = d[-1] + 4
    print(" " * 24 + "".join(f"{c:>4}" for c in range(width)))
    for s, fi, di in zip(trace, f, d):
        row = ["    "] * width
        row[fi] = "  IF"
        for c in range(fi + 1, di):
            row[c] = "  **"                        # stalled
        for k, name in enumerate(("  ID", "  EX", "  ME", "  WB")):
            row[di + k] = name
        print(f"{s[:24]:24}" + "".join(row))
    print(f"total cycles: {width}")

def schedule(block):
    info = [parse(s) for s in block]
    def writes(k): return {info[k][1]} - {None}
    def reads(k): return set(info[k][2])
    def addr(k):                         # ('x31', 24) for 'sw x3, 24(x31)'
        off, base = block[k].split(",")[1].strip().rstrip(")").split("(")
        return base.strip(), int(off)
    def may_alias(i, j):                 # memory accesses i < j, at least one a store
        (bi, oi), (bj, oj) = addr(i), addr(j)
        base_changed = any(bi in writes(k) for k in range(i, j))
        return bi != bj or base_changed or abs(oi - oj) < 4
    deps = {j: set() for j in range(len(block))}
    for j in range(len(block)):
        for i in range(j):
            ops = (info[i][0], info[j][0])
            memory = set(ops) <= {"lw", "sw"} and "sw" in ops and may_alias(i, j)
            if writes(i) & reads(j) or reads(i) & writes(j) or writes(i) & writes(j) or memory:
                deps[j].add(i)
    done, order = set(), []
    while len(order) < len(block):
        ready = [k for k in range(len(block)) if k not in done and deps[k] <= done]
        prefix = [block[k] for k in order]
        base = total_cycles(prefix) if prefix else 4
        pick = next((k for k in ready
                     if total_cycles(prefix + [block[k]]) == base + 1), ready[0])
        order.append(pick)
        done.add(pick)
    return [block[k] for k in order]
```
This is **list scheduling**, the standard greedy algorithm in compilers: keep a list of
ready instructions and pick the best by a simple priority (here, "adds no stall", then
original order). It is not always optimal (finding the best schedule is NP-hard in general),
but on blocks this size it finds the optimum. The memory rule is a tiny **alias analysis**:
without it, `lw x4, 16(x31)` could never move above `sw x3, 24(x31)` and the first test
would stay at 13 cycles. The WAR and WAW rules are the false dependencies that out-of-order
hardware removes by renaming registers.
:::
:::

:::summary
- Pipelining overlaps instructions: $n$ instructions on $k$ stages take $k + n - 1$ cycles. It raises throughput, not latency; the clock is set by the slowest stage plus register overhead.
- The five stages are IF, ID, EX, MEM, WB, separated by pipeline registers that carry each instruction's data and control signals along with it.
- Hazards: structural (shared hardware), data (a RAW dependency on a result not yet written) and control (branches). Stalls fix all three, slowly.
- Forwarding feeds results from EX/MEM and MEM/WB back to the ALU and removes most data stalls; a load followed immediately by a use still costs one cycle, which compilers avoid by scheduling.
- Predict-not-taken costs a penalty on taken branches; dynamic predictors (2-bit counters, history-based predictors, a BTB) make mispredictions rare.
- CPI $= 1 + \sum(\text{fraction affected} \times \text{penalty})$; deeper pipelines get a faster clock but bigger penalties, so the gains shrink.
:::
