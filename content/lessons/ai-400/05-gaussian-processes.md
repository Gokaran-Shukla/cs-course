---
title: "Gaussian processes"
minutes: 120
objectives:
  - "Explain a Gaussian process as a distribution over functions and derive it from Bayesian linear regression with infinitely many features"
  - "Choose and combine kernels (squared exponential, Matérn, periodic, linear) and sample functions from a GP prior"
  - "Derive and implement GP regression with a Cholesky factorisation, including predictive variances"
  - "Fit kernel hyperparameters by maximising the log marginal likelihood, and explain its data-fit and complexity terms"
  - "Recognise the cost and practical pitfalls of GPs and the standard remedies"
---

You are computing the binding curve of a diatomic molecule: the energy as a function of bond length. Each point is a quantum
chemistry calculation that takes an hour, so you have six of them. You need the whole curve, the equilibrium bond length, the
curvature at the minimum (which gives the vibrational frequency), and, before you spend another hour, an answer to the question
*where would one more calculation teach me the most?* A polynomial fit gives a curve but no idea of where it is unreliable. A neural
network needs far more than six points. What you want is a model that interpolates smoothly between points, says "I don't know" far
from them, and lets the data decide how wiggly the curve may be. That model is a **Gaussian process** (GP), the Bayesian answer to
regression with few, expensive data points, and the engine of the Bayesian optimisation of lesson 6.

## From weights to functions

Start from Bayesian linear regression (lesson 1) with features $\boldsymbol\phi(x) \in \mathbb R^M$ and prior $\mathbf w \sim \mathcal N(\mathbf 0, \Sigma_p)$. The
function $f(x) = \mathbf w^\top\boldsymbol\phi(x)$ is random, because $\mathbf w$ is. At any finite set of inputs $x_1, \dots, x_n$ the values
$\mathbf f = (f(x_1), \dots, f(x_n))$ are a linear map of a Gaussian, hence jointly Gaussian, with

