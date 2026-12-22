---
title: "Parallel numerical algorithms"
minutes: 115
objectives:
  - "Model the parallel run time of an iterative solver and predict where strong scaling stops"
  - "Distribute sparse matrices and vectors, and implement SpMV with halo (ghost) exchanges"
  - "Explain why global reductions limit Krylov methods at scale, and how pipelined and reduction-free methods help"
  - "Build domain-decomposition preconditioners and explain why a coarse space is needed for scalable iteration counts"
  - "Describe parallel FFTs and particle methods (cell lists, Ewald summation, PME and the fast multipole method)"
---

You have a preconditioned CG solver for the 3D Poisson equation that takes 40 seconds on one core. On 16 cores it
takes 3 seconds. On 128 cores it takes 1.2 seconds, and on 1024 cores, 1.5 seconds: slower than on 128. Nothing is
broken. The matrix-vector products shrank as you added cores, but every iteration still contains two global dot
products whose cost *grows* with the number of cores, and your block-Jacobi preconditioner gets weaker as the
subdomains get smaller, so the iteration count crept up too. Parallel numerical algorithms are about these effects:
which parts of a numerical method parallelise, which parts fight back, and how to redesign the method itself,
not just the code, so that it keeps scaling. This lesson uses the MPI vocabulary of sci-301 lesson 5 (ranks, halos,
collectives) and the solvers of lessons 1 to 3; since the browser has no MPI, the experiments simulate the
distributed data structures in NumPy, which is also how you should debug a parallel algorithm before running it on
a cluster.

## A performance model for a parallel solver

Write the time of one iteration of a solver on $p$ processes as a sum of three terms:

$$
T(p) \approx \underbrace{\frac{W}{p}}_{\text{local work}} \;+\; \underbrace{c_h\big(\alpha + \beta\,S(p)\big)}_{\text{halo exchange}} \;+\; \underbrace{c_r\,\alpha\log_2 p}_{\text{global reductions}} ,
$$

where $W$ is the serial work (for SpMV-dominated codes, set by memory bandwidth), $S(p)$ the number of bytes on a
subdomain's surface, $\alpha$ the message latency and $\beta$ the inverse bandwidth. For a 3D grid of $n$ unknowns
split into cubes, $S(p) \propto (n/p)^{2/3}$: the **surface-to-volume** effect from sci-301. The third term is new
here: each dot product is an `MPI_Allreduce`, whose latency grows like $\log p$ and which *synchronises every
process*. CG needs two per iteration.

**Strong scaling** fixes the problem and adds processes; the **parallel efficiency** $E(p) = T(1)/(p\,T(p))$
eventually collapses because the first term shrinks and the other two do not. **Weak scaling** grows the problem
with $p$ (fixed $n/p$); ideally the time per iteration stays constant, and the reduction term's slow $\log p$
growth is the main enemy, along with any growth in the *number* of iterations.

```python run
import numpy as np

bw_core = 5e9          # bytes/s of memory bandwidth per core (SpMV is bandwidth-bound)
bytes_per_unknown = 160  # matrix row (7 values + indices) plus the vectors CG streams through
alpha = 2e-6           # network latency, seconds
beta = 1 / 10e9        # seconds per byte (10 GB/s links)

def cg_iteration_time(n, p):
    work = n * bytes_per_unknown / bw_core / p
    m = (n / p) ** (1 / 3)                           # side of a cubic subdomain
    halo = 0 if p == 1 else 6 * (alpha + beta * 8 * m * m)
    reductions = 0 if p == 1 else 2 * 2 * alpha * np.log2(p)   # two allreduces, ~2 alpha log p each
    return work, halo, reductions

for n in [256**3, 1024**3]:
    t1 = sum(cg_iteration_time(n, 1))
    print(f"n = {n:,} unknowns, one core: {t1 * 1e3:.1f} ms per iteration")
    for p in [8, 64, 512, 4096, 32768]:
        w, h, r = cg_iteration_time(n, p)
        T = w + h + r
        print(f"  p = {p:6d}: {T * 1e6:9.1f} us  (work {w / T:4.0%}, halo {h / T:4.0%}, reductions {r / T:4.0%})"
              f"  efficiency {t1 / (p * T):5.1%}")
```

With $256^3$ unknowns the efficiency is excellent at 64 cores and has collapsed by 32,768, where each core owns
only 512 unknowns and the iteration is pure latency. The larger problem scales much further. Two lessons follow.
First, **know your granularity**: below roughly $10^4$ to $10^5$ unknowns per core, iterative solvers stop
scaling on typical networks. Second, the model counts *time per iteration*; if the preconditioner gets weaker with
$p$, the iteration count multiplies everything, which is often the bigger effect (section 4). Real machines add
effects this model ignores, such as memory bandwidth that saturates before all cores of a socket are busy, which
makes the one-node "speed-up" look worse and the multi-node scaling look better than it is. Always state the
baseline.

## Distributed sparse matrices and SpMV

The standard layout (PETSc, Trilinos, hypre) gives each process a contiguous block of **rows** of $A$ and the
matching entries of the vectors. To compute its rows of $\mathbf y = A\mathbf x$, a process needs the entries of
$\mathbf x$ in every column where its rows have non-zeros. Those owned by other processes are **ghost** (or **halo**)
entries: before each SpMV, every process sends the values its neighbours need and receives its ghosts. Then the local
product runs exactly as in lesson 1, on a local matrix whose columns are "owned entries, then ghosts".

