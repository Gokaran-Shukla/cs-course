---
title: "Physics-informed learning and neural operators"
minutes: 140
objectives:
  - "Formulate a physics-informed neural network (PINN) loss from a differential equation, its boundary and initial conditions, and data"
  - "Solve forward ODE and PDE problems with a physics-informed random-feature network in NumPy, and judge when PINNs are the right tool"
  - "Recognise ill-posed inverse problems, regularise them, and estimate physical parameters from sparse noisy data"
  - "Explain operator learning (DeepONet, Fourier neural operators), and build miniature neural operators for the heat and Burgers equations"
---

Fifteen thermocouples are scattered over a cooling metal bar, each read once at a different moment. The physics is not in doubt: heat flows by
the diffusion equation $u_t = Du_{xx}$. What you do not know is the diffusivity $D$, and you would like the whole temperature field, not just
fifteen numbers. A generic regression of the readings knows nothing about diffusion; a classical solver needs $D$ before it can run. Next
week a different question arrives: the same bar will be heated in thousands of different ways, and each simulation takes a minute; can you
learn the map from heating pattern to temperature field once, and then answer each case in a millisecond? These are the two ideas of this
lesson. **Physics-informed learning** puts a known equation into the training loss, so that sparse data and physics constrain the model
together. **Operator learning** learns the solution map of an equation, from functions to functions, so that a trained network replaces a
solver. Both are powerful, both are oversold, and by the end you will know which problems each one actually solves.

## The equation as a loss

Suppose a field $u(\mathbf x, t)$ obeys a differential equation $\mathcal N[u; \lambda] = 0$ in a domain $\Omega$, with boundary and initial
conditions $\mathcal B[u] = g$, and possibly unknown parameters $\lambda$. A **physics-informed neural network** (PINN) represents $u$ by a
network $u_\theta(\mathbf x, t)$ and minimises

$$
\mathcal L(\theta, \lambda) = \underbrace{\frac{w_r}{N_r}\sum_{i=1}^{N_r}\big|\mathcal N[u_\theta; \lambda](\mathbf x_i, t_i)\big|^2}_{\text{residual at collocation points}}
+ \underbrace{\frac{w_b}{N_b}\sum_{j}\big|\mathcal B[u_\theta](\mathbf x_j, t_j) - g_j\big|^2}_{\text{boundary and initial conditions}}
+ \underbrace{\frac{w_d}{N_d}\sum_{k}\big|u_\theta(\mathbf x_k, t_k) - y_k\big|^2}_{\text{measurements}} .
$$

The **collocation points** $(\mathbf x_i, t_i)$ are simply points scattered through the domain where the equation is enforced; no mesh is
needed. The derivatives in $\mathcal N$ (such as $u_t$ and $u_{xx}$) are derivatives of the network with respect to its *inputs*, computed by
automatic differentiation. In PyTorch (not runnable here) a heat-equation residual looks like this:

```python
xt = torch.rand(2000, 2, requires_grad=True)                 # collocation points (x, t)
u = net(xt)
du = torch.autograd.grad(u.sum(), xt, create_graph=True)[0]  # (u_x, u_t)
u_x, u_t = du[:, 0], du[:, 1]
u_xx = torch.autograd.grad(u_x.sum(), xt, create_graph=True)[0][:, 0]
loss_residual = ((u_t - D * u_xx) ** 2).mean()
```

The same loss serves three kinds of problem:

* **Forward problems**: the equation, parameters and boundary data are known; the loss has no data term and the network is the solution.
* **Data assimilation**: the equation is known but the boundary or initial data are incomplete; sparse measurements fill the gap.
* **Inverse problems**: parameters $\lambda$ (a diffusivity, a reaction rate, a spatially varying conductivity) are unknown and trained
  together with $\theta$ from measurements.

Neural networks bring three things here: a smooth, mesh-free representation; derivatives of any order by automatic differentiation; and an easy
way to mix equations with scattered data. They also bring a hard, non-convex optimisation problem whose terms can differ in scale by orders of
magnitude. We return to that after seeing a PINN work.

## A physics-informed network you can solve exactly

To keep everything in NumPy and avoid a long training run, use a network with one hidden layer whose hidden weights are **random and fixed**:

$$
u(t) = \sum_{j=1}^{H} v_j \tanh(w_j t + b_j).
$$

Only the output weights $\mathbf v$ are learned. Every derivative of $u$ is then *linear* in $\mathbf v$, because
$\frac{d}{dt}\tanh(wt + b) = w\,(1 - \tanh^2)$ and $\frac{d^2}{dt^2}\tanh(wt + b) = -2w^2\tanh\,(1 - \tanh^2)$. For a **linear** differential
equation, the residual at every collocation point, and every boundary condition, is a linear function of $\mathbf v$, so the whole PINN loss is a
linear least-squares problem, solved in one step. This is the **random-feature** (or "extreme learning machine") PINN. It is a genuine method in
its own right, and the cleanest way to see the physics-informed idea without the optimisation noise. For nonlinear equations, or to train the
hidden weights too, you would minimise the same loss by gradient descent or L-BFGS.

Try it on a damped harmonic oscillator, $u'' + 2\zeta\omega u' + \omega^2 u = 0$ with $u(0) = 1$, $u'(0) = 0$, $\omega = 2$, $\zeta = 0.1$, on $0 \le t \le 10$:

```python run
import numpy as np

rng = np.random.default_rng(0)
omega, zeta, T, H = 2.0, 0.1, 10.0, 300
w = rng.normal(scale=2.0, size=H)
b = rng.uniform(-1, 1, size=H) * np.abs(w) * T          # place the tanh steps throughout [0, T]

def features(t):
    th = np.tanh(np.outer(t, w) + b)
    s = 1 - th**2
    return th, w * s, -2 * w**2 * th * s                  # u, u', u'' feature matrices

tc = np.linspace(0, T, 600)                               # collocation points
P, dP, d2P = features(tc)
residual_rows = d2P + 2 * zeta * omega * dP + omega**2 * P
P0, dP0, _ = features(np.array([0.0]))
A = np.vstack([residual_rows, 10 * P0, 10 * dP0])         # weight the initial conditions
rhs = np.concatenate([np.zeros(len(tc)), [10.0], [0.0]])
v, *_ = np.linalg.lstsq(A, rhs, rcond=1e-12)

wd = omega * np.sqrt(1 - zeta**2)
exact = lambda t: np.exp(-zeta * omega * t) * (np.cos(wd * t) + zeta * omega / wd * np.sin(wd * t))
tt = np.linspace(0, T, 1001)
u = features(tt)[0] @ v
print(f"max error of the PINN on [0, {T:.0f}]: {np.abs(u - exact(tt)).max():.2e}")
print(f"rms residual at the collocation points: {np.sqrt(np.mean((residual_rows @ v) ** 2)):.2e}")
for t0 in [0.0, 2.5, 5.0, 10.0]:
    print(f"  u({t0:4.1f}) = {(features(np.array([t0]))[0] @ v)[0]: .6f}   exact {exact(t0): .6f}")
```

