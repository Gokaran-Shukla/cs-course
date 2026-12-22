---
title: "Optimisation"
minutes: 100
objectives:
  - "State when a transformation is safe and profitable, and classify optimisations as local, global or interprocedural"
  - "Implement local optimisations: constant folding, algebraic simplification and local value numbering"
  - "Express analyses in the dataflow framework (direction, meet, transfer function, fixed point) and implement liveness and available expressions with one solver"
  - "Optimise SSA code with constant propagation, copy propagation, value numbering, loop-invariant code motion and dead-code elimination, then translate out of SSA correctly"
---

A loop in the program below computes `k * scale + 1` on every iteration, though neither `k` nor
`scale` ever changes inside it; computes `i * base` twice in a row; and tests `scale > 100`, which
is false every time, since `scale` is 32. You would never write code like this on purpose, but
compilers meet it constantly: it is what you get after inlining a function, expanding a macro, or
lowering array indexing into address arithmetic. An optimiser that removes such waste is worth a
factor of two or more on real programs. It must also never, ever change what the program means,
not even for one input in a billion. This lesson is about doing both: finding opportunities with
**dataflow analysis**, exploiting them with transformations that are provably **safe**, and
checking the result, as always, by running the code.

```c
int f(int n, int k) {
    int s = 0; int i = 0; int scale = 4 * 8;
    while (i < n) {
        int base = k * scale + 1;          // the same value on every iteration
        int a = i * base; int b = i * base; // computed twice
        if (scale > 100) s = s - 999;      // never true
        s = s + a + b;
        i = i + 1;
    }
    return s;
}
```

## Safe, profitable, and where

An **optimisation** is a transformation of the IR that preserves its meaning and (usually) makes
it cheaper. Three questions decide whether to apply one:

* **Safety.** Is the result equivalent for *every* input? Equivalence includes side effects and
  failures: deleting a call that prints, or moving a division so that it runs when it previously did
  not (and divides by zero), is wrong even if every other value is unchanged.
* **Profitability.** Is it faster (or smaller)? Moving code out of a loop that runs zero times is
  safe but not profitable; inlining a large function everywhere may make the program slower through
  cache misses.
* **Opportunity.** Where does the pattern occur? Finding that out is the job of analysis.

Optimisations are also classified by how much code they look at:

| Scope | Looks at | Examples |
|---|---|---|
| **Local** | one basic block | constant folding, algebraic simplification, local value numbering, peephole |
| **Global** (intraprocedural) | one whole function's CFG | constant and copy propagation, global CSE, dead-code elimination, loop-invariant code motion |
| **Interprocedural** | several functions | inlining, interprocedural constant propagation, removing unused functions |

**Inlining**, replacing a call by a copy of the callee's body, deserves special mention: it is
rarely a big win by itself, but it exposes the callee's code to every other optimisation in the
context of the caller's actual arguments, which is why it is the most important optimisation in
modern compilers.

## Local optimisation

Inside one basic block there is no control flow, so facts can be tracked by walking forward through
the instructions. Three classic improvements fit in one pass:

* **Constant folding**: `t1 = 4 * 8` becomes `t1 = 32`. (Your lesson 1 compiler did this.)
* **Algebraic simplification**: `x + 0`, `x - 0`, `x * 1` become `x`; `x * 0` and `x - x` become 0.
  These are safe only because MiniC's operands have no side effects and its integers wrap; for
  floating-point numbers, `x * 0` is *not* always 0 (it is `NaN` when `x` is infinite), and
  compilers must not apply such rules without permission.
* **Local value numbering** (**LVN**): if `x + t1` was computed earlier in the block and neither
  operand has changed since, a second `t1 + x` can reuse the first result. A table maps each
  expression, in a canonical form (operands sorted for commutative operators, and replaced by what
  they are known to equal), to the name already holding it. When a variable is overwritten, every
  fact mentioning it is **killed**.

The pass also keeps a map of names known to equal a constant or another name, so later uses see
through copies (**copy propagation** within the block).

```python run
# Local optimisation of one basic block: folding, algebraic identities, value numbering.
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
       "<": lambda a, b: int(a < b), "==": lambda a, b: int(a == b)}
COMMUTATIVE = {"+", "*", "=="}

def simplify(op, a, b):
    """Return a constant or a name equal to `a op b`, or None if no rule applies."""
    if isinstance(a, int) and isinstance(b, int): return OPS[op](a, b)       # folding
    if op == "+" and b == 0 or op == "-" and b == 0 or op == "*" and b == 1: return a
    if op in ("+", "*") and a == (0 if op == "+" else 1): return b
    if op == "*" and 0 in (a, b): return 0
    if op == "-" and a == b: return 0
    return None

def optimise_block(block):
    known = {}            # name -> the constant or name it is equal to (copy/constant propagation)
    table = {}            # (op, a, b) -> a name already holding that value (value numbering)
    out = []
    def kill(x):          # x is being overwritten: forget every fact that mentions it
        for k in [k for k, v in known.items() if v == x or k == x]: del known[k]
        for k in [k for k, v in table.items() if x in k or v == x]: del table[k]
    for ins in block:
        if ins[0] == "copy":
            _, d, a = ins
            a = known.get(a, a)
            kill(d); known[d] = a
            out.append(("copy", d, a))
        elif ins[0] == "bin":
            _, d, op, a, b = ins
            a, b = known.get(a, a), known.get(b, b)
            if op in COMMUTATIVE and str(a) > str(b): a, b = b, a      # canonical order
            v = simplify(op, a, b)
            if v is None and (op, a, b) in table: v = table[op, a, b]  # computed before
            kill(d)
            if v is not None:
                known[d] = v; out.append(("copy", d, v))
            else:
                if d not in (a, b): table[op, a, b] = d
                out.append(("bin", d, op, a, b))
        else:
            out.append(tuple(known.get(x, x) if isinstance(x, str) and i == 1 else x
                             for i, x in enumerate(ins)))
    return out

def show(ins):
    if ins[0] == "copy": return f"{ins[1]} = {ins[2]}"
    if ins[0] == "bin": return f"{ins[1]} = {ins[3]} {ins[2]} {ins[4]}"
    return " ".join(map(str, ins))

block = [("copy", "w", 4), ("bin", "t1", "*", "w", 8),     # w * 8 is a constant: 32
         ("bin", "t2", "+", "x", "t1"), ("bin", "t3", "*", "y", 1),
         ("bin", "t4", "+", "t1", "x"),                    # same as t2 (+ is commutative)
         ("bin", "t5", "-", "t2", "t4"),                   # t2 - t2 = 0
         ("bin", "t6", "+", "t3", "t5"),                   # y + 0 = y
         ("copy", "x", 7),                                 # x changes: t2's expression dies
         ("bin", "t7", "+", "x", 32), ("ret", "t6")]
for before, after in zip(block, optimise_block(block)):
    print(f"{show(before):16} ->  {show(after)}")
```

Six of the ten instructions became copies of constants or of existing names. The copies themselves
are still there; removing the ones that are no longer needed is the job of dead-code elimination,
which needs to know what is used later, possibly in other blocks. That is the next step: global
analysis.

:::example Value numbering by hand
**Problem.** Optimise this block with folding, identities and value numbering, then say which
instructions are dead if only `r` is used afterwards.

```text
a = x * y
b = y * x
c = a - b
d = c + z
x = 5
e = x * y
r = d + e
```

**Plan.** Walk forward with the table of expressions and the map of known equalities.

**Solution.**

