---
title: "Finite elements"
minutes: 110
objectives:
  - "Derive the weak (variational) form of an elliptic problem and explain essential and natural boundary conditions"
  - "Assemble stiffness, mass and load arrays for linear elements in 1D and on 2D triangle meshes, vectorised with NumPy"
  - "State Céa's lemma and the convergence rates of linear elements, and measure them, including the loss of rate at a corner singularity"
  - "Solve generalised eigenproblems $K\\mathbf u = \\lambda M\\mathbf u$ for vibration and quantum problems, and explain why consistent masses give upper bounds"
  - "Explain how production finite-element software, meshing, solvers and adaptivity fit together"
---

A heat spreader under a power transistor is a copper plate with mounting holes, a notch for a connector and a
thin layer of thermal paste whose conductivity is a hundred times lower than the metal's. Where does it get
hottest? The finite differences of the last lesson want a rectangular grid, and squeezing this geometry onto one
means staircased edges, wasted cells and awkward interface conditions. The **finite element method** (FEM) starts
from a different question: instead of approximating derivatives at points, it looks for the best approximation of
the solution in a space of simple functions defined on a mesh of triangles or tetrahedra that follows any
geometry. That change of viewpoint brings three rewards: complex shapes and material interfaces are natural,
boundary conditions on fluxes come for free, and there is a beautiful theory that tells you how good your answer
is. It is the method behind structural mechanics, most engineering heat and electromagnetics codes, and a growing
share of computational materials science, from phase-field fracture to continuum models of batteries.

## The weak form

Take the model problem of steady heat conduction (or electrostatics with a dielectric constant):

$$
-\nabla\cdot(k\nabla u) = f \text{ in } \Omega, \qquad u = g \text{ on } \Gamma_D, \qquad k\,\frac{\partial u}{\partial n} = q \text{ on } \Gamma_N .
$$

Multiply by a **test function** $v$ that vanishes on $\Gamma_D$, integrate over $\Omega$, and integrate by parts
(the divergence theorem moves one derivative from $u$ to $v$):

$$
\underbrace{\int_\Omega k\,\nabla u\cdot\nabla v \,d\mathbf x}_{a(u,\,v)}
= \underbrace{\int_\Omega f v\,d\mathbf x + \int_{\Gamma_N} q\,v\,ds}_{\ell(v)} .
$$

This is the **weak form**: find $u$ (with $u = g$ on $\Gamma_D$) such that $a(u, v) = \ell(v)$ for every test
function $v$. Three things have happened.

1. Only **first** derivatives appear, so $u$ need only be continuous with square-integrable gradients (it lives in
   the Sobolev space $H^1$). A piecewise-linear "tent" function qualifies even though it has kinks; $u''$ need not
   exist. This is why FEM handles material interfaces gracefully: across a jump in $k$, $\nabla u$ jumps too, and
   the weak form doesn't mind.
2. The Neumann condition appeared by itself in $\ell(v)$: it is a **natural** boundary condition. An insulated wall
   ($q = 0$) needs no code at all. The Dirichlet condition must be imposed on the function space: it is
   **essential**.
3. For symmetric $a$, the weak form is exactly the condition for $u$ to minimise the **energy**
   $J(u) = \tfrac12 a(u,u) - \ell(u)$. This is the **Ritz** (or variational) principle; for elasticity $J$ is the
   potential energy of the loaded body.

The **Galerkin method** now restricts both $u$ and $v$ to a finite-dimensional subspace $V_h$: find
$u_h \in V_h$ with $a(u_h, v_h) = \ell(v_h)$ for all $v_h \in V_h$. Write $u_h = \sum_j U_j \varphi_j$ in a basis
$\{\varphi_j\}$ and test with each $\varphi_i$:

$$
\sum_j \underbrace{a(\varphi_j, \varphi_i)}_{K_{ij}} U_j = \underbrace{\ell(\varphi_i)}_{F_i}
\qquad\Longleftrightarrow\qquad K\mathbf U = \mathbf F .
$$

$K$ is the **stiffness matrix** (the name comes from structural mechanics) and $\mathbf F$ the **load vector**.
If each $\varphi_i$ is non-zero only on a few elements around node $i$, $K$ is sparse with the same pattern as the
mesh graph, and everything from lessons 1 and 2 applies.

## Linear elements in one dimension

Split $[0, 1]$ into elements $[x_e, x_{e+1}]$ of length $h_e$. The **hat function** $\varphi_i$ is 1 at node $i$,
0 at every other node, and linear on each element. On one element only two hats are non-zero, so each element
contributes a $2 \times 2$ **element stiffness matrix**. With constant $k_e$ on the element, $\varphi' = \pm 1/h_e$
and

$$
K^{(e)} = \frac{k_e}{h_e}\begin{pmatrix} 1 & -1 \\ -1 & 1 \end{pmatrix},
\qquad
F^{(e)} \approx \frac{h_e}{2}\begin{pmatrix} f(x_e) \\ f(x_{e+1}) \end{pmatrix}\ \text{(trapezoidal rule)} .
$$

**Assembly** adds each element matrix into the rows and columns of its two global nodes. That is precisely what
COO with summed duplicates does (lesson 1): append all element entries with their global indices and convert.

```text
node:      0         1         2         3
element:   |---e0----|---e1----|---e2----|
K =  [ K0_00   K0_01                       ]
     [ K0_10   K0_11+K1_00   K1_01         ]
     [         K1_10   K1_11+K2_00   K2_01 ]
     [                 K2_10         K2_11 ]
```

:::example A two-layer wall
**Problem.** A wall of thickness 1 has conductivity $k = 1$ in $[0, 0.5]$ and $k = 10$ in $[0.5, 1]$, uniform heating
$f = 1$, and both faces held at temperature 0. Solve with linear elements and compare with the exact solution,
first with a mesh whose nodes include the interface, then with one where the interface falls inside an element.