No data were used, only the equation and two initial conditions, and the network reproduces the decaying oscillation to about ten digits:
for a smooth solution of a linear ODE, a few hundred well-placed features are an excellent basis.

:::example A PINN for the heat equation
**Problem.** Solve $u_t = Du_{xx}$ on $0 \le x \le 1$, $0 \le t \le 1$ with $D = 0.1$, $u(0, t) = u(1, t) = 0$ and
$u(x, 0) = \sin\pi x + \tfrac12\sin 3\pi x$, using a physics-informed random-feature network in $(x, t)$, and compare with the exact solution
$u = \sin(\pi x)e^{-D\pi^2t} + \tfrac12\sin(3\pi x)e^{-9D\pi^2t}$.

**Plan.** Features $\tanh(w_x x + w_t t + b)$ give $u$, $u_t$ (factor $w_t$) and $u_{xx}$ (factor $-2w_x^2\tanh$) in closed form. Stack residual rows at 2,000
random collocation points, initial-condition rows at 100 points and boundary rows at 100 points (weighted by 10), and solve by least squares.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
D, T, H = 0.1, 1.0, 400
exact = lambda x, t: np.sin(np.pi * x) * np.exp(-D * np.pi**2 * t) + 0.5 * np.sin(3 * np.pi * x) * np.exp(-9 * D * np.pi**2 * t)
Wx, Wt, B = rng.normal(scale=6.0, size=H), rng.normal(scale=3.0, size=H), rng.uniform(-6, 6, size=H)

def features(x, t):
    th = np.tanh(np.outer(x, Wx) + np.outer(t, Wt) + B)
    s = 1 - th**2
    return th, s * Wt, -2 * th * s * Wx**2                # u, u_t, u_xx feature matrices

xc, tc = rng.uniform(0, 1, 2000), rng.uniform(0, T, 2000)
P, Pt, Pxx = features(xc, tc)
x0 = np.linspace(0, 1, 100)
tb = np.linspace(0, T, 50)
rows = [Pt - D * Pxx,                                     # PDE residual
        10 * features(x0, np.zeros(100))[0],              # initial condition
        10 * features(np.zeros(50), tb)[0],               # boundary x = 0
        10 * features(np.ones(50), tb)[0]]                # boundary x = 1
rhs = [np.zeros(2000), 10 * exact(x0, 0 * x0), np.zeros(50), np.zeros(50)]
v, *_ = np.linalg.lstsq(np.vstack(rows), np.concatenate(rhs), rcond=1e-10)

xg, tg = np.meshgrid(np.linspace(0, 1, 51), np.linspace(0, T, 21))
err = features(xg.ravel(), tg.ravel())[0] @ v - exact(xg.ravel(), tg.ravel())
print(f"max error over the space-time grid: {np.abs(err).max():.2e}  (solution values are of order 1)")
print(f"rms PDE residual at the collocation points: {np.sqrt(np.mean(((Pt - D * Pxx) @ v) ** 2)):.2e}")
for t in [0.0, 0.5, 1.0]:
    xs = np.array([0.25, 0.5])
    print(f"t = {t}: PINN {np.round(features(xs, t + 0 * xs)[0] @ v, 4)}, exact {np.round(exact(xs, t), 4)}")
```

1. 2,200 linear equations in 400 unknowns are solved in one least-squares step.
2. The error over the whole space-time grid is a few parts in $10^4$; the residual is equally small.

**Check.** The fast mode $\sin 3\pi x$ decays nine times faster than the slow one, and the network captures both. A finite-difference
solver would reach the same accuracy at a fraction of the cost: for a *forward* problem on a simple domain, classical methods (sci-300, sci-400)
are faster and come with error estimates. PINNs earn their place when data must be combined with the equation, when the geometry is awkward to
mesh, or when parameters are unknown, as in the inverse problem below.
:::

Training PINNs with gradient descent, which you need for nonlinear equations and deep networks, is notoriously delicate. The known failure modes
are worth naming:

* **Loss balancing.** Residual, boundary and data terms have different units and scales; a poorly weighted boundary term is simply ignored.
  Adaptive weighting schemes and hard constraints (building the boundary conditions into the network, for example $u = x(1 - x)\,\mathrm{NN}(x, t)$)
  help.
* **Spectral bias.** Networks learn smooth, low-frequency components first; solutions with sharp fronts, boundary layers or high frequencies
  converge very slowly. Fourier-feature inputs help.
* **Causality.** For long time intervals, the optimiser can fit later times before earlier ones have converged, producing a smooth solution that
  satisfies the equation nowhere useful. Training in time windows, or weighting residuals by time, restores causality.
* **Stiffness and cost.** Every training step evaluates higher derivatives at thousands of points; a PINN for a forward problem is usually much
  slower than a well-chosen classical solver at equal accuracy.

## Inverse problems: estimating what you cannot measure

An **inverse problem** infers causes (parameters, initial states, sources, material properties) from observed effects. Hadamard called a
problem **well-posed** if a solution exists, is unique, and depends continuously on the data; inverse problems usually fail the third condition.
The heat equation shows why. Diffusion damps the Fourier mode $\sin k\pi x$ by $e^{-Dk^2\pi^2t}$; running it *backwards*, to recover the initial
temperature from the final one, multiplies the noise in that mode by $e^{+Dk^2\pi^2t}$. With $D = 0.1$ and $t = 1$, mode 5 is amplified by
$e^{24.7} \approx 5\times10^{10}$: a millikelvin of noise becomes an absurd temperature.

The cure is **regularisation**: add prior knowledge that rules out wild solutions. **Tikhonov regularisation** solves

$$
\hat{\mathbf m} = \arg\min_{\mathbf m}\ \lVert A\mathbf m - \mathbf d\rVert^2 + \lambda\lVert L\mathbf m\rVert^2 ,
$$

where $A$ is the forward model, $\mathbf d$ the data, and $L$ the identity or a derivative operator (penalising roughness). For the backward heat
problem in the sine basis, $A$ is diagonal with entries $a_k = e^{-Dk^2\pi^2t}$, and Tikhonov replaces the naive inverse $1/a_k$ by the **filter**
$a_k/(a_k^2 + \lambda)$, which is close to $1/a_k$ for modes that survived and close to zero for modes drowned by noise. The **Bayesian** reading
(ai-400) is identical: the penalty is a Gaussian prior on $\mathbf m$, $\lambda$ is the ratio of noise variance to prior variance, and the
solution is the posterior mean, which also gives you error bars. A sensible $\lambda$ satisfies the **discrepancy principle**: the residual
$\lVert A\hat{\mathbf m} - \mathbf d\rVert$ should match the expected noise, not fall below it.

```python run
import numpy as np

