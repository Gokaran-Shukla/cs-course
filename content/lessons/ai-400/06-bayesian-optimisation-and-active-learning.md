---
title: "Bayesian optimisation and active learning"
minutes: 120
objectives:
  - "Describe the Bayesian optimisation loop: surrogate model, acquisition function, evaluation, update"
  - "Derive the closed form of expected improvement and compare it with probability of improvement, confidence bounds and Thompson sampling"
  - "Implement Bayesian optimisation with a Gaussian-process surrogate and evaluate it fairly against random search"
  - "Handle practical issues: scaling, noise, hyperparameter refitting, batches and high dimensions"
  - "Use posterior uncertainty for active learning, and distinguish learning a function from optimising it"
---

A materials group wants the annealing temperature and time that maximise the conductivity of a new thin film. Each trial means
growing a film, annealing it and measuring it: a day of work. They can afford perhaps thirty trials. A grid of 10 temperatures by 10
times would need a hundred. Gradient descent needs gradients they cannot measure. Random search wastes trials in regions already known
to be poor. What they need is a strategy that uses *every* result so far to decide where the next trial is most worth running, trading
off "try near the best film yet" against "try somewhere we know little about, in case it is better". **Bayesian optimisation** (BO)
does exactly that: it fits a probabilistic surrogate, usually the Gaussian process of lesson 5, to the trials so far, and chooses the
next trial by maximising an **acquisition function** that scores how useful a trial would be. It is now standard for tuning
expensive simulations, laboratory experiments, and the hyperparameters of machine-learning models. The same posterior uncertainty, aimed
at learning a whole function rather than finding its optimum, gives **active learning**.

## The Bayesian optimisation loop

We want $\mathbf x^\star = \arg\min_{\mathbf x \in \mathcal X} f(\mathbf x)$ (minimisation; negate $f$ to maximise) for a function $f$ that is:

* **expensive**, so the number of evaluations, not computing time on our side, is the budget;
* a **black box**: no formula, no gradients, possibly noisy;
* defined on a modest-dimensional box $\mathcal X$ (BO shines up to about 10 to 20 dimensions).

The loop:

```text
  initial design: evaluate f at a few space-filling points
  repeat until the budget is spent:
      1. fit the surrogate (a GP) to all data (x_i, y_i), refitting its hyperparameters
      2. compute the acquisition function a(x) from the posterior mean mu(x) and sd sigma(x)
      3. x_next = argmax a(x)            <- cheap: the surrogate costs microseconds
      4. y_next = f(x_next)              <- expensive: the experiment or simulation
  report the best x found (or the minimiser of the posterior mean)
```

All the intelligence is in the acquisition function. It must balance **exploitation** (sample where $\mu(\mathbf x)$ is low) against
**exploration** (sample where $\sigma(\mathbf x)$ is high), the same tension you met in the bandits of ai-401, now over a continuum of arms
with correlated rewards.

## Acquisition functions

Let $f^+ = \min_i y_i$ be the best value seen so far, and at a candidate $\mathbf x$ let the posterior be $f(\mathbf x) \sim \mathcal N(\mu, \sigma^2)$.

**Probability of improvement** (PI), the oldest (Kushner, 1964), asks how likely $\mathbf x$ is to beat $f^+$:

$$
\mathrm{PI}(\mathbf x) = P\big(f(\mathbf x) < f^+ - \xi\big) = \Phi\!\left(\frac{f^+ - \xi - \mu}{\sigma}\right),
$$

with $\Phi$ the standard normal CDF and $\xi \ge 0$ a margin. PI ignores *how much* better a point might be, so with $\xi = 0$ it happily
samples right next to the incumbent for tiny certain gains: it is too greedy.

**Expected improvement** (EI) fixes that by averaging the size of the improvement, $I = \max(f^+ - f(\mathbf x), 0)$. With
$z = (f^+ - \mu)/\sigma$ and $\varphi$ the standard normal density,

$$
\mathrm{EI}(\mathbf x) = \mathbb E[\max(f^+ - f, 0)] = (f^+ - \mu)\,\Phi(z) + \sigma\,\varphi(z).
$$

*Derivation.* Write $f = \mu + \sigma u$ with $u \sim \mathcal N(0, 1)$. Improvement is positive when $u < z$, so
$\mathrm{EI} = \int_{-\infty}^{z}(f^+ - \mu - \sigma u)\varphi(u)\,du = (f^+ - \mu)\Phi(z) - \sigma\int_{-\infty}^z u\varphi(u)\,du$. Since
$\varphi'(u) = -u\varphi(u)$, the last integral is $-\varphi(z)$, which gives the formula.

The two terms are exploitation (large when $\mu$ is well below $f^+$) and exploration (large when $\sigma$ is large). EI is zero where
$\sigma = 0$ (no point re-measuring a known value) and has no tuning parameter in its basic form, which is why it is the most common
default, popularised by Jones, Schonlau and Welch's "efficient global optimization" (EGO, 1998).

**Lower confidence bound** (LCB; called UCB for maximisation) is optimism in the face of uncertainty, as in the UCB bandit algorithm:

