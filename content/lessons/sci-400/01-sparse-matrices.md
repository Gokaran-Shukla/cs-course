---
title: "Sparse matrices"
minutes: 100
objectives:
  - "Explain where sparsity comes from in physics and materials models, and estimate memory and flop counts for sparse versus dense storage"
  - "Choose between COO, CSR, CSC, DIA and BSR formats, and assemble large matrices quickly with vectorised COO and Kronecker products"
  - "Model sparse matrix-vector products as bandwidth-bound kernels and predict their speed"
  - "Use reorderings such as reverse Cuthill-McKee to cut bandwidth and fill-in in sparse direct solvers"
  - "Compute a few eigenvalues of a large sparse Hamiltonian with Lanczos and shift-invert"
---

A tight-binding model of a disordered graphene sheet one micrometre across has about forty million carbon
atoms. Its Hamiltonian is a forty-million-by-forty-million matrix. Stored densely in double precision, that is
$1.3 \times 10^{16}$ bytes, roughly thirteen petabytes, more memory than most supercomputers own. Yet each carbon
atom talks only to its three nearest neighbours, so each row of the matrix has four non-zero entries, and the
whole Hamiltonian fits in about two gigabytes on a laptop. The same story holds for the Poisson equation of a
transistor, the dynamical matrix of a phonon calculation, the stiffness matrix of a finite-element model and the
transition matrix of a Markov chain. At scale, almost every matrix in computational science is **sparse**: most
of its entries are zero, and an algorithm that never stores or touches those zeros wins by factors of millions.
This lesson is about storing such matrices, building them fast, multiplying by them at the speed the memory
allows, factorising them without drowning in fill-in, and finding a handful of their eigenvalues.

In sci-300 you met band matrices, `splu` and the first sparse eigenvalue solvers; in sci-301 you learnt that
most scientific kernels are limited by memory bandwidth. This module builds on both. The rest of the module
(Krylov solvers, discretised PDEs, parallel algorithms) is built on the sparse matrix as its basic data structure.

## Where sparsity comes from, and what it buys

A matrix is **sparse** when the number of non-zero entries, written **nnz**, is so much smaller than $n^2$ that it
pays to exploit it. In practice sparse matrices from physics have $\text{nnz} = O(n)$: a bounded number of
non-zeros per row, because physics is **local**. Three sources dominate:

| Source | Why it is local | Non-zeros per row |
|---|---|---|
| Finite-difference stencils | a derivative at a grid point uses only neighbouring points | 5 (2D), 7 (3D), 27 (3D compact) |
| Finite elements | a basis function overlaps only the elements that touch its node | 7 to 80, depending on order |
| Tight-binding and force-constant models | hopping and forces decay with distance and are cut off | 4 (graphene) to a few hundred |
| Graphs and Markov chains | a state connects only to a few others | the vertex degree |

The payoff is in both memory and work. A dense $n \times n$ matrix costs $8n^2$ bytes and a matrix-vector
product costs $2n^2$ flops. A sparse one costs about $12\,\text{nnz}$ bytes (an 8-byte value and a 4-byte column
index per non-zero) and $2\,\text{nnz}$ flops. Here is the arithmetic for the 3D Poisson problem on an
$N \times N \times N$ grid, whose matrix has 7 non-zeros per interior row:

```python run
for N in [32, 64, 128, 256, 512]:
    n = N**3
    nnz = 7 * N**3 - 6 * N**2          # 7 per row, minus the missing neighbours on the 6 faces
    dense_bytes = 8.0 * n * n
    csr_bytes = 12.0 * nnz + 4.0 * (n + 1)
    print(f"N = {N:4d}: n = {n:>11,d}  nnz = {nnz:>13,d}  "
          f"dense = {dense_bytes:9.2e} B   CSR = {csr_bytes:9.2e} B   ratio = {dense_bytes / csr_bytes:8.1e}")
```

At $N = 512$ a dense matrix needs $1.4 \times 10^{17}$ bytes and the sparse one about 12 gigabytes. The ratio,
about $8n^2 / (84 n) \approx n/10$, grows without bound: sparsity is not an optimisation, it is the only way the problem exists at all.

:::definition Sparsity pattern
The **sparsity pattern** (or **structure**) of a matrix is the set of positions $(i, j)$ where an entry is stored.
A stored entry may happen to be zero (an **explicit zero**); the pattern is what the data structure records.
Two matrices from the same mesh share a pattern even when their values differ, which lets solvers reuse work
such as orderings and symbolic factorisations.
:::

## Storage formats: COO, CSR, CSC and friends

There are many sparse formats because different operations want different access patterns. SciPy's
`scipy.sparse` implements the main ones; PETSc, Trilinos, Eigen and the GPU libraries use the same ideas
under slightly different names.

**COO** (coordinate) stores three arrays of length nnz: `row`, `col` and `data`. It is the simplest possible
format, entries may appear in any order, and **duplicates are summed** when you convert to another format. That
makes COO the natural format for **assembly**, where many contributions land on the same entry.

**CSR** (compressed sparse row) sorts the entries by row and replaces the `row` array by a short **row-pointer**
array `indptr` of length $n+1$: the entries of row $i$ are `data[indptr[i]:indptr[i+1]]`, with columns
`indices[indptr[i]:indptr[i+1]]`. CSR is the workhorse for matrix-vector products and row slicing.
**CSC** is the same thing by columns (equivalently, the CSR of the transpose); direct solvers such as SuperLU
like it. Let's look inside:

