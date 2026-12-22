---
title: "Measuring performance"
minutes: 90
objectives:
  - "Time code reliably: choose the right clock, warm up, repeat, and report the minimum or median with its spread"
  - "Find the hotspots of a program with a profiler and read `ncalls`, `tottime` and `cumtime` correctly"
  - "Decide what to optimise with Amdahl's law applied to a profile, and re-profile after every change"
  - "Measure achieved FLOP/s and bandwidth, place kernels on a roofline for your own machine, and know when to stop"
---

A research student's particle simulation takes nine hours per run. Convinced that the force
calculation is the problem, they spend two weeks rewriting it in C and make it three times faster.
The next run takes eight hours and ten minutes. What went wrong? Nothing in the C code: the force
routine was only 15% of the run. The other 85% went on writing a text log of every particle at
every step and on a Python loop that updated velocities one particle at a time. Two minutes with a
profiler would have shown that. High-performance computing starts here, not with clever code but
with honest measurement: how long does the program take, where does the time go, and how close is
each part to what the hardware can do? This lesson gives you those three measurements. Every later
lesson in this module uses them.

## Wall-clock time, CPU time and noise

There are two different things you can mean by "how long it took":

* **Wall-clock time** (or **elapsed time**) is what a clock on the wall would show between start
  and finish. It includes waiting for the disk, the network, other programs and the operating
  system. It is what you, your supervisor and the cluster's accounting system care about.
* **CPU time** is the time a processor actually spent running *your* process. A program that
  waits for a file has little CPU time and a lot of wall time; a program using 8 threads fully
  for 10 seconds has 80 seconds of CPU time and 10 of wall time.

In Python, `time.perf_counter()` is the wall-clock timer to use: it is monotonic (never jumps back
when the system clock is adjusted) and has the finest resolution available. `time.process_time()`
gives CPU time. Never use `time.time()` for timing: it follows the system clock, which can be
adjusted while you measure.

A single measurement is not enough, because a modern computer is noisy. The first call of a
function pays one-off costs (loading code, allocating memory, filling caches), and later calls
can be disturbed by other processes, by the processor changing its clock speed, or by interrupts.
The standard recipe is:

1. **Warm up**: run the code once and throw the time away.
2. **Repeat**: time it several times. If one call is shorter than about a millisecond, time a
   batch of calls and divide, so that the timer's resolution and overhead do not dominate.
3. **Report** the **minimum** (the run least disturbed by noise, the best estimate of what the
   code itself costs) or the **median** (the typical run), together with the **spread**.

```python run
import time
import numpy as np

def bench(f, repeat=7, min_time=0.05):
    """Time f() robustly. Returns (best, median, spread%) in seconds per call."""
    f()                                         # 1. warm up
    number = 1                                  # 2. grow the batch until it is long enough
    while True:
        t0 = time.perf_counter()
        for _ in range(number):
            f()
        if time.perf_counter() - t0 >= min_time:
            break
        number *= 2
    times = []
    for _ in range(repeat):                     # 3. repeat the batch
        t0 = time.perf_counter()
        for _ in range(number):
            f()
        times.append((time.perf_counter() - t0) / number)
    times.sort()
    best, median = times[0], times[len(times) // 2]
    return best, median, 100 * (median - best) / best

x = np.random.default_rng(0).random(1_000_000)
for name, f in [("sum of 1e6 floats", lambda: x.sum()),
                ("sort of 1e6 floats", lambda: np.sort(x)),
                ("sum of 1e3 floats", lambda: x[:1000].sum())]:
    best, med, spread = bench(f)
    print(f"{name:20}: best {best * 1e6:9.1f} us, median {med * 1e6:9.1f} us, spread {spread:4.1f}%")

print("timer resolution:", time.get_clock_info("perf_counter").resolution, "s")
```

The standard library's `timeit` module does the same job (`timeit.repeat` with an automatic
`number`), and in a notebook `%timeit` wraps it. Writing `bench` yourself once is worth it,
because you will want the same discipline when you time a C program, an MPI job or a GPU kernel,
where no `%timeit` exists.

:::note Which number to report?
Use the **minimum** when you compare two versions of a kernel, because noise only ever adds time.
Use the **median** (or a distribution) when you describe what a user will experience, for
example a whole job on a shared cluster. Always say which one you report and how many runs it
came from. A speed-up of 1.05 with a 10% spread is not a speed-up.
:::

## Profiling: where does the time go?

A **profiler** measures how the run time of a program is divided among its parts. There are two
kinds:

* An **instrumenting** (or deterministic) profiler records every function call and return. Python's
  built-in `cProfile` is one. It gives exact call counts but adds a small cost to every call, so
  programs with millions of tiny calls are distorted.
* A **sampling** profiler interrupts the program many times a second and records where it is.
  It adds almost no overhead and works on optimised compiled code. `py-spy` and Scalene do this
  for Python; `perf` on Linux, gprof and Intel VTune do it for compiled code. HPC centres add
  tools such as HPCToolkit, Score-P, TAU and Arm MAP for parallel programs.

