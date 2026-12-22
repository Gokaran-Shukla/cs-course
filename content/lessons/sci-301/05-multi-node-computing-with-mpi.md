---
title: "Multi-node computing with MPI"
minutes: 100
objectives:
  - "Describe the communication hierarchy of a cluster (cores, sockets, nodes, network) and model messages with latency and bandwidth"
  - "Build a performance model of a domain-decomposed stencil code and use it to predict strong and weak scaling for slab, pencil and block decompositions"
  - "Implement and verify a two-dimensional domain decomposition with halo exchange, and overlap communication with computation"
  - "Explain how process placement, global synchronisation, load imbalance and system noise limit scaling at thousands of ranks"
  - "Run hybrid MPI + OpenMP programs and present a scaling study correctly"
---

Your three-dimensional heat solver, parallelised with MPI as in dist-300, runs beautifully on one
node: 64 ranks give a speed-up of 55. You ask for 16 nodes, 1,024 ranks, expecting a speed-up of
nearly 900, and get 210. Nothing is broken. Messages that used to travel through shared memory now
cross a network; the slabs you cut the grid into have become so thin that each rank sends as much
data as it computes on; and every time step waits for the slowest of a thousand processes. Each
of these effects can be predicted with a few lines of arithmetic before you spend any of your
allocation, and each has a standard cure. This lesson takes MPI from "it runs on several cores"
to "it scales on many nodes".

## The communication hierarchy

dist-300 lesson 5 introduced the cost of a message of $n$ bytes as $\alpha + \beta n$: a
**latency** $\alpha$ plus $n$ times the inverse **bandwidth** $\beta$ (the Hockney model). On a
real cluster $\alpha$ and $\beta$ depend on *where* the two ranks are:

| Path | Latency $\alpha$ | Bandwidth $1/\beta$ | How MPI moves the data |
|---|---|---|---|
| Same socket | 0.2-0.5 microseconds | 10-50 GB/s | copies through shared memory |
| Other socket, same node | 0.4-1 microseconds | 10-30 GB/s | shared memory across the socket link |
| Other node, one network switch away | 1-2 microseconds | 12-50 GB/s per network port | network adapter, RDMA |
| Other node, across the machine | 2-5 microseconds | the same, if the links are not busy | several switches |

The network of an HPC system (InfiniBand, HPE Slingshot, Omni-Path and others) differs from an
office network in two ways that matter to you: very low latency, because the adapter moves data
straight between the memories of the two nodes without involving their operating systems
(**RDMA**, remote direct memory access), and a **topology** of switches (a **fat tree**, a
**dragonfly**, a torus) designed so that many pairs of nodes can talk at full speed at once.

Three consequences shape multi-node codes:

1. **All ranks on a node share its network port.** If 128 ranks on a node each send a 1 MB
   halo to another node at the same moment, they share one port's 25 GB/s: each sees a fifth of a
   GB/s. Per-rank bandwidth falls as you pack more ranks onto a node.
2. **Latency dominates small messages.** At 2 microseconds and 25 GB/s, a message must be about
   50 KB before its transfer time equals its latency. Ten small messages cost far more than one
   message ten times bigger.
3. **Placement matters.** Which ranks share a node decides which messages cross the network. The
   exercises measure this for a 2D process grid.

```python run
def msg_time(nbytes, alpha, bandwidth):
    return alpha + nbytes / bandwidth

paths = {"same socket": (0.3e-6, 20e9), "other node": (1.5e-6, 25e9)}
for n in [8, 1024, 64 * 1024, 1024 * 1024, 64 * 1024 * 1024]:
    row = f"{n:>10d} bytes:"
    for name, (a, bw) in paths.items():
        t = msg_time(n, a, bw)
        row += f"  {name} {t * 1e6:10.2f} us ({n / t / 1e9:6.2f} GB/s effective)"
    print(row)
print("half-bandwidth message size, other node:", round(1.5e-6 * 25e9 / 1024), "KB")
```

The "effective bandwidth" column is why HPC codes **aggregate**: they pack all the data for one
neighbour into one message, and exchange halos of several variables together.

## A performance model of a domain-decomposed code

Take a 3D stencil code (heat equation, a fluid solver, a lattice model) on an $N^3$ grid. Each time
step updates every cell, at a cost of $c$ seconds per cell on one core, and exchanges one layer
of ghost cells with each neighbour. With $p$ ranks there are three common ways to cut the cube:

| Decomposition | Process grid | Neighbours | Cells per face sent | Largest useful $p$ |
|---|---|---|---|---|
| **slab** (1D) | $p \times 1 \times 1$ | 2 | $N^2$ | $N$ |
| **pencil** (2D) | $q \times q \times 1$, $q = \sqrt p$ | 4 | $N \cdot N/q$ | $N^2$ |
| **block** (3D) | $s \times s \times s$, $s = p^{1/3}$ | 6 | $(N/s)^2$ | $N^3$ |

The time per step is then

$$ T(p) = \underbrace{c\,\frac{N^3}{p}}_{\text{compute}} + \underbrace{k\,\big(\alpha + 8\beta\, A(p)\big)}_{\text{halo exchange}}, $$

with $k$ neighbours and $A(p)$ cells per face. Compute shrinks like $1/p$; the faces shrink more
slowly, or for slabs not at all. The ratio of the two is the **surface-to-volume ratio** of a
subdomain, and it decides everything: a cube has the smallest surface for its volume, so block
decompositions communicate least.

```python run
import numpy as np
import matplotlib.pyplot as plt

def step_time(N, p, decomp, c=5e-9, alpha=1.5e-6, beta=1 / 0.4e9):
    # beta: each rank's share of a 25 GB/s network port used by 64 ranks, about 0.4 GB/s
    comp = c * N**3 / p
    if decomp == "slab":
        k, face = 2, N * N
    elif decomp == "pencil":
        q = p ** 0.5
        k, face = 4, N * N / q
    else:                                   # block
        s = p ** (1 / 3)
        k, face = 6, (N / s) ** 2
    return comp + k * (alpha + 8 * beta * face)

N = 512
ps = 2 ** np.arange(0, 19)
fig, ax = plt.subplots(figsize=(6, 4))
for d in ["slab", "pencil", "block"]:
    limit = {"slab": N, "pencil": N**2, "block": N**3}[d]
    P = ps[ps <= limit]
    T1 = 5e-9 * N**3                       # the serial time: no communication at all
    eff = T1 / (P * np.array([step_time(N, p, d) for p in P]))
    ax.semilogx(P, eff, "o-", label=d, base=2)
    ok = P[eff >= 0.5]
    print(f"{d:6}: efficiency >= 50% up to p = {ok.max() if len(ok) else 0}")
ax.set_xlabel("ranks p"); ax.set_ylabel("parallel efficiency"); ax.set_ylim(0, 1.05)
ax.set_title(f"Strong scaling model, {N}^3 grid"); ax.legend()
plt.show()
```

