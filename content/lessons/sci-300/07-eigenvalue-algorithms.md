---
title: "Eigenvalue algorithms"
minutes: 95
objectives:
  - "Explain why eigenvalues are never computed from the characteristic polynomial, and what `eig`, `eigh` and `eigsh` do instead"
  - "Implement power iteration, inverse iteration with shifts and the Rayleigh quotient, and predict their convergence rates"
  - "Describe the QR algorithm and why it is the standard method for dense matrices"
  - "Use the different conditioning of symmetric and non-symmetric eigenproblems, and solve generalised problems $K\\mathbf v = \\lambda M\\mathbf v$"
  - "Compute a few eigenvalues of a large sparse matrix with shift-and-invert, as in quantum wells and vibrating membranes"
---

Strike a square drum and its lowest tones are not in the ratio 1 : 2 : 3 like a violin string, but
1 : 1.581 : 2 : 2.236, which is why drums sound like drums. Put an electron in a potential well and the
energies it may have are the eigenvalues of a Hamiltonian. Couple a hundred atoms with springs and their
vibration frequencies are the square roots of the eigenvalues of a stiffness matrix. Eigenvalue problems are
how physics says "these are the natural modes of this system". On a computer they become
$A\mathbf v = \lambda\mathbf v$ for matrices with thousands to millions of rows. You met `np.linalg.eigh` in
sci-200; this lesson shows how it and its relatives work, which one to use, and how accurately they can work.

## Why not the characteristic polynomial?

On paper, eigenvalues are the roots of $\det(A - \lambda I) = 0$. On a computer this is a terrible
algorithm, for two reasons. Computing the coefficients of the characteristic polynomial is itself unstable,
and, as Wilkinson showed (lesson 1), the roots of a polynomial can be fantastically sensitive to its
coefficients even when the eigenvalues of the matrix are perfectly well conditioned. Worse, by the
Abel–Ruffini theorem there is no formula for the roots of a general polynomial of degree 5 or more, so **every
eigenvalue algorithm must be iterative**. The question is only which iteration.

In fact, numerical libraries go the other way round: `np.roots` computes the roots of a polynomial as the
eigenvalues of its **companion matrix**.

| Your situation | Use | Method inside |
|---|---|---|
| dense, symmetric (Hermitian) | `np.linalg.eigh`, `scipy.linalg.eigh` | tridiagonal reduction + QR / divide and conquer |
| dense, symmetric, generalised $K\mathbf v = \lambda M\mathbf v$ | `scipy.linalg.eigh(K, M)` | Cholesky of $M$, then as above |
| symmetric tridiagonal | `scipy.linalg.eigh_tridiagonal` | as above, $O(n^2)$ |
| dense, general | `np.linalg.eig` | Hessenberg reduction + shifted QR |
| large sparse, a few eigenvalues | `scipy.sparse.linalg.eigsh` (symmetric), `eigs` | Lanczos / Arnoldi |

All the dense methods cost $O(n^3)$, about $10n^3$ flops for `eig`, a few seconds for $n = 2000$.

## Power iteration and the Rayleigh quotient

Multiply a vector by $A$ repeatedly. Write the starting vector in the eigenvector basis,
$\mathbf x_0 = \sum_i c_i\mathbf v_i$, with $|\lambda_1| > |\lambda_2| \ge \dots$:

$$ A^k\mathbf x_0 = \lambda_1^k\Bigl(c_1\mathbf v_1 + \sum_{i \ge 2} c_i\Bigl(\frac{\lambda_i}{\lambda_1}\Bigr)^k\mathbf v_i\Bigr). $$

Every component except the dominant one dies away like $|\lambda_2/\lambda_1|^k$. That is **power
iteration**: multiply, normalise (to avoid overflow), repeat. It needs only matrix-vector products, which is why
it powers web-page ranking and the estimation of the largest eigenvalue of huge operators, but it converges
**linearly** with ratio $|\lambda_2/\lambda_1|$, slowly when the top two eigenvalues are close.

The best estimate of the eigenvalue from an approximate eigenvector $\mathbf x$ is the **Rayleigh quotient**

$$ \rho(\mathbf x) = \frac{\mathbf x^\top A\mathbf x}{\mathbf x^\top\mathbf x}. $$

For symmetric $A$ it is stationary at eigenvectors, so an eigenvector error of $\delta$ gives an eigenvalue error of
only $O(\delta^2)$: eigenvalues converge twice as fast (in digits) as eigenvectors.