$$
\mathrm{LCB}(\mathbf x) = \mu(\mathbf x) - \sqrt{\beta}\,\sigma(\mathbf x), \qquad \mathbf x_{\text{next}} = \arg\min\ \mathrm{LCB}.
$$

Srinivas, Krause, Kakade and Seeger (2010) proved that with $\beta_t$ growing slowly (logarithmically) in $t$, GP-UCB has **sublinear
cumulative regret**: the average gap to the optimum goes to zero. In practice $\sqrt\beta$ between 1 and 3 is common.

**Thompson sampling** draws one *function* from the posterior (a joint sample, as in lesson 5) and evaluates where that sample is
lowest. Plausible optima are chosen with probability equal to their posterior probability of being optimal. It parallelises naturally:
draw $q$ samples to choose a batch of $q$ points.

**Information-based** acquisitions such as entropy search and max-value entropy search pick the point that most reduces uncertainty about
the location or value of the optimum. They are more expensive to compute and often more sample-efficient.

```python run
import numpy as np
from scipy.stats import norm

forrester = lambda x: (6 * x - 2) ** 2 * np.sin(12 * x - 4)     # a standard 1D test function on [0, 1]
X = np.array([0.0, 0.3, 0.5, 1.0])
y = forrester(X)

def k(a, b, ell=0.15, sf=5.0):
    d = np.abs(a[:, None] - b[None, :]) / ell
    return sf**2 * (1 + np.sqrt(5) * d + 5 * d**2 / 3) * np.exp(-np.sqrt(5) * d)

grid = np.linspace(0, 1, 1001)
Ky = k(X, X) + 1e-6 * np.eye(len(X))
Ks = k(X, grid)
mu = Ks.T @ np.linalg.solve(Ky, y)
sd = np.sqrt(np.maximum(25.0 - np.sum(Ks * np.linalg.solve(Ky, Ks), 0), 1e-12))

best = y.min()
z = (best - mu) / sd
acq = {
    "PI (xi = 0)": norm.cdf(z),
    "PI (xi = 1)": norm.cdf((best - 1.0 - mu) / sd),
    "EI": (best - mu) * norm.cdf(z) + sd * norm.pdf(z),
    "LCB (beta = 4)": -(mu - 2.0 * sd),           # negated so that larger is better for all
}
print("data: x =", X, " f =", y.round(3), "  best so far", best.round(3))
for name, a in acq.items():
    print(f"{name:15s} picks x = {grid[np.argmax(a)]:.3f}")
ts = mu[:, None] + np.linalg.cholesky(k(grid, grid) - Ks.T @ np.linalg.solve(Ky, Ks) + 1e-6 * np.eye(len(grid))) \
     @ np.random.default_rng(0).normal(size=(len(grid), 5))
print("Thompson sampling, 5 draws, picks x =", grid[np.argmin(ts, axis=0)].round(3))
print("true minimiser: x = 0.757, f = -6.021")
```

With only four points the acquisitions disagree. PI with $\xi = 0$ hugs the best point found (0.30); a margin pushes it out to 0.21.
EI goes a little further into the gap between 0 and 0.3, to 0.19. LCB, with its strong optimism, looks instead into the wide, uncertain
gap between 0.5 and 1, at 0.68, and that is where the true minimum (0.757) lies. Thompson sampling's five draws spread between 0.17 and
0.40. Each is a different answer to "how much is information worth?", and none is wrong after four points: EI will reach the gap
between 0.5 and 1 within a few more iterations, once the region near 0.2 has been checked.

## A complete Bayesian optimisation loop

A working BO implementation needs four ingredients beyond the acquisition formula:

1. **Scaling.** Map inputs to the unit cube and standardise outputs (subtract the mean, divide by the standard deviation) at every
   iteration, so that one set of hyperparameter bounds suits every problem.
2. **Hyperparameter refitting.** Refit the GP's length-scales, signal and noise variance by maximum marginal likelihood (lesson 5) after
   each new point, with sensible bounds: with five points, the evidence cannot tell a length-scale of $10^{-3}$ from one of 1, and an absurd
   value wrecks the acquisition.
3. **A kernel that is not too smooth.** Matérn 5/2 with a separate length-scale per input (ARD) is the usual choice; the squared
   exponential is often overconfident (lesson 5).
4. **Maximising the acquisition.** It is cheap but multimodal. In one or two dimensions a dense random candidate set suffices; in more,
   use many random starts plus a gradient-based optimiser such as L-BFGS.

:::example Bayesian optimisation against random search
**Problem.** Minimise the Branin function on $[-5, 10] \times [0, 15]$ (a standard benchmark with three global minima of value 0.398) with
25 evaluations, and compare with random search fairly.

**Plan.** Five random initial points, then 20 BO iterations with a Matérn 5/2 ARD GP, refitted every iteration, and EI maximised over
1,000 random candidates. A single run of either method is luck, so repeat BO 5 times and random search 200 times (it is cheap) and
compare the *median* best value found after each number of evaluations.

