---
title: "Finite differences"
minutes: 105
objectives:
  - "Derive finite-difference stencils of any order from Taylor series and compute their weights automatically"
  - "Discretise elliptic problems with variable coefficients and Dirichlet or Neumann boundaries as sparse linear systems"
  - "Verify a PDE code with the method of manufactured solutions and a measured order of convergence"
  - "Analyse the stability of time-stepping schemes for the heat equation and choose between explicit and implicit methods"
  - "Solve the discrete Poisson equation in $O(n \\log n)$ with fast sine and Fourier transforms"
---

A silicon wafer is annealed at 1000 degrees Celsius for thirty seconds to drive boron atoms a few tens of nanometres
into the crystal. The dopant profile obeys the diffusion equation $\partial_t c = \nabla\cdot(D\nabla c)$, and the
engineer needs to know how deep the junction ends up, to within a nanometre. A finite-difference code answers in a
fraction of a second, but only if three things are right: the stencil approximates the derivatives to the
accuracy you think it does, the time step does not secretly make the scheme explode, and the code you wrote
actually solves the equation you meant. This lesson builds the tools for all three, from Taylor series to fast
transform solvers, and the habit of **verification** that separates a simulation from a guess.

Finite differences are the oldest and still the most widely used way to turn a partial differential equation
(PDE) into linear algebra. They shine on regular grids, which covers a surprising amount of science: plane-wave
and real-space electronic structure, micromagnetics, phase-field models of microstructure, seismic imaging,
weather and climate models, and many device simulators. Lessons 1 and 2 gave you the sparse matrices and solvers;
now you will produce the matrices.

## Stencils from Taylor series

Expand a smooth function about $x$:

$$
u(x \pm h) = u \pm h u' + \tfrac{h^2}{2}u'' \pm \tfrac{h^3}{6}u''' + \tfrac{h^4}{24}u'''' + O(h^5).
$$

Adding the two expansions cancels the odd terms and gives the **central second difference**

$$
\frac{u(x+h) - 2u(x) + u(x-h)}{h^2} = u''(x) + \frac{h^2}{12}u''''(x) + O(h^4).
$$