Here is a small 2D particle simulation written the way first versions often are: lists of lists
and plain Python loops. Let us profile it rather than guess.

```python run
import math, random, io, pstats
try:
    import cProfile as profiler        # the fast C version
except ImportError:
    import profile as profiler         # pure-Python fallback with the same interface

def make_particles(n, seed=1):
    rng = random.Random(seed)
    return [[rng.random() * 10, rng.random() * 10] for _ in range(n)]

def forces(pos):
    n = len(pos)
    f = [[0.0, 0.0] for _ in range(n)]
    for i in range(n):
        xi, yi = pos[i]
        for j in range(i + 1, n):
            dx = xi - pos[j][0]
            dy = yi - pos[j][1]
            r2 = dx * dx + dy * dy + 0.01          # softened distance squared
            inv = 1.0 / (r2 * math.sqrt(r2))
            f[i][0] += dx * inv; f[i][1] += dy * inv
            f[j][0] -= dx * inv; f[j][1] -= dy * inv
    return f

def step(pos, vel, dt, force_fn):
    f = force_fn(pos)
    for p, v, fi in zip(pos, vel, f):
        v[0] += dt * fi[0]; v[1] += dt * fi[1]
        p[0] += dt * v[0];  p[1] += dt * v[1]

def log_state(pos, t, lines):
    for i, p in enumerate(pos):
        lines.append(f"{t:.4f} {i:5d} {p[0]:.6e} {p[1]:.6e}")

def run(n=200, steps=5, dt=1e-4, force_fn=forces):
    pos = make_particles(n)
    vel = [[0.0, 0.0] for _ in range(n)]
    lines = []
    for s in range(steps):
        step(pos, vel, dt, force_fn)
        log_state(pos, s * dt, lines)
    return pos, lines

prof = profiler.Profile()
prof.enable()
run()
prof.disable()
out = io.StringIO()
pstats.Stats(prof, stream=out).sort_stats("tottime").print_stats(6)
print(out.getvalue())
```

Each row of the report is one function:

| Column | Meaning |
|---|---|
| `ncalls` | how many times it was called |
| `tottime` | time spent **in the function's own code**, excluding the functions it called |
| `percall` (first) | `tottime / ncalls` |
| `cumtime` | **cumulative** time: its own code plus everything it called |
| `percall` (second) | `cumtime / ncalls` |

Sort by `tottime` to find where the processor actually spends its effort (the **hotspots**);
sort by `cumtime` to see which high-level phase is expensive. Here `forces` dominates both: its
own loop body, plus about 100,000 calls of `math.sqrt` that show up as a separate row. `step`
has a large `cumtime` but a small `tottime`: it is expensive only because it calls `forces`.

:::tip Instrument your own regions
Large scientific codes rarely rely on a function profiler alone. They wrap each phase (`"forces"`,
`"halo exchange"`, `"output"`) in a named timer and print a table at the end of every run. It
costs nothing, survives compiler optimisation and parallel runs, and builds a performance history
of your code. A dozen lines of Python is enough:

```python run
import time
from contextlib import contextmanager
from collections import defaultdict

class Timers:
    def __init__(self):
        self.total = defaultdict(float)
        self.count = defaultdict(int)
    @contextmanager
    def region(self, name):
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.total[name] += time.perf_counter() - t0
            self.count[name] += 1
    def report(self):
        grand = sum(self.total.values())
        for name, t in sorted(self.total.items(), key=lambda kv: -kv[1]):
            print(f"{name:10} {self.count[name]:5d} calls {t * 1e3:8.2f} ms {100 * t / grand:5.1f}%")

timers = Timers()
for _ in range(50):
    with timers.region("compute"):
        s = sum(i * i for i in range(20_000))
    with timers.region("output"):
        text = " ".join(str(i) for i in range(2_000))
timers.report()
```
:::

## From profile to plan: Amdahl's law for optimisation

You met **Amdahl's law** in dist-300 as a limit on parallel speed-up. The same algebra decides
which optimisation is worth doing. If a part of the program takes a fraction $f$ of the run time
and you make that part $s$ times faster, the whole program becomes

$$ S = \frac{1}{(1 - f) + f/s} $$

times faster, and never more than $1/(1 - f)$ however large $s$ is. The student in the opening
had $f = 0.15$ and $s = 3$, so $S = 1/(0.85 + 0.05) = 1.11$: nine hours became eight.

| Fraction $f$ of the run | $s = 2$ | $s = 10$ | $s = \infty$ |
|---|---|---|---|
| 15% | 1.08 | 1.16 | 1.18 |
| 50% | 1.33 | 1.82 | 2.00 |
| 90% | 1.82 | 5.26 | 10.0 |
| 99% | 1.98 | 9.17 | 100 |

Two lessons follow. First, attack the **biggest** bucket. Second, the profile changes after every
improvement, so **re-profile after every change**: the second-biggest bucket becomes the biggest,
and the program is only as fast as its slowest remaining part. To make a code 100 times faster,
which is this module's project, every part that is more than 1% of the original run must be
made faster too.