**Plan.** The flux $k u'$ satisfies $(ku')' = -1$, so $ku' = C - x$, and $u(x) = \int_0^x (C - s)/k(s)\,ds$ with $C$
fixed by $u(1) = 0$. Assemble with $k$ evaluated at each element's midpoint, apply the Dirichlet conditions by
solving only for interior nodes, and compare at the nodes.

**Solution.**

1. Compute the exact solution in closed form (piecewise quadratic).
2. Assemble $K$ and $\mathbf F$ element by element via COO; the load is exact here because $f$ is constant.
3. Solve for interior nodes, compare.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

k_of = lambda x: np.where(x < 0.5, 1.0, 10.0)
C = (0.5**2 / 2 + (1 - 0.5**2) / 2 / 10) / (0.5 + 0.5 / 10)
def u_exact(x):
    left = (C * x - x**2 / 2)
    right = (C * 0.5 - 0.125) + (C * (x - 0.5) - (x**2 - 0.25) / 2) / 10
    return np.where(x < 0.5, left, right)

def fem_1d(n_el):
    x = np.linspace(0, 1, n_el + 1)
    h = np.diff(x)
    k = k_of(0.5 * (x[:-1] + x[1:]))            # one conductivity per element (midpoint)
    e = np.arange(n_el)
    rows = np.concatenate([e, e, e + 1, e + 1]); cols = np.concatenate([e, e + 1, e, e + 1])
    vals = np.concatenate([k / h, -k / h, -k / h, k / h])
    K = sp.coo_matrix((vals, (rows, cols)), shape=(n_el + 1, n_el + 1)).tocsr()
    F = np.zeros(n_el + 1)
    np.add.at(F, e, h / 2); np.add.at(F, e + 1, h / 2)      # f = 1
    u = np.zeros(n_el + 1)
    inner = np.arange(1, n_el)
    u[inner] = spla.spsolve(K[inner][:, inner].tocsc(), F[inner])
    return x, u

for n_el in [4, 5, 40, 41, 400, 401]:
    x, u = fem_1d(n_el)
    print(f"{n_el:4d} elements, interface {'on a node    ' if n_el % 2 == 0 else 'inside element'}:"
          f" max nodal error = {np.abs(u - u_exact(x)).max():.2e}")
```

**Check.** When the interface is a node, the nodal values are exact to rounding even with four elements. This is
a special 1D property (the Green's function of the 1D operator is piecewise linear between nodes), but the lesson
generalises: **align the mesh with material interfaces**. When the interface cuts an element, the element gets a
wrong, averaged conductivity and the error falls only like $h$, not $h^2$: compare 41 and 401 elements.
:::

## Why Galerkin works: best approximation and convergence rates

Subtract the discrete equations from the exact ones (the exact $u$ satisfies the weak form for every $v$, in
particular every $v_h$): $a(u - u_h, v_h) = 0$ for all $v_h \in V_h$. This is **Galerkin orthogonality**: the error is
orthogonal to the approximation space in the energy inner product. It has a striking consequence.

:::theorem Céa's lemma
If $a$ is bounded ($a(w,v) \le M\|w\|\|v\|$) and coercive ($a(v,v) \ge \alpha\|v\|^2$) on $H^1$, then
$\|u - u_h\|_{H^1} \le \frac{M}{\alpha}\min_{v_h \in V_h}\|u - v_h\|_{H^1}$. For symmetric $a$, in the energy norm
$\|v\|_a = \sqrt{a(v,v)}$, the constant is exactly 1: **$u_h$ is the best approximation of $u$ in $V_h$**.
:::

So the error of FEM is the approximation error of the space, which interpolation theory supplies. For
piecewise-polynomial elements of degree $p$ on a mesh of size $h$ and a smooth solution,

$$
\|u - u_h\|_{H^1} = O(h^{p}), \qquad \|u - u_h\|_{L^2} = O(h^{p+1}),
$$

the second by a duality trick (the **Aubin-Nitsche** argument). For linear elements that is $O(h)$ for gradients
(fluxes, stresses, electric fields) and $O(h^2)$ for the solution itself. The catch is "smooth solution". At a
re-entrant corner of the domain (an L-shaped bracket, the notch in the heat spreader) the solution of the Laplace
equation behaves like $r^{\pi/\omega}$, with $\omega$ the interior angle; for $\omega = 3\pi/2$ that is $r^{2/3}$,
whose gradient is infinite at the corner. Then the rate drops to $O(h^{2/3})$ in the energy norm *whatever the
polynomial degree*, unless the mesh is refined towards the corner. We will measure this in a moment.

Let's first measure the smooth rates in 1D, where the error integrals are easy to compute with Gauss quadrature
on each element:

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

u = lambda x: np.sin(3 * x) * x * (1 - x)                      # manufactured, u(0) = u(1) = 0
du = lambda x: 3 * np.cos(3 * x) * x * (1 - x) + np.sin(3 * x) * (1 - 2 * x)
f = lambda x: -(-9 * np.sin(3 * x) * x * (1 - x) + 6 * np.cos(3 * x) * (1 - 2 * x) - 2 * np.sin(3 * x))

gp = np.array([-1, 1]) / np.sqrt(3)                             # 2-point Gauss rule on [-1, 1]
for n_el in [10, 20, 40, 80]:
    x = np.linspace(0, 1, n_el + 1); h = np.diff(x); e = np.arange(n_el)
    K = sp.coo_matrix((np.concatenate([1 / h, -1 / h, -1 / h, 1 / h]),
                       (np.concatenate([e, e, e + 1, e + 1]), np.concatenate([e, e + 1, e, e + 1]))),
                      shape=(n_el + 1, n_el + 1)).tocsr()
    F = np.zeros(n_el + 1)
    for g in gp:                                                # load with Gauss quadrature
        xq = x[:-1] + (g + 1) / 2 * h
        phi_right = (g + 1) / 2
        np.add.at(F, e, f(xq) * (1 - phi_right) * h / 2)
        np.add.at(F, e + 1, f(xq) * phi_right * h / 2)
    U = np.zeros(n_el + 1); inner = np.arange(1, n_el)
    U[inner] = spla.spsolve(K[inner][:, inner].tocsc(), F[inner])
    L2 = H1 = 0.0
    for g in [-np.sqrt(3 / 5), 0, np.sqrt(3 / 5)]:              # 3-point Gauss for the error integrals
        w = 5 / 9 if g != 0 else 8 / 9
        t = (g + 1) / 2
        xq = x[:-1] + t * h
        uh = U[:-1] * (1 - t) + U[1:] * t
        duh = (U[1:] - U[:-1]) / h
        L2 += np.sum(w * h / 2 * (u(xq) - uh) ** 2)
        H1 += np.sum(w * h / 2 * (du(xq) - duh) ** 2)
    print(f"{n_el:3d} elements: L2 error {np.sqrt(L2):.3e}, H1-seminorm error {np.sqrt(H1):.3e}")
```