**Solution.**

```python run
import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

def branin(X):
    x1, x2 = X[:, 0], X[:, 1]
    b, c, t = 5.1 / (4 * np.pi**2), 5 / np.pi, 1 / (8 * np.pi)
    return (x2 - b * x1**2 + c * x1 - 6) ** 2 + 10 * (1 - t) * np.cos(x1) + 10

lo, hi = np.array([-5.0, 0.0]), np.array([10.0, 15.0])
f = lambda U: branin(lo + U * (hi - lo))                  # optimise on the unit square

def matern52(A, B, ells, sf):
    d = np.sqrt((((A[:, None, :] - B[None, :, :]) / ells) ** 2).sum(-1))
    return sf**2 * (1 + np.sqrt(5) * d + 5 * d**2 / 3) * np.exp(-np.sqrt(5) * d)

def fit_hyper(X, y):
    def nlml(p):
        ells, sf, sn = np.exp(p[:2]), np.exp(p[2]), np.exp(p[3])
        K = matern52(X, X, ells, sf) + (sn**2 + 1e-6) * np.eye(len(X))
        try:
            L = np.linalg.cholesky(K)
        except np.linalg.LinAlgError:
            return 1e10
        v = np.linalg.solve(L, y)
        return 0.5 * v @ v + np.log(np.diag(L)).sum()
    bounds = [(-3, 1), (-3, 1), (-2, 1), (-6, -1)]          # log length-scales, log sf, log noise sd
    return np.exp(minimize(nlml, [-1, -1, 0, -4], method="L-BFGS-B", bounds=bounds).x)

def posterior(X, y, C, p):
    ells, sf, sn = p[:2], p[2], p[3]
    L = np.linalg.cholesky(matern52(X, X, ells, sf) + (sn**2 + 1e-6) * np.eye(len(X)))
    Ks = matern52(X, C, ells, sf)
    alpha = np.linalg.solve(L.T, np.linalg.solve(L, y))
    V = np.linalg.solve(L, Ks)
    return Ks.T @ alpha, np.sqrt(np.maximum(sf**2 - (V**2).sum(0), 1e-12))

def expected_improvement(mu, sd, best):
    z = (best - mu) / sd
    return (best - mu) * norm.cdf(z) + sd * norm.pdf(z)

def bayes_opt(n_init, n_iter, rng):
    X = rng.random((n_init, 2))
    y = f(X)
    for _ in range(n_iter):
        ys = (y - y.mean()) / y.std()                       # standardise outputs
        p = fit_hyper(X, ys)
        C = rng.random((1000, 2))                           # candidate points
        mu, sd = posterior(X, ys, C, p)
        x = C[np.argmax(expected_improvement(mu, sd, ys.min()))]
        X, y = np.vstack([X, x]), np.append(y, f(x[None])[0])
    return X, np.minimum.accumulate(y)

rng = np.random.default_rng(0)
bo_runs = [bayes_opt(5, 20, rng) for _ in range(5)]
bo_best = np.array([b for _, b in bo_runs])
rs_best = np.array([np.minimum.accumulate(f(rng.random((25, 2)))) for _ in range(200)])
print("evaluations   median best (BO)   median best (random)")
for n in (5, 10, 15, 20, 25):
    print(f"{n:11d}   {np.median(bo_best[:, n - 1]):16.3f}   {np.median(rs_best[:, n - 1]):20.3f}")
X_last = lo + bo_runs[0][0][5:] * (hi - lo)
print("last 5 points of one BO run:\n", X_last[-5:].round(2))
```

1. After the 5 random initial points both methods are still random search (the small difference is the luck of 5 runs against 200).
2. By 15 evaluations BO's median best value is below 1, and by 25 it is about 0.44, close to the optimum 0.398; random search is still
   near 1.8 after 25 evaluations, and would need several times as many to catch up.
3. The last points of a BO run cluster around the global minima (at $(-\pi, 12.275)$, $(\pi, 2.275)$ and $(9.42, 2.475)$): having found a
   good basin, EI spends its budget refining it, with occasional exploratory jumps.

**Check.** Comparing medians over repeats, at equal numbers of *evaluations*, is the fair comparison for expensive functions; BO's own
computing time (a few milliseconds per iteration here) is irrelevant when each evaluation costs a day. On a cheap function the
comparison would flip: in the time BO takes to fit a GP, random search could evaluate thousands of points.
:::

## Bayesian optimisation in the real world

**Noise.** With noisy observations, $f^+ = \min_i y_i$ is biased downwards by lucky noise. Use the minimum of the posterior *mean* at the
evaluated points instead, keep a fitted noise variance in the GP, and report the point with the best posterior mean, not the best single
measurement.

**Initial design.** Start with a space-filling design, such as a Latin hypercube or a Sobol sequence (`scipy.stats.qmc` provides both),
of roughly $2d$ to $10d$ points, so the first hyperparameter fit has something to work with.