How many ghosts each process needs depends on how the unknowns are distributed. For a mesh, this is a **graph
partitioning** problem: split the vertices into $p$ equal parts with the fewest cut edges. Tools such as METIS,
ParMETIS, Scotch and KaHIP do this for unstructured meshes; for structured grids, blocks beat strips.

```python run
import numpy as np
import scipy.sparse as sp

N = 64
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N))
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsr()
x = np.random.default_rng(0).standard_normal(N * N)
y_serial = A @ x

def distributed_spmv(A, x, owner, p):
    """Simulate p processes: each owns some rows/entries; collect ghosts, multiply locally."""
    y = np.zeros_like(x)
    ghosts_per_rank = []
    for rank in range(p):
        rows = np.flatnonzero(owner == rank)
        A_loc = A[rows]                                   # this rank's rows (all columns, for simplicity)
        needed = np.unique(A_loc.indices)                 # columns it touches
        ghosts = needed[owner[needed] != rank]            # ... that other ranks own: to be received
        ghosts_per_rank.append(len(ghosts))
        x_local = np.zeros_like(x)                        # what this rank can see after the exchange
        x_local[rows] = x[rows]
        x_local[ghosts] = x[ghosts]
        y[rows] = A_loc @ x_local
    return y, ghosts_per_rank

I, J = np.indices((N, N))
p = 16
strips = (I * p // N).ravel()                             # 16 horizontal strips
blocks = ((I * 4 // N) * 4 + (J * 4 // N)).ravel()        # a 4 x 4 grid of blocks
for name, owner in [("strips", strips), ("blocks", blocks)]:
    y, g = distributed_spmv(A, x, owner, p)
    print(f"{name:6s}: max ghosts per rank {max(g):3d}, total ghosts {sum(g):5d}, "
          f"matches serial SpMV: {np.allclose(y, y_serial)}")
```

Each strip needs two full rows of neighbours ($2N = 128$ ghosts), each block only four short edges ($4 \times 16 = 64$
for an interior block). With more processes the advantage of blocks grows, which is the 2D version of the slab,
pencil and block comparison from sci-301. Notice the debugging pattern: simulate the distributed data structure in
one process, and check the result against the serial one *before* writing a single MPI call.

## Parallel Krylov methods: the cost of a dot product

A dot product of distributed vectors is a local partial sum followed by an `MPI_Allreduce`. It moves only 8 bytes,
but costs a latency of order $\alpha\log p$ and, worse, **synchronises all processes**: one slow process (load
imbalance, operating-system noise) delays everyone. At $10^4$ to $10^5$ processes the reductions of CG, not its
SpMVs, often dominate. Three families of algorithms respond:

- **Pipelined CG** (Ghysels and Vanroose) rearranges the recurrences so that the single fused reduction of an
  iteration can be started with a non-blocking `MPI_Iallreduce` and overlapped with the SpMV and preconditioner. It
  costs a few extra vector operations and slightly worse rounding behaviour.
- **Communication-avoiding** or **$s$-step** Krylov methods compute $s$ basis vectors at once and orthogonalise
  them together, so there is one reduction per $s$ steps. Numerical stability needs a well-conditioned basis
  (Newton or Chebyshev polynomials rather than monomials).
- **Reduction-free** iterations: if bounds $[\lambda_{\min}, \lambda_{\max}]$ on the spectrum are known, the
  **Chebyshev iteration** needs no dot products at all. It is popular as a multigrid smoother on GPUs and at extreme
  scale. One exercise below implements it.

Fusing reductions also helps: compute $\mathbf r^T\mathbf r$ and $\mathbf r^T\mathbf z$ in one `Allreduce` of a 2-vector
instead of two separate calls; PETSc's "single reduction" CG variants do this.

## Domain decomposition preconditioners

The natural parallel preconditioner solves on each process's subdomain independently. **Block Jacobi** applies
$A_i^{-1}$ to the residual restricted to subdomain $i$ (using an exact or incomplete local solve) and does no
communication at all. **Additive Schwarz** lets subdomains **overlap** by a few layers and adds up the local
corrections, which couples neighbouring subdomains and helps considerably.

But both have a fatal flaw: information travels only one subdomain per iteration. A source in one corner of the
domain needs about $\sqrt p$ (2D) iterations to be felt in the opposite corner, so iteration counts grow with $p$.
The theory (Widlund, Dryja and others) gives condition numbers like $O(1/(Hh))$ for one-level methods, where $H$ is
the subdomain size. The cure is a **coarse space**: a small global problem, with one or a few unknowns per
subdomain, that carries information across the whole domain in one step. With a coarse space the condition number
becomes $O(1 + H/\delta)$ for overlap $\delta$, *independent of the number of subdomains*. Multigrid (lesson 2) is
the extreme case: a whole hierarchy of coarse spaces.

