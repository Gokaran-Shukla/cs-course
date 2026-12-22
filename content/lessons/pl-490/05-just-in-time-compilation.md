---
title: "Just-in-time compilation"
minutes: 115
objectives:
  - "Explain why dynamic languages are slow to interpret, and how tiered JIT compilers use profiling, speculation, guards and deoptimisation"
  - "Implement hidden classes and inline caches, and classify call sites as monomorphic, polymorphic or megamorphic"
  - "Build a small tracing JIT that records a hot loop, optimises the trace and compiles it with side exits"
  - "Compare method JITs and tracing JITs, and name the design choices of HotSpot, V8, LuaJIT and PyPy"
  - "Describe the contract between compiled code and a garbage collector: safepoints, stack maps and write barriers"
---

Here is the most innocent JavaScript function imaginable:

```javascript
function add(a, b) { return a + b; }
```

What machine code should a compiler produce for it? If `a` and `b` are small integers, one `add`
instruction and an overflow check. If they are floating-point numbers, an `addsd`. If either is a
string, a call that allocates a new string. If either is an object, a call to its `valueOf` method,
which could do *anything*. An ahead-of-time compiler must emit code for every case, and the
generic case is dozens of instructions with several branches. Yet a modern JavaScript engine runs
`add` on integers in about the time of the single `add` instruction. It does so by waiting: it
watches the program run, notices that `a` and `b` have always been integers, compiles code that
*assumes* they always will be, and keeps a way back for the moment the assumption fails. This lesson
is about how that works, and about the two families of compilers that do it.

## Why compile at run time

An **interpreter** executes a program by repeatedly fetching an instruction, **dispatching** on its
opcode, and running a handler. For a dynamically typed language, each handler must also inspect the
types of its operands. A loop like `s = s + i * i` then spends most of its time not on arithmetic but
on dispatch, type checks, boxing and unboxing, and memory traffic through the interpreter's
**operand stack** or register file.

A **just-in-time** (JIT) compiler translates code to machine code while the program runs. Compiling
costs time, so a JIT compiles only what is **hot**, and it gains something an ahead-of-time compiler
never has: **profile information** from the current run. Most engines are organised in **tiers**:

| Tier | Purpose | Examples |
|---|---|---|
| Interpreter | starts immediately, collects profiles | HotSpot's template interpreter; V8's Ignition; CPython |
| Baseline compiler | removes dispatch, little optimisation, compiles fast | V8's Sparkplug; HotSpot's C1 |
| Optimising compiler | speculates on the profile, inlines, does SSA optimisation | V8's Maglev and TurboFan; HotSpot's C2; Graal |

Each function (or loop) has **counters**: invocations and back-edge executions. Crossing a
threshold triggers compilation at the next tier, usually on a background thread, while execution
continues in the lower tier. A long-running loop in a function called only once would never get
compiled by counting calls, so engines also support **on-stack replacement** (OSR): jumping from
the interpreter into compiled code in the *middle* of a running loop, transferring the live values
of the interpreter frame into the compiled frame.

There is a middle ground worth knowing. CPython 3.11's **specialising adaptive interpreter** (PEP
659) rewrites its own bytecode in place, replacing a generic `BINARY_OP` by
`BINARY_OP_ADD_INT` once it has seen integers, with a cheap check that falls back if the guess is
wrong. CPython 3.13 adds an experimental **copy-and-patch** JIT (PEP 744, after Xu and Kjolstad's
2021 paper), which builds machine code by copying precompiled templates for each instruction and
patching in constants and addresses: very fast compilation, modest optimisation.

## Speculation, guards and deoptimisation

The central idea of an optimising JIT is **speculation**: compile code that is correct only under
assumptions suggested by the profile, and protect each assumption with a **guard**, a cheap check
that leaves the optimised code if the assumption fails.

* **Type feedback**: "`a + b` has only seen small integers", so emit an integer add with a type check
  on each operand and an overflow check.
* **Shape feedback**: "`p.x` has only seen objects of this shape", so load the field at a fixed
  offset (next section).
* **Branch feedback**: "this `if` has never been taken", so do not even compile its body.
* **Call-target feedback**: "this call has always gone to `Point.norm`", so inline it.

When a guard fails, the engine must continue *as if* the unoptimised code had been running all along.
This is **deoptimisation**, introduced in the Self system (Hölzle, Chambers and Ungar, 1992). At
each guard, the compiler records a **frame state**: for each value the interpreter would have at that
point (its locals, its operand stack, the bytecode position), where to find it in the optimised
frame, which register or stack slot, or how to recompute it (a value the optimiser deleted may have
to be **rematerialised**, an object it never allocated may have to be allocated now). The runtime
builds interpreter frames from this description, discards the optimised frame, and resumes
interpretation. If a guard fails repeatedly, the engine throws the code away and recompiles with
the new profile.

Speculation turns dynamic languages into something static compilers understand: after the guards,
the types are known, and every optimisation from lessons 1 to 4 applies. The cost is that each
guard is a branch, and each frame state is metadata that keeps values alive. Good JITs remove
redundant guards (the second check that `i` is an integer, after `i` was just computed by an integer
add, is pointless) and hoist invariant ones out of loops.

## Hidden classes and inline caches

In JavaScript, Python or Ruby, an object is conceptually a dictionary from property names to
values. Looking up `p.x` as a hash-table access on every use would be slow. Engines instead give
each object a pointer to a **hidden class** (called a **map** in V8 and in Self, a **shape** in
SpiderMonkey): a shared description of which properties the object has and at which **slot**
(offset) each is stored. Objects created the same way, adding the same properties in the same
order, share one hidden class, because each addition follows a **transition** from the old hidden
class to a new one, and transitions are cached. Then `p.x` becomes: load `p`'s hidden class,
compare it with the expected one, load the slot. Three instructions.