Each halving of $h$ divides the $L^2$ error by 4 and the gradient error by 2: orders 2 and 1, exactly as the theory
says. The gradient being one order worse matters in practice: if you need accurate heat fluxes or stresses, use
quadratic elements or a flux-recovery post-processing step.

## Triangles in two dimensions

On a triangle with vertices $\mathbf p_0, \mathbf p_1, \mathbf p_2$, the three linear basis functions are the
**barycentric coordinates** $\lambda_0, \lambda_1, \lambda_2$: each is 1 at its own vertex and 0 at the other two.
Their gradients are constant on the triangle, and the element stiffness matrix is

$$
K^{(T)}_{ij} = \int_T k\,\nabla\lambda_i\cdot\nabla\lambda_j \,d\mathbf x = k_T\,|T|\;\nabla\lambda_i\cdot\nabla\lambda_j .
$$

A tidy way to get the gradients: $\lambda_i(x, y) = c_{0i} + c_{1i}x + c_{2i}y$, and the conditions
$\lambda_i(\mathbf p_j) = \delta_{ij}$ say that the matrix $C = [c_{ri}]$ is the inverse of
$B = \begin{pmatrix} 1 & x_0 & y_0 \\ 1 & x_1 & y_1 \\ 1 & x_2 & y_2 \end{pmatrix}$, and $|T| = \tfrac12|\det B|$. With NumPy
you invert all the $3 \times 3$ matrices of a mesh at once and assemble with a single COO call. The same code
works on any triangulation, from a structured grid to the output of a mesh generator such as Gmsh or Triangle.

:::example A verified 2D solver, then a re-entrant corner
**Problem.** Write a vectorised P1 solver for $-\nabla\cdot(k\nabla u) = f$ with Dirichlet data on triangle meshes.
Verify it with a manufactured solution on the unit square, then solve Laplace's equation on an L-shaped domain
whose exact solution $u = r^{2/3}\sin(2\theta/3)$ has a corner singularity, and measure both convergence rates.

**Plan.** Mesh a square with right triangles (two per grid cell); cut out a quadrant for the L-shape and renumber
the remaining nodes. Find boundary nodes as those on edges that belong to only one triangle. Impose the Dirichlet
values by moving known columns to the right-hand side and solving for the free nodes. Measure the maximum nodal
error.

**Solution.**

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def square_mesh(n, a=0.0, b=1.0):
    t = np.linspace(a, b, n + 1)
    X, Y = np.meshgrid(t, t, indexing="ij")
    nodes = np.column_stack([X.ravel(), Y.ravel()])
    idx = np.arange((n + 1)**2).reshape(n + 1, n + 1)
    p00, p10, p01, p11 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
    tris = np.vstack([np.column_stack([p00, p10, p11]), np.column_stack([p00, p11, p01])])
    return nodes, tris

def assemble(nodes, tris, k, f):
    P = nodes[tris]                                        # (n_tri, 3, 2)
    B = np.concatenate([np.ones((len(tris), 3, 1)), P], axis=2)
    G = np.transpose(np.linalg.inv(B)[:, 1:, :], (0, 2, 1))  # rows: gradient of lambda_i
    area = 0.5 * np.abs(np.linalg.det(B))
    cen = P.mean(axis=1)
    Ke = (k(*cen.T) * area)[:, None, None] * (G @ np.transpose(G, (0, 2, 1)))
    rows = np.repeat(tris, 3, axis=1).ravel(); cols = np.tile(tris, (1, 3)).ravel()
    n = len(nodes)
    K = sp.coo_matrix((Ke.ravel(), (rows, cols)), shape=(n, n)).tocsr()
    F = np.zeros(n)
    np.add.at(F, tris.ravel(), np.repeat(f(*cen.T) * area / 3, 3))   # one-point quadrature
    return K, F

