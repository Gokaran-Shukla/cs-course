---
title: "Alias and pointer analysis"
minutes: 105
objectives:
  - "Explain may-alias, must-alias and no-alias answers, and which optimisations need each"
  - "Formulate pointer assignments as constraints and solve them with Andersen's inclusion-based analysis"
  - "Implement Steensgaard's unification-based analysis with union-find, and compare its cost and precision with Andersen's"
  - "Describe flow, context and field sensitivity, type-based alias analysis and the restrict and noalias rules"
  - "Use alias information to eliminate redundant loads and forward stores, and read Memory SSA"
---

Here is a C function that every compiler writer has stared at:

```c
int f(int *a, int *b) {
    *a = 1;
    *b = 2;
    return *a;      // is this 1?
}
```

If `a` and `b` point to different integers, `f` returns 1 and the final load can be deleted. If the
caller passes the same pointer twice, it returns 2. The compiler cannot tell from the function
alone, so it must load `*a` again. Multiply that by every load in every loop, and you see why
Fortran, whose rules forbid the two arguments of a procedure from overlapping when one is written,
beat C on numerical code for decades, and why C99 added the `restrict` keyword. Nearly every
optimisation that touches memory, from moving a load out of a loop to vectorising it, depends on
one question: **can these two memory accesses touch the same location?** This lesson is about
answering it.

## The alias question

Two expressions are **aliases** if they refer to the same memory location. An **alias analysis**
answers queries about pairs of memory accesses with one of:

* **no alias**: they never overlap, on any execution;
* **must alias**: they always refer to exactly the same location;
* **may alias**: anything else, including "the analysis does not know".

LLVM adds **partial alias** (they overlap, but do not start at the same address), useful for
accesses of different sizes. Like any sound analysis, an alias analysis may always say "may alias";
it is only ever wrong to say "no alias" when they can overlap, or "must alias" when they need not.

Different optimisations need different answers:

| Optimisation | Question it asks | Needs |
|---|---|---|
| Redundant load elimination | was this location overwritten since the last load? | no alias for each intervening store |
| Store-to-load forwarding | does this load read exactly what that store wrote? | must alias |
| Dead store elimination | is this store overwritten before being read? | must alias for the later store, no alias for loads between |
| Loop-invariant load hoisting | does any store in the loop touch this location? | no alias for every store in the loop |
| Vectorisation, reordering | do these accesses depend on each other? | no alias between the arrays |

Most alias analyses are built on **points-to analysis**, which computes, for each pointer variable,
a **points-to set**: the set of **abstract locations** it may hold the address of. An abstract
location is a named variable, or, for heap memory, an **allocation site** (every object created by
the `malloc` on line 12 is one abstract location). Then two pointers may alias if their points-to
sets intersect.

## Andersen's analysis: inclusion constraints

Lars Ole Andersen's thesis (1994) treats each pointer assignment as a **constraint** between
points-to sets. After normalising the program so that each statement has one of four forms (a
compiler introduces temporaries to get there), the constraints are:

| Statement | Constraint | Reading |
|---|---|---|
| `x = &y` | $y \in \mathit{pts}(x)$ | x may point to y |
| `x = y` | $\mathit{pts}(x) \supseteq \mathit{pts}(y)$ | whatever y points to, x may too |
| `x = *y` | $\forall v \in \mathit{pts}(y):\ \mathit{pts}(x) \supseteq \mathit{pts}(v)$ | x gets what y's targets hold |
| `*x = y` | $\forall v \in \mathit{pts}(x):\ \mathit{pts}(v) \supseteq \mathit{pts}(y)$ | x's targets get what y holds |

The analysis is **flow-insensitive**: it ignores the order of statements and computes one
points-to set per variable valid everywhere. It is a dataflow problem on the lattice of
points-to maps, and its least solution is computed with a worklist over a **constraint graph**:
an edge $y \to x$ means $\mathit{pts}(x) \supseteq \mathit{pts}(y)$. Copies give edges directly;
loads and stores are **complex constraints** that add new edges as points-to sets grow.

