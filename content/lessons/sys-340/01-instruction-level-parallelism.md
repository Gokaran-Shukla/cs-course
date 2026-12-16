---
title: "Instruction-level parallelism"
minutes: 110
objectives:
  - "Classify dependences between instructions as true (RAW), name (WAR, WAW) or control dependences"
  - "Compute the dataflow limit of a code sequence from its critical path and latencies"
  - "Explain how register renaming removes name dependences, and rename a trace by hand and in code"
  - "Compare in-order and out-of-order superscalar issue, and estimate the IPC each achieves"
  - "Use multiple accumulators and loop unrolling to expose parallelism, and explain the limits of ILP"
---

A recent laptop core can start eight instructions in a single clock cycle, and a floating-point
multiply takes four or five cycles to produce its answer. Yet when you profile a simple loop that
adds up a long array of doubles, the core finishes barely one addition every three or four cycles,
while a loop that does *more* work per element can run faster. The processor is not slow; the
program is giving it nothing to do in parallel. This lesson is about the parallelism hidden inside
an ordinary, sequential instruction stream: how to measure it, what destroys it, and how hardware
and compilers dig it out. Everything in the rest of this module, from out-of-order cores to GPUs,
is a different answer to the same question: where is the independent work?

## From one instruction per cycle to many

In sys-240 you built a five-stage pipeline. With perfect forwarding and prediction, it finishes at
most one instruction per cycle: its **CPI** (cycles per instruction) is at best 1. Architects
usually quote the inverse, **IPC** (instructions per cycle), because modern machines aim for IPC
well above 1.

To finish more than one instruction per cycle, a processor must work on several instructions *at
the same stage* at once. A **superscalar** processor fetches, decodes and issues up to $W$
instructions per cycle, where $W$ is its **issue width**, and has several **functional units**
(integer ALUs, load/store units, floating-point adders and multipliers) to execute them. The
overlap between instructions of a single thread is called **instruction-level parallelism**
(**ILP**).

Width alone does nothing. Two instructions can run in the same cycle only if neither needs the
other's result. The program, not the hardware, decides how much ILP there is. So the first job
is to understand exactly when instruction $j$ must wait for instruction $i$.

| Year | Processor | Issue width | Notes |
|---|---|---|---|
| 1985 | MIPS R2000 | 1 | five-stage pipeline, like sys-240 |
| 1995 | Intel Pentium Pro | 3 | first mainstream out-of-order x86 |
| 2013 | Intel Haswell | 4 | |
| 2020 | Apple Firestorm (M1) | 8 | very large instruction window |
| 2023 | Intel Golden Cove | 6 | |

## Dependences: true, name and control

Take two instructions, $i$ before $j$ in program order. There are three ways they can be
tied together through registers:

| Dependence | Pattern | Example | Why $j$ must wait |
|---|---|---|---|
| **RAW** (read after write), a **true dependence** | $i$ writes $r$, $j$ reads $r$ | `fmul.d f3, f1, f2` then `fadd.d f0, f0, f3` | $j$ needs the *value* $i$ computes |
| **WAR** (write after read), an **anti-dependence** | $i$ reads $r$, $j$ writes $r$ | `fadd.d f0, f0, f3` then `fld f3, 8(x1)` | $j$ must not destroy $r$ before $i$ has read it |
| **WAW** (write after write), an **output dependence** | both write $r$ | `fld f1, 0(x1)` then `fld f1, 8(x1)` | the final value of $r$ must be $j$'s |

Only RAW carries data from one instruction to another. WAR and WAW are **name dependences**: they
exist only because the two instructions happen to use the same register *name*. If $j$ wrote its
result into a different register, the conflict would vanish. Keep that thought; it is the key to
the whole lesson.

A fourth kind, the **control dependence**, ties every instruction to the branches before it: an
instruction after a branch should only run if the branch goes its way. Lesson 3 deals with it by
predicting branches and executing speculatively. **Memory dependences** (a load reading an address
that an earlier store wrote) are RAW dependences through memory instead of registers; they are
harder because the addresses are not known until run time.

Here is a small model that will serve us for two lessons. It reads RISC-V-style instructions, finds
each one's destination and sources, and assigns a **latency**, the number of cycles from starting
to execute until the result can be used. The latencies are made up but typical of a modern core.

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

def parse(ins):
    """'fadd.d f4, f0, f2' -> ('fadd', 'f4', ['f0', 'f2']). x0 is never a dependency."""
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

def dependences(trace):
    """Every (i, j, kind, reg) between an instruction j and the nearest earlier i."""
    out = []
    for j in range(len(trace)):
        _, dj, sj = parse(trace[j])
        for i in range(j - 1, -1, -1):
            _, di, si = parse(trace[i])
            for r in sj:
                if r == di: out.append((i, j, "RAW", r))
            if dj and dj in si: out.append((i, j, "WAR", dj))
            if dj and dj == di: out.append((i, j, "WAW", dj))
    return out

code = ["fld f1, 0(x1)",
        "fld f2, 0(x2)",
        "fmul.d f3, f1, f2",
        "fadd.d f0, f0, f3",
        "fld f1, 8(x1)",
        "fld f2, 8(x2)",
        "fmul.d f3, f1, f2",
        "fadd.d f0, f0, f3"]
for i, j, kind, r in dependences(code):
    print(f"{kind}  {r:3} from {i}: {code[i]:18} to {j}: {code[j]}")