With these numbers (a memory-bound stencil at 5 ns per cell, a network with 1.5 microseconds of
latency whose 25 GB/s port is shared by the 64 ranks of a node, about 0.4 GB/s each), slabs give
up at a few dozen ranks: their faces stay $N^2$ cells however many ranks you add. Pencils and blocks keep their efficiency much longer, until the shrinking compute per rank is overtaken by the halo terms and, at the very end, by the *latency* term $k\alpha$
per step. Real codes deviate from such a model in the details,
but the model gets the *shape* right, and it tells you which decomposition to implement before
you write it. Libraries such as PETSc, hypre and p3dfft offer pencil and block decompositions
ready-made.

**Weak scaling** asks a different question (dist-300 lesson 2): grow $N^3$ in proportion to $p$,
keeping each rank's subdomain fixed. Then compute per rank and face size per rank both stay
constant, the model predicts almost perfect efficiency, and the remaining losses come from the
collectives and the synchronisation effects of the last sections. That is why codes with fixed
subdomains, such as climate and cosmology codes, run well on hundreds of thousands of cores.

:::example Strong scaling of a 1024-cubed simulation
**Problem.** A group runs a $1024^3$ simulation. With the model above, on how many ranks does each
step take under 10 ms, and what efficiency would that be, for pencils and for blocks? Is slab
decomposition an option?

**Plan.** Evaluate the model for powers of two and find the first $p$ that meets the target.

**Solution.**

```python run
def step_time(N, p, decomp, c=5e-9, alpha=1.5e-6, beta=1 / 0.4e9):
    comp = c * N**3 / p
    if decomp == "slab":
        k, face = 2, N * N
    elif decomp == "pencil":
        k, face = 4, N * N / p ** 0.5
    else:
        k, face = 6, (N / p ** (1 / 3)) ** 2
    return comp + k * (alpha + 8 * beta * face)

N, target = 1024, 10e-3
T1 = 5e-9 * N**3
print(f"serial step: {T1:.2f} s")
for d in ["slab", "pencil", "block"]:
    limit = {"slab": N, "pencil": N**2, "block": N**3}[d]
    p = 1
    while p <= limit and step_time(N, p, d) > target:
        p *= 2
    if p > limit:
        print(f"{d:6}: cannot reach {target * 1e3:.0f} ms (at p = {limit}: {step_time(N, limit, d) * 1e3:.1f} ms)")
    else:
        t = step_time(N, p, d)
        print(f"{d:6}: p = {p:5d}, step {t * 1e3:5.2f} ms, efficiency {T1 / (p * t):.0%}")
```

1. One step on one core takes 5.4 s; the target is a speed-up of over 500.
2. Slabs cannot get there: at their limit of 1,024 ranks (one plane each), each rank still sends
   two full $1024^2$ faces, 8 MB each, per step, which alone take 40 ms at 0.4 GB/s.
3. Pencils and blocks both reach 10 ms at 1,024 ranks, and blocks do it with clearly higher
   efficiency (about 81% against 67%) because their faces are smaller.

**Check.** Sanity-check the block result by hand: $p = 1024$ is not a perfect cube ($s \approx
10.1$), so each face has about $101^2 \approx 10^4$ cells, 83 KB, which takes about 0.2 ms at 0.4
GB/s. Six faces cost about 1.2 ms against 5.2 ms of computing: $5.2 / 6.5 \approx 81\%$. The
model makes clear that bandwidth per rank, not latency, limits this run, so packing fewer ranks
per node (hybrid MPI + OpenMP, last section) or overlapping communication would help.
:::

## Domain decomposition and halo exchange in two dimensions

dist-300 decomposed a 1D rod. In two and three dimensions the same idea needs a **process grid**.
MPI builds one for you: `MPI_Dims_create(p, 2, dims)` factors $p$ into a balanced grid (16 into
$4 \times 4$, 12 into $4 \times 3$), and `MPI_Cart_create` makes a **Cartesian communicator** on
which `MPI_Cart_shift` returns each rank's neighbours, with `MPI_PROC_NULL` beyond the edges.
Rows of a 2D array are contiguous, but columns are not; a **derived datatype**,
`MPI_Type_vector(count, 1, stride, MPI_DOUBLE, &column)`, describes a strided column so that it can
be sent without copying it into a buffer first.

Before writing MPI, it is worth simulating the decomposition in Python, where every rank's data
can be inspected. Each "rank" owns a block with a one-cell **ghost layer**; an exchange copies
edge rows and columns into the neighbours' ghosts, exactly what the messages would do; then every
rank updates its own block independently.

:::example A simulated 2D decomposition, checked against the serial code
**Problem.** Split a $64 \times 64$ heat-equation grid among a $4 \times 2$ grid of ranks, run 50
Jacobi steps with halo exchanges, and confirm the result equals the serial computation exactly.
Count the messages and bytes per step.

**Plan.** `split` cuts the global array into blocks with ghosts, `exchange` fills ghosts from
neighbours (counting messages), `jacobi_local` updates one block, `gather` reassembles.

**Solution.**