```python run
program = """
p = &a
q = &b
pp = &p
r = *pp
*pp = q
s = &c
u = &c
t = q
t = u
"""
def parse(text):
    """Each line is one of: x = &y | x = y | x = *y | *x = y."""
    out = []
    for line in text.strip().splitlines():
        lhs, rhs = [w.strip() for w in line.split("=")]
        if lhs.startswith("*"):   out.append(("store", lhs[1:], rhs))     # *x = y
        elif rhs.startswith("&"): out.append(("addr", lhs, rhs[1:]))      # x = &y
        elif rhs.startswith("*"): out.append(("load", lhs, rhs[1:]))      # x = *y
        else:                     out.append(("copy", lhs, rhs))          # x = y
    return out

def andersen(cons):
    """Inclusion-based points-to analysis (Andersen, 1994): pts(x) ⊇ pts(y) for x = y, and so on."""
    pts, succ = {}, {}                          # succ[y] = {x}: an edge y -> x means pts(x) ⊇ pts(y)
    loads, stores = {}, {}                      # y -> [x] for x = *y ;  x -> [y] for *x = y
    P = lambda v: pts.setdefault(v, set())
    for kind, x, y in cons:
        if kind == "addr":    P(x).add(y)
        elif kind == "copy":  succ.setdefault(y, set()).add(x)
        elif kind == "load":  loads.setdefault(y, []).append(x)
        elif kind == "store": stores.setdefault(x, []).append(y)
    work = [v for v in pts]
    while work:
        n = work.pop()
        for v in list(P(n)):                    # complex constraints add new copy edges
            for x in loads.get(n, ()):          # x = *n and n -> v:  pts(x) ⊇ pts(v)
                if x not in succ.setdefault(v, set()):
                    succ[v].add(x); work.append(v)
            for y in stores.get(n, ()):         # *n = y and n -> v:  pts(v) ⊇ pts(y)
                if v not in succ.setdefault(y, set()):
                    succ[y].add(v); work.append(y)
        for x in succ.get(n, ()):               # propagate along copy edges
            if not P(n) <= P(x):
                P(x).update(P(n)); work.append(x)
    return {v: s for v, s in pts.items() if s}

class Steensgaard:
    """Unification-based points-to analysis (Steensgaard, 1996): x = y merges what they point to."""
    def __init__(self):
        self.parent, self.pointee = {}, {}
    def find(self, v):
        self.parent.setdefault(v, v)
        while self.parent[v] != v:
            self.parent[v] = self.parent[self.parent[v]]          # path halving
            v = self.parent[v]
        return v
    def deref(self, v):                                         # the class that v points to
        r = self.find(v)
        if r not in self.pointee: self.pointee[r] = self.find(("obj", r))   # a fresh, empty class
        return self.find(self.pointee[r])
    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b: return
        pa, pb = self.pointee.pop(a, None), self.pointee.pop(b, None)
        self.parent[b] = a
        if pa is not None and pb is not None: self.pointee[a] = pa; self.union(pa, pb)
        elif pa is not None or pb is not None: self.pointee[a] = pa if pa is not None else pb
    def run(self, cons):
        for kind, x, y in cons:
            if kind == "addr":    self.union(self.deref(x), y)
            elif kind == "copy":  self.union(self.deref(x), self.deref(y))
            elif kind == "load":  self.union(self.deref(x), self.deref(self.deref(y)))
            elif kind == "store": self.union(self.deref(self.deref(x)), self.deref(y))
        variables = {v for c in cons for v in c[1:]}
        return {v: {w for w in variables if self.find(w) == self.deref(v)} for v in variables
                if any(self.find(w) == self.deref(v) for w in variables)}

cons = parse(program)
A, S = andersen(cons), Steensgaard().run(cons)
print(f"{'var':4s} {'Andersen':14s} Steensgaard")
for v in sorted(set(A) | set(S)):
    print(f"{v:4s} {str(sorted(A.get(v, []))):14s} {sorted(S.get(v, []))}")
```

Look at the Andersen column first; the Steensgaard column is the subject of the next section. The
store `*pp = q` is where the analysis earns its keep: `pp` points to `p`, so `p` may now also point
to whatever `q` points to, `b`. And `r = *pp` copies `p`'s set into `r`. Because the analysis is
flow-insensitive, `r` gets `b` too, although on the real execution `r` was read *before* the store.
That is the price of ignoring order.

In the worst case, Andersen's analysis takes $O(n^3)$ time for $n$ variables, and for decades it
was considered too slow for large programs. Engineering changed that: **cycle elimination** (all
variables on a cycle of copy edges have equal sets, so they can be merged), **lazy cycle detection**
and **hybrid cycle detection** (Hardekopf and Lin, "The Ant and the Grasshopper", 2007), and
compact set representations such as BDDs or sparse bit vectors made it practical for programs of
millions of lines.

:::example Andersen's analysis by hand
**Problem.** Solve the constraints for `p = &a; q = &b; pp = &p; r = *pp; *pp = q` (the first five
lines of the program above).

**Plan.** Start from the address-of constraints, then repeatedly apply the copy, load and store
rules until nothing changes.

**Solution.**

1. Address-of: $\mathit{pts}(p) = \{a\}$, $\mathit{pts}(q) = \{b\}$, $\mathit{pts}(pp) = \{p\}$.
2. `r = *pp`: $pp$ points to $p$, so add the edge $p \to r$: $\mathit{pts}(r) \supseteq
   \mathit{pts}(p) = \{a\}$.
3. `*pp = q`: $pp$ points to $p$, so add the edge $q \to p$: $\mathit{pts}(p) \supseteq \{b\}$,
   giving $\{a, b\}$.
4. The edge $p \to r$ propagates the new element: $\mathit{pts}(r) = \{a, b\}$.
5. Nothing else changes: the sets of $pp$ did not grow, so no new edges appear.