1. `a = x * y`: record `(*, x, y) -> a`.
2. `b = y * x`: canonical form `(*, x, y)` is in the table: `b = a`, and `b` is known to equal `a`.
3. `c = a - b`: `b` is `a`, so this is `a - a`: `c = 0`.
4. `d = c + z`: `c` is 0, so `0 + z` is `z`: `d = z`.
5. `x = 5`: kill everything mentioning `x`, including `(*, x, y) -> a`; record `x = 5`.
6. `e = x * y`: `x` is 5: `5 * y`, not in the table (the old entry was killed): `e = 5 * y` is
   computed, and recorded.
7. `r = d + e`: `d` is `z`: `r = z + e`.

**Check.** Only `r` is used later, so working backwards: `r = z + e` needs `z` and `e`; `e = 5 * y`
needs `y`. Everything else (`a`, `b`, `c`, `d`, `x`) is dead, leaving two instructions where there
were seven. If `x` were used later, `x = 5` would stay. The kill in step 5 is essential: without
it, `e` would wrongly reuse `a`, the product of the *old* `x`.
:::

## The dataflow framework

Liveness (lesson 7), definite assignment (lesson 4) and dominators (lesson 5) were all solved the
same way: a fact per program point, equations relating each block's facts to its neighbours', and
iteration until nothing changes. The **dataflow framework**, due to Gary Kildall (1973), names the
parts so that one solver serves every analysis:

| | Liveness | Available expressions | Reaching definitions | Constant propagation |
|---|---|---|---|---|
| Fact | set of variables | set of expressions | set of definitions | map variable to value |
| **Direction** | backward | forward | forward | forward |
| **Meet** (at joins) | union ("on some path") | intersection ("on every path") | union | combine values |
| **Transfer** through a block | $\text{use} \cup (\text{out} - \text{def})$ | $\text{gen} \cup (\text{in} - \text{kill})$ | $\text{gen} \cup (\text{in} - \text{kill})$ | evaluate the block |
| Used for | register allocation, dead code | global CSE | many | constant folding across blocks |

Behind the table is a little algebra. The facts form a **lattice**: a partial order with a meet
operation, finite in height. Transfer functions are **monotone**: more information in means more
information out. Under these conditions, iterating from the **top** element (the most optimistic
guess) reaches the **maximal fixed point**, the best solution the equations allow, in a finite
number of steps. "Optimistic" depends on the meet: for union-based analyses start with empty sets;
for intersection-based ones start with *everything* (as for dominators), so that a loop's back edge,
not yet computed, does not spoil the intersection.

A **worklist** makes the iteration efficient: start with every block; process one; if its output
changed, add the blocks it feeds (successors for forward analyses, predecessors for backward) back
onto the list. Here is one solver and two analyses on a small function:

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

def solve(blocks, direction, transfer, meet, boundary, top):
    """A generic iterative dataflow solver over basic blocks.
    direction: "forward" or "backward"; transfer(label, fact) -> fact through one block;
    meet(list of facts) -> fact where paths join; boundary: the fact at the entry (forward)
    or at the exits (backward); top: the starting guess for every other block."""
    preds = predecessors(blocks)
    succ = {l: successors(b) for l, b in blocks.items()}
    entry = next(iter(blocks))
    IN = {l: top for l in blocks}; OUT = {l: top for l in blocks}
    work = list(blocks)                                   # a worklist of blocks to (re)visit
    while work:
        l = work.pop(0)
        if direction == "forward":
            IN[l] = boundary if l == entry else meet([OUT[p] for p in preds[l]])
            new = transfer(l, IN[l])
            if new != OUT[l]:
                OUT[l] = new; work += [s for s in succ[l] if s not in work]
        else:
            OUT[l] = boundary if not succ[l] else meet([IN[s] for s in succ[l]])
            new = transfer(l, OUT[l])
            if new != IN[l]:
                IN[l] = new; work += [p for p in preds[l] if p not in work]
    return IN, OUT

PROG = """
function g(a, b, c):
    t1 = a + b
    if c goto L1 else L2
L1:
    t2 = a + b
    x = t2 * 2
    goto L3
L2:
    a = a + 1
    x = 0
    goto L3
L3:
    t3 = a + b
    t4 = t3 + x
    return t4
"""
name, params, code = read_tac(PROG)[0]
blocks = to_blocks(code)

# 1. Liveness: backward, union, nothing live at the exits
def live_transfer(l, out):
    live = set(out)
    for ins in reversed(blocks[l]):
        live = (live - set(defs(ins))) | set(uses(ins))
    return frozenset(live)
live_in, live_out = solve(blocks, "backward", live_transfer,
                          lambda facts: frozenset().union(*facts), frozenset(), frozenset())

# 2. Available expressions: forward, intersection; an expression (op, a, b) is available
#    if it has been computed on every path, and no operand has been changed since.
ALL = frozenset((ins[2], ins[3], ins[4]) for b in blocks.values() for ins in b if ins[0] == "bin")
def avail_transfer(l, inn):
    avail = set(inn)
    for ins in blocks[l]:
        for d in defs(ins):                               # overwriting d kills expressions using d
            avail = {e for e in avail if d not in e[1:]}
        if ins[0] == "bin" and ins[1] not in ins[3:]:
            avail.add((ins[2], ins[3], ins[4]))
    return frozenset(avail)
av_in, av_out = solve(blocks, "forward", avail_transfer,
                      lambda facts: frozenset.intersection(*facts), frozenset(), ALL)

fmt = lambda s: sorted(" ".join(map(str, (e[1], e[0], e[2]))) if isinstance(e, tuple) else e for e in s)
for l in blocks:
    print(f"{l:6} live-in {fmt(live_in[l])!s:22} available on entry {fmt(av_in[l])}")