The usual order of attack, from largest to smallest typical gain, is:

1. **A better algorithm** (an $O(N^2)$ pair search replaced by an $O(N)$ cell list, a dense solve by
   a sparse one). Gains can be unlimited.
2. **Doing less work**: avoid recomputation, avoid writing output nobody reads, use a cheaper data
   format.
3. **Moving the work out of the interpreter**: vectorise with NumPy (sci-200) or compile
   (lesson 4).
4. **Better use of one core**: caches (lesson 2) and SIMD (lesson 3).
5. **More cores, nodes and GPUs** (lessons 5 to 7, and dist-300).

:::example Optimise the particle code, guided by the profile
**Problem.** Make `run` from the previous section faster, measuring each step.

**Plan.** Profile, fix the biggest bucket, check the answer is unchanged, re-time the whole
program, re-profile, repeat.

**Solution.**

1. The profile said `forces` was about 95% of the run. Replace its double loop with NumPy
   broadcasting: one $N \times N$ array of $\Delta x$ and one of $\Delta y$ (sci-200 lesson 2).
2. Check that it gives the same forces (to rounding), then time the whole run, not just the
   function.

```python run
import math, random, time
import numpy as np

def make_particles(n, seed=1):
    rng = random.Random(seed)
    return [[rng.random() * 10, rng.random() * 10] for _ in range(n)]

def forces(pos):
    n = len(pos)
    f = [[0.0, 0.0] for _ in range(n)]
    for i in range(n):
        xi, yi = pos[i]
        for j in range(i + 1, n):
            dx = xi - pos[j][0]; dy = yi - pos[j][1]
            r2 = dx * dx + dy * dy + 0.01
            inv = 1.0 / (r2 * math.sqrt(r2))
            f[i][0] += dx * inv; f[i][1] += dy * inv
            f[j][0] -= dx * inv; f[j][1] -= dy * inv
    return f

def forces_np(pos):
    p = np.asarray(pos)
    dx = p[:, 0, None] - p[None, :, 0]          # N x N matrices of separations
    dy = p[:, 1, None] - p[None, :, 1]
    r2 = dx * dx + dy * dy + 0.01
    inv = 1.0 / (r2 * np.sqrt(r2))              # the diagonal has dx = dy = 0, so it adds nothing
    return np.stack([(dx * inv).sum(axis=1), (dy * inv).sum(axis=1)], axis=1).tolist()

def step(pos, vel, dt, force_fn):
    f = force_fn(pos)
    for p, v, fi in zip(pos, vel, f):
        v[0] += dt * fi[0]; v[1] += dt * fi[1]
        p[0] += dt * v[0];  p[1] += dt * v[1]

def log_state(pos, t, lines):
    for i, p in enumerate(pos):
        lines.append(f"{t:.4f} {i:5d} {p[0]:.6e} {p[1]:.6e}")

def run(n=400, steps=10, dt=1e-4, force_fn=forces):
    pos = make_particles(n)
    vel = [[0.0, 0.0] for _ in range(n)]
    lines = []
    for s in range(steps):
        step(pos, vel, dt, force_fn)
        log_state(pos, s * dt, lines)
    return pos, lines

pos = make_particles(400)
err = np.abs(np.array(forces(pos)) - np.array(forces_np(pos))).max()
print(f"largest force difference: {err:.2e}")

def best_of(f, repeat=3):
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

t_force_old = best_of(lambda: forces(pos))
t_force_new = best_of(lambda: forces_np(pos))
t_run_old = best_of(lambda: run(force_fn=forces))
t_run_new = best_of(lambda: run(force_fn=forces_np))
f = 10 * t_force_old / t_run_old                 # fraction of the run spent in forces
s = t_force_old / t_force_new
print(f"forces: {f:.0%} of the run, made {s:.1f}x faster")
print(f"Amdahl predicts {1 / ((1 - f) + f / s):.1f}x overall; measured {t_run_old / t_run_new:.1f}x")
```

3. The force function itself became several times faster, but the whole program gained less,
   exactly as Amdahl predicts from the measured $f$ and $s$. (Your numbers depend on your machine
   and on whether you run in the browser; the agreement between prediction and measurement is
   the point.)
4. Re-profiling now would show `step`'s particle-by-particle update, `log_state`'s string
   formatting and the conversions between lists and arrays near the top. The next move is to keep
   positions and velocities as NumPy arrays all the time, update them with whole-array
   operations, and log only every hundredth step, or in binary.

**Check.** The forces agree to about $10^{-13}$, far below anything physical, so the optimisation
did not change the science. Always run such a check: a fast wrong answer is worthless.
:::

## Speed of light: FLOP/s, bandwidth and a measured roofline

A profile tells you where the time goes, but not whether that time is reasonable. For that you
need the **speed of light** of each kernel: the best time the hardware could possibly achieve.
dist-300 lesson 2 introduced the **roofline model**. A kernel that does $W$ floating-point
operations (**FLOP**) and moves $Q$ bytes between memory and processor has **arithmetic
intensity** $I = W/Q$, and on a machine with peak compute rate $P$ (FLOP/s) and memory bandwidth
$B$ (bytes/s) it cannot run faster than

