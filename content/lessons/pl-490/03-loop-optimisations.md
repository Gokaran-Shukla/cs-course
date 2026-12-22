---
title: "Loop optimisations"
minutes: 115
objectives:
  - "Put loops into canonical form and describe induction variables as add-recurrences, then apply strength reduction"
  - "Compute data dependences and distance vectors for a loop nest, and use the GCD test to rule dependences out"
  - "Decide whether interchange, reversal, skewing, tiling and vectorisation preserve a program's meaning"
  - "Describe loop nests in the polyhedral model with iteration domains, access functions and affine schedules"
  - "Measure the effect of loop order and tiling on cache misses with a simple cache model"
---

Write matrix multiplication as three nested loops, `C[i][j] += A[i][k] * B[k][j]`. There are six
ways to order the loops, and all six do exactly the same arithmetic: $n^3$ multiplications and
$n^3$ additions. Yet on a real machine the fastest order can beat the slowest by a factor of ten,
and a well-tiled version beats the fastest plain order again. The difference is entirely in how
the loops walk through memory. A compiler that could pick the order for you would be worth more
than almost any other optimisation, since most programs spend most of their time in loops. But it
may reorder only when reordering cannot change the result. This lesson is about both halves: the
transformations that make loops fast, and the dependence analysis that says when they are allowed.

## Loops in canonical form

pl-390 found loops from **back edges** (an edge whose target dominates its source) and collected
each **natural loop**. Before transforming a loop, compilers put it in a **canonical form**,
because every later pass then needs to handle only one shape.

```text
           preheader          one block outside the loop, the only way in
               │
        ┌──► header ◄──┐      dominates every block of the loop
        │      │       │
        │    body ...  │
        │      │       │
        └── latch ─────┘      the single block with the back edge
               │
             exit             blocks outside the loop reached from inside it
```

* A **preheader** gives hoisted code a place to go.
* A single **latch** gives one back edge, so the header has exactly two predecessors.
* **Dedicated exits** (every exit block has predecessors only inside the loop) give sunk code a
  place to go.
* **Loop rotation** turns `while (c) body` into `if (c) { do body while (c); }`, so the test is at
  the bottom and the loop body is known to run at least once inside the guard. This is what makes
  hoisting a potentially trapping instruction (a division, a load) safe: in the rotated form, the
  preheader runs only if the loop runs.

LLVM also keeps loops in **LCSSA** (loop-closed SSA): every value defined inside a loop and used
outside it passes through a phi in the exit block. Later loop passes can then change the loop
freely and only need to fix those exit phis.

Loops **nest**: the natural loops of a function form a **loop nesting forest**, and transformations
generally work from the innermost loops outwards, because that is where the time goes.

## Induction variables and strength reduction

A **basic induction variable** is a phi in the loop header that changes by a loop-invariant amount
each iteration: `i = phi(0, i + 1)`. A **derived induction variable** is an affine function of one,
such as `addr = base + 4*i + 8`. LLVM's **scalar evolution** analysis (SCEV) describes such values
uniformly as **add-recurrences**, written `{start, +, step}`: the value at iteration $k$ is
$\text{start} + k \cdot \text{step}$. Recurrences compose:

$$\{a, +, b\} + c = \{a + c, +, b\}, \qquad \{a, +, b\} \cdot c = \{ac, +, bc\}, \qquad \{a, +, b\} + \{c, +, d\} = \{a + c, +, b + d\},$$

for loop-invariant $c$. (Multiplying two recurrences gives a second-order recurrence
`{a, +, b, +, c}`, a polynomial in $k$; SCEV handles those too, but we stop at affine ones.) The
analysis below works on SSA with `sympy` for the symbolic starts and steps.