```

**Available expressions** says that `a + b` is available on entry to `L1`: it was computed in the
entry block on the only path there, and neither operand changed. So `t2 = a + b` in `L1` can become
`t2 = t1`, a **global** common subexpression elimination. At `L3`, `a + b` is *not* available,
because the path through `L2` changed `a`; recomputing it there is necessary. The two analyses
differ only in direction, meet, transfer and starting values, which is the whole point of the
framework.

## Optimising in SSA form

On SSA, several global optimisations need no iteration over sets at all, because every name has
exactly one definition, which dominates its uses:

* **Constant propagation.** Give each SSA name a value in the lattice *unknown* (top), a
  *constant* $c$, or *varying* (bottom). An instruction's value comes from its operands'; a phi's
  value is the meet of its operands' (a constant if they agree, varying if they differ). Iterate until
  stable; then replace constant names by their values, and a branch on a constant by a jump, which
  makes the other side unreachable.
* **Copy propagation.** `x = y` means every use of `x` may use `y` instead; in SSA this is always
  safe, because neither can change.
* **Value numbering over the dominator tree** (global CSE). Walk the dominator tree with a table of
  expressions; an expression computed in a block is available in every block it dominates, so a
  later identical expression there reuses the earlier name. Leaving a subtree discards its entries.
* **Dead-code elimination** (**DCE**). Delete any instruction without side effects whose result is
  never used; repeat, since deleting one use may make another definition dead. Calls are kept,
  because they may have effects.
* **Loop-invariant code motion** (**LICM**). Find each loop from its back edge (lesson 5) and its
  **preheader**, the single block outside the loop that jumps to its header. An instruction in the
  loop whose operands are all defined outside the loop computes the same value on every iteration,
  so it can move to the preheader. In SSA there is no danger that the destination is assigned
  elsewhere in the loop.

Finally the code must leave SSA, because machines have no phis. Each phi `x = phi(P1: a, P2: b)`
becomes a copy `x = a` at the end of P1 and `x = b` at the end of P2. Two traps await:

* If P1 has several successors (a **critical edge**, from a block with several successors to a
  block with several predecessors), a copy at the end of P1 would also run on the way to its other
  successors. The cure is to **split** the edge with a new block holding the copies.
* The phis of a block run *in parallel*. After copy propagation, a loop that swaps two variables
  becomes `a = phi(..., L: b)`, `b = phi(..., L: a)`: copying `a = b` then `b = a` loses the old
  `a`. The copies must be **sequentialised** in a safe order, with a temporary to break any cycle
  (an exercise below).

Here is the whole pipeline on the function from the start of the lesson, measured after each pass
by running it in the TAC interpreter:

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

def show(ins):
    op = ins[0]
    if op == "label": return f"{ins[1]}:"
    if op == "copy":  return f"    {ins[1]} = {ins[2]}"
    if op == "bin":   return f"    {ins[1]} = {ins[3]} {ins[2]} {ins[4]}"
    if op == "un":    return f"    {ins[1]} = {ins[2]}{ins[3]}"
    if op == "call":  return f"    {ins[1]} = call {ins[2]}({', '.join(map(str, ins[3]))})"
    if op == "jump":  return f"    goto {ins[1]}"
    if op == "cjump": return f"    if {ins[1]} goto {ins[2]} else {ins[3]}"
    if op == "ret":   return f"    return {ins[1]}"
    if op == "phi":   return f"    {ins[1]} = phi({', '.join(f'{k}: {v}' for k, v in ins[2].items())})"
    raise ValueError(op)

def listing(funcs):
    out = []
    for name, params, code in funcs:
        out.append(f"function {name}({', '.join(params)}):")
        out += [show(i) for i in code]
    return "\n".join(out)

# ---------------- running TAC ----------------
def c_div(a, b): q = abs(a) // abs(b); return q if (a < 0) == (b < 0) else -q
def wrap(v): v &= 0xFFFFFFFF; return v - (1 << 32) if v >= 1 << 31 else v
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
       "/": c_div, "%": lambda a, b: a - b * c_div(a, b),
       "<": lambda a, b: int(a < b), "<=": lambda a, b: int(a <= b),
       ">": lambda a, b: int(a > b), ">=": lambda a, b: int(a >= b),
       "==": lambda a, b: int(a == b), "!=": lambda a, b: int(a != b)}

def run_tac(funcs, name="main", args=(), counter=None):
    """Interpret TAC. counter (a dict) collects the number of instructions executed."""
    table = {f[0]: f for f in funcs}
    _, params, code = table[name]
    labels = {ins[1]: k for k, ins in enumerate(code) if ins[0] == "label"}
    env = dict(zip(params, args))
    val = lambda a: a if isinstance(a, int) else env[a]
    pc, block, prev = 0, None, None
    counter = counter if counter is not None else {}
    while True:
        ins = code[pc]; pc += 1
        op = ins[0]
        if op == "label":
            prev, block = block, ins[1]
            phis = []                          # all phis at the top of a block read at once
            while pc < len(code) and code[pc][0] == "phi":
                phis.append(code[pc]); pc += 1
            values = [val(p[2][prev]) for p in phis]
            for p, v in zip(phis, values):
                env[p[1]] = v
            counter["steps"] = counter.get("steps", 0) + len(phis)
            continue
        counter["steps"] = counter.get("steps", 0) + 1
        assert counter["steps"] < 10**6, "too many steps"
        if op == "copy":    env[ins[1]] = val(ins[2])
        elif op == "bin":   env[ins[1]] = wrap(OPS[ins[2]](val(ins[3]), val(ins[4])))
        elif op == "un":    env[ins[1]] = wrap(-val(ins[3])) if ins[2] == "-" else int(not val(ins[3]))
        elif op == "call":  env[ins[1]] = run_tac(funcs, ins[2], [val(a) for a in ins[3]], counter)
        elif op == "jump":  pc = labels[ins[1]]
        elif op == "cjump": pc = labels[ins[2] if val(ins[1]) else ins[3]]
        elif op == "ret":   return val(ins[1])
        else: raise ValueError(op)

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

def dominators(blocks):
    """Immediate dominators by the Cooper-Harvey-Kennedy iteration."""
    rpo = reverse_postorder(blocks); index = {b: i for i, b in enumerate(rpo)}
    preds, entry = predecessors(blocks), rpo[0]
    idom = {entry: entry}
    def intersect(a, b):
        while a != b:
            while index[a] > index[b]: a = idom[a]
            while index[b] > index[a]: b = idom[b]
        return a
    changed = True
    while changed:
        changed = False
        for b in rpo[1:]:
            done = [p for p in preds[b] if p in idom]
            new = done[0]
            for p in done[1:]: new = intersect(p, new)
            if idom.get(b) != new:
                idom[b], changed = new, True
    return idom

def dominance_frontiers(blocks, idom):
    df, preds = {b: set() for b in blocks}, predecessors(blocks)
    for b in blocks:
        if len(preds[b]) >= 2:
            for p in preds[b]:
                runner = p
                while runner != idom[b]:
                    df[runner].add(b); runner = idom[runner]
    return df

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

def to_ssa(params, blocks):
    """Semi-pruned SSA: phi functions at iterated dominance frontiers, then renaming."""
    idom = dominators(blocks); df = dominance_frontiers(blocks, idom)
    preds = predecessors(blocks); entry = next(iter(blocks))
    # 1. which names live across blocks ("global names"), and where each is defined
    global_names, defsites = set(), {}
    for l, b in blocks.items():
        killed = set()
        for ins in b:
            global_names |= {u for u in uses(ins) if u not in killed}
            for d in defs(ins):
                killed.add(d); defsites.setdefault(d, set()).add(l)
    for p in params: defsites.setdefault(p, set()).add(entry)
    # 2. place phi functions
    phis = {l: {} for l in blocks}              # block -> {variable: {pred: operand}}
    for v in sorted(global_names):
        work = list(defsites.get(v, ()))
        while work:
            d = work.pop()
            for y in df[d]:
                if v not in phis[y]:
                    phis[y][v] = {p: v for p in preds[y]}
                    work.append(y)
    # 3. rename, walking the dominator tree; names with one definition keep their name
    ndefs = {p: 1 for p in params}
    for l, b in blocks.items():
        for v in phis[l]: ndefs[v] = ndefs.get(v, 0) + 1
        for ins in b:
            for d in defs(ins): ndefs[d] = ndefs.get(d, 0) + 1
    children = {l: [] for l in blocks}
    for b in blocks:                                          # in program order
        if idom[b] != b: children[idom[b]].append(b)
    counter, stacks = {}, {}
    def fresh(v):
        counter[v] = counter.get(v, 0) + 1
        name = f"{v}_{counter[v]}" if ndefs[v] > 1 else v
        stacks.setdefault(v, []).append(name)
        return name
    def current(a):
        if not isinstance(a, str): return a
        return stacks[a][-1] if stacks.get(a) else 0     # undefined on this path: never used
    new_params = [fresh(p) for p in params]
    new_blocks = {l: [] for l in blocks}
    def rename(l):
        pushed = []
        for v, args in phis[l].items():
            new_blocks[l].append(("phi", fresh(v), args)); pushed.append(v)
        for ins in blocks[l]:
            op = ins[0]
            if op == "copy":    new = ("copy", ins[1], current(ins[2]))
            elif op == "bin":   new = ("bin", ins[1], ins[2], current(ins[3]), current(ins[4]))
            elif op == "un":    new = ("un", ins[1], ins[2], current(ins[3]))
            elif op == "call":  new = ("call", ins[1], ins[2], [current(a) for a in ins[3]])
            elif op == "cjump": new = ("cjump", current(ins[1]), ins[2], ins[3])
            elif op == "ret":   new = ("ret", current(ins[1]))
            else: new = ins
            if op in ("copy", "bin", "un", "call"):          # the definition gets a new name
                new = (op, fresh(ins[1])) + new[2:]; pushed.append(ins[1])
            new_blocks[l].append(new)
        for s in successors(blocks[l]):                       # fill in our column of their phis
            for v, args in phis[s].items():
                args[l] = current(v)
        for c in children[l]:
            rename(c)
        for v in pushed:
            stacks[v].pop()
    rename(entry)
    return new_params, new_blocks

def flatten(blocks):
    code = []
    for l, b in blocks.items():
        code.append(("label", l)); code += b
    return code

def flatten(blocks):
    code = []
    for l, b in blocks.items():
        code.append(("label", l)); code += b
    return code

PURE = ("copy", "bin", "un")                 # no side effects: safe to delete or move
def fold(op, a, b=None):
    if b is None: return wrap(-a) if op == "-" else int(not a)
    if op in "/%" and b == 0: return None    # leave division by zero for run time
    return wrap(OPS[op](a, b))

def ssa_form(params, code):
    return to_ssa(params, to_blocks(code))

# ---- 1. constant propagation and folding on SSA (sparse: one value per name) ----
def const_prop(blocks):
    BOT = "varying"
    val = {}                                  # name -> int or BOT; missing means "not yet known"
    def get(a): return a if isinstance(a, int) else val.get(a)
    changed = True
    while changed:
        changed = False
        for b in blocks.values():
            for ins in b:
                op, new = ins[0], None
                if op == "copy": new = get(ins[2])
                elif op == "bin":
                    x, y = get(ins[3]), get(ins[4])
                    if BOT in (x, y): new = BOT
                    elif x is not None and y is not None:
                        new = fold(ins[2], x, y); new = BOT if new is None else new
                elif op == "un":
                    x = get(ins[3]); new = x if x in (None, BOT) else fold(ins[2], x)
                elif op == "phi":
                    vs = {get(a) for a in ins[2].values()} - {None}
                    new = vs.pop() if len(vs) == 1 else (BOT if vs else None)
                elif op == "call": new = BOT
                if new is not None and val.get(ins[1]) != new:
                    val[ins[1]] = BOT if ins[1] in val else new
                    changed = True
    consts = {v: c for v, c in val.items() if c != BOT}
    sub = lambda a: consts.get(a, a) if isinstance(a, str) else a
    out = {}
    for l, b in blocks.items():
        nb = []
        for ins in b:
            op = ins[0]
            if op in ("copy", "bin", "un", "phi") and ins[1] in consts:
                nb.append(("copy", ins[1], consts[ins[1]])); continue
            if op == "bin":   ins = ("bin", ins[1], ins[2], sub(ins[3]), sub(ins[4]))
            elif op == "un":  ins = ("un", ins[1], ins[2], sub(ins[3]))
            elif op == "copy": ins = ("copy", ins[1], sub(ins[2]))
            elif op == "call": ins = ("call", ins[1], ins[2], [sub(a) for a in ins[3]])
            elif op == "ret": ins = ("ret", sub(ins[1]))
            elif op == "phi": ins = ("phi", ins[1], {k: sub(a) for k, a in ins[2].items()})
            elif op == "cjump":
                c = sub(ins[1])
                ins = ("jump", ins[2] if c else ins[3]) if isinstance(c, int) else ("cjump", c, ins[2], ins[3])
            nb.append(ins)
        out[l] = nb
    return prune(out)

def prune(blocks):
    """Drop unreachable blocks and the phi arguments that came from them."""
    entry, seen, stack = next(iter(blocks)), set(), [next(iter(blocks))]
    while stack:
        b = stack.pop()
        if b not in seen: seen.add(b); stack += successors(blocks[b])
    preds = predecessors({l: b for l, b in blocks.items() if l in seen})
    out = {}
    for l, b in blocks.items():
        if l in seen:
            out[l] = [("phi", i[1], {p: a for p, a in i[2].items() if p in preds[l]})
                      if i[0] == "phi" else i for i in b]
    return out

# ---- 2. copy propagation: in SSA, x = y means every use of x may use y instead ----
def copy_prop(blocks):
    alias = {}
    for b in blocks.values():
        for ins in b:
            if ins[0] == "copy": alias[ins[1]] = ins[2]
            if ins[0] == "phi" and len(set(ins[2].values())) == 1:
                alias[ins[1]] = next(iter(ins[2].values()))
    def find(a):
        seen = set()
        while isinstance(a, str) and a in alias and a not in seen:
            seen.add(a); a = alias[a]
        return a
    return rewrite(blocks, find)

def rewrite(blocks, f):
    out = {}
    for l, b in blocks.items():
        nb = []
        for ins in b:
            op = ins[0]
            if op == "copy":  ins = ("copy", ins[1], f(ins[2]))
            elif op == "bin": ins = ("bin", ins[1], ins[2], f(ins[3]), f(ins[4]))
            elif op == "un":  ins = ("un", ins[1], ins[2], f(ins[3]))
            elif op == "call": ins = ("call", ins[1], ins[2], [f(a) for a in ins[3]])
            elif op == "cjump": ins = ("cjump", f(ins[1]), ins[2], ins[3])
            elif op == "ret": ins = ("ret", f(ins[1]))
            elif op == "phi": ins = ("phi", ins[1], {k: f(a) for k, a in ins[2].items()})
            nb.append(ins)
        out[l] = nb
    return out

# ---- 3. common subexpressions: value numbering along the dominator tree ----
COMMUTE = {"+", "*", "==", "!="}
def gvn(blocks):
    idom = dominators(blocks)
    children = {l: [] for l in blocks}
    for b in blocks:
        if idom[b] != b: children[idom[b]].append(b)
    same = {}
    def walk(l, table):
        table = dict(table)                       # facts from dominators are visible here
        for ins in blocks[l]:
            if ins[0] in ("bin", "un"):
                key = ins[2:]
                if ins[0] == "bin" and ins[2] in COMMUTE:
                    key = (ins[2],) + tuple(sorted(ins[3:], key=str))
                key = tuple(same.get(a, a) if isinstance(a, str) else a for a in key)
                if key in table: same[ins[1]] = table[key]
                else: table[key] = ins[1]
        for c in children[l]: walk(c, table)
    walk(next(iter(blocks)), {})
    out = rewrite(blocks, lambda a: same.get(a, a) if isinstance(a, str) else a)
    return out

# ---- 4. dead code elimination: delete pure definitions nobody uses, until none are left ----
def dce(blocks):
    while True:
        used = {u for b in blocks.values() for ins in b for u in uses(ins)}
        new = {l: [i for i in b if not (i[0] in PURE + ("phi",) and i[1] not in used)]
               for l, b in blocks.items()}
        if new == blocks: return blocks
        blocks = new

# ---- 5. loop-invariant code motion ----
def licm(blocks):
    idom = dominators(blocks); preds = predecessors(blocks)
    def dominates(a, b):
        while b != a and idom[b] != b: b = idom[b]
        return a == b
    blocks = {l: list(b) for l, b in blocks.items()}
    for latch, b in list(blocks.items()):
        for header in successors(b):
            if not dominates(header, latch): continue         # not a back edge
            body, work = {header, latch}, [latch]             # natural loop of latch -> header
            while work:
                n = work.pop()
                if n != header:
                    for p in preds[n]:
                        if p not in body: body.add(p); work.append(p)
            outside = [p for p in preds[header] if p not in body]
            if len(outside) != 1 or successors(blocks[outside[0]]) != [header]:
                continue                                       # no usable preheader
            pre = outside[0]
            defined_in = {i[1] for l in body for i in blocks[l] if defs(i)}
            moved = True
            while moved:
                moved = False
                for l in body:
                    for ins in list(blocks[l]):
                        if (ins[0] in ("bin", "un") and ins[2] not in ("/", "%")
                                and not set(uses(ins)) & defined_in):
                            blocks[l].remove(ins)
                            blocks[pre].insert(len(blocks[pre]) - 1, ins)
                            defined_in.discard(ins[1]); moved = True
    return blocks

# ---- leaving SSA: split critical edges, then turn each phi into copies on its edges ----
def out_of_ssa(blocks):
    blocks = {l: list(b) for l, b in blocks.items()}
    n = 0
    for l in list(blocks):
        phis = [i for i in blocks[l] if i[0] == "phi"]
        if not phis: continue
        blocks[l] = [i for i in blocks[l] if i[0] != "phi"]
        for p in predecessors(blocks)[l]:
            copies = [(i[1], i[2][p]) for i in phis if i[1] != i[2][p]]
            target = p
            if len(successors(blocks[p])) > 1:                 # critical edge: split it
                n += 1; target = f"{l}_from_{p}"
                blocks[target] = [("jump", l)]
                t = blocks[p][-1]
                blocks[p][-1] = ("cjump", t[1], target if t[2] == l else t[2], target if t[3] == l else t[3])
            seq = sequentialise(copies)
            blocks[target][-1:-1] = [("copy", d, s) for d, s in seq]
    return blocks

def sequentialise(copies):
    """Order a parallel copy so no source is overwritten before it is read."""
    pending, out, k = list(copies), [], 0
    while pending:
        ready = [c for c in pending if c[0] not in {s for _, s in pending}]
        if ready:
            out.append(ready[0]); pending.remove(ready[0])
        else:                                                  # a cycle such as a<-b, b<-a
            d, s = pending[0]; k += 1; tmp = f"swap{k}"
            out.append((tmp, s)); pending[0] = (d, tmp)
    return out

PROG = """
function f(n, k):
    s = 0
    i = 0
    t1 = 4 * 8
    scale = t1
    goto L1
L1:
    t2 = i < n
    if t2 goto L2 else L3
L2:
    t3 = k * scale
    t4 = t3 + 1
    base = t4
    t5 = i * base
    a = t5
    t6 = i * base
    b = t6
    t7 = scale > 100
    if t7 goto L4 else L5
L4:
    t8 = s - 999
    s = t8
    goto L5
L5:
    t9 = s + a
    t10 = t9 + b
    s = t10
    t11 = i + 1
    i = t11
    goto L1
L3:
    return s
"""

funcs = read_tac(PROG)
name, params, code = funcs[0]
def measure(params, blocks, label):
    fn = [(name, params, flatten(blocks))]
    counter = {}
    result = run_tac(fn, name, [50, 3], counter)
    size = sum(len(b) for b in blocks.values())
    print(f"{label:28} {size:3} instructions in the code, {counter['steps']:5} executed, f(50, 3) = {result}")
    return fn

measure(params, to_blocks(code), "original")
p, blocks = to_ssa(params, to_blocks(code))
measure(p, blocks, "SSA form")
for label, opt in [("constant propagation", const_prop), ("copy propagation", copy_prop),
                   ("value numbering (CSE)", gvn), ("loop-invariant code motion", licm),
                   ("dead-code elimination", dce)]:
    blocks = opt(blocks)
    measure(p, blocks, "+ " + label)
final = measure(p, out_of_ssa(blocks), "out of SSA")
print()
print(listing(final))
for n, k in [(0, 0), (1, 5), (7, -2), (40, 9)]:
    assert run_tac(funcs, "f", [n, k]) == run_tac(final, "f", [n, k])
print("\nsame results as the original on every test input")
```

