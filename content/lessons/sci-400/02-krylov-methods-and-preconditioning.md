---
title: "Krylov methods and preconditioning"
minutes: 110
objectives:
  - "Explain why stationary iterations such as Jacobi smooth the error but stall on smooth error components"
  - "Derive and implement the conjugate gradient method and predict its iteration count from the condition number"
  - "Choose between CG, MINRES, GMRES and BiCGSTAB for symmetric, indefinite and non-symmetric systems"
  - "Build and apply preconditioners (Jacobi, incomplete factorisations, multigrid) and measure their effect"
  - "Explain why multigrid gives iteration counts independent of the grid size"
---

You want the electrostatic potential in a 3D device model with a billion grid cells: a sparse linear system with
$10^9$ unknowns. Lesson 1 showed that a direct factorisation is out of reach (the fill alone would need petabytes).
Plain conjugate gradients works, but on a $1000^3$ grid it needs several thousand iterations, each one a full sweep
over 12 gigabytes of matrix, and every refinement of the grid doubles the count. Then someone swaps the
preconditioner for a multigrid cycle and the same solve takes 15 iterations, on any grid. This lesson explains
both halves of that story: the **Krylov methods** that build the solution out of matrix-vector products, and the
**preconditioners** that decide whether they take ten iterations or ten thousand.

Throughout, the model problem is the Poisson equation $-\nabla^2 u = f$ on a square or cube with the
finite-difference Laplacian from lesson 1. It appears everywhere: electrostatics, steady heat flow, pressure
projection in fluid codes, the Hartree potential in density functional theory. Its matrix is **symmetric positive
definite** (SPD), and its condition number grows like $1/h^2$ as the grid spacing $h$ shrinks, which is exactly
what makes it hard.

## Stationary iterations: good smoothers, bad solvers

The oldest iterative methods split $A = M - N$ with $M$ easy to invert and iterate
$\mathbf x_{k+1} = \mathbf x_k + M^{-1}(\mathbf b - A\mathbf x_k)$. With $M = D$, the diagonal, this is the
**Jacobi** method; with $M$ the lower triangle it is **Gauss-Seidel**. The error $\mathbf e_k = \mathbf x - \mathbf x_k$
obeys $\mathbf e_{k+1} = (I - M^{-1}A)\,\mathbf e_k$, so the method converges if and only if the **spectral radius**
of the **iteration matrix** $G = I - M^{-1}A$ is below 1, and the error shrinks per step by about that radius.

For the 1D Laplacian with weighted Jacobi ($M = D/\omega$), the eigenvectors of $G$ are the sine modes
$\sin(k\pi x)$ and the eigenvalues are $1 - 2\omega \sin^2(k\pi h/2)$. Look at what that means:

```python run
import numpy as np
import scipy.sparse as sp

N = 127
h = 1 / (N + 1)
x = np.arange(1, N + 1) * h
A = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N), format="csr") / h**2
D = A.diagonal()
omega = 2 / 3

for k in [1, 8, 64, 100]:
    e = np.sin(k * np.pi * x)                 # an error made of one Fourier mode (b = 0, so x_exact = 0)
    norms = [np.linalg.norm(e)]
    for it in range(10):
        e = e - omega * (A @ e) / D           # one weighted-Jacobi sweep on A e = 0
        norms.append(np.linalg.norm(e))
    print(f"mode k = {k:3d}: error after 10 sweeps / initial = {norms[-1] / norms[0]:.2e}"
          f"   predicted factor per sweep = {1 - 2 * omega * np.sin(k * np.pi * h / 2)**2: .4f}")
```

High-frequency error (mode 64 or 100, which oscillates from grid point to grid point) is destroyed in a few
sweeps; smooth error (mode 1) barely moves: its factor per sweep is $1 - O(h^2)$, so you would need $O(N^2)$
sweeps. Jacobi and Gauss-Seidel are terrible **solvers** but excellent **smoothers**: they remove the part of the
error that is rough on the scale of the grid. Keep that fact in mind; multigrid is built on it.

:::definition Krylov subspace
Given $A$ and a starting residual $\mathbf r_0 = \mathbf b - A\mathbf x_0$, the **Krylov subspace** of dimension
$k$ is $\mathcal K_k(A, \mathbf r_0) = \text{span}\{\mathbf r_0, A\mathbf r_0, A^2\mathbf r_0, \dots, A^{k-1}\mathbf r_0\}$.
A **Krylov method** picks $\mathbf x_k \in \mathbf x_0 + \mathcal K_k$ by some optimality rule. Each extra
dimension costs one matrix-vector product, so Krylov methods need nothing from $A$ except the ability to apply it.
:::

## Conjugate gradients

Every stationary iteration also produces $\mathbf x_k$ in $\mathbf x_0 + \mathcal K_k$, but with fixed,
non-optimal coefficients. **Conjugate gradients** (CG), introduced by Hestenes and Stiefel in 1952, picks the
*best* point of that space for SPD matrices: the one that minimises the error in the **energy norm**
$\|\mathbf e\|_A = \sqrt{\mathbf e^T A \mathbf e}$, equivalently the minimiser of the quadratic energy
$\phi(\mathbf x) = \tfrac12 \mathbf x^T A \mathbf x - \mathbf b^T\mathbf x$ over the subspace. For the Poisson
equation, $\phi$ is literally the electrostatic energy, and CG minimises it.

The miracle is that this optimum can be updated with **short recurrences**. CG keeps search directions
$\mathbf p_k$ that are **$A$-conjugate** ($\mathbf p_i^T A \mathbf p_j = 0$ for $i \neq j$). Minimising along each
new direction never spoils the minimisation along the old ones, so each step is a one-dimensional line search:

$$
\alpha_k = \frac{\mathbf r_k^T\mathbf r_k}{\mathbf p_k^T A \mathbf p_k},\quad
\mathbf x_{k+1} = \mathbf x_k + \alpha_k\mathbf p_k,\quad
\mathbf r_{k+1} = \mathbf r_k - \alpha_k A\mathbf p_k,\quad
\mathbf p_{k+1} = \mathbf r_{k+1} + \frac{\mathbf r_{k+1}^T\mathbf r_{k+1}}{\mathbf r_k^T\mathbf r_k}\,\mathbf p_k .
$$

Per iteration: one SpMV, two dot products, three vector updates, and storage for four vectors. Nothing else.

**How fast?** Because $\mathbf x_k$ is optimal over polynomials in $A$ of degree $k$, the error is bounded by the
best polynomial that is 1 at zero and small on the spectrum of $A$. Chebyshev polynomials give the classic bound