```

This is two iterations of a dot product, $s = \sum_k a_k b_k$. Look at how many dependences there
are, and how few are RAW. The second iteration's loads (`fld f1, 8(x1)`) have no true dependence on
the first iteration at all; they are held back only by the reuse of the names `f1`, `f2`, `f3`.
(The listing is slightly generous: it reports every earlier conflicting instruction, not only the
nearest one, which is fine for spotting them by eye.)

## The dataflow limit and the critical path

Suppose a machine had unlimited functional units, could fetch any number of instructions per
cycle, never mispredicted a branch, and had removed every name dependence. Each instruction could
then start the moment its sources were ready. This idealised machine executes the program as a
**dataflow graph**: nodes are instructions, edges are RAW dependences, and each edge carries the
producer's latency. The time it takes is the length of the longest path through the graph, the
**critical path**. No real machine can beat it, so it is called the **dataflow limit**.

$$ \text{start}_j = \max_{i \to j \text{ (RAW)}} \left(\text{start}_i + \text{lat}_i\right), \qquad
   T_{\text{dataflow}} = \max_j \left(\text{start}_j + \text{lat}_j\right), \qquad
   \text{ILP} = \frac{n}{T_{\text{dataflow}}}. $$

The model below computes this schedule. With `rename=False` it also respects WAR and WAW, as a
machine without renaming must: a writer may not start until every earlier reader of its destination
has started, and not before the previous writer has finished.

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def dataflow(trace, rename=True):
    """Earliest start and finish cycle of every instruction on an ideal machine."""
    start, finish = [], []
    last_writer, readers = {}, {}      # reg -> latest writer; reg -> readers since that write
    for j, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = 0
        for r in srcs:                                   # RAW: wait for the value
            if r in last_writer:
                s = max(s, finish[last_writer[r]])
        if not rename and dst:
            for i in readers.get(dst, []):               # WAR: let readers read first
                s = max(s, start[i] + 1)
            if dst in last_writer:                       # WAW: keep writes in order
                s = max(s, finish[last_writer[dst]])
        start.append(s)
        finish.append(s + LAT[kind])
        for r in srcs:
            readers.setdefault(r, []).append(j)
        if dst:
            last_writer[dst], readers[dst] = j, []
    return start, finish

def show(trace, rename=True):
    start, finish = dataflow(trace, rename)
    for ins, s, f in zip(trace, start, finish):
        print(f"{ins:20} start {s:3}  done {f:3}  " + " " * s + "#" * (f - s))
    T = max(finish)
    print(f"{len(trace)} instructions in {T} cycles: ILP = {len(trace) / T:.2f}\n")

code = ["fld f1, 0(x1)", "fld f2, 0(x2)", "fmul.d f3, f1, f2", "fadd.d f0, f0, f3",
        "fld f1, 8(x1)", "fld f2, 8(x2)", "fmul.d f3, f1, f2", "fadd.d f0, f0, f3"]
print("With renaming (true dependences only):")
show(code)
print("Without renaming (WAR and WAW respected too):")
show(code, rename=False)
```

With renaming, both iterations' loads and multiplies overlap completely, and only the chain of
additions into `f0` is serial: 8 instructions in 12 cycles. Without renaming, the second iteration
cannot load into `f1` until the first multiply has read it, and the whole second iteration slides
back: 21 cycles.

Even the renamed version has an ILP well below what an 8-wide machine could sustain. The culprit is
the `fadd` chain: every addition needs the previous sum. For $n$ elements, the additions alone take
$3n$ cycles, however wide the machine. The dot product, written the obvious way, is
**latency-bound**.

:::example Breaking the reduction chain with several accumulators
**Problem.** A dot product of 32 elements is written with one accumulator. How long does it take
on the ideal dataflow machine, and how much faster is it with 2, 4 or 8 accumulators (partial sums
added together at the end)?

**Plan.** Generate the instruction trace for each version, run it through `dataflow`, and compare
critical paths. Floating-point addition is not associative, so a compiler will not do this for you
unless you allow it (for example with `-ffast-math` in GCC or Clang); the results may differ in the
last bits.

**Solve.**

1. With one accumulator, every `fadd` depends on the previous one: a chain of 32 additions of
   latency 3, after the first product is ready (load 4 + multiply 5 = 9 cycles). Expect about
   $9 + 32 \times 3 = 105$ cycles.
2. With $k$ accumulators, accumulator $a$ takes the elements $a, a + k, a + 2k, \dots$, so each
   chain is $32 / k$ additions long, and the chains run side by side.
3. At the end, combine the $k$ partial sums pairwise, a tree of depth $\log_2 k$.

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def dataflow(trace, rename=True):
    start, finish = [], []
    last_writer, readers = {}, {}
    for j, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = 0
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])
        if not rename and dst:
            for i in readers.get(dst, []):
                s = max(s, start[i] + 1)
            if dst in last_writer:
                s = max(s, finish[last_writer[dst]])
        start.append(s)
        finish.append(s + LAT[kind])
        for r in srcs:
            readers.setdefault(r, []).append(j)
        if dst:
            last_writer[dst], readers[dst] = j, []
    return start, finish

def dot_trace(n, k):
    """Dot product of n elements with k accumulators f10, f11, ..."""
    tr = []
    for i in range(n):
        acc = f"f{10 + i % k}"
        tr += [f"fld f1, {8 * i}(x1)", f"fld f2, {8 * i}(x2)",
               "fmul.d f3, f1, f2", f"fadd.d {acc}, {acc}, f3"]
    accs = [f"f{10 + a}" for a in range(k)]
    while len(accs) > 1:                      # pairwise tree of final additions
        nxt = []
        for a, b in zip(accs[::2], accs[1::2]):
            tr.append(f"fadd.d {a}, {a}, {b}")
            nxt.append(a)
        if len(accs) % 2:
            nxt.append(accs[-1])
        accs = nxt
    return tr