The difference between the stencil and the derivative, here $\tfrac{h^2}{12}u''''$, is the **truncation error**.
A stencil whose truncation error is $O(h^p)$ is **$p$-th order accurate**: halving $h$ divides the error by $2^p$.

The same idea works for any derivative and any set of points. Choose offsets $s_0, \dots, s_{m}$ (in units of $h$)
and ask for weights $w_j$ such that $\sum_j w_j u(x + s_j h) = h^d u^{(d)}(x) + O(h^{m+1})$. Matching Taylor
coefficients of $u, u', \dots, u^{(m)}$ gives a small linear system with a Vandermonde-type matrix: row $p$ of the
system says $\sum_j w_j s_j^p / p! = \delta_{pd}$. (For many points this system is ill-conditioned, and Fornberg's
recursive algorithm computes the same weights stably; for a handful of points the direct solve is fine.)

```python run
import numpy as np
from math import factorial

def fd_weights(offsets, d):
    """Weights w with sum_j w_j u(x + s_j h) ~ h^d u^(d)(x)."""
    s = np.asarray(offsets, dtype=float)
    m = len(s)
    V = np.array([s**p / factorial(p) for p in range(m)])
    rhs = np.zeros(m); rhs[d] = 1.0
    return np.linalg.solve(V, rhs)

print("2nd derivative, 3 points :", fd_weights([-1, 0, 1], 2))
print("2nd derivative, 5 points :", np.round(fd_weights([-2, -1, 0, 1, 2], 2), 6))
print("1st derivative, one-sided:", fd_weights([0, 1, 2], 1))

# Measure the order: error of u'' for u = sin at x = 0.7
x0 = 0.7
for offsets in ([-1, 0, 1], [-2, -1, 0, 1, 2]):
    w = fd_weights(offsets, 2)
    errs = []
    for h in [0.1, 0.05, 0.025]:
        approx = sum(wj * np.sin(x0 + sj * h) for wj, sj in zip(w, offsets)) / h**2
        errs.append(abs(approx - (-np.sin(x0))))
    orders = [np.log2(errs[i] / errs[i + 1]) for i in range(2)]
    print(f"{len(offsets)}-point stencil: errors {['%.2e' % e for e in errs]}, observed orders {np.round(orders, 2)}")
```

The three-point stencil shows order 2 and the five-point stencil order 4, exactly as the Taylor analysis predicts.
The one-sided first-derivative stencil $(-\tfrac32, 2, -\tfrac12)$ is what you use at a boundary where no points
exist on one side.

:::note Higher order is not free
A fourth-order stencil needs wider halos (two ghost layers instead of one, which matters for parallel codes in
lesson 6), more work per point, special treatment near boundaries, and smooth solutions. Near a material interface
or a shock the solution is not smooth, the Taylor argument fails, and every scheme drops to first order or worse.
:::

## Boundary-value problems on grids

Take the steady-state version of the anneal problem, or the electrostatics of a device: the variable-coefficient
**elliptic** equation

$$
-\nabla\cdot\big(k(\mathbf x)\nabla u\big) = f \quad\text{in } \Omega, \qquad u = g \text{ on } \partial\Omega .
$$

Writing it out as $-k\nabla^2 u - \nabla k\cdot\nabla u$ and differencing each term is a mistake: it is not
conservative, and at a jump in $k$ it gives wrong fluxes. Instead, difference the **flux** $k\,\partial_x u$ at the
cell faces halfway between grid points, then difference the flux:

$$
-\frac{1}{h}\left[k_{i+\frac12}\frac{u_{i+1} - u_i}{h} - k_{i-\frac12}\frac{u_i - u_{i-1}}{h}\right] = f_i .
$$

This **conservative** (or **flux-form**) scheme guarantees that what flows out of one cell flows into its
neighbour, so heat, charge and mass are conserved exactly by the discrete equations, and the matrix is symmetric
positive definite. In 2D you add the same expression in $y$, giving a five-point stencil whose coefficients vary
from point to point. Lesson 2's composite example used this scheme with face values from the harmonic mean of the
two cells, which is the right average for conductivities in series.

**Boundary conditions.**

- **Dirichlet** ($u = g$ given): the boundary values are known, so move them to the right-hand side.
- **Neumann** ($\partial u/\partial n = q$ given, e.g. a prescribed heat flux or an insulated wall with $q = 0$): add
  a **ghost point** outside the domain, use the central difference $(u_{1} - u_{-1})/(2h) = q$ to eliminate it, and keep
  the boundary point as an unknown. This keeps second-order accuracy, whereas the tempting one-sided $(u_1 - u_0)/h = q$
  drops the whole solution to first order. One exercise below asks you to see this happen.
- **Periodic**: wrap the stencil around, as in the tight-binding matrix of lesson 1.

Why should the discrete solution converge to the true one? The **Lax equivalence theorem** (for linear problems)
says: **consistency** (truncation error $\to 0$) plus **stability** (the inverse of the discrete operator stays
bounded as $h \to 0$) is equivalent to **convergence**. For the flux-form Laplacian both hold, and the error in the
solution has the same order as the truncation error, $O(h^2)$.

## Verification: the method of manufactured solutions

How do you know your code solves the PDE, rather than a slightly different one? Comparing with an exact solution
would be ideal, but realistic problems (variable coefficients, odd geometries) have none. The **method of
manufactured solutions** (MMS) turns this around: *choose* a smooth $u_{\text{exact}}$, plug it into the PDE to
compute the $f$ (and boundary data) that make it a solution, run your code with that $f$, and measure the error on
a sequence of grids. If the error falls like $h^p$ with the $p$ you expect, every term of the discretisation is
being exercised correctly. A missing factor of 2 on one term, a wrong sign on a boundary or an off-by-one in the
indexing shows up immediately as order 0 or 1.

:::definition Verification and validation
**Verification** asks "are we solving the equations right?": is the code a correct, converged discretisation of
the mathematical model? It is a mathematical activity: convergence studies, MMS, comparison with exact solutions,
and checks of conservation and symmetry. **Validation** asks "are we solving the right equations?": does the model
describe reality to the accuracy needed? It needs experiments, with error bars on both sides. Verification must
come first: comparing an unverified code with experiment can make a bug look like physics.
:::

:::example Verifying a variable-coefficient Poisson solver
**Problem.** Write a solver for $-\nabla\cdot(k\nabla u) = f$ on the unit square with $u = 0$ on the boundary, for
$k(x, y) = 1 + \tfrac12\sin(2\pi x y)$, and verify that it is second-order accurate.

**Plan.** Manufacture $u = \sin(\pi x)\sin(\pi y)\,e^{x}$, which is zero on the boundary. Compute
$f = -\nabla\cdot(k\nabla u)$ exactly with SymPy and turn it into a NumPy function. Assemble the flux-form
five-point matrix with $k$ evaluated at face midpoints, solve, and measure the maximum error on grids with
$N = 16, 32, 64, 128$ interior points per direction.

**Solution.**

1. SymPy computes $f$ symbolically and `lambdify` makes it vectorised.
2. The matrix is assembled from triplets: each interior point gets the four face coefficients on its diagonal, and
   an off-diagonal entry for each neighbour that is not on the boundary.
3. The observed order between consecutive grids is $\log_2(e_{2h}/e_h)$.

```python run
import numpy as np
import sympy as s
import scipy.sparse as sp
import scipy.sparse.linalg as spla

X, Y = s.symbols("x y")
k_sym = 1 + s.sin(2 * s.pi * X * Y) / 2
u_sym = s.sin(s.pi * X) * s.sin(s.pi * Y) * s.exp(X)
f_sym = -(s.diff(k_sym * s.diff(u_sym, X), X) + s.diff(k_sym * s.diff(u_sym, Y), Y))
k_f, u_f, f_f = (s.lambdify((X, Y), e, "numpy") for e in (k_sym, u_sym, f_sym))

def solve_poisson(N, k, f):
    h = 1.0 / (N + 1)
    xs = np.arange(1, N + 1) * h
    x, y = np.meshgrid(xs, xs, indexing="ij")
    idx = np.arange(N * N).reshape(N, N)
    kE, kW = k(x + h / 2, y), k(x - h / 2, y)
    kN, kS = k(x, y + h / 2), k(x, y - h / 2)
    rows, cols, vals = [idx.ravel()], [idx.ravel()], [((kE + kW + kN + kS) / h**2).ravel()]
    for kf, di, dj in [(kE, 1, 0), (kW, -1, 0), (kN, 0, 1), (kS, 0, -1)]:
        I, J = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
        ok = (I + di >= 0) & (I + di < N) & (J + dj >= 0) & (J + dj < N)
        rows.append(idx[ok]); cols.append(idx[(I + di)[ok], (J + dj)[ok]]); vals.append(-kf[ok] / h**2)
    A = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                      shape=(N * N, N * N)).tocsc()
    return x, y, spla.spsolve(A, f(x, y).ravel()).reshape(N, N)

prev = None
for N in [15, 31, 63, 127]:                       # h = 1/16, 1/32, ...: each grid halves h exactly
    x, y, u = solve_poisson(N, k_f, f_f)
    h = 1 / (N + 1)
    err = np.abs(u - u_f(x, y)).max()
    order = "" if prev is None else f"  observed order {np.log(prev[1] / err) / np.log(prev[0] / h):.3f}"
    print(f"N = {N:4d}  h = 1/{N + 1:<4d} max error = {err:.3e}{order}")
    prev = (h, err)
```

**Check.** The observed orders are 2.005, 1.998 and 2.000: the code is a verified second-order discretisation. Now break it
on purpose (evaluate $k$ at the grid points instead of the faces, or drop the $k_N$ term) and rerun: the order
collapses or the error stops falling. That is what MMS is for.
:::

Two details of the study matter. The grids use $N = 2^m - 1$ interior points so that $h$ halves exactly, and the
order is computed as $\log(e_1/e_2)/\log(h_1/h_2)$, which is correct for any refinement ratio. And the observed
order only reaches its asymptotic value once the grids are fine enough for the leading $h^2$ term to dominate (on
coarse grids, or with less smooth data, you see values that drift towards 2), so always show the trend over three
or more grids rather than a single pair.

## Time-dependent problems: stability and stiffness

The diffusion of dopants, $\partial_t u = D\,\partial_{xx}u$, becomes a system of ODEs once space is discretised:
$\dot{\mathbf u} = -D A\mathbf u$, with $A$ the second-difference matrix. This is the **method of lines**, and every
ODE integrator from sci-300 lesson 5 now applies. The catch is that $A$ has eigenvalues from about $\pi^2$ up to
$4/h^2$: the system is **stiff**, and it gets stiffer as the grid is refined.

**Forward Euler** (explicit, also called FTCS for forward-time centred-space) gives
$u_i^{n+1} = u_i^n + r\,(u_{i+1}^n - 2u_i^n + u_{i-1}^n)$ with $r = D\,\Delta t/h^2$. **Von Neumann analysis** inserts a
Fourier mode $u_j^n = G^n e^{i\theta j}$ and finds the **amplification factor**

$$
G(\theta) = 1 - 4r\sin^2(\theta/2).
$$

Stability needs $|G| \le 1$ for every $\theta$, i.e. $r \le \tfrac12$, so $\Delta t \le h^2/(2D)$. Halve the grid
spacing and you must take four times as many steps. **Backward Euler** gives $G = 1/(1 + 4r\sin^2(\theta/2))$ and
**Crank-Nicolson** (the trapezoidal rule) gives $G = (1 - 2r\sin^2)/(1 + 2r\sin^2)$: both satisfy $|G| \le 1$ for
every $r$, so they are **unconditionally stable**. Each step needs a sparse solve, but the matrix is the same every
step, so you factorise once and reuse the factors.

:::example Explicit versus implicit for a diffusion anneal
**Problem.** Solve $u_t = u_{xx}$ on $(0, 1)$ with $u = 0$ at both ends and
$u(x, 0) = \sin(\pi x) + \tfrac12\sin(7\pi x)$ up to $t = 0.05$. The exact solution is
$e^{-\pi^2 t}\sin(\pi x) + \tfrac12 e^{-49\pi^2 t}\sin(7\pi x)$. Compare forward Euler at $r = 0.45$ and $r = 0.55$
with Crank-Nicolson at $r = 25$.

**Plan.** Use $N = 99$ interior points ($h = 0.01$). Forward Euler is a loop of sparse products; Crank-Nicolson
solves $(I + \tfrac{r}{2}T)\mathbf u^{n+1} = (I - \tfrac{r}{2}T)\mathbf u^n$, where $T$ is the second-difference matrix
without the $1/h^2$, using one `splu` factorisation.

**Solution.**

1. Build $T = \text{tridiag}(-1, 2, -1)$.
2. For each method choose $\Delta t = r h^2$ and the number of steps to reach $t = 0.05$ (adjusting $\Delta t$
   slightly so it divides exactly).
3. Compare with the exact solution at the end.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

N = 99
h = 1 / (N + 1)
x = np.arange(1, N + 1) * h
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N), format="csc")
I = sp.identity(N, format="csc")
u0 = np.sin(np.pi * x) + 0.5 * np.sin(7 * np.pi * x)
t_end = 0.05
exact = np.exp(-np.pi**2 * t_end) * np.sin(np.pi * x) + 0.5 * np.exp(-49 * np.pi**2 * t_end) * np.sin(7 * np.pi * x)

def run(method, r_target):
    steps = int(np.ceil(t_end / (r_target * h**2)))
    dt = t_end / steps
    r = dt / h**2
    u = u0.copy()
    if method == "FE":
        for _ in range(steps):
            u = u - r * (T @ u)
    else:
        lu = spla.splu((I + 0.5 * r * T).tocsc())
        B = (I - 0.5 * r * T).tocsr()
        for _ in range(steps):
            u = lu.solve(B @ u)
    return steps, r, np.abs(u - exact).max()

for method, r in [("FE", 0.45), ("FE", 0.55), ("CN", 25.0)]:
    steps, r_used, err = run(method, r)
    print(f"{method}  r = {r_used:6.3f}  steps = {steps:5d}  max error = {err:.2e}")
```

**Check.** Forward Euler at $r = 0.45$ is accurate; at $r = 0.55$ the highest-frequency mode (amplification
factor about $1 - 4 \times 0.55 = -1.2$) grows from rounding level, by a factor 1.2 per step, until after 900 steps
the "solution" is around $10^{54}$. Crank-Nicolson with a time step 55 times larger is even more accurate here
(the error is about $10^{-5}$) and needs 55 times fewer steps, each one a cheap tridiagonal solve.
:::

Two caveats keep implicit methods honest. Crank-Nicolson is stable but not **L-stable**: for very large $r$ its
$G \to -1$ for the stiffest modes, so sharp initial data (a step-function dopant profile) leaves slowly decaying
grid-scale oscillations. Backward Euler, or two backward-Euler start-up steps followed by Crank-Nicolson, cures
that. And for advection-dominated problems the trouble is different: the time-step limit is the **CFL condition**
$|v|\Delta t/h \le 1$ (Courant, Friedrichs and Lewy, 1928), and central differences for $v\,\partial_x u$ oscillate when
the cell **Péclet number** $|v|h/(2D)$ exceeds 1, which is why convection codes use **upwind** differences.

## Fast transform solvers for the Poisson equation

For the constant-coefficient Laplacian on a rectangle there is something much better than any iterative method.
In sci-300 lesson 8 you solved periodic PDEs spectrally with the FFT. The same trick applies to the
**finite-difference** matrix itself: with Dirichlet boundaries its eigenvectors are discrete sine modes
$\sin(j k \pi h)$, with eigenvalues $\lambda_k = \tfrac{4}{h^2}\sin^2(k\pi h/2)$ in each direction. The **discrete
sine transform** (DST-I) changes basis to those modes in $O(n \log n)$ operations, so

1. transform $f$ with a 2D or 3D DST,
2. divide each coefficient by $\lambda_j + \lambda_k$ (+ $\lambda_l$ in 3D),
3. transform back,

solves the discrete Poisson equation *exactly* (to rounding) with no iteration at all. With periodic boundaries the
FFT plays the same role, and with Neumann boundaries the discrete cosine transform. These **fast Poisson
solvers** compute the Hartree potential in real-space and plane-wave electronic-structure codes, the pressure in
many fluid solvers, and the long-range part of the Ewald sums of lesson 6; they are also excellent preconditioners
for variable-coefficient problems whose coefficients do not vary too wildly.

```python run
import time
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.fft import dstn, idstn

N = 255
h = 1 / (N + 1)
xs = np.arange(1, N + 1) * h
x, y = np.meshgrid(xs, xs, indexing="ij")
f = np.exp(-200 * ((x - 0.3)**2 + (y - 0.6)**2)) - np.exp(-200 * ((x - 0.7)**2 + (y - 0.4)**2))  # two charges

t = time.perf_counter()
lam = 4 / h**2 * np.sin(np.arange(1, N + 1) * np.pi * h / 2) ** 2
u_fast = idstn(dstn(f, type=1) / (lam[:, None] + lam[None, :]), type=1)
t_fast = time.perf_counter() - t

T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N)) / h**2
A = (sp.kron(sp.identity(N), T) + sp.kron(T, sp.identity(N))).tocsc()
t = time.perf_counter()
u_direct = spla.spsolve(A, f.ravel()).reshape(N, N)
t_direct = time.perf_counter() - t

print(f"DST solver   : {t_fast * 1e3:7.1f} ms")
print(f"sparse direct: {t_direct * 1e3:7.1f} ms")
print(f"max difference: {np.abs(u_fast - u_direct).max():.2e} (solution size {np.abs(u_direct).max():.2e})")
print(f"residual of DST solution: {np.abs(A @ u_fast.ravel() - f.ravel()).max():.2e}")
```

The DST solution satisfies the very same linear system to rounding error, and it is one to two orders of
magnitude faster than the sparse direct solver even at this size; in 3D the gap is far larger. On a cluster, the
transform needs global data movement (all-to-all transposes), which lesson 6 discusses.

:::warning Common mistakes
1. **Non-conservative differencing of $\nabla\cdot(k\nabla u)$.** Expanding into $k\nabla^2 u + \nabla k\cdot\nabla u$
   breaks symmetry and conservation and fails at material interfaces. Difference fluxes at faces.
2. **Arithmetic means of $k$ across an interface.** For layers in series the effective conductivity is the
   harmonic mean; the arithmetic mean overestimates the flux, badly for high contrast.
3. **First-order boundary conditions.** A one-sided Neumann condition silently makes the whole solution
   first-order. MMS catches it; eyeballing a plot does not.
4. **Explicit time steps above the stability limit.** The blow-up may start from rounding error and take hundreds of
   steps to appear, so a short test run looks fine. Compute $r = D\Delta t/h^2$ (or the CFL number) and check it in
   the code.
5. **Testing only with a solution that the scheme reproduces exactly.** A quadratic $u$ has zero truncation error
   for the second difference, so it hides bugs in the order. Manufacture solutions with all derivatives non-zero
   (sines, exponentials).
6. **Over-resolving in time, under-resolving in space (or the reverse).** The total error is roughly
   $C_1 h^2 + C_2 \Delta t^q$; balance the two terms instead of driving one to zero.
:::

:::quiz Quick check
- q: "The error of a scheme is 3.2e-4 on a grid with $h$ and 2.0e-5 on a grid with $h/4$. What is the observed order?"
  options: ["1", "2", "3", "4"]
  answer: B
  solution: |
    1. The error ratio is $3.2 \times 10^{-4} / 2.0 \times 10^{-5} = 16$.
    2. The spacing ratio is 4, so the order is $\log 16 / \log 4 = 2$: **B**.
    3. Order 4 would need a ratio of 256; order 1 a ratio of 4.
- q: "Forward Euler for $u_t = D u_{xx}$ is stable for $r = D\\Delta t/h^2 \\le 1/2$. If you halve $h$, how must $\\Delta t$ change to stay stable?"
  options: ["Halve it", "Keep it the same", "Divide it by 4", "Double it"]
  answer: C
  solution: |
    1. The limit is $\Delta t \le h^2/(2D)$.
    2. Halving $h$ divides $h^2$ by 4, so the allowed $\Delta t$ is divided by 4: **C**.
    3. This quadratic restriction is why diffusion problems on fine grids use implicit methods.
- q: "Which statements about the method of manufactured solutions are true? Select all that apply."
  type: multi
  options: ["It verifies the code, not the physical model", "The manufactured solution must satisfy the physical boundary conditions of the real problem", "A quadratic $u$ is a poor choice for testing a second-order Laplacian", "It needs the source term to be computed from the chosen solution"]
  answer: [A, C, D]
  solution: |
    1. A: MMS checks that the discretisation converges at the right rate to the model's solution; validation against experiment is separate.
    2. B is false: you are free to choose any smooth solution and supply whatever boundary data and source it implies.
    3. C: the second difference is exact for quadratics, so the error would be zero on every grid and reveal nothing about the order.
    4. D: the source (and boundary data) come from plugging the chosen solution into the PDE.
- q: "Why can the DST solver solve the discrete Poisson equation on a rectangle exactly?"
  options: ["Because it uses a finer grid", "Because the discrete sine modes are exact eigenvectors of the finite-difference Laplacian with Dirichlet boundaries", "Because it iterates to convergence", "Because the FFT is exact in floating point"]
  answer: B
  solution: |
    1. In the sine basis the discrete operator is diagonal, with known eigenvalues.
    2. Transforming, dividing by the eigenvalues and transforming back is an exact solve: **B**.
    3. A and C are false; D is false (the FFT has rounding error, which is why the result is exact only to rounding).
:::

## Exercises

:::exercise [easy] The discrete Laplacian of an array
Write `laplacian_1d(u, h)` that returns the central second difference $(u_{i+1} - 2u_i + u_{i-1})/h^2$ at the interior
points of the array `u` (the result has two entries fewer than `u`). Use array slicing, no loops.

```python starter
import numpy as np

def laplacian_1d(u, h):
    # your code here
    pass
```

```python tests
import numpy as np
x = np.linspace(0, 1, 11)
assert np.allclose(laplacian_1d(x**2, 0.1), 2.0), "second derivative of x^2 is 2 (exactly, for this stencil)"
assert laplacian_1d(x, 0.1).shape == (9,)
h = 1e-3
x = np.arange(0, 1 + h / 2, h)
assert np.abs(laplacian_1d(np.sin(x), h) + np.sin(x[1:-1])).max() < 1e-6
```

:::solution
```python
import numpy as np

def laplacian_1d(u, h):
    u = np.asarray(u, dtype=float)
    return (u[2:] - 2 * u[1:-1] + u[:-2]) / h**2
```
`u[2:]`, `u[1:-1]` and `u[:-2]` are the right neighbour, the point and the left neighbour of every interior
point, aligned element by element. The first test shows why quadratics are poor test functions: the stencil is
exact for them.
:::
:::

:::exercise [easy] Observed order of convergence
Write `observed_orders(hs, errors)` that returns a list of the observed orders
$p_i = \ln(e_i/e_{i+1}) / \ln(h_i/h_{i+1})$ for consecutive pairs of grids.

```python starter
import numpy as np

def observed_orders(hs, errors):
    # your code here
    pass
```

```python tests
import numpy as np
p = observed_orders([0.1, 0.05, 0.025], [4e-3, 1e-3, 2.5e-4])
assert np.allclose(p, [2, 2])
p = observed_orders([0.3, 0.1], [2.7e-2, 1e-3])
assert np.allclose(p, [3])
assert len(observed_orders([1, 0.5, 0.25, 0.125], [1, 0.5, 0.3, 0.2])) == 3
```

:::solution
```python
import numpy as np

def observed_orders(hs, errors):
    hs = np.asarray(hs, dtype=float)
    e = np.asarray(errors, dtype=float)
    return list(np.log(e[:-1] / e[1:]) / np.log(hs[:-1] / hs[1:]))
```
If $e \approx C h^p$, then $e_i/e_{i+1} = (h_i/h_{i+1})^p$, and taking logs isolates $p$. Dividing by
$\ln(h_i/h_{i+1})$ rather than $\ln 2$ makes the formula correct for any refinement ratio. Always report the
observed order next to the errors: an error that is "small" tells you nothing about whether the code is right.
:::
:::

:::exercise [medium] Finite-difference weights
Write `fd_weights(offsets, d)` returning the weights $w_j$ with $\sum_j w_j u(x + s_j h) \approx h^d u^{(d)}(x)$, by
matching Taylor coefficients (one equation for each power $0, 1, \dots, m-1$, where $m$ is the number of offsets).

```python starter
import numpy as np

def fd_weights(offsets, d):
    # your code here
    pass
```

```python tests
import numpy as np
assert np.allclose(fd_weights([-1, 0, 1], 2), [1, -2, 1])
assert np.allclose(fd_weights([-2, -1, 0, 1, 2], 2), [-1/12, 4/3, -5/2, 4/3, -1/12])
assert np.allclose(fd_weights([-1, 1], 1), [-0.5, 0.5])
assert np.allclose(fd_weights([0, 1, 2, 3], 1), [-11/6, 3, -3/2, 1/3])
w = fd_weights([-0.5, 0.5, 1.5], 1)                   # a staggered, non-integer stencil
h = 1e-3
approx = sum(wj * np.exp(0.2 + sj * h) for wj, sj in zip(w, [-0.5, 0.5, 1.5])) / h
assert abs(approx - np.exp(0.2)) < 1e-6
```

:::hint
Build the matrix $V$ with $V_{pj} = s_j^p / p!$ for $p = 0, \dots, m-1$, and the right-hand side $\mathbf e_d$
(1 in row $d$). Then solve $V\mathbf w = \mathbf e_d$. `math.factorial` gives $p!$.
:::

:::solution
```python
import numpy as np
from math import factorial

def fd_weights(offsets, d):
    s = np.asarray(offsets, dtype=float)
    m = len(s)
    V = np.array([s**p / factorial(p) for p in range(m)])
    rhs = np.zeros(m)
    rhs[d] = 1.0
    return np.linalg.solve(V, rhs)
```
Substituting the Taylor expansion $u(x + s_j h) = \sum_p (s_j h)^p u^{(p)}/p!$ into $\sum_j w_j u(x + s_j h)$ and
requiring the coefficient of $h^p u^{(p)}$ to be $\delta_{pd}$ gives exactly these $m$ equations. With $m$ points
you can match $m$ coefficients, so the error is $O(h^{m-d})$ in general, and one order better for symmetric
stencils because the next odd term cancels.
:::
:::

:::exercise [medium] Crank-Nicolson for diffusion
Write `crank_nicolson(u0, D, h, dt, steps)` that advances $u_t = D u_{xx}$ with $u = 0$ at both ends, where `u0`
holds the interior values. Factorise the left-hand matrix once with `splu`.

```python starter
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def crank_nicolson(u0, D, h, dt, steps):
    # your code here
    pass
```

```python tests
import numpy as np
N = 199; h = 1 / (N + 1); x = np.arange(1, N + 1) * h
D = 2.0
u0 = np.sin(np.pi * x) + 0.3 * np.sin(3 * np.pi * x)
def exact(t):
    return np.exp(-D * np.pi**2 * t) * np.sin(np.pi * x) + 0.3 * np.exp(-9 * D * np.pi**2 * t) * np.sin(3 * np.pi * x)
e1 = np.abs(crank_nicolson(u0, D, h, 0.004, 10) - exact(0.04)).max()
e2 = np.abs(crank_nicolson(u0, D, h, 0.002, 20) - exact(0.04)).max()
assert e1 < 1e-3, f"error {e1}"
assert 3.0 < e1 / e2 < 5.0, f"halving dt should divide the error by about 4, got {e1 / e2}"
assert D * 0.004 / h**2 > 100, "this test uses r far beyond the explicit limit"
```

:::solution
```python
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def crank_nicolson(u0, D, h, dt, steps):
    N = len(u0)
    r = D * dt / h**2
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N), format="csc")
    I = sp.identity(N, format="csc")
    lu = spla.splu((I + 0.5 * r * T).tocsc())
    B = (I - 0.5 * r * T).tocsr()
    u = np.array(u0, dtype=float)
    for _ in range(steps):
        u = lu.solve(B @ u)
    return u
```
Crank-Nicolson averages the right-hand side at the old and new times, which makes it second order in time:
halving $\Delta t$ divides the (time-dominated) error by about 4, as the test checks. With $r > 100$ forward Euler
would explode in a few steps. The tridiagonal factorisation costs $O(N)$ once, and each step costs $O(N)$.
:::
:::

:::exercise [hard] A second-order Neumann boundary
Solve $-u'' + u = f$ on $[0, 1]$ with the **Neumann** condition $u'(0) = a$ and the Dirichlet condition $u(1) = 0$.
Write `solve_neumann(N, f, a)` using the points $x_i = ih$, $i = 0, \dots, N$, $h = 1/N$, with unknowns
$u_0, \dots, u_{N-1}$ ($u_N = 0$). Treat $x_0$ with a ghost point $u_{-1}$ eliminated by $(u_1 - u_{-1})/(2h) = a$, so
the scheme stays second order. Return `(x, u)` including the boundary point $x_N$.

```python starter
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def solve_neumann(N, f, a):
    # your code here
    pass
```

```python tests
import numpy as np
uex = lambda x: np.cos(np.pi * x / 2) * np.exp(x)          # u(1) = 0
duex = lambda x: np.exp(x) * (np.cos(np.pi * x / 2) - np.pi / 2 * np.sin(np.pi * x / 2))
d2uex = lambda x: np.exp(x) * ((1 - np.pi**2 / 4) * np.cos(np.pi * x / 2) - np.pi * np.sin(np.pi * x / 2))
f = lambda x: -d2uex(x) + uex(x)
errs = []
for N in [20, 40, 80, 160]:
    x, u = solve_neumann(N, f, duex(0.0))
    assert len(x) == N + 1 and abs(u[-1]) < 1e-14
    errs.append(np.abs(u - uex(x)).max())
orders = np.log2(np.array(errs[:-1]) / np.array(errs[1:]))
assert orders.min() > 1.9, f"orders {orders}: the boundary treatment is not second order"
```

:::hint
At $i = 0$ the stencil reads $(-u_{-1} + 2u_0 - u_1)/h^2 + u_0 = f_0$. Substitute $u_{-1} = u_1 - 2ha$: the row
becomes $(2u_0 - 2u_1)/h^2 + u_0 = f_0 - 2a/h$. All other rows are the usual three-point stencil, with $u_N = 0$
dropped from the last row.
:::

:::solution
```python
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def solve_neumann(N, f, a):
    h = 1.0 / N
    x = np.arange(N + 1) * h
    n = N                                      # unknowns u_0 .. u_{N-1}
    main = np.full(n, 2.0 / h**2 + 1.0)
    upper = np.full(n - 1, -1.0 / h**2)
    lower = np.full(n - 1, -1.0 / h**2)
    upper[0] = -2.0 / h**2                     # ghost point folded into row 0
    A = sp.diags([lower, main, upper], [-1, 0, 1], format="csc")
    rhs = f(x[:n]).astype(float)
    rhs[0] -= 2.0 * a / h
    u = np.zeros(N + 1)
    u[:n] = spla.spsolve(A, rhs)
    return x, u
```
The central difference for $u'(0)$ is second order, and eliminating the ghost value keeps the interior stencil
intact at the boundary point, so the global error is $O(h^2)$. The resulting matrix is not symmetric (row 0 has
$-2/h^2$ where row 1 has $-1/h^2$); scaling the first row by $\tfrac12$ restores symmetry if you want to use CG.
If you instead impose $(u_1 - u_0)/h = a$, the boundary truncation error is $O(h)$ and the measured orders drop to
about 1: try it.
:::
:::

:::exercise [hard] A fast Poisson solver
Write `poisson_dst(f, h)` that solves the 2D discrete Poisson problem $A\mathbf u = \mathbf f$ (the five-point
$-\nabla^2$ with spacing $h$ and zero Dirichlet boundaries) for an $N_x \times N_y$ array `f` of interior values,
using `scipy.fft.dstn` and `idstn` with `type=1`. The grid need not be square, but both directions share $h$.

```python starter
import numpy as np
from scipy.fft import dstn, idstn

def poisson_dst(f, h):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
Nx, Ny, h = 30, 45, 0.02
rng = np.random.default_rng(3)
f = rng.standard_normal((Nx, Ny))
u = poisson_dst(f, h)
Tx = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(Nx, Nx)) / h**2
Ty = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(Ny, Ny)) / h**2
A = sp.kron(Tx, sp.identity(Ny)) + sp.kron(sp.identity(Nx), Ty)
assert u.shape == (Nx, Ny)
assert np.abs(A @ u.ravel() - f.ravel()).max() < 1e-8 * np.abs(f).max(), "u does not solve the discrete system"
```

:::hint
The 1D eigenvalues in a direction with $M$ interior points are $\lambda_k = \tfrac{4}{h^2}\sin^2\big(\tfrac{k\pi}{2(M+1)}\big)$,
$k = 1, \dots, M$ (note $h(M+1)$ need not be 1 for a rectangle with spacing $h$; only the number of points matters
for the modes). Divide the transformed array by $\lambda_j + \mu_k$ using broadcasting.
:::

:::solution
```python
import numpy as np
from scipy.fft import dstn, idstn

def poisson_dst(f, h):
    Nx, Ny = f.shape
    lx = 4 / h**2 * np.sin(np.arange(1, Nx + 1) * np.pi / (2 * (Nx + 1))) ** 2
    ly = 4 / h**2 * np.sin(np.arange(1, Ny + 1) * np.pi / (2 * (Ny + 1))) ** 2
    fhat = dstn(f, type=1)
    return idstn(fhat / (lx[:, None] + ly[None, :]), type=1)
```
The vector $\sin(jk\pi/(M+1))$, $j = 1, \dots, M$, is an eigenvector of $\text{tridiag}(-1, 2, -1)$ with eigenvalue
$4\sin^2(k\pi/(2(M+1)))$, and DST-I is exactly the change of basis to these vectors (`idstn` undoes `dstn`
including the normalisation). In 2D the eigenvectors are products of 1D ones and the eigenvalues add. The cost is
two transforms, $O(n\log n)$, against $O(n^{3/2})$ for a sparse direct solve in 2D and $O(n^2)$ in 3D.
:::
:::

:::summary
- Stencils come from Taylor series; matching coefficients gives weights for any derivative and any set of points, with truncation error $O(h^p)$.
- Write variable-coefficient elliptic operators in **flux form** with face coefficients (harmonic means across interfaces): the result is conservative, symmetric and second order. Use ghost points for Neumann conditions to keep second order.
- **Consistency + stability = convergence** (Lax). Prove it to yourself with the **method of manufactured solutions** and a measured order of convergence; that is **verification**, which must precede **validation** against experiment.
- Explicit diffusion steps are limited by $D\Delta t/h^2 \le \tfrac12$; implicit backward Euler and Crank-Nicolson are unconditionally stable and reuse one sparse factorisation. Advection has the CFL limit and needs upwinding at high Péclet number.
- The constant-coefficient discrete Laplacian on a box is diagonalised by sine, cosine or Fourier transforms: **fast Poisson solvers** solve it exactly in $O(n \log n)$ and make strong preconditioners.
:::