$$
\frac{\|\mathbf e_k\|_A}{\|\mathbf e_0\|_A} \le 2\left(\frac{\sqrt\kappa - 1}{\sqrt\kappa + 1}\right)^{k},
\qquad \kappa = \frac{\lambda_{\max}}{\lambda_{\min}},
$$

so reducing the error by a factor $\varepsilon$ takes about $\tfrac12\sqrt\kappa\,\ln(2/\varepsilon)$ iterations.
For the Laplacian $\kappa \approx 4/(\pi h)^2$, so $\sqrt\kappa \propto 1/h = N$: halve the grid spacing and CG
needs twice the iterations, on top of four (2D) or eight (3D) times the work per iteration.

```python run
import numpy as np
import scipy.sparse as sp

def poisson2d(N):
    h = 1 / (N + 1)
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
    E = sp.identity(N)
    return (sp.kron(E, T) + sp.kron(T, E)).tocsr()

def cg(A, b, rtol=1e-8, maxiter=10000):
    x = np.zeros_like(b)
    r = b.copy(); p = r.copy(); rs = r @ r
    bnorm = np.linalg.norm(b)
    for k in range(1, maxiter + 1):
        Ap = A @ p
        alpha = rs / (p @ Ap)
        x += alpha * p
        r -= alpha * Ap
        rs_new = r @ r
        if np.sqrt(rs_new) <= rtol * bnorm:
            return x, k
        p = r + (rs_new / rs) * p
        rs = rs_new
    return x, maxiter

print(f"{'N':>5s} {'unknowns':>9s} {'kappa':>10s} {'CG its':>7s} {'0.5*sqrt(kappa)*ln(2e8)':>24s}")
for N in [16, 32, 64, 128, 256]:
    A = poisson2d(N)
    h = 1 / (N + 1)
    kappa = np.cos(np.pi * h / 2)**2 / np.sin(np.pi * h / 2)**2
    b = np.ones(N * N)
    x, its = cg(A, b)
    print(f"{N:5d} {N * N:9d} {kappa:10.1f} {its:7d} {0.5 * np.sqrt(kappa) * np.log(2e8):24.0f}")
```

The measured counts grow linearly with $N$, as predicted. The bound overestimates them because it assumes the
worst distribution of eigenvalues, while a smooth right-hand side excites mainly a few modes; CG adapts to the
actual spectrum, a property called **superlinear convergence**.

:::note CG is Lanczos in disguise
The residuals of CG are, up to scaling, the Lanczos vectors of lesson 1, and the CG coefficients determine the
tridiagonal matrix $T_k$. So a CG run gives you, for free, Ritz estimates of $\lambda_{\min}$ and $\lambda_{\max}$
and hence of $\kappa$. PETSc prints them with `-ksp_monitor_singular_value`; it is the cheapest way to diagnose a
badly conditioned problem.
:::

## Beyond SPD: MINRES, GMRES and BiCGSTAB

CG needs $A$ symmetric **and** positive definite. Physics often breaks one of the two:

- A **convection-diffusion** problem $-\varepsilon\nabla^2 u + \mathbf v\cdot\nabla u = f$ (dopant drift, heat carried
  by a flow) is **non-symmetric**.
- A **Helmholtz** problem $-\nabla^2 u - k^2 u = f$ (wave scattering, the shifted systems in shift-invert of lesson 1)
  is symmetric but **indefinite**, as are saddle-point systems such as the Stokes equations.

**MINRES** handles symmetric indefinite matrices with short recurrences by minimising the residual norm.
**GMRES** (Saad and Schultz, 1986) handles anything: it builds an orthonormal basis of $\mathcal K_k$ with the
**Arnoldi** process (Lanczos without the symmetry, so each new vector is orthogonalised against *all* previous ones)
and picks $\mathbf x_k$ minimising $\|\mathbf b - A\mathbf x_k\|_2$. The residual norm never increases, but the cost
of iteration $k$ grows like $k$ in work and memory. In practice GMRES is **restarted** every $m$ steps
(GMRES($m$)), trading robustness for bounded memory. **BiCGSTAB** and its relatives use short recurrences for
non-symmetric problems, giving up optimality: they are cheap per step and usually fast, but their residual can
jump around and occasionally break down.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def solve(method, A, b, **kw):
    """Call a SciPy Krylov solver with relative tolerance 1e-8, old or new keyword name."""
    try:
        return method(A, b, rtol=1e-8, **kw)
    except TypeError:
        return method(A, b, tol=1e-8, **kw)

N = 63
h = 1 / (N + 1)
eps, vx, vy = 0.01, 1.0, 0.5                      # cell Peclet number |v| h / (2 eps) below 1
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
C = sp.diags([-1.0, 1.0], [-1, 1], shape=(N, N)) / (2 * h)  # central first derivative
E = sp.identity(N)
A = (eps * (sp.kron(E, T) + sp.kron(T, E)) + vx * sp.kron(E, C) + vy * sp.kron(C, E)).tocsr()
b = np.ones(N * N)
print("symmetric?", abs(A - A.T).max() == 0)
x_ref = spla.spsolve(A.tocsc(), b)

for name, method, kw in [("GMRES(20)", spla.gmres, dict(restart=20, maxiter=2000)),
                         ("BiCGSTAB", spla.bicgstab, dict(maxiter=5000))]:
    count = [0]
    def matvec(v):                                  # count every product with A
        count[0] += 1
        return A @ v
    Aop = spla.LinearOperator(A.shape, matvec=matvec, dtype=float)
    x, info = solve(method, Aop, b, **kw)
    err = np.linalg.norm(x - x_ref) / np.linalg.norm(x_ref)
    print(f"{name:10s} info = {info}, matrix-vector products ~ {count[0]:5d}, relative error = {err:.1e}")
try:
    solve(spla.cg, A, b, maxiter=3000)
    print("CG ran, but on a non-symmetric matrix it has no guarantee at all")
except Exception as e:
    print("CG failed:", e)