rng = np.random.default_rng(1)
D, t, K = 0.1, 1.0, 12
k = np.arange(1, K + 1)
a = np.exp(-D * (k * np.pi) ** 2 * t)                     # how much each sine mode survives
m_true = np.zeros(K); m_true[[0, 1, 2, 4]] = [1.0, 0.4, 0.5, -0.3]   # initial temperature, mode amplitudes
noise = 1e-3
d = a * m_true + noise * rng.normal(size=K)              # measured final state, mode by mode

naive = d / a
print("survival factor of each mode:", np.array2string(a, precision=1, separator=", "))
print("naive inversion error   :", f"{np.linalg.norm(naive - m_true):.2e}")
for lam in [1e-8, 1e-6, 1e-4, 1e-2]:
    m_hat = a * d / (a**2 + lam)                          # Tikhonov filter, L = identity
    resid = np.linalg.norm(a * m_hat - d)
    print(f"Tikhonov lambda = {lam:.0e}: error {np.linalg.norm(m_hat - m_true):.3f}, "
          f"residual {resid:.1e} (noise level ~ {noise * np.sqrt(K):.1e})")
```

The naive inversion is destroyed by noise in modes that had decayed to nothing. Small $\lambda$ lets noise through; large $\lambda$ wipes out real
signal and leaves a residual far above the noise. The discrepancy principle picks the largest $\lambda$ whose residual is still within the noise level
($10^{-4}$ here), close to the best value. Even the best estimate has an error of about 0.55, almost exactly the combined amplitude of modes 3 and 5,
whose survival factors ($10^{-4}$ and $10^{-11}$) put them below the noise: no method can recover what the data do not contain, and an honest
answer says so.

Estimating a few **physical parameters** is better posed than recovering a whole field, because the parameters are few and the data many. A PINN
handles it by making the parameter trainable. With the random-feature PINN, a neat trick called **variable projection** applies: for each trial
value of the parameter, the best output weights come from one least-squares solve, so the total misfit is a function of the parameter alone,
which a one-dimensional optimiser minimises.

:::example How diffusive is the bar?
**Problem.** The bar of the previous example has an unknown diffusivity $D$. You know the initial temperature and the zero boundary
temperatures, and you have 15 thermocouple readings at random places and times, each with noise of 0.01. Estimate $D$ (the true value is 0.1) with
the physics-informed network, and check the estimate against a classical fit of the exact forward model.

**Plan.** Add the 15 data rows (weighted by 3) to the PINN least-squares system. For a trial $D$, solve for $\mathbf v$ and record the total squared
residual; minimise over $D$ with `scipy.optimize.minimize_scalar`. The classical fit minimises the data misfit of the exact solution over $D$.

**Solution.**

```python run
import numpy as np
from scipy.optimize import minimize_scalar

rng = np.random.default_rng(0)
T, H, D_true = 1.0, 400, 0.1
def exact(x, t, D):
    return np.sin(np.pi * x) * np.exp(-D * np.pi**2 * t) + 0.5 * np.sin(3 * np.pi * x) * np.exp(-9 * D * np.pi**2 * t)
Wx, Wt, B = rng.normal(scale=6.0, size=H), rng.normal(scale=3.0, size=H), rng.uniform(-6, 6, size=H)
def features(x, t):
    th = np.tanh(np.outer(x, Wx) + np.outer(t, Wt) + B); s = 1 - th**2
    return th, s * Wt, -2 * th * s * Wx**2

xc, tc = rng.uniform(0, 1, 2000), rng.uniform(0, T, 2000)
_, Pt, Pxx = features(xc, tc)
x0, tb = np.linspace(0, 1, 100), np.linspace(0, T, 50)
known_rows = np.vstack([10 * features(x0, 0 * x0)[0], 10 * features(0 * tb, tb)[0], 10 * features(0 * tb + 1, tb)[0]])
known_rhs = np.concatenate([10 * exact(x0, 0 * x0, D_true), np.zeros(100)])   # the initial profile is known

xs, ts = rng.uniform(0.05, 0.95, 15), rng.uniform(0.05, T, 15)                # 15 thermocouple readings
ys = exact(xs, ts, D_true) + 0.01 * rng.normal(size=15)
data_rows = 3.0 * features(xs, ts)[0]

def total_misfit(D):
    A = np.vstack([Pt - D * Pxx, known_rows, data_rows])
    rhs = np.concatenate([np.zeros(2000), known_rhs, 3.0 * ys])
    v, *_ = np.linalg.lstsq(A, rhs, rcond=1e-10)
    return np.sum((A @ v - rhs) ** 2)

pinn = minimize_scalar(total_misfit, bounds=(0.01, 0.5), method="bounded")
classical = minimize_scalar(lambda D: np.sum((exact(xs, ts, D) - ys) ** 2), bounds=(0.01, 0.5), method="bounded")
print(f"PINN estimate of D:      {pinn.x:.4f}")
print(f"classical forward fit:   {classical.x:.4f}")
for D in [0.05, 0.08, 0.1, 0.12, 0.2]:
    print(f"  misfit profile: D = {D:.2f} -> {total_misfit(D):.4f}")