```python run
import numpy as np

N = 10                                           # 10 equal masses on springs, both ends fixed
K = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
lam = np.linalg.eigvalsh(K)
print(f"top two eigenvalues {lam[-1]:.6f}, {lam[-2]:.6f}; ratio {lam[-2] / lam[-1]:.3f}")

rng = np.random.default_rng(0)
x = rng.standard_normal(N)
for k in range(1, 301):
    x = K @ x
    x /= np.linalg.norm(x)
    if k in (10, 50, 100, 200, 300):
        rho = x @ K @ x
        v_err = min(np.linalg.norm(x - s * np.linalg.eigh(K)[1][:, -1]) for s in (1, -1))
        print(f"k = {k:3d}: Rayleigh quotient error {abs(rho - lam[-1]):.1e}, eigenvector error {v_err:.1e}")
```

The eigenvector error falls by $0.94$ per step, the eigenvalue error by $0.94^2$: after 300 steps the eigenvalue
is exact to rounding while the eigenvector still has only about 7 correct digits. The highest mode of the chain, with neighbouring
masses moving in opposite directions, is the one power iteration finds.

## Inverse iteration and shifts

Power iteration finds only the largest eigenvalue, and slowly. Two ideas fix both problems.

**Shift**: $A - \sigma I$ has eigenvalues $\lambda_i - \sigma$ and the same eigenvectors. **Invert**: $(A - \sigma I)^{-1}$
has eigenvalues $1/(\lambda_i - \sigma)$. So power iteration on $(A - \sigma I)^{-1}$, called **inverse
iteration**, converges to the eigenvector whose eigenvalue is **closest to the shift** $\sigma$, with ratio

$$ \frac{|\lambda_{\text{closest}} - \sigma|}{|\lambda_{\text{next closest}} - \sigma|}, $$

which is tiny if $\sigma$ is a good guess. You never form the inverse: factorise $A - \sigma I$ once with
`lu_factor` (lesson 6) and do one `lu_solve` per step. (The matrix is nearly singular when $\sigma$ is close to an
eigenvalue, but that is harmless: the error in the solve lies almost entirely along the wanted eigenvector.)

Update the shift every step to the current Rayleigh quotient and you get **Rayleigh quotient iteration**, which
for symmetric matrices converges **cubically**: digits triple each step. The cost is a new factorisation per step.

```python run
import numpy as np
from scipy.linalg import lu_factor, lu_solve

N = 10
K = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
exact = np.linalg.eigvalsh(K)
sigma = 1.1                                       # look for the mode with eigenvalue nearest 1.1
target = exact[np.argmin(abs(exact - sigma))]
lu = lu_factor(K - sigma * np.eye(N))
x = np.random.default_rng(0).standard_normal(N)   # a random start has a component along every mode
for k in range(1, 9):
    x = lu_solve(lu, x)
    x /= np.linalg.norm(x)
    print(f"inverse iteration step {k}: rho = {x @ K @ x:.15f}, error {abs(x @ K @ x - target):.1e}")
print(f"exact eigenvalue {target:.15f}; frequency ratio to lowest mode {np.sqrt(target / exact[0]):.4f}")
```

The shift 1.1 is 0.069 from the target eigenvalue and 0.41 from the next nearest, so the eigenvector error shrinks by
about $0.17$ per step and the Rayleigh quotient error by its square, about $0.03$: one and a half digits per step,
compared with power iteration's 0.94. Start from a random vector. This mode is antisymmetric about the centre of the
chain, so it is orthogonal to the constant vector $(1, \dots, 1)$; starting from that, inverse iteration would
silently converge to a *different* eigenvalue, the nearest symmetric one.

## The QR algorithm

How do libraries find **all** eigenvalues at once? The **QR algorithm** (Francis and Kublanovskaya, around
1961), named one of the top ten algorithms of the twentieth century, is astonishingly simple to state:

$$ A_0 = A, \qquad A_k = Q_kR_k \ \ (\text{QR factorisation}), \qquad A_{k+1} = R_kQ_k . $$

Since $A_{k+1} = Q_k^\top A_kQ_k$, every $A_k$ is **similar** to $A$ and has the same eigenvalues. Under mild
conditions $A_k$ converges to an upper-triangular matrix (diagonal, for symmetric $A$) with the eigenvalues on the
diagonal, ordered by size. It is secretly power iteration applied to a whole basis of vectors at once, kept
orthogonal by the QR step, and simultaneously inverse iteration on the last vector.