```python run
import numpy as np

def split(u, px, py):
    N, M = u.shape
    bx, by = N // px, M // py
    blocks = {}
    for i in range(px):
        for j in range(py):
            b = np.zeros((bx + 2, by + 2))                      # ghosts start at 0: the fixed boundary
            b[1:-1, 1:-1] = u[i * bx:(i + 1) * bx, j * by:(j + 1) * by]
            blocks[i, j] = b
    return blocks

def exchange(blocks, px, py):
    msgs = nbytes = 0
    for (i, j), b in blocks.items():                           # every rank receives from each neighbour
        if i > 0:
            b[0, 1:-1] = blocks[i - 1, j][-2, 1:-1]; msgs += 1; nbytes += 8 * (b.shape[1] - 2)
        if i < px - 1:
            b[-1, 1:-1] = blocks[i + 1, j][1, 1:-1]; msgs += 1; nbytes += 8 * (b.shape[1] - 2)
        if j > 0:
            b[1:-1, 0] = blocks[i, j - 1][1:-1, -2]; msgs += 1; nbytes += 8 * (b.shape[0] - 2)
        if j < py - 1:
            b[1:-1, -1] = blocks[i, j + 1][1:-1, 1]; msgs += 1; nbytes += 8 * (b.shape[0] - 2)
    return msgs, nbytes

def jacobi_local(b):
    new = b.copy()
    new[1:-1, 1:-1] = 0.25 * (b[:-2, 1:-1] + b[2:, 1:-1] + b[1:-1, :-2] + b[1:-1, 2:])
    return new

def gather(blocks, px, py):
    return np.block([[blocks[i, j][1:-1, 1:-1] for j in range(py)] for i in range(px)])

N, px, py, steps = 64, 4, 2, 50
u = np.zeros((N, N)); u[20:30, 30:50] = 1.0                     # a hot patch

ref = np.pad(u, 1)                                              # serial reference with a zero boundary
for _ in range(steps):
    ref[1:-1, 1:-1] = 0.25 * (ref[:-2, 1:-1] + ref[2:, 1:-1] + ref[1:-1, :-2] + ref[1:-1, 2:])

blocks = split(u, px, py)
for _ in range(steps):
    msgs, nbytes = exchange(blocks, px, py)
    for key in blocks:
        blocks[key] = jacobi_local(blocks[key])

print("largest difference from serial:", np.abs(gather(blocks, px, py) - ref[1:-1, 1:-1]).max())
print(f"per step: {msgs} messages, {nbytes} bytes in total")
```

1. Each block is $16 \times 32$ cells. Interior ranks have up to three neighbours here (the grid is
   only 2 wide), corner ranks two.
2. After 50 steps the gathered result equals the serial one to the last bit: the decomposition
   changes *where* each cell is computed, never *what* is computed, because every cell sees exactly
   the same neighbour values.
3. Each step moves 20 messages: the 10 neighbouring pairs of blocks each exchange in both
   directions.

**Check.** Count by hand: a $4 \times 2$ grid has $3 \times 2 = 6$ vertical neighbour pairs and
$4 \times 1 = 4$ horizontal ones, 10 pairs, 20 messages. Vertical messages carry 32 values (256
bytes), horizontal ones 16 (128 bytes): $12 \times 256 + 8 \times 128 = 4{,}096$ bytes, matching the
output. A 5-point stencil needs no corner ghosts; a 9-point stencil would need diagonal neighbours
too, usually handled by exchanging in two phases (rows first, then columns including the ghost
rows).
:::

The same program in C with MPI follows. It is written for multiple nodes: a Cartesian
communicator, a derived datatype for columns, **non-blocking** sends and receives, and the
technique of the next section, computing the interior while the halos are in flight. The
`#pragma omp parallel for` makes it a hybrid MPI + OpenMP code (last section).

```c
/* jacobi2d.c: mpicc -O3 -fopenmp jacobi2d.c -o jacobi2d
   run:        mpirun -np 16 ./jacobi2d 4096 1000          (or srun, lesson 7) */
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>

#define IDX(i, j) ((i) * (ny + 2) + (j))          /* local array with one ghost layer */
#define UPDATE(i, j) (v[IDX(i, j)] = 0.25 * (u[IDX((i) - 1, j)] + u[IDX((i) + 1, j)] \
                                           + u[IDX(i, (j) - 1)] + u[IDX(i, (j) + 1)]))

int main(int argc, char **argv) {
    int provided;
    MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);  /* threads, but MPI from one */
    int rank, size;
    MPI_Comm_size(MPI_COMM_WORLD, &size);
    int N = argc > 1 ? atoi(argv[1]) : 4096, steps = argc > 2 ? atoi(argv[2]) : 100;

    int dims[2] = {0, 0}, periods[2] = {0, 0};
    MPI_Dims_create(size, 2, dims);                /* e.g. 16 ranks -> 4 x 4 */
    MPI_Comm cart;
    MPI_Cart_create(MPI_COMM_WORLD, 2, dims, periods, 1, &cart);   /* 1: may reorder ranks */
    MPI_Comm_rank(cart, &rank);
    int up, down, left, right;
    MPI_Cart_shift(cart, 0, 1, &up, &down);        /* MPI_PROC_NULL at the edges */
    MPI_Cart_shift(cart, 1, 1, &left, &right);

    int nx = N / dims[0], ny = N / dims[1];        /* assume they divide N */
    double *u = calloc((size_t)(nx + 2) * (ny + 2), sizeof *u);
    double *v = calloc((size_t)(nx + 2) * (ny + 2), sizeof *v);
    if (up == MPI_PROC_NULL)                       /* hot top edge of the global grid */
        for (int j = 0; j < ny + 2; j++) u[IDX(0, j)] = v[IDX(0, j)] = 1.0;

    MPI_Datatype column;                           /* ny+2 apart: one element per row */
    MPI_Type_vector(nx, 1, ny + 2, MPI_DOUBLE, &column);
    MPI_Type_commit(&column);

    double t0 = MPI_Wtime();
    for (int s = 0; s < steps; s++) {
        MPI_Request req[8];
        MPI_Irecv(&u[IDX(0, 1)],      ny, MPI_DOUBLE, up,    0, cart, &req[0]);
        MPI_Irecv(&u[IDX(nx + 1, 1)], ny, MPI_DOUBLE, down,  1, cart, &req[1]);
        MPI_Irecv(&u[IDX(1, 0)],      1,  column,     left,  2, cart, &req[2]);
        MPI_Irecv(&u[IDX(1, ny + 1)], 1,  column,     right, 3, cart, &req[3]);
        MPI_Isend(&u[IDX(1, 1)],      ny, MPI_DOUBLE, up,    1, cart, &req[4]);
        MPI_Isend(&u[IDX(nx, 1)],     ny, MPI_DOUBLE, down,  0, cart, &req[5]);
        MPI_Isend(&u[IDX(1, 1)],      1,  column,     left,  3, cart, &req[6]);
        MPI_Isend(&u[IDX(1, ny)],     1,  column,     right, 2, cart, &req[7]);

        /* interior points need no ghost values: compute them while messages travel */
        #pragma omp parallel for
        for (int i = 2; i <= nx - 1; i++)
            for (int j = 2; j <= ny - 1; j++)
                UPDATE(i, j);

        MPI_Waitall(8, req, MPI_STATUSES_IGNORE);
        /* now the four edge rows and columns, which read the ghost values */
        for (int j = 1; j <= ny; j++) { UPDATE(1, j); UPDATE(nx, j); }
        for (int i = 2; i < nx; i++)  { UPDATE(i, 1); UPDATE(i, ny); }
        double *t = u; u = v; v = t;
    }
    double local = 0.0, total;
    for (int i = 1; i <= nx; i++) for (int j = 1; j <= ny; j++) local += u[IDX(i, j)];
    MPI_Allreduce(&local, &total, 1, MPI_DOUBLE, MPI_SUM, cart);
    double t = MPI_Wtime() - t0;
    if (rank == 0)
        printf("%d ranks (%d x %d): %.3f s, %.2f Gpoint/s, heat = %.6f\n",
               size, dims[0], dims[1], t, (double)N * N * steps / t / 1e9, total);
    MPI_Type_free(&column);
    free(u); free(v);
    MPI_Finalize();
    return 0;
}
```