```

1. The misfit is a smooth function of $D$ with a clear minimum near the true value.
2. Both estimates land within a few percent of 0.1; their difference from 0.1 reflects the noise in 15 readings.

**Check.** The PINN never needed a solver for the forward problem: the equation entered as a penalty, and the data chose the $D$ that lets one smooth
field satisfy both. With an exact solution available, the classical fit is simpler, and that is the honest comparison to make: PINN inversion is
worth its cost when no cheap forward solver exists, the unknown is a whole field (a conductivity map, a source term), or the geometry is awkward.
The curvature of the misfit profile at its minimum also gives an approximate uncertainty on $D$, the Laplace approximation of ai-400.
:::

## Learning the solver: neural operators

A PINN solves *one* problem. If you need the solution for thousands of different initial conditions, forcings or material maps, you want to learn
the **solution operator** $\mathcal G: a \mapsto u$, a map between *functions*: from the input function $a$ (an initial condition, a source, a
coefficient field) to the solution $u$. **Operator learning** fits $\mathcal G$ from many input-output pairs computed with a classical solver; once
trained, each new case costs one network evaluation. Two architectures dominate.

**DeepONet** writes the output at a query point $y$ as an inner product,

$$
\mathcal G(a)(y) \approx \sum_{k=1}^{p} b_k\big(a(s_1), \dots, a(s_m)\big)\, \tau_k(y),
$$

where the **branch network** $b$ reads the input function at $m$ fixed sensor points and the **trunk network** $\tau$ reads the query location. The
trunk outputs act as learned basis functions for the solution; a popular variant fixes them to the principal components (POD modes) of the
training outputs and learns only the branch.

The **Fourier neural operator** (FNO) builds layers that act in Fourier space:

$$
v_{\ell+1}(x) = \sigma\Big(W v_\ell(x) + \mathcal F^{-1}\big[R_\ell \cdot \mathcal F[v_\ell]\big](x)\Big),
$$

where $\mathcal F$ is the Fourier transform, $R_\ell$ a learned complex matrix for each of the lowest few modes (higher modes are dropped), and $W$ a
pointwise linear map. The Fourier layer is a global convolution, translation-equivariant by construction (lesson 2): it is the operator analogue of a
CNN. Because its parameters live on Fourier modes rather than grid points, an FNO trained on one resolution can be evaluated on another, a property
called **discretisation invariance**.

For a *linear*, translation-invariant PDE on a periodic domain, the solution operator is exactly a Fourier multiplier, so a single Fourier layer with
no nonlinearity is the exact architecture. Learning it from data takes one least-squares fit per mode:

```python run
import numpy as np

rng = np.random.default_rng(0)
D, t = 0.01, 0.5
def random_fields(n, N, K=8):
    x = np.arange(N) / N
    k = np.arange(1, K + 1)
    a, b = rng.normal(size=(n, K)) / k, rng.normal(size=(n, K)) / k
    return (a[:, :, None] * np.sin(2 * np.pi * k[:, None] * x) + b[:, :, None] * np.cos(2 * np.pi * k[:, None] * x)).sum(1)
def heat_solver(U, D, t):                  # "expensive" reference: exact spectral solution on a periodic domain
    N = U.shape[1]; kk = np.fft.rfftfreq(N, d=1 / N)
    return np.fft.irfft(np.fft.rfft(U, axis=1) * np.exp(-D * (2 * np.pi * kk) ** 2 * t), n=N, axis=1)

N_train, modes = 64, 16
U_in = random_fields(200, N_train); U_out = heat_solver(U_in, D, t)
F_in, F_out = np.fft.rfft(U_in, axis=1)[:, :modes], np.fft.rfft(U_out, axis=1)[:, :modes]
R = (np.conj(F_in) * F_out).sum(0) / (np.abs(F_in) ** 2).sum(0)     # least-squares multiplier for each mode

def operator(U, R):                         # apply the learned Fourier layer at any resolution
    N = U.shape[1]; F = np.fft.rfft(U, axis=1); out = np.zeros_like(F)
    out[:, :len(R)] = F[:, :len(R)] * R
    return np.fft.irfft(out, n=N, axis=1)

k = np.arange(modes)
print("learned |R_k|, k = 1..6:  ", np.abs(R[1:7]).round(4))     # k = 0 (the mean) is absent from these inputs
print("exact e^-D(2 pi k)^2 t:    ", np.exp(-D * (2 * np.pi * k[1:7]) ** 2 * t).round(4))
for N_test in [64, 256]:                    # trained at 64 points, tested at 64 and 256
    U = random_fields(50, N_test)
    err = np.linalg.norm(operator(U, R) - heat_solver(U, D, t)) / np.linalg.norm(heat_solver(U, D, t))
    print(f"relative error on new inputs at resolution {N_test}: {err:.2e}")
