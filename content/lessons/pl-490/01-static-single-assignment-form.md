---
title: "Static single assignment form"
minutes: 110
objectives:
  - "State the properties that make SSA useful (one definition per name, definitions dominate uses, sparse def-use chains) and distinguish minimal, pruned and strict SSA"
  - "Build SSA directly while lowering an AST, without dominance frontiers, using the algorithm of Braun and colleagues"
  - "Implement sparse conditional constant propagation and explain why it finds more constants than constant propagation and unreachable-code elimination run separately"
  - "Translate out of SSA correctly, explaining the lost-copy and swap problems and how critical-edge splitting and parallel copies solve them"
---

In pl-390 you built SSA the classical way: lower the program to three-address code, split it into
blocks, compute dominators, compute dominance frontiers, place phi functions at the iterated
frontiers, then rename everything in a walk over the dominator tree. Four passes and two tree
algorithms before the optimiser sees a single SSA name. Yet the Go compiler, the Cranelift code
generator, several JavaScript engines and the libFirm compiler build SSA in a **single pass while
they lower the syntax tree**, with no dominator tree at all, and get the same phis. How is that
possible? And once you have SSA, what does it really buy you? This lesson answers both questions
and then a third, which has tripped up real production compilers: how do you get *out* of SSA
without silently changing what the program computes?

## What SSA guarantees

Recall the definition from pl-390: a program is in **static single assignment** (**SSA**) form if
every variable has exactly one assignment in the program text. Where control flow joins, a **phi
function** `x3 = phi(B1: x1, B2: x2)` selects the value that arrived along the incoming edge. All
phis at the top of a block read their operands *simultaneously* on entry.

The single-assignment rule is only the surface. What optimisers actually rely on are three
properties that follow from it when SSA is built correctly.

1. **Names are values.** Because `x3` is assigned once and never changes, the name *is* the value.
   If you prove `x3 == 7` anywhere, it is 7 everywhere. LLVM takes this literally: an instruction
   object *is* the value it produces, and there is no separate "variable" at all.
2. **Definitions dominate uses.** In **strict** SSA, the definition of every name dominates each of
   its uses (a phi operand counts as used at the end of the corresponding predecessor). So "is
   `x3` available here?" is a dominance question, answered in constant time from the dominator tree.
3. **Def-use chains are sparse.** Each use points at exactly one definition. Without SSA, a use
   may be reached by many definitions and a definition may reach many uses: the **def-use chains**
   (links from each definition to the uses it reaches) can need $O(n^2)$ links for $n$
   instructions, while in SSA there is one link per operand, $O(n)$ in total.

The third point is what makes **sparse** analyses possible. A dense dataflow analysis (lesson 2)
keeps a fact for every variable at every program point and pushes facts through every block. A
sparse analysis keeps one fact *per SSA name* and, when a fact changes, revisits only the
instructions that use that name. On large functions this is the difference between minutes and
milliseconds.

Not all SSA is equal. Three variants matter in practice.

| Variant | Definition | Typical source |
|---|---|---|
| **Minimal** | a phi only where two distinct definitions meet (the iterated dominance frontier) | Cytron's algorithm |
| **Pruned** | minimal, minus phis whose variable is dead at that point | Cytron with liveness, or construction on demand |
| **Strict** | every definition dominates every use | any correct construction from a program where every variable is assigned before use |

Minimal SSA can still contain **dead phis**: in `if (c) x = 1; else x = 2; return 0;` the join gets
`x3 = phi(x1, x2)` that nobody reads. Pruned SSA avoids them, which matters because phis cost
compile time and, if they survive, copies.

## Building SSA while you lower the program

