---
title: "Project: Parallel N-body three ways"
lead: "Parallelise a gravitational N-body simulation with OpenMP, MPI and CUDA, measure how each version scales, and explain the differences with the performance models of this module."
---

Every lesson of this module has a place in one program: the **N-body simulation**, in which
$N$ bodies (stars, galaxies, atoms, charged particles) move under the forces they exert on each
other. Computing the force on every body from every other body is $N^2$ pair interactions per time
step, a perfectly data-parallel, compute-bound loop (lesson 2 put its arithmetic intensity at
thousands of FLOP per byte), with a reduction inside, a choice of decompositions, and a
communication pattern that every parallel machine handles differently. In this project you write
one serial version and three parallel ones, with OpenMP on the cores of one machine, with MPI across
processes, and with CUDA on a GPU, and you compare them with real measurements and with the models
of lesson 2. It is a classic for good reason: GPU Gems 3's chapter *Fast N-Body Simulation with
CUDA* (Nyland, Harris and Prins, 2007) used it to show what GPUs could do, and the same kernel sits
inside astrophysics and molecular-dynamics codes today.

## What you'll build

1. **A serial C baseline** (`nbody.c`): direct summation of gravitational forces with **softening**,
   time-stepped with the **leapfrog** (kick-drift-kick) integrator, which checks itself by
   conserving total energy.
2. **An OpenMP version**: the same program with pragmas, for the cores of one node.
3. **An MPI version**: bodies divided among ranks, positions shared with a collective each step.
4. **A CUDA version**: one thread per body, first straightforward, then with shared-memory tiles.
5. **A short report** (two pages is plenty): strong- and weak-scaling plots for each version,
   efficiency and Karp-Flatt numbers, where each version sits on the roofline, and a paragraph on
   which version you would use for which problem size and why.

The physics, in units with $G = 1$: body $i$ at position $\mathbf{r}_i$ with mass $m_i$ feels the
acceleration

$$ \mathbf{a}_i = \sum_{j} m_j \frac{\mathbf{r}_j - \mathbf{r}_i}{\left(|\mathbf{r}_j - \mathbf{r}_i|^2 + \varepsilon^2\right)^{3/2}}, $$

where the **softening length** $\varepsilon$ keeps close encounters finite (and makes the $j = i$
term exactly zero, so it needs no special case). One leapfrog step of length $\Delta t$ is:
$\mathbf{v} \mathrel{+}= \tfrac{\Delta t}{2}\mathbf{a}$ (kick), $\mathbf{r} \mathrel{+}= \Delta t\,\mathbf{v}$
(drift), recompute $\mathbf{a}$, $\mathbf{v} \mathrel{+}= \tfrac{\Delta t}{2}\mathbf{a}$ (kick). The total
energy $E = \sum_i \tfrac12 m_i |\mathbf{v}_i|^2 - \sum_{i<j} m_i m_j / \sqrt{|\mathbf{r}_{ij}|^2 + \varepsilon^2}$
should stay almost constant.

Here is a NumPy model of the whole simulation. Use it as the **test oracle** for your C versions:
same initial conditions in, same energies out.

```python run
import numpy as np

EPS = 0.05

def initial(n, seed=1):
    """n bodies uniformly in a unit ball, small random velocities, total mass 1."""
    rng = np.random.default_rng(seed)
    pos = rng.normal(size=(n, 3))
    pos *= (rng.random(n) ** (1 / 3) / np.linalg.norm(pos, axis=1))[:, None]
    vel = 0.15 * rng.normal(size=(n, 3))
    vel -= vel.mean(axis=0)                       # no drift of the centre of mass
    return pos, vel, np.full(n, 1.0 / n)

def accelerations(pos, m):
    d = pos[None, :, :] - pos[:, None, :]         # d[i, j] = r_j - r_i, all pairs at once
    r2 = (d ** 2).sum(axis=-1) + EPS ** 2
    return (d * (m[None, :] * r2 ** -1.5)[:, :, None]).sum(axis=1)

def energy(pos, vel, m):
    kinetic = 0.5 * (m * (vel ** 2).sum(axis=1)).sum()
    d = pos[None, :, :] - pos[:, None, :]
    r = np.sqrt((d ** 2).sum(axis=-1) + EPS ** 2)
    pair = m[:, None] * m[None, :] / r
    potential = -(pair.sum() - np.trace(pair)) / 2   # each pair once, no self-pairs
    return kinetic + potential

def run(n, steps, dt=0.01):
    pos, vel, m = initial(n)
    e0 = energy(pos, vel, m)
    acc = accelerations(pos, m)
    for _ in range(steps):
        vel += 0.5 * dt * acc                     # kick
        pos += dt * vel                           # drift
        acc = accelerations(pos, m)
        vel += 0.5 * dt * acc                     # kick
    return pos, e0, energy(pos, vel, m)

pos, e0, e1 = run(n=200, steps=100)
print(f"E(0) = {e0:.8f}   E(1.0) = {e1:.8f}   relative error {abs((e1 - e0) / e0):.2e}")
print("first body ends at", np.round(pos[0], 6))
```