```

Both reach the direct solution to about nine digits with a couple of hundred matrix-vector products.
GMRES(20) keeps at most 20 basis vectors, so its memory is bounded; BiCGSTAB keeps a handful of vectors and does
two products per iteration. How many products a restarted GMRES needs depends on the restart length in ways that
are hard to predict: unrestarted GMRES can never need more products than a restarted one (its subspace contains
all the restarted iterates), but each restart length gives a different trade-off between memory, orthogonalisation
work and the risk of **stagnation**, where restarting throws away exactly the information that was about to
pay off. The last line is a warning: SciPy's CG happily runs on a non-symmetric matrix and may even return
`info = 0`, but nothing in its theory applies.

| Matrix | First choice | Notes |
|---|---|---|
| SPD (diffusion, elasticity, Laplacian) | CG | needs an SPD preconditioner |
| Symmetric indefinite (Helmholtz, saddle point) | MINRES | needs an SPD preconditioner |
| Non-symmetric (convection, NEGF-type complex systems) | GMRES($m$), BiCGSTAB | try both; GMRES is the safe default |
| Several right-hand sides | block Krylov or recycling | or a direct solver if it fits in memory |

## Preconditioning

A **preconditioner** is a matrix $M \approx A$ such that systems $M\mathbf z = \mathbf r$ are cheap to solve. Instead of
$A\mathbf x = \mathbf b$ you solve the equivalent system $M^{-1}A\mathbf x = M^{-1}\mathbf b$, whose condition number
you hope is far smaller. Two extremes bracket the design space: $M = I$ costs nothing and does nothing;
$M = A$ gives convergence in one iteration but each application is a full solve. Good preconditioners sit in
between: much cheaper than $A^{-1}$, but capturing what makes $A$ hard.

For CG the preconditioner must be SPD, and the algorithm changes in only two lines: compute $\mathbf z = M^{-1}\mathbf r$
and use $\mathbf r^T\mathbf z$ in place of $\mathbf r^T\mathbf r$. This is **preconditioned CG** (PCG). It minimises the
same energy norm, but its convergence is governed by $\kappa(M^{-1}A)$.

Common choices, in rough order of cost and power:

| Preconditioner | Idea | Strength | Parallel? |
|---|---|---|---|
| **Jacobi** | $M = \text{diag}(A)$ | fixes bad row scaling, e.g. strongly varying material coefficients | trivially |
| **Block Jacobi / additive Schwarz** | invert diagonal blocks (subdomains) | moderate | yes; lesson 6 |
| **Symmetric Gauss-Seidel / SSOR** | $M = (D+L)D^{-1}(D+U)$, two triangular sweeps | modest, robust | needs colouring |
| **Incomplete Cholesky / ILU($k$)** | Cholesky or LU that drops fill outside a pattern or below a threshold | good for moderate problems | poorly (triangular solves are sequential) |
| **Multigrid** (geometric or algebraic) | smooth on fine grids, correct on coarse grids | $h$-independent convergence for elliptic problems | yes, with care |
| **Physics-based** | an easier PDE (e.g. constant coefficients, no convection) solved by FFT | problem-specific | often |

:::example High-contrast heat conduction in a composite
**Problem.** A composite plate has conductivity $k = 1$ in a matrix and $k = 1000$ in square metal inclusions.
Steady heat flow obeys $-\nabla\cdot(k\nabla u) = f$. Compare CG with Jacobi-preconditioned and incomplete-LU
preconditioned CG on a $100 \times 100$ grid.

**Plan.** Discretise with conductivities averaged harmonically on cell faces (the standard conservative
five-point scheme). Write one PCG routine that accepts any function `apply_Minv(r)`. Use the diagonal for Jacobi,
and **symmetric Gauss-Seidel** (SGS), $M = (D + L)D^{-1}(D + U)$ with $L$ and $U$ the strict lower and upper
triangles of $A$, which is SPD whenever $A$ is and costs two triangular solves per application.

**Solution.**

1. Build the matrix face by face: each face between cells $p$ and $q$ with face conductivity $k_f$ adds
   $k_f/h^2$ to $A_{pp}$ and $A_{qq}$ and subtracts it from $A_{pq}$ and $A_{qp}$. Dirichlet walls add to the diagonal.
2. Run PCG with $M = I$, $M = D$ and the SGS preconditioner. The triangular solves are done by `splu` with the
   natural ordering, which for a triangular matrix just stores it.
3. Compare iteration counts and check the answers agree.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def diffusion_matrix(k):
    """Five-point -div(k grad u) on the unit square, cell-centred, u = 0 on the walls."""
    N = k.shape[0]; h = 1 / N
    idx = np.arange(N * N).reshape(N, N)
    rows, cols, vals = [], [], []
    diag = np.zeros(N * N)
    for axis in (0, 1):                                    # interior faces
        a = k.take(range(N - 1), axis=axis); c = k.take(range(1, N), axis=axis)
        kf = 2 * a * c / (a + c) / h**2                     # harmonic mean
        p = idx.take(range(N - 1), axis=axis).ravel(); q = idx.take(range(1, N), axis=axis).ravel()
        kf = kf.ravel()
        rows += [p, q]; cols += [q, p]; vals += [-kf, -kf]
        np.add.at(diag, p, kf); np.add.at(diag, q, kf)
    for sl in [np.s_[0, :], np.s_[-1, :], np.s_[:, 0], np.s_[:, -1]]:   # walls: half-cell distance
        np.add.at(diag, idx[sl].ravel(), 2 * k[sl].ravel() / h**2)
    rows.append(np.arange(N * N)); cols.append(np.arange(N * N)); vals.append(diag)
    return sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                         shape=(N * N, N * N)).tocsr()

def pcg(A, b, apply_Minv, rtol=1e-8, maxiter=20000):
    x = np.zeros_like(b); r = b.copy(); z = apply_Minv(r); p = z.copy(); rz = r @ z
    for k in range(1, maxiter + 1):
        Ap = A @ p; alpha = rz / (p @ Ap)
        x += alpha * p; r -= alpha * Ap
        if np.linalg.norm(r) <= rtol * np.linalg.norm(b):
            return x, k
        z = apply_Minv(r); rz_new = r @ z
        p = z + (rz_new / rz) * p; rz = rz_new
    return x, maxiter

N = 100
X, Y = np.meshgrid((np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
k = np.ones((N, N))
k[((X * 5) % 1 > 0.3) & ((X * 5) % 1 < 0.7) & ((Y * 5) % 1 > 0.3) & ((Y * 5) % 1 < 0.7)] = 1000.0
A = diffusion_matrix(k)
b = np.ones(N * N) * (1 / N**2)                  # uniform heating
print("symmetric:", abs(A - A.T).max() < 1e-9)

def sgs_preconditioner(A):
    D = A.diagonal()
    lower = spla.splu(sp.tril(A, format="csc"), permc_spec="NATURAL", diag_pivot_thresh=0.0)
    upper = spla.splu(sp.triu(A, format="csc"), permc_spec="NATURAL", diag_pivot_thresh=0.0)
    return lambda r: upper.solve(D * lower.solve(r))

D = A.diagonal()
results = {}
for name, Minv in [("none", lambda r: r), ("Jacobi", lambda r: r / D), ("SGS", sgs_preconditioner(A))]:
    x, its = pcg(A, b, Minv)
    results[name] = x
    print(f"preconditioner {name:7s}: {its:5d} iterations")
print("max difference between solutions:",
      max(np.abs(results[n] - results["none"]).max() for n in results) / np.abs(results["none"]).max())
```