**Check.** The program output agrees. On a real run, `r` holds `&a` only, so the analysis is
imprecise (flow-insensitivity), but sound: `b` is a possible target in *some* ordering of the
statements, and nothing that can happen is missing.
:::

## Steensgaard's analysis: unification

Bjarne Steensgaard (1996) traded precision for speed. Instead of inclusion, every assignment
`x = y` makes the targets of `x` and `y` **equal**: their abstract locations are **unified** into
one equivalence class. Each class has at most one "points-to" class, so the whole points-to graph
has out-degree one. Unification is implemented with **union-find**: `find` returns a class's
representative, `union` merges two classes and, recursively, the classes they point to.

The result is computed in a single pass over the statements, in almost linear time
$O(n\,\alpha(n))$, where $\alpha$ is the inverse Ackermann function from union-find, which is at
most 4 for any input that fits in our universe. The price is visible in the output above: because
`t = q` and `t = u` unify the targets of `q` and `u`, Steensgaard concludes that `q`, `u`, `s` and
`t` may all point to `a`, `b` *and* `c`. Information flows "backwards" through unification: `t = u`
makes `q` look as if it might point to `c`, which is impossible.

:::example Unification by hand
**Problem.** Run Steensgaard's analysis on `q = &b; u = &c; t = q; t = u` and give the points-to
set of `q`.

**Plan.** Track the equivalence classes and the single target of each class.

**Solution.**

1. `q = &b`: the target class of `q` becomes `{b}`.
2. `u = &c`: the target class of `u` becomes `{c}`.
3. `t = q`: `t` has no target yet, so its target is unified with `q`'s: both point to `{b}`.
4. `t = u`: `t`'s target `{b}` and `u`'s target `{c}` are unified into `{b, c}`. Since `q` shares
   the class `{b}`, it now points to `{b, c}` as well.

**Check.** Andersen's analysis gives $\mathit{pts}(q) = \{b\}$: `t = u` adds to `t`'s set without
touching `q`'s. Unification is symmetric, so precision lost in one place spreads everywhere the
class is used. In exchange, the analysis ran in one pass, with no iteration.
:::

Between the two extremes sit **one-level flow** (Das, 2000), which uses inclusion at the top level
of pointers and unification below, and is nearly as precise as Andersen's on typical C at nearly
Steensgaard's cost.

## Sensitivity: flow, context, fields and the heap

Andersen's and Steensgaard's analyses, as presented, are **flow-insensitive** and
**context-insensitive**. Real analyses choose more precision where it pays.

* **Flow sensitivity** computes a points-to set per program point. It can then perform **strong
  updates**: after `*p = q` where `p` definitely points to exactly one concrete location, the old
  contents of that location are *replaced*, not merely added to. Flow-insensitive analysis can
  only do **weak updates**. Running a flow-insensitive analysis on SSA recovers much of the benefit
  for top-level pointers, since each SSA name has one definition.
* **Context sensitivity** distinguishes calls. A function `id(p) { return p; }` called as
  `x = id(&a)` and `y = id(&b)` gives `x` and `y` both $\{a, b\}$ without it. **Call-site
  sensitivity** (the last $k$ call sites, "$k$-CFA") or **object sensitivity** (the receiver
  object, used for Java) separate them.
* **Field sensitivity** treats `s.f` and `s.g` as different locations. Without it, `s.f = &a;
  s.g = &b; x = s.f` gives `x` the set $\{a, b\}$. C makes field sensitivity delicate, because
  casts and pointer arithmetic can reach any byte of a structure.
* **Heap abstraction**: one abstract object per allocation site merges every object allocated
  there, so an abstract heap object is a **summary** of many concrete ones. A summary object can
  never be the target of a strong update, and two pointers to the same summary object only *may*
  alias.

For Java, the declarative **Doop** framework expresses points-to analyses with these sensitivities
as Datalog rules and evaluates them with an optimised Datalog engine; for C and C++, the **SVF**
library implements Andersen-style and flow-sensitive analyses on LLVM IR.

## Rules of the language: types, restrict and noalias

Whole-program points-to analysis is expensive and often impossible (separate compilation, libraries,
function pointers). So compilers lean heavily on cheap facts and on **rules the language imposes**.

**Basic alias analysis.** LLVM's `BasicAA` answers most queries locally: distinct local variables
(`alloca`s) and distinct globals never alias; a fresh `malloc` result does not alias anything that
existed before; and two addresses with the same base and constant offsets alias exactly when the
byte ranges $[o_1, o_1 + s_1)$ and $[o_2, o_2 + s_2)$ overlap (an exercise below).

**Type-based alias analysis (TBAA).** C's **strict aliasing** rule says an object may be accessed
only through an lvalue of its own type (with qualifiers), a signed/unsigned variant, an aggregate
containing it, or a character type. So a store through an `int *` cannot change a `float`, and the
compiler may assume they do not alias. Clang records the access type of each load and store as
metadata, forming a tree rooted in "omnipotent char":