The bare algorithm is too slow: each step costs $O(n^3)$ and the off-diagonal entries decay only like
$|\lambda_{i+1}/\lambda_i|^k$. Practical versions add three ingredients:

1. **Reduce first** to Hessenberg form (zero below the first subdiagonal), or tridiagonal form for symmetric
   matrices, by orthogonal similarity transformations. QR steps then cost $O(n^2)$ or $O(n)$, and preserve the form.
2. **Shift**: factorise $A_k - \mu_kI$ with $\mu_k$ close to an eigenvalue (like Rayleigh quotient iteration),
   which makes the last off-diagonal entry vanish quadratically or cubically.
3. **Deflate**: once that entry is negligible, the bottom eigenvalue has converged; continue on the smaller matrix.

With these, about two or three iterations per eigenvalue suffice, and the total cost is $O(n^3)$, dominated by the
reduction.

```python run
import numpy as np

rng = np.random.default_rng(1)
M = rng.standard_normal((5, 5))
A = M + M.T                                       # symmetric test matrix
Ak = A.copy()
for k in range(1, 121):
    Q, R = np.linalg.qr(Ak)
    Ak = R @ Q
    if k in (1, 10, 40, 120):
        off = np.sqrt((np.tril(Ak, -1)**2).sum())
        print(f"step {k:3d}: off-diagonal size {off:.1e}, diagonal {np.round(np.diag(Ak), 6)}")
print("eigvalsh:", np.round(np.sort(np.linalg.eigvalsh(A))[::-1], 6))
```

The diagonal settles onto the eigenvalues, largest in magnitude first; the off-diagonal part shrinks linearly, at
a rate set by the closest ratio of neighbouring eigenvalues. Shifts would turn 120 steps into about ten.

## Symmetric, non-symmetric and generalised problems

**Symmetric matrices are a gift.** Their eigenvalues are real, their eigenvectors orthogonal, and their eigenvalues
are perfectly conditioned: by **Weyl's theorem**, adding a symmetric perturbation $E$ moves each eigenvalue by at most
$\lVert E\rVert_2$. So `eigh` delivers every eigenvalue with absolute error about $\varepsilon\lVert A\rVert$.
Always use `eigh` (not `eig`) for symmetric or Hermitian matrices: it is faster, more accurate, returns sorted real
eigenvalues and orthonormal eigenvectors.

**Non-symmetric matrices can be treacherous.** The **Bauer–Fike theorem** bounds eigenvalue changes by
$\kappa(V)\lVert E\rVert$, where $V$ is the eigenvector matrix; when eigenvectors are nearly parallel, $\kappa(V)$ is
huge. In the extreme case of a **Jordan block** (a defective matrix), a perturbation $\epsilon$ moves the eigenvalues
by $\epsilon^{1/n}$:

```python run
import numpy as np

J = np.eye(4) + np.eye(4, k=1)                    # 4x4 Jordan block, eigenvalue 1 (four times)
Jp = J.copy()
Jp[3, 0] = 1e-12                                  # a perturbation of size 1e-12
print("eigenvalues after a 1e-12 change:", np.round(np.linalg.eigvals(Jp), 6))
S = J + J.T                                        # a symmetric matrix of similar size
Sp = S.copy(); Sp[3, 0] += 1e-12; Sp[0, 3] += 1e-12
print("symmetric case, largest change:", np.abs(np.linalg.eigvalsh(Sp) - np.linalg.eigvalsh(S)).max())
```

A change of $10^{-12}$ moves the Jordan block's eigenvalues by $10^{-3}$, nine orders of magnitude more, while the
symmetric matrix's eigenvalues move by at most $10^{-12}$. Non-normal matrices arise in fluid stability, open quantum
systems and Markov chains; for them, eigenvalues alone can mislead, and pseudospectra are the right tool.

**Generalised problems.** Masses on springs with *different* masses give $K\mathbf v = \omega^2M\mathbf v$, with $K$ the
stiffness and $M$ the (diagonal, positive) mass matrix; finite-element methods give the same form with a non-diagonal
$M$. Do not form $M^{-1}K$, which is not symmetric. `scipy.linalg.eigh(K, M)` keeps the symmetry (internally it uses
the Cholesky factor of $M$) and returns $M$-orthonormal eigenvectors.

