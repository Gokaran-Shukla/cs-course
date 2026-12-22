---
title: "Ordinary differential equations"
minutes: 100
objectives:
  - "Rewrite any ordinary differential equation as a first-order system and integrate it with Euler and Runge–Kutta methods"
  - "Distinguish local from global truncation error and measure the order of an integrator"
  - "Analyse stability with the test equation, recognise stiffness, and use implicit methods for stiff problems such as a discretised heat equation"
  - "Use `scipy.integrate.solve_ivp` with tolerances, events and stiff solvers"
  - "Explain why symplectic integrators such as velocity Verlet conserve energy over long times"
---

A baseball leaves the bat at 45 m/s. In a vacuum the best launch angle is 45° and the ball would fly
about 207 m. In air, drag grows with the square of the speed, the equations of motion have no
closed-form solution, and the real answer, under 120 m at a launch angle near 40°, comes only from
stepping the equations forward in time. Almost every model of change in physics is an **ordinary
differential equation** (ODE): Newton's second law, radioactive decay chains, chemical kinetics,
circuits, epidemics, the orbits of planets. This lesson builds the integrators that turn
"the rate of change is $f$" into a trajectory, and teaches you to ask the two questions that decide
whether the trajectory can be trusted: how **accurate** is each step, and is the method **stable**?

## From an equation to a step

An **initial value problem** asks for $\mathbf y(t)$ given

$$ \mathbf y'(t) = \mathbf f(t, \mathbf y), \qquad \mathbf y(t_0) = \mathbf y_0 . $$

Higher-order equations become first-order **systems** by naming the derivatives as new unknowns. A
pendulum, $\ddot\theta = -(g/L)\sin\theta$, becomes $\mathbf y = (\theta, \omega)$ with
$\theta' = \omega$ and $\omega' = -(g/L)\sin\theta$. Every solver in this lesson, and every library
solver, works with this form.

The simplest method follows the tangent for one step of size $h$: **forward Euler**,

$$ \mathbf y_{n+1} = \mathbf y_n + h\,\mathbf f(t_n, \mathbf y_n). $$

Taylor's theorem shows that one step makes a **local truncation error** of $\tfrac{h^2}{2}\mathbf y''$.
Integrating to a fixed time $T$ takes $T/h$ steps, so the local errors add up to a **global error** of
order $h$: Euler is a **first-order** method. In general, a method whose local error is $O(h^{p+1})$ has
global error $O(h^p)$ and is called order $p$.

```python run
import numpy as np

def euler(f, y0, t0, t1, n):
    h = (t1 - t0) / n
    t, y = t0, np.array(y0, dtype=float)
    for _ in range(n):
        y = y + h * f(t, y)
        t += h
    return y

# Radioactive decay N' = -N / tau, exact N(t) = N0 exp(-t / tau)
tau = 2.0
f = lambda t, N: -N / tau
for n in [10, 20, 40, 80, 160]:
    err = abs(euler(f, [1.0], 0, 5, n)[0] - np.exp(-5 / tau))
    print(f"n = {n:4d} steps: error {err:.2e}")
```

The error halves with every doubling of the number of steps: first order, as predicted. To gain six
digits you would need a million times more steps. Higher order is the way out.

## Runge–Kutta methods

**Runge–Kutta** methods sample $\mathbf f$ several times inside each step and combine the samples so that
the Taylor series of the result matches the true solution to higher order. The **midpoint method** (RK2)
takes half an Euler step to estimate the slope at the middle of the interval, then uses that slope for the
whole step. The **classical fourth-order Runge–Kutta method** (RK4) uses four slopes:

$$
\begin{aligned}
\mathbf k_1 &= \mathbf f(t_n, \mathbf y_n), &
\mathbf k_2 &= \mathbf f\bigl(t_n + \tfrac h2, \mathbf y_n + \tfrac h2\mathbf k_1\bigr), \\
\mathbf k_3 &= \mathbf f\bigl(t_n + \tfrac h2, \mathbf y_n + \tfrac h2\mathbf k_2\bigr), &
\mathbf k_4 &= \mathbf f(t_n + h, \mathbf y_n + h\mathbf k_3), \\
\mathbf y_{n+1} &= \mathbf y_n + \tfrac h6\bigl(\mathbf k_1 + 2\mathbf k_2 + 2\mathbf k_3 + \mathbf k_4\bigr). &&
\end{aligned}
$$

For $\mathbf y' = \mathbf f(t)$ alone this is exactly Simpson's rule (lesson 4). The coefficients are usually
listed in a **Butcher tableau**; you need not memorise them, but you should know the cost: RK4 needs four
evaluations of $\mathbf f$ per step and returns error $O(h^4)$, so halving $h$ costs twice the work and buys
16 times the accuracy.