```llvm
store i32 1, ptr %p, !tbaa !1          ; an int access
%v = load float, ptr %q, !tbaa !5      ; a float access: cannot see the store above
...
!1 = !{!2, !2, i64 0}                  ; access tag: (base type, access type, offset)
!2 = !{!"int", !3, i64 0}
!3 = !{!"omnipotent char", !4, i64 0}  ; char may alias everything
!4 = !{!"Simple C/C++ TBAA"}
!5 = !{!6, !6, i64 0}
!6 = !{!"float", !3, i64 0}
```

Code that breaks strict aliasing, such as reading a `float`'s bits through an `int *`, has undefined
behaviour, and real programs that do it are miscompiled. That is why projects such as the Linux
kernel build with `-fno-strict-aliasing`, and why the safe way to reinterpret bits in C is
`memcpy`, which compilers turn into a single move.

**`restrict` and `noalias`.** In C, `void f(int *restrict a, int *restrict b)` promises that, while
`f` runs, an object accessed through `a` is not accessed through any pointer not derived from `a`.
Clang turns this into LLVM's `noalias` parameter attribute, and the opening example then returns 1
without reloading. Rust's type system provides the same guarantee for every `&mut T` (and for `&T`
pointing to data without interior mutability), so the Rust compiler emits `noalias` everywhere.
This exercised code paths that C programs rarely reached, exposed several long-standing
miscompilations in LLVM, and the Rust compiler had to switch the annotation off for years until
they were fixed.

## Putting alias information to work

Here is the payoff, in its simplest form: eliminate redundant loads in one basic block. Keep a table
of pointers whose current contents are known (from an earlier load or store). A load from a known
pointer becomes a copy; a store **kills** every table entry whose pointer may alias the stored-to
pointer, then records the stored value (**store-to-load forwarding**). The quality of the oracle
decides how much survives.

```python run
# points-to sets from the previous program, as each analysis computed them
ANDERSEN = {"p": {"a", "b"}, "q": {"b"}, "r": {"a", "b"}, "s": {"c"}, "t": {"b", "c"}, "u": {"c"}}
STEENS = {v: {"a", "b", "c"} for v in "pqrstu"}

def oracle(pts):
    def may_alias(x, y):
        if x == y: return True                       # same SSA pointer: same address
        if pts is None: return True                  # no analysis: anything may alias
        return bool(pts[x] & pts[y])
    return may_alias

block = [("load", "v1", "s"), ("store", "p", 1), ("load", "v2", "s"),
         ("store", "q", 9), ("load", "v3", "q"), ("store", "t", 2), ("load", "v4", "s"),
         ("load", "v5", "p")]

def eliminate_loads(block, may_alias):
    """Within one block: remember the value known to be in each pointer's cell; a store
    kills what it may overwrite. Redundant loads become copies."""
    known, out = {}, []                              # pointer -> value (a name or constant)
    for ins in block:
        if ins[0] == "load":
            _, dst, ptr = ins
            if ptr in known:
                out.append(("copy", dst, known[ptr]))         # load removed
            else:
                out.append(ins)
            known[ptr] = known.get(ptr, dst)
        else:
            _, ptr, val = ins
            known = {p: v for p, v in known.items() if not may_alias(p, ptr)}
            known[ptr] = val                                  # store-to-load forwarding
            out.append(ins)
    return out

for name, pts in [("no alias information", None), ("Steensgaard", STEENS), ("Andersen", ANDERSEN)]:
    out = eliminate_loads(block, oracle(pts))
    loads = sum(1 for i in out if i[0] == "load")
    print(f"{name:22s} loads left: {loads}   ", "; ".join(
        f"{i[1]}={i[2]}" if i[0] == "copy" else f"{i[1]}=*{i[2]}" if i[0] == "load"
        else f"*{i[1]}={i[2]}" for i in out))
```

With no information, or with Steensgaard's merged sets, the store through `p` might overwrite `*s`,
so `v2` must be reloaded. Andersen's sets show that `p` (pointing to `a` or `b`) and `s` (pointing
to `c`) are disjoint, so `v2` is just `v1`. In all three cases, `v3` is forwarded from the store
through the same pointer `q`, which needs only must-alias information, available trivially.

To do the same across a whole function, LLVM uses **Memory SSA**: it treats memory as one
variable, gives each store (and call) a new version (a `MemoryDef`), each load a `MemoryUse` of the
version it reads, and inserts `MemoryPhi`s at joins, exactly like SSA for registers. A load's
**clobbering** definition is found by walking up the chain of `MemoryDef`s, skipping those that
cannot alias it according to the alias analysis.