```

The learned multipliers match the exact decay factors $e^{-D(2\pi k)^2t}$, and the operator trained at 64 points works unchanged at 256: the
discretisation invariance of a Fourier layer, here in its simplest form.

:::example A miniature neural operator for Burgers' equation
**Problem.** Viscous Burgers' equation, $u_t + uu_x = \nu u_{xx}$ on a periodic domain with $\nu = 0.05$, is the simplest nonlinear PDE with
shock-like fronts. Learn the operator from the initial condition $u(\cdot, 0)$ to the solution $u(\cdot, 0.5)$ on a 64-point grid from 500 solved examples,
and test it on 100 new ones. Compare a **linear** operator with a **nonlinear** one.

**Plan.** Build a POD-DeepONet in miniature: compress inputs to their first 10 principal components and outputs to their first 16 (the trunk is the
output POD basis); the branch maps input coefficients to output coefficients, either linearly or through 800 random tanh features with ridge
regression. Solve the training data with a second-order Runge-Kutta finite-difference solver.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
N, nu, T = 64, 0.05, 0.5
x = np.arange(N) / N
def random_ic(n, K=5):
    k = np.arange(1, K + 1)
    a, b = rng.normal(size=(n, K)) / k, rng.normal(size=(n, K)) / k
    return 0.6 * (a[:, :, None] * np.sin(2 * np.pi * k[:, None] * x) + b[:, :, None] * np.cos(2 * np.pi * k[:, None] * x)).sum(1)
def burgers(u, T=T, dt=5e-4):              # the "expensive" solver: central differences + RK2, many samples at once
    dx = 1 / N
    def rhs(u):
        up, um = np.roll(u, -1, 1), np.roll(u, 1, 1)
        return -u * (up - um) / (2 * dx) + nu * (up - 2 * u + um) / dx**2
    for _ in range(int(round(T / dt))):
        k1 = rhs(u); k2 = rhs(u + dt * k1); u = u + 0.5 * dt * (k1 + k2)
    return u

U0 = random_ic(600); UT = burgers(U0)
tr, te = slice(0, 500), slice(500, 600)
def pod(A, r):
    mean = A.mean(0); _, _, Vt = np.linalg.svd(A - mean, full_matrices=False)
    return mean, Vt[:r]
m_in, P_in = pod(U0[tr], 10); m_out, P_out = pod(UT[tr], 16)
c_in, c_out = (U0 - m_in) @ P_in.T, (UT - m_out) @ P_out.T
def rel_err(pred):
    return np.mean(np.linalg.norm(pred - UT[te], axis=1) / np.linalg.norm(UT[te], axis=1))

def ridge(F, Y, lam):
    return np.linalg.solve(F[tr].T @ F[tr] + lam * np.eye(F.shape[1]), F[tr].T @ Y[tr])
F_lin = np.c_[c_in, np.ones(len(c_in))]
W_lin = ridge(F_lin, c_out, 1e-8)
Wr, br = 0.1 * rng.normal(size=(10, 800)), rng.uniform(-np.pi, np.pi, 800)
F_nl = np.c_[np.tanh(c_in @ Wr + br), c_in, np.ones(len(c_in))]
W_nl = ridge(F_nl, c_out, 1e-2)

print(f"best possible with 16 output modes: {rel_err((UT[te] - m_out) @ P_out.T @ P_out + m_out):.1e}")
print(f"linear operator    : relative error {rel_err(F_lin[te] @ W_lin @ P_out + m_out):.3f}")
print(f"nonlinear operator : relative error {rel_err(F_nl[te] @ W_nl @ P_out + m_out):.3f}")
i = 500
print("one test case at x = 0, 0.25, 0.5, 0.75:")
print("  solver  :", UT[i, ::16].round(3))
print("  operator:", (F_nl[i] @ W_nl @ P_out + m_out)[::16].round(3))
```

1. Sixteen POD modes represent the outputs almost perfectly, so the trunk is not the bottleneck; the branch is.
2. The linear operator is off by about a quarter: it cannot represent the steepening of fronts by $uu_x$.
3. The nonlinear branch cuts the error by about a factor of ten.

**Check.** Once trained, evaluating the operator is a couple of small matrix products, compared with a thousand time steps of the solver. Its
accuracy is only guaranteed for inputs like the training inputs: a much larger amplitude would steepen fronts beyond anything in the data. Real
neural operators (FNOs with several layers, DeepONets with deep branch and trunk networks) follow the same recipe at scale, typically with tens of
thousands of training solutions, for problems from weather forecasting to subsurface flow.
:::

## Choosing a tool

| Situation | Usually the best tool |
|---|---|
| Forward problem, simple geometry, one solve | classical solver (finite differences, finite elements, spectral) |
| Equation known, sparse data, field to reconstruct | PINN or classical data assimilation |
| A few unknown parameters, cheap forward solver | classical fitting, Bayesian inference with MCMC (ai-400) |
| Unknown field or parameters, no convenient solver | PINN-based inversion |
| Many solves of the same PDE family (design, uncertainty propagation, control) | neural operator trained on solver outputs |
| Physics partly unknown | hybrid: known terms plus a learned closure or correction (delta-learning, lesson 1) |

The common thread through this module is that physics enters wherever it is known exactly (symmetries in the architecture, forces as gradients,
equations in the loss, translation equivariance in Fourier layers), and data fill in what is not. A model that respects the physics needs fewer
data, extrapolates further and fails in more interpretable ways.

:::warning Common mistakes
1. **Using a PINN where a solver would do.** For a well-posed forward problem on a simple domain, a classical method is faster and more
   accurate. Use PINNs for data assimilation, inverse problems and awkward geometries.
2. **Unbalanced loss terms.** Residuals, boundary conditions and data have different units; unweighted, one term dominates and the others are
   ignored. Non-dimensionalise the equation (lesson 1) and weight or hard-code the constraints.
3. **Too few or badly placed collocation points.** The equation is enforced only where you sample it; boundary layers and fronts need dense
   points.
4. **Inverting without regularisation.** An ill-posed inverse problem amplifies noise without limit. Regularise, choose the strength by the
   discrepancy principle or cross-validation, and report what the data cannot determine.
5. **Trusting a neural operator outside its training distribution.** Larger amplitudes, new geometries or different parameters can produce
   confident nonsense; test on held-out cases that span the intended use, and keep a solver for spot checks.
6. **Ignoring the cost of training data.** A neural operator needs thousands of solver runs; it pays off only when you will evaluate it many
   more times than that.
:::

:::quiz Quick check
- q: "In a PINN for u_t = D u_xx, what are the collocation points?"
  options: ["The points where temperature was measured", "Points in the domain where the PDE residual is evaluated and penalised", "The nodes of the finite-element mesh", "The network's hidden units"]
  answer: B
  solution: |
    1. The residual term of the loss evaluates $u_t - Du_{xx}$ at chosen points scattered through the domain: **B**.
    2. Measurement points (A) belong to the data term. PINNs need no mesh (C). Hidden units (D) are part of the network, not of the loss.
- q: "Recovering the initial temperature of a bar from its temperature after a long time is ill-posed. Why?"
  options: ["The heat equation has no solution backwards in time for any data", "High-frequency modes decay strongly, so inverting multiplies their noise by huge factors", "Temperature is not a linear function of the initial condition", "There are too many measurements"]
  answer: B
  solution: |
    1. Mode $k$ decays as $e^{-Dk^2\pi^2t}$, so inverting divides by that tiny number and noise in mode $k$ is amplified enormously: the solution does not depend continuously on the data: **B**.
    2. A is too strong: with exact data the backward problem can be solved. C is false: the heat equation is linear. D is irrelevant.
- q: "Which statements about Fourier neural operator layers are true? Select all that apply."
  type: multi
  options: ["Their spectral part is a global convolution, hence translation-equivariant", "Their parameters are attached to Fourier modes, so the layer can be applied at a different grid resolution", "They keep every Fourier mode of the input", "For a linear translation-invariant PDE on a periodic domain, one layer without nonlinearity can represent the exact solution operator"]
  answer: [A, B, D]
  solution: |
    1. A: multiplying Fourier coefficients is convolution in space, and convolutions commute with shifts.
    2. B: the learned weights index modes, not grid points, giving discretisation invariance.
    3. C is false: FNO layers truncate to the lowest few modes.
    4. D: such operators are diagonal in the Fourier basis, exactly a Fourier multiplier.