print(" k  instrs  cycles(renamed)  ILP   cycles(no renaming)")
for k in (1, 2, 4, 8):
    tr = dot_trace(32, k)
    T = max(dataflow(tr)[1])
    T_nr = max(dataflow(tr, rename=False)[1])
    print(f"{k:2}  {len(tr):6}  {T:15}  {len(tr) / T:4.2f}  {T_nr:19}")
```

4. One accumulator: 105 cycles, as predicted. Four accumulators: 39 cycles. Eight: 30 cycles, an
   ILP of 4.5.

**Check.** With 8 accumulators each chain is 4 additions: $9 + 4 \times 3 = 21$ cycles, plus a
3-level tree of additions, $3 \times 3 = 9$: total 30. The last column shows the other half of the
story: *without renaming*, extra accumulators are useless (about 200 cycles in every case),
because every iteration reuses `f1`, `f2` and `f3` and the name dependences serialise everything.
Breaking a reduction into independent partial sums is one of the most effective hand
optimisations in numerical code; BLAS libraries and every fast `sum` implementation do it.
:::

## Register renaming

The renamed dataflow schedule assumed that name dependences cost nothing. Hardware makes that true
with **register renaming**: every time an instruction writes a register, it is given a fresh
**physical register** to write, from a pool much larger than the 32 **architectural registers**
that the instruction set names. A table, the **register alias table** (**RAT**), records which
physical register currently holds each architectural register's latest value. Sources are looked up
in the RAT; the destination gets a new physical register and the RAT is updated.

```text
architectural code           renamed code                RAT after (f1, f2, f3, f0)
fld    f1, 0(x1)             fld    p1, 0(x1)            p1  -   -   f0
fld    f2, 0(x2)             fld    p2, 0(x2)            p1  p2  -   f0
fmul.d f3, f1, f2            fmul.d p3, p1, p2           p1  p2  p3  f0
fadd.d f0, f0, f3            fadd.d p4, f0, p3           p1  p2  p3  p4
fld    f1, 8(x1)             fld    p5, 8(x1)            p5  p2  p3  p4
fld    f2, 8(x2)             fld    p6, 8(x2)            p5  p6  p3  p4
fmul.d f3, f1, f2            fmul.d p7, p5, p6           p5  p6  p7  p4
fadd.d f0, f0, f3            fadd.d p8, p4, p7           p5  p6  p7  p8
```

In the renamed code every physical register is written exactly once, so there can be no WAR or WAW
conflicts: only the true dependences survive. Here is renaming in a dozen lines:

```python run
def rename(trace):
    """Give every destination a fresh name p1, p2, ...; read sources through the RAT."""
    rat, out, nxt = {}, [], 1
    for ins in trace:
        op, rest = ins.split(None, 1)
        ops = [o.strip() for o in rest.replace("(", ",").replace(")", "").split(",")]
        is_store = op in {"sw", "sd", "fsd"}
        is_branch = op.startswith("b")
        # source operands are read through the table *before* the destination changes
        new = [rat.get(o, o) for o in ops]
        if not (is_store or is_branch) and ops[0] != "x0":
            new[0] = f"p{nxt}"
            rat[ops[0]] = new[0]
            nxt += 1
        if op in {"lw", "ld", "fld", "sw", "sd", "fsd"}:      # rebuild 'reg, off(base)'
            out.append(f"{op} {new[0]}, {new[1]}({new[2]})")
        else:
            out.append(f"{op} " + ", ".join(new))
    return out, rat

code = ["fld f1, 0(x1)", "fld f2, 0(x2)", "fmul.d f3, f1, f2", "fadd.d f0, f0, f3",
        "fld f1, 8(x1)", "fld f2, 8(x2)", "fmul.d f3, f1, f2", "fadd.d f0, f0, f3",
        "addi x1, x1, 16", "bne x1, x3, loop"]
renamed, rat = rename(code)
for a, b in zip(code, renamed):
    print(f"{a:22} ->  {b}")
