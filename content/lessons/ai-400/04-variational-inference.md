---
title: "Variational inference"
minutes: 120
objectives:
  - "Derive the evidence lower bound (ELBO) and explain why maximising it minimises KL(q || p)"
  - "Contrast reverse and forward KL, and predict when a variational approximation will underestimate uncertainty"
  - "Derive and implement coordinate-ascent mean-field updates, including mean-field theory of the Ising model"
  - "Estimate ELBO gradients with the score-function and reparameterisation estimators, and fit a Gaussian approximation by stochastic optimisation"
  - "Choose between variational inference and MCMC for a given problem"
---

In 1907 Pierre Weiss explained why iron is magnetic with a bold simplification. Every atomic moment interacts with its neighbours,
whose orientations fluctuate in an impossibly complicated, correlated way. Weiss replaced the neighbours by their *average*: each
moment feels a "molecular field" proportional to the mean magnetisation, and the mean magnetisation must in turn be what that field
produces. Solving this self-consistency predicts a sharp transition to a magnetic state. It gets the critical temperature of the
two-dimensional Ising model wrong by almost a factor of two, yet it captured the essential physics a generation before the model
was solved exactly. Weiss's **mean-field theory** is a special case of the subject of this lesson. **Variational inference** (VI)
replaces an intractable posterior by the best approximation within a simple family, and finds it by optimisation rather than
sampling. It is how Bayesian methods are scaled to millions of data points and to the deep generative models of lesson 7, and it
comes with a characteristic bias you must learn to anticipate.

## Inference as optimisation: the ELBO

Given a model $p(\mathbf x, \mathbf z)$ with observed $\mathbf x$ and latent $\mathbf z$ (which may include parameters), we want the posterior
$p(\mathbf z \mid \mathbf x)$. Choose a family $\mathcal Q$ of tractable distributions and look for the member closest to the posterior in
**Kullback-Leibler divergence**:

$$
q^\star = \arg\min_{q \in \mathcal Q}\ \mathrm{KL}\big(q(\mathbf z)\,\Vert\,p(\mathbf z \mid \mathbf x)\big), \qquad
\mathrm{KL}(q \Vert p) = \mathbb E_q\!\left[\log\frac{q(\mathbf z)}{p(\mathbf z \mid \mathbf x)}\right] \ge 0,
$$

with equality only when $q = p$. The KL involves the posterior we cannot compute, but lesson 2's EM identity rescues us. For any $q$,

$$
\log p(\mathbf x) = \underbrace{\mathbb E_q[\log p(\mathbf x, \mathbf z)] - \mathbb E_q[\log q(\mathbf z)]}_{\mathrm{ELBO}(q)} + \mathrm{KL}\big(q \,\Vert\, p(\mathbf z \mid \mathbf x)\big).
$$

*Derivation.* Write $\log p(\mathbf x) = \mathbb E_q[\log p(\mathbf x)]$ (it does not depend on $\mathbf z$), then
$\log p(\mathbf x) = \log p(\mathbf x, \mathbf z) - \log p(\mathbf z \mid \mathbf x)$, and add and subtract $\mathbb E_q[\log q]$.

The left side is a constant (the log evidence), so **maximising the ELBO is the same as minimising the KL**, and the ELBO
involves only the joint $p(\mathbf x, \mathbf z)$, which we can evaluate. Its name says what it is: since KL $\ge 0$, it is an
**evidence lower bound**. Two readings of it are useful:

$$
\mathrm{ELBO}(q) = \underbrace{\mathbb E_q[\log p(\mathbf x \mid \mathbf z)]}_{\text{fit the data}} - \underbrace{\mathrm{KL}\big(q(\mathbf z)\,\Vert\,p(\mathbf z)\big)}_{\text{stay close to the prior}}
= \underbrace{\mathbb E_q[\log p(\mathbf x, \mathbf z)]}_{-\text{energy}} + \underbrace{\mathbb H[q]}_{\text{entropy}} .
$$

The first is the form used to train variational autoencoders in lesson 7. The second is a physicist's **variational free energy**:
$-\mathrm{ELBO}$ is an energy minus an entropy, and minimising it over a restricted family is the **Gibbs-Bogoliubov** variational
principle of statistical mechanics.

Compare the two approximate-inference strategies:

| | MCMC (lesson 3) | Variational inference |
|---|---|---|
| Output | samples, exact in the limit | a distribution $q$, biased by the choice of family |
| Computation | simulation; hard to know when to stop | optimisation; converges to a (local) optimum |
| Scales to huge data | poorly (each step touches all data) | well (stochastic gradients on mini-batches) |
| Typical error | Monte Carlo noise | systematic, often too narrow |
| Bonus | — | the ELBO approximates $\log p(\mathbf x)$ for model comparison |

## Which KL? Mode-seeking and mass-covering

KL is not symmetric, and the direction matters. VI minimises the **reverse KL**, $\mathrm{KL}(q \Vert p) = \mathbb E_q[\log q - \log p]$. Where
$p$ is nearly zero, $\log p \to -\infty$, so $q$ is heavily punished for putting mass there: reverse KL is **zero-forcing** or
**mode-seeking**. Faced with two separated modes, a single Gaussian $q$ picks one. Faced with a correlated posterior, a factorised $q$ is
too narrow. The opposite, **forward KL** $\mathrm{KL}(p \Vert q)$, punishes $q$ for being small where $p$ is large, so it is
**mass-covering**: it spreads $q$ over all modes, and for a Gaussian family it simply matches the mean and covariance of $p$. (Forward KL
is what expectation propagation minimises locally, and what maximum likelihood minimises when $p$ is the data distribution.)