```python run
import numpy as np
from scipy.linalg import eigh

k = 1.0
K = k * np.array([[2.0, -1.0, 0.0], [-1.0, 2.0, -1.0], [0.0, -1.0, 2.0]])
M = np.diag([1.0, 10.0, 1.0])                      # a heavy mass in the middle
w2, V = eigh(K, M)
print("angular frequencies:", np.round(np.sqrt(w2), 4))
print("mode shapes (columns):\n", np.round(V, 3))
print("M-orthonormal:", np.allclose(V.T @ M @ V, np.eye(3)))
```

The middle mode, in which the light outer masses swing in opposition while the heavy middle mass stays still, has the
frequency $\sqrt{2}$ of a light mass between two fixed springs; the heavy mass dominates the slowest mode.

:::example Energy levels of a quantum oscillator
**Problem.** Find the lowest five energy levels of a particle in the potential $V = \tfrac12x^2$ (units with
$\hbar = m = \omega = 1$), where the exact answer is $E_n = n + \tfrac12$, by discretising the Schrödinger equation
$-\tfrac12\psi'' + V\psi = E\psi$. Measure the order of accuracy.

**Plan.** On a grid $x_j$ with spacing $h$ in $[-L, L]$ and $\psi = 0$ at the ends (fine when $L$ is several
wavelengths into the forbidden region), the three-point stencil turns the Hamiltonian into a symmetric tridiagonal
matrix with diagonal $1/h^2 + V(x_j)$ and off-diagonal $-1/(2h^2)$. `eigh_tridiagonal` with `select="i"` computes only
the lowest few eigenvalues.

**Solution.**

1. $L = 8$; $N = 100, 200, 400, 800$ interior points.
2. Compute the five lowest eigenvalues, compare with $n + \tfrac12$.
3. Check that the error falls by 4 per doubling.

```python run
import numpy as np
from scipy.linalg import eigh_tridiagonal

L = 8.0
prev = None
for N in [100, 200, 400, 800]:
    x = np.linspace(-L, L, N + 2)[1:-1]
    h = x[1] - x[0]
    E = eigh_tridiagonal(1 / h**2 + 0.5 * x**2, -0.5 / h**2 * np.ones(N - 1),
                         select="i", select_range=(0, 4))[0]
    err = np.abs(E - (np.arange(5) + 0.5)).max()
    ratio = f"  ratio {prev / err:.2f}" if prev else ""
    print(f"N = {N:3d}: E = {np.round(E, 5)}, max error {err:.1e}{ratio}")
    prev = err
```

**Check.** The energies approach $0.5, 1.5, 2.5, 3.5, 4.5$, and the error falls by 4 each time $N$ doubles: second
order, from the stencil. Higher levels are less accurate because their wavefunctions oscillate faster and are less
well resolved. The same twenty lines give the spectrum of any one-dimensional potential, where no exact formula exists.
:::

## Large sparse problems: a few eigenvalues

For a matrix with a million rows you cannot afford $O(n^3)$, nor would you want a million eigenvalues; you want the few
lowest modes. **Krylov methods** build an orthonormal basis of $\{\mathbf x, A\mathbf x, A^2\mathbf x, \dots\}$ and solve
the small projected problem: **Lanczos** for symmetric matrices (`eigsh`), **Arnoldi** for general ones (`eigs`, the
ARPACK library). They find extreme eigenvalues fast. For the *smallest* eigenvalues of a Laplacian or Hamiltonian,
which are clustered and converge slowly, use **shift-and-invert**: pass `sigma`, and the method works with
$(A - \sigma I)^{-1}$ (via a sparse LU), turning the eigenvalues nearest $\sigma$ into the largest.

:::example The tones of a square drum
**Problem.** A square membrane of side 1, fixed at its edges, vibrates with frequencies proportional to $\sqrt\lambda$,
where $-\nabla^2u = \lambda u$. Discretise on a $60 \times 60$ interior grid and find the six lowest eigenvalues with
a sparse solver. Compare with the exact values $\pi^2(m^2 + n^2)$ and find the frequency ratios.

**Plan.** Build the 2D Laplacian with Kronecker products as in lesson 6 (3600 unknowns). Call
`eigsh(A, k=6, sigma=0)`: shift-and-invert about 0 targets the smallest eigenvalues.

**Solution.**

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