def boundary_nodes(tris):
    e = np.sort(np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    edges, counts = np.unique(e, axis=0, return_counts=True)
    return np.unique(edges[counts == 1])

def solve(nodes, tris, k, f, g):
    K, F = assemble(nodes, tris, k, f)
    bd = boundary_nodes(tris)
    free = np.setdiff1d(np.arange(len(nodes)), bd)
    u = np.zeros(len(nodes)); u[bd] = g(*nodes[bd].T)
    u[free] = spla.spsolve(K[free][:, free].tocsc(), F[free] - K[free][:, bd] @ u[bd])
    return u

# 1. Manufactured solution on the unit square, k = 1 + x^2 y
uex = lambda x, y: np.sin(np.pi * x) * np.sin(np.pi * y)
k = lambda x, y: 1 + x**2 * y
def f(x, y):
    ux, uy = np.pi * np.cos(np.pi * x) * np.sin(np.pi * y), np.pi * np.sin(np.pi * x) * np.cos(np.pi * y)
    return 2 * np.pi**2 * k(x, y) * uex(x, y) - (2 * x * y * ux + x**2 * uy)
prev = None
for n in [8, 16, 32, 64]:
    nodes, tris = square_mesh(n)
    err = np.abs(solve(nodes, tris, k, f, uex) - uex(*nodes.T)).max()
    print(f"square, n = {n:3d}: max nodal error {err:.2e}" + ("" if prev is None else f", order {np.log2(prev / err):.2f}"))
    prev = err

# 2. L-shaped domain, harmonic solution with a corner singularity
def lshape(n):
    nodes, tris = square_mesh(n, -1.0, 1.0)
    cen = nodes[tris].mean(axis=1)
    tris = tris[~((cen[:, 0] > 0) & (cen[:, 1] < 0))]          # remove the lower-right quadrant
    used = np.unique(tris)
    renumber = -np.ones(len(nodes), dtype=int); renumber[used] = np.arange(len(used))
    return nodes[used], renumber[tris]
u_L = lambda x, y: np.hypot(x, y) ** (2 / 3) * np.sin(2 / 3 * np.mod(np.arctan2(y, x), 2 * np.pi))
prev = None
for n in [16, 32, 64, 128]:
    nodes, tris = lshape(n)
    err = np.abs(solve(nodes, tris, lambda x, y: 1 + 0 * x, lambda x, y: 0 * x, u_L) - u_L(*nodes.T)).max()
    print(f"L-shape, n = {n:3d}: max nodal error {err:.2e}" + ("" if prev is None else f", order {np.log2(prev / err):.2f}"))
    prev = err
```

**Check.** On the square the order is 2: the code is verified. On the L-shape, with exactly the same code, the
order is about $2/3$, because the solution's gradient blows up at the corner and the uniform mesh cannot represent
it. The cure is **local refinement**: grade the mesh towards the corner (element size $h \propto r^{1/3}$ near it) or,
better, let an **a posteriori error estimator** mark the elements with the largest error indicator and refine those,
repeating until the estimated error is small. Adaptive refinement recovers the optimal rate in terms of the number
of unknowns.
:::

## Mass matrices, eigenproblems and time dependence

Two more ingredients turn the static solver into a general tool. The **mass matrix** $M_{ij} = \int \varphi_i\varphi_j$
represents the identity operator in the finite-element basis; for a P1 element of length $h$ it is
$\tfrac{h}{6}\begin{pmatrix}2 & 1\\1 & 2\end{pmatrix}$. It appears whenever $u$ itself (not its derivative) appears
in the weak form:

- **Time dependence.** $\partial_t u - \nabla\cdot(k\nabla u) = f$ becomes $M\dot{\mathbf U} + K\mathbf U = \mathbf F$, a stiff ODE
  system; backward Euler solves $(M + \Delta t K)\mathbf U^{n+1} = M\mathbf U^n + \Delta t\mathbf F$ each step.
- **Eigenproblems.** Vibration modes ($-\nabla\cdot(\sigma\nabla u) = \omega^2\rho u$) and the Schrödinger equation
  ($-\tfrac12\nabla^2\psi + V\psi = E\psi$) become the **generalised eigenproblem** $K\mathbf U = \lambda M\mathbf U$. For
  large meshes you solve it with shift-invert Lanczos (lesson 1): SciPy's `eigsh(K, M=M, sigma=...)`.

The Rayleigh-Ritz principle gives a bonus: with the **consistent** mass matrix, every computed eigenvalue is an
**upper bound** for the true one, because the Galerkin method minimises the Rayleigh quotient over a subspace. If
you **lump** the mass matrix (replace it by a diagonal with the row sums, which makes explicit time stepping cheap),
the bound is lost; in 1D the lumped P1 system is exactly the finite-difference matrix, and its eigenvalues lie
*below* the true ones.

```python run
import numpy as np
import scipy.linalg as la

n_el = 40
h = 1 / n_el
N = n_el - 1                                    # interior nodes, u = 0 at both ends
K = (np.diag(2 * np.ones(N)) - np.diag(np.ones(N - 1), 1) - np.diag(np.ones(N - 1), -1)) / h
M = h / 6 * (np.diag(4 * np.ones(N)) + np.diag(np.ones(N - 1), 1) + np.diag(np.ones(N - 1), -1))
M_lumped = h * np.eye(N)

consistent = la.eigh(K, M, eigvals_only=True)[:4]
lumped = la.eigh(K, M_lumped, eigvals_only=True)[:4]
exact = (np.pi * np.arange(1, 5)) ** 2
for m in range(4):
    print(f"mode {m + 1}: lumped {lumped[m]:9.4f} < exact {exact[m]:9.4f} < consistent {consistent[m]:9.4f}")
```

Taking the average of the two is a classic trick (it is fourth-order accurate in 1D), and in vibration analysis the
upper-bound property is used to certify that a structure's lowest natural frequency is above a dangerous
excitation frequency.

## Finite elements in practice

The 60 lines above contain the whole method, but production codes add a lot:

- **Higher order and other element families.** Quadratic and cubic Lagrange elements; **Nédélec** elements for
  Maxwell's equations (tangential continuity of $\mathbf E$); **Raviart-Thomas** elements for fluxes; discontinuous
  Galerkin methods for advection and conservation laws. Each needs a matching **quadrature rule** that integrates
  the element integrals accurately enough.
- **Isoparametric mapping.** Every element is mapped from a reference triangle or tetrahedron, so curved
  boundaries are represented by curved elements.
- **Meshing.** Gmsh, Triangle, TetGen and CGAL generate meshes from CAD or image data (for example a
  micro-CT scan of a porous electrode). Mesh quality matters: very flat triangles spoil the conditioning of $K$ and
  the accuracy of gradients.
- **Solvers.** The stiffness matrix of a 3D elasticity problem with $10^8$ unknowns is solved with AMG-preconditioned
  CG (lesson 2), in parallel over a partitioned mesh (lesson 6).
- **Software.** FEniCS (DOLFINx) and Firedrake let you type the weak form almost as mathematics, and generate the
  assembly code; deal.II, MFEM, NGSolve and libMesh are C++ libraries used at very large scale; scikit-fem is a
  small, readable pure-Python library, excellent for learning. Commercial codes (COMSOL, Abaqus, Ansys) dominate
  engineering.

Here is what the weak form of the composite heat problem looks like in a FEniCS-style language (not runnable in
the browser):

```text
V = FunctionSpace(mesh, "Lagrange", 1)
u, v = TrialFunction(V), TestFunction(V)
a = k * inner(grad(u), grad(v)) * dx
L = f * v * dx + q * v * ds(neumann_marker)
solve(a == L, uh, bcs=[DirichletBC(V, g, dirichlet_marker)],
      solver_parameters={"ksp_type": "cg", "pc_type": "hypre"})
```

**Verification and validation** carry over unchanged from lesson 3: verify with manufactured solutions and
observed orders (including on the curved and unstructured meshes you actually use), then validate against
measurements, for instance thermocouple readings on the real heat spreader, reporting the remaining discrepancy
together with the uncertainties of the measured conductivities. Lesson 5 shows how to propagate those input
uncertainties through the model.

:::warning Common mistakes
1. **Imposing Dirichlet conditions by zeroing rows only.** If you replace a boundary row by the identity but keep
   the boundary columns in the interior rows, you must also move those columns times the boundary values to the
   right-hand side; otherwise the matrix loses symmetry or the answer is wrong. Eliminate both rows and columns, as
   in the examples.
2. **Inverted or degenerate elements.** A triangle listed clockwise has a negative determinant; using
   $\tfrac12\det B$ without the absolute value gives negative areas and a wrong matrix. Very flat triangles make
   $B$ nearly singular.
3. **Too little quadrature.** A load or coefficient integrated with a rule that is too crude can cost you the
   expected order of convergence, which MMS reveals.
4. **Interfaces inside elements.** A material jump that cuts through elements degrades accuracy to first order.
   Mesh along interfaces.
5. **Trusting gradients as much as values.** For P1, $\nabla u_h$ is piecewise constant and one order less accurate
   than $u_h$. Recover smoother fluxes or use higher order if fluxes are the output.
6. **Uniform refinement at singularities.** Corners, cracks and point sources cap the convergence rate; refine
   locally instead of everywhere.
:::

:::quiz Quick check
- q: "In the weak form of $-\\nabla\\cdot(k\\nabla u) = f$, how is a prescribed heat flux on part of the boundary imposed?"
  options: ["By restricting the function space, like a Dirichlet condition", "It appears automatically as a boundary integral in the load functional", "It cannot be imposed in FEM", "By adding a penalty term to the stiffness matrix"]
  answer: B
  solution: |
    1. Integration by parts produces the boundary term $\int_{\partial\Omega} k\,\partial_n u\, v\, ds$.
    2. On the Neumann part this is replaced by the given flux, so it lands in $\ell(v)$: a **natural** condition, **B**.
    3. A describes essential (Dirichlet) conditions; C is false; D is one way to impose Dirichlet conditions weakly, not how Neumann conditions arise.
- q: "Linear elements give an $L^2$ error of $4 \\times 10^{-4}$ on a mesh of size $h$ for a smooth solution. What do you expect for the error in the gradient on a mesh of size $h/2$, relative to its value on the mesh of size $h$?"
  options: ["The same", "Half", "A quarter", "An eighth"]
  answer: B
  solution: |
    1. For P1 elements the gradient ($H^1$) error is $O(h)$.
    2. Halving $h$ halves it: **B**.
    3. A quarter is the behaviour of the $L^2$ error of the solution itself, $O(h^2)$.
- q: "Which statements about Galerkin finite elements for a symmetric coercive problem are true? Select all that apply."
  type: multi
  options: ["$u_h$ is the best approximation of $u$ in the energy norm among all functions in $V_h$", "The error is orthogonal to $V_h$ in the energy inner product", "Higher-degree elements always converge faster, even near a re-entrant corner", "With a consistent mass matrix, computed eigenvalues are upper bounds of the exact ones"]
  answer: [A, B, D]
  solution: |
    1. A is Céa's lemma with constant 1 in the energy norm.
    2. B is Galerkin orthogonality, $a(u - u_h, v_h) = 0$.
    3. C is false: at a corner singularity the rate is limited by the solution's regularity ($h^{2/3}$ for a 270-degree corner) for every degree, unless the mesh is refined locally.
    4. D follows from the Rayleigh-Ritz minimisation over a subspace.
- q: "What does the matrix $B^{-1}$ (with $B$ the $3 \\times 3$ matrix of ones and vertex coordinates) give you for a P1 triangle?"
  options: ["The element area", "The coefficients of the three barycentric coordinate functions, hence their gradients", "The mass matrix", "The global node numbers"]
  answer: B
  solution: |
    1. $\lambda_i = c_{0i} + c_{1i}x + c_{2i}y$ with $\lambda_i(\mathbf p_j) = \delta_{ij}$ means $BC = I$.
    2. So $C = B^{-1}$ holds the coefficients, and rows 1 and 2 of $C$ are the gradients: **B**.
    3. The area is $\tfrac12|\det B|$, not $B^{-1}$.
:::

## Exercises

:::exercise [easy] The 1D element stiffness matrix
Write `element_stiffness_1d(k, h)` returning the $2 \times 2$ P1 element stiffness matrix
$\frac{k}{h}\begin{pmatrix}1 & -1\\-1 & 1\end{pmatrix}$ as a NumPy array, and `element_mass_1d(h)` returning
$\frac{h}{6}\begin{pmatrix}2 & 1\\1 & 2\end{pmatrix}$.

```python starter
import numpy as np

def element_stiffness_1d(k, h):
    # your code here
    pass

def element_mass_1d(h):
    # your code here
    pass
```

```python tests
import numpy as np
K = element_stiffness_1d(2.0, 0.5)
assert np.allclose(K, [[4, -4], [-4, 4]])
assert np.allclose(K.sum(axis=1), 0), "constants must have zero energy: rows sum to 0"
M = element_mass_1d(0.3)
assert np.allclose(M.sum(), 0.3), "the entries of M sum to the element length (integral of 1)"
assert np.allclose(M, [[0.1, 0.05], [0.05, 0.1]])
```

:::solution
```python
import numpy as np

def element_stiffness_1d(k, h):
    return k / h * np.array([[1.0, -1.0], [-1.0, 1.0]])

def element_mass_1d(h):
    return h / 6 * np.array([[2.0, 1.0], [1.0, 2.0]])
```
On an element of length $h$ the two hat functions have slopes $-1/h$ and $+1/h$, so $\int k\varphi_i'\varphi_j' = \pm k/h$.
The mass entries are $\int\varphi_i^2 = h/3$ and $\int\varphi_0\varphi_1 = h/6$. The two checks in the tests are
worth remembering: rows of $K$ sum to zero because constants have no gradient, and the entries of $M$ add up to the
element's length because the hats sum to 1.
:::
:::

:::exercise [easy] A load vector
Write `load_vector_1d(x, f)` returning $F_i \approx \int f\varphi_i$ for the nodes `x` (sorted, possibly non-uniform),
using the trapezoidal rule on each element: element $[x_e, x_{e+1}]$ adds $\tfrac{h_e}{2}f(x_e)$ to $F_e$ and
$\tfrac{h_e}{2}f(x_{e+1})$ to $F_{e+1}$.

```python starter
import numpy as np

def load_vector_1d(x, f):
    # your code here
    pass
```

```python tests
import numpy as np
x = np.array([0.0, 0.1, 0.4, 1.0])
F = load_vector_1d(x, lambda t: np.ones_like(t))
assert np.allclose(F, [0.05, 0.2, 0.45, 0.3]), F
assert np.isclose(F.sum(), 1.0), "the entries sum to the integral of f when the hats sum to 1"
x = np.linspace(0, 2, 201)
assert np.isclose(load_vector_1d(x, np.sin).sum(), 1 - np.cos(2), atol=1e-4)
```

:::solution
```python
import numpy as np

def load_vector_1d(x, f):
    x = np.asarray(x, dtype=float)
    h = np.diff(x)
    fx = f(x)
    F = np.zeros(len(x))
    np.add.at(F, np.arange(len(h)), h / 2 * fx[:-1])
    np.add.at(F, np.arange(1, len(x)), h / 2 * fx[1:])
    return F
```
Each element contributes to its two end nodes, and `np.add.at` accumulates contributions to shared nodes (a plain
`F[idx] += ...` would lose repeated indices). Because the hat functions sum to 1, $\sum_i F_i$ is an approximation of
$\int f$, a cheap sanity check on any assembled load vector.
:::
:::

:::exercise [medium] Assembling a 1D stiffness matrix
Write `assemble_stiffness_1d(x, k)` returning the global sparse P1 stiffness matrix (CSR, size $n \times n$ for
$n$ nodes, no boundary conditions applied) for nodes `x` and an array `k` of one conductivity per element. Use one
COO call, no Python loop over elements.

```python starter
import numpy as np
import scipy.sparse as sp

def assemble_stiffness_1d(x, k):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
x = np.array([0.0, 0.5, 1.0, 2.0])
K = assemble_stiffness_1d(x, np.array([1.0, 2.0, 3.0]))
assert sp.issparse(K)
assert np.allclose(K.toarray(), [[2, -2, 0, 0], [-2, 6, -4, 0], [0, -4, 7, -3], [0, 0, -3, 3]])
x = np.sort(np.random.default_rng(0).uniform(0, 1, 50))
K = assemble_stiffness_1d(x, np.ones(49))
assert np.allclose(K @ np.ones(50), 0), "constants are in the null space"
assert np.allclose(K @ x, np.r_[-1, np.zeros(48), 1]), "a linear function has only boundary fluxes"
```

:::hint
Element $e$ connects nodes $e$ and $e+1$ and has the four entries $(e,e), (e,e+1), (e+1,e), (e+1,e+1)$ with values
$c, -c, -c, c$, $c = k_e/h_e$. Concatenate the four index arrays and value arrays.
:::

:::solution
```python
import numpy as np
import scipy.sparse as sp

def assemble_stiffness_1d(x, k):
    x = np.asarray(x, dtype=float)
    n = len(x)
    e = np.arange(n - 1)
    c = np.asarray(k, dtype=float) / np.diff(x)
    rows = np.concatenate([e, e, e + 1, e + 1])
    cols = np.concatenate([e, e + 1, e, e + 1])
    vals = np.concatenate([c, -c, -c, c])
    return sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()
```
Shared nodes receive two contributions, which COO-to-CSR conversion sums: that is the whole of assembly. The last
test is a nice physical check: $K\mathbf x$ is the vector of nodal fluxes for the linear temperature $u = x$; inside
the rod they cancel, leaving $-1$ flowing in at the left and $+1$ out at the right.
:::
:::

:::exercise [medium] The P1 triangle
Write `p1_stiffness(p)` that takes the $3 \times 2$ array of vertex coordinates of a triangle and returns the
$3 \times 3$ element stiffness matrix $|T|\,\nabla\lambda_i\cdot\nabla\lambda_j$ (with $k = 1$). It must work for
vertices in either orientation.

```python starter
import numpy as np

def p1_stiffness(p):
    # your code here
    pass
```

```python tests
import numpy as np
K = p1_stiffness(np.array([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]]))
assert np.allclose(K, [[1, -0.5, -0.5], [-0.5, 0.5, 0], [-0.5, 0, 0.5]]), K
K2 = p1_stiffness(np.array([[0.0, 0.0], [0.0, 1.0], [1.0, 0.0]]))
assert np.allclose(K2, [[1, -0.5, -0.5], [-0.5, 0.5, 0], [-0.5, 0, 0.5]]), "orientation must not matter"
p = np.array([[0.3, 0.1], [2.0, 0.4], [0.7, 1.5]])
K3 = p1_stiffness(p)
assert np.allclose(K3, K3.T) and np.allclose(K3.sum(axis=1), 0)
assert np.allclose(p1_stiffness(3 * p), K3), "in 2D the P1 stiffness is scale-invariant"
```

:::solution
```python
import numpy as np