print("final RAT:", rat)
```

Notice that `fld p1, 0(x1)` keeps `x1`, because `x1` had not been written yet: its value is still in
the architectural register. Notice also that `addi x1, x1, 16` reads the *old* `x1` and writes a new
physical register, so a later iteration's loads, once renamed, use the new value while this
iteration's loads keep the old one.

Two questions remain, and the next lesson answers both. When can a physical register be reused?
(Only when no instruction can still need its value: in practice, when a later write to the same
architectural register has *committed*.) And how do you recover if a branch was mispredicted and
the RAT now holds mappings made on the wrong path? (You keep checkpoints, or rebuild the table from
a committed copy.)

:::note Renaming in software
Compilers do their own renaming. Before register allocation, an optimising compiler represents a
program in **static single assignment** form (SSA), in which every variable is assigned exactly
once: the same idea as giving every result its own physical register. Name dependences then
reappear only when the register allocator maps the unlimited SSA values onto 32 real registers,
which is why hardware renaming is still needed.
:::

## Superscalar issue: in order or out of order

The dataflow limit assumes unlimited resources. A real processor fetches $W$ instructions per cycle
and has a limited view of the program. The crucial design choice is the order in which it
**issues** instructions to the functional units.

* An **in-order superscalar** issues up to $W$ consecutive instructions per cycle, but if one of
  them must wait for an operand, everything behind it waits too. It is simple, small and
  power-efficient (the "little" cores in phones, such as the Arm Cortex-A520, work this way).
* An **out-of-order** processor keeps a **window** of recent instructions, renamed, and each cycle
  issues *any* instructions in the window whose operands are ready, even if older ones are stuck.
  Results are still committed in program order (next lesson). The size of the window bounds how
  far ahead it can look; the instruction can only enter the window once an older one leaves it.

The model below runs both on the same trace. In the in-order model, instruction $i$ issues no earlier
than instruction $i - 1$, no earlier than one cycle after instruction $i - W$ (at most $W$ per cycle),
and only when its operands are ready. In the out-of-order model, instruction $i$ can be fetched at
cycle $\lfloor i / W \rfloor$, waits only for its operands, and can only enter the window once
instruction $i - \text{window}$ has committed (commit is in order: an instruction commits when it and
every older instruction have finished).

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def inorder_cycles(trace, width):
    issue, finish, last_writer = [], [], {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = issue[-1] if issue else 0                 # never before the previous one
        if i >= width:
            s = max(s, issue[i - width] + 1)          # at most `width` per cycle
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])    # operands ready
        issue.append(s)
        finish.append(s + LAT[kind])
        if dst:
            last_writer[dst] = i
    return max(finish)

def ooo_cycles(trace, width, window):
    finish, commit, last_writer = [], [], {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = i // width                                # fetched and renamed
        if i >= window:
            s = max(s, commit[i - window])            # wait for a free window slot
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])    # only true dependences (renamed)
        finish.append(s + LAT[kind])
        commit.append(max(finish[-1], commit[-1] if commit else 0))
        if dst:
            last_writer[dst] = i
    return commit[-1]

def dot_trace(n, k):
    tr = []
    for i in range(n):
        acc = f"f{10 + i % k}"
        tr += [f"fld f1, {8 * i}(x1)", f"fld f2, {8 * i}(x2)",
               "fmul.d f3, f1, f2", f"fadd.d {acc}, {acc}, f3"]
    accs = [f"f{10 + a}" for a in range(k)]
    while len(accs) > 1:
        nxt = []
        for a, b in zip(accs[::2], accs[1::2]):
            tr.append(f"fadd.d {a}, {a}, {b}")
            nxt.append(a)
        if len(accs) % 2:
            nxt.append(accs[-1])
        accs = nxt
    return tr

for k in (1, 4):
    tr = dot_trace(32, k)
    n = len(tr)
    print(f"dot product, 32 elements, {k} accumulator(s): {n} instructions")
    for w in (1, 2, 4):
        t_in = inorder_cycles(tr, w)
        row = f"  width {w}: in-order IPC {n / t_in:4.2f} | out-of-order IPC"
        for win in (8, 32, 128):
            row += f"  window {win:3}: {n / ooo_cycles(tr, w, win):4.2f}"
        print(row)
```

Read the table carefully; it contains most of this module in miniature.

1. **In-order, any width: IPC below 0.5.** Every `fmul` waits 4 cycles for its loads and every `fadd`
   waits 5 for its multiply, and everything behind it waits too. Extra width barely helps, and four
   accumulators do not help at all, because the parallelism is there but the in-order machine cannot
   reach past the stalled instruction.
2. **Out-of-order with a small window (8): IPC about 0.9.** It can overlap only two iterations, not
   enough to hide the latencies.
3. **Out-of-order, one accumulator: stuck at 1.22** however wide or deep, the dataflow limit set by
   the `fadd` chain.
4. **Out-of-order, four accumulators, wide and deep: 2.67.** Now the program has ILP *and* the
   machine can see far enough to find it.

Hardware and software must cooperate: the out-of-order core finds parallelism the code contains, but
cannot create parallelism the code does not.

:::example Scheduling for an in-order dual-issue core
**Problem.** An in-order, 2-wide core runs this loop body (one iteration of $y_k = a \cdot x_k + y_k$,
the **SAXPY** kernel, with $a$ in `f0`). How many cycles does one iteration take, and can you reorder
it to run faster?

```text
fld    f1, 0(x1)      # x[k]
fmul.d f2, f0, f1     # a * x[k]
fld    f3, 0(x2)      # y[k]
fadd.d f4, f2, f3
fsd    f4, 0(x2)
addi   x1, x1, 8
addi   x2, x2, 8
```

**Plan.** Use the in-order rule: an instruction issues when its operands are ready, never before its
predecessor, at most two per cycle. Then hoist independent instructions (the second load, the
pointer increments) to fill the waiting slots, being careful with the addresses.

**Solve.**

1. Cycle 0: `fld f1`. `fmul` needs `f1`, ready at cycle 4, and it blocks everything behind it.
2. Cycle 4: `fmul` and `fld f3` (dual issue). `fadd` needs `f2`, ready at 9.
3. Cycle 9: `fadd`; cycle 12: `fsd` and the first `addi`; cycle 13: the second `addi`. All done after 14 cycles.
4. Reorder: issue both loads first, so the `y` load hides under the `x` load. Move the `addi`
   instructions up too, but adjust the store's offset, because `x2` has already been incremented:
   `fsd f4, -8(x2)`.

```python run
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def inorder_schedule(trace, width):
    issue, finish, last_writer = [], [], {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = issue[-1] if issue else 0
        if i >= width:
            s = max(s, issue[i - width] + 1)
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])
        issue.append(s)
        finish.append(s + LAT[kind])
        if dst:
            last_writer[dst] = i
    return issue, finish

def report(name, trace):
    issue, finish = inorder_schedule(trace, 2)
    print(name)
    for ins, s in zip(trace, issue):
        print(f"   cycle {s:2}: {ins}")
    print(f"   all done after {max(finish)} cycles\n")

original = ["fld f1, 0(x1)", "fmul.d f2, f0, f1", "fld f3, 0(x2)", "fadd.d f4, f2, f3",
            "fsd f4, 0(x2)", "addi x1, x1, 8", "addi x2, x2, 8"]
scheduled = ["fld f1, 0(x1)", "fld f3, 0(x2)", "addi x1, x1, 8", "addi x2, x2, 8",
             "fmul.d f2, f0, f1", "fadd.d f4, f2, f3", "fsd f4, -8(x2)"]
report("original", original)
report("scheduled", scheduled)
```