n = 60
h = 1 / (n + 1)
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n))
I = sp.identity(n)
A = ((sp.kron(I, T) + sp.kron(T, I)) / h**2).tocsc()
vals = np.sort(spla.eigsh(A, k=6, sigma=0, return_eigenvectors=False))
exact = np.pi**2 * np.array([2, 5, 5, 8, 10, 10])
for v, e in zip(vals, exact):
    print(f"lambda = {v:9.4f}   exact {e:9.4f}   relative error {abs(v - e) / e:.1e}")
print("frequency ratios:", np.round(np.sqrt(vals / vals[0]), 4))
```

**Check.** The eigenvalues match $\pi^2(m^2 + n^2)$ for $(m, n) = (1,1), (1,2), (2,1), (2,2), (1,3), (3,1)$ to about
$10^{-3}$ relative error (the $O(h^2)$ discretisation error). Two pairs are **degenerate**: modes $(1,2)$ and $(2,1)$
have the same frequency by symmetry, and the solver returns an arbitrary orthonormal pair of their combinations. The
frequency ratios $1 : 1.581 : 2 : 2.236$ are not whole numbers, so the drum's overtones are not harmonic, unlike a
string's.
:::

:::warning Common mistakes
1. **`eig` on a symmetric matrix.** It may return complex numbers with tiny imaginary parts, unsorted values and
   non-orthogonal vectors. Use `eigh`.
2. **Assuming eigenvalues come sorted, or eigenvectors are rows.** `eigh` sorts ascending; `eig` does not sort at all.
   Eigenvectors are the **columns** `V[:, i]`.
3. **Comparing eigenvectors without fixing the sign (or phase).** $\mathbf v$ and $-\mathbf v$ are the same eigenvector;
   in a degenerate eigenspace any orthonormal basis is valid.
4. **Forming $M^{-1}K$ for a generalised problem.** It destroys symmetry; use `eigh(K, M)`.
5. **Computing all eigenvalues of a large sparse matrix.** Use `eigsh` with `k` small, and `sigma` for interior or
   smallest eigenvalues.
6. **Trusting eigenvalues of a non-normal matrix to full precision.** They can be ill conditioned; check by perturbing
   the matrix slightly.
:::

:::quiz Quick check
- q: "Power iteration is applied to a symmetric matrix with eigenvalues 10, 9, 2 and 1. By roughly what factor does the eigenvector error shrink per step?"
  options: ["0.1", "0.2", "0.9", "0.81"]
  answer: C
  solution: |
    1. The error in the eigenvector decays like $|\lambda_2/\lambda_1|^k$.
    2. Here $\lambda_2/\lambda_1 = 9/10 = $ **0.9**.
    3. 0.81 is the rate for the Rayleigh-quotient eigenvalue estimate (the square), not the eigenvector; 0.1 and 0.2 use the wrong eigenvalues.
- q: "Inverse iteration with shift $\\sigma = 8.8$ on the same matrix converges to which eigenvalue, and with what ratio per step?"
  options: ["10, ratio 0.2/1.2", "9, ratio 0.2/1.2", "9, ratio 0.9", "1, ratio 1/2"]
  answer: B
  solution: |
    1. Inverse iteration finds the eigenvalue closest to the shift: $|9 - 8.8| = 0.2$ is smallest, so 9.
    2. The ratio is (distance to closest)/(distance to next closest) $= 0.2/|10 - 8.8| = 0.2/1.2 \approx 0.17$: **B**.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "Every step of the QR algorithm produces a matrix similar to $A$."
    - "A symmetric perturbation of size $10^{-10}$ can move an eigenvalue of a symmetric matrix by at most about $10^{-10}$."
    - "Computing eigenvalues as roots of the characteristic polynomial is the standard library method."
    - "Shift-and-invert makes the eigenvalues nearest the shift the easiest for a Krylov method to find."
  answer: [A, B, D]
  solution: |
    1. A: $A_{k+1} = Q_k^\top A_kQ_k$, an orthogonal similarity.
    2. B: Weyl's theorem bounds the change by $\lVert E\rVert_2$.
    3. C is false: the characteristic polynomial is unstable; libraries do the opposite and compute polynomial roots as eigenvalues.
    4. D: $(A - \sigma I)^{-1}$ maps the eigenvalues nearest $\sigma$ to the largest in magnitude, which Lanczos and Arnoldi find first.
:::

## Exercises

:::exercise [easy] The Rayleigh quotient
Write `rayleigh(A, x)` returning $\mathbf x^\top A\mathbf x / \mathbf x^\top\mathbf x$.

```python starter
import numpy as np