| Method | $\mathbf f$ evaluations per step | Order |
|---|---|---|
| Forward Euler | 1 | 1 |
| Midpoint (RK2) | 2 | 2 |
| Classical RK4 | 4 | 4 |
| Dormand–Prince (`RK45` in SciPy) | 6 (7 with reuse) | 5, with an embedded order-4 error estimate |

:::example Measuring the order of three integrators
**Problem.** A damped oscillator $\ddot x = -\omega_0^2x - 2\gamma\dot x$ with $\omega_0 = 2$, $\gamma = 0.1$
starts at $x = 1$, $\dot x = 0$. Integrate to $t = 10$ with Euler, midpoint and RK4, plot the error at
$t = 10$ against the step size, and read off each order.

**Plan.** Write the system with $\mathbf y = (x, v)$. The exact solution is
$x = e^{-\gamma t}\bigl(\cos\omega t + \tfrac{\gamma}{\omega}\sin\omega t\bigr)$ with
$\omega = \sqrt{\omega_0^2 - \gamma^2}$. Use a generic `integrate(step, ...)` driver so that the three
methods differ only in their single-step function.

**Solution.**

1. Define `euler_step`, `midpoint_step`, `rk4_step`, each mapping $(t, \mathbf y, h)$ to the next $\mathbf y$.
2. Integrate with $n = 100, 200, \dots, 6400$ steps.
3. Fit the slope of $\log(\text{error})$ against $\log h$ over the four smallest steps, where each method
   is in its asymptotic regime.

```python run
import numpy as np
import matplotlib.pyplot as plt

w0, gam = 2.0, 0.1
w = np.sqrt(w0**2 - gam**2)
f = lambda t, y: np.array([y[1], -w0**2 * y[0] - 2 * gam * y[1]])
x_exact = lambda t: np.exp(-gam * t) * (np.cos(w * t) + gam / w * np.sin(w * t))

def euler_step(f, t, y, h):
    return y + h * f(t, y)

def midpoint_step(f, t, y, h):
    return y + h * f(t + h / 2, y + h / 2 * f(t, y))

def rk4_step(f, t, y, h):
    k1 = f(t, y)
    k2 = f(t + h / 2, y + h / 2 * k1)
    k3 = f(t + h / 2, y + h / 2 * k2)
    k4 = f(t + h, y + h * k3)
    return y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)

def integrate(step, f, y0, T, n):
    h, y = T / n, np.array(y0, dtype=float)
    for i in range(n):
        y = step(f, i * h, y, h)                 # t = i*h, never accumulated
    return y

T, ns = 10.0, 100 * 2 ** np.arange(7)
fig, ax = plt.subplots(figsize=(5.5, 4))
for step, name in [(euler_step, "Euler"), (midpoint_step, "midpoint"), (rk4_step, "RK4")]:
    errs = np.array([abs(integrate(step, f, [1.0, 0.0], T, n)[0] - x_exact(T)) for n in ns])
    order = np.polyfit(np.log(T / ns[-4:]), np.log(errs[-4:]), 1)[0]   # smallest steps only
    print(f"{name:8s}: error with {ns[-1]} steps {errs[-1]:.1e}, fitted order {order:.2f}")
    ax.loglog(T / ns, errs, "o-", label=f"{name} (slope {order:.1f})")
ax.set_xlabel("step $h$")
ax.set_ylabel("error in $x(10)$")
ax.legend()
fig.tight_layout()
plt.show()
```

**Check.** The fitted slopes are close to 1, 2 and 4. On the plot, Euler's largest steps bend away from the
line: at $h = 0.1$ Euler's spurious amplitude growth (a factor of about $1 + h^2\omega^2/2$ per step) is not
yet small, which is why we fitted only the smallest steps. With 6400 steps (25,600 evaluations of $\mathbf f$),
RK4 is accurate to about $6 \times 10^{-12}$, while Euler, with 6400 evaluations, is still wrong in the third
digit. For smooth problems where moderate accuracy is wanted, RK4 or an adaptive RK pair is the
workhorse.
:::

## Stability and stiffness

Accuracy is about small steps. **Stability** is about what happens to errors over many steps, and it can
fail even when every step is "accurate". Apply a method to the **test equation** $y' = \lambda y$, whose
solution decays when $\operatorname{Re}\lambda < 0$. Every Runge–Kutta method gives
$y_{n+1} = R(z)\,y_n$ with $z = h\lambda$, for an **amplification factor** $R$:

| Method | $R(z)$ | Stable for real $\lambda < 0$ when |
|---|---|---|
| Forward Euler | $1 + z$ | $h \le 2/\lvert\lambda\rvert$ |
| RK4 | $1 + z + \tfrac{z^2}{2} + \tfrac{z^3}{6} + \tfrac{z^4}{24}$ | $h \le 2.785/\lvert\lambda\rvert$ |
| Backward Euler (implicit) | $1/(1 - z)$ | always |