```python run
import sympy as sp

# for (i = 0; i < n; i++) { addr = base + i*4 + 8; s = s + load(addr); k = 3*i + j; }
# in SSA: the header phis, then the body; j, n and base are loop-invariant symbols
phis = {"i": ("0", "i.next"), "s": ("0", "s.next")}
body = [("t1", "*", "i", 4), ("t2", "+", "base", "t1"), ("addr", "+", "t2", 8),
        ("s.next", "+", "s", "load"), ("t3", "*", 3, "i"), ("k", "+", "t3", "j"),
        ("i.next", "+", "i", 1)]
invariant = {"base", "j", "n"}

def scev(phis, body, invariant):
    """Describe names as add-recurrences {start, +, step}: value = start + step * iteration."""
    sym = lambda v: sp.Integer(v) if isinstance(v, int) else sp.Symbol(v)
    rec = {}                                     # name -> (start, step) as sympy expressions
    defs = {d: (op, a, b) for d, op, a, b in body}
    def inv(v): return isinstance(v, int) or v in invariant
    def get(v):                                  # recurrence or invariant value, or None
        if inv(v): return (sym(v), sp.Integer(0))
        return rec.get(v)
    # basic induction variables: x = phi(init, x + c) with c invariant
    for x, (init, nxt) in phis.items():
        op, a, b = defs[nxt]
        if op == "+" and a == x and inv(b):
            rec[x] = (sp.sympify(init), sym(b))
    # derived ones, in program order: + and * by invariants keep the form
    for d, op, a, b in body:
        ra, rb = get(a), get(b)
        if ra is None or rb is None or d in rec: continue
        if op == "+":
            rec[d] = (ra[0] + rb[0], ra[1] + rb[1])
        elif op == "*" and (rb[1] == 0 or ra[1] == 0):     # rec * invariant only
            (s, t), c = (ra, rb[0]) if rb[1] == 0 else (rb, ra[0])
            rec[d] = (sp.expand(s * c), sp.expand(t * c))
    return rec

rec = scev(phis, body, invariant)
for name, (start, step) in rec.items():
    print(f"{name:7s} = {{{start}, +, {step}}}")

# check the closed forms against a direct run of the loop for some invariant values
vals = {"base": 1000, "j": 7, "n": 5}
env = {"i": 0, "s": 0, **vals}
for it in range(vals["n"]):
    env["load"] = 1
    for d, op, a, b in body:
        x = a if isinstance(a, int) else env[a]; y = b if isinstance(b, int) else env[b]
        env[d] = x + y if op == "+" else x * y
    for name, (start, step) in rec.items():
        if name in phis: continue                 # phis were read at the top of the iteration
        expect = (start + step * it).subs({sp.Symbol(k): v for k, v in vals.items()})
        assert env[name] == expect, (name, it)
    env["i"], env["s"] = env["i.next"], env["s.next"]
print("closed forms agree with execution for", vals["n"], "iterations;",
      "s is not an affine recurrence (it adds loaded values), so it is not described")

# strength reduction: every recurrence that the rest of the program uses becomes its own phi
print("\nafter strength reduction:")
print("preheader:")
for name in ("addr", "k"):
    print(f"    {name}.0 = {rec[name][0]}")
print("header:")
for name in ("i", "s", "addr", "k"):
    init = f"{name}.0" if name in ("addr", "k") else phis[name][0]
    print(f"    {name} = phi(preheader: {init}, latch: {name}.next)")
print("body:")
print("    s.next = s + load(addr)")
for name in ("addr", "k", "i"):
    print(f"    {name}.next = {name} + {rec[name][1]}")
print("multiplications per iteration: 2 before, 0 after")
```

Once every derived induction variable has a closed form, three transformations follow.

* **Strength reduction** replaces `addr = base + 4*i + 8` by a new phi that starts at `base + 8` and
  adds 4 each iteration: two multiplications per iteration become zero, as the second half of the
  output shows.
* **Linear function test replacement**: if `i` is used only to compute `addr` and to test `i < n`,
  rewrite the test as `addr < base + 8 + 4*n` and delete `i` entirely.
* **Trip count** computation: `{0, +, 1} < n` runs $\max(n, 0)$ times. A known trip count enables
  full unrolling, vectorisation without a remainder check, and replacement of whole loops by closed
  forms. SCEV turns `for (i = 0; i < n; i++) s += i;` into `s = n*(n-1)/2` (guarded by $n > 0$),
  deleting the loop.

:::example Strength reduction by hand
**Problem.** In `for (i = 0; i < n; i++) A[i][2] = 0;` with `A` a row-major array of 100-element
rows of 4-byte integers, the address of `A[i][2]` is `A + 400*i + 8`. Strength-reduce it.

**Plan.** Describe the address as an add-recurrence, then replace it by its own phi.

**Solution.**

1. `i = {0, +, 1}`.
2. `400*i = {0, +, 400}`; adding the invariant `A + 8` gives `addr = {A + 8, +, 400}`.
3. New code: in the preheader `p0 = A + 8`; in the header `p = phi(p0, p + 400)`; the body stores
   to `p`.
4. If `i` has no other use, replace the exit test `i < n` by `p < A + 8 + 400*n` and delete `i`.

**Check.** On iteration $k$ the new pointer is $A + 8 + 400k$, exactly the original address. The
multiplication is gone and so is one register (for `i`). Beware: the replaced test compares
pointers, so `A + 8 + 400*n` must not overflow, which is one of the facts the `nsw`/`nuw` flags in
LLVM IR (lesson 6) let the compiler assume.
:::

## A catalogue of loop transformations

Each transformation below has a reason to exist (profitability) and a condition under which it is
allowed (legality). The legality conditions for the reordering ones are the subject of the next
section.

| Transformation | What it does | Why | Legal when |
|---|---|---|---|
| **Loop-invariant code motion** | moves invariant computations to the preheader | avoids recomputation | the value is invariant, and executing it early cannot trap or have effects |
| **Unrolling** by $u$ | replicates the body $u$ times, one test per $u$ iterations | fewer branches, more scheduling freedom | always (with a remainder loop) |
| **Peeling** | executes the first (or last) iterations separately | removes special cases at the boundary | always |
| **Unswitching** | moves an invariant `if` out, making two loop copies | removes a branch from every iteration | the condition is invariant |
| **Fusion** | merges two adjacent loops with the same bounds | reuse of data while it is in cache | no dependence is reversed by the merge |
| **Fission** (distribution) | splits one loop into several | separates vectorisable from non-vectorisable parts | statements in a dependence cycle stay together |
| **Interchange** | swaps two loops of a nest | better memory order, outer parallelism | permuted distance vectors stay lexicographically positive |
| **Tiling** (blocking) | splits loops into blocks that fit in cache | reuse in cache | the tiled loops are fully permutable |
| **Vectorisation** | runs $v$ consecutive iterations as one SIMD instruction | data parallelism | no dependence of distance less than $v$ in the vectorised loop |
| **Software pipelining** | overlaps successive iterations in the schedule | hides latencies | dependences respected across iterations |

## Data dependences and distance vectors

Two statement instances are **dependent** if they access the same memory location and at least one
of them writes it. Then their order must be preserved. There are three kinds:

