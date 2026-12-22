---
title: "The memory hierarchy in practice"
minutes: 95
objectives:
  - "Quote the rough latency, bandwidth and size of each level of the memory hierarchy, and compute an average memory access time"
  - "Measure cache effects from Python: working-set size, access order, stride and random access"
  - "Count cache misses of a loop nest with a cache simulator, and choose loop orders and data layouts that reuse cache lines"
  - "Apply cache blocking (tiling) to transposes and matrix products, and choose a tile size from the cache size"
  - "Explain pages, TLBs, NUMA and first-touch placement, and how they affect multi-core codes"
---

Here are two C loops that compute exactly the same matrix product, $C = AB$ for $1024 \times
1024$ matrices, with exactly the same arithmetic in exactly the same order. The only difference
is the order of the two inner loops. On the machine we used, one takes 4.1 seconds and the other
0.43 seconds. Nothing in an introductory algorithms course explains a factor of ten between two
$O(n^3)$ programs that do identical work. The explanation is the memory hierarchy: the processor
can do arithmetic far faster than memory can deliver numbers, and the hardware hides that gap
with caches that reward some access patterns and punish others. Lesson 1 showed that most
scientific kernels are memory-bound. This lesson shows how to make them move fewer bytes.

```c
/* loop_order.c: gcc -O2 loop_order.c -o loop_order && ./loop_order */
#include <stdio.h>
#include <time.h>
#define N 1024
static double A[N][N], B[N][N], C[N][N];

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}

int main(void) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) { A[i][j] = 1.0 / (i + j + 1); B[i][j] = i - j; }

    double t0 = now();
    for (int i = 0; i < N; i++)                 /* ijk: B is walked down a column */
        for (int j = 0; j < N; j++) {
            double s = 0.0;
            for (int k = 0; k < N; k++) s += A[i][k] * B[k][j];
            C[i][j] = s;
        }
    double t1 = now();
    double check = C[N / 2][N / 3];

    for (int i = 0; i < N; i++) for (int j = 0; j < N; j++) C[i][j] = 0;
    double t2 = now();
    for (int i = 0; i < N; i++)                 /* ikj: every inner access runs along a row */
        for (int k = 0; k < N; k++) {
            double a = A[i][k];
            for (int j = 0; j < N; j++) C[i][j] += a * B[k][j];
        }
    double t3 = now();
    printf("ijk: %.2f s   ikj: %.2f s   (same result: %d)\n", t1 - t0, t3 - t2, check == C[N/2][N/3]);
    return 0;
}
```

```text
ijk: 4.14 s   ikj: 0.43 s   (same result: 1)
```

## The hierarchy in numbers

A modern processor core can start several floating-point operations every cycle, roughly every
0.3 nanoseconds. Fetching one number from main memory takes about 80 to 100 ns, hundreds of
cycles. To bridge the gap, a computer has a **memory hierarchy**: a few small, fast memories close
to each core, backed by larger, slower ones.

| Level | Typical size | Latency | Bandwidth (one core) |
|---|---|---|---|
| Registers | a few hundred bytes | 0 cycles | many per cycle |
| L1 data cache | 32-64 KB per core | about 4-5 cycles (1-2 ns) | 100s of GB/s |
| L2 cache | 0.5-2 MB per core | about 12-16 cycles (4-5 ns) | 50-100 GB/s |
| L3 (last-level) cache | 16-256 MB, shared | about 40-70 cycles (10-20 ns) | 20-50 GB/s |
| Main memory (DRAM) | 100s of GB per node | 80-120 ns | 10-20 GB/s; 200-400 GB/s for the whole socket |
| Another node, over the network | (lesson 5) | 1-2 microseconds | 10-50 GB/s |
| Parallel file system | petabytes | milliseconds | (lesson 7) |

The numbers vary between machines, but the *ratios* are stable and are what you design for. Two
facts dominate everything:

* Data moves between memory and caches in fixed-size blocks called **cache lines**, 64 bytes on
  almost all CPUs (8 doubles). Asking for one double brings its 7 neighbours along for free.
* When a cache is full, bringing in a new line evicts an old one, usually the **least recently
  used** (**LRU**) one, or an approximation of it.

A program runs fast when it has **locality**:

* **Spatial locality**: after using an address, it soon uses nearby addresses (the rest of the
  cache line).
* **Temporal locality**: after using an address, it soon uses the *same* address again, while
  the line is still cached.

When a load finds its line in a cache it is a **hit**; otherwise it is a **miss** and the line
comes from the next level down. The **average memory access time** with one cache is

$$ \text{AMAT} = t_{\text{hit}} + m \cdot t_{\text{miss penalty}}, $$

where $m$ is the **miss rate**. With a 1 ns hit, a 100 ns penalty and a 5% miss rate, AMAT is
6 ns: the 5% of misses cost five times as much as the 95% of hits. For several levels the formula
nests: $t_{L1} + m_1 (t_{L2} + m_2 (t_{L3} + m_3\, t_{\text{mem}}))$.

Misses are often sorted into three Cs: **compulsory** misses (the first touch of a line, which no
cache avoids), **capacity** misses (the data you are reusing is larger than the cache) and
**conflict** misses (too many lines map to the same place in a cache with limited
**associativity**, even though the cache is not full).