## Overlapping communication with computation

The interior of a subdomain, everything except a one-cell rim, does not need any ghost values. So a
rank can post its receives and sends with `MPI_Irecv` and `MPI_Isend`, update the interior while
the messages travel, wait with `MPI_Waitall`, and finally update the rim. Without overlap a step
takes $T_{\text{comm}} + T_{\text{interior}} + T_{\text{rim}}$; with perfect overlap it takes

$$ \max(T_{\text{comm}}, T_{\text{interior}}) + T_{\text{rim}}. $$

```python run
def step(n_local, c, alpha, beta, k=4, overlap=True):
    """2D block of n_local x n_local cells, k neighbours, one ghost layer of doubles."""
    t_interior = c * (n_local - 2) ** 2
    t_rim = c * (4 * n_local - 4)
    t_comm = k * (alpha + 8 * beta * n_local)
    if overlap:
        return max(t_comm, t_interior) + t_rim
    return t_comm + t_interior + t_rim

c, alpha, beta = 5e-9, 1.5e-6, 1 / 0.4e9      # 0.4 GB/s per rank: a shared network port
for n in [16, 64, 256, 1024]:
    a, b = step(n, c, alpha, beta, overlap=False), step(n, c, alpha, beta)
    print(f"block {n:5d}^2: no overlap {a * 1e6:9.1f} us, overlap {b * 1e6:9.1f} us, gain {a / b:4.2f}x")
```

Overlap helps most in the middle range, where communication and computation are comparable; for
large blocks compute dominates anyway, and for tiny blocks there is no interior left to hide
behind. Two practical warnings. First, many MPI libraries make progress on a message only when
the program calls into MPI, so a long computation between `MPI_Isend` and `MPI_Wait` may delay the
transfer itself; calling `MPI_Test` occasionally, or a dedicated progress thread, helps. Second,
measure: overlap is a hypothesis about the hardware until a timing confirms it.

## Scaling killers at thousands of ranks

Halo exchanges involve only neighbours. Three other effects involve everybody.

**Global collectives.** Many algorithms need a global number every step: the time-step size in
an explicit fluid code (the minimum over all cells), a residual norm, or the two dot products of
each conjugate-gradient iteration (sci-300). Each is an `MPI_Allreduce` costing about $2 \log_2
p \cdot \alpha$ for small messages (dist-300 lesson 5): only some tens of microseconds even at
$10^5$ ranks, but at the scale where each rank's computation per step is itself tens of
microseconds, that is the whole budget. Remedies are algorithmic: reduce less often, combine several
reductions into one message, use non-blocking `MPI_Iallreduce` overlapped with work, or use
"communication-avoiding" and "pipelined" variants of Krylov solvers.

**Load imbalance.** A bulk-synchronous step (compute, exchange, repeat) takes as long as its
*slowest* rank. If one subdomain contains the shock front, the refined mesh region or the dense
cluster of particles, every other rank waits. Measure imbalance as $\max_r t_r / \operatorname{mean}_r
t_r$ from per-rank timers, and fix it by **repartitioning**: graph partitioners such as METIS and
ParMETIS, space-filling curves, or dynamic load balancing that moves work between ranks.

**System noise.** Even perfectly balanced ranks do not take exactly the same time: the operating
system, interrupts, other jobs' network traffic and clock-speed changes add small random delays,
called **jitter** or **OS noise**. Each rank's delay is small, but a synchronising step waits for
the *maximum* over all ranks, and the maximum of many random numbers grows with their count.

```python run
import numpy as np

rng = np.random.default_rng(0)
t0, sigma, steps = 1.0e-3, 0.03e-3, 200        # 1 ms of work per step, 3% noise per rank

for p in [1, 16, 256, 4096, 16384]:
    work = t0 + sigma * np.abs(rng.standard_normal((steps, p)))   # each rank's time per step
    synced = work.max(axis=1).sum()            # every step waits for the slowest rank
    ideal = steps * t0
    print(f"p = {p:6d}: {synced / ideal - 1:6.1%} slower than noise-free, "
          f"average rank busy only {work.mean() * steps / synced:5.1%} of the time")
```

A 3% wobble per rank costs over 10% at sixteen thousand ranks, because some rank is almost always
unlucky. Remedies: synchronise less (the last exercise shows that neighbour-only synchronisation
absorbs noise better than global synchronisation), dedicate one core per node to the operating
system ("core specialisation"), and keep ranks pinned so they are not moved.

## Hybrid MPI + OpenMP and running at scale