:::example One level versus two levels
**Problem.** Solve the 2D Poisson problem on a $96 \times 96$ grid with PCG and three preconditioners: block Jacobi
on $p$ square subdomains, additive Schwarz with an overlap of 2 grid lines, and the same additive Schwarz plus a
coarse space of bilinear "hat" functions centred on the interior subdomain corners. Compare iteration counts for
$p = 4$ to 1024.

**Plan.** Simulate the subdomains as index sets of the global vector; factorise each local matrix once. The
two-level preconditioner is $M^{-1} = \sum_i R_i^T A_i^{-1}R_i + Z(Z^TAZ)^{-1}Z^T$, where the columns of $Z$ are the
coarse basis functions. Every term is SPD, so PCG applies.

**Solution.**

1. Build the index set of each subdomain, extended by $\delta$ layers for the overlapping version.
2. Build $Z$ from 1D hat functions on a coarse grid of spacing $1/q$ via a Kronecker product, and invert the small
   matrix $Z^TAZ$ once.
3. Run PCG with each preconditioner.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def poisson2d(N):
    h = 1 / (N + 1)
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
    E = sp.identity(N)
    return (sp.kron(E, T) + sp.kron(T, E)).tocsr()

def pcg(A, b, Minv, rtol=1e-8, maxiter=5000):
    x = np.zeros_like(b); r = b.copy(); z = Minv(r); p = z.copy(); rz = r @ z
    for k in range(1, maxiter + 1):
        Ap = A @ p; a = rz / (p @ Ap); x += a * p; r -= a * Ap
        if np.linalg.norm(r) <= rtol * np.linalg.norm(b):
            return x, k
        z = Minv(r); rz_new = r @ z; p = z + (rz_new / rz) * p; rz = rz_new
    return x, maxiter

def schwarz(A, N, q, delta):
    I, J = np.indices((N, N))
    parts = []
    for a in range(q):
        for c in range(q):
            i0, i1, j0, j1 = a * N // q, (a + 1) * N // q, c * N // q, (c + 1) * N // q
            inside = (I >= i0 - delta) & (I < i1 + delta) & (J >= j0 - delta) & (J < j1 + delta)
            parts.append(np.flatnonzero(inside.ravel()))
    solvers = [spla.splu(A[ix][:, ix].tocsc()) for ix in parts]
    def apply(r):
        z = np.zeros_like(r)
        for ix, lu in zip(parts, solvers):
            z[ix] += lu.solve(r[ix])            # each rank: a local solve, no communication
        return z
    return apply

def coarse_space(A, N, q):
    x = np.arange(1, N + 1) / (N + 1)
    centres = np.arange(1, q) / q
    phi = np.maximum(0, 1 - np.abs(x[:, None] - centres[None, :]) * q)   # 1D hats, N x (q-1)
    Z = sp.csr_matrix(np.kron(phi, phi))
    A0_inv = np.linalg.inv((Z.T @ A @ Z).toarray())                      # small global problem
    return lambda r: Z @ (A0_inv @ (Z.T @ r))

N = 96
A = poisson2d(N)
b = np.ones(N * N)
print(f"{'p':>5s} {'block Jacobi':>13s} {'Schwarz(2)':>11s} {'two-level':>10s}")
for q in [2, 4, 8, 16, 32]:
    bj = schwarz(A, N, q, 0)
    asm = schwarz(A, N, q, 2)
    coarse = coarse_space(A, N, q)
    its = [pcg(A, b, M)[1] for M in (bj, asm, lambda r: asm(r) + coarse(r))]
    print(f"{q * q:5d} {its[0]:13d} {its[1]:11d} {its[2]:10d}")
```

**Check.** Block Jacobi's count roughly quadruples from 4 to 1024 subdomains, overlapping Schwarz grows more slowly
but still grows, and the two-level method stays around 20 iterations however many subdomains there are. The coarse
problem has only $(q-1)^2$ unknowns, but it must be solved globally (gathered to one process, or solved in
parallel itself), which is the price of scalability.
:::

In production, the coarse space is built algebraically (smoothed aggregation, GenEO's local eigenproblems for
high-contrast coefficients), multigrid hierarchies agglomerate their coarsest levels onto fewer processes, and the
libraries PETSc (with `-pc_type gamg`, `bddc` or `hpddm`), hypre and Trilinos do this for you. Your job is to know
that a one-level preconditioner cannot scale, and to measure iteration counts as well as time per iteration in every
scaling study.

## Parallel FFTs

The fast Poisson solvers of lesson 3, plane-wave electronic-structure codes, and the reciprocal-space part of
Ewald sums all need multidimensional FFTs of distributed arrays. The standard approach is the **transpose
method**: with a **slab** decomposition each process owns whole planes, performs local FFTs along the two
directions it holds completely, then an **all-to-all** exchange transposes the data so the third direction becomes
local. A slab decomposition of an $N^3$ grid allows at most $N$ processes; **pencil** decompositions (two
all-to-alls in sub-communicators) allow up to $N^2$. Libraries: FFTW-MPI, P3DFFT, 2DECOMP&FFT, heFFTe and the
vendors' GPU libraries.

```python run
import numpy as np

# Simulate a 2D FFT on p "ranks" with a slab (row-block) decomposition
N, p = 16, 4
rng = np.random.default_rng(0)
u = rng.standard_normal((N, N))
slabs = np.split(u, p, axis=0)                       # rank r owns rows r*N/p ... (r+1)*N/p - 1