Read the table carefully, because it shows how optimisers really work.

1. **SSA form** adds phi functions (counted as instructions; they will become copies).
2. **Constant propagation** discovers that `scale` is 32, folds `scale > 100` to false, turns the
   branch into a jump, and the block `L4` (`s = s - 999`) disappears as unreachable.
3. **Copy propagation** and **value numbering** change no counts, but they rewrite every use of a
   copied name to the original, and make `t6 = i * base` reuse `t5`.
4. **LICM** moves `k * 32 + 1` to the entry block, saving two instructions per iteration.
5. **DCE** then deletes everything the earlier passes made useless: the copies, the second
   multiplication, the phis that now just pass values through. The code halves.

The propagation passes delete nothing themselves; they make code dead, and DCE collects it. This
is typical: optimisations **enable** each other, so compilers run them in sequences, often several
times. Which order is best (the **phase-ordering problem**) has no general answer; GCC's and LLVM's
`-O2` pipelines are carefully tuned lists of dozens of passes, some run repeatedly.

Combined with register allocation, the effect compounds. Compiled with lesson 6's naive generator,
`f(50, 3)` plus a `main` that calls it runs in 2,636 RISC-V instructions on the simulator; with
lesson 7's register allocator, 1,096; optimised by this pipeline first and then
register-allocated, 592: under a quarter of the naive count. Connecting the passes this way is part
of the project.