Here is the insight of Braun, Buchwald, Hack, Leißa, Mallon and Zwinkau ("Simple and Efficient
Construction of Static Single Assignment Form", 2013). You do not need to know *where* phis go in
advance. You only need to answer, at each use, the question "what is the current value of `x` in
block B?", and you can answer it by asking B's predecessors.

The algorithm keeps a map `defs[x][B]`: the value that variable `x` has at the end of block `B`, as
far as B itself is concerned. It has two operations.

* **write(x, B, v)**: an assignment `x = ...` in block B sets `defs[x][B] = v`. Assignments to
  plain values (constants, other variables) produce *no instruction at all*: copy propagation is
  free.
* **read(x, B)**: if B has a local definition, return it (this is **local value numbering**).
  Otherwise ask the predecessors (**global value numbering** in the paper's terms):
  * if B has one predecessor P, the answer is `read(x, P)`;
  * if B has several, create a phi in B, record it as `x`'s value in B *before* recursing (so a loop
    that leads back to B finds the phi and stops), then fill the phi's operands with `read(x, P)`
    for each predecessor P.

The catch is loops. When you lower `while (c) body`, you emit the loop header before the body, so
you do not yet know the header's back-edge predecessor. Braun's answer is to mark each block
**sealed** once all its predecessors are known. Reading a variable in an unsealed block creates an
**incomplete phi**, a placeholder with no operands yet. When the block is sealed, the
algorithm fills in every incomplete phi.

The last ingredient keeps the result small. A phi whose operands are all the same value `v`
(ignoring references to itself) is **trivial**: it can only ever be `v`. Such phis appear constantly,
because reading a variable that a loop never changes still creates a placeholder in the header.
`try_remove_trivial` replaces a trivial phi by `v` everywhere, and then re-checks the phis that used
it, because they may have become trivial in turn.

```text
read(x, B)
  ├─ B defines x locally?          → that value
  ├─ B not sealed?                 → incomplete phi (operands filled at seal time)
  ├─ B has one predecessor P?      → read(x, P)
  └─ otherwise                     → phi; write it first; operands = read(x, P) for each P;
                                     then remove it if trivial
```

Below is the whole algorithm, together with a lowering for a tiny language whose programs are
written directly as nested tuples, so we can skip the parser. Statements are `("set", x, e)`,
`("if", c, then, else)`, `("while", c, body)` and `("ret", e)`; an expression is an integer, a
variable name, or `(op, a, b)`. Watch the order in `while`: the header is jumped to before it is
sealed, the body is lowered, and only after the back edge exists is the header sealed.

```python run
class SSABuilder:
    """Build SSA while lowering, after Braun, Buchwald, Hack, Leissa, Mallon and Zwinkau (2013)."""
    def __init__(self, params=()):
        self.blocks, self.phis = {}, {}           # label -> block, phi name -> phi
        self.defs = {}                            # var -> {block: value}
        self.incomplete = {}                      # block -> {var: phi name}
        self.sealed, self.alias = set(), {}       # alias: removed phi -> its replacement
        self.count, self.params = {}, list(params)
        self.cur = self.new_block("entry")
        self.seal("entry")
        for p in params:
            self.write(p, "entry", p)

    # ---------------- bookkeeping ----------------
    def new_block(self, hint):
        label = f"{hint}{len(self.blocks)}" if hint != "entry" else "entry"
        self.blocks[label] = {"preds": [], "phis": [], "code": [], "term": None}
        self.incomplete[label] = {}
        return label
    def fresh(self, base):
        self.count[base] = self.count.get(base, 0) + 1
        return f"{base}.{self.count[base]}"
    def resolve(self, v):
        while v in self.alias: v = self.alias[v]
        return v
    def jump(self, src, dst):
        self.blocks[src]["term"] = ("jump", dst); self.blocks[dst]["preds"].append(src)
    def branch(self, src, c, yes, no):
        self.blocks[src]["term"] = ("br", c, yes, no)
        self.blocks[yes]["preds"].append(src); self.blocks[no]["preds"].append(src)

    # ---------------- the algorithm ----------------
    def write(self, var, block, value):
        self.defs.setdefault(var, {})[block] = value
    def read(self, var, block):
        if block in self.defs.get(var, {}):
            return self.resolve(self.defs[var][block])        # local value numbering
        return self.read_recursive(var, block)                # global: ask the predecessors
    def read_recursive(self, var, block):
        preds = self.blocks[block]["preds"]
        if block not in self.sealed:                          # more preds may come: placeholder
            val = self.new_phi(var, block)
            self.incomplete[block][var] = val
        elif len(preds) == 1:                                 # one pred: no phi needed
            val = self.read(var, preds[0])
        elif not preds:
            raise NameError(f"{var} is read before it is assigned")
        else:                                                 # a join: phi, written first
            val = self.new_phi(var, block)                    # to break cycles in loops
            self.write(var, block, val)
            val = self.add_operands(val)
        self.write(var, block, val)
        return val
    def new_phi(self, var, block):
        name = self.fresh(var)
        self.phis[name] = {"block": block, "var": var, "ops": {}}
        self.blocks[block]["phis"].append(name)
        return name
    def add_operands(self, phi):
        p = self.phis[phi]
        for pred in self.blocks[p["block"]]["preds"]:
            p["ops"][pred] = self.read(p["var"], pred)
        return self.try_remove_trivial(phi)
    def try_remove_trivial(self, phi):
        same = None
        for op in self.phis[phi]["ops"].values():
            op = self.resolve(op)
            if op == same or op == phi: continue              # ignore self-references
            if same is not None: return phi                   # two different values: keep it
            same = op
        same = "undef" if same is None else same
        self.alias[phi] = same                                # every use of phi now means same
        self.blocks[self.phis[phi]["block"]]["phis"].remove(phi)
        del self.phis[phi]
        for other in list(self.phis):                         # removing it may make users trivial
            if other in self.phis and any(self.resolve(o) == same
                                          for o in self.phis[other]["ops"].values()):
                self.try_remove_trivial(other)
        return same
    def seal(self, block):
        for var, phi in self.incomplete[block].items():
            if phi in self.phis: self.add_operands(phi)
        self.sealed.add(block)

    # ---------------- lowering a tiny language ----------------
    def expr(self, e, name=None):
        if isinstance(e, int): return e
        if isinstance(e, str): return self.read(e, self.cur)
        op, a, b = e
        a, b = self.expr(a), self.expr(b)
        dst = name or self.fresh("t")
        self.blocks[self.cur]["code"].append(("bin", dst, op, a, b))
        return dst
    def stmts(self, body):
        for s in body:
            if self.cur is None: return                       # after a return: dead
            kind = s[0]
            if kind == "set":
                _, var, e = s
                named = self.fresh(var) if isinstance(e, tuple) else None
                self.write(var, self.cur, self.expr(e, named))
            elif kind == "ret":
                self.blocks[self.cur]["term"] = ("ret", self.expr(s[1])); self.cur = None
            elif kind == "if":
                _, c, then, els = s
                cv = self.expr(c)
                t, j = self.new_block("then"), self.new_block("join")
                e = self.new_block("else") if els else j
                self.branch(self.cur, cv, t, e)
                self.seal(t)
                self.cur = t; self.stmts(then)
                if self.cur: self.jump(self.cur, j)
                if els:
                    self.seal(e); self.cur = e; self.stmts(els)
                    if self.cur: self.jump(self.cur, j)
                self.seal(j); self.cur = j
            elif kind == "while":
                _, c, body2 = s
                h = self.new_block("head")
                self.jump(self.cur, h)                        # h is NOT sealed: back edge pending
                self.cur = h
                cv = self.expr(c)
                b, x = self.new_block("body"), self.new_block("exit")
                self.branch(h, cv, b, x)
                self.seal(b); self.seal(x)
                self.cur = b; self.stmts(body2)
                if self.cur: self.jump(self.cur, h)
                self.seal(h)                                  # now all preds of h are known
                self.cur = x

    def finish(self):
        """Resolve every operand through the alias map, and return the CFG."""
        r = self.resolve
        for b in self.blocks.values():
            b["code"] = [(i[0], i[1], i[2], r(i[3]), r(i[4])) for i in b["code"]]
            t = b["term"]
            if t and t[0] == "br":  b["term"] = ("br", r(t[1]), t[2], t[3])
            if t and t[0] == "ret": b["term"] = ("ret", r(t[1]))
        for p in self.phis.values():
            p["ops"] = {k: r(v) for k, v in p["ops"].items()}
        return self

def show(ssa):
    for label, b in ssa.blocks.items():
        print(f"{label}:" + (f"   ; preds {', '.join(b['preds'])}" if b["preds"] else ""))
        for name in b["phis"]:
            ops = ", ".join(f"{k}: {v}" for k, v in ssa.phis[name]["ops"].items())
            print(f"    {name} = phi({ops})")
        for _, d, op, a, c in b["code"]:
            print(f"    {d} = {a} {op} {c}")
        t = b["term"]
        if t is None: continue
        print("    " + {"jump": lambda: f"goto {t[1]}",
                        "br": lambda: f"if {t[1]} goto {t[2]} else {t[3]}",
                        "ret": lambda: f"return {t[1]}"}[t[0]]())

OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
       "<": lambda a, b: int(a < b), "==": lambda a, b: int(a == b),
       "!=": lambda a, b: int(a != b), "%": lambda a, b: a % b}

def run(ssa, **args):
    env, block, prev, steps = dict(args), "entry", None, 0
    val = lambda v: v if isinstance(v, int) else env[v]
    while True:
        b = ssa.blocks[block]
        new = {p: val(ssa.phis[p]["ops"][prev]) for p in b["phis"]}   # phis read in parallel
        env.update(new)
        for _, d, op, x, y in b["code"]:
            env[d] = OPS[op](val(x), val(y)); steps += 1
        t = b["term"]; steps += 1
        if t[0] == "ret": return val(t[1]), steps
        prev, block = block, (t[1] if t[0] == "jump" else (t[2] if val(t[1]) else t[3]))

# sum of 0..n-1, counting odd numbers on the way
prog = [("set", "s", 0), ("set", "i", 0), ("set", "odd", 0),
        ("while", ("<", "i", "n"), [
            ("set", "s", ("+", "s", "i")),
            ("if", ("==", ("%", "i", 2), 1), [("set", "odd", ("+", "odd", 1))], []),
            ("set", "i", ("+", "i", 1))]),
        ("ret", ("+", ("*", "s", 1000), "odd"))]
ssa = SSABuilder(params=["n"]); ssa.stmts(prog); ssa.finish()
ssa = SSABuilder(params=["n"]); ssa.stmts(prog); ssa.finish()
show(ssa)
print(f"phis created: {len(ssa.alias) + len(ssa.phis)}, removed as trivial: {len(ssa.alias)}")
print("run(n=10) ->", run(ssa, n=10), "  expected", sum(range(10)) * 1000 + 5)
```

Read the output carefully. The loop header has phis for `i`, `s` and `odd` but not for `n`: the
read of `n` in the unsealed header created an incomplete phi, and when the header was sealed its
operands turned out to be `n` and the phi itself, so it was trivial and vanished. The same happened
to `i` and `s` at `join5`, where both predecessors carry the same value. Four of the eight phis
were removed, and no dominator tree was ever built. Numbers such as `s.1` and `s.2` reflect the
order in which names were created, which is why `s.2` (the phi) appears above `s.1`.

:::note Why the result is pruned and (usually) minimal
Phis are created only when a variable is *read*, so a phi exists only where its variable is used
later, possibly through other phis: the result is pruned in practice. Braun and colleagues prove
that, after trivial-phi removal, the result is **minimal for reducible control-flow graphs**,
those in which every loop has a single entry, which is what structured code such as `if` and `while`
always produces. For **irreducible** graphs (loops with several entries, possible with `goto`), a
group of phis can be redundant as a whole although each one alone is not trivial; their paper
removes such groups by finding strongly connected components of phis.
:::

:::example Braun's algorithm by hand
**Problem.** Lower `i = 0; while (i < n) i = i + 1; return i;` and record every call to `read`
and every phi, in order.

**Plan.** Follow the lowering of `while` step by step: entry, header (unsealed), body, back edge,
seal, exit.

**Solution.**

1. `i = 0` in `entry`: `write(i, entry, 0)`. No instruction.
2. Jump to `head`; `head` is *not* sealed. The condition `i < n` calls `read(i, head)`: no local
   definition, block unsealed, so create incomplete phi `i.1` and set `defs[i][head] = i.1`. Then
   `read(n, head)`: incomplete phi `n.1`. Emit `t.1 = i.1 < n.1` and branch to `body` or `exit`.
3. Seal `body` and `exit` (each has only `head` as predecessor).
4. In `body`, `i = i + 1` calls `read(i, body)`: one predecessor, so `read(i, head)` = `i.1`.
   Emit `i.2 = i.1 + 1`, `write(i, body, i.2)`. Jump back to `head`.
5. Seal `head`. Its incomplete phis get operands: `i.1 = phi(entry: read(i, entry) = 0, body:
   read(i, body) = i.2)`: not trivial, kept. `n.1 = phi(entry: n, body: read(n, body))`, and
   `read(n, body)` goes to `head`, which now has `n.1`: so `n.1 = phi(n, n.1)`, trivial, replaced by
   `n` everywhere. The comparison becomes `t.1 = i.1 < n`.
6. In `exit`, `return i` reads `i` through the single predecessor `head`: `i.1`.

**Check.** One phi survives, exactly where `i` has two reaching definitions, and none for `n`,
which never changes. This is the same SSA that Cytron's algorithm builds, obtained without
dominators.
:::

## Sparse conditional constant propagation

Now the payoff. **Constant propagation** discovers names whose value is the same constant on every
execution. On SSA it is a sparse analysis: each name gets a value in the three-level lattice

$$\top \;(\text{no information yet}) \quad\sqsupset\quad c \;(\text{the constant } c) \quad\sqsupset\quad \bot \;(\text{not a constant}),$$

and the **meet** $\sqcap$ of two values is the greatest value below both: $\top \sqcap v = v$,
$c \sqcap c = c$, and $c \sqcap d = \bot$ when $c \ne d$. Lesson 2 develops this lattice theory
properly; here you only need that values move *down* (from $\top$ to a constant to $\bot$) and never
back up, which is why the algorithm terminates.

Wegman and Zadeck's **sparse conditional constant propagation** (**SCCP**, 1991) adds one idea:
it also tracks which CFG edges are **executable**, and it is optimistic about both at once.

* Initially every name is $\top$ and only the entry block is reachable.
* A phi is the meet of its operands **on executable incoming edges only**. An operand arriving
  along an edge that has never been taken is ignored.
* A conditional branch on a constant marks only *one* outgoing edge executable; on $\bot$, both;
  on $\top$, neither yet.
* Two worklists drive it: newly executable **CFG edges**, and **SSA edges** (uses of a name whose
  value just changed).

Why does this matter? Consider this program:

```c
x = 1; i = 0;
while (i < n) {
    if (x != 1) x = 2;      // can this ever run?
    i = i + 1;
}
return x * 10;
```

Ordinary constant propagation assumes every branch can be taken. Then `x` at the join is
`phi(x_header, 2)`, which is $\bot$ because the header value is 1, so the loop header's `x` is $\bot$
too and nothing is constant. Unreachable-code elimination cannot help either: it would need to know
that `x != 1` is false, which needs constant propagation first. Each analysis waits for the other.
SCCP solves both problems simultaneously: it never marks the `then` edge executable, so the `2`
never enters the phi, so `x` stays 1, so the condition stays false. The two facts support each
other, and both are true.

```python run
# The SSA that SSABuilder produces for the program above, written out as data.
blocks = {
    "entry": {"phis": [], "code": [], "term": ("jump", "head1")},
    "head1": {"phis": ["i.1", "x.1"], "code": [("t.1", "<", "i.1", "n")],
              "term": ("br", "t.1", "body2", "exit3")},
    "body2": {"phis": [], "code": [("t.2", "!=", "x.1", 1)], "term": ("br", "t.2", "then4", "join5")},
    "exit3": {"phis": [], "code": [("t.3", "*", "x.1", 10)], "term": ("ret", "t.3")},
    "then4": {"phis": [], "code": [], "term": ("jump", "join5")},
    "join5": {"phis": ["x.2"], "code": [("i.2", "+", "i.1", 1)], "term": ("jump", "head1")},
}
phis = {"i.1": {"entry": 0, "join5": "i.2"}, "x.1": {"entry": 1, "join5": "x.2"},
        "x.2": {"body2": "x.1", "then4": 2}}
params = {"n"}
OPS = {"+": lambda a, b: a + b, "*": lambda a, b: a * b,
       "<": lambda a, b: int(a < b), "!=": lambda a, b: int(a != b)}
TOP, BOT = "TOP", "BOT"                    # "no value seen yet" and "not a constant"

def meet(a, b):
    if a == TOP: return b
    if b == TOP: return a
    return a if a == b else BOT

def sccp(blocks, phis, params, optimistic_edges=True):
    """Sparse conditional constant propagation (Wegman and Zadeck, 1991).
    optimistic_edges=False treats every edge as executable: plain constant propagation."""
    value = {}
    users = {}                             # SSA name -> blocks whose phis/code/branch read it
    for label, b in blocks.items():
        used = [v for p in b["phis"] for v in phis[p].values()]
        used += [v for ins in b["code"] for v in ins[2:]]
        if b["term"][0] in ("br", "ret"): used.append(b["term"][1])
        for v in used:
            if isinstance(v, str): users.setdefault(v, set()).add(label)
    def get(v):
        if isinstance(v, int): return v
        return BOT if v in params else value.get(v, TOP)
    executable, reached = set(), set()
    cfg_work, ssa_work = [(None, "entry")], []

    def update(name, new):
        if value.get(name, TOP) != new:    # values only ever move down: TOP -> c -> BOT
            value[name] = new
            ssa_work.extend(users.get(name, ()))

    def visit(label):
        b = blocks[label]
        for p in b["phis"]:                # meet over the EXECUTABLE incoming edges only
            new = TOP
            for pred, v in phis[p].items():
                if (pred, label) in executable or not optimistic_edges:
                    new = meet(new, get(v))
            update(p, new)
        for d, op, x, y in b["code"]:
            a, c = get(x), get(y)
            update(d, BOT if BOT in (a, c) else TOP if TOP in (a, c) else OPS[op](a, c))
        t = b["term"]
        if t[0] == "jump":
            cfg_work.append((label, t[1]))
        elif t[0] == "br":
            c = get(t[1])
            if c == BOT or not optimistic_edges:
                cfg_work.extend([(label, t[2]), (label, t[3])])
            elif c != TOP:                 # a known condition: only one edge can be taken
                cfg_work.append((label, t[2] if c else t[3]))

    while cfg_work or ssa_work:
        if cfg_work:
            edge = cfg_work.pop()
            if edge not in executable:
                executable.add(edge); reached.add(edge[1]); visit(edge[1])
        else:
            label = ssa_work.pop()
            if label in reached: visit(label)
    return value, reached

for optimistic in (False, True):
    value, reached = sccp(blocks, phis, params, optimistic)
    consts = {k: v for k, v in sorted(value.items()) if v not in (TOP, BOT)}
    print("SCCP:          " if optimistic else "all edges live:", consts)
    print("   never executed:", sorted(set(blocks) - reached))
```

The optimistic run proves that `x` is 1 throughout, that the function returns 10, and that `then4`
is dead. This is not a matter of iterating longer: running constant propagation and unreachable-code
elimination one after the other, as many times as you like, finds nothing here. SCCP's result is
a **simultaneous** fixed point that is strictly better. Cliff Click and Keith Cooper later showed
that many analyses can be combined this way ("Combining Analyses, Combining Optimizations", 1995),
which is the theoretical basis of the "sea of nodes" IR used in the HotSpot server
compiler and in V8's TurboFan.

:::example SCCP by hand
**Problem.** Run SCCP on the program above and show the order in which facts are discovered.

**Plan.** Track the value of each SSA name and the set of executable edges; process the CFG
worklist first.

**Solution.**

1. Edge `(start, entry)` is executable; `entry` jumps to `head1`, so `(entry, head1)` becomes
   executable.
2. Visit `head1`. `i.1 = meet(0, ⊤) = 0` (the edge from `join5` is not executable, so `i.2` is
   ignored); `x.1 = meet(1) = 1`. Then `t.1 = 0 < n = ⊥`, because `n` is a parameter. The branch
   on $\bot$ marks both `(head1, body2)` and `(head1, exit3)` executable.
3. Visit `body2`: `t.2 = x.1 != 1 = 1 != 1 = 0`. The branch on the constant 0 marks only
   `(body2, join5)` executable. `then4` stays unreachable.
4. Visit `join5`: `x.2 = meet over executable edges = meet(x.1) = 1` (the operand `2` arrives from
   `then4`, whose edge is not executable). `i.2 = i.1 + 1 = 1`. The edge `(join5, head1)` becomes
   executable.
5. Revisit `head1`: `i.1 = meet(0, i.2 = 1) = ⊥`, while `x.1 = meet(1, x.2 = 1) = 1` stays put.
   `i.1` changed, so its users are revisited: `i.2` becomes $\bot$. Nothing else changes.
6. `exit3`: `t.3 = x.1 * 10 = 10`.

**Check.** The fixed point has `x.1 = x.2 = 1`, `t.3 = 10`, `i.1` and `i.2` non-constant, and
`then4` unreachable, matching the program run above. Any concrete execution agrees: `x` is never
changed, because `x != 1` is always false.
:::

After the analysis, the transformation is mechanical: replace each constant name by its value,
turn each branch on a constant into a jump, delete unreachable blocks (and the phi operands that
came from them), and let dead-code elimination remove the definitions that are no longer used.
LLVM's `sccp` and `ipsccp` passes do exactly this, the latter across function boundaries.

## Getting out of SSA

Machines have no phis, so eventually SSA must be destroyed. pl-390 replaced each
`x = phi(P1: a, P2: b)` by copies `x = a` at the end of `P1` and `x = b` at the end of `P2`. That
is correct for SSA straight out of construction, where each phi's operands are versions of one
original variable that are never alive at the same time. Such SSA is called **conventional SSA**
(**CSSA**). Optimisation destroys this property. Once copy propagation or value numbering has
replaced names by other names, two versions of the "same" variable can be alive at once, the SSA is
**transformed**, and naive copy insertion becomes wrong. Briggs, Cooper, Harvey and Simpson
("Practical Improvements to the Construction and Destruction of Static Single Assignment Form",
1998) named the two classic failures.

**The lost-copy problem.** Start with `x = 1; do { y = x; x = x + 1; } while (x < 10); return y;`.
In SSA, `y` is a copy of the phi `x2`; copy propagation removes `y` and returns `x2` directly. Now
`x2` is used *after* the loop, while `x3` (its next value) is also alive. Naive destruction puts
`x2 = x3` at the end of the loop block, before the branch, and the exit then sees the *new* value.

```python run
# SSA after copy propagation: x2 = phi(entry: 1, loop: x3) -- the copy "x3 -> x2" was propagated away
ssa_cfg = {
    "entry": {"phis": [], "code": [], "term": ("jump", "loop")},
    "loop":  {"phis": [("x2", {"entry": 1, "loop": "x3"})],
              "code": [("x3", "+", "x2", 1), ("c", "<", "x3", 10)],
              "term": ("br", "c", "loop", "exit")},
    "exit":  {"phis": [], "code": [], "term": ("ret", "x2")},
}
OPS = {"+": lambda a, b: a + b, "<": lambda a, b: int(a < b)}

def succs(t): return [] if t[0] == "ret" else ([t[1]] if t[0] == "jump" else [t[2], t[3]])

def run(cfg):
    env, block, prev = {}, "entry", None
    val = lambda v: v if isinstance(v, int) else env[v]
    while True:
        b = cfg[block]
        env.update({d: val(ops[prev]) for d, ops in b["phis"]})      # parallel, on entry
        for ins in b["code"]:
            if ins[1] == "copy": env[ins[0]] = val(ins[2])
            else: env[ins[0]] = OPS[ins[1]](val(ins[2]), val(ins[3]))
        t = b["term"]
        if t[0] == "ret": return val(t[1])
        prev, block = block, (t[1] if t[0] == "jump" else (t[2] if val(t[1]) else t[3]))

def out_of_ssa(cfg, split_critical):
    cfg = {l: {"phis": [], "code": list(b["code"]), "term": b["term"]} for l, b in cfg.items()}
    preds = {l: [p for p in cfg if l in succs(cfg[p]["term"])] for l in cfg}
    for label, b in ssa_cfg.items():
        for dst, ops in b["phis"]:
            for pred, v in ops.items():
                where = pred
                if split_critical and len(succs(cfg[pred]["term"])) > 1 and len(preds[label]) > 1:
                    where = f"{pred}_to_{label}"                         # a new block on the edge
                    if where not in cfg:
                        cfg[where] = {"phis": [], "code": [], "term": ("jump", label)}
                        t = cfg[pred]["term"]
                        cfg[pred]["term"] = tuple(where if x == label else x for x in t)
                cfg[where]["code"].append((dst, "copy", v))         # copy at the end of the block
    return cfg

print("SSA semantics:        ", run(ssa_cfg))
print("naive copies:         ", run(out_of_ssa(ssa_cfg, split_critical=False)))
print("critical edges split: ", run(out_of_ssa(ssa_cfg, split_critical=True)))
```

The edge from `loop` to itself is a **critical edge**: its source has several successors and its
target has several predecessors. A copy placed at the end of the source runs on *every* way out,
including the exit. Splitting the edge gives the copy a block of its own that runs only on the back
edge, which repairs the program.

**The swap problem.** After copy propagation, `a = phi(..., L: b)` and `b = phi(..., L: a)` in the
same block mean "swap `a` and `b` on the back edge". The phis read their operands in parallel, so
the copies `a = b; b = a` in sequence are wrong: the second reads the already overwritten `a`. The
copies of one edge form a **parallel copy**, which must be **sequentialised**: emit copies whose
destination nobody still needs, and break each remaining cycle with a temporary (you wrote this in
pl-390's exercise "Sequentialise parallel copies").

Modern compilers combine the two cures. They first make the SSA conventional by inserting parallel
copies around every phi (Sreedhar, Ju, Gillies and Santhanam, "Translating Out of Static Single
Assignment Form", 1999), then **coalesce** away all copies whose source and destination do not
interfere, using liveness and the dominance property to test interference quickly (Boissinot and
colleagues, "Revisiting Out-of-SSA Translation for Correctness, Code Quality, and Efficiency",
2009). LLVM's machine-level `PHIElimination` pass inserts copies and splits critical edges where
needed, and its register coalescer then removes most of the copies.

## SSA in real compilers

**Clang does not build SSA for local variables.** It emits every local as a stack slot (`alloca`)
with loads and stores, which is trivially correct. The `mem2reg` pass (or the more general
scalar-replacement-of-aggregates pass, `sroa`) then promotes slots whose address never escapes into
SSA values, placing phis with the dominance-frontier method. Here is a function before and after,
in LLVM's textual IR (lesson 6 covers its syntax).

```llvm
; int f(int c) { int x = 1; if (c) x = 2; return x; }   -O0 (simplified), then after mem2reg
define i32 @f(i32 %c) {                       define i32 @f(i32 %c) {
entry:                                        entry:
  %x = alloca i32                               %tobool = icmp ne i32 %c, 0
  store i32 1, ptr %x                           br i1 %tobool, label %then, label %end
  %tobool = icmp ne i32 %c, 0                 then:
  br i1 %tobool, label %then, label %end        br label %end
then:                                         end:
  store i32 2, ptr %x                           %x.0 = phi i32 [ 2, %then ], [ 1, %entry ]
  br label %end                                 ret i32 %x.0
end:                                          }
  %v = load i32, ptr %x
  ret i32 %v
}
```

**Block arguments instead of phis.** MLIR, Swift's SIL and Cranelift replace phis with
**block parameters**: a block declares parameters, and each branch passes arguments, as in
`br ^end(%v : i32)`. This is the same information arranged like a function call, and it makes the
"phi operands are used at the end of the predecessor" rule explicit. Andrew Appel's note "SSA is
Functional Programming" (1998) makes the connection precise: each block is a local function, each
jump a tail call.

**SSA for memory and for predicates.** Plain SSA covers registers, not memory. **Memory SSA**
(lesson 4) numbers versions of memory itself, so that loads and stores get sparse def-use chains
too. Extensions such as **e-SSA** and **SSI** (static single information) add new names after
branches, so that after `if (x < 10)` the `x` in each arm has its own name, carrying the fact
learned from the test; LLVM's `PredicateInfo` analysis does this for SCCP and value numbering.

:::warning Common mistakes
- **Forgetting to write the phi before recursing.** In `read_recursive`, the new phi must be
  recorded as `x`'s value in B *before* reading the predecessors; otherwise a loop leads back to B,
  creates another phi, and recurses forever.
- **Sealing too early.** Seal a block only once *all* its predecessors exist. Sealing a loop header
  before its back edge is added silently drops the back-edge operand, and the loop sees the
  initial value forever.
- **Treating a phi as sequential code.** All phis of a block read their operands at once, on entry.
  Evaluating them one after another (or inserting their copies in sequence) breaks swaps and
  rotations.
- **Meeting over all edges in SCCP.** Including operands from non-executable edges turns SCCP into
  plain constant propagation and throws away its extra power.
- **Placing copies at the end of a block with several successors.** If the phi's block also has
  several predecessors, the edge is critical and must be split first (the lost-copy problem).
- **Assuming SSA is still conventional after optimisation.** Copy propagation and value numbering
  make versions of a variable overlap; out-of-SSA translation must check interference, not assume
  its absence.
:::

:::quiz Quick check
- q: "In Braun's construction, what happens when a variable is read in a block that is not yet sealed?"
  options: ["The read fails, because the value is not yet known", "An incomplete phi is created and its operands are filled in when the block is sealed", "The algorithm reads the value from the dominator", "The block is sealed immediately"]
  answer: B
  solution: |
    1. An unsealed block may still gain predecessors (a loop's back edge), so its predecessors cannot be asked yet.
    2. The algorithm creates a placeholder phi, records it as the variable's value in that block, and remembers it as incomplete.
    3. Sealing the block later adds the operands, and the phi may then turn out to be trivial: **B**.
    4. A is wrong: the placeholder is the value. C is wrong: Braun's method never builds a dominator tree. D is wrong: sealing early would lose the back edge.
- q: "A phi is `x.4 = phi(B1: x.2, B2: x.4, B3: x.2)`. What should trivial-phi removal do?"
  options: ["Keep it: it has three operands", "Replace every use of `x.4` by `x.2` and delete the phi", "Replace it by `undef`", "Keep it: it refers to itself, so it is a loop"]
  answer: B
  solution: |
    1. Ignore operands that are the phi itself (`x.4`): a loop that does not change `x` feeds the phi back to itself.
    2. The remaining operands are all `x.2`, so the phi can only ever equal `x.2`.
    3. So all uses are rewritten to `x.2` and the phi is deleted: **B**.
    4. `undef` (C) is only for a phi with no operands other than itself (a variable read but never assigned). A and D miss the point of triviality.
- q: "Why can SCCP prove facts that constant propagation followed by unreachable-code elimination (repeated any number of times) cannot? Select all that apply."
  type: multi
  options: ["It ignores phi operands arriving on edges not yet known to be executable", "It assumes optimistically that code is unreachable until shown reachable", "It uses a lattice with infinitely many levels", "It computes both facts at once, so each can support the other"]
  answer: [A, B, D]
  solution: |
    1. A: phi operands from unexecuted edges do not lower the phi's value, so a value assigned only in dead code never spoils the constant.
    2. B: reachability starts optimistic (only the entry), and grows only when a branch's condition allows it.
    3. D: the constant makes a branch one-way, and the one-way branch keeps the value constant. Separate passes are each pessimistic about what the other has not proved yet.
    4. C is wrong: the lattice has three levels (top, constants, bottom); its height is what guarantees termination.
- q: "When is the edge from block P to block S critical?"
  options: ["When P is a loop header", "When P has several successors and S has several predecessors", "When S has a phi", "When the edge is a back edge"]
  answer: B
  solution: |
    1. A critical edge goes from a block with more than one successor to a block with more than one predecessor.
    2. Code cannot be placed "on" such an edge without a new block: at the end of P it would run on P's other edges too; at the start of S it would run on S's other incoming edges.
    3. So the answer is **B**. Back edges (D) and loop headers (A) are often involved, but neither is the definition; a phi (C) is why we care, not what makes it critical.
:::

## Exercises

:::exercise [easy] Is it single assignment?
Write `multiply_assigned(params, code)` that returns the sorted list of names assigned more than
once. `code` is a list of instructions `(dest, op, *operands)`; parameters count as assigned once
at entry. A phi is written `(dest, "phi", {pred: value, ...})`.

```python starter
def multiply_assigned(params, code):
    # your code here
    pass
```

```python tests
assert multiply_assigned(["n"], [("x", "+", "n", 1), ("y", "*", "x", 2)]) == []
assert multiply_assigned(["n"], [("x", "+", "n", 1), ("x", "*", "x", 2)]) == ["x"]
assert multiply_assigned(["n"], [("n", "+", "n", 1)]) == ["n"], "a parameter counts as assigned"
assert multiply_assigned([], [("a", "phi", {"B1": 1, "B2": 2}), ("a", "+", 1, 1),
                              ("b", "+", 1, 1), ("b", "+", 2, 2), ("c", "+", 1, 1)]) == ["a", "b"]
```

:::solution
```python
from collections import Counter

def multiply_assigned(params, code):
    count = Counter(params)
    for ins in code:
        count[ins[0]] += 1
    return sorted(name for name, k in count.items() if k > 1)
```
Single assignment is a property of the program *text*: we count assignment sites, not executions.
A loop that runs `x.2 = x.1 + 1` a hundred times is still in SSA form, because the instruction
appears once. Parameters are definitions too, which is why assigning to `n` breaks the property.
:::
:::

:::exercise [easy] Trivial phis
Write `trivial_value(phi, operands)`. `phi` is the phi's own name and `operands` the list of its
operand values. Ignoring operands equal to `phi`, if no operand remains return `"undef"`; if all
remaining operands are equal, return that value; otherwise return `None` (the phi is needed).

```python starter
def trivial_value(phi, operands):
    # your code here
    pass
```

```python tests
assert trivial_value("x.3", ["x.1", "x.1"]) == "x.1"
assert trivial_value("x.3", ["x.1", "x.3", "x.1"]) == "x.1", "ignore self-references"
assert trivial_value("x.3", ["x.1", "x.2"]) is None
assert trivial_value("x.3", ["x.3"]) == "undef"
assert trivial_value("x.3", [5, 5, "x.3"]) == 5
assert trivial_value("x.3", [0, "x.3", 1]) is None
```

:::solution
```python
def trivial_value(phi, operands):
    same = None
    for op in operands:
        if op == phi or op == same:
            continue
        if same is not None:
            return None          # two distinct values: the phi is a real merge
        same = op
    return "undef" if same is None else same
```
A self-reference means "the value I had on the previous iteration", which for a phi that merges
only itself and `v` can only ever be `v`. A phi with nothing but self-references belongs to a
variable read before any assignment, so its value is undefined. This is `try_remove_trivial`
without the rewriting.
:::
:::

:::exercise [medium] Dead-code elimination with def-use counts
SSA makes dead-code elimination sparse. Write `dce(code, effects)`, where `code` is a list of
`(dest, op, *operands)` (operands are names or integers; a phi's operands are a dict as above) and
`effects` is a set of operations that must be kept even if their result is unused (such as
`"call"`, `"store"`, `"ret"`). Return the instructions that survive, in their original order.
An instruction survives if it has an effect, or if its result is used by a surviving instruction.

```python starter
def dce(code, effects):
    # your code here
    pass
```

```python tests
code = [("a", "+", "p", 1), ("b", "*", "a", 2), ("c", "+", "b", "b"),
        ("d", "-", "a", 1), ("r", "ret", "d")]
assert dce(code, {"ret"}) == [("a", "+", "p", 1), ("d", "-", "a", 1), ("r", "ret", "d")]
loop = [("i1", "phi", {"entry": 0, "body": "i2"}), ("i2", "+", "i1", 1),
        ("s", "call", "print", 5), ("r", "ret", 0)]
assert dce(loop, {"ret", "call"}) == [("s", "call", "print", 5), ("r", "ret", 0)], \
    "a cycle of phi and add that nothing else uses is dead"
assert dce([("x", "store", "p", 1)], {"store"}) == [("x", "store", "p", 1)]
```

:::hint
Do it the "mark" way rather than deleting repeatedly: start with the instructions that have
effects as live, put their operands on a worklist, and mark each definition reached. Build a map
`defined_by[name] -> index` first. Phi operands are the values of the dict.
:::

:::solution
```python
def dce(code, effects):
    defined_by = {ins[0]: k for k, ins in enumerate(code)}
    def operands(ins):
        ops = []
        for x in ins[2:]:
            ops += list(x.values()) if isinstance(x, dict) else [x]
        return [x for x in ops if isinstance(x, str)]
    live = {k for k, ins in enumerate(code) if ins[1] in effects}
    work = list(live)
    while work:
        k = work.pop()
        for name in operands(code[k]):
            j = defined_by.get(name)
            if j is not None and j not in live:
                live.add(j)
                work.append(j)
    return [ins for k, ins in enumerate(code) if k in live]
```
This "mark live from the roots" formulation is better than "delete instructions with zero uses and
repeat": it also removes **dead cycles**, such as an induction variable `i1 = phi(0, i2)`,
`i2 = i1 + 1` whose value nobody reads. Each of the two is used by the other, so neither ever has a
zero use count, yet both are dead. Because each use points at exactly one definition, the walk
touches each operand once: linear time. LLVM's aggressive dead-code elimination (`adce`) works this
way.
:::
:::

:::exercise [medium] The SCCP phi rule
Write `meet(a, b)` for the lattice with `"TOP"`, integers and `"BOT"`, and
`eval_phi(block, operands, values, executable)`: `operands` maps each predecessor to a value (an
integer or a name), `values` maps names to lattice values (a name missing from `values` is `"TOP"`),
and `executable` is a set of `(pred, block)` edges. Return the meet over executable edges only.

```python starter
def meet(a, b):
    # your code here
    pass

def eval_phi(block, operands, values, executable):
    # your code here
    pass
```

```python tests
assert meet("TOP", 3) == 3 and meet(3, "TOP") == 3
assert meet(3, 3) == 3 and meet(3, 4) == "BOT" and meet("BOT", "TOP") == "BOT"
ops = {"entry": 1, "latch": "x2", "dead": 2}
assert eval_phi("H", ops, {"x2": 1}, {("entry", "H"), ("latch", "H")}) == 1, \
    "the operand from the dead edge is ignored"
assert eval_phi("H", ops, {"x2": 1}, {("entry", "H"), ("dead", "H")}) == "BOT"
assert eval_phi("H", ops, {}, {("entry", "H"), ("latch", "H")}) == 1, "x2 is still TOP"
assert eval_phi("H", ops, {}, set()) == "TOP", "nothing reaches H yet"
```

:::hint
`meet` has three cases: either side `"TOP"` returns the other; equal values return that value;
anything else is `"BOT"`. For `eval_phi`, start from `"TOP"` and meet in the value of each operand
whose edge `(pred, block)` is executable.
:::

:::solution
```python
def meet(a, b):
    if a == "TOP":
        return b
    if b == "TOP":
        return a
    return a if a == b else "BOT"

def eval_phi(block, operands, values, executable):
    result = "TOP"
    for pred, v in operands.items():
        if (pred, block) in executable:
            result = meet(result, v if isinstance(v, int) else values.get(v, "TOP"))
    return result
```
`"TOP"` is the identity of `meet`, which is why it is the right starting value, and why a phi in a
block that nothing reaches stays `"TOP"`. Being optimistic in two directions (values start at the
top, edges start unexecuted) is what lets SCCP prove a value constant when the only contradicting
assignment sits in code that can never run.
:::
:::

:::exercise [hard] Split critical edges
Write `split_critical_edges(succ)`. `succ` maps each block to its list of successors. Return a new
successor map in which every critical edge `A -> B` is replaced by `A -> A_B -> B`, where `A_B` is
a new block whose only successor is `B`. Keep the order of each block's successor list (replace
`B` by `A_B` in place). Do not modify the input.

```python starter
def split_critical_edges(succ):
    # your code here
    pass
```

```python tests
g = {"entry": ["loop"], "loop": ["loop", "exit"], "exit": []}
assert split_critical_edges(g) == {"entry": ["loop"], "loop": ["loop_loop", "exit"],
                                   "exit": [], "loop_loop": ["loop"]}
assert g == {"entry": ["loop"], "loop": ["loop", "exit"], "exit": []}, "input unchanged"
d = {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}
assert split_critical_edges(d) == d, "a diamond has no critical edges"
h = {"A": ["B", "C"], "B": ["C"], "C": []}
out = split_critical_edges(h)
assert out["A"] == ["B", "A_C"] and out["A_C"] == ["C"] and out["B"] == ["C"]
def critical(s):
    preds = {}
    for a, bs in s.items():
        for b in bs: preds.setdefault(b, []).append(a)
    return [(a, b) for a, bs in s.items() for b in bs if len(bs) > 1 and len(preds[b]) > 1]
assert critical(out) == [] and critical(split_critical_edges(g)) == []
```

:::hint
Count predecessors first, from the *original* graph. An edge `A -> B` is critical when
`len(succ[A]) > 1` and `B` has more than one predecessor.
:::

:::solution
```python
def split_critical_edges(succ):
    npreds = {b: 0 for b in succ}
    for a, bs in succ.items():
        for b in bs:
            npreds[b] += 1
    out = {a: list(bs) for a, bs in succ.items()}
    for a, bs in succ.items():
        if len(bs) < 2:
            continue
        for k, b in enumerate(bs):
            if npreds[b] > 1:
                new = f"{a}_{b}"
                out[a][k] = new
                out[new] = [b]
    return out
```
The new block has one predecessor and one successor, so neither condition can hold for edges into
or out of it, and the target's predecessor count does not change (it swaps `A` for `A_B`). That
is why one pass over the original edges suffices. In a real compiler you would also rewrite the
phis of `B`, renaming the incoming block `A` to `A_B`; and the self-loop of the first test is the
lost-copy example from the lesson.
:::
:::

:::exercise [hard] Pruned phi placement
Write `place_phis(df, defsites, live_in)`. `df` maps each block to its dominance frontier (a set),
`defsites` maps each variable to the set of blocks that assign it, and `live_in` maps each block to
the set of variables live on entry to it. Compute, for each variable, the **iterated dominance
frontier** of its definition sites (a block that receives a phi becomes a definition site too),
then keep only the blocks where the variable is live on entry. Return a dict from each variable to
its set of phi blocks, omitting variables with none.

```python starter
def place_phis(df, defsites, live_in):
    # your code here
    pass
```

```python tests
#   entry -> A, B ; A -> J ; B -> J ; J -> H ; H -> body, exit ; body -> H
df = {"entry": set(), "A": {"J"}, "B": {"J"}, "J": set(), "H": {"H"}, "body": {"H"}, "exit": set()}
defsites = {"x": {"entry", "A"}, "y": {"A", "B"}, "i": {"entry", "body"}, "t": {"body"}}
live_in = {"entry": set(), "A": set(), "B": set(), "J": {"x", "i"}, "H": {"x", "i"},
           "body": {"x", "i"}, "exit": {"x"}}
got = place_phis(df, defsites, live_in)
assert got.get("x") == {"J"}, got
assert "y" not in got, "y is dead at J, so its phi is pruned"
assert got.get("i") == {"H"}, got
assert "t" not in got, "t is defined in body; its frontier H does not have it live"
chain = {"a": {"b"}, "b": {"c"}, "c": set()}
assert place_phis(chain, {"v": {"a"}}, {"a": set(), "b": set(), "c": {"v"}}) == {"v": {"c"}}, \
    "the frontier must be iterated: c is reached through b's phi"
```

:::hint
For each variable, run a worklist starting from its definition sites. For each block `d` taken
from the worklist and each `f` in `df[d]` not yet given a phi, record `f` and push it (the phi is a
new definition). Filter by `live_in` at the end, not during the iteration.
:::

:::solution
```python
def place_phis(df, defsites, live_in):
    result = {}
    for var, sites in defsites.items():
        has_phi, work = set(), list(sites)
        while work:
            d = work.pop()
            for f in df[d]:
                if f not in has_phi:
                    has_phi.add(f)
                    work.append(f)
        keep = {b for b in has_phi if var in live_in[b]}
        if keep:
            result[var] = keep
    return result
```
This is Cytron's placement with a liveness filter, which gives pruned SSA. Filtering at the end is
the safe choice: a phi that would be dead still marks a point where versions meet, and stopping
the iteration there could miss a later block where the variable *is* live. In the chain test, `v`'s
only definition is in `a`, its frontier is `b` (where `v` is dead) and `b`'s frontier is `c`, where
`v` is live and the phi is kept. Compare Braun's algorithm, which never has to ask about liveness,
because it creates phis only when a variable is read.
:::
:::

:::summary
- SSA's value comes from three properties: **names are values**, **definitions dominate uses**
  (strict SSA), and **def-use chains are sparse** ($O(n)$ links), which make sparse analyses
  possible.
- **Minimal** SSA places phis at iterated dominance frontiers; **pruned** SSA also drops phis whose
  variable is dead.
- **Braun's construction** builds SSA during lowering: `read` asks predecessors recursively,
  **unsealed** blocks get **incomplete phis**, and **trivial phis** are removed; it gives minimal SSA
  for reducible CFGs without computing dominators.
- **SCCP** is optimistic about values *and* reachability at once, so it proves constants that
  constant propagation plus unreachable-code elimination cannot.
- Leaving optimised SSA needs **critical-edge splitting** (the **lost-copy problem**) and
  **sequentialised parallel copies** (the **swap problem**); production compilers convert to
  conventional SSA and then **coalesce** copies.
- In practice: Clang relies on `alloca` plus `mem2reg`; MLIR, Swift SIL and Cranelift use **block
  arguments** in place of phis.
:::