**Batches.** Laboratories and clusters often run $q$ experiments at once. **Kriging believer**: choose a point, pretend its outcome equals
the posterior mean, condition on that "fantasy" (which shrinks the variance there without moving the mean) and choose the next; repeat $q$
times. **Constant liar** pretends a fixed value instead. Thompson sampling with $q$ independent posterior draws is the simplest batch method.

**Constraints and costs.** Unknown constraints (does the film crack?) get their own classifier GP, and the acquisition is multiplied by
the probability of feasibility. When evaluations differ in cost, maximise EI per unit cost. **Multi-fidelity** BO mixes cheap,
approximate evaluations (a small basis set, a coarse mesh) with expensive accurate ones, modelling their correlation.

**High dimensions.** A GP needs data to cover the space, and in 50 dimensions it never does. Remedies: trust-region methods such as
TuRBO (Eriksson and colleagues, 2019), which run BO inside a box that moves and shrinks around the incumbent; additive or low-dimensional
structure in the kernel; or a learned low-dimensional representation (for molecules, the latent space of a VAE from lesson 7).

| Situation | Sensible choice |
|---|---|
| 1 to 10 continuous inputs, expensive, a few hundred evaluations at most | GP + EI (or LCB), Matérn 5/2 ARD |
| Parallel experiments | batch Thompson sampling or kriging believer |
| Noisy measurements | fitted noise; noisy EI or best posterior mean as the incumbent |
| Cheap function, thousands of evaluations | random search, CMA-ES or gradient methods instead |
| Categorical or structured inputs (molecules, recipes) | tree-based surrogates, or a GP on a learned embedding |

## Active learning: choosing data to learn a function

Sometimes the goal is not the optimum but the whole function: a potential-energy surface to run molecular dynamics on, a phase boundary,
a surrogate model to replace an expensive simulation everywhere. **Active learning** chooses which inputs to label (simulate, measure,
annotate) so that the model learns fastest per label.

**Uncertainty sampling** for regression picks the point of largest predictive variance, $\mathbf x_{\text{next}} = \arg\max\sigma^2(\mathbf x)$.
For a GP there is a remarkable property: the posterior variance $k(\mathbf x, \mathbf x) - \mathbf k_*^\top(K + \sigma_n^2I)^{-1}\mathbf k_*$ *does not
depend on the observed values* $\mathbf y$ (it is the Schur complement of lesson 2). With fixed hyperparameters, the whole sequence of
uncertainty-sampling queries can be planned before any experiment is run: it is a purely geometric space-filling design. Only refitting
the hyperparameters makes the design adapt to the data.

A better target than the variance at one point is the **average** variance over the region you care about. Adding a point $\mathbf x_c$ with
noise $\sigma_n^2$ updates every posterior variance by a rank-one formula,

$$
\sigma^2_{\text{new}}(\mathbf x) = \sigma^2(\mathbf x) - \frac{\mathrm{cov}(\mathbf x, \mathbf x_c)^2}{\sigma^2(\mathbf x_c) + \sigma_n^2},
$$

so the **integrated variance reduction** of each candidate is cheap to compute, and choosing the candidate with the largest one tends to
avoid uncertainty sampling's habit of querying the edges of the domain.

For **classification**, uncertainty sampling queries the points whose predicted class probability is closest to 0.5 (or whose predictive
entropy is highest); **query by committee** trains several models and queries where they disagree most. In materials and chemistry, the
same idea drives on-the-fly training of machine-learned interatomic potentials: run molecular dynamics with the model, and call the
expensive quantum calculation only for configurations where an ensemble of models disagrees.

:::example Learning a binding curve with the fewest calculations
**Problem.** Learn the dimer energy curve of lesson 5 on $r \in [1.5, 4.5]$ angstrom with eight calculations. Compare points chosen by
uncertainty sampling, an evenly spaced grid and uniformly random points, by the root-mean-square error of the GP mean.

**Plan.** Fix the kernel (Matérn 5/2, $\ell = 0.4$, $\sigma_f = 1$) and noise ($\sigma_n = 0.01$). Start uncertainty sampling from the midpoint and
add the maximum-variance point seven times. Average the random strategy over 50 draws.

**Solution.**

```python run
import numpy as np

morse = lambda r: 2.0 * (1 - np.exp(-1.5 * (r - 2.0))) ** 2 - 2.0
grid = np.linspace(1.5, 4.5, 601)

def k(a, b, ell=0.4, sf=1.0):
    d = np.abs(a[:, None] - b[None, :]) / ell
    return sf**2 * (1 + np.sqrt(5) * d + 5 * d**2 / 3) * np.exp(-np.sqrt(5) * d)

def posterior(X, y, noise=0.01):
    Ky = k(X, X) + noise**2 * np.eye(len(X))
    Ks = k(X, grid)
    mean = Ks.T @ np.linalg.solve(Ky, y)
    var = 1.0 - np.sum(Ks * np.linalg.solve(Ky, Ks), axis=0)
    return mean, var

def rmse(X):
    mean, _ = posterior(X, morse(X))
    return np.sqrt(np.mean((mean - morse(grid)) ** 2))

X = np.array([3.0])
for _ in range(7):
    _, var = posterior(X, np.zeros(len(X)))         # the variance does not depend on y!
    X = np.append(X, grid[np.argmax(var)])
print("uncertainty sampling chose:", np.sort(X).round(2))
print(f"RMSE, uncertainty sampling: {rmse(X):.3f} eV")
print(f"RMSE, even grid:            {rmse(np.linspace(1.5, 4.5, 8)):.3f} eV")
rng = np.random.default_rng(0)
print(f"RMSE, random (mean of 50):  {np.mean([rmse(rng.uniform(1.5, 4.5, 8)) for _ in range(50)]):.3f} eV")
```

