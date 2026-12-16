---
title: "Memory consistency models"
minutes: 120
objectives:
  - "Define sequential consistency and enumerate the outcomes it allows for small multithreaded programs"
  - "Explain how store buffers lead to total store order (TSO), and which litmus tests distinguish it from SC"
  - "Describe weak memory models (Arm, RISC-V) and use fences, acquire and release to restore ordering"
  - "Explore litmus tests exhaustively with executable models of SC, TSO and a relaxed model"
  - "State the data-race-free guarantee and explain how languages map atomics onto hardware"
---

Here is a tiny program with two threads. Both variables start at 0.

```text
Thread 0           Thread 1
x = 1              y = 1
r0 = y             r1 = x
```

Can both threads end with `r0 == 0` and `r1 == 0`? Try every way of interleaving the four lines:
whichever store runs first, the other thread's load must come after it and see 1. So the answer
seems to be no. Write it in C with two threads on any x86 laptop, run it a million times, and you will
see `r0 == 0 && r1 == 0` thousands of times. Nothing is broken: the cache coherence of lesson 4 is
working perfectly. The processor is obeying a different contract about the *order* in which one
core's memory operations become visible to another, its **memory consistency model**. This lesson
makes those contracts precise, builds executable models of them in Python, and shows how to write
correct concurrent code on top of them.

## Sequential consistency

A **memory consistency model** (or **memory model**) specifies which values a load may return in a
multithreaded program. It is a contract between hardware and software: the hardware promises to
produce only allowed outcomes, and programmers and compilers rely on nothing more.

The most intuitive model was defined by Leslie Lamport in 1979:

:::definition Sequential consistency (SC)
The result of any execution is the same as if the operations of all the threads were executed in
some single sequential order (an **interleaving**), and the operations of each individual thread
appear in this order in the order specified by its program (**program order**).
:::

In other words, SC is what you get if memory were a single switch that serves one operation at a time,
from any thread, never reordering a thread's own operations. To find every outcome SC allows, you can
simply try every interleaving. The model below does exactly that for programs written as lists of
operations: `("st", var, value)` stores a constant, `("ld", reg, var)` loads into a register, and
`("fence",)` does nothing under SC. All variables start at 0. It explores interleavings with a
depth-first search and remembers states it has already seen.

```python run
def sc_outcomes(threads):
    """All final register values allowed by sequential consistency."""
    results, seen = set(), set()

    def go(pcs, mem, regs):
        if (pcs, mem, regs) in seen:
            return
        seen.add((pcs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):          # any thread may take the next step
            if pcs[i] == len(t):
                continue
            op = t[pcs[i]]
            m, r = dict(mem), dict(regs)
            if op[0].startswith("st"):
                m[op[1]] = op[2]
            elif op[0].startswith("ld"):
                r[op[1]] = m.get(op[2], 0)
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            go(npcs, tuple(sorted(m.items())), tuple(sorted(r.items())))

    go(tuple(0 for _ in threads), (), ())
    return sorted(results)

SB = [[("st", "x", 1), ("ld", "r0", "y")],      # store buffering
      [("st", "y", 1), ("ld", "r1", "x")]]
for regs in sc_outcomes(SB):
    print(dict(regs))
```

Three outcomes, and `{r0: 0, r1: 0}` is not among them. This program is a **litmus test**: a tiny
program with one interesting outcome that tells you which model a machine follows. Its name is
**SB** (store buffering), for reasons you will see in a moment. It is also the heart of Dekker's
mutual exclusion algorithm, which is why the outcome matters: if both threads can read 0, both enter
the critical section.

:::example Every interleaving of SB, by hand
**Problem.** List every SC interleaving of the SB test, with the outcome of each, and explain why
`r0 = r1 = 0` never appears.

**Plan.** Each thread has two operations, so an interleaving is a choice of which 2 of the 4 time slots
belong to thread 0: $\binom{4}{2} = 6$ interleavings. Generate them, run each, and look for a pattern.

**Solve.**

```python run
from itertools import combinations

T0 = [("st", "x", 1), ("ld", "r0", "y")]
T1 = [("st", "y", 1), ("ld", "r1", "x")]
names = {id(T0[0]): "x=1", id(T0[1]): "r0=y", id(T1[0]): "y=1", id(T1[1]): "r1=x"}

for slots in combinations(range(4), 2):            # time slots used by thread 0
    order, i0, i1 = [], 0, 0
    for t in range(4):
        if t in slots:
            order.append(T0[i0]); i0 += 1
        else:
            order.append(T1[i1]); i1 += 1
    mem, regs = {}, {}
    for op in order:
        if op[0] == "st":
            mem[op[1]] = op[2]
        else:
            regs[op[1]] = mem.get(op[2], 0)
    print(", ".join(names[id(op)] for op in order).ljust(28), "->", regs)
```

1. Six interleavings give three distinct outcomes: `(0, 1)` once, `(1, 0)` once and `(1, 1)` four times.
2. For `r0 = 0`, thread 0's load must come before `y=1`; for `r1 = 0`, thread 1's load must come before
   `x=1`.
3. Combined with program order (`x=1` before `r0=y`, `y=1` before `r1=x`), that gives a cycle:
   `x=1` before `r0=y` before `y=1` before `r1=x` before `x=1`. No single order can contain a cycle.

**Check.** This cycle argument is how memory models are reasoned about formally: an outcome is forbidden
when the orderings it requires form a cycle. Weaker models drop some program-order edges (TSO drops the
edge from a store to a later load), which breaks the cycle and allows the outcome.
:::

## Why real hardware is not SC: store buffers and TSO

Lesson 2 explained that a store waits in the **store queue** until it commits, and only then writes
the cache. Even after commit, real cores keep stores in a **store buffer** for a while, because a
store that misses in the cache would otherwise block the core for hundreds of cycles. Meanwhile, later
loads go ahead and read the cache. A core reads its own buffered stores (store-to-load forwarding), but
other cores cannot see them until they drain.

Run SB on such a machine: thread 0 puts `x = 1` in its store buffer and reads `y` from the cache: 0.
Thread 1 puts `y = 1` in *its* store buffer and reads `x`: 0. Both buffers drain later. The result
`r0 = r1 = 0` happens, although every operation took place "in program order" from its own core's point
of view. The store has effectively been **reordered after** a later load.