def rayleigh(A, x):
    # your code here
    pass
```

```python tests
import numpy as np
A = np.array([[2.0, 1.0], [1.0, 2.0]])
assert np.isclose(rayleigh(A, np.array([1.0, 1.0])), 3.0), "exact for an eigenvector"
assert np.isclose(rayleigh(A, np.array([5.0, 5.0])), 3.0), "independent of scaling"
r = rayleigh(A, np.array([1.0, 0.9]))
assert 2.99 < r < 3.0, "close to an eigenvector, the error is quadratic and from below for the top eigenvalue"
```

:::solution
```python
import numpy as np

def rayleigh(A, x):
    x = np.asarray(x, dtype=float)
    return (x @ (A @ x)) / (x @ x)
```
Dividing by $\mathbf x^\top\mathbf x$ makes the quotient independent of the length of $\mathbf x$. The vector
$(1, 0.9)$ is about 3° from the eigenvector $(1, 1)$, an error of about 0.05, but the quotient $2.9945$ is off by
only $0.006$: the quadratic accuracy of the Rayleigh quotient. For the largest eigenvalue it always approaches from
below, because $\rho(\mathbf x) \le \lambda_{\max}$ for every $\mathbf x$.
:::
:::

:::exercise [easy] Power iteration
Write `power_iteration(A, iters=500, seed=0)` that starts from a random vector, applies `A` and normalises `iters`
times, and returns `(lam, v)` with `lam` the Rayleigh quotient and `v` a unit vector.

```python starter
import numpy as np

def power_iteration(A, iters=500, seed=0):
    # your code here
    pass
```

```python tests
import numpy as np
A = np.diag([1.0, 3.0, -7.0, 2.0])
lam, v = power_iteration(A)
assert np.isclose(lam, -7.0), "finds the eigenvalue of largest magnitude, even if negative"
assert np.isclose(abs(v[2]), 1.0) and np.isclose(np.linalg.norm(v), 1.0)
N = 10
K = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
lam, v = power_iteration(K, iters=400)
assert abs(lam - np.linalg.eigvalsh(K)[-1]) < 1e-10
```

:::solution
```python
import numpy as np

def power_iteration(A, iters=500, seed=0):
    rng = np.random.default_rng(seed)
    v = rng.standard_normal(A.shape[0])
    v /= np.linalg.norm(v)
    for _ in range(iters):
        v = A @ v
        v /= np.linalg.norm(v)
    return v @ (A @ v), v
```
A random start almost surely has a component along the dominant eigenvector. Normalising each step prevents
overflow or underflow of $\lambda_1^k$. With a negative dominant eigenvalue the vector flips sign each step, which is
why we report the Rayleigh quotient rather than a ratio of norms.
:::
:::

:::exercise [medium] Inverse iteration with a shift
Write `inverse_iteration(A, sigma, tol=1e-12, maxiter=200)` that returns `(lam, v)` for the eigenvalue of the
symmetric matrix `A` closest to `sigma`. Factorise $A - \sigma I$ once, and stop when the Rayleigh quotient changes by
less than `tol`.

```python starter
import numpy as np
from scipy.linalg import lu_factor, lu_solve

def inverse_iteration(A, sigma, tol=1e-12, maxiter=200):
    # your code here
    pass
```

```python tests
import numpy as np
N = 20
K = 2 * np.eye(N) - np.eye(N, k=1) - np.eye(N, k=-1)
exact = np.linalg.eigvalsh(K)
for sigma in [0.0, 1.05, 2.2, 3.9]:
    lam, v = inverse_iteration(K, sigma)
    target = exact[np.argmin(abs(exact - sigma))]
    assert abs(lam - target) < 1e-10, f"sigma = {sigma}: got {lam}, expected {target}"
    assert np.allclose(K @ v, lam * v, atol=1e-6)
```

:::hint
`lu = lu_factor(A - sigma * np.eye(n))` before the loop; inside, `v = lu_solve(lu, v)`, normalise, compute the
Rayleigh quotient, and compare with the previous one.
:::

:::solution
```python
import numpy as np
from scipy.linalg import lu_factor, lu_solve

