---
title: "Direct linear solvers"
minutes: 95
objectives:
  - "Solve triangular systems and explain Gaussian elimination as the factorisation A = LU, with its cost"
  - "Explain why pivoting is necessary and use `lu_factor`/`lu_solve` to reuse a factorisation"
  - "Use Cholesky factorisation for symmetric positive definite matrices"
  - "Exploit band and sparse structure, and understand fill-in"
  - "Solve least-squares problems stably with QR, and know when an iterative solver such as conjugate gradients is the better choice"
---

To find the electrostatic potential inside a device you discretise Poisson's equation on a grid. A modest
$100 \times 100 \times 100$ grid has a million unknowns, so you must solve $A\mathbf x = \mathbf b$ with a
million-by-million matrix. Stored densely, that matrix needs 8 terabytes, and textbook Gaussian elimination
needs about $7 \times 10^{17}$ arithmetic operations: weeks on a fast workstation. Yet almost all of those
entries are zero, and a solver that knows it finishes in seconds. Linear systems sit at the bottom of nearly
everything in this module (Newton's method for systems, implicit ODE steps, spline fitting, least squares,
eigenvalue methods), so the difference between a naive and a good solver is often the difference between a
feasible and an infeasible simulation. This lesson opens the black box of `np.linalg.solve`.

## Triangular systems and Gaussian elimination as LU

A **triangular** system is easy. If $U$ is upper triangular, the last equation contains only $x_n$, the one
before it only $x_{n-1}$ and $x_n$, and so on: **back substitution**,

$$ x_i = \frac{1}{u_{ii}}\Bigl(b_i - \sum_{j > i} u_{ij}x_j\Bigr), \qquad i = n, n-1, \dots, 1, $$

costs about $n^2$ operations. **Forward substitution** solves a lower-triangular system the same way, from the top.

**Gaussian elimination** reduces a general $A$ to upper-triangular form by subtracting multiples of each pivot
row from the rows below it. If you record each multiplier $\ell_{ik} = a_{ik}/a_{kk}$ in a unit lower-triangular
matrix $L$, you discover that elimination has **factorised** the matrix:

$$ A = LU . $$

Solving $A\mathbf x = \mathbf b$ then splits into two triangular solves: $L\mathbf y = \mathbf b$, then
$U\mathbf x = \mathbf y$. The factorisation costs about $\tfrac23 n^3$ **flops** (floating-point operations); each
pair of triangular solves costs only $2n^2$. So when you have many right-hand sides with the same matrix (an
implicit time step repeated thousands of times, as in lesson 5), **factorise once and reuse**.

```python run
import numpy as np

def lu_nopivot(A):
    A = np.array(A, dtype=float)
    n = A.shape[0]
    L = np.eye(n)
    for k in range(n - 1):
        L[k + 1:, k] = A[k + 1:, k] / A[k, k]                 # multipliers
        A[k + 1:, k:] -= np.outer(L[k + 1:, k], A[k, k:])    # eliminate below the pivot
    return L, np.triu(A)

A = np.array([[4.0, 3.0, 2.0], [8.0, 7.0, 9.0], [4.0, 6.0, 5.0]])
L, U = lu_nopivot(A)
print("L =\n", L)
print("U =\n", U)
print("L @ U == A:", np.allclose(L @ U, A))
```

| Task | Cost (flops) | $n = 1000$ |
|---|---|---|
| LU factorisation | $\tfrac23 n^3$ | $7 \times 10^8$ (well under a second) |
| Two triangular solves | $2n^2$ | $2 \times 10^6$ |
| Forming $A^{-1}$ | $2n^3$ | three times the factorisation |
| Cholesky ($A$ symmetric positive definite) | $\tfrac13 n^3$ | half of LU |
| Tridiagonal (Thomas algorithm) | $8n$ | $8 \times 10^3$ |

The table also shows why you should **never compute the inverse** to solve a system: `np.linalg.inv(A) @ b`
does three times more work than `np.linalg.solve(A, b)` and is less accurate. If someone hands you a formula
with $A^{-1}\mathbf b$, read it as "solve $A\mathbf x = \mathbf b$".

## Pivoting

Elimination divides by the pivot $a_{kk}$. If it is zero, the method breaks. If it is merely *tiny*, the method
runs and returns garbage. Consider

$$ \begin{pmatrix} 10^{-20} & 1 \\ 1 & 1 \end{pmatrix}\mathbf x = \begin{pmatrix} 1 \\ 2 \end{pmatrix},
\qquad \mathbf x \approx (1, 1). $$