Which hidden class to expect is learned per **access site** by an **inline cache** (IC), an idea
from Deutsch and Schiffman's Smalltalk-80 implementation (1984). Each site starts
**uninitialised**; the first lookup does the slow search and records (hidden class, slot). Seeing a
different hidden class later extends the cache, up to a small limit; beyond it, the site gives up
and always does the slow search. The states have names that every JIT engineer uses:

| State | Hidden classes seen | Code at the site |
|---|---|---|
| **monomorphic** | 1 | one compare, one load |
| **polymorphic** | 2 to about 4 | a short chain of compares (Hölzle, Chambers and Ungar's *polymorphic inline caches*, 1991) |
| **megamorphic** | more | a generic lookup, often through a global cache |

```python run
class Shape:
    """A hidden class: maps property names to slot numbers; adding a property follows a
    transition to a child shape, so objects built the same way share one Shape."""
    def __init__(self, props=()):
        self.props, self.slots, self.transitions = tuple(props), {p: k for k, p in enumerate(props)}, {}
    def add(self, name):
        if name not in self.transitions:
            self.transitions[name] = Shape(self.props + (name,))
        return self.transitions[name]
ROOT = Shape()

class Obj:
    def __init__(self, **props):
        self.shape, self.values = ROOT, []
        for k, v in props.items():
            self.shape = self.shape.add(k); self.values.append(v)

class InlineCache:
    """One per property access site in the code, e.g. the `.x` in `p.x`."""
    LIMIT = 4                                   # more shapes than this: megamorphic
    def __init__(self, name):
        self.name, self.entries, self.mega = name, [], False
        self.hits = self.misses = 0
    def get(self, obj):
        if not self.mega:
            for shape, slot in self.entries:    # compiled code: a few compares and a load
                if obj.shape is shape:
                    self.hits += 1
                    return obj.values[slot]
        self.misses += 1                        # slow path: full lookup in the shape's table
        slot = obj.shape.slots[self.name]
        if not self.mega:
            if len(self.entries) < self.LIMIT: self.entries.append((obj.shape, slot))
            else: self.mega, self.entries = True, []
        return obj.values[slot]
    def state(self):
        if self.mega: return "megamorphic"
        return ["uninitialised", "monomorphic"][len(self.entries)] if len(self.entries) < 2 else "polymorphic"

def make(kind, k):
    if kind == 0: return Obj(x=k, y=2 * k)                    # all built the same way
    if kind == 1: return Obj(y=2 * k, x=k)                    # other order: other shape!
    if kind == 2: return Obj(x=k, y=2 * k, z=0)
    return Obj(**{"x": k, "y": 2 * k, f"tag{kind}": 1})       # yet another shape each time

for kinds in ([0], [0, 1, 2], [0, 1, 2, 3, 4, 5, 6]):
    points = [make(kinds[k % len(kinds)], k) for k in range(1000)]
    ic = InlineCache("x")
    total = sum(ic.get(p) for p in points)                   # the site: total += p.x
    print(f"{len(kinds)} shape(s): {ic.state():12s} hits {ic.hits:4d}  slow lookups {ic.misses:4d}",
          f" sum {total}")
```

Notice that `Obj(x=..., y=...)` and `Obj(y=..., x=...)` produce *different* hidden classes,
although they have the same properties. This is why performance advice for JavaScript says to
initialise properties in the same order in a constructor, and never to add properties to an object
after the fact in only some code paths. An optimising compiler reads the IC's recorded hidden
classes as type feedback: a monomorphic site becomes a guard plus a load, and if the guard is
hoisted or proved, just a load.

:::example Following an inline cache
**Problem.** An access site `o.name` sees objects with hidden classes A, A, B, A, C, D, E, A (limit 4).
Give the site's state after each access and say which accesses took the slow path.

**Plan.** Start uninitialised; every hidden class not yet in the cache is a miss and is added while
there is room; a fifth distinct class makes the site megamorphic.

**Solution.**

1. A: miss, cache {A}: monomorphic.
2. A: hit.
3. B: miss, cache {A, B}: polymorphic.
4. A: hit.
5. C: miss, cache {A, B, C}.
6. D: miss, cache {A, B, C, D}: still polymorphic.
7. E: miss; the cache is full, so the site becomes megamorphic and forgets its entries.
8. A: miss (a megamorphic site always does the generic lookup).

**Check.** Five slow lookups (accesses 1, 3, 5, 6, 7, 8 minus... count again: 1, 3, 5, 6, 7 and 8),
six in all, against three hits. The last access shows the cost of megamorphism: even the most common
class no longer gets the fast path. Engines therefore sometimes keep a separate, global
megamorphic cache keyed by (hidden class, name).
:::

## Tracing JITs

A **method JIT** compiles whole functions, using profiles to prune and specialise them. A **tracing
JIT** compiles something different: a **trace**, one path through a hot loop, recorded while the
interpreter executes it. The idea came from Dynamo, a binary optimiser (Bala, Duesterwald and
Banerjia, 2000), was applied to JavaScript in Firefox's TraceMonkey (Gal and
others, 2009), and powers LuaJIT and PyPy.

1. **Detect** a hot loop by counting backward jumps to each loop header.
2. **Record** the next iteration: the interpreter runs normally but also appends each operation it
   performs to a linear trace. Every branch becomes a **guard** that the same direction is taken;
   every dynamically typed operation becomes a typed operation plus **type guards** for the types
   actually seen. Calls are inlined automatically: the trace simply follows the call.
3. **Optimise** the trace. It has no control-flow merges, so it is like one huge basic block in SSA:
   constant folding, redundant-guard removal, common-subexpression elimination and **allocation
   removal** (escape analysis, deleting objects that never leave the trace) are simple and
   effective.