The model that captures exactly this behaviour is **total store order** (**TSO**), the model of x86
processors (as formalised by Peter Sewell and colleagues in *x86-TSO*, 2010) and of SPARC:

* each core has a FIFO store buffer; stores enter it in program order and drain to memory in order;
* a load reads the newest value for its address in its own store buffer if there is one, otherwise
  memory;
* a **fence** (`mfence` on x86) waits until the core's store buffer is empty; atomic read-modify-write
  instructions also drain it.

So TSO allows exactly one kind of reordering: a store followed by a load to a *different* address may
appear to be swapped (**store→load** or **W→R** reordering). Everything else stays in order. The
explorer below adds store buffers to the state: at each step, either a thread executes its next
operation, or some buffer drains its oldest store.

```python run
def sc_outcomes(threads):
    results, seen = set(), set()
    def go(pcs, mem, regs):
        if (pcs, mem, regs) in seen:
            return
        seen.add((pcs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            if pcs[i] == len(t):
                continue
            op = t[pcs[i]]
            m, r = dict(mem), dict(regs)
            if op[0].startswith("st"):
                m[op[1]] = op[2]
            elif op[0].startswith("ld"):
                r[op[1]] = m.get(op[2], 0)
            go(pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:], tuple(sorted(m.items())), tuple(sorted(r.items())))
    go(tuple(0 for _ in threads), (), ())
    return sorted(results)

def tso_outcomes(threads):
    """All final register values allowed by TSO: per-thread FIFO store buffers."""
    results, seen = set(), set()
    n = len(threads)

    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            if bufs[i]:                                   # drain this thread's oldest store
                (var, val), rest = bufs[i][0], bufs[i][1:]
                m = dict(mem)
                m[var] = val
                go(pcs, bufs[:i] + (rest,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):                    # stores go into the buffer
                go(npcs, bufs[:i] + (bufs[i] + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in bufs[i]:                    # newest own store wins
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not bufs[i]:        # a fence waits for an empty buffer
                go(npcs, bufs, mem, regs)

    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)

def allowed(outcomes, **want):
    return any(all(dict(r).get(k) == v for k, v in want.items()) for r in outcomes)

SB = [[("st", "x", 1), ("ld", "r0", "y")],
      [("st", "y", 1), ("ld", "r1", "x")]]
SB_fenced = [[("st", "x", 1), ("fence",), ("ld", "r0", "y")],
             [("st", "y", 1), ("fence",), ("ld", "r1", "x")]]
for name, prog in (("SB", SB), ("SB + fences", SB_fenced)):
    print(f"{name:12} r0=r1=0 under SC: {allowed(sc_outcomes(prog), r0=0, r1=0)}, "
          f"under TSO: {allowed(tso_outcomes(prog), r0=0, r1=0)}")
print("TSO outcomes of SB:", [dict(r) for r in tso_outcomes(SB)])
```

TSO allows the fourth outcome; a fence between each store and load forbids it again. A fence is
expensive (it waits for the store buffer to drain, tens of cycles or more), which is why compilers and
programmers use them only where needed.

## Weak memory models

Arm, RISC-V (whose default model is called **RVWMO**, RISC-V weak memory ordering) and IBM POWER go
further. To let cores execute loads out of order, merge stores, and send stores to the cache out of
order, they allow almost any two memory operations to *different* addresses to be reordered, unless the
program says otherwise. The four possible reorderings of a pair of operations to different addresses
are:

| Model | W→R (store, later load) | W→W (two stores) | R→R (two loads) | R→W (load, later store) |
|---|---|---|---|---|
| Sequential consistency | kept | kept | kept | kept |
| TSO (x86, SPARC TSO) | **may reorder** | kept | kept | kept |
| PSO (SPARC partial store order) | **may reorder** | **may reorder** | kept | kept |
| Weak: Arm, RISC-V RVWMO, POWER | **may reorder** | **may reorder** | **may reorder** | **may reorder** |

Operations to the *same* address are always kept in order (that is coherence), and weak models also
keep a load before a later operation that depends on its value through an address or data dependence.

Two more litmus tests separate the models:

* **MP** (message passing). Thread 0 writes `data = 42` then `flag = 1`; thread 1 reads `flag` then
  `data`. Can it see `flag == 1` but `data == 0`? Not under SC or TSO, where stores drain in order and
  loads stay in order. Yes under weak models, which may reorder either the two stores or the two loads.
* **LB** (load buffering). Each thread loads one variable and then stores to the other. Can both loads
  see the other thread's store, `r0 = r1 = 1`? Only if a load is reordered after a later store (R→W):
  forbidden by SC and TSO, allowed by Arm and RISC-V.

To restore order, weak architectures provide **fences** (`dmb` on Arm, `fence rw,rw` on RISC-V) and,
more cheaply, **one-way barriers** attached to individual accesses:

* a **release** store (`stlr` on Arm, `.rl` on RISC-V atomics) cannot move *before* any earlier memory
  operation: everything written before it is visible by the time it is;
* an **acquire** load (`ldar` on Arm, `.aq`) cannot move *after* any later memory operation: nothing
  after it can read "too early".

The explorer below models a simple weak machine: each thread may execute any of its remaining operations
whose earlier, still-pending operations it is allowed to bypass. Bypassing is forbidden across a fence,
to the same variable, past an acquire load, or for a release store. Memory is a single shared store (the
machine is **multi-copy atomic**, as Arm and RISC-V are: a store becomes visible to all other cores at
the same moment).

