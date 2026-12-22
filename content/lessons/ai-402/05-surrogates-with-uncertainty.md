---
title: "Surrogates with uncertainty"
minutes: 120
objectives:
  - "Build surrogate models of expensive simulations and separate their aleatoric and epistemic uncertainty"
  - "Compare Gaussian-process and ensemble surrogates, and compute an ensemble's predictive mean and variance"
  - "Measure calibration with z-scores, coverage, calibration curves and the negative log-likelihood, and recalibrate"
  - "Wrap any surrogate in split conformal prediction to get intervals with a finite-sample coverage guarantee, and know when the guarantee fails"
---

A chemical engineer wants the residence time and temperature that maximise the yield of an intermediate B in the reaction chain
$A \to B \to C$. Each run of the reactor simulation (or of the pilot plant) is expensive, so she has 60 of them. A surrogate model fitted to
those 60 runs can be evaluated a million times a second, enough to optimise, to map the whole operating window, and to ask how a temperature
controller with a 5 K error will spread the yield. But every one of those uses goes wrong if the surrogate is confidently wrong somewhere,
and a surrogate is always wrong *somewhere*. The question this lesson answers is not "how accurate is my surrogate?" but "does my surrogate
know where it is inaccurate?", and how to make its error bars trustworthy enough to act on.

## Surrogates and two kinds of uncertainty

A **surrogate** (also called an **emulator** or **metamodel**) is a cheap statistical model $\hat f(\mathbf x)$ of an expensive function
$f(\mathbf x)$: a simulation, an experiment, a DFT calculation. A surrogate with uncertainty returns a predictive distribution, usually
summarised by a mean $\mu(\mathbf x)$ and a standard deviation $\sigma(\mathbf x)$. Two different things contribute to $\sigma$:

* **Aleatoric uncertainty** is randomness in the data themselves: measurement noise, the statistical error of a Monte Carlo simulation, the
  scatter between nominally identical experiments. More data do not reduce it; they only measure it better. It can depend on $\mathbf x$
  (**heteroscedastic** noise).
* **Epistemic uncertainty** is the model's ignorance about $f$, because data are finite. It shrinks near training points and grows far
  from them. It is the part that tells you *where to sample next* (lesson 6) and *where not to trust the model*.

For a model whose predictions are uncertain both because of unknown parameters $\theta$ and because of noise, the **law of total variance**
splits the predictive variance exactly:

$$
\mathrm{Var}[y \mid \mathbf x] = \underbrace{\mathbb E_\theta\big[\sigma^2_\theta(\mathbf x)\big]}_{\text{aleatoric}} + \underbrace{\mathrm{Var}_\theta\big[\mu_\theta(\mathbf x)\big]}_{\text{epistemic}} .
$$

The two families of surrogate you will use most compute these terms differently. A **Gaussian process** (ai-400 lesson 5) gives the
epistemic part as its posterior variance and the aleatoric part as its noise variance $\sigma_n^2$. An **ensemble** trains $M$ models that differ
in their random initialisation, their training data (a **bootstrap** resample, drawn with replacement) or both; the spread of their
predictions estimates the epistemic part, and, if each member also predicts a noise variance, their average estimates the aleatoric part.
An ensemble is a crude but robust approximation to a Bayesian posterior over models, and **deep ensembles** of neural networks trained with
a Gaussian negative log-likelihood loss are among the best-calibrated uncertainty methods in practice. Cheaper approximations, such as
**Monte Carlo dropout** (keeping dropout switched on at prediction time and sampling), the **Laplace approximation** and last-layer
Bayesian models, trade some quality for speed.

Here are both families side by side on a one-dimensional problem with a gap in the data:

```python run
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(0)
f = lambda x: np.sin(3 * x) + 0.3 * x
x_tr = np.concatenate([rng.uniform(-3, -1, 15), rng.uniform(1, 3, 15)])
y_tr = f(x_tr) + 0.1 * rng.normal(size=30)
xs = np.linspace(-4, 4, 401)

# Gaussian process with fixed, sensible hyperparameters (length-scale 0.6, signal 1, noise 0.1)
k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None]) ** 2 / 0.6**2)
L = np.linalg.cholesky(k(x_tr, x_tr) + 0.1**2 * np.eye(30))
alpha = np.linalg.solve(L.T, np.linalg.solve(L, y_tr))
v = np.linalg.solve(L, k(x_tr, xs))
gp_mu, gp_sd = k(xs, x_tr) @ alpha, np.sqrt(np.maximum(1 - (v**2).sum(0), 0) + 0.1**2)

# Ensemble: 20 bootstrap fits of random-Fourier-feature ridge regression
def member(seed, n_feat=100):
    r = np.random.default_rng(seed)
    idx = r.integers(0, 30, 30)
    W, b = r.normal(size=n_feat) / 0.6, r.uniform(0, 2 * np.pi, n_feat)
    phi = lambda x: np.sqrt(2 / n_feat) * np.cos(np.outer(x, W) + b)
    P = phi(x_tr[idx])
    c = np.linalg.solve(P.T @ P + 1e-2 * np.eye(n_feat), P.T @ y_tr[idx])
    return phi(xs) @ c
preds = np.array([member(s) for s in range(20)])
ens_mu, ens_sd = preds.mean(0), np.sqrt(preds.var(0) + 0.1**2)

for x0 in [-2.0, 0.0, 2.0, 3.8]:
    i = np.argmin(abs(xs - x0))
    print(f"x = {x0:5.1f}: truth {f(x0):6.3f} | GP {gp_mu[i]:6.3f} +/- {gp_sd[i]:.3f} | ensemble {ens_mu[i]:6.3f} +/- {ens_sd[i]:.3f}")

fig, ax = plt.subplots(1, 2, figsize=(10, 3.5), sharey=True)
for a, mu, sd, name in [(ax[0], gp_mu, gp_sd, "Gaussian process"), (ax[1], ens_mu, ens_sd, "bootstrap ensemble")]:
    a.fill_between(xs, mu - 2 * sd, mu + 2 * sd, alpha=0.3, label="mean +/- 2 sd")
    a.plot(xs, f(xs), "k--", label="truth"); a.plot(xs, mu, label="mean"); a.plot(x_tr, y_tr, "o", ms=3)
    a.set_title(name); a.set_xlabel("x")
ax[0].legend(fontsize=8); plt.tight_layout(); plt.show()
```