$$ T_{\min} = \max\!\left(\frac{W}{P}, \frac{Q}{B}\right), \qquad \text{attainable FLOP/s} = \min(P,\; I \cdot B). $$

The datasheet values of $P$ and $B$ are rarely reached. More useful is a roofline **measured on
your own machine**: $B$ from a simple streaming kernel (the **STREAM** benchmark of John McCalpin
is the classic) and $P$ from a well-tuned compute-bound kernel such as a large matrix product from
an optimised BLAS library. Let us measure both with NumPy, then place some kernels on the plot.

```python run
import time
import numpy as np
import matplotlib.pyplot as plt

def best_time(f, repeat=5):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

rng = np.random.default_rng(0)
n = 2_000_000
a, b, c = np.zeros(n), rng.random(n), rng.random(n)

# bandwidth: a copy reads 8 bytes and writes 8 bytes per element
t = best_time(lambda: np.copyto(a, b))
B = 16 * n / t
# compute: a matrix product does 2 m^3 flops on 3 m^2 numbers
m = 400
A, Bm = rng.random((m, m)), rng.random((m, m))
t = best_time(lambda: A @ Bm)
P = 2 * m**3 / t
print(f"measured bandwidth B = {B / 1e9:6.1f} GB/s")
print(f"measured peak      P = {P / 1e9:6.1f} GFLOP/s   ridge point {P / B:.2f} FLOP/byte")

kernels = {}                       # name -> (intensity, achieved FLOP/s)
t = best_time(lambda: b @ c)      # dot product: 2 flops per 16 bytes
kernels["dot"] = (2 / 16, 2 * n / t)
def triad():                       # a = b + 3c without temporaries: 2 flops, 24 bytes ideally
    np.multiply(c, 3.0, out=a); np.add(a, b, out=a)
t = best_time(triad)
kernels["triad"] = (2 / 24, 2 * n / t)
k = 2000                           # matrix-vector product: 2k^2 flops on 8k^2 bytes of matrix
M, v = rng.random((k, k)), rng.random(k)
t = best_time(lambda: M @ v)
kernels["matvec"] = (2 / 8, 2 * k * k / t)
kernels["matmul"] = (2 * m**3 / (3 * 8 * m * m), P)

for name, (I, perf) in kernels.items():
    roof = min(P, I * B)
    print(f"{name:7} I = {I:7.3f} FLOP/byte  achieved {perf / 1e9:7.2f} GFLOP/s  = {perf / roof:5.0%} of its roof")

Is = np.logspace(-2, 2, 200)
fig, ax = plt.subplots(figsize=(6, 4))
ax.loglog(Is, np.minimum(P, Is * B) / 1e9, "k-", label="measured roofline")
for name, (I, perf) in kernels.items():
    ax.loglog(I, perf / 1e9, "o", label=name)
ax.set_xlabel("arithmetic intensity (FLOP/byte)")
ax.set_ylabel("GFLOP/s")
ax.legend()
plt.show()
```

Read the output with the roof in mind:

* The matrix product has $I$ in the tens and is **compute-bound**. A good BLAS reaches most of the
  peak, which is why we used it to define $P$.
* The dot product, triad and matrix-vector product all have $I$ well below 1: they are
  **memory-bound**. Faster arithmetic would not help them at all; only moving fewer bytes would.
* Some of them may land *above* 100% of "their" roof (several times above, outside the
  browser). That is not magic but a measuring lesson. First, an optimised BLAS runs `b @ c` and
  `M @ v` on several cores, while `np.copyto` uses one, and one core alone cannot saturate the
  memory bus (dist-300 lesson 2 noted that bandwidth is shared by all the cores). Second, when a core writes to a cache line it usually reads the line from memory first
  (**write-allocate**), so our copy really moved 24 bytes per element, not 16, and $B$ came out
  low; read-only kernels like the dot product do not pay that tax. And on a machine with a large
  last-level cache, arrays of a few tens of megabytes partly fit in cache (lesson 2), whose
  bandwidth is much higher. A roofline is only as good as its byte count and its measured $B$:
for a fair roof, measure $B$ the same way the kernel runs (same number of cores, reads and writes).

:::example Is the NumPy stencil at the speed of light?
**Problem.** One Jacobi sweep of the heat equation on an $N \times N$ grid sets each interior
point to the average of its four neighbours. Written with NumPy slices it takes some time $t$.
Is it near the hardware's limit, and if not, why not?

**Plan.** Count the minimum work and traffic per grid point, compute the roofline time, and
compare with the measurement.

**Solution.**

1. Work: three additions and one multiplication, $W = 4$ FLOP per point.
2. Minimum traffic: read each value of `u` once (the neighbours are reused from cache) and write
   each value of `v` once, $Q = 16$ bytes per point. So $I = 0.25$ FLOP/byte: memory-bound on any
   machine.
3. Measure, and compare with the time to stream 16 bytes per point at the measured copy bandwidth.