**Check.** 14 cycles become only 13: the chain load → multiply → add → store is
$4 + 5 + 3 + 1 = 13$ cycles and no reordering inside one iteration can shorten it. The gain from
hoisting is small here (the y load and the increments were already hidden). To go faster on an
in-order core the compiler must **unroll** the loop, putting several iterations' worth of
independent loads and multiplies side by side, and then schedule them (an exercise below asks you to
measure this). This is exactly what out-of-order hardware does automatically, across iterations, at
run time. **VLIW** (very long instruction word) machines, such as Intel's Itanium and many digital
signal processors, take the software route to its extreme: the compiler packs independent operations
into wide instruction bundles and the hardware does no scheduling at all.
:::

## The limits of ILP

If an infinitely wide machine with a perfect predictor and infinite window reached the dataflow limit,
how much ILP would real programs show? David Wall's classic study *Limits of Instruction-Level
Parallelism* (1991) and the experiments in Hennessy and Patterson's *Computer Architecture: A
Quantitative Approach* (chapter 3) give a consistent answer:

* With *perfect* everything, scientific codes show ILP in the hundreds and integer codes in the tens.
* With a realistic branch predictor, a window of a few hundred instructions and realistic memory
  latencies, the number falls to roughly 3 to 8 for integer programs.

The walls are the ones you met in this lesson, plus two more:

| Limit | Why | What helps |
|---|---|---|
| True dependences | chains like the reduction above | algorithm and code changes |
| Window size | the machine sees only $N$ instructions ahead | bigger ROB and schedulers (lesson 2) |
| Branches | about one instruction in five is a branch; each misprediction throws away the window | better predictors (lesson 3) |
| Memory | a cache miss to DRAM costs 200 or more cycles | caches, prefetching, memory-level parallelism |
| Power and complexity | wake-up logic, rename ports and bypasses grow faster than linearly with width | stop scaling width; go multicore (lesson 4) |

By the mid-2000s, chip designers concluded that squeezing more ILP from one thread was costing too
much power for too little return. The extra transistors went into *more cores* (thread-level
parallelism, lesson 4), *wider vector units* and *GPUs* (data-level parallelism, lesson 6), and
*specialised hardware* (lesson 7). ILP did not stop mattering: today's best cores still push width
and window size every generation. But it stopped being the only answer.

:::warning Common mistakes
1. **Treating every dependence as real.** WAR and WAW are name dependences; renaming removes them.
   Only RAW (and memory RAW) limits the dataflow schedule.
2. **Reading the dependence backwards.** "Read after write" means the *later* instruction reads what
   the *earlier* one wrote. If $j$ reads and $i$ writes with $i$ *after* $j$, that is WAR, not RAW.
3. **Equating width with speed.** An 8-wide core on a latency-bound chain gains nothing over a 1-wide
   one. Compute the critical path before you count functional units.
4. **Forgetting the latency of the start of a chain.** In the reduction, the first addition can only
   start when the first product exists (load + multiply), which adds a fixed cost to every version.
5. **Assuming the compiler will split a floating-point reduction.** Floating-point addition is not
   associative, so a compiler keeps your order unless you permit reassociation.
6. **Moving an instruction past one that changes its operand.** When you hoist `addi x2, x2, 8` above
   the store that uses `x2`, the store's offset must change; a dependence was there, through `x2`.
:::

:::quiz Quick check
- q: "Instruction 1 is `fmul.d f3, f1, f2` and instruction 2 is `fld f1, 8(x1)`. What dependence does instruction 2 have on instruction 1?"
  options: ["RAW on `f1`", "WAR on `f1`", "WAW on `f1`", "None"]
  answer: B
  solution: |
    1. Instruction 1 *reads* `f1`; instruction 2, later, *writes* `f1`.
    2. Write after read is an anti-dependence, WAR.
    3. It is not RAW (that would need the later instruction to read what the earlier wrote) and not WAW (instruction 1 does not write `f1`). Renaming removes it.
- q: "On an ideal dataflow machine, a chain of 10 dependent `fadd` instructions of latency 3, with all inputs ready at cycle 0, takes how many cycles?"
  options: ["3", "10", "13", "30"]
  answer: D
  solution: |
    1. Each `fadd` must wait for the previous one's result.
    2. So they run one after another, each taking 3 cycles: $10 \times 3 = 30$.
    3. Unlimited width does not help a chain; 3 would be the time of one addition, 10 assumes latency 1, 13 adds instead of multiplies.
- q: "Which of these does register renaming eliminate? Select all that apply."
  type: multi
  options: ["WAR dependences through registers", "WAW dependences through registers", "RAW dependences through registers", "Control dependences on branches"]
  answer: [A, B]
  solution: |
    1. Renaming gives each write a fresh physical register, so a later write can no longer clobber a value someone still has to read (WAR) or reorder two writes to one name (WAW).
    2. RAW is a true flow of data: the consumer needs the producer's value whatever it is called.
    3. Control dependences are handled by branch prediction and speculation, not renaming.
- q: "An out-of-order core, 4 wide, with a 256-entry window, runs a single dot-product reduction with one accumulator. What limits its IPC?"
  options: ["The issue width", "The window size", "The latency chain of the additions", "The number of architectural registers"]
  answer: C
  solution: |
    1. Every addition needs the previous partial sum, so additions finish at most one every `fadd`-latency cycles.
    2. The window can see many iterations ahead and the loads and multiplies run early, but the chain sets the pace: the dataflow limit.
    3. Width and window are not the bottleneck; architectural registers are removed from the picture by renaming.
:::

## Exercises