```python run
def may_bypass(earlier, later):
    """May `later` take effect before the still-pending `earlier` of the same thread?"""
    if earlier[0] == "fence" or later[0] == "fence":
        return False
    if earlier[0] == "ld.aq" or later[0] == "st.rl":
        return False
    var = lambda op: op[1] if op[0].startswith("st") else op[2]
    return var(earlier) != var(later)               # same address: coherence keeps order

def relaxed_outcomes(threads):
    results, seen = set(), set()

    def go(done, mem, regs):
        if (done, mem, regs) in seen:
            return
        seen.add((done, mem, regs))
        if all(len(d) == len(t) for d, t in zip(done, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            for k, op in enumerate(t):
                if k in done[i]:
                    continue
                if any(j not in done[i] and not may_bypass(t[j], op) for j in range(k)):
                    continue
                m, r = dict(mem), dict(regs)
                if op[0].startswith("st"):
                    m[op[1]] = op[2]
                elif op[0].startswith("ld"):
                    r[op[1]] = m.get(op[2], 0)
                nd = done[:i] + (done[i] | {k},) + done[i + 1:]
                go(nd, tuple(sorted(m.items())), tuple(sorted(r.items())))

    go(tuple(frozenset() for _ in threads), (), ())
    return sorted(results)

def allowed(outcomes, **want):
    return any(all(dict(r).get(k) == v for k, v in want.items()) for r in outcomes)

MP = [[("st", "data", 42), ("st", "flag", 1)],
      [("ld", "r0", "flag"), ("ld", "r1", "data")]]
MP_ra = [[("st", "data", 42), ("st.rl", "flag", 1)],
         [("ld.aq", "r0", "flag"), ("ld", "r1", "data")]]
LB = [[("ld", "r0", "x"), ("st", "y", 1)],
      [("ld", "r1", "y"), ("st", "x", 1)]]
print("MP: flag seen but data stale?    ", allowed(relaxed_outcomes(MP), r0=1, r1=0))
print("MP with release/acquire:         ", allowed(relaxed_outcomes(MP_ra), r0=1, r1=0))
print("LB: both loads see the future?   ", allowed(relaxed_outcomes(LB), r0=1, r1=1))
```

With plain accesses, message passing is broken on a weak machine: the consumer can see the flag and
still read stale data. Making the flag store a release and the flag load an acquire fixes it, at a much
lower cost than full fences, because each barrier only orders in one direction.

:::example Is Peterson's lock correct on x86?
**Problem.** Peterson's algorithm (1981) gives mutual exclusion for two threads using only loads and
stores. Thread 0 sets `flag0 = 1`, then `turn = 1`, then waits while `flag1 == 1 and turn == 1`;
thread 1 is symmetric. Is it correct under SC, under TSO and under the weak model? If not, where do
fences fix it?

**Plan.** Model one pass of each thread's entry protocol: two stores, then the two loads of the waiting
condition. Thread 0 *enters* if it reads `flag1 == 0` or `turn == 0`; thread 1 enters if it reads
`flag0 == 0` or `turn == 1`. A violation is an outcome in which both enter. (A real thread re-reads in a
loop, but if a single snapshot lets both in, the lock is broken.)

**Solve.**

```python run
def sc_outcomes(threads):
    results, seen = set(), set()
    def go(pcs, mem, regs):
        if (pcs, mem, regs) in seen:
            return
        seen.add((pcs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            if pcs[i] == len(t):
                continue
            op = t[pcs[i]]
            m, r = dict(mem), dict(regs)
            if op[0].startswith("st"):
                m[op[1]] = op[2]
            elif op[0].startswith("ld"):
                r[op[1]] = m.get(op[2], 0)
            go(pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:], tuple(sorted(m.items())), tuple(sorted(r.items())))
    go(tuple(0 for _ in threads), (), ())
    return sorted(results)

def tso_outcomes(threads):
    results, seen = set(), set()
    n = len(threads)
    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            if bufs[i]:
                (var, val), rest = bufs[i][0], bufs[i][1:]
                m = dict(mem)
                m[var] = val
                go(pcs, bufs[:i] + (rest,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):
                go(npcs, bufs[:i] + (bufs[i] + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in bufs[i]:
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not bufs[i]:
                go(npcs, bufs, mem, regs)
    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)

def may_bypass(earlier, later):
    if earlier[0] == "fence" or later[0] == "fence":
        return False
    if earlier[0] == "ld.aq" or later[0] == "st.rl":
        return False
    var = lambda op: op[1] if op[0].startswith("st") else op[2]
    return var(earlier) != var(later)

def relaxed_outcomes(threads):
    results, seen = set(), set()
    def go(done, mem, regs):
        if (done, mem, regs) in seen:
            return
        seen.add((done, mem, regs))
        if all(len(d) == len(t) for d, t in zip(done, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            for k, op in enumerate(t):
                if k in done[i]:
                    continue
                if any(j not in done[i] and not may_bypass(t[j], op) for j in range(k)):
                    continue
                m, r = dict(mem), dict(regs)
                if op[0].startswith("st"):
                    m[op[1]] = op[2]
                elif op[0].startswith("ld"):
                    r[op[1]] = m.get(op[2], 0)
                go(done[:i] + (done[i] | {k},) + done[i + 1:], tuple(sorted(m.items())),
                   tuple(sorted(r.items())))
    go(tuple(frozenset() for _ in threads), (), ())
    return sorted(results)

def peterson(fences):
    """fences: positions after which to put a fence, from {'flag', 'turn'}."""
    def thread(me, other, give):
        ops = [("st", f"flag{me}", 1)]
        if "flag" in fences: ops.append(("fence",))
        ops.append(("st", "turn", give))
        if "turn" in fences: ops.append(("fence",))
        ops += [("ld", f"f{me}", f"flag{other}"), ("ld", f"t{me}", "turn")]
        return ops
    return [thread(0, 1, 1), thread(1, 0, 0)]

def both_enter(regs):
    r = dict(regs)
    return (r["f0"] == 0 or r["t0"] == 0) and (r["f1"] == 0 or r["t1"] == 1)

for fences in ((), ("turn",), ("flag", "turn")):
    row = []
    for name, model in (("SC", sc_outcomes), ("TSO", tso_outcomes), ("weak", relaxed_outcomes)):
        bad = [r for r in model(peterson(fences)) if both_enter(r)]
        row.append(f"{name}: {len(bad)} violating outcomes")
    print(f"fences after {str(list(fences)):18}", ",  ".join(row))
```

1. **SC: correct.** No interleaving lets both threads in. This is the classic proof.
2. **TSO: broken.** Both threads buffer their stores and read the other's `flag` as 0 from memory.
   This is SB again, hidden inside a lock.