```python run
import time
import numpy as np

def best_time(f, repeat=5):
    f()
    ts = []
    for _ in range(repeat):
        t0 = time.perf_counter(); f(); ts.append(time.perf_counter() - t0)
    return min(ts)

N = 1500
u = np.random.default_rng(0).random((N, N))
v = np.empty_like(u)
B = 16 * u.size / best_time(lambda: np.copyto(v, u))

def sweep():
    v[1:-1, 1:-1] = 0.25 * (u[:-2, 1:-1] + u[2:, 1:-1] + u[1:-1, :-2] + u[1:-1, 2:])

t = best_time(sweep)
pts = (N - 2) ** 2
t_light = 16 * pts / B
print(f"measured {t * 1e3:.2f} ms, speed of light {t_light * 1e3:.2f} ms -> {t_light / t:.0%} of the roof")
print(f"achieved {4 * pts / t / 1e9:.2f} GFLOP/s")
```

4. NumPy reaches only a modest fraction of the bandwidth roof. The reason is visible in the
   expression: each `+` makes a full-size **temporary array**, written to memory and read back by
   the next operation. The real traffic is several times the minimum of 16 bytes per point.

**Check.** If the temporaries are the problem, a version with fewer of them should be faster. You
can test that with the `out=` arguments of NumPy functions (an exercise in lesson 2); a compiled
loop that does all the work for a point at once (lesson 4) removes them entirely and gets close
to the roof. The roofline told you *how much* you can still gain and *what kind* of change will
gain it: fewer bytes, not fewer flops.
:::

## Hardware counters and knowing when to stop

Processors contain **hardware performance counters** that count events as the program runs:
cycles, instructions retired, cache misses at each level, branch mispredictions, floating-point
operations of each vector width. On Linux, `perf stat ./program` prints a summary; LIKWID and
the PAPI library give portable access, and the vendor tools (Intel VTune, AMD uProf, NVIDIA Nsight
for GPUs) build whole analyses on them. The derived numbers worth knowing are:

| Metric | What it tells you |
|---|---|
| **IPC** (instructions per cycle) | below about 1 on a modern core usually means the core is waiting, often for memory |
| cache misses per 1,000 instructions | high values point to poor locality (lesson 2) |
| branch mispredictions | data-dependent `if`s inside hot loops (lesson 3) |
| fraction of vector FLOP | whether the compiler vectorised the loop (lesson 3) |
| memory bandwidth used | how close a memory-bound kernel is to the roof |

So when should you stop optimising? Stop when the profile is flat (no part above a few percent),
when each hot kernel is near its roof, or when the gain is smaller than the time you would spend
getting it. A useful habit is to compute the **cost** in both directions: a job that runs 1,000
times a year at 2 hours each is worth a week of optimisation; a script you run twice is not.

:::warning Common mistakes
1. **Timing the first call only.** It includes warm-up costs and can be many times slower than
   the steady state, or, if the data was already in cache from building it, faster.
2. **Timing something that does not happen.** NumPy, compilers and GPUs may evaluate lazily or
   asynchronously. A GPU kernel launch returns immediately; you must synchronise before reading
   the clock (lesson 6). A C compiler may delete a loop whose result is never used.
3. **Optimising without a profile.** Intuition about hotspots is wrong surprisingly often,
   especially about input and output, memory allocation and conversions between data types.
4. **Profiling a toy input.** A problem that fits in cache, or that skips the expensive phase,
   gives a profile that does not match the production run. Profile a realistic size, if possible
   a scaled-down version of the real job.
5. **Trusting `cProfile` on tiny functions.** Its per-call overhead inflates functions that are
   called millions of times. Confirm with a sampling profiler or a manual timer.
6. **Forgetting to check correctness after each change.** Keep a reference result and compare
   with a tolerance (sci-200 lesson 6) after every optimisation.
:::

:::quiz Quick check
- q: "A profile shows `solve` with `tottime` 2 s and `cumtime` 40 s in a 50 s run. What does it mean?"
  options: ["`solve` itself is the hotspot", "Most of the 40 s is spent in functions that `solve` calls", "`solve` was called 20 times", "The profiler is broken: `cumtime` cannot exceed `tottime` by so much"]
  answer: B
  solution: |
    1. `tottime` counts only the function's own code: 2 s.
    2. `cumtime` adds everything it calls: 40 s.
    3. So 38 s are spent in callees. To find the real hotspot, sort by `tottime` or look at what `solve` calls.
    4. A is wrong (its own code is 4% of the run), C cannot be read from these numbers, and D is wrong because `cumtime` is always at least `tottime`.
- q: "Output takes 30% of a run. You make it 10 times faster and change nothing else. What is the overall speed-up?"
  options: ["10", "1.30", "1.37", "3.0"]
  answer: C
  solution: |
    1. Amdahl: $S = 1/((1-f) + f/s)$ with $f = 0.3$, $s = 10$.
    2. $S = 1/(0.7 + 0.03) = 1/0.73 \approx 1.37$.
    3. A ignores the 70% that did not change; B adds the fraction instead of applying the formula; D is unrelated.