```python run
import numpy as np
import scipy.sparse as sp

# A 4x4 matrix, given as unordered triplets with one duplicate at (1, 1)
row  = np.array([0, 3, 1, 2, 1, 0, 1])
col  = np.array([0, 3, 1, 2, 2, 1, 1])
data = np.array([4., 9., 5., 7., 2., 1., 1.])
A = sp.coo_matrix((data, (row, col)), shape=(4, 4))
print("dense view:\n", A.toarray())

C = A.tocsr()          # duplicates summed, entries sorted by row
print("indptr :", C.indptr)
print("indices:", C.indices)
print("data   :", C.data)
for i in range(4):
    lo, hi = C.indptr[i], C.indptr[i + 1]
    print(f"row {i}: columns {C.indices[lo:hi]}, values {C.data[lo:hi]}")
```

Notice that the two contributions at $(1,1)$, 5 and 1, became a single 6. The format zoo continues:

| Format | Stores | Good for | Bad for |
|---|---|---|---|
| COO | `(row, col, value)` triplets | assembly, conversion | arithmetic, slicing |
| CSR | row pointers, column indices, values | $A\mathbf x$, row slicing, most solvers | changing the pattern |
| CSC | column pointers, row indices, values | direct factorisation, column slicing | $A\mathbf x$ on some machines |
| DIA | a few dense diagonals and their offsets | banded stencils on regular grids | anything irregular |
| BSR | small dense blocks in CSR layout | several unknowns per node (spins, orbitals, displacements) | scalar problems |
| LIL / DOK | Python lists or a dictionary | small interactive edits | anything large |

**BSR** (block sparse row) deserves a word in materials work: a tight-binding model with $m$ orbitals per atom,
or a phonon dynamical matrix with three displacements per atom, has a natural block structure. Storing one
column index per $m \times m$ block instead of per entry cuts index storage by $m^2$ and lets the inner kernel
run as a small dense product, which vectorises well (sci-301, lesson 3).

:::tip Rule of thumb
Assemble in COO (or with Kronecker products), convert once to CSR or BSR, and never change the pattern
afterwards. If you need a new value at a position that is not in the pattern, rebuild the matrix.
:::

## Building matrices fast

The slowest way to build a sparse matrix is the most obvious one: create an empty matrix and set entries one at
a time in a Python loop. Each insertion into CSR shifts the arrays, so the cost can grow like $\text{nnz}^2$; LIL
is better but still runs at Python speed. Vectorised COO assembly computes all triplets with NumPy and builds the
matrix in one call. For problems on tensor-product grids there is an even neater tool, the **Kronecker product**:
if $T_N$ is the 1D second-difference matrix, the 2D and 3D Laplacians are

$$
A_{2D} = I \otimes T + T \otimes I, \qquad A_{3D} = I \otimes I \otimes T + I \otimes T \otimes I + T \otimes I \otimes I .
$$

```python run
import time
import numpy as np
import scipy.sparse as sp

N = 60
n = N * N

def by_loop():                       # LIL, one entry at a time
    A = sp.lil_matrix((n, n))
    for i in range(N):
        for j in range(N):
            k = i * N + j
            A[k, k] = 4.0
            if i > 0: A[k, k - N] = -1.0
            if i < N - 1: A[k, k + N] = -1.0
            if j > 0: A[k, k - 1] = -1.0
            if j < N - 1: A[k, k + 1] = -1.0
    return A.tocsr()

def by_coo():                        # all triplets at once
    I, J = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
    k = (I * N + J).ravel()
    rows, cols, vals = [k], [k], [np.full(n, 4.0)]
    for di, dj in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        ok = ((I + di >= 0) & (I + di < N) & (J + dj >= 0) & (J + dj < N)).ravel()
        rows.append(k[ok]); cols.append(k[ok] + di * N + dj); vals.append(-np.ones(ok.sum()))
    return sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                         shape=(n, n)).tocsr()

def by_kron():
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N))
    E = sp.identity(N)
    return (sp.kron(E, T) + sp.kron(T, E)).tocsr()

results = {}
for f in [by_loop, by_coo, by_kron]:
    t = time.perf_counter(); results[f.__name__] = f(); dt = time.perf_counter() - t
    print(f"{f.__name__:8s}: {dt * 1e3:8.1f} ms, nnz = {results[f.__name__].nnz}")
print("all three equal:",
      abs(results["by_loop"] - results["by_coo"]).max() == 0 and abs(results["by_coo"] - results["by_kron"]).max() == 0)
```

The loop is tens of times slower even for 3,600 unknowns, and the gap grows with size. For a
million unknowns the loop takes minutes and the Kronecker product well under a second.

:::example A tight-binding Hamiltonian and its band structure
**Problem.** Build the nearest-neighbour tight-binding Hamiltonian $H = -t \sum_{\langle ij \rangle} (c_i^\dagger c_j + \text{h.c.})$
of a square lattice of $L \times L$ sites with periodic boundaries, and check its eigenvalues against the exact
band $E(\mathbf k) = -2t(\cos k_x + \cos k_y)$ with $k_x, k_y \in \{2\pi m / L\}$.

**Plan.** Periodic boundaries turn the 1D hopping matrix into a **circulant** matrix $P$ with $-t$ on the
off-diagonals and in the two corners. The 2D Hamiltonian is $I \otimes P + P \otimes I$, a Kronecker sum, just
like the Laplacian. Then compare the sorted spectrum to the sorted analytic energies.

**Solution.**

1. Build $P$ for one row of sites, including the wrap-around bonds.
2. Form $H$ with two Kronecker products; it has 4 non-zeros per row.
3. Compute all eigenvalues densely (the test lattice is small) and compare with the formula.