3. A fence after the `turn` store (before the loads) fixes TSO: the stores must reach memory before
   the loads run.
4. **Weak: still broken with that one fence**, because the weak model may also reorder the two stores
   (`flag` then `turn`). With a fence after each store, it is correct.

**Check.** On x86 this means a single `mfence` (or an atomic exchange for the `turn` store); on Arm or
RISC-V more ordering is needed. This is why textbook algorithms written for SC must be re-examined for
real hardware, and why in practice you should build locks from the atomic operations your language
provides rather than from plain loads and stores.
:::

## Programming languages and data-race freedom

Programmers rarely write fences by hand. Languages define their own memory models and compile them
onto whatever the hardware provides. The key idea, due to Sarita Adve and Mark Hill (1990), is a deal:

:::theorem DRF-SC (data-race-free implies sequential consistency)
If a program has no **data races** (no two threads access the same location at the same time, with at
least one writing, unless both accesses are to **synchronisation** variables), then every execution of
it on a conforming implementation is sequentially consistent.
:::

Java (since 2004) and C and C++ (since 2011) adopted this deal. In C++, ordinary variables must not be
raced on; shared synchronisation variables are declared `std::atomic`. By default an atomic access is
`memory_order_seq_cst` (sequentially consistent), and experts may weaken individual accesses to
`memory_order_release` and `memory_order_acquire`, or `memory_order_relaxed` (atomic but unordered).
The message-passing idiom from MP becomes:

```cpp
int data;                                   // ordinary variable
std::atomic<int> flag{0};

void producer() { data = 42; flag.store(1, std::memory_order_release); }
void consumer() { while (flag.load(std::memory_order_acquire) == 0) { }
                  assert(data == 42); }     // guaranteed
```

The compiler then picks instructions for each target: on x86 the release store and acquire load are
plain `mov` instructions (TSO already gives that order) and only `seq_cst` stores need `mfence` or
`xchg`; on Arm they become `stlr` and `ldar`; on RISC-V, fences or `.aq`/`.rl` annotations. The same
source code is correct everywhere, and each machine pays only for the ordering it lacks.

:::aside Beyond multi-copy atomicity
In the weak model above, a store becomes visible to all other threads at once. IBM POWER and older Arm
versions do not guarantee even that: two threads can see two independent stores in *different* orders.
The litmus test **IRIW** (independent reads of independent writes) detects it: thread 0 writes `x`,
thread 1 writes `y`, thread 2 reads `x` then `y`, thread 3 reads `y` then `x`, and threads 2 and 3
disagree about which write came first. Arm made its model multi-copy atomic in 2017, which simplified
it considerably. Tools such as **herd7** and the **diy** litmus suite (Jade Alglave, Luc Maranget and
colleagues) let you run any litmus test against formal models of x86, Arm, RISC-V and POWER, and test
real hardware with **litmus7**.
:::

:::warning Common mistakes
1. **Confusing coherence with consistency.** Coherence orders writes to *one* address; consistency
   governs the visible order of accesses to *different* addresses. A coherent machine can still give
   `r0 = r1 = 0` in SB.
2. **Assuming x86 is sequentially consistent.** x86 is TSO: a store followed by a load from another
   address can be reordered, which breaks Dekker's and Peterson's algorithms without a fence.
3. **Assuming code that works on x86 works on Arm.** Message passing with plain stores and loads is
   safe on x86 but not on Arm or RISC-V; this bites code ported to Arm servers and laptops.
4. **Using `volatile` for synchronisation in C or C++.** `volatile` stops some compiler optimisations
   but gives no hardware ordering and no atomicity; use `std::atomic` (or C11 `_Atomic`).
5. **Fencing in the wrong place.** A fence orders the operations on either side of it *in its own
   thread*; to fix MP you need ordering in both the producer and the consumer.
6. **Forgetting the compiler.** Compilers reorder memory accesses too; a hardware fence written in
   inline assembly without a compiler barrier may not stay where you put it.
:::

:::quiz Quick check
- q: "Under sequential consistency, how many distinct final outcomes `(r0, r1)` does the SB litmus test have?"
  options: ["2", "3", "4", "6"]
  answer: B
  solution: |
    1. There are 6 interleavings of two 2-operation threads.
    2. If thread 0's load runs before thread 1's store: (0, 1). Symmetrically: (1, 0). If both stores run before both loads: (1, 1).
    3. (0, 0) needs each load before the other thread's store, but each load comes after its own thread's store: a cycle, impossible under SC.
    4. So 3 outcomes. 4 is the TSO answer.
- q: "Which litmus-test outcomes are allowed on x86 (TSO)? Select all that apply."
  type: multi
  options: ["SB: `r0 = r1 = 0`", "MP: `flag == 1` but `data == 0`", "LB: `r0 = r1 = 1`", "SB with `mfence` between each store and load: `r0 = r1 = 0`"]
  answer: [A]
  solution: |
    1. A: TSO lets a store wait in the store buffer while a later load reads memory: allowed.
    2. B: TSO drains stores in order and keeps loads in order, so the flag cannot be visible before the data: forbidden.
    3. C: needs a load reordered after a later store, which TSO never does: forbidden.
    4. D: the fence drains the buffer before the load: forbidden.
- q: "On RISC-V, a producer writes `data` then sets `flag`; a consumer spins on `flag` then reads `data`. What is the cheapest correct ordering?"
  options: ["Nothing; coherence is enough", "A release store for `flag` and an acquire load for `flag`", "A fence only in the producer", "Make `data` atomic, but keep `flag` a plain variable"]
  answer: B
  solution: |
    1. Under RVWMO both the two stores and the two loads may be reordered, so both sides need ordering; coherence (A) only orders accesses to one address.
    2. A release on the flag store keeps the data store before it; an acquire on the flag load keeps the data load after it.
    3. C fixes only the producer side; the consumer's loads could still be reordered. D leaves the flag, the actual synchronisation variable, racy.