def p1_stiffness(p):
    B = np.column_stack([np.ones(3), p])
    C = np.linalg.inv(B)
    G = C[1:, :].T                       # row i = gradient of lambda_i
    area = 0.5 * abs(np.linalg.det(B))
    return area * G @ G.T
```
The gradients scale like $1/L$ and the area like $L^2$, so in 2D the element stiffness is independent of the
triangle's size, depending only on its shape (it can be written with the cotangents of the angles). That is why
very flat triangles, with an angle near 180 degrees, produce huge entries and poor conditioning.
:::
:::

:::exercise [hard] A complete 2D solver
Write `fem_poisson_square(n, f)` that solves $-\nabla^2 u = f$ on the unit square with $u = 0$ on the boundary using
P1 elements on the mesh produced by `square_mesh(n)` (given in the starter; include it in your answer). Use
one-point (centroid) quadrature for the load. Return `(nodes, u)` with `u` the nodal values. The tests check the
order of convergence with a manufactured solution.

```python starter
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def square_mesh(n):
    t = np.linspace(0, 1, n + 1)
    X, Y = np.meshgrid(t, t, indexing="ij")
    nodes = np.column_stack([X.ravel(), Y.ravel()])
    idx = np.arange((n + 1)**2).reshape(n + 1, n + 1)
    p00, p10, p01, p11 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
    tris = np.vstack([np.column_stack([p00, p10, p11]), np.column_stack([p00, p11, p01])])
    return nodes, tris