```python run
import numpy as np
import scipy.sparse as sp

def square_lattice_H(L, t=1.0):
    P = sp.diags([-t, -t], [-1, 1], shape=(L, L), format="lil")
    P[0, L - 1] = -t
    P[L - 1, 0] = -t
    E = sp.identity(L)
    return (sp.kron(E, P) + sp.kron(P, E)).tocsr()

L = 20
H = square_lattice_H(L)
print("n =", H.shape[0], " nnz =", H.nnz, " nnz per row =", H.nnz / H.shape[0])
print("Hermitian:", abs(H - H.T).max() == 0)

numeric = np.sort(np.linalg.eigvalsh(H.toarray()))
k = 2 * np.pi * np.arange(L) / L
KX, KY = np.meshgrid(k, k)
exact = np.sort((-2 * (np.cos(KX) + np.cos(KY))).ravel())
print("max |E_numeric - E_exact| =", np.abs(numeric - exact).max())
print("band from", numeric[0], "to", numeric[-1])
```

**Check.** The difference is at rounding level and the band runs from $-4t$ to $4t$, as the formula says. For
$L = 2000$ (four million sites) the same function builds $H$ in a second or two; only the dense diagonalisation
would have to go, which is the subject of the last section.
:::

## Sparse matrix-vector products are memory-bound

Almost every iterative algorithm in this module spends its time in **SpMV**, the sparse matrix-vector product
$\mathbf y = A\mathbf x$. For CSR it is a short loop:

```python
for i in range(n):
    s = 0.0
    for p in range(indptr[i], indptr[i + 1]):
        s += data[p] * x[indices[p]]
    y[i] = s
```

Count bytes and flops per non-zero: one 8-byte value, one 4-byte index, at least part of an 8-byte `x` entry,
and two flops (a multiply and an add). The **arithmetic intensity** is therefore at most
$2 / 12 \approx 0.17$ flop per byte, far below the machine balance of any modern processor (5 to 20 flop per
byte, sci-301 lesson 1). By the roofline model SpMV is **bandwidth-bound**: its speed is the memory bandwidth
times 0.17, whatever the processor's peak. A node with 200 GB/s of bandwidth runs SpMV at about 30 Gflop/s even
if it can do 3 Tflop/s on dense matrices.

```python run
import time
import numpy as np
import scipy.sparse as sp

N = 400
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N))
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsr()
x = np.random.default_rng(0).standard_normal(A.shape[0])

reps = 20
y = A @ x                                   # warm-up
t = time.perf_counter()
for _ in range(reps):
    y = A @ x
dt = (time.perf_counter() - t) / reps

bytes_moved = 12 * A.nnz + 4 * (A.shape[0] + 1) + 8 * 2 * A.shape[0]   # matrix + x + y (ideal reuse of x)
print(f"n = {A.shape[0]:,}, nnz = {A.nnz:,}")
print(f"time per SpMV: {dt * 1e3:.2f} ms")
print(f"effective bandwidth: {bytes_moved / dt / 1e9:.1f} GB/s, flop rate: {2 * A.nnz / dt / 1e9:.2f} Gflop/s")
```

The flop rate you see is a small fraction of what the same processor does on a dense matrix product, and the
"effective bandwidth" line is close to what a simple streaming benchmark would give. Three consequences follow,
and they shape the rest of the module:

1. **Speed comes from moving fewer bytes.** Use 32-bit indices when $n < 2^{31}$, BSR for block structure,
   single precision where the accuracy allows, and **matrix-free** operators that recompute stencil
   coefficients instead of loading them (a constant-coefficient 7-point stencil needs no matrix at all).
2. **Locality of `x` matters.** The access `x[indices[p]]` is a gather. If neighbouring rows use neighbouring
   columns, the cache lines of `x` are reused; if the numbering is random, every access may miss. Bandwidth-reducing
   orderings help SpMV as well as direct solvers.
3. **More cores do not help once the memory bus is full.** SpMV typically saturates a socket's bandwidth with
   a fraction of its cores. Scaling up means adding sockets and nodes, which is why lesson 6 is about
   distributing matrices.

## Orderings and fill-in

Sparse **direct** solvers (sci-300, lesson 6) factorise $A = LU$ or $A = LL^T$. The factors are usually much
denser than $A$: an entry that was zero becomes non-zero when elimination combines two rows, which is called
**fill-in**. How much fill you get depends dramatically on the order of the unknowns. Renumbering the unknowns
means factorising $PAP^T$ for a permutation matrix $P$, which has the same eigenvalues and the same solution up to
the renumbering, but a different pattern.

Two families of orderings dominate:

- **Bandwidth-reducing** orderings such as **reverse Cuthill-McKee** (RCM) do a breadth-first search through
  the graph of the matrix, numbering neighbours consecutively. The non-zeros cluster near the diagonal, and fill
  is confined to the band.
- **Fill-reducing** orderings such as **approximate minimum degree** (AMD, COLAMD) and **nested dissection**
  (METIS) choose the elimination order to create little fill. Nested dissection splits the mesh with a small
  separator, numbers the separator last and recurses; for 2D grids it gives $O(n \log n)$ fill and
  $O(n^{3/2})$ work, which is optimal.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.sparse.csgraph import reverse_cuthill_mckee

N = 40
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N))
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsr()

rng = np.random.default_rng(3)
p = rng.permutation(A.shape[0])
A_scrambled = A[p][:, p].tocsr()             # the same physics with a random numbering

def bandwidth(M):
    M = M.tocoo()
    return int(np.abs(M.row - M.col).max())