## Seeing the hierarchy from Python

You can see the cache sizes of the machine you are using by summing arrays of increasing size
many times. While the array fits in a cache level, the sum streams from that level; once it
outgrows it, the rate drops to the next level's bandwidth.

```python run
import time
import numpy as np

def best_time(f, repeat=3):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

total = 2**23                                   # same number of elements summed for every size
for kb in [16, 64, 256, 1024, 4096, 16384, 65536]:
    n = kb * 1024 // 8
    a = np.ones(n)
    reps = max(1, total // n)
    def f():
        for _ in range(reps):
            a.sum()
    t = best_time(f)
    print(f"working set {kb:6d} KB: {8 * n * reps / t / 1e9:6.1f} GB/s")
```

On most machines the rate is highest for arrays of tens to hundreds of kilobytes (L1 and L2),
drops once the array passes the L2 size, and drops again past the L3 size, to the DRAM bandwidth.
For the smallest sizes NumPy's fixed overhead per call (about a microsecond) hides the true L1
speed: one more reason to measure realistic sizes.

**Bandwidth** and **latency** are different limits. Summing an array in order is
bandwidth-bound: the hardware **prefetcher** notices the sequential pattern and fetches lines
before they are asked for. Visiting the same numbers in a random order defeats the prefetcher,
and each access pays a large part of the latency.

```python run
import time
import numpy as np

def best_time(f, repeat=3):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

rng = np.random.default_rng(1)
for kb in [32, 256, 2048, 16384, 32768]:
    n = kb * 1024 // 8
    x = rng.random(n)
    order = {"in order": np.arange(n), "random": rng.permutation(n)}
    line = f"{kb:6d} KB:"
    for name, idx in order.items():
        reps = max(1, 2**21 // n)
        def f():
            for _ in range(reps):
                x[idx].sum()
        line += f"  {name} {best_time(f) / (n * reps) * 1e9:5.2f} ns/element"
    print(line)
```

The two orders cost about the same while the array fits in cache, and drift apart as it grows.
Random access does not cost the full 100 ns per element, because an out-of-order core keeps
around ten misses in flight at once (**memory-level parallelism**). Codes that chase pointers
(linked lists, trees, unstructured meshes with poor numbering) cannot do that, because each
address depends on the previous load, and they pay the whole latency every time.

## Cache lines, strides and data layout

Because memory moves in lines, **stride** matters. Summing every $k$-th element of a large array
touches $n/k$ elements, but as long as $k \le 8$ it still touches *every* cache line. So the time
hardly changes when you skip seven numbers out of eight:

```python run
import time
import numpy as np

def best_time(f, repeat=5):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

x = np.ones(2**22)                              # 32 MB, larger than most caches
for k in [1, 2, 4, 8, 16, 32]:
    v = x[::k]                                  # a strided view, no copy
    t = best_time(lambda: v.sum())
    print(f"stride {k:2d}: {v.size:8d} elements in {t * 1e3:6.2f} ms = {t / v.size * 1e9:5.2f} ns each")
```

The cost per element used grows almost in proportion to the stride: you pay for the whole line
and use one eighth of it. This is the whole story behind the opening example. In C (and NumPy's
default) a 2D array is stored in **row-major** order (C order): `A[i][j]` and `A[i][j+1]` are
neighbours in memory, `A[i][j]` and `A[i+1][j]` are a whole row apart. Fortran, MATLAB and Julia
use **column-major** order. A loop whose innermost index runs along a row has stride 1 in C;
the `ijk` loop reads `B[k][j]` with `k` innermost, stride $N$, a new cache line for every number.

```python run
import time
import numpy as np

def best_time(f, repeat=3):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

N = 2048
a = np.random.default_rng(0).random((N, N))     # C order: rows are contiguous
t_rows = best_time(lambda: [a[i, :].sum() for i in range(N)])
t_cols = best_time(lambda: [a[:, j].sum() for j in range(N)])
print(f"row by row:       {t_rows * 1e3:7.1f} ms")
print(f"column by column: {t_cols * 1e3:7.1f} ms  ({t_cols / t_rows:.0f}x slower)")
af = np.asfortranarray(a)                        # same numbers, column-major storage
print(f"columns of a Fortran-order copy: {best_time(lambda: [af[:, j].sum() for j in range(N)]) * 1e3:7.1f} ms")
```

The same idea governs how you store a collection of objects. An **array of structures** (**AoS**)
keeps each particle's fields together: `x y z m x y z m ...`. A **structure of arrays** (**SoA**)
keeps one array per field: `x x x ... y y y ...`. A loop that needs only the positions reads every
mass too in AoS layout (they share lines), but only the useful bytes in SoA. SoA is also what SIMD
units want (lesson 3) and what GPUs coalesce (dist-300 lesson 6). AoS wins only when every loop
uses every field of one object at once. NumPy structured arrays are AoS; separate NumPy arrays
are SoA.

## Counting misses with a cache simulator

Timings tell you *that* a loop is slow; a **cache simulator** tells you *why*, by replaying the
sequence of addresses the loop touches through a model cache and counting hits and misses. Tools
such as Valgrind's Cachegrind do this for real programs. A **set-associative** cache with $S$
sets and $W$ **ways** places line number $\ell$ in set $\ell \bmod S$, which holds at most $W$
lines, evicted in LRU order. ($W = 1$ is **direct-mapped**; $S = 1$ is **fully associative**.)
Here is a complete simulator in 20 lines.