**Check.** All three runs reach the same temperature field. Jacobi helps a lot here because the conductivity
jumps by a factor of 1000, so the rows of $A$ have wildly different scales; SGS, which couples neighbouring
unknowns, cuts the count further. (In a fair comparison you would also count the cost per iteration: an SGS
application costs about two SpMVs, and its triangular solves are sequential, which hurts on parallel machines.
Incomplete Cholesky has the same structure with more fill and is usually a little stronger.)
:::

## Multigrid: iteration counts independent of $h$

Return to the first section. Jacobi kills rough error and leaves smooth error. But smooth error on a fine grid
can be represented accurately on a grid with twice the spacing, where it is *less* smooth relative to the grid, so a
few sweeps there kill part of it, and the rest goes to an even coarser grid. That is **multigrid**:

1. **Pre-smooth**: a few Jacobi or Gauss-Seidel sweeps on $A\mathbf x = \mathbf b$. The error is now smooth.
2. **Restrict** the residual $\mathbf r = \mathbf b - A\mathbf x$ to the coarse grid: $\mathbf r_c = R\,\mathbf r$.
3. **Solve** the coarse error equation $A_c \mathbf e_c = \mathbf r_c$, recursively with the same method (a
   **V-cycle**) until the grid is tiny and a direct solve is cheap.
4. **Prolong** (interpolate) the correction and add it: $\mathbf x \leftarrow \mathbf x + P\mathbf e_c$.
5. **Post-smooth** to remove the roughness that interpolation introduced.

```text
fine     h    smooth ─┐                                  ┌─ correct, smooth
                      restrict                     prolong
coarse  2h            smooth ─┐               ┌─ correct, smooth
                              restrict   prolong
coarser 4h                    smooth ─┐  ┌─ correct, smooth
                                      ▼  ▲
coarsest                          direct solve
```

A common choice is linear interpolation for $P$, its transpose for $R$, and the **Galerkin** coarse operator
$A_c = P^T A P$. With symmetric smoothing (the same number of sweeps before and after) the V-cycle is a symmetric
positive definite operator, so it can serve as a preconditioner for CG. The cost of one V-cycle is a geometric
series: in 2D each coarse grid has a quarter of the points, so the whole cycle costs about $4/3$ of the fine-grid
work, i.e. $O(n)$. And because smoothing and coarse correction are each good at what the other is bad at, the
error reduction per cycle is a constant (around 0.1 for Poisson) *independent of $h$*. That makes multigrid an
**optimal** solver: $O(n)$ work to reach a fixed accuracy.

:::example Multigrid-preconditioned CG versus CG and ILU
**Problem.** Solve the 2D Poisson problem on grids from $31^2$ to $255^2$ with CG, symmetric-Gauss-Seidel
preconditioned CG and multigrid-preconditioned CG, and show that only the multigrid count stays flat.

**Plan.** Use $N = 2^\ell - 1$ points per direction so each coarse grid has $(N-1)/2$ points. Build the 1D linear
interpolation matrix, take Kronecker products for 2D, form Galerkin coarse operators once (the **setup** phase),
then apply one V-cycle with two weighted-Jacobi sweeps before and after as the preconditioner.

**Solution.**

1. `interp_1d(Nc)` maps $N_c$ coarse values to $2N_c + 1$ fine values: copies at odd fine points, averages at even
   ones.
2. `setup` builds the hierarchy $A_0 = A,\ A_{\ell+1} = P_\ell^T A_\ell P_\ell$ until the grid has at most 7 points a
   side, then factorises the coarsest matrix.
3. `vcycle` follows the five steps above recursively.
4. Plug it into the same PCG loop as before.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def poisson2d(N):
    h = 1 / (N + 1)
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
    E = sp.identity(N)
    return (sp.kron(E, T) + sp.kron(T, E)).tocsr()

def interp_1d(Nc):
    Nf = 2 * Nc + 1
    rows, cols, vals = [], [], []
    for j in range(Nc):
        rows += [2 * j, 2 * j + 1, 2 * j + 2]; cols += [j, j, j]; vals += [0.5, 1.0, 0.5]
    return sp.coo_matrix((vals, (rows, cols)), shape=(Nf, Nc)).tocsr()