1. Uncertainty sampling first jumps to the two ends of the interval, then fills the largest gaps, ending close to an even design.
2. Its error is well below that of random points, which leave gaps and clumps, and similar to (here slightly below) the even grid's.
3. Notice the code passes zeros as the targets when choosing points: with fixed hyperparameters the choice does not depend on the
   measured energies at all.

**Check.** None of the strategies looks at the *shape* of the curve, so none puts extra points on the steep repulsive wall, where the error
is largest. Refitting the length-scale as data arrive, or using a non-stationary model (or a physically motivated mean function, such as a
fitted Morse curve), is what makes active learning concentrate where the function is hard.
:::

**Pitfalls of active learning.** Actively chosen data are not a random sample, so averages over them are biased (do not estimate the
population mean from them); and a model that is confidently wrong in some region will never query there, so seed with a space-filling
design and keep an independent random test set to measure real performance.

:::warning Common mistakes
1. **Comparing on wall-clock time for cheap functions.** BO is for expensive evaluations. On a test function that costs microseconds,
   compare by number of evaluations, and say so.
2. **One run per method.** BO runs vary enormously with the initial design. Report medians or quantiles over many seeds.
3. **Unscaled inputs or outputs.** Hyperparameter bounds and initial values that suit one scale are absurd for another; map inputs to
   $[0, 1]^d$ and standardise outputs every iteration.
4. **Letting hyperparameters run wild.** With few points the marginal likelihood is flat; unbounded fits produce tiny length-scales
   (every unseen point is a mystery) or huge ones (everything is known). Use bounds or priors on hyperparameters.
5. **Using the noisy best observation as the incumbent.** With noise, EI then chases measurement luck; use posterior means.
6. **Expecting BO to work in 100 dimensions out of the box.** Use trust regions, structure or a learned embedding, or a different method.
:::

:::quiz Quick check
- q: "At a candidate point the posterior is N(mu, sigma^2) with sigma = 0 and mu greater than the best value so far (minimisation). Its expected improvement is"
  options: ['mu minus the best value', '0', 'sigma', 'Undefined']
  answer: B
  solution: |
    1. With $\sigma = 0$ the value at the point is known exactly to be $\mu$.
    2. Since $\mu$ is worse than the incumbent, the improvement $\max(f^+ - \mu, 0)$ is 0 with certainty: **B**.
    3. A has the wrong sign and ignores the max; C confuses EI with uncertainty; D: EI's limit as $\sigma \to 0$ is $\max(f^+ - \mu, 0)$, here 0.
- q: "Why is probability of improvement with xi = 0 often too greedy?"
  options: ['It ignores the posterior mean', 'It never samples near the incumbent', 'It requires gradients of the objective', 'It ignores how large the improvement would be, so it favours tiny, nearly certain gains next to the incumbent']
  answer: D
  solution: |
    1. PI counts only whether $f < f^+$, not by how much.
    2. Points right next to the incumbent beat it by a hair with probability near 1/2 or more, so PI keeps sampling there: **D**.
    3. B is the opposite of the truth; C and A are false: PI uses only $\mu$ and $\sigma$.
- q: "Which statements about GP-based uncertainty sampling for regression are true? Select all that apply."
  type: multi
  options: ['With fixed hyperparameters, the chosen points do not depend on the observed outputs', 'It always places more points where the function is steep', 'Refitting the hyperparameters lets the design adapt to the data', 'It tends to query points near the boundary of the domain early']
  answer: [A, C, D]
  solution: |
    1. A is true: the GP posterior variance does not involve $\mathbf y$.
    2. B is false: for the same reason, a stationary kernel with fixed hyperparameters cannot know where the function is steep.
    3. C is true: fitted length-scales and noise depend on $\mathbf y$, so they change the variances and hence the design.
    4. D is true: the edges are far from interior data and have only one side of neighbours, so their variance is high.
- q: "A lab can run 4 experiments in parallel per round. Which is a sound way to choose the batch with a GP?"
  options: ['Choose 4 points uniformly at random every round', 'Take the 4 grid points with the highest EI, even if adjacent', 'Draw 4 independent posterior function samples and take each one''s minimiser (Thompson sampling)', 'Run EI once and repeat its point 4 times']
  answer: C
  solution: |
    1. Independent Thompson samples spread naturally over plausible optima: **C**. (Kriging believer is another sound option.)
    2. B usually picks 4 nearly identical neighbouring points, wasting 3 experiments.
    3. A ignores the model entirely. D repeats one experiment, which only helps if noise dominates.
