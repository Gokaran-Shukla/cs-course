---
title: "LLVM and MLIR"
minutes: 115
objectives:
  - "Read and write LLVM IR: modules, functions, basic blocks, SSA values, phi, getelementptr, flags and metadata"
  - "Write a function pass for LLVM's new pass manager, using use lists, replaceAllUsesWith and analyses, and run it with opt"
  - "Explain the stages of LLVM's back end and implement list scheduling with a critical-path priority"
  - "Explain MLIR's dialects, operations, regions and progressive lowering, and write rewrite patterns applied by a greedy driver"
---

Clang, the Rust compiler, Swift, Julia, Zig, the Flang Fortran compiler, and the GPU compilers of
several hardware vendors all have something in common: none of them contains its own optimiser for
loops, inlining or register allocation. They translate their languages into one intermediate
language, **LLVM IR**, and hand it to the same library. A pass you write for LLVM therefore
optimises all of those languages at once, and an improvement to LLVM's x86 back end speeds up all of
them. This shared middle is why a compiler can be built today by a small team. But it also has a
limit: by the time a TensorFlow graph or a Fortran array statement has been lowered to LLVM IR,
everything is loads, stores and loops, and the high-level structure that made optimisation easy is
gone. **MLIR** was built to fix that. This lesson teaches you to read LLVM IR, write passes for it,
look inside its back end, and then step up a level to MLIR.

## Reading LLVM IR

An LLVM **module** (one per source file) contains global variables and **functions**. A function
contains **basic blocks**, each a label followed by instructions and ending in exactly one
**terminator** (`br`, `ret`, `switch`, `unreachable`, ...). Values are in SSA form: `%name` is a local
value defined once, `@name` a global. Every value has a **type**: integers of any width (`i1`, `i8`,
`i32`, `i64`), floating point (`float`, `double`), vectors (`<4 x i32>`), aggregates, and a single
opaque pointer type `ptr` (typed pointers such as `i32*` were removed in LLVM 17; you will still see
them in older material). Local variables that have their address taken stay in memory, created with
`alloca`; all others become SSA values after `mem2reg`, as you saw in lesson 1.

Here is a summation loop and, below it, what `clang -O1` makes of it (simplified: names, attributes
and exact output vary with the version).

```c
int sum(int *a, int n) {
    int s = 0;
    for (int i = 0; i < n; i++) s += a[i];
    return s;
}
```

```llvm
define i32 @sum(ptr noundef readonly %a, i32 noundef %n) {
entry:
  %cmp4 = icmp sgt i32 %n, 0
  br i1 %cmp4, label %for.body.preheader, label %for.cond.cleanup

for.body.preheader:
  %wide.trip.count = zext i32 %n to i64
  br label %for.body

for.body:
  %iv = phi i64 [ 0, %for.body.preheader ], [ %iv.next, %for.body ]
  %s.05 = phi i32 [ 0, %for.body.preheader ], [ %add, %for.body ]
  %arrayidx = getelementptr inbounds i32, ptr %a, i64 %iv
  %0 = load i32, ptr %arrayidx, align 4
  %add = add nsw i32 %0, %s.05
  %iv.next = add nuw nsw i64 %iv, 1
  %exitcond = icmp eq i64 %iv.next, %wide.trip.count
  br i1 %exitcond, label %for.cond.cleanup.loopexit, label %for.body

for.cond.cleanup.loopexit:
  %add.lcssa = phi i32 [ %add, %for.body ]
  br label %for.cond.cleanup

for.cond.cleanup:
  %s.0.lcssa = phi i32 [ 0, %entry ], [ %add.lcssa, %for.cond.cleanup.loopexit ]
  ret i32 %s.0.lcssa
}
```

Every idea from lessons 1 to 4 is visible. The loop has been **rotated** (the test is at the
bottom, guarded by `%cmp4` in the entry), has a **preheader**, and is in **LCSSA** form (`%add.lcssa`).
The induction variable was **widened** to 64 bits, so that the address computation needs no sign
extension on every iteration. The trip count is computed once. And some details deserve a closer
look.

* **`getelementptr`** (GEP) computes an address, it never touches memory: here `%a + 4 * %iv` bytes.
  `inbounds` promises the result stays within the same allocated object, which alias analysis and
  overflow reasoning use.
* **`nsw`** and **`nuw`** ("no signed/unsigned wrap") promise that the operation does not overflow.
  C's signed overflow is undefined behaviour, so Clang may add `nsw` to `s += a[i]`. If the promise is
  broken, the result is a **poison** value, which poisons everything computed from it. Flags like
  these are how the source language's rules reach the optimiser: `nsw` is what lets SCEV prove
  `%iv.next` never wraps and compute the trip count.
* **Attributes** such as `noundef`, `readonly` and `noalias` (lesson 4) state facts about parameters;
  **metadata** such as `!tbaa` or `!llvm.loop` attaches optional information that passes may use or
  drop.

The standard tools work on this text or its binary equivalent (**bitcode**):

```text
clang -O1 -S -emit-llvm sum.c -o sum.ll          # C to textual IR
clang -O0 -Xclang -disable-O0-optnone -S -emit-llvm sum.c -o sum0.ll   # unoptimised but optimisable
opt -passes='mem2reg,instcombine,simplifycfg' sum0.ll -S -o out.ll     # run chosen passes
opt -passes='default<O2>' -print-after-all sum0.ll -disable-output 2>&1 | less
llc -O2 out.ll -o sum.s                          # IR to assembly
lli out.ll                                       # interpret or JIT-execute IR directly
```

(`-O0` marks every function `optnone`, which makes `opt` skip it; hence the
`-disable-O0-optnone` flag when you want unoptimised IR to experiment on.)

## Writing a pass

An LLVM pass is a C++ class that receives a unit of IR (a module, a function, a loop) and may
inspect or rewrite it. The data structures make the SSA properties of lesson 1 concrete:

* An `Instruction` *is* the `Value` it produces; operands are pointers to other values.
* Every value keeps a **use list**: the instructions that use it. Asking "who uses `%t`?" is a list
  walk, not a search of the function.
* `V->replaceAllUsesWith(W)` (**RAUW**) redirects every use of `V` to `W` in time proportional to the
  number of uses; `I->eraseFromParent()` deletes an instruction with no remaining uses.

The Python model below reads a small subset of the textual IR, keeps use lists, and implements a
peephole pass in the same style: walk the instructions, build a replacement, RAUW, erase. It runs
the function before and after to check the transformation, exactly what you should do with any
pass you write.