```python run
import numpy as np
from scipy import stats

# Target: two well-separated modes (say, two competing crystal structures of a parameter)
x = np.linspace(-8, 8, 4001); dx = x[1] - x[0]
p = 0.5 * stats.norm.pdf(x, -2, 0.5) + 0.5 * stats.norm.pdf(x, 2, 0.5)

def kl(a, b):
    mask = a > 1e-300
    return np.sum(a[mask] * (np.log(a[mask]) - np.log(np.maximum(b[mask], 1e-300)))) * dx

best = {"reverse": (np.inf, None), "forward": (np.inf, None)}
for mu in np.linspace(-3, 3, 121):
    for sd in np.linspace(0.2, 3.0, 57):
        q = stats.norm.pdf(x, mu, sd)
        for name, val in (("reverse", kl(q, p)), ("forward", kl(p, q))):
            if val < best[name][0]:
                best[name] = (val, (mu, sd))
for name, (val, (mu, sd)) in best.items():
    print(f"min KL {name:7s}: q = N({mu:+.2f}, {sd:.2f}^2)   KL = {val:.3f}")
print("moments of p: mean 0, sd", round(np.sqrt(np.sum(p * x**2) * dx), 3))

# Correlated Gaussian target, factorised q: the optimal mean-field variances are 1 / diag(precision)
Sigma = np.array([[1.0, 0.9], [0.9, 1.0]])
print("true marginal sds:      ", np.sqrt(np.diag(Sigma)))
print("mean-field (reverse KL):", np.sqrt(1 / np.diag(np.linalg.inv(Sigma))).round(3))
```

The reverse-KL fit sits on one mode with that mode's width; the forward-KL fit straddles both with a standard deviation of about 2.06,
putting most of its mass in the empty valley between them. For the correlated Gaussian, mean-field VI recovers the means exactly but
reports marginal standard deviations of 0.44 instead of 1. *Underestimating posterior variance is the typical failure of VI*, and it
is worst when the posterior has strong correlations that the family cannot represent.

## Mean-field VI and coordinate ascent

The most common family is the **mean-field** family, which factorises over groups of latent variables:
$q(\mathbf z) = \prod_j q_j(\mathbf z_j)$. It needs no parametric form: the optimal factors follow from the ELBO.

**The update.** Fix every factor except $q_j$. Collect the terms of the ELBO that depend on $q_j$:

$$
\mathrm{ELBO} = \int q_j(\mathbf z_j)\,\mathbb E_{-j}[\log p(\mathbf x, \mathbf z)]\,d\mathbf z_j - \int q_j\log q_j\,d\mathbf z_j + \text{const},
$$

where $\mathbb E_{-j}$ averages over all factors except $q_j$. Define $\log\tilde p_j(\mathbf z_j) = \mathbb E_{-j}[\log p(\mathbf x, \mathbf z)]$. The
expression is $-\mathrm{KL}(q_j \Vert \tilde p_j)$ up to a constant, maximised by $q_j = \tilde p_j$ normalised:

$$
\boxed{\ \log q_j^\star(\mathbf z_j) = \mathbb E_{-j}\big[\log p(\mathbf x, \mathbf z)\big] + \text{const}\ }
$$

Iterating this over $j$ is **coordinate-ascent variational inference** (CAVI). Each update cannot decrease the ELBO, so CAVI converges
(to a local optimum). Only the terms of $\log p$ involving $\mathbf z_j$ matter, which are the factors of its Markov blanket (lesson 1); in
conjugate-exponential models every $q_j^\star$ lands in the same family as the prior. Compare the Gibbs sampler of lesson 3: Gibbs
*samples* from $p(\mathbf z_j \mid \text{rest})$; CAVI sets $q_j$ to the exponentiated *expectation* of $\log p(\mathbf z_j \mid \text{rest})$. Mean-field
VI is a deterministic shadow of Gibbs sampling.

:::example Unknown mean and noise of a measurement
**Problem.** Ten measurements of a material's thermal conductivity (in watts per metre per kelvin) are
$5.12, 4.87, 5.31, 4.95, 5.08, 5.40, 4.76, 5.22, 5.01, 4.93$. Infer the true value $\mu$ and the measurement precision $\tau$, with the
conjugate prior $\tau \sim \mathrm{Gamma}(a_0, b_0)$, $\mu \mid \tau \sim \mathcal N(\mu_0, (\lambda_0\tau)^{-1})$, using mean-field
$q(\mu)q(\tau)$, and compare with the exact posterior.

**Plan.** Apply the boxed update to each factor. For $q(\mu)$, keep the terms of $\log p$ containing $\mu$ and average over $\tau$; they
are quadratic in $\mu$, so $q(\mu) = \mathcal N(\mu_N, \lambda_N^{-1})$. For $q(\tau)$, keep the terms containing $\tau$ and average over $\mu$;
they have the form $(\text{power})\log\tau - (\text{rate})\,\tau$, so $q(\tau) = \mathrm{Gamma}(a_N, b_N)$:

$$
\mu_N = \frac{\lambda_0\mu_0 + N\bar x}{\lambda_0 + N}, \qquad \lambda_N = (\lambda_0 + N)\,\mathbb E[\tau], \qquad
a_N = a_0 + \frac{N + 1}{2},
$$

$$
b_N = b_0 + \frac12\,\mathbb E_\mu\!\Big[\sum_n (x_n - \mu)^2 + \lambda_0(\mu - \mu_0)^2\Big]
= b_0 + \frac12\Big[\sum_n (x_n - \mu_N)^2 + \lambda_0(\mu_N - \mu_0)^2 + \frac{N + \lambda_0}{\lambda_N}\Big],
$$

with $\mathbb E[\tau] = a_N/b_N$. The two factors depend on each other only through $\mathbb E[\tau]$ and the moments of $\mu$, so iterate.

**Solution.**