:::example Is this motion safe?
**Problem.** Can LICM move `t = a / b` out of the loop below to the preheader? What about
`u = a * b`?

```c
while (b != 0 && i < n) {
    t = a / b;
    u = a * b;
    s = s + t + u;
    i = i + 1;
}
```

**Plan.** Check invariance (operands not changed in the loop), then whether running the instruction
*before* the loop, possibly when the loop body never runs, could change the program's behaviour.

**Solution.**

1. Both are invariant: `a` and `b` are not assigned in the loop.
2. `u = a * b` cannot fail and has no side effect, and in SSA its name is not used before the loop.
   Executing it once before the loop, even if the loop runs zero times, changes nothing observable.
   **Safe.**
3. `t = a / b` can trap. If `b` is 0, the loop body never runs, so the original program never
   divides; the moved division would divide by zero in the preheader. **Unsafe.**

**Check.** That is why the `licm` pass in the program never moves `/` or `%`. Real compilers can
still move such instructions when they can prove the divisor non-zero, or by **loop rotation**:
turning `while (c) S` into `if (c) do S while (c)`, which creates a place that runs only when the
loop runs at least once.
:::

:::aside Trusting the optimiser
Optimisers are the buggiest part of compilers, because their correctness depends on subtle
arguments about all inputs. Four lines of defence exist. **Differential testing**, as in this module,
compares optimised and unoptimised runs on many inputs; random program generators such as Csmith
and YARPGen have found hundreds of bugs in GCC and LLVM this way. **Translation validation** checks,
after each compilation, that the output is equivalent to the input, with an SMT solver; the Alive2
tool does this for LLVM's peephole rules. **Verified compilers** such as CompCert carry a
machine-checked proof that every pass preserves meaning. And language designers decide what
"meaning" is: in C, signed integer overflow is **undefined behaviour**, so a C compiler may assume
`i + 1 > i` is always true and optimise accordingly. MiniC defines overflow to wrap, which rules out
that optimisation but makes every program's meaning unambiguous.
:::

:::warning Common mistakes
1. **Forgetting to kill facts.** After `x = 5`, an earlier `x * y` is no longer the same value.
   Every local and global analysis must remove facts that mention an overwritten variable.
2. **Deleting or moving instructions with effects.** Calls may print or modify memory; divisions
   may trap. DCE must keep them, and LICM must not move them where they might run when they did
   not before.
3. **Starting an intersection analysis with empty sets.** Then a loop header's meet with the
   not-yet-computed back edge is empty, and nothing is ever available inside loops. Start such
   analyses at "everything" (the top of the lattice).