- q: "Tikhonov regularisation of a linear inverse problem in a basis where the forward operator is diagonal with entries a_k gives which filter in place of 1/a_k?"
  options: ["a_k / (a_k^2 + lambda)", "1 / (a_k + lambda)", "a_k^2 / lambda", "1 / a_k^2"]
  answer: A
  solution: |
    1. Minimising $(a_km_k - d_k)^2 + \lambda m_k^2$ gives $m_k = a_kd_k/(a_k^2 + \lambda)$: **A**.
    2. For $a_k^2 \gg \lambda$ this is about $1/a_k$ (modes that survived are inverted); for $a_k^2 \ll \lambda$ it is about $a_k/\lambda \approx 0$ (noise-dominated modes are suppressed).
    3. B, C and D do not come from the Tikhonov objective.
:::

## Exercises

:::exercise [easy] Derivatives of tanh features
Write `tanh_features(t, w, b)` returning three matrices of shape `(len(t), len(w))`: $\tanh(w_jt + b_j)$ and its first and second derivatives with
respect to $t$.

```python starter
import numpy as np

def tanh_features(t, w, b):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
w, b = rng.normal(size=7), rng.normal(size=7)
t = np.linspace(-2, 2, 11)
P, dP, d2P = tanh_features(t, w, b)
assert P.shape == dP.shape == d2P.shape == (11, 7)
h = 1e-5
assert np.allclose(dP, (tanh_features(t + h, w, b)[0] - tanh_features(t - h, w, b)[0]) / (2 * h), atol=1e-8)
assert np.allclose(d2P, (tanh_features(t + h, w, b)[1] - tanh_features(t - h, w, b)[1]) / (2 * h), atol=1e-6)
```

:::solution
```python
import numpy as np

def tanh_features(t, w, b):
    th = np.tanh(np.outer(t, w) + b)
    s = 1 - th**2
    return th, w * s, -2 * w**2 * th * s
```
With $z = wt + b$, $\frac{d}{dt}\tanh z = w\,\mathrm{sech}^2z = w(1 - \tanh^2z)$, and differentiating again gives $w^2 \cdot (-2\tanh z)(1 - \tanh^2 z)$. These closed forms are
what automatic differentiation computes for you in a deep network; here they make every PINN residual linear in the output weights.
:::
:::

:::exercise [easy] A spectral heat solver
Write `heat_periodic(u0, D, t)` that returns the solution at time `t` of $u_t = Du_{xx}$ on the periodic domain $[0, 1)$ sampled at `len(u0)` equally spaced
points, by multiplying the discrete Fourier coefficients by $e^{-D(2\pi k)^2t}$.

```python starter
import numpy as np

def heat_periodic(u0, D, t):
    pass
```

```python tests
import numpy as np
x = np.arange(128) / 128
u0 = 2 + np.sin(2 * np.pi * x) + 0.3 * np.cos(6 * np.pi * x)
u = heat_periodic(u0, 0.01, 2.0)
exact = 2 + np.exp(-0.01 * (2 * np.pi) ** 2 * 2) * np.sin(2 * np.pi * x) + 0.3 * np.exp(-0.01 * (6 * np.pi) ** 2 * 2) * np.cos(6 * np.pi * x)
assert np.allclose(u, exact)
assert np.isclose(u.mean(), u0.mean()), "diffusion conserves the total heat"
assert np.allclose(heat_periodic(u0, 0.01, 0.0), u0)
```

:::solution
```python
import numpy as np

def heat_periodic(u0, D, t):
    N = len(u0)
    k = np.fft.rfftfreq(N, d=1 / N)              # integer wavenumbers 0, 1, ..., N/2
    return np.fft.irfft(np.fft.rfft(u0) * np.exp(-D * (2 * np.pi * k) ** 2 * t), n=N)
```
On a periodic domain the Fourier modes are eigenfunctions of $\partial_{xx}$ with eigenvalues $-(2\pi k)^2$, so each mode evolves independently and the solution
operator is diagonal: a **Fourier multiplier**. The $k = 0$ mode (the mean) is untouched, which is conservation of heat. This exactness is why one Fourier layer can
learn this operator perfectly.
:::
:::

:::exercise [medium] A physics-informed model of decay
Solve $u' = -ku$, $u(0) = 1$ on $0 \le t \le 3$ with $k = 1.5$ using a random-feature PINN: write `decay_pinn(k, T, H, n_col, seed)` returning a function
`u(t)`. Use $H$ random tanh features with weights drawn as in the lesson's oscillator example (`w = rng.normal(scale=2.0, size=H)`,
`b = rng.uniform(-1, 1, H) * abs(w) * T`), residual rows $u' + ku$ at `n_col` equally spaced points, and an initial-condition row weighted by 10.

```python starter
import numpy as np

def decay_pinn(k, T=3.0, H=100, n_col=200, seed=0):
    pass
```

```python tests
import numpy as np
u = decay_pinn(1.5)
t = np.linspace(0, 3, 301)
assert np.abs(u(t) - np.exp(-1.5 * t)).max() < 1e-4
assert abs(u(np.array([0.0]))[0] - 1.0) < 1e-5
u2 = decay_pinn(0.2, T=5.0)
assert np.abs(u2(np.linspace(0, 5, 101)) - np.exp(-0.2 * np.linspace(0, 5, 101))).max() < 1e-4
```

:::hint
The residual of $u' + ku$ at the collocation points is $(\Phi' + k\Phi)\mathbf v$, where $\Phi$ and $\Phi'$ are the feature matrices and their derivative. Stack those rows with
$10\,\Phi(0)$ and solve `lstsq` with right-hand side zeros and 10.
:::