- q: "What does the DRF-SC guarantee promise?"
  options: ["Every program behaves sequentially consistently", "Programs without data races on ordinary variables behave as if sequentially consistent", "Atomic variables are never slower than ordinary ones", "Hardware never reorders memory operations"]
  answer: B
  solution: |
    1. DRF-SC is a conditional promise: if all conflicting concurrent accesses are to synchronisation (atomic) variables, the program sees SC behaviour.
    2. Racy programs get no such promise (in C++ a data race is undefined behaviour), so A is wrong.
    3. C and D are false: the hardware still reorders, and the implementation inserts the needed fences for atomics.
:::

## Exercises

:::exercise [easy] How many interleavings?
Write `interleavings(lengths)` returning the number of ways to interleave threads with the given numbers
of operations while keeping each thread's program order (the multinomial coefficient
$\frac{(n_1 + \dots + n_k)!}{n_1! \cdots n_k!}$).

```python starter
def interleavings(lengths):
    pass
```

```python tests
assert interleavings([2, 2]) == 6
assert interleavings([4, 4]) == 70
assert interleavings([1, 1, 1]) == 6
assert interleavings([3]) == 1
assert interleavings([10, 10, 10]) == 5550996791340
assert interleavings([]) == 1
```

:::solution
```python
from math import factorial

def interleavings(lengths):
    total = factorial(sum(lengths))
    for n in lengths:
        total //= factorial(n)
    return total
```
Choose which of the $N$ time slots belong to thread 1 ($\binom{N}{n_1}$ ways), then which of the
remaining belong to thread 2, and so on; the product is the multinomial. Three threads of ten operations
already have over five trillion interleavings, which is why litmus tests are tiny and why model checkers
remember visited states rather than enumerate interleavings blindly.
:::
:::

:::exercise [easy] Which reorderings?
Write `relaxes(model)` returning the set of reorderings a model allows between accesses to different
addresses, from `{"W->R", "W->W", "R->R", "R->W"}`, for the models `"SC"`, `"TSO"`, `"PSO"` and `"weak"`.
Then write `litmus_allowed(model, test)` for the tests `"SB"`, `"MP"` and `"LB"`, using this rule: SB's
interesting outcome needs W→R; MP's needs W→W or R→R; LB's needs R→W.

```python starter
def relaxes(model):
    pass

def litmus_allowed(model, test):
    pass
```

```python tests
assert relaxes("SC") == set()
assert relaxes("TSO") == {"W->R"}
assert relaxes("PSO") == {"W->R", "W->W"}
assert relaxes("weak") == {"W->R", "W->W", "R->R", "R->W"}
assert litmus_allowed("TSO", "SB") and not litmus_allowed("TSO", "MP")
assert litmus_allowed("PSO", "MP") and not litmus_allowed("PSO", "LB")
assert litmus_allowed("weak", "LB") and not litmus_allowed("SC", "SB")
```

:::solution
```python
def relaxes(model):
    table = {"SC": set(),
             "TSO": {"W->R"},
             "PSO": {"W->R", "W->W"},
             "weak": {"W->R", "W->W", "R->R", "R->W"}}
    return table[model]

def litmus_allowed(model, test):
    needs = {"SB": [{"W->R"}], "MP": [{"W->W"}, {"R->R"}], "LB": [{"R->W"}]}
    return any(option <= relaxes(model) for option in needs[test])
```
Each litmus test is a detector for one relaxation: SB for store→load (the store buffer), MP for
store→store or load→load (out-of-order drain or out-of-order loads), LB for load→store. This
table-driven view is a good first approximation; real models also involve dependencies,
multi-copy atomicity and fence semantics, which is why formal tools such as herd7 exist.
:::
:::

:::exercise [medium] Find a witness interleaving
Write `sc_witness(threads, **want)` that returns one SC interleaving producing final register values
matching `want`, as a list of `(thread, index)` pairs in execution order, or `None` if SC cannot produce
it. Use the program format of the lesson (`st`, `ld`, `fence`; variables start at 0).

```python starter
def sc_witness(threads, **want):
    pass
```

```python tests
SB = [[("st", "x", 1), ("ld", "r0", "y")], [("st", "y", 1), ("ld", "r1", "x")]]
w = sc_witness(SB, r0=1, r1=1)
assert w is not None and len(w) == 4
assert w.index((0, 0)) < w.index((1, 1)) and w.index((1, 0)) < w.index((0, 1)), w
assert sc_witness(SB, r0=0, r1=0) is None
assert sc_witness(SB, r0=0, r1=1) is not None
MP = [[("st", "data", 42), ("st", "flag", 1)], [("ld", "r0", "flag"), ("ld", "r1", "data")]]
assert sc_witness(MP, r0=1, r1=42) is not None
assert sc_witness(MP, r0=1, r1=0) is None
```

:::hint
Do a depth-first search over states `(program counters, memory, registers)`, carrying the path. When all
threads are finished, check the registers against `want`; return the path if they match. Return the
first successful path found by any branch.
:::

:::solution
```python
def sc_witness(threads, **want):
    def go(pcs, mem, regs, path):
        if all(pc == len(t) for pc, t in zip(pcs, threads)):
            ok = all(regs.get(k) == v for k, v in want.items())
            return path if ok else None
        for i, t in enumerate(threads):
            if pcs[i] == len(t):
                continue
            op = t[pcs[i]]
            m, r = dict(mem), dict(regs)
            if op[0].startswith("st"):
                m[op[1]] = op[2]
            elif op[0].startswith("ld"):
                r[op[1]] = m.get(op[2], 0)
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            found = go(npcs, m, r, path + [(i, pcs[i])])
            if found is not None:
                return found
        return None
    return go(tuple(0 for _ in threads), {}, {}, [])
```
A witness is how you *explain* an outcome: "thread 0 stored x, thread 1 stored y, then both loaded".
For `r0 = r1 = 1` any interleaving where both stores precede both loads works. For SB's `(0, 0)` the
search exhausts all six interleavings and returns `None`, a small proof by enumeration that SC forbids
it. Without memoisation this search is exponential, which is fine for litmus tests but not for real
programs.
:::
:::