def fill(M, spec):
    lu = spla.splu(M.tocsc(), permc_spec=spec)
    return lu.L.nnz + lu.U.nnz

r = reverse_cuthill_mckee(A_scrambled, symmetric_mode=True)
A_rcm = A_scrambled[r][:, r].tocsr()

print(f"{'matrix':22s} {'bandwidth':>9s} {'nnz(L+U), natural':>18s} {'nnz(L+U), COLAMD':>17s}")
for name, M in [("grid numbering", A), ("random numbering", A_scrambled), ("RCM of random", A_rcm)]:
    print(f"{name:22s} {bandwidth(M):9d} {fill(M, 'NATURAL'):18d} {fill(M, 'COLAMD'):17d}")
print("nnz(A) =", A.nnz)
```

With the random numbering and no reordering, SuperLU produces factors with tens of times more non-zeros than $A$.
RCM brings the bandwidth back to about $N$, and a fill-reducing column ordering (COLAMD, SuperLU's default) beats
both. In 3D the picture is harsher: even with nested dissection the fill grows like $n^{4/3}$ and the work like
$n^2$, so for large 3D problems direct solvers give way to the iterative methods of the next lesson.

:::warning Common mistakes
1. **Building with a Python loop into CSR.** You will see `SparseEfficiencyWarning` and quadratic run time.
   Build triplets with NumPy, or use Kronecker products, and convert once.
2. **Calling `.toarray()` or `.todense()` "just to check".** On a matrix with a million rows this asks for 8
   terabytes. Check small versions of the problem densely; check large ones with `A @ x` against a known answer.
3. **Forgetting that COO sums duplicates.** This is a feature in finite-element assembly and a bug when you
   meant to overwrite an entry. If you set a value twice, you get the sum.
4. **Using `*` for products.** For the legacy `sp.*_matrix` classes `A * B` is a matrix product; for the newer
   `sp.*_array` classes it is element-wise. Always write `A @ B` and `A @ x`.
5. **Ignoring the ordering.** A matrix read from a mesh file in arbitrary node order can be 10 times slower in
   SpMV and 100 times slower to factorise than the same matrix reordered with RCM or METIS.
6. **Expecting eigenvalue solvers to find interior eigenvalues by themselves.** Lanczos converges to the ends of
   the spectrum. For states near the Fermi level, use shift-invert (below) or a spectrum-slicing method.
:::

## A few eigenvalues of a huge matrix: Lanczos and shift-invert

In electronic structure you rarely want all eigenvalues of a Hamiltonian. You want the lowest few (the ground
state of a quantum dot, the lowest phonon modes of a nanostructure) or those in a window around the Fermi energy
(states that carry current). Dense diagonalisation costs $O(n^3)$ and $O(n^2)$ memory, which is impossible at a
million sites. **Krylov subspace** methods need only products $H\mathbf v$.

The **Lanczos** algorithm builds an orthonormal basis $\mathbf q_1, \dots, \mathbf q_k$ of the **Krylov
subspace** $\mathcal K_k(H, \mathbf q_1) = \text{span}\{\mathbf q_1, H\mathbf q_1, \dots, H^{k-1}\mathbf q_1\}$.
For a symmetric $H$ a three-term recurrence suffices:

$$
\beta_{j}\,\mathbf q_{j+1} = H\mathbf q_j - \alpha_j \mathbf q_j - \beta_{j-1}\mathbf q_{j-1},
\qquad \alpha_j = \mathbf q_j^T H \mathbf q_j ,
$$

and in that basis $H$ becomes the small tridiagonal matrix $T_k$ with $\alpha$ on the diagonal and $\beta$ beside
it. The eigenvalues of $T_k$, called **Ritz values**, converge quickly to the extreme eigenvalues of $H$, typically
after a few dozen to a few hundred steps whatever $n$ is. In floating point the basis loses orthogonality as Ritz
values converge, so production codes such as ARPACK (behind SciPy's `eigsh`) use **implicit restarts** and
**reorthogonalisation**. Here is the bare algorithm with full reorthogonalisation, applied to the lattice
Hamiltonian:

```python run
import numpy as np
import scipy.sparse as sp

def square_lattice_H(L, t=1.0):
    P = sp.diags([-t, -t], [-1, 1], shape=(L, L), format="lil")
    P[0, L - 1] = P[L - 1, 0] = -t
    E = sp.identity(L)
    return (sp.kron(E, P) + sp.kron(P, E)).tocsr()

def lanczos(H, q, k):
    n = H.shape[0]
    Q = np.zeros((n, k + 1))
    alpha, beta = np.zeros(k), np.zeros(k)
    Q[:, 0] = q / np.linalg.norm(q)
    for j in range(k):
        w = H @ Q[:, j]
        alpha[j] = Q[:, j] @ w
        w -= alpha[j] * Q[:, j] + (beta[j - 1] * Q[:, j - 1] if j > 0 else 0)
        w -= Q[:, :j + 1] @ (Q[:, :j + 1].T @ w)      # full reorthogonalisation
        beta[j] = np.linalg.norm(w)
        Q[:, j + 1] = w / beta[j]
    return alpha, beta[:-1]

L = 300                                      # 90,000 sites
H = square_lattice_H(L)
rng = np.random.default_rng(0)
for k in [10, 30, 60]:
    a, b = lanczos(H, rng.standard_normal(H.shape[0]), k)
    ritz = np.linalg.eigvalsh(np.diag(a) + np.diag(b, 1) + np.diag(b, -1))
    print(f"k = {k:3d}: lowest Ritz value = {ritz[0]: .8f}, highest = {ritz[-1]: .8f}")