The exercises use the `parse` helper and the latency table `LAT` from this lesson; they are included
in each starter.

:::exercise [easy] Name that dependence
Write `classify(first, second)` that returns the set of dependences that `second` (later in program
order) has on `first`: any of `"RAW"`, `"WAR"`, `"WAW"`.

```python starter
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def classify(first, second):
    # your code here
    pass
```

```python tests
assert classify("fmul.d f3, f1, f2", "fadd.d f0, f0, f3") == {"RAW"}
assert classify("fadd.d f0, f0, f3", "fld f3, 8(x1)") == {"WAR"}
assert classify("fld f1, 0(x1)", "fld f1, 8(x1)") == {"WAW"}
assert classify("add x1, x2, x3", "add x1, x1, x2") == {"RAW", "WAW"}
assert classify("add x1, x1, x2", "add x1, x1, x2") == {"RAW", "WAR", "WAW"}
assert classify("add x0, x1, x2", "add x3, x0, x0") == set(), "x0 carries no dependence"
assert classify("fsd f4, 0(x2)", "addi x2, x2, 8") == {"WAR"}
assert classify("add x5, x6, x7", "sub x8, x9, x10") == set()
```

:::solution
```python
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def classify(first, second):
    _, d1, s1 = parse(first)
    _, d2, s2 = parse(second)
    deps = set()
    if d1 and d1 in s2:
        deps.add("RAW")          # second reads what first wrote
    if d2 and d2 in s1:
        deps.add("WAR")          # second overwrites what first read
    if d1 and d1 == d2:
        deps.add("WAW")          # both write the same name
    return deps
```
Each test compares a destination with sources or with the other destination. `parse` already drops
`x0`, so writes to `x0` create no dependences. The fourth and fifth tests show that one pair can have
several dependences at once: `add x1, x1, x2` after itself reads the old `x1` (RAW), overwrites a
name the first one read (WAR) and writes the same name (WAW).
:::
:::

:::exercise [easy] How many accumulators?
A core has `units` fully pipelined floating-point adders, each able to start one addition per cycle,
with latency `latency`. To keep all of them busy on a long sum, every cycle needs `units` additions
whose inputs are ready. Write `accumulators_needed(latency, units)` returning the smallest number of
independent accumulators that keeps all the adders busy, and `sum_cycles(n, latency, k)` returning
the cycles for the $n$ additions of a long sum with `k` accumulators on *one* adder, ignoring the
final combining step: each accumulator's chain is a sequence of additions `latency` apart, the adder
can start one per cycle, so the time is the larger of $n$ and $\lceil n/k \rceil \times$ `latency`.

```python starter
def accumulators_needed(latency, units):
    pass

def sum_cycles(n, latency, k):
    pass
```

```python tests
assert accumulators_needed(3, 1) == 3
assert accumulators_needed(4, 2) == 8, "two adders, 4 cycles each: 8 additions in flight"
assert accumulators_needed(1, 1) == 1
assert sum_cycles(100, 3, 1) == 300, "one chain: latency-bound"
assert sum_cycles(100, 3, 3) == 102
assert sum_cycles(100, 3, 4) == 100, "enough accumulators: throughput-bound"
assert sum_cycles(7, 4, 2) == 16
```

:::solution
```python
import math

def accumulators_needed(latency, units):
    return latency * units

def sum_cycles(n, latency, k):
    return max(n, math.ceil(n / k) * latency)
```
This is **Little's law** from queueing theory: the number of operations in flight equals the rate
times the latency. To start `units` additions every cycle when each takes `latency` cycles, you need
`latency * units` independent additions in flight, hence that many independent chains. Intel's recent
cores have two FMA units of latency 4, so a fast sum needs 8 accumulators (of vectors, in practice),
which is exactly what optimised BLAS kernels use. With fewer accumulators the time is set by the
chain length; with enough, by the one-per-cycle throughput.
:::
:::

:::exercise [medium] The dataflow limit
Write `critical_path(trace)` returning the number of cycles that the trace takes on the ideal dataflow
machine with renaming (only RAW dependences matter; latencies from `LAT`; the first instructions start
at cycle 0). Memory dependences are ignored.

```python starter
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def critical_path(trace):
    # your code here
    pass
```

```python tests
assert critical_path(["add x1, x2, x3"]) == 1
assert critical_path(["fld f1, 0(x1)", "fmul.d f2, f1, f1", "fadd.d f3, f2, f2"]) == 12
assert critical_path(["fld f1, 0(x1)", "fld f2, 8(x1)", "fld f3, 16(x1)"]) == 4, "independent"
assert critical_path(["fadd.d f0, f0, f1"] * 10) == 30
assert critical_path(["fld f1, 0(x1)", "fmul.d f3, f1, f1", "fld f1, 8(x1)", "fadd.d f4, f1, f1"]) == 9, \
    "the second load does not wait for the multiply (renamed)"
assert critical_path(["fdiv.d f1, f2, f3", "fadd.d f4, f5, f6", "fadd.d f7, f4, f1"]) == 23
```

:::hint
Keep a dictionary from register name to the cycle at which its latest value is ready. For each
instruction, its start is the largest ready time among its sources (0 if none); its result is ready
`LAT[kind]` cycles later. The answer is the largest finish time.
:::

:::solution
```python
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def critical_path(trace):
    ready = {}                       # register -> cycle its latest value is available
    end = 0
    for ins in trace:
        kind, dst, srcs = parse(ins)
        start = max((ready.get(r, 0) for r in srcs), default=0)
        finish = start + LAT[kind]
        if dst:
            ready[dst] = finish      # later readers see this (renamed) value
        end = max(end, finish)
    return end
```
Overwriting `ready[dst]` is renaming in disguise: a later reader of `f1` sees only the newest writer,
and the newest writer does not wait for anyone who read the old `f1`. In the fifth test the second
load starts at cycle 0 and the `fadd` finishes at 4 + 3 = 7, while the multiply finishes at 9, so the
answer is 9. The last test's critical path runs through the divide: 20 + 3 = 23.
:::
:::