A relative energy error of about $10^{-4}$ after 100 steps of $\Delta t = 0.01$ is what this model
gives. Halve $\Delta t$ (and double the steps) and the error drops by a factor of 4, to about
$4 \times 10^{-5}$; halve it again and it drops to about $10^{-5}$. That factor of 4 is the signature
of a correct second-order integrator, and the best single test that your forces are right.

## Specification

Your programs must:

1. Take $N$ and the number of steps on the command line, create the same initial conditions in every
   version (generate them in one place, or read them from a file written by the serial version), and
   use **double precision** unless you are deliberately studying single precision on the GPU.
2. Print the total energy at the start and the end, and the wall-clock time of the time-stepping loop
   only (not set-up or energy computation), measured with `omp_get_wtime`, `MPI_Wtime` or CUDA events.
3. **Serial**: compute all $N^2$ interactions per step; store bodies as a **structure of arrays**
   (`x[]`, `y[]`, `z[]`, ... rather than an array of structs), which helps both CPU vectorisation and
   GPU coalescing.
4. **OpenMP**: parallelise the force loop and the update loops; no data races (check with a race
   detector, see How to test); the result must match the serial version to within rounding.
5. **MPI**: each of $p$ ranks owns a block of about $N/p$ bodies, computes their accelerations and
   updates them; all ranks obtain all positions each step with a collective; it must work for $N$
   not divisible by $p$.
6. **CUDA**: one thread per body, positions and velocities kept on the device for the whole run
   (copy in once, copy out once); then a second kernel using shared-memory tiles.
7. **Report** strong scaling (fixed $N$, growing $p$ or threads) and weak scaling (fixed $N/p$) for
   OpenMP and MPI, and GPU time against $N$ with the CPU versions on the same axes; give the
   interaction rate in pairs per second and in GFLOP/s, using 20 FLOP per pair.

## Leads

**First step.** Write the serial C version and make it agree with the NumPy model for $N = 200$
and 100 steps before you parallelise anything. Then measure it for $N$ = 1,024, 2,048, 4,096 and
8,192: the time per step should grow by about 4 each time $N$ doubles. If it does not, something
other than the force loop dominates. Every parallel version will be compared with this baseline,
so make it reasonably fast: compile with `-O3 -march=native`, keep the inner loop simple, and
accumulate the three acceleration components in local variables.

### Milestone 1: OpenMP

Parallelise the force computation over $i$, then the kick and drift loops, and measure 1, 2, 4, ...
threads up to the number of cores.