4. **Compile** it to machine code that loops back to its own start. A failing guard takes a **side
   exit**, which restores the interpreter's state and continues there.
5. If one side exit becomes hot, record a **bridge** trace from it and patch it into the exit, so
   the common alternative paths also run compiled (**trace trees**).

Here is a complete tracing JIT for a small register bytecode. Its "machine code" is Python source,
generated as text and compiled with `exec`, which makes the generated code easy to read while
still being genuinely compiled at run time.

```python run
import time

# A register bytecode: each instruction is a tuple; registers hold Python ints or floats.
#   s = 0; i = 0
#   while i < n:
#       s = s + i * i
#       if i % 100 == 99: s = s + 1000      (a rarely taken branch)
#       i = i + 1
#   return s
PROGRAM = [
    ("const", "s", 0), ("const", "i", 0), ("const", "one", 1),        # 0-2
    ("const", "c100", 100), ("const", "c99", 99), ("const", "k", 1000),  # 3-5
    ("lt", "t", "i", "n"),                                            # 6  loop header
    ("jmpifnot", "t", 16),                                            # 7
    ("mul", "sq", "i", "i"),                                          # 8
    ("add", "s", "s", "sq"),                                          # 9
    ("mod", "m", "i", "c100"),                                        # 10
    ("eq", "e", "m", "c99"),                                          # 11
    ("jmpifnot", "e", 14),                                            # 12
    ("add", "s", "s", "k"),                                           # 13
    ("add", "i", "i", "one"),                                         # 14
    ("jmp", 6),                                                       # 15 back edge
    ("ret", "s"),                                                     # 16
]
BIN = {"add": lambda a, b: a + b, "mul": lambda a, b: a * b, "mod": lambda a, b: a % b,
       "lt": lambda a, b: a < b, "eq": lambda a, b: a == b}
PYOP = {"add": "+", "mul": "*", "mod": "%", "lt": "<", "eq": "=="}

def record(code, regs, pc):
    """Interpret one iteration from the loop header at pc, recording what actually happens:
    each arithmetic op with guards on the operand types it saw, each branch as a guard."""
    trace, start = [], pc
    while True:
        ins = code[pc]
        op = ins[0]
        if op in BIN:
            _, d, a, b = ins
            for r in (a, b):
                trace.append(("guard_type", r, type(regs[r]).__name__, pc))
            trace.append((op, d, a, b))
            regs[d] = BIN[op](regs[a], regs[b]); pc += 1
        elif op == "const":
            trace.append(("const", ins[1], ins[2])); regs[ins[1]] = ins[2]; pc += 1
        elif op == "jmpifnot":
            taken = not regs[ins[1]]
            # if the branch goes the other way at run time, leave the trace there
            trace.append(("guard_false" if taken else "guard_true", ins[1],
                          pc + 1 if taken else ins[2]))
            pc = ins[2] if taken else pc + 1
        elif op == "jmp":
            pc = ins[1]
            if pc == start: return trace, pc          # closed the loop
        else:
            return None, pc                           # left the loop while recording: give up

def optimise(trace):
    """Drop a type guard if the register's type is already known and not changed since."""
    known, out = {}, []
    for ins in trace:
        if ins[0] == "guard_type":
            if known.get(ins[1]) == ins[2]: continue
            known[ins[1]] = ins[2]
        elif ins[0] in BIN or ins[0] == "const":
            known.pop(ins[1], None)
            if ins[0] in ("lt", "eq"): known[ins[1]] = "bool"
            elif ins[0] == "const": known[ins[1]] = type(ins[2]).__name__
            elif all(known.get(r) == "int" for r in ins[2:]): known[ins[1]] = "int"
        out.append(ins)
    return out

def compile_trace(trace):
    """Turn the trace into Python source: a loop whose guards exit to the interpreter.
    Type guards on registers the trace never writes are loop-invariant: check them once."""
    written = {ins[1] for ins in trace if ins[0] in BIN or ins[0] == "const"}
    regs = sorted({ins[1] for ins in trace} | {r for ins in trace if ins[0] in BIN for r in ins[2:]})
    save = f"R.update({', '.join(f'{r}={r}' for r in sorted(written))})"
    leave = lambda pc, why: f"{save}; return {pc}, {why!r}"
    pre, body = [], []
    for ins in trace:
        op = ins[0]
        if op == "guard_type":
            line = f"if type({ins[1]}) is not {ins[2]}: "
            if ins[1] in written: body.append(line + leave(ins[3], "type"))
            else: pre.append(line + f"return {ins[3]}, 'type'")      # nothing written yet
        elif op == "guard_true":  body.append(f"if not {ins[1]}: {leave(ins[2], 'branch')}")
        elif op == "guard_false": body.append(f"if {ins[1]}: {leave(ins[2], 'branch')}")
        elif op == "const":       body.append(f"{ins[1]} = {ins[2]!r}")
        else:                     body.append(f"{ins[1]} = {ins[2]} {PYOP[op]} {ins[3]}")
    src = "\n".join(["def loop(R):", f"    {', '.join(regs)} = {', '.join(f'R[{r!r}]' for r in regs)}"]
                    + ["    " + l for l in pre] + ["    while True:"] + ["        " + l for l in body])
    namespace = {}
    exec(src, namespace)                        # this JIT's "machine code" is Python
    return namespace["loop"], src

def run(code, args, jit=True, threshold=2, show=False):
    regs, pc = dict(args), 0
    stats = {"dispatch": 0, "trace_entries": 0, "side_exits": 0, "traces": 0}
    hot, compiled, type_fails = {}, {}, {}
    from_trace = False
    while True:
        if pc in compiled and not from_trace:   # enter the compiled loop at its header
            stats["trace_entries"] += 1
            header = pc
            pc, why = compiled[header](regs)
            from_trace = True                   # run at least one instruction before re-entering
            if code[pc][0] != "ret":
                stats["side_exits"] += 1        # the interpreter takes over: deoptimisation
            if why == "type":                   # the trace's type assumptions are going stale
                type_fails[header] = type_fails.get(header, 0) + 1
                if type_fails[header] > 20:     # throw the trace away; it will be re-recorded
                    del compiled[header]; hot[header] = 0; type_fails[header] = 0
            continue
        from_trace = False
        ins = code[pc]; op = ins[0]; stats["dispatch"] += 1
        if op == "const": regs[ins[1]] = ins[2]; pc += 1
        elif op in BIN: regs[ins[1]] = BIN[op](regs[ins[2]], regs[ins[3]]); pc += 1
        elif op == "jmpifnot": pc = ins[2] if not regs[ins[1]] else pc + 1
        elif op == "jmp":
            pc = ins[1]
            hot[pc] = hot.get(pc, 0) + 1
            if jit and hot[pc] == threshold:    # a hot loop: record one iteration, compile it
                trace, pc = record(code, regs, pc)
                if trace:
                    compiled[pc], src = compile_trace(optimise(trace))
                    stats["traces"] += 1
                    if show and stats["traces"] == 1: print(src, "\n")
        elif op == "ret":
            return regs[ins[1]], stats

n = 30000
expect = sum(i * i for i in range(n)) + 1000 * (n // 100)
for jit in (False, True):
    t0 = time.perf_counter()
    result, stats = run(PROGRAM, {"n": n}, jit=jit, show=jit)
    ms = 1000 * (time.perf_counter() - t0)
    print("tracing JIT:" if jit else "interpreter:", result == expect, f"{ms:6.1f} ms", stats)

# Now the rare branch adds a float: after i = 99, s is no longer an int.
FLOATY = [("const", "k", 1000.5) if ins[:2] == ("const", "k") else ins for ins in PROGRAM]
result, stats = run(FLOATY, {"n": n})
print("\nfloat appears mid-run:", result == sum(i * i for i in range(n)) + 1000.5 * (n // 100), stats)
```