def inverse_iteration(A, sigma, tol=1e-12, maxiter=200):
    n = A.shape[0]
    lu = lu_factor(A - sigma * np.eye(n))
    v = np.ones(n) + 0.1 * np.arange(n)          # any start with components in all directions
    v /= np.linalg.norm(v)
    lam_old = np.inf
    for _ in range(maxiter):
        v = lu_solve(lu, v)
        v /= np.linalg.norm(v)
        lam = v @ (A @ v)
        if abs(lam - lam_old) < tol:
            return lam, v
        lam_old = lam
    return lam, v
```
Power iteration on $(A - \sigma I)^{-1}$ amplifies the eigenvector whose eigenvalue is nearest $\sigma$. The convergence
ratio is the ratio of the two smallest distances $|\lambda - \sigma|$, so a good shift gives a few-step convergence. The
start vector avoids being exactly orthogonal to the target (a constant vector would be orthogonal to the antisymmetric
modes of the chain).
:::
:::

:::exercise [medium] The unshifted QR algorithm
Write `qr_eigenvalues(A, iters=500)` that runs `iters` steps of $A \leftarrow RQ$ and returns the diagonal sorted in
increasing order.

```python starter
import numpy as np

def qr_eigenvalues(A, iters=500):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
M = rng.standard_normal((6, 6))
S = M + M.T
assert np.allclose(qr_eigenvalues(S, 2000), np.linalg.eigvalsh(S), atol=1e-8)
A = np.array([[4.0, 1.0], [2.0, 3.0]])               # non-symmetric, eigenvalues 2 and 5
assert np.allclose(qr_eigenvalues(A), [2.0, 5.0])
```

:::solution
```python
import numpy as np

def qr_eigenvalues(A, iters=500):
    Ak = np.array(A, dtype=float)
    for _ in range(iters):
        Q, R = np.linalg.qr(Ak)
        Ak = R @ Q
    return np.sort(np.diag(Ak))
```
Each step is an orthogonal similarity, so the eigenvalues never change, while the subdiagonal entries decay like
$|\lambda_{i+1}/\lambda_i|^k$. For real eigenvalues of distinct magnitude the matrix tends to triangular form. Without
shifts the convergence can be slow (the random symmetric matrix may need a couple of thousand steps if two eigenvalues
are close in magnitude), which is why production codes shift and deflate. For complex eigenvalue pairs the unshifted
real algorithm leaves $2 \times 2$ blocks on the diagonal.
:::
:::

:::exercise [hard] Rayleigh quotient iteration
Write `rqi(A, x0, tol=1e-13, maxiter=20)` for symmetric `A`: at each step solve $(A - \rho_kI)\mathbf y = \mathbf x_k$
with $\rho_k$ the current Rayleigh quotient, normalise, and update $\rho$. Stop when
$\lVert A\mathbf x - \rho\mathbf x\rVert < \text{tol}$. Return `(rho, x, iterations)`.

```python starter
import numpy as np

def rqi(A, x0, tol=1e-13, maxiter=20):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(8)
M = rng.standard_normal((50, 50))
S = (M + M.T) / 2
w, V = np.linalg.eigh(S)
x0 = V[:, 10] + 0.02 * rng.standard_normal(50)     # a rough guess at eigenvector 10
rho, x, its = rqi(S, x0)
assert abs(rho - w[10]) < 1e-10, f"converged to {rho}, expected {w[10]}"
assert its <= 6, f"cubic convergence should need only a few steps, used {its}"
assert np.linalg.norm(S @ x - rho * x) < 1e-12
```

:::hint
Use `np.linalg.solve(A - rho * np.eye(n), x)`. When $\rho$ is extremely close to an eigenvalue the matrix is nearly
singular and the solution is huge, but its *direction* is excellent; normalising takes care of the size. Check
convergence before solving, so that you do not solve with an exactly singular matrix.
:::

:::solution
```python
import numpy as np

def rqi(A, x0, tol=1e-13, maxiter=20):
    n = A.shape[0]
    x = np.asarray(x0, dtype=float)
    x = x / np.linalg.norm(x)
    rho = x @ (A @ x)
    for k in range(1, maxiter + 1):
        y = np.linalg.solve(A - rho * np.eye(n), x)
        x = y / np.linalg.norm(y)
        rho = x @ (A @ x)
        if np.linalg.norm(A @ x - rho * x) < tol:
            return rho, x, k
    return rho, x, maxiter