Both models are confident where there are data and uncertain in the gap and beyond the ends. The GP's uncertainty grows smoothly back to its
prior; the ensemble's grows because its members, each fitted to slightly different data, disagree where nothing constrains them. Neither is
guaranteed to be *right* about how uncertain it is: that has to be checked.

## Measuring whether uncertainty is honest

A predictive distribution is **calibrated** if events it assigns probability $p$ happen a fraction $p$ of the time. For Gaussian predictions
the natural statistic is the **z-score** $z = (y - \mu)/\sigma$ of each held-out point. If the model is calibrated, the z-scores are
standard normal, so:

| Check | Calibrated value | Overconfident model | Underconfident model |
|---|---|---|---|
| mean of $z^2$ | 1 | greater than 1 | less than 1 |
| coverage of $\mu \pm \sigma$ | 68.3% | lower | higher |
| coverage of $\mu \pm 1.96\sigma$ | 95% | lower | higher |

A **calibration curve** (or reliability diagram) plots the observed coverage of central intervals against their nominal level for all levels
from 0 to 1; a calibrated model lies on the diagonal. Calibration alone is not enough: a model that predicts the global spread of the data
everywhere is calibrated but useless. **Sharpness** (small $\sigma$) matters too, and the **negative log-likelihood** (NLL) of held-out data,

$$
\mathrm{NLL} = \frac1n\sum_i \Big[\frac{(y_i - \mu_i)^2}{2\sigma_i^2} + \log\sigma_i + \tfrac12\log 2\pi\Big],
$$

rewards both: it is a **proper scoring rule**, minimised in expectation only by the true predictive distribution. Report it alongside the
error and the coverage.

When a model is miscalibrated in a uniform way, a single scale factor fixes much of it. **Variance scaling** multiplies every $\sigma$ by $s$,
chosen on a separate **calibration set** to minimise the NLL; setting the derivative to zero gives $s^2 = \overline{z^2}$, the mean squared
z-score. It is the uncertainty analogue of temperature scaling for classifiers. More flexible recalibration (isotonic regression on the
calibration curve, or $s$ depending on $\mathbf x$) needs more calibration data.

:::example Two surrogates for a reactor
**Problem.** The yield of B after residence time $\tau$ at temperature $T$, for first-order steps $k_1 = 10^7 e^{-60\,\mathrm{kJ/mol}/RT}\,\mathrm{s^{-1}}$ and
$k_2 = 5\times10^9 e^{-80\,\mathrm{kJ/mol}/RT}\,\mathrm{s^{-1}}$, is

$$
y_B = \frac{k_1}{k_2 - k_1}\big(e^{-k_1\tau} - e^{-k_2\tau}\big).
$$

Treat it as an expensive "experiment" with noise of 0.02, observed at 60 points of a Latin hypercube over $T \in [300, 420]$ K and
$\log_{10}\tau \in [1, 4]$. Fit a GP (with hyperparameters by maximum marginal likelihood) and a 20-member bootstrap ensemble of
random-feature regressions, and compare their accuracy, NLL and coverage on 3,000 new noisy experiments. Then recalibrate each by variance
scaling on 40 extra experiments.

**Plan.** Inputs are scaled to the unit square. Each ensemble member also estimates the noise variance from its training residuals.
Evaluate everything with one `report` function.

**Solution.**