Read the generated `loop` function. The trace has no branches left except guards. The type of `sq`
is never checked, because the optimiser knows that `int * int` is an `int`, and the constants `c100`,
`c99` and `one` are checked once, before the loop, because the trace never changes them. The rare
branch (`i % 100 == 99`) is a guard that exits to the interpreter 300 times; the interpreter runs
the extra addition and jumps back to the header, where the compiled loop is entered again. The
interpreter dispatched 270,309 instructions; with the JIT, 925.

The last line shows deoptimisation and recompilation. The trace was recorded while `s` was an
integer; once the rare branch adds a `float`, the type guard on `s` fails on every iteration. After
twenty failures, the engine discards the trace; the loop becomes hot again and is re-recorded, now
with `s` guarded as a `float`. The program's answer never changes; only its speed does.

**PyPy** adds a twist that makes tracing practical for a big language: it does not trace the user's
program directly but the *interpreter running it*. The Python interpreter is written in RPython, a
restricted subset of Python, with a few hints marking the interpreter's dispatch loop; the
**meta-tracing** JIT generator then produces a tracing JIT for Python automatically (Bolz, Cuni,
Fijałkowski and Rigo, "Tracing the Meta-Level", 2009). The **Truffle** framework on the GraalVM
reaches a similar goal differently, by **partial evaluation** of an AST interpreter with respect to
the program being run.

| | Method JIT | Tracing JIT |
|---|---|---|
| Unit of compilation | function (plus inlined callees) | one path through a loop, across calls |
| Control flow | full CFG, merges and phis | linear; branches become guards |
| Inlining | heuristic decisions | automatic along the traced path |
| Strength | predictable, handles branchy code | very fast loops, simple optimiser |
| Weakness | compile time, inlining heuristics | **trace explosion** on branchy code, unpredictable performance |
| Examples | HotSpot C1/C2, V8 TurboFan and Maglev, Graal | LuaJIT, PyPy, TraceMonkey (retired), Dynamo |

TraceMonkey was retired in favour of method JITs because JavaScript on the web is branchy and
short-running, where traces were often recorded and then abandoned. LuaJIT and PyPy remain among
the fastest implementations of their languages, on numeric loops especially.

:::example What does a trace assume?
**Problem.** A tracing JIT records the loop `for x in data: if x > 0: total += x` in Python, during
an iteration where `x` is the integer 5. List the guards in the trace and what happens when the next
element is `-3`, and when it is `2.5`.

**Plan.** Follow the interpreter through one iteration and note every place where it inspected
something dynamic.

**Solution.**