```python run
import numpy as np

x = np.array([5.12, 4.87, 5.31, 4.95, 5.08, 5.40, 4.76, 5.22, 5.01, 4.93])
N, xbar = len(x), x.mean()
mu0, lam0, a0, b0 = 5.0, 0.01, 1.0, 0.01          # weak priors

E_tau = 1.0                                       # any positive start
for it in range(50):
    mu_N = (lam0 * mu0 + N * xbar) / (lam0 + N)
    lam_N = (lam0 + N) * E_tau
    a_N = a0 + (N + 1) / 2
    b_N = b0 + 0.5 * (np.sum((x - mu_N) ** 2) + lam0 * (mu_N - mu0) ** 2 + (N + lam0) / lam_N)
    E_tau_new = a_N / b_N
    if abs(E_tau_new - E_tau) < 1e-12:
        break
    E_tau = E_tau_new
print(f"CAVI converged in {it} iterations")
print(f"VI:    mu = {mu_N:.4f} +/- {lam_N ** -0.5:.4f}   E[tau] = {a_N / b_N:.2f}"
      f"  (noise sd about {np.sqrt(b_N / a_N):.3f})")

# Exact Normal-Gamma posterior for comparison
a_ex = a0 + N / 2
b_ex = b0 + 0.5 * np.sum((x - xbar) ** 2) + lam0 * N * (xbar - mu0) ** 2 / (2 * (lam0 + N))
sd_mu_exact = np.sqrt(b_ex / ((a_ex - 1) * (lam0 + N)))        # the marginal of mu is a Student-t
print(f"exact: mu = {mu_N:.4f} +/- {sd_mu_exact:.4f}   E[tau] = {a_ex / b_ex:.2f}")
```

1. CAVI converges in a handful of iterations to $\mu \approx 5.065$.
2. The posterior mean of $\mu$ matches the exact answer, and so, closely, does $\mathbb E[\tau]$.
3. The VI standard deviation of $\mu$ is about 0.057, against the exact 0.062: roughly 9% too small.

**Check.** The exact posterior couples $\mu$ and $\tau$ (when the noise is large, $\mu$ is less certain), producing a Student-t marginal for $\mu$
with heavier tails than any Gaussian. The factorised $q$ cannot represent that coupling, so it is overconfident, which is the
reverse-KL bias seen above, in a real problem. With more data the coupling weakens and the gap closes.
:::

:::example Mean-field theory of the Ising model is variational inference
**Problem.** Derive Weiss's mean-field equation from the boxed CAVI update, and compare the resulting magnetisation of the
two-dimensional Ising model with the exact (Onsager) result and with the MCMC values of lesson 3.

**Plan.** Take $p(\mathbf s) \propto \exp\big(\beta J\sum_{\langle ij\rangle}s_is_j + \beta h\sum_i s_i\big)$ and a fully factorised
$q(\mathbf s) = \prod_i q_i(s_i)$, with magnetisations $m_i = \mathbb E_q[s_i]$.

**Solution.**

1. The terms of $\log p$ containing $s_i$ are $\beta s_i\big(J\sum_{j \in \mathrm{nb}(i)}s_j + h\big)$.
2. Average over the other factors: $\log q_i(s_i) = \beta s_i\big(J\sum_{j \in \mathrm{nb}(i)}m_j + h\big) + \text{const}$. The neighbours are
   replaced by their mean values: Weiss's molecular field.
3. A two-state distribution $q_i(s) \propto e^{\beta s H_i}$ has mean $m_i = \tanh(\beta H_i)$. On a uniform lattice with $z$ neighbours,
   $m = \tanh\big(\beta(zJm + h)\big)$.
4. For $h = 0$, $m = 0$ always solves it; a nonzero solution exists when the slope of the right side at 0 exceeds 1, that is when
   $\beta zJ > 1$. So mean-field theory predicts $T_c^{\mathrm{MF}} = zJ = 4$ for the square lattice ($z = 4$, $J = 1$).

```python run
import numpy as np
from scipy.optimize import brentq

def mean_field_m(T, J=1.0, z=4, h=0.0):
    """Largest non-negative solution of m = tanh((zJm + h)/T)."""
    f = lambda m: m - np.tanh((z * J * m + h) / T)
    if h == 0 and z * J / T <= 1:
        return 0.0
    return brentq(f, 1e-12, 1.0)

def onsager(T):
    Tc = 2 / np.log(1 + np.sqrt(2))
    return (1 - np.sinh(2 / T) ** -4) ** 0.125 if T < Tc else 0.0

mcmc_L32 = {1.5: 0.987, 2.0: 0.913, 2.2: 0.796, 2.5: 0.173, 3.0: 0.078, 4.0: 0.050}   # lesson 3
print(" T    mean field   exact    MCMC (L = 32)")
for T in (1.5, 2.0, 2.2, 2.5, 3.0, 3.5, 4.0):
    print(f"{T:4.1f}   {mean_field_m(T):.3f}      {onsager(T):.3f}    {mcmc_L32.get(T, float('nan')):.3f}")
```