:::

## Exercises

:::exercise [easy] Expected improvement
Write `expected_improvement(mu, sd, best, xi=0.0)` for minimisation, vectorised over arrays `mu` and `sd`, returning 0 where `sd` is 0
and $\mu \ge \text{best} - \xi$.

```python starter
import numpy as np
from scipy.stats import norm

def expected_improvement(mu, sd, best, xi=0.0):
    pass
```

```python tests
import numpy as np
mu, sd = np.array([0.0, 1.0, -1.0, 2.0]), np.array([1.0, 0.5, 0.2, 0.0])
ei = expected_improvement(mu, sd, best=0.5)
rng = np.random.default_rng(0)
mc = [np.mean(np.maximum(0.5 - (m + s * rng.normal(size=400_000)), 0)) for m, s in zip(mu, sd)]
assert np.allclose(ei, mc, atol=5e-3), (ei, mc)
assert ei[3] == 0.0, "no uncertainty and no improvement"
assert abs(expected_improvement(np.array([0.0]), np.array([0.0]), 0.5)[0] - 0.5) < 1e-12, "certain improvement of 0.5"
assert np.all(expected_improvement(mu, sd, 0.5, xi=0.3) <= ei + 1e-15)
```

:::solution
```python
import numpy as np
from scipy.stats import norm

def expected_improvement(mu, sd, best, xi=0.0):
    mu, sd = np.asarray(mu, float), np.asarray(sd, float)
    imp = best - xi - mu
    out = np.maximum(imp, 0.0)                     # the sd -> 0 limit
    pos = sd > 0
    z = imp[pos] / sd[pos]
    out[pos] = imp[pos] * norm.cdf(z) + sd[pos] * norm.pdf(z)
    return out
```
The closed form is $(f^+ - \xi - \mu)\Phi(z) + \sigma\varphi(z)$. Where $\sigma = 0$ the formula would divide by zero; its limit is the certain
improvement $\max(f^+ - \xi - \mu, 0)$. The Monte Carlo test checks the derivation directly. A positive margin $\xi$ can only lower EI,
which makes it more exploratory in relative terms.
:::
:::

:::exercise [easy] PI and LCB
Write `pi_and_lcb(mu, sd, best, beta)` returning a tuple `(pi, lcb)` of arrays: the probability of improvement (with $\xi = 0$) and
the lower confidence bound $\mu - \sqrt\beta\,\sigma$. Assume `sd > 0`.

```python starter
import numpy as np
from scipy.stats import norm

def pi_and_lcb(mu, sd, best, beta):
    pass
```

```python tests
import numpy as np
mu, sd = np.array([0.0, 1.0, 2.0]), np.array([1.0, 2.0, 0.5])
pi, lcb = pi_and_lcb(mu, sd, best=0.0, beta=4.0)
assert np.allclose(pi, [0.5, 0.30853754, 0.0000316712]), pi
assert np.allclose(lcb, [-2.0, -3.0, 1.0])
assert np.argmin(lcb) == 1 and np.argmax(pi) == 0, "the two acquisitions can disagree"
```

:::solution
```python
import numpy as np
from scipy.stats import norm

def pi_and_lcb(mu, sd, best, beta):
    mu, sd = np.asarray(mu, float), np.asarray(sd, float)
    return norm.cdf((best - mu) / sd), mu - np.sqrt(beta) * sd
```
The test shows the disagreement: PI prefers the first point (an even chance of improving), while LCB prefers the second, whose large
uncertainty makes its optimistic value $1 - 2 \times 2 = -3$ the lowest. LCB values *how good things could plausibly be*; PI values *how
likely any improvement is*.
:::
:::

:::exercise [medium] The next uncertainty-sampling point
Write `max_variance_point(X, grid, kernel, noise)` returning the element of `grid` with the largest GP posterior variance given inputs
`X` (the outputs are not needed). `kernel(a, b)` returns a matrix; `noise` is $\sigma_n$.

```python starter
import numpy as np

def max_variance_point(X, grid, kernel, noise):
    pass
```

```python tests
import numpy as np
k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / 0.3**2)
grid = np.linspace(0, 1, 101)
assert max_variance_point(np.array([0.0, 1.0]), grid, k, 0.01) == 0.5, "the middle of the gap"
x = max_variance_point(np.array([0.2, 0.3, 0.4]), grid, k, 0.01)
assert x == 1.0, x
x = max_variance_point(np.array([0.0, 0.5, 1.0]), grid, k, 0.01)
assert x in (0.25, 0.75), x
```

:::solution
```python
import numpy as np

def max_variance_point(X, grid, kernel, noise):
    Ky = kernel(X, X) + noise**2 * np.eye(len(X))
    Ks = kernel(X, grid)
    var = np.diag(kernel(grid, grid)) - np.sum(Ks * np.linalg.solve(Ky, Ks), axis=0)
    return grid[np.argmax(var)]
```
Only the inputs enter. With data at both ends the largest variance is midway; with data clustered at the left, it is at the far right
edge, which is why pure uncertainty sampling visits boundaries early.
:::
:::