- q: "Which timer should you use to measure the elapsed time of a piece of Python code?"
  options: ["`time.time()`", "`time.perf_counter()`", "`time.process_time()`", "`datetime.now()`"]
  answer: B
  solution: |
    1. `perf_counter` is monotonic and has the best resolution: the right tool for wall-clock intervals.
    2. `time.time()` and `datetime.now()` follow the system clock, which can be adjusted during the measurement, and are coarser.
    3. `process_time()` measures CPU time, not elapsed time; it misses waiting and counts every thread.
- q: "A kernel does 2 FLOP per 24 bytes on a machine with P = 1 TFLOP/s and B = 100 GB/s. Which statements are true? Select all that apply."
  type: multi
  options: ["It is memory-bound", "It can reach at most about 8.3 GFLOP/s", "Doubling the clock speed of the cores would roughly double its speed", "Moving fewer bytes per FLOP is the way to make it faster"]
  answer: [A, B, D]
  solution: |
    1. $I = 2/24 \approx 0.083$ FLOP/byte; the ridge point is $P/B = 10$. Since $I < 10$, it is memory-bound (A).
    2. Attainable rate $= \min(P, I B) = 0.083 \times 100 \text{ GB/s} \approx 8.3$ GFLOP/s (B).
    3. Faster arithmetic does not help a memory-bound kernel, so C is false.
    4. Raising $I$, by moving fewer bytes for the same work, raises the roof (D).
:::

## Exercises

:::exercise [easy] Amdahl for several optimisations
A profile splits a run into parts with fractions `fractions` (they sum to 1). You speed up part
`k` by the factor `speedups[k]` (1 means unchanged). Write `overall_speedup(fractions, speedups)`
that returns the speed-up of the whole program.

```python starter
def overall_speedup(fractions, speedups):
    # your code here
    pass
```

```python tests
assert abs(overall_speedup([0.15, 0.85], [3, 1]) - 1 / 0.9) < 1e-12, "the opening story: 1.11x"
assert abs(overall_speedup([1.0], [7]) - 7) < 1e-12
assert abs(overall_speedup([0.5, 0.3, 0.2], [10, 2, 1]) - 1 / (0.05 + 0.15 + 0.2)) < 1e-12
assert overall_speedup([0.6, 0.4], [1, 1]) == 1
```

:::solution
```python
def overall_speedup(fractions, speedups):
    new_time = sum(f / s for f, s in zip(fractions, speedups))
    return 1 / new_time
```
The old run time is 1 (in units of itself). Part $k$ now takes $f_k / s_k$, so the new run
time is $\sum_k f_k / s_k$ and the speed-up is its reciprocal. This is Amdahl's law with more
than two parts: unchanged parts ($s_k = 1$) keep their full fraction and soon dominate.
:::
:::

:::exercise [easy] Summarise repeated timings
Write `summarise(times)` that takes a list of at least one timing (seconds) and returns a tuple
`(best, median, spread)`, where `best` is the minimum, `median` the middle value (the mean of the
two middle values for an even count) and `spread` is `(median - best) / best` as a fraction.

```python starter
def summarise(times):
    # your code here
    pass
```

```python tests
assert summarise([2.0]) == (2.0, 2.0, 0.0)
b, m, s = summarise([1.2, 1.0, 1.1])
assert (b, m) == (1.0, 1.1) and abs(s - 0.1) < 1e-12
b, m, s = summarise([4.0, 1.0, 3.0, 2.0])
assert b == 1.0 and m == 2.5 and abs(s - 1.5) < 1e-12, "even count: mean of the two middle values"
assert summarise([1.0, 5.0, 1.0]) == (1.0, 1.0, 0.0), "one outlier does not move the median"
```

:::solution
```python
def summarise(times):
    t = sorted(times)
    n = len(t)
    best = t[0]
    if n % 2:
        median = t[n // 2]
    else:
        median = (t[n // 2 - 1] + t[n // 2]) / 2
    return best, median, (median - best) / best
```
Sorting once gives both statistics. The last test shows why the median is robust: one run
disturbed by another process (5.0) does not change it, while the mean would jump to 2.33.
:::
:::

:::exercise [medium] Pick the target from a profile
`rows` is a list of `(name, tottime)` pairs from a profile of a run lasting `total` seconds (the
`tottime`s may not add up to `total`; the rest is unaccounted overhead). Write `best_target(rows,
total)` that returns `(name, bound)`: the function with the largest `tottime`, and the largest
overall speed-up you could get by making that function infinitely fast. Then write
`needed_speedup(f, target)` that returns the factor $s$ by which a part taking fraction `f` must
be accelerated for the whole program to become `target` times faster, or `None` if that is
impossible.

```python starter
def best_target(rows, total):
    # your code here
    pass

def needed_speedup(f, target):
    # your code here
    pass
```