print("exact band edges: -4 and 4")
```

Sixty matrix-vector products bring the Ritz values within 0.1 percent of the band edges of a 90,000-site lattice,
and they keep improving with more steps. (The convergence is slower here than for a generic matrix because the
clean lattice has many nearly degenerate states crowded near the edges; isolated eigenvalues converge much faster,
as the exercise on the ground state shows.)

**Interior eigenvalues** need a trick. Lanczos finds the eigenvalues of largest magnitude fastest, so apply it to
$(H - \sigma I)^{-1}$ instead of $H$: an eigenvalue $\lambda$ of $H$ becomes $1/(\lambda - \sigma)$, and the
eigenvalues nearest the **shift** $\sigma$ become the largest. This is **shift-invert**. Each Lanczos step now
needs a solve with $H - \sigma I$, so you factorise it once with a sparse direct solver; that is where the
orderings of the previous section pay off. SciPy does all of this when you pass `sigma` to `eigsh`.

:::example States near the band centre of a disordered alloy
**Problem.** The **Anderson model** puts a random on-site energy $\varepsilon_i \in [-W/2, W/2]$ on each site of
the lattice. It describes electrons in a disordered alloy and shows **Anderson localisation**. Find the six
eigenvalues closest to $E = 0.1$ for a $60 \times 60$ lattice with $W = 2$, and confirm them with a dense
calculation.

**Plan.** Add a random diagonal to the clean Hamiltonian, call `eigsh` with `sigma=0.1`, and compare with the six
dense eigenvalues nearest 0.1. Then measure how localised the states are with the **inverse participation
ratio** $\text{IPR} = \sum_i |\psi_i|^4$, which is about $1/n$ for a state spread over the whole lattice and
order 1 for a state on a few sites.

**Solution.**

1. Build $H = H_0 + \text{diag}(\varepsilon)$.
2. `eigsh(H, k=6, sigma=0.1)` factorises $H - 0.1 I$ and runs Lanczos on its inverse.
3. Compare with `numpy.linalg.eigvalsh`, then compute the IPR of each eigenvector.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def square_lattice_H(L, t=1.0):
    P = sp.diags([-t, -t], [-1, 1], shape=(L, L), format="lil")
    P[0, L - 1] = P[L - 1, 0] = -t
    E = sp.identity(L)
    return (sp.kron(E, P) + sp.kron(P, E)).tocsr()

L, W, sigma = 60, 2.0, 0.1
rng = np.random.default_rng(7)
H = (square_lattice_H(L) + sp.diags(rng.uniform(-W / 2, W / 2, L * L))).tocsc()

vals, vecs = spla.eigsh(H, k=6, sigma=sigma, which="LM")
order = np.argsort(vals)
vals, vecs = vals[order], vecs[:, order]

dense = np.linalg.eigvalsh(H.toarray())
nearest = np.sort(dense[np.argsort(np.abs(dense - sigma))[:6]])
print("shift-invert:", np.round(vals, 8))
print("dense       :", np.round(nearest, 8))
ipr = (np.abs(vecs) ** 4).sum(axis=0)
print("IPR          :", np.round(ipr, 5), "  (1/n =", round(1 / (L * L), 5), ")")
```

**Check.** The two lists agree to all printed digits. The IPRs are about four times larger than $1/n$: with this
much disorder the states near the band centre are already partly localised on a $60 \times 60$ lattice. For a
million-site lattice only the shift-invert line would run; the dense one would need 8 terabytes.
:::

For very large 3D problems even the factorisation in shift-invert becomes too expensive, and codes switch to
**polynomial filtering** (Chebyshev filters, the kernel polynomial method for densities of states) or to
**contour-integral** methods such as FEAST, which need only (iterative) solves. These scale to billions of sites
and are a good research direction if you work on large tight-binding models.

:::quiz Quick check
- q: "A 3D finite-difference matrix has $n = 10^8$ rows and 7 non-zeros per row. Roughly how much memory does CSR with 8-byte values and 4-byte indices need?"
  options: ["About 0.8 GB", "About 8.4 GB", "About 84 GB", "About 80 petabytes"]
  answer: B
  solution: |
    1. nnz is about $7 \times 10^8$.
    2. Each non-zero costs 12 bytes: $8.4 \times 10^9$ bytes for values and indices.
    3. The row pointers add $4 \times 10^8$ bytes, which is small: about **8.4 GB** in total (plus a little), so **B**.
    4. A ignores the factor 12; C multiplies by 10 by mistake; D is the dense storage $8n^2$, which is the point of sparse storage.
- q: "Why is SpMV in CSR bandwidth-bound on modern CPUs?"
  options: ["Because indirect indexing cannot be vectorised at all", "Because it performs about 2 flops per 12 or more bytes loaded, far below the machine balance", "Because CSR stores the zeros", "Because Python loops are slow"]
  answer: B
  solution: |
    1. Each non-zero loads an 8-byte value and a 4-byte index and does one multiply-add (2 flops).
    2. That is at most 0.17 flop per byte; processors need 5 to 20 flop per byte to be compute-bound.
    3. So memory bandwidth decides the speed: **B**.
    4. A is false (gathers can be vectorised, just not efficiently); C is false (CSR stores no zeros); D is about the interpreter, not about compiled SciPy kernels.
