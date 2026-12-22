---
title: "Vectorisation"
minutes: 90
objectives:
  - "Explain SIMD execution, vector widths and FMA, and compute the peak FLOP rate of a core with and without vectorisation"
  - "Read a compiler's vectorisation report and recognise what stops a loop from vectorising: dependences, aliasing, branches, calls and strides"
  - "Decide when a loop is safe to vectorise by reasoning about dependence distance, and test the decision with an emulation"
  - "Explain why vectorised reductions change floating-point results, and use `#pragma omp simd` instead of `-ffast-math`"
  - "Turn branches into masks and arrays of structures into structures of arrays, and model when that pays"
---

This C function adds up 4,096 numbers, a loop you could write in your sleep. Compiled with every
optimisation switched on, `gcc -O3 -march=native`, it runs at 1.8 billion additions per second.
Add one line above the loop, `#pragma omp simd reduction(+:s)`, and the same loop runs at 6.8
billion: almost four times faster, with no change to the algorithm. The processor could always
add four numbers at once; the compiler was simply not *allowed* to, because doing so changes the
order of the additions, and in floating point the order changes the answer. This lesson is about
those wide arithmetic units, the **vector** or **SIMD** units: how compilers use them, what stops
them, and how to write loops, in C and in NumPy, that use all of the core.

```c
/* simd_sum.c: gcc -O3 -march=native -fopenmp-simd simd_sum.c -o simd_sum */
#include <stdio.h>
#include <time.h>
#define N 4096                       /* 32 KB: stays in the L1 cache */
#define REPS 200000

static double now(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

__attribute__((noinline)) double sum_plain(const double *x) {
    double s = 0.0;
    for (int i = 0; i < N; i++) s += x[i];
    return s;
}

__attribute__((noinline)) double sum_simd(const double *x) {
    double s = 0.0;
    #pragma omp simd reduction(+:s)      /* permission to reorder this sum */
    for (int i = 0; i < N; i++) s += x[i];
    return s;
}

int main(void) {
    static double x[N];
    for (int i = 0; i < N; i++) x[i] = 1.0 / (i + 1);
    double r1 = 0, r2 = 0;
    double t0 = now();
    for (int r = 0; r < REPS; r++) { r1 += sum_plain(x); x[r % N] += 0.0; }  /* the += 0.0 stops the compiler hoisting the call */
    double t1 = now();
    for (int r = 0; r < REPS; r++) { r2 += sum_simd(x); x[r % N] += 0.0; }
    double t2 = now();
    printf("in order : %.3f s, %.2f GFLOP/s\n", t1 - t0, (double)N * REPS / (t1 - t0) / 1e9);
    printf("reordered: %.3f s, %.2f GFLOP/s\n", t2 - t1, (double)N * REPS / (t2 - t1) / 1e9);
    printf("sums: %.17g and %.17g\n", r1 / REPS, r2 / REPS);
    return 0;
}
```

```text
in order : 0.452 s, 1.81 GFLOP/s
reordered: 0.121 s, 6.78 GFLOP/s
sums: 8.8951038969680489 and 8.8951038969680489
```

## SIMD: one instruction, many numbers

**SIMD** (**single instruction, multiple data**) instructions operate on short **vectors** held in
wide registers. One `vaddpd` instruction on a 256-bit register adds four pairs of doubles at once;
each position in the register is a **lane**. The families you will meet:

| Instruction set | Register width | Doubles per vector | Floats per vector | Where |
|---|---|---|---|---|
| SSE2 | 128 bits | 2 | 4 | every x86-64 CPU |
| AVX, AVX2 | 256 bits | 4 | 8 | x86 since about 2011 / 2013 |
| AVX-512 | 512 bits | 8 | 16 | many server x86 CPUs |
| NEON (Advanced SIMD) | 128 bits | 2 | 4 | every 64-bit Arm CPU |
| SVE, SVE2 | 128 to 2048 bits, chosen by the chip | 2 to 32 | 4 to 64 | recent Arm server CPUs |

Most cores also have a **fused multiply-add** (**FMA**) instruction that computes $a \times b + c$
in one step with one rounding, and two FMA units that can each start one vector FMA per cycle.
An FMA counts as 2 FLOP. So the **peak** of one core is

$$ P_{\text{core}} = f_{\text{clock}} \times \text{lanes} \times \text{FMA units} \times 2. $$

A 2.5 GHz core with AVX-512 (8 doubles) and two FMA units peaks at $2.5 \times 8 \times 2
\times 2 = 80$ GFLOP/s. Scalar code that does one addition per cycle reaches 2.5 GFLOP/s: about
3% of the peak. On a modern CPU, *most of the arithmetic power is in the vector units*, and a
code that does not use them is running on a small fraction of the chip. (GPUs, lesson 6, take the
same idea much further.)

```python run
def peak_gflops(ghz, lanes, fma_units=2, cores=1):
    return ghz * lanes * fma_units * 2 * cores

cases = [("scalar, no FMA", 2.5, 1, 0.5), ("SSE2 + FMA", 2.5, 2, 2), ("AVX2 + FMA", 2.5, 4, 2),
         ("AVX-512 + FMA", 2.5, 8, 2)]
for name, ghz, lanes, units in cases:
    print(f"{name:15}: {peak_gflops(ghz, lanes, units):6.1f} GFLOP/s per core, "
          f"{peak_gflops(ghz, lanes, units, cores=64) / 1000:5.2f} TFLOP/s for 64 cores")
```