```python tests
rows = [("forces", 30.0), ("io", 12.0), ("update", 6.0)]
name, bound = best_target(rows, 50.0)
assert name == "forces"
assert abs(bound - 50 / 20) < 1e-12, "removing 30 s of 50 s leaves 20 s"
assert needed_speedup(0.6, 2.0) == 6.0 or abs(needed_speedup(0.6, 2.0) - 6.0) < 1e-9
assert needed_speedup(0.5, 2.0) is None, "a 50% part can give at most 2x, and only with s = infinity"
assert needed_speedup(0.5, 3.0) is None
assert abs(needed_speedup(0.9, 5.0) - 9.0) < 1e-9
```

:::hint
For `needed_speedup`, solve $1/((1-f) + f/s) = T$ for $s$: $f/s = 1/T - (1 - f)$. If the right
side is zero or negative, no finite $s$ works.
:::

:::solution
```python
def best_target(rows, total):
    name, t = max(rows, key=lambda r: r[1])
    return name, total / (total - t)

def needed_speedup(f, target):
    remaining = 1 / target - (1 - f)
    if remaining <= 1e-15:
        return None
    return f / remaining
```
With $f = 0.6$ and a target of 2, the new run must take 0.5 of the old; the untouched 40% leaves
0.1 for the accelerated part, so $s = 0.6/0.1 = 6$. With $f = 0.5$ the untouched half already
takes the whole budget: you would need an infinite speed-up. This is how to answer "can we make
it 100 times faster by just fixing this function?" before you start.
:::
:::

:::exercise [medium] Roofline times for common kernels
Write `roofline_time(flops, nbytes, P, B)` returning the roofline lower bound on run time, and
`kernel_counts(name, n)` returning `(flops, bytes)` for these double-precision kernels, assuming
every array is read or written exactly once from main memory:

* `"axpy"`: `y = a*x + y` on vectors of length `n` (2 FLOP per element; read x, read y, write y),
* `"dot"`: `x . y` for vectors of length `n` (2 FLOP per element, read two vectors),
* `"matvec"`: `y = A x` with an `n x n` matrix (count only the matrix traffic, $2n^2$ FLOP),
* `"matmul"`: `C = A B` with `n x n` matrices ($2n^3$ FLOP; read A and B, write C).

```python starter
def roofline_time(flops, nbytes, P, B):
    # your code here
    pass

def kernel_counts(name, n):
    # your code here
    pass
```

```python tests
assert kernel_counts("axpy", 10) == (20, 240)
assert kernel_counts("dot", 10) == (20, 160)
assert kernel_counts("matvec", 10) == (200, 800)
assert kernel_counts("matmul", 10) == (2000, 2400)
P, B = 1e12, 1e11
f, q = kernel_counts("axpy", 10**6)
assert abs(roofline_time(f, q, P, B) - 24e6 / 1e11) < 1e-15, "axpy is limited by bytes"
f, q = kernel_counts("matmul", 2000)
assert abs(roofline_time(f, q, P, B) - 2 * 2000**3 / 1e12) < 1e-12, "large matmul is limited by flops"
```

:::solution
```python
def roofline_time(flops, nbytes, P, B):
    return max(flops / P, nbytes / B)

def kernel_counts(name, n):
    if name == "axpy":
        return 2 * n, 3 * 8 * n
    if name == "dot":
        return 2 * n, 2 * 8 * n
    if name == "matvec":
        return 2 * n * n, 8 * n * n
    if name == "matmul":
        return 2 * n**3, 3 * 8 * n * n
    raise ValueError(name)
```
The bound is the larger of the compute time and the transfer time, because the two can overlap
but neither can be skipped. The intensities are 1/12, 1/8, 1/4 and $n/12$ FLOP/byte: the first
three are memory-bound on every current machine, and matmul crosses the ridge point once $n$ is a
few hundred. That is why "use matrix-matrix operations" (BLAS level 3) is the oldest advice in
numerical computing.
:::
:::

:::exercise [hard] A timing loop you can test
Timing code is itself code, and it can have bugs. Write `measure(f, clock, min_time)` that
returns the time per call of `f`, using only the function `clock()` to read time:

1. call `f()` once to warm up (not timed),
2. time batches of `number` calls, starting with `number = 1` and doubling it until one batch
   takes at least `min_time`,
3. return that batch's duration divided by `number`.

Because the clock is a parameter, the tests can use a fake clock whose time advances by a known
amount each time `f` runs.

```python starter
def measure(f, clock, min_time):
    # your code here
    pass
```

```python tests
class FakeMachine:
    """A clock that advances only when work() is called; the first call is slow (warm-up)."""
    def __init__(self, cost, first_cost):
        self.t, self.cost, self.first_cost, self.calls = 0.0, cost, first_cost, 0
    def clock(self):
        return self.t
    def work(self):
        self.t += self.first_cost if self.calls == 0 else self.cost
        self.calls += 1

m = FakeMachine(cost=1e-6, first_cost=1e-2)
r = measure(m.work, m.clock, 1e-3)
assert abs(r - 1e-6) < 1e-15, f"warm-up must not be counted, got {r}"
assert m.calls == 1 + (1 + 2 + 4 + 8 + 16 + 32 + 64 + 128 + 256 + 512 + 1024), "doubling until 1024 calls >= 1 ms"
m = FakeMachine(cost=0.5, first_cost=0.5)
assert measure(m.work, m.clock, 0.1) == 0.5
assert m.calls == 2, "one warm-up call and one timed batch of 1"
```