- q: "Which statements about COO and CSR are true? Select all that apply."
  type: multi
  options: ["Duplicate COO entries are summed when converting to CSR", "CSR's `indptr` array has length nnz", "COO is a natural format for finite-element assembly", "Inserting a new entry into a CSR matrix is cheap"]
  answer: [A, C]
  solution: |
    1. A is true, which is exactly what assembly needs.
    2. B is false: `indptr` has length $n + 1$, one entry per row plus the end.
    3. C is true: contributions from many elements to the same entry are simply appended and summed later.
    4. D is false: inserting shifts the `indices` and `data` arrays, which costs $O(\text{nnz})$.
- q: "You want the 10 eigenvalues of a sparse Hamiltonian closest to the Fermi energy $E_F$, which lies in the middle of the spectrum. What is the standard approach?"
  options: ["Plain Lanczos with `which='SM'`", "Shift-invert Lanczos with $\\sigma = E_F$", "Dense diagonalisation of a random submatrix", "Power iteration on $H$"]
  answer: B
  solution: |
    1. Krylov methods converge first to eigenvalues of largest magnitude at the ends of the spectrum.
    2. Applying Lanczos to $(H - E_F I)^{-1}$ turns the eigenvalues nearest $E_F$ into the largest ones: **B**.
    3. A converges very slowly for interior eigenvalues; C has no relation to the eigenvalues of $H$; D finds only the largest-magnitude eigenvalue.
:::

## Exercises

:::exercise [easy] CSR matrix-vector product
Write `csr_matvec(indptr, indices, data, x)` that returns $A\mathbf x$ for a matrix stored in CSR arrays.
Loop over rows; inside each row, use NumPy on the slice.

```python starter
import numpy as np

def csr_matvec(indptr, indices, data, x):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
A = sp.random(50, 40, density=0.1, format="csr", random_state=1)
x = np.random.default_rng(0).standard_normal(40)
y = csr_matvec(A.indptr, A.indices, A.data, x)
assert y.shape == (50,), "the result must have one entry per row"
assert np.allclose(y, A @ x), "result differs from A @ x"
B = sp.csr_matrix((3, 3))                 # an all-zero matrix: empty rows
assert np.allclose(csr_matvec(B.indptr, B.indices, B.data, np.ones(3)), 0)
```

:::solution
```python
import numpy as np

def csr_matvec(indptr, indices, data, x):
    n = len(indptr) - 1
    y = np.zeros(n)
    for i in range(n):
        lo, hi = indptr[i], indptr[i + 1]
        y[i] = data[lo:hi] @ x[indices[lo:hi]]
    return y
```
Row $i$ owns the slice `indptr[i]:indptr[i+1]` of `indices` and `data`. The gather `x[indices[lo:hi]]` picks the
entries of `x` that row $i$ needs, and the dot product does the multiply-adds. Empty rows give empty slices,
whose dot product is 0. This is exactly the loop that compiled libraries run, minus the interpreter.
:::
:::

:::exercise [easy] Is it worth storing sparsely?
Write `storage_ratio(n, nnz, index_bytes=4, value_bytes=8)` that returns the ratio of dense storage
($n^2$ values) to CSR storage (nnz values, nnz column indices and $n+1$ row pointers, all pointers and indices of
`index_bytes` bytes).

```python starter
def storage_ratio(n, nnz, index_bytes=4, value_bytes=8):
    # your code here
    pass
```

```python tests
assert abs(storage_ratio(1000, 5000) - 8e6 / (5000 * 12 + 4 * 1001)) < 1e-9
assert abs(storage_ratio(10, 100) - 800 / (100 * 12 + 44)) < 1e-12, "a full 10x10 matrix is cheaper dense"
assert storage_ratio(10, 100) < 1
assert storage_ratio(10**6, 7 * 10**6, index_bytes=8) > 1e4
```

:::solution
```python
def storage_ratio(n, nnz, index_bytes=4, value_bytes=8):
    dense = value_bytes * n * n
    csr = (value_bytes + index_bytes) * nnz + index_bytes * (n + 1)
    return dense / csr
```
A completely full matrix costs more in CSR than densely (the ratio is about $8/12$), because every value carries an
index. Sparse storage pays once the density nnz$/n^2$ falls below roughly 60 percent, and for physics matrices
with about ten non-zeros per row the ratio is about $8n^2/(120n) \approx n/15$.
:::
:::

:::exercise [medium] COO to CSR by hand
Write `coo_to_csr(rows, cols, vals, n)` for an $n \times n$ matrix. Return `(indptr, indices, data)` with
duplicates summed and the column indices of each row in increasing order, as SciPy's CSR has after
`sum_duplicates()`.

```python starter
import numpy as np

def coo_to_csr(rows, cols, vals, n):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
rows = np.array([0, 3, 1, 2, 1, 0, 1, 3])
cols = np.array([0, 3, 1, 2, 2, 1, 1, 0])
vals = np.array([4., 9., 5., 7., 2., 1., 1., -2.])
ip, ind, dat = coo_to_csr(rows, cols, vals, 4)
ref = sp.coo_matrix((vals, (rows, cols)), shape=(4, 4)).tocsr(); ref.sum_duplicates()
assert np.array_equal(ip, ref.indptr), f"indptr {ip} vs {ref.indptr}"
assert np.array_equal(ind, ref.indices), f"indices {ind} vs {ref.indices}"
assert np.allclose(dat, ref.data)
rng = np.random.default_rng(5)
r = rng.integers(0, 30, 500); c = rng.integers(0, 30, 500); v = rng.standard_normal(500)
ip, ind, dat = coo_to_csr(r, c, v, 30)
M = sp.csr_matrix((dat, ind, ip), shape=(30, 30))
assert np.allclose(M.toarray(), sp.coo_matrix((v, (r, c)), shape=(30, 30)).toarray())
assert len(dat) == len(set(zip(r.tolist(), c.tolist()))), "duplicates must be merged"
```