```python run
import re

class Value:
    def __init__(self, name): self.name, self.users = name, []
    def ref(self): return f"%{self.name}"
    def replace_all_uses_with(self, new):             # LLVM: Value::replaceAllUsesWith
        for user in list(self.users):
            user.operands = [new if op is self else op for op in user.operands]
            new.users.append(user)
        self.users = []

class Const(Value):
    def __init__(self, v): super().__init__(str(v)); self.v = v
    def ref(self): return str(self.v)

class Instruction(Value):
    def __init__(self, name, opcode, operands, extra=None, block=None):
        super().__init__(name)
        self.opcode, self.operands, self.extra, self.block = opcode, list(operands), extra, block
        for op in self.operands: op.users.append(self)
    def erase_from_parent(self):                      # LLVM: Instruction::eraseFromParent
        for op in self.operands:
            if self in op.users: op.users.remove(self)
        self.block.insts.remove(self)

class Block:
    def __init__(self, name): self.name, self.insts = name, []

BINOPS = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
          "shl": lambda a, b: a << b}
CMPS = {"slt": lambda a, b: int(a < b), "eq": lambda a, b: int(a == b), "sgt": lambda a, b: int(a > b)}

def parse(text):
    """A reader for a small subset of LLVM IR: one function, i32/i1 arithmetic, phi, br, ret."""
    head = re.search(r"define i32 @(\w+)\((.*?)\)", text)
    values = {p.split()[-1][1:]: Value(p.split()[-1][1:]) for p in head[2].split(",") if p.strip()}
    params = list(values)
    blocks, pending = [], []
    def val(tok):
        tok = tok.strip().rstrip(",")
        if tok.startswith("%"):
            return values.setdefault(tok[1:], Value(tok[1:]))      # may be defined later (phi)
        return Const(int(tok))
    for line in text.splitlines():
        line = line.split(";")[0].strip()
        if not line or line.startswith(("define", "}")): continue
        if line.endswith(":"):
            blocks.append(Block(line[:-1])); continue
        b = blocks[-1]
        if m := re.fullmatch(r"%([\w.]+) = (\w+)(?: nsw| nuw)* i32 (\S+), (\S+)", line):
            ins = Instruction(m[1], m[2], [val(m[3]), val(m[4])], block=b)
        elif m := re.fullmatch(r"%([\w.]+) = icmp (\w+) i32 (\S+), (\S+)", line):
            ins = Instruction(m[1], "icmp", [val(m[3]), val(m[4])], extra=m[2], block=b)
        elif m := re.fullmatch(r"%([\w.]+) = phi i32 (.*)", line):
            pairs = re.findall(r"\[ (\S+), %([\w.]+) \]", m[2])
            ins = Instruction(m[1], "phi", [val(v) for v, _ in pairs], extra=[l for _, l in pairs], block=b)
        elif m := re.fullmatch(r"br i1 (\S+), label %([\w.]+), label %([\w.]+)", line):
            ins = Instruction("", "br", [val(m[1])], extra=[m[2], m[3]], block=b)
        elif m := re.fullmatch(r"br label %([\w.]+)", line):
            ins = Instruction("", "br", [], extra=[m[1]], block=b)
        elif m := re.fullmatch(r"ret i32 (\S+)", line):
            ins = Instruction("", "ret", [val(m[1])], block=b)
        else:
            raise SyntaxError(line)
        if ins.name:                                     # tie the placeholder to the instruction
            old = values.get(ins.name)
            if old is not None and old is not ins: old.replace_all_uses_with(ins)
            values[ins.name] = ins
        b.insts.append(ins)
    return head[1], params, blocks

def show(fname, params, blocks):
    out = [f"define i32 @{fname}({', '.join('i32 %' + p for p in params)}) {{"]
    for b in blocks:
        out.append(f"{b.name}:")
        for i in b.insts:
            ops = [o.ref() for o in i.operands]
            if i.opcode == "phi":
                body = f"%{i.name} = phi i32 " + ", ".join(f"[ {o}, %{l} ]" for o, l in zip(ops, i.extra))
            elif i.opcode == "icmp": body = f"%{i.name} = icmp {i.extra} i32 {ops[0]}, {ops[1]}"
            elif i.opcode == "br" and ops: body = f"br i1 {ops[0]}, label %{i.extra[0]}, label %{i.extra[1]}"
            elif i.opcode == "br": body = f"br label %{i.extra[0]}"
            elif i.opcode == "ret": body = f"ret i32 {ops[0]}"
            else: body = f"%{i.name} = {i.opcode} i32 {ops[0]}, {ops[1]}"
            out.append("  " + body)
    return "\n".join(out + ["}"])

def interpret(params, blocks, args):
    env = dict(zip(params, args)); bmap = {b.name: b for b in blocks}
    v = lambda o: o.v if isinstance(o, Const) else env[o.name]
    block, prev, steps = blocks[0], None, 0
    while True:
        phis = [i for i in block.insts if i.opcode == "phi"]
        env.update({i.name: v(i.operands[i.extra.index(prev)]) for i in phis})
        for i in block.insts:
            if i.opcode == "phi": continue
            steps += 1
            if i.opcode in BINOPS: env[i.name] = BINOPS[i.opcode](v(i.operands[0]), v(i.operands[1]))
            elif i.opcode == "icmp": env[i.name] = CMPS[i.extra](v(i.operands[0]), v(i.operands[1]))
            elif i.opcode == "ret": return v(i.operands[0]), steps
            elif i.opcode == "br":
                nxt = i.extra[0] if not i.operands or v(i.operands[0]) else i.extra[1]
                prev, block = block.name, bmap[nxt]
                break

# ---------------- a function pass, written the way LLVM passes are ----------------
def peephole(blocks):
    """Fold constants, remove x + 0 and x * 1, turn x * 2^k into x << k. Returns True if changed."""
    changed = False
    for b in blocks:
        for i in list(b.insts):                      # LLVM: make_early_inc_range(BB)
            if i.opcode not in BINOPS: continue
            a, c = i.operands
            new = None
            if isinstance(a, Const) and isinstance(c, Const):
                new = Const(BINOPS[i.opcode](a.v, c.v))
            elif i.opcode == "add" and isinstance(c, Const) and c.v == 0:
                new = a
            elif i.opcode == "mul" and isinstance(c, Const) and c.v == 1:
                new = a
            elif i.opcode == "mul" and isinstance(c, Const) and c.v > 1 and c.v & (c.v - 1) == 0:
                new = Instruction(i.name + ".shl", "shl", [a, Const(c.v.bit_length() - 1)], block=b)
                b.insts.insert(b.insts.index(i), new)
            if new is not None:
                i.replace_all_uses_with(new)
                i.erase_from_parent()
                changed = True
    return changed

def dce(blocks):
    changed = True
    while changed:
        changed = False
        for b in blocks:
            for i in list(b.insts):
                if i.opcode in ("add", "sub", "mul", "shl", "icmp", "phi") and not i.users:
                    i.erase_from_parent(); changed = True

SRC = """
define i32 @f(i32 %n) {
entry:
  br label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %i.next, %body ]
  %s = phi i32 [ 0, %entry ], [ %s.next, %body ]
  %c = icmp slt i32 %i, %n
  br i1 %c, label %body, label %exit
body:
  %k = mul i32 4, 8
  %t = mul i32 %i, %k
  %u = add i32 %t, 0
  %s.next = add nsw i32 %s, %u
  %i.next = add nsw i32 %i, 1
  br label %loop
exit:
  ret i32 %s
}
"""
name, params, blocks = parse(SRC)
before = interpret(params, blocks, [10])
while peephole(blocks): pass                          # iterate to a fixed point
dce(blocks)
print(show(name, params, blocks))
after = interpret(params, blocks, [10])
print("\nf(10) before:", before, "  after:", after, "   (result, instructions executed)")
```