* a **flow** (true) dependence: write, then read (read-after-write);
* an **anti** dependence: read, then write (write-after-read);
* an **output** dependence: write, then write.

Anti and output dependences are **name** dependences: renaming storage (more variables, or SSA for
scalars) removes them. Flow dependences are real.

In a loop nest with induction variables $(i_1, \dots, i_d)$, each instance of a statement is
identified by its **iteration vector**. If iteration $\mathbf{s}$ (the source) and a later
iteration $\mathbf{t}$ (the sink) are dependent, the **distance vector** is $\mathbf{t} -
\mathbf{s}$, and the **direction vector** records only the signs (`<` for positive, `=` for zero,
`>` for negative). Since the source runs first, every distance vector is **lexicographically
positive**: its first non-zero component is positive. That component's loop **carries** the
dependence; a loop that carries no dependence can run its iterations in parallel.

For small bounds we can find dependences exactly, by running the loop nest "on paper" and recording
who touched each cell last:

```python run
from itertools import product

def dependences(n, statement):
    """Run a 2-deep loop nest symbolically over i, j in range(n) and collect the distance
    vectors of all flow (write->read), anti (read->write) and output (write->write) dependences.
    statement(i, j) returns (writes, reads): lists of array cells such as ("A", i, j)."""
    last_write, reads_since = {}, {}
    found = set()
    for it in product(range(n), range(n)):              # the original, lexicographic order
        writes, reads = statement(*it)
        for cell in reads:
            if cell in last_write:
                found.add(("flow", tuple(a - b for a, b in zip(it, last_write[cell]))))
        for cell in writes:
            for r in reads_since.get(cell, ()):
                if r != it: found.add(("anti", tuple(a - b for a, b in zip(it, r))))
            if cell in last_write:
                found.add(("output", tuple(a - b for a, b in zip(it, last_write[cell]))))
            last_write[cell], reads_since[cell] = it, []
        for cell in reads:
            reads_since.setdefault(cell, []).append(it)
    return sorted(found)

def lex_positive(d):
    for x in d:
        if x != 0: return x > 0
    return True                                       # all zero: same iteration

def legal(deps, perm):
    """A loop permutation is legal if every permuted distance vector stays lexicographically positive."""
    return all(lex_positive(tuple(d[p] for p in perm)) for _, d in deps)

nests = {
    "A[i][j] = A[i-1][j+1] + 1":     lambda i, j: ([("A", i, j)], [("A", i - 1, j + 1)]),
    "A[i][j] = A[i][j-1] + A[i-1][j]": lambda i, j: ([("A", i, j)], [("A", i, j - 1), ("A", i - 1, j)]),
    "A[i][j] = A[i][j] * B[j][i]":   lambda i, j: ([("A", i, j)], [("A", i, j), ("B", j, i)]),
    "s = s + A[i][j]   (a scalar)":  lambda i, j: ([("s",)], [("s",), ("A", i, j)]),
}
for text, stmt in nests.items():
    deps = dependences(6, stmt)
    vecs = sorted({d for _, d in deps})
    carried = sorted({next((k for k, x in enumerate(d) if x), None) for d in vecs} - {None})
    print(f"{text:34s} distances {vecs}")
    print(f"{'':34s} carried by loop(s) {['ij'[k] for k in carried]};",
          "interchange", "legal" if legal(deps, (1, 0)) else "ILLEGAL")
```

The **legality rule for reordering** follows directly: a transformation that permutes the loops is
legal if and only if every distance vector, permuted the same way, is still lexicographically
positive (or zero). In the first nest, the dependence has distance $(1, -1)$: iteration $(i, j)$
reads what iteration $(i - 1, j + 1)$ wrote. Interchanging gives $(-1, 1)$, which would make the
reader run *before* the writer. In the second nest both $(0,1)$ and $(1,0)$ stay positive when
swapped. The third nest has no loop-carried dependence at all: every iteration is independent, so
any order, and any amount of parallelism, is allowed.

The last nest is a **reduction**: the scalar `s` creates a dependence between *every* pair of
iterations, so strictly no reordering is legal. Compilers treat reductions specially: integer
addition is associative and commutative, so the order does not matter, and the loop can be
vectorised with several partial sums combined at the end. Floating-point addition is *not*
associative, so for `float` and `double` compilers reorder reductions only when allowed to change
the result (the `-ffast-math` family of flags, or the `reassoc` flag on individual LLVM
instructions).