```python run
import numpy as np
from scipy.optimize import minimize
from scipy.stats import qmc

R = 8.314
def experiment(X, rng, noise=0.02):            # X in the unit square -> noisy yield of B
    T, tau = 300 + 120 * X[:, 0], 10 ** (1 + 3 * X[:, 1])
    k1, k2 = 1e7 * np.exp(-60e3 / (R * T)), 5e9 * np.exp(-80e3 / (R * T))
    return k1 / (k2 - k1) * (np.exp(-k1 * tau) - np.exp(-k2 * tau)) + noise * rng.normal(size=len(X))

rng = np.random.default_rng(0)
Xtr = qmc.LatinHypercube(d=2, seed=1).random(60); ytr = experiment(Xtr, rng)
Xcal = rng.uniform(size=(40, 2)); ycal = experiment(Xcal, rng)
Xte = rng.uniform(size=(3000, 2)); yte = experiment(Xte, rng)

def kern(A, B, ell, sf):
    return sf**2 * np.exp(-0.5 * (((A[:, None] - B[None]) / ell) ** 2).sum(-1))
def neg_lml(theta, X, y):
    ell, sf, sn = np.exp(theta[:2]), np.exp(theta[2]), np.exp(theta[3])
    try:
        L = np.linalg.cholesky(kern(X, X, ell, sf) + (sn**2 + 1e-8) * np.eye(len(X)))
    except np.linalg.LinAlgError:
        return 1e10
    a = np.linalg.solve(L.T, np.linalg.solve(L, y))
    return 0.5 * y @ a + np.log(np.diag(L)).sum()
def fit_gp(X, y):
    m = y.mean()
    starts = [np.log([0.3, 0.3, 0.2, 0.05]), np.log([0.1, 0.1, 0.3, 0.01]), np.log([1, 1, 0.3, 0.1])]
    best = min((minimize(neg_lml, s, args=(X, y - m), method="L-BFGS-B",
                         bounds=[(-4, 2), (-4, 2), (-4, 2), (-7, 0)]) for s in starts), key=lambda r: r.fun)
    ell, sf, sn = np.exp(best.x[:2]), np.exp(best.x[2]), np.exp(best.x[3])
    L = np.linalg.cholesky(kern(X, X, ell, sf) + (sn**2 + 1e-8) * np.eye(len(X)))
    a = np.linalg.solve(L.T, np.linalg.solve(L, y - m))
    def predict(Xs):
        Ks = kern(Xs, X, ell, sf); v = np.linalg.solve(L, Ks.T)
        return Ks @ a + m, np.sqrt(np.maximum(sf**2 - (v**2).sum(0), 0) + sn**2)
    print(f"GP: length-scales {ell.round(3)}, signal {sf:.3f}, noise {sn:.4f} (true noise 0.02)")
    return predict

def fit_ensemble(X, y, n_members=20, n_feat=200, ell=0.15, lam=1e-3):
    members = []
    for seed in range(n_members):
        r = np.random.default_rng(seed)
        idx = r.integers(0, len(X), len(X))                        # bootstrap resample
        W, b = r.normal(size=(X.shape[1], n_feat)) / ell, r.uniform(0, 2 * np.pi, n_feat)
        phi = lambda Z, W=W, b=b: np.sqrt(2 / n_feat) * np.cos(Z @ W + b)
        P, m = phi(X[idx]), y[idx].mean()
        c = np.linalg.solve(P.T @ P + lam * np.eye(n_feat), P.T @ (y[idx] - m))
        noise_var = np.var(y[idx] - m - P @ c)
        members.append((phi, c, m, noise_var))
    def predict(Xs):
        means = np.array([phi(Xs) @ c + m for phi, c, m, _ in members])
        aleatoric = np.mean([nv for *_, nv in members])
        return means.mean(0), np.sqrt(means.var(0) + aleatoric)
    return predict

def report(name, mu, sd, y):
    z = (y - mu) / sd
    nll = np.mean(0.5 * z**2 + np.log(sd) + 0.5 * np.log(2 * np.pi))
    print(f"{name:26s} MAE {np.abs(mu - y).mean():.4f} | NLL {nll:6.3f} | mean z^2 {np.mean(z**2):5.2f} | "
          f"coverage 68%: {np.mean(abs(z) < 1):.2f}, 95%: {np.mean(abs(z) < 1.96):.2f}")

print(f"spread of the yields: {ytr.std():.3f}")
for name, predict in [("GP", fit_gp(Xtr, ytr)), ("ensemble", fit_ensemble(Xtr, ytr))]:
    mu, sd = predict(Xte)
    report(name, mu, sd, yte)
    mu_c, sd_c = predict(Xcal)
    s = np.sqrt(np.mean(((ycal - mu_c) / sd_c) ** 2))               # variance scaling
    report(f"{name}, recalibrated (s={s:.2f})", mu, s * sd, yte)
```

1. Both surrogates have the same accuracy, an MAE of about 0.038 on yields that vary by 0.2: good enough to locate the ridge of high yield.
2. The GP is **overconfident**: its 95% intervals contain only about 80% of new experiments, and its mean squared z-score is well above 1.
   Maximum marginal likelihood chose a noise level below the true 0.02 and a length-scale that misses the sharp ridge.
3. The ensemble is **underconfident**: its 95% intervals contain about 97%. Bootstrap members disagree more than the real error.
4. Variance scaling on 40 calibration points helps the GP a lot: coverage moves close to nominal and the NLL improves markedly. For the
   ensemble it overshoots: the factor estimated from 40 points shrinks the intervals too much, and the NLL gets slightly worse.

**Check.** The two models fail in *opposite* directions on the same data, which is why you must measure calibration rather than assume it.
Variance scaling is only as good as its calibration set (40 points give a noisy $\overline{z^2}$, dominated by a few large residuals) and it
cannot fix the *shape* of the uncertainty: if a model is overconfident near the ridge and underconfident elsewhere, one global factor cannot
repair both. After recalibration the GP has the best NLL, the fairest single comparison here.
:::

## Conformal prediction: coverage you can prove

Calibration checks are statistical: they tell you how a model behaved on the points you checked. **Conformal prediction** turns any point
predictor, with or without its own uncertainty, into intervals with a *guaranteed* coverage, under one assumption: the calibration points
and the future test point are **exchangeable** (for example, drawn independently from the same distribution).

**Split conformal prediction** works as follows.

1. Fit the model on a training set.
2. On a separate calibration set of $n$ points, compute a **nonconformity score** for each point, for example the absolute residual
   $s_i = |y_i - \mu(\mathbf x_i)|$, or the **normalised** residual $s_i = |y_i - \mu(\mathbf x_i)|/\sigma(\mathbf x_i)$ when the model has its own $\sigma$.