:::exercise [medium] A kriging-believer batch
Write `kriging_believer(X, y, grid, kernel, noise, q)` that selects `q` points from `grid` one at a time: each time, compute EI
(minimisation, incumbent `min(y)` of the *real* observations) from the GP posterior, pick its maximiser, then append that point to
the data with the posterior mean as its "fantasy" value. Return the list of chosen points.

```python starter
import numpy as np
from scipy.stats import norm

def kriging_believer(X, y, grid, kernel, noise, q):
    pass
```

```python tests
import numpy as np
k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / 0.1**2)
grid = np.linspace(0, 1, 201)
X = np.array([0.1, 0.4, 0.6, 0.9]); y = np.array([1.0, -0.5, 0.2, 0.8])
pts = kriging_believer(X, y, grid, k, 0.01, 3)
assert len(pts) == 3 and len(set(np.round(pts, 6))) == 3, "the fantasies push later picks elsewhere"
assert all(0 <= p <= 1 for p in pts)
mu_first = pts[0]
Ky = k(X, X) + 1e-4 * np.eye(4); Ks = k(X, grid)
from scipy.stats import norm
m = Ks.T @ np.linalg.solve(Ky, y); s = np.sqrt(np.maximum(1 - np.sum(Ks * np.linalg.solve(Ky, Ks), 0), 1e-12))
z = (y.min() - m) / s
assert mu_first == grid[np.argmax((y.min() - m) * norm.cdf(z) + s * norm.pdf(z))], "the first pick is plain EI"
assert min(abs(p - q) for i, p in enumerate(pts) for q in pts[i + 1:]) > 0.02
```

:::hint
Keep copies `Xf, yf` of the data. In each round compute the posterior mean and standard deviation on the grid from `Xf, yf`, pick
`x = grid[argmax EI]`, and append `x` to `Xf` and its posterior mean to `yf`. Conditioning on the fantasy leaves the mean unchanged but
shrinks the variance near `x`, so EI there collapses.
:::

:::solution
```python
import numpy as np
from scipy.stats import norm

def kriging_believer(X, y, grid, kernel, noise, q):
    Xf, yf = np.array(X, float), np.array(y, float)
    best = np.min(y)
    chosen = []
    for _ in range(q):
        Ky = kernel(Xf, Xf) + noise**2 * np.eye(len(Xf))
        Ks = kernel(Xf, grid)
        mu = Ks.T @ np.linalg.solve(Ky, yf)
        var = np.diag(kernel(grid, grid)) - np.sum(Ks * np.linalg.solve(Ky, Ks), axis=0)
        sd = np.sqrt(np.maximum(var, 1e-12))
        z = (best - mu) / sd
        ei = (best - mu) * norm.cdf(z) + sd * norm.pdf(z)
        i = int(np.argmax(ei))
        chosen.append(grid[i])
        Xf, yf = np.append(Xf, grid[i]), np.append(yf, mu[i])
    return chosen
```
The fantasy value equals the posterior mean, so it never changes the mean anywhere; it only removes the uncertainty around the chosen point,
which is exactly the information the pending experiment will provide. The next EI maximiser therefore moves to another promising region
instead of choosing the same point again.
:::
:::

:::exercise [hard] A Bayesian optimisation loop in one dimension
Write `bo_1d(f, n_init, n_iter, seed)` minimising `f` on $[0, 1]$: start from `n_init` uniform random points, then for `n_iter` iterations
fit nothing (use a fixed Matérn 5/2 kernel with $\ell = 0.1$ on standardised outputs, $\sigma_f = 1$, noise $10^{-3}$), maximise EI over a grid of
1,001 points and evaluate `f` there. Return `(X, y)` of all evaluations.

```python starter
import numpy as np
from scipy.stats import norm

def bo_1d(f, n_init=3, n_iter=12, seed=0):
    pass
```

```python tests
import numpy as np
forrester = lambda x: (6 * x - 2) ** 2 * np.sin(12 * x - 4)
wins = 0
for seed in range(5):
    X, y = bo_1d(forrester, 3, 12, seed)
    assert len(X) == len(y) == 15
    assert np.allclose(y, forrester(X))
    wins += y.min() < -5.9
assert wins >= 4, "BO should find the global minimum (about -6.02 at x = 0.757) in most runs"
rng = np.random.default_rng(0)
rand_wins = sum(forrester(rng.random(15)).min() < -5.9 for _ in range(200))
assert rand_wins / 200 < 0.4, "random search with 15 points usually does not"
```

:::hint
Standardise inside the loop: `ys = (y - y.mean()) / y.std()`, and use `ys.min()` as the incumbent. Avoid re-evaluating a point already in
`X`: EI is near zero there anyway because the variance vanishes.
:::