:::solution
```python
import numpy as np

def decay_pinn(k, T=3.0, H=100, n_col=200, seed=0):
    rng = np.random.default_rng(seed)
    w = rng.normal(scale=2.0, size=H)
    b = rng.uniform(-1, 1, size=H) * np.abs(w) * T
    def feats(t):
        th = np.tanh(np.outer(t, w) + b)
        return th, w * (1 - th**2)
    tc = np.linspace(0, T, n_col)
    P, dP = feats(tc)
    A = np.vstack([dP + k * P, 10 * feats(np.array([0.0]))[0]])
    rhs = np.concatenate([np.zeros(n_col), [10.0]])
    v, *_ = np.linalg.lstsq(A, rhs, rcond=1e-12)
    return lambda t: feats(np.atleast_1d(t))[0] @ v
```
The equation alone has a one-parameter family of solutions $Ce^{-kt}$; the initial-condition row picks $C = 1$. Without it the least-squares solution would be
$\mathbf v = \mathbf 0$, the trivial solution. Placing the tanh "steps" throughout $[0, T]$ (the scaling of `b`) makes the features able to bend everywhere in the interval.
:::
:::

:::exercise [medium] Tikhonov and the discrepancy principle
Write `tikhonov(A, d, lam)` returning $\arg\min\lVert A\mathbf m - \mathbf d\rVert^2 + \lambda\lVert\mathbf m\rVert^2$ (solve the augmented least-squares problem), and
`discrepancy_lambda(A, d, noise_norm, lams)` returning the *largest* $\lambda$ in `lams` whose residual $\lVert A\hat{\mathbf m} - \mathbf d\rVert$ does not exceed
`noise_norm`. The tests use a blurring (deconvolution) problem.

```python starter
import numpy as np

def tikhonov(A, d, lam):
    pass

def discrepancy_lambda(A, d, noise_norm, lams):
    pass
```

```python tests
import numpy as np
n = 80
x = np.linspace(0, 1, n)
A = np.exp(-(x[:, None] - x[None]) ** 2 / (2 * 0.03**2)); A /= A.sum(1, keepdims=True)   # Gaussian blur
m_true = (np.abs(x - 0.3) < 0.1).astype(float) + 0.5 * (np.abs(x - 0.7) < 0.05)
rng = np.random.default_rng(0)
sigma = 0.01
d = A @ m_true + sigma * rng.normal(size=n)
naive = np.linalg.solve(A + 1e-14 * np.eye(n), d)
assert np.linalg.norm(naive - m_true) > 10, "naive deconvolution amplifies noise"
lams = np.logspace(-8, 0, 33)
lam = discrepancy_lambda(A, d, 1.05 * sigma * np.sqrt(n), lams)
m_hat = tikhonov(A, d, lam)
assert np.linalg.norm(m_hat - m_true) < 2.5
assert np.linalg.norm(A @ m_hat - d) <= 1.05 * sigma * np.sqrt(n) + 1e-12
assert np.allclose(tikhonov(np.eye(3), np.ones(3), 1.0), 0.5 * np.ones(3))
```

:::hint
The augmented system stacks $A$ over $\sqrt\lambda I$ with right-hand side $\mathbf d$ over zeros. The residual grows with $\lambda$, so scan `lams` and keep the largest one that
still fits the data to within the noise.
:::

:::solution
```python
import numpy as np

def tikhonov(A, d, lam):
    A = np.asarray(A, float); n = A.shape[1]
    M = np.vstack([A, np.sqrt(lam) * np.eye(n)])
    rhs = np.concatenate([np.asarray(d, float), np.zeros(n)])
    m, *_ = np.linalg.lstsq(M, rhs, rcond=None)
    return m

def discrepancy_lambda(A, d, noise_norm, lams):
    best = None
    for lam in sorted(lams):
        if np.linalg.norm(A @ tikhonov(A, d, lam) - d) <= noise_norm:
            best = lam
    return best
```
Fitting the data more closely than the noise means fitting the noise; the discrepancy principle picks the strongest regularisation consistent with the data,
which is the most conservative reconstruction the data cannot reject. For the identity operator the filter $a/(a^2 + \lambda) = 1/2$ at $\lambda = 1$, as the last test checks.
:::
:::

:::exercise [hard] Learn a Fourier multiplier operator
Write `fit_fourier_operator(U_in, U_out, modes)` that returns, for each of the first `modes` real-FFT modes, the complex multiplier $R_k$ minimising
$\sum_n |R_k\hat u^{\text{in}}_{n,k} - \hat u^{\text{out}}_{n,k}|^2$ over training pairs $n$, and `apply_fourier_operator(R, U)` that applies it to fields `U` of shape
`(n, N)` at any resolution $N$, dropping modes beyond `len(R)`. Test on an advection-diffusion operator (a shift plus damping), learned at $N = 64$ and applied at $N = 128$.

```python starter
import numpy as np

def fit_fourier_operator(U_in, U_out, modes):
    pass

def apply_fourier_operator(R, U):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
def fields(n, N, K=6):
    x = np.arange(N) / N; k = np.arange(1, K + 1)
    a, b = rng.normal(size=(n, K)) / k, rng.normal(size=(n, K)) / k
    return (a[:, :, None] * np.sin(2 * np.pi * k[:, None] * x) + b[:, :, None] * np.cos(2 * np.pi * k[:, None] * x)).sum(1)
def adv_diff(U, c=0.3, D=0.005, t=1.0):
    N = U.shape[1]; k = np.fft.rfftfreq(N, d=1 / N)
    mult = np.exp(-D * (2 * np.pi * k) ** 2 * t - 1j * 2 * np.pi * k * c * t)
    return np.fft.irfft(np.fft.rfft(U, axis=1) * mult, n=N, axis=1)
U = fields(100, 64)
R = fit_fourier_operator(U, adv_diff(U), 12)
assert R.shape == (12,) and np.iscomplexobj(R)
k = np.arange(12)
exact = np.exp(-0.005 * (2 * np.pi * k) ** 2 - 1j * 2 * np.pi * k * 0.3)
assert np.allclose(R[1:7], exact[1:7], atol=1e-8), "modes present in the data must be learned exactly"
V = fields(20, 128)
err = np.linalg.norm(apply_fourier_operator(R, V) - adv_diff(V)) / np.linalg.norm(adv_diff(V))
assert err < 1e-8, f"discretisation invariance failed: relative error {err:.1e}"
```

:::hint
Per mode, the least-squares multiplier is $R_k = \sum_n \overline{\hat u^{\text{in}}_{n,k}}\,\hat u^{\text{out}}_{n,k} / \sum_n |\hat u^{\text{in}}_{n,k}|^2$. Modes with no energy in the training inputs
(here $k > 6$) have a zero denominator: set their multiplier to 0. When applying at a different resolution, `rfft` coefficients of the same function are
proportional to $N$, but the ratio of output to input is not, so the same $R_k$ works.
:::