def fem_poisson_square(n, f):
    # your code here
    pass
```

```python tests
import numpy as np
uex = lambda x, y: x * (1 - x) * np.sin(np.pi * y) * np.exp(y)
def f(x, y):
    s, c, e = np.sin(np.pi * y), np.cos(np.pi * y), np.exp(y)
    uxx = -2 * s * e
    uyy = x * (1 - x) * e * ((1 - np.pi**2) * s + 2 * np.pi * c)
    return -(uxx + uyy)
errs = []
for n in [8, 16, 32]:
    nodes, u = fem_poisson_square(n, f)
    assert u.shape == (len(nodes),)
    edge = (nodes[:, 0] == 0) | (nodes[:, 0] == 1) | (nodes[:, 1] == 0) | (nodes[:, 1] == 1)
    assert np.abs(u[edge]).max() == 0, "boundary values must be zero"
    errs.append(np.abs(u - uex(*nodes.T)).max())
orders = np.log2(np.array(errs[:-1]) / np.array(errs[1:]))
assert orders.min() > 1.8, f"observed orders {orders}"
```

:::hint
Follow the example: build $B$ for all triangles at once (shape `(n_tri, 3, 3)`), get the gradients from
`np.linalg.inv(B)[:, 1:, :]`, form the element matrices with batched `@`, and assemble with
`np.repeat(tris, 3, axis=1)` for rows and `np.tile(tris, (1, 3))` for columns. On this mesh the boundary nodes are
the ones with a coordinate equal to 0 or 1.
:::

:::solution
```python
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def square_mesh(n):
    t = np.linspace(0, 1, n + 1)
    X, Y = np.meshgrid(t, t, indexing="ij")
    nodes = np.column_stack([X.ravel(), Y.ravel()])
    idx = np.arange((n + 1)**2).reshape(n + 1, n + 1)
    p00, p10, p01, p11 = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel()
    tris = np.vstack([np.column_stack([p00, p10, p11]), np.column_stack([p00, p11, p01])])
    return nodes, tris

