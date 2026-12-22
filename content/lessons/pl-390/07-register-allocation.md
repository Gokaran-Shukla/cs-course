---
title: "Register allocation"
minutes: 95
objectives:
  - "Compute liveness by backward dataflow analysis over a control-flow graph, to a fixed point"
  - "Build an interference graph and explain why register allocation is graph colouring"
  - "Implement Chaitin-Briggs allocation: simplify, select, and spill by cost"
  - "Respect the calling convention when allocating, and compare graph colouring with linear scan"
  - "Measure the effect of register allocation on a simulator"
---

The naive code generator of lesson 6 runs the Collatz program below in 16,528 instructions, 7,978
of them loads and stores. Give the same code generator just three registers to keep variables in,
and it runs in 8,889 instructions with 248 memory accesses: almost twice as fast, with thirty times
less memory traffic, and nothing else changed. On a real processor, where a load that misses the
cache costs a hundred cycles, the difference is larger still. No other single phase of a compiler
matters as much for speed. The problem is that a function may have hundreds of variables and
temporaries while RISC-V gives you about two dozen usable registers, so the allocator must decide
which values share a register, and which must live in memory. This lesson solves it the classic
way: work out which values are needed at the same time (**liveness**), draw a graph of the
conflicts (**interference**), and **colour** it with as many colours as there are registers.

## Liveness

Two variables can share a register if their values are never needed at the same time. "Needed"
has a precise meaning: a variable is **live** at a point in the program if its current value may
be read later, along some path, before it is overwritten. Otherwise it is **dead**, and its
register can be reused.

Liveness flows **backwards**. Just before an instruction, the live variables are those the
instruction reads, plus those live after it that it does not write:

$$\text{live}_{\text{before}} = \text{uses} \cup (\text{live}_{\text{after}} - \text{defs})$$

For a whole basic block B, the same rule applied through the block gives two summary sets:
$\text{use}[B]$, the variables read in B before any write in B, and $\text{def}[B]$, the variables
written in B. Then, for the CFG:

$$
\text{out}[B] = \bigcup_{S \in \text{succ}(B)} \text{in}[S],
\qquad
\text{in}[B] = \text{use}[B] \cup (\text{out}[B] - \text{def}[B]).
$$

A variable is live at the end of B if *some* successor needs it (hence the union: liveness is a
"may" property). Loops make the equations circular, since a loop body's `out` depends on the
header's `in`, which depends on the body. As with FIRST and FOLLOW in lesson 3, the cure is
**iteration to a fixed point**: start with all sets empty, apply the equations to every block,
and repeat until nothing changes. The sets only grow, and there are finitely many variables, so
the iteration ends. Visiting blocks in reverse order speeds it up, because information flows
backwards.