step1 = [np.fft.fft(s, axis=1) for s in slabs]       # 1. local FFTs along the rows each rank owns
# 2. all-to-all: rank r sends column block c of its slab to rank c
blocks = [[np.split(s, p, axis=1)[c] for c in range(p)] for s in step1]
received = [np.concatenate([blocks[r][c] for r in range(p)], axis=0) for c in range(p)]
step3 = [np.fft.fft(s, axis=0) for s in received]    # 3. local FFTs along the now-complete columns

result = np.concatenate(step3, axis=1)
print("matches np.fft.fft2:", np.allclose(result, np.fft.fft2(u)))
print("bytes each rank sends in the all-to-all:", sum(b.nbytes for b in blocks[0][1:]),
      "of", step1[0].nbytes, "it holds")
```

In the all-to-all every rank sends almost all of its data to every other rank. The total traffic is the whole
array, and it crosses the network's **bisection**, so parallel FFTs are limited by global network bandwidth rather
than latency or local compute. This is why codes avoid FFTs on the largest machines when they can (multigrid for
the Poisson equation is communication-local), and why PME codes put the FFT on a subset of the processes.

## Particle methods: neighbours, Ewald sums and multipoles

Molecular dynamics, Monte Carlo of atoms and plasma simulations move particles rather than grid values, but the
same parallel ideas apply.

**Short-range forces** (Lennard-Jones, embedded-atom, most machine-learned potentials) vanish beyond a cutoff $r_c$.
Testing all $N^2/2$ pairs is wasteful; a **cell list** bins particles into cells of side at least $r_c$, so each
particle only checks its own and the 26 neighbouring cells: $O(N)$ work. Parallelising is **spatial domain
decomposition**: each process owns a region and exchanges a halo of particles within $r_c$ of its boundary, exactly
like the grid halos above. LAMMPS and GROMACS are built this way.

**Long-range Coulomb forces** decay like $1/r$; in a periodic crystal or electrolyte the sum over images converges
only conditionally. **Ewald summation** splits $1/r$ into a short-range part $\text{erfc}(\alpha r)/r$, summed in real
space with a cutoff, and a smooth long-range part $\text{erf}(\alpha r)/r$, summed in reciprocal space where it
converges fast:

$$
E = \frac12\sum_{i,j}\sum_{\mathbf n}{}' \frac{q_iq_j\,\text{erfc}(\alpha|\mathbf r_{ij} + \mathbf nL|)}{|\mathbf r_{ij} + \mathbf nL|}
+ \frac{2\pi}{V}\sum_{\mathbf k \ne 0}\frac{e^{-k^2/4\alpha^2}}{k^2}\Big|\sum_j q_je^{i\mathbf k\cdot\mathbf r_j}\Big|^2
- \frac{\alpha}{\sqrt\pi}\sum_i q_i^2
$$

(Gaussian units, overall neutrality; the prime excludes $i = j$ in the home cell). The splitting parameter $\alpha$
moves work between the two sums but does not change the answer, a built-in verification test. With the optimal
$\alpha$ plain Ewald costs $O(N^{3/2})$. **Particle-mesh Ewald** (PME) and **P3M** spread the charges onto a grid
and do the reciprocal sum with an FFT, giving $O(N\log N)$; in parallel the real-space part is a halo exchange and
the reciprocal part a distributed FFT.

:::example The Madelung constant of rock salt
**Problem.** Compute the Madelung constant $M$ of NaCl, defined by the electrostatic energy per ion pair
$E = -M/d$ with $d$ the nearest-neighbour distance, using Ewald summation on the 8-ion conventional cubic cell, and
check that the result does not depend on $\alpha$.

**Plan.** Put 4 Na$^+$ ions on an fcc lattice in a cube of side $L = 2$ (so $d = 1$) and 4 Cl$^-$ ions shifted by
$(1, 0, 0)$. Evaluate the three Ewald terms with NumPy broadcasting over ion pairs and lattice images, and over
reciprocal vectors $\mathbf k = 2\pi\mathbf m/L$. Then $M = -E_{\text{cell}}/4$.

**Solution.**

```python run
import numpy as np
from scipy.special import erfc

def ewald_energy(pos, q, L, alpha, n_real=2, k_max=6):
    V = L**3
    r = np.arange(-n_real, n_real + 1)
    shifts = np.array(np.meshgrid(r, r, r, indexing="ij")).reshape(3, -1).T * L
    d = pos[:, None, None, :] - pos[None, :, None, :] + shifts[None, None, :, :]
    dist = np.linalg.norm(d, axis=-1)
    qq = np.broadcast_to((q[:, None] * q[None, :])[:, :, None], dist.shape)
    keep = dist > 1e-12                                       # drop i = j in the home cell
    E_real = 0.5 * np.sum(qq[keep] * erfc(alpha * dist[keep]) / dist[keep])
    m = np.arange(-k_max, k_max + 1)
    K = np.array(np.meshgrid(m, m, m, indexing="ij")).reshape(3, -1).T
    K = K[np.any(K != 0, axis=1)] * 2 * np.pi / L
    k2 = np.sum(K**2, axis=1)
    S = np.exp(1j * K @ pos.T) @ q                            # structure factor
    E_recip = 2 * np.pi / V * np.sum(np.exp(-k2 / (4 * alpha**2)) / k2 * np.abs(S) ** 2)
    E_self = -alpha / np.sqrt(np.pi) * np.sum(q**2)
    return E_real + E_recip + E_self, (E_real, E_recip, E_self)