A node with 128 cores can run 128 MPI ranks (**flat MPI**) or, say, 8 ranks of 16 OpenMP threads
(**hybrid**). Flat MPI is simpler and often fastest on one node, but hybrid has advantages at
scale:

* **Fewer, larger messages.** 8 ranks per node exchange 8 subdomains' surfaces instead of 128, and
  less of the domain is ghost cells.
* **Less memory** for data every rank duplicates (tables, mesh metadata, MPI's own buffers, which
  grow with the number of ranks).
* **A natural fit to NUMA**: one rank per socket or per NUMA domain, its threads on that domain's
  cores, so first touch puts each rank's data in its own memory (lesson 2).

Initialise MPI with `MPI_Init_thread` and state how threads will call MPI; `MPI_THREAD_FUNNELED`
(only the main thread calls MPI) is the common, safe choice used above. Thread pinning and rank
placement are set at launch time; lesson 7 shows the SLURM options. In Python, **mpi4py** gives
the same calls with NumPy buffers (uppercase methods such as `Sendrecv` take buffers and run at C
speed; lowercase ones pickle Python objects and are slow for arrays):

```python
# halo_mpi4py.py: mpirun -np 4 python3 halo_mpi4py.py
from mpi4py import MPI
import numpy as np

comm = MPI.COMM_WORLD
dims = MPI.Compute_dims(comm.Get_size(), 2)              # like MPI_Dims_create
cart = comm.Create_cart(dims, periods=[False, False], reorder=True)
up, down = cart.Shift(0, 1)                              # MPI.PROC_NULL at the edges
left, right = cart.Shift(1, 1)

nx, ny = 512, 512
u = np.zeros((nx + 2, ny + 2))
for _ in range(100):
    cart.Sendrecv(u[1, 1:-1].copy(), dest=up, recvbuf=u[-1, 1:-1], source=down)      # rows
    cart.Sendrecv(u[-2, 1:-1].copy(), dest=down, recvbuf=u[0, 1:-1], source=up)
    col = np.empty(nx)
    cart.Sendrecv(np.ascontiguousarray(u[1:-1, 1]), dest=left, recvbuf=col, source=right)
    if right != MPI.PROC_NULL: u[1:-1, -1] = col                                     # columns: copy,
    cart.Sendrecv(np.ascontiguousarray(u[1:-1, -2]), dest=right, recvbuf=col, source=left)
    if left != MPI.PROC_NULL: u[1:-1, 0] = col                                       # they are strided
    u[1:-1, 1:-1] = 0.25 * (u[:-2, 1:-1] + u[2:, 1:-1] + u[1:-1, :-2] + u[1:-1, 2:])
```

(The update overwrites `u` in place, which NumPy evaluates using temporaries, so it is a correct
Jacobi step.) Finally, when you report scaling, report it properly:

* State the problem size, the hardware (cores per node, network), the decomposition, and whether
  it is strong or weak scaling.
* Use the best *single-node* or serial time as the baseline, and say which.
* Give times per step from several runs, with the variation, and exclude start-up and I/O, or show
  them separately.
* Plot efficiency, not just speed-up: a speed-up of 400 on 1,024 ranks looks good on a log-log plot
  and is 39% efficiency.

:::warning Common mistakes
1. **Choosing slabs because they are easy.** Slab decomposition caps $p$ at $N$ and sends the
   largest faces. Use `MPI_Dims_create` and a 2D or 3D decomposition from the start.
2. **Many small messages.** Send each neighbour one message per step, packing all variables
   together; each message costs a full latency.
3. **Ignoring placement.** Consecutive ranks are usually placed on the same node. With
   `reorder = 1` in `MPI_Cart_create` the library may renumber ranks to match the hardware;
   otherwise, choose the mapping yourself.
4. **Assuming non-blocking means overlapped.** Progress may happen only inside MPI calls; measure
   whether overlap occurs.
5. **Reporting speed-up against a weak baseline.** The baseline is the best serial or single-node
   time, not the parallel code on one rank.
6. **Synchronising every step for diagnostics.** An `MPI_Allreduce` or `MPI_Barrier` each step just
   to print a residual can cost more than the step at scale. Reduce every 100 steps.
7. **Forgetting the threads.** A hybrid job with `OMP_NUM_THREADS` unset may start 128 threads in
   each of 128 ranks on one node, 16,384 threads on 128 cores. Always set it (lesson 7).
:::

:::quiz Quick check
- q: "A cube of $N^3$ cells is split among $p = 64$ ranks. Which decomposition sends the fewest bytes per rank per step?"
  options: ["Slabs ($64 \\times 1 \\times 1$)", "Pencils ($8 \\times 8 \\times 1$)", "Blocks ($4 \\times 4 \\times 4$)", "All send the same amount"]
  answer: C
  solution: |
    1. Slabs: 2 faces of $N^2$ cells: $2N^2$.
    2. Pencils: 4 faces of $N \cdot N/8$: $N^2/2$.
    3. Blocks: 6 faces of $(N/4)^2$: $6N^2/16 = 0.375 N^2$.
    4. Blocks have the smallest surface for the same volume, so **C**.
- q: "With latency 2 microseconds and bandwidth 25 GB/s, roughly what message size takes twice as long as an empty message?"
  options: ["5 KB", "50 KB", "500 KB", "5 MB"]
  answer: B
  solution: |
    1. Twice the latency means the transfer time equals $\alpha$: $n/B = 2 \times 10^{-6}$ s.
    2. $n = 2 \times 10^{-6} \times 25 \times 10^9 = 50{,}000$ bytes, about 50 KB.
    3. Below this size latency dominates, which is why small messages should be aggregated.
- q: "Which of these limit strong scaling at thousands of ranks even when halo exchanges are cheap? Select all that apply."
  type: multi
  options: ["An `MPI_Allreduce` every time step", "Random per-rank delays from the operating system", "One rank owning a much more expensive part of the domain", "Using `MPI_Type_vector` for columns"]
  answer: [A, B, C]
  solution: |
    1. A: global collectives cost a latency that grows like $\log p$ and synchronise all ranks.
    2. B: each synchronised step waits for the maximum of the per-rank delays, which grows with $p$.
    3. C: load imbalance makes everyone wait for the slowest rank.
    4. D is a way to describe strided data so it can be sent without packing; it does not limit scaling.