def setup(A, N):
    levels = []
    while N > 7:
        P1 = interp_1d((N - 1) // 2)
        P = sp.kron(P1, P1).tocsr()
        levels.append((A, P, A.diagonal()))
        A = (P.T @ A @ P).tocsr()
        N = (N - 1) // 2
    return levels, spla.splu(A.tocsc())

def vcycle(levels, coarse, r, lev=0, nu=2, omega=0.8):
    if lev == len(levels):
        return coarse.solve(r)
    A, P, D = levels[lev]
    x = np.zeros_like(r)
    for _ in range(nu):                                  # pre-smoothing
        x += omega * (r - A @ x) / D
    x += P @ vcycle(levels, coarse, P.T @ (r - A @ x), lev + 1, nu, omega)   # coarse correction
    for _ in range(nu):                                  # post-smoothing
        x += omega * (r - A @ x) / D
    return x

def pcg(A, b, apply_Minv, rtol=1e-8, maxiter=20000):
    x = np.zeros_like(b); r = b.copy(); z = apply_Minv(r); p = z.copy(); rz = r @ z
    for k in range(1, maxiter + 1):
        Ap = A @ p; alpha = rz / (p @ Ap)
        x += alpha * p; r -= alpha * Ap
        if np.linalg.norm(r) <= rtol * np.linalg.norm(b):
            return x, k
        z = apply_Minv(r); rz_new = r @ z
        p = z + (rz_new / rz) * p; rz = rz_new
    return x, maxiter

def sgs_preconditioner(A):
    D = A.diagonal()
    lower = spla.splu(sp.tril(A, format="csc"), permc_spec="NATURAL", diag_pivot_thresh=0.0)
    upper = spla.splu(sp.triu(A, format="csc"), permc_spec="NATURAL", diag_pivot_thresh=0.0)
    return lambda r: upper.solve(D * lower.solve(r))

print(f"{'N':>5s} {'CG':>6s} {'SGS-CG':>7s} {'MG-CG':>6s}")
for N in [31, 63, 127, 255]:
    A = poisson2d(N)
    rng = np.random.default_rng(0)
    b = rng.standard_normal(N * N)                       # a rough right-hand side: all modes present
    _, its_cg = pcg(A, b, lambda r: r)
    _, its_sgs = pcg(A, b, sgs_preconditioner(A))
    levels, coarse = setup(A, N)
    x, its_mg = pcg(A, b, lambda r: vcycle(levels, coarse, r))
    res = np.linalg.norm(b - A @ x) / np.linalg.norm(b)
    print(f"{N:5d} {its_cg:6d} {its_sgs:7d} {its_mg:6d}   (MG-CG relative residual {res:.1e})")
```

**Check.** CG doubles each time $N$ doubles; SGS-CG needs about a third as many iterations but still doubles
(its condition number is still $O(h^{-2})$, only with a better constant); multigrid-CG needs the same six or so
iterations on every grid. Each multigrid iteration costs a handful of fine-grid
sweeps, so on the largest grid it wins comfortably, and the advantage keeps growing with size. In 3D it is
larger still.
:::

**Algebraic multigrid** (AMG) builds the hierarchy from the matrix alone, choosing coarse unknowns and
interpolation weights from the strength of the matrix couplings, so it works on unstructured finite-element meshes
and with jumping coefficients where geometric multigrid struggles. Production implementations include BoomerAMG in
the hypre library, GAMG in PETSc, MueLu in Trilinos, AmgX on GPUs and PyAMG in Python. For elliptic problems
(diffusion, electrostatics, elasticity) AMG-preconditioned CG is the default at scale.

## Practicalities: stopping, matrix-free operators and what to monitor

**Stopping criteria.** Solvers stop when $\|\mathbf r_k\| \le \max(\text{rtol}\,\|\mathbf b\|, \text{atol})$. Remember
that the residual is not the error: $\|\mathbf e\| \le \|A^{-1}\|\,\|\mathbf r\|$, so for an ill-conditioned problem
a small residual can hide a sizeable error. There is also no point solving far below the **discretisation
error** of the PDE (lesson 3): if your grid gives two correct digits, a solver tolerance of $10^{-12}$ wastes
iterations. Many codes stop at a tolerance tied to $h^2$.

**Recursive versus true residual.** CG updates $\mathbf r$ by recurrence, which drifts from $\mathbf b - A\mathbf x$ in
floating point. Check the true residual at the end (as the last example did).

**Matrix-free operators.** Krylov methods only need a function that applies $A$. In SciPy, wrap it in a
`LinearOperator`; in PETSc it is a "shell" matrix. A constant-coefficient stencil applied with array slicing needs
no stored matrix, which halves or better the memory traffic of SpMV (lesson 1).

```python run
import numpy as np
import scipy.sparse.linalg as spla

N = 200
h = 1 / (N + 1)

def apply_laplacian(v):
    u = np.zeros((N + 2, N + 2))                # with a ring of zero boundary values
    u[1:-1, 1:-1] = v.reshape(N, N)
    Au = (4 * u[1:-1, 1:-1] - u[:-2, 1:-1] - u[2:, 1:-1] - u[1:-1, :-2] - u[1:-1, 2:]) / h**2
    return Au.ravel()

A = spla.LinearOperator((N * N, N * N), matvec=apply_laplacian, dtype=float)
x_grid = np.linspace(h, 1 - h, N)
X, Y = np.meshgrid(x_grid, x_grid, indexing="ij")
f = 2 * np.pi**2 * np.sin(np.pi * X) * np.sin(np.pi * Y)     # exact solution sin(pi x) sin(pi y)
try:
    u, info = spla.cg(A, f.ravel(), rtol=1e-10, maxiter=5000)
except TypeError:
    u, info = spla.cg(A, f.ravel(), tol=1e-10, maxiter=5000)
err = np.abs(u - (np.sin(np.pi * X) * np.sin(np.pi * Y)).ravel()).max()
print(f"info = {info}; max error against the exact PDE solution = {err:.2e} (h^2 = {h**2:.2e})")
```

The error is of order $h^2$: the solver is converged, and what remains is the discretisation error of the
five-point stencil, which is the subject of the next lesson.

**What to monitor.** Print the residual history. Stagnation means a poor or wrongly applied preconditioner (a
non-symmetric $M$ inside CG is a classic) or a singular system (a pure Neumann problem has the constant vector in
its null space; remove it from $\mathbf b$ and from the iterates). A residual that drops then rises in CG means
$A$ is not SPD.

:::warning Common mistakes
1. **Using CG on a non-symmetric or indefinite matrix.** It may appear to converge, then fail on a finer grid.
   Check symmetry with a random vector pair: $\mathbf u^T(A\mathbf v) = \mathbf v^T(A\mathbf u)$.
2. **A non-symmetric preconditioner in CG.** ILU of a symmetric matrix with asymmetric dropping, or a multigrid
   cycle with different pre- and post-smoothing, breaks the theory. Use symmetric variants, or switch to flexible
   GMRES.
3. **Comparing iteration counts instead of time.** A preconditioner that halves the iterations but triples the
   cost per iteration is a loss. Report both, and the setup cost.
4. **Ignoring scaling of the problem.** A residual tolerance is relative to $\|\mathbf b\|$; if your boundary
   conditions put huge numbers into $\mathbf b$, the interior may be poorly resolved. Non-dimensionalise first.
5. **Over-solving.** Driving the residual to $10^{-14}$ when the discretisation error is $10^{-4}$.
6. **Forgetting the null space.** Periodic or pure-Neumann problems are singular. Krylov methods cope if the
   right-hand side is consistent (orthogonal to the null space); otherwise they stagnate.
:::

:::quiz Quick check
- q: "Plain CG needs 200 iterations on a $100 \\times 100$ Poisson grid. Roughly how many will it need on $400 \\times 400$?"
  options: ["200", "400", "800", "3200"]
  answer: C
  solution: |
    1. CG iterations scale like $\sqrt\kappa$, and for the Laplacian $\kappa \propto 1/h^2$, so iterations scale like $1/h \propto N$.
    2. Going from $N = 100$ to $N = 400$ multiplies $N$ by 4, so about $4 \times 200 = 800$: **C**.
    3. A ignores the conditioning; B uses $\sqrt N$; D uses $\kappa$ instead of $\sqrt\kappa$.
- q: "Why does weighted Jacobi alone converge slowly for the Poisson equation?"
  options: ["It diverges for SPD matrices", "It reduces smooth (low-frequency) error components by only $1 - O(h^2)$ per sweep", "It cannot reduce high-frequency error", "It needs the matrix inverse"]
  answer: B
  solution: |
    1. The damping factor of mode $k$ is $1 - 2\omega\sin^2(k\pi h/2)$.
    2. For $k = 1$ this is $1 - O(h^2)$, so smooth error decays extremely slowly: **B**.
    3. A is false for $0 < \omega \le 1$ on this matrix; C is the opposite of the truth (rough error decays fast); D is false, Jacobi only divides by the diagonal.
- q: "Which properties must a preconditioner $M$ for CG have? Select all that apply."
  type: multi
  options: ["Symmetric", "Positive definite", "Equal to $A$ on the diagonal", "Cheap to apply compared with solving with $A$"]
  answer: [A, B, D]
  solution: |
    1. PCG is CG in an inner product defined by $M$, which needs $M$ symmetric positive definite: A and B.
    2. D is the practical requirement: otherwise you could just use a direct solver.
    3. C is not required; multigrid and incomplete factorisations do not match the diagonal in general.
- q: "Which solver is the safest default for a non-symmetric sparse system?"
  options: ["CG", "MINRES", "GMRES with restarts", "Jacobi"]
  answer: C
  solution: |
    1. CG needs SPD and MINRES needs symmetry, so A and B are not applicable.
    2. Jacobi converges only for special matrices and slowly.
    3. GMRES minimises the residual for any non-singular matrix; restarting bounds the memory: **C**.
- q: "Multigrid-preconditioned CG takes 9 iterations on a $255^2$ grid. What do you expect on a $1023^2$ grid?"
  options: ["About 9", "About 36", "About 144", "It will not converge"]
  answer: A
  solution: |
    1. Multigrid reduces the error by a constant factor per cycle independent of $h$.
    2. So the iteration count stays roughly the same, about 9: **A**. Each iteration costs 16 times more because there are 16 times more points, so the total work is $O(n)$.
    3. B and C are the scalings of CG without and with a different power; D has no basis.
:::

## Exercises

:::exercise [easy] Weighted Jacobi
Write `jacobi(A, b, x0, omega, sweeps)` that performs `sweeps` weighted-Jacobi iterations
$\mathbf x \leftarrow \mathbf x + \omega D^{-1}(\mathbf b - A\mathbf x)$ on a sparse matrix and returns the final iterate.

```python starter
import numpy as np

def jacobi(A, b, x0, omega, sweeps):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
A = sp.diags([-1.0, 4.0, -1.0], [-1, 0, 1], shape=(50, 50), format="csr")
b = np.ones(50)
x = jacobi(A, b, np.zeros(50), 1.0, 100)
assert np.allclose(A @ x, b, atol=1e-10), "a diagonally dominant system should converge"
x1 = jacobi(A, b, np.zeros(50), 1.0, 1)
assert np.allclose(x1, b / 4), "one sweep from zero gives D^{-1} b"
x0 = np.arange(50.0)
x0_copy = x0.copy()
jacobi(A, b, x0, 0.5, 3)
assert np.array_equal(x0, x0_copy), "do not modify x0 in place"
```

:::solution
```python
import numpy as np

def jacobi(A, b, x0, omega, sweeps):
    D = A.diagonal()
    x = np.array(x0, dtype=float)          # a copy
    for _ in range(sweeps):
        x = x + omega * (b - A @ x) / D
    return x
```
Each sweep uses only the previous iterate, so all unknowns can be updated in parallel: that is why Jacobi is a
popular smoother on GPUs, whereas Gauss-Seidel, which uses new values as soon as they exist, is sequential unless
you colour the grid (red-black ordering).
:::
:::

:::exercise [easy] Predicting CG iterations
Write `cg_iteration_bound(kappa, eps)` that returns the smallest integer $k$ with
$2\left(\frac{\sqrt\kappa - 1}{\sqrt\kappa + 1}\right)^k \le \varepsilon$.

```python starter
import math

def cg_iteration_bound(kappa, eps):
    # your code here
    pass
```

```python tests
import math
assert cg_iteration_bound(100, 1e-6) == 73, cg_iteration_bound(100, 1e-6)
assert cg_iteration_bound(1e4, 1e-6) == 726
assert cg_iteration_bound(1e6, 1e-8) == 9557
assert cg_iteration_bound(4.0, 0.5) == 2
k = cg_iteration_bound(1e8, 1e-10)
q = (1e4 - 1) / (1e4 + 1)
assert 2 * q**k <= 1e-10 < 2 * q**(k - 1)
```

:::solution
```python
import math

def cg_iteration_bound(kappa, eps):
    s = math.sqrt(kappa)
    q = (s - 1) / (s + 1)
    return math.ceil(math.log(eps / 2) / math.log(q))
```
Taking logarithms of $2q^k \le \varepsilon$ gives $k \ge \ln(\varepsilon/2) / \ln q$ (both logs are negative, so the
inequality keeps its direction). For large $\kappa$, $\ln q \approx -2/\sqrt\kappa$, giving the rule of thumb
$k \approx \tfrac12\sqrt\kappa\ln(2/\varepsilon)$. Multiplying $\kappa$ by 100 multiplies the iterations by 10.
:::
:::

:::exercise [medium] Conjugate gradients with a residual history
Write `cg(A, b, rtol=1e-10, maxiter=1000)` that returns `(x, history)`, where `history` is a list of residual
norms $\|\mathbf r_k\|$ starting with $\|\mathbf r_0\| = \|\mathbf b\|$ (start from $\mathbf x_0 = 0$), and the loop stops as
soon as $\|\mathbf r_k\| \le \text{rtol}\,\|\mathbf b\|$.

```python starter
import numpy as np

def cg(A, b, rtol=1e-10, maxiter=1000):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
N = 30
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N))
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsr()
b = np.random.default_rng(1).standard_normal(N * N)
x, hist = cg(A, b)
assert np.linalg.norm(b - A @ x) <= 1e-9 * np.linalg.norm(b)
assert abs(hist[0] - np.linalg.norm(b)) < 1e-12 and hist[-1] <= 1e-10 * hist[0]
assert 40 < len(hist) < 200, f"unexpected iteration count {len(hist)}"
D = np.diag([1.0, 2.0, 3.0, 4.0])
x, hist = cg(D, np.ones(4))
assert len(hist) - 1 <= 4, "with 4 distinct eigenvalues CG converges in at most 4 steps"
assert np.allclose(x, [1, 0.5, 1 / 3, 0.25])
```

:::solution
```python
import numpy as np