:::exercise [medium] Place the fences
Using the explorers from the lesson (in the starter), write `fix_sb_tso()` returning a version of SB in
which `r0 = r1 = 0` is impossible under TSO, using as few fences as possible, and `fix_mp_weak()`
returning a version of MP in which `r0 = 1, r1 = 0` is impossible under the weak model *without any
fence*, using release and acquire operations instead (`"st.rl"`, `"ld.aq"`), with as few annotated
operations as possible.

```python starter
def tso_outcomes(threads):
    results, seen = set(), set()
    n = len(threads)
    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            if bufs[i]:
                (var, val), rest = bufs[i][0], bufs[i][1:]
                m = dict(mem)
                m[var] = val
                go(pcs, bufs[:i] + (rest,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):
                go(npcs, bufs[:i] + (bufs[i] + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in bufs[i]:
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not bufs[i]:
                go(npcs, bufs, mem, regs)
    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)

def may_bypass(earlier, later):
    if earlier[0] == "fence" or later[0] == "fence":
        return False
    if earlier[0] == "ld.aq" or later[0] == "st.rl":
        return False
    var = lambda op: op[1] if op[0].startswith("st") else op[2]
    return var(earlier) != var(later)

def relaxed_outcomes(threads):
    results, seen = set(), set()
    def go(done, mem, regs):
        if (done, mem, regs) in seen:
            return
        seen.add((done, mem, regs))
        if all(len(d) == len(t) for d, t in zip(done, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            for k, op in enumerate(t):
                if k in done[i]:
                    continue
                if any(j not in done[i] and not may_bypass(t[j], op) for j in range(k)):
                    continue
                m, r = dict(mem), dict(regs)
                if op[0].startswith("st"):
                    m[op[1]] = op[2]
                elif op[0].startswith("ld"):
                    r[op[1]] = m.get(op[2], 0)
                go(done[:i] + (done[i] | {k},) + done[i + 1:], tuple(sorted(m.items())),
                   tuple(sorted(r.items())))
    go(tuple(frozenset() for _ in threads), (), ())
    return sorted(results)

def fix_sb_tso():
    # SB is [[("st", "x", 1), ("ld", "r0", "y")], [("st", "y", 1), ("ld", "r1", "x")]]
    pass

def fix_mp_weak():
    # MP is [[("st", "data", 42), ("st", "flag", 1)], [("ld", "r0", "flag"), ("ld", "r1", "data")]]
    pass
```

```python tests
def allowed(outcomes, **want):
    return any(all(dict(r).get(k) == v for k, v in want.items()) for r in outcomes)
sb = fix_sb_tso()
assert not allowed(tso_outcomes(sb), r0=0, r1=0)
assert sum(op == ("fence",) for t in sb for op in t) == 2
assert [op for op in sb[0] if op[0] != "fence"] == [("st", "x", 1), ("ld", "r0", "y")]
mp = fix_mp_weak()
assert not allowed(relaxed_outcomes(mp), r0=1, r1=0)
assert allowed(relaxed_outcomes(mp), r0=1, r1=42)
assert all(op[0] != "fence" for t in mp for op in t)
assert sum(op[0] in ("st.rl", "ld.aq") for t in mp for op in t) == 2
```

:::solution
```python
def tso_outcomes(threads):
    results, seen = set(), set()
    n = len(threads)
    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            if bufs[i]:
                (var, val), rest = bufs[i][0], bufs[i][1:]
                m = dict(mem)
                m[var] = val
                go(pcs, bufs[:i] + (rest,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):
                go(npcs, bufs[:i] + (bufs[i] + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in bufs[i]:
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not bufs[i]:
                go(npcs, bufs, mem, regs)
    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)

def may_bypass(earlier, later):
    if earlier[0] == "fence" or later[0] == "fence":
        return False
    if earlier[0] == "ld.aq" or later[0] == "st.rl":
        return False
    var = lambda op: op[1] if op[0].startswith("st") else op[2]
    return var(earlier) != var(later)

def relaxed_outcomes(threads):
    results, seen = set(), set()
    def go(done, mem, regs):
        if (done, mem, regs) in seen:
            return
        seen.add((done, mem, regs))
        if all(len(d) == len(t) for d, t in zip(done, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            for k, op in enumerate(t):
                if k in done[i]:
                    continue
                if any(j not in done[i] and not may_bypass(t[j], op) for j in range(k)):
                    continue
                m, r = dict(mem), dict(regs)
                if op[0].startswith("st"):
                    m[op[1]] = op[2]
                elif op[0].startswith("ld"):
                    r[op[1]] = m.get(op[2], 0)
                go(done[:i] + (done[i] | {k},) + done[i + 1:], tuple(sorted(m.items())),
                   tuple(sorted(r.items())))
    go(tuple(frozenset() for _ in threads), (), ())
    return sorted(results)

def fix_sb_tso():
    return [[("st", "x", 1), ("fence",), ("ld", "r0", "y")],
            [("st", "y", 1), ("fence",), ("ld", "r1", "x")]]

def fix_mp_weak():
    return [[("st", "data", 42), ("st.rl", "flag", 1)],
            [("ld.aq", "r0", "flag"), ("ld", "r1", "data")]]
```
SB needs a fence in *both* threads: with only one, the other thread's store can still sit in its buffer
while its load reads 0, and the fenced thread can read 0 as well if it runs first. For MP, the release
keeps `data` before `flag` in the producer and the acquire keeps the `data` load after the `flag` load in
the consumer. Making only one side ordered leaves the other reordering open. This pattern, "release on
publish, acquire on observe", is the single most useful idiom in concurrent programming.
:::
:::

:::exercise [hard] Partial store order
SPARC's **PSO** keeps TSO's per-thread store buffer but lets stores to *different* variables drain in any
order (stores to the same variable still drain in order). Write `pso_outcomes(threads)` returning the
sorted list of final register tuples (in the same format as the lesson's explorers: tuples of sorted
`(reg, value)` pairs). Loads forward from the newest own buffered store to their variable; a fence waits
for an empty buffer. Check that PSO allows MP's bad outcome but not LB's.

```python starter
def pso_outcomes(threads):
    pass
```