:::solution
```python
import numpy as np

def fit_fourier_operator(U_in, U_out, modes):
    Fi = np.fft.rfft(np.asarray(U_in, float), axis=1)[:, :modes]
    Fo = np.fft.rfft(np.asarray(U_out, float), axis=1)[:, :modes]
    num = (np.conj(Fi) * Fo).sum(0)
    den = (np.abs(Fi) ** 2).sum(0)
    R = np.zeros(modes, dtype=complex)
    ok = den > 1e-12 * den.max()
    R[ok] = num[ok] / den[ok]
    return R

def apply_fourier_operator(R, U):
    U = np.asarray(U, float)
    N = U.shape[1]
    F = np.fft.rfft(U, axis=1)
    out = np.zeros_like(F)
    m = min(len(R), F.shape[1])
    out[:, :m] = F[:, :m] * R[:m]
    return np.fft.irfft(out, n=N, axis=1)
```
Advection shifts each mode's phase by $-2\pi kct$ and diffusion damps it; both are diagonal in Fourier space, so a complex multiplier per mode captures the
operator exactly, including the shift (which a real multiplier could not). The parameters refer to wavenumbers, not grid points, so the operator transfers
from 64 to 128 points with no change: the property that lets FNOs be trained on coarse grids and evaluated on fine ones. Modes never excited in training
cannot be learned, which is a small-scale version of a neural operator's blindness outside its training distribution.
:::
:::

:::exercise [hard] Estimate damping from a noisy trajectory
A damped oscillator $u'' + 2\zeta\omega u' + \omega^2u = 0$ with known $\omega = 2$, $u(0) = 1$, $u'(0) = 0$ is observed at 25 random times in $[0, 8]$ with noise
0.02. Write `estimate_zeta(ts, ys, omega, T, seed)` that estimates $\zeta$ with a random-feature PINN and variable projection: for a trial $\zeta$, solve the
least-squares system of residual rows (400 collocation points), initial-condition rows (weight 10) and data rows (weight 3), return the total squared
residual, and minimise it over $\zeta \in [0.01, 0.5]$ with `minimize_scalar`. Use $H = 300$ features drawn as in the lesson's oscillator example.

```python starter
import numpy as np
from scipy.optimize import minimize_scalar

def estimate_zeta(ts, ys, omega=2.0, T=8.0, seed=0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
omega, zeta_true = 2.0, 0.15
wd = omega * np.sqrt(1 - zeta_true**2)
exact = lambda t: np.exp(-zeta_true * omega * t) * (np.cos(wd * t) + zeta_true * omega / wd * np.sin(wd * t))
ts = np.sort(rng.uniform(0, 8, 25)); ys = exact(ts) + 0.02 * rng.normal(size=25)
z = estimate_zeta(ts, ys, omega)
assert abs(z - zeta_true) < 0.015, f"estimate {z:.4f} should be close to {zeta_true}"
ys2 = np.exp(-0.05 * omega * ts) * (np.cos(omega * np.sqrt(1 - 0.0025) * ts) + 0.05 / np.sqrt(1 - 0.0025) * np.sin(omega * np.sqrt(1 - 0.0025) * ts))
assert abs(estimate_zeta(ts, ys2, omega) - 0.05) < 0.01
```

:::hint
Precompute the feature matrices at the collocation points ($\Phi, \Phi', \Phi''$), at $t = 0$ and at the data times once; only the residual block $\Phi'' + 2\zeta\omega\Phi' + \omega^2\Phi$ changes with $\zeta$.
`minimize_scalar(f, bounds=(0.01, 0.5), method="bounded")` returns an object whose `.x` is the minimiser.
:::

:::solution
```python
import numpy as np
from scipy.optimize import minimize_scalar

def estimate_zeta(ts, ys, omega=2.0, T=8.0, seed=0):
    rng = np.random.default_rng(seed)
    H = 300
    w = rng.normal(scale=2.0, size=H)
    b = rng.uniform(-1, 1, size=H) * np.abs(w) * T
    def feats(t):
        th = np.tanh(np.outer(t, w) + b); s = 1 - th**2
        return th, w * s, -2 * w**2 * th * s
    P, dP, d2P = feats(np.linspace(0, T, 400))
    P0, dP0, _ = feats(np.array([0.0]))
    Pd = feats(np.asarray(ts, float))[0]
    rhs = np.concatenate([np.zeros(400), [10.0, 0.0], 3.0 * np.asarray(ys, float)])
    def misfit(zeta):
        A = np.vstack([d2P + 2 * zeta * omega * dP + omega**2 * P, 10 * P0, 10 * dP0, 3.0 * Pd])
        v, *_ = np.linalg.lstsq(A, rhs, rcond=1e-12)
        return np.sum((A @ v - rhs) ** 2)
    return float(minimize_scalar(misfit, bounds=(0.01, 0.5), method="bounded").x)
```
For a fixed $\zeta$ the problem is linear in the output weights, so they are "projected out" by one least-squares solve; what remains is a smooth function of one
number. The physics term forces the fitted curve to be a damped oscillation, and the data choose the damping rate. Because the equation, not a flexible curve,
carries the shape, 25 noisy points pin $\zeta$ down to within about 0.01, far better than fitting a generic smoother to the data and reading off a decay rate.
:::
:::

:::summary
- A **PINN** minimises a loss combining the **residual** of a differential equation at **collocation points**, boundary and initial conditions, and
  measurements; derivatives with respect to inputs come from automatic differentiation.
- With fixed random hidden weights, a PINN for a **linear** equation is a single least-squares problem; trained PINNs face **loss balancing**,
  **spectral bias** and **causality** problems, and are usually slower than classical solvers for plain forward problems.
- **Inverse problems** are often **ill-posed**; **Tikhonov regularisation** (a Gaussian prior) filters noise-dominated modes, with $\lambda$ chosen by the
  **discrepancy principle**. Few physical parameters are estimated well by **variable projection** over a PINN or a forward model.
- **Neural operators** learn solution maps between functions from solver data: **DeepONet** (branch times trunk) and the **Fourier neural operator**
  (learned multipliers on low Fourier modes, translation-equivariant and **discretisation-invariant**).
- For linear translation-invariant PDEs the exact operator is a Fourier multiplier; nonlinear PDEs such as Burgers' need nonlinear branches or deeper operators,
  and every learned operator is trustworthy only inside its training distribution.
:::