:::hint
Each iteration of the outer loop over $i$ writes only `ax[i]`, `ay[i]`, `az[i]` and reads all
positions, so the iterations are independent (lesson 1): `#pragma omp parallel for` over `i` is
enough, provided the accumulators are declared inside the loop (lesson 4's commonest bug). The cost
of each $i$ is the same, so `schedule(static)` is right. Do not try to use Newton's third law
($\mathbf{F}_{ij} = -\mathbf{F}_{ji}$) to halve the work yet: it makes iteration $i$ write to body
$j$'s acceleration, which creates races and needs either atomics or per-thread arrays plus a
reduction; try it as a stretch goal and measure whether it pays. For the energy, the inner loop
starts at $j = i + 1$, so the cost is triangular: use a `reduction(+:e)` and a dynamic or
`static,1` schedule (lesson 4's worked example).
:::

### Milestone 2: MPI with replicated positions

Give each rank a block of bodies. Every rank needs *all* positions to compute its bodies' forces,
but only its own bodies' accelerations and velocities.

:::hint
The simplest correct design is **replicated data**: every rank stores all $N$ positions, computes
accelerations for its own block (lesson 1's `block_range`), updates its own bodies, then calls
`MPI_Allgatherv` to share the new positions of every block with every rank. The counts and
displacements are lesson 5's `scatterv_args`. Pack `x`, `y`, `z` into one buffer per rank (or
gather each array separately and compare the cost: three collectives cost three latencies). Rank 0
can print the energy after an `MPI_Reduce` of the per-rank energy contributions. Check that the
answer does not depend on $p$.
:::

### Milestone 3: model the MPI communication

Before measuring the MPI version on many processes, predict when communication will start to
matter.

:::hint
Per step each rank computes $(N/p) \times N$ interactions at about 20 FLOP each, and the allgather
moves $24N$ bytes of positions (3 doubles per body) to every rank. With a ring allgather that costs
about $(p - 1)\alpha + \frac{p-1}{p} 24 N \beta$ (lesson 5). Set the two equal using your measured
time per interaction and the network's $\alpha$ and $\beta$ (or the values from lesson 5 if you run
all ranks on one machine, where "messages" are memory copies), and find the $p$ at which
communication reaches, say, 10% of the step. The ratio of computation ($\propto N^2/p$) to
communication ($\propto N$) is $N/p$: big problems scale further, which is Gustafson's point.
:::

### Milestone 4: CUDA, one thread per body

Port the force loop to a kernel in which thread $i$ computes the acceleration of body $i$, and the
kick and drift updates to simple element-wise kernels.

:::hint
Use the SAXPY program from lesson 6 as the skeleton: `cudaMalloc` the arrays once, copy the initial
state in, run all the steps on the device, copy the positions back at the end. Launch
`(N + 255) / 256` blocks of 256 threads and keep the bounds check. Every thread reads the same
position `x[j]` at the same time in the inner loop, which the hardware serves as a broadcast, so
the first version is already reasonably fast. Time with CUDA events (`cudaEventRecord` before and
after the loop, then `cudaEventSynchronize` and `cudaEventElapsedTime`), and try `float` as well as
`double`: consumer GPUs often have many times more single-precision throughput.
:::

### Milestone 5: CUDA with shared-memory tiles

Make each block load a tile of positions into shared memory, synchronise, and let all its threads
use the tile.

:::hint
This is the tiled matrix multiply of lesson 6 with one matrix: loop over tiles of `blockDim.x` bodies;
in each, thread `t` loads body `tile * blockDim.x + t` into `__shared__` arrays (bounds-checked: a
body past the end gets mass 0, so it contributes nothing), `__syncthreads()`, every thread adds the
whole tile's contribution to its own body, `__syncthreads()` again before the next load. Global
loads fall by a factor of the block size. The GPU Gems 3 chapter named above walks through exactly
this kernel and its tuning (loop unrolling, tile size, several threads per body for small $N$).
:::

### Milestone 6: measure and explain

Collect the timings into a table and plots, and explain each curve with a model.

:::hint
Run every timing at least three times and keep the minimum (on a shared machine the noise is
large). For the CPU versions compute speed-up, efficiency and the Karp-Flatt $e$ (lesson 2); a
rising $e$ in the MPI runs points at the allgather. Place each version on the roofline: the force
loop's intensity is enormous, so all versions should be compute-bound, and the question becomes how
close each gets to its machine's peak FLOP/s. For the GPU, plot time against $N$: for small $N$
there are too few threads to fill the device and the time is flat (latency-bound); from some $N$ on,
it grows as $N^2$. Where does the GPU overtake the whole multicore CPU?
:::

## How to test

| Test | How | Expected |
|---|---|---|
| Correct physics | serial C vs the NumPy model, same initial state, $N = 200$, 100 steps | energies agree to about 10 digits; positions to rounding |
| Integrator order | halve $\Delta t$, double the steps | energy error falls about 4 times |
| Two bodies | equal masses, circular orbit initial condition | the orbit stays circular over many periods |
| OpenMP vs serial | same input, 1 to all threads | positions agree to rounding (the force sum per body is in the same order) |
| Data races | compile with `-fsanitize=thread` (GCC or Clang's ThreadSanitizer) and run small $N$ | no race reports |
| MPI vs serial | $p$ = 1, 2, 3, 4, 7 ranks with $N$ = 1,000 | identical results for every $p$, including $p$ not dividing $N$ |
| MPI deadlocks | run with large $N$, where messages are big | no hang (collectives cannot send-send deadlock; your own sends can) |
| CUDA vs serial | $N$ not a multiple of the block size, e.g. 1,000 | agrees to rounding; `compute-sanitizer` reports no errors |
| Tiled vs simple kernel | same input | same results, fewer global loads in the profiler (Nsight Compute) |

The NumPy model can also check your MPI decomposition logic before you write any MPI: compute each
"rank's" block of accelerations separately and concatenate them, as the reference solution below
does. If the concatenation equals the full computation, your index arithmetic is right.

## Stretch goals

* **Newton's third law.** Compute each pair once and apply equal and opposite forces. Halving the
  arithmetic creates write conflicts: compare atomics, per-thread acceleration arrays with a
  reduction, and a coloured scheme. Is it actually faster with 4 threads? With 64?
* **Hybrid MPI + OpenMP.** One MPI rank per node (or per socket) and OpenMP threads inside it. Compare
  with pure MPI at the same core count: fewer, larger messages against thread overheads.
* **The systolic ring.** Instead of replicating all positions, pass blocks of positions around a
  ring of ranks with `MPI_Sendrecv`, accumulating forces as they go: $p - 1$ shifts per step, each
  overlapped with computation using non-blocking calls. Memory per rank falls from $O(N)$ to
  $O(N/p)$.
* **Multi-GPU.** Combine MPI and CUDA: one rank per GPU, allgather the positions between GPUs (with
  CUDA-aware MPI if your cluster has it).
* **Mixed precision.** Accumulate in double but compute pair terms in single precision, and measure
  both speed and energy conservation.
* **A different force.** Swap gravity for the Lennard-Jones potential of molecular dynamics, with a
  cutoff radius: now most pairs contribute nothing, and you need **cell lists** to find neighbours,
  which changes the parallel structure completely.

:::challenge Build your own
Direct summation is $O(N^2)$ and stops being practical somewhere around a million bodies. The
research frontier is in algorithms that do less work and in making them scale. Pick one of these and
plan it in milestones, as above.

1. **Barnes-Hut tree code.** Group distant bodies into the cells of an octree and treat each cell as
   one body at its centre of mass, giving $O(N \log N)$ work. *Lead:* read Barnes and Hut, *A
   hierarchical O(N log N) force-calculation algorithm* (Nature, 1986); build the octree serially
   in Python first and check it against the direct sum with the opening angle $\theta = 0$; then
   parallelise the force walk with OpenMP tasks or a parallel loop over bodies. First milestone:
   matching forces to $10^{-3}$ relative error with $\theta = 0.5$ for $N = 10{,}000$. The hard
   part, parallel tree *construction*, is where Morton (Z-order) keys and the parallel radix sort of
   lesson 7 come in.
2. **The fast multipole method.** Greengard and Rokhlin's FMM (*A fast algorithm for particle
   simulations*, Journal of Computational Physics, 1987) reaches $O(N)$ and was named one of the top
   ten algorithms of the twentieth century. *Lead:* start with the 2-D version using complex numbers,
   where multipole expansions are simple power series; the open-source library exafmm (Rio Yokota
   and colleagues) and its papers show how FMM is distributed with MPI and accelerated on GPUs.
3. **Molecular dynamics at scale.** Implement a Lennard-Jones fluid with cell lists and domain
   decomposition in 3-D (MPI with a Cartesian communicator, halo exchange of particles near the
   boundaries, particles migrating between ranks). *Lead:* Allen and Tildesley, *Computer Simulation
   of Liquids*, for the physics and cell lists; compare your scaling with LAMMPS on the same system,
   reading the LAMMPS documentation on its spatial decomposition. First milestone: a serial cell-list
   code that conserves energy and matches the $O(N^2)$ version.
4. **Performance portability.** Write the force kernel once in a portability layer (Kokkos, SYCL or
   OpenMP `target` offload) and run the same source on a CPU and a GPU. *Lead:* the Kokkos tutorials
   and the paper *Kokkos: Enabling manycore performance portability through polymorphic memory access
   patterns* (Carter Edwards, Trott and Sunderland, 2014). Measure how close you get to your
   hand-written OpenMP and CUDA versions; that gap is an active research question.
5. **Communication-avoiding N-body.** The "2.5-D" algorithms replicate data $c$ times to cut
   communication by a factor of $\sqrt{c}$ or more. *Lead:* Driscoll, Georganas, Koanantakool,
   Solomonik and Yelick, *A communication-optimal N-body algorithm for direct interactions* (IPDPS
   2013); implement it on top of your MPI version with sub-communicators (`MPI_Comm_split`) and
   measure communication time against $c$.
:::

## Reference solution

Try every milestone yourself before opening this. The reference has three parts: a NumPy check of the
MPI decomposition, the complete serial and OpenMP program in C with real measurements, and the key
parts of the MPI and CUDA versions.

:::solution Show a reference solution
**1. Checking the decomposition in Python.** Each simulated rank computes the accelerations of its
own block against all positions; concatenating the blocks must reproduce the full computation
exactly, for any number of ranks.

```python run
import numpy as np

EPS = 0.05

def accelerations_block(pos, m, lo, hi):
    d = pos[None, :, :] - pos[lo:hi, None, :]      # my bodies against all bodies
    r2 = (d ** 2).sum(axis=-1) + EPS ** 2
    return (d * (m[None, :] * r2 ** -1.5)[:, :, None]).sum(axis=1)

def block_range(n, p, r):
    q, extra = divmod(n, p)
    start = r * q + min(r, extra)
    return start, start + q + (1 if r < extra else 0)

rng = np.random.default_rng(0)
n = 1000
pos = rng.random((n, 3))
m = np.full(n, 1.0 / n)
full = accelerations_block(pos, m, 0, n)
for p in [1, 2, 3, 4, 7]:
    blocks = [accelerations_block(pos, m, *block_range(n, p, r)) for r in range(p)]
    gathered = np.concatenate(blocks)             # what MPI_Allgatherv assembles
    print(f"p = {p}: identical to the full computation: {np.array_equal(gathered, full)}")
```

**2. Serial and OpenMP in one source.** Compiled without `-fopenmp` the pragmas are ignored and
this is the serial baseline.

```c
/* nbody.c: direct-summation N-body, leapfrog (kick-drift-kick), G = 1.
   serial:  gcc -O3 -march=native nbody.c -o nbody -lm
   OpenMP:  gcc -O3 -march=native -fopenmp nbody.c -o nbody -lm
   run:     OMP_NUM_THREADS=4 ./nbody 8192 5                                     */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#ifdef _OPENMP
#include <omp.h>
#define WTIME() omp_get_wtime()
#else
#include <time.h>
static double WTIME(void) {
    struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + 1e-9 * t.tv_nsec;
}
#endif

typedef struct { double *x, *y, *z, *vx, *vy, *vz, *ax, *ay, *az, *m; } Bodies;  /* SoA */
static const double EPS2 = 0.05 * 0.05;

void accelerations(int n, Bodies *b) {
    #pragma omp parallel for schedule(static)
    for (int i = 0; i < n; i++) {
        double ax = 0.0, ay = 0.0, az = 0.0;            /* private accumulators */
        for (int j = 0; j < n; j++) {
            double dx = b->x[j] - b->x[i], dy = b->y[j] - b->y[i], dz = b->z[j] - b->z[i];
            double r2 = dx * dx + dy * dy + dz * dz + EPS2;
            double inv = 1.0 / (r2 * sqrt(r2));
            double s = b->m[j] * inv;
            ax += s * dx; ay += s * dy; az += s * dz;
        }
        b->ax[i] = ax; b->ay[i] = ay; b->az[i] = az;  /* each i written by one thread */
    }
}

double energy(int n, Bodies *b) {
    double e = 0.0;
    #pragma omp parallel for reduction(+:e) schedule(dynamic, 16)   /* triangular loop */
    for (int i = 0; i < n; i++) {
        e += 0.5 * b->m[i] * (b->vx[i] * b->vx[i] + b->vy[i] * b->vy[i] + b->vz[i] * b->vz[i]);
        for (int j = i + 1; j < n; j++) {
            double dx = b->x[j] - b->x[i], dy = b->y[j] - b->y[i], dz = b->z[j] - b->z[i];
            e -= b->m[i] * b->m[j] / sqrt(dx * dx + dy * dy + dz * dz + EPS2);
        }
    }
    return e;
}

int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 4096, steps = argc > 2 ? atoi(argv[2]) : 10;
    double dt = 0.01;
    Bodies b;
    double **fields[] = {&b.x, &b.y, &b.z, &b.vx, &b.vy, &b.vz, &b.ax, &b.ay, &b.az, &b.m};
    for (int k = 0; k < 10; k++) *fields[k] = calloc(n, sizeof(double));
    srand(1);
    for (int i = 0; i < n; i++) {                       /* uniform in a unit ball, at rest */
        double x, y, z;
        do {
            x = 2.0 * rand() / RAND_MAX - 1; y = 2.0 * rand() / RAND_MAX - 1;
            z = 2.0 * rand() / RAND_MAX - 1;
        } while (x * x + y * y + z * z > 1.0);
        b.x[i] = x; b.y[i] = y; b.z[i] = z; b.m[i] = 1.0 / n;
    }
    double e0 = energy(n, &b);
    accelerations(n, &b);
    double t0 = WTIME();
    for (int s = 0; s < steps; s++) {
        #pragma omp parallel for
        for (int i = 0; i < n; i++) {                   /* kick and drift */
            b.vx[i] += 0.5 * dt * b.ax[i]; b.vy[i] += 0.5 * dt * b.ay[i]; b.vz[i] += 0.5 * dt * b.az[i];
            b.x[i] += dt * b.vx[i]; b.y[i] += dt * b.vy[i]; b.z[i] += dt * b.vz[i];
        }
        accelerations(n, &b);
        #pragma omp parallel for
        for (int i = 0; i < n; i++) {                   /* kick */
            b.vx[i] += 0.5 * dt * b.ax[i]; b.vy[i] += 0.5 * dt * b.ay[i]; b.vz[i] += 0.5 * dt * b.az[i];
        }
    }
    double t = WTIME() - t0;
    double e1 = energy(n, &b);
    double pairs = (double)n * n * steps;
    printf("n = %d, steps = %d: %.3f s, %.2f Gpairs/s, relative energy error %.2e\n",
           n, steps, t, pairs / t / 1e9, fabs((e1 - e0) / e0));
    for (int k = 0; k < 10; k++) free(*fields[k]);
    return 0;
}
```

On the four-core cloud virtual machine used for this course (best of five runs, $N = 8192$, 5
steps, while other jobs were also running on the machine):

```text
serial build      n = 8192, steps = 5: 0.634 s, 0.53 Gpairs/s, relative energy error 6.04e-08
OpenMP 1 thread   n = 8192, steps = 5: 0.721 s, 0.47 Gpairs/s, relative energy error 6.04e-08
OpenMP 2 threads  n = 8192, steps = 5: 0.385 s, 0.87 Gpairs/s, relative energy error 6.04e-08
OpenMP 4 threads  n = 8192, steps = 5: 0.393 s, 0.85 Gpairs/s, relative energy error 6.04e-08
```

The energy error is identical in every run, because each body's force is summed in the same order
whatever the thread count. Two threads nearly halve the time, but four threads are no faster than
two. Nothing in the program explains that: the loop is compute-bound and has no serial part to speak
of. The explanation was outside it: `uptime` showed a load average of about 1.5 from other jobs, so
two of the four virtual cores were already busy, and a static schedule makes every thread wait for
the slowest. (An earlier run on a quieter moment reached 0.274 s with four threads.) This is lesson
2's advice in practice: check the machine is idle, repeat every timing, keep the minimum, and
explain your curves with a model before trusting them. Single runs here varied by up to 30%.

**3. MPI: the time step.** Each rank keeps all positions (`x`, `y`, `z` of length `n`) but only its
own velocities and accelerations (length `nloc`). After the drift, the new positions of every block
are shared with one collective call.

```c
/* counts[r], displs[r]: lesson 5's scatterv_args for n bodies over size ranks;
   lo = displs[rank], nloc = counts[rank].                                        */
for (int s = 0; s < steps; s++) {
    for (int k = 0; k < nloc; k++) {                    /* kick + drift my bodies */
        vx[k] += 0.5 * dt * ax[k]; vy[k] += 0.5 * dt * ay[k]; vz[k] += 0.5 * dt * az[k];
        x[lo + k] += dt * vx[k]; y[lo + k] += dt * vy[k]; z[lo + k] += dt * vz[k];
    }
    /* everyone gets everyone's new positions (in place: my block is already there) */
    MPI_Allgatherv(MPI_IN_PLACE, 0, MPI_DATATYPE_NULL, x, counts, displs, MPI_DOUBLE, MPI_COMM_WORLD);
    MPI_Allgatherv(MPI_IN_PLACE, 0, MPI_DATATYPE_NULL, y, counts, displs, MPI_DOUBLE, MPI_COMM_WORLD);
    MPI_Allgatherv(MPI_IN_PLACE, 0, MPI_DATATYPE_NULL, z, counts, displs, MPI_DOUBLE, MPI_COMM_WORLD);
    for (int k = 0; k < nloc; k++) {                    /* my bodies against all bodies */
        int i = lo + k;
        double sx = 0, sy = 0, sz = 0;
        for (int j = 0; j < n; j++) {
            double dx = x[j] - x[i], dy = y[j] - y[i], dz = z[j] - z[i];
            double r2 = dx * dx + dy * dy + dz * dz + EPS2;
            double sc = m[j] / (r2 * sqrt(r2));
            sx += sc * dx; sy += sc * dy; sz += sc * dz;
        }
        ax[k] = sx; ay[k] = sy; az[k] = sz;
    }
    for (int k = 0; k < nloc; k++) {                    /* final kick */
        vx[k] += 0.5 * dt * ax[k]; vy[k] += 0.5 * dt * ay[k]; vz[k] += 0.5 * dt * az[k];
    }
}
```

Three allgathers cost three latencies per step; packing `x`, `y`, `z` into one buffer of
`3 * nloc` values per rank costs one. For the energy, each rank sums the kinetic energy of its own
bodies and the potential of pairs $(i, j)$ with $i$ in its block and $j > i$, and one `MPI_Reduce`
adds the contributions. The triangular pair loop is unbalanced across blocks (rank 0's bodies have
the most partners); a cyclic assignment of the $i$ values fixes that, as in lesson 1.

**4. CUDA: the tiled force kernel** (single precision, `float4` holding $x, y, z, m$):

```c
#define TILE 256
__global__ void accelerations(int n, const float4 *body, float3 *acc, float eps2) {
    __shared__ float4 tile[TILE];
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    float4 me = (i < n) ? body[i] : make_float4(0.f, 0.f, 0.f, 0.f);
    float3 a = make_float3(0.f, 0.f, 0.f);
    for (int start = 0; start < n; start += TILE) {
        int j = start + threadIdx.x;
        tile[threadIdx.x] = (j < n) ? body[j] : make_float4(0.f, 0.f, 0.f, 0.f);  /* mass 0 */
        __syncthreads();                               /* the whole tile is loaded */
        for (int k = 0; k < TILE; k++) {
            float dx = tile[k].x - me.x, dy = tile[k].y - me.y, dz = tile[k].z - me.z;
            float r2 = dx * dx + dy * dy + dz * dz + eps2;
            float inv = rsqrtf(r2);                    /* fast 1/sqrt */
            float s = tile[k].w * inv * inv * inv;
            a.x += s * dx; a.y += s * dy; a.z += s * dz;
        }
        __syncthreads();                               /* done with this tile */
    }
    if (i < n) acc[i] = a;
}
/* launch with exactly TILE threads per block:
   accelerations<<<(n + TILE - 1) / TILE, TILE>>>(n, d_body, d_acc, 0.05f * 0.05f);  */
```

Every thread of a block, including those with `i >= n`, helps to load the tiles and reaches both
barriers; only the final store is guarded. That is the rule from lesson 6: never put
`__syncthreads()` where some threads of the block cannot reach it. Padding the last tile with mass-0
bodies keeps the inner loop free of bounds checks. The kick and drift steps are one-line
element-wise kernels like SAXPY, and all arrays stay on the device between steps.

**What the comparison usually shows.** For small $N$ (a few thousand) the multicore OpenMP version
wins: a GPU needs tens of thousands of threads to be busy, and MPI pays latency every step. As $N$
grows, the GPU overtakes the CPU by a large factor, because the kernel is compute-bound and the GPU
has far more arithmetic throughput, especially in single precision. MPI is the only one of the three
that keeps scaling beyond one machine, and its efficiency is governed by $N/p$, the computation per
byte communicated: weak scaling stays good, strong scaling fades once each rank has only a few
hundred bodies. Your report should show these regimes with your own numbers and explain each with
the models from lesson 2.
:::