```python tests
def allowed(outcomes, **want):
    return any(all(dict(r).get(k) == v for k, v in want.items()) for r in outcomes)
SB = [[("st", "x", 1), ("ld", "r0", "y")], [("st", "y", 1), ("ld", "r1", "x")]]
MP = [[("st", "data", 42), ("st", "flag", 1)], [("ld", "r0", "flag"), ("ld", "r1", "data")]]
LB = [[("ld", "r0", "x"), ("st", "y", 1)], [("ld", "r1", "y"), ("st", "x", 1)]]
MPF = [[("st", "data", 42), ("fence",), ("st", "flag", 1)], [("ld", "r0", "flag"), ("ld", "r1", "data")]]
assert allowed(pso_outcomes(SB), r0=0, r1=0)
assert allowed(pso_outcomes(MP), r0=1, r1=0)
assert not allowed(pso_outcomes(LB), r0=1, r1=1)
assert not allowed(pso_outcomes(MPF), r0=1, r1=0)
assert len(pso_outcomes(MP)) == 4 and len(pso_outcomes(SB)) == 4
WW = [[("st", "x", 1), ("st", "x", 2)], [("ld", "r0", "x"), ("ld", "r1", "x")]]
assert not allowed(pso_outcomes(WW), r0=2, r1=1), "same-variable stores stay in order (coherence)"
```

:::hint
Start from the TSO explorer. The only change is in the drain step: instead of draining only the oldest
entry of a buffer, you may drain entry `k` if no *older* entry in the same buffer is for the same
variable. Remove that entry from the tuple and write it to memory.
:::

:::solution
```python
def pso_outcomes(threads):
    results, seen = set(), set()
    n = len(threads)

    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            buf = bufs[i]
            for k, (var, val) in enumerate(buf):           # drain any entry with no older
                if any(v == var for v, _ in buf[:k]):      # store to the same variable
                    continue
                m = dict(mem)
                m[var] = val
                nb = buf[:k] + buf[k + 1:]
                go(pcs, bufs[:i] + (nb,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):
                go(npcs, bufs[:i] + (buf + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in buf:
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not buf:
                go(npcs, bufs, mem, regs)

    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)
```
Letting the `flag` store drain before the `data` store is exactly W→W reordering, so MP breaks; a fence
between the two stores repairs it. LB stays forbidden because PSO, like TSO, still executes loads in
order and never lets a load see a store that its own thread has not yet issued. The last test checks
coherence: two stores to `x` from one thread can never be seen in the opposite order. Operational
models like this one (buffers you can see and drain) are how the x86-TSO and SPARC models are usually
taught; Arm and RISC-V are more often specified **axiomatically**, as rules about which orderings among
events are forbidden.
:::
:::

:::exercise [hard] Fixing Peterson's lock everywhere
Write `peterson_program(f_after_flag, f_after_turn)` that builds the two-thread Peterson entry protocol of
the worked example (thread 0: `st flag0 1`, `st turn 1`, `ld f0 flag1`, `ld t0 turn`; thread 1:
`st flag1 1`, `st turn 0`, `ld f1 flag0`, `ld t1 turn`), with a `("fence",)` after the flag store
and/or after the turn store in both threads, as requested. Then write `violations(model, program)`
counting final outcomes in which both threads enter, and `cheapest_fix(model)` returning the pair
`(f_after_flag, f_after_turn)` with the fewest fences (prefer fencing after `turn` on a tie) for which
`model` has no violations. The three explorers from the lesson are provided.

```python starter
def sc_outcomes(threads):
    results, seen = set(), set()
    def go(pcs, mem, regs):
        if (pcs, mem, regs) in seen:
            return
        seen.add((pcs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            if pcs[i] == len(t):
                continue
            op = t[pcs[i]]
            m, r = dict(mem), dict(regs)
            if op[0].startswith("st"):
                m[op[1]] = op[2]
            elif op[0].startswith("ld"):
                r[op[1]] = m.get(op[2], 0)
            go(pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:], tuple(sorted(m.items())), tuple(sorted(r.items())))
    go(tuple(0 for _ in threads), (), ())
    return sorted(results)

def tso_outcomes(threads):
    results, seen = set(), set()
    n = len(threads)
    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            if bufs[i]:
                (var, val), rest = bufs[i][0], bufs[i][1:]
                m = dict(mem)
                m[var] = val
                go(pcs, bufs[:i] + (rest,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):
                go(npcs, bufs[:i] + (bufs[i] + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in bufs[i]:
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not bufs[i]:
                go(npcs, bufs, mem, regs)
    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)

def may_bypass(earlier, later):
    if earlier[0] == "fence" or later[0] == "fence":
        return False
    if earlier[0] == "ld.aq" or later[0] == "st.rl":
        return False
    var = lambda op: op[1] if op[0].startswith("st") else op[2]
    return var(earlier) != var(later)

def relaxed_outcomes(threads):
    results, seen = set(), set()
    def go(done, mem, regs):
        if (done, mem, regs) in seen:
            return
        seen.add((done, mem, regs))
        if all(len(d) == len(t) for d, t in zip(done, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            for k, op in enumerate(t):
                if k in done[i]:
                    continue
                if any(j not in done[i] and not may_bypass(t[j], op) for j in range(k)):
                    continue
                m, r = dict(mem), dict(regs)
                if op[0].startswith("st"):
                    m[op[1]] = op[2]
                elif op[0].startswith("ld"):
                    r[op[1]] = m.get(op[2], 0)
                go(done[:i] + (done[i] | {k},) + done[i + 1:], tuple(sorted(m.items())),
                   tuple(sorted(r.items())))
    go(tuple(frozenset() for _ in threads), (), ())
    return sorted(results)

def peterson_program(f_after_flag, f_after_turn):
    pass

def violations(model, program):
    pass

def cheapest_fix(model):
    pass
```

```python tests
p = peterson_program(False, True)
assert p[0] == [("st", "flag0", 1), ("st", "turn", 1), ("fence",), ("ld", "f0", "flag1"), ("ld", "t0", "turn")]
assert p[1][1] == ("st", "turn", 0) and p[1][3] == ("ld", "f1", "flag0")
assert violations(sc_outcomes, peterson_program(False, False)) == 0
assert violations(tso_outcomes, peterson_program(False, False)) > 0
assert cheapest_fix(sc_outcomes) == (False, False)
assert cheapest_fix(tso_outcomes) == (False, True)
assert cheapest_fix(relaxed_outcomes) == (True, True)
```