:::exercise [medium] Rename a trace
Write `rename(trace)` that returns the renamed trace as a list of strings, as in the lesson: each
destination (except `x0`, stores and branches, which write no register) gets a fresh name `p1`, `p2`,
... in order, and every source is replaced by the physical name of its latest writer if it has one.
Keep the formatting `op a, b, c` and `op a, off(base)` for loads and stores.

```python starter
def rename(trace):
    # your code here
    pass
```

```python tests
out = rename(["fld f1, 0(x1)", "fld f2, 0(x2)", "fmul.d f3, f1, f2", "fadd.d f0, f0, f3",
              "fld f1, 8(x1)", "fmul.d f3, f1, f2"])
assert out == ["fld p1, 0(x1)", "fld p2, 0(x2)", "fmul.d p3, p1, p2", "fadd.d p4, f0, p3",
               "fld p5, 8(x1)", "fmul.d p6, p5, p2"], out
out = rename(["addi x1, x1, 8", "sd x5, 0(x1)", "bne x1, x2, loop", "add x0, x1, x1", "add x3, x1, x0"])
assert out == ["addi p1, x1, 8", "sd x5, 0(p1)", "bne p1, x2, loop", "add x0, p1, p1", "add p2, p1, x0"], out
assert rename([]) == []
```

:::hint
Split off the opcode, then split the operand list on commas after turning `off(base)` into
`off, base`. Translate the sources through a dictionary *first*, then allocate the destination's new
name and update the dictionary. For a load, the operands are `[dst, off, base]`; for a store,
`[src, off, base]` with no destination.
:::

:::solution
```python
def rename(trace):
    rat, out, nxt = {}, [], 1
    for ins in trace:
        op, rest = ins.split(None, 1)
        ops = [o.strip() for o in rest.replace("(", ",").replace(")", "").split(",")]
        writes = not (op in {"sw", "sd", "fsd"} or op.startswith("b")) and ops[0] != "x0"
        new = [rat.get(o, o) for o in ops]       # read sources through the table
        if writes:
            new[0] = f"p{nxt}"
            rat[ops[0]] = new[0]
            nxt += 1
        if op in {"lw", "ld", "fld", "sw", "sd", "fsd"}:
            out.append(f"{op} {new[0]}, {new[1]}({new[2]})")
        else:
            out.append(f"{op} " + ", ".join(new))
    return out
```
Looking up all operands through the table is harmless for immediates and labels (`8`, `loop`), which
are never keys. For an instruction that writes, the destination slot's looked-up value is then
replaced by the fresh name. Doing the lookups before updating the table is essential: in
`addi x1, x1, 8` the source must be the *old* `x1`. A write to `x0` is discarded, so it gets no new
name, and later readers of `x0` still see `x0`.
:::
:::

:::exercise [hard] Unroll and schedule for an in-order core
On the in-order 2-wide core of the worked example, one SAXPY iteration took 13 to 14 cycles. Write
`saxpy_unrolled(u)` that returns the instructions of `u` iterations unrolled and scheduled for that
core: all `2u` loads first (`x` and `y` elements at offsets `0, 8, 16, ...`), then the `u` multiplies,
then the `u` adds, then the `u` stores, then one `addi x1, x1, 8u` and one `addi x2, x2, 8u` at the
end. Use registers `f1..` without reuse so that there are no name conflicts: iteration `k` uses
`f{4k+1}` for `x`, `f{4k+2}` for `a*x`, `f{4k+3}` for `y`, `f{4k+4}` for the sum; `a` is in `f0`.
Use the in-order model (provided) to check that 4 iterations take far fewer than 4 × 14 cycles.

```python starter
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def inorder_cycles(trace, width):
    issue, finish, last_writer = [], [], {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = issue[-1] if issue else 0
        if i >= width:
            s = max(s, issue[i - width] + 1)
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])
        issue.append(s)
        finish.append(s + LAT[kind])
        if dst:
            last_writer[dst] = i
    return max(finish)

def saxpy_unrolled(u):
    # your code here
    pass
```

```python tests
t1 = saxpy_unrolled(1)
assert t1 == ["fld f1, 0(x1)", "fld f3, 0(x2)", "fmul.d f2, f0, f1", "fadd.d f4, f2, f3",
              "fsd f4, 0(x2)", "addi x1, x1, 8", "addi x2, x2, 8"], t1
t4 = saxpy_unrolled(4)
assert len(t4) == 4 * 5 + 2
assert t4[2] == "fld f5, 8(x1)" and t4[3] == "fld f7, 8(x2)", t4[:4]
assert "fsd f16, 24(x2)" in t4 and t4[-1] == "addi x2, x2, 32"
c4 = inorder_cycles(t4, 2)
assert c4 <= 20, f"4 unrolled iterations should take at most 20 cycles, got {c4}"
assert inorder_cycles(saxpy_unrolled(8), 2) / 8 < 3.5, "per-iteration cost keeps falling"
```

:::hint
Build four lists (loads, multiplies, adds, stores) in one loop over `k`, then concatenate them. The
loads for iteration `k` are `fld f{4k+1}, {8k}(x1)` and `fld f{4k+3}, {8k}(x2)`. Because the stores
come before the `addi` instructions, their offsets are simply `8k`.
:::