The set of $z$ with $|R(z)| \le 1$ is the method's **region of absolute stability**. Outside it, errors
(and the numerical solution) grow geometrically, even though the true solution decays.

For a linear system $\mathbf y' = A\mathbf y$ the same holds for each eigenvalue $\lambda$ of $A$: **every**
$h\lambda$ must lie in the stability region. A problem is **stiff** when its eigenvalues span many orders of
magnitude: the fast modes decay almost instantly and no longer matter for accuracy, yet an explicit method
must still take steps of size about $1/|\lambda_{\max}|$ to stay stable, forever.

The cure is an **implicit** method, which evaluates $\mathbf f$ at the *new* time. **Backward Euler**

$$ \mathbf y_{n+1} = \mathbf y_n + h\,\mathbf f(t_{n+1}, \mathbf y_{n+1}) $$

has $R(z) = 1/(1 - z)$, which is smaller than 1 in size for every $z$ with negative real part: it is
**A-stable**. The price is that each step requires solving an equation for $\mathbf y_{n+1}$: a linear
system $(I - hA)\mathbf y_{n+1} = \mathbf y_n$ for linear problems, and Newton's method (lesson 2) for
nonlinear ones.

:::example The heat equation is a stiff ODE
**Problem.** Heat diffuses along a rod of length 1 with diffusivity $D = 1$ and ends held at 0:
$u_t = Du_{xx}$. Replace $u_{xx}$ by the **finite difference** $(u_{i-1} - 2u_i + u_{i+1})/\Delta x^2$ on
$N = 49$ interior points (sci-200 met this stencil). This **method of lines** turns the partial differential
equation into an ODE system $\mathbf u' = A\mathbf u$ with a tridiagonal $A$. Integrate the initial profile
$u = \sin\pi x + \tfrac12\sin 7\pi x$ to $t = 0.1$ with forward and backward Euler, and explain the results.

**Plan.** The eigenvalues of $A$ lie between about $-\pi^2D$ and $-4D/\Delta x^2 \approx -10^4$. Forward Euler
is stable only for $h \le 2/10^4 = \Delta x^2/(2D) = 2 \times 10^{-4}$. Try steps just below and just above
that limit. Backward Euler should be stable at any step. The exact solution keeps each sine mode with its own
decay rate $e^{-k^2\pi^2Dt}$ (strictly, the discrete modes decay at slightly different rates, but the
difference is tiny here).

**Solution.**

1. Build $A$ and check its extreme eigenvalue.
2. Forward Euler with 550 steps ($h = 1.8 \times 10^{-4}$) and 450 steps ($h = 2.2 \times 10^{-4}$).
3. Backward Euler with 10 and 100 steps, solving $(I - hA)\mathbf u_{n+1} = \mathbf u_n$ each step.

```python run
import numpy as np
from scipy.linalg import lu_factor, lu_solve

D, N, T = 1.0, 49, 0.1
dx = 1 / (N + 1)
x = np.linspace(dx, 1 - dx, N)
A = D / dx**2 * (np.diag(-2 * np.ones(N)) + np.diag(np.ones(N - 1), 1) + np.diag(np.ones(N - 1), -1))
u0 = np.sin(np.pi * x) + 0.5 * np.sin(7 * np.pi * x)
exact = np.exp(-np.pi**2 * D * T) * np.sin(np.pi * x) + 0.5 * np.exp(-49 * np.pi**2 * D * T) * np.sin(7 * np.pi * x)
print(f"most negative eigenvalue {np.linalg.eigvalsh(A).min():.0f};  explicit limit h = {dx**2 / (2 * D):.1e}")

for n in [550, 450]:
    h, u = T / n, u0.copy()
    for _ in range(n):
        u = u + h * (A @ u)
    print(f"forward Euler,  h = {h:.2e}: max error {np.abs(u - exact).max():.1e}")

for n in [10, 100]:
    h, u = T / n, u0.copy()
    lu = lu_factor(np.eye(N) - h * A)          # factorise once, reuse every step (lesson 6)
    for _ in range(n):
        u = lu_solve(lu, u)
    print(f"backward Euler, h = {h:.2e}: max error {np.abs(u - exact).max():.1e}")
```

**Check.** Forward Euler with $h$ 10% below the limit is accurate to about $2 \times 10^{-4}$; with $h$ 10% above it,
the highest-frequency grid mode (seeded by rounding error, since the initial data do not even contain it)
is amplified by about $|1 - 2.2| = 1.2$ per step and after 450 steps has grown to astronomical size. Backward Euler is
stable with steps 500 times larger than the explicit limit; its error (about $2 \times 10^{-2}$ with 10 steps,
$2 \times 10^{-3}$ with 100) is first-order truncation error, not instability. Halving $\Delta x$ would cut the
explicit limit by 4: for diffusion, explicit methods pay $O(\Delta x^{-2})$ steps, which is why implicit
methods (often the second-order **Crank–Nicolson** scheme) are standard for parabolic PDEs.
:::