Real compilers cannot enumerate iterations: bounds are symbolic and loops run millions of times.
Instead they solve **dependence equations**. A write to `A[a*i + c1]` and a read of `A[b*i' + c2]`
touch the same cell when $a i - b i' = c_2 - c_1$ for integers $i, i'$ in the loop bounds. A linear
Diophantine equation has integer solutions only if $\gcd(a, b)$ divides $c_2 - c_1$: that is the
**GCD test**. If it fails, there is certainly no dependence; if it passes, there might be, and
stronger tests (the **Banerjee test**, which checks whether the real-valued solutions fall within the
bounds, or exact integer programming such as Pugh's **Omega test**) narrow it down. Every test must
err on the side of "dependent".

:::example Is this interchange legal?
**Problem.** For `for i in 1..n: for j in 1..n: A[i][j] = A[i-1][j+1] + 1`, find the distance
vector and decide whether interchanging the loops is legal.

**Plan.** Match the write `A[i][j]` at iteration $(i, j)$ with the read `A[i'-1][j'+1]` at a later
iteration $(i', j')$; compute $\mathbf{t} - \mathbf{s}$; permute it; check its sign.

**Solution.**

1. Same cell: $i = i' - 1$ and $j = j' + 1$, so $(i', j') - (i, j) = (1, -1)$.
2. It is lexicographically positive (first component 1 > 0): a flow dependence carried by the
   `i` loop, as expected.
3. Interchange makes the `j` loop outer, so the vector becomes $(-1, 1)$, lexicographically
   negative.
4. So the interchange is **illegal**: iteration $(i', j') = (2, 1)$ would run before $(1, 2)$, which
   produces the value it reads.

**Check.** The enumeration above reports the same distance and the same verdict. Section 5 shows
how *skewing* makes such a nest interchangeable after all.
:::

## The polyhedral model

Distance vectors summarise dependences well when the distance is constant. The **polyhedral
model** is a more general mathematical description of loop nests whose bounds and array subscripts
are affine functions of the loop variables and of symbolic parameters. Such a nest is called a
**static control part** (SCoP). Three ingredients describe it.

* The **iteration domain** of each statement: the set of integer points satisfying the loop
  bounds, a $\mathbb{Z}$-polyhedron. For `for i in 1..n-1: for j in 1..n-1` it is
  $\{(i, j) \in \mathbb{Z}^2 : 1 \le i < n,\; 1 \le j < n\}$.
* **Access functions**: affine maps from iterations to array cells, such as $(i, j) \mapsto (i - 1,
  j)$ for the read `A[i-1][j]`.
* A **schedule** $\theta$: an affine map from each iteration to a multidimensional timestamp. The
  original program's schedule is the identity $\theta(i, j) = (i, j)$: run iterations in
  lexicographic order of their timestamps.

**Dependences** become polyhedra too: the set of pairs $(\mathbf{s}, \mathbf{t})$ in the domains
with equal access functions, $\mathbf{s}$ before $\mathbf{t}$. And a transformation is simply a new
schedule. It is **legal** when

$$\theta(\mathbf{s}) \prec \theta(\mathbf{t}) \quad\text{for every dependence } (\mathbf{s}, \mathbf{t}),$$

where $\prec$ is lexicographic order. A loop level $k$ of the new schedule is **parallel** when no
dependence is carried there: no pair agrees on the first $k-1$ timestamp components and differs at
the $k$-th. Interchange, reversal, skewing, fusion, fission and many combinations are all just
different affine $\theta$; finding a good one becomes an optimisation problem over integer points,
solved with parametric integer programming. The **Pluto** algorithm (Bondhugula and others, 2008)
chooses schedules that minimise dependence distances so that the result can be tiled and
parallelised.

The 2-D stencil `A[i][j] = A[i-1][j] + A[i][j-1]` is the classic example. Every point depends on
its upper and left neighbours, so neither loop is parallel. But all points on the same
anti-diagonal $i + j = t$ are independent: the **wavefront** schedule $\theta(i, j) = (i + j, i)$
is legal and its inner loop is parallel.

```python run
import numpy as np
n = 6
domain = [(i, j) for i in range(1, n) for j in range(1, n)]          # 1 <= i, j < n
# A[i][j] = A[i-1][j] + A[i][j-1]: flow dependences (i-1, j) -> (i, j) and (i, j-1) -> (i, j)
deps = [((i - 1, j), (i, j)) for i, j in domain if i > 1] + \
       [((i, j - 1), (i, j)) for i, j in domain if j > 1]

schedules = {
    "original     (i, j)":     lambda i, j: (i, j),
    "interchange  (j, i)":     lambda i, j: (j, i),
    "reverse j    (i, -j)":    lambda i, j: (i, -j),
    "wavefront    (i+j, i)":   lambda i, j: (i + j, i),
}
for name, theta in schedules.items():
    ok = all(theta(*src) < theta(*snk) for src, snk in deps)       # tuples compare lexicographically
    inner_parallel = ok and all(theta(*src)[0] != theta(*snk)[0] for src, snk in deps)
    print(f"{name}: {'legal' if ok else 'ILLEGAL':7s}",
          " inner loop parallel" if inner_parallel else "")

# generate the wavefront loop nest and check that it computes the same array
def original(A):
    A = A.copy()
    for i in range(1, n):
        for j in range(1, n):
            A[i, j] = A[i - 1, j] + A[i, j - 1]
    return A
def wavefront(A):
    A = A.copy()
    for t in range(2, 2 * n - 1):                       # outer loop: time steps, sequential
        for i in range(max(1, t - n + 1), min(t - 1, n - 1) + 1):   # inner: independent
            j = t - i
            A[i, j] = A[i - 1, j] + A[i, j - 1]
    return A
A0 = np.arange(n * n, dtype=np.int64).reshape(n, n)
print("wavefront result == original:", np.array_equal(original(A0), wavefront(A0)))
widths = [len([1 for i, j in domain if i + j == t]) for t in range(2, 2 * n - 1)]
print("points per wavefront (parallel work per step):", widths)
```

The brute-force legality check over all dependence pairs is exactly the polyhedral condition, made
concrete for a small $n$. Real tools decide it symbolically for all $n$, using libraries such as
**isl** (the integer set library), which LLVM's **Polly** and GCC's **Graphite** frameworks use,
and on which MLIR's **affine** dialect builds.

**Skewing** is the affine change of variables $j' = j + f\,i$. It turns a distance $(d_1, d_2)$ into
$(d_1, d_2 + f d_1)$. With $f$ large enough, every component of every distance vector becomes
non-negative, and then the loops are **fully permutable**: any permutation is legal, and so is
**tiling**, which needs exactly this property. The wavefront schedule is skewing followed by
interchange.

:::example Skewing makes an illegal interchange legal
**Problem.** The nest `A[i][j] = A[i-1][j-1] + A[i-1][j+1]` has distances $(1, 1)$ and $(1, -1)$.
Make the `j` loop outer.

**Plan.** Skew by $f$ so that both distances have non-negative second components, then permute.

**Solution.**

1. Plain interchange gives $(1, 1)$ and $(-1, 1)$: illegal, because of the second.
2. Skew $j' = j + f i$: the distances become $(1, 1 + f)$ and $(1, -1 + f)$. The smallest $f$ making
   both second components non-negative is $f = 1$: $(1, 2)$ and $(1, 0)$.
3. Interchange the skewed loops: $(2, 1)$ and $(0, 1)$, both lexicographically positive: **legal**.
4. In code, the outer loop runs over $j' = i + j$ and the inner over $i$, with $j = j' - i$ and the
   bounds of $i$ clipped so that $j$ stays in range (the last exercise asks you to write it).

**Check.** Both new distances are non-negative in every component, so the skewed nest is also
fully permutable and may be tiled.
:::

## Locality, tiling and a cache model

Why does loop order matter so much for matrix multiplication? Because of **spatial locality**
(a cache line holds several consecutive elements, so stepping through memory with stride 1 uses
the whole line) and **temporal locality** (an element still in cache is cheap to use again). In
row-major storage, `B[k][j]` has stride 1 in `j` and stride $N$ in `k`. In the `ijk` order the
innermost loop varies `k`, so `B` is walked down a column: every access lands on a new line. In
`ikj`, the innermost loop varies `j`, and both `B[k][j]` and `C[i][j]` are walked along rows.

**Tiling** goes further. Instead of streaming whole rows through the cache, it works on $T \times T$
blocks small enough that the blocks of `A`, `B` and `C` currently in use all fit, so each element
brought into the cache is used about $T$ times before eviction. A simple fully associative cache
model shows the effect:

```python run
from collections import OrderedDict

class Cache:
    """A fully associative LRU cache of `lines` lines, each holding `line` consecutive elements."""
    def __init__(self, lines=32, line=8):
        self.lines, self.line, self.data = lines, line, OrderedDict()
        self.accesses = self.misses = 0
    def touch(self, array, index):
        key = (array, index // self.line)
        self.accesses += 1
        if key in self.data:
            self.data.move_to_end(key)
        else:
            self.misses += 1
            self.data[key] = True
            if len(self.data) > self.lines: self.data.popitem(last=False)

N = 32                                         # three 32x32 matrices, row-major, 1024 elements each
def run(order, tile=None):
    c = Cache()
    def body(i, j, k):                         # C[i][j] += A[i][k] * B[k][j]
        c.touch("A", i * N + k); c.touch("B", k * N + j)
        c.touch("C", i * N + j); c.touch("C", i * N + j)
    if tile is None:
        loops = {"ijk": lambda: ((i, j, k) for i in range(N) for j in range(N) for k in range(N)),
                 "ikj": lambda: ((i, j, k) for i in range(N) for k in range(N) for j in range(N)),
                 "jki": lambda: ((i, j, k) for j in range(N) for k in range(N) for i in range(N))}
        for i, j, k in loops[order](): body(i, j, k)
    else:                                       # tiled ikj: blocks of tile x tile
        T = tile
        for ii in range(0, N, T):
            for kk in range(0, N, T):
                for jj in range(0, N, T):
                    for i in range(ii, ii + T):
                        for k in range(kk, kk + T):
                            for j in range(jj, jj + T):
                                body(i, j, k)
    return c.misses, c.accesses

for label, order, tile in [("ijk", "ijk", None), ("jki", "jki", None),
                           ("ikj", "ikj", None), ("ikj tiled 8", "ikj", 8)]:
    misses, accesses = run(order, tile)
    print(f"{label:12s} misses {misses:6d}  miss rate {100 * misses / accesses:5.2f}%")
```

With a 32-line cache of 8-element lines, `jki` misses on half of all accesses, `ikj` on about 3%,
and the tiled `ikj` on under 1%: a 58-fold range for identical arithmetic. Real caches are
set-associative, come in several levels, and are shared with prefetchers, so tile sizes are chosen
with cost models or by **autotuning** (lesson 7). But the model is enough to see why compilers
interchange and tile loops whenever dependences allow.

**Vectorisation** is the other big win for inner loops. LLVM's **loop vectoriser** widens an inner
loop by a **vectorisation factor** $v$ (often 4, 8 or 16 lanes), and is legal when no dependence in
that loop has a distance smaller than $v$ (a distance of $v$ or more is fine: the values it needs
were computed in an earlier vector iteration). Its companion, the **SLP vectoriser**
(superword-level parallelism, Larsen and Amarasinghe, 2000), packs isomorphic independent
instructions from straight-line code into vector instructions instead.

:::warning Common mistakes
- **Hoisting something that can trap.** A division or a load is loop-invariant but may fault; it can
  be hoisted only to a place that runs exactly when the loop body would (after rotation, inside the
  guard) or if it is proved safe (non-zero divisor, dereferenceable pointer).
- **Getting the direction of a distance vector backwards.** Distance is *sink minus source*, and the
  source is the earlier iteration. A vector whose first non-zero component is negative means you
  matched the pair the wrong way round.
- **Forgetting anti and output dependences.** A read followed by a later write of the same cell must
  also keep its order. They can be removed by renaming (scalar expansion, array privatisation),
  but not ignored.
- **Treating reductions as parallel without permission.** Reordering a floating-point sum changes
  its result; the compiler may do it only with reassociation allowed.
- **Assuming the GCD test proves a dependence.** It can only prove *independence*. When it passes,
  the bounds may still rule the dependence out, or not: a sound compiler must assume dependence.
- **Tiling without full permutability.** Tiling reorders iterations in several dimensions at once;
  it is legal only if all distance components in the tiled loops are non-negative, which may first
  require skewing.
:::

:::quiz Quick check
- q: "A loop nest has the distance vectors (0, 1) and (1, -2). Which statements are true? Select all that apply."
  type: multi
  options: ["The outer loop carries a dependence", "The inner loop carries a dependence", "Interchanging the two loops is legal", "After skewing j' = j + 2i, interchange becomes legal"]
  answer: [A, B, D]
  solution: |
    1. A vector is carried by the loop of its first non-zero component: (0, 1) by the inner loop (B) and (1, -2) by the outer loop (A).
    2. Interchange permutes the vectors to (1, 0) and (-2, 1); the second is lexicographically negative, so C is false.
    3. Skewing by 2 changes (d1, d2) to (d1, d2 + 2 d1): (0, 1) stays (0, 1) and (1, -2) becomes (1, 0). Both have non-negative components, so after skewing the loops are fully permutable and interchange is legal: D is true.
- q: "The GCD test is applied to a write of `A[4*i + 1]` and a read of `A[6*i + 4]`. What does it conclude?"
  options: ["There is a dependence", "There is no dependence", "There may be a dependence", "The test does not apply"]
  answer: B
  solution: |
    1. The cells coincide when 4i - 6i' = 4 - 1 = 3 for integers i and i'.
    2. gcd(4, 6) = 2, and 2 does not divide 3, so the equation has no integer solution.
    3. So the two accesses can never touch the same cell: **no dependence** (B). The test can prove independence; when it passes it would only say "may" (C), never "is" (A).
- q: "What does the add-recurrence {7, +, 3} describe?"
  options: ["A value that is 7 on the first iteration and grows by 3 each iteration", "A value that is 3 on the first iteration and grows by 7", "The product 7 * 3", "A loop that runs 7 times with step 3"]
  answer: A
  solution: |
    1. An add-recurrence {start, +, step} has the value start + k * step on iteration k (counting from 0).
    2. So {7, +, 3} takes the values 7, 10, 13, ...: **A**.
    3. B swaps start and step; C and D misread the notation. Trip counts are derived from recurrences, not written in them.
- q: "Why can tiling reduce cache misses for matrix multiplication although it performs the same operations?"
  options: ["It removes multiplications", "It reuses each block of data many times while it is still in the cache", "It makes the arrays smaller", "It turns the loops into a reduction"]
  answer: B
  solution: |
    1. Tiling changes only the order of iterations, not their number (A and C are false).
    2. It restricts the working set at any moment to a few T x T blocks that fit in the cache, so each element loaded is used about T times before it is evicted: **B**.
    3. D is unrelated: the sum over k is a reduction in every order.
:::

## Exercises

:::exercise [easy] The GCD test
Write `may_depend(a, c1, b, c2)` for a write to `A[a*i + c1]` and a read of `A[b*i + c2]`, where
`i` ranges over all integers (ignore loop bounds). Return `False` if the GCD test proves the two
accesses can never touch the same cell, else `True`. Handle `a == b == 0` (both subscripts
constant).

```python starter
from math import gcd

def may_depend(a, c1, b, c2):
    # your code here
    pass
```

```python tests
assert may_depend(4, 1, 6, 4) is False, "gcd 2 does not divide 3"
assert may_depend(2, 0, 2, 1) is False, "even cells versus odd cells"
assert may_depend(2, 0, 4, 2) is True
assert may_depend(1, 0, 1, 5) is True
assert may_depend(0, 3, 0, 3) is True and may_depend(0, 3, 0, 4) is False
assert may_depend(0, 3, 2, 1) is True, "2*i + 1 = 3 at i = 1"
assert may_depend(3, 0, -6, 2) is False
```

:::solution
```python
from math import gcd

def may_depend(a, c1, b, c2):
    g = gcd(a, b)
    if g == 0:                    # both subscripts are constants
        return c1 == c2
    return (c2 - c1) % g == 0
```
The cells coincide when $a i - b i' = c_2 - c_1$ has an integer solution, and by Bézout's identity
$a i - b i'$ ranges over exactly the multiples of $\gcd(a, b)$. Python's `gcd` returns a
non-negative result even for negative arguments, and `%` with a positive divisor gives a
non-negative remainder, so signs need no special care. The test ignores the loop bounds, which is
why `True` only means "may depend".
:::
:::

:::exercise [easy] Directions and carrying loops
Write `direction(d)` returning the direction vector of a distance vector as a string of `<`, `=`
and `>` (positive, zero, negative components), and `carrier(d)` returning the index of the loop
that carries it (the first non-zero component), or `None` if all components are zero.

```python starter
def direction(d):
    # your code here
    pass

def carrier(d):
    # your code here
    pass
```

```python tests
assert direction((1, -1)) == "<>" and carrier((1, -1)) == 0
assert direction((0, 0, 2)) == "==<" and carrier((0, 0, 2)) == 2
assert direction((0, 0)) == "==" and carrier((0, 0)) is None
assert direction((0, 3, -7)) == "=<>" and carrier((0, 3, -7)) == 1
```

:::solution
```python
def direction(d):
    return "".join("<" if x > 0 else "=" if x == 0 else ">" for x in d)

def carrier(d):
    for k, x in enumerate(d):
        if x != 0:
            return k
    return None
```
The symbol `<` for a positive distance reads "source iteration < sink iteration" in that loop.
Direction vectors are what most compilers actually compute, since distances are often not constant;
they are enough for most legality tests (interchange is legal unless some vector becomes `>`-first).
A vector of all zeros is a dependence inside one iteration, carried by no loop: reordering loops
never affects it, only reordering statements does.
:::
:::

:::exercise [medium] Legal permutations
Write `permutation_legal(vectors, perm)`. `vectors` is a list of distance vectors (tuples) of a
loop nest, all lexicographically positive or zero; `perm` lists the original loop indices in their
new order, outermost first (so `(1, 0)` swaps a 2-deep nest). Return `True` if the permutation
preserves every dependence.

```python starter
def permutation_legal(vectors, perm):
    # your code here
    pass
```

```python tests
assert permutation_legal([(1, -1)], (0, 1)) is True, "the identity is always legal"
assert permutation_legal([(1, -1)], (1, 0)) is False
assert permutation_legal([(0, 1), (1, 0)], (1, 0)) is True
assert permutation_legal([(1, 0, -1), (0, 1, 1)], (0, 2, 1)) is True
assert permutation_legal([(1, 0, -1), (0, 1, 1)], (2, 0, 1)) is False
assert permutation_legal([(0, 0, 0)], (2, 1, 0)) is True, "same-iteration dependences never block"
assert permutation_legal([], (1, 0)) is True
```

:::hint
Permute each vector: `tuple(v[p] for p in perm)`. Then look for its first non-zero component; the
permutation is illegal if that component is negative for any vector.
:::

:::solution
```python
def permutation_legal(vectors, perm):
    for v in vectors:
        w = [v[p] for p in perm]
        first = next((x for x in w if x != 0), 0)
        if first < 0:
            return False
    return True
```
A permutation is a schedule $\theta(\mathbf{i}) = P\mathbf{i}$ with a permutation matrix $P$; the
polyhedral legality condition $\theta(\mathbf{s}) \prec \theta(\mathbf{t})$ becomes "$P(\mathbf{t} -
\mathbf{s})$ is lexicographically positive", which is exactly this check. In the 3-D test,
`(2, 0, 1)` makes loop 2 outermost, and `(1, 0, -1)` becomes `(-1, 1, 0)`: the dependence would be
reversed.
:::
:::