fcc = np.array([[0, 0, 0], [0, 1, 1], [1, 0, 1], [1, 1, 0]], dtype=float)
pos = np.vstack([fcc, fcc + [1.0, 0.0, 0.0]])
q = np.array([1.0] * 4 + [-1.0] * 4)
for alpha in [1.0, 1.5, 2.0, 2.5]:
    E, parts = ewald_energy(pos, q, 2.0, alpha)
    print(f"alpha = {alpha}: M = {-E / 4:.8f}   (real {parts[0]: .4f}, reciprocal {parts[1]: .4f}, self {parts[2]: .4f})")
print("reference value: 1.74756459")
```

**Check.** For every $\alpha$ the three terms change a lot but their sum gives $M = 1.7475646$, the textbook value.
If you push $\alpha$ much higher with the same $k_{\max}$, the reciprocal sum is truncated too early and the
answer drifts: the $\alpha$-independence test catches it.
:::

The **fast multipole method** (FMM; Greengard and Rokhlin, 1987) takes another route to $O(N)$: a tree (octree)
of boxes; the field of a distant box is replaced by a truncated **multipole expansion** about its centre, translated
into **local expansions** near the target and passed down the tree. Its **Barnes-Hut** ancestor ($O(N\log N)$) uses
only the multipole step and is standard in astrophysics. FMM's communication is mostly local in the tree, which
makes it attractive at extreme scale where the all-to-all of PME hurts; the same hierarchical ideas power
**hierarchical matrices** ($\mathcal H$-matrices), which compress the dense matrices of boundary-element methods and
of kernel methods in machine learning.

:::warning Common mistakes
1. **Scaling studies without iteration counts.** If the solver needs more iterations on more processes, report
   that separately from the time per iteration; otherwise you cannot tell an algorithmic problem from a
   communication problem.
2. **Too few unknowns per process.** Strong scaling of iterative solvers ends around $10^4$ to $10^5$ unknowns per
   core. Beyond that, adding cores costs energy and time.
3. **One-level domain decomposition at scale.** Block Jacobi or ILU per subdomain cannot give $p$-independent
   iteration counts. Use a coarse space (AMG, two-level Schwarz, BDDC).
4. **Extra global reductions.** Each norm you print, each convergence check you add and each `MPI_Barrier` is a
   global synchronisation. Fuse them, and check convergence every few iterations if necessary.
5. **Strips instead of blocks.** Partition to minimise the surface (blocks, METIS), not to minimise programming
   effort.
6. **Ewald parameters without a convergence check.** Verify that the energy is independent of $\alpha$ and of the
   real and reciprocal cutoffs to the accuracy you need.
:::

:::quiz Quick check
- q: "A CG solve takes 100 s on 1 core and 2 s on 64 cores. What is the parallel efficiency on 64 cores?"
  options: ["50%", "64%", "78%", "98%"]
  answer: C
  solution: |
    1. Speed-up $S = 100/2 = 50$.
    2. Efficiency $E = S/p = 50/64 \approx 0.78$: **C**.
    3. 50% confuses the speed-up with an efficiency; 98% would need a run time of about 1.6 s.
- q: "Why do Krylov methods such as CG stop scaling at very large process counts even when the halo exchange is cheap?"
  options: ["Because SpMV cannot be parallelised", "Because each dot product is a global reduction whose latency grows with $\\log p$ and synchronises all processes", "Because CG needs more memory per process as $p$ grows", "Because the matrix must be replicated on every process"]
  answer: B
  solution: |
    1. The local work shrinks like $1/p$, but every iteration contains global reductions.
    2. Their latency grows like $\log p$ and they amplify any load imbalance: **B**.
    3. A, C and D are false: SpMV parallelises well, memory per process shrinks, and the matrix is distributed by rows.
- q: "Which preconditioners can give iteration counts that stay roughly constant as the number of subdomains grows? Select all that apply."
  type: multi
  options: ["Block Jacobi with exact local solves", "Additive Schwarz with overlap and a coarse space", "Algebraic multigrid", "Additive Schwarz with overlap but no coarse space"]
  answer: [B, C]
  solution: |
    1. A and D are one-level methods: information crosses one subdomain per iteration, so counts grow with $p$.
    2. B adds a global coarse problem that couples all subdomains at once.
    3. C is a multilevel method with a hierarchy of coarse spaces.
- q: "In Ewald summation, what happens when you increase the splitting parameter $\\alpha$ (keeping cutoffs large enough)?"
  options: ["The total energy changes", "Work moves from the real-space sum to the reciprocal-space sum, and the total stays the same", "The self-energy term vanishes", "The method becomes $O(N)$"]
  answer: B
  solution: |
    1. A larger $\alpha$ makes $\text{erfc}(\alpha r)/r$ decay faster (fewer real-space images needed) and the reciprocal Gaussians wider (more $\mathbf k$ vectors needed).
    2. The exact total does not depend on $\alpha$: **B**.
    3. The self term is $-\alpha\sum q_i^2/\sqrt\pi$, which grows with $\alpha$; O(N) scaling needs FMM, not plain Ewald.
:::

## Exercises

:::exercise [easy] The Karp-Flatt metric
The **experimentally determined serial fraction** of a code with measured speed-up $S$ on $p$ processes is
$e = \dfrac{1/S - 1/p}{1 - 1/p}$. Write `karp_flatt(S, p)`. If $e$ grows with $p$, the loss of efficiency comes from
parallel overhead (communication, imbalance) rather than from a fixed serial part.

```python starter
def karp_flatt(S, p):
    # your code here
    pass