```llvm
define i32 @f(ptr noalias %a, ptr noalias %b) {
; 1 = MemoryDef(liveOnEntry)
  store i32 1, ptr %a
; 2 = MemoryDef(1)
  store i32 2, ptr %b
; MemoryUse(1)                  ; the walker skipped 2: %b cannot alias %a
  %v = load i32, ptr %a
  ret i32 %v                    ; so %v is the stored 1, and GVN replaces it by the constant
}
```

LLVM's global value numbering (`GVN`), dead store elimination (`DSE`) and loop-invariant code
motion (`LICM`) all query Memory SSA, which in turn queries the **alias analysis pipeline**: a
chain of analyses (BasicAA, TBAA, scoped-noalias metadata, globals analysis) where the first
definite answer wins.

:::warning Common mistakes
- **Confusing "may" with "must".** Forwarding a stored value to a load requires *must* alias; a
  "may alias" answer only tells you that you cannot ignore the store.
- **Strong updates on summaries.** An abstract heap object stands for many concrete objects. A store
  through a pointer to it updates *one* of them, so the old contents may survive in the others; only
  weak updates are sound.
- **Forgetting calls and escaping pointers.** A call to unknown code may read or write any location
  whose address has **escaped** (been stored in memory, passed to a function, or returned). An
  analysis that ignores calls is unsound.
- **Trusting strict aliasing in code that breaks it.** TBAA is only as sound as the program is
  well-defined; type punning through pointers produces "impossible" behaviour under optimisation.
- **Assuming Steensgaard is just slower Andersen.** It is faster and *less* precise, and its loss of
  precision is contagious through unification. Pick by need: Steensgaard for a quick, whole-program
  partition; Andersen or better where precision matters.
- **Forgetting that pointer arithmetic leaves the object.** An offset computed at run time may reach
  any element of an array; only constant offsets give the precise overlap test of BasicAA.
:::

:::quiz Quick check
- q: "Which optimisations need a must-alias (rather than a no-alias) answer? Select all that apply."
  type: multi
  options: ["Forwarding the value of `*p = 5` to a later load of `*q`", "Deleting `*p = 5` because `*q = 6` follows before any read", "Keeping a value loaded from `*p` in a register across a store to `*q`", "Hoisting a load of `*p` out of a loop that stores to `*q`"]
  answer: [A, B]
  solution: |
    1. A: the load reads the stored 5 only if `q` refers to exactly the location `p` does: must alias.
    2. B: the first store is dead only if the second definitely overwrites the same location: must alias (plus no reads in between).
    3. C: the register copy stays valid if the store cannot change `*p`: that needs **no** alias.
    4. D: hoisting likewise needs every store in the loop to be no-alias with `*p`. So **A and B**.
- q: "After `p = &a; q = &b; r = p; r = q;`, what is pts(p) under Andersen's and under Steensgaard's analysis?"
  options: ["{a} under both", "{a} under Andersen, {a, b} under Steensgaard", "{a, b} under both", "{a, b} under Andersen, {a} under Steensgaard"]
  answer: B
  solution: |
    1. Andersen: `r = p` and `r = q` add edges p -> r and q -> r. Nothing flows *into* p, so pts(p) = {a}.
    2. Steensgaard: `r = p` unifies the targets of r and p; `r = q` unifies the targets of r and q. Now p, q and r share one target class {a, b}.
    3. So **B**. Unification makes the targets of p and q equal, although no statement copies one into the other.
- q: "Why may LLVM assume that a store through an `int *` does not change a value loaded through a `float *` in C code?"
  options: ["The two types have different sizes", "C's strict aliasing rule makes such access undefined behaviour, recorded as TBAA metadata", "Floating-point values live in different registers", "Points-to analysis proved it"]
  answer: B
  solution: |
    1. `int` and `float` usually have the same size, so A is false.
    2. The C standard allows an object to be accessed only through compatible types (or character types); accessing a `float` object through an `int` lvalue is undefined behaviour.
    3. Clang records the access types as `!tbaa` metadata, and type-based alias analysis answers "no alias" for incompatible types: **B**.
    4. Registers (C) are irrelevant to memory; no points-to analysis (D) was needed.
- q: "Which statements about flow-insensitive points-to analysis are true? Select all that apply."
  type: multi
  options: ["It computes one points-to set per variable for the whole program", "It can perform strong updates", "Running it on SSA form recovers some flow sensitivity for top-level variables", "It is unsound because it ignores statement order"]
  answer: [A, C]
  solution: |
    1. A is the definition.
    2. B is false: a strong update replaces old contents at a particular point, which needs per-point facts.
    3. C is true: in SSA each top-level variable has a single definition, so a per-name set is as precise as per-point sets for it.
    4. D is false: ignoring order over-approximates (every order is considered), which loses precision but stays sound.
:::

## Exercises

:::exercise [easy] May these pointers alias?
Write `may_alias(pts, p, q)`. `pts` maps pointer names to points-to sets. Return `True` if `p` and
`q` are the same name, or if either is missing from `pts` (no information), or if their sets
intersect; otherwise `False`.