:::exercise [medium] Counting LRU misses
Write `lru_misses(trace, lines)`: `trace` is a list of cache-line identifiers in access order, and
the cache is fully associative with room for `lines` lines and least-recently-used replacement.
Return the number of misses.

```python starter
def lru_misses(trace, lines):
    # your code here
    pass
```

```python tests
assert lru_misses([1, 2, 3, 1, 2, 3], 3) == 3, "everything fits"
assert lru_misses([1, 2, 3, 1, 2, 3], 2) == 6, "cyclic access just over capacity: LRU always misses"
assert lru_misses([1, 1, 1, 2, 1], 1) == 3
assert lru_misses([], 4) == 0
assert lru_misses([1, 2, 1, 3, 1, 4, 1, 2], 2) == 5, "1 stays because it is used often"
row = [k // 8 for k in range(64)]               # stride 1 over 8-element lines
col = [(k * 64) // 8 for k in range(64)]        # stride 64: a new line every time
assert lru_misses(row, 4) == 8 and lru_misses(col, 4) == 64
```

:::hint
Keep the lines in a list or an `OrderedDict` ordered from least to most recently used. On a hit,
move the line to the end; on a miss, append it and remove the first element if the cache is now
too full.
:::

:::solution
```python
from collections import OrderedDict

def lru_misses(trace, lines):
    cache, misses = OrderedDict(), 0
    for line in trace:
        if line in cache:
            cache.move_to_end(line)
        else:
            misses += 1
            cache[line] = True
            if len(cache) > lines:
                cache.popitem(last=False)
    return misses
```
The second test is LRU's pathological case: a loop over $c + 1$ lines with room for $c$ evicts
each line just before it is needed again, so every access misses. This is why a matrix that is
just too large for the cache can be dramatically slower than one that just fits, and why tiling
chooses blocks with some margin. The last two tests show spatial locality: stride 1 misses once per
8 elements, stride 64 on every access.
:::
:::