def fem_poisson_square(n, f):
    nodes, tris = square_mesh(n)
    P = nodes[tris]
    B = np.concatenate([np.ones((len(tris), 3, 1)), P], axis=2)
    G = np.transpose(np.linalg.inv(B)[:, 1:, :], (0, 2, 1))
    area = 0.5 * np.abs(np.linalg.det(B))
    Ke = area[:, None, None] * (G @ np.transpose(G, (0, 2, 1)))
    N = len(nodes)
    K = sp.coo_matrix((Ke.ravel(), (np.repeat(tris, 3, axis=1).ravel(), np.tile(tris, (1, 3)).ravel())),
                      shape=(N, N)).tocsr()
    cen = P.mean(axis=1)
    F = np.zeros(N)
    np.add.at(F, tris.ravel(), np.repeat(f(cen[:, 0], cen[:, 1]) * area / 3, 3))
    x, y = nodes[:, 0], nodes[:, 1]
    free = np.flatnonzero((x > 0) & (x < 1) & (y > 0) & (y < 1))
    u = np.zeros(N)
    u[free] = spla.spsolve(K[free][:, free].tocsc(), F[free])
    return nodes, u
```
With zero Dirichlet data, eliminating the boundary rows and columns is all that is needed (the moved columns
multiply zeros). The centroid rule integrates linear functions exactly, which is enough to keep the $O(h^2)$
nodal accuracy. On this particular "criss-cross free" structured mesh the P1 stiffness matrix equals the five-point
finite-difference matrix; only the load vector differs, which is a nice way to see that the two methods are close
relatives.
:::
:::

:::exercise [hard] A quantum harmonic oscillator with finite elements
Write `oscillator_levels(L, n_el, n_levels=4)` that discretises $-\tfrac12\psi'' + \tfrac12 x^2\psi = E\psi$ on
$[-L, L]$ with $\psi(\pm L) = 0$ using P1 elements on a uniform mesh, and returns the lowest `n_levels` eigenvalues of
the generalised problem $(K + V)\mathbf c = E M\mathbf c$. Use the consistent mass matrix, $K_e = \tfrac{1}{2h}\begin{pmatrix}1&-1\\-1&1\end{pmatrix}$, and the
potential matrix $V_e = V(x_{\text{mid}})\,M_e$ (potential at the element midpoint times the element mass matrix).
The exact levels are $E_n = n + \tfrac12$.

```python starter
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def oscillator_levels(L, n_el, n_levels=4):
    # your code here
    pass