def cg(A, b, rtol=1e-10, maxiter=1000):
    x = np.zeros(len(b))
    r = np.array(b, dtype=float)
    p = r.copy()
    rs = r @ r
    bnorm = np.sqrt(rs)
    history = [bnorm]
    for _ in range(maxiter):
        if history[-1] <= rtol * bnorm:
            break
        Ap = A @ p
        alpha = rs / (p @ Ap)
        x += alpha * p
        r -= alpha * Ap
        rs_new = r @ r
        history.append(np.sqrt(rs_new))
        p = r + (rs_new / rs) * p
        rs = rs_new
    return x, history
```
The second test shows the finite-termination property: in exact arithmetic CG finds the solution in at most as
many steps as $A$ has distinct eigenvalues, because a polynomial of that degree can vanish on all of them. In
floating point this is only approximately true, which is why CG is used as an iterative method rather than a direct
one.
:::
:::

:::exercise [medium] Jacobi-preconditioned CG
Write `pcg_jacobi(A, b, rtol=1e-8, maxiter=10000)` returning `(x, iterations)` for PCG with $M = \text{diag}(A)$.
The tests use a 1D rod whose conductivity varies over six orders of magnitude.

```python starter
import numpy as np

def pcg_jacobi(A, b, rtol=1e-8, maxiter=10000):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
n = 400
kf = 10.0 ** np.linspace(-3, 3, n + 1)             # face conductivities
main = kf[:-1] + kf[1:]
A = sp.diags([-kf[1:-1], main, -kf[1:-1]], [-1, 0, 1], format="csr")
b = np.ones(n)
x, its = pcg_jacobi(A, b)
x_ref = spla.spsolve(A.tocsc(), b)
assert np.linalg.norm(x - x_ref) / np.linalg.norm(x_ref) < 1e-6
assert its < 1000, f"Jacobi PCG should need far fewer iterations, got {its}"
```

:::hint
Start with $\mathbf z_0 = D^{-1}\mathbf r_0$, $\mathbf p_0 = \mathbf z_0$. Replace every $\mathbf r^T\mathbf r$ in CG by
$\mathbf r^T\mathbf z$, and set $\mathbf p \leftarrow \mathbf z + \beta\mathbf p$ with $\beta = \mathbf r_{k+1}^T\mathbf z_{k+1}/\mathbf r_k^T\mathbf z_k$.
Keep the stopping test on $\|\mathbf r\|$.
:::

:::solution
```python
import numpy as np