:::exercise [hard] Tiled matrix multiplication order
Write `tiled_order(n, t)` returning the list of all iterations `(i, j, k)` of an $n \times n \times
n$ matrix multiplication in the tiled `ikj` order of the lesson: tile loops `ii`, `kk`, `jj` (in
steps of `t`), then point loops `i`, `k`, `j` inside the tile. `t` divides `n`.

```python starter
def tiled_order(n, t):
    # your code here
    pass
```

```python tests
order = tiled_order(4, 2)
assert len(order) == 64 and len(set(order)) == 64, "every iteration exactly once"
assert order[:8] == [(0, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1),
                     (1, 0, 0), (1, 1, 0), (1, 0, 1), (1, 1, 1)]
assert all(max(it) < 2 for it in order[:8]), "the first tile stays in the 2x2x2 corner"
seen = {}
for i, j, k in tiled_order(6, 3):                  # the reduction over k keeps its order
    assert seen.get((i, j), -1) < k, "k must increase for each (i, j)"
    seen[(i, j)] = k
import random
random.seed(1)
n = 6
A = [[random.randint(-5, 5) for _ in range(n)] for _ in range(n)]
B = [[random.randint(-5, 5) for _ in range(n)] for _ in range(n)]
C = [[0] * n for _ in range(n)]
for i, j, k in tiled_order(n, 2):
    C[i][j] += A[i][k] * B[k][j]
assert C == [[sum(A[i][k] * B[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
```