- q: "With perfect overlap, a step whose halo exchange takes 40 us, interior update 100 us and rim update 10 us takes:"
  options: ["150 us", "110 us", "100 us", "140 us"]
  answer: B
  solution: |
    1. The exchange runs during the interior update: $\max(40, 100) = 100$ us.
    2. The rim needs the ghost values, so it comes after: $100 + 10 = 110$ us.
    3. 150 is the time without overlap; 100 forgets the rim; 140 overlaps the wrong parts.
:::

## Exercises

:::exercise [easy] A balanced process grid
Write `dims_create(p, d)` that factors `p` into `d` factors that are as close to each other as
possible, returned as a tuple in non-increasing order (like `MPI_Dims_create`). Use this greedy
method: take the prime factors of `p` from largest to smallest and multiply each into the
currently smallest dimension.

```python starter
def dims_create(p, d):
    # your code here
    pass
```

```python tests
assert dims_create(16, 2) == (4, 4)
assert dims_create(12, 2) == (4, 3)
assert dims_create(64, 3) == (4, 4, 4)
assert dims_create(7, 2) == (7, 1)
assert dims_create(24, 3) == (3, 2, 2) or dims_create(24, 3) == (4, 3, 2)
assert dims_create(1, 3) == (1, 1, 1)
from math import prod
for p in range(1, 200):
    assert prod(dims_create(p, 3)) == p
```

:::hint
Find the prime factors by trial division. Sort them in decreasing order, start with `dims = [1] *
d`, and for each prime multiply it into `dims[dims.index(min(dims))]`. Return
`tuple(sorted(dims, reverse=True))`.
:::

:::solution
```python
def dims_create(p, d):
    primes, n, f = [], p, 2
    while f * f <= n:
        while n % f == 0:
            primes.append(f)
            n //= f
        f += 1
    if n > 1:
        primes.append(n)
    dims = [1] * d
    for q in sorted(primes, reverse=True):
        k = dims.index(min(dims))
        dims[k] *= q
    return tuple(sorted(dims, reverse=True))
```
Placing the largest primes first, each into the smallest dimension, is a good heuristic for
balance: 24 becomes $3 \cdot 2 \cdot 2 \cdot 2 \to (3, 2, 2) \to$ the last 2 joins a 2, giving
$(4, 3, 2)$. Balanced dimensions minimise the surface of each subdomain. Note that a prime number
of ranks forces slabs: 7 ranks can only be $7 \times 1$. This is one reason scaling studies use
powers of two or highly composite counts.
:::
:::

:::exercise [easy] Halo volume of a 3D block
A rank owns a block of `nx x ny x nz` cells of doubles in the interior of a 3D decomposition
(six neighbours) and exchanges `g` ghost layers (faces only, no edges or corners). Write
`halo_bytes(nx, ny, nz, g)` returning the bytes it receives per exchange, and
`ghost_fraction(nx, ny, nz, g)` returning the fraction of its stored cells (owned plus ghost
faces) that are ghosts.

```python starter
def halo_bytes(nx, ny, nz, g=1):
    # your code here
    pass

def ghost_fraction(nx, ny, nz, g=1):
    # your code here
    pass
```

```python tests
assert halo_bytes(10, 10, 10) == 6 * 100 * 8
assert halo_bytes(64, 32, 16, 2) == 2 * 2 * 8 * (32 * 16 + 64 * 16 + 64 * 32)
f = ghost_fraction(10, 10, 10)
assert abs(f - 600 / 1600) < 1e-12
assert ghost_fraction(100, 100, 100) < ghost_fraction(10, 10, 10), "bigger blocks: relatively fewer ghosts"
```

:::solution
```python
def halo_bytes(nx, ny, nz, g=1):
    faces = 2 * (ny * nz + nx * nz + nx * ny)
    return faces * g * 8

def ghost_fraction(nx, ny, nz, g=1):
    ghosts = 2 * (ny * nz + nx * nz + nx * ny) * g
    return ghosts / (nx * ny * nz + ghosts)
```
A $10^3$ block has 600 ghost cells for 1,000 owned ones: 37.5% of its memory, and of its memory
traffic, is halo. At $100^3$ it is under 6%. Wider stencils need more ghost layers ($g = 2$ for a
fourth-order scheme), multiplying the halo. This is the surface-to-volume ratio again, and the
reason strong scaling stops paying once blocks get small.
:::
:::

:::exercise [medium] Rank placement on nodes
A `px x py` process grid numbers its ranks row-major: rank `r` is at `(r // py, r % py)`. Each
node holds `rpn` ranks. Write `internode_pairs(px, py, node_of)` that counts the neighbouring pairs
(horizontal and vertical, non-periodic) whose ranks are on different nodes, where `node_of(i, j)`
gives the node of the rank at grid position `(i, j)`. Then write `consecutive(py, rpn)` returning
a `node_of` function for the default placement (ranks `0..rpn-1` on node 0, and so on), and
`tiled(bx, by, py)` returning one that gives each node a `bx x by` tile of the grid (tiles numbered
row-major; assume `by` divides `py`).

```python starter
def internode_pairs(px, py, node_of):
    # your code here
    pass

def consecutive(py, rpn):
    # your code here
    pass

def tiled(bx, by, py):
    # your code here
    pass
```

```python tests
assert internode_pairs(16, 16, consecutive(16, 16)) == 240, "one grid row per node: every vertical pair crosses"
assert internode_pairs(16, 16, tiled(4, 4, 16)) == 96
assert internode_pairs(4, 4, consecutive(4, 16)) == 0, "everything on one node"
assert internode_pairs(8, 8, tiled(8, 1, 8)) == 56, "columns of 8 per node: horizontal pairs cross"
node = tiled(2, 4, 8)
assert node(0, 0) == node(1, 3) and node(0, 4) != node(0, 3) and node(2, 0) == 2
```

:::hint
Count pairs `((i, j), (i + 1, j))` for `i < px - 1` and `((i, j), (i, j + 1))` for `j < py - 1`.
Consecutive placement: rank `i * py + j` is on node `(i * py + j) // rpn`. Tiled: node
`(i // bx) * (py // by) + j // by`.
:::