def pcg_jacobi(A, b, rtol=1e-8, maxiter=10000):
    D = A.diagonal()
    x = np.zeros(len(b))
    r = np.array(b, dtype=float)
    z = r / D
    p = z.copy()
    rz = r @ z
    bnorm = np.linalg.norm(b)
    for k in range(1, maxiter + 1):
        Ap = A @ p
        alpha = rz / (p @ Ap)
        x += alpha * p
        r -= alpha * Ap
        if np.linalg.norm(r) <= rtol * bnorm:
            return x, k
        z = r / D
        rz_new = r @ z
        p = z + (rz_new / rz) * p
        rz = rz_new
    return x, maxiter
```
With conductivities from $10^{-3}$ to $10^{3}$ the rows of $A$ differ in scale by $10^6$, and $\kappa(A)$ is huge
mostly because of that scaling. Diagonal scaling removes it: $D^{-1/2} A D^{-1/2}$ has unit diagonal and a far
smaller condition number. Plain CG on this matrix needs thousands of iterations; try it.
:::
:::

:::exercise [hard] GMRES from scratch
Write `gmres(A, b, k)` that runs $k$ steps of Arnoldi from $\mathbf x_0 = 0$ (so $\mathbf r_0 = \mathbf b$) and
returns `(x, resnorm)`: the minimiser of $\|\mathbf b - A\mathbf x\|$ over $\mathcal K_k(A, \mathbf b)$ and that minimal
residual norm. Stop early (and return the exact solution) if the Arnoldi process breaks down
($h_{j+1,j} \approx 0$).

```python starter
import numpy as np

def gmres(A, b, k):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
N = 20; h = 1 / (N + 1)
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
C = sp.diags([-1.0, 1.0], [-1, 1], shape=(N, N)) / (2 * h)
E = sp.identity(N)
A = (0.05 * (sp.kron(E, T) + sp.kron(T, E)) + sp.kron(E, C)).tocsr()
b = np.ones(N * N)
x10, r10 = gmres(A, b, 10)
x40, r40 = gmres(A, b, 40)
assert abs(np.linalg.norm(b - A @ x10) - r10) < 1e-8 * np.linalg.norm(b), "resnorm must equal the true residual"
assert r40 < r10, "the residual cannot grow with k"
x, r = gmres(A, b, 150)
assert np.allclose(x, spla.spsolve(A.tocsc(), b), rtol=1e-6, atol=1e-10)
x, r = gmres(np.diag([1.0, 2.0, 3.0]), np.ones(3), 10)
assert np.allclose(x, [1, 0.5, 1 / 3]) and r < 1e-12, "breakdown means the solution was found"
```

:::hint
Keep `Q` of shape `(n, k+1)` and the Hessenberg matrix `H` of shape `(k+1, k)`. For each $j$:
$\mathbf w = A\mathbf q_j$; for $i \le j$, $h_{ij} = \mathbf q_i^T\mathbf w$ and $\mathbf w \leftarrow \mathbf w - h_{ij}\mathbf q_i$
(modified Gram-Schmidt); $h_{j+1,j} = \|\mathbf w\|$. Then $\mathbf x = Q_j\mathbf y$ with $\mathbf y$ minimising
$\|\beta\mathbf e_1 - \bar H_j\mathbf y\|$, where $\beta = \|\mathbf b\|$: use `np.linalg.lstsq`.
:::

:::solution
```python
import numpy as np