:::solution
```python
import numpy as np
from scipy.stats import norm

def bo_1d(f, n_init=3, n_iter=12, seed=0):
    rng = np.random.default_rng(seed)
    grid = np.linspace(0, 1, 1001)
    def k(a, b, ell=0.1):
        d = np.abs(a[:, None] - b[None, :]) / ell
        return (1 + np.sqrt(5) * d + 5 * d**2 / 3) * np.exp(-np.sqrt(5) * d)
    X = rng.random(n_init)
    y = f(X)
    for _ in range(n_iter):
        ys = (y - y.mean()) / y.std()
        Ky = k(X, X) + 1e-6 * np.eye(len(X))
        Ks = k(X, grid)
        mu = Ks.T @ np.linalg.solve(Ky, ys)
        sd = np.sqrt(np.maximum(1 - np.sum(Ks * np.linalg.solve(Ky, Ks), 0), 1e-12))
        z = (ys.min() - mu) / sd
        ei = (ys.min() - mu) * norm.cdf(z) + sd * norm.pdf(z)
        x = grid[np.argmax(ei)]
        X, y = np.append(X, x), np.append(y, f(x))
    return X, y
```
The Forrester function has a local minimum near $x = 0.14$ and the global one near $x = 0.757$, in a narrow valley that random points rarely
hit. EI explores the large gaps first, finds the deep valley and then refines it. Standardising the outputs makes a fixed signal variance of 1
reasonable whatever the scale of $f$.
:::
:::

:::exercise [hard] Integrated variance reduction
Write `ivr_choice(X, candidates, grid, kernel, noise)` returning the candidate whose addition (as a new noisy observation) most reduces the
*average* posterior variance over `grid`, using the rank-one update
$\sigma^2_{\text{new}}(x) = \sigma^2(x) - \mathrm{cov}(x, x_c)^2/(\sigma^2(x_c) + \sigma_n^2)$, where $\mathrm{cov}$ is the current *posterior*
covariance.

```python starter
import numpy as np

def ivr_choice(X, candidates, grid, kernel, noise):
    pass
```

```python tests
import numpy as np
k = lambda a, b: np.exp(-0.5 * (a[:, None] - b[None, :]) ** 2 / 0.15**2)
grid = np.linspace(0, 1, 201)
cands = np.linspace(0, 1, 41)
X = np.array([0.3, 0.35, 0.4])
def avg_var_after(xc):
    Xn = np.append(X, xc); Ky = k(Xn, Xn) + 1e-4 * np.eye(len(Xn)); Ks = k(Xn, grid)
    return np.mean(1 - np.sum(Ks * np.linalg.solve(Ky, Ks), 0))
brute = cands[np.argmin([avg_var_after(c) for c in cands])]
choice = ivr_choice(X, cands, grid, k, 0.01)
assert abs(choice - brute) < 1e-12, (choice, brute)
assert 0.05 < choice < 0.95, "integrated variance avoids the very edge"
```

:::hint
Compute the posterior covariance between every grid point and every candidate, $C = k(G, C) - k(G, X)K_y^{-1}k(X, C)$, and the candidates'
posterior variances $v_c$. The average reduction for candidate $c$ is the mean over the grid of $C_{:,c}^2/(v_c + \sigma_n^2)$.
:::

:::solution
```python
import numpy as np

def ivr_choice(X, candidates, grid, kernel, noise):
    Ky = kernel(X, X) + noise**2 * np.eye(len(X))
    KgX, KcX = kernel(grid, X), kernel(candidates, X)
    cov_gc = kernel(grid, candidates) - KgX @ np.linalg.solve(Ky, KcX.T)
    var_c = np.diag(kernel(candidates, candidates)) - np.sum(KcX.T * np.linalg.solve(Ky, KcX.T), axis=0)
    reduction = np.mean(cov_gc**2, axis=0) / (var_c + noise**2)
    return candidates[np.argmax(reduction)]
```
The rank-one formula is Gaussian conditioning on one more observation (lesson 2), so it matches the brute-force recomputation exactly. A
candidate at the very edge has high variance itself but covaries with only half as much of the domain as an interior point, so the integrated
criterion prefers points that inform a wide neighbourhood.
:::
:::

:::summary
- **Bayesian optimisation** minimises expensive black-box functions by alternating a GP surrogate fit with maximisation of a cheap **acquisition function**; the evaluation budget, not computing time, is what it saves.
- **PI** asks how likely an improvement is (too greedy without a margin); **EI** $= (f^+ - \mu)\Phi(z) + \sigma\varphi(z)$ averages the improvement; **LCB** $\mu - \sqrt\beta\,\sigma$ is optimism with regret guarantees; **Thompson sampling** picks the minimiser of a posterior draw.
- Practical BO scales inputs and outputs, refits bounded hyperparameters each step, uses Matérn 5/2 ARD kernels, a space-filling initial design, and medians over repeated runs for fair comparison.
- Noise, batches (kriging believer, Thompson), constraints, costs, multiple fidelities and high dimensions (trust regions, embeddings) each have standard extensions.
- **Active learning** chooses data to learn a whole function: uncertainty sampling, integrated variance reduction, query by committee. A GP's posterior variance does not depend on $\mathbf y$, so with fixed hyperparameters the design is purely geometric.
:::