:::hint
Sort by the pair (row, column) with `np.lexsort((cols, rows))`. After sorting, a new entry starts wherever the
pair changes; `np.add.reduceat` sums each run. Count entries per row with `np.bincount(..., minlength=n)` and
take a cumulative sum for `indptr`.
:::

:::solution
```python
import numpy as np

def coo_to_csr(rows, cols, vals, n):
    rows, cols, vals = map(np.asarray, (rows, cols, vals))
    order = np.lexsort((cols, rows))               # sort by row, then column
    r, c, v = rows[order], cols[order], vals[order]
    new = np.ones(len(r), dtype=bool)
    new[1:] = (r[1:] != r[:-1]) | (c[1:] != c[:-1])
    starts = np.flatnonzero(new)
    data = np.add.reduceat(v, starts)              # sum each run of duplicates
    indices = c[starts]
    counts = np.bincount(r[starts], minlength=n)
    indptr = np.concatenate([[0], np.cumsum(counts)])
    return indptr, indices, data
```
Sorting puts duplicates next to each other, so merging them is a segmented sum. Everything is vectorised, so the
cost is dominated by the $O(\text{nnz} \log \text{nnz})$ sort. SciPy does the same job in compiled code, with a
counting sort by rows that is $O(\text{nnz} + n)$.
:::
:::

:::exercise [medium] The 3D Laplacian
Write `laplacian_3d(N)` returning the CSR matrix of $-\nabla^2$ on the unit cube with $N$ interior points per
direction, spacing $h = 1/(N+1)$, homogeneous Dirichlet boundaries and the 7-point stencil. Use Kronecker
products. Its eigenvalues are $\frac{4}{h^2}\left[\sin^2\frac{i\pi h}{2} + \sin^2\frac{j\pi h}{2} + \sin^2\frac{k\pi h}{2}\right]$
for $1 \le i, j, k \le N$.

```python starter
import numpy as np
import scipy.sparse as sp

def laplacian_3d(N):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
A = laplacian_3d(6)
assert sp.issparse(A) and A.shape == (216, 216)
assert A.nnz == 7 * 6**3 - 6 * 6**2, f"nnz should be {7 * 216 - 216}, got {A.nnz}"
h = 1 / 7
s = 4 / h**2 * np.sin(np.arange(1, 7) * np.pi * h / 2) ** 2
exact = np.sort((s[:, None, None] + s[None, :, None] + s[None, None, :]).ravel())
assert np.allclose(np.linalg.eigvalsh(A.toarray()), exact), "eigenvalues do not match the formula"
assert abs(laplacian_3d(30).nnz - (7 * 30**3 - 6 * 30**2)) == 0
```

:::solution
```python
import numpy as np
import scipy.sparse as sp

def laplacian_3d(N):
    h = 1.0 / (N + 1)
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
    E = sp.identity(N)
    A = sp.kron(sp.kron(E, E), T) + sp.kron(sp.kron(E, T), E) + sp.kron(sp.kron(T, E), E)
    return A.tocsr()
```
Each Kronecker term applies the 1D second difference along one axis and the identity along the others, so the sum
is the 7-point stencil. Eigenvectors of a Kronecker sum are products of 1D eigenvectors and eigenvalues add, which
is why the formula is a sum of three 1D eigenvalues. The nnz count is $7N^3$ minus one missing neighbour for each
of the $N^2$ points on each of the 6 faces.
:::
:::

:::exercise [hard] Lanczos for the ground state
Write `lanczos_ground_state(H, k, seed=0)` that runs $k$ steps of Lanczos with full reorthogonalisation from a
random start vector and returns `(E0, psi)`: the lowest Ritz value and its **Ritz vector** $Q_k \mathbf s$, where
$\mathbf s$ is the corresponding eigenvector of $T_k$, normalised to unit length.

```python starter
import numpy as np

def lanczos_ground_state(H, k, seed=0):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
N = 40
h = 1 / (N + 1)
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
V = sp.diags(200 * ((np.arange(1, N + 1) * h - 0.5) ** 2))      # harmonic trap on top of the box
H1 = T + V
H = (sp.kron(sp.identity(N), H1) + sp.kron(H1, sp.identity(N))).tocsr()
E0, psi = lanczos_ground_state(H, 120)
exact = 2 * np.linalg.eigvalsh(H1.toarray())[0]
assert abs(E0 - exact) / exact < 1e-6, f"E0 = {E0}, exact = {exact}"
assert abs(np.linalg.norm(psi) - 1) < 1e-10
assert np.linalg.norm(H @ psi - E0 * psi) / abs(E0) < 1e-3, "psi is not an eigenvector"
```

:::hint
Store the basis vectors as columns of `Q` (shape `(n, k+1)`). After computing `w = H @ Q[:, j]` and subtracting
the three-term recurrence, subtract `Q[:, :j+1] @ (Q[:, :j+1].T @ w)` to keep the basis orthogonal. Build $T_k$
from the first $k$ values of $\alpha$ and $k-1$ values of $\beta$, and use `np.linalg.eigh`.
:::