3. Let $\hat q$ be the $\lceil (n + 1)(1 - \alpha)\rceil$-th smallest score.
4. For a new point predict the interval $\mu(\mathbf x) \pm \hat q$ (or $\mu(\mathbf x) \pm \hat q\,\sigma(\mathbf x)$ for normalised scores).

**Why it works.** By exchangeability, the score of the test point is equally likely to fall in any of the $n + 1$ positions in the sorted list
of all $n + 1$ scores. It exceeds $\hat q$ only if it ranks above position $\lceil (n + 1)(1 - \alpha)\rceil$, which has probability at most $\alpha$. Hence

$$
1 - \alpha \;\le\; \Pr\big(y_{\text{new}} \in C(\mathbf x_{\text{new}})\big) \;\le\; 1 - \alpha + \frac{1}{n + 1},
$$

for *any* model and *any* data distribution, with no asymptotics (the upper bound holds when scores have no ties). The quality of the model
affects only the *width* of the intervals: a bad model gets wide but still honest intervals. Normalised scores make the width adapt to the
model's local uncertainty, which is usually what you want.

The guarantee is **marginal** (averaged over test points, not valid for each $\mathbf x$ separately) and it rests entirely on exchangeability. In
science the most important uses of a surrogate (extrapolating to a new temperature range, screening a new chemical family) break
exchangeability, and then the guarantee is void.

:::example Conformal intervals, inside and outside the training distribution
**Problem.** Using the reactor problem, train a bootstrap ensemble on 60 experiments at $T \le 390$ K only. Calibrate split conformal
intervals at 90% on 100 experiments from the same region, once with absolute and once with normalised scores. Check the coverage on 3,000 new experiments (a) from the same
region and (b) from the hotter region $390 < T \le 420$ K, never seen in training or calibration.

**Plan.** Compute $\hat q$ from the calibration scores, then measure the coverage in both test regions. Repeat over 20 random calibration
sets to see the guarantee at work.

**Solution.**

```python run
import numpy as np

R = 8.314
def experiment(X, rng, noise=0.02):
    T, tau = 300 + 120 * X[:, 0], 10 ** (1 + 3 * X[:, 1])
    k1, k2 = 1e7 * np.exp(-60e3 / (R * T)), 5e9 * np.exp(-80e3 / (R * T))
    return k1 / (k2 - k1) * (np.exp(-k1 * tau) - np.exp(-k2 * tau)) + noise * rng.normal(size=len(X))

def fit_ensemble(X, y, n_members=20, n_feat=200, ell=0.15, lam=1e-3):
    members = []
    for seed in range(n_members):
        r = np.random.default_rng(seed)
        idx = r.integers(0, len(X), len(X))
        W, b = r.normal(size=(2, n_feat)) / ell, r.uniform(0, 2 * np.pi, n_feat)
        phi = lambda Z, W=W, b=b: np.sqrt(2 / n_feat) * np.cos(Z @ W + b)
        P, m = phi(X[idx]), y[idx].mean()
        c = np.linalg.solve(P.T @ P + lam * np.eye(n_feat), P.T @ (y[idx] - m))
        members.append((phi, c, m, np.var(y[idx] - m - P @ c)))
    def predict(Xs):
        means = np.array([phi(Xs) @ c + m for phi, c, m, _ in members])
        return means.mean(0), np.sqrt(means.var(0) + np.mean([nv for *_, nv in members]))
    return predict

rng = np.random.default_rng(3)
cool = lambda n: rng.uniform(size=(n, 2)) * np.array([0.75, 1.0])                  # T <= 390 K
hot = lambda n: np.column_stack([rng.uniform(0.75, 1.0, n), rng.uniform(size=n)])   # 390 < T <= 420 K
Xtr = cool(60); predict = fit_ensemble(Xtr, experiment(Xtr, rng))
X_in, X_out = cool(3000), hot(3000)
y_in, y_out = experiment(X_in, rng), experiment(X_out, rng)
mu_in, sd_in = predict(X_in); mu_out, sd_out = predict(X_out)

alpha, n_cal = 0.10, 100
def conformal_q(scores):
    return np.sort(scores)[int(np.ceil((n_cal + 1) * (1 - alpha))) - 1]
results = {("absolute", "in"): [], ("absolute", "out"): [], ("normalised", "in"): [], ("normalised", "out"): []}
for rep in range(20):
    Xc = cool(n_cal); yc = experiment(Xc, rng)
    mu_c, sd_c = predict(Xc)
    q_abs = conformal_q(np.abs(yc - mu_c))                  # interval mu +/- q
    q_norm = conformal_q(np.abs(yc - mu_c) / sd_c)          # interval mu +/- q * sd
    results[("absolute", "in")].append(np.mean(np.abs(y_in - mu_in) <= q_abs))
    results[("absolute", "out")].append(np.mean(np.abs(y_out - mu_out) <= q_abs))
    results[("normalised", "in")].append(np.mean(np.abs(y_in - mu_in) <= q_norm * sd_in))
    results[("normalised", "out")].append(np.mean(np.abs(y_out - mu_out) <= q_norm * sd_out))
print(f"target coverage {1 - alpha:.2f}; guaranteed between {1 - alpha:.2f} and {1 - alpha + 1 / (n_cal + 1):.3f} on average")
for (score, region), c in results.items():
    where = "training region" if region == "in" else "hotter region  "
    print(f"{score:10s} scores, {where}: mean coverage {np.mean(c):.3f} (range over calibration sets {min(c):.2f} to {max(c):.2f})")
print(f"ensemble sd: training region {sd_in.mean():.3f}, hotter region {sd_out.mean():.3f}; "
      f"MAE {np.abs(mu_in - y_in).mean():.3f} vs {np.abs(mu_out - y_out).mean():.3f}")
```