## Adaptive steps and `solve_ivp`

A fixed step wastes effort where the solution is smooth and is too large where it changes fast. **Adaptive**
solvers estimate the local error at each step, typically with an **embedded pair**: two Runge–Kutta formulas
of orders $p$ and $p+1$ sharing the same $\mathbf f$ evaluations, whose difference estimates the error of
the lower one. If the estimate exceeds the tolerance $\text{atol} + \text{rtol}\,|\mathbf y|$, the step is
rejected and retried smaller; otherwise the next step is enlarged. `scipy.integrate.solve_ivp` provides:

| `method=` | Type | Use for |
|---|---|---|
| `"RK45"` (default), `"DOP853"` | explicit RK pairs of order 5 and 8 | non-stiff problems; DOP853 for tight tolerances |
| `"Radau"`, `"BDF"` | implicit | stiff problems (chemistry, diffusion, circuits) |
| `"LSODA"` | switches automatically | when you do not know |

Key options: `rtol` and `atol` (the defaults, $10^{-3}$ and $10^{-6}$, are loose: set them), `t_eval` or
`dense_output=True` for output at chosen times, and `events` for stopping when something happens.

:::example How far does a baseball fly?
**Problem.** A baseball (mass 0.145 kg, radius 3.66 cm, drag coefficient 0.3) leaves the bat 1 m above the
ground at 45 m/s. Air (density 1.2 kg/m³) exerts a drag force $-\tfrac12\rho C_dA|\mathbf v|\mathbf v$. Find the
range for launch angles from 30° to 50° and the best angle.

**Plan.** State $(x, y, v_x, v_y)$. Stop the integration when the ball hits the ground with an **event**
function that returns $y$, marked `terminal` (stop) and with `direction = -1` (only when $y$ is decreasing).
The solver locates the event time by root finding on its dense output.

**Solution.**

1. $k = \rho C_dA/(2m)$, so $\dot{\mathbf v} = -k|\mathbf v|\mathbf v - g\hat{\mathbf y}$.
2. For each angle, `solve_ivp(..., events=ground, rtol=1e-10, atol=1e-10)`; the landing point is in `sol.y_events`.
3. Compare with the vacuum range.

```python run
import numpy as np
from scipy.integrate import solve_ivp

g, m, Cd, rho, r = 9.81, 0.145, 0.3, 1.2, 0.0366
k = 0.5 * rho * Cd * np.pi * r**2 / m

def rhs(t, s):
    x, y, vx, vy = s
    v = np.hypot(vx, vy)
    return [vx, vy, -k * v * vx, -g - k * v * vy]

def ground(t, s):
    return s[1]
ground.terminal = True
ground.direction = -1

v0 = 45.0
for deg in range(30, 51, 5):
    a = np.radians(deg)
    sol = solve_ivp(rhs, [0, 30], [0, 1, v0 * np.cos(a), v0 * np.sin(a)],
                    events=ground, rtol=1e-10, atol=1e-10)
    x_land, t_land = sol.y_events[0][0][0], sol.t_events[0][0]
    vac = v0 * np.cos(a) / g * (v0 * np.sin(a) + np.sqrt((v0 * np.sin(a))**2 + 2 * g))
    print(f"{deg}°: range {x_land:6.1f} m in {t_land:.2f} s   (vacuum {vac:5.1f} m)  [{sol.nfev} f-evaluations]")
```

**Check.** Drag cuts the range from over 200 m to under 120 m, and the best angle drops to about 40°,
because a high, slow trajectory spends longer losing speed to the air. Each solve took a few hundred evaluations
of $\mathbf f$ at a tolerance of $10^{-10}$. A good habit: rerun with a tolerance ten times smaller and check
that the answer does not change in the digits you report.
:::

## Long times: symplectic integrators

For a conservative system such as a planet, a pendulum or a molecule, the most important property of the
true solution is often not its exact position after a long time but that it **conserves energy** (and
angular momentum, phase-space volume). General-purpose methods do not respect this. Their energy error
drifts steadily, so after enough orbits the planet spirals into the Sun or escapes.

For Hamiltonian systems $\ddot{\mathbf x} = \mathbf a(\mathbf x)$, the **velocity Verlet** method (equivalently
**leapfrog**) is

$$ \mathbf v_{n+\frac12} = \mathbf v_n + \tfrac h2\,\mathbf a(\mathbf x_n), \quad
\mathbf x_{n+1} = \mathbf x_n + h\,\mathbf v_{n+\frac12}, \quad
\mathbf v_{n+1} = \mathbf v_{n+\frac12} + \tfrac h2\,\mathbf a(\mathbf x_{n+1}). $$