(The scalar case uses `fma_units=0.5` to mean "one plain addition per cycle".) Two caveats.
Wide vector instructions can lower the clock frequency on some chips, so the real gain is less
than the lane count. And a memory-bound kernel (lesson 1) cannot use the extra arithmetic: SIMD
raises the *compute* roof, not the memory one. Vectorisation pays most for kernels that work on
data in cache: the inner loops of a tiled matrix product, a stencil on a cache-sized block,
particle interactions.

## How loops get vectorised, and how to tell

You rarely write SIMD instructions by hand. There are three ways to get them, from least to most
effort:

1. **Auto-vectorisation**: the compiler turns a loop into vector code. GCC does it at `-O3` (and
   at `-O2` since version 12, more cautiously); add `-march=native` to use every instruction set
   of the machine you compile on (on a cluster, compile on the kind of node you will run on).
2. **Directives**: `#pragma omp simd` (OpenMP 4.0 and later, enabled with `-fopenmp-simd` or
   `-fopenmp`) tells the compiler that the loop *may* be vectorised and how to treat reductions,
   overriding its caution.
3. **Intrinsics**: C functions such as `_mm256_fmadd_pd` that map one-to-one to instructions.
   Maximum control, minimum portability; libraries such as Highway and xsimd wrap them portably.

High-level languages get SIMD through their libraries: NumPy's ufuncs (`np.add`, `np.sqrt`,
comparisons, ...) contain hand-vectorised loops for each instruction set and pick the best at run
time, so a whole-array NumPy operation is "vectorised" in both senses: out of the interpreter
(sci-200), and onto the SIMD units.