```
The shift is always the best current eigenvalue estimate. If the eigenvector error is $\delta$, the Rayleigh quotient
error is $O(\delta^2)$ (symmetry), and one inverse-iteration step with that shift multiplies $\delta$ by about
$O(\delta^2)/\text{gap}$, so the new error is $O(\delta^3)$: digits triple. Typically three or four steps take a rough
guess to machine precision. The price is a fresh $O(n^3)$ solve per step and no control over *which* eigenvalue you
converge to if the start is poor.
:::
:::

:::exercise [hard] The quartic oscillator
No formula gives the energies of $H = -\tfrac12\frac{d^2}{dx^2} + x^4$. Write `quartic_ground(L, N)` that returns the
lowest eigenvalue of the finite-difference Hamiltonian on $N$ interior points in $[-L, L]$ (as in the worked example),
and `quartic_extrapolated(L, N)` that combines `quartic_ground(L, N)` and `quartic_ground(L, 2N)` by Richardson
extrapolation for an $O(h^2)$ method. (The accurate value is $E_0 = 0.667986259155777\ldots$)

```python starter
import numpy as np
from scipy.linalg import eigh_tridiagonal

def quartic_ground(L, N):
    # your code here
    pass

def quartic_extrapolated(L, N):
    # your code here
    pass
```

```python tests
E0 = 0.667986259155777
assert abs(quartic_ground(6.0, 2000) - E0) < 1e-5, "plain finite differences: about 5 digits"
assert abs(quartic_extrapolated(6.0, 1000) - E0) < 1e-7, "Richardson: about 8 digits"
e1 = abs(quartic_ground(6.0, 500) - E0)
e2 = abs(quartic_ground(6.0, 1000) - E0)
assert 3.6 < e1 / e2 < 4.4, "second order"
```

:::hint
Careful with the grid: with $N$ interior points, $h = 2L/(N + 1)$, so doubling $N$ does not exactly halve $h$. Either
use the actual ratio of step sizes $r = h_1/h_2$ in the extrapolation, $E \approx (r^2E_2 - E_1)/(r^2 - 1)$, or accept the
small mismatch.
:::

:::solution
```python
import numpy as np
from scipy.linalg import eigh_tridiagonal

def _h(L, N):
    return 2 * L / (N + 1)

def quartic_ground(L, N):
    x = np.linspace(-L, L, N + 2)[1:-1]
    h = x[1] - x[0]
    d = 1 / h**2 + x**4
    e = -0.5 / h**2 * np.ones(N - 1)
    return eigh_tridiagonal(d, e, select="i", select_range=(0, 0))[0][0]

def quartic_extrapolated(L, N):
    E1, E2 = quartic_ground(L, N), quartic_ground(L, 2 * N)
    r2 = (_h(L, N) / _h(L, 2 * N))**2
    return (r2 * E2 - E1) / (r2 - 1)
```
The three-point stencil makes an error of $\tfrac{h^2}{12}\psi''''$ in the kinetic energy, so the eigenvalue error is
$Ch^2 + O(h^4)$ and Richardson extrapolation removes the leading term (lesson 1). With $L = 6$ the wavefunction, which
decays like $e^{-|x|^3/3}$, is utterly negligible at the walls, so the box itself adds no error. Extrapolating from
$N = 1000$ and $2000$ beats the plain result with $N = 2000$ by about a factor of a thousand.
:::
:::

:::summary
- Eigenvalues are never found from the characteristic polynomial; every algorithm is iterative. Use `eigh` for symmetric/Hermitian matrices, `eig` for general ones, `eigh(K, M)` for generalised problems, and `eigsh`/`eigs` for a few eigenvalues of large sparse matrices.
- **Power iteration** converges linearly with ratio $|\lambda_2/\lambda_1|$; the **Rayleigh quotient** gives the eigenvalue with squared (twice as many digits) accuracy for symmetric matrices.
- **Inverse iteration** with a shift $\sigma$ finds the eigenvalue nearest $\sigma$ using one factorisation; **Rayleigh quotient iteration** updates the shift and converges cubically.
- The **QR algorithm** ($A_k = Q_kR_k$, $A_{k+1} = R_kQ_k$) preserves eigenvalues and converges to triangular form; with Hessenberg reduction, shifts and deflation it costs $O(n^3)$ in total.
- Symmetric eigenvalues are perfectly conditioned (Weyl); non-symmetric ones can be extremely sensitive (Bauer–Fike, Jordan blocks).
- Discretised Schrödinger, membrane and vibration problems become large sparse eigenproblems: solve them with shift-and-invert Lanczos, and check the $O(h^2)$ discretisation error by refinement.
:::