4. **Placing phi copies on critical edges, or sequentially.** Split critical edges, and
   sequentialise each block's parallel copies with a temporary for cycles, or the lost-copy and swap
   problems corrupt values.
5. **Trusting an optimisation without testing.** Every pass must be checked by running original and
   optimised code on many inputs, including edge cases such as loops that run zero times.
:::

:::quiz Quick check
- q: "After local value numbering, what replaces the last instruction of this block?"
  code: |
    t1 = a + b
    a = 7
    t2 = b + a
  lang: text
  options: ["`t2 = t1`", "`t2 = b + 7` (or `t2 = 7 + b`): a must be recomputed", "`t2 = 14`", "Nothing changes; t2 is deleted"]
  answer: B
  solution: |
    1. `t1 = a + b` records `(+, a, b) -> t1`.
    2. `a = 7` overwrites `a`, which kills every fact mentioning `a`, including that entry.
    3. `t2 = b + a`: `a` is known to be 7, so the expression is `7 + b` in canonical form, not in the table. It is computed: **B**.
    4. A would be wrong (t1 used the old `a`); C would need `b` to be known; D: t2 is not known to be dead.
- q: "Available expressions is a forward analysis whose meet is intersection. What should the facts at every non-entry block start as?"
  options: ["The empty set", "The set of all expressions in the function", "The set computed in the entry block", "It does not matter"]
  answer: B
  solution: |
    1. Intersection is the meet, so the optimistic (top) value is the full set: intersecting with it changes nothing.
    2. Starting from empty sets would make every loop header's meet empty on the first pass, and the analysis would never discover expressions available around loops.
    3. So start with **all expressions** (B); the iteration then removes what is not available.
- q: "Which transformations are always safe in MiniC SSA code? Select all that apply."
  type: multi
  options: ["Deleting `t5 = a * b` when `t5` has no uses", "Deleting `t9 = call log(x)` when `t9` has no uses", "Replacing every use of `x_2` by `y_1` after `x_2 = y_1`", "Moving `t = a / b` from a loop body to its preheader when `a` and `b` are defined outside the loop"]
  answer: [A, C]
  solution: |
    1. A: a multiplication has no side effect and cannot fail, so an unused one can go.
    2. B: the call may have side effects (printing, changing memory), so it must stay even if its result is unused.
    3. C: in SSA, neither `x_2` nor `y_1` is ever reassigned, so they are equal everywhere `x_2` is visible.
    4. D: if the loop runs zero times with `b == 0`, the moved division traps where the original did not. So **A and C**.
- q: "Why does the optimisation pipeline run dead-code elimination after constant and copy propagation?"
  options: ["Propagation passes delete their own dead code", "Propagation makes definitions unused, and DCE removes them", "DCE must run first or propagation fails", "DCE only works on code that is not in SSA form"]
  answer: B
  solution: |
    1. Constant and copy propagation rewrite uses: after `x = 5`, uses of `x` become `5`, so `x = 5` may have no uses left.
    2. They do not delete anything themselves, which keeps each pass simple.
    3. DCE then removes the definitions that became unused: **B**. Passes enable each other, which is why pass order matters.
:::

## Exercises

:::exercise [easy] Fold one instruction
Write `fold_ins(ins)` for a three-address instruction. If it is `("bin", d, op, a, b)` with `op` in
`+ - *` and either both operands are integers, or an identity applies (`x + 0`, `0 + x`, `x - 0`,
`x * 1`, `1 * x` give `x`; `x * 0`, `0 * x`, `x - x` give 0), return `("copy", d, value)`. Otherwise
return the instruction unchanged.

```python starter
def fold_ins(ins):
    # your code here
    return ins
```

```python tests
assert fold_ins(("bin", "t", "*", 4, 8)) == ("copy", "t", 32)
assert fold_ins(("bin", "t", "-", 3, 10)) == ("copy", "t", -7)
assert fold_ins(("bin", "t", "+", "x", 0)) == ("copy", "t", "x")
assert fold_ins(("bin", "t", "+", 0, "x")) == ("copy", "t", "x")
assert fold_ins(("bin", "t", "*", 1, "y")) == ("copy", "t", "y")
assert fold_ins(("bin", "t", "*", "y", 0)) == ("copy", "t", 0)
assert fold_ins(("bin", "t", "-", "y", "y")) == ("copy", "t", 0)
assert fold_ins(("bin", "t", "-", 0, "y")) == ("bin", "t", "-", 0, "y"), "0 - y is not y"
assert fold_ins(("bin", "t", "+", "x", "y")) == ("bin", "t", "+", "x", "y")
assert fold_ins(("copy", "t", "x")) == ("copy", "t", "x")
```

:::solution
```python
def fold_ins(ins):
    if ins[0] != "bin":
        return ins
    _, d, op, a, b = ins
    if isinstance(a, int) and isinstance(b, int):
        return ("copy", d, {"+": a + b, "-": a - b, "*": a * b}[op])
    if op == "+" and b == 0: return ("copy", d, a)
    if op == "+" and a == 0: return ("copy", d, b)
    if op == "-" and b == 0: return ("copy", d, a)
    if op == "-" and a == b: return ("copy", d, 0)
    if op == "*" and 1 in (a, b): return ("copy", d, b if a == 1 else a)
    if op == "*" and 0 in (a, b): return ("copy", d, 0)
    return ins
```
Subtraction is not commutative, so `0 - y` is `-y`, not `y`: each identity must be stated for the
side where it holds. For 32-bit wrapping integers all of these identities are exact; with C's
undefined overflow or with floating point, compilers need more care.
:::
:::

:::exercise [easy] Dead code in a block
Write `dce_block(block, live_out)` that removes from a basic block every `copy`, `bin` or `un`
instruction whose destination is not live after it, walking backwards from `live_out` and updating
the live set as you go (as in lesson 7). Keep `call`, `cjump`, `jump` and `ret` instructions always.
A removed instruction's operands must not become live because of it.

```python starter
def dce_block(block, live_out):
    live, kept = set(live_out), []
    # your code here
    return kept
```

```python tests
blk = [("copy", "a", 1), ("bin", "b", "+", "a", "x"), ("bin", "c", "*", "b", 2),
       ("copy", "a", 5), ("call", "r", "log", ["a"]), ("ret", "c")]
assert dce_block(blk, set()) == [("copy", "a", 1), ("bin", "b", "+", "a", "x"),
                                 ("bin", "c", "*", "b", 2), ("copy", "a", 5),
                                 ("call", "r", "log", ["a"]), ("ret", "c")]
blk2 = [("copy", "a", 1), ("bin", "b", "+", "a", "x"), ("copy", "a", 5), ("ret", "a")]
assert dce_block(blk2, set()) == [("copy", "a", 5), ("ret", "a")], "b, and the first a, are dead"
blk3 = [("bin", "t", "*", "x", "x"), ("copy", "y", "t"), ("jump", "L1")]
assert dce_block(blk3, {"x"}) == [("jump", "L1")]
assert dce_block(blk3, {"y"}) == blk3
```

:::hint
Walk `reversed(block)`. If an instruction is pure and its destination is not in `live`, skip it
(do not update `live`). Otherwise keep it, then apply `live = (live - defs) | uses`. Reverse `kept`
at the end.
:::