```python starter
def may_alias(pts, p, q):
    # your code here
    pass
```

```python tests
pts = {"p": {"a", "b"}, "q": {"c"}, "r": {"b"}, "n": set()}
assert may_alias(pts, "p", "r") is True
assert may_alias(pts, "p", "q") is False
assert may_alias(pts, "q", "q") is True
assert may_alias(pts, "p", "unknown") is True, "no information means may alias"
assert may_alias(pts, "n", "p") is False, "a pointer that points nowhere aliases nothing"
```

:::solution
```python
def may_alias(pts, p, q):
    if p == q:
        return True
    if p not in pts or q not in pts:
        return True
    return bool(pts[p] & pts[q])
```
An empty points-to set means the pointer is never assigned a valid address (it is null or
uninitialised), so dereferencing it is an error and no access through it can overlap another. The
"missing means may alias" rule is the sound default for pointers the analysis never saw, such as
ones loaded from memory written by unknown code.
:::
:::

:::exercise [easy] Overlapping offsets
Two accesses use the same base pointer at constant byte offsets `o1` and `o2` with sizes `s1` and
`s2`. Write `offset_alias(o1, s1, o2, s2)` returning `"MustAlias"` if they cover exactly the same
bytes, `"NoAlias"` if their byte ranges are disjoint, and `"PartialAlias"` otherwise.

```python starter
def offset_alias(o1, s1, o2, s2):
    # your code here
    pass
```

```python tests
assert offset_alias(0, 4, 4, 4) == "NoAlias", "a[0] and a[1] of an int array"
assert offset_alias(8, 4, 8, 4) == "MustAlias"
assert offset_alias(0, 8, 4, 4) == "PartialAlias", "a 64-bit load covering an int"
assert offset_alias(4, 4, 0, 8) == "PartialAlias"
assert offset_alias(0, 4, 3, 2) == "PartialAlias"
assert offset_alias(10, 2, 4, 6) == "NoAlias", "[4, 10) and [10, 12) only touch"
```

:::solution
```python
def offset_alias(o1, s1, o2, s2):
    if o1 == o2 and s1 == s2:
        return "MustAlias"
    if o1 + s1 <= o2 or o2 + s2 <= o1:
        return "NoAlias"
    return "PartialAlias"
```
Byte ranges are half-open, $[o, o + s)$, so ranges that merely touch do not overlap. This is the
reasoning BasicAA applies to two `getelementptr` addresses with the same base and constant indices,
after converting indices to byte offsets with the type sizes. It needs no points-to analysis at
all, which is why it is the first and cheapest analysis in LLVM's alias pipeline.
:::
:::

:::exercise [medium] Union-find
Write a class `UnionFind` with `find(x)` (creating `x` as its own class if new) and `union(a, b)`
that merges the classes of `a` and `b`. Use **path compression** in `find` and **union by size**
(the smaller class joins the larger) in `union`, and keep a count of classes in the attribute
`classes`.

```python starter
class UnionFind:
    def __init__(self):
        self.parent, self.size, self.classes = {}, {}, 0

    def find(self, x):
        # your code here
        pass

    def union(self, a, b):
        # your code here
        pass
```

```python tests
uf = UnionFind()
for v in "abcdef": uf.find(v)
assert uf.classes == 6
uf.union("a", "b"); uf.union("c", "d"); uf.union("b", "d")
assert uf.find("a") == uf.find("c") and uf.find("e") != uf.find("a")
assert uf.classes == 3
uf.union("a", "c")
assert uf.classes == 3, "merging a class with itself changes nothing"
uf2 = UnionFind()
for k in range(1, 2000): uf2.union(k - 1, k)              # a long chain
assert uf2.classes == 1 and uf2.find(0) == uf2.find(1999)
depth, x = 0, 0
while uf2.parent[x] != x: x = uf2.parent[x]; depth += 1
assert depth <= 2, "union by size keeps trees shallow"
```

:::hint
`find`: walk to the root, then make every node on the path point directly at the root. `union`:
find both roots; if equal, do nothing; otherwise attach the root with the smaller `size` under the
other, add the sizes, and decrease `classes`.
:::

:::solution
```python
class UnionFind:
    def __init__(self):
        self.parent, self.size, self.classes = {}, {}, 0

    def find(self, x):
        if x not in self.parent:
            self.parent[x], self.size[x] = x, 1
            self.classes += 1
            return x
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:              # path compression
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return
        if self.size[a] < self.size[b]:
            a, b = b, a
        self.parent[b] = a                          # smaller tree under the larger
        self.size[a] += self.size[b]
        self.classes -= 1
```
With both refinements, any sequence of $m$ operations on $n$ elements takes $O(m\,\alpha(n))$ time
(Tarjan, 1975). This is what makes Steensgaard's analysis almost linear. In the chain test, each new
element is a class of size 1 that joins the big class, so the tree has depth 1: without union by
size, a naive union could build a chain 2000 deep.
:::
:::

