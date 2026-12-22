---
title: "Differentiable simulation with JAX"
minutes: 115
objectives:
  - "Explain forward-mode and reverse-mode automatic differentiation, their costs, and why reverse mode gives a gradient for the price of a few simulations"
  - "Implement dual numbers and a small reverse-mode tape, and check gradients against finite differences"
  - "Write JAX code with `grad`, `jit`, `vmap` and `lax.scan`, and recognise its functional rules and pitfalls"
  - "Derive and implement adjoint (implicit) gradients through linear and nonlinear solvers"
  - "Differentiate through time stepping, manage its memory cost with checkpointing, and solve small inverse problems with gradient-based optimisation"
---

A laboratory measures the temperature at twenty points along a multilayer thermal barrier coating while it is
heated, and wants to know the conductivity of each of its eight layers. A simulation predicts the temperatures
from the conductivities in a few milliseconds; the question runs the other way. If you can compute the gradient of
the mismatch between simulation and measurement with respect to all eight conductivities, an optimiser finds them
in a few dozen simulations. With finite differences, each gradient costs nine simulations; for a conductivity
*field* with a million unknowns it would cost a million. **Automatic differentiation** (AD) and its continuous
cousin, the **adjoint method**, compute that gradient for the price of about one extra simulation, however many
parameters there are. This idea trains neural networks with billions of weights, fits machine-learned interatomic
potentials to forces, assimilates observations into weather forecasts, and designs photonic devices and
heat sinks. This lesson shows how it works from the inside, and how **JAX**, a Python library that makes NumPy-style
code differentiable and compiles it for CPUs, GPUs and TPUs, packages it.

JAX itself cannot run in this page's browser Python, so its code appears in plain boxes with the output it
prints. Everything else, including the algorithms JAX uses internally, runs here in NumPy.

## Why gradients, and why not finite differences?

A simulation is a function $\mathbf p \mapsto J(\mathbf p)$ from parameters (conductivities, a potential's
coefficients, an initial state, a shape) to a scalar objective (a misfit to data, a peak temperature, an energy).
Gradient-based optimisers such as L-BFGS need $\nabla J$, and so do sensitivity analysis and Bayesian methods such
as Hamiltonian Monte Carlo.

The obvious approach, **finite differences**, has two problems.