The pass folded `mul i32 4, 8` to 32, which turned `mul %i, 32` into a shift by 5, and removed
`add %t, 0` with RAUW. Dead-code elimination then removed nothing else, since every remaining value
is used. Our reader drops the `nsw` flags; dropping a flag is always safe, since it only withdraws a
promise. (Adding one is safe only with a proof.)

The same pass in C++, for LLVM's **new pass manager**, looks like this:

```cpp
#include "llvm/IR/IRBuilder.h"
#include "llvm/IR/PassManager.h"
#include "llvm/Passes/PassBuilder.h"
#include "llvm/Passes/PassPlugin.h"
using namespace llvm;

struct MulToShift : PassInfoMixin<MulToShift> {
  PreservedAnalyses run(Function &F, FunctionAnalysisManager &FAM) {
    bool Changed = false;
    for (BasicBlock &BB : F)
      for (Instruction &I : make_early_inc_range(BB)) {    // safe while erasing I
        auto *BO = dyn_cast<BinaryOperator>(&I);
        if (!BO || BO->getOpcode() != Instruction::Mul) continue;
        auto *C = dyn_cast<ConstantInt>(BO->getOperand(1));
        if (!C || !C->getValue().isPowerOf2()) continue;
        IRBuilder<> B(BO);                                   // insert before BO
        Value *Shl = B.CreateShl(BO->getOperand(0), C->getValue().exactLogBase2());
        BO->replaceAllUsesWith(Shl);
        BO->eraseFromParent();
        Changed = true;
      }
    if (!Changed) return PreservedAnalyses::all();
    PreservedAnalyses PA;
    PA.preserveSet<CFGAnalyses>();                           // we never touched control flow
    return PA;
  }
};

extern "C" LLVM_ATTRIBUTE_WEAK PassPluginLibraryInfo llvmGetPassPluginInfo() {
  return {LLVM_PLUGIN_API_VERSION, "MulToShift", LLVM_VERSION_STRING,
          [](PassBuilder &PB) {
            PB.registerPipelineParsingCallback(
                [](StringRef Name, FunctionPassManager &FPM,
                   ArrayRef<PassBuilder::PipelineElement>) {
                  if (Name != "mul-to-shift") return false;
                  FPM.addPass(MulToShift());
                  return true;
                });
          }};
}
```

```text
opt -load-pass-plugin=./libMulToShift.so -passes='mul-to-shift' in.ll -S -o out.ll
```

Three things in it matter beyond the transformation itself.