```python run
class Cache:
    """An LRU set-associative cache that counts hits and misses."""
    def __init__(self, size=8 * 1024, line=64, ways=4):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]   # each set: line numbers, LRU first
        self.hits = self.misses = 0

    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block)
            self.hits += 1
        else:
            self.misses += 1
            if len(s) == self.ways:
                s.pop(0)                                # evict the least recently used line
        s.append(block)                                 # now the most recently used

c = Cache(size=1024, line=64, ways=2)
for addr in range(0, 4096, 8):          # stream through 4 KB of doubles in order
    c.access(addr)
print("sequential:", c.misses, "misses,", c.hits, "hits")   # one miss per 64-byte line
c = Cache(size=1024, line=64, ways=2)
for addr in range(0, 4096 * 8, 64):     # stride of one line: every access is a new line
    c.access(addr)
print("stride 64 bytes:", c.misses, "misses,", c.hits, "hits")
```

:::example Which loop order for a matrix product?
**Problem.** Count the cache misses of three loop orders of $C \mathrel{+}= AB$ for $48 \times 48$
double matrices (18 KB each) on an 8 KB, 4-way cache with 64-byte lines, and explain the ranking.

**Plan.** Lay out `A`, `B`, `C` one after another in row-major order, generate the addresses in
each loop order, and feed them to the simulator.

**Solution.**

```python run
class Cache:
    def __init__(self, size=8 * 1024, line=64, ways=4):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]
        self.hits = self.misses = 0
    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block); self.hits += 1
        else:
            self.misses += 1
            if len(s) == self.ways:
                s.pop(0)
        s.append(block)

def matmul_misses(n, order, cache):
    A, B, C = 0, 8 * n * n, 16 * n * n          # base addresses, one matrix after another
    at = lambda base, i, j: base + 8 * (i * n + j)
    acc = cache.access
    if order == "ijk":
        for i in range(n):
            for j in range(n):
                for k in range(n):
                    acc(at(A, i, k)); acc(at(B, k, j))
                acc(at(C, i, j))
    elif order == "ikj":
        for i in range(n):
            for k in range(n):
                acc(at(A, i, k))
                for j in range(n):
                    acc(at(B, k, j)); acc(at(C, i, j))
    elif order == "jki":
        for j in range(n):
            for k in range(n):
                acc(at(B, k, j))
                for i in range(n):
                    acc(at(A, i, k)); acc(at(C, i, j))
    return cache.misses, cache.hits

n = 48
print(f"compulsory misses: {3 * n * n * 8 // 64}")
for order in ["ijk", "ikj", "jki"]:
    m, h = matmul_misses(n, order, Cache())
    print(f"{order}: {m:7d} misses, miss rate {m / (m + h):6.1%}")
```

1. `ikj` is best: in the inner loop `B[k][j]` and `C[i][j]` both run along rows (stride 1), so
   each line brings 8 useful numbers. It misses about once per 8 accesses of each stream.
2. `ijk` is in the middle: `A[i][k]` is stride 1, but `B[k][j]` walks down a column, one new
   line per access. Neighbouring columns reuse those lines only if all 48 of them survive in the
   cache until `j` moves on, and here they partly do.
3. `jki` is worst by far: both `A[i][k]` and `C[i][j]` walk down columns in the inner loop, so
   both streams miss on almost every access.

**Check.** Every order needs at least the 864 compulsory misses (three matrices of 288 lines).
The ranking matches the C timings in the opening: the order whose inner loop runs along rows
wins. Compilers sometimes interchange loops for you, but only when they can prove it is safe;
do not count on it.
:::

## Cache blocking

Loop order fixes *spatial* locality. For *temporal* locality the trick is **cache blocking**, or
**tiling**: split the iteration space into tiles small enough that the data a tile uses stays in
cache while it is reused, and finish all the work on one tile before moving on.

A matrix **transpose** shows the problem in its purest form. Reading `A` by rows means writing
`B = A.T` by columns, or the other way round: one of the two is always strided. Within a $t
\times t$ tile, though, both the $t$ rows read and the $t$ columns written fit in cache, so each
line is fully used before it is evicted.

:::example A blocked transpose with NumPy
**Problem.** Transpose a $2048 \times 2048$ matrix (32 MB) into a preallocated array, naively
and tile by tile, and find the best tile size.

**Plan.** `np.copyto(b, a.T)` is the naive version: NumPy walks the strided view. The blocked
version loops over tiles in Python and lets NumPy copy each tile; the Python overhead is only
$(N/t)^2$ iterations.

**Solution.**

```python run
import time
import numpy as np

def best_time(f, repeat=3):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

N = 2048
a = np.random.default_rng(0).random((N, N))
b = np.empty_like(a)

def blocked(t):
    for i in range(0, N, t):
        for j in range(0, N, t):
            b[i:i + t, j:j + t] = a[j:j + t, i:i + t].T

t_copy = best_time(lambda: np.copyto(b, a))       # the speed of light: a plain copy
t_naive = best_time(lambda: np.copyto(b, a.T))
print(f"plain copy (no transpose): {t_copy * 1e3:6.1f} ms")
print(f"naive transpose:           {t_naive * 1e3:6.1f} ms")
for t in [16, 32, 64, 128, 256, 512]:
    print(f"blocked, tile {t:3d}:        {best_time(lambda: blocked(t)) * 1e3:6.1f} ms")
blocked(64)
print("correct:", np.array_equal(b, a.T))
```