:::hint
Six nested `for` loops: `for ii in range(0, n, t)`, then `kk`, then `jj`, then
`for i in range(ii, ii + t)`, then `k`, then `j`, appending `(i, j, k)`. Check why the `k` order is
preserved for each `(i, j)`: `kk` is outside `jj`.
:::

:::solution
```python
def tiled_order(n, t):
    order = []
    for ii in range(0, n, t):
        for kk in range(0, n, t):
            for jj in range(0, n, t):
                for i in range(ii, ii + t):
                    for k in range(kk, kk + t):
                        for j in range(jj, jj + t):
                            order.append((i, j, k))
    return order
```
For a fixed `(i, j)`, the iterations with smaller `k` come either in an earlier `kk` tile (the
`kk` loop is outside `jj` and `i`) or earlier inside the same tile (the `k` loop is outside `j`).
So each `C[i][j]` accumulates its products in the original order, which is why this tiling is legal
even for floating point without reassociation. Putting `kk` *inside* `jj` would also preserve the
order; putting the `k` point loop outside the `kk` tile loop would not be tiling at all.
:::
:::

:::exercise [hard] Skew, then interchange
The nest below has distances $(1, 1)$ and $(1, -1)$, as in the worked example. Write
`skewed(A, n)` that performs the same computation with the **outer** loop over $j' = i + j$ and
the **inner** loop over `i`, computing `j = jp - i`. Work on a copy, return the result, and make
your bounds exact (every original iteration exactly once).