1. Fetching the next element: a guard that the iterator is not exhausted (otherwise exit to the
   loop's end).
2. `x > 0`: a type guard that `x` is an `int` (and that `0` is too, folded away since it is a
   constant), then the comparison, then a guard that the result was true, because the recorded
   iteration took the `if` branch.
3. `total += x`: a type guard on `total`, an integer add with an overflow guard (Python integers are
   unbounded, so a machine-word add needs a check that falls back to big integers).
4. Next element `-3`: the type guard passes but the branch guard fails, a side exit; the
   interpreter skips the addition. If this exit becomes hot, a bridge trace is recorded for it.
5. Next element `2.5`: the first type guard fails: a side exit before the comparison; the
   interpreter performs a float comparison and continues.

**Check.** Every guard corresponds to a decision the interpreter made dynamically during recording;
the trace is correct for exactly the executions that make the same decisions, and every other
execution leaves through a guard.
:::

## The contract with the garbage collector

Managed languages have **garbage collectors**, and a compiler for such a language does not just
produce code: it enters a contract with the collector. Three parts of it shape the generated code.

**Safepoints.** A collector that moves objects (most do, to compact the heap) can run only when every
thread is stopped at a point where the locations of all pointers are known. Compiled code reaches
such **safepoints** at calls and allocations, and inserts **safepoint polls** (a load from a page the
runtime can protect, or a check of a flag) on loop back edges, so that a long loop cannot delay a
collection indefinitely.

**Stack maps.** At each safepoint, the compiler records which stack slots and registers hold
pointers into the heap. The collector walks the thread's frames, finds each frame's **stack map** by
its return address, treats those slots as **roots**, and, if it moves an object, rewrites the slots
to the new address. Integers that happen to look like addresses must *not* be listed, and pointers
must not be missed:

```python run
# A heap of objects addressed by integers; a copying collector moves every live object.
class Heap:
    def __init__(self):
        self.space, self.next = {}, 1000
    def alloc(self, fields):
        addr = self.next; self.next += 1
        self.space[addr] = list(fields); return addr
    def collect(self, roots):
        """Copy everything reachable from the root slots to fresh addresses and update the roots.
        roots: list of (frame, slot) known to hold pointers. Returns the number of objects kept."""
        new, forward, order = {}, {}, []
        base = self.next + 1000                    # to-space: brand new addresses
        def copy(addr):
            if addr not in forward:                # first visit: copy, leave a forwarding address
                forward[addr] = base + len(forward)
                new[forward[addr]] = list(self.space[addr])
                order.append(forward[addr])
            return forward[addr]
        for frame, slot in roots:
            frame[slot] = copy(frame[slot])
        scan = 0
        while scan < len(order):                   # Cheney's scan: fix the fields of copies
            obj = new[order[scan]]
            for k, f in enumerate(obj):
                if isinstance(f, tuple) and f[0] == "ptr": obj[k] = ("ptr", copy(f[1]))
            scan += 1
        self.space, self.next = new, base + len(forward)
        return len(new)

def compiled_function(heap, stackmap):
    """Pretend machine code. Its frame has slots 0..3; slot 2 holds an integer, not a pointer.
    At the call to the allocator (a safepoint) the GC may run and move objects."""
    frame = [None] * 4
    frame[0] = heap.alloc([1, 2])                                   # a pointer
    frame[1] = heap.alloc([("ptr", frame[0]), 3])                   # a pointer to a pointer
    frame[2] = 1005                                                 # a plain int that LOOKS like one
    frame[3] = heap.alloc([9])
    # --- safepoint: the runtime looks up this call site's stack map and collects ---
    roots = [(frame, s) for s in stackmap]
    heap.collect(roots)
    # --- after the call: compiled code keeps using its slots ---
    a = heap.space.get(frame[0], "DANGLING")
    inner = heap.space[frame[1]][0][1]
    return a, heap.space[inner], frame[2]

good_map = [0, 1, 3]            # the compiler knows slot 2 is an int
print("correct stack map:", compiled_function(Heap(), good_map))
print("slot 0 missing:   ", compiled_function(Heap(), [1, 3]))
try:
    compiled_function(Heap(), [0, 1, 2, 3])
except KeyError as e:
    print("slot 2 called a pointer: the collector chased the integer 1005 and crashed:", repr(e))
```

A missed pointer survives as a stale address into memory the collector has reused, the classic
cause of crashes that appear only under memory pressure. A spurious pointer makes the collector
interpret an integer as an object. **Conservative** collectors (such as the Boehm collector, often
used with C and C++) avoid stack maps by treating anything that looks like a pointer as one, but then
cannot move the objects those values seem to point at.

Optimisation complicates stack maps. A **derived pointer**, such as `base + 8*i` kept in a register
after strength reduction (lesson 3), points into the middle of an object; the stack map must record
its base too, so the collector can adjust it by the same distance. In LLVM, a front end for a
managed language marks safepoints with the `gc.statepoint` intrinsic and receives the possibly moved
pointers back from `gc.relocate`, which makes the relocation explicit in SSA so that no optimisation
can keep using a stale copy. The compiler writes the maps into a `.llvm_stackmaps` section that the
runtime reads.

```llvm
%tok = call token (i64, i32, ptr, i32, i32, ...)
       @llvm.experimental.gc.statepoint.p0(i64 0, i32 0, ptr elementtype(void ()) @allocate,
                                           i32 0, i32 0, i32 0, i32 0)
       [ "gc-live"(ptr addrspace(1) %obj) ]
%obj.moved = call ptr addrspace(1) @llvm.experimental.gc.relocate.p1(token %tok, i32 0, i32 0)
; from here on, only %obj.moved may be used
```

**Write barriers.** A **generational** collector collects the young generation often, scanning only
young objects plus roots. But an old object may point to a young one, and scanning the whole old
generation to find such pointers would defeat the purpose. So the compiler emits a **write barrier**
after each store of a pointer into an object: a few instructions that record the stored-into
location, typically by marking a byte in a **card table** (one byte per 512-byte "card" of the
heap). The minor collection scans only the marked cards. Barriers sit on the hottest paths of
compiled code, so JITs work hard to remove them, for instance when the stored value is known not to
be a heap pointer, or when the target object was just allocated (it is young, so no barrier is
needed).

:::warning Common mistakes
- **Speculating without a way back.** Every speculative assumption needs a guard and a correct frame
  state for deoptimisation. Code that "cannot fail in practice" will fail in somebody's program.
- **Re-entering compiled code at a failing guard forever.** After a side exit the interpreter must
  make progress before re-entering; and a guard that fails constantly must lead to recompilation,
  or the program runs slower than with no JIT at all.
- **Measuring a JIT without warm-up.** The first iterations run in the interpreter and include
  compilation time; benchmark harnesses for JITs run many warm-up iterations and report steady-state
  times separately.
- **Creating needlessly polymorphic code.** Initialising the same kind of object in different
  property orders, or deleting properties, creates new hidden classes and turns monomorphic sites
  polymorphic or megamorphic.
- **Forgetting pointers that live only in registers.** Stack maps must include registers (or force
  pointers to the stack at safepoints); a pointer held only in a callee-saved register is still a
  root.
- **Removing a write barrier because "the value is old".** Barrier elimination is sound only with
  proof, such as a freshly allocated target in the young generation or a stored value that is not a
  heap pointer.
:::

:::quiz Quick check
- q: "Which events can cause optimised JIT code to deoptimise? Select all that apply."
  type: multi
  options: ["A type guard fails because a value has a type never seen in the profile", "A function is called for the 1000th time", "An inline cache in optimised code meets a hidden class the code was not compiled for", "A branch that the profile said was never taken is taken"]
  answer: [A, C, D]
  solution: |
    1. A: a type guard protects a speculative type assumption; failing it leaves the optimised code.
    2. C: optimised code that inlined a monomorphic property access guards on the hidden class; a new one fails the guard.
    3. D: a branch compiled as "never taken" is an uncommon trap: taking it deoptimises.
    4. B: a call count crossing a threshold triggers compilation (tier-up), not deoptimisation. So **A, C and D**.
- q: "Why do `{x: 1, y: 2}` and `{y: 2, x: 1}` get different hidden classes?"
  options: ["Their values differ", "Hidden classes are built by transitions in the order properties are added, so the slot layouts differ", "One of them is megamorphic", "JavaScript sorts property names"]
  answer: B
  solution: |
    1. A hidden class records which properties exist and the slot of each.
    2. Adding x then y follows the transitions root -> {x} -> {x, y} with x in slot 0; adding y then x gives y in slot 0.
    3. Different layouts mean different hidden classes: **B**. Values (A) are not part of the class; C is a property of access sites, not objects; D is false for hidden classes.
- q: "A tracing JIT records a loop body that contains an `if` whose condition alternates on every iteration. What is the likely result?"
  options: ["The trace handles both directions without guards", "Half the iterations leave the trace through a side exit, unless a bridge is recorded for that exit", "The JIT refuses to compile any loop with an if", "The trace contains a phi at the end of the if"]
  answer: B
  solution: |
    1. A trace follows one path, so the `if` becomes a guard for the direction taken while recording.
    2. When the condition alternates, every other iteration fails the guard and exits to the interpreter.
    3. Tracing JITs fix this by recording a bridge from the hot side exit; otherwise performance suffers: **B**.
    4. A and D describe a method JIT's CFG, not a linear trace; C is false.
- q: "What must a stack map at a safepoint contain?"
  options: ["The values of all integer variables", "The locations (stack slots and registers) holding heap pointers, including bases of derived pointers", "The machine code of the function", "The list of all objects in the heap"]
  answer: B
  solution: |
    1. The collector needs to find and possibly update every root pointer held by the frame.
    2. That means the locations of all live heap pointers at that point, and, for derived (interior) pointers, the base they were derived from so they can be adjusted when the object moves: **B**.
    3. Integers (A) must not be treated as pointers; code (C) and the heap list (D) are not per-safepoint information.
:::

## Exercises

:::exercise [easy] The state of an inline cache
Write `ic_state(shapes, limit=4)`. `shapes` is the list of hidden classes an access site has seen,
in order (with repeats). Return `"uninitialised"`, `"monomorphic"`, `"polymorphic"` or
`"megamorphic"` (more than `limit` distinct classes).

```python starter
def ic_state(shapes, limit=4):
    # your code here
    pass
```

```python tests
assert ic_state([]) == "uninitialised"
assert ic_state(["A", "A", "A"]) == "monomorphic"
assert ic_state(["A", "B", "A"]) == "polymorphic"
assert ic_state(list("ABCD")) == "polymorphic"
assert ic_state(list("ABCDE")) == "megamorphic"
assert ic_state(list("ABCDEA"), limit=8) == "polymorphic"
```

:::solution
```python
def ic_state(shapes, limit=4):
    distinct = len(set(shapes))
    if distinct == 0:
        return "uninitialised"
    if distinct == 1:
        return "monomorphic"
    if distinct <= limit:
        return "polymorphic"
    return "megamorphic"
```
Only the number of *distinct* hidden classes matters, not how often each appears. Note that real
inline caches never go back: once megamorphic, a site stays megamorphic until its code is
recompiled, even if later only one class appears.
:::
:::

:::exercise [easy] Which loops get hot?
A tracing JIT counts the back edges taken to each loop header. Write
`hot_order(backedges, threshold)`: `backedges` is the sequence of header addresses whose back edges
were taken, in execution order. Return the headers in the order in which their count reaches
`threshold`.

```python starter
def hot_order(backedges, threshold):
    # your code here
    pass
```

```python tests
assert hot_order([6, 6, 6, 20, 20], 3) == [6]
assert hot_order([20, 6, 20, 6, 6, 20], 2) == [20, 6]
assert hot_order([1, 2, 3], 2) == []
assert hot_order([5] * 10, 1) == [5], "each loop is reported once"
```

:::solution
```python
def hot_order(backedges, threshold):
    count, order = {}, []
    for h in backedges:
        count[h] = count.get(h, 0) + 1
        if count[h] == threshold:
            order.append(h)
    return order
```
Testing `== threshold` rather than `>=` reports each loop exactly once, at the moment it becomes hot;
that is when a JIT starts recording. Real thresholds are a trade-off: LuaJIT uses small numbers of
iterations (tens) because recording is cheap, while method JITs wait for thousands of invocations,
since optimising compilation is expensive.
:::
:::

:::exercise [medium] Counting hidden classes
Objects are created by adding properties in order, starting from an empty root hidden class. Write
`count_shapes(objects)` where each object is given as the list of its property names in the order
they were added. Return the number of hidden classes created, including the root.

```python starter
def count_shapes(objects):
    # your code here
    pass
```

```python tests
assert count_shapes([]) == 1, "just the root"
assert count_shapes([["x", "y"]] * 100) == 3, "root, {x}, {x, y}"
assert count_shapes([["x", "y"], ["y", "x"]]) == 5, "the order of addition matters"
assert count_shapes([["x", "y"], ["x", "y", "z"], ["x"]]) == 4, "shared prefixes share shapes"
assert count_shapes([["a"], ["b"], ["c"]]) == 4
```

:::hint
The hidden classes form a tree of transitions: each class is identified by the sequence of
property names added so far. Count the distinct non-empty prefixes of all the lists, plus one for
the root.
:::

:::solution
```python
def count_shapes(objects):
    shapes = {()}
    for props in objects:
        for k in range(1, len(props) + 1):
            shapes.add(tuple(props[:k]))
    return len(shapes)
```
Each hidden class corresponds to one path from the root in the transition tree, that is, one prefix
of some object's property-addition sequence. That is why 100 objects built by the same constructor
need only three hidden classes, and why building the same logical object in two different orders
doubles the number of classes and the polymorphism at every site that reads them.
:::
:::

:::exercise [medium] Removing redundant guards
A trace is a list of instructions. `("guard_type", reg, type_name)` checks a register's type;
`("op", dest, *sources)` computes `dest` (any instruction whose first element is not a guard writes
its second element); `("int_op", dest, a, b)` computes an `int` from two `int`s. Write
`remove_redundant_guards(trace)` that deletes every type guard whose register is already known to
have that type (from an earlier guard, or from an `int_op` whose operands are known `int`), and
keeps everything else. A write to a register through any other instruction forgets what was known.

```python starter
def remove_redundant_guards(trace):
    # your code here
    pass
```

```python tests
t = [("guard_type", "i", "int"), ("guard_type", "n", "int"), ("int_op", "t", "i", "n"),
     ("guard_type", "i", "int"), ("guard_type", "t", "int"), ("op", "i", "f"),
     ("guard_type", "i", "int")]
assert remove_redundant_guards(t) == [("guard_type", "i", "int"), ("guard_type", "n", "int"),
     ("int_op", "t", "i", "n"), ("op", "i", "f"), ("guard_type", "i", "int")]
assert remove_redundant_guards([("guard_type", "x", "int"), ("guard_type", "x", "float")]) == \
    [("guard_type", "x", "int"), ("guard_type", "x", "float")], "a different type is not redundant"
assert remove_redundant_guards([("int_op", "a", "b", "c"), ("guard_type", "a", "int")]) == \
    [("int_op", "a", "b", "c"), ("guard_type", "a", "int")], "b and c were never proved int"
```

:::hint
Walk forward with a dict `known` from register to type. For a guard: drop it if `known` already has
that type, otherwise keep it and record it. For `int_op`: first forget the destination, then mark it
`int` if both operands are known `int`. For any other instruction, forget its destination.
:::

:::solution
```python
def remove_redundant_guards(trace):
    known, out = {}, []
    for ins in trace:
        if ins[0] == "guard_type":
            _, reg, ty = ins
            if known.get(reg) == ty:
                continue
            known[reg] = ty
        elif ins[0] == "int_op":
            _, dest, a, b = ins
            known.pop(dest, None)
            if known.get(a) == "int" and known.get(b) == "int":
                known[dest] = "int"
        else:
            known.pop(ins[1], None)
        out.append(ins)
    return out
```
A guard both checks and *establishes* a fact: on the path after it, the type is known. Because a
trace is straight-line code, this forward pass is the whole analysis: no merges, no fixed point. In
the second test, keeping the `float` guard after an `int` guard is right: it will always fail, and
a real optimiser would notice that and turn the rest of the trace into an unconditional exit.
:::
:::

:::exercise [hard] A write barrier and a minor collection
Model a generational heap. `heap` maps object ids to lists of fields (an id of another object, or
an integer); `young` is the set of young object ids. Write `store(heap, young, remembered, obj, k,
value)` that performs `heap[obj][k] = value` and is the **write barrier**: if `obj` is old and
`value` is a young object, add `obj` to the set `remembered`. Then write `minor_gc(heap, young,
remembered, roots)` returning the set of young objects that are reachable from `roots` or from
the fields of the remembered old objects, following pointers through young objects only (old objects
other than remembered ones are not scanned). A field value is an object id if it is a key of `heap`.

```python starter
def store(heap, young, remembered, obj, k, value):
    # your code here
    pass

def minor_gc(heap, young, remembered, roots):
    # your code here
    pass
```

```python tests
heap = {"O1": [0], "O2": [0], "Y1": [0], "Y2": [0], "Y3": ["Y2"], "Y4": [0]}
young, remembered = {"Y1", "Y2", "Y3", "Y4"}, set()
store(heap, young, remembered, "O1", 0, "Y1")       # old -> young: must be remembered
store(heap, young, remembered, "Y4", 0, "O2")       # young -> old: no need
store(heap, young, remembered, "O2", 0, 7)          # not a pointer
assert heap["O1"] == ["Y1"] and remembered == {"O1"}
live = minor_gc(heap, young, remembered, roots=["Y3"])
assert live == {"Y1", "Y2", "Y3"}, live
assert minor_gc(heap, young, set(), roots=["Y3"]) == {"Y2", "Y3"}, \
    "without the barrier, Y1 would be freed while O1 still points to it"
assert minor_gc(heap, young, remembered, roots=["O2"]) == {"Y1"}, "old roots are not traced"
```

:::hint
The barrier is one test: `obj not in young and value in young`. For the collection, start a
worklist with the young roots and with every young value found in the fields of remembered objects;
then repeatedly take a young object and push its young, not yet seen, field values.
:::

:::solution
```python
def store(heap, young, remembered, obj, k, value):
    heap[obj][k] = value
    if obj not in young and value in young:
        remembered.add(obj)

def minor_gc(heap, young, remembered, roots):
    work = [r for r in roots if r in young]
    for o in remembered:
        work += [f for f in heap[o] if f in young]
    live = set()
    while work:
        y = work.pop()
        if y in live:
            continue
        live.add(y)
        work += [f for f in heap[y] if f in young and f not in live]
    return live
```
The barrier costs a few instructions on every pointer store, and saves the collector from scanning
the entire old generation at every minor collection. The second test shows what the barrier
protects against: `O1` is old and not scanned, so without the remembered set the only reference to
`Y1` is invisible and `Y1` would be freed while still in use. Real barriers record cards (address
ranges) rather than objects, and a JIT omits the barrier when it can prove the stored value is not a
young pointer.
:::
:::

:::exercise [hard] Compiling a trace
A trace is a list of instructions over named registers: `(op, dest, a, b)` with `op` one of
`"+"`, `"-"`, `"*"`, `"<"` (operands are register names or integers), and `("guard", reg, expected,
exit_name)`, which leaves the trace if `bool(reg) != expected`. Write `compile_trace(trace)` that
generates Python source for a function `f(env)` which loads every register it uses from the dict
`env`, runs the trace in a loop forever, and on a failing guard stores every register it writes back
into `env` and returns `exit_name`. Compile the source with `exec` and return the function.

```python starter
def compile_trace(trace):
    lines = ["def f(env):"]
    # your code here
    namespace = {}
    exec("\n".join(lines), namespace)
    return namespace["f"]
```

```python tests
loop = [("<", "t", "i", "n"), ("guard", "t", True, "done"),
        ("+", "s", "s", "i"), ("+", "i", "i", 1)]
f = compile_trace(loop)
env = {"i": 0, "n": 10, "s": 0}
assert f(env) == "done" and env["s"] == 45 and env["i"] == 10
env = {"i": 7, "n": 3, "s": 100}
assert f(env) == "done" and env == {"i": 7, "n": 3, "s": 100, "t": False}
grow = [("<", "big", 1, "x"), ("guard", "big", True, "reached_one"),
           ("*", "x", "x", 3), ("+", "x", "x", 1), ("-", "steps", "steps", -1),
           ("<", "small", "x", 1000), ("guard", "small", True, "too_big")]
env = {"x": 7, "steps": 0}
assert compile_trace(grow)(env) == "too_big" and env["x"] == 1822 and env["steps"] == 5
```

:::hint
Collect the register names: every `dest`, and every operand or guard register that is a string.
Emit one line loading them all from `env`, but use `env.get(r)` for registers that are only written
(so they need not exist yet). Then `while True:` and one line per instruction. For a guard, emit
`if bool(reg) != expected:` followed by updates of `env` for each written register and
`return exit_name`.
:::

:::solution
```python
def compile_trace(trace):
    lines = ["def f(env):"]
    written = sorted({ins[1] for ins in trace if ins[0] != "guard"})
    used = sorted({x for ins in trace for x in ins[1:]
                   if isinstance(x, str) and not (ins[0] == "guard" and x == ins[3])} | set(written))
    for r in used:
        lines.append(f"    {r} = env.get({r!r})")
    lines.append("    while True:")
    for ins in trace:
        if ins[0] == "guard":
            _, reg, expected, exit_name = ins
            lines.append(f"        if bool({reg}) != {expected!r}:")
            for r in written:
                lines.append(f"            env[{r!r}] = {r}")
            lines.append(f"            return {exit_name!r}")
        else:
            op, dest, a, b = ins
            lines.append(f"        {dest} = {a} {op} {b}")
    namespace = {}
    exec("\n".join(lines), namespace)
    return namespace["f"]
```
Registers become Python local variables, which CPython stores in a fixed array instead of a
dictionary, so the compiled loop avoids both the interpreter's dispatch and its dictionary lookups:
the same two overheads a real JIT removes, with machine registers in place of locals. Writing back
only the registers the trace *writes* is enough, because the others still hold their original
values in `env`: this is the frame state of a side exit in miniature. The exit names are folded in
as constants, just as a real JIT bakes the resume address of each side exit into its code.
:::
:::

:::summary
- JIT compilers compile **hot** code at run time, in **tiers** (interpreter, baseline, optimising),
  using **profiles** gathered by the lower tiers; **OSR** lets long-running loops switch tiers.
- Optimising JITs **speculate** on types, shapes, branches and call targets, protect each assumption
  with a **guard**, and **deoptimise** to the interpreter using recorded **frame states** when a
  guard fails.
- **Hidden classes** give objects fixed layouts; **inline caches** remember them per access site,
  which is **monomorphic**, **polymorphic** or **megamorphic**.
- **Tracing JITs** record one path through a hot loop, turn branches into guards, optimise the
  straight-line trace and leave through **side exits**, adding **bridges** for hot exits;
  **meta-tracing** (PyPy) and **partial evaluation** (Truffle) build JITs from interpreters.
- Compiled code must cooperate with the **garbage collector**: **safepoints** where it may run,
  exact **stack maps** of pointer locations (including derived pointers), and **write barriers** for
  generational collection.
:::