1. In the training region both kinds of score give an average coverage close to 90%, as guaranteed; any single calibration set gives a
   few percent more or less, because the guarantee is an average over calibration sets too.
2. In the hotter region the **absolute** scores fail badly: the interval has the same width everywhere, but the error there is about three
   times larger.
3. The **normalised** scores survive this shift, and even over-cover, because the ensemble noticed that it was extrapolating: its standard
   deviation is almost three times larger in the hotter region.

**Check.** Conformal prediction kept its promise exactly where its assumption held, and made no promise elsewhere. Whether intervals survive
a shift then depends entirely on whether the model's own uncertainty grows with its error, which nothing guarantees: here it did, but a
model can just as easily be confidently wrong in a new region (a new chemical family whose descriptors look familiar, say). The practical
rule: calibrate on data that look like the data you will predict, prefer normalised scores from a model with a sensible $\sigma(\mathbf x)$, and
when you must extrapolate, treat every interval as a lower bound on your ignorance.
:::

## Using a surrogate for science

Once a surrogate is trusted, three uses dominate.

**Uncertainty propagation.** Inputs to a real process are uncertain (a temperature controlled to $\pm5$ K, a composition known to 1%).
Sample the inputs from their distribution, push every sample through the surrogate, and read off the distribution of the output: a Monte
Carlo integral that would cost millions of simulations but costs milliseconds with a surrogate. To include the surrogate's own uncertainty,
add its predictive variance (law of total variance again), or better, draw *joint* posterior samples of the surrogate function (ai-400 lesson
5) so that correlated errors are not averaged away.

**Sensitivity analysis.** Which inputs matter? **Sobol indices** decompose the output variance into contributions from each input and their
interactions; with a GP or polynomial chaos surrogate they can be computed almost for free. The open-source SALib library implements the
standard estimators.

**Optimisation and design.** The surrogate's mean says where the optimum probably is, and its uncertainty says where it might be instead:
the trade-off that Bayesian optimisation (ai-400 lesson 6) and the discovery loops of lesson 6 exploit.

Two more tools are worth knowing by name. **Multi-fidelity surrogates** combine many cheap, inaccurate simulations with a few expensive ones;
the classic linear model $f_{\text{hi}}(\mathbf x) = \rho f_{\text{lo}}(\mathbf x) + \delta(\mathbf x)$, with Gaussian processes for $f_{\text{lo}}$ and
$\delta$, is the Kennedy-O'Hagan co-kriging model, a Bayesian version of the delta-learning of lesson 1. And **heteroscedastic** models, which
predict a noise level that varies with $\mathbf x$ (for example the statistical error of a Monte Carlo simulation, which depends on the
temperature), are essential when noise varies by orders of magnitude across the input space.

:::warning Common mistakes
1. **Treating the ensemble spread as the whole uncertainty.** Disagreement between members is epistemic only; add the noise variance, or
   intervals will be too narrow even where data are dense.
2. **Never checking calibration.** Report coverage at one or two levels, the mean squared z-score and the NLL on held-out data, not just MAE.
   Models can be over- or underconfident, as the reactor example showed.
3. **Calibrating on the training set.** Residuals on training points are too small. Use a separate calibration set (or cross-validation).
4. **Believing a conformal guarantee under shift.** The guarantee needs exchangeability. New conditions, new chemistry or a new instrument
   break it.
5. **Confusing marginal with conditional coverage.** 90% coverage on average can hide 60% coverage in the most interesting region. Check
   coverage per region or per bin of predicted uncertainty.
6. **Using a few ensemble members.** With 3 to 5 members the variance estimate itself is very noisy; use 10 or more when the uncertainty
   drives decisions, or bootstrap the calibration.
:::

:::quiz Quick check
- q: "A Monte Carlo simulation of a magnet has statistical noise that does not shrink as you add more simulations at other temperatures. Which kind of uncertainty is that, for a surrogate of the simulation?"
  options: ["Epistemic", "Aleatoric", "Systematic", "Conformal"]
  answer: B
  solution: |
    1. Noise inherent in each observation, which more data elsewhere cannot remove, is aleatoric: **B**.
    2. Epistemic uncertainty (A) is the model's ignorance, which shrinks with more data near the query point.
    3. C refers to biases such as a wrong functional; D is a method, not a kind of uncertainty.
- q: "On held-out data a surrogate's mean squared z-score is 2.5 and its 95% intervals cover 82% of points. What is true?"
  options: ["It is underconfident; its sigmas should be shrunk by about 1.6", "It is overconfident; variance scaling would multiply its sigmas by about 1.6", "It is calibrated, because coverage only needs to be above 80%", "Nothing can be concluded without the MAE"]
  answer: B
  solution: |
    1. A calibrated model has a mean $z^2$ of 1 and 95% coverage; here errors are larger than predicted, so the model is overconfident.
    2. Variance scaling uses $s^2 = \overline{z^2} = 2.5$, so $s = \sqrt{2.5} \approx 1.58$: **B**.
    3. A has the direction backwards; C invents a threshold; D is wrong because calibration is judged from z-scores, not from the MAE.