```

```python tests
import numpy as np
E = oscillator_levels(8.0, 400)
assert len(E) == 4
assert np.allclose(E, [0.5, 1.5, 2.5, 3.5], atol=3e-3), E
E1 = oscillator_levels(8.0, 100)
E2 = oscillator_levels(8.0, 200)
r = (E1 - np.array([0.5, 1.5, 2.5, 3.5])) / (E2 - np.array([0.5, 1.5, 2.5, 3.5]))
assert np.all((r > 3.0) & (r < 5.0)), f"errors should fall like h^2, ratios {r}"
```

:::hint
Assemble $K$, $M$ and $V$ on all nodes with COO, then keep only the interior nodes (rows and columns 1 to $n-2$).
For a few hundred unknowns `scipy.linalg.eigh(A.toarray(), M.toarray(), eigvals_only=True)` is fine; for large meshes
use `spla.eigsh(A, k=n_levels, M=M, sigma=0)`.
:::

:::solution
```python
import numpy as np
import scipy.sparse as sp
import scipy.linalg as la

def oscillator_levels(L, n_el, n_levels=4):
    x = np.linspace(-L, L, n_el + 1)
    h = x[1] - x[0]
    e = np.arange(n_el)
    xm = 0.5 * (x[:-1] + x[1:])
    rows = np.concatenate([e, e, e + 1, e + 1])
    cols = np.concatenate([e, e + 1, e, e + 1])
    one = np.ones(n_el)
    Kv = np.concatenate([one, -one, -one, one]) / (2 * h)
    Mv = np.concatenate([2 * one, one, one, 2 * one]) * h / 6
    Vv = np.tile(0.5 * xm**2, 4) * Mv
    n = n_el + 1
    K = sp.coo_matrix((Kv, (rows, cols)), shape=(n, n)).tocsr()
    M = sp.coo_matrix((Mv, (rows, cols)), shape=(n, n)).tocsr()
    V = sp.coo_matrix((Vv, (rows, cols)), shape=(n, n)).tocsr()
    inner = np.arange(1, n - 1)
    A = (K + V)[inner][:, inner].toarray()
    B = M[inner][:, inner].toarray()
    return la.eigh(A, B, eigvals_only=True)[:n_levels]
```
The box $[-8, 8]$ is wide enough that the low-lying eigenfunctions, which decay like $e^{-x^2/2}$, are negligible at
the walls, so the only error left is the discretisation error, which falls like $h^2$. The same code with a
different $V$ gives the bound states of any 1D potential: a quantum well, a double well, or a 1D model of an
atom. In 3D the matrices come from tetrahedral meshes of a nanostructure, and the eigenproblem is solved with
shift-invert Lanczos or LOBPCG.
:::
:::

:::summary
- FEM starts from the **weak form** $a(u, v) = \ell(v)$: only first derivatives, Neumann conditions **natural**, Dirichlet conditions **essential**, and for symmetric problems an equivalent energy minimisation.
- The **Galerkin** method on a mesh with local basis functions gives a sparse $K\mathbf U = \mathbf F$, assembled element by element; vectorised assembly is one COO call.
- **Céa's lemma**: the FEM solution is the best approximation in the energy norm, so errors follow interpolation theory: $O(h^p)$ for gradients and $O(h^{p+1})$ in $L^2$ for degree $p$, if the solution is smooth.
- Singularities (re-entrant corners, cracks) and unaligned material interfaces cap the rate; **align meshes with interfaces** and use **adaptive refinement**.
- The **mass matrix** brings time dependence and generalised eigenproblems; consistent masses give eigenvalue upper bounds, lumped masses give cheap diagonal systems.
- Verify with manufactured solutions on your real meshes, then validate against experiment; production work uses FEniCS, Firedrake, deal.II, MFEM or similar with AMG-preconditioned Krylov solvers.
:::