It is second order, needs one force evaluation per step, is **time reversible**, and is **symplectic**: it
exactly preserves phase-space volume. A deep theorem (backward error analysis, lesson 1 again) shows it
exactly follows a slightly modified Hamiltonian, so its energy error stays **bounded**, oscillating at $O(h^2)$
for exponentially long times instead of drifting. This is why molecular dynamics codes and solar-system
integrators use Verlet and its higher-order relatives. You met its first-order cousin, symplectic Euler, in
sci-200.

```python run
import numpy as np

g_L = 1.0                                     # pendulum with g/L = 1
acc = lambda th: -g_L * np.sin(th)
energy = lambda th, om: 0.5 * om**2 - g_L * np.cos(th)

def run(method, h=0.1, steps=20_000, th=2.0, om=0.0):
    E0, Es = energy(th, om), []
    for n in range(steps):
        if method == "euler":
            th, om = th + h * om, om + h * acc(th)
        elif method == "rk4":
            f = lambda y: np.array([y[1], acc(y[0])])
            y = np.array([th, om])
            k1 = f(y); k2 = f(y + h / 2 * k1); k3 = f(y + h / 2 * k2); k4 = f(y + h * k3)
            th, om = y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        else:                                  # velocity Verlet
            om_half = om + h / 2 * acc(th)
            th = th + h * om_half
            om = om_half + h / 2 * acc(th)
        if n % 5000 == 4999:
            Es.append(energy(th, om) - E0)
    return Es

for method in ["euler", "rk4", "verlet"]:
    print(f"{method:6s} energy error at t = 500, 1000, 1500, 2000:", " ".join(f"{e: .1e}" for e in run(method)))
```

Euler's energy explodes. RK4 is far more accurate per step, but its energy error grows linearly with time,
without bound. Verlet's error is larger than RK4's at first but stays at the same small level forever. For
short, accurate trajectories choose a high-order adaptive method; for long simulations of conservative systems
choose a symplectic one. The module project asks you to see this for a planetary orbit.