```

```python tests
assert abs(karp_flatt(8, 8)) < 1e-12, "perfect speed-up means no serial fraction"
assert abs(karp_flatt(1 / (0.1 + 0.9 / 16), 16) - 0.1) < 1e-12, "Amdahl with f = 0.1 gives e = 0.1"
assert abs(karp_flatt(50, 64) - (1 / 50 - 1 / 64) / (1 - 1 / 64)) < 1e-15
```

:::solution
```python
def karp_flatt(S, p):
    return (1.0 / S - 1.0 / p) / (1.0 - 1.0 / p)
```
Amdahl's law $1/S = f + (1 - f)/p$ solved for $f$ gives exactly this expression, so for a code that obeys Amdahl's
law $e$ is the serial fraction and constant in $p$. Measuring $e$ at several $p$ separates a genuine serial
bottleneck (constant $e$) from overheads that grow with $p$ (increasing $e$), which is a quick diagnosis of a
scaling plot.
:::
:::

:::exercise [easy] Ghost cells of a decomposition
An $N \times N \times N$ grid (no periodicity) is split into $p_x \times p_y \times p_z$ equal boxes. With one layer of
ghost cells across every internal face, each cut plane of $N^2$ cells gives $N^2$ ghost cells to the subdomains on
each side. Write `total_ghost_cells(N, px, py, pz)`.

```python starter
def total_ghost_cells(N, px, py, pz):
    # your code here
    pass
```

```python tests
assert total_ghost_cells(64, 1, 1, 1) == 0
assert total_ghost_cells(64, 64, 1, 1) == 2 * 63 * 64**2
assert total_ghost_cells(64, 4, 4, 4) == 2 * 3 * 3 * 64**2
assert total_ghost_cells(64, 4, 4, 4) < total_ghost_cells(64, 16, 4, 1) < total_ghost_cells(64, 64, 1, 1)
```

:::solution
```python
def total_ghost_cells(N, px, py, pz):
    return 2 * N * N * ((px - 1) + (py - 1) + (pz - 1))
```
There are $p_x - 1$ cut planes perpendicular to $x$, and so on, each of $N^2$ cells, each counted on both sides.
For a fixed $p = p_xp_yp_z$ the total is smallest when $p_x + p_y + p_z$ is smallest, i.e. for the most cube-like
process grid: the surface-to-volume argument in one line. This is what `MPI_Dims_create` tries to achieve.
:::
:::

:::exercise [medium] Which ghosts does each rank need?
Rows of a sparse matrix are distributed in contiguous blocks: rank $r$ owns rows `starts[r]` to `starts[r+1] - 1`
(and the same entries of $\mathbf x$). Write `ghost_columns(A, starts)` returning, for each rank, the sorted array of
column indices that its rows reference but it does not own.

```python starter
import numpy as np

def ghost_columns(A, starts):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
N = 20
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N))
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsr()
starts = [0, 100, 200, 300, 400]                     # 4 strips of 5 grid rows
g = ghost_columns(A, starts)
assert len(g) == 4
assert np.array_equal(g[0], np.arange(100, 120)), "rank 0 needs the first grid row of rank 1"
assert np.array_equal(g[1], np.r_[np.arange(80, 100), np.arange(200, 220)])
assert all(len(x) == 40 for x in g[1:3]) and len(g[3]) == 20
D = sp.identity(50, format="csr")
assert all(len(x) == 0 for x in ghost_columns(D, [0, 25, 50])), "a diagonal matrix needs no ghosts"
```

:::solution
```python
import numpy as np

def ghost_columns(A, starts):
    A = A.tocsr()
    out = []
    for r in range(len(starts) - 1):
        lo, hi = starts[r], starts[r + 1]
        cols = np.unique(A.indices[A.indptr[lo]:A.indptr[hi]])
        out.append(cols[(cols < lo) | (cols >= hi)])
    return out
```
Because CSR stores the rows of a block contiguously, the column indices of rows `lo..hi-1` are one slice of
`A.indices`. In a real code this list is computed once (the "setup" of the communication pattern, also called a
**scatter context** in PETSc), and the owners of the ghost columns are found by searching `starts`. Every SpMV then
reuses the same message pattern.
:::
:::

:::exercise [medium] A cell list
Write `pairs_within(pos, box, rc)` for particles in a periodic cubic box of side `box` (with `box / rc >= 3`), returning
a sorted list of tuples `(i, j)` with `i < j` whose minimum-image distance is below `rc`. Use a cell list: bin
particles into $m^3$ cells with $m = \lfloor \text{box}/r_c \rfloor$ and compare each particle only with particles in
its own and the 26 neighbouring cells.

```python starter
import numpy as np