:::hint
Thread 0 enters when `f0 == 0 or t0 == 0`; thread 1 when `f1 == 0 or t1 == 1`. For `cheapest_fix`,
try the candidates in the order `(False, False)`, `(False, True)`, `(True, False)`, `(True, True)` and
return the first with no violations.
:::

:::solution
```python
def sc_outcomes(threads):
    results, seen = set(), set()
    def go(pcs, mem, regs):
        if (pcs, mem, regs) in seen:
            return
        seen.add((pcs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            if pcs[i] == len(t):
                continue
            op = t[pcs[i]]
            m, r = dict(mem), dict(regs)
            if op[0].startswith("st"):
                m[op[1]] = op[2]
            elif op[0].startswith("ld"):
                r[op[1]] = m.get(op[2], 0)
            go(pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:], tuple(sorted(m.items())), tuple(sorted(r.items())))
    go(tuple(0 for _ in threads), (), ())
    return sorted(results)

def tso_outcomes(threads):
    results, seen = set(), set()
    n = len(threads)
    def go(pcs, bufs, mem, regs):
        if (pcs, bufs, mem, regs) in seen:
            return
        seen.add((pcs, bufs, mem, regs))
        if all(pc == len(t) for pc, t in zip(pcs, threads)) and not any(bufs):
            results.add(regs)
            return
        for i in range(n):
            if bufs[i]:
                (var, val), rest = bufs[i][0], bufs[i][1:]
                m = dict(mem)
                m[var] = val
                go(pcs, bufs[:i] + (rest,) + bufs[i + 1:], tuple(sorted(m.items())), regs)
            if pcs[i] == len(threads[i]):
                continue
            op = threads[i][pcs[i]]
            npcs = pcs[:i] + (pcs[i] + 1,) + pcs[i + 1:]
            if op[0].startswith("st"):
                go(npcs, bufs[:i] + (bufs[i] + ((op[1], op[2]),),) + bufs[i + 1:], mem, regs)
            elif op[0].startswith("ld"):
                val = dict(mem).get(op[2], 0)
                for var, v in bufs[i]:
                    if var == op[2]:
                        val = v
                r = dict(regs)
                r[op[1]] = val
                go(npcs, bufs, mem, tuple(sorted(r.items())))
            elif op[0] == "fence" and not bufs[i]:
                go(npcs, bufs, mem, regs)
    go(tuple(0 for _ in threads), tuple(() for _ in threads), (), ())
    return sorted(results)

def may_bypass(earlier, later):
    if earlier[0] == "fence" or later[0] == "fence":
        return False
    if earlier[0] == "ld.aq" or later[0] == "st.rl":
        return False
    var = lambda op: op[1] if op[0].startswith("st") else op[2]
    return var(earlier) != var(later)

def relaxed_outcomes(threads):
    results, seen = set(), set()
    def go(done, mem, regs):
        if (done, mem, regs) in seen:
            return
        seen.add((done, mem, regs))
        if all(len(d) == len(t) for d, t in zip(done, threads)):
            results.add(regs)
            return
        for i, t in enumerate(threads):
            for k, op in enumerate(t):
                if k in done[i]:
                    continue
                if any(j not in done[i] and not may_bypass(t[j], op) for j in range(k)):
                    continue
                m, r = dict(mem), dict(regs)
                if op[0].startswith("st"):
                    m[op[1]] = op[2]
                elif op[0].startswith("ld"):
                    r[op[1]] = m.get(op[2], 0)
                go(done[:i] + (done[i] | {k},) + done[i + 1:], tuple(sorted(m.items())),
                   tuple(sorted(r.items())))
    go(tuple(frozenset() for _ in threads), (), ())
    return sorted(results)

def peterson_program(f_after_flag, f_after_turn):
    def thread(me, other, give):
        ops = [("st", f"flag{me}", 1)]
        if f_after_flag:
            ops.append(("fence",))
        ops.append(("st", "turn", give))
        if f_after_turn:
            ops.append(("fence",))
        ops += [("ld", f"f{me}", f"flag{other}"), ("ld", f"t{me}", "turn")]
        return ops
    return [thread(0, 1, 1), thread(1, 0, 0)]

def violations(model, program):
    count = 0
    for regs in model(program):
        r = dict(regs)
        if (r["f0"] == 0 or r["t0"] == 0) and (r["f1"] == 0 or r["t1"] == 1):
            count += 1
    return count

def cheapest_fix(model):
    for cand in ((False, False), (False, True), (True, False), (True, True)):
        if violations(model, peterson_program(*cand)) == 0:
            return cand
    return None
```
The three answers summarise the lesson. SC needs nothing. TSO needs one fence between the stores and the
loads, because its only relaxation is a store overtaken by a later load. The weak model also reorders the
two stores, so `turn` could become visible before `flag`, letting the other thread read the new `turn`
but the old `flag`; a second fence keeps them in order. On real hardware you would use a sequentially
consistent atomic exchange or the language's `std::atomic` with `seq_cst`, and the compiler would emit
exactly the fences each architecture needs.
:::
:::

:::summary
- A **memory consistency model** specifies which values loads may return; it is a contract between hardware, compilers and programmers, separate from coherence.
- **Sequential consistency**: some single interleaving of all threads' operations, each thread in program order. Explore it by enumerating interleavings.
- Store buffers make x86 **TSO**: a store may be overtaken by a later load to another address (SB's `r0 = r1 = 0`); a **fence** drains the buffer.
- **Weak models** (Arm, RISC-V RVWMO, POWER) may reorder any two accesses to different addresses (MP and LB break); **fences** and one-way **release**/**acquire** barriers restore the order needed.
- **Litmus tests** (SB, MP, LB, IRIW) detect specific relaxations; executable models and tools like herd7 decide them exactly.
- **DRF-SC**: programs without data races, using atomics for synchronisation, behave as if sequentially consistent; C, C++ and Java compile atomics into the fences each machine needs. Never use `volatile` for synchronisation.
:::