**Check.** Mean-field theory overestimates order: at $T = 3$ it predicts a strongly magnetised state where the true model is disordered,
and its critical temperature, 4, is far above Onsager's 2.269. The cause is exactly the variance problem of reverse KL: by treating
neighbours as independent, $q$ ignores the correlated fluctuations that destroy long-range order. Mean-field theory improves in higher
dimensions (more neighbours average out better) and becomes exact above four dimensions for critical exponents; physicists and
statisticians have both spent decades on corrections, such as the Bethe approximation (whose fixed points are loopy belief
propagation's, lesson 2).
:::

## Stochastic and black-box VI

CAVI needs conjugacy to compute $\mathbb E_{-j}[\log p]$ in closed form. For a general model, such as Bayesian logistic regression or a
neural network, choose a parametric family $q_{\boldsymbol\lambda}(\mathbf z)$, typically a Gaussian with $\boldsymbol\lambda = (\mathbf m, \text{scales})$, and
maximise the ELBO by stochastic gradient ascent. The obstacle: the ELBO is an expectation under $q_{\boldsymbol\lambda}$, and we need its gradient
with respect to the very parameters of the distribution we average over. Two estimators do it.

**Score-function estimator** (also called REINFORCE or the likelihood-ratio estimator). Using
$\nabla_{\boldsymbol\lambda}q = q\,\nabla_{\boldsymbol\lambda}\log q$ and $\mathbb E_q[\nabla\log q] = 0$,

$$
\nabla_{\boldsymbol\lambda}\mathrm{ELBO} = \mathbb E_{q_{\boldsymbol\lambda}}\!\Big[\nabla_{\boldsymbol\lambda}\log q_{\boldsymbol\lambda}(\mathbf z)\,\big(\log p(\mathbf x, \mathbf z) - \log q_{\boldsymbol\lambda}(\mathbf z)\big)\Big].
$$

It needs only evaluations of $\log p$, so it works for discrete $\mathbf z$ and black-box models (it is the policy gradient of ai-401), but its
variance is often enormous.

**Reparameterisation estimator.** If you can write $\mathbf z = g_{\boldsymbol\lambda}(\boldsymbol\epsilon)$ with $\boldsymbol\epsilon$ from a fixed distribution, for a
Gaussian $\mathbf z = \mathbf m + \boldsymbol\sigma \odot \boldsymbol\epsilon$ with $\boldsymbol\epsilon \sim \mathcal N(\mathbf 0, I)$, then the randomness no longer depends on
$\boldsymbol\lambda$ and the gradient moves inside the expectation:

$$
\nabla_{\boldsymbol\lambda}\mathbb E_{q_{\boldsymbol\lambda}}[f(\mathbf z)] = \mathbb E_{\boldsymbol\epsilon}\big[\nabla_{\boldsymbol\lambda}f(g_{\boldsymbol\lambda}(\boldsymbol\epsilon))\big]
= \mathbb E_{\boldsymbol\epsilon}\big[J_g^\top\,\nabla_{\mathbf z}f(\mathbf z)\big].
$$

For the Gaussian with $\boldsymbol\sigma = e^{\boldsymbol\rho}$ and $f = \log p(\mathbf x, \mathbf z)$, and using the closed-form entropy
$\mathbb H[q] = \sum_i\rho_i + \text{const}$,

$$
\nabla_{\mathbf m}\mathrm{ELBO} = \mathbb E_{\boldsymbol\epsilon}[\nabla_{\mathbf z}\log p(\mathbf x, \mathbf z)], \qquad
\nabla_{\boldsymbol\rho}\mathrm{ELBO} = \mathbb E_{\boldsymbol\epsilon}[\nabla_{\mathbf z}\log p(\mathbf x, \mathbf z)\odot\boldsymbol\epsilon\odot\boldsymbol\sigma] + \mathbf 1 .
$$

It uses the gradient of the model, which automatic differentiation provides, and its variance is usually orders of magnitude
smaller. This **reparameterisation trick** (Kingma and Welling, 2014; Rezende, Mohamed and Wierstra, 2014) is what makes variational
autoencoders trainable.

```python run
import numpy as np

# Compare the two estimators for d/dm E_{z ~ N(m, 1)}[z^2] at m = 1; the true value is 2m = 2.
rng = np.random.default_rng(0)
m, S = 1.0, 100
for trial in range(3):
    eps = rng.normal(size=S)
    z = m + eps
    score = np.mean(z**2 * (z - m))          # f(z) * d/dm log N(z; m, 1)
    reparam = np.mean(2 * z)                 # d/dm f(m + eps)
    print(f"score-function: {score:6.3f}    reparameterisation: {reparam:6.3f}")
eps = rng.normal(size=(20_000, S)); z = m + eps
print("std over repeats:  score", np.std(np.mean(z**2 * eps, 1)).round(3),
      "  reparam", np.std(np.mean(2 * z, 1)).round(3))
```

:::example Will this compound form a perovskite?
**Problem.** Whether a compound $ABX_3$ adopts the perovskite structure depends strongly on Goldschmidt's **tolerance factor** $t$, a
ratio of ionic radii. Using 40 labelled compounds (simulated here from a simple one-feature model), fit Bayesian logistic regression with
a Gaussian prior and approximate the posterior with a mean-field Gaussian by reparameterised stochastic VI. Check it against the exact
posterior computed on a grid (possible here because there are only two weights).

**Plan.** Feature $u = (t - 0.9)/0.05$ (centred and scaled), weights $\mathbf w = (w_0, w_1)$, prior $\mathcal N(\mathbf 0, 10 I)$,
likelihood $y_n \sim \mathrm{Bernoulli}(\sigma(w_0 + w_1u_n))$. The gradient of the log joint is $X^\top(\mathbf y - \sigma(X\mathbf w)) - \mathbf w/10$.
Optimise $(\mathbf m, \boldsymbol\rho)$ with Adam, using 16 samples of $\boldsymbol\epsilon$ per step.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(2)
t = rng.uniform(0.75, 1.05, 40)
u = (t - 0.9) / 0.05
X = np.column_stack([np.ones(40), u])
sigmoid = lambda a: 1 / (1 + np.exp(-a))
y = (rng.random(40) < sigmoid(0.5 + 2.0 * u)).astype(float)       # hidden "true" weights (0.5, 2.0)

def log_joint(W):              # W: (S, 2) array of weight samples
    a = W @ X.T
    return np.sum(y * a - np.logaddexp(0, a), axis=1) - 0.5 * np.sum(W**2, axis=1) / 10

def grad_log_joint(W):
    return (y - sigmoid(W @ X.T)) @ X - W / 10

m, rho = np.zeros(2), np.full(2, -1.0)
adam_m, adam_v, lr = np.zeros(4), np.zeros(4), 0.05
for step in range(1, 3001):
    eps = rng.normal(size=(16, 2))
    W = m + np.exp(rho) * eps
    G = grad_log_joint(W)
    g = np.concatenate([G.mean(0), (G * eps * np.exp(rho)).mean(0) + 1.0])   # ascent direction
    adam_m = 0.9 * adam_m + 0.1 * g
    adam_v = 0.999 * adam_v + 0.001 * g**2
    upd = lr * (adam_m / (1 - 0.9**step)) / (np.sqrt(adam_v / (1 - 0.999**step)) + 1e-8)
    m, rho = m + upd[:2], rho + upd[2:]
print("VI mean:  ", m.round(3), "  VI sd:  ", np.exp(rho).round(3))

# Exact posterior on a grid, for comparison
g0, g1 = np.meshgrid(np.linspace(-3, 4, 351), np.linspace(-1, 7, 401), indexing="ij")
grid = np.column_stack([g0.ravel(), g1.ravel()])
logp = log_joint(grid)
w = np.exp(logp - logp.max()); w /= w.sum()
mean = w @ grid
sd = np.sqrt(w @ (grid - mean) ** 2)
corr = (w @ ((grid[:, 0] - mean[0]) * (grid[:, 1] - mean[1]))) / (sd[0] * sd[1])
print("exact mean:", mean.round(3), "  exact sd:", sd.round(3), "  correlation:", round(corr, 3))
# The quantity a chemist cares about: P(perovskite) at t = 0.85, averaging over the posterior
u_new = (0.85 - 0.9) / 0.05
Wq = m + np.exp(rho) * rng.normal(size=(20_000, 2))
print("P(perovskite | t = 0.85):  VI", sigmoid(Wq @ [1, u_new]).mean().round(3),
      "  exact", (w @ sigmoid(grid @ [1, u_new])).round(3))
```

1. Adam on noisy reparameterised gradients converges in a few thousand cheap steps.
2. The VI means are close to the exact posterior means.
3. The VI standard deviations are 10 to 20% smaller than the exact ones.
4. The predicted probability at $t = 0.85$, which averages over the posterior, agrees well.

**Check.** Part of the gap is the correlation of about 0.28 between $w_0$ and $w_1$, which a diagonal Gaussian cannot represent. The
rest comes from the shape of the posterior: with only 40 labels the logistic likelihood makes it skewed, and no Gaussian can represent
that. Reverse KL responds to both by being too narrow. A full-covariance Gaussian, $\mathbf w = \mathbf m + L\boldsymbol\epsilon$ with $L$ lower triangular, would
capture it. Centring the feature kept that correlation small; with the raw tolerance factor the weights would be almost perfectly
correlated and mean-field VI would be badly overconfident.
:::

## Variational inference in practice

**Richer families.** Mean-field Gaussians are a starting point. Full-covariance Gaussians capture correlations at $O(d^2)$ cost;
**normalising flows** push a simple $\boldsymbol\epsilon$ through a sequence of invertible neural maps, giving flexible $q$ with tractable
densities; mixtures can cover several modes.

**Amortised inference.** In a latent-variable model with one $\mathbf z_n$ per data point, fitting a separate $q_n$ for every point is
expensive. Instead, train a neural network, the **inference network** or **encoder**, that maps $\mathbf x_n$ to the parameters of $q(\mathbf z_n)$.
This is the variational autoencoder of lesson 7.

**Stochastic VI** (Hoffman, Blei, Wang and Paisley, 2013) estimates the data term of the ELBO from a mini-batch, rescaled by
$N/|\text{batch}|$, so that each step costs the same however large the dataset.

**Checking the answer.** The ELBO tells you how close $q$ is only up to the unknown $\log p(\mathbf x)$. Practical checks: compare a few
posterior summaries with a (slow) MCMC run on a subset; importance-sample with $q$ as proposal and look at the spread of the weights
(Pareto-smoothed importance sampling diagnostics, Yao and colleagues, 2018); and run the optimisation from several starts, since the
ELBO is not concave in general.

:::warning Common mistakes
1. **Reading VI error bars as exact.** Mean-field VI usually underestimates posterior variance, sometimes badly. Treat its credible
   intervals as optimistic unless checked.
2. **Forgetting the entropy term.** Maximising only $\mathbb E_q[\log p(\mathbf x, \mathbf z)]$ collapses $q$ onto the MAP point. The entropy is what
   keeps $q$ spread out.
3. **Parameterising the scale directly.** Optimising $\sigma$ itself lets a gradient step make it negative. Use $\sigma = e^\rho$ or a softplus.
4. **Trusting a single noisy ELBO value.** Stochastic ELBO estimates fluctuate; average over many samples (or the last few hundred steps)
   before comparing models or declaring convergence.
5. **Using the score-function estimator when reparameterisation is available.** Its variance can be so large that optimisation stalls;
   use it for discrete latents, with control variates.
6. **Confusing the two KL directions.** VI minimises $\mathrm{KL}(q \Vert p)$ (mode-seeking). Moment matching minimises $\mathrm{KL}(p \Vert q)$. They
   give very different answers for multimodal or correlated posteriors.
:::

:::quiz Quick check
- q: "Why can we maximise the ELBO even though the posterior p(z | x) is unknown?"
  options: ['The ELBO equals the KL divergence, which is always computable', 'The ELBO involves only the joint p(x, z) and q, which we can evaluate', 'Because q is always equal to the prior', 'Because log p(x) is zero for normalised models']
  answer: B
  solution: |
    1. $\mathrm{ELBO}(q) = \mathbb E_q[\log p(\mathbf x, \mathbf z)] - \mathbb E_q[\log q]$ contains only the joint and $q$: **B**.
    2. Since $\log p(\mathbf x) = \mathrm{ELBO} + \mathrm{KL}$ and $\log p(\mathbf x)$ is fixed, raising the ELBO lowers the KL to the posterior.
    3. A is wrong: the KL needs the posterior. C and D are false.
- q: "A posterior has two separated modes of equal mass. A single Gaussian fitted by standard variational inference will typically"
  options: ['Match the mean and variance of the posterior exactly', 'Sit between the modes with a large variance covering both', 'Sit on one mode with roughly that mode''s width', 'Fail to converge']
  answer: C
  solution: |
    1. VI minimises the reverse KL, $\mathbb E_q[\log q - \log p]$, which is huge if $q$ puts mass where $p$ is near zero, such as the valley between modes.
    2. So $q$ locks onto one mode (which one depends on initialisation): **C**.
    3. B is the forward-KL (moment-matching) answer; A is moment matching too; D is not typical: the optimisation converges, just to one mode.
- q: "Mean-field theory gives T_c = 4 for the square-lattice Ising model, while the exact value is about 2.27. Which statements explain this? Select all that apply."
  type: multi
  options: ['The factorised q treats neighbouring spins as independent', 'Ignoring correlated fluctuations makes ordering look easier than it is', 'Mean-field theory is variational inference with a fully factorised q', 'Mean-field theory uses forward KL, which overestimates variance']
  answer: [A, B, C]
  solution: |
    1. A and C are true: the CAVI update with $q = \prod_i q_i$ gives $m = \tanh(\beta(zJm + h))$, the Weiss equation.
    2. B is true: fluctuations that would destroy order are averaged away, so order survives to higher temperature.
    3. D is false: it is the reverse KL, and the characteristic error is too little variance (too much certainty), not too much.
- q: "For q = N(m, sigma^2) with z = m + sigma * eps, what is the reparameterisation estimate of d/dm E_q[f(z)] from one sample eps?"
  options: ['$f''(m)\,\epsilon$', '$f(m + \sigma\epsilon)\,\epsilon/\sigma$', '$f(m)$', '$f''(m + \sigma\epsilon)$']
  answer: D
  solution: |
    1. With $z = m + \sigma\epsilon$, $\frac{d}{dm}f(z) = f'(z)\frac{dz}{dm} = f'(m + \sigma\epsilon)$: **D**.
    2. B is the score-function estimate ($\frac{d}{dm}\log q = (z - m)/\sigma^2 = \epsilon/\sigma$), valid but noisier.
    3. C and A are not unbiased estimates of the gradient.
:::

## Exercises

:::exercise [easy] KL between two Gaussians
Write `kl_gauss(m1, s1, m2, s2)` returning $\mathrm{KL}\big(\mathcal N(m_1, s_1^2)\,\Vert\,\mathcal N(m_2, s_2^2)\big)
= \log\frac{s_2}{s_1} + \frac{s_1^2 + (m_1 - m_2)^2}{2s_2^2} - \frac12$.

```python starter
import numpy as np

def kl_gauss(m1, s1, m2, s2):
    pass
```

```python tests
import numpy as np
from scipy import stats, integrate
assert kl_gauss(0, 1, 0, 1) == 0
assert abs(kl_gauss(1, 1, 0, 1) - 0.5) < 1e-12
assert kl_gauss(0, 1, 0, 2) != kl_gauss(0, 2, 0, 1), "KL is not symmetric"
f = lambda x: stats.norm.pdf(x, 0.3, 0.7) * (stats.norm.logpdf(x, 0.3, 0.7) - stats.norm.logpdf(x, -1, 1.5))
assert abs(kl_gauss(0.3, 0.7, -1, 1.5) - integrate.quad(f, -12, 12)[0]) < 1e-8
```

:::solution
```python
import numpy as np

def kl_gauss(m1, s1, m2, s2):
    return np.log(s2 / s1) + (s1**2 + (m1 - m2) ** 2) / (2 * s2**2) - 0.5
```
Take $\mathbb E_{q}[\log q - \log p]$ with $q = \mathcal N(m_1, s_1^2)$: the log-normaliser difference gives $\log(s_2/s_1)$, $\mathbb E_q[(z - m_1)^2]/(2s_1^2) = 1/2$,
and $\mathbb E_q[(z - m_2)^2] = s_1^2 + (m_1 - m_2)^2$. This closed form is the KL term of every VAE (lesson 7).
:::
:::

:::exercise [easy] A Monte Carlo ELBO
Write `elbo_mc(log_joint, m, s, n, seed)` returning a Monte Carlo estimate of the ELBO for $q = \mathcal N(m, s^2)$ over a scalar latent:
the sample mean of $\log p(x, z_i) - \log q(z_i)$ for $n$ draws $z_i \sim q$. `log_joint` accepts a NumPy array of $z$ values.

```python starter
import numpy as np

def elbo_mc(log_joint, m, s, n=10_000, seed=0):
    pass
```

```python tests
import numpy as np
from scipy import stats
# log p(x, z) = log N(z; 1, 0.5^2) + log(3): the posterior is N(1, 0.5^2) and log p(x) = log 3
lj = lambda z: stats.norm.logpdf(z, 1, 0.5) + np.log(3)
assert abs(elbo_mc(lj, 1.0, 0.5, 2000) - np.log(3)) < 1e-9, "exact posterior: the bound is tight, with zero variance"
val = elbo_mc(lj, 0.0, 1.0, 200_000, seed=1)
exact = np.log(3) - (np.log(0.5) + (1 + 1) / (2 * 0.25) - 0.5)
assert abs(val - exact) < 0.03, (val, exact)
assert val < np.log(3)
```

:::solution
```python
import numpy as np
from scipy import stats

def elbo_mc(log_joint, m, s, n=10_000, seed=0):
    z = np.random.default_rng(seed).normal(m, s, n)
    return np.mean(log_joint(z) - stats.norm.logpdf(z, m, s))
```
When $q$ is the exact posterior, $\log p(x, z) - \log q(z) = \log p(x)$ for every sample, so the estimate is exact with zero variance: a
nice sanity check. Otherwise the ELBO is $\log p(x) - \mathrm{KL}(q \Vert p(z \mid x))$, which the second test computes with the formula of the
previous exercise.
:::
:::

:::exercise [medium] CAVI for the Normal-Gamma model
Write `cavi_normal_gamma(x, mu0, lam0, a0, b0, iters=100)` returning `(mu_N, lam_N, a_N, b_N)` from the coordinate-ascent updates of
the worked example, iterated until $\mathbb E[\tau]$ changes by less than $10^{-12}$ or `iters` is reached.

```python starter
import numpy as np

def cavi_normal_gamma(x, mu0, lam0, a0, b0, iters=100):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
x = rng.normal(2.0, 0.5, 200)
mu_N, lam_N, a_N, b_N = cavi_normal_gamma(x, 0.0, 1.0, 1.0, 1.0)
assert abs(a_N - (1 + 201 / 2)) < 1e-12
assert abs(mu_N - (200 * x.mean()) / 201) < 1e-12
assert abs(lam_N - 201 * a_N / b_N) < 1e-8, "lam_N must use the converged E[tau]"
assert abs(b_N - (1 + 0.5 * (np.sum((x - mu_N)**2) + (mu_N - 0)**2 + 201 / lam_N))) < 1e-8
assert abs(np.sqrt(b_N / a_N) - 0.5) < 0.05, "noise sd should be close to 0.5"
```

:::solution
```python
import numpy as np

def cavi_normal_gamma(x, mu0, lam0, a0, b0, iters=100):
    N, xbar = len(x), np.mean(x)
    E_tau = 1.0
    for _ in range(iters):
        mu_N = (lam0 * mu0 + N * xbar) / (lam0 + N)
        lam_N = (lam0 + N) * E_tau
        a_N = a0 + (N + 1) / 2
        b_N = b0 + 0.5 * (np.sum((x - mu_N) ** 2) + lam0 * (mu_N - mu0) ** 2 + (N + lam0) / lam_N)
        new = a_N / b_N
        done = abs(new - E_tau) < 1e-12
        E_tau = new
        if done:
            break
    lam_N = (lam0 + N) * E_tau
    return mu_N, lam_N, a_N, b_N
```
The two factors talk to each other only through $\mathbb E[\tau]$ (which sets $q(\mu)$'s precision) and the first two moments of $\mu$ (which enter
$b_N$ through $\mathbb E[(x_n - \mu)^2] = (x_n - \mu_N)^2 + 1/\lambda_N$). Note that $\mu_N$ does not depend on $\tau$ at all here, which is why the
iteration converges so quickly. Recomputing `lam_N` after the loop makes the returned values mutually consistent.
:::
:::

:::exercise [medium] Mean-field magnetisation
Write `mf_magnetisation(T, J=1.0, z=4, h=0.0)` returning the mean-field magnetisation $m \ge 0$ (the largest solution of
$m = \tanh((zJm + h)/T)$, for $h \ge 0$) by fixed-point iteration from $m = 1$.

```python starter
import numpy as np

def mf_magnetisation(T, J=1.0, z=4, h=0.0):
    pass
```

```python tests
import numpy as np
for T in (0.5, 2.0, 3.5, 3.9):
    m = mf_magnetisation(T)
    assert m > 0.05 and abs(m - np.tanh(4 * m / T)) < 1e-9, (T, m)
assert mf_magnetisation(5.0) < 1e-6, "above T_c = zJ the magnetisation vanishes"
assert mf_magnetisation(5.5, z=6) > 0.1, "cubic lattice: T_c = 6"
m_field = mf_magnetisation(5.0, h=0.5)
assert abs(m_field - np.tanh((4 * m_field + 0.5) / 5.0)) < 1e-9 and m_field > 0.1, "a field induces magnetisation"
assert mf_magnetisation(2.0) > mf_magnetisation(3.0) > mf_magnetisation(3.9)
```

:::hint
Iterate $m \leftarrow \tanh((zJm + h)/T)$ until it stops changing. Near $T_c$ convergence is slow (the slope of the map approaches 1),
so allow many iterations, say $10^6$, with a tolerance of $10^{-13}$.
:::

:::solution
```python
import numpy as np

def mf_magnetisation(T, J=1.0, z=4, h=0.0):
    m = 1.0
    for _ in range(1_000_000):
        new = np.tanh((z * J * m + h) / T)
        if abs(new - m) < 1e-13:
            return new
        m = new
    return m
```
Starting from $m = 1$, the map decreases monotonically to the largest fixed point. Above $T_c = zJ$ with $h = 0$ the only fixed point is 0,
and the iteration decays to it. This is CAVI on a uniform lattice: each update replaces the field of the neighbours by their mean.
The critical slowing of the iteration near $T_c$ mirrors the critical slowing down of the Markov chains in lesson 3.
:::
:::

:::exercise [hard] Reparameterised ELBO gradients
For a scalar latent with $q = \mathcal N(m, e^{2\rho})$, write `elbo_grad(grad_log_joint, m, rho, eps)` returning the reparameterisation
estimate `(dm, drho)` of the ELBO gradient from the array of standard normal draws `eps`. `grad_log_joint(z)` returns
$\frac{\partial}{\partial z}\log p(x, z)$ elementwise.

```python starter
import numpy as np

def elbo_grad(grad_log_joint, m, rho, eps):
    pass
```

```python tests
import numpy as np
# Target posterior N(3, 2^2): d/dz log p = -(z - 3) / 4. ELBO(m, rho) = -((m-3)^2 + e^{2 rho}) / 8 + rho + const
g = lambda z: -(z - 3.0) / 4.0
eps = np.random.default_rng(0).normal(size=400_000)
dm, drho = elbo_grad(g, 1.0, 0.0, eps)
assert abs(dm - 0.5) < 0.01, dm                         # -(1 - 3)/4
assert abs(drho - (1 - 1 / 4)) < 0.01, drho             # 1 - e^{2 rho}/4
dm, drho = elbo_grad(g, 3.0, np.log(2.0), eps)
assert abs(dm) < 0.01 and abs(drho) < 0.01, "the gradient vanishes at the exact posterior"
```

:::hint
With $z = m + e^\rho\epsilon$: $\partial z/\partial m = 1$ and $\partial z/\partial\rho = e^\rho\epsilon$. The entropy of $q$ is $\rho + $ const, contributing
$+1$ to the $\rho$ gradient.
:::

:::solution
```python
import numpy as np

def elbo_grad(grad_log_joint, m, rho, eps):
    s = np.exp(rho)
    G = grad_log_joint(m + s * eps)
    return np.mean(G), np.mean(G * eps * s) + 1.0
```
The chain rule through $z = m + e^\rho\epsilon$ gives the two expectations; the $+1$ is the gradient of the Gaussian entropy
$\log\sigma = \rho$. For a Gaussian target the ELBO is available in closed form (see the test comments), and at the exact posterior
$(m, \rho) = (3, \log 2)$ both gradients vanish, as they must at the maximum.
:::
:::

:::exercise [hard] Variational logistic regression
Write `vi_logistic(X, y, prior_var, steps, seed)` fitting a mean-field Gaussian $q(\mathbf w) = \mathcal N(\mathbf m, \mathrm{diag}(e^{2\boldsymbol\rho}))$ to
the posterior of Bayesian logistic regression with prior $\mathcal N(\mathbf 0, \text{prior\_var}\,I)$, by Adam (learning rate 0.05) on
reparameterised gradients with 16 samples per step, starting at $\mathbf m = \mathbf 0$, $\boldsymbol\rho = -1$. Return `(m, sd)`.

```python starter
import numpy as np

def vi_logistic(X, y, prior_var, steps=3000, seed=0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
X = np.column_stack([np.ones(300), rng.normal(size=(300, 2))])
y = (rng.random(300) < 1 / (1 + np.exp(-(X @ [-0.5, 1.5, -1.0])))).astype(float)
m, sd = vi_logistic(X, y, 10.0, 3000, seed=0)
# Laplace approximation as a reference: Newton's method for the MAP, then the Hessian
w = np.zeros(3)
for _ in range(50):
    p = 1 / (1 + np.exp(-X @ w))
    H = X.T @ (X * (p * (1 - p))[:, None]) + np.eye(3) / 10
    w = w + np.linalg.solve(H, X.T @ (y - p) - w / 10)
assert np.allclose(m, w, atol=0.06), (m, w)
lap_sd = np.sqrt(np.diag(np.linalg.inv(H)))
assert np.all(sd < lap_sd * 1.25) and np.all(sd > lap_sd * 0.6), (sd, lap_sd)
```

:::hint
Reuse the worked example's loop: for samples $W = \mathbf m + e^{\boldsymbol\rho}\odot\boldsymbol\epsilon$ (shape $16 \times d$), the gradient of the log joint is
$(\mathbf y - \sigma(WX^\top))X - W/\text{prior\_var}$; then
$\nabla_{\mathbf m} = $ mean of the rows, $\nabla_{\boldsymbol\rho} = $ mean of (rows $\odot\,\boldsymbol\epsilon\odot e^{\boldsymbol\rho}$) $+ 1$. Adam ascends, so add the step.
:::

:::solution
```python
import numpy as np

def vi_logistic(X, y, prior_var, steps=3000, seed=0):
    rng = np.random.default_rng(seed)
    d = X.shape[1]
    m, rho = np.zeros(d), np.full(d, -1.0)
    M, V, lr = np.zeros(2 * d), np.zeros(2 * d), 0.05
    for t in range(1, steps + 1):
        eps = rng.normal(size=(16, d))
        W = m + np.exp(rho) * eps
        G = (y - 1 / (1 + np.exp(-W @ X.T))) @ X - W / prior_var
        g = np.concatenate([G.mean(0), (G * eps * np.exp(rho)).mean(0) + 1.0])
        M = 0.9 * M + 0.1 * g
        V = 0.999 * V + 0.001 * g**2
        step = lr * (M / (1 - 0.9**t)) / (np.sqrt(V / (1 - 0.999**t)) + 1e-8)
        m, rho = m + step[:d], rho + step[d:]
    return m, np.exp(rho)
```
The test compares with the **Laplace approximation**, a Gaussian centred at the MAP with covariance equal to the inverse Hessian of
the negative log posterior. With 300 data points the posterior is nearly Gaussian, so the VI mean is close to the MAP. The VI standard
deviations come out close to Laplace's marginal ones, tending to be smaller: a diagonal $q$ matches the *conditional* precisions (as in
the correlated-Gaussian demonstration), not the marginal variances. Adam's final iterate still jitters by several per cent, which is why
the test's tolerance is loose; averaging the last few hundred iterates would reduce that.
:::
:::

:::summary
- VI picks the member of a tractable family closest to the posterior in $\mathrm{KL}(q \Vert p)$, by maximising the **ELBO** $= \mathbb E_q[\log p(\mathbf x, \mathbf z)] + \mathbb H[q] = \log p(\mathbf x) - \mathrm{KL}(q \Vert p(\mathbf z \mid \mathbf x))$, which needs only the joint.
- Reverse KL is **mode-seeking**: VI locks onto one mode and typically **underestimates variance**, especially with correlations; forward KL is mass-covering (moment matching).
- **Mean-field** CAVI sets $\log q_j = \mathbb E_{-j}[\log p] + $ const for each factor in turn; in conjugate models the updates are closed-form, as for the Normal-Gamma model.
- Weiss's **mean-field theory** of magnets is CAVI with a factorised $q$: $m = \tanh(\beta(zJm + h))$, predicting $T_c = zJ$, too high because fluctuations are ignored.
- **Black-box VI** follows stochastic ELBO gradients: the score-function estimator works for anything but is noisy; the **reparameterisation trick** $\mathbf z = \mathbf m + \boldsymbol\sigma\odot\boldsymbol\epsilon$ gives low-variance gradients from $\nabla_{\mathbf z}\log p$.
- VI scales to big data and deep models (mini-batches, amortised encoders, flows), but check its answers against MCMC or importance sampling where it matters.
:::