- q: "Split conformal prediction with n = 19 calibration points and alpha = 0.1. Which calibration score is used as q?"
  options: ["The 17th smallest", "The 18th smallest", "The 19th smallest (the largest)", "The 2nd largest of 20 points"]
  answer: B
  solution: |
    1. The index is $\lceil (n + 1)(1 - \alpha)\rceil = \lceil 20 \times 0.9\rceil = 18$.
    2. So $\hat q$ is the 18th smallest of the 19 scores: **B**.
    3. A uses $\lceil n(1 - \alpha)\rceil$ without the $+1$ correction and slightly under-covers; C is more conservative than needed; D refers to a nonexistent 20th calibration point.
- q: "Which statements about conformal prediction are true? Select all that apply."
  type: multi
  options: ["Its coverage guarantee holds for any underlying model", "A worse model gives wider intervals but the same coverage", "The guarantee holds for every individual input x", "It requires calibration and test points to be exchangeable"]
  answer: [A, B, D]
  solution: |
    1. A and B are true: the argument uses only the ranks of the scores, so the model's quality affects width, not coverage.
    2. D is true: exchangeability is the one assumption.
    3. C is false: the guarantee is marginal, averaged over test points; conditional coverage at each x is not guaranteed.
:::

## Exercises

:::exercise [easy] Coverage of Gaussian intervals
Write `coverage(y, mu, sigma, level)` that returns the fraction of observations inside the central interval $\mu \pm z_{(1+\text{level})/2}\,\sigma$
(use `scipy.stats.norm.ppf`), and `mean_z2(y, mu, sigma)`.

```python starter
import numpy as np
from scipy.stats import norm

def coverage(y, mu, sigma, level):
    pass

def mean_z2(y, mu, sigma):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
mu = rng.normal(size=200_000); sd = np.exp(rng.normal(size=200_000) * 0.3)
y = mu + sd * rng.normal(size=200_000)
assert abs(coverage(y, mu, sd, 0.95) - 0.95) < 0.005
assert abs(coverage(y, mu, sd, 0.683) - 0.683) < 0.005
assert abs(mean_z2(y, mu, sd) - 1) < 0.02
assert coverage(y, mu, 0.5 * sd, 0.95) < 0.75, "an overconfident model under-covers"
assert abs(mean_z2(y, mu, 0.5 * sd) - 4) < 0.1
```

:::solution
```python
import numpy as np
from scipy.stats import norm

def coverage(y, mu, sigma, level):
    zc = norm.ppf(0.5 + level / 2)
    return float(np.mean(np.abs(np.asarray(y) - mu) <= zc * np.asarray(sigma)))

def mean_z2(y, mu, sigma):
    return float(np.mean(((np.asarray(y) - mu) / np.asarray(sigma)) ** 2))
```
For a central interval holding probability `level`, each tail holds $(1 - \text{level})/2$, so the critical value is the quantile at $0.5 + \text{level}/2$
(1.96 for 95%). Halving every $\sigma$ quadruples $z^2$ and shrinks 95% coverage to the probability that $|z| < 0.98$, about 67%.
:::
:::

:::exercise [easy] Gaussian negative log-likelihood
Write `gaussian_nll(y, mu, sigma)` returning the mean NLL. Then show (in the tests) that it is a proper scoring rule in a simple case: when the
truth has standard deviation 1, the NLL is smallest for a predicted $\sigma$ of 1, not for a smaller or larger one.

```python starter
import numpy as np

def gaussian_nll(y, mu, sigma):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
y = rng.normal(size=100_000)
vals = {s: gaussian_nll(y, 0.0, s) for s in [0.5, 0.8, 1.0, 1.25, 2.0]}
assert min(vals, key=vals.get) == 1.0
assert abs(vals[1.0] - (0.5 + 0.5 * np.log(2 * np.pi))) < 0.01
assert np.isclose(gaussian_nll(np.array([1.0]), np.array([0.0]), np.array([1.0])), 0.5 + 0.5 * np.log(2 * np.pi))
```

:::solution
```python
import numpy as np

def gaussian_nll(y, mu, sigma):
    y, mu, sigma = np.asarray(y, float), np.asarray(mu, float), np.asarray(sigma, float)
    return float(np.mean(0.5 * ((y - mu) / sigma) ** 2 + np.log(sigma) + 0.5 * np.log(2 * np.pi)))
```
The squared-error term punishes overconfidence (small $\sigma$ with large errors) and the $\log\sigma$ term punishes underconfidence. For data with variance
$v$ the expected NLL is $v/(2\sigma^2) + \log\sigma + \text{const}$, minimised exactly at $\sigma^2 = v$: the honest answer wins, which is what "proper" means.
:::
:::

:::exercise [medium] Combining an ensemble
Each of $M$ ensemble members returns a mean $\mu_m(\mathbf x)$ and an aleatoric variance $\sigma_m^2(\mathbf x)$. Write `combine(means, variances)`
(arrays of shape `(M, n)`) returning the mixture's mean, total variance, aleatoric part and epistemic part, using the law of total variance.

```python starter
import numpy as np

def combine(means, variances):
    # return mean, total_var, aleatoric_var, epistemic_var
    pass
```