def gmres(A, b, k):
    n = len(b)
    beta = np.linalg.norm(b)
    Q = np.zeros((n, k + 1))
    H = np.zeros((k + 1, k))
    Q[:, 0] = b / beta
    m = k
    for j in range(k):
        w = A @ Q[:, j]
        for i in range(j + 1):                     # modified Gram-Schmidt
            H[i, j] = Q[:, i] @ w
            w = w - H[i, j] * Q[:, i]
        H[j + 1, j] = np.linalg.norm(w)
        if H[j + 1, j] < 1e-14 * beta:             # lucky breakdown: K_j is invariant
            m = j + 1
            break
        Q[:, j + 1] = w / H[j + 1, j]
    e1 = np.zeros(m + 1); e1[0] = beta
    y = np.linalg.lstsq(H[:m + 1, :m], e1, rcond=None)[0]
    x = Q[:, :m] @ y
    resnorm = np.linalg.norm(e1 - H[:m + 1, :m] @ y)
    return x, resnorm
```
Arnoldi gives $AQ_k = Q_{k+1}\bar H_k$, so for $\mathbf x = Q_k\mathbf y$ the residual is
$\mathbf b - AQ_k\mathbf y = Q_{k+1}(\beta\mathbf e_1 - \bar H_k\mathbf y)$, and because $Q_{k+1}$ has orthonormal columns its norm
is that of the small vector: an $n$-dimensional minimisation becomes a $(k+1) \times k$ least-squares problem.
Production codes update a QR factorisation of $\bar H$ with Givens rotations at each step, so the residual norm is
known without solving, which is how they decide to stop. The orthogonalisation against all previous vectors is the
$O(k)$ cost per step that motivates restarting.
:::
:::

:::exercise [hard] A 1D multigrid V-cycle
Write `vcycle_1d(u, f, nu=2, omega=2/3)` for $-u'' = f$ on $(0, 1)$ with $u(0) = u(1) = 0$, where `u` and `f`
hold the values at the $N = 2^\ell - 1$ interior points of a uniform grid. Pre-smooth with `nu` weighted-Jacobi
sweeps, restrict the residual by **full weighting** $r_c[j] = \tfrac14(r[2j] + 2r[2j+1] + r[2j+2])$, recurse on the
coarse problem (same equation, spacing $2h$), interpolate linearly, correct, post-smooth, and solve directly
when $N = 1$. Return the new `u`. The tests check that each V-cycle reduces the error by a factor of at least 5,
whatever $N$.

```python starter
import numpy as np

def vcycle_1d(u, f, nu=2, omega=2/3):
    # your code here
    pass
```

```python tests
import numpy as np
for ell in [5, 7, 9, 11]:
    N = 2**ell - 1
    h = 1 / (N + 1)
    x = np.arange(1, N + 1) * h
    f = np.random.default_rng(ell).standard_normal(N)
    from scipy.sparse import diags
    from scipy.sparse.linalg import spsolve
    As = diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N), format="csc") / h**2
    u_exact = spsolve(As, f)
    u = np.zeros(N)
    errs = [np.linalg.norm(u - u_exact)]
    for _ in range(4):
        u = vcycle_1d(u, f)
        errs.append(np.linalg.norm(u - u_exact))
    factors = np.array(errs[1:]) / np.array(errs[:-1])
    assert factors.max() < 0.2, f"N = {N}: reduction factors {factors}"
```

:::hint
Write a helper that applies $A$ without a matrix: pad `u` with zeros at both ends and compute
`(2*u[1:-1] - u[:-2] - u[2:]) / h**2`. For interpolation, the fine value at odd index $2j+1$ is the coarse value
$e_c[j]$, and at even index $2j$ it is the average of its coarse neighbours (with zeros beyond the ends).
:::

:::solution
```python
import numpy as np

def _apply(u, h):
    p = np.concatenate([[0.0], u, [0.0]])
    return (2 * p[1:-1] - p[:-2] - p[2:]) / h**2

def vcycle_1d(u, f, nu=2, omega=2/3):
    N = len(u)
    h = 1.0 / (N + 1)
    if N == 1:
        return np.array([f[0] * h**2 / 2])         # 2u/h^2 = f
    u = np.array(u, dtype=float)
    for _ in range(nu):
        u = u + omega * (h**2 / 2) * (f - _apply(u, h))
    r = f - _apply(u, h)
    rc = 0.25 * (r[0:-2:2] + 2 * r[1:-1:2] + r[2::2])
    ec = vcycle_1d(np.zeros(len(rc)), rc, nu, omega)
    ecp = np.concatenate([[0.0], ec, [0.0]])
    e = np.zeros(N)
    e[1::2] = ec                                     # coincident points
    e[0::2] = 0.5 * (ecp[:-1] + ecp[1:])             # midpoints
    u = u + e
    for _ in range(nu):
        u = u + omega * (h**2 / 2) * (f - _apply(u, h))
    return u
```
The fine grid has $2N_c + 1$ points, so fine index $2j + 1$ sits on coarse point $j$ and the even fine indices are
the midpoints (including the two next to the walls, where one neighbour is the zero boundary value). Weighted
Jacobi with $\omega = 2/3$ damps every mode in the upper half of the spectrum by at least a factor 3 per sweep, and
the coarse grid represents the lower half well, so the combination reduces all modes by a fixed factor: the
measured factors are about 0.1 on every grid. Recursing to the coarse problem with the rediscretised operator
(spacing $2h$) is equivalent here to the Galerkin product with this full-weighting restriction, up to the factor
of 2 between $R$ and $P^T$.
:::
:::

:::summary
- **Jacobi and Gauss-Seidel** remove rough error quickly and smooth error in $O(N^2)$ sweeps: poor solvers, good smoothers.
- **Krylov methods** build $\mathbf x_k$ from $\mathbf r_0, A\mathbf r_0, \dots$ using only matrix-vector products. **CG** minimises the energy norm for SPD matrices with short recurrences; its iterations scale like $\sqrt\kappa \propto 1/h$ for the Laplacian.
- **MINRES** for symmetric indefinite, **GMRES** (restarted) or **BiCGSTAB** for non-symmetric systems; GMRES minimises the residual at a cost that grows with the subspace.
- A **preconditioner** $M \approx A$ that is cheap to invert reduces $\kappa(M^{-1}A)$; CG needs it SPD. Jacobi fixes scaling, ILU captures more but parallelises poorly.
- **Multigrid** combines smoothing with coarse-grid correction; as a solver or preconditioner it reaches fixed accuracy in $O(n)$ work, with iteration counts independent of $h$. **AMG** does this from the matrix alone.
- Stop at a tolerance matched to the discretisation error, check the true residual, monitor the history, and compare methods by time, not iterations.
:::