1. The naive transpose is several times slower than a plain copy of the same bytes: one side
   of it always misses on every element.
2. Tiles of 64 or 128 elements are fastest here, several times faster than naive. Two $128 \times 128$ tiles of
   doubles take 256 KB, about the size of an L2 cache.
3. Very small tiles lose because the Python loop overhead (and NumPy's per-call overhead) is paid
   $(N/t)^2$ times; very large tiles lose because they no longer fit in cache.

**Check.** `np.array_equal(b, a.T)` confirms the blocked version is correct. The best blocked
time is still above the plain copy: the strided half of each tile costs something even in cache.
On your machine the best tile size may differ; the U-shaped curve will not.
:::

For the matrix product, tile all three loops. With tiles of size $t$, the inner three loops work
on a $t \times t$ block of each of `A`, `B` and `C`, so the rule of thumb is

$$ 3 t^2 \times 8 \text{ bytes} \le \text{cache size}, $$

often with some slack (half the cache) for conflict misses and other data. Each element brought
into cache is then used about $t$ times instead of once, and the arithmetic intensity of the
kernel rises from $O(1)$ to $O(t)$ FLOP per byte of memory traffic: tiling moves a kernel along
the roofline from the memory-bound region towards the compute-bound one. Optimised BLAS
libraries (OpenBLAS, BLIS, Intel MKL) tile for every level at once, registers, L1, L2 and L3,
which is how they reach 90% of peak. The same idea, applied over time steps instead of loops,
gives **temporal blocking** of stencils: advance a tile several time steps while it is in cache.

```python run
class Cache:
    def __init__(self, size=8 * 1024, line=64, ways=4):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]
        self.hits = self.misses = 0
    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block); self.hits += 1
        else:
            self.misses += 1
            if len(s) == self.ways:
                s.pop(0)
        s.append(block)

def blocked_matmul_misses(n, t, cache):
    A, B, C = 0, 8 * n * n, 16 * n * n
    acc = cache.access
    for ii in range(0, n, t):
        for kk in range(0, n, t):
            for jj in range(0, n, t):
                for i in range(ii, min(ii + t, n)):
                    for k in range(kk, min(kk + t, n)):
                        acc(A + 8 * (i * n + k))
                        for j in range(jj, min(jj + t, n)):
                            acc(B + 8 * (k * n + j)); acc(C + 8 * (i * n + j))
    return cache.misses

n = 48
for t in [4, 8, 16, 24, 48]:
    fits = "fits" if 3 * t * t * 8 <= 8 * 1024 else "too big"
    print(f"tile {t:2d} (3 tiles = {3 * t * t * 8 / 1024:5.1f} KB, {fits:7}): {blocked_matmul_misses(n, t, Cache()):6d} misses")
```

The 8 KB cache holds three $16 \times 16$ tiles (6 KB) but not three $24 \times 24$ ones
(13.5 KB), and the miss count is lowest at $t = 16$, about 6.6 times below the unblocked `ikj`
order ($t = 48$, the whole matrix). The rule of thumb works.

## Beyond caches: pages, TLBs and NUMA

Two more parts of the hierarchy matter on HPC nodes.

**Pages and the TLB.** Programs use virtual addresses, which the hardware translates to physical
ones in **pages**, usually 4 KB. Recent translations are cached in a small **translation
lookaside buffer** (**TLB**) of a few thousand entries, covering only a few megabytes with 4 KB
pages. A code that jumps around a large array (large strides, random access, a transpose of a big
matrix) misses in the TLB as well as in the caches. **Huge pages** (2 MB or 1 GB), offered by
Linux as "transparent huge pages" and by many HPC systems as an option, cover far more memory per
TLB entry.

**NUMA.** A server node with two (or more) processor sockets has memory attached to each socket.
A core reaches its own socket's memory faster than the other socket's: the node has
**non-uniform memory access** (**NUMA**). Even one socket may be split into several NUMA domains.
Linux places a page in the memory of the core that **first touches** (writes) it. So if one
thread initialises a big array and then 64 threads compute on it, all the pages live next to one
socket and half the threads read remotely, through one link. The cure is to initialise data in
parallel, with the same loop schedule as the computation:

```c
/* first_touch.c: gcc -O2 -fopenmp first_touch.c -o first_touch */
#include <stdio.h>
#include <stdlib.h>
#include <omp.h>

int main(void) {
    const long n = 100000000;                 /* 800 MB per array */
    double *a = malloc(n * sizeof *a);        /* no physical pages yet */
    double *b = malloc(n * sizeof *b);

    /* First touch in parallel, with the same schedule as the compute loop:
       each thread's pages are placed in the memory next to its own core. */
    #pragma omp parallel for schedule(static)
    for (long i = 0; i < n; i++) { a[i] = 0.0; b[i] = 1.0; }

    double t0 = omp_get_wtime();
    #pragma omp parallel for schedule(static)
    for (long i = 0; i < n; i++) a[i] = 2.0 * b[i];
    double t = omp_get_wtime() - t0;
    printf("%d threads: %.1f GB/s\n", omp_get_max_threads(), 16.0 * n / t / 1e9);
    free(a); free(b);
    return 0;
}
```

```text
$ OMP_NUM_THREADS=1 ./first_touch
1 threads: 12.4 GB/s
$ OMP_NUM_THREADS=4 ./first_touch
4 threads: 29.9 GB/s
```

On this small four-core machine, four threads give 2.4 times the bandwidth of one, not 4: the
memory bus is shared and saturates. On a big node a memory-bound code typically saturates the
bandwidth of each socket with a quarter to a half of its cores, which is exactly what the roofline
predicts. Also pin threads to cores (`OMP_PROC_BIND=close` or `spread`, `OMP_PLACES=cores`), so
the operating system does not move a thread away from the memory it touched; lesson 7 shows how
SLURM does the same for MPI ranks.

:::warning Common mistakes
1. **Looping in the wrong order for the layout.** The innermost loop should run along the
   contiguous index: the last index in C and NumPy, the first in Fortran. A NumPy array created
   by `.T` or by Fortran code may not be in the order you assume; check `a.flags`.
2. **Counting elements instead of cache lines.** Skipping elements does not save memory traffic
   unless whole lines are skipped. Model cost in lines (or bytes moved), not in elements touched.
3. **Choosing a tile size from the whole cache.** Leave room: other data, conflict misses, and on
   shared caches other cores, all compete. Start from half the cache and measure.
4. **Array sizes that are large powers of two.** Rows of 4096 doubles are 32 KB apart, so a
   column of such a matrix maps all its lines to the same few cache sets: conflict misses.
   Padding each row by a few elements (a leading dimension of 4104 instead of 4096) fixes it.
5. **Serial initialisation of data for parallel loops.** First touch puts every page on one NUMA
   domain. Initialise in parallel with the same schedule.
6. **Believing a benchmark that fits in cache.** A kernel timed on a 1 MB array runs at cache
   speed; in production on a 10 GB array it will not. Measure at realistic sizes.
:::

:::quiz Quick check
- q: "A cache line is 64 bytes. How many distinct lines does summing `x[::4]` touch, for a 64 KB array of doubles that starts at a line boundary?"
  options: ["256", "1024", "2048", "8192"]
  answer: B
  solution: |
    1. The array is 65,536 bytes = 1,024 lines of 64 bytes.
    2. Stride 4 doubles = 32 bytes, so every line (8 doubles) contains 2 of the elements used.
    3. Every line is touched: **1,024** lines, the same as summing the whole array.
    4. 256 would be right only if the stride were 4 lines; 2,048 is the number of elements used, not lines; 8,192 is the number of doubles.
- q: "With L1 hit time 1 ns, L1 miss rate 10%, and every miss served from memory in 100 ns, what is the average memory access time?"
  options: ["10 ns", "11 ns", "101 ns", "1.1 ns"]
  answer: B
  solution: |
    1. AMAT $= t_{hit} + m \cdot t_{penalty} = 1 + 0.1 \times 100$.
    2. $= 1 + 10 = 11$ ns.
    3. A forgets the hit time; C treats every access as a miss; D uses the wrong penalty.
- q: "For a C array `double a[N][N]`, which loops have stride 1 in their innermost loop? Select all that apply."
  type: multi
  options: ["`for (i...) for (j...) s += a[i][j];`", "`for (j...) for (i...) s += a[i][j];`", "`for (i...) for (j...) a[j][i] = b[i][j];` (the read of b)", "`for (i...) for (j...) a[j][i] = b[i][j];` (the write of a)"]
  answer: [A, C]
  solution: |
    1. C is row-major: the last index is contiguous, so stride 1 means the innermost loop variable is the last index.
    2. A: `j` innermost, `a[i][j]`: last index, stride 1.
    3. B: `i` innermost, `a[i][j]`: first index, stride N.
    4. C: `j` innermost, `b[i][j]`: stride 1.
    5. D: `j` innermost, `a[j][i]`: first index, stride N. A transpose always has one strided side; tiling is the cure.
- q: "A matrix-product kernel is tiled with t x t tiles of doubles for a 256 KB cache. Using the rule 3 t^2 x 8 bytes <= half the cache, which is the largest power-of-two tile size?"
  options: ["32", "64", "128", "256"]
  answer: B
  solution: |
    1. Half the cache is 131,072 bytes.
    2. $t = 64$: $3 \times 4096 \times 8 = 98{,}304$ bytes: fits.
    3. $t = 128$: $3 \times 16384 \times 8 = 393{,}216$ bytes: does not fit even in the whole cache.
    4. So **64**. 32 fits too but is not the largest; 128 and 256 are too big.
:::

## Exercises

:::exercise [easy] Cache lines touched
Write `lines_touched(n, stride, elem=8, line=64, offset=0)` that returns how many distinct cache
lines are touched when you access `n` elements of size `elem` bytes with a stride of `stride`
elements, starting at byte address `offset`.

```python starter
def lines_touched(n, stride, elem=8, line=64, offset=0):
    # your code here
    pass
```

```python tests
assert lines_touched(8, 1) == 1, "8 doubles fill exactly one line"
assert lines_touched(8, 1, offset=8) == 2, "shifted by one double, they straddle two lines"
assert lines_touched(1024, 4) == 512
assert lines_touched(1024, 8) == 1024
assert lines_touched(1024, 16) == 1024, "beyond one element per line, every access is a new line"
assert lines_touched(100, 1, elem=4) == 7, "400 bytes of floats need 7 lines"
assert lines_touched(0, 1) == 0
```

:::solution
```python
def lines_touched(n, stride, elem=8, line=64, offset=0):
    return len({(offset + i * stride * elem) // line for i in range(n)})
```
Each access's line number is its byte address divided by the line size; a set counts distinct
ones. The two "fill one line" tests show why alignment matters: the same 8 doubles cost one line
or two depending on where they start, which is why high-performance codes align arrays to 64
bytes.
:::
:::

:::exercise [easy] Average memory access time for several levels
Write `amat(hit_times, miss_rates, memory_time)`. `hit_times[k]` is the hit time of cache level
`k` (L1 first) and `miss_rates[k]` the fraction of accesses *reaching level k* that miss there.
Accesses missing the last cache go to memory, taking `memory_time`.

```python starter
def amat(hit_times, miss_rates, memory_time):
    # your code here
    pass
```

```python tests
assert abs(amat([1], [0.1], 100) - 11) < 1e-12
assert abs(amat([1, 4], [0.1, 0.5], 100) - (1 + 0.1 * (4 + 0.5 * 100))) < 1e-12
assert abs(amat([1, 4, 15], [0.05, 0.4, 0.3], 90) - (1 + 0.05 * (4 + 0.4 * (15 + 0.3 * 90)))) < 1e-12
assert amat([2], [0.0], 100) == 2, "no misses, no memory time"
```

:::hint
Work from the bottom: start with `t = memory_time`, then for each level from the last to the
first, `t = hit_times[k] + miss_rates[k] * t`.
:::

:::solution
```python
def amat(hit_times, miss_rates, memory_time):
    t = memory_time
    for h, m in zip(reversed(hit_times), reversed(miss_rates)):
        t = h + m * t
    return t
```
The time of a miss at level $k$ is the AMAT of everything below it, so the formula nests and is
easiest to evaluate from the bottom up. With an L1 miss rate of 5%, an L2 miss rate of 40% and an
L3 miss rate of 30%, only 0.6% of accesses reach memory, yet they still add about 0.5 ns to an
average access of about 2 ns.
:::
:::

:::exercise [medium] A cache simulator that classifies misses
Write a class `Cache(size, line, ways)` with a method `access(addr)` that returns `True` for a
hit and `False` for a miss (LRU replacement, set index `line_number % number_of_sets`), and keeps
the counts `hits`, `misses` and `compulsory` (misses on a line never seen before).

```python starter
class Cache:
    def __init__(self, size, line, ways):
        # your code here
        pass

    def access(self, addr):
        # your code here
        pass
```

```python tests
c = Cache(256, 64, 2)                     # 4 lines in 2 sets of 2 ways
assert c.access(0) is False and c.access(8) is True, "same line: hit"
assert c.access(128) is False             # line 2 -> set 0
assert c.access(256) is False             # line 4 -> set 0, evicts line 0 (LRU)
assert c.access(0) is False, "line 0 was evicted"
assert (c.hits, c.misses, c.compulsory) == (1, 4, 3)
c = Cache(256, 64, 2)
for a in [0, 128, 0, 256, 0]:             # keep reusing line 0: it stays most recently used
    c.access(a)
assert c.misses == 3 and c.hits == 2, "line 0 must survive because it was used recently"
d = Cache(256, 64, 1)                     # direct-mapped: 4 sets
for a in [0, 256, 0, 256]:                # lines 0 and 4 both map to set 0
    d.access(a)
assert d.misses == 4 and d.compulsory == 2, "two conflict misses"
```

:::hint
Store each set as a list of line numbers with the least recently used first. On a hit, move the
line to the end. On a miss, pop the first element if the set is full, then append. Keep a Python
`set` of every line ever seen to count compulsory misses.
:::

:::solution
```python
class Cache:
    def __init__(self, size, line, ways):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]
        self.seen = set()
        self.hits = self.misses = self.compulsory = 0

    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block)
            s.append(block)
            self.hits += 1
            return True
        self.misses += 1
        if block not in self.seen:
            self.compulsory += 1
            self.seen.add(block)
        if len(s) == self.ways:
            s.pop(0)
        s.append(block)
        return False
```
The direct-mapped test shows a pure **conflict** miss: the cache has four lines and holds only
two, yet they evict each other because they share a set. The same pattern with 2 ways would hit.
Misses that are neither compulsory nor conflict are capacity misses; separating those exactly
needs a fully associative cache of the same size run alongside.
:::
:::

:::exercise [medium] Choosing a tile size
Write `tile_size(cache_bytes, arrays=3, elem=8, fill=0.5)` returning the largest power of two
`t` such that `arrays` tiles of `t x t` elements of `elem` bytes fit in `fill` times the cache.
Then write `reuse(n, t)`: in a tiled $n \times n$ matrix product, each tile of `A` is loaded
`n // t` times in total; return how many times on average each element loaded from memory into
cache is used by multiply-adds, which is $2n^3 / (\text{number of element loads})$ where the
loads are `3 * n * n * (n // t)` (count each of A, B, C tile loads the same way).

```python starter
def tile_size(cache_bytes, arrays=3, elem=8, fill=0.5):
    # your code here
    pass

def reuse(n, t):
    # your code here
    pass
```

```python tests
assert tile_size(32 * 1024) == 16
assert tile_size(256 * 1024) == 64
assert tile_size(2 * 1024 * 1024) == 128
assert tile_size(32 * 1024, arrays=2, elem=4, fill=1.0) == 64
assert abs(reuse(1024, 64) - 2 * 1024**3 / (3 * 1024**2 * 16)) < 1e-9
assert reuse(1024, 32) < reuse(1024, 64) < reuse(1024, 128)
```

:::solution
```python
def tile_size(cache_bytes, arrays=3, elem=8, fill=0.5):
    t = 1
    while arrays * (2 * t) ** 2 * elem <= fill * cache_bytes:
        t *= 2
    return t

def reuse(n, t):
    loads = 3 * n * n * (n // t)
    return 2 * n**3 / loads
```
`reuse(n, t)` simplifies to $2t/3$: every element brought into cache is used about $t$ times, so
the arithmetic intensity of the tiled kernel grows linearly with the tile size. With half the cache as the
budget, a 32 KB L1 gives $t = 16$, a 256 KB L2 $t = 64$ and a 2 MB L2 $t = 128$. (The untiled case $t = n$ has the formula's best
value but is not realistic: the whole matrix does not fit in cache, so the loads count is far
too optimistic. The model holds only while the tiles fit.)
:::
:::

:::exercise [hard] Misses of a naive and a blocked transpose
Using the `Cache` class given in the starter, write `transpose_misses(n, tile, cache)` that
replays the addresses of `B = A.T` for $n \times n$ doubles, with `A` at address 0 and `B` at
address `8 * n * n`, both row-major. For each element read `A[j][i]` and then write `B[i][j]`.
With `tile = n` use the naive order (`i` outer, `j` inner); otherwise loop over `t x t` tiles
`(ii, jj)` and inside each tile over `i` then `j`. Return the number of misses.

```python starter
class Cache:
    def __init__(self, size=8192, line=64, ways=4):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]
        self.hits = self.misses = 0
    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block); self.hits += 1
        else:
            self.misses += 1
            if len(s) == self.ways:
                s.pop(0)
        s.append(block)

def transpose_misses(n, tile, cache):
    # your code here
    pass
```

```python tests
naive = transpose_misses(64, 64, Cache())
assert naive == 4096 + 512, f"every read misses, writes miss once per line: got {naive}"
best = min(transpose_misses(64, t, Cache()) for t in (4, 8, 16))
assert best == 1024, f"a good tile reaches the 1024 compulsory misses, got {best}"
assert transpose_misses(64, 8, Cache()) == 1024
assert transpose_misses(64, 32, Cache()) > transpose_misses(64, 8, Cache()), "tiles that do not fit lose"
```

:::hint
Address of `A[j][i]` is `8 * (j * n + i)`, of `B[i][j]` is `8 * n * n + 8 * (i * n + j)`.
For the tiled version: `for ii in range(0, n, tile): for jj in range(0, n, tile): for i in
range(ii, ii + tile): for j in range(jj, jj + tile): ...`. A $t \times t$ tile needs $t$ lines of
`A` and $t$ lines of `B` (once $t \ge 8$), so it fits an 8 KB cache of 128 lines only if $2t$ is
well below 128; set conflicts make it tighter.
:::

:::solution
```python
class Cache:
    def __init__(self, size=8192, line=64, ways=4):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]
        self.hits = self.misses = 0
    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block); self.hits += 1
        else:
            self.misses += 1
            if len(s) == self.ways:
                s.pop(0)
        s.append(block)

def transpose_misses(n, tile, cache):
    A, B = 0, 8 * n * n
    for ii in range(0, n, tile):
        for jj in range(0, n, tile):
            for i in range(ii, min(ii + tile, n)):
                for j in range(jj, min(jj + tile, n)):
                    cache.access(A + 8 * (j * n + i))
                    cache.access(B + 8 * (i * n + j))
    return cache.misses
```
With `tile = n` the loops reduce to the naive order. Then the reads of `A` go down a column: 64
different lines per column, and because each row is exactly 512 bytes long they all fall into
just 4 of the cache's 32 sets (the power-of-two trap from the common mistakes). The 16 lines those
sets can hold are evicted long before the next column needs them, so every one of the 4,096 reads
misses, while the writes of `B` run along rows and miss once per 8 elements
(512). With $8 \times 8$ tiles each tile touches exactly 8 lines of `A` and 8 of `B`, every line
is used fully before eviction, and the count drops to the **compulsory** minimum of 1,024 (two
arrays of 512 lines). Tiles of 16 already suffer conflict misses (1,352) and tiles of 32 thrash completely. Try a 4 KB
cache: even $8 \times 8$ tiles then lose some lines to conflicts, and storing each row with 8 unused
padding elements (a leading dimension of 72 instead of 64) brings the $8 \times 8$ tiles back to
the compulsory 1,024 misses. The `tile = n` loop and the
naive loop are the same code: tiling is just a reordering of the same iterations.
:::
:::

:::exercise [hard] A cache-oblivious transpose
Choosing a tile size needs the cache size. A **cache-oblivious** algorithm (Frigo, Leiserson,
Prokop and Ramachandran, 1999) needs none: recursively split the larger dimension of the
sub-matrix in half until it is tiny, so that at *some* level of the recursion the pieces fit in
*every* cache. Write `oblivious_order(n, base=4)` that returns the list of `(i, j)` pairs in the
order a recursive transpose visits them: the routine `rec(i0, i1, j0, j1)` visits all pairs
directly (row by row) if both ranges have length at most `base`; otherwise it splits the longer
range (the `i` range on a tie) at its midpoint and recurses on the two halves, first half first.

```python starter
def oblivious_order(n, base=4):
    # your code here
    pass
```

```python tests
order = oblivious_order(8, base=4)
assert len(order) == 64 and len(set(order)) == 64, "every element exactly once"
assert order[:4] == [(0, 0), (0, 1), (0, 2), (0, 3)]
assert order[16] == (0, 4), "the top-left 4x4 block comes first, then the top-right"
assert set(oblivious_order(5, base=2)) == {(i, j) for i in range(5) for j in range(5)}

class Cache:
    def __init__(self, size, line=64, ways=4):
        self.line, self.ways = line, ways
        self.nsets = size // (line * ways)
        self.sets = [[] for _ in range(self.nsets)]
        self.misses = 0
    def access(self, addr):
        block = addr // self.line
        s = self.sets[block % self.nsets]
        if block in s:
            s.remove(block)
        else:
            self.misses += 1
            if len(s) == self.ways:
                s.pop(0)
        s.append(block)

def misses(order, n, size):
    c = Cache(size)
    for i, j in order:
        c.access(8 * (j * n + i)); c.access(8 * n * n + 8 * (i * n + j))
    return c.misses

n = 64
naive = [(i, j) for i in range(n) for j in range(n)]
rec = oblivious_order(n, base=4)
for size in (2048, 4096, 16384):
    assert misses(rec, n, size) < misses(naive, n, size) / 2, f"cache {size}: recursion should halve the misses"
```

:::hint
Write a nested function `rec(i0, i1, j0, j1)` that appends to a list. Base case: `if i1 - i0 <=
base and j1 - j0 <= base:` loop `for i in range(i0, i1): for j in range(j0, j1)`. Otherwise
split: if `i1 - i0 >= j1 - j0`, `m = (i0 + i1) // 2` and recurse on `(i0, m, j0, j1)` then `(m,
i1, j0, j1)`; else split `j` the same way. Start with `rec(0, n, 0, n)`.
:::

:::solution
```python
def oblivious_order(n, base=4):
    out = []
    def rec(i0, i1, j0, j1):
        if i1 - i0 <= base and j1 - j0 <= base:
            for i in range(i0, i1):
                for j in range(j0, j1):
                    out.append((i, j))
        elif i1 - i0 >= j1 - j0:
            m = (i0 + i1) // 2
            rec(i0, m, j0, j1)
            rec(m, i1, j0, j1)
        else:
            m = (j0 + j1) // 2
            rec(i0, i1, j0, m)
            rec(i0, i1, m, j1)
    rec(0, n, 0, n)
    return out
```
The recursion never mentions a cache size, yet the test shows it beats the naive order on caches
of 2, 4 and 16 KB alike: whatever the cache, some level of the recursion produces blocks that
fit, and everything inside such a block is cache-friendly. In practice cache-oblivious codes
still stop the recursion at a base block of a few dozen elements to avoid call overhead, and
carefully tuned cache-aware tiling (as in BLAS) is usually a little faster on a known machine.
The idea is valuable when a code must run well on many machines, or across several cache levels
at once.
:::
:::

:::summary
- Memory is a **hierarchy**: registers, L1, L2, L3, DRAM, other nodes, disks. Each level is roughly 3-10 times slower and larger than the one above. Design for the ratios.
- Data moves in **cache lines** of 64 bytes. **Spatial locality** uses the whole line; **temporal locality** reuses it before eviction. AMAT $= t_{hit} + m \cdot t_{penalty}$, nested for several levels.
- You can measure the hierarchy from Python: rates drop as the working set outgrows each cache; random order defeats the prefetcher; strides up to one line cost as much as reading everything.
- Make the innermost loop run along the contiguous index (row-major in C and NumPy, column-major in Fortran). Prefer **structure of arrays** for loops that use a few fields.
- A **cache simulator** replays addresses and counts compulsory, capacity and conflict misses; it explains timings that intuition cannot.
- **Cache blocking** (tiling) keeps a working set in cache while it is reused; choose $t$ so that the tiles fit in about half the cache. It raises arithmetic intensity, moving kernels right on the roofline. Cache-oblivious recursion does the same without knowing the cache size.
- Large strides and random access also miss in the **TLB**; huge pages help. On **NUMA** nodes, pages live where they are **first touched**: initialise in parallel and pin threads.
:::