$$
\mathbb E[f(x)] = 0, \qquad \mathrm{cov}\big(f(x), f(x')\big) = \boldsymbol\phi(x)^\top\Sigma_p\,\boldsymbol\phi(x') =: k(x, x').
$$

The weights have disappeared: everything about the prior over functions is in the **covariance function** or **kernel** $k$. That
suggests a change of viewpoint. Forget the weights and *specify the kernel directly*. A **Gaussian process** with mean function $m(x)$
and kernel $k(x, x')$, written $f \sim \mathcal{GP}(m, k)$, is a distribution over functions such that for every finite set of inputs

$$
\big(f(x_1), \dots, f(x_n)\big) \sim \mathcal N(\mathbf m, K), \qquad m_i = m(x_i),\ K_{ij} = k(x_i, x_j).
$$

Why is this more than relabelling? Because the kernel can correspond to *infinitely many* features. Put Gaussian bumps
$\phi_c(x) = \exp\big(-(x - c)^2/\ell^2\big)$ at centres $c$ spaced $\Delta$ apart along the whole real line, each with prior variance
proportional to $\Delta$. As $\Delta \to 0$ the sum over centres becomes an integral of a product of two Gaussians, which is again a Gaussian:

$$
k(x, x') \propto \int e^{-(x - c)^2/\ell^2}e^{-(x' - c)^2/\ell^2}\,dc \ \propto\ \exp\!\Big(-\frac{(x - x')^2}{2\ell^2}\Big).
$$

That is the **squared exponential** kernel, a model with infinitely many basis functions that costs nothing extra to use: computations
involve only the $n \times n$ matrix $K$ at the data. This is the **kernel trick** of ai-201 lesson 5, now in a Bayesian setting.

## Kernels: encoding what you believe about the function

The kernel decides which functions are plausible. The common ones, with $r = |x - x'|$ (or a Euclidean distance in several
dimensions):

| Kernel | $k(r)$ | Functions it generates |
|---|---|---|
| **Squared exponential** (RBF) | $\sigma_f^2\exp(-r^2/2\ell^2)$ | infinitely differentiable, very smooth |
| **Matérn 5/2** | $\sigma_f^2\big(1 + \frac{\sqrt5 r}{\ell} + \frac{5r^2}{3\ell^2}\big)e^{-\sqrt5 r/\ell}$ | twice differentiable: smooth but realistic |
| **Matérn 3/2** | $\sigma_f^2\big(1 + \frac{\sqrt3 r}{\ell}\big)e^{-\sqrt3 r/\ell}$ | once differentiable |
| **Exponential** (Matérn 1/2) | $\sigma_f^2 e^{-r/\ell}$ | continuous but nowhere differentiable (the Ornstein-Uhlenbeck process) |
| **Periodic** | $\sigma_f^2\exp\big(-2\sin^2(\pi r/p)/\ell^2\big)$ | repeats exactly with period $p$ |
| **Linear** | $\sigma_b^2 + \sigma_v^2\,x x'$ | straight lines: Bayesian linear regression again |

Two hyperparameters appear everywhere. The **length-scale** $\ell$ is the distance over which the function changes appreciably:
points closer than $\ell$ are strongly correlated. The **signal variance** $\sigma_f^2$ sets the typical size of $f$. In several dimensions,
a separate length-scale per input dimension, $r^2 = \sum_d (x_d - x_d')^2/\ell_d^2$, is called **automatic relevance determination** (ARD):
a dimension with a huge fitted $\ell_d$ barely matters.

A function $k$ is a valid kernel exactly when every matrix $K$ it produces is **positive semidefinite** (math-220), since $K$ must be a
covariance. You can build new kernels from old: **sums** ($f = f_1 + f_2$ for independent GPs, such as a smooth trend plus a periodic
component) and **products** (such as periodic times squared exponential, a "locally periodic" function whose pattern drifts) of valid
kernels are valid.

To **sample** functions from the prior, pick a dense grid, build $K$, factor $K = LL^\top$ with a Cholesky decomposition and set
$\mathbf f = L\mathbf z$ with $\mathbf z \sim \mathcal N(\mathbf 0, I)$; then $\mathrm{cov}(\mathbf f) = LL^\top = K$. A tiny **jitter** $10^{-8}I$ on the diagonal keeps the
factorisation stable, because smooth kernels make $K$ numerically singular.

```python run
import numpy as np

def sq_exp(x1, x2, ell=1.0, sf=1.0):
    return sf**2 * np.exp(-0.5 * (x1[:, None] - x2[None, :]) ** 2 / ell**2)

def matern52(x1, x2, ell=1.0, sf=1.0):
    r = np.abs(x1[:, None] - x2[None, :]) / ell
    return sf**2 * (1 + np.sqrt(5) * r + 5 * r**2 / 3) * np.exp(-np.sqrt(5) * r)

def exponential(x1, x2, ell=1.0, sf=1.0):
    return sf**2 * np.exp(-np.abs(x1[:, None] - x2[None, :]) / ell)

def periodic(x1, x2, ell=1.0, sf=1.0, p=2.0):
    return sf**2 * np.exp(-2 * np.sin(np.pi * np.abs(x1[:, None] - x2[None, :]) / p) ** 2 / ell**2)

x = np.linspace(0, 10, 500)
rng = np.random.default_rng(0)
print(f"{'kernel':12s} {'zero crossings':>15s} {'mean |slope|':>13s}  (5 samples each, ell = 1)")
for name, k in [("sq. exp.", sq_exp), ("Matern 5/2", matern52), ("exponential", exponential), ("periodic", periodic)]:
    K = k(x, x) + 1e-8 * np.eye(len(x))
    L = np.linalg.cholesky(K)
    F = L @ rng.normal(size=(len(x), 5))                     # five sample functions, as columns
    crossings = np.mean(np.sum(np.diff(np.sign(F), axis=0) != 0, axis=0))
    slope = np.mean(np.abs(np.diff(F, axis=0))) / (x[1] - x[0])
    print(f"{name:12s} {crossings:15.1f} {slope:13.2f}")
print("eigenvalues of K (sq. exp.) span", f"{np.linalg.eigvalsh(sq_exp(x, x)).max():.1e} down to"
      f" {np.abs(np.linalg.eigvalsh(sq_exp(x, x))).min():.1e}: numerically singular, hence the jitter")
```

All four kernels have the same length-scale, so their samples cross zero a similar number of times; but the exponential kernel's
samples have enormous apparent slopes on a fine grid, because they are rough at every scale, while the squared exponential's are
smooth. Physical quantities are rarely infinitely smooth, which is why Matérn 5/2 is a popular default.

## Gaussian process regression

Observations are noisy values of $f$: $y_i = f(x_i) + \varepsilon_i$ with $\varepsilon_i \sim \mathcal N(0, \sigma_n^2)$. Then the training targets and the
function values $\mathbf f_*$ at test inputs $X_*$ are jointly Gaussian (zero prior mean for now):

$$
\begin{pmatrix}\mathbf y\\ \mathbf f_*\end{pmatrix} \sim \mathcal N\!\left(\mathbf 0,
\begin{pmatrix} K + \sigma_n^2 I & K_*\\ K_*^\top & K_{**}\end{pmatrix}\right),
$$

with $K = k(X, X)$, $K_* = k(X, X_*)$ and $K_{**} = k(X_*, X_*)$. Prediction is conditioning, by the Schur-complement formula of lesson 2:

$$
\boxed{\ \bar{\mathbf f}_* = K_*^\top(K + \sigma_n^2I)^{-1}\mathbf y, \qquad
\mathrm{cov}(\mathbf f_*) = K_{**} - K_*^\top(K + \sigma_n^2I)^{-1}K_*\ }
$$

For a single test point the variance is $k(x_*, x_*) - \mathbf k_*^\top(K + \sigma_n^2I)^{-1}\mathbf k_*$: the prior variance minus what the data
explain. It is small near data and returns to the prior variance far away. Add $\sigma_n^2$ to predict a new noisy *observation* rather
than the function value. Notice that the mean is a weighted sum of kernel functions centred on the data,
$\bar f(x_*) = \sum_i\alpha_i k(x_i, x_*)$ with $\boldsymbol\alpha = (K + \sigma_n^2I)^{-1}\mathbf y$: exactly the **kernel ridge regression** predictor of
ai-201 with regularisation $\lambda = \sigma_n^2$. The GP adds the variance.

**The algorithm** (Rasmussen and Williams, Algorithm 2.1). Never invert the matrix. Factor once:

1. $L = \mathrm{cholesky}(K + \sigma_n^2I)$, cost $O(n^3/3)$.
2. $\boldsymbol\alpha = L^\top \backslash (L \backslash \mathbf y)$ (two triangular solves, $O(n^2)$).
3. For each test point: mean $\mathbf k_*^\top\boldsymbol\alpha$; $\mathbf v = L \backslash \mathbf k_*$; variance $k(x_*, x_*) - \mathbf v^\top\mathbf v$.

:::example The binding curve of a dimer
**Problem.** Six calculations of a dimer's energy (eV) at bond lengths $r$ (angstrom) are below, with noise standard deviation about
0.01 eV from convergence settings. Predict the curve on a fine grid with uncertainty, and estimate the equilibrium bond length.

| $r$ | 1.6 | 1.8 | 2.1 | 2.5 | 3.0 | 3.8 |
|---|---|---|---|---|---|---|

(The energies are generated in the code from a Morse potential, $V(r) = D_e(1 - e^{-a(r - r_e)})^2 - D_e$ with $D_e = 2$ eV, $a = 1.5$ per
angstrom and $r_e = 2.0$ angstrom, so we can check the answer.)

**Plan.** Use a Matérn 5/2 kernel with $\ell = 0.4$ angstrom and $\sigma_f = 1$ eV (the next section shows how to fit these) and
$\sigma_n = 0.01$. Compute the posterior with the Cholesky algorithm. For the equilibrium length, draw *joint* samples of the whole
curve from the posterior and take each sample's minimiser: the spread of those minimisers is the uncertainty of $r_e$.

**Solution.**

```python run
import numpy as np
from scipy.linalg import cholesky, solve_triangular
import matplotlib.pyplot as plt

morse = lambda r: 2.0 * (1 - np.exp(-1.5 * (r - 2.0))) ** 2 - 2.0
rng = np.random.default_rng(1)
r_train = np.array([1.6, 1.8, 2.1, 2.5, 3.0, 3.8])
E_train = morse(r_train) + rng.normal(0, 0.01, r_train.size)

def kern(a, b, ell=0.4, sf=1.0):
    """Matern 5/2 kernel."""
    d = np.abs(a[:, None] - b[None, :]) / ell
    return sf**2 * (1 + np.sqrt(5) * d + 5 * d**2 / 3) * np.exp(-np.sqrt(5) * d)

def gp_predict(X, y, Xs, noise=0.01, **kw):
    L = cholesky(kern(X, X, **kw) + noise**2 * np.eye(len(X)), lower=True)
    alpha = solve_triangular(L.T, solve_triangular(L, y, lower=True), lower=False)
    Ks = kern(X, Xs, **kw)
    V = solve_triangular(L, Ks, lower=True)
    mean = Ks.T @ alpha
    cov = kern(Xs, Xs, **kw) - V.T @ V
    return mean, cov

r = np.linspace(1.5, 4.5, 301)
mean, cov = gp_predict(r_train, E_train, r)
sd = np.sqrt(np.clip(np.diag(cov), 0, None))
for r0 in (1.7, 2.0, 2.3, 3.4, 4.5):
    i = np.argmin(np.abs(r - r0))
    print(f"r = {r0:.1f}:  GP {mean[i]:+.3f} +/- {sd[i]:.3f}   true {morse(r0):+.3f}")

# Uncertainty of the equilibrium bond length from joint posterior samples
inside = (r >= 1.6) & (r <= 3.8)
Lc = np.linalg.cholesky(cov[np.ix_(inside, inside)] + 1e-8 * np.eye(inside.sum()))
samples = mean[inside][:, None] + Lc @ rng.normal(size=(inside.sum(), 2000))
r_eq = r[inside][np.argmin(samples, axis=0)]
print(f"equilibrium bond length: {r_eq.mean():.3f} +/- {r_eq.std():.3f} angstrom (true 2.000)")

plt.figure(figsize=(6, 3.5))
plt.fill_between(r, mean - 2 * sd, mean + 2 * sd, alpha=0.3, label="GP mean +/- 2 sd")
plt.plot(r, mean, label="GP mean"); plt.plot(r, morse(r), "k--", lw=1, label="true Morse curve")
plt.plot(r_train, E_train, "o", label="calculations")
plt.xlabel("bond length r (angstrom)"); plt.ylabel("energy (eV)"); plt.legend(); plt.tight_layout(); plt.show()
```

1. Between the calculations the GP follows the true curve to within about 0.1 eV, and its error bars (0.1 to 0.3 eV near the
   minimum, 0.7 eV in the widest gap) cover the true values: with six points and a rough kernel it is honestly uncertain.
2. Beyond the last point (4.5 angstrom) the uncertainty grows to nearly the prior standard deviation of 1 eV, and the mean drifts
   towards the prior mean, 0. The physical energy there is about $-0.09$ eV, so the zero prior mean happens to be a fair guess.
3. Each joint posterior sample is a whole plausible curve; their minimisers put $r_e$ at about $2.05 \pm 0.18$ angstrom, consistent
   with the true 2.0.

**Check.** Swap in a squared exponential kernel with the same length-scale and rerun: the error bars shrink about fivefold and $r_e$
comes out as $1.98 \pm 0.05$, which looks better, but at $r = 1.7$ the prediction is then about four standard deviations from the truth.
The squared exponential assumes the curve is infinitely smooth, which a steep repulsive wall is not, so it is *overconfident*; the kernel
is an assumption, and the evidence of the next section is how to test it. The largest uncertainty inside the data range is in the
widest gap, between 3.0 and 3.8 angstrom: that is where a seventh calculation would help most for learning the curve, an idea lesson 6
turns into an algorithm. Finally, sampling *jointly* matters: drawing each grid point independently from its marginal would give jagged
curves and a meaningless spread of minimisers.
:::

## Learning the hyperparameters from the evidence

The example fixed $\ell$, $\sigma_f$ and $\sigma_n$ by hand. The Bayesian way to set them, collectively $\boldsymbol\theta$, is to maximise the
**marginal likelihood** (evidence) of lesson 1. Since $\mathbf y \sim \mathcal N(\mathbf 0, K_y)$ with $K_y = K_{\boldsymbol\theta} + \sigma_n^2I$,

$$
\log p(\mathbf y \mid X, \boldsymbol\theta) = \underbrace{-\tfrac12\mathbf y^\top K_y^{-1}\mathbf y}_{\text{data fit}}\ \underbrace{-\ \tfrac12\log|K_y|}_{\text{complexity penalty}}\ -\ \tfrac n2\log 2\pi .
$$

With the Cholesky factor, $\log|K_y| = 2\sum_i\log L_{ii}$, so the whole thing costs one factorisation. The two terms pull in opposite
directions. A short length-scale lets the GP fit every wiggle, making the data-fit term large, but it spreads prior probability
over a huge variety of functions, which the determinant term (the log volume of the Gaussian) punishes. A long length-scale is
simple but fits badly. The maximum balances them: the **Bayesian Occam's razor** again, now choosing a continuous complexity knob, with
no validation set needed.

Optimise over the logarithms of the hyperparameters (they must stay positive and vary over orders of magnitude) with a
quasi-Newton method such as L-BFGS. The marginal likelihood can have several local maxima (for example, "smooth function with lots of
noise" versus "wiggly function with little noise"), so restart from several initial values and keep the best.

:::example Fitting the length-scale of a noisy signal
**Problem.** Forty noisy measurements of a smooth signal (a sum of two sines) on $[0, 10]$, noise standard deviation 0.2. Fit $\ell$,
$\sigma_f$, $\sigma_n$ by maximising the log marginal likelihood, and see how the two terms trade off as $\ell$ varies.

**Plan.** Write the negative log marginal likelihood as a function of $\log\ell, \log\sigma_f, \log\sigma_n$; minimise with
`scipy.optimize.minimize` from several starts. Then print the two terms along a range of $\ell$, holding the others at their optimum.

**Solution.**

```python run
import numpy as np
from scipy.optimize import minimize

rng = np.random.default_rng(4)
X = np.sort(rng.uniform(0, 10, 40))
y = np.sin(X) + 0.5 * np.sin(2.3 * X) + rng.normal(0, 0.2, X.size)

def terms(log_params, X, y):
    ell, sf, sn = np.exp(log_params)
    K = sf**2 * np.exp(-0.5 * (X[:, None] - X[None, :]) ** 2 / ell**2) + (sn**2 + 1e-8) * np.eye(len(X))
    L = np.linalg.cholesky(K)
    alpha = np.linalg.solve(L.T, np.linalg.solve(L, y))
    return -0.5 * y @ alpha, -np.sum(np.log(np.diag(L)))       # data fit, complexity

def neg_lml(log_params, X, y):
    fit, comp = terms(log_params, X, y)
    return -(fit + comp - 0.5 * len(y) * np.log(2 * np.pi))

best = None
for start in ([0.0, 0.0, -1.0], [-2.0, 0.0, -3.0], [1.5, 0.5, 0.0]):
    res = minimize(neg_lml, start, args=(X, y), method="L-BFGS-B")
    if best is None or res.fun < best.fun:
        best = res
    print("start", start, "->", np.exp(res.x).round(3), "  -log p(y) =", round(res.fun, 3))
ell, sf, sn = np.exp(best.x)
print(f"\nbest: length-scale {ell:.2f}, signal sd {sf:.2f}, noise sd {sn:.3f} (true noise 0.2)")
print("\n  ell    data fit   complexity   log evidence")
for e in (0.1, 0.3, 0.6, ell, 2.0, 5.0):
    fit, comp = terms(np.log([e, sf, sn]), X, y)
    print(f"{e:5.2f}  {fit:9.2f}  {comp:11.2f}  {fit + comp - 20 * np.log(2 * np.pi):13.2f}")
```

1. From every start here the optimiser finds a length-scale of about 0.95 and a noise standard deviation of 0.19, close to the true 0.2.
2. In the table, a short length-scale gives the best data fit (least negative) but pays heavily in complexity; a long one is cheap
   but fits badly; the evidence peaks in between. (The complexity term is positive here because $K_y$ has many eigenvalues below 1;
   what matters is that it rises with $\ell$.)

**Check.** The fitted noise level is a strong sanity check, because you know the true value here. If a start converges to a much
larger noise and a very long length-scale ("everything is noise"), it has found an inferior local maximum, and its $-\log p(\mathbf y)$ is
higher: that is why we keep the best of several restarts.
:::

## Gaussian processes in practice

**Scaling.** Exact GPs cost $O(n^3)$ time and $O(n^2)$ memory: comfortable up to a few thousand points, painful beyond ten thousand.
Remedies include **sparse** or **inducing-point** approximations, which summarise the data through $m \ll n$ pseudo-points at cost $O(nm^2)$
(Titsias's variational sparse GP is the standard), structured kernels on grids, and iterative solvers (conjugate gradients, as in sci-400)
with GPU matrix-vector products.

**Inputs and outputs.** Standardise outputs (or use a constant mean function, fitted) and scale inputs so that one length-scale range
makes sense; with ARD, give each input its own length-scale. A **mean function** carries prior physics: for a binding curve, a fitted
Morse curve as the mean lets the GP model only the correction, and makes extrapolation behave.

**Derivatives.** Differentiation is linear, so derivatives of a GP are jointly Gaussian with the GP itself, with covariances given by
derivatives of the kernel. This lets you condition on observed gradients, such as forces from a quantum calculation, which is the idea
behind Gaussian approximation potentials (GAP) for machine-learned interatomic potentials, and gives you predicted forces for free.

**Beyond Gaussian likelihoods.** For classification or count data the posterior is no longer Gaussian, and you need the Laplace
approximation, expectation propagation or variational inference (lesson 4) to approximate it.

:::aside Neural networks and Gaussian processes
Radford Neal showed in 1996 that a one-hidden-layer neural network with random weights becomes a Gaussian process as the width goes
to infinity, by the central limit theorem: each output is a sum of many independent hidden-unit contributions. The same holds for deep
networks (the "neural network Gaussian process" kernels of 2018), and training very wide networks by gradient descent is described by
another kernel, the **neural tangent kernel**. These results tie the most flexible models in machine learning back to the simplest
nonparametric Bayesian one, and explain some of their behaviour, though finite networks learn features in ways infinite ones cannot.
:::

:::warning Common mistakes
1. **Inverting $K$ explicitly.** It is slow and numerically fragile. Use a Cholesky factorisation and triangular solves; add a small
   jitter if the factorisation fails.
2. **Confusing function and observation uncertainty.** The posterior variance of $f$ excludes the noise; a band for *new measurements*
   adds $\sigma_n^2$.
3. **Sampling points independently from their marginals.** For anything that depends on the shape of the curve (a minimum, a
   derivative, an integral), draw *joint* samples from the full posterior covariance.
4. **Unscaled inputs.** A length-scale initialised at 1 is meaningless if the inputs span $10^{-3}$ or $10^4$. Scale inputs and outputs, or
   initialise hyperparameters from the data's spread.
5. **Optimising hyperparameters once.** The marginal likelihood is multimodal; restart from several values and compare evidences.
   Also check that the optimum is not at a boundary (for example, noise shrunk to zero, which makes the GP interpolate noise).
6. **Trusting extrapolation.** Far from data a zero-mean stationary GP reverts to its prior mean and variance. If you need sensible
   extrapolation, put the physics in the mean function or the kernel (for example, a linear kernel for a trend).
:::

:::quiz Quick check
- q: "Far from all training points, the posterior of a zero-mean GP with a squared exponential kernel has"
  options: ['Mean near the average of the data and variance near the noise variance', 'Mean near the last observed value and variance near zero', 'Mean near 0 and variance near the prior variance sf^2', 'Undefined mean and infinite variance']
  answer: C
  solution: |
    1. Far away, $\mathbf k_* \approx \mathbf 0$ because the kernel decays with distance.
    2. Then the mean $\mathbf k_*^\top\boldsymbol\alpha \approx 0$ (the prior mean) and the variance $k(x_*, x_*) - \mathbf v^\top\mathbf v \approx \sigma_f^2$: **C**.
    3. B and A describe other models; D is wrong because the prior keeps everything finite.
- q: "In the log marginal likelihood, what does the term -0.5 log|K_y| do?"
  options: ['Rewards fitting the training targets closely', 'Penalises model complexity, favouring kernels that spread less probability over possible datasets', 'Normalises for the number of data points only', 'Penalises large noise variance only']
  answer: B
  solution: |
    1. $\log|K_y|$ is (up to constants) the log volume of the Gaussian over datasets; flexible models (short length-scales) have larger volume.
    2. Subtracting half of it penalises that flexibility: **B**.
    3. A is the data-fit term $-\frac12\mathbf y^\top K_y^{-1}\mathbf y$. C is the $-\frac n2\log 2\pi$ term. D is too narrow: the determinant depends on all hyperparameters.
- q: "Which of these are valid kernels (always give positive semidefinite matrices)? Select all that apply."
  type: multi
  options: ['The sum of a squared exponential kernel and a periodic kernel', 'The product of a linear kernel and a squared exponential kernel', 'A squared exponential kernel multiplied by -1', 'A Matérn 3/2 kernel with a length-scale of 0.01']
  answer: [A, B, D]
  solution: |
    1. A and B are valid: sums and products of valid kernels are valid.
    2. C is invalid: $-K$ has negative diagonal entries, so it cannot be a covariance.
    3. D is valid: any positive length-scale gives a valid Matérn kernel (just a very rough one).
- q: "A GP's posterior mean equals the prediction of which method from ai-201?"
  options: ['A support vector machine with hinge loss', 'k-nearest neighbours with k equal to the number of training points', 'Ordinary least squares on the raw inputs', 'Kernel ridge regression with regularisation equal to the noise variance']
  answer: D
  solution: |
    1. The mean is $\mathbf k_*^\top(K + \sigma_n^2 I)^{-1}\mathbf y$.
    2. Kernel ridge regression predicts $\mathbf k_*^\top(K + \lambda I)^{-1}\mathbf y$, the same with $\lambda = \sigma_n^2$: **D**.
    3. B, C and A are different estimators; the GP adds a predictive variance on top of the kernel ridge mean.
:::

## Exercises

:::exercise [easy] An ARD squared exponential kernel
Write `ard_kernel(X1, X2, ells, sf)` for inputs of shape `(n, d)` and `(m, d)`, returning the `(n, m)` matrix
$\sigma_f^2\exp\big(-\frac12\sum_d (x_d - x'_d)^2/\ell_d^2\big)$. Avoid Python loops over points.

```python starter
import numpy as np

def ard_kernel(X1, X2, ells, sf):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X1, X2 = rng.normal(size=(5, 3)), rng.normal(size=(4, 3))
ells = np.array([0.5, 1.0, 2.0])
K = ard_kernel(X1, X2, ells, 1.5)
assert K.shape == (5, 4)
ref = np.array([[1.5**2 * np.exp(-0.5 * np.sum(((a - b) / ells) ** 2)) for b in X2] for a in X1])
assert np.allclose(K, ref)
Kxx = ard_kernel(X1, X1, ells, 1.5)
assert np.allclose(np.diag(Kxx), 2.25) and np.allclose(Kxx, Kxx.T)
assert np.linalg.eigvalsh(Kxx).min() > -1e-10, "a kernel matrix must be positive semidefinite"
```

:::solution
```python
import numpy as np

def ard_kernel(X1, X2, ells, sf):
    A, B = X1 / ells, X2 / ells
    sq = np.sum(A**2, 1)[:, None] + np.sum(B**2, 1)[None, :] - 2 * A @ B.T
    return sf**2 * np.exp(-0.5 * np.maximum(sq, 0.0))
```
Dividing each input dimension by its length-scale turns ARD into an ordinary squared exponential in rescaled coordinates. The identity
$\lVert a - b\rVert^2 = \lVert a\rVert^2 + \lVert b\rVert^2 - 2a^\top b$ computes all distances with one matrix product; clipping at 0 removes tiny negative
values from rounding.
:::
:::

:::exercise [easy] Sampling from a GP prior
Write `sample_prior(K, n_samples, seed, jitter=1e-8)` returning an array of shape `(len(K), n_samples)` whose columns are draws from
$\mathcal N(\mathbf 0, K)$, using a Cholesky factor of $K + \text{jitter}\cdot I$.

```python starter
import numpy as np

def sample_prior(K, n_samples, seed=0, jitter=1e-8):
    pass
```

```python tests
import numpy as np
x = np.linspace(0, 1, 6)
K = np.exp(-0.5 * (x[:, None] - x[None, :]) ** 2 / 0.3**2)
F = sample_prior(K, 200_000, seed=1)
assert F.shape == (6, 200_000)
assert np.allclose(np.cov(F), K, atol=0.01)
x = np.linspace(0, 1, 300)
F = sample_prior(np.exp(-0.5 * (x[:, None] - x[None, :]) ** 2), 3)
assert np.all(np.isfinite(F)), "a smooth kernel on a dense grid needs the jitter"
```

:::solution
```python
import numpy as np

def sample_prior(K, n_samples, seed=0, jitter=1e-8):
    L = np.linalg.cholesky(K + jitter * np.eye(len(K)))
    return L @ np.random.default_rng(seed).normal(size=(len(K), n_samples))
```
If $\mathbf z \sim \mathcal N(\mathbf 0, I)$ then $L\mathbf z$ has covariance $L\,I\,L^\top = K$. On a dense grid the squared exponential kernel matrix has
eigenvalues far below machine precision, so without jitter the factorisation fails; $10^{-8}$ corresponds to a noise standard deviation of
$10^{-4}$, invisible in the samples.
:::
:::

:::exercise [medium] GP posterior with Cholesky
Write `gp_posterior(X, y, Xs, kernel, noise)` returning `(mean, var)` of the latent function at the test inputs (1D arrays), where
`kernel(a, b)` returns a kernel matrix and `noise` is $\sigma_n$. Use a Cholesky factorisation and triangular solves.

```python starter
import numpy as np
from scipy.linalg import cholesky, solve_triangular

def gp_posterior(X, y, Xs, kernel, noise):
    pass
```

```python tests
import numpy as np
k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / 0.5**2)
X = np.array([-1.0, 0.0, 0.7, 2.0]); y = np.sin(3 * X)
Xs = np.linspace(-3, 3, 13)
mean, var = gp_posterior(X, y, Xs, k, 0.1)
Ky = k(X, X) + 0.01 * np.eye(4)
assert np.allclose(mean, k(X, Xs).T @ np.linalg.solve(Ky, y))
assert np.allclose(var, 1 - np.sum(k(X, Xs) * np.linalg.solve(Ky, k(X, Xs)), 0))
m0, v0 = gp_posterior(X, y, X, k, 1e-5)
assert np.allclose(m0, y, atol=1e-4) and np.all(v0 < 1e-6), "almost noise-free: interpolates the data"
assert var[0] > 0.99, "far from the data the variance returns to the prior"
```

:::solution
```python
import numpy as np
from scipy.linalg import cholesky, solve_triangular

def gp_posterior(X, y, Xs, kernel, noise):
    L = cholesky(kernel(X, X) + noise**2 * np.eye(len(X)), lower=True)
    alpha = solve_triangular(L.T, solve_triangular(L, y, lower=True), lower=False)
    Ks = kernel(X, Xs)
    V = solve_triangular(L, Ks, lower=True)
    mean = Ks.T @ alpha
    var = np.diag(kernel(Xs, Xs)) - np.sum(V**2, axis=0)
    return mean, var
```
$\boldsymbol\alpha = K_y^{-1}\mathbf y$ by forward then backward substitution; the variances need only the column norms of $V = L^{-1}K_*$, since
$K_*^\top K_y^{-1}K_* = V^\top V$. With noise almost zero the posterior passes through the data with vanishing variance there.
:::
:::

:::exercise [medium] The log marginal likelihood
Write `gp_lml(X, y, kernel, noise)` returning $\log p(\mathbf y \mid X)$ for a zero-mean GP with Gaussian noise of standard deviation `noise`.

```python starter
import numpy as np

def gp_lml(X, y, kernel, noise):
    pass
```

```python tests
import numpy as np
from scipy import stats
rng = np.random.default_rng(2)
X = rng.uniform(0, 5, 30); y = np.cos(X) + rng.normal(0, 0.1, 30)
for ell in (0.2, 1.0, 3.0):
    k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / ell**2)
    ref = stats.multivariate_normal(np.zeros(30), k(X, X) + 0.01 * np.eye(30)).logpdf(y)
    assert abs(gp_lml(X, y, k, 0.1) - ref) < 1e-6, ell
lml = [gp_lml(X, y, lambda a, b, e=e: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / e**2), 0.1) for e in (0.05, 1.0, 20.0)]
assert lml[1] > lml[0] and lml[1] > lml[2], "a sensible length-scale beats both extremes"
```

:::hint
With $L$ the Cholesky factor of $K + \sigma_n^2I$: the data-fit term is $-\frac12\lVert L^{-1}\mathbf y\rVert^2$ and the complexity term is
$-\sum_i\log L_{ii}$.
:::

:::solution
```python
import numpy as np
from scipy.linalg import solve_triangular

def gp_lml(X, y, kernel, noise):
    n = len(y)
    L = np.linalg.cholesky(kernel(X, X) + noise**2 * np.eye(n))
    v = solve_triangular(L, y, lower=True)
    return -0.5 * v @ v - np.sum(np.log(np.diag(L))) - 0.5 * n * np.log(2 * np.pi)
```
$\mathbf y^\top K_y^{-1}\mathbf y = (L^{-1}\mathbf y)^\top(L^{-1}\mathbf y)$ and $\log|K_y| = 2\sum\log L_{ii}$. The last test shows the Occam effect: a tiny length-scale
overfits and pays in complexity, a huge one cannot follow the cosine, and the evidence prefers the middle.
:::
:::

:::exercise [hard] Fitting hyperparameters
Write `fit_gp(X, y, starts)` that maximises the log marginal likelihood of a squared exponential GP over
$(\log\ell, \log\sigma_f, \log\sigma_n)$ with `scipy.optimize.minimize` (L-BFGS-B), from each starting vector in `starts`, and returns the
best `(ell, sf, sn)`.

```python starter
import numpy as np
from scipy.optimize import minimize

def fit_gp(X, y, starts):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
X = np.sort(rng.uniform(0, 10, 120))
K = 1.5**2 * np.exp(-0.5 * (X[:, None] - X[None, :]) ** 2 / 0.8**2)
f = np.linalg.cholesky(K + 1e-8 * np.eye(120)) @ rng.normal(size=120)    # a function drawn from a GP with ell = 0.8, sf = 1.5
y = f + rng.normal(0, 0.15, 120)
ell, sf, sn = fit_gp(X, y, starts=[[0, 0, 0], [-1, 0.5, -2], [1, 0, -1]])
assert 0.55 < ell < 1.1, ell
assert 0.8 < sf < 2.5, sf
assert 0.1 < sn < 0.22, sn
```

:::hint
Define `nlml(log_params)` returning minus the log marginal likelihood (reuse the previous exercise), add a jitter such as $10^{-8}$ to
the diagonal, and if the Cholesky factorisation raises `np.linalg.LinAlgError`, return a large number such as `1e10` so the
optimiser backs off.
:::

:::solution
```python
import numpy as np
from scipy.optimize import minimize

def fit_gp(X, y, starts):
    n = len(y)
    def nlml(lp):
        ell, sf, sn = np.exp(lp)
        K = sf**2 * np.exp(-0.5 * (X[:, None] - X[None, :]) ** 2 / ell**2) + (sn**2 + 1e-8) * np.eye(n)
        try:
            L = np.linalg.cholesky(K)
        except np.linalg.LinAlgError:
            return 1e10
        v = np.linalg.solve(L, y)
        return 0.5 * v @ v + np.sum(np.log(np.diag(L))) + 0.5 * n * np.log(2 * np.pi)
    best = min((minimize(nlml, np.asarray(s, float), method="L-BFGS-B") for s in starts), key=lambda r: r.fun)
    return tuple(np.exp(best.x))
```
The data were drawn from a GP with known hyperparameters, so the fit can be checked. The signal variance is the least well
determined (it is estimated from one function on a finite interval), the noise the best (120 residuals). Optimising in log space keeps
every hyperparameter positive and makes the steps scale-free.
:::
:::

:::exercise [hard] Where is the minimum?
Write `argmin_distribution(mean, cov, grid, n_samples, seed)` that draws joint samples of a GP posterior on `grid` (mean vector and
covariance matrix given) and returns `(mean_argmin, sd_argmin)`: the mean and standard deviation of the grid location of each sample's
minimum. Use a jitter of $10^{-8}$.

```python starter
import numpy as np

def argmin_distribution(mean, cov, grid, n_samples=2000, seed=0):
    pass
```

```python tests
import numpy as np
grid = np.linspace(-2, 2, 201)
k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / 0.7**2)
X = 0.25 + np.array([-1.8, -1.2, -0.6, 0.0, 0.6, 1.2, 1.7]); y = (X - 0.25) ** 2
Ky = k(X, X) + 1e-4 * np.eye(len(X))
Ks = k(X, grid)
mean = Ks.T @ np.linalg.solve(Ky, y)
cov = k(grid, grid) - Ks.T @ np.linalg.solve(Ky, Ks)
m, s = argmin_distribution(mean, cov, grid, 4000, seed=0)
assert abs(m - 0.25) < 0.05, m
assert 0.005 < s < 0.2, s
m_flat, s_flat = argmin_distribution(np.zeros(201), k(grid, grid), grid, 4000, seed=1)
assert abs(m_flat) < 0.1 and s_flat > 1.0, "prior only: the minimum could be anywhere"
```

:::solution
```python
import numpy as np

def argmin_distribution(mean, cov, grid, n_samples=2000, seed=0):
    L = np.linalg.cholesky(cov + 1e-8 * np.eye(len(grid)))
    F = mean[:, None] + L @ np.random.default_rng(seed).normal(size=(len(grid), n_samples))
    locs = grid[np.argmin(F, axis=0)]
    return locs.mean(), locs.std()
```
Each column of `F` is one plausible function; its minimiser is one plausible minimum location. With data around a parabola the
locations cluster tightly near 0.25; with the prior alone they spread over the whole interval (with many at the ends, where an
unconstrained function is most often lowest). This sample-based reasoning about the *minimiser* is the basis of Thompson sampling and
entropy search in lesson 6.
:::
:::

:::summary
- A **Gaussian process** is a distribution over functions: any finite set of values is jointly Gaussian with covariance given by the **kernel**; it is Bayesian linear regression with possibly infinitely many features.
- Kernels encode smoothness (squared exponential, **Matérn**), periodicity and trends; **length-scale** and **signal variance** set their scale; sums and products of kernels are kernels.
- GP regression is Gaussian conditioning: mean $K_*^\top(K + \sigma_n^2I)^{-1}\mathbf y$ (kernel ridge regression) and variance $K_{**} - K_*^\top(K + \sigma_n^2I)^{-1}K_*$, computed with one **Cholesky** factorisation.
- Uncertainty is small near data and returns to the prior far away; draw **joint** posterior samples to reason about minima, derivatives or integrals.
- Fit hyperparameters by maximising the **log marginal likelihood**, a data-fit term plus a complexity penalty, in log space with several restarts.
- Exact GPs cost $O(n^3)$; sparse approximations, good mean functions, derivative observations and approximate inference for non-Gaussian likelihoods extend them.
:::