The matrix is perfectly well conditioned ($\kappa \approx 2.6$). Without pivoting, the multiplier is $10^{20}$,
and $u_{22} = 1 - 10^{20}$ rounds to $-10^{20}$: the information in the original entry $a_{22} = 1$ has been
swamped and lost.

```python run
import numpy as np

A = np.array([[1e-20, 1.0], [1.0, 1.0]])
b = np.array([1.0, 2.0])
l = A[1, 0] / A[0, 0]                     # multiplier 1e20
u22 = A[1, 1] - l * A[0, 1]               # 1 - 1e20 rounds to -1e20
x2 = (b[1] - l * b[0]) / u22
x1 = (b[0] - x2) / A[0, 0]
print("no pivoting:", x1, x2)
print("np.linalg.solve (partial pivoting):", np.linalg.solve(A, b))
print("condition number:", np.linalg.cond(A))
```

The cure, **partial pivoting**, swaps rows at each step so that the pivot is the entry of largest magnitude in
its column. All multipliers then satisfy $|\ell_{ik}| \le 1$, and the factorisation becomes

$$ PA = LU $$

with a **permutation matrix** $P$ recording the swaps. Gaussian elimination with partial pivoting (GEPP) is
backward stable in practice: the computed factors are the exact factors of $A + \delta A$ with
$\lVert\delta A\rVert$ a modest multiple of $\varepsilon\lVert A\rVert$. Combined with lesson 1, the error of
the solution is about $\kappa(A)\varepsilon$, and that is the guarantee behind every call to `np.linalg.solve`
(which calls the LAPACK routine `gesv`). (There are contrived matrices for which the entries grow like $2^n$
during GEPP, but they essentially never occur in practice.)

SciPy exposes the factorisation so that you can reuse it:

```python run
import numpy as np
from scipy.linalg import lu, lu_factor, lu_solve

rng = np.random.default_rng(0)
A = rng.standard_normal((5, 5))
P, L, U = lu(A)                                  # SciPy's convention: A = P @ L @ U
print("A == P L U:", np.allclose(A, P @ L @ U), "  max |multiplier| =", np.abs(L).max())

lu_piv = lu_factor(A)                            # compact form for solving
for k in range(3):                               # many right-hand sides, one factorisation
    b = rng.standard_normal(5)
    x = lu_solve(lu_piv, b)
    print(f"rhs {k}: residual {np.linalg.norm(A @ x - b):.1e}")
```

Note SciPy's `lu` returns $A = PLU$, the transpose of the textbook $PA = LU$; both say the same thing.

## Symmetric positive definite matrices: Cholesky

Many matrices in physics are **symmetric positive definite** (SPD): $A = A^\top$ and $\mathbf x^\top A\mathbf x > 0$
for every nonzero $\mathbf x$. Stiffness matrices of springs and elastic structures, discretised $-\nabla^2$,
mass matrices, covariance matrices and Hessians at a minimum (math-223) all are. Such a matrix has a
**Cholesky factorisation**

$$ A = LL^\top $$

with $L$ lower triangular with positive diagonal. It costs half as much as LU, needs no pivoting (it is
stable as it stands), and stores only one triangle. It also doubles as the cheapest **test** of positive
definiteness: the factorisation fails exactly when the matrix is not SPD.

```python run
import numpy as np
from scipy.linalg import cho_factor, cho_solve

# Stiffness matrix of 4 masses joined by springs (k = 1, 2, 3, 4, 5), both ends fixed to walls
k = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
K = np.diag(k[:-1] + k[1:]) - np.diag(k[1:-1], 1) - np.diag(k[1:-1], -1)
print("K =\n", K)
L = np.linalg.cholesky(K)
print("Cholesky factor diagonal:", np.round(np.diag(L), 4))
F = np.array([0.0, 1.0, 0.0, 0.0])               # a unit force pushes on mass 2
u = cho_solve(cho_factor(K), F)
print("static displacements:", np.round(u, 4), "  check:", np.allclose(K @ u, F))
try:
    np.linalg.cholesky(K - 3.0 * np.eye(4))      # shift it until it is no longer positive definite
except np.linalg.LinAlgError as e:
    print("not SPD:", e)
```

## Band and sparse matrices

Discretised differential equations couple each unknown only to its neighbours, so their matrices are
**sparse**: almost every entry is zero. Exploiting that is the single biggest speed-up available.

A **tridiagonal** matrix (one-dimensional problems, cubic splines) can be factorised by elimination that only
ever touches the three diagonals: the **Thomas algorithm**, $O(n)$ instead of $O(n^3)$. More generally, a
**banded** matrix with bandwidth $w$ costs $O(nw^2)$, because elimination creates no nonzeros outside the band.
`scipy.linalg.solve_banded` takes the diagonals stacked as rows.