def pairs_within(pos, box, rc):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
pos = rng.uniform(0, 10.0, (400, 3))
got = pairs_within(pos, 10.0, 1.2)
d = pos[:, None, :] - pos[None, :, :]
d -= 10.0 * np.round(d / 10.0)
r = np.linalg.norm(d, axis=-1)
want = sorted((i, j) for i in range(400) for j in range(i + 1, 400) if r[i, j] < 1.2)
assert got == want, f"found {len(got)} pairs, expected {len(want)}"
assert pairs_within(np.array([[0.1, 5, 5], [9.9, 5, 5]]), 10.0, 1.0) == [(0, 1)], "pairs across the boundary count"
```

:::hint
Compute each particle's cell `c = floor(pos / (box / m)) % m` and group particle indices by cell in a dictionary keyed
by the tuple `c`. For each cell and each of the 27 offsets (including zero), look up the neighbouring cell modulo
`m`, and test distances with the minimum-image convention `d -= box * np.round(d / box)`. Collect pairs in a set
with `i < j` to avoid duplicates.
:::

:::solution
```python
import numpy as np
from itertools import product

def pairs_within(pos, box, rc):
    m = int(box // rc)
    size = box / m
    cells = np.floor(pos / size).astype(int) % m
    table = {}
    for i, c in enumerate(map(tuple, cells)):
        table.setdefault(c, []).append(i)
    found = set()
    for c, members in table.items():
        mem = np.array(members)
        for off in product((-1, 0, 1), repeat=3):
            nb = tuple((np.array(c) + off) % m)
            if nb not in table:
                continue
            other = np.array(table[nb])
            d = pos[mem][:, None, :] - pos[other][None, :, :]
            d -= box * np.round(d / box)
            close = np.linalg.norm(d, axis=-1) < rc
            for a, b in zip(*np.nonzero(close)):
                i, j = mem[a], other[b]
                if i < j:
                    found.add((int(i), int(j)))
    return sorted(found)
```
Cells of side at least $r_c$ guarantee that any pair within the cutoff sits in the same or adjacent cells, so
nothing is missed; with $m \ge 3$ the 27 neighbouring cells are distinct. Each particle is compared with about
$27\rho r_c^3$ others instead of $N$, so the cost is $O(N)$. In a parallel code each rank holds the cells of its
region plus one layer of ghost cells received from its neighbours, the particle analogue of a grid halo.
:::
:::

:::exercise [hard] Ewald summation for any neutral cell
Write `ewald_madelung_cscl(alpha)` that computes the Madelung constant of the **caesium chloride** structure (a
simple cubic cell of side $L = 1$ with $+1$ at the origin and $-1$ at the body centre), defined by $E = -M/d$ per ion
pair with $d = \sqrt3/2$ the nearest-neighbour distance. Implement the Ewald energy yourself (real-space images up
to $\pm 3$ cells, reciprocal vectors up to $|m_i| \le 8$). The result must not depend on $\alpha$ in the range 2 to 6.

```python starter
import numpy as np
from scipy.special import erfc

def ewald_madelung_cscl(alpha):
    # your code here
    pass
```

```python tests
import numpy as np
vals = [ewald_madelung_cscl(a) for a in (2.0, 3.5, 5.0, 6.0)]
assert np.allclose(vals, 1.76267477, atol=1e-6), vals
```

:::hint
With 2 ions, the energy of one cell is the energy of one ion pair, so $M = -E\,d$. Reuse the structure of the
NaCl example: real-space sum over pairs and images with the $i = j$, $\mathbf n = 0$ term removed, reciprocal sum over
$\mathbf k = 2\pi\mathbf m/L \ne 0$, and the self term $-\alpha\sum q_i^2/\sqrt\pi$.
:::

:::solution
```python
import numpy as np
from scipy.special import erfc

def ewald_madelung_cscl(alpha):
    L = 1.0
    pos = np.array([[0.0, 0.0, 0.0], [0.5, 0.5, 0.5]])
    q = np.array([1.0, -1.0])
    r = np.arange(-3, 4)
    shifts = np.array(np.meshgrid(r, r, r, indexing="ij")).reshape(3, -1).T * L
    d = pos[:, None, None, :] - pos[None, :, None, :] + shifts[None, None, :, :]
    dist = np.linalg.norm(d, axis=-1)
    qq = np.broadcast_to((q[:, None] * q[None, :])[:, :, None], dist.shape)
    keep = dist > 1e-12
    E_real = 0.5 * np.sum(qq[keep] * erfc(alpha * dist[keep]) / dist[keep])
    m = np.arange(-8, 9)
    K = np.array(np.meshgrid(m, m, m, indexing="ij")).reshape(3, -1).T
    K = K[np.any(K != 0, axis=1)] * 2 * np.pi / L
    k2 = np.sum(K**2, axis=1)
    S = np.exp(1j * K @ pos.T) @ q
    E_recip = 2 * np.pi / L**3 * np.sum(np.exp(-k2 / (4 * alpha**2)) / k2 * np.abs(S) ** 2)
    E_self = -alpha / np.sqrt(np.pi) * np.sum(q**2)
    E = E_real + E_recip + E_self
    return -E * np.sqrt(3) / 2
```
The CsCl cell contains exactly one ion pair, so the cell energy is the pair energy, and $d = \sqrt3 L/2$ converts
it to the Madelung constant 1.762675. The range of $\alpha$ is limited on both sides by the cutoffs: for small
$\alpha$ the real-space sum needs more images, for large $\alpha$ the reciprocal sum needs more $\mathbf k$ vectors.
Testing several values is the standard check that both cutoffs are adequate.
:::
:::

:::exercise [hard] Chebyshev iteration: a solver without dot products
Write `chebyshev(A, b, lmin, lmax, iters)` implementing the Chebyshev iteration for an SPD matrix with eigenvalues in
$[\lambda_{\min}, \lambda_{\max}]$, starting from $\mathbf x_0 = 0$:

$\theta = (\lambda_{\max} + \lambda_{\min})/2$, $\delta = (\lambda_{\max} - \lambda_{\min})/2$, $\sigma = \theta/\delta$, $\rho_0 = 1/\sigma$,
$\mathbf r_0 = \mathbf b$, $\mathbf d_0 = \mathbf r_0/\theta$; then for each iteration:
$\mathbf x \leftarrow \mathbf x + \mathbf d$, $\mathbf r \leftarrow \mathbf r - A\mathbf d$, $\rho_{\text{new}} = 1/(2\sigma - \rho)$,
$\mathbf d \leftarrow \rho_{\text{new}}\rho\,\mathbf d + \tfrac{2\rho_{\text{new}}}{\delta}\mathbf r$, $\rho \leftarrow \rho_{\text{new}}$.

Return `x`. No dot products or norms inside the loop.

```python starter
import numpy as np

def chebyshev(A, b, lmin, lmax, iters):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
N = 30; h = 1 / (N + 1)
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsr()
lmin = 8 / h**2 * np.sin(np.pi * h / 2) ** 2
lmax = 8 / h**2 * np.cos(np.pi * h / 2) ** 2
b = np.ones(N * N)
res = [np.linalg.norm(b - A @ chebyshev(A, b, lmin, lmax, k)) / np.linalg.norm(b) for k in (50, 100, 200)]
assert res[0] > res[1] > res[2] and res[2] < 1e-7, res
x = chebyshev(A, b, 0.9 * lmin, 1.1 * lmax, 250)
assert np.linalg.norm(b - A @ x) / np.linalg.norm(b) < 1e-6, "slightly loose bounds still converge"
```

:::hint
Translate the recurrences line by line; keep `rho` as a Python float and update it at the end of each iteration.
The only operation involving $A$ is the product `A @ d`.
:::

:::solution
```python
import numpy as np

def chebyshev(A, b, lmin, lmax, iters):
    theta = 0.5 * (lmax + lmin)
    delta = 0.5 * (lmax - lmin)
    sigma = theta / delta
    rho = 1.0 / sigma
    x = np.zeros(len(b))
    r = np.array(b, dtype=float)
    d = r / theta
    for _ in range(iters):
        x = x + d
        r = r - A @ d
        rho_new = 1.0 / (2.0 * sigma - rho)
        d = rho_new * rho * d + (2.0 * rho_new / delta) * r
        rho = rho_new
    return x
```
The iteration applies the scaled Chebyshev polynomial that is smallest on $[\lambda_{\min}, \lambda_{\max}]$ among
polynomials with $p(0) = 1$, so it achieves the same $\big((\sqrt\kappa - 1)/(\sqrt\kappa + 1)\big)^k$ rate as the CG
bound, without CG's adaptivity to the actual spectrum and without a single global reduction. The price is that you
must know (or estimate, for instance with a few Lanczos or CG steps) the spectral bounds; underestimating
$\lambda_{\max}$ makes it diverge, while loose bounds just slow it down. As a multigrid smoother you target only
the upper part of the spectrum, $[\lambda_{\max}/10, \lambda_{\max}]$, which needs no estimate of $\lambda_{\min}$.
:::
:::

:::summary
- Model time per iteration as local work $W/p$ + halo exchange (surface-to-volume) + global reductions ($\alpha\log p$); strong scaling of iterative solvers ends around $10^4$ to $10^5$ unknowns per core.
- Distributed sparse matrices are split by rows; SpMV needs a **halo exchange** of ghost entries, whose volume depends on the **partition** (blocks or METIS, not strips). Simulate distributed data structures serially and compare with the serial result first.
- Dot products are global synchronisations: fuse them, pipeline them (pipelined CG), batch them ($s$-step methods) or avoid them (Chebyshev).
- One-level domain decomposition (block Jacobi, Schwarz) needs more iterations as $p$ grows; a **coarse space** (two-level Schwarz, AMG, BDDC) makes iteration counts independent of $p$. Report iteration counts in every scaling study.
- Parallel FFTs need all-to-all transposes (slabs up to $N$ ranks, pencils up to $N^2$) and are limited by bisection bandwidth.
- Particle codes use **cell lists** and spatial decomposition for short-range forces; **Ewald**/**PME** split Coulomb sums into real-space and FFT parts; the **fast multipole method** reaches $O(N)$ with mostly local communication.
:::