:::solution
```python
import numpy as np

def lanczos_ground_state(H, k, seed=0):
    n = H.shape[0]
    rng = np.random.default_rng(seed)
    Q = np.zeros((n, k + 1))
    alpha, beta = np.zeros(k), np.zeros(k)
    q = rng.standard_normal(n)
    Q[:, 0] = q / np.linalg.norm(q)
    for j in range(k):
        w = H @ Q[:, j]
        alpha[j] = Q[:, j] @ w
        w = w - alpha[j] * Q[:, j]
        if j > 0:
            w = w - beta[j - 1] * Q[:, j - 1]
        w = w - Q[:, :j + 1] @ (Q[:, :j + 1].T @ w)
        beta[j] = np.linalg.norm(w)
        Q[:, j + 1] = w / beta[j]
    Tk = np.diag(alpha) + np.diag(beta[:-1], 1) + np.diag(beta[:-1], -1)
    theta, S = np.linalg.eigh(Tk)
    psi = Q[:, :k] @ S[:, 0]
    return theta[0], psi / np.linalg.norm(psi)
```
In the basis $Q_k$, $H$ acts as $T_k$, so the eigenpairs of $T_k$ lift to approximate eigenpairs of $H$ through
$\mathbf x = Q_k \mathbf s$. The residual $\|H\mathbf x - \theta\mathbf x\| = \beta_k |s_k|$ (the last component of
$\mathbf s$ times the last $\beta$) is cheap to monitor, which is how ARPACK decides when to stop. Without
reorthogonalisation the basis loses orthogonality as soon as a Ritz value converges, and copies of the same
eigenvalue ("ghosts") appear in $T_k$. The test problem is separable, so its exact ground state is twice the 1D
one. Notice that the eigenvalue converges faster than the vector: after 80 steps $E_0$ is already right to
seven digits while the residual is still around $10^{-3}|E_0|$, because the Ritz value error is quadratic in
the eigenvector error. That is why the test asks for 120 steps.
:::
:::

:::exercise [hard] Spectrum slicing
Write `eigs_in_window(H, a, b)` that returns, sorted, all eigenvalues of the sparse symmetric matrix `H` in the
closed interval $[a, b]$, using shift-invert `eigsh` with $\sigma = (a+b)/2$. You do not know in advance how many
there are: start with a small `k` and double it until the eigenvalues you got include at least one outside the
window on **each** side, or until `k` reaches $n-1$ (then fall back to a dense solve).

```python starter
import numpy as np
import scipy.sparse.linalg as spla

def eigs_in_window(H, a, b):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
rng = np.random.default_rng(11)
L = 24
P = sp.diags([-1.0, -1.0], [-1, 1], shape=(L, L), format="lil"); P[0, L - 1] = P[L - 1, 0] = -1.0
H = (sp.kron(sp.identity(L), P) + sp.kron(P, sp.identity(L)) + sp.diags(rng.uniform(-1.5, 1.5, L * L))).tocsc()
dense = np.linalg.eigvalsh(H.toarray())
for a, b in [(-0.2, 0.3), (1.0, 1.4), (-3.9, -3.0)]:
    got = eigs_in_window(H, a, b)
    want = dense[(dense >= a) & (dense <= b)]
    assert len(got) == len(want), f"window [{a}, {b}]: found {len(got)}, expected {len(want)}"
    assert np.allclose(np.sort(got), want, atol=1e-8)
```

:::hint
Shift-invert returns the $k$ eigenvalues nearest $\sigma$. The window is fully covered once the farthest
eigenvalue found below $\sigma$ is below $a$ and the farthest above is above $b$. Be careful: if all $k$
eigenvalues lie on one side, you have not yet covered the other side.
:::

:::solution
```python
import numpy as np
import scipy.sparse.linalg as spla

def eigs_in_window(H, a, b):
    n = H.shape[0]
    sigma = 0.5 * (a + b)
    k = 8
    while k < n - 1:
        vals = spla.eigsh(H, k=k, sigma=sigma, which="LM", return_eigenvectors=False)
        if vals.min() < a and vals.max() > b:
            vals = np.sort(vals)
            return vals[(vals >= a) & (vals <= b)]
        k *= 2
    vals = np.linalg.eigvalsh(H.toarray())
    return vals[(vals >= a) & (vals <= b)]
```
The eigenvalues returned by shift-invert are those with the largest $|1/(\lambda - \sigma)|$, i.e. the nearest to
$\sigma$, so they fill an interval around $\sigma$. Once that interval sticks out of $[a, b]$ on both sides, no
eigenvalue in the window can have been missed. This is the idea of **spectrum slicing**: split a long spectrum
into windows, give each window its own shift (and its own processes on a cluster), and count with the matrix
**inertia** (the number of negative pivots of $H - \sigma I$, by Sylvester's law) to check that nothing was lost.
:::
:::

:::summary
- Physics is local, so physics matrices have $\text{nnz} = O(n)$; sparse storage turns impossible dense problems (petabytes) into gigabytes.
- **COO** for assembly (duplicates are summed), **CSR/CSC** for computing, **BSR** for several unknowns per site, **DIA** for regular stencils. Assemble with vectorised triplets or **Kronecker products**, never entry by entry.
- **SpMV** does about 2 flops per 12 bytes, so it is **bandwidth-bound**: speed comes from moving fewer bytes (smaller indices, blocks, matrix-free stencils, good orderings), not from more flops.
- Direct factorisation creates **fill-in**; orderings such as **RCM**, **AMD/COLAMD** and **nested dissection** reduce it dramatically, but in 3D fill still grows faster than $n$.
- **Lanczos** finds extreme eigenvalues of huge symmetric matrices with only products $H\mathbf v$; **shift-invert** finds interior ones (states near the Fermi level) at the price of one sparse factorisation.
- Check large sparse codes on small versions densely, and on large versions against analytic results such as $E(\mathbf k)$ or Laplacian eigenvalues.
:::