:::warning Common mistakes
1. **Accumulating time with `t += h`.** Use `t = t0 + n*h` (sci-200's Patriot lesson). Also make sure the last
   step lands exactly on the final time.
2. **Mixing old and new values in a system.** In Euler, compute every component from the *old* state; writing
   `x = x + h*v` and then `v = v - h*x` uses the new `x` and silently becomes a different (symplectic) method.
3. **Trusting the default tolerances of `solve_ivp`.** `rtol=1e-3` gives about three digits. Set `rtol` and
   `atol` for your problem, and check by tightening them.
4. **Using an explicit method on a stiff problem.** Symptoms: tiny steps, huge `nfev`, or a solution that
   explodes when the step is increased slightly. Switch to `Radau`, `BDF` or `LSODA`.
5. **Confusing instability with inaccuracy.** Instability grows geometrically and appears suddenly above a
   step threshold; truncation error shrinks smoothly as $h^p$.
6. **Judging a long-time integrator by short-time accuracy.** For orbits and molecules, check conserved
   quantities over the whole run.
:::

:::quiz Quick check
- q: "A method has local truncation error $O(h^5)$. What is its global order?"
  options: ["5", "4", "6", "It depends on the problem"]
  answer: B
  solution: |
    1. Reaching a fixed time takes $T/h$ steps.
    2. Adding $T/h$ local errors of size $Ch^5$ gives a global error of order $h^4$.
    3. So the method is of order **4** (this is RK4). 5 confuses local and global error; 6 goes the wrong way.
- q: "Forward Euler is applied to $y' = -500y$. For which step sizes does the numerical solution decay?"
  options: ["$h < 0.004$", "$h < 0.002$", "$h < 0.02$", "All $h > 0$"]
  answer: A
  solution: |
    1. Each step multiplies $y$ by $R = 1 + h\lambda = 1 - 500h$.
    2. Decay needs $|1 - 500h| < 1$, i.e. $0 < h < 2/500 = 0.004$: **A**.
    3. B is the limit for monotone (non-oscillating) decay, $1 - 500h > 0$; D describes backward Euler, not forward Euler.
- q: "Which statements are true? Select all that apply."
  type: multi
  options:
    - "Backward Euler is stable for $y' = \\lambda y$ with any $h > 0$ when $\\operatorname{Re}\\lambda < 0$."
    - "Stiffness means the solution itself changes very rapidly everywhere."
    - "Velocity Verlet keeps the energy error of a harmonic oscillator bounded for very long times."
    - "Each step of an implicit method requires solving an equation for the new state."
  answer: [A, C, D]
  solution: |
    1. A: $|R(z)| = 1/|1 - z| < 1$ whenever $\operatorname{Re} z < 0$.
    2. B is false: in a stiff problem the *fast* modes have died out and the solution is smooth, yet explicit methods are still limited by them.
    3. C: Verlet is symplectic, so it follows a nearby conserved energy and does not drift.
    4. D: the new state appears on both sides of the update, so a linear or nonlinear solve is needed.
- q: "Explicit Euler for the heat equation is stable for $h \\le \\Delta x^2/(2D)$. If you halve $\\Delta x$, how many more steps do you need to reach the same time?"
  options: ["2 times as many", "4 times as many", "8 times as many", "The same number"]
  answer: B
  solution: |
    1. The stable step scales as $\Delta x^2$.
    2. Halving $\Delta x$ divides the maximum step by 4, so you need **4 times** as many steps (and each step also has twice as many unknowns).
:::

## Exercises

:::exercise [easy] Forward Euler for systems
Write `euler(f, y0, t0, t1, n)` that integrates $\mathbf y' = \mathbf f(t, \mathbf y)$ from `t0` to `t1` in `n`
equal steps and returns the final state as a NumPy array.

```python starter
import numpy as np

def euler(f, y0, t0, t1, n):
    # your code here
    pass
```

```python tests
import numpy as np
y = euler(lambda t, y: -y, [1.0], 0, 1, 1)
assert np.allclose(y, [0.0]), "one step of h = 1 on y' = -y gives 0"
y = euler(lambda t, y: np.array([y[1], -y[0]]), [1.0, 0.0], 0, 1, 2)
assert np.allclose(y, [0.75, -1.0]), f"two steps of the oscillator: got {y}"
y = euler(lambda t, y: np.array([2 * t]), [0.0], 0, 1, 1000)
assert abs(y[0] - 1) < 2e-3, "y' = 2t gives t^2 to first order"
```

:::solution
```python
import numpy as np

def euler(f, y0, t0, t1, n):
    h = (t1 - t0) / n
    y = np.array(y0, dtype=float)
    for i in range(n):
        y = y + h * np.asarray(f(t0 + i * h, y))
    return y
```
Every component is updated from the old state at once (the right-hand side is evaluated before `y` is
replaced), and the time is computed as `t0 + i*h` instead of accumulated. For the oscillator with $h = 0.5$:
$(1, 0) \to (1, -0.5) \to (0.75, -1)$.
:::
:::

:::exercise [easy] A damped pendulum as a first-order system
Write `pendulum(t, y, g=9.81, L=1.0, gamma=0.0)` returning the derivative of $\mathbf y = (\theta, \omega)$ for
$\ddot\theta = -(g/L)\sin\theta - \gamma\dot\theta$, as a NumPy array, in the form `solve_ivp` expects.

```python starter
import numpy as np

def pendulum(t, y, g=9.81, L=1.0, gamma=0.0):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.integrate import solve_ivp
assert np.allclose(pendulum(0, [0.0, 2.0]), [2.0, 0.0])
assert np.allclose(pendulum(0, [np.pi / 2, 0.0], g=10, L=2), [0.0, -5.0])
assert np.allclose(pendulum(0, [0.0, 1.0], gamma=0.5), [1.0, -0.5])
sol = solve_ivp(pendulum, [0, 2.0060666807106475], [0.01, 0.0], rtol=1e-10, atol=1e-12)
assert abs(sol.y[0, -1] - 0.01) < 1e-6, "a small swing returns after one period 2*pi*sqrt(L/g)"
```

:::solution
```python
import numpy as np

def pendulum(t, y, g=9.81, L=1.0, gamma=0.0):
    theta, omega = y
    return np.array([omega, -(g / L) * np.sin(theta) - gamma * omega])
```
Naming $\omega = \dot\theta$ turns one second-order equation into two first-order ones. The signature
`f(t, y, ...)` is the one every SciPy integrator expects (extra parameters go in through `args=` or a lambda),
even when, as here, $t$ is not used.
:::
:::

:::exercise [medium] An RK4 step and its order
Write `rk4_step(f, t, y, h)` returning the next state of the classical RK4 method, and
`rk4(f, y0, t0, t1, n)` that takes `n` steps and returns the final state.

```python starter
import numpy as np

def rk4_step(f, t, y, h):
    # your code here
    pass

def rk4(f, y0, t0, t1, n):
    # your code here
    pass
```

```python tests
import numpy as np
f = lambda t, y: y * np.cos(t)                   # exact solution exp(sin t)
e1 = abs(rk4(f, [1.0], 0, 3, 20)[0] - np.exp(np.sin(3)))
e2 = abs(rk4(f, [1.0], 0, 3, 40)[0] - np.exp(np.sin(3)))
assert 13 < e1 / e2 < 19, f"RK4 should gain a factor of about 16 per halving, got {e1 / e2:.1f}"
y = rk4_step(lambda t, y: np.array([1.0, 2 * t]), 0.0, np.array([0.0, 0.0]), 1.0)
assert np.allclose(y, [1.0, 1.0]), "RK4 integrates polynomials in t of low degree exactly"
```

:::hint
Write the four stages exactly as in the formula; make sure each stage uses the *previous* stage's slope
($\mathbf k_2$ uses $\mathbf k_1$, $\mathbf k_3$ uses $\mathbf k_2$, $\mathbf k_4$ uses $\mathbf k_3$ with a full step).
:::

:::solution
```python
import numpy as np

def rk4_step(f, t, y, h):
    y = np.asarray(y, dtype=float)
    k1 = np.asarray(f(t, y))
    k2 = np.asarray(f(t + h / 2, y + h / 2 * k1))
    k3 = np.asarray(f(t + h / 2, y + h / 2 * k2))
    k4 = np.asarray(f(t + h, y + h * k3))
    return y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)

def rk4(f, y0, t0, t1, n):
    h = (t1 - t0) / n
    y = np.array(y0, dtype=float)
    for i in range(n):
        y = rk4_step(f, t0 + i * h, y, h)
    return y
```
When $\mathbf f$ depends only on $t$, RK4 reduces to Simpson's rule, which is exact for polynomials up to
degree 3, so $y' = 2t$ is integrated exactly. The error ratio of about 16 on halving $h$ confirms fourth order.
:::
:::

:::exercise [medium] The explicit stability limit
For $\mathbf y' = A\mathbf y$, forward Euler is stable when $|1 + h\lambda| \le 1$ for every eigenvalue $\lambda$.
For $\operatorname{Re}\lambda < 0$ this means $h \le -2\operatorname{Re}\lambda/|\lambda|^2$. Write
`euler_max_step(A)` that returns the largest stable $h$ (the minimum of that bound over all eigenvalues),
or `0.0` if any eigenvalue has $\operatorname{Re}\lambda \ge 0$.

```python starter
import numpy as np

def euler_max_step(A):
    # your code here
    pass
```

```python tests
import numpy as np
assert np.isclose(euler_max_step(np.array([[-500.0]])), 0.004)
assert np.isclose(euler_max_step(np.diag([-1.0, -1000.0])), 0.002), "stiff: the fast mode sets the limit"
N, dx = 49, 1 / 50
A = (np.diag(-2 * np.ones(N)) + np.diag(np.ones(N - 1), 1) + np.diag(np.ones(N - 1), -1)) / dx**2
h = euler_max_step(A)
assert dx**2 / 2 < h < 1.001 * dx**2 / 2, f"heat equation limit is just above dx^2/2, got {h}"
assert euler_max_step(np.array([[0.0, 1.0], [-1.0, 0.0]])) == 0.0, "an undamped oscillator is never stable for Euler"
```

:::hint
`np.linalg.eigvals(A)` returns complex eigenvalues for a general matrix; use `.real` and `np.abs`.
:::

:::solution
```python
import numpy as np

def euler_max_step(A):
    lam = np.linalg.eigvals(np.asarray(A, dtype=float))
    if np.any(lam.real >= 0):
        return 0.0
    return float(np.min(-2 * lam.real / np.abs(lam)**2))
```
$|1 + h\lambda|^2 = 1 + 2h\operatorname{Re}\lambda + h^2|\lambda|^2 \le 1$ gives the bound. For a real negative
$\lambda$ it is $2/|\lambda|$. The heat-equation matrix has $\lambda_{\min} = -\tfrac{4}{\Delta x^2}\cos^2\!\bigl(\tfrac{\pi}{2(N+1)}\bigr)$,
just inside $-4/\Delta x^2$, so the limit is just above $\Delta x^2/2$. Purely imaginary eigenvalues (an undamped
oscillator) lie outside Euler's stability disc for every $h$, which is why Euler's energy always grows.
:::
:::

:::exercise [hard] Backward Euler for linear systems
Write `backward_euler(A, y0, T, n)` that integrates $\mathbf y' = A\mathbf y$ to time `T` in `n` steps of
backward Euler and returns the final state. Factorise $I - hA$ only once.

```python starter
import numpy as np
from scipy.linalg import lu_factor, lu_solve

def backward_euler(A, y0, T, n):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.linalg import expm
A = np.array([[-1000.0, 1.0], [0.0, -1.0]])        # stiff: rates 1000 and 1
y0 = np.array([1.0, 1.0])
exact = expm(A * 2.0) @ y0
y = backward_euler(A, y0, 2.0, 20)
assert np.all(np.isfinite(y)) and np.abs(y).max() < 1, "stable with h = 0.1, far above 2/1000"
e1 = np.abs(backward_euler(A, y0, 2.0, 200) - exact).max()
e2 = np.abs(backward_euler(A, y0, 2.0, 400) - exact).max()
assert 1.8 < e1 / e2 < 2.2, f"backward Euler is first order, ratio {e1 / e2:.2f}"
```

:::hint
$(I - hA)\mathbf y_{n+1} = \mathbf y_n$. `lu = lu_factor(np.eye(len(y0)) - h * A)` before the loop, and
`y = lu_solve(lu, y)` inside it.
:::

:::solution
```python
import numpy as np
from scipy.linalg import lu_factor, lu_solve

def backward_euler(A, y0, T, n):
    A = np.asarray(A, dtype=float)
    h = T / n
    lu = lu_factor(np.eye(A.shape[0]) - h * A)
    y = np.array(y0, dtype=float)
    for _ in range(n):
        y = lu_solve(lu, y)
    return y
```
Factorising costs $O(N^3)$ once; each step is then two triangular solves of $O(N^2)$ (lesson 6). The step
$h = 0.1$ makes $h\lambda = -100$ for the fast mode, far outside forward Euler's stability region, but
$R = 1/101$ simply damps that mode, which is physically right since it has long since decayed. Accuracy is
still governed by the slow mode, with first-order error.
:::
:::

:::exercise [hard] Velocity Verlet
Write `verlet(acc, x0, v0, h, n)` that integrates $\ddot x = a(x)$ in one dimension with velocity Verlet and
returns arrays `x` and `v` of length `n + 1` (including the initial state).

```python starter
import numpy as np

def verlet(acc, x0, v0, h, n):
    # your code here
    pass
```

```python tests
import numpy as np
acc = lambda x: -x
x, v = verlet(acc, 1.0, 0.0, 0.05, 20_000)          # 1000 time units
E = 0.5 * v**2 + 0.5 * x**2
assert len(x) == 20_001 and len(v) == 20_001
assert np.abs(E - 0.5).max() < 1e-3, "energy error must stay bounded and small"
assert abs(np.abs(E[-2000:] - 0.5).max() - np.abs(E[:2000] - 0.5).max()) < 1e-5, "no drift"
xb, vb = verlet(acc, x[-1], -v[-1], 0.05, 20_000)  # run backwards
assert abs(xb[-1] - 1.0) < 1e-9 and abs(vb[-1]) < 1e-9, "Verlet is time reversible"
e1 = abs(verlet(acc, 1.0, 0.0, 0.1, 10)[0][-1] - np.cos(1.0))
e2 = abs(verlet(acc, 1.0, 0.0, 0.05, 20)[0][-1] - np.cos(1.0))
assert 3.5 < e1 / e2 < 4.5, "second order"
```

:::hint
Store the acceleration at the current position and reuse it: each step needs one new call of `acc`.
:::

:::solution
```python
import numpy as np

def verlet(acc, x0, v0, h, n):
    x = np.empty(n + 1)
    v = np.empty(n + 1)
    x[0], v[0] = x0, v0
    a = acc(x0)
    for i in range(n):
        v_half = v[i] + 0.5 * h * a
        x[i + 1] = x[i] + h * v_half
        a = acc(x[i + 1])
        v[i + 1] = v_half + 0.5 * h * a
    return x, v
```
The kick-drift-kick structure is symmetric in time: reversing the velocity and stepping again retraces the
path exactly (up to rounding), which is the property the backward test checks. Symmetry and symplecticity
together mean the method conserves a "shadow" energy $E + O(h^2)$, so the observed energy error oscillates
at about $h^2/8 \approx 3 \times 10^{-4}$ here, with no growth over 1000 time units.
:::
:::

:::summary
- Write every ODE as a first-order system $\mathbf y' = \mathbf f(t, \mathbf y)$. A method with local error $O(h^{p+1})$ has global error $O(h^p)$: Euler is order 1, midpoint order 2, **RK4** order 4.
- **Stability** is studied with $y' = \lambda y$: each step multiplies by $R(h\lambda)$, and every $h\lambda$ of the problem must lie in the **stability region**. Forward Euler needs $h \le 2/|\lambda|$ for real $\lambda$.
- **Stiff** problems have widely separated time scales; explicit methods are throttled by the fastest one. **Implicit** methods such as backward Euler are A-stable but need a solve per step.
- Finite differences in space turn a PDE into a large ODE system (**method of lines**); the heat equation is stiff, with explicit limit $h \le \Delta x^2/2D$.
- `solve_ivp` adapts its steps with embedded pairs: set `rtol`/`atol`, use `events` to stop at a condition, and choose `Radau`, `BDF` or `LSODA` for stiff problems.
- For long runs of conservative systems use a **symplectic** integrator such as velocity Verlet: its energy error stays bounded, while RK methods drift.
:::