```python tests
import numpy as np
means = np.array([[1.0, 2.0], [3.0, 2.0]])
variances = np.array([[0.5, 0.1], [0.3, 0.1]])
m, tot, ale, epi = combine(means, variances)
assert np.allclose(m, [2.0, 2.0])
assert np.allclose(ale, [0.4, 0.1]) and np.allclose(epi, [1.0, 0.0]) and np.allclose(tot, [1.4, 0.1])
rng = np.random.default_rng(0)
# Monte Carlo check: sample a member, then sample from it
M, n = 5, 3
mu_s, var_s = rng.normal(size=(M, n)), rng.uniform(0.1, 1, size=(M, n))
k = rng.integers(0, M, 400_000)
samples = mu_s[k, 1] + np.sqrt(var_s[k, 1]) * rng.normal(size=400_000)
_, tot, _, _ = combine(mu_s, var_s)
assert abs(samples.var() - tot[1]) < 0.02
```

:::solution
```python
import numpy as np

def combine(means, variances):
    means, variances = np.asarray(means, float), np.asarray(variances, float)
    mean = means.mean(0)
    aleatoric = variances.mean(0)
    epistemic = means.var(0)            # population variance over members (ddof = 0)
    return mean, aleatoric + epistemic, aleatoric, epistemic
```
The ensemble defines an equal-weight mixture of Gaussians. Its variance is the average within-member variance plus the variance of the member
means, which is exactly the law of total variance; the Monte Carlo check samples the mixture and confirms it. Only the epistemic part shrinks
with more data, so it is the part that active learning should chase.
:::
:::

:::exercise [medium] Split conformal intervals
Write `conformal_quantile(scores, alpha)` returning the $\lceil (n + 1)(1 - \alpha)\rceil$-th smallest score (or `np.inf` if that index exceeds $n$),
and `conformal_interval(mu, sigma, q)` returning lower and upper bounds for normalised scores. The tests check the guarantee empirically with a
deliberately bad model.

```python starter
import numpy as np

def conformal_quantile(scores, alpha):
    pass

def conformal_interval(mu, sigma, q):
    pass
```

```python tests
import numpy as np
assert conformal_quantile(np.arange(1, 20.0), 0.1) == 18.0
assert conformal_quantile(np.arange(1, 6.0), 0.1) == np.inf, "too few points for 90% coverage"
rng = np.random.default_rng(0)
covs = []
for rep in range(2000):
    x = rng.uniform(-2, 2, 51); y = np.sin(2 * x) + 0.3 * rng.normal(size=51)
    mu, sd = 0.5 * x, np.full(51, 0.2)          # a poor model with a wrong, constant sigma
    q = conformal_quantile(np.abs(y[:50] - mu[:50]) / sd[:50], 0.2)
    lo, hi = conformal_interval(mu[50], sd[50], q)
    covs.append(lo <= y[50] <= hi)
assert 0.78 <= np.mean(covs) <= 0.84, f"coverage {np.mean(covs):.3f} should be about 0.8 to 0.82"
```

:::solution
```python
import numpy as np

def conformal_quantile(scores, alpha):
    s = np.sort(np.asarray(scores, float))
    k = int(np.ceil((len(s) + 1) * (1 - alpha)))
    return s[k - 1] if k <= len(s) else np.inf

def conformal_interval(mu, sigma, q):
    return mu - q * sigma, mu + q * sigma
```
With $n = 50$ and $\alpha = 0.2$ the index is $\lceil 51 \times 0.8\rceil = 41$, and the coverage lies between $0.80$ and $0.80 + 1/51 \approx 0.82$, even though the model
gets the function and its uncertainty badly wrong; the price of the bad model is wide intervals. With too few calibration points no finite
interval can guarantee the coverage, hence the infinite quantile.
:::
:::

:::exercise [hard] A calibration curve and recalibration
Write `calibration_curve(y, mu, sigma, levels)` returning the observed coverage of the central interval at each nominal level, `miscalibration_area(levels, observed)`
returning the mean absolute gap $\frac1K\sum_k|\text{observed}_k - \text{level}_k|$, and `variance_scale(y_cal, mu_cal, sigma_cal)` returning the factor
$s = \sqrt{\overline{z^2}}$. The tests build an overconfident model, recalibrate it on one set and check the improvement on another.

```python starter
import numpy as np
from scipy.stats import norm

def calibration_curve(y, mu, sigma, levels):
    pass

def miscalibration_area(levels, observed):
    pass

def variance_scale(y_cal, mu_cal, sigma_cal):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
def data(n):
    x = rng.uniform(0, 1, n); true_sd = 0.1 + 0.2 * x
    return x, 2 * x + true_sd * rng.normal(size=n), true_sd
levels = np.linspace(0.05, 0.95, 19)
x, y, tsd = data(20_000)
obs = calibration_curve(y, 2 * x, tsd, levels)
assert miscalibration_area(levels, obs) < 0.01, "the true model should be calibrated"
over = calibration_curve(y, 2 * x, 0.6 * tsd, levels)
assert np.all(over <= levels + 0.01) and miscalibration_area(levels, over) > 0.08
xc, yc, tc = data(500)
s = variance_scale(yc, 2 * xc, 0.6 * tc)
assert abs(s - 1 / 0.6) < 0.15
fixed = calibration_curve(y, 2 * x, s * 0.6 * tsd, levels)
assert miscalibration_area(levels, fixed) < 0.02
```

:::hint
For each level, the critical value is `norm.ppf(0.5 + level / 2)`; compare it with $|z|$ for all points at once using broadcasting.
:::