:::solution
```python
def dce_block(block, live_out):
    live, kept = set(live_out), []
    for ins in reversed(block):
        op = ins[0]
        if op in ("copy", "bin", "un") and ins[1] not in live:
            continue                                   # dead: its operands need not be live
        if op == "copy":   defs, uses = [ins[1]], [ins[2]]
        elif op == "bin":  defs, uses = [ins[1]], [ins[3], ins[4]]
        elif op == "un":   defs, uses = [ins[1]], [ins[3]]
        elif op == "call": defs, uses = [ins[1]], list(ins[3])
        elif op in ("cjump", "ret"): defs, uses = [], [ins[1]]
        else:              defs, uses = [], []
        kept.append(ins)
        live = (live - set(defs)) | {u for u in uses if isinstance(u, str)}
    return kept[::-1]
```
Walking backwards removes whole chains in one pass: in `blk3` with only `x` live, `y = t` is dead,
so `t` never becomes live, so `t = x * x` is dead too. In the first test nothing can go: the call stays although
`r` is unused (it may have effects), and it reads the second `a`, so `a = 5` stays; `c` is returned,
so `c = b * 2`, `b = a + x` and the first `a = 1` are all needed too.
:::
:::

:::exercise [medium] Local value numbering
Write `lvn(block)` that performs common-subexpression elimination within a block: for each
`("bin", d, op, a, b)`, if the same expression (with operands in sorted order for `+`, `*` and
`==`) was computed earlier into a name that still holds it, replace the instruction with
`("copy", d, that_name)`. Remember that assigning any variable `x` (by any instruction) kills every
recorded expression that uses `x` as an operand, and every entry whose result name is `x`. Other
instructions are kept unchanged. (No folding or copy propagation: only this.)

```python starter
def lvn(block):
    table, out = {}, []
    # your code here
    return out
```

```python tests
blk = [("bin", "t1", "+", "a", "b"), ("bin", "t2", "+", "b", "a"), ("bin", "t3", "*", "t1", "t2"),
       ("copy", "a", 0), ("bin", "t4", "+", "a", "b"), ("bin", "t5", "*", "t1", "t2")]
assert lvn(blk) == [("bin", "t1", "+", "a", "b"), ("copy", "t2", "t1"),
                    ("bin", "t3", "*", "t1", "t2"), ("copy", "a", 0),
                    ("bin", "t4", "+", "a", "b"), ("copy", "t5", "t3")]
blk2 = [("bin", "x", "-", "p", "q"), ("bin", "y", "-", "q", "p"), ("bin", "z", "-", "p", "q")]
assert lvn(blk2) == [("bin", "x", "-", "p", "q"), ("bin", "y", "-", "q", "p"), ("copy", "z", "x")]
blk3 = [("bin", "x", "+", "a", "b"), ("bin", "x", "+", "x", 1), ("bin", "y", "+", "a", "b")]
assert lvn(blk3)[2] == ("bin", "y", "+", "a", "b"), "x no longer holds a + b"
blk4 = [("bin", "s", "+", "s", 1), ("bin", "t", "+", "s", 1)]
assert lvn(blk4) == blk4, "s + 1 after s changed is a new value"
```

:::hint
For a `bin`, build the key, look it up (replacing the instruction with a copy if found), then kill
facts involving the destination `d`, and finally record `key -> d` only if `d` is not one of the
operands (in `s = s + 1`, the recorded expression would describe the old `s`). For other
instructions that define a name, just kill.
:::

:::solution
```python
def lvn(block):
    table, out = {}, []
    def kill(x):
        for key in [k for k, v in table.items() if v == x or x in k[1:]]:
            del table[key]
    for ins in block:
        if ins[0] == "bin":
            _, d, op, a, b = ins
            key = (op, a, b)
            if op in ("+", "*", "=="):
                key = (op,) + tuple(sorted((a, b), key=str))
            if key in table:
                new = ("copy", d, table[key])
            else:
                new = ins
            kill(d)
            if new[0] == "bin" and d not in (a, b):
                table[key] = d
            out.append(new)
        else:
            if ins[0] in ("copy", "un", "call"):
                kill(ins[1])
            out.append(ins)
    return out
```
`t5 = t1 * t2` is recognised as `t3`, even after `a` changed, because `t1` and `t2` themselves
did not change: values, not source expressions, are what matter. In `blk3` the second instruction
overwrites `x`, so the entry `a + b -> x` must go, otherwise `y` would receive `x + 1`. Production
LVN gives each *value* a number and works on numbers rather than names, which also catches
`x = a + b; y = x; z = y` chains without a separate copy-propagation pass.
:::
:::

:::exercise [medium] Reaching definitions
A **definition** `(label, i)` (instruction `i` of block `label`, assigning some variable) **reaches**
a point if there is a path from it to that point along which the variable is not reassigned.
Write `reaching(blocks, succ)` returning, for each block, the set of definitions that reach its
entry. It is a forward analysis with union as the meet: $\text{in}[B] = \bigcup_{P} \text{out}[P]$,
and $\text{out}[B]$ is $\text{in}[B]$ minus the definitions of every variable the block assigns,
plus the block's own last definition of each variable it assigns. Blocks are lists of
`("copy", x, ...)`, `("bin", x, ...)` and other TAC tuples; only `copy` and `bin` define.

```python starter
def reaching(blocks, succ):
    defs_of = {}                                   # variable -> all its definitions
    for l, b in blocks.items():
        for i, ins in enumerate(b):
            if ins[0] in ("copy", "bin"):
                defs_of.setdefault(ins[1], set()).add((l, i))
    var_of = {d: v for v, ds in defs_of.items() for d in ds}
    IN = {l: set() for l in blocks}
    # your code here: iterate to a fixed point
    return IN
```

```python tests
blocks = {
    "B0": [("copy", "i", 0), ("copy", "s", 0), ("jump", "B1")],
    "B1": [("bin", "t", "<", "i", "n"), ("cjump", "t", "B2", "B3")],
    "B2": [("bin", "s", "+", "s", "i"), ("bin", "i", "+", "i", 1), ("jump", "B1")],
    "B3": [("ret", "s")],
}
succ = {"B0": ["B1"], "B1": ["B2", "B3"], "B2": ["B1"], "B3": []}
r = reaching(blocks, succ)
assert r["B0"] == set()
assert r["B1"] == {("B0", 0), ("B0", 1), ("B2", 0), ("B2", 1), ("B1", 0)}, sorted(r["B1"])
assert r["B3"] == {("B0", 0), ("B0", 1), ("B2", 0), ("B2", 1), ("B1", 0)}
assert r["B2"] == r["B1"]
```

:::hint
`preds` first. Then `while changed:` for each block: `inn = union of out[p]`; walk the block,
removing all of `defs_of[x]` and adding `(l, i)` at each definition of `x`; store `out[l]`. Compare
the new `in`/`out` with the old ones.
:::

:::solution
```python
def reaching(blocks, succ):
    defs_of = {}
    for l, b in blocks.items():
        for i, ins in enumerate(b):
            if ins[0] in ("copy", "bin"):
                defs_of.setdefault(ins[1], set()).add((l, i))
    var_of = {d: v for v, ds in defs_of.items() for d in ds}
    IN = {l: set() for l in blocks}
    OUT = {l: set() for l in blocks}
    preds = {l: [p for p in blocks if l in succ[p]] for l in blocks}
    changed = True
    while changed:
        changed = False
        for l, b in blocks.items():
            inn = set().union(*(OUT[p] for p in preds[l])) if preds[l] else set()
            cur = set(inn)
            for i, ins in enumerate(b):
                if ins[0] in ("copy", "bin"):
                    cur -= defs_of[ins[1]]
                    cur.add((l, i))
            if inn != IN[l] or cur != OUT[l]:
                IN[l], OUT[l], changed = inn, cur, True
    return IN
```
At the loop header `B1`, both the initial definitions of `i` and `s` (from `B0`) and the ones from
the loop body (`B2`) reach: which one supplies the value depends on the iteration. That is exactly
the situation a phi function records explicitly in SSA. Reaching definitions was the classic way to
build **use-def chains** before SSA; SSA makes the chains part of the program itself.
:::
:::