The compiler will tell you what it did. GCC's `-fopt-info-vec-optimized` lists vectorised loops
and `-fopt-info-vec-missed` explains the failures (Clang: `-Rpass=loop-vectorize` and
`-Rpass-missed=loop-vectorize`; Intel's compilers: `-qopt-report`). Here are four small loops:

```c
/* vec.c: gcc -O3 -march=native -c vec.c -fopt-info-vec-all */
#include <math.h>
void axpy(int n, double a, const double *x, double *y) {      /* line 3 */
    for (int i = 0; i < n; i++)
        y[i] = a * x[i] + y[i];
}
double sum(int n, const double *x) {
    double s = 0.0;
    for (int i = 0; i < n; i++)                                  /* line 9 */
        s += x[i];
    return s;
}
void prefix(int n, double *a) {
    for (int i = 1; i < n; i++)                                  /* line 14 */
        a[i] = a[i - 1] + a[i];
}
void clip_sqrt(int n, const double *restrict x, double *restrict y) {
    for (int i = 0; i < n; i++)                                  /* line 18 */
        y[i] = x[i] > 0.0 ? sqrt(x[i]) : 0.0;
}
```

GCC 13 on an AVX2 machine reports (lightly trimmed):

```text
vec.c:4:23: optimized:  loop versioned for vectorization because of possible aliasing
vec.c:4:23: optimized: loop vectorized using 32 byte vectors
vec.c:9:23: optimized: loop vectorized using 32 byte vectors
vec.c:14:23: missed: couldn't vectorize loop
vec.c:18:23: missed: not vectorized: control flow in loop.
```

Each line teaches something:

* **`axpy`** vectorised, but "versioned because of possible aliasing": `x` and `y` might point into
  the same array, overlapping, so the compiler made two copies of the loop and checks at run time
  which one is safe. Declaring the pointers `restrict` (a C99 promise that they do not overlap)
  removes the check.
* **`sum`** says "vectorized", and yet the assembly contains four *scalar* additions `vaddsd`
  in a chain per iteration: an **in-order** reduction that loads four numbers at once but adds
  them one after another, as strict IEEE semantics demand. It is no faster. A report is a hint,
  not a guarantee: the speed-up in the opening needed `#pragma omp simd reduction(+:s)`.
* **`prefix`** cannot vectorise: each `a[i]` needs the `a[i - 1]` computed in the previous
  iteration, a **loop-carried dependence**. (dist-300 lesson 7 showed how a *scan* algorithm
  parallelises it with more work.)
* **`clip_sqrt`** failed because of "control flow": C's `sqrt` may set the global `errno` for a
  negative argument, a side effect that cannot be done four lanes at a time. Compiled with
  `-fno-math-errno` (which is part of `-ffast-math`), the same loop vectorises, the branch
  becoming a **mask**, as section 5 explains.

## Is it safe? Dependences and their distance

A loop can be vectorised when executing $w$ consecutive iterations *at the same time* gives the
same result as executing them one after another. SIMD semantics are "load all the inputs of $w$
lanes, compute, store all the outputs". That differs from sequential execution only when one
iteration reads a value that an *earlier* iteration less than $w$ steps before it writes: a
**true (flow) dependence** with a **dependence distance** smaller than $w$.

| Loop body | Dependence | Safe for width $w$? |
|---|---|---|
| `a[i] = b[i] + c[i]` | none | always |
| `a[i] = a[i] * 2` | none across iterations | always |
| `a[i] = a[i + 1] + b[i]` | reads ahead of writes (anti-dependence) | always: the reads happen first |
| `a[i] = a[i - 1] + b[i]` | flow, distance 1 | never ($w > 1$) |
| `a[i] = a[i - 8] + b[i]` | flow, distance 8 | if $w \le 8$ |
| `a[idx[i]] += b[i]` | depends on the data (repeated indices) | only if `idx` has no repeats within $w$ |

You can check such a claim by **emulating** SIMD execution in Python: process the loop in chunks
of $w$ iterations, reading every input of a chunk before writing any output, and compare with
the sequential loop.

```python run
import numpy as np

def run_sequential(a, b, d):
    a = a.copy()
    for i in range(8, len(a) - 8):
        a[i] = a[i + d] + b[i]
    return a

def run_simd(a, b, d, w):
    a = a.copy()
    lo, hi = 8, len(a) - 8
    for start in range(lo, hi, w):
        idx = np.arange(start, min(start + w, hi))
        inputs = a[idx + d] + b[idx]        # all lanes load first ...
        a[idx] = inputs                     # ... then all lanes store
    return a

rng = np.random.default_rng(0)
a, b = rng.random(64), rng.random(64)
for d in [+1, -1, -4, -8]:
    for w in [4, 8]:
        same = np.array_equal(run_sequential(a, b, d), run_simd(a, b, d, w))
        print(f"a[i] = a[i{d:+d}] + b[i], width {w}: {'same result' if same else 'DIFFERENT'}")
```

Distance $-4$ is safe for 4 lanes but not for 8; distance $-8$ is safe for both. This is exactly
the test compilers apply, with one big difficulty: with pointers, they often cannot tell what
the distance is, and must assume the worst. That is why `restrict`, `#pragma omp simd` and
Fortran's no-aliasing rule for arguments matter so much.

:::example Which of these loops vectorise?
**Problem.** For each loop, say whether it can be vectorised as written with 4 lanes, and if
not, what would fix it.

```c
for (i = 0; i < n; i++) x[i] = x[i] / norm;                  /* (a) */
for (i = 0; i < n; i++) if (x[i] < 0) x[i] = -x[i];           /* (b) */
for (i = 0; i < n; i++) f[i] = force(r[i]);                   /* (c) force() in another file */
for (i = 0; i < n; i++) y[i] = A[i * n + k];                  /* (d) */
for (i = 0; i < n && x[i] != 0; i++) y[i] = 1 / x[i];         /* (e) */
for (i = 0; i < n; i++) hist[bin[i]]++;                       /* (f) */
```

**Plan.** Look for cross-iteration dependences, calls, branches, strides and unknown trip
counts.

**Solution.**

1. (a) Yes. No dependence; `norm` is loop-invariant (the compiler may even replace the division
   by a multiplication by `1/norm` under `-ffast-math`, since that changes rounding).
2. (b) Yes, by **if-conversion**: compute `-x[i]` for every lane and blend it in where the mask
   `x[i] < 0` is true. Equivalently `x[i] = fabs(x[i])`.
3. (c) Not unless the compiler can see and inline `force`, or the function is declared with
   `#pragma omp declare simd`, which makes the compiler build a vector version of it. Put small
   hot functions in a header as `static inline`, or compile with link-time optimisation (`-flto`).
4. (d) It can vectorise, but the loads have stride `n`: each lane needs a separate **gather**,
   which is much slower than a contiguous load and touches a cache line per element (lesson 2).
   The real fix is the layout: store the matrix so that the loop runs along contiguous memory.
5. (e) No, as written: the trip count depends on the data (an early exit). Compilers rarely
   vectorise such loops (some can with masked loads on AVX-512 or SVE). Find the exit index first,
   then run a plain loop up to it.
6. (f) No: two lanes may have the same `bin`, a data-dependent conflict. Use a private histogram
   per lane (or per thread, dist-300 lesson 3) and combine them at the end, or sort by bin first.

**Check.** Compile the six loops with `-fopt-info-vec-all` and compare the report with your
answers. GCC 13 on an AVX2 machine vectorises (a) and (b), reports (c), (e) and (f) as missed,
and vectorises (d) only with short 16-byte vectors, because its cost model judges the strided
loads expensive.
:::

## Reductions and floating-point order

To vectorise `s += x[i]`, the compiler keeps $w$ **partial sums**, one per lane, and adds them
together at the end:

```text
lane 0: x[0] + x[4] + x[8]  + ...
lane 1: x[1] + x[5] + x[9]  + ...
lane 2: x[2] + x[6] + x[10] + ...
lane 3: x[3] + x[7] + x[11] + ...
s = (lane 0 + lane 1) + (lane 2 + lane 3)
```

In exact arithmetic this is the same sum. In floating point it is not, because addition is not
associative (sci-200 lesson 6): $(a + b) + c$ and $a + (b + c)$ can round differently. A compiler
that respects IEEE semantics therefore may not do it on its own. Three ways to give permission:

* `-ffast-math` (or `-Ofast`) for the whole file. Effective but dangerous: it also assumes there
  are no NaNs or infinities (so `isnan` checks can be deleted), flushes tiny numbers to zero, and
  may destroy carefully ordered code such as Kahan summation.
* `-fassociative-math` and friends for finer control.
* `#pragma omp simd reduction(+:s)` on **this one loop**: the precise, documented way. Prefer it.

How big is the change? Here is the same sum in different orders, emulated with NumPy:

```python run
import math
import numpy as np

x = np.random.default_rng(0).random(1_000_000)

seq = 0.0
for v in x.tolist():                           # strictly left to right, like the scalar loop
    seq += v

def lanes_sum(x, w):
    n = len(x) - len(x) % w
    partial = x[:n].reshape(-1, w)             # row r holds x[r*w : r*w + w]
    lane = np.zeros(w)
    for row in partial:                        # each lane accumulates its own column
        lane += row
    tail = 0.0
    for v in x[n:].tolist():
        tail += v
    return float(lane.sum()) + tail

exact = math.fsum(x)                           # correctly rounded
for name, s in [("sequential", seq), ("4 lanes", lanes_sum(x, 4)), ("8 lanes", lanes_sum(x, 8)),
                ("np.sum (pairwise)", float(x.sum()))]:
    print(f"{name:18}: {s!r:22}  error {abs(s - exact) / exact:.1e}")
```

All results agree to about 15 significant figures, but not in the last bits, and the vectorised
orders are, if anything, *more* accurate than the sequential one: several short sums accumulate
less rounding error than one long one. (NumPy's `sum` uses **pairwise summation**, which is both
vectorisable and accurate.) The practical consequences:

* Results of a vectorised or parallel code can differ in the last digits between compilers,
  flags and machines. Compare results with a tolerance, never bit for bit (sci-200 lesson 6).
* If you need bit-for-bit **reproducibility** (for debugging, or regulatory reasons), fix the
  order explicitly, for example always use 8 lanes and a fixed combining tree, whatever the
  hardware.

## Branches become masks; structures become arrays

SIMD lanes cannot take different paths. A branch inside a vectorised loop is executed by
**if-conversion** (also **predication** or **masking**): every lane computes *both* sides, a
comparison produces a **mask** of true and false lanes, and a blend picks each lane's result.
`np.where` is exactly this:

```python run
import numpy as np

def potential_loop(r):
    out = np.empty_like(r)
    for i, ri in enumerate(r):                 # scalar code: one branch per element
        if ri < 1.0:
            out[i] = 0.5 * (3.0 - ri * ri)     # inside a uniformly charged sphere
        else:
            out[i] = 1.0 / ri                  # outside: point charge
    return out

def potential_masked(r):
    inside = r < 1.0                           # the mask
    return np.where(inside, 0.5 * (3.0 - r * r), 1.0 / r)   # both sides computed for every element

r = np.linspace(0.01, 3.0, 300_001)
print("same result:", np.allclose(potential_loop(r[:1000]), potential_masked(r[:1000])))
print("mask fraction true:", (r < 1.0).mean().round(3))
```

The price is that both sides are always computed. That is fine when both are cheap or when most
lanes need both. But if an expensive branch is needed by only a few elements, the vector loop pays
for it on every vector that contains at least one of them. With $w$ lanes and a fraction $p$ of
elements needing it, scattered at random, the chance that a vector needs the expensive path is
$1 - (1-p)^w$: with $p = 10\%$ and $w = 8$ that is 57%. The alternative is **compaction**: first
collect the indices that need the expensive work (a scan, dist-300 lesson 7, or `np.nonzero`),
then run a dense vectorised loop over just those. The last exercise builds a cost model for this
choice. GPUs, with 32 lanes per warp, face the same trade-off more sharply (dist-300 lesson 6).

The second big obstacle is **data layout**. With an array of structures, `p[i].x` for consecutive
`i` are a structure's size apart, so loading four of them into a vector needs a gather or a
shuffle. With a structure of arrays, they are contiguous: one load. The same layout that saves
cache lines (lesson 2) feeds the vector units.

```c
/* Array of structures: x values are 32 bytes apart -> gathers */
struct particle { double x, y, z, m; };
struct particle p[N];
for (int i = 0; i < N; i++) p[i].x += dt * vx[i];

/* Structure of arrays: x values are contiguous -> one vector load per 4 or 8 */
struct particles { double x[N], y[N], z[N], m[N]; };
struct particles q;
for (int i = 0; i < N; i++) q.x[i] += dt * vx[i];
```

Two smaller details complete the picture. **Alignment**: vector loads are fastest when the address
is a multiple of the vector size (or of 64 bytes, a cache line); allocate with `aligned_alloc(64,
bytes)` and tell the compiler with `#pragma omp simd aligned(x:64)`. NumPy aligns large arrays for
you. **Remainders**: when $n$ is not a multiple of $w$, the compiler adds a **peel** loop (to reach
an aligned address) and a **remainder** (or **epilogue**) loop for the last $n \bmod w$ elements,
which run scalar or masked. For short loops these can dominate: a loop of 10 iterations with
$w = 8$ does one vector iteration and two scalar ones.

:::example Making a particle update vectorisable
**Problem.** A code stores particles as a NumPy structured array (an array of structures) and
updates the positions every step. Convert it to a structure of arrays, check that the physics is
unchanged, and count the bytes each layout must move for the position update.

**Plan.** Separate arrays per field; the update touches `x`, `y`, `vx`, `vy` but not the five other
fields. Count bytes as whole structures (AoS: every line holds all fields) versus only the fields
used (SoA).

**Solution.**

```python run
import numpy as np

fields = ["x", "y", "vx", "vy", "m", "q", "id", "spin", "pad"]
aos = np.zeros(100_000, dtype=[(f, "f8") for f in fields])          # 72 bytes per particle
rng = np.random.default_rng(3)
for f in ["x", "y", "vx", "vy"]:
    aos[f] = rng.random(len(aos))

soa = {f: aos[f].copy() for f in fields}                               # one contiguous array per field

dt = 1e-3
aos["x"] += dt * aos["vx"]; aos["y"] += dt * aos["vy"]                 # strided views, 72-byte stride
soa["x"] += dt * soa["vx"]; soa["y"] += dt * soa["vy"]                 # contiguous

print("same positions:", np.array_equal(aos["x"], soa["x"]) and np.array_equal(aos["y"], soa["y"]))
print("stride of aos['x'] in bytes:", aos["x"].strides[0], "  soa['x']:", soa["x"].strides[0])

n = len(aos)
used = 4 * 8                                                            # x, y, vx, vy
print(f"AoS moves about {n * aos.itemsize / 1e6:.1f} MB (whole structures share the cache lines)")
print(f"SoA moves about {n * used / 1e6:.1f} MB (only the four fields used)")
```

1. The structured array has a 72-byte stride for each field: consecutive `x` values sit in
   different cache lines, and SIMD loads of them would be gathers.
2. The structure of arrays stores each field contiguously (stride 8).
3. For the update, AoS drags all 72 bytes of every particle through the caches; SoA moves only
   the 32 bytes it uses, 2.25 times less traffic, and every vector load is contiguous.

**Check.** The positions are bit-for-bit identical, because each element gets exactly the same
operations in the same order; only the memory layout changed. Layout changes are among the safest
and most effective optimisations in scientific codes, and the hardest to make late in a project,
so choose SoA early for data that loops stream through.
:::

:::warning Common mistakes
1. **Believing the report blindly.** "Loop vectorized" can hide an in-order reduction, a gather on
   every lane, or a vector loop that never runs because $n$ is small. Check the timing, or the
   assembly (`-S`, or Compiler Explorer-style tools).
2. **Turning on `-ffast-math` for the whole code to get one reduction.** Use `#pragma omp simd
   reduction` on the loop instead. Fast-math can silently delete NaN checks and break compensated
   sums.
3. **Comparing results bit for bit.** Vectorised and parallel reductions reorder sums. Use a
   relative tolerance suited to the problem.
4. **Hiding the loop body in a function in another file.** The compiler cannot vectorise through
   a call it cannot see. Inline it, use `-flto`, or `#pragma omp declare simd`.
5. **Keeping arrays of structures for hot loops.** They waste cache lines and turn loads into
   gathers. Use structures of arrays (or arrays of small fixed-size blocks, "AoSoA").
6. **Forgetting `-march`.** Without it, GCC targets a generic x86-64 with only SSE2, two doubles per
   vector. But a binary built with `-march=native` may crash on an older node: build on the node
   type you run on.
7. **Expecting SIMD to speed up memory-bound loops.** If the loop streams from DRAM, wider
   arithmetic does nothing. Vectorisation pays for data in cache.
:::

:::quiz Quick check
- q: "A core runs at 3 GHz with AVX2 (4 doubles per vector) and two FMA units. What is its double-precision peak?"
  options: ["12 GFLOP/s", "24 GFLOP/s", "48 GFLOP/s", "96 GFLOP/s"]
  answer: C
  solution: |
    1. Peak = clock x lanes x FMA units x 2 FLOP per FMA.
    2. $3 \times 4 \times 2 \times 2 = 48$ GFLOP/s.
    3. 12 forgets the two units and the factor 2 for FMA; 24 forgets one of them; 96 doubles the lane count (that would be AVX-512).
- q: "Which loops can be vectorised with 4 lanes without changing the result? Select all that apply."
  type: multi
  options: ["`a[i] = a[i+1] * 2`", "`a[i] = a[i-1] * 2`", "`a[i] = a[i-4] * 2`", "`a[i] = a[i-2] * 2`"]
  answer: [A, C]
  solution: |
    1. A reads ahead (anti-dependence): all lanes load before any store, the same values the sequential loop reads. Safe.
    2. B is a flow dependence of distance 1: lane 1 needs lane 0's new value. Unsafe.
    3. C has distance 4: the value read was written at least 4 iterations earlier, in an earlier vector. Safe for $w \le 4$.
    4. D has distance 2 < 4: unsafe.
- q: "Why does GCC refuse to vectorise `for (i...) s += x[i];` into lane-wise partial sums at plain `-O3`?"
  options: ["Because `s` is a scalar", "Because floating-point addition is not associative, so reordering changes the result", "Because the trip count is unknown", "Because `x` might alias `s`"]
  answer: B
  solution: |
    1. Partial sums per lane add the numbers in a different order.
    2. IEEE floating-point addition is not associative, so the rounded result can change; without permission (`-ffast-math` or `omp simd reduction`) the compiler must keep the order.
    3. A: scalars are reduced into vector lanes routinely. C: unknown trip counts are handled with remainder loops. D: possible, but `s` is a local variable whose address is not taken, so it cannot alias.
- q: "A vectorised loop with 8 lanes masks a branch whose expensive side is needed by 5% of elements, scattered at random, and skips that side when a vector's whole mask is false. What fraction of vector iterations execute the expensive side?"
  options: ["5%", "about 34%", "about 40%", "100%"]
  answer: B
  solution: |
    1. A vector needs the expensive side if at least one of its 8 lanes does.
    2. $P = 1 - (1 - 0.05)^8 = 1 - 0.95^8 \approx 1 - 0.663 = 0.337$.
    3. So about **34%**. 5% would hold only for one lane; 40% is $8 \times 5\%$, which double-counts vectors with several such lanes; 100% would be the case without the skip, when every vector computes both sides.
:::

## Exercises

:::exercise [easy] How much of the core does scalar code use?
Write `peak(ghz, lanes, fma_units)` returning the peak GFLOP/s of one core (2 FLOP per FMA), and
`scalar_fraction(lanes, fma_units)` returning the fraction of that peak reached by scalar code
doing one (non-fused) floating-point operation per cycle.

```python starter
def peak(ghz, lanes, fma_units):
    # your code here
    pass

def scalar_fraction(lanes, fma_units):
    # your code here
    pass
```

```python tests
assert peak(2.5, 8, 2) == 80.0
assert peak(3.0, 4, 2) == 48.0
assert abs(scalar_fraction(8, 2) - 1 / 32) < 1e-15
assert abs(scalar_fraction(2, 1) - 1 / 4) < 1e-15
```

:::solution
```python
def peak(ghz, lanes, fma_units):
    return ghz * lanes * fma_units * 2

def scalar_fraction(lanes, fma_units):
    return 1 / (lanes * fma_units * 2)
```
Scalar code without FMA does 1 FLOP per cycle, so its fraction is one over the number of FLOP
per cycle the vector units can do: 1/32 on an AVX-512 core with two FMA units. The factor of 32
is the reason vectorisation matters for compute-bound kernels.
:::
:::

:::exercise [easy] Peel, vector and remainder iterations
A compiler vectorises a loop over `n` doubles with `w` lanes. The array starts `misalign`
elements past a vector-aligned address (`0 <= misalign < w`), so it first runs a scalar **peel**
loop of `(w - misalign) % w` iterations to reach alignment (but never more than `n`), then full
vector iterations, then a scalar **remainder**. Write `split(n, w, misalign)` returning `(peel,
vector_iterations, remainder)`.

```python starter
def split(n, w, misalign):
    # your code here
    pass
```

```python tests
assert split(100, 4, 0) == (0, 25, 0)
assert split(100, 4, 1) == (3, 24, 1)
assert split(10, 8, 0) == (0, 1, 2)
assert split(5, 8, 3) == (5, 0, 0), "a short loop may never reach a vector iteration"
assert split(17, 8, 7) == (1, 2, 0)
```

:::solution
```python
def split(n, w, misalign):
    peel = min((w - misalign) % w, n)
    rest = n - peel
    return peel, rest // w, rest % w
```
After the peel, the remaining `rest` elements are aligned, so they split into `rest // w` full
vectors and `rest % w` leftovers. For short loops the scalar parts dominate: with `n = 10` and
`w = 8`, only 8 of 10 elements use the vector unit. That is one reason SIMD helps long inner
loops far more than short ones, and why loop interchange that makes the innermost loop the
longest one often helps.
:::
:::

:::exercise [medium] Emulate a SIMD reduction exactly
Write `simd_sum(x, w)` that returns the sum of the list `x` computed exactly as a typical
vectorised reduction does, in floating point:

1. keep `w` lane accumulators starting at 0.0; for each full chunk of `w` elements, add element
   `k` of the chunk to lane `k`;
2. combine the lanes **pairwise as a tree**: repeatedly add lane `k` and lane `k + half` for
   `half = w/2, w/4, ..., 1` (assume `w` is a power of two), leaving the total in lane 0;
3. add the leftover elements (fewer than `w`) to that total one by one, in order.

```python starter
def simd_sum(x, w):
    # your code here
    pass
```

```python tests
assert simd_sum([1.0, 2.0, 3.0, 4.0, 5.0], 4) == 15.0
assert simd_sum([], 8) == 0.0
def left_to_right(v):
    s = 0.0
    for t in v:
        s += t
    return s

x = [1e16, 1.0, -1e16, 1.0]
assert left_to_right(x) == 1.0, "sequential: 1e16 + 1 rounds back to 1e16, so one of the 1s is lost"
assert simd_sum(x, 2) == 2.0, "lanes: (1e16 - 1e16) + (1 + 1) = 2, the exact answer"
assert simd_sum(x, 4) == 2.0
import random
r = random.Random(5)
y = [r.random() for _ in range(1003)]
assert abs(simd_sum(y, 8) - sum(y)) < 1e-12
lanes = [left_to_right(y[k:1000:4]) for k in range(4)]
assert simd_sum(y, 4) == ((lanes[0] + lanes[2]) + (lanes[1] + lanes[3])) + y[1000] + y[1001] + y[1002]
```

:::hint
Make `lanes = [0.0] * w` and loop over the full chunks with `for start in range(0, full, w)`,
where `full = len(x) - len(x) % w`. For the tree: `half = w // 2; while half >= 1: for k in
range(half): lanes[k] += lanes[k + half]; half //= 2`. Then add `x[full:]` one at a time.
:::

:::solution
```python
def simd_sum(x, w):
    lanes = [0.0] * w
    full = len(x) - len(x) % w
    for start in range(0, full, w):
        for k in range(w):
            lanes[k] += x[start + k]
    half = w // 2
    while half >= 1:
        for k in range(half):
            lanes[k] += lanes[k + half]
        half //= 2
    total = lanes[0]
    for v in x[full:]:
        total += v
    return total
```
Trace the small example. Sequentially, `1e16 + 1.0` rounds back to `1e16` (doubles near
$10^{16}$ are 2 apart), so one of the 1s is lost and the result is 1. With two lanes, lane 0 holds
`x[0] + x[2] = 1e16 - 1e16 = 0` and lane 1 holds `x[1] + x[3] = 2`, and the tree gives 2, the
exact sum. The vectorised order is not "wrong", just different, and here it is better because the
two large numbers cancel before the small ones are added. On random data the two orders agree to
about $10^{-13}$ relative, which is why tests of vectorised and parallel codes must use
tolerances. (The tests use an explicit loop for the sequential sum because Python's built-in
`sum` has, since Python 3.12, used compensated summation for floats, and gets 2 here too.) The last test pins down the exact order of operations: lanes first, then the tree
`(lane0 + lane2) + (lane1 + lane3)`, then the leftovers.
:::
:::

:::exercise [medium] Masks instead of branches
The energy of a soft-sphere pair potential, for distance `r > 0` and cutoff `rc`, is
`(1 - r/rc)**2` if `r < rc` and `0` otherwise. Write a scalar version `energy_loop(r, rc)` (a
Python loop over a NumPy array) and a branch-free vectorised version `energy_vec(r, rc)` that uses
a mask, and returns the same array. Make sure `energy_vec` produces no warnings and no NaNs even
for very large `r`.

```python starter
import numpy as np

def energy_loop(r, rc):
    # your code here
    pass

def energy_vec(r, rc):
    # your code here
    pass
```

```python tests
import numpy as np
r = np.array([0.1, 0.5, 0.99, 1.0, 1.5, 1e300])
assert np.allclose(energy_loop(r, 1.0), [0.81, 0.25, 0.0001, 0.0, 0.0, 0.0])
assert np.allclose(energy_vec(r, 1.0), energy_loop(r, 1.0))
rr = np.random.default_rng(0).random(10_000) * 3
assert np.allclose(energy_vec(rr, 2.0), energy_loop(rr, 2.0))
assert energy_vec(rr, 2.0).shape == rr.shape
with np.errstate(all="raise"):
    energy_vec(r, 1.0)        # must not overflow or produce invalid values
```

:::hint
`np.where(r < rc, (1 - r / rc) ** 2, 0.0)` computes `(1 - r/rc)**2` for *every* element, and
for `r = 1e300` the square overflows. Clamp first: `s = np.minimum(r / rc, 1.0)` makes `1 - s`
zero outside the cutoff, so no mask is even needed. Or multiply by the boolean mask after clamping.
:::

:::solution
```python
import numpy as np

def energy_loop(r, rc):
    out = np.zeros(len(r))
    for i, ri in enumerate(r):
        if ri < rc:
            out[i] = (1 - ri / rc) ** 2
    return out

def energy_vec(r, rc):
    s = np.minimum(r / rc, 1.0)     # 1 outside the cutoff, so 1 - s is exactly 0 there
    return (1.0 - s) ** 2
```
A mask executes both sides of a branch for every lane, so the "inactive" side must also be safe:
here `(1 - r/rc)**2` overflows for huge `r`, and `np.where` would warn even though the value is
thrown away (in C under `-ffast-math`, such lanes can raise floating-point exceptions or produce
NaNs that leak through bugs). Rewriting the function so that one formula is correct everywhere,
here by clamping, is the cleanest if-conversion of all: no mask and no wasted side.
:::
:::

:::exercise [hard] A dependence checker
For loops of the form

```c
for (i = lo; i < hi; i++)  a[i] = a[i + d1] + a[i + d2] + ... + b[i];
```

with integer read offsets `ds`, write `is_safe(ds, w)` that returns `True` if executing the loop
in chunks of `w` lanes (all loads of a chunk before any store) always gives the same result as
the sequential loop. Then write `simd_execute(a, b, ds, w, lo, hi)` (on NumPy arrays, returning a
new array) so the tests can confirm your rule on random data.

```python starter
import numpy as np

def is_safe(ds, w):
    # your code here
    pass

def simd_execute(a, b, ds, w, lo, hi):
    # your code here
    pass
```

```python tests
import numpy as np

def sequential(a, b, ds, lo, hi):
    a = a.copy()
    for i in range(lo, hi):
        a[i] = sum(a[i + d] for d in ds) + b[i]
    return a

assert is_safe([1], 8) and is_safe([0], 8) and is_safe([2, 5], 4)
assert not is_safe([-1], 2)
assert is_safe([-4], 4) and not is_safe([-4], 8)
assert not is_safe([3, -2], 4) and is_safe([3, -2], 2)
assert is_safe([-1], 1), "one lane is just the sequential loop"
rng = np.random.default_rng(1)
a, b = rng.random(80), rng.random(80)
for ds in ([1], [-1], [-3], [-8], [2, -5], [0, -2], [4, -9]):
    for w in (2, 4, 8):
        same = np.array_equal(sequential(a, b, ds, 10, 70), simd_execute(a, b, ds, w, 10, 70))
        assert same == is_safe(ds, w), f"ds={ds}, w={w}: rule says {is_safe(ds, w)}, emulation says {same}"
```

:::hint
Only negative offsets read values written by *earlier* iterations. Offset `d < 0` reads the value
written `|d|` iterations earlier; within one chunk of `w` lanes, iterations up to `w - 1` apart
run together, so the loop is unsafe if any `d` satisfies `-w < d < 0`. For the emulation, compute
`vals = sum(a[idx + d] for d in ds) + b[idx]` for the whole chunk's indices `idx` before storing
`a[idx] = vals`.
:::

:::solution
```python
import numpy as np

def is_safe(ds, w):
    return all(not (-w < d < 0) for d in ds)

def simd_execute(a, b, ds, w, lo, hi):
    a = a.copy()
    for start in range(lo, hi, w):
        idx = np.arange(start, min(start + w, hi))
        vals = sum(a[idx + d] for d in ds) + b[idx]   # every lane loads ...
        a[idx] = vals                                 # ... before any lane stores
    return a
```
An offset `d >= 0` reads a value no earlier iteration has written yet (or, for `d = 0`, the
element's own old value), and SIMD reads it before the store too. An offset `d <= -w` reads a value
written in an earlier *chunk*, which has already been stored. Only `-w < d < 0` reads a value that,
sequentially, would have been written moments before, but that in SIMD is written by a lane of the
same chunk *after* the loads. This is the textbook dependence-distance test (Allen and Kennedy,
*Optimizing Compilers for Modern Architectures*); real compilers do the same analysis
symbolically, and give up when pointers or unknown offsets hide `d`.
:::
:::

:::exercise [hard] Mask or compact?
A loop over `n` elements does cheap work costing `C` per element; a fraction `p` of elements,
scattered at random, also need expensive work costing `E`. Compare three strategies (costs in the
same units, where one vector operation on `w` lanes costs the same as one scalar operation):

* `"scalar"`: `n * (C + p * E)`;
* `"masked"`: `n / w` vector iterations, each costing `C`, plus `E` if **any** of its lanes needs
  the expensive work, so the expected cost is `(n / w) * (C + (1 - (1 - p) ** w) * E)`;
* `"compact"`: one vector pass over everything doing the cheap work and building the index list,
  `(n / w) * (C + K)`, then a dense vector loop over the `p * n` selected elements, `(p * n / w) *
  E`, where `K` is the cost per vector of compaction.

Write `costs(n, p, w, C, E, K)` returning a dict with the three expected costs and
`best(n, p, w, C, E, K)` returning the name of the cheapest. Also write `masked_simulated(mask,
w, C, E)` that returns the actual masked cost for a given boolean NumPy array `mask` (length a
multiple of `w`), so you can check the formula by simulation.

```python starter
import numpy as np

def costs(n, p, w, C, E, K):
    # your code here
    pass

def best(n, p, w, C, E, K):
    # your code here
    pass

def masked_simulated(mask, w, C, E):
    # your code here
    pass
```

```python tests
import numpy as np
c = costs(800, 0.1, 8, 1.0, 50.0, 2.0)
assert abs(c["scalar"] - 800 * 6.0) < 1e-9
assert abs(c["masked"] - 100 * (1 + (1 - 0.9 ** 8) * 50)) < 1e-9
assert abs(c["compact"] - (100 * 3 + 80 / 8 * 50)) < 1e-9
assert best(800, 0.1, 8, 1.0, 50.0, 2.0) == "compact"
assert best(800, 0.9, 8, 1.0, 50.0, 8.0) == "masked", "most vectors need it anyway: costly compaction does not pay"
assert best(800, 0.0, 8, 1.0, 50.0, 2.0) == "masked"
c1 = costs(800, 0.01, 1, 1.0, 50.0, 2.0)
assert abs(c1["masked"] - c1["scalar"]) < 1e-9, "with one lane, masking is just the scalar loop"
rng = np.random.default_rng(0)
mask = rng.random(800_000) < 0.05
sim = masked_simulated(mask, 8, 1.0, 20.0)
pred = costs(800_000, 0.05, 8, 1.0, 20.0, 0.0)["masked"]
assert abs(sim - pred) / pred < 0.01, f"simulation {sim} vs formula {pred}"
assert masked_simulated(np.array([True] + [False] * 7), 8, 1.0, 20.0) == 21.0
```

:::hint
For the simulation, reshape the mask to `(-1, w)` and use `.any(axis=1)` to find vectors that
need the expensive path; the cost is `C` per vector plus `E` per such vector.
:::

:::solution
```python
import numpy as np

def costs(n, p, w, C, E, K):
    return {
        "scalar": n * (C + p * E),
        "masked": (n / w) * (C + (1 - (1 - p) ** w) * E),
        "compact": (n / w) * (C + K) + (p * n / w) * E,
    }

def best(n, p, w, C, E, K):
    c = costs(n, p, w, C, E, K)
    return min(c, key=c.get)

def masked_simulated(mask, w, C, E):
    vectors = mask.reshape(-1, w)
    need = vectors.any(axis=1)
    return len(vectors) * C + need.sum() * E
```
With 10% of elements needing the expensive work and 8 lanes, 57% of vectors pay for it when
masked, so compacting first (at a modest extra cost) wins. With 90%, almost every vector needs the
expensive path anyway; compaction still saves the 10% of wasted lanes, but if building the index
list costs more than that saving (here $K = 8$), masking wins. With one lane, masking *is* the
scalar loop: the model reduces correctly. The simulation agrees with the formula to well under 1%, which
confirms the independence assumption for randomly scattered elements; clustered data (all the
expensive elements together) makes masking much cheaper, which is why sorting by the branch
condition is another classic trick.
:::
:::

:::summary
- **SIMD** units apply one instruction to $w$ **lanes** at once (2 to 8 doubles on current CPUs; more for floats). With FMA, peak = clock x lanes x FMA units x 2; scalar code uses a few percent of it.
- Get SIMD from **auto-vectorisation** (`-O3 -march=native`), from `#pragma omp simd`, or from intrinsics; in Python, from NumPy's ufuncs. Read the compiler's report (`-fopt-info-vec-all`), and confirm with timings.
- A loop is safe to vectorise unless a value written by an earlier iteration fewer than $w$ steps back is read: a **flow dependence of distance < w**. Aliasing pointers hide distances; `restrict` and `omp simd` remove the doubt.
- Vectorised **reductions** use per-lane partial sums, which reorders floating-point additions. Permit it per loop with `#pragma omp simd reduction(+:s)`, not globally with `-ffast-math`; compare results with tolerances.
- **Branches become masks**: both sides run on every lane. When the expensive side is rare, **compaction** may beat masking; model it.
- Feed the vector units with **structures of arrays**, unit-stride inner loops, aligned data and long inner loops; avoid gathers, calls the compiler cannot see, and early exits.
- SIMD raises the compute roof; it does nothing for loops that are memory-bound.
:::