1. **Cost:** a central difference needs $2n$ simulations for $n$ parameters.
2. **Accuracy:** the error of $(J(p + h) - J(p - h))/(2h)$ is about $h^2|J'''|/6$ (truncation) plus
   $\varepsilon|J|/h$ (rounding, with $\varepsilon \approx 10^{-16}$). The best $h$ is around $\varepsilon^{1/3}$ and gives
   only about ten correct digits, fewer if the simulation itself is solved to a tolerance.

```python run
import numpy as np

f = lambda x: np.exp(np.sin(x)) * x**2
df = lambda x: np.exp(np.sin(x)) * (np.cos(x) * x**2 + 2 * x)      # by hand
x0 = 1.3
for h in [1e-1, 1e-3, 1e-5, 1e-7, 1e-9, 1e-11]:
    fwd = (f(x0 + h) - f(x0)) / h
    ctr = (f(x0 + h) - f(x0 - h)) / (2 * h)
    print(f"h = {h:.0e}: forward error {abs(fwd - df(x0)):.1e}, central error {abs(ctr - df(x0)):.1e}")
```

The errors first fall (truncation shrinks) and then rise again (rounding takes over): no step size gives full
precision. Finite differences remain indispensable for one thing, **checking** gradients computed another way, in
a few random directions.

**Automatic differentiation** computes derivatives of the program *exactly* (to rounding), by applying the chain
rule to every elementary operation the program executes. It is neither symbolic differentiation (which manipulates
formulas and can blow up in size) nor numerical differentiation. It comes in two modes.

## Forward mode: dual numbers

Carry, alongside every value $a$, its derivative $\dot a$ with respect to one chosen input direction, and propagate
both through every operation: $(a, \dot a) + (b, \dot b) = (a + b, \dot a + \dot b)$,
$(a, \dot a)(b, \dot b) = (ab, \dot a b + a\dot b)$, $\sin(a, \dot a) = (\sin a, \dot a\cos a)$, and so on. These pairs are
**dual numbers**, $a + \dot a\,\epsilon$ with $\epsilon^2 = 0$. Seeding the inputs with a direction $\mathbf v$ gives
the **Jacobian-vector product** (JVP) $J\mathbf v$ in one pass, at a cost of a small constant times the cost of the
function. For $n$ inputs and one output, the full gradient takes $n$ passes: forward mode is ideal for few inputs
and many outputs.

```python run
import numpy as np

class Dual:
    def __init__(self, val, dot=0.0):
        self.val, self.dot = val, dot
    def __add__(self, o):
        o = o if isinstance(o, Dual) else Dual(o)
        return Dual(self.val + o.val, self.dot + o.dot)
    __radd__ = __add__
    def __mul__(self, o):
        o = o if isinstance(o, Dual) else Dual(o)
        return Dual(self.val * o.val, self.dot * o.val + self.val * o.dot)
    __rmul__ = __mul__
    def __pow__(self, k):                       # integer or real constant power
        return Dual(self.val ** k, k * self.val ** (k - 1) * self.dot)

def sin(a): return Dual(np.sin(a.val), np.cos(a.val) * a.dot)
def exp(a): return Dual(np.exp(a.val), np.exp(a.val) * a.dot)

f = lambda x: exp(sin(x)) * x**2
y = f(Dual(1.3, 1.0))                            # seed dx/dx = 1
exact = np.exp(np.sin(1.3)) * (np.cos(1.3) * 1.3**2 + 2 * 1.3)
print(f"f(1.3) = {y.val:.15f}, f'(1.3) by dual numbers = {y.dot:.15f}")
print(f"error against the hand-derived derivative: {abs(y.dot - exact):.1e}")
```

Exact to the last digit, with no step size to choose. Forward mode is also how you differentiate a time integrator
with respect to a handful of parameters: run the simulation once with dual numbers, and the sensitivities come out
alongside the state.

## Reverse mode: tapes, adjoints and the cheap gradient principle

For one output and many inputs (a misfit as a function of a million conductivities, a loss as a function of a
billion weights) you want the transpose: the **vector-Jacobian product** (VJP) $\bar{\mathbf y}^T J$. **Reverse
mode** records the operations of the forward run on a **tape** (the computational graph), then walks it backwards,
propagating **adjoints** $\bar a = \partial J/\partial a$ from the output to the inputs with the chain rule: for
$c = ab$, $\bar a \mathrel{+}= \bar c\,b$ and $\bar b \mathrel{+}= \bar c\,a$.

The **cheap gradient principle** (Baur and Strassen; Griewank) says the whole gradient costs at most a small constant
(about 3 to 5) times one function evaluation, *independent of the number of inputs*. The catch is **memory**: the
backward pass needs the intermediate values of the forward pass, so reverse mode stores them all, or recomputes
them (section 6). Backpropagation in neural networks is reverse-mode AD.

```python run
import numpy as np

class Var:
    """A scalar that records how it was computed, for reverse-mode AD."""
    def __init__(self, val, parents=()):
        self.val, self.parents, self.grad = val, parents, 0.0
    def __add__(self, o):
        o = o if isinstance(o, Var) else Var(o)
        return Var(self.val + o.val, [(self, 1.0), (o, 1.0)])
    __radd__ = __add__
    def __mul__(self, o):
        o = o if isinstance(o, Var) else Var(o)
        return Var(self.val * o.val, [(self, o.val), (o, self.val)])
    __rmul__ = __mul__
    def __sub__(self, o):
        return self + (-1.0) * o
    def backward(self):
        order, seen = [], set()
        def visit(v):                              # topological order of the graph
            if id(v) not in seen:
                seen.add(id(v))
                for p, _ in v.parents:
                    visit(p)
                order.append(v)
        visit(self)
        self.grad = 1.0
        for v in reversed(order):                  # chain rule, output to inputs
            for p, local in v.parents:
                p.grad += v.grad * local

# Energy of a chain of springs: E = sum_i 0.5 * k * (x[i+1] - x[i] - 1)^2, gradient w.r.t. all positions
rng = np.random.default_rng(0)
x_vals = np.cumsum(1 + 0.1 * rng.standard_normal(6))
xs = [Var(v) for v in x_vals]
E = Var(0.0)
for a, b in zip(xs[:-1], xs[1:]):
    s = b - a - 1.0
    E = E + 0.5 * 2.0 * s * s                      # spring constant k = 2
E.backward()
grad_ad = np.array([v.grad for v in xs])
s = np.diff(x_vals) - 1.0
grad_exact = np.zeros(6); grad_exact[:-1] -= 2.0 * s; grad_exact[1:] += 2.0 * s
print("energy:", E.val)
print("reverse-mode gradient:", np.round(grad_ad, 6))
print("max error vs hand-derived:", np.abs(grad_ad - grad_exact).max())
```

One backward sweep gave all six partial derivatives. The forces on the masses are minus this gradient, which is how
machine-learned interatomic potentials get forces that are exactly consistent with their energies.

## JAX: composable transformations of NumPy-style functions

JAX applies these ideas to whole array programs. You write a **pure** function with `jax.numpy` (a near-copy of
the NumPy API), and JAX offers **transformations** that take functions and return new functions:

| Transformation | Returns | Typical use |
|---|---|---|
| `jax.grad(f)` | $\nabla f$ (reverse mode; `f` must return a scalar) | forces, misfit gradients, training |
| `jax.jvp`, `jax.vjp`, `jax.jacfwd`, `jax.jacrev`, `jax.hessian` | JVPs, VJPs, Jacobians, Hessians | sensitivities, Newton methods |
| `jax.jit(f)` | `f` compiled with XLA for CPU, GPU or TPU | speed: fuses array operations into kernels |
| `jax.vmap(f)` | `f` vectorised over a batch axis | many configurations or parameter sets at once |
| `jax.lax.scan` | a compiled loop with a carried state | time stepping, recurrences |

They compose: `jax.jit(jax.vmap(jax.grad(energy)))` gives a compiled function computing forces for a batch of
structures. Here are Lennard-Jones energies and forces:

```python
import jax
import jax.numpy as jnp
jax.config.update("jax_enable_x64", True)          # JAX defaults to 32-bit floats

def lj_energy(pos):                                # pos: (N, 3), reduced units
    d = pos[:, None, :] - pos[None, :, :]
    r2 = jnp.sum(d**2, axis=-1)
    i, j = jnp.triu_indices(pos.shape[0], k=1)     # each pair once
    inv6 = 1.0 / r2[i, j] ** 3
    return jnp.sum(4.0 * (inv6**2 - inv6))

forces = jax.jit(lambda p: -jax.grad(lj_energy)(p))

pos = jnp.array([[0.0, 0.0, 0.0], [1.12, 0.0, 0.0], [0.56, 0.97, 0.0], [0.56, 0.32, 0.92]])
print("energy:", lj_energy(pos))
print("forces:\n", forces(pos))
print("total force:", forces(pos).sum(axis=0))

batch = pos[None] + 0.01 * jax.random.normal(jax.random.PRNGKey(0), (1000, 4, 3))
energies = jax.vmap(lj_energy)(batch)              # 1000 energies in one call
```

```text
energy: -5.998971628898748
forces:
 [[-0.1835186  -0.10460058  0.0511152 ]
 [ 0.1835186  -0.10460058  0.0511152 ]
 [ 0.          0.11791914  0.17952797]
 [ 0.          0.09128201 -0.28175838]]
total force: [0. 0. 0.]
```

(The total force vanishes, as Newton's third law demands, up to rounding of order $10^{-17}$; the printed digits
agree with the analytic Lennard-Jones forces.) No derivative was written by hand.

JAX's power comes with rules that trip up NumPy users:

- **Pure functions.** Transformations trace the function with abstract values. Side effects (printing, appending to
  a global list, in-place assignment `a[i] = v`) do not do what you expect; use `a.at[i].set(v)`, which returns a new
  array.
- **Tracing and control flow.** Inside `jit`, Python `if` on array values fails, because the value is unknown at
  trace time. Use `jnp.where`, `jax.lax.cond`, `jax.lax.fori_loop` or `lax.scan`. Each new input *shape* triggers a
  recompilation, so keep shapes fixed.
- **Explicit random keys.** There is no global random state; you pass and `split` keys (`jax.random.PRNGKey`,
  counter-based Philox-style generators, as in lesson 5), which makes parallel random numbers reproducible.
- **32-bit by default.** Scientific code usually wants `jax_enable_x64`; without it, a gradient check against
  float64 finite differences fails for reasons that have nothing to do with your code.
- **Non-differentiable points.** `jnp.sqrt(r2)` at $r^2 = 0$, `jnp.abs` at 0 and `jnp.where` branches that produce
  `inf` in the unused branch all give `nan` gradients. Mask the input before the singular operation, not after.

Other frameworks share the ideas: PyTorch (reverse mode, dynamic graphs), Enzyme (AD of compiled LLVM code, for
C, C++, Fortran and Julia), Tapenade and dco/c++ for legacy Fortran and C++ codes, and Julia's Zygote. JAX-MD and
JAX-FEM are differentiable molecular dynamics and finite-element libraries built on JAX.

## Differentiating through solvers: the adjoint method

Most simulations end in a solve: find $\mathbf u$ with $A(\mathbf p)\mathbf u = \mathbf f$ (lessons 1 to 4), or a
nonlinear $G(\mathbf u, \mathbf p) = 0$ by Newton's method. You could let AD record every iteration of CG or Newton,
but that is wasteful (memory grows with the iterations) and differentiates the *algorithm*, including its rounding and
stopping tolerance, rather than the *solution*. The **implicit function theorem** does better. Differentiate
$A\mathbf u = \mathbf f$ with respect to $p_i$: $A\,\partial_i\mathbf u = -(\partial_i A)\mathbf u$. For an objective
$J(\mathbf u)$,

$$
\frac{dJ}{dp_i} = \nabla_{\mathbf u}J^T\,\partial_i\mathbf u = -\boldsymbol\lambda^T(\partial_i A)\,\mathbf u,
\qquad\text{where}\qquad A^T\boldsymbol\lambda = \nabla_{\mathbf u}J .
$$

One extra solve with the transposed matrix, the **adjoint equation**, gives the derivative with respect to *every*
parameter: each $dJ/dp_i$ is then just a sparse product. This is reverse-mode AD applied at the level of the linear
algebra, and the same formula with $\partial G/\partial\mathbf u$ in place of $A$ handles nonlinear problems. JAX
exposes it as `jax.lax.custom_linear_solve` (its sparse `cg` and `gmres` are differentiated this way), and
`jax.custom_vjp` lets you attach an adjoint rule to any function, for instance a call into an external solver.

:::example Recovering layer conductivities from temperature measurements
**Problem.** A coating of unit thickness has eight layers of unknown conductivity $k_1, \dots, k_8$, uniform heating
$f = 50$, and both faces held at temperature 0. Twenty sensors record the temperature with 0.2 percent noise. Recover
the conductivities by minimising $J = \tfrac12\sum_s (u(x_s) - d_s)^2$ with L-BFGS, with gradients from the adjoint
method.

**Plan.** Use the linear finite elements of lesson 4: the stiffness matrix is *linear* in the layer conductivities,
$K = \sum_l k_l K_l$, where $K_l$ is assembled with conductivity 1 in layer $l$ and 0 elsewhere. Then
$\partial K/\partial k_l = K_l$, and $dJ/dk_l = -\boldsymbol\lambda^T K_l\mathbf u$. Optimise over $\log k_l$ to keep the
conductivities positive (chain rule: multiply by $k_l$). Check the gradient against finite differences first.

**Solution.**

1. Assemble the eight matrices $K_l$ once.
2. For a given $\log\mathbf k$: solve $K\mathbf u = \mathbf F$, form the residual at the sensors, solve
   $K^T\boldsymbol\lambda = \nabla_{\mathbf u}J$, and compute the eight derivatives.
3. Verify against central differences, then call `scipy.optimize.minimize` with `jac=True`.

```python run
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.optimize import minimize

n_el, n_layers = 200, 8
x = np.linspace(0, 1, n_el + 1); h = 1 / n_el
layer = np.minimum((0.5 * (x[:-1] + x[1:]) * n_layers).astype(int), n_layers - 1)
e = np.arange(n_el)

def stiffness(k_elem):                        # P1 elements, interior nodes only (u = 0 at both ends)
    v = k_elem / h
    K = sp.coo_matrix((np.concatenate([v, -v, -v, v]),
                       (np.concatenate([e, e, e + 1, e + 1]), np.concatenate([e, e + 1, e, e + 1]))),
                      shape=(n_el + 1, n_el + 1)).tocsr()
    return K[1:-1][:, 1:-1]

K_layers = [stiffness((layer == l).astype(float)) for l in range(n_layers)]
F = np.full(n_el - 1, 50.0 * h)
sensors = np.arange(9, n_el - 1, 10)              # 20 sensor nodes

def solve(logk):
    K = sum(k * Kl for k, Kl in zip(np.exp(logk), K_layers)).tocsc()
    return K, spla.spsolve(K, F)

k_true = np.array([1.0, 2.0, 5.0, 3.0, 1.0, 0.5, 2.0, 4.0])
rng = np.random.default_rng(0)
data = solve(np.log(k_true))[1][sensors] * (1 + 0.002 * rng.standard_normal(len(sensors)))

def misfit_and_gradient(logk):
    K, u = solve(logk)
    r = u[sensors] - data
    J = 0.5 * r @ r
    dJdu = np.zeros_like(u); dJdu[sensors] = r
    lam = spla.spsolve(K.T.tocsc(), dJdu)                       # ONE adjoint solve
    dJdk = np.array([-(lam @ (Kl @ u)) for Kl in K_layers])     # all 8 derivatives
    return J, dJdk * np.exp(logk)                                # chain rule for log k

p0 = np.zeros(n_layers)                                          # initial guess: k = 1 everywhere
J0, g = misfit_and_gradient(p0)
eps = 1e-6
g_fd = np.array([(misfit_and_gradient(p0 + eps * d)[0] - misfit_and_gradient(p0 - eps * d)[0]) / (2 * eps)
                 for d in np.eye(n_layers)])
print(f"gradient check: max relative difference {np.abs(g - g_fd).max() / np.abs(g).max():.1e}")

res = minimize(misfit_and_gradient, p0, jac=True, method="L-BFGS-B")
print(f"L-BFGS: {res.nit} iterations, {res.nfev} forward+adjoint solves, final misfit {res.fun:.2e}")
print("true k     :", k_true)
print("recovered k:", np.round(np.exp(res.x), 2))
```

**Check.** The adjoint gradient agrees with finite differences to about seven digits (the remaining difference is
the finite-difference error). The optimiser needs about fifty forward-plus-adjoint solves. Most layers are recovered
within a few percent, but the fourth comes out 27 percent too high and its neighbours 5 to 10 percent off, although
the data are only 0.2 percent noisy. The problem is **ill-posed**: the temperatures depend on the layers mainly
through their combined thermal resistance, so raising one layer's conductivity while lowering a neighbour's fits
the data almost equally well, and small noise becomes large parameter errors. Real inversions add **regularisation** (a penalty on roughness or on distance from
prior knowledge) and quantify the remaining uncertainty, for instance with the Bayesian MCMC of lesson 5, where these
same gradients drive Hamiltonian Monte Carlo.
:::

## Differentiating through time: backpropagation, memory and checkpointing

A time-stepping simulation $\mathbf u_{n+1} = \Phi(\mathbf u_n, \mathbf p)$ for $n = 0, \dots, N-1$ with objective
$L(\mathbf u_N)$ is a long composition of functions, and reverse mode runs it backwards:

$$
\boldsymbol\lambda_N = \nabla L(\mathbf u_N),\qquad
\boldsymbol\lambda_n = \Big(\frac{\partial\Phi}{\partial\mathbf u}\Big|_{\mathbf u_n}\Big)^T\boldsymbol\lambda_{n+1},\qquad
\frac{dL}{d\mathbf p} = \sum_{n=0}^{N-1}\boldsymbol\lambda_{n+1}^T\frac{\partial\Phi}{\partial\mathbf p}\Big|_{\mathbf u_n} ,
$$

and $\boldsymbol\lambda_0 = dL/d\mathbf u_0$ is the gradient with respect to the initial state, which is what weather
centres use (as **4D-Var**) to find the initial atmosphere most consistent with a day of observations. Two practical
issues dominate.

**Memory.** The backward sweep visits $\mathbf u_{N-1}, \dots, \mathbf u_0$ in reverse order, so naively all $N$ states
are stored: a 3D simulation with $10^4$ steps of a gigabyte each will not fit. **Checkpointing** stores only some
states and recomputes the others from the nearest checkpoint during the backward sweep. With $\sqrt N$ checkpoints the
memory is $O(\sqrt N)$ and the extra work one more forward run; Griewank's **binomial checkpointing** (the Revolve
algorithm) is optimal and needs only $O(\log N)$ memory for $O(N\log N)$ work. In JAX you mark a step function with
`jax.checkpoint` and `lax.scan` does the rest.

**Stability.** The backward recurrence multiplies by the transposed Jacobian of each step. For a chaotic system
(turbulence, long molecular dynamics) the adjoint grows exponentially, and the gradient of a long-time quantity is
dominated by noise; methods such as least-squares shadowing or ensemble averaging of short-window gradients are
research topics. For dissipative systems such as diffusion, the adjoint is as well behaved as the forward problem.

:::example Fitting diffusion and trapping rates to a final profile
**Problem.** A dopant profile evolves by $u_t = Du_{xx} - ku$ (diffusion with first-order trapping) on $(0, 1)$, with
$u = 0$ at both ends and a Gaussian initial profile. We observe the profile at $t = 0.01$ with noise, and want $D$ and
$k$. Compute the gradient of $L = \tfrac12\|\mathbf u_N - \mathbf d\|^2$ by a hand-written backward sweep through 500
explicit Euler steps, check it, and fit.

**Plan.** One step is $\mathbf u_{n+1} = B\mathbf u_n$ with $B = (1 - k\Delta t)I - \frac{D\Delta t}{h^2}T$, so
$\partial\Phi/\partial D = -\frac{\Delta t}{h^2}T\mathbf u_n$, $\partial\Phi/\partial k = -\Delta t\,\mathbf u_n$, and the
backward recurrence is $\boldsymbol\lambda_n = B^T\boldsymbol\lambda_{n+1}$. Store all states (they are small here).
Keep $D$ within the explicit stability limit with bounds in the optimiser.

**Solution.**

```python run
import numpy as np
import scipy.sparse as sp
from scipy.optimize import minimize

N = 99; h = 1 / (N + 1); x = np.arange(1, N + 1) * h
T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N), format="csr")
dt, steps = 2e-5, 500
u0 = np.exp(-200 * (x - 0.3) ** 2)

def forward(p):
    D, k = p
    B = (1 - k * dt) * sp.identity(N, format="csr") - (D * dt / h**2) * T
    states = [u0]
    for _ in range(steps):
        states.append(B @ states[-1])
    return B, states

D_true, k_true = 0.8, 3.0
data = forward((D_true, k_true))[1][-1] + 0.001 * np.random.default_rng(1).standard_normal(N)

def loss_and_grad(p):
    B, states = forward(p)
    r = states[-1] - data
    lam = r.copy()                                   # lambda_N
    gD = gk = 0.0
    for n in range(steps - 1, -1, -1):               # backward sweep
        gD += lam @ (-(dt / h**2) * (T @ states[n]))
        gk += lam @ (-dt * states[n])
        lam = B.T @ lam                              # lambda_n
    return 0.5 * r @ r, np.array([gD, gk])

p0 = np.array([0.3, 0.5])
L0, g = loss_and_grad(p0)
g_fd = np.array([(loss_and_grad(p0 + 1e-6 * d)[0] - loss_and_grad(p0 - 1e-6 * d)[0]) / 2e-6 for d in np.eye(2)])
print(f"loss at p0 = {L0:.8f}, adjoint gradient = {g}, finite differences = {g_fd}")
print(f"stability: r = D dt / h^2 at the upper bound D = 2.4 is {2.4 * dt / h**2:.2f} (must be <= 0.5)")
res = minimize(loss_and_grad, p0, jac=True, method="L-BFGS-B", bounds=[(0.01, 2.4), (0.0, 20.0)])
print(f"fitted D = {res.x[0]:.4f} (true {D_true}), k = {res.x[1]:.3f} (true {k_true}) in {res.nit} iterations")
```

**Check.** Adjoint and finite-difference gradients agree to eight digits, and the fit recovers both rates
within the noise, in about a dozen iterations. The memory held 501 states; for a 3D problem you would checkpoint.
:::

The same computation in JAX, with `lax.scan` for the loop and `jax.grad` for the backward sweep (using the same `u0`
and `data` as above, passed in as arrays):

```python
import jax
import jax.numpy as jnp
jax.config.update("jax_enable_x64", True)

def loss(p, u0, data, dt=2e-5, h=0.01, steps=500):
    D, k = p
    def step(u, _):
        up = jnp.pad(u, 1)                                   # zero Dirichlet values at both ends
        lap = up[2:] - 2 * up[1:-1] + up[:-2]
        return u + D * dt / h**2 * lap - k * dt * u, None
    uN, _ = jax.lax.scan(jax.checkpoint(step), u0, None, length=steps)
    return 0.5 * jnp.sum((uN - data) ** 2)

value_and_grad = jax.jit(jax.value_and_grad(loss))
print(value_and_grad(jnp.array([0.3, 0.5]), u0, data))
```

```text
(Array(0.22417367, dtype=float64), Array([-1.41810254, -0.0108378 ], dtype=float64))
```

These are the numbers the runnable example printed for the loss and gradient at $p_0$. (`jax.checkpoint` here
recomputes the inside of each step during the backward pass instead of storing its intermediates; for long runs you
would checkpoint groups of steps.) With `jax.vmap` over a batch of `data` arrays the same compiled function fits many
samples at once, and on a GPU the stencil update runs as one fused kernel.

:::warning Common mistakes
1. **Trusting a gradient you have not checked.** Always compare with central differences in a few random
   directions, in double precision, before optimising. A wrong gradient makes L-BFGS stall with confusing messages.
2. **Differentiating through an iterative solver's iterations.** It costs memory per iteration and differentiates
   the stopping tolerance. Use the adjoint (implicit) rule: `custom_linear_solve`, `custom_vjp`, or a hand-written
   adjoint solve.
3. **Forgetting the transpose.** The adjoint equation uses $A^T$ (or $(\partial G/\partial\mathbf u)^T$). For symmetric
   problems this is invisible; for convection, non-symmetric discretisations or Neumann rows like lesson 3's, it is
   a silent bug.
4. **32-bit floats in JAX.** Enable x64 for scientific work, or gradients and solves lose digits.
5. **Side effects and Python control flow inside `jit`.** In-place updates, printing and `if x > 0` on traced values
   do not work; use `.at[].set()`, `jax.debug.print` and `lax.cond`/`jnp.where`.
6. **`nan` gradients from masked singularities.** `jnp.where(r > 0, 1 / r, 0)` still differentiates `1 / r` at $r = 0$.
   Make the input safe first: `r_safe = jnp.where(r > 0, r, 1.0)`.
7. **Ignoring ill-posedness.** An accurate gradient does not make an inverse problem well posed. Add regularisation
   and report uncertainties.
:::

:::quiz Quick check
- q: "A simulation has 10,000 parameters and one scalar output. Roughly how many simulation-equivalents does a full gradient cost with central finite differences, forward-mode AD and reverse-mode AD (or the adjoint method)?"
  options: ["20,000; 10,000; a few", "a few; 10,000; 20,000", "20,000; a few; 10,000", "10,000; 10,000; 10,000"]
  answer: A
  solution: |
    1. Central differences need two runs per parameter: about 20,000.
    2. Forward mode gives one directional derivative per pass: 10,000 passes for the whole gradient.
    3. Reverse mode gives the full gradient of one output in one backward sweep, a small constant times one run: **A**.
- q: "What does the adjoint equation $A^T\\boldsymbol\\lambda = \\nabla_{\\mathbf u}J$ buy you for an objective $J(\\mathbf u(\\mathbf p))$ with $A(\\mathbf p)\\mathbf u = \\mathbf f$?"
  options: ["The solution $\\mathbf u$ itself", "All derivatives $dJ/dp_i = -\\boldsymbol\\lambda^T(\\partial_i A)\\mathbf u$ from one extra solve", "The Hessian of $J$", "A preconditioner for $A$"]
  answer: B
  solution: |
    1. Differentiating the constraint gives $A\,\partial_i\mathbf u = -(\partial_i A)\mathbf u$.
    2. Substituting into $dJ/dp_i = \nabla J^T\partial_i\mathbf u$ and using $\boldsymbol\lambda$ removes $\partial_i\mathbf u$: one transposed solve serves all $i$, **B**.
    3. It gives neither the forward solution, nor second derivatives, nor a preconditioner.
- q: "Which statements about JAX are true? Select all that apply."
  type: multi
  options: ["`jax.grad` requires the function to return a scalar", "Inside `jax.jit`, a Python `if` on the value of a traced array works like in NumPy", "JAX arrays are immutable; updates use `x.at[i].set(v)`", "By default JAX computes in 32-bit floating point"]
  answer: [A, C, D]
  solution: |
    1. A: `grad` computes the gradient of a scalar-valued function; use `jacrev`/`jacfwd` for vector outputs.
    2. B is false: traced values have no concrete value at trace time; use `jnp.where` or `lax.cond`.
    3. C: functional updates return new arrays.
    4. D: enable x64 explicitly for double precision.
- q: "Reverse-mode differentiation of 100,000 explicit time steps stores every state. Which technique reduces the memory to about the square root of the number of steps, at the price of roughly one extra forward run?"
  options: ["Forward-mode AD", "Checkpointing (recomputing states between stored checkpoints)", "Finite differences", "Using float32"]
  answer: B
  solution: |
    1. Store about $\sqrt N$ checkpoints and recompute the states in each segment during the backward sweep: **B**.
    2. Forward mode avoids the storage but costs one pass per parameter; finite differences have the same cost problem and are inaccurate; float32 only halves memory and loses precision.
:::

## Exercises

:::exercise [easy] A finite-difference gradient checker
Write `fd_gradient(f, x, h=1e-6)` that returns the central-difference approximation of the gradient of a scalar
function `f` of a 1D NumPy array `x`.

```python starter
import numpy as np

def fd_gradient(f, x, h=1e-6):
    # your code here
    pass
```

```python tests
import numpy as np
f = lambda x: np.sum(x**3) + x[0] * x[1]
x = np.array([1.0, 2.0, -0.5])
g = fd_gradient(f, x)
assert g.shape == (3,)
assert np.allclose(g, [3 + 2, 12 + 1, 0.75], atol=1e-6), g
assert np.array_equal(x, [1.0, 2.0, -0.5]), "do not modify x"
```

:::solution
```python
import numpy as np

def fd_gradient(f, x, h=1e-6):
    x = np.asarray(x, dtype=float)
    g = np.zeros_like(x)
    for i in range(len(x)):
        e = np.zeros_like(x)
        e[i] = h
        g[i] = (f(x + e) - f(x - e)) / (2 * h)
    return g
```
Each component costs two evaluations, so this is only for testing. In practice you check a gradient in a few random
directions $\mathbf v$: compare $\nabla J\cdot\mathbf v$ with $(J(\mathbf p + h\mathbf v) - J(\mathbf p - h\mathbf v))/(2h)$, which
costs two evaluations whatever the dimension.
:::
:::

:::exercise [easy] Dual numbers
Complete the class `Dual` (value `val`, derivative `dot`) with addition, subtraction and multiplication by Duals or
plain numbers on either side, and write `derivative(f, x)` returning $f'(x)$ by evaluating `f(Dual(x, 1.0))`.

```python starter
class Dual:
    def __init__(self, val, dot=0.0):
        self.val, self.dot = val, dot
    # your code here: __add__, __radd__, __sub__, __rsub__, __mul__, __rmul__

def derivative(f, x):
    # your code here
    pass
```

```python tests
assert abs(derivative(lambda x: 3 * x * x - 2 * x + 1, 2.0) - 10.0) < 1e-12
assert abs(derivative(lambda x: (x - 1) * (x + 1) * x, 3.0) - 26.0) < 1e-12
assert abs(derivative(lambda x: 5 - x * 4, 1.0) + 4.0) < 1e-12
d = Dual(2.0, 1.0) * Dual(3.0, 0.5)
assert abs(d.val - 6.0) < 1e-12 and abs(d.dot - 4.0) < 1e-12, "product rule"
```

:::solution
```python
class Dual:
    def __init__(self, val, dot=0.0):
        self.val, self.dot = val, dot
    @staticmethod
    def _lift(o):
        return o if isinstance(o, Dual) else Dual(o, 0.0)
    def __add__(self, o):
        o = Dual._lift(o)
        return Dual(self.val + o.val, self.dot + o.dot)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual._lift(o)
        return Dual(self.val - o.val, self.dot - o.dot)
    def __rsub__(self, o):
        return Dual._lift(o) - self
    def __mul__(self, o):
        o = Dual._lift(o)
        return Dual(self.val * o.val, self.dot * o.val + self.val * o.dot)
    __rmul__ = __mul__

def derivative(f, x):
    return f(Dual(x, 1.0)).dot
```
Constants are lifted to duals with derivative 0, so `3 * x` uses `__rmul__` and `5 - x` uses `__rsub__`. The
multiplication rule is the product rule; because $\epsilon^2 = 0$, nothing else is needed for polynomials. Adding
`sin`, `exp` and division takes one line each, and that is a complete forward-mode AD system.
:::
:::

:::exercise [medium] Forces are minus the gradient
Write `lj_energy_forces(pos)` for a Lennard-Jones cluster in reduced units, $E = \sum_{i<j}4(r_{ij}^{-12} - r_{ij}^{-6})$,
returning `(E, F)` with `F` of shape `(N, 3)` equal to $-\nabla E$, derived by hand (no finite differences). No
periodic boundaries.

```python starter
import numpy as np

def lj_energy_forces(pos):
    # your code here
    pass
```

```python tests
import numpy as np
pos = np.array([[0, 0, 0], [1.12, 0, 0], [0.56, 0.97, 0], [0.56, 0.32, 0.92]])
E, F = lj_energy_forces(pos)
assert abs(E - (-5.998971628898748)) < 1e-12, E
assert np.abs(F.sum(axis=0)).max() < 1e-12, "the total force must vanish"
g = np.zeros_like(pos)
for a in range(4):
    for c in range(3):
        d = np.zeros_like(pos); d[a, c] = 1e-6
        g[a, c] = (lj_energy_forces(pos + d)[0] - lj_energy_forces(pos - d)[0]) / 2e-6
assert np.abs(F + g).max() < 1e-6, "F must equal minus the gradient of E"
E2, F2 = lj_energy_forces(np.array([[0, 0, 0], [2 ** (1 / 6), 0, 0]]))
assert abs(E2 + 1) < 1e-12 and np.abs(F2).max() < 1e-12, "a dimer at the minimum has E = -1 and no force"
```

:::hint
For a pair, $dE/dr = 4(-12r^{-13} + 6r^{-7})$, and $\partial r/\partial\mathbf r_i = (\mathbf r_i - \mathbf r_j)/r$. So the force on
$i$ from $j$ is $24(2r^{-12} - r^{-6})\,(\mathbf r_i - \mathbf r_j)/r^2$, and $j$ gets the opposite force.
:::

:::solution
```python
import numpy as np

def lj_energy_forces(pos):
    pos = np.asarray(pos, dtype=float)
    d = pos[:, None, :] - pos[None, :, :]            # r_i - r_j
    r2 = np.sum(d**2, axis=-1)
    np.fill_diagonal(r2, np.inf)                     # no self-interaction
    inv6 = 1.0 / r2**3
    E = 0.5 * np.sum(4.0 * (inv6**2 - inv6))         # each pair counted twice
    coef = 24.0 * (2.0 * inv6**2 - inv6) / r2
    F = np.sum(coef[:, :, None] * d, axis=1)
    return E, F
```
Setting the diagonal distances to infinity makes the self terms vanish without special cases. The pair force is
antisymmetric in $i, j$, so the total force is zero, which is Newton's third law and a cheap check for any force
code. Writing this by hand is easy for Lennard-Jones and error-prone for many-body or machine-learned potentials,
which is why those are implemented in AD frameworks and differentiated automatically.
:::
:::

:::exercise [medium] An adjoint gradient for a parametrised linear system
For $A(\mathbf p) = A_0 + \sum_i p_iA_i$ (sparse matrices), $A\mathbf u = \mathbf f$ and $J = \tfrac12\|\mathbf u - \mathbf d\|^2$, write
`adjoint_gradient(A0, As, p, f, d)` returning `(J, grad)` using **one** forward and **one** adjoint solve.

```python starter
import numpy as np
import scipy.sparse.linalg as spla

def adjoint_gradient(A0, As, p, f, d):
    # your code here
    pass
```

```python tests
import numpy as np
import scipy.sparse as sp
n = 60
rng = np.random.default_rng(2)
A0 = sp.diags([-1.0, 3.0, -1.2], [-1, 0, 1], shape=(n, n), format="csr")      # non-symmetric on purpose
As = [sp.diags(rng.uniform(0, 1, n), 0, format="csr"),
      sp.diags([rng.uniform(0, 0.3, n - 1)], [1], format="csr"),
      sp.random(n, n, density=0.05, random_state=3, format="csr") * 0.1]
f = rng.standard_normal(n); d = rng.standard_normal(n); p = np.array([0.5, -0.2, 1.0])
J, g = adjoint_gradient(A0, As, p, f, d)
def Jonly(q):
    u = spla.spsolve((A0 + sum(qi * Ai for qi, Ai in zip(q, As))).tocsc(), f)
    return 0.5 * np.sum((u - d) ** 2)
assert abs(J - Jonly(p)) < 1e-12
g_fd = np.array([(Jonly(p + 1e-6 * e) - Jonly(p - 1e-6 * e)) / 2e-6 for e in np.eye(3)])
assert np.allclose(g, g_fd, rtol=1e-5, atol=1e-8), (g, g_fd)
```

:::hint
Solve $A\mathbf u = \mathbf f$, then $A^T\boldsymbol\lambda = \mathbf u - \mathbf d$ (note the transpose: the test matrix is
not symmetric), then $dJ/dp_i = -\boldsymbol\lambda^T A_i\mathbf u$.
:::

:::solution
```python
import numpy as np
import scipy.sparse.linalg as spla

def adjoint_gradient(A0, As, p, f, d):
    A = (A0 + sum(pi * Ai for pi, Ai in zip(p, As))).tocsc()
    u = spla.spsolve(A, f)
    r = u - d
    J = 0.5 * r @ r
    lam = spla.spsolve(A.T.tocsc(), r)
    grad = np.array([-(lam @ (Ai @ u)) for Ai in As])
    return J, grad
```
The derivative of $\mathbf u$ never appears: the adjoint vector absorbs it. Using $A$ instead of $A^T$ in the second
solve would give the right answer for symmetric matrices and a wrong one here, which is why the test matrix is
deliberately non-symmetric. With a sparse direct solver you can reuse the factorisation of $A$ for the transposed
solve (`splu(A).solve(r, trans="T")`).
:::
:::

:::exercise [hard] The gradient with respect to the initial state
Data assimilation asks for the initial condition that best explains later observations. For the explicit
diffusion step $\mathbf u_{n+1} = \mathbf u_n - r\,T\mathbf u_n$ (with $T = \text{tridiag}(-1, 2, -1)$ and fixed $r$),
write `initial_state_gradient(u0, r, steps, data)` returning `(L, g)` where $L = \tfrac12\|\mathbf u_N - \mathbf{data}\|^2$ and
$\mathbf g = dL/d\mathbf u_0$, computed with a backward sweep (no finite differences, no storage of the states needed:
explain why in a comment).

```python starter
import numpy as np
import scipy.sparse as sp

def initial_state_gradient(u0, r, steps, data):
    # your code here
    pass
```

```python tests
import numpy as np
n = 40
rng = np.random.default_rng(6)
u0 = rng.standard_normal(n); data = rng.standard_normal(n)
L, g = initial_state_gradient(u0, 0.3, 50, data)
def Lonly(v):
    u = v.copy()
    for _ in range(50):
        up = np.concatenate([[0.0], u, [0.0]])
        u = u - 0.3 * (2 * up[1:-1] - up[:-2] - up[2:])
    return 0.5 * np.sum((u - data) ** 2)
assert abs(L - Lonly(u0)) < 1e-10
for k in range(3):
    v = rng.standard_normal(n)
    dd = (Lonly(u0 + 1e-6 * v) - Lonly(u0 - 1e-6 * v)) / 2e-6
    assert abs(g @ v - dd) < 1e-6 * max(1, abs(dd)), "directional derivative mismatch"
```

:::hint
The step is linear, $\mathbf u_{n+1} = B\mathbf u_n$ with $B = I - rT$, so $\mathbf u_N = B^N\mathbf u_0$ and
$dL/d\mathbf u_0 = (B^T)^N(\mathbf u_N - \mathbf{data})$. Run forward to get $\mathbf u_N$, then apply $B^T$ $N$ times.
:::

:::solution
```python
import numpy as np
import scipy.sparse as sp

def initial_state_gradient(u0, r, steps, data):
    n = len(u0)
    T = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n), format="csr")
    B = sp.identity(n, format="csr") - r * T
    u = np.array(u0, dtype=float)
    for _ in range(steps):
        u = B @ u
    res = u - data
    L = 0.5 * res @ res
    lam = res
    for _ in range(steps):
        lam = B.T @ lam
    # The Jacobian dPhi/du = B does not depend on the state (the model is linear),
    # so the backward sweep never needs the stored u_n. For a nonlinear model it would.
    return L, lam
```
The backward sweep is the forward model run with the transposed step operator, backwards in time. For this
symmetric $B$ it is literally the same diffusion, which smooths the misfit: the gradient with respect to the initial
state is a blurred version of the final mismatch, and the high-frequency parts of $\mathbf u_0$ are almost invisible
in the data. That is the ill-posedness of backward diffusion, and why 4D-Var adds a background term that keeps the
estimate close to a prior forecast.
:::
:::

:::exercise [hard] Implicit differentiation through Newton's method
Solve the nonlinear boundary-value problem $-u'' + p\,u^3 = f$ on $(0, 1)$ with $u(0) = u(1) = 0$, discretised with
the three-point stencil on $N$ interior points, by Newton's method. Then compute $dJ/dp$ for
$J = \tfrac12\|\mathbf u - \mathbf d\|^2$ by implicit differentiation: with $G(\mathbf u, p) = A\mathbf u + p\,\mathbf u^3 - \mathbf f = 0$,
solve $(\partial G/\partial\mathbf u)^T\boldsymbol\lambda = \mathbf u - \mathbf d$ and set $dJ/dp = -\boldsymbol\lambda^T\,\partial G/\partial p$.
Write `solve_and_gradient(p, f, d)` returning `(u, J, dJdp)`; `f` and `d` are arrays of length $N$.

```python starter
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def solve_and_gradient(p, f, d):
    # your code here
    pass
```

```python tests
import numpy as np
N = 79
x = np.arange(1, N + 1) / (N + 1)
f = 200 * np.sin(np.pi * x)
d = 10 * np.sin(np.pi * x) * (1 + 0.1 * x)
u, J, g = solve_and_gradient(2.0, f, d)
h = 1 / (N + 1)
up = np.concatenate([[0.0], u, [0.0]])
resid = (2 * up[1:-1] - up[:-2] - up[2:]) / h**2 + 2.0 * u**3 - f
assert np.abs(resid).max() < 1e-8 * np.abs(f).max(), "Newton did not converge"
Jp = solve_and_gradient(2.0 + 1e-6, f, d)[1]
Jm = solve_and_gradient(2.0 - 1e-6, f, d)[1]
assert abs(g - (Jp - Jm) / 2e-6) < 1e-5 * max(1, abs(g)), (g, (Jp - Jm) / 2e-6)
```

:::hint
Newton: start from $\mathbf u = 0$, and repeat $\mathbf u \leftarrow \mathbf u - (A + 3p\,\text{diag}(\mathbf u^2))^{-1}G(\mathbf u)$ until
$\|G\|$ is tiny (a dozen iterations at most). The Jacobian at the solution is exactly the matrix you need for the
adjoint solve, and $\partial G/\partial p = \mathbf u^3$.
:::

:::solution
```python
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

def solve_and_gradient(p, f, d):
    N = len(f)
    h = 1.0 / (N + 1)
    A = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(N, N), format="csc") / h**2
    u = np.zeros(N)
    for _ in range(50):
        G = A @ u + p * u**3 - f
        if np.linalg.norm(G) <= 1e-12 * np.linalg.norm(f):
            break
        Jac = (A + sp.diags(3 * p * u**2)).tocsc()
        u = u - spla.spsolve(Jac, G)
    r = u - d
    J = 0.5 * r @ r
    Jac = (A + sp.diags(3 * p * u**2)).tocsc()
    lam = spla.spsolve(Jac.T.tocsc(), r)
    dJdp = -lam @ (u**3)
    return u, J, dJdp
```
Differentiating $G(\mathbf u(p), p) = 0$ gives $(\partial G/\partial\mathbf u)\,d\mathbf u/dp = -\partial G/\partial p$, and the adjoint
vector turns this into one linear solve with the transposed Jacobian at the converged solution. The Newton
iterations themselves are never differentiated, so the gradient is exact for the discrete solution no matter how
many iterations Newton took or where it started. This is what implicit-differentiation libraries (and JAX's
`custom_root`) do, and it is how you differentiate through a self-consistent field loop in electronic structure
or through an equilibrium in a phase-field model.
:::
:::

:::summary
- Gradients of simulations drive inverse problems, design, potential fitting and Bayesian inference. Finite differences cost $2n$ runs and give about ten digits; use them only to **check** gradients.
- **Forward-mode AD** (dual numbers, JVPs) costs one pass per input direction; **reverse-mode AD** (tapes, VJPs, backpropagation) gives the whole gradient of a scalar for a few times the cost of one run, at the price of memory.
- **JAX** transforms pure NumPy-style functions: `grad`, `jit`, `vmap`, `lax.scan`, `checkpoint`. Respect its rules: immutability, no Python control flow on traced values, explicit random keys, and x64 for science.
- Differentiate **solutions, not solvers**: the **adjoint** (implicit) method gives all parameter derivatives of $J(\mathbf u(\mathbf p))$ from one transposed solve, for linear and nonlinear (Newton) problems.
- Through time stepping, the adjoint runs backwards with transposed step Jacobians; memory is managed by **checkpointing**; chaotic dynamics make long-time gradients unreliable.
- An accurate gradient does not cure **ill-posedness**: regularise inverse problems and quantify their uncertainty.
:::