:::exercise [hard] Sequentialise parallel copies
When leaving SSA, the phis of a block become a **parallel copy**: a list of pairs `(dest, src)`
whose sources are all read before any destination is written. Write `sequentialise(copies)`
returning an equivalent list of ordinary, one-at-a-time copies. Emit a copy only when its
destination is not the source of any copy still waiting; when every remaining copy is blocked (a
cycle), copy one source into a fresh temporary `"tmp1"` (then `"tmp2"`, ...) and redirect the
copies that read it. Drop copies whose destination equals their source. Destinations are
distinct.

```python starter
def sequentialise(copies):
    pending = [(d, s) for d, s in copies if d != s]
    out, n = [], 0
    # your code here
    return out
```

```python tests
import itertools, random
def parallel(copies, env):
    env = dict(env); new = {d: env[s] if isinstance(s, str) else s for d, s in copies}
    env.update(new); return env
def sequential(seq, env):
    env = dict(env)
    for d, s in seq:
        env[d] = env[s] if isinstance(s, str) else s
    return env
start = {v: k for k, v in enumerate("abcdefg")}
def same(copies):
    seq = sequentialise(copies)
    got = sequential(seq, start)
    want = parallel(copies, start)
    return all(got[v] == want[v] for v in "abcdefg")
assert same([("a", "b"), ("b", "a")]), "swap"
assert same([("a", "b"), ("b", "c"), ("c", "a")]), "rotation"
assert same([("a", "b"), ("c", "a")]), "chain: copy c = a before a is overwritten"
assert same([("a", 5), ("b", "a")])
assert sequentialise([("x", "x")]) == []
random.seed(3)
for _ in range(200):
    dests = random.sample("abcdefg", random.randint(1, 7))
    copies = [(d, random.choice("abcdefg")) for d in dests]
    assert same(copies), copies
```

:::hint
In a loop: `blocked = {s for _, s in pending}`; find a pending `(d, s)` with `d not in blocked`. If
found, emit it and remove it. Otherwise take the first pending pair `(d, s)`, emit
`(tmp, s)`, and replace `s` by `tmp` in every pending pair that reads `s`.
:::

:::solution
```python
def sequentialise(copies):
    pending = [(d, s) for d, s in copies if d != s]
    out, n = [], 0
    while pending:
        sources = {s for _, s in pending}
        ready = [(d, s) for d, s in pending if d not in sources]
        if ready:
            out.append(ready[0])
            pending.remove(ready[0])
        else:
            d, s = pending[0]
            n += 1
            tmp = f"tmp{n}"
            out.append((tmp, s))
            pending = [(d2, tmp if s2 == s else s2) for d2, s2 in pending]
    return out
```
A copy whose destination nobody still needs to read can go first: that resolves every chain. What
remains is a set of cycles (each variable both read and written), and saving one value of a cycle in
a temporary breaks it into a chain. The swap `a, b = b, a` becomes `tmp1 = a; a = b; b = tmp1`. This
is the same problem as Python's tuple assignment, and the same problem a register allocator meets
when moving arguments into `a0`-`a7` if some arguments are already in the wrong argument registers.
:::
:::

:::exercise [hard] Natural loops
Write `natural_loops(succ, idom)` returning a dictionary from each loop header to the set of blocks
in its loop. An edge `B -> H` is a **back edge** if `H` dominates `B` (walk up `idom` from `B`; the
entry's `idom` is itself). The **natural loop** of a back edge is `H` plus every block that can reach
`B` without passing through `H`: collect it by searching backwards along predecessors from `B`,
stopping at `H`. If several back edges share a header, merge their loops.

```python starter
def natural_loops(succ, idom):
    preds = {b: [] for b in succ}
    for b, ss in succ.items():
        for s in ss:
            preds[s].append(b)
    def dominates(a, b):
        while True:
            if a == b: return True
            if idom[b] == b: return False
            b = idom[b]
    loops = {}
    # your code here
    return loops
```

```python tests
succ = {"entry": ["L1"], "L1": ["L2", "L6"], "L2": ["L3", "L4"], "L3": ["L5"],
        "L4": ["L5"], "L5": ["L1"], "L6": []}
idom = {"entry": "entry", "L1": "entry", "L2": "L1", "L3": "L2", "L4": "L2", "L5": "L2", "L6": "L1"}
assert natural_loops(succ, idom) == {"L1": {"L1", "L2", "L3", "L4", "L5"}}
# nested loops: an inner loop H2 inside the outer loop H1
s2 = {"S": ["H1"], "H1": ["H2", "X"], "H2": ["B2", "C"], "B2": ["H2"], "C": ["H1"], "X": []}
i2 = {"S": "S", "H1": "S", "H2": "H1", "B2": "H2", "C": "H2", "X": "H1"}
assert natural_loops(s2, i2) == {"H1": {"H1", "H2", "B2", "C"}, "H2": {"H2", "B2"}}
# a self-loop, and a 'continue'-style second back edge to the same header
s3 = {"S": ["H"], "H": ["H", "A", "E"], "A": ["H", "B"], "B": ["H"], "E": []}
i3 = {"S": "S", "H": "S", "A": "H", "B": "A", "E": "H"}
assert natural_loops(s3, i3) == {"H": {"H", "A", "B"}}
assert natural_loops({"S": ["T"], "T": []}, {"S": "S", "T": "S"}) == {}
```

:::hint
For each edge `b -> h` with `dominates(h, b)`: start `body = {h, b}` and a stack `[b]`; pop a block
`n`, and unless `n` is `h`, push every predecessor not yet in `body`. Then
`loops.setdefault(h, set()).update(body)`.
:::

:::solution
```python
def natural_loops(succ, idom):
    preds = {b: [] for b in succ}
    for b, ss in succ.items():
        for s in ss:
            preds[s].append(b)
    def dominates(a, b):
        while True:
            if a == b: return True
            if idom[b] == b: return False
            b = idom[b]
    loops = {}
    for b, ss in succ.items():
        for h in ss:
            if dominates(h, b):                       # b -> h is a back edge
                body, stack = {h, b}, [b]
                while stack:
                    n = stack.pop()
                    if n == h:
                        continue
                    for p in preds[n]:
                        if p not in body:
                            body.add(p); stack.append(p)
                loops.setdefault(h, set()).update(body)
    return loops
```
Searching backwards from the end of the back edge and stopping at the header finds exactly the
blocks that can be on an iteration of the loop. The header dominates them all, which is what makes
the **preheader** (the block just before the header) a safe place to hoist invariant code, and what
lets the spill-cost heuristic of lesson 7 weight variables by loop depth: the depth of a block is
the number of natural loops containing it. In the nested example, `B2` is inside both loops (depth
2), and `C` only inside the outer one.
:::
:::

:::summary
- An optimisation must be **safe** (same meaning, including effects and failures, for every input)
  and should be **profitable**; analyses find the **opportunities**. Scope can be local, global or
  interprocedural; **inlining** enables most of the rest.
- **Local** passes fold constants, apply algebraic identities and do **value numbering**, killing
  facts when variables are overwritten.
- The **dataflow framework** (direction, meet, transfer, lattice, worklist to a fixed point) solves
  liveness, available expressions, reaching definitions and constant propagation with one solver.
- On **SSA**, constant propagation, copy propagation, dominator-tree value numbering, **DCE** and
  **LICM** become simple; passes enable each other, and their order matters.
- Leaving SSA needs **critical-edge splitting** and **sequentialised parallel copies**.
- Optimisers must be tested relentlessly: differential testing, translation validation and verified
  compilers are the tools; the language's definition of "meaning" (wrapping or undefined overflow)
  decides what is allowed.
:::