:::solution
```python
def internode_pairs(px, py, node_of):
    count = 0
    for i in range(px):
        for j in range(py):
            if i + 1 < px and node_of(i, j) != node_of(i + 1, j):
                count += 1
            if j + 1 < py and node_of(i, j) != node_of(i, j + 1):
                count += 1
    return count

def consecutive(py, rpn):
    return lambda i, j: (i * py + j) // rpn

def tiled(bx, by, py):
    return lambda i, j: (i // bx) * (py // by) + j // by
```
With 16 ranks per node and one grid row per node, all 240 vertical pairs cross the network.
Square $4 \times 4$ tiles per node cut that to 96, 2.5 times fewer messages through the network
ports, for the same reason that square subdomains beat strips: a square has the shortest boundary.
MPI implementations can do this for you (`reorder = 1` in `MPI_Cart_create`, or the launcher's
mapping options), but they do not always; tools such as the launcher's rank-file option let you
place ranks explicitly.
:::
:::

:::exercise [medium] How far does it scale?
Using the model `T(p) = c * N**3 / p + k * (alpha + 8 * beta * face)` from the lesson, write
`efficiency(N, p, decomp, c, alpha, beta)` (with `T(1) = c * N**3`, no communication) and
`max_ranks(N, decomp, c, alpha, beta, target=0.5)` returning the largest power of two `p`, no
larger than the decomposition's limit (`N` for slabs, `N**2` for pencils, `N**3` for blocks), with
efficiency at least `target`.

```python starter
def efficiency(N, p, decomp, c, alpha, beta):
    # your code here
    pass

def max_ranks(N, decomp, c, alpha, beta, target=0.5):
    # your code here
    pass
```

```python tests
args = (5e-9, 1.5e-6, 1 / 0.4e9)
assert efficiency(512, 1, "block", *args) < 1.0, "even p = 1 pays for the exchange in this model"
assert abs(efficiency(256, 8, "block", *args) - (5e-9 * 256**3) / (8 * (5e-9 * 256**3 / 8 + 6 * (1.5e-6 + 8 * 128**2 / 0.4e9)))) < 1e-12
assert max_ranks(512, "slab", *args) == 32
assert max_ranks(512, "slab", *args, target=0.9) == 4
assert max_ranks(512, "block", *args) > max_ranks(512, "pencil", *args) > max_ranks(512, "slab", *args, target=0.9)
assert max_ranks(64, "block", 5e-9, 1e-4, 1 / 0.4e9) < max_ranks(64, "block", *args), "higher latency: scales less"
```

:::hint
Write `step_time` first, as in the lesson, with `face = N*N`, `N*N/sqrt(p)` or `(N/p**(1/3))**2`.
Then loop `p = 1, 2, 4, ...` up to the limit, remembering the last `p` that meets the target
(efficiency does not have to be monotonic, so check them all).
:::

:::solution
```python
def step_time(N, p, decomp, c, alpha, beta):
    comp = c * N**3 / p
    if decomp == "slab":
        k, face = 2, N * N
    elif decomp == "pencil":
        k, face = 4, N * N / p ** 0.5
    else:
        k, face = 6, (N / p ** (1 / 3)) ** 2
    return comp + k * (alpha + 8 * beta * face)

def efficiency(N, p, decomp, c, alpha, beta):
    return c * N**3 / (p * step_time(N, p, decomp, c, alpha, beta))

def max_ranks(N, decomp, c, alpha, beta, target=0.5):
    limit = {"slab": N, "pencil": N**2, "block": N**3}[decomp]
    best, p = None, 1
    while p <= limit:
        if efficiency(N, p, decomp, c, alpha, beta) >= target:
            best = p
        p *= 2
    return best
```
For a $512^3$ grid with 0.4 GB/s per rank, slabs keep 90% efficiency only up to 4 ranks and 50%
up to 32, pencils stay above 50% up to 512 ranks and blocks up to 4,096, where the
faces are small but the compute per rank has shrunk even more. Higher latency lowers every limit,
because at large $p$ the six latencies per step dominate. The model is crude (one face cost for all neighbours, no collectives, no noise), but it
is enough to choose a decomposition and to know roughly where scaling must end, which is exactly
what a proposal for computing time asks you to justify.
:::
:::

:::exercise [hard] A 2D decomposition with a periodic domain
Generalise the lesson's simulation to a **periodic** grid (the left neighbour of column 0 is the
last column, and so on). Write `split(u, px, py)` returning a dict of blocks with one ghost layer,
`exchange(blocks, px, py)` filling all four ghost edges from the periodic neighbours, and
`run(u, px, py, steps)` that does `steps` Jacobi updates (`0.25 * sum of the four neighbours`)
and returns the gathered global array. It must match the serial periodic computation exactly.

```python starter
import numpy as np

def split(u, px, py):
    # your code here
    pass

def exchange(blocks, px, py):
    # your code here
    pass

def run(u, px, py, steps):
    # your code here
    pass
```

```python tests
import numpy as np

def serial(u, steps):
    u = u.copy()
    for _ in range(steps):
        u = 0.25 * (np.roll(u, 1, 0) + np.roll(u, -1, 0) + np.roll(u, 1, 1) + np.roll(u, -1, 1))
    return u

rng = np.random.default_rng(3)
u = rng.random((24, 36))
for px, py in [(1, 1), (2, 3), (4, 6), (3, 1), (1, 4)]:
    out = run(u, px, py, 20)
    assert out.shape == u.shape
    assert np.allclose(out, serial(u, 20), rtol=0, atol=1e-14), f"grid {px} x {py} differs from serial"
assert abs(run(u, 2, 3, 50).sum() - u.sum()) < 1e-9, "a periodic Jacobi step conserves the total"
```

:::hint
Neighbour of block `(i, j)` above is `((i - 1) % px, j)`, below `((i + 1) % px, j)`, and so on.
With `px = 1` a block is its own upper and lower neighbour, which works naturally if you read
from the neighbours' *owned* edges (`[1, 1:-1]` and `[-2, 1:-1]`) rather than their ghosts. Fill
all ghosts from the current values before any block updates.
:::