:::exercise [medium] Andersen without dereferences
Write `andersen_simple(cons)` for programs with only `("addr", x, y)` (`x = &y`) and
`("copy", x, y)` (`x = y`) constraints. Return a dict mapping each variable with a non-empty set
to its points-to set. Iterate to the least fixed point.

```python starter
def andersen_simple(cons):
    # your code here
    pass
```

```python tests
cons = [("addr", "p", "a"), ("addr", "q", "b"), ("copy", "r", "p"), ("copy", "r", "q"),
        ("copy", "s", "r")]
assert andersen_simple(cons) == {"p": {"a"}, "q": {"b"}, "r": {"a", "b"}, "s": {"a", "b"}}
cyc = [("copy", "x", "y"), ("copy", "y", "z"), ("copy", "z", "x"), ("addr", "z", "o")]
assert andersen_simple(cyc) == {"x": {"o"}, "y": {"o"}, "z": {"o"}}, "cycles must converge"
order = [("copy", "b", "a"), ("addr", "a", "t")]
assert andersen_simple(order) == {"a": {"t"}, "b": {"t"}}, "order of statements must not matter"
```

:::hint
Build the copy edges `y -> x` for each `x = y`. Seed the sets from the `addr` constraints, put every
variable with a non-empty set on a worklist, and propagate: when a variable's set grows, push it
again so its successors are updated.
:::

:::solution
```python
def andersen_simple(cons):
    pts, succ = {}, {}
    for kind, x, y in cons:
        if kind == "addr":
            pts.setdefault(x, set()).add(y)
        else:
            succ.setdefault(y, set()).add(x)
    work = list(pts)
    while work:
        n = work.pop()
        for x in succ.get(n, ()):
            target = pts.setdefault(x, set())
            if not pts[n] <= target:
                target |= pts[n]
                work.append(x)
    return {v: s for v, s in pts.items() if s}
```
Without loads and stores, the constraint graph is fixed, and the solution is simply "each variable
gets the union of the address-of facts of everything that can reach it in the graph". So this
special case is graph reachability; the full analysis is harder because loads and stores add edges
as sets grow, which is the next exercise. The cycle test shows why cycle elimination pays: the
three variables always end with equal sets, and merging them saves repeated propagation.
:::
:::

:::exercise [hard] The full Andersen analysis
Extend the previous solver to all four constraint forms: also `("load", x, y)` for `x = *y` and
`("store", x, y)` for `*x = y`. Write `andersen(cons)` returning the same kind of dict.

```python starter
def andersen(cons):
    # your code here
    pass
```

```python tests
cons = [("addr", "p", "a"), ("addr", "q", "b"), ("addr", "pp", "p"),
        ("load", "r", "pp"), ("store", "pp", "q")]
assert andersen(cons) == {"p": {"a", "b"}, "q": {"b"}, "pp": {"p"}, "r": {"a", "b"}}
# a linked list cell: n points to cell; cell's field holds &x; y = *n reads it
lst = [("addr", "n", "cell"), ("addr", "t", "x"), ("store", "n", "t"), ("load", "y", "n")]
assert andersen(lst) == {"n": {"cell"}, "t": {"x"}, "cell": {"x"}, "y": {"x"}}
# the store comes first in the list, and its target set is only known later
late = [("store", "pp", "q"), ("copy", "pp", "pp2"), ("addr", "pp2", "p"), ("addr", "q", "b")]
assert andersen(late) == {"pp": {"p"}, "pp2": {"p"}, "p": {"b"}, "q": {"b"}}
```

:::hint
Keep `loads[y]` (list of `x` for `x = *y`) and `stores[x]` (list of `y` for `*x = y`). When you
process a node `n` from the worklist, for every `v` in `pts(n)`: add the edge `v -> x` for each
load from `n`, and `y -> v` for each store through `n`; when an edge is new, push its source so its
set flows along the new edge. Then propagate `pts(n)` along `n`'s out-edges as before.
:::

:::solution
```python
def andersen(cons):
    pts, succ, loads, stores = {}, {}, {}, {}
    P = lambda v: pts.setdefault(v, set())
    for kind, x, y in cons:
        if kind == "addr":
            P(x).add(y)
        elif kind == "copy":
            succ.setdefault(y, set()).add(x)
        elif kind == "load":
            loads.setdefault(y, []).append(x)
        else:
            stores.setdefault(x, []).append(y)
    work = list(pts)
    while work:
        n = work.pop()
        for v in list(P(n)):
            for x in loads.get(n, ()):               # x = *n, n -> v : pts(x) >= pts(v)
                if x not in succ.setdefault(v, set()):
                    succ[v].add(x)
                    work.append(v)
            for y in stores.get(n, ()):              # *n = y, n -> v : pts(v) >= pts(y)
                if v not in succ.setdefault(y, set()):
                    succ[y].add(v)
                    work.append(y)
        for x in succ.get(n, ()):
            if not P(n) <= P(x):
                P(x).update(P(n))
                work.append(x)
    return {v: s for v, s in pts.items() if s}
```
The key is that complex constraints are re-examined whenever the set of the dereferenced pointer
grows: in the last test, the store through `pp` does nothing until `pp` learns that it points to
`p`, which happens only after the copy from `pp2` is propagated. Pushing the *source* of a new edge
makes sure that its existing set flows along the edge, even if that set will never grow again.
This is the same worklist algorithm that produced the table in the lesson.
:::
:::