:::example The potential between grounded plates
**Problem.** Two grounded plates at $x = 0$ and $x = 1$ enclose a charge density proportional to $\sin(\pi x)$.
In suitable units the potential satisfies $-\varphi'' = \pi^2\sin(\pi x)$, $\varphi(0) = \varphi(1) = 0$, whose
exact solution is $\varphi = \sin(\pi x)$. Discretise with the three-point stencil on $N$ interior points, solve
with a banded solver, check the second-order convergence, and compare the speed with a dense solve.

**Plan.** With $h = 1/(N + 1)$, the equations are $-\varphi_{i-1} + 2\varphi_i - \varphi_{i+1} = h^2 f_i$: a
tridiagonal system. In `solve_banded((1, 1), ab, rhs)`, row 0 of `ab` holds the superdiagonal (shifted right),
row 1 the diagonal, row 2 the subdiagonal (shifted left).

**Solution.**

1. Build `ab` for each $N$ and solve.
2. Error against $\sin(\pi x)$ for $N = 10, 100, 1000, 10^4$.
3. Time the dense and banded solvers for $N = 2000$.

```python run
import time
import numpy as np
from scipy.linalg import solve_banded

def poisson_banded(N):
    h = 1 / (N + 1)
    x = np.linspace(h, 1 - h, N)
    ab = np.zeros((3, N))
    ab[0, 1:] = -1.0          # superdiagonal
    ab[1, :] = 2.0            # diagonal
    ab[2, :-1] = -1.0         # subdiagonal
    return x, solve_banded((1, 1), ab, h * h * np.pi**2 * np.sin(np.pi * x))

for N in [10, 100, 1000, 10_000]:
    x, phi = poisson_banded(N)
    print(f"N = {N:6d}: max error {np.abs(phi - np.sin(np.pi * x)).max():.2e}")

N = 2000
h = 1 / (N + 1)
x = np.linspace(h, 1 - h, N)
A = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
t0 = time.perf_counter(); phi_dense = np.linalg.solve(A, h * h * np.pi**2 * np.sin(np.pi * x)); t1 = time.perf_counter()
_, phi_band = poisson_banded(N); t2 = time.perf_counter()
print(f"N = 2000: dense {1e3 * (t1 - t0):.1f} ms, banded {1e3 * (t2 - t1):.2f} ms, "
      f"agree to {np.abs(phi_dense - phi_band).max():.0e}")
```