```python
def original(A, n):
    A = [row[:] for row in A]
    for i in range(1, n):
        for j in range(1, n - 1):
            A[i][j] = A[i - 1][j - 1] + A[i - 1][j + 1]
    return A
```

```python starter
def skewed(A, n):
    A = [row[:] for row in A]
    # outer loop over jp = i + j, inner loop over i
    return A
```

```python tests
import random
def original(A, n):
    A = [row[:] for row in A]
    for i in range(1, n):
        for j in range(1, n - 1):
            A[i][j] = A[i - 1][j - 1] + A[i - 1][j + 1]
    return A
random.seed(7)
for n in (3, 4, 6, 9):
    A = [[random.randint(-9, 9) for _ in range(n)] for _ in range(n)]
    assert skewed(A, n) == original(A, n), f"n = {n}"
```

:::hint
For the original bounds, $1 \le i \le n-1$ and $1 \le j \le n-2$, so $j' = i + j$ runs from 2 to
$2n - 3$. For a given $j'$, $j = j' - i$ must satisfy $1 \le j' - i \le n - 2$, so
$j' - (n - 2) \le i \le j' - 1$; intersect with $1 \le i \le n - 1$.
:::

:::solution
```python
def skewed(A, n):
    A = [row[:] for row in A]
    for jp in range(2, 2 * n - 2):
        for i in range(max(1, jp - (n - 2)), min(n - 1, jp - 1) + 1):
            j = jp - i
            A[i][j] = A[i - 1][j - 1] + A[i - 1][j + 1]
    return A
```
After skewing, the distances are $(1, 2)$ and $(1, 0)$ in $(i, j')$ coordinates; after interchange,
$(2, 1)$ and $(0, 1)$, both lexicographically positive. Concretely, iteration $(i, j)$ reads
values written at $(i-1, j-1)$ and $(i-1, j+1)$, whose $j'$ are $i + j - 2$ and $i + j$: the first
is in an earlier outer iteration, the second in the same outer iteration with a smaller `i`, so
both writes happen before the read. Computing the bounds is the fiddly part; polyhedral code
generators (such as the CLooG algorithm, now part of isl) do it automatically by projecting the
skewed polyhedron.
:::
:::

:::summary
- Loops are put in **canonical form** (preheader, single latch, dedicated exits, rotation, LCSSA)
  so that every loop pass sees one shape.
- **Scalar evolution** describes induction variables as **add-recurrences** `{start, +, step}`,
  enabling **strength reduction**, linear function test replacement, trip counts and closed forms.
- **Dependences** (flow, anti, output) between iterations are summarised by **distance** and
  **direction vectors**; a loop **carries** a dependence if its component is the first non-zero
  one, and a loop carrying none is parallel.
- A reordering is legal when every transformed distance vector stays **lexicographically
  positive**; the **GCD**, Banerjee and Omega tests decide dependence without enumeration.
- The **polyhedral model** describes nests by iteration domains, affine access functions and
  **schedules**; legality is $\theta(\mathbf{s}) \prec \theta(\mathbf{t})$ for each dependence, and
  **skewing** makes nests fully permutable so they can be interchanged and **tiled**.
- Loop order, tiling and **vectorisation** decide cache and SIMD performance; a simple LRU model
  already shows tens of times more misses for the wrong order.
:::