Here is the analysis on the Collatz function, whose three-address code (from lesson 5's lowering)
is written out in the program:

```python run
import re
def operand(tok):
    tok = tok.strip()
    return int(tok) if re.fullmatch(r"-?\d+", tok) else tok

def read_tac(text):
    """Parse the printed form back into instruction tuples."""
    funcs = []
    for line in text.strip().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        if m := re.fullmatch(r"function (\w+)\((.*)\):", line):
            funcs.append((m[1], [p.strip() for p in m[2].split(",") if p.strip()], []))
            continue
        code = funcs[-1][2]
        if m := re.fullmatch(r"(\w+):", line):                  code.append(("label", m[1]))
        elif m := re.fullmatch(r"goto (\w+)", line):            code.append(("jump", m[1]))
        elif m := re.fullmatch(r"if (\S+) goto (\w+) else (\w+)", line):
            code.append(("cjump", operand(m[1]), m[2], m[3]))
        elif m := re.fullmatch(r"return (\S+)", line):          code.append(("ret", operand(m[1])))
        elif m := re.fullmatch(r"(\S+) = call (\w+)\((.*)\)", line):
            code.append(("call", m[1], m[2], [operand(a) for a in m[3].split(",") if a.strip()]))
        elif m := re.fullmatch(r"(\S+) = phi\((.*)\)", line):
            code.append(("phi", m[1], {k.strip(): operand(v) for k, v in
                                        (p.split(":") for p in m[2].split(","))}))
        elif m := re.fullmatch(r"(\S+) = (\S+) (\S+) (\S+)", line):
            code.append(("bin", m[1], m[3], operand(m[2]), operand(m[4])))
        elif m := re.fullmatch(r"(\S+) = ([-!])(\S+)", line):
            code.append(("un", m[1], m[2], operand(m[3])))
        elif m := re.fullmatch(r"(\S+) = (\S+)", line):         code.append(("copy", m[1], operand(m[2])))
        else: raise SyntaxError(f"cannot read TAC line {line!r}")
    return funcs

TERMINATORS = ("jump", "cjump", "ret")

def to_blocks(code):
    """Split a function's code into basic blocks: {label: [instructions]} in order."""
    blocks, current, label = {}, None, None
    for ins in code:
        if ins[0] == "label":
            if current is not None and (not current or current[-1][0] not in TERMINATORS):
                current.append(("jump", ins[1]))           # make fall-through explicit
            label, current = ins[1], []
            blocks[label] = current
        else:
            if current is None:
                label, current = "entry", []
                blocks[label] = current
            if current and current[-1][0] in TERMINATORS:
                continue                                      # unreachable: after a jump/return
            current.append(ins)
    for b in blocks.values():
        if not b or b[-1][0] not in TERMINATORS:
            b.append(("ret", 0))
    # keep only blocks reachable from the entry
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen:
            seen.add(b); stack += successors(blocks[b])
    return {l: b for l, b in blocks.items() if l in seen}

def successors(block):
    last = block[-1]
    if last[0] == "jump":  return [last[1]]
    if last[0] == "cjump": return [last[2], last[3]]
    return []

def predecessors(blocks):
    preds = {l: [] for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            preds[s].append(l)
    return preds

def reverse_postorder(blocks):
    order, seen = [], set()
    def dfs(b):
        seen.add(b)
        for s in successors(blocks[b]):
            if s not in seen: dfs(s)
        order.append(b)
    dfs(next(iter(blocks)))
    return order[::-1]

def defs(ins):
    return [ins[1]] if ins[0] in ("copy", "bin", "un", "call", "phi") else []
def uses(ins):
    op = ins[0]
    if op == "copy":  xs = [ins[2]]
    elif op == "bin": xs = [ins[3], ins[4]]
    elif op == "un":  xs = [ins[3]]
    elif op == "call": xs = list(ins[3])
    elif op in ("cjump", "ret"): xs = [ins[1]]
    elif op == "phi": xs = list(ins[2].values())
    else: xs = []
    return [x for x in xs if isinstance(x, str)]

def liveness(blocks):
    """Live-in and live-out sets of every block (backward dataflow, iterate to a fixed point)."""
    use, kill = {}, {}
    for l, b in blocks.items():
        u, k = set(), set()
        for ins in b:
            u |= {x for x in uses(ins) if x not in k}
            k |= set(defs(ins))
        use[l], kill[l] = u, k
    live_in = {l: set() for l in blocks}; live_out = {l: set() for l in blocks}
    changed = True
    while changed:
        changed = False
        for l in reversed(list(blocks)):
            out = set().union(*(live_in[s] for s in successors(blocks[l])))
            inn = use[l] | (out - kill[l])
            if out != live_out[l] or inn != live_in[l]:
                live_out[l], live_in[l], changed = out, inn, True
    return live_in, live_out

PROG = """
function main():
    total = 0
    k = 1
    goto L7
L7:
    t8 = k <= 30
    if t8 goto L8 else L9
L8:
    t9 = call collatz(k)
    t10 = total + t9
    total = t10
    t11 = k + 1
    k = t11
    goto L7
L9:
    return total
function collatz(n):
    steps = 0
    goto L1
L1:
    t1 = n != 1
    if t1 goto L2 else L3
L2:
    t2 = n % 2
    t3 = t2 == 0
    if t3 goto L4 else L6
L4:
    t4 = n / 2
    n = t4
    goto L5
L6:
    t5 = 3 * n
    t6 = t5 + 1
    n = t6
    goto L5
L5:
    t7 = steps + 1
    steps = t7
    goto L1
L3:
    return steps
"""
name, params, code = read_tac(PROG)[1]                   # collatz
blocks = to_blocks(code)
live_in, live_out = liveness(blocks)
for l in blocks:
    print(f"{l:6} live-in {sorted(live_in[l])!s:22} live-out {sorted(live_out[l])}")
print("\nInside block L6, walking backwards from its live-out set:")
live = set(live_out["L6"])
for ins in reversed(blocks["L6"]):
    print(f"   live after: {sorted(live)!s:20} {ins}")
    live = (live - set(defs(ins))) | set(uses(ins))
print(f"   live before the block: {sorted(live)}")
```

`n` and `steps` are live everywhere in the loop, as you would expect: both are read on later
iterations. The temporaries live only for an instruction or two. Inside `L6`, walking backwards,
`t6` is live between its definition and the copy `n = t6`; `t5` between its definition and its use;
and `n` is *not* live between `t5 = 3 * n` and `n = t6`, because the old value of `n` is never read
again before it is overwritten.

:::example Liveness by hand
**Problem.** For the block below, with `{x, z}` live at its end, find the live set before each
instruction.

```text
a = x + 1
b = a * a
x = b - z
c = a + x
z = c
```

**Plan.** Work backwards with $\text{live}_{\text{before}} = \text{uses} \cup (\text{live}_{\text{after}} - \text{defs})$.

**Solution.**

1. After `z = c`: {x, z}. The instruction defines z and uses c: before it, {c, x}.
2. `c = a + x`: remove c, add a and x: {a, x}.
3. `x = b - z`: remove x, add b and z: {a, b, z}.
4. `b = a * a`: remove b, add a: {a, z}.
5. `a = x + 1`: remove a, add x: {x, z}.

**Check.** At the start, {x, z} are live: both are read before being written (x by the first
instruction, z by the third). Note `a` is live for most of the block because it is read again by
`c = a + x`; `b` is live for exactly one instruction. At most three values are live at once (after
`b = a * a`), so this block needs only three registers, though it mentions five names.
:::

## The interference graph

Two variables **interfere** if one is defined at a point where the other is live: then they hold
values that are needed at the same time, and must not share a register. The **interference graph**
has a node per variable and an edge per interfering pair. Build it by walking each block backwards
with the live set, as above: at each definition of `d`, add an edge from `d` to every variable live
after the instruction.

One exception matters a great deal. After a copy `x = y`, `x` and `y` hold the same value, so even
if `y` stays live, they may share a register; the copy then disappears. So for copies, no edge is
added between `x` and `y`. (All parameters are also made to interfere with each other, since they
arrive together.)

Now register allocation is **graph colouring**: give each node one of $k$ colours (registers) so
that no edge joins two nodes of the same colour.

```python run
import re
def operand(tok):
    tok = tok.strip()
    return int(tok) if re.fullmatch(r"-?\d+", tok) else tok

def read_tac(text):
    """Parse the printed form back into instruction tuples."""
    funcs = []
    for line in text.strip().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        if m := re.fullmatch(r"function (\w+)\((.*)\):", line):
            funcs.append((m[1], [p.strip() for p in m[2].split(",") if p.strip()], []))
            continue
        code = funcs[-1][2]
        if m := re.fullmatch(r"(\w+):", line):                  code.append(("label", m[1]))
        elif m := re.fullmatch(r"goto (\w+)", line):            code.append(("jump", m[1]))
        elif m := re.fullmatch(r"if (\S+) goto (\w+) else (\w+)", line):
            code.append(("cjump", operand(m[1]), m[2], m[3]))
        elif m := re.fullmatch(r"return (\S+)", line):          code.append(("ret", operand(m[1])))
        elif m := re.fullmatch(r"(\S+) = call (\w+)\((.*)\)", line):
            code.append(("call", m[1], m[2], [operand(a) for a in m[3].split(",") if a.strip()]))
        elif m := re.fullmatch(r"(\S+) = phi\((.*)\)", line):
            code.append(("phi", m[1], {k.strip(): operand(v) for k, v in
                                        (p.split(":") for p in m[2].split(","))}))
        elif m := re.fullmatch(r"(\S+) = (\S+) (\S+) (\S+)", line):
            code.append(("bin", m[1], m[3], operand(m[2]), operand(m[4])))
        elif m := re.fullmatch(r"(\S+) = ([-!])(\S+)", line):
            code.append(("un", m[1], m[2], operand(m[3])))
        elif m := re.fullmatch(r"(\S+) = (\S+)", line):         code.append(("copy", m[1], operand(m[2])))
        else: raise SyntaxError(f"cannot read TAC line {line!r}")
    return funcs

TERMINATORS = ("jump", "cjump", "ret")

def to_blocks(code):
    """Split a function's code into basic blocks: {label: [instructions]} in order."""
    blocks, current, label = {}, None, None
    for ins in code:
        if ins[0] == "label":
            if current is not None and (not current or current[-1][0] not in TERMINATORS):
                current.append(("jump", ins[1]))           # make fall-through explicit
            label, current = ins[1], []
            blocks[label] = current
        else:
            if current is None:
                label, current = "entry", []
                blocks[label] = current
            if current and current[-1][0] in TERMINATORS:
                continue                                      # unreachable: after a jump/return
            current.append(ins)
    for b in blocks.values():
        if not b or b[-1][0] not in TERMINATORS:
            b.append(("ret", 0))
    # keep only blocks reachable from the entry
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen:
            seen.add(b); stack += successors(blocks[b])
    return {l: b for l, b in blocks.items() if l in seen}

def successors(block):
    last = block[-1]
    if last[0] == "jump":  return [last[1]]
    if last[0] == "cjump": return [last[2], last[3]]
    return []

def predecessors(blocks):
    preds = {l: [] for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            preds[s].append(l)
    return preds

def reverse_postorder(blocks):
    order, seen = [], set()
    def dfs(b):
        seen.add(b)
        for s in successors(blocks[b]):
            if s not in seen: dfs(s)
        order.append(b)
    dfs(next(iter(blocks)))
    return order[::-1]

def defs(ins):
    return [ins[1]] if ins[0] in ("copy", "bin", "un", "call", "phi") else []
def uses(ins):
    op = ins[0]
    if op == "copy":  xs = [ins[2]]
    elif op == "bin": xs = [ins[3], ins[4]]
    elif op == "un":  xs = [ins[3]]
    elif op == "call": xs = list(ins[3])
    elif op in ("cjump", "ret"): xs = [ins[1]]
    elif op == "phi": xs = list(ins[2].values())
    else: xs = []
    return [x for x in xs if isinstance(x, str)]

def flatten(blocks):
    return [ins for label, b in blocks.items() for ins in [("label", label)] + b]

def variables(params, code):
    """Every name mentioned, parameters first."""
    names = list(params)
    for ins in code:
        for v in defs(ins) + uses(ins):
            if v not in names: names.append(v)
    return names

def liveness(blocks):
    """Live-in and live-out sets of every block (backward dataflow, iterate to a fixed point)."""
    use, kill = {}, {}
    for l, b in blocks.items():
        u, k = set(), set()
        for ins in b:
            u |= {x for x in uses(ins) if x not in k}
            k |= set(defs(ins))
        use[l], kill[l] = u, k
    live_in = {l: set() for l in blocks}; live_out = {l: set() for l in blocks}
    changed = True
    while changed:
        changed = False
        for l in reversed(list(blocks)):
            out = set().union(*(live_in[s] for s in successors(blocks[l])))
            inn = use[l] | (out - kill[l])
            if out != live_out[l] or inn != live_in[l]:
                live_out[l], live_in[l], changed = out, inn, True
    return live_in, live_out

def interference(params, blocks):
    """Undirected graph: an edge joins two variables that are live at the same time."""
    _, live_out = liveness(blocks)
    graph = {v: set() for v in variables(params, flatten(blocks))}
    def add(a, b):
        if a != b: graph[a].add(b); graph[b].add(a)
    for l, b in blocks.items():
        live = set(live_out[l])
        for ins in reversed(b):                  # walk backwards through the block
            for d in defs(ins):
                for v in live:
                    if not (ins[0] == "copy" and v == ins[2]):   # x = y need not separate x and y
                        add(d, v)
            live -= set(defs(ins))
            live |= set(uses(ins))
    for p in params:                             # parameters all arrive together at entry
        for q in params: add(p, q)
    return graph

def colour(graph, k, cost):
    """Chaitin-Briggs: simplify, optimistic spill choice, select. Returns {var: colour}, spills."""
    g = {v: set(n) for v, n in graph.items()}
    stack = []
    while g:
        low = [v for v in g if len(g[v]) < k]
        v = low[0] if low else min(g, key=lambda v: cost[v] / (len(g[v]) or 1))
        stack.append(v)
        for n in g.pop(v): g[n].discard(v)
    colours, spills = {}, []
    for v in reversed(stack):
        taken = {colours[n] for n in graph[v] if n in colours}
        free = [c for c in range(k) if c not in taken]
        if free: colours[v] = free[0]
        else: spills.append(v)
    return colours, spills

def spill_costs(blocks):
    """Uses + definitions, each weighted 10x per loop it sits in (loops found from back edges)."""
    order = list(blocks); depth = {l: 0 for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            if order.index(s) <= order.index(l):              # a back edge: s..l is a loop
                for m in order[order.index(s): order.index(l) + 1]:
                    depth[m] += 1
    cost = {}
    for l, b in blocks.items():
        for ins in b:
            for v in uses(ins) + defs(ins):
                cost[v] = cost.get(v, 0) + 10 ** depth[l]
    return cost

PROG = """
function main():
    total = 0
    k = 1
    goto L7
L7:
    t8 = k <= 30
    if t8 goto L8 else L9
L8:
    t9 = call collatz(k)
    t10 = total + t9
    total = t10
    t11 = k + 1
    k = t11
    goto L7
L9:
    return total
function collatz(n):
    steps = 0
    goto L1
L1:
    t1 = n != 1
    if t1 goto L2 else L3
L2:
    t2 = n % 2
    t3 = t2 == 0
    if t3 goto L4 else L6
L4:
    t4 = n / 2
    n = t4
    goto L5
L6:
    t5 = 3 * n
    t6 = t5 + 1
    n = t6
    goto L5
L5:
    t7 = steps + 1
    steps = t7
    goto L1
L3:
    return steps
"""
name, params, code = read_tac(PROG)[1]                   # collatz
blocks = to_blocks(code)
graph = interference(params, blocks)
for v in graph:
    print(f"{v:6} interferes with {sorted(graph[v])}")
cost = spill_costs(blocks)
print("\nspill costs:", cost)
for k in (3, 2, 1):
    colours, spills = colour(graph, k, cost)
    print(f"k = {k}: colours {colours}  spilled {spills}")
```

```text
   t1  t2  t3            t4  t5  t6
     \  |  /               \  |  /
       n ───────────────── steps
       |
       t7
```

Each temporary interferes only with `n` or `steps`, or both; `n` and `steps` interfere with each
other. Three colours suffice: one for `n`, one for `steps`, one shared by all the temporaries,
because no two temporaries are ever live at once.

## Colouring: simplify, select, spill

Deciding whether a graph can be coloured with $k$ colours is NP-complete for $k \ge 3$, so
allocators use a heuristic, introduced by Gregory Chaitin in 1981 and improved by Preston Briggs,
built on one observation:

> If a node has fewer than $k$ neighbours, then however its neighbours are coloured, a colour is
> left for it.

So such a node can be removed from the graph and dealt with last. Removing it lowers its
neighbours' degrees, which may make them removable too. The algorithm:

1. **Simplify.** While some node has degree $< k$, remove it and push it on a stack.
2. **Spill candidate.** If every remaining node has degree $\ge k$, pick one to **spill** (keep in
   memory), chosen by a cost heuristic: rarely used variables, and variables used outside loops,
   are cheap to spill. Remove it and push it too (Briggs's **optimistic** idea: it may still get a
   colour).
3. **Select.** Pop nodes one at a time and give each the lowest colour not used by its already
   coloured neighbours. If none is free, it is an **actual spill**.

The spill cost used here counts each use or definition of a variable, weighted by $10^d$ where $d$
is the number of loops it is inside. That reflects how often the code runs, which is what spilling
really costs.

:::example Colouring by hand
**Problem.** Colour the Collatz interference graph with $k = 2$ registers.

**Plan.** Simplify while possible; when stuck, spill the node with the lowest cost per neighbour.

**Solution.**

1. Degrees: `n` 5, `steps` 7, `t1`, `t2`, `t3` 2 each, `t4`, `t5`, `t6`, `t7` 1 each. With $k = 2$,
   remove the degree-1 nodes `t4`, `t5`, `t6`, `t7`. Now `steps` has degree 4 and `n` 4.
2. `t1`, `t2` and `t3` still have degree 2: stuck. Spill costs per neighbour: `steps` is used 22
   times-weighted over 4 neighbours (5.5), `n` 60 over 4 (15), `t1` 20 over 2 (10). Choose
   **`steps`**, the cheapest per neighbour: it is read and written only once per iteration, while
   `n` is used throughout.
3. With `steps` gone, `t1`, `t2`, `t3` have degree 1: remove them, then `n` (degree 0).
4. **Select** in reverse order of removal: `n` and the temporaries `t1`-`t3` receive the two
   colours between them (`n` one, the temporaries the other, since they interfere with `n` but not
   with each other). Then `steps` finds both colours taken by its neighbours: an actual spill.
   Finally `t4`-`t7` each get a colour.

**Check.** The program's output for $k = 2$ spills exactly `steps`. With $k = 3$, nothing is
stuck, and nothing is spilled.
:::

A spilled variable lives in a stack slot, and every use loads it into a scratch register. A full
allocator then **rewrites** the code with tiny live ranges for those loads and stores and runs
again, because the scratch registers need allocating too. Our allocator takes a shortcut: it keeps
`t0`, `t1` and `t2` out of allocation altogether and uses them only as scratch registers for spilled
values and constants, so one round suffices.

## Registers and the calling convention

Which registers can the allocator hand out? A value that is live **across a call** must survive the
callee, so it needs a **callee-saved** register (`s0`-`s11`), which the callee promises to restore,
or it must be saved around the call. Our allocator takes the simplest safe route: it allocates only
`s1`-`s11`, and each function saves and restores, in its prologue and epilogue, exactly the `s`
registers it uses. Parameters arrive in `a0`, `a1`, ... and are moved into their allocated registers
at entry; arguments are moved into `a` registers just before each call.

```python run
import re
def operand(tok):
    tok = tok.strip()
    return int(tok) if re.fullmatch(r"-?\d+", tok) else tok

def read_tac(text):
    """Parse the printed form back into instruction tuples."""
    funcs = []
    for line in text.strip().splitlines():
        line = line.split("#")[0].strip()
        if not line: continue
        if m := re.fullmatch(r"function (\w+)\((.*)\):", line):
            funcs.append((m[1], [p.strip() for p in m[2].split(",") if p.strip()], []))
            continue
        code = funcs[-1][2]
        if m := re.fullmatch(r"(\w+):", line):                  code.append(("label", m[1]))
        elif m := re.fullmatch(r"goto (\w+)", line):            code.append(("jump", m[1]))
        elif m := re.fullmatch(r"if (\S+) goto (\w+) else (\w+)", line):
            code.append(("cjump", operand(m[1]), m[2], m[3]))
        elif m := re.fullmatch(r"return (\S+)", line):          code.append(("ret", operand(m[1])))
        elif m := re.fullmatch(r"(\S+) = call (\w+)\((.*)\)", line):
            code.append(("call", m[1], m[2], [operand(a) for a in m[3].split(",") if a.strip()]))
        elif m := re.fullmatch(r"(\S+) = phi\((.*)\)", line):
            code.append(("phi", m[1], {k.strip(): operand(v) for k, v in
                                        (p.split(":") for p in m[2].split(","))}))
        elif m := re.fullmatch(r"(\S+) = (\S+) (\S+) (\S+)", line):
            code.append(("bin", m[1], m[3], operand(m[2]), operand(m[4])))
        elif m := re.fullmatch(r"(\S+) = ([-!])(\S+)", line):
            code.append(("un", m[1], m[2], operand(m[3])))
        elif m := re.fullmatch(r"(\S+) = (\S+)", line):         code.append(("copy", m[1], operand(m[2])))
        else: raise SyntaxError(f"cannot read TAC line {line!r}")
    return funcs

TERMINATORS = ("jump", "cjump", "ret")

def to_blocks(code):
    """Split a function's code into basic blocks: {label: [instructions]} in order."""
    blocks, current, label = {}, None, None
    for ins in code:
        if ins[0] == "label":
            if current is not None and (not current or current[-1][0] not in TERMINATORS):
                current.append(("jump", ins[1]))           # make fall-through explicit
            label, current = ins[1], []
            blocks[label] = current
        else:
            if current is None:
                label, current = "entry", []
                blocks[label] = current
            if current and current[-1][0] in TERMINATORS:
                continue                                      # unreachable: after a jump/return
            current.append(ins)
    for b in blocks.values():
        if not b or b[-1][0] not in TERMINATORS:
            b.append(("ret", 0))
    # keep only blocks reachable from the entry
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen:
            seen.add(b); stack += successors(blocks[b])
    return {l: b for l, b in blocks.items() if l in seen}

def successors(block):
    last = block[-1]
    if last[0] == "jump":  return [last[1]]
    if last[0] == "cjump": return [last[2], last[3]]
    return []

def predecessors(blocks):
    preds = {l: [] for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            preds[s].append(l)
    return preds

def reverse_postorder(blocks):
    order, seen = [], set()
    def dfs(b):
        seen.add(b)
        for s in successors(blocks[b]):
            if s not in seen: dfs(s)
        order.append(b)
    dfs(next(iter(blocks)))
    return order[::-1]

def defs(ins):
    return [ins[1]] if ins[0] in ("copy", "bin", "un", "call", "phi") else []
def uses(ins):
    op = ins[0]
    if op == "copy":  xs = [ins[2]]
    elif op == "bin": xs = [ins[3], ins[4]]
    elif op == "un":  xs = [ins[3]]
    elif op == "call": xs = list(ins[3])
    elif op in ("cjump", "ret"): xs = [ins[1]]
    elif op == "phi": xs = list(ins[2].values())
    else: xs = []
    return [x for x in xs if isinstance(x, str)]

def flatten(blocks):
    return [ins for label, b in blocks.items() for ins in [("label", label)] + b]

def variables(params, code):
    """Every name mentioned, parameters first."""
    names = list(params)
    for ins in code:
        for v in defs(ins) + uses(ins):
            if v not in names: names.append(v)
    return names

def liveness(blocks):
    """Live-in and live-out sets of every block (backward dataflow, iterate to a fixed point)."""
    use, kill = {}, {}
    for l, b in blocks.items():
        u, k = set(), set()
        for ins in b:
            u |= {x for x in uses(ins) if x not in k}
            k |= set(defs(ins))
        use[l], kill[l] = u, k
    live_in = {l: set() for l in blocks}; live_out = {l: set() for l in blocks}
    changed = True
    while changed:
        changed = False
        for l in reversed(list(blocks)):
            out = set().union(*(live_in[s] for s in successors(blocks[l])))
            inn = use[l] | (out - kill[l])
            if out != live_out[l] or inn != live_in[l]:
                live_out[l], live_in[l], changed = out, inn, True
    return live_in, live_out

def interference(params, blocks):
    """Undirected graph: an edge joins two variables that are live at the same time."""
    _, live_out = liveness(blocks)
    graph = {v: set() for v in variables(params, flatten(blocks))}
    def add(a, b):
        if a != b: graph[a].add(b); graph[b].add(a)
    for l, b in blocks.items():
        live = set(live_out[l])
        for ins in reversed(b):                  # walk backwards through the block
            for d in defs(ins):
                for v in live:
                    if not (ins[0] == "copy" and v == ins[2]):   # x = y need not separate x and y
                        add(d, v)
            live -= set(defs(ins))
            live |= set(uses(ins))
    for p in params:                             # parameters all arrive together at entry
        for q in params: add(p, q)
    return graph

def colour(graph, k, cost):
    """Chaitin-Briggs: simplify, optimistic spill choice, select. Returns {var: colour}, spills."""
    g = {v: set(n) for v, n in graph.items()}
    stack = []
    while g:
        low = [v for v in g if len(g[v]) < k]
        v = low[0] if low else min(g, key=lambda v: cost[v] / (len(g[v]) or 1))
        stack.append(v)
        for n in g.pop(v): g[n].discard(v)
    colours, spills = {}, []
    for v in reversed(stack):
        taken = {colours[n] for n in graph[v] if n in colours}
        free = [c for c in range(k) if c not in taken]
        if free: colours[v] = free[0]
        else: spills.append(v)
    return colours, spills

def spill_costs(blocks):
    """Uses + definitions, each weighted 10x per loop it sits in (loops found from back edges)."""
    order = list(blocks); depth = {l: 0 for l in blocks}
    for l, b in blocks.items():
        for s in successors(b):
            if order.index(s) <= order.index(l):              # a back edge: s..l is a loop
                for m in order[order.index(s): order.index(l) + 1]:
                    depth[m] += 1
    cost = {}
    for l, b in blocks.items():
        for ins in b:
            for v in uses(ins) + defs(ins):
                cost[v] = cost.get(v, 0) + 10 ** depth[l]
    return cost

# ---- RISC-V simulator from sys-240, extended: div/rem, seqz/snez, load/store counts ----
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI)}, "fp": 8}
M32, STACK_TOP = 0xFFFFFFFF, 0x10000
def signed(v): return v - (1 << 32) if v & 0x80000000 else v
def tdiv(a, b):                         # RISC-V div: round towards zero
    a, b = signed(a), signed(b)
    return -1 if b == 0 else (abs(a) // abs(b)) * (1 if (a < 0) == (b < 0) else -1)
ALU = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "div": tdiv, "rem": lambda a, b: a if signed(b) == 0 else signed(a) - signed(b) * tdiv(a, b),
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b,
       "sll": lambda a, b: a << (b & 31), "srl": lambda a, b: a >> (b & 31),
       "sra": lambda a, b: signed(a) >> (b & 31),
       "slt": lambda a, b: int(signed(a) < signed(b)), "sltu": lambda a, b: int(a < b)}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor", "slli": "sll",
       "srli": "srl", "srai": "sra", "slti": "slt", "sltiu": "sltu"}
BR = {"beq": lambda a, b: a == b, "bne": lambda a, b: a != b,
      "blt": lambda a, b: signed(a) < signed(b), "bge": lambda a, b: signed(a) >= signed(b),
      "bgt": lambda a, b: signed(a) > signed(b), "ble": lambda a, b: signed(a) <= signed(b)}
UN = {"mv": lambda a: a, "neg": lambda a: -a, "seqz": lambda a: int(a == 0),
      "snez": lambda a: int(a != 0), "not": lambda a: ~a}

def parse_asm(src):
    labels, prog = {}, []
    for line in src.splitlines():
        line = line.split("#")[0].strip()
        while ":" in line:
            name, line = line.split(":", 1)
            labels[name.strip()], line = 4 * len(prog), line.strip()
        if line:
            op, *rest = line.split(None, 1)
            prog.append((op, [t.strip() for t in "".join(rest).split(",") if t.strip()]))
    return labels, prog

def run(src, regs=None, mem=None, max_steps=2_000_000):
    """Run from the first line until the final `ret`. Returns registers, memory, statistics."""
    labels, prog = parse_asm(src)
    END = 4 * len(prog)
    x, mem, pc = [0] * 32, dict(mem or {}), 0
    stats = {"steps": 0, "loads": 0, "stores": 0}
    x[REG["ra"]], x[REG["sp"]] = END, STACK_TOP
    for r, v in (regs or {}).items():
        x[REG[r]] = v & M32
    def addr(tok):                      # "8(sp)" -> address
        off, base = tok.rstrip(")").split("(")
        a = (int(off or "0", 0) + x[REG[base]]) & M32
        assert a % 4 == 0, f"misaligned word address {a:#x}"
        return a
    while pc != END:
        assert 0 <= pc < END, f"jumped outside the program (pc={pc:#x})"
        assert stats["steps"] < max_steps, "too many steps: infinite loop?"
        op, a = prog[pc // 4]
        r = lambda i: x[REG[a[i]]]
        num = lambda t: labels[t] if t in labels else int(t, 0)
        nxt, d, v = pc + 4, None, None
        if op in ALU:    d, v = a[0], ALU[op](r(1), r(2))
        elif op in IMM:  d, v = a[0], ALU[IMM[op]](r(1), num(a[2]) & M32)
        elif op in UN:   d, v = a[0], UN[op](r(1))
        elif op == "li": d, v = a[0], num(a[1])
        elif op == "lw": d, v = a[0], mem.get(addr(a[1]), 0); stats["loads"] += 1
        elif op == "sw": mem[addr(a[1])] = r(0); stats["stores"] += 1
        elif op in BR:
            if BR[op](r(0), r(1)): nxt = num(a[2])
        elif op in ("beqz", "bnez"):
            if (r(0) == 0) == (op == "beqz"): nxt = num(a[1])
        elif op == "j":  nxt = num(a[0])
        elif op in ("call", "jal"):
            d, v, nxt = ("ra" if len(a) == 1 else a[0]), pc + 4, num(a[-1])
        elif op == "ret": nxt = x[REG["ra"]]
        elif op == "nop": pass
        else: raise ValueError(f"unknown instruction {op!r}")
        if d is not None and REG[d] != 0:
            x[REG[d]] = v & M32
        pc, stats["steps"] = nxt, stats["steps"] + 1
    return x, mem, stats

def reg(x, name): return signed(x[REG[name]])

BIN = {"+": ["add"], "-": ["sub"], "*": ["mul"], "/": ["div"], "%": ["rem"],
       "<": ["slt"], ">": ["slt", "swap"], "<=": ["slt", "swap", "not1"],
       ">=": ["slt", "not1"], "==": ["sub", "seqz"], "!=": ["sub", "snez"]}

SAVED = [f"s{i}" for i in range(1, 12)]          # s1..s11: callee-saved, so calls cannot clobber them

def gen_function_ra(name, params, code, k=11):
    blocks = to_blocks(code)
    graph = interference(params, blocks)
    colours, spills = colour(graph, k, spill_costs(blocks))
    where = {v: SAVED[c] for v, c in colours.items()}
    used_regs = sorted(set(where.values()), key=SAVED.index)
    slot = {}
    for v in spills: slot[v] = 4 * len(slot)
    saves = {r: 4 * (len(slot) + i) for i, r in enumerate(used_regs + ["ra"])}
    frame = (4 * (len(slot) + len(saves)) + 15) // 16 * 16
    out = [f"{name}:", f"    addi sp, sp, -{frame}"]
    emit = lambda s: out.append("    " + s)
    for r, off in saves.items(): emit(f"sw {r}, {off}(sp)")
    for i, p in enumerate(params):
        emit(f"mv {where[p]}, a{i}" if p in where else f"sw a{i}, {slot[p]}(sp)")
    def src(a, scratch):
        """Register holding operand a (loading it into `scratch` if needed)."""
        if isinstance(a, int):
            if a == 0: return "zero"
            emit(f"li {scratch}, {a}"); return scratch
        if a in where: return where[a]
        emit(f"lw {scratch}, {slot[a]}(sp)"); return scratch
    def dst(v): return where.get(v, "t0")
    def store(v):
        if v not in where: emit(f"sw t0, {slot[v]}(sp)")
    lab = lambda l: f"{name}.{l}"
    epilogue = [f"lw {r}, {off}(sp)" for r, off in saves.items()] + [f"addi sp, sp, {frame}", "ret"]
    for l, b in blocks.items():
        out.append(f"{lab(l)}:")
        for ins in b:
            op = ins[0]
            if op == "copy":
                s, d = src(ins[2], "t1"), dst(ins[1])
                if s != d: emit(f"mv {d}, {s}")
                store(ins[1])
            elif op == "bin":
                a, b2, d = src(ins[3], "t1"), src(ins[4], "t2"), dst(ins[1])
                steps = BIN[ins[2]]
                if "swap" in steps: a, b2 = b2, a
                emit(f"{steps[0]} {d}, {a}, {b2}")
                for extra in steps[1:]:
                    if extra == "not1": emit(f"xori {d}, {d}, 1")
                    if extra in ("seqz", "snez"): emit(f"{extra} {d}, {d}")
                store(ins[1])
            elif op == "un":
                s, d = src(ins[3], "t1"), dst(ins[1])
                emit(f"{'neg' if ins[2] == '-' else 'seqz'} {d}, {s}"); store(ins[1])
            elif op == "call":
                for i, a in enumerate(ins[3]):
                    s = src(a, f"a{i}")
                    if s != f"a{i}": emit(f"mv a{i}, {s}")
                emit(f"call {ins[2]}")
                d = dst(ins[1]); emit(f"mv {d}, a0"); store(ins[1])
            elif op == "jump":
                emit(f"j {lab(ins[1])}")
            elif op == "cjump":
                emit(f"bnez {src(ins[1], 't1')}, {lab(ins[2])}"); emit(f"j {lab(ins[3])}")
            elif op == "ret":
                s = src(ins[1], "a0")
                if s != "a0": emit(f"mv a0, {s}")
                for e in epilogue: emit(e)
    return out, colours, spills

def gen_program_ra(funcs, k=11):
    funcs = sorted(funcs, key=lambda f: f[0] != "main")
    return "\n".join(line for f in funcs for line in gen_function_ra(*f, k=k)[0])

PROG = """
function main():
    total = 0
    k = 1
    goto L7
L7:
    t8 = k <= 30
    if t8 goto L8 else L9
L8:
    t9 = call collatz(k)
    t10 = total + t9
    total = t10
    t11 = k + 1
    k = t11
    goto L7
L9:
    return total
function collatz(n):
    steps = 0
    goto L1
L1:
    t1 = n != 1
    if t1 goto L2 else L3
L2:
    t2 = n % 2
    t3 = t2 == 0
    if t3 goto L4 else L6
L4:
    t4 = n / 2
    n = t4
    goto L5
L6:
    t5 = 3 * n
    t6 = t5 + 1
    n = t6
    goto L5
L5:
    t7 = steps + 1
    steps = t7
    goto L1
L3:
    return steps
"""
funcs = read_tac(PROG)
print("\n".join(gen_function_ra(*funcs[1], k=11)[0]))
print()
for k in (0, 1, 2, 3, 11):
    x, mem, stats = run(gen_program_ra(funcs, k))
    print(f"k = {k:2} registers: result {reg(x, 'a0')}, {stats['steps']:6} instructions, "
          f"{stats['loads']:5} loads, {stats['stores']:5} stores")
```

The table tells the story. With no registers ($k = 0$, every variable spilled) the code is the
naive code of lesson 6. With one register, the most valuable variable escapes memory and the
traffic halves; with two, most of it vanishes; with three, the whole Collatz loop runs in
registers, and the remaining 248 loads and stores are just the prologues and epilogues saving
`s1`-`s3` and `ra`, 4 of each per call.

Those last 248 point at a weakness. `collatz` is a **leaf** function (it calls nothing), so it could
use caller-saved `t` and `a` registers and save nothing at all. Production allocators handle this
by **precolouring**: physical registers become nodes of the graph with fixed colours, and every
call instruction interferes with all the caller-saved registers, so that only values live across
calls are pushed into callee-saved ones. The listing also shows `mv s3, s1` after each computation
of `n`: the copy `n = t4` survived because `t4` and `n` got different colours. **Coalescing**, an
exercise below, merges the two nodes of a copy so that they get the same colour and the `mv`
vanishes.

:::aside Linear scan, and allocation on SSA
Graph colouring is thorough but slow to build and colour for huge functions, which matters in
just-in-time compilers. **Linear scan** allocation (Poletto and Sarkar, 1999) instead numbers the
instructions in order, approximates each variable's lifetime as one interval from its first to its
last live point, and sweeps through the intervals in order of start, giving each a free register;
when none is free, it spills the interval that ends furthest away. It runs in nearly linear time and
produces somewhat worse code; the HotSpot client compiler and many JITs use it. (One of the
exercises asks you to write it.) A third approach works directly on SSA: the interference graphs of
SSA programs are **chordal**, a class of graphs that can be coloured optimally in polynomial time,
which several modern allocators exploit before translating out of SSA.
:::

:::warning Common mistakes
1. **Running liveness forwards.** Liveness depends on future reads, so information flows backwards:
   `in` is computed from `out`, and `out` from the successors' `in`.
2. **Stopping after one pass.** In a loop, one pass in any order can miss variables live around the
   back edge. Iterate until no set changes.
3. **Forgetting that definitions interfere even when dead.** An instruction writing `d` while `x`
   is live must not put `d` in `x`'s register, even if `d` is never read; otherwise the write
   destroys `x`. Add the edge at every definition.
4. **Keeping values in caller-saved registers across calls.** `t0`-`t6` and `a0`-`a7` may be
   destroyed by any call. A variable live across a call needs an `s` register (saved by the callee)
   or must be saved and reloaded around the call.
5. **Spilling by degree alone.** The variable with the most neighbours may be the loop counter used
   on every iteration. Weigh uses by loop depth; spilling a variable used once outside the loop is
   almost free.
:::

:::quiz Quick check
- q: "With `{a}` live after the instruction `a = b + c`, which variables are live before it?"
  options: ["`{a, b, c}`", "`{b, c}`", "`{a}`", "`{a, b}`"]
  answer: B
  solution: |
    1. live_before = uses ∪ (live_after − defs).
    2. uses = {b, c}; live_after − defs = {a} − {a} = {}.
    3. So live_before = **{b, c}**. `a` is not live before, because its old value is overwritten without being read.
- q: "In the interference graph, when do two variables x and y get an edge?"
  options: ["When they appear in the same instruction", "When one is defined at a point where the other is live (and the instruction is not the copy between them)", "When they have the same type", "When both are used in the same basic block"]
  answer: B
  solution: |
    1. An edge means the two values are needed at the same time, so they cannot share a register.
    2. That happens exactly when one is written while the other is live: **B**.
    3. A is wrong: in `x = y + 1` with y dead afterwards, x and y can share a register. C and D are irrelevant to whether values overlap in time.
- q: "During Chaitin-Briggs simplification with k = 3, every remaining node has degree 3 or more. What happens next?"
  options: ["The graph cannot be coloured, so allocation fails", "A spill candidate is chosen by cost, removed and pushed; it may still get a colour when popped", "All remaining nodes are spilled", "k is increased by one"]
  answer: B
  solution: |
    1. Being stuck does not prove the graph needs more than 3 colours; it only means the simple rule no longer applies.
    2. Briggs's optimistic approach removes a cheap spill candidate and continues; at select time the candidate may still find a free colour (if two neighbours happen to share a colour).
    3. So **B**. Spilling everything (C) wastes registers, and k is fixed by the machine (D).
- q: "Which variables must be in callee-saved registers (or saved around calls)? Select all that apply."
  type: multi
  options: ["A loop counter used before and after a call inside the loop", "A temporary computed and used between two calls, with no call in between", "A function's parameter that is read after the function's first call", "The result of a call that is used immediately and never again"]
  answer: [A, C]
  solution: |
    1. A: the counter is live across the call, so a caller-saved register could be destroyed.
    2. B: it is never live across a call, so any register will do.
    3. C: the parameter is live across that call.
    4. D: the result arrives after the call in a0 and dies before any other call. So **A and C**.
:::

## Exercises

:::exercise [easy] One step of liveness
Write `live_before(ins, live_after)` for one three-address instruction (the tuple forms of lessons
5 and 6: `copy`, `bin`, `un`, `call`, `cjump`, `ret`, `jump`), returning the set of variables live
before it. Operands that are integers are constants, not variables.

```python starter
def live_before(ins, live_after):
    # your code here
    pass
```

```python tests
assert live_before(("bin", "a", "+", "b", "c"), {"a"}) == {"b", "c"}
assert live_before(("bin", "a", "+", "a", 1), {"a", "z"}) == {"a", "z"}
assert live_before(("copy", "x", 5), {"x", "y"}) == {"y"}
assert live_before(("call", "r", "f", ["p", 2, "q"]), {"r", "s"}) == {"p", "q", "s"}
assert live_before(("cjump", "t", "L1", "L2"), {"u"}) == {"t", "u"}
assert live_before(("ret", "v"), set()) == {"v"}
assert live_before(("jump", "L"), {"w"}) == {"w"}
assert live_before(("un", "n", "-", "n"), set()) == {"n"}
```

:::solution
```python
def live_before(ins, live_after):
    op = ins[0]
    if op == "copy":   defs, uses = [ins[1]], [ins[2]]
    elif op == "bin":  defs, uses = [ins[1]], [ins[3], ins[4]]
    elif op == "un":   defs, uses = [ins[1]], [ins[3]]
    elif op == "call": defs, uses = [ins[1]], list(ins[3])
    elif op in ("cjump", "ret"): defs, uses = [], [ins[1]]
    else:              defs, uses = [], []
    uses = {u for u in uses if isinstance(u, str)}
    return uses | (set(live_after) - set(defs))
```
The order of the two operations matters for instructions such as `a = a + 1`: removing the
definition first and then adding the uses keeps `a` live before the instruction, which is right,
because its old value is read.
:::
:::

:::exercise [easy] Greedy colouring
Write `greedy(graph, order, k)` that colours the nodes in the given order, giving each the lowest
colour in `range(k)` not used by an already coloured neighbour, and returns `(colours, spilled)`:
a dictionary of colours, and the list of nodes (in order) for which no colour was free. `graph`
maps each node to the set of its neighbours.

```python starter
def greedy(graph, order, k):
    colours, spilled = {}, []
    # your code here
    return colours, spilled
```

```python tests
# a 4-cycle: a-b-c-d-a
G = {"a": {"b", "d"}, "b": {"a", "c"}, "c": {"b", "d"}, "d": {"a", "c"}}
assert greedy(G, ["a", "b", "c", "d"], 2) == ({"a": 0, "b": 1, "c": 0, "d": 1}, [])
cols, sp = greedy(G, ["a", "c", "b", "d"], 2)
assert sp == [] and cols["a"] == cols["c"] == 0
# a path a-b-c: the middle node first still needs only 2 colours
P = {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}}
assert greedy(P, ["b", "a", "c"], 2) == ({"b": 0, "a": 1, "c": 1}, [])
triangle = {"x": {"y", "z"}, "y": {"x", "z"}, "z": {"x", "y"}}
assert greedy(triangle, ["x", "y", "z"], 2) == ({"x": 0, "y": 1}, ["z"])
```

:::solution
```python
def greedy(graph, order, k):
    colours, spilled = {}, []
    for v in order:
        taken = {colours[n] for n in graph[v] if n in colours}
        free = [c for c in range(k) if c not in taken]
        if free:
            colours[v] = free[0]
        else:
            spilled.append(v)
    return colours, spilled
```
This is exactly the **select** phase of Chaitin-Briggs. Its result depends heavily on the order: the
point of the **simplify** phase is to produce an order in which every node, when its turn comes, has
fewer than $k$ already coloured neighbours, so that select cannot fail except at spill candidates.
A triangle needs three colours whatever the order, so with two one node must be spilled.
:::
:::

:::exercise [medium] Interference within a block
Write `block_interference(block, live_out)` that walks a basic block backwards from its live-out
set and returns the set of interference edges, each a `frozenset({x, y})`. At each instruction
that defines `d`, add an edge between `d` and every variable live after the instruction except `d`
itself and, for a copy `d = y`, except `y`. Then update the live set as in the previous exercise.

```python starter
def block_interference(block, live_out):
    edges, live = set(), set(live_out)
    # your code here
    return edges
```

```python tests
E = lambda a, b: frozenset({a, b})
blk = [("bin", "a", "+", "x", 1), ("bin", "b", "*", "a", "a"), ("bin", "x", "-", "b", "z"),
       ("bin", "c", "+", "a", "x"), ("copy", "z", "c")]
assert block_interference(blk, {"x", "z"}) == {E("x", "z"), E("c", "x"), E("a", "x"),
                                                E("a", "b"), E("b", "z"), E("a", "z")}, \
    sorted(map(sorted, block_interference(blk, {"x", "z"})))
# a copy does not make its two sides interfere
assert block_interference([("copy", "p", "q"), ("ret", "q")], set()) == set()
assert block_interference([("copy", "p", "q"), ("bin", "r", "+", "p", "q")], {"r"}) == set()
assert block_interference([("bin", "p", "+", "q", 1), ("bin", "r", "+", "p", "q")], {"r"}) == {E("p", "q")}
```

:::hint
Walk `reversed(block)`. For each instruction, find `defs` and `uses` as in the previous exercise.
Add the edges *before* updating `live`, since the edges are about the values live *after* the
instruction.
:::

:::solution
```python
def block_interference(block, live_out):
    edges, live = set(), set(live_out)
    for ins in reversed(block):
        op = ins[0]
        if op == "copy":   defs, uses = [ins[1]], [ins[2]]
        elif op == "bin":  defs, uses = [ins[1]], [ins[3], ins[4]]
        elif op == "un":   defs, uses = [ins[1]], [ins[3]]
        elif op == "call": defs, uses = [ins[1]], list(ins[3])
        elif op in ("cjump", "ret"): defs, uses = [], [ins[1]]
        else:              defs, uses = [], []
        for d in defs:
            for v in live:
                if v != d and not (op == "copy" and v == ins[2]):
                    edges.add(frozenset({d, v}))
        live = (live - set(defs)) | {u for u in uses if isinstance(u, str)}
    return edges
```
In the first test (the block from the worked example on liveness), the edges come from walking
backwards: `z = c` defines `z` while `x` is live (`x`-`z`; no edge with `c`, the copy's source);
`c = a + x` gives `c`-`x`; `x = b - z` gives `x`-`a`; `b = a * a` gives `b`-`a` and `b`-`z`; and
`a = x + 1` gives `a`-`z`. Six edges and five nodes, coloured with three registers, matching the
"at most three live at once" observation. The last two tests
show the copy exception: `p = q` with `q` still live needs no edge, but `p = q + 1` does, because
then `p` and `q` hold different values.
:::
:::

:::exercise [medium] Can it be simplified?
Write `simplify_order(graph, k)` that runs Chaitin's simplify phase *without* spilling: repeatedly
remove any node with fewer than `k` remaining neighbours, recording the order. Return the list of
removed nodes if every node can be removed this way, or `None` if the process gets stuck. When
several nodes qualify, remove the one that comes first in alphabetical order (so the answer is
unique).

```python starter
def simplify_order(graph, k):
    g = {v: set(ns) for v, ns in graph.items()}
    order = []
    # your code here
    return order
```

```python tests
G = {"a": {"b", "d"}, "b": {"a", "c"}, "c": {"b", "d"}, "d": {"a", "c"}}
assert simplify_order(G, 3) == ["a", "b", "c", "d"]
assert simplify_order(G, 2) is None, "a 4-cycle is 2-colourable, but simplify gets stuck"
star = {"hub": {"x", "y", "z"}, "x": {"hub"}, "y": {"hub"}, "z": {"hub"}}
assert simplify_order(star, 2) == ["x", "y", "hub", "z"]
K4 = {v: {w for w in "pqrs" if w != v} for v in "pqrs"}
assert simplify_order(K4, 3) is None and simplify_order(K4, 4) == list("pqrs")
```

:::hint
Loop: find `[v for v in sorted(g) if len(g[v]) < k]`; if empty and `g` is not, return `None`;
otherwise remove the first one from `g` and from its neighbours' sets.
:::

:::solution
```python
def simplify_order(graph, k):
    g = {v: set(ns) for v, ns in graph.items()}
    order = []
    while g:
        low = [v for v in sorted(g) if len(g[v]) < k]
        if not low:
            return None
        v = low[0]
        order.append(v)
        for n in g.pop(v):
            g[n].discard(v)
    return order
```
The 4-cycle shows why the spill step is **optimistic**: every node has degree 2, so simplify with
$k = 2$ is stuck at once, yet the cycle is 2-colourable (opposite corners share a colour). Chaitin's
original algorithm would spill a node here; Briggs's version pushes it anyway, and select then finds
that its two neighbours received the same colour, leaving one free. The star shows removal lowering
degrees: once `x` and `y` are gone, the hub has degree 1 and can go.
:::
:::

:::exercise [hard] Linear scan
Write `linear_scan(intervals, k)` where `intervals` maps each variable to its live interval
`(start, end)` (instruction numbers, inclusive). Process intervals in order of increasing start
(ties broken by name). Keep a list of **active** intervals that hold registers. For each new
interval: first expire every active interval that ended *before* the new one starts (`end < start`),
freeing its register; then, if a register `0..k-1` is free, give the new interval the lowest one;
otherwise spill whichever of the new interval and the active intervals **ends last** (ties: spill
the new one). If an active interval is spilled, the new one takes its register. Return
`(registers, spilled)`: a dictionary from variable to register number, and the sorted list of
spilled variables.

```python starter
def linear_scan(intervals, k):
    registers, spilled, active = {}, [], []     # active: names holding registers
    # your code here
    return registers, sorted(spilled)
```

```python tests
iv = {"a": (0, 10), "b": (1, 3), "c": (2, 5), "d": (4, 8), "e": (6, 9)}
regs, sp = linear_scan(iv, 2)
assert sp == ["a"], (regs, sp)
assert regs["b"] != regs["c"] and regs["e"] in (0, 1)
regs, sp = linear_scan(iv, 3)
assert sp == [] and regs["a"] == 0, regs
# check the result is a valid allocation: overlapping intervals never share a register
def overlap(x, y): return not (iv[x][1] < iv[y][0] or iv[y][1] < iv[x][0])
for x in regs:
    for y in regs:
        if x < y and overlap(x, y):
            assert regs[x] != regs[y], (x, y)
regs, sp = linear_scan({"a": (0, 9), "b": (1, 9), "c": (2, 4), "d": (3, 6), "e": (5, 7)}, 2)
assert sp == ["a", "b"] and regs == {"c": 0, "d": 1, "e": 0}, (regs, sp)
regs, sp = linear_scan({"x": (0, 1), "y": (2, 3), "z": (4, 5)}, 1)
assert sp == [] and set(regs.values()) == {0}, "intervals that do not overlap share one register"
```

:::hint
Sort with `sorted(intervals, key=lambda v: (intervals[v][0], v))`. To expire, rebuild `active`
keeping only intervals with `end >= start`. When spilling, find `victim = max(active, key=lambda v:
intervals[v][1])` and compare its end with the new interval's end.
:::

:::solution
```python
def linear_scan(intervals, k):
    registers, spilled, active = {}, [], []
    for v in sorted(intervals, key=lambda v: (intervals[v][0], v)):
        start, end = intervals[v]
        active = [a for a in active if intervals[a][1] >= start]       # expire old intervals
        used = {registers[a] for a in active}
        free = [r for r in range(k) if r not in used]
        if free:
            registers[v] = free[0]
            active.append(v)
            continue
        victim = max(active, key=lambda a: intervals[a][1]) if active else None
        if victim is not None and intervals[victim][1] > end:
            registers[v] = registers.pop(victim)                       # steal its register
            spilled.append(victim)
            active.remove(victim)
            active.append(v)
        else:
            spilled.append(v)
    return registers, sorted(spilled)
```
Trace the first test with $k = 2$. `a` (0 to 10) and `b` (1 to 3) take registers 0 and 1. At `c`
(start 2) both are still active and no register is free; of `a`, `b` and `c`, the interval ending
last is `a` (at 10), so `a` is spilled and `c` takes its register 0. At `d` (start 4), `b` has ended
(3 < 4) and frees register 1, which `d` takes. At `e` (start 6), `c` has ended and frees register 0.
Only `a` is spilled: it is the long-lived value that would have blocked a register for the whole
function. The heuristic, "spill whatever ends furthest away", frees a register for the longest time
at the price of one spill, and it is the heart of the algorithm's speed: each interval is handled
once, in order, with no graph at all. The second test shows its weakness: with two long intervals,
both are spilled even though a smarter allocator could have kept one of them in a register for
part of its life (production linear-scan allocators therefore **split** intervals).
:::
:::

:::exercise [hard] Conservative coalescing
Coalescing merges the two nodes of a copy `x = y` into one node, so that they get one register and
the copy disappears. Merging can make the graph harder to colour, so Briggs merges only when it is
**safe**: the merged node would have fewer than `k` neighbours of **significant degree** (degree
$\ge k$ in the graph). Write `coalesce(graph, moves, k)`: for each pair `(x, y)` in `moves` in turn,
if `x` and `y` (or the nodes they have already been merged into) are different, do not interfere,
and pass Briggs's test, merge `y` into `x`'s node. Return a dictionary mapping every original node
to the node it ended up merged into (itself if never merged).

```python starter
def coalesce(graph, moves, k):
    g = {v: set(ns) for v, ns in graph.items()}
    alias = {v: v for v in graph}
    def find(v):
        while alias[v] != v:
            v = alias[v]
        return v
    # your code here
    return {v: find(v) for v in graph}
```

```python tests
# n = t4 style: t4 and n do not interfere; merging them is safe
G = {"n": {"steps"}, "t4": {"steps"}, "steps": {"n", "t4"}}
m = coalesce(G, [("n", "t4")], 3)
assert m["t4"] == "n" and m["n"] == "n" and m["steps"] == "steps"
# interfering nodes are never merged
G2 = {"x": {"y"}, "y": {"x"}}
assert coalesce(G2, [("x", "y")], 3) == {"x": "x", "y": "y"}
# Briggs's test refuses a merge that creates k neighbours of significant degree
H = {"a": {"p", "q"}, "b": {"r"}, "p": {"a", "q", "r"}, "q": {"a", "p", "r"}, "r": {"b", "p", "q"}}
assert coalesce(H, [("a", "b")], 3) == {v: v for v in H}, "p, q, r all have degree 3 >= k"
assert coalesce(H, [("a", "b")], 4)["b"] == "a", "with k = 4 they are insignificant"
# chains of moves merge transitively
C = {"u": set(), "v": set(), "w": set()}
res = coalesce(C, [("u", "v"), ("v", "w")], 2)
assert res["v"] == "u" and res["w"] == "u"
```

:::hint
For a move `(x, y)`: `a, b = find(x), find(y)`; skip if `a == b` or `b in g[a]`. The merged node's
neighbours are `g[a] | g[b]`; count those `n` with `len(g[n]) >= k`. If fewer than `k`, merge: for
each neighbour `n` of `b`, replace `b` by `a` in `g[n]`; set `g[a] |= g[b]`; delete `g[b]`; and set
`alias[b] = a`.
:::

:::solution
```python
def coalesce(graph, moves, k):
    g = {v: set(ns) for v, ns in graph.items()}
    alias = {v: v for v in graph}
    def find(v):
        while alias[v] != v:
            v = alias[v]
        return v
    for x, y in moves:
        a, b = find(x), find(y)
        if a == b or b in g[a]:
            continue
        merged = g[a] | g[b]
        significant = [n for n in merged if len(g[n]) >= k]
        if len(significant) >= k:
            continue                                  # might make the graph uncolourable
        for n in g[b]:
            g[n].discard(b)
            g[n].add(a)
        g[a] |= g.pop(b)
        alias[b] = a
    return {v: find(v) for v in graph}
```
Why is Briggs's test safe? After merging, simplify can first remove every neighbour of insignificant
degree (they have fewer than $k$ neighbours), leaving the merged node with fewer than $k$
neighbours, so it can be removed too: any graph that simplify could colour before can still be
coloured. In the Collatz code, coalescing `n` with `t4` and `t6` (and `steps` with `t7`) would
remove all three `mv` instructions from the loop, making it as tight as hand-written code.
Aggressive coalescing, which merges every non-interfering pair, removes more copies but can turn a
colourable graph into one that spills, which costs far more than a `mv`.
:::
:::

:::summary
- A variable is **live** where its current value may still be read; liveness is a **backward**
  dataflow problem, $\text{in} = \text{use} \cup (\text{out} - \text{def})$ and
  $\text{out} = \bigcup \text{in}[\text{succ}]$, solved by iterating to a **fixed point**.
- Variables **interfere** if one is defined while the other is live (copies excepted); register
  allocation is **colouring** the **interference graph** with $k$ colours.
- **Chaitin-Briggs**: **simplify** nodes of degree $< k$, choose **spill** candidates by
  loop-weighted cost when stuck (optimistically), then **select** colours in reverse.
- **Spilled** variables live in stack slots, loaded into scratch registers when used.
- The **calling convention** constrains allocation: values live across calls need callee-saved
  registers; precolouring and coalescing let real allocators use caller-saved registers and remove
  copies.
- **Linear scan** trades quality for speed (JITs); SSA interference graphs are chordal and colour
  optimally.
- On the Collatz program, three registers cut the instructions executed almost in half and the memory
  traffic by over 95%.
:::