:::solution
```python
import numpy as np
from scipy.stats import norm

def calibration_curve(y, mu, sigma, levels):
    z = np.abs((np.asarray(y) - mu) / np.asarray(sigma))
    zc = norm.ppf(0.5 + np.asarray(levels) / 2)
    return (z[None, :] <= zc[:, None]).mean(1)

def miscalibration_area(levels, observed):
    return float(np.mean(np.abs(np.asarray(observed) - np.asarray(levels))))

def variance_scale(y_cal, mu_cal, sigma_cal):
    z = (np.asarray(y_cal) - mu_cal) / np.asarray(sigma_cal)
    return float(np.sqrt(np.mean(z**2)))
```
The calibration curve of an overconfident model lies below the diagonal at every level. Because this model's error is wrong by the *same factor*
everywhere, one scale factor learned from 500 points repairs it almost perfectly; it also illustrates that the shape of $\sigma(x)$ (here
growing with $x$) must be right for a global fix to work.
:::
:::

:::exercise [hard] A bootstrap ensemble that knows where it has not been
Write `rff_ensemble(X, y, n_members, n_feat, ell, lam, seed)` returning a function `predict(Xs) -> (mean, sd)`: each member draws a bootstrap
resample and its own random Fourier features $\sqrt{2/F}\cos(\mathbf x^\top W + \mathbf b)$ with $W \sim \mathcal N(0, \ell^{-2})$ and $\mathbf b \sim U(0, 2\pi)$,
fits ridge regression on centred targets, and records the variance of its training residuals; combine members with the law of total variance.
The tests check accuracy, that the uncertainty is larger outside the data than inside, and rough calibration inside.

```python starter
import numpy as np

def rff_ensemble(X, y, n_members=20, n_feat=150, ell=0.5, lam=1e-2, seed=0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
f = lambda X: np.sin(2 * X[:, 0]) * np.cos(X[:, 1])
X = rng.uniform(-2, 2, size=(150, 2)); y = f(X) + 0.05 * rng.normal(size=150)
predict = rff_ensemble(X, y, seed=1)
Xin = rng.uniform(-1.8, 1.8, size=(2000, 2)); yin = f(Xin) + 0.05 * rng.normal(size=2000)
mu, sd = predict(Xin)
assert mu.shape == (2000,) and sd.shape == (2000,)
assert np.abs(mu - yin).mean() < 0.06
Xout = rng.uniform(3, 4, size=(500, 2))
_, sd_out = predict(Xout)
assert sd_out.mean() > 3 * sd.mean(), "uncertainty must grow away from the data"
cov = np.mean(np.abs(yin - mu) <= 1.96 * sd)
assert 0.8 < cov <= 1.0, f"coverage inside the data {cov:.2f}"
```

:::hint
Store each member's `(W, b, c, m, noise_var)`. At prediction time stack the member means into an array of shape `(M, n)`; the total variance is
`means.var(0)` plus the average noise variance. Use one `np.random.default_rng(seed + k)` per member so the members differ.
:::

:::solution
```python
import numpy as np

def rff_ensemble(X, y, n_members=20, n_feat=150, ell=0.5, lam=1e-2, seed=0):
    X, y = np.asarray(X, float), np.asarray(y, float)
    members = []
    for k in range(n_members):
        r = np.random.default_rng(seed + k)
        idx = r.integers(0, len(X), len(X))
        W = r.normal(size=(X.shape[1], n_feat)) / ell
        b = r.uniform(0, 2 * np.pi, n_feat)
        P = np.sqrt(2 / n_feat) * np.cos(X[idx] @ W + b)
        m = y[idx].mean()
        c = np.linalg.solve(P.T @ P + lam * np.eye(n_feat), P.T @ (y[idx] - m))
        members.append((W, b, c, m, np.var(y[idx] - m - P @ c)))
    def predict(Xs):
        Xs = np.asarray(Xs, float)
        means = np.array([np.sqrt(2 / n_feat) * np.cos(Xs @ W + b) @ c + m for W, b, c, m, _ in members])
        noise = np.mean([nv for *_, nv in members])
        return means.mean(0), np.sqrt(means.var(0) + noise)
    return predict
```
Random Fourier features approximate a Gaussian-kernel regression (by Bochner's theorem, the average of $\cos(\mathbf w^\top(\mathbf x - \mathbf x'))$ over Gaussian $\mathbf w$ is a
Gaussian kernel), so each member is a cheap kernel model. Far from the data, the members' random features and bootstrap samples leave their
predictions unconstrained, so they disagree, and the ensemble's standard deviation grows. Inside, members agree and the residual variance
supplies the noise floor. Whether the growth is *large enough* is exactly what the calibration and conformal tools of this lesson check.
:::
:::

:::summary
- A **surrogate** replaces an expensive simulation or experiment; its predictive uncertainty has an **aleatoric** part (noise in the data) and
  an **epistemic** part (lack of data), split exactly by the **law of total variance**.
- **Gaussian processes** give both parts in closed form; **ensembles** (bootstrap or deep) estimate the epistemic part from member
  disagreement and must add the noise variance.
- Check uncertainty on held-out data with **z-scores**, **coverage**, **calibration curves** and the **negative log-likelihood**, a proper
  scoring rule; surrogates can be over- or underconfident, and **variance scaling** on a calibration set fixes uniform miscalibration.
- **Split conformal prediction** turns any model into intervals with marginal coverage between $1 - \alpha$ and $1 - \alpha + 1/(n+1)$, provided
  calibration and test data are **exchangeable**; under distribution shift the guarantee disappears.
- Trusted surrogates enable **uncertainty propagation**, **sensitivity analysis** and **optimisation**; multi-fidelity and heteroscedastic
  models extend them.
:::