**Check.** The error falls by 100 for each tenfold increase of $N$: second order, as the stencil's truncation
error $h^2\varphi''''/12$ predicts. The banded solve is hundreds to thousands of times faster than the dense one (the
exact ratio depends on your machine), and the two agree to rounding. At $N = 10^6$ the dense matrix would not even fit
in memory; the banded solver needs 24 MB and a fraction of a second.
:::

In two and three dimensions the matrix is still sparse (five or seven nonzeros per row for the Laplacian), but
elimination creates **fill-in**: zeros inside the band become nonzero. Sparse direct solvers (`scipy.sparse.linalg.spsolve`,
`splu`) store only nonzeros and **reorder** the unknowns to limit fill-in. Build sparse matrices with
`scipy.sparse` (`diags`, `kron`, or from coordinate lists) and convert to CSC or CSR format before solving.

:::example A charged square in a grounded box
**Problem.** Solve $-\nabla^2\varphi = \rho$ in the unit square with $\varphi = 0$ on the walls, where $\rho = 1$
inside a central square of side 0.2 and 0 elsewhere, on a $50 \times 50$ grid of interior points. Compare a sparse
direct solve with a dense one, and measure the fill-in.

**Plan.** The 2D Laplacian is a sum of 1D ones: $A = (I \otimes T + T \otimes I)/h^2$, where $T$ is the
tridiagonal $[-1, 2, -1]$ matrix and $\otimes$ the **Kronecker product** (`scipy.sparse.kron`). Unknowns are
ordered row by row, so `phi.reshape(n, n)` recovers the grid.

**Solution.**

```python run
import time
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

n = 50
h = 1 / (n + 1)
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n))
I = sp.identity(n)
A = ((sp.kron(I, T) + sp.kron(T, I)) / h**2).tocsc()
xs = np.linspace(h, 1 - h, n)
X, Y = np.meshgrid(xs, xs, indexing="ij")
rho = ((np.abs(X - 0.5) < 0.1) & (np.abs(Y - 0.5) < 0.1)).astype(float).ravel()

t0 = time.perf_counter(); phi = spla.spsolve(A, rho); t1 = time.perf_counter()
phi_dense = np.linalg.solve(A.toarray(), rho); t2 = time.perf_counter()
print(f"{n * n} unknowns, {A.nnz} nonzeros ({100 * A.nnz / (n * n)**2:.2f}% of the matrix)")
print(f"sparse {1e3 * (t1 - t0):.1f} ms, dense {1e3 * (t2 - t1):.0f} ms, agree to {np.abs(phi - phi_dense).max():.0e}")
lu = spla.splu(A)
print(f"fill-in: L and U have {lu.L.nnz + lu.U.nnz} nonzeros, {(lu.L.nnz + lu.U.nnz) / A.nnz:.1f} times A")
print(f"potential at the centre: {phi.reshape(n, n)[n // 2, n // 2]:.5f}")
```

**Check.** The matrix has 2500 rows but only about five nonzeros in each (0.2% of the entries). The sparse solver
is about a hundred times faster and agrees with the dense one to rounding. The LU factors hold about ten times
as many nonzeros as $A$: that fill-in is the price of direct methods in 2D, and it gets much worse in 3D, which is
what drives very large problems to iterative solvers.
:::

## Least squares: why QR beats the normal equations

An overdetermined system $A\mathbf x \approx \mathbf b$ ($m > n$ equations) is solved in the least-squares sense,
minimising $\lVert A\mathbf x - \mathbf b\rVert_2$. Setting the gradient to zero (math-223) gives the **normal
equations** $A^\top A\mathbf x = A^\top\mathbf b$, which you can solve by Cholesky. But
$\kappa(A^\top A) = \kappa(A)^2$: if $A$ has condition $10^8$, the normal equations have $10^{16}$ and lose every
digit.

The stable route is the **QR factorisation** $A = QR$, with $Q$ ($m \times n$) having orthonormal columns and $R$
upper triangular. Orthogonal matrices preserve lengths, so

$$ \lVert A\mathbf x - \mathbf b\rVert = \lVert R\mathbf x - Q^\top\mathbf b\rVert \quad\Rightarrow\quad R\mathbf x = Q^\top\mathbf b, $$

a triangular system with condition $\kappa(A)$, not its square. `np.linalg.lstsq` uses the even more robust
**singular value decomposition**, which also handles rank deficiency.

```python run
import numpy as np

x = np.linspace(0, 1, 50)
V = np.vander(x, 13, increasing=True)            # monomial basis 1, x, ..., x^12 (lesson 3: a bad basis)
c_true = np.ones(13)
y = V @ c_true                                    # exact data, no noise
c_normal = np.linalg.solve(V.T @ V, V.T @ y)
Q, R = np.linalg.qr(V)
c_qr = np.linalg.solve(R, Q.T @ y)                # R is triangular: scipy.linalg.solve_triangular is faster
c_lstsq = np.linalg.lstsq(V, y, rcond=None)[0]
print(f"cond(V) = {np.linalg.cond(V):.1e}, cond(V^T V) = {np.linalg.cond(V.T @ V):.1e}")
for name, c in [("normal equations", c_normal), ("QR", c_qr), ("lstsq (SVD)", c_lstsq)]:
    print(f"{name:17s}: max coefficient error {np.abs(c - c_true).max():.1e}")
```

The data are exact, so every method "should" recover the coefficients. QR and the SVD lose about 8 of the $\log_{10}\kappa(V) \approx 9$
digits they are allowed to, as lesson 1 predicts for any stable method; the normal equations lose everything. (The real cure, of course,
is a better basis, such as Chebyshev polynomials, which shrinks $\kappa$ itself.)

## When to stop being direct: iterative solvers

Direct solvers give an answer to rounding accuracy in a predictable time, but their cost and fill-in grow quickly in
3D. **Iterative** solvers only need matrix-vector products, which cost $O(\text{nnz})$, and improve an approximate
solution step by step. The most important is the **conjugate gradient** method (CG) for SPD matrices: it minimises
the error in the "energy norm" over a growing Krylov subspace, converges in at most $n$ steps in exact arithmetic, and
in practice reduces the error by a factor of about $(\sqrt\kappa - 1)/(\sqrt\kappa + 1)$ per step. For the 2D Poisson
matrix $\kappa \propto 1/h^2$, so the iteration count grows like $1/h$, and **preconditioning** (solving with a cheap
approximation of $A$, such as an incomplete factorisation or a multigrid cycle) is what makes iterative methods
fast.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

n = 50
h = 1 / (n + 1)
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n))
A = ((sp.kron(sp.identity(n), T) + sp.kron(T, sp.identity(n))) / h**2).tocsr()
b = np.ones(n * n)
x_direct = spla.spsolve(A.tocsc(), b)

iterations = []
cb = lambda xk: iterations.append(1)
try:
    x_cg, info = spla.cg(A, b, rtol=1e-10, callback=cb)   # newer SciPy
except TypeError:
    x_cg, info = spla.cg(A, b, tol=1e-10, callback=cb)    # older SciPy
print(f"CG converged (info = {info}) in {len(iterations)} iterations for {n * n} unknowns")
print(f"relative difference from the direct solve: {np.abs(x_cg - x_direct).max() / np.abs(x_direct).max():.1e}")
```

CG needed about a hundred matrix-vector products for 2500 unknowns, and it never formed or stored a factor. Rules of
thumb: dense or small ($n \lesssim 10^4$), use LU or Cholesky; sparse 1D or 2D problems of moderate size, a sparse
direct solver; large 3D problems, a preconditioned iterative method.

:::warning Common mistakes
1. **`np.linalg.inv(A) @ b`.** Slower and less accurate than `np.linalg.solve(A, b)`. For repeated solves, keep a
   factorisation (`lu_factor`, `cho_factor`, `splu`), not an inverse.
2. **Dense matrices for sparse problems.** A 2D grid of $500 \times 500$ points gives a $250{,}000^2$ matrix: 500 GB
   dense, a few megabytes sparse. Build with `scipy.sparse` from the start.
3. **Elimination without pivoting.** It fails on perfectly good matrices. Library routines pivot; your own code
   must too, unless the matrix is SPD or diagonally dominant.
4. **Solving least squares with the normal equations.** They square the condition number. Use `lstsq` or QR.
5. **Testing singularity with the determinant.** $\det(0.1I_{100}) = 10^{-100}$ for a perfectly conditioned matrix.
   Use the condition number.
6. **Building sparse matrices element by element in LIL or dense form inside loops.** Assemble coordinate lists
   (`coo_matrix`) or use `diags`/`kron`, then convert to CSR/CSC once.
:::

:::quiz Quick check
- q: "You must solve $A\\mathbf x = \\mathbf b_k$ for 1000 different right-hand sides with the same dense $1000 \\times 1000$ matrix. Which approach is cheapest?"
  options:
    - "Call `np.linalg.solve(A, b_k)` 1000 times"
    - "Compute `lu_factor(A)` once, then `lu_solve` 1000 times"
    - "Compute `np.linalg.inv(A)` and multiply"
    - "Use Cramer's rule"
  answer: B
  solution: |
    1. Each `solve` call factorises again: $1000 \times \tfrac23 n^3 \approx 7 \times 10^{11}$ flops.
    2. One factorisation ($7 \times 10^8$) plus 1000 pairs of triangular solves ($1000 \times 2n^2 = 2 \times 10^9$) is about $3 \times 10^9$: **B**.
    3. The inverse costs $2n^3$ plus $2n^2$ per product, more than B and less accurate. Cramer's rule needs a determinant per unknown and is hopeless.
- q: "Why does Gaussian elimination use partial pivoting?"
  options:
    - "To make the matrix symmetric"
    - "To keep all multipliers at most 1 in size, so rounding errors are not amplified by tiny pivots"
    - "To reduce the cost from $n^3$ to $n^2$"
    - "Because a zero determinant must be avoided"
  answer: B
  solution: |
    1. A tiny pivot creates huge multipliers that swamp the other entries, as in the $10^{-20}$ example.
    2. Choosing the largest entry in the column keeps $|\ell_{ik}| \le 1$: **B**.
    3. Pivoting does not change symmetry or the $O(n^3)$ cost, and it has nothing to do with the determinant (a singular matrix stays singular).
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "Cholesky factorisation costs about half as much as LU."
    - "The normal equations have condition number $\\kappa(A)^2$."
    - "Solving a tridiagonal system takes $O(n)$ operations."
    - "Sparse LU of a 2D Laplacian creates no new nonzeros."
  answer: [A, B, C]
  solution: |
    1. A: $\tfrac13 n^3$ against $\tfrac23 n^3$, because symmetry halves the work.
    2. B: $\kappa(A^\top A) = \sigma_{\max}^2/\sigma_{\min}^2$.
    3. C: the Thomas algorithm touches only the three diagonals.
    4. D is false: elimination fills in the band between the outer diagonals; the example showed about ten times more nonzeros.
:::

## Exercises

:::exercise [easy] Back substitution
Write `back_substitution(U, b)` that solves $U\mathbf x = \mathbf b$ for an upper-triangular `U` with nonzero
diagonal, using a loop from the last row up.

```python starter
import numpy as np

def back_substitution(U, b):
    # your code here
    pass
```

```python tests
import numpy as np
U = np.array([[2.0, 1.0, -1.0], [0.0, 3.0, 2.0], [0.0, 0.0, 4.0]])
b = np.array([1.0, 12.0, 8.0])
assert np.allclose(back_substitution(U, b), np.linalg.solve(U, b))
rng = np.random.default_rng(1)
U = np.triu(rng.standard_normal((30, 30))) + 10 * np.eye(30)
b = rng.standard_normal(30)
assert np.allclose(U @ back_substitution(U, b), b)
```

:::solution
```python
import numpy as np

def back_substitution(U, b):
    U = np.asarray(U, dtype=float)
    n = len(b)
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):
        x[i] = (b[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x
```
Row $i$ involves only $x_i, \dots, x_n$, and all except $x_i$ are known by the time we reach it. The dot product
over the already-solved part makes the cost about $n^2$ flops in total.
:::
:::

:::exercise [easy] Forward substitution
Write `forward_substitution(L, b)` that solves $L\mathbf y = \mathbf b$ for a lower-triangular `L` with nonzero
diagonal.

```python starter
import numpy as np

def forward_substitution(L, b):
    # your code here
    pass
```

```python tests
import numpy as np
L = np.array([[1.0, 0.0, 0.0], [2.0, 1.0, 0.0], [1.0, 1.5, 1.0]])
b = np.array([4.0, 15.0, 13.5])
y = forward_substitution(L, b)
assert np.allclose(y, [4.0, 7.0, -1.0]), f"got {y}"
rng = np.random.default_rng(2)
L = np.tril(rng.standard_normal((25, 25))) + 8 * np.eye(25)
b = rng.standard_normal(25)
assert np.allclose(L @ forward_substitution(L, b), b)
```

:::solution
```python
import numpy as np

def forward_substitution(L, b):
    L = np.asarray(L, dtype=float)
    n = len(b)
    y = np.zeros(n)
    for i in range(n):
        y[i] = (b[i] - L[i, :i] @ y[:i]) / L[i, i]
    return y
```
The mirror image of back substitution: row $i$ needs only the unknowns above it. Together the two functions solve
$A\mathbf x = \mathbf b$ once you have $A = LU$.
:::
:::

:::exercise [medium] LU factorisation without pivoting
Write `lu_factor_nopivot(A)` returning `(L, U)` with `L` unit lower triangular and `U` upper triangular such that
`L @ U == A`. Raise `ZeroDivisionError` if a pivot is exactly zero.

```python starter
import numpy as np

def lu_factor_nopivot(A):
    # your code here
    pass
```

```python tests
import numpy as np
A = np.array([[4.0, 3.0, 2.0], [8.0, 7.0, 9.0], [4.0, 6.0, 5.0]])
L, U = lu_factor_nopivot(A)
assert np.allclose(L @ U, A) and np.allclose(np.diag(L), 1)
assert np.allclose(np.triu(U), U) and np.allclose(np.tril(L), L)
assert np.allclose(L, [[1, 0, 0], [2, 1, 0], [1, 3, 1]])
try:
    lu_factor_nopivot(np.array([[0.0, 1.0], [1.0, 1.0]]))
    assert False, "a zero pivot must raise ZeroDivisionError"
except ZeroDivisionError:
    pass
```

:::hint
At step `k`, the multipliers are `A[k+1:, k] / A[k, k]`; subtract `np.outer(multipliers, A[k, k:])` from
`A[k+1:, k:]`. Work on a float copy of `A`.
:::

:::solution
```python
import numpy as np

def lu_factor_nopivot(A):
    A = np.array(A, dtype=float)
    n = A.shape[0]
    L = np.eye(n)
    for k in range(n - 1):
        if A[k, k] == 0:
            raise ZeroDivisionError(f"zero pivot at step {k}")
        L[k + 1:, k] = A[k + 1:, k] / A[k, k]
        A[k + 1:, k:] -= np.outer(L[k + 1:, k], A[k, k:])
    if A[n - 1, n - 1] == 0:
        raise ZeroDivisionError("zero pivot in the last position")
    return L, np.triu(A)
```
Each elimination step is a rank-one update of the trailing block, which is where the $\tfrac23 n^3$ flops come from.
The matrix `[[0, 1], [1, 1]]` is perfectly invertible, but its first pivot is zero: exactly the failure that
pivoting removes.
:::
:::

:::exercise [medium] The Thomas algorithm
Write `thomas(a, b, c, d)` that solves a tridiagonal system with subdiagonal `a` (length $n-1$), diagonal `b`
(length $n$), superdiagonal `c` (length $n-1$) and right-hand side `d`, in $O(n)$ operations, without forming the
matrix. Assume no pivoting is needed (the matrix is diagonally dominant).

```python starter
import numpy as np

def thomas(a, b, c, d):
    # your code here
    pass
```

```python tests
import numpy as np
n = 200
h = 1 / (n + 1)
x = np.linspace(h, 1 - h, n)
u = thomas(-np.ones(n - 1), 2 * np.ones(n), -np.ones(n - 1), h * h * np.pi**2 * np.sin(np.pi * x))
assert np.abs(u - np.sin(np.pi * x)).max() < 5e-5, "Poisson problem from the worked example"
rng = np.random.default_rng(4)
a, c = rng.uniform(-1, 1, 9), rng.uniform(-1, 1, 9)
b, d = rng.uniform(3, 4, 10), rng.standard_normal(10)
M = np.diag(b) + np.diag(a, -1) + np.diag(c, 1)
assert np.allclose(thomas(a, b, c, d), np.linalg.solve(M, d))
```

:::hint
Forward sweep: for $i = 1, \dots, n-1$, with $m = a_{i-1}/b'_{i-1}$, set $b'_i = b_i - m\,c_{i-1}$ and
$d'_i = d_i - m\,d'_{i-1}$. Then back substitution: $x_{n-1} = d'_{n-1}/b'_{n-1}$ and
$x_i = (d'_i - c_i x_{i+1})/b'_i$. Copy `b` and `d` first so the caller's arrays are not changed.
:::

:::solution
```python
import numpy as np

def thomas(a, b, c, d):
    n = len(b)
    bp = np.array(b, dtype=float)
    dp = np.array(d, dtype=float)
    for i in range(1, n):
        m = a[i - 1] / bp[i - 1]
        bp[i] -= m * c[i - 1]
        dp[i] -= m * dp[i - 1]
    x = np.empty(n)
    x[-1] = dp[-1] / bp[-1]
    for i in range(n - 2, -1, -1):
        x[i] = (dp[i] - c[i] * x[i + 1]) / bp[i]
    return x
```
This is Gaussian elimination specialised to three diagonals: each step eliminates one subdiagonal entry and changes
only one diagonal entry and one right-hand-side entry, so there is no fill-in and the cost is about $8n$ flops. For a
diagonally dominant matrix the pivots $b'_i$ stay safely away from zero, which is why no pivoting is needed.
:::
:::

:::exercise [hard] LU with partial pivoting
Write `lu_pivot(A)` returning `(perm, L, U)` where `perm` is an integer array such that `A[perm] == L @ U`
(the rows of `A` reordered), `L` is unit lower triangular with all entries of size at most 1, and `U` is upper
triangular. Then write `solve_pivot(A, b)` using it with forward and back substitution.

```python starter
import numpy as np

def lu_pivot(A):
    # your code here
    pass

def solve_pivot(A, b):
    # your code here
    pass
```

```python tests
import numpy as np
A = np.array([[1e-20, 1.0], [1.0, 1.0]])
assert np.allclose(solve_pivot(A, np.array([1.0, 2.0])), [1.0, 1.0]), "pivoting rescues the tiny-pivot example"
rng = np.random.default_rng(5)
A = rng.standard_normal((40, 40))
perm, L, U = lu_pivot(A)
assert np.allclose(A[perm], L @ U)
assert np.abs(L).max() <= 1 + 1e-12 and np.allclose(np.diag(L), 1)
assert np.allclose(np.triu(U), U)
b = rng.standard_normal(40)
assert np.allclose(solve_pivot(A, b), np.linalg.solve(A, b))
```

:::hint
At step `k`, find `p = k + np.argmax(np.abs(U[k:, k]))`, then swap rows `k` and `p` in the working matrix, in
`perm`, and in the already-computed columns `L[:, :k]`. To solve, permute `b` the same way: $L\mathbf y = \mathbf b[\text{perm}]$,
then $U\mathbf x = \mathbf y$.
:::

:::solution
```python
import numpy as np

def lu_pivot(A):
    U = np.array(A, dtype=float)
    n = U.shape[0]
    L = np.eye(n)
    perm = np.arange(n)
    for k in range(n - 1):
        p = k + np.argmax(np.abs(U[k:, k]))
        if p != k:
            U[[k, p], :] = U[[p, k], :]
            perm[[k, p]] = perm[[p, k]]
            L[[k, p], :k] = L[[p, k], :k]
        if U[k, k] == 0:
            continue                       # the whole column is zero: nothing to eliminate
        L[k + 1:, k] = U[k + 1:, k] / U[k, k]
        U[k + 1:, k:] -= np.outer(L[k + 1:, k], U[k, k:])
    return perm, L, np.triu(U)

def solve_pivot(A, b):
    perm, L, U = lu_pivot(A)
    pb = np.asarray(b, dtype=float)[perm]
    n = len(pb)
    y = np.zeros(n)
    for i in range(n):
        y[i] = pb[i] - L[i, :i] @ y[:i]
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):
        x[i] = (y[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x
```
Swapping rows in the trailing matrix and in the computed part of `L` keeps the identity `A[perm] == L @ U` true at
every step. Because the pivot is the largest entry in its column, every multiplier has size at most 1, so no entry
of the working matrix is amplified by a huge factor. For the tiny-pivot example the rows are swapped first and the
answer is correct to full precision.
:::
:::

:::exercise [hard] Conjugate gradients
Write `conjugate_gradient(A, b, tol=1e-10, maxiter=None)` for a symmetric positive definite `A` (dense array or
SciPy sparse matrix). Start from $\mathbf x = \mathbf 0$ and stop when $\lVert\mathbf r\rVert \le \text{tol}\,\lVert\mathbf b\rVert$.
Return `(x, iterations)`.

The algorithm: $\mathbf r = \mathbf b - A\mathbf x$, $\mathbf p = \mathbf r$; repeat
$\alpha = \dfrac{\mathbf r^\top\mathbf r}{\mathbf p^\top A\mathbf p}$, $\mathbf x \mathrel{+}= \alpha\mathbf p$,
$\mathbf r_{\text{new}} = \mathbf r - \alpha A\mathbf p$, $\beta = \dfrac{\mathbf r_{\text{new}}^\top\mathbf r_{\text{new}}}{\mathbf r^\top\mathbf r}$,
$\mathbf p = \mathbf r_{\text{new}} + \beta\mathbf p$.

```python starter
import numpy as np

def conjugate_gradient(A, b, tol=1e-10, maxiter=None):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
n = 100
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n), format="csr")
b = np.ones(n)
x, its = conjugate_gradient(T, b)
assert np.allclose(T @ x, b, atol=1e-8), "must solve the system"
assert its <= n, f"CG converges in at most n = {n} steps for this matrix, took {its}"
rng = np.random.default_rng(6)
M = rng.standard_normal((30, 30))
S = M @ M.T + 30 * np.eye(30)                   # well-conditioned SPD
x, its = conjugate_gradient(S, np.ones(30))
assert np.allclose(x, np.linalg.solve(S, np.ones(30))) and its < 30
```

:::hint
Only one matrix-vector product per iteration is needed: compute `Ap = A @ p` once and use it for both $\alpha$
and the residual update. Keep `rr = r @ r` from the previous iteration.
:::

:::solution
```python
import numpy as np

def conjugate_gradient(A, b, tol=1e-10, maxiter=None):
    b = np.asarray(b, dtype=float)
    n = b.size
    maxiter = maxiter or 10 * n
    x = np.zeros(n)
    r = b.copy()
    p = r.copy()
    rr = r @ r
    bnorm = np.linalg.norm(b)
    for k in range(1, maxiter + 1):
        Ap = A @ p
        alpha = rr / (p @ Ap)
        x += alpha * p
        r -= alpha * Ap
        rr_new = r @ r
        if np.sqrt(rr_new) <= tol * bnorm:
            return x, k
        p = r + (rr_new / rr) * p
        rr = rr_new
    raise RuntimeError("CG did not converge")
```
CG chooses each new search direction to be $A$-orthogonal to all previous ones, so it never undoes earlier progress,
and in exact arithmetic it finishes in at most $n$ steps. The 1D Laplacian has $\kappa \approx 4n^2/\pi^2$, so CG needs
close to $n$ iterations; the well-conditioned random matrix needs far fewer, illustrating the $\sqrt\kappa$
dependence. The method only touches `A` through products, so a sparse matrix (or even a function that applies the
operator) works unchanged.
:::
:::

:::summary
- Gaussian elimination is the factorisation $A = LU$ ($\tfrac23n^3$ flops); after it, each solve is two triangular substitutions ($2n^2$). Factorise once, reuse for many right-hand sides, and never form $A^{-1}$.
- **Partial pivoting** ($PA = LU$) keeps multipliers at most 1 and makes elimination backward stable in practice; without it, tiny pivots destroy perfectly good problems.
- **Cholesky** $A = LL^\top$ handles symmetric positive definite matrices at half the cost, without pivoting, and tests positive definiteness.
- Exploit structure: tridiagonal and banded systems cost $O(n)$ and $O(nw^2)$; sparse direct solvers store nonzeros and reorder to limit **fill-in**.
- Solve least squares with **QR** or the SVD (`lstsq`), not the normal equations, which square the condition number.
- For very large sparse SPD systems, **conjugate gradients** (with a preconditioner) needs only matrix-vector products; its speed depends on $\sqrt{\kappa}$.
:::