:::exercise [hard] Redundant loads in a block
Write `eliminate_loads(block, may_alias)`. Instructions are `("load", dst, ptr)`,
`("store", ptr, value)` and `("call",)` (an unknown function, which may write any memory). Replace
each load whose pointer's current contents are known by `("copy", dst, value)`; a load makes its
result known for that pointer; a store kills every known entry whose pointer may alias, then
records its own value; a call kills everything. `may_alias(p, q)` is given; the same name always
aliases itself. Return the new list of instructions.

```python starter
def eliminate_loads(block, may_alias):
    # your code here
    pass
```

```python tests
disjoint = {"a": {"x"}, "b": {"y"}, "c": {"x", "y"}}
ma = lambda p, q: p == q or bool(disjoint[p] & disjoint[q])
blk = [("load", "v1", "a"), ("store", "b", 5), ("load", "v2", "a"), ("load", "v3", "b"),
       ("store", "c", 7), ("load", "v4", "a"), ("call",), ("load", "v5", "b")]
assert eliminate_loads(blk, ma) == [
    ("load", "v1", "a"), ("store", "b", 5), ("copy", "v2", "v1"), ("copy", "v3", 5),
    ("store", "c", 7), ("load", "v4", "a"), ("call",), ("load", "v5", "b")]
assert eliminate_loads(blk, lambda p, q: True)[2] == ("load", "v2", "a"), \
    "with no alias information the store through b kills a"
# semantic check: run both versions on concrete memories consistent with the points-to sets
import itertools
def run(code, addr):
    mem, env = {"x": 100, "y": 200}, {}
    for ins in code:
        if ins[0] == "load": env[ins[1]] = mem[addr[ins[2]]]
        elif ins[0] == "copy": env[ins[1]] = env[ins[2]] if isinstance(ins[2], str) else ins[2]
        elif ins[0] == "store": mem[addr[ins[1]]] = ins[2]
    return env
for c_target in ("x", "y"):
    addr = {"a": "x", "b": "y", "c": c_target}
    assert run(blk, addr) == run(eliminate_loads(blk, ma), addr)
```

:::hint
Keep a dict `known` from pointer name to the value currently in its cell. A load from a pointer in
`known` becomes a copy; otherwise keep it and record `known[ptr] = dst`. For a store, rebuild
`known` without the pointers that may alias the target, then set `known[ptr] = value`. A call
clears `known`.
:::

:::solution
```python
def eliminate_loads(block, may_alias):
    known, out = {}, []
    for ins in block:
        if ins[0] == "load":
            _, dst, ptr = ins
            if ptr in known:
                out.append(("copy", dst, known[ptr]))
            else:
                out.append(ins)
                known[ptr] = dst
        elif ins[0] == "store":
            _, ptr, val = ins
            known = {p: v for p, v in known.items() if not may_alias(p, ptr)}
            known[ptr] = val
            out.append(ins)
        else:
            known = {}
            out.append(ins)
    return out
```
The table holds facts of the form "the cell that `p` points to currently contains `v`". A store
through `q` can only falsify facts about pointers that may alias `q`, which is where the alias
oracle enters; recording the stored value afterwards is store-to-load forwarding, which is safe
because a pointer always must-aliases itself. The semantic test runs both versions with `c`
pointing at each of its possible targets: the optimisation must be correct for every concrete
memory the points-to sets allow, not just one.
:::
:::

:::summary
- Alias analysis answers **no alias**, **must alias** or **may alias** for pairs of accesses; load
  and store optimisations, LICM and vectorisation all depend on it.
- **Points-to analysis** computes, for each pointer, a set of abstract locations (variables and
  allocation sites); two pointers may alias if their sets intersect.
- **Andersen's analysis** solves **inclusion constraints** with a worklist over a constraint graph
  whose edges grow as loads and stores are resolved: cubic worst case, practical with cycle
  elimination.
- **Steensgaard's analysis** **unifies** instead, with union-find, in almost linear time, but
  merges targets symmetrically and loses precision.
- Precision grows with **flow**, **context**, **field** sensitivity and better **heap abstraction**;
  only flow-sensitive analyses with singleton concrete targets can perform **strong updates**.
- Compilers also exploit language rules: **BasicAA** offsets, **TBAA** from strict aliasing, and
  **`restrict`/`noalias`**; **Memory SSA** gives memory sparse def-use chains for GVN, DSE and LICM.
:::