**Analyses are requested, not computed.** A pass that needs dominators asks
`FAM.getResult<DominatorTreeAnalysis>(F)`; the **analysis manager** computes it once and caches it.
Other standard analyses are `LoopAnalysis` (the loop nesting forest), `ScalarEvolutionAnalysis`
(lesson 3), `AAManager` (lesson 4's alias pipeline) and `MemorySSAAnalysis`.

**Preservation is a promise.** The returned `PreservedAnalyses` says which cached results are still
valid. Returning `all()` after changing the IR, or preserving the dominator tree after changing a
branch, leaves stale analyses that later passes will trust: a source of bugs that show up far from
their cause. When unsure, return `none()`.

**The pipeline is a sequence of passes.** `-O2` is a carefully tuned pipeline of roughly a hundred
pass runs: SROA and early CSE, inlining interleaved with function simplification on each strongly
connected component of the call graph, loop passes (rotation, LICM, induction-variable
simplification, unrolling), GVN, then vectorisation late. Inserting your pass at the right point
(`PB.registerPeepholeEPCallback`, `registerVectorizerStartEPCallback` and similar extension points)
matters as much as the pass itself. The **Alive2** tool checks a transformation by comparing the
IR before and after with an SMT solver, and finds counterexamples to wrong peepholes in seconds.

:::example A peephole that is wrong
**Problem.** Someone proposes the rule "`sdiv i32 %x, 2` becomes `ashr i32 %x, 1`". Is it correct?

**Plan.** Compare the two operations on a few values, paying attention to negative numbers.

**Solution.**

1. `sdiv` rounds towards zero: $7 / 2 = 3$, $-7 / 2 = -3$.
2. `ashr` (arithmetic shift right) rounds towards minus infinity: $7 \gg 1 = 3$, but $-7 \gg 1 = -4$.
3. So the rule is wrong for negative odd `%x`.
4. The correct rewrite adds a bias of 1 for negative values before shifting:
   `%sign = lshr i32 %x, 31`, `%t = add i32 %x, %sign`, `%r = ashr i32 %t, 1`. If `%x` is known
   non-negative (a fact `instcombine` gets from known-bits analysis), the plain shift is fine.

**Check.** $-7$: `%sign` is 1, `%t` is $-6$, and $-6 \gg 1 = -3$. ✓. An exhaustive check over all
32-bit values is what Alive2 does symbolically; the deliberately wrong rule is a classic test case
for it.
:::

## Inside the back end

`llc` turns IR into machine code in a sequence of stages, each lowering the representation a little
further.

1. **Instruction selection.** **SelectionDAG** builds a DAG per basic block from the IR,
   **legalises** it (the target has no `i33` or no 256-bit vectors? split, promote or expand), and
   matches it against patterns written in **TableGen**, LLVM's declarative description language for
   targets; this is pl-390's tree tiling at industrial scale. **GlobalISel**, its successor on
   several targets, works on whole functions in a generic machine IR instead.
2. **Machine IR** (MIR): target instructions on **virtual registers**, still in SSA.
3. **Scheduling** before register allocation (the `MachineScheduler`), to hide latencies.
4. **Register allocation**: LLVM's default **greedy** allocator assigns live ranges in priority order
   and splits them around high-pressure regions rather than spilling whole ranges; then the
   coalescer removes copies (pl-390, lesson 7; lesson 1 of this module).
5. **Post-RA scheduling**, prologue and epilogue insertion, branch relaxation, and the **MC layer**,
   which emits assembly text or object files directly.

**Instruction scheduling** reorders the instructions of a block, within the constraints of their
dependences, so that the processor is not left waiting. A load may take several cycles to deliver
its value; an instruction that needs it must wait, and on an in-order core everything after it waits
too. The classic algorithm is **list scheduling**: build the dependence DAG of the block, give each
instruction a priority, then simulate the machine cycle by cycle, issuing at each cycle the
highest-priority instructions whose operands are ready. The standard priority is the
**critical path**: the length, in latency, of the longest path from the instruction to the end of
the block. Instructions on long chains go first.

```python run
# One basic block: x = (a[0]*b[0] + a[1]*b[1]) + (c * d); latencies of a simple in-order core
LAT = {"load": 3, "mul": 3, "add": 1, "store": 1}
block = [  # (name, opcode, operands)  in source order
    ("a0", "load", []), ("b0", "load", []), ("p0", "mul", ["a0", "b0"]),
    ("a1", "load", []), ("b1", "load", []), ("p1", "mul", ["a1", "b1"]),
    ("s", "add", ["p0", "p1"]), ("c", "load", []), ("d", "load", []),
    ("q", "mul", ["c", "d"]), ("x", "add", ["s", "q"]), ("st", "store", ["x"]),
]
ops = {n: (op, args) for n, op, args in block}

def critical_path(block):
    """Priority of each instruction: the longest latency-weighted path from it to the end."""
    users = {n: [] for n, _, _ in block}
    for n, _, args in block:
        for a in args: users[a].append(n)
    prio = {}
    for n, op, _ in reversed(block):                  # users come later in a valid order
        prio[n] = LAT[op] + max((prio[u] for u in users[n]), default=0)
    return prio

def simulate(order, width):
    """Issue instructions strictly in the given order, at most `width` per cycle, each only
    when its operands are ready (an in-order machine). Returns the cycle the block finishes."""
    ready_at, cycle, issued_this_cycle = {}, 0, 0
    for n in order:
        op, args = ops[n]
        earliest = max((ready_at[a] for a in args), default=0)
        if earliest > cycle or issued_this_cycle == width:
            cycle, issued_this_cycle = max(earliest, cycle + (issued_this_cycle == width)), 0
        ready_at[n] = cycle + LAT[op]
        issued_this_cycle += 1
    return max(ready_at.values())

def list_schedule(block, width):
    """Cycle-by-cycle list scheduling: among instructions whose operands are ready,
    issue up to `width` with the highest critical-path priority."""
    prio, done_at, order, cycle = critical_path(block), {}, [], 0
    waiting = [n for n, _, _ in block]
    while waiting:
        ready = [n for n in waiting if all(a in done_at and done_at[a] <= cycle for a in ops[n][1])]
        for n in sorted(ready, key=lambda n: -prio[n])[:width]:
            done_at[n] = cycle + LAT[ops[n][0]]
            order.append(n); waiting.remove(n)
        cycle += 1
    return order

prio = critical_path(block)
print("critical-path priorities:", prio)
source = [n for n, _, _ in block]
for width in (1, 2):
    sched = list_schedule(block, width)
    print(f"\nissue width {width}")
    print(f"  source order    {simulate(source, width):2d} cycles  {' '.join(source)}")
    print(f"  list scheduled  {simulate(sched, width):2d} cycles  {' '.join(sched)}")
```

The source order issues each multiplication right after its loads and stalls for three cycles each
time. The list scheduler starts all six loads first (they head the longest chains), so that by the
time the multiplications issue, their operands have arrived. Scheduling is NP-hard in general
(even this basic-block version with resource limits), which is why compilers use heuristics like
this one. It also fights with register allocation: issuing all loads early keeps six values alive
at once, which on a machine with few registers causes spills. LLVM's machine scheduler therefore
balances latency against **register pressure**, using a per-processor **scheduling model** (latencies
and functional units, also written in TableGen). The `llvm-mca` tool uses the same models to predict
how a sequence of instructions will run on a given processor. For loops, **software pipelining**
(LLVM's `MachinePipeliner`, implementing **modulo scheduling**) overlaps successive iterations, the
scheduling counterpart of lesson 3's loop transformations.

:::example List scheduling by hand
**Problem.** Schedule `a = load; b = load; c = a * b; d = load; e = c + d` on a single-issue
in-order machine (load 3 cycles, multiply 3, add 1). Compare source order with list scheduling.

**Plan.** Compute critical-path priorities, then simulate both orders.

**Solution.**

1. Priorities (latency to the end): `e` 1; `c` 3 + 1 = 4; `d` 3 + 1 = 4; `a` and `b` 3 + 4 = 7.
2. Source order: `a` at 0, `b` at 1, `c` must wait for `b` (ready at 4): issues at 4, ready at 7;
   `d` at 5, ready at 8; `e` waits for `d`: issues at 8, done at 9.
3. List scheduling: cycle 0 `a`, cycle 1 `b`, cycle 2: ready are only `d` (`c` waits for `b`),
   issue `d`, ready at 5; cycle 4 `c`, ready at 7; cycle 7 `e`, done at 8.
4. The list schedule is `a b d c e`: 8 cycles instead of 9.

**Check.** The load of `d` moved into a cycle that was otherwise a stall. On this machine nothing can
beat 8: the chain `a`/`b`, `c`, `e` alone needs $1 + 3 + 3 + 1 = 8$ cycles.
:::

## MLIR: many levels, one infrastructure

LLVM IR is one level of abstraction: roughly C with SSA. Many compilers need several levels.
A machine-learning compiler reasons about whole tensors and layers; a Fortran compiler about array
statements; a GPU compiler about thread blocks and shared memory. Before MLIR, each built its own
IR, with its own parser, printer, pass manager and bugs. **MLIR** (Multi-Level Intermediate
Representation; Lattner, Amini, Bondhugula and others, 2021) is a framework for building such IRs and
lowering between them, in the same LLVM project.

Its core concepts are few.

* An **operation** is the only kind of thing in MLIR: functions, modules, loops, additions and
  constants are all operations. An operation has a name in a **dialect** (`arith.addi`,
  `scf.for`, `linalg.matmul`), operands, results, **attributes** (compile-time constants) and
  optionally **regions**.
* A **region** holds blocks; a **block** holds operations and has **block arguments** instead of phis
  (lesson 1). Regions nest, so a loop operation can contain its body directly: structure is kept,
  not flattened into a CFG.
* A **dialect** is a namespace of operations, types and attributes with their rules. Upstream
  dialects include `arith`, `math`, `func`, `cf` (unstructured control flow), `scf` (structured
  control flow), `affine` (lesson 3's polyhedral loops), `memref` (buffers), `tensor` (immutable
  values), `vector`, `linalg` (named and generic tensor operations), `gpu` and `llvm`.
* Operations are defined declaratively in **ODS** (TableGen again), which generates the C++ classes,
  verifiers, parsers and printers.

A program is lowered **progressively**: each pass converts some operations into lower-level
dialects, while the rest of the program stays as it is. A matrix multiplication on buffers starts as
one operation:

```mlir
func.func @matmul(%A: memref<4x8xf32>, %B: memref<8x16xf32>, %C: memref<4x16xf32>) {
  linalg.matmul ins(%A, %B : memref<4x8xf32>, memref<8x16xf32>)
                outs(%C : memref<4x16xf32>)
  return
}
```

After `mlir-opt --convert-linalg-to-affine-loops` it is an affine loop nest, ready for lesson 3's
polyhedral transformations (tiling with `--affine-loop-tile`, for instance):

```mlir
affine.for %i = 0 to 4 {
  affine.for %j = 0 to 16 {
    affine.for %k = 0 to 8 {
      %a = affine.load %A[%i, %k] : memref<4x8xf32>
      %b = affine.load %B[%k, %j] : memref<8x16xf32>
      %c = affine.load %C[%i, %j] : memref<4x16xf32>
      %p = arith.mulf %a, %b : f32
      %s = arith.addf %c, %p : f32
      affine.store %s, %C[%i, %j] : memref<4x16xf32>
    }
  }
}
```

Further passes (`--lower-affine`, `--convert-scf-to-cf`, then `--convert-func-to-llvm`,
`--convert-arith-to-llvm`, `--finalize-memref-to-llvm` and `--reconcile-unrealized-casts`) reach the
`llvm` dialect, and `mlir-translate --mlir-to-llvmir` produces ordinary LLVM IR. Structured
operations carry values through regions explicitly; a reduction loop looks like this:

```mlir
%sum = scf.for %i = %c0 to %n step %c1 iter_args(%acc = %zero) -> (f32) {
  %x = memref.load %A[%i] : memref<?xf32>
  %next = arith.addf %acc, %x : f32
  scf.yield %next : f32
}
```

Most transformations in MLIR are written as **rewrite patterns**: a small C++ class (or a
declarative rule) that matches an operation and replaces it. A **driver** applies a set of patterns.
The **greedy** driver (`applyPatternsGreedily`, formerly `applyPatternsAndFoldGreedily`) keeps
applying patterns and folding constants until nothing changes, and removes operations whose results
are unused and that have no side effects; it is how **canonicalisation** works. The **dialect
conversion** driver instead converts every operation of a dialect to others and fails loudly if some
operation cannot be converted, which is how lowerings are written. Here is the greedy driver in
miniature, with a pattern from MLIR's own Toy tutorial (a transpose of a transpose is the original)
next to arithmetic canonicalisations, in a simplified notation:

```python run
# Operations in a tiny MLIR-like IR: (result, op name, operands, attributes)
func = [
    ("%a",  "toy.transpose", ["%arg0"], {}),
    ("%b",  "toy.transpose", ["%a"], {}),           # transpose(transpose(x)) == x
    ("%c2", "arith.constant", [], {"value": 2}),
    ("%c3", "arith.constant", [], {"value": 3}),
    ("%c0", "arith.constant", [], {"value": 0}),
    ("%k",  "arith.muli", ["%c2", "%c3"], {}),      # foldable: 6
    ("%n",  "arith.addi", ["%c0", "%arg1"], {}),     # constant on the left: canonicalise, then fold
    ("%m",  "arith.muli", ["%n", "%k"], {}),
    ("%r",  "toy.print", ["%b", "%m"], {}),          # has a side effect: never removed
]

def show(ops):
    for res, name, args, attrs in ops:
        a = f" {{value = {attrs['value']}}}" if attrs else ""
        lhs = "" if name == "toy.print" else f"{res} = "
        print(f"  {lhs}{name}({', '.join(args)}){a}")

def greedy_rewrite(ops, patterns):
    """MLIR's greedy pattern driver in miniature: apply patterns until none matches."""
    ops = [list(o) for o in ops]
    defs = lambda: {o[0]: o for o in ops}
    def replace(op, value):                          # RAUW, then erase the op
        for other in ops:
            other[2] = [value if x == op[0] else x for x in other[2]]
        ops.remove(op)
    changed = True
    while changed:
        changed = False
        for op in list(ops):
            for pattern in patterns:
                result = pattern(op, defs(), ops)
                if result is None: continue
                if result != "in-place": replace(op, result)
                changed = True
                break
        live = {x for o in ops for x in o[2]}        # erase trivially dead, effect-free ops
        for op in list(ops):
            if op[0] not in live and op[1] != "toy.print":
                ops.remove(op); changed = True
    return ops

def const(defs, v):
    o = defs.get(v)
    return o[3]["value"] if o and o[1] == "arith.constant" else None

def redundant_transpose(op, defs, ops):              # the MLIR Toy tutorial's first pattern
    if op[1] == "toy.transpose":
        inner = defs.get(op[2][0])
        if inner and inner[1] == "toy.transpose":
            return inner[2][0]
def constants_to_rhs(op, defs, ops):                 # canonical form for commutative ops
    if op[1] in ("arith.addi", "arith.muli"):
        x, y = op[2]
        if const(defs, x) is not None and const(defs, y) is None:
            op[2] = [y, x]; return "in-place"
def fold_binary(op, defs, ops):
    if op[1] in ("arith.addi", "arith.muli"):
        x, y = (const(defs, v) for v in op[2])
        if x is not None and y is not None:
            value = x + y if op[1] == "arith.addi" else x * y
            name = f"%cst{value}"
            if name not in defs: ops.insert(ops.index(op), [name, "arith.constant", [], {"value": value}])
            return name
def add_zero(op, defs, ops):
    if op[1] == "arith.addi" and const(defs, op[2][1]) == 0:
        return op[2][0]

print("before:"); show(func)
print("after greedy rewriting:"); show(greedy_rewrite(func, [redundant_transpose, constants_to_rhs,
                                                            fold_binary, add_zero]))
```

In C++, the transpose rule is a class with a `matchAndRewrite` method:

```cpp
struct SimplifyRedundantTranspose : public mlir::OpRewritePattern<TransposeOp> {
  using OpRewritePattern::OpRewritePattern;
  mlir::LogicalResult matchAndRewrite(TransposeOp op,
                                      mlir::PatternRewriter &rewriter) const override {
    auto inner = op.getOperand().getDefiningOp<TransposeOp>();
    if (!inner) return mlir::failure();
    rewriter.replaceOp(op, inner.getOperand());   // RAUW + erase, tracked by the driver
    return mlir::success();
  }
};
```

Note that the rewrite goes through the `rewriter` object rather than mutating the IR directly: the
driver must know about every change, to put affected operations back on its worklist. Lesson 7 shows
what MLIR is mainly used for: compilers for machine learning.

:::warning Common mistakes
- **Iterating over a block while erasing from it.** Erasing the current instruction invalidates a
  plain iterator; use `make_early_inc_range` (or, in Python, iterate over a copy).
- **Lying in `PreservedAnalyses`.** Preserving an analysis your pass invalidated causes
  miscompilations in *later* passes; when in doubt, preserve nothing.
- **Keeping `nsw`, `nuw` or `exact` on a rewritten instruction without proof.** The new instruction
  may overflow where the old one did not, turning a correct program into one with poison values.
  Dropping flags is always safe.
- **Running passes on `-O0` IR and seeing no effect.** Functions compiled at `-O0` carry `optnone`;
  generate IR with `-Xclang -disable-O0-optnone`, or at `-O1` with the passes you study disabled.
- **Assuming instruction order equals execution timing.** Out-of-order processors reorder dynamically
  within a window; scheduling still matters for in-order cores, for long latency chains and for
  register pressure, but measure rather than guess.
- **Mutating IR behind the pattern rewriter's back.** In MLIR, every change inside a pattern must
  go through the `PatternRewriter`, or the driver's worklist and listeners become inconsistent.
:::

:::quiz Quick check
- q: "What does `getelementptr inbounds i32, ptr %a, i64 %i` do?"
  options: ["Loads the i-th element of %a", "Computes the address %a + 4 * %i, promising it stays within the object, without accessing memory", "Stores %i into %a", "Checks at run time that %i is in bounds"]
  answer: B
  solution: |
    1. GEP is pure address arithmetic: element type i32 has 4 bytes, so the result is %a + 4 * %i bytes.
    2. It never reads or writes memory (A and C are wrong); a separate load or store does that.
    3. `inbounds` is a promise, not a check (D is wrong): if the address leaves the object, the result is poison. So **B**.
- q: "After `%x = mul nsw i32 %a, 8`, a pass replaces it by `%y = shl nsw i32 %a, 3`. Which statements are true? Select all that apply."
  type: multi
  options: ["The replacement must redirect every use of %x to %y", "Keeping nsw is only correct if it can be justified for the new instruction", "Dropping nsw from %y would always be correct", "The pass must return PreservedAnalyses::all() because the CFG is unchanged"]
  answer: [A, B, C]
  solution: |
    1. A: RAUW of %x by %y is required before erasing %x, or its users would refer to a deleted value.
    2. B: a flag is a promise about the new operation; here it happens to be justified (shl nsw by 3 is poison exactly when mul nsw by 8 is, for 32-bit values), but every flag must be checked.
    3. C: removing a flag only removes a promise, so it is always safe (possibly less optimisable).
    4. D is false: the pass changed instructions, so analyses about values (such as known bits or SCEV) may be stale; it may preserve CFG analyses, not all.
- q: "A list scheduler uses the critical path as priority. Which instruction does it prefer when two are ready?"
  options: ["The one that appears first in the source", "The one with the longest latency-weighted path to the end of the block", "The one with the fewest operands", "The one with the shortest latency"]
  answer: B
  solution: |
    1. The critical-path priority of an instruction is the length, in cycles, of the longest dependence chain from it to the end.
    2. Starting long chains first lets their latencies overlap with other work, which minimises the total length: **B**.
    3. Source order (A) is the tie-breaker at best; operand count (C) and own latency alone (D) ignore what depends on the instruction.
- q: "Which statements about MLIR are true? Select all that apply."
  type: multi
  options: ["Functions and loops are operations, like additions", "Blocks use block arguments instead of phi instructions", "All dialects must be lowered to LLVM IR in one pass", "Operations can contain regions, so structured control flow can be kept"]
  answer: [A, B, D]
  solution: |
    1. A: everything in MLIR is an operation (func.func, scf.for, arith.addi).
    2. B: block arguments replace phis, and branches pass values to them.
    3. D: regions nest inside operations, so `scf.for` contains its body.
    4. C is false: lowering is progressive, one dialect at a time, and some flows never reach LLVM IR (they target SPIR-V or a custom back end).
:::

## Exercises

:::exercise [easy] Counting opcodes
Write `count_opcodes(ir)` for LLVM IR text: return a dict counting each instruction's opcode. A line
of the form `%name = OPCODE ...` has opcode `OPCODE` (the first word after `=`); a line starting with
`store`, `br`, `ret`, `call` or `switch` has that word as its opcode. Ignore labels, blank lines,
comments (from `;`), `define` lines and braces.

```python starter
def count_opcodes(ir):
    # your code here
    pass
```

```python tests
ir = """
define i32 @f(i32 %n) {
entry:              ; the first block
  %x = add nsw i32 %n, 1
  %y = mul i32 %x, %x
  %c = icmp slt i32 %y, 100
  br i1 %c, label %a, label %b
a:
  store i32 %y, ptr @g
  ret i32 %y
b:
  %z = add i32 %y, 2
  ret i32 %z
}
"""
assert count_opcodes(ir) == {"add": 2, "mul": 1, "icmp": 1, "br": 1, "store": 1, "ret": 2}
assert count_opcodes("") == {}
assert count_opcodes("  %p = call ptr @malloc(i64 8)\n  call void @free(ptr %p)") == {"call": 2}
```

:::solution
```python
def count_opcodes(ir):
    counts = {}
    for line in ir.splitlines():
        line = line.split(";")[0].strip()
        if not line or line.endswith(":") or line.startswith("define") or line in ("{", "}"):
            continue
        if line.startswith("%") and "=" in line:
            op = line.split("=", 1)[1].split()[0]
        else:
            op = line.split()[0]
        counts[op] = counts.get(op, 0) + 1
    return counts
```
LLVM IR's textual form is regular enough that simple scripts can extract a lot: counting opcodes
before and after a pass is a quick first measure of what the pass did. Note that `call` appears in
both forms: with a result (`%p = call ...`) and without (`call void ...`). For anything beyond
counting, use LLVM's own parser through its C++ API or the Python bindings, rather than regular
expressions.
:::
:::

:::exercise [easy] The control-flow graph of a function
Write `cfg(ir)` returning a dict from each block label (without `%`, in order) to the list of its
successors, read from its terminator: `br label %x` has one successor, `br i1 %c, label %x, label %y`
two (in that order), and `ret` none. The first block may be unnamed only if it has a label line; you
may assume every block starts with `label:`.

```python starter
import re

def cfg(ir):
    # your code here
    pass
```

```python tests
ir = """
define i32 @f(i32 %n) {
entry:
  %c = icmp sgt i32 %n, 0
  br i1 %c, label %loop, label %exit
loop:
  %i = phi i32 [ 0, %entry ], [ %j, %loop ]
  %j = add i32 %i, 1
  %d = icmp slt i32 %j, %n
  br i1 %d, label %loop, label %exit
exit:
  ret i32 0
}
"""
assert cfg(ir) == {"entry": ["loop", "exit"], "loop": ["loop", "exit"], "exit": []}
assert cfg("a:\n  br label %b\nb:\n  ret void") == {"a": ["b"], "b": []}
```

:::solution
```python
import re

def cfg(ir):
    succ, block = {}, None
    for line in ir.splitlines():
        line = line.split(";")[0].strip()
        if re.fullmatch(r"[\w.]+:", line):
            block = line[:-1]
            succ[block] = []
        elif line.startswith("br "):
            succ[block] = re.findall(r"label %([\w.]+)", line)
        elif line.startswith("ret"):
            succ[block] = []
    return succ
```
Every block's successors are written in its terminator, which is the only place control flow is
expressed in LLVM IR. That is why `BasicBlock::getTerminator()` plus `successors(BB)` is all a pass
needs, and why predecessors (which are not written anywhere) must be computed by walking the users
of the block, as LLVM's `predecessors(BB)` does.
:::
:::

:::exercise [medium] Critical-path priorities
Write `priorities(block, latency)`. `block` is a list of `(name, opcode, operands)` in a valid order
(operands are names of earlier instructions in the block, or names from outside, which you ignore);
`latency` maps opcodes to cycles. Return a dict from each name to its priority: its own latency plus
the largest priority among the instructions that use it (0 if none).

```python starter
def priorities(block, latency):
    # your code here
    pass
```

```python tests
LAT = {"load": 3, "mul": 3, "add": 1}
blk = [("a", "load", []), ("b", "load", []), ("c", "mul", ["a", "b"]),
       ("d", "load", ["p"]), ("e", "add", ["c", "d"])]
assert priorities(blk, LAT) == {"e": 1, "d": 4, "c": 4, "b": 7, "a": 7}
assert priorities([("x", "add", ["outside"])], LAT) == {"x": 1}
chain = [("v0", "add", [])] + [(f"v{k}", "add", [f"v{k-1}"]) for k in range(1, 10)]
assert priorities(chain, LAT)["v0"] == 10
```

:::hint
Build the users of each instruction first. Then walk the block **backwards**: every user of an
instruction comes after it, so its priority is already known.
:::

:::solution
```python
def priorities(block, latency):
    names = {n for n, _, _ in block}
    users = {n: [] for n in names}
    for n, _, ops in block:
        for o in ops:
            if o in names:
                users[o].append(n)
    prio = {}
    for n, op, _ in reversed(block):
        prio[n] = latency[op] + max((prio[u] for u in users[n]), default=0)
    return prio
```
The dependence graph of a block is a DAG, and walking it in reverse topological order (here, simply
backwards through the block) computes longest paths in linear time. The priority of the first
instruction of a block is a lower bound on the time the whole block takes, however wide the machine:
that is the *critical path*.
:::
:::

:::exercise [medium] A list scheduler
Write `list_schedule(block, latency, width)` returning a dict from each instruction name to the
cycle it issues in. At each cycle, the **ready** instructions are those not yet issued whose
in-block operands were issued at least `latency[opcode of the operand]` cycles earlier; issue up to
`width` of them, highest critical-path priority first (ties: earlier in the block first).

```python starter
def list_schedule(block, latency, width):
    # your code here
    pass
```

```python tests
LAT = {"load": 3, "mul": 3, "add": 1}
blk = [("a", "load", []), ("b", "load", []), ("c", "mul", ["a", "b"]),
       ("d", "load", []), ("e", "add", ["c", "d"])]
s1 = list_schedule(blk, LAT, 1)
assert s1 == {"a": 0, "b": 1, "d": 2, "c": 4, "e": 7}, s1
s2 = list_schedule(blk, LAT, 2)
assert s2["a"] == 0 and s2["b"] == 0 and s2["d"] == 1 and s2["c"] == 3 and s2["e"] == 6
def valid(block, sched, width):
    kind = {n: op for n, op, _ in block}
    for n, _, ops in block:
        for o in ops:
            if o in kind: assert sched[n] >= sched[o] + LAT[kind[o]], (n, o)
    for c in set(sched.values()):
        assert list(sched.values()).count(c) <= width
    return True
big = [(f"l{k}", "load", []) for k in range(6)] + \
      [(f"m{k}", "mul", [f"l{2*k}", f"l{2*k+1}"]) for k in range(3)] + \
      [("s", "add", ["m0", "m1"]), ("t", "add", ["s", "m2"])]
for w in (1, 2, 3):
    assert valid(big, list_schedule(big, LAT, w), w)
assert max(list_schedule(big, LAT, 3).values()) == 8
```

:::hint
Compute priorities as in the previous exercise. Keep `issued = {}` (name to cycle). In a loop over
cycles, collect the ready list, sort it by `(-priority, position in block)`, issue the first `width`,
and increment the cycle until everything is issued.
:::

:::solution
```python
def list_schedule(block, latency, width):
    names = {n: k for k, (n, _, _) in enumerate(block)}
    kind = {n: op for n, op, _ in block}
    users = {n: [] for n in names}
    for n, _, ops in block:
        for o in ops:
            if o in names:
                users[o].append(n)
    prio = {}
    for n, op, _ in reversed(block):
        prio[n] = latency[op] + max((prio[u] for u in users[n]), default=0)
    issued, cycle = {}, 0
    while len(issued) < len(block):
        ready = [n for n, _, ops in block if n not in issued and
                 all(o not in names or (o in issued and issued[o] + latency[kind[o]] <= cycle)
                     for o in ops)]
        ready.sort(key=lambda n: (-prio[n], names[n]))
        for n in ready[:width]:
            issued[n] = cycle
        cycle += 1
    return issued
```
This is the cycle-driven form of list scheduling: it models a machine that can issue `width`
instructions per cycle, all fully pipelined. With width 1, it reproduces the worked example
(`a b d c e`). In the last test with width 3, the four loads feeding `m0` and `m1` cannot all issue
in cycle 0, so `m1` cannot start before cycle 4, `s` before 7 and `t` before 8: the scheduler's
result, 8, is optimal there.
Real schedulers add resource constraints (only one multiplier, say) and register-pressure tracking.
:::
:::

:::exercise [hard] A small instcombine
Code is a list of `(name, op, a, b)` in SSA, with `op` one of `"add"`, `"sub"`, `"mul"`, `"shl"`;
operands are names (function arguments or earlier results) or integers; the last instruction is
`("ret", "ret", x, None)`. Write `simplify(code)` that repeats, until nothing changes: fold operations
whose operands are both integers; rewrite `x + 0`, `0 + x`, `x * 1`, `1 * x`, `x - 0` to `x`;
`x * 0` and `0 * x` to `0`; `x - x` to `0`; and `x * 2**k` (k ≥ 1, either operand order) to
`shl x, k`. Replace uses of removed instructions by their replacement, then delete instructions
whose result is unused. Return the new list (keep the `ret`).

```python starter
def simplify(code):
    # your code here
    pass
```

```python tests
import random
def run(code, env):
    env = dict(env)
    v = lambda x: x if isinstance(x, int) else env[x]
    for name, op, a, b in code:
        if op == "ret": return v(a)
        env[name] = {"add": lambda p, q: p + q, "sub": lambda p, q: p - q,
                     "mul": lambda p, q: p * q, "shl": lambda p, q: p << q}[op](v(a), v(b))
code = [("k", "mul", 4, 8), ("t", "mul", "x", "k"), ("u", "add", "t", 0),
        ("z", "sub", "y", "y"), ("w", "add", "u", "z"), ("one", "sub", 3, 2),
        ("r", "mul", "one", "w"), ("dead", "mul", "x", "y"), ("ret", "ret", "r", None)]
out = simplify(code)
assert out == [("t", "shl", "x", 5), ("ret", "ret", "t", None)], out
random.seed(0)
for _ in range(50):
    env = {"x": random.randint(-99, 99), "y": random.randint(-99, 99)}
    assert run(out, env) == run(code, env)
assert simplify([("a", "mul", 8, "x"), ("ret", "ret", "a", None)]) == [("a", "shl", "x", 3), ("ret", "ret", "a", None)]
assert simplify([("ret", "ret", "x", None)]) == [("ret", "ret", "x", None)]
```

:::hint
Keep a dict `repl` from removed names to their replacement value, and a helper that maps an operand
through it. In each round, rebuild the list: map the operands, then try each rule; a rule that
yields a value records it in `repl` and drops the instruction; the `shl` rule replaces the
instruction in place (keep its name). After the rounds settle, delete unused instructions with a
backward pass, since uses come after definitions.
:::

:::solution
```python
OPS = {"add": lambda p, q: p + q, "sub": lambda p, q: p - q,
       "mul": lambda p, q: p * q, "shl": lambda p, q: p << q}

def simplify(code):
    repl = {}
    def m(x):
        while isinstance(x, str) and x in repl:
            x = repl[x]
        return x
    changed = True
    while changed:
        changed, out = False, []
        for name, op, a, b in code:
            a, b = m(a), m(b)
            if op == "ret":
                out.append((name, op, a, b))
                continue
            const = lambda x: isinstance(x, int)
            pow2 = lambda x: const(x) and x > 1 and x & (x - 1) == 0
            new = None
            if const(a) and const(b):
                new = OPS[op](a, b)
            elif op == "add" and b == 0: new = a
            elif op == "add" and a == 0: new = b
            elif op == "sub" and b == 0: new = a
            elif op == "sub" and a == b: new = 0
            elif op == "mul" and (a == 0 or b == 0): new = 0
            elif op == "mul" and b == 1: new = a
            elif op == "mul" and a == 1: new = b
            elif op == "mul" and pow2(b):
                out.append((name, "shl", a, b.bit_length() - 1)); changed = True; continue
            elif op == "mul" and pow2(a):
                out.append((name, "shl", b, a.bit_length() - 1)); changed = True; continue
            if new is not None:
                repl[name] = new
                changed = True
            else:
                out.append((name, op, a, b))
        code = out
    used, kept = set(), []
    for name, op, a, b in reversed(code):          # dead-code elimination, backwards
        if op == "ret" or name in used:
            kept.append((name, op, a, b))
            used |= {x for x in (a, b) if isinstance(x, str)}
    return kept[::-1]
```
Iterating to a fixed point matters: `k = 4 * 8` must fold to 32 before `x * k` can be recognised as
a multiplication by a power of two, and `one = 3 - 2` must fold before `one * w` simplifies. LLVM's
`instcombine` does the same with a worklist (revisiting users of every changed instruction) rather
than whole rounds. The replacement map plays the role of RAUW: once `u` is replaced by `t`, every
later use sees `t`. Note that `shl` by $k$ equals multiplication by $2^k$ for Python's unbounded
integers and for wrapping machine integers alike, which is why this rewrite needs no flags.
:::
:::

:::exercise [hard] A verifier for phis and terminators
LLVM runs a **verifier** after passes in debug builds, because a pass that produces malformed IR
causes confusing failures later. Write `verify(blocks)` for a function given as a dict from block
label to a list of instructions, where an instruction is `("phi", name, {pred: value})`,
`("op", name)`, `("br", [targets])` or `("ret",)`. Return a sorted list of error strings, using
exactly these forms:

* `"B: no terminator"` if block B is empty or does not end with `br` or `ret`;
* `"B: terminator not at end"` if a `br` or `ret` appears before the last instruction;
* `"B: phi after non-phi"` if a phi appears after a non-phi instruction;
* `"B: phi x has wrong predecessors"` if phi `x`'s incoming labels are not exactly the set of B's
  predecessors.

```python starter
def verify(blocks):
    # your code here
    pass
```

```python tests
good = {"entry": [("br", ["loop"])],
        "loop": [("phi", "i", {"entry": 0, "loop": "j"}), ("op", "j"), ("br", ["loop", "exit"])],
        "exit": [("ret",)]}
assert verify(good) == []
bad = {"entry": [("br", ["loop"])],
       "loop": [("op", "j"), ("phi", "i", {"entry": 0}), ("br", ["loop", "exit"])],
       "exit": [("ret",), ("op", "k")],
       "orphan": []}
assert verify(bad) == ["exit: no terminator", "exit: terminator not at end",
                       "loop: phi after non-phi", "loop: phi i has wrong predecessors",
                       "orphan: no terminator"], verify(bad)
dup = {"a": [("br", ["b", "b"])], "b": [("phi", "x", {"a": 1}), ("ret",)]}
assert verify(dup) == [], "a block reached twice from one predecessor has one predecessor label"
```

:::hint
Compute predecessors from every `br` (as sets, so a duplicate target counts once). Then check each
block: its last instruction, whether any terminator occurs earlier, the position of each phi
relative to the first non-phi, and each phi's set of incoming labels.
:::

:::solution
```python
def verify(blocks):
    preds = {b: set() for b in blocks}
    for b, insts in blocks.items():
        for ins in insts:
            if ins[0] == "br":
                for t in ins[1]:
                    preds.setdefault(t, set()).add(b)
    errors = []
    for b, insts in blocks.items():
        if not insts or insts[-1][0] not in ("br", "ret"):
            errors.append(f"{b}: no terminator")
        if any(ins[0] in ("br", "ret") for ins in insts[:-1]):
            errors.append(f"{b}: terminator not at end")
        seen_non_phi = False
        for ins in insts:
            if ins[0] != "phi":
                seen_non_phi = True
            elif seen_non_phi:
                errors.append(f"{b}: phi after non-phi")
                break
        for ins in insts:
            if ins[0] == "phi" and set(ins[2]) != preds[b]:
                errors.append(f"{b}: phi {ins[1]} has wrong predecessors")
    return sorted(errors)
```
These are among the invariants LLVM's `Verifier` enforces, and each one protects an assumption that
every pass makes: that a block's successors can be read from its last instruction, that the phis can
be found at the top, and that a phi has exactly one value per incoming edge. A pass that splits an
edge (lesson 1) or deletes a branch must update the phis of the target, and forgetting to do so is
exactly the third error. Running `opt -passes=verify` (or building LLVM with assertions) after your
own pass catches such bugs at their source.
:::
:::

:::summary
- **LLVM IR** is a typed SSA language of modules, functions and basic blocks with terminators;
  `getelementptr` computes addresses, flags such as **`nsw`** and attributes such as **`noalias`**
  carry the source language's rules, and violating them yields **poison**.
- A **pass** walks IR whose values have **use lists**; transformations build replacements,
  **replaceAllUsesWith** and **erase**; analyses are obtained from the **analysis manager** and
  invalidated through **PreservedAnalyses**; `opt`, `llc`, plugins and **Alive2** are the tools.
- The **back end** selects instructions (SelectionDAG or GlobalISel, patterns in **TableGen**),
  schedules, allocates registers and emits code through the MC layer.
- **List scheduling** with a **critical-path** priority hides latencies, trading against register
  pressure; scheduling models describe each processor.
- **MLIR** builds IRs from **operations**, **regions**, **block arguments** and **dialects**, and lowers
  **progressively** from `linalg` and `affine` down to `llvm`; transformations are **rewrite
  patterns** applied by greedy or conversion drivers.
:::