:::solution
```python
import numpy as np

def split(u, px, py):
    N, M = u.shape
    bx, by = N // px, M // py
    blocks = {}
    for i in range(px):
        for j in range(py):
            b = np.zeros((bx + 2, by + 2))
            b[1:-1, 1:-1] = u[i * bx:(i + 1) * bx, j * by:(j + 1) * by]
            blocks[i, j] = b
    return blocks

def exchange(blocks, px, py):
    for (i, j), b in blocks.items():
        b[0, 1:-1] = blocks[(i - 1) % px, j][-2, 1:-1]
        b[-1, 1:-1] = blocks[(i + 1) % px, j][1, 1:-1]
        b[1:-1, 0] = blocks[i, (j - 1) % py][1:-1, -2]
        b[1:-1, -1] = blocks[i, (j + 1) % py][1:-1, 1]

def run(u, px, py, steps):
    blocks = split(u, px, py)
    for _ in range(steps):
        exchange(blocks, px, py)
        for key, b in blocks.items():
            new = b.copy()
            new[1:-1, 1:-1] = 0.25 * (b[:-2, 1:-1] + b[2:, 1:-1] + b[1:-1, :-2] + b[1:-1, 2:])
            blocks[key] = new
    return np.block([[blocks[i, j][1:-1, 1:-1] for j in range(py)] for i in range(px)])
```
Periodicity only changes who the neighbours are: `% px` wraps the indices, which is what
`periods = {1, 1}` does in `MPI_Cart_create`. Reading the neighbours' *owned* edge cells (index 1
and -2) makes the single-block case work too, because a block then sends its own edges to itself.
All ghosts are filled before any block is updated, mirroring the MPI rule that the exchange
completes before the stencil reads the ghosts. The result agrees with `np.roll` to rounding; it is
not always bit-identical, because `np.roll`'s sum adds the four neighbours in a different order.
:::
:::

:::exercise [hard] Global or neighbour synchronisation under noise
`p` ranks sit on a ring and run `steps` steps. In step `s`, rank `r` needs `work[s, r]` seconds
of computation. Compare two programs:

* **global**: every step ends with a barrier, so step `s` ends for everyone at
  `T(s) = T(s-1) + max over r of work[s, r]` (with `T(-1) = 0`);
* **neighbour**: rank `r` can start step `s` when it and its two ring neighbours have finished
  step `s-1` (it needs their halos): `F[s, r] = max(F[s-1, r-1], F[s-1, r], F[s-1, r+1]) +
  work[s, r]`, indices modulo `p`, with `F[-1, :] = 0`.

Write `global_time(work)` and `neighbour_time(work)` returning the finishing time of the last
rank, for a NumPy array `work` of shape `(steps, p)`.

```python starter
import numpy as np

def global_time(work):
    # your code here
    pass

def neighbour_time(work):
    # your code here
    pass
```

```python tests
import numpy as np
w = np.full((10, 8), 2.0)
assert global_time(w) == 20.0 and neighbour_time(w) == 20.0, "no noise: both take steps * t0"
w = np.ones((3, 5)); w[0, 2] = 4.0
assert global_time(w) == 6.0
assert neighbour_time(w) == 6.0, "the delay spreads one neighbour per step and catches up with everyone by the end"
w = np.ones((2, 7)); w[0, 0] = 3.0
assert global_time(w) == 4.0 and neighbour_time(w) == 4.0
rng = np.random.default_rng(1)
w = 1.0 + 0.05 * np.abs(rng.standard_normal((200, 1024)))
g, n = global_time(w), neighbour_time(w)
assert n <= g + 1e-12, "neighbour synchronisation never waits longer than a global barrier"
assert n < 0.99 * g, f"with many ranks it should be noticeably faster: {n} vs {g}"
```

:::hint
`global_time` is `work.max(axis=1).sum()`. For `neighbour_time`, keep a vector `F` of length `p`
starting at zeros; each step compute `np.maximum(np.maximum(np.roll(F, 1), F), np.roll(F, -1)) +
work[s]`; return `F.max()` at the end.
:::

:::solution
```python
import numpy as np

def global_time(work):
    return float(work.max(axis=1).sum())

def neighbour_time(work):
    F = np.zeros(work.shape[1])
    for s in range(work.shape[0]):
        F = np.maximum(np.maximum(np.roll(F, 1), F), np.roll(F, -1)) + work[s]
    return float(F.max())
```
Under a global barrier, every step costs the maximum over all ranks. With only neighbour
dependences, a delay on one rank spreads outwards by one neighbour per step, and ranks far away
keep working in the meantime; delays on different ranks at different times partly overlap
instead of adding up. Neighbour synchronisation can never be slower (each `F` is at most the
corresponding global time, by induction), and with 1,024 noisy ranks it is several percent faster.
This is why scalable codes avoid unnecessary barriers and global reductions, and why "just add an
`MPI_Barrier` before the timer" distorts what you measure.
:::
:::

:::summary
- On a cluster, messages cost $\alpha + \beta n$ with $\alpha$ and $\beta$ depending on the path: shared memory inside a node, RDMA over a low-latency network between nodes. Ranks on a node share its network port. Aggregate small messages.
- A domain-decomposed code costs $c N^3/p$ for computing plus $k(\alpha + 8\beta A)$ for halos. The **surface-to-volume ratio** decides scalability: **block** decompositions beat **pencils**, which beat **slabs**; model before implementing.
- Use `MPI_Dims_create`, a **Cartesian communicator** and `MPI_Cart_shift` for process grids, and derived datatypes for strided columns. Simulate the decomposition in Python first: the gathered result must equal the serial one.
- **Overlap**: post non-blocking exchanges, update the interior, wait, then update the rim: $\max(T_{comm}, T_{int}) + T_{rim}$. Measure that the overlap actually happens.
- At thousands of ranks, **global collectives**, **load imbalance** and **system noise** dominate: every synchronised step waits for the slowest rank. Synchronise less, balance the load, pin processes.
- **Hybrid MPI + OpenMP** (a few ranks per node, threads inside) means fewer messages, less duplicated memory and NUMA-friendly placement. Place ranks so neighbours share nodes.
- Report scaling with the problem size, hardware, baseline, variation and **efficiency**.
:::