:::hint
Keep a loop: read `t0 = clock()`, call `f` `number` times, compute `dt = clock() - t0`; if
`dt >= min_time` return `dt / number`, otherwise double `number`. Do not read the clock inside the
batch: reading a real clock costs time too.
:::

:::solution
```python
def measure(f, clock, min_time):
    f()                                   # warm-up, not timed
    number = 1
    while True:
        t0 = clock()
        for _ in range(number):
            f()
        dt = clock() - t0
        if dt >= min_time:
            return dt / number
        number *= 2
```
Doubling reaches a long enough batch in $O(\log)$ steps, wasting at most about as much time as
the final batch. Real tools (`timeit.Timer.autorange`) do the same. The fake clock shows the
value of designing measurement code to be testable: the first test would fail for a version that
timed the warm-up call, because the 10 ms first call would swamp the 1 microsecond cost.
:::
:::

:::exercise [hard] Fit a roofline to measurements
You measured several kernels on a new machine. Each is `(name, intensity, gflops)`. Estimate the
machine's roofline as optimistically as the data allow: `B` (in GB/s) is the largest value of
`gflops / intensity` over the kernels, and `P` (in GFLOP/s) is the largest `gflops` measured.
Write `fit_roofline(points)` returning `(P, B)`, and `report(points)` returning a dict
`name -> (bound, fraction)` where `bound` is `"memory"` if the kernel's intensity is below the
ridge point `P / B` and `"compute"` otherwise, and `fraction` is `gflops / min(P, intensity * B)`.

```python starter
def fit_roofline(points):
    # your code here
    pass

def report(points):
    # your code here
    pass
```

```python tests
pts = [("stream", 0.083, 15.0), ("spmv", 0.15, 20.0), ("stencil", 0.5, 45.0),
       ("fft", 2.0, 120.0), ("dgemm", 30.0, 900.0)]
P, B = fit_roofline(pts)
assert P == 900.0
assert abs(B - 180.72289156626505) < 1e-9, "B comes from the stream kernel"
r = report(pts)
assert r["stream"][0] == "memory" and abs(r["stream"][1] - 1.0) < 1e-12
assert r["dgemm"][0] == "compute" and abs(r["dgemm"][1] - 1.0) < 1e-12
assert r["stencil"][0] == "memory" and abs(r["stencil"][1] - 45 / (0.5 * B)) < 1e-12
assert r["fft"][0] == "memory", "the ridge point is about 5 FLOP/byte"
assert all(0 < f <= 1 + 1e-12 for _, f in r.values())
```

:::hint
`B = max(g / i for _, i, g in points)`. Every kernel then lies on or below `min(P, i * B)`, so
every fraction is at most 1. The ridge point is `P / B`.
:::

:::solution
```python
def fit_roofline(points):
    P = max(g for _, _, g in points)
    B = max(g / i for _, i, g in points)
    return P, B

def report(points):
    P, B = fit_roofline(points)
    ridge = P / B
    out = {}
    for name, i, g in points:
        bound = "memory" if i < ridge else "compute"
        out[name] = (bound, g / min(P, i * B))
    return out
```
Each measurement is a lower bound on what the machine can do, so the best observed bandwidth and
the best observed compute rate are the tightest roofs the data support. Here the ridge point is
about $900/181 \approx 5$ FLOP/byte, so even the FFT is memory-bound. The fractions show where
tuning could pay: the stencil reaches about half of its roof, the FFT about a third, while
`stream` and `dgemm` are at 100% by construction.
:::
:::

:::summary
- Use **wall-clock** time (`time.perf_counter`) for performance; CPU time (`process_time`) answers a different question. Warm up, repeat, batch short calls, and report the minimum or median with its spread.
- A **profiler** shows where time goes: `tottime` is a function's own time, `cumtime` includes its callees. Instrumenting profilers (`cProfile`) count calls exactly but add overhead; sampling profilers (`py-spy`, `perf`) are light. Named region timers belong in every serious code.
- **Amdahl's law** decides what to optimise: speeding up a fraction $f$ by $s$ gives $1/((1-f) + f/s)$, never more than $1/(1-f)$. Attack the biggest bucket and **re-profile after every change**.
- Prefer, in order: a better algorithm, less work, getting out of the interpreter, better use of one core, then more hardware.
- The **roofline** gives each kernel's speed of light, $\max(W/P, Q/B)$. Measure $B$ with a streaming kernel and $P$ with a large matrix product on your own machine.
- Memory-bound kernels ($I$ below the ridge point) get faster only by moving fewer bytes; compute-bound ones by doing arithmetic faster (SIMD, more cores, GPUs).
- **Hardware counters** (IPC, cache misses, vector FLOP) explain *why* a kernel is below its roof. Stop when the profile is flat, the kernels are near their roofs, or the gain is not worth your time.
:::