:::solution
```python
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def inorder_cycles(trace, width):
    issue, finish, last_writer = [], [], {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = issue[-1] if issue else 0
        if i >= width:
            s = max(s, issue[i - width] + 1)
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])
        issue.append(s)
        finish.append(s + LAT[kind])
        if dst:
            last_writer[dst] = i
    return max(finish)

def saxpy_unrolled(u):
    loads, muls, adds, stores = [], [], [], []
    for k in range(u):
        x, ax, y, s = (f"f{4 * k + i}" for i in (1, 2, 3, 4))
        loads += [f"fld {x}, {8 * k}(x1)", f"fld {y}, {8 * k}(x2)"]
        muls.append(f"fmul.d {ax}, f0, {x}")
        adds.append(f"fadd.d {s}, {ax}, {y}")
        stores.append(f"fsd {s}, {8 * k}(x2)")
    return loads + muls + adds + stores + [f"addi x1, x1, {8 * u}", f"addi x2, x2, {8 * u}"]

for u in (1, 2, 4, 8):
    c = inorder_cycles(saxpy_unrolled(u), 2)
    print(f"unroll {u}: {c} cycles, {c / u:.2f} per iteration")
```
Unrolled 4 times, the loop takes 17 cycles, about 4.25 per iteration instead of 14; unrolled 8 times,
22 cycles, 2.75 per iteration. The long latencies are paid once per *group* of iterations instead of once
per iteration, because the in-order core finds a stream of independent instructions in front of it.
The price is code size and registers: 8 iterations already use 32 floating-point registers, all that
RISC-V has. That register pressure is one reason out-of-order hardware, with its hundreds of
physical registers, wins on general code.
:::
:::

:::exercise [hard] How big a window?
Using the out-of-order model from the lesson (fetch `width` per cycle, wait for operands, enter the
window only when instruction `i - window` has committed, commit in order), write
`min_window(trace, width, target_ipc)` returning the smallest window size (a positive integer, at most
`len(trace)`) whose IPC is at least `target_ipc`, or `None` if even a window of `len(trace)` cannot
reach it. IPC is `len(trace) / cycles` where cycles is the commit time of the last instruction.

```python starter
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def ooo_cycles(trace, width, window):
    # copy the model from the lesson
    pass

def min_window(trace, width, target_ipc):
    # your code here
    pass
```

```python tests
loads = [f"fld f{i % 30 + 1}, {8 * i}(x1)" for i in range(64)]
assert abs(len(loads) / ooo_cycles(loads, 4, 64) - 64 / 19) < 1e-9
assert min_window(loads, 4, 2.0) == 9
assert min_window(loads, 1, 0.9) == 4
assert min_window(["fadd.d f0, f0, f1"] * 20, 4, 0.5) is None, "a chain never reaches IPC 0.5"
mixed = []
for i in range(16):
    mixed += [f"fld f1, {8 * i}(x1)", "fmul.d f2, f1, f1", f"fadd.d f{10 + i % 4}, f{10 + i % 4}, f2"]
w = min_window(mixed, 4, 1.5)
assert w is not None and ooo_cycles(mixed, 4, w) <= len(mixed) / 1.5
assert w == 1 or ooo_cycles(mixed, 4, w - 1) > len(mixed) / 1.5
```

:::hint
IPC does not always grow strictly with the window in a model like this, so do not binary-search:
just try windows 1, 2, 3, ... in turn and return the first that reaches the target.
:::

:::solution
```python
LAT = {"int": 1, "load": 4, "store": 1, "fadd": 3, "fmul": 5, "fdiv": 20, "branch": 1}
LOADS, STORES = {"lw", "ld", "fld"}, {"sw", "sd", "fsd"}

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

def ooo_cycles(trace, width, window):
    finish, commit, last_writer = [], [], {}
    for i, ins in enumerate(trace):
        kind, dst, srcs = parse(ins)
        s = i // width
        if i >= window:
            s = max(s, commit[i - window])
        for r in srcs:
            if r in last_writer:
                s = max(s, finish[last_writer[r]])
        finish.append(s + LAT[kind])
        commit.append(max(finish[-1], commit[-1] if commit else 0))
        if dst:
            last_writer[dst] = i
    return commit[-1]

def min_window(trace, width, target_ipc):
    for w in range(1, len(trace) + 1):
        if len(trace) / ooo_cycles(trace, width, w) >= target_ipc:
            return w
    return None
```
For a stream of independent loads of latency 4 at width 4, a window of 9 gives IPC $64/32 = 2$, and
the window needed for full width grows with the latency: by Little's law, to sustain IPC $I$ with
latency $L$ you need about $I \times L$ instructions in flight. That is why cores that must tolerate
cache misses of hundreds of cycles have windows of several hundred instructions (Apple's M1
reportedly over 600), and why even those cannot hide a DRAM miss completely.
:::
:::

:::summary
- **ILP** is the parallelism among instructions of one thread; a **superscalar** core issues up to $W$ instructions per cycle, but only the program's dependences decide how many can actually run together.
- **RAW** is a true dependence (data flows); **WAR** and **WAW** are **name dependences** caused by reusing register names; branches add **control dependences**.
- The **dataflow limit** is the critical path through the RAW graph weighted by latencies; $\text{ILP} = n / T_{\text{dataflow}}$. A reduction chain is latency-bound; independent accumulators break it, needing about latency × units of them.
- **Register renaming** maps architectural registers to fresh **physical registers** through a **register alias table**, removing WAR and WAW.
- **In-order** superscalars stall behind the first waiting instruction and need compiler scheduling and **loop unrolling**; **out-of-order** cores search a **window** of instructions, whose size must cover latency × issue rate.
- Real ILP is limited by true dependences, window size, branch mispredictions, memory latency and power, which is why designers turned to multicore, vectors, GPUs and accelerators.
:::
