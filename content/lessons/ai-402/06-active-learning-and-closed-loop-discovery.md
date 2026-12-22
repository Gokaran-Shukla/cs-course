---
title: "Active learning and closed-loop discovery"
minutes: 130
objectives:
  - "Formulate a discovery campaign as a sequential decision loop and choose an acquisition function for its goal: learning, optimising or finding everything above a threshold"
  - "Run pool-based active-learning and discovery loops and compare strategies fairly with repeated runs and discovery metrics"
  - "Select diverse batches for parallel experiments, and handle several objectives with Pareto fronts and hypervolume"
  - "Build an on-the-fly learning loop that trains an interatomic potential during molecular dynamics using committee uncertainty"
---

You have a list of 1,500 candidate compositions for a new photocatalyst, a robot that can synthesise and test eight of them a day, and a
month. Testing them all would take six months; testing a random 40 would probably miss the best one. The alternative is to let a model
decide: test a few, fit a surrogate, ask it which candidate is most worth testing next, test that, update, and repeat. Run this loop
automatically, with the robot doing the experiments and the software choosing them, and you have a **self-driving laboratory**. The same loop
picks which DFT calculations to run when training an interatomic potential, which simulations to run when mapping a phase diagram, and
which molecules to make in a drug campaign. This lesson is about designing that loop well: what to ask the model for, how to choose
experiments in batches and with several goals, how to train a potential on the fly, and how to tell whether the loop is actually helping.

## The loop and its goal

Every closed loop has the same four steps:

1. **Model.** Fit a surrogate with uncertainty (lesson 5) to all data so far.
2. **Acquire.** Score candidates with an **acquisition function** $a(\mathbf x)$ built from the surrogate's mean and uncertainty, and pick the
   best (or a batch).
3. **Experiment.** Measure or compute the chosen candidates: the expensive step.
4. **Update.** Add the results and repeat until the budget runs out or a stopping rule fires.

The candidates may come from a finite **pool** (a list of compositions or a database of molecules: **pool-based** active learning), from a
continuous space (any temperature and pressure: **query synthesis**, as in Bayesian optimisation), or from a **stream** you must accept or
reject as it arrives (configurations visited by a molecular-dynamics run). The acquisition function must match the *goal*, and scientific
campaigns have three different goals:

| Goal | Question | Typical acquisition | Measure of success |
|---|---|---|---|
| **Learn** the function | where is the model most wrong? | uncertainty sampling $\sigma(\mathbf x)$, query by committee, integrated variance reduction | test error over the whole space |
| **Optimise** | where is the best candidate? | expected improvement (EI), upper confidence bound (UCB), Thompson sampling | best value found; regret |
| **Find all above a threshold** $t$ | which candidates are good enough? | probability of exceeding $t$, the "straddle" $1.96\sigma - \lvert\mu - t\rvert$ | fraction of good candidates found (recall) |

The optimisation acquisitions were derived in ai-400 lesson 6. For maximisation with incumbent $f^\star$ (the best value so far) and a Gaussian
predictive distribution, with $z = (\mu - f^\star)/\sigma$,

$$
\mathrm{EI}(\mathbf x) = (\mu - f^\star)\,\Phi(z) + \sigma\,\varphi(z), \qquad \mathrm{UCB}(\mathbf x) = \mu + \beta\,\sigma ,
$$

where $\Phi$ and $\varphi$ are the standard normal CDF and density. Both reward a high mean (**exploitation**) and a high uncertainty
(**exploration**). **Query by committee** uses the disagreement of an ensemble directly, the natural choice when the surrogate is an
ensemble of neural networks or potentials. **Thompson sampling** draws one plausible function from the surrogate's posterior (or picks one
ensemble member at random) and takes its maximiser.

:::example Searching a materials pool: does the acquisition function matter?
**Problem.** A pool holds 1,500 candidates described by 3 normalised descriptors. Their hidden figure of merit has a broad hill of height 0.6
and, elsewhere, a narrower peak of height about 0.9: a common situation, in which an obvious family of decent materials hides a better but
less obvious one. Starting from 8 random measurements, run 40 acquisitions with five strategies (random, greedy on the mean, pure uncertainty,
UCB with $\beta = 1$, EI), using a Gaussian-process surrogate. Repeat each campaign 10 times with different starting sets.

**Plan.** Record the best value found after 10, 20 and 40 acquisitions, the fraction of campaigns that found the global best candidate, and
the number of the top 15 candidates (the top 1%) that each campaign measured. Fixed GP hyperparameters keep the example fast; in practice you
would refit them as data arrive.

**Solution.**

```python run
import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(0)
n_pool = 1500
X = rng.uniform(size=(n_pool, 3))
def figure_of_merit(X):
    hill = 0.6 * np.exp(-((X - [0.30, 0.35, 0.40]) ** 2).sum(1) / (2 * 0.25**2))
    peak = 1.0 * np.exp(-((X - [0.82, 0.78, 0.75]) ** 2).sum(1) / (2 * 0.15**2))
    return hill + peak
y = figure_of_merit(X)
top = set(np.argsort(y)[-15:])
print(f"best in pool {y.max():.3f}; the top 1% are above {np.sort(y)[-15]:.3f}")

def gp(Xl, yl, Xs, ell=0.15, sf=0.5, sn=1e-3):
    k = lambda A, B: sf**2 * np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ell**2)
    m = yl.mean(); L = np.linalg.cholesky(k(Xl, Xl) + sn**2 * np.eye(len(Xl)))
    a = np.linalg.solve(L.T, np.linalg.solve(L, yl - m)); Ks = k(Xs, Xl); v = np.linalg.solve(L, Ks.T)
    return Ks @ a + m, np.sqrt(np.maximum(sf**2 - (v**2).sum(0), 1e-12))

def campaign(strategy, seed, n_init=8, budget=40):
    r = np.random.default_rng(seed)
    labelled = list(r.choice(n_pool, n_init, replace=False))
    best = []
    for _ in range(budget):
        cand = np.setdiff1d(np.arange(n_pool), labelled)
        if strategy == "random":
            nxt = r.choice(cand)
        else:
            mu, sd = gp(X[labelled], y[labelled], X[cand])
            f_best = y[labelled].max()
            z = (mu - f_best) / sd
            score = {"greedy": mu, "uncertainty": sd, "UCB": mu + 1.0 * sd,
                     "EI": (mu - f_best) * norm.cdf(z) + sd * norm.pdf(z)}[strategy]
            nxt = cand[np.argmax(score)]
        labelled.append(nxt); best.append(y[labelled].max())
    return np.array(best), len(top & set(labelled))

print("strategy      best after 10 / 20 / 40   found global best   top-1% found")
for s in ["random", "greedy", "uncertainty", "UCB", "EI"]:
    runs = [campaign(s, seed) for seed in range(10)]
    B = np.array([b for b, _ in runs])
    print(f"{s:12s}  {B[:, 9].mean():.3f} / {B[:, 19].mean():.3f} / {B[:, 39].mean():.3f}"
          f"        {np.mean(B[:, -1] >= y.max() - 1e-12):.0%}              {np.mean([f for _, f in runs]):.1f}")
```

1. **Greedy** climbs the broad hill fast and then stays there: it never finds the peak unless a starting point happened to land near it.
2. **Uncertainty sampling** explores evenly and is the worst optimiser: it is built to learn the function everywhere, not to find its top.
3. **UCB and EI** also start on the hill, but their exploration term eventually sends them towards the unexplored corner, where they find the
   peak in most campaigns by 40 acquisitions.
4. **Random** search finds good candidates only by luck.

**Check.** The ranking depends on the landscape and the budget: with a single smooth hill greedy would win, and with a needle-thin peak nothing
would find it. That is why the comparison uses repeated campaigns and several metrics, and why a careful study reports results on benchmark
problems whose difficulty is known. The headline lesson holds widely: matching the acquisition to the goal matters more than the surrogate's
last digit of accuracy.
:::

## Batches, cost and stopping

Real laboratories and computing clusters work in **batches**: eight samples fit in the furnace, a hundred DFT jobs fit in the queue. Picking
the top $q$ candidates by EI usually gives $q$ near-identical points around the same maximum, wasting most of the batch. Good batch
strategies add **diversity**:

* **Kriging believer** (and its cousin the **constant liar**): pick the best candidate, pretend its outcome is the model's mean prediction
  (or a fixed "lie"), update the surrogate, which collapses the uncertainty near that point, and pick again.
* **Local penalisation**: down-weight the acquisition near points already chosen.
* **Thompson batches**: draw $q$ independent posterior samples and take each one's maximiser; randomness spreads them out.
* **Determinantal or max-min diversity**: choose candidates that are good *and* far from each other in descriptor space.

With a GP the kriging believer is cheap, because "updating with the mean" leaves the posterior mean unchanged and only shrinks the variance.

```python run
import numpy as np
from scipy.stats import norm

rng = np.random.default_rng(1)
X = rng.uniform(size=(800, 2))
f = lambda X: np.sin(6 * X[:, 0]) * np.cos(5 * X[:, 1]) + X[:, 0]
lab = list(rng.choice(800, 10, replace=False))
y = f(X)

def gp(Xl, yl, Xs, ell=0.2, sf=1.0, sn=1e-3):
    k = lambda A, B: sf**2 * np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ell**2)
    m = yl.mean(); L = np.linalg.cholesky(k(Xl, Xl) + sn**2 * np.eye(len(Xl)))
    a = np.linalg.solve(L.T, np.linalg.solve(L, yl - m)); Ks = k(Xs, Xl); v = np.linalg.solve(L, Ks.T)
    return Ks @ a + m, np.sqrt(np.maximum(sf**2 - (v**2).sum(0), 1e-12))

def ei(mu, sd, best):
    z = (mu - best) / sd
    return (mu - best) * norm.cdf(z) + sd * norm.pdf(z)

def top_q(lab, q):
    cand = np.setdiff1d(np.arange(800), lab)
    mu, sd = gp(X[lab], y[lab], X[cand])
    return list(cand[np.argsort(ei(mu, sd, y[lab].max()))[-q:]])

def kriging_believer(lab, q):
    lab_fake, y_fake, batch = list(lab), dict(zip(lab, y[lab])), []
    for _ in range(q):
        cand = np.setdiff1d(np.arange(800), lab_fake)
        Xl = X[lab_fake]; yl = np.array([y_fake[i] for i in lab_fake])
        mu, sd = gp(Xl, yl, X[cand])
        j = cand[np.argmax(ei(mu, sd, yl.max()))]
        batch.append(j); lab_fake.append(j)
        y_fake[j] = gp(Xl, yl, X[[j]])[0][0]           # "believe" the model's own prediction
    return batch

def min_pairwise(idx):
    P = X[idx]; d = np.linalg.norm(P[:, None] - P[None], axis=-1) + 9 * np.eye(len(idx))
    return d.min()

for name, chooser in [("top-8 by EI", top_q), ("kriging believer", kriging_believer)]:
    b = chooser(lab, 8)
    print(f"{name:17s}: smallest distance between batch members {min_pairwise(b):.3f}, "
          f"best value in batch {y[b].max():.3f} (best so far {y[lab].max():.3f})")
```

The top-8 batch crowds into one small region (it may even contain a slightly better point, since every neighbour of a good candidate is good)
but it will teach the model about one region only; the kriging believer starts from the same best candidate and spreads the rest of the
batch over several promising regions.

Two further practicalities shape real campaigns.

**Cost.** Experiments rarely cost the same: a high-temperature synthesis takes longer, a large DFT cell costs more. Dividing the acquisition by
the predicted cost (EI per unit cost) is a simple fix; **multi-fidelity** acquisitions decide *which* simulation to run (cheap and rough or
expensive and accurate) as well as where.

**Stopping.** Stop when the budget is spent, when the maximum EI falls below a small fraction of the range of the property (little left to gain),
when the best value has not improved for many rounds, or, for learning goals, when the model's error on a held-out set or its average
uncertainty stops decreasing. Decide the rule *before* the campaign, so that the decision to stop is not itself tuned to the results.

## Several objectives: Pareto fronts

Materials are rarely judged on one number. A thermoelectric needs a high figure of merit *and* earth-abundant elements; a battery cathode
needs capacity *and* stability *and* low cost. With several objectives $f_1, \dots, f_m$ to maximise, a candidate $\mathbf a$ **dominates** $\mathbf b$ if
it is at least as good in every objective and strictly better in one. The candidates that no other candidate dominates form the **Pareto
front**: the set of best possible trade-offs. Discovery then aims to find the front, not a single point.

The quality of an approximate front is measured by its **hypervolume**: the area (or volume) of objective space that it dominates, bounded
by a **reference point** worse than every candidate of interest. Adding a point that pushes the front outwards increases the hypervolume, so
**expected hypervolume improvement** (EHVI) is the multi-objective analogue of EI. A simpler alternative is random **scalarisation**:
in each round, maximise a weighted combination of the objectives with freshly drawn weights (the ParEGO method).

```python run
import numpy as np

rng = np.random.default_rng(2)
Y = rng.uniform(size=(30, 2))
Y[:, 1] = 1 - Y[:, 0] ** 1.5 + 0.25 * rng.uniform(size=30)       # a trade-off between two objectives

def pareto_mask(Y):
    """True for rows not dominated by any other row (maximising every column)."""
    n = len(Y)
    mask = np.ones(n, bool)
    for i in range(n):
        dominated_by = np.all(Y >= Y[i], axis=1) & np.any(Y > Y[i], axis=1)
        mask[i] = not dominated_by.any()
    return mask

def hypervolume_2d(front, ref):
    """Area dominated by a 2D front (maximisation) above the reference point."""
    P = front[np.argsort(-front[:, 0])]               # sort by the first objective, best first
    area, y_prev = 0.0, ref[1]
    for x, yv in P:
        if yv > y_prev:
            area += (x - ref[0]) * (yv - y_prev)
            y_prev = yv
    return area

mask = pareto_mask(Y)
front = Y[mask]
print(f"{mask.sum()} of {len(Y)} candidates are Pareto-optimal:")
print(front[np.argsort(front[:, 0])].round(3))
ref = np.array([0.0, 0.0])
print(f"hypervolume of the front: {hypervolume_2d(front, ref):.4f}")
new = np.array([[0.6, 0.95]])
print(f"after adding a candidate at (0.6, 0.95): {hypervolume_2d(np.vstack([front, new]), ref):.4f}")
```

## Training a potential on the fly

Lesson 4 ended with a warning: a potential trained near equilibrium is wrong in the compressed, stretched or hot configurations that a
simulation may wander into, and a committee of potentials detects this by disagreeing. **On-the-fly learning** closes that loop inside the
simulation itself:

1. Train a committee on a small initial dataset.
2. Run molecular dynamics with the committee's mean forces.
3. At every step, compute the committee's disagreement (for example the largest standard deviation of any force component).
4. If it exceeds a threshold, stop, compute the configuration with the reference method (DFT), add it to the training set, refit, and
   continue.

This is stream-based active learning: configurations arrive one at a time and the loop decides which deserve an expensive label. Codes such as
FLARE (with Gaussian-process uncertainty) and the on-the-fly mode of VASP, and the DP-GEN workflow for DeePMD-kit (with committees), apply
exactly this idea at scale. The threshold sets the trade-off: too low and almost every step calls DFT; too high and the trajectory may be
ruined before the model notices.

:::example On-the-fly learning for the model metal
**Problem.** Take the copper-like Gupta chain and the many-body linear potential of lesson 4. Train a five-member bootstrap committee on only
ten configurations rattled by 0.03 Å around the equilibrium spacing, then run 3,000 steps of molecular dynamics at 1,500 K, far hotter than the
training data. Compare a run that never learns with an on-the-fly run that calls the reference whenever the committee's force spread exceeds
0.05 eV/Å.

**Plan.** The block repeats the potential code from lesson 4 so that it runs on its own. Every 50 steps, compare the model's forces with the
reference forces to measure the true error along each trajectory.

**Solution.**

```python run
import numpy as np

A_, XI, P_, Q_, R0, RC = 0.0855, 1.224, 10.96, 2.278, 2.556, 6.0
fcut = lambda r: np.where(r < RC, 0.5 * (np.cos(np.pi * r / RC) + 1), 0.0)
dfcut = lambda r: np.where(r < RC, -0.5 * np.pi / RC * np.sin(np.pi * r / RC), 0.0)
def separations(x, L, nimg=3):
    s = np.arange(-nimg, nimg + 1)
    d = x[None, :, None] - x[:, None, None] + s * L
    r = np.abs(d); r[np.arange(len(x)), np.arange(len(x)), nimg] = np.inf
    return d, np.where(np.isfinite(r), r, 2 * RC)
def reference(x, L):                                      # the expensive "DFT" call
    d, r = separations(x, L)
    phi = A_ * np.exp(-P_ * (r / R0 - 1)); g = np.exp(-2 * Q_ * (r / R0 - 1))
    dphi = phi * (-P_ / R0 * fcut(r) + dfcut(r)); dg = g * (-2 * Q_ / R0 * fcut(r) + dfcut(r))
    rho = (g * fcut(r)).sum((1, 2))
    t = (0.5 * dphi - 0.5 * XI / np.sqrt(rho)[:, None, None] * dg) * np.sign(d)
    return 0.5 * (phi * fcut(r)).sum() - XI * np.sqrt(rho).sum(), -(t.sum((0, 2)) - t.sum((1, 2)))
MU, ETA = np.linspace(1.5, 5.5, 16), 2.0
IU = np.triu_indices(len(MU))
def features(x, L):
    d, r = separations(x, L)
    e = np.exp(-ETA * (r[..., None] - MU) ** 2)
    G = (e * fcut(r)[..., None]).sum((1, 2))
    db = e * (-2 * ETA * (r[..., None] - MU) * fcut(r)[..., None] + dfcut(r)[..., None]) * np.sign(d)[..., None]
    n = len(x)
    J = np.transpose(db.sum(2), (0, 2, 1)).copy(); J[np.arange(n), :, np.arange(n)] -= db.sum((1, 2))
    dQ = J[:, :, None, :] * G[:, None, :, None] + G[:, :, None, None] * J[:, None, :, :]
    phi = np.concatenate([G.sum(0), (G[:, :, None] * G[:, None, :]).sum(0)[IU], [n]])
    return phi, -np.concatenate([J.sum(0), dQ.sum(0)[IU], np.zeros((1, n))]).T

def fit_committee(data, rng, M=5, wF=0.1, lam=1e-8):
    blocks = []
    for x, L, E, F in data:
        phi, ff = features(x, L)
        blocks.append((np.vstack([phi / len(x), wF * ff]), np.concatenate([[E / len(x)], wF * F])))
    p = blocks[0][0].shape[1]
    C = []
    for _ in range(M):                                  # bootstrap over configurations
        idx = rng.integers(0, len(blocks), len(blocks))
        A = np.vstack([blocks[i][0] for i in idx] + [np.sqrt(lam) * np.eye(p)])
        b = np.concatenate([blocks[i][1] for i in idx] + [np.zeros(p)])
        C.append(np.linalg.lstsq(A, b, rcond=None)[0])
    return np.array(C)

N, a0, M_ = 8, 2.06, 63.546
L = N * a0
rng = np.random.default_rng(0)
initial = []
for _ in range(10):
    x = np.arange(N) * a0 + 0.03 * rng.normal(size=N)
    initial.append((x, L) + reference(x, L))

def md(data, T, steps, threshold, learn, seed=1):
    r = np.random.default_rng(seed)
    data = list(data); C = fit_committee(data, r)
    x = np.arange(N) * a0
    v = r.normal(size=N) * np.sqrt(8.617e-5 * T / M_); v -= v.mean()
    dt = 1.0 / 10.18                                    # 1 fs
    def model(x):
        phi, ff = features(x, L)
        Fs = ff @ C.T                                   # forces from every committee member
        return Fs.mean(1), Fs.std(1).max()
    F, spread = model(x)
    calls, errors = 0, []
    for step in range(steps):
        v += 0.5 * dt * F / M_; x = x + dt * v
        F, spread = model(x)
        if learn and spread > threshold:                # uncertain: ask the oracle, learn, carry on
            data.append((x.copy(), L) + reference(x, L)); calls += 1
            C = fit_committee(data, r); F, spread = model(x)
        v += 0.5 * dt * F / M_
        if step % 50 == 0:
            errors.append(np.abs(F - reference(x, L)[1]).max())
    return calls, np.array(errors)

for learn in [False, True]:
    calls, err = md(initial, T=1500, steps=3000, threshold=0.05, learn=learn)
    label = "on-the-fly learning" if learn else "no learning        "
    print(f"{label}: reference calls {calls:3d} | force error along the run: mean {err.mean():.3f}, max {err.max():.3f} eV/A")
```

1. Without learning, the potential trained near equilibrium meets hot configurations it has never seen; the force errors along the run reach
   more than 1 eV/Å, enough to make the dynamics meaningless.
2. With on-the-fly learning, the committee flags a handful of configurations early in the run, the reference method labels them, and the
   errors stay small for the rest of the trajectory.

**Check.** Four extra reference calculations out of 3,000 steps cut the worst force error by more than a factor of ten. The calls cluster at
the start, when the trajectory first leaves the training region, which is the typical pattern: the dataset grows quickly at first and then
saturates as the potential learns the region the simulation actually samples. The remaining worst-case error of about 0.1 eV/Å is set by the
threshold: lower it and the model calls the reference more often and becomes more accurate.
:::

## Closing the loop in the laboratory

Self-driving laboratories combine all of the above with robotics: liquid handlers and robotic arms that synthesise and characterise samples,
a database that records every step, and an optimiser that picks the next experiment. A mobile robotic chemist optimised a photocatalyst
formulation over ten variables, running hundreds of experiments over about a week without a human choosing them; the A-Lab platform
synthesised new inorganic powders proposed from computed stability data, using machine-learned recipes and active learning to adjust them when
syntheses failed. The lessons from such systems:

* **Failures are data.** A synthesis that produces the wrong phase or a calculation that does not converge should be recorded and modelled
  (for example with a classifier for "feasible"), not silently dropped, or the loop keeps proposing the same impossible candidates.
* **Constraints matter.** Safety limits, solubility, toxic or rare elements: encode them in the candidate pool or as a constraint model.
* **Noise and drift.** Instruments drift and batches of reagents differ; include control experiments and model batch effects.
* **Humans stay in the loop.** Chemists set the search space, inspect surprises and decide when a "discovery" is real.
* **Evaluate the loop, not only the model.** Report how much faster the campaign reached its goal than random or expert-guided selection on
  the same budget, ideally on retrospective benchmarks where every candidate's answer is already known (as in the first example).

:::warning Common mistakes
1. **Acquisition mismatched to the goal.** Uncertainty sampling for optimisation, or EI for learning a whole phase diagram, wastes the budget.
   Decide whether you want to learn, optimise or find everything above a threshold.
2. **Judging strategies on one campaign.** A single run of a stochastic loop is an anecdote. Repeat with different starting sets and report
   medians and spreads.
3. **Top-q batches.** The $q$ best candidates by EI are usually neighbours. Use a kriging believer, local penalisation, Thompson sampling or an
   explicit diversity term.
4. **Biased training data from the loop.** Data chosen by an optimiser are concentrated near good candidates, so a model trained on them is poor
   elsewhere; do not reuse it as a general-purpose model without checking.
5. **Dropping failed experiments.** They carry information about where the feasible region ends.
6. **An on-the-fly threshold set blindly.** Calibrate the committee's spread against true errors on a few configurations (lesson 5) before
   trusting it to decide when to call DFT.
:::

:::quiz Quick check
- q: "You want an accurate surrogate of a reactor's yield over its whole operating window, as cheaply as possible. Which acquisition fits best?"
  options: ["Expected improvement", "Greedy selection of the highest predicted yield", "Uncertainty sampling or integrated variance reduction", "Upper confidence bound with a large beta"]
  answer: C
  solution: |
    1. The goal is to learn the function everywhere, not to find its maximum.
    2. Uncertainty-based acquisitions reduce the model's error where it is largest: **C**.
    3. A, B and D are optimisation criteria; they concentrate samples near high yields and leave other regions poorly learned.
- q: "Why does selecting the top 8 candidates by EI often waste a batch, and what fixes it? Select all that apply."
  type: multi
  options: ["The 8 candidates tend to cluster around the same maximum", "A kriging believer updates the model as if each chosen point had been measured, shrinking the uncertainty near it", "Thompson sampling with 8 independent posterior draws spreads the batch", "EI cannot be computed for more than one candidate at a time"]
  answer: [A, B, C]
  solution: |
    1. A is the problem: EI is smooth, so the top 8 values lie on one bump.
    2. B and C are standard remedies that add diversity.
    3. D is false: EI is computed for every candidate at once; the issue is redundancy, not computation.
- q: "Point A = (3, 5) and point B = (4, 4) are values of two objectives to maximise. Which statement is true?"
  options: ["A dominates B", "B dominates A", "Neither dominates the other", "They are equal in hypervolume, so they are equivalent"]
  answer: C
  solution: |
    1. A is better in the second objective (5 > 4) but worse in the first (3 < 4).
    2. Domination needs at least as good in every objective, so neither dominates: **C**. Both can be on the Pareto front.
    3. D is wrong: hypervolume is a property of a set of points, and equal hypervolume would not make two different trade-offs equivalent.
- q: "In on-the-fly learning of a potential, the committee calls DFT on almost every MD step. What is the most likely fix?"
  options: ["Lower the threshold", "Raise the threshold, or check that it is calibrated against the true force errors", "Remove the committee and use a single model", "Use a smaller time step"]
  answer: B
  solution: |
    1. Calls happen when the spread exceeds the threshold; calling on almost every step means the threshold is below the typical spread even where the model is good.
    2. Raise it, ideally after comparing spreads with true errors on a few configurations: **B**.
    3. A makes it worse; C removes the uncertainty estimate altogether; D does not change the model's disagreement.
:::

## Exercises

:::exercise [easy] Expected improvement
Write `expected_improvement(mu, sigma, best)` for maximisation, returning $(\mu - f^\star)\Phi(z) + \sigma\varphi(z)$ with $z = (\mu - f^\star)/\sigma$, and 0 where
$\sigma = 0$ and $\mu \le f^\star$ (and $\mu - f^\star$ where $\sigma = 0$ and $\mu > f^\star$).

```python starter
import numpy as np
from scipy.stats import norm

def expected_improvement(mu, sigma, best):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
mu, sd, best = 0.3, 0.5, 0.6
samples = mu + sd * rng.normal(size=1_000_000)
mc = np.mean(np.maximum(samples - best, 0))
assert abs(expected_improvement(np.array([mu]), np.array([sd]), best)[0] - mc) < 2e-3
ei = expected_improvement(np.array([0.0, 0.0, 1.0, 0.5]), np.array([0.1, 1.0, 0.0, 0.0]), 0.6)
assert ei[1] > ei[0], "more uncertainty means more expected improvement at the same mean"
assert np.isclose(ei[2], 0.4) and ei[3] == 0.0
```

:::solution
```python
import numpy as np
from scipy.stats import norm

def expected_improvement(mu, sigma, best):
    mu, sigma = np.asarray(mu, float), np.asarray(sigma, float)
    gain = mu - best
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(sigma > 0, gain / sigma, 0.0)
        ei = gain * norm.cdf(z) + sigma * norm.pdf(z)
    return np.where(sigma > 0, ei, np.maximum(gain, 0.0))
```
EI is the expectation of $\max(y - f^\star, 0)$ under the Gaussian prediction; integrating gives the closed form, and the Monte Carlo test checks it directly.
At fixed mean below the incumbent, a larger $\sigma$ gives a larger chance of beating it, so EI rewards exploration automatically.
:::
:::

:::exercise [easy] The Pareto front
Write `pareto_mask(Y)` that returns a boolean array marking the rows of `Y` (shape `(n, m)`, all objectives maximised) that no other row
dominates.

```python starter
import numpy as np

def pareto_mask(Y):
    pass
```

```python tests
import numpy as np
Y = np.array([[1, 5], [2, 4], [3, 3], [2, 2], [3, 3], [0, 6], [1, 4]])
m = pareto_mask(Y)
assert m.tolist() == [True, True, True, False, True, True, False], "duplicates of a front point both stay"
rng = np.random.default_rng(0)
Z = rng.normal(size=(200, 3))
mask = pareto_mask(Z)
for i in np.where(mask)[0]:
    assert not np.any(np.all(Z >= Z[i], 1) & np.any(Z > Z[i], 1))
for i in np.where(~mask)[0]:
    assert np.any(np.all(Z >= Z[i], 1) & np.any(Z > Z[i], 1))
```

:::solution
```python
import numpy as np

def pareto_mask(Y):
    Y = np.asarray(Y, float)
    mask = np.ones(len(Y), bool)
    for i in range(len(Y)):
        dominates_i = np.all(Y >= Y[i], axis=1) & np.any(Y > Y[i], axis=1)
        mask[i] = not dominates_i.any()
    return mask
```
A row is dominated if some other row is at least as good everywhere and strictly better somewhere. Identical rows do not dominate each other (neither
is strictly better), so both stay on the front. This $O(n^2m)$ loop is fine for thousands of candidates; faster algorithms sort by one objective first.
:::
:::

:::exercise [medium] Hypervolume in two dimensions
Write `hypervolume_2d(points, ref)` returning the area of objective space dominated by any of the `points` (both objectives maximised) and
bounded below by the reference point `ref`. Points that do not beat `ref` in both objectives contribute nothing, and dominated points must not be
double-counted.

```python starter
import numpy as np

def hypervolume_2d(points, ref):
    pass
```

```python tests
import numpy as np
assert np.isclose(hypervolume_2d(np.array([[1.0, 1.0]]), [0, 0]), 1.0)
assert np.isclose(hypervolume_2d(np.array([[1.0, 2.0], [2.0, 1.0]]), [0, 0]), 3.0)
assert np.isclose(hypervolume_2d(np.array([[1.0, 2.0], [2.0, 1.0], [0.5, 0.5]]), [0, 0]), 3.0), "dominated point adds nothing"
assert np.isclose(hypervolume_2d(np.array([[1.0, 2.0], [-1.0, 5.0]]), [0, 0]), 2.0), "points below the reference are ignored"
rng = np.random.default_rng(1)
P = rng.uniform(size=(15, 2))
g = np.linspace(0, 1, 801)[:-1] + 1 / 1600
G = np.stack(np.meshgrid(g, g), -1).reshape(-1, 2)
covered = np.zeros(len(G), bool)
for p in P:
    covered |= np.all(G <= p, axis=1)
assert abs(hypervolume_2d(P, [0, 0]) - covered.mean()) < 3e-3
```

:::hint
Keep only points strictly better than `ref` in both objectives. Sort them by the first objective, largest first, and sweep: each point adds a
rectangle of width (its first objective minus the reference) and height (its second objective minus the highest second objective seen so
far), if that height is positive.
:::

:::solution
```python
import numpy as np

def hypervolume_2d(points, ref):
    P = np.asarray(points, float)
    ref = np.asarray(ref, float)
    P = P[np.all(P > ref, axis=1)]
    if len(P) == 0:
        return 0.0
    P = P[np.argsort(-P[:, 0])]
    area, height = 0.0, ref[1]
    for x, y in P:
        if y > height:
            area += (x - ref[0]) * (y - height)
            height = y
    return float(area)
```
Sweeping from the largest first objective, each new point can only add area above everything seen so far; a point no higher than the current
height is dominated and adds nothing. The grid test estimates the same area by counting covered cells. In three or more objectives the exact
computation is much harder, which is why libraries implement specialised algorithms.
:::
:::

:::exercise [medium] Query by committee and discovery recall
Write `qbc_select(member_preds, labelled)` that returns the index of the unlabelled candidate with the largest variance across committee members
(`member_preds` has shape `(M, n_pool)`; `labelled` is a list of indices), and `top_k_recall(selected, y, k)` returning the fraction of the $k$ best
candidates (by `y`) that are in `selected`.

```python starter
import numpy as np

def qbc_select(member_preds, labelled):
    pass

def top_k_recall(selected, y, k):
    pass
```

```python tests
import numpy as np
preds = np.array([[0.0, 1.0, 2.0, 3.0], [0.0, 1.5, 2.0, 0.0], [0.0, 0.5, 2.0, 6.0]])
assert qbc_select(preds, []) == 3
assert qbc_select(preds, [3]) == 1
assert qbc_select(preds, [1, 3]) in (0, 2)
y = np.array([5, 1, 9, 7, 3, 8])
assert np.isclose(top_k_recall([2, 4], y, 3), 1 / 3)
assert np.isclose(top_k_recall([2, 5, 3, 0], y, 3), 1.0)
```

:::solution
```python
import numpy as np

def qbc_select(member_preds, labelled):
    var = np.var(np.asarray(member_preds, float), axis=0)
    var[list(labelled)] = -np.inf
    return int(np.argmax(var))

def top_k_recall(selected, y, k):
    best = set(np.argsort(np.asarray(y))[-k:].tolist())
    return len(best & set(int(i) for i in selected)) / k
```
The committee's variance is the epistemic part of an ensemble's uncertainty (lesson 5), so query by committee is uncertainty sampling for ensembles.
Top-$k$ recall is a discovery metric: it asks not "how good was the best find?" but "how many of the truly best candidates did the campaign
measure?", which matters when several good materials are needed (for downstream screening of stability, cost or toxicity).
:::
:::

:::exercise [hard] A batch by kriging believer
Write `gp_posterior(Xl, yl, Xs, ell, sf, sn)` (zero-mean GP on centred targets, returning mean and standard deviation), and
`kriging_believer_batch(X, labelled, y_labelled, q, ell, sf, sn)` that returns `q` distinct pool indices chosen one at a time by maximum EI, each time
adding the chosen point with its posterior mean as a fake observation. The first choice must equal the plain EI maximiser, and the batch must be more
spread out than the top-q EI candidates.

```python starter
import numpy as np
from scipy.stats import norm

def gp_posterior(Xl, yl, Xs, ell=0.2, sf=1.0, sn=1e-3):
    pass

def kriging_believer_batch(X, labelled, y_labelled, q, ell=0.2, sf=1.0, sn=1e-3):
    pass
```

```python tests
import numpy as np
from scipy.stats import norm
rng = np.random.default_rng(3)
X = rng.uniform(size=(600, 2))
f = lambda X: np.sin(6 * X[:, 0]) * np.cos(5 * X[:, 1]) + X[:, 0]
lab = list(rng.choice(600, 12, replace=False))
yl = f(X[lab])
batch = kriging_believer_batch(X, lab, yl, 6)
assert len(batch) == 6 and len(set(batch)) == 6 and not set(batch) & set(lab)
cand = np.setdiff1d(np.arange(600), lab)
mu, sd = gp_posterior(X[lab], yl, X[cand])
z = (mu - yl.max()) / sd
ei = (mu - yl.max()) * norm.cdf(z) + sd * norm.pdf(z)
assert batch[0] == cand[np.argmax(ei)]
top = cand[np.argsort(ei)[-6:]]
def spread(idx):
    P = X[list(idx)]; d = np.linalg.norm(P[:, None] - P[None], axis=-1) + 9 * np.eye(len(idx)); return d.min()
assert spread(batch) > spread(top)
m, s = gp_posterior(X[lab], yl, X[lab])
assert np.allclose(m, yl, atol=1e-3) and np.all(s < 0.01), "the posterior interpolates labelled points"
```

:::hint
Centre the targets by their mean and add it back. For the believer loop, keep lists of "labelled" indices and values that grow by one each round;
the fake value is the current posterior mean at the chosen point, so the mean surface is unchanged but the variance near the point collapses.
Recompute the incumbent (the largest value, real or believed) at the start of every round.
:::

:::solution
```python
import numpy as np
from scipy.stats import norm

def gp_posterior(Xl, yl, Xs, ell=0.2, sf=1.0, sn=1e-3):
    k = lambda A, B: sf**2 * np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ell**2)
    yl = np.asarray(yl, float); m = yl.mean()
    L = np.linalg.cholesky(k(Xl, Xl) + sn**2 * np.eye(len(Xl)))
    a = np.linalg.solve(L.T, np.linalg.solve(L, yl - m))
    Ks = k(Xs, Xl); v = np.linalg.solve(L, Ks.T)
    return Ks @ a + m, np.sqrt(np.maximum(sf**2 - (v**2).sum(0), 1e-12))

def kriging_believer_batch(X, labelled, y_labelled, q, ell=0.2, sf=1.0, sn=1e-3):
    idx, vals, batch = list(labelled), list(np.asarray(y_labelled, float)), []
    for _ in range(q):
        best = max(vals)                                # the incumbent includes the believed values
        cand = np.setdiff1d(np.arange(len(X)), idx)
        mu, sd = gp_posterior(X[idx], np.array(vals), X[cand], ell, sf, sn)
        z = (mu - best) / sd
        ei = (mu - best) * norm.cdf(z) + sd * norm.pdf(z)
        j = int(cand[np.argmax(ei)])
        batch.append(j)
        idx.append(j); vals.append(float(mu[np.argmax(ei)]))
    return batch
```
Pretending that the chosen point has been measured, with the value the model expects, leaves the posterior mean unchanged but removes the
uncertainty near that point. Just as important, the believed value raises the incumbent: if the model expects 1.8 at the chosen point, the next
round asks for improvement over 1.8, which its near neighbours (predicted at about 1.8 with little uncertainty) can no longer offer. Forget to
update the incumbent and the neighbours keep a large EI of $\mu - f^\star$ from the old incumbent, and the batch clumps again, which you can check by
moving the `best = max(vals)` line out of the loop.
:::
:::

:::exercise [hard] Finding everything above a threshold
In a pool, every candidate with $f(\mathbf x) > t$ is a "hit". Write `straddle(mu, sigma, t)` returning $1.96\sigma - |\mu - t|$, and
`threshold_campaign(X, f, t, n_init, budget, seed, acquisition)` that runs a pool-based loop with the GP from the previous exercise (use
`ell=0.15, sf=1.0, sn=1e-3`), where `acquisition` is `"straddle"`, `"random"` or `"ei"`, and returns the fraction of all hits measured by the end.
The tests check that the straddle finds a larger share of the hits than random selection.

```python starter
import numpy as np
from scipy.stats import norm

def gp_posterior(Xl, yl, Xs, ell=0.15, sf=1.0, sn=1e-3):
    k = lambda A, B: sf**2 * np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ell**2)
    yl = np.asarray(yl, float); m = yl.mean()
    L = np.linalg.cholesky(k(Xl, Xl) + sn**2 * np.eye(len(Xl)))
    a = np.linalg.solve(L.T, np.linalg.solve(L, yl - m))
    Ks = k(Xs, Xl); v = np.linalg.solve(L, Ks.T)
    return Ks @ a + m, np.sqrt(np.maximum(sf**2 - (v**2).sum(0), 1e-12))

def straddle(mu, sigma, t):
    pass

def threshold_campaign(X, f, t, n_init, budget, seed, acquisition):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(4)
X = rng.uniform(size=(700, 2))
f = lambda X: np.sin(5 * X[:, 0]) + np.cos(4 * X[:, 1]) * X[:, 0]
t = np.quantile(f(X), 0.93)                         # about 49 hits
assert np.allclose(straddle(np.array([0.0, 1.0]), np.array([1.0, 0.1]), 1.0), [0.96, 0.196])
s = np.mean([threshold_campaign(X, f, t, 10, 60, seed, "straddle") for seed in range(4)])
r = np.mean([threshold_campaign(X, f, t, 10, 60, seed, "random") for seed in range(4)])
assert s > 2 * r, f"straddle recall {s:.2f} should beat random {r:.2f} by a wide margin"
assert 0 <= s <= 1
```

:::hint
The straddle is largest for candidates that are uncertain *and* whose mean is close to the threshold: exactly the ones whose classification
(hit or not) is in doubt. Inside the loop, compute the posterior on the unlabelled candidates, pick the arg-max of the chosen score, and at the end
count `np.sum(y[labelled] > t) / np.sum(y > t)`.
:::

:::solution
```python
import numpy as np
from scipy.stats import norm

def gp_posterior(Xl, yl, Xs, ell=0.15, sf=1.0, sn=1e-3):
    k = lambda A, B: sf**2 * np.exp(-0.5 * ((A[:, None] - B[None]) ** 2).sum(-1) / ell**2)
    yl = np.asarray(yl, float); m = yl.mean()
    L = np.linalg.cholesky(k(Xl, Xl) + sn**2 * np.eye(len(Xl)))
    a = np.linalg.solve(L.T, np.linalg.solve(L, yl - m))
    Ks = k(Xs, Xl); v = np.linalg.solve(L, Ks.T)
    return Ks @ a + m, np.sqrt(np.maximum(sf**2 - (v**2).sum(0), 1e-12))

def straddle(mu, sigma, t):
    return 1.96 * np.asarray(sigma) - np.abs(np.asarray(mu) - t)

def threshold_campaign(X, f, t, n_init, budget, seed, acquisition):
    r = np.random.default_rng(seed)
    y = f(X)
    lab = list(r.choice(len(X), n_init, replace=False))
    for _ in range(budget):
        cand = np.setdiff1d(np.arange(len(X)), lab)
        if acquisition == "random":
            j = r.choice(cand)
        else:
            mu, sd = gp_posterior(X[lab], y[lab], X[cand])
            if acquisition == "straddle":
                score = straddle(mu, sd, t)
            else:
                best = y[lab].max(); z = (mu - best) / sd
                score = (mu - best) * norm.cdf(z) + sd * norm.pdf(z)
            j = cand[np.argmax(score)]
        lab.append(int(j))
    return float(np.sum(y[lab] > t) / np.sum(y > t))
```
The straddle targets the boundary of the "good" region and candidates whose status is uncertain, so it measures hits and maps the region at the
same time; random selection finds hits in proportion to their 7% share. EI would chase the single best point and is the wrong tool when you want
*all* candidates above a cut-off, for example every material with a band gap in a target window.
:::
:::

:::summary
- A discovery campaign is a loop: **model, acquire, experiment, update**; candidates come from a **pool**, a continuous space or a **stream**.
- Match the acquisition to the goal: **uncertainty sampling** or **query by committee** to learn, **EI**, **UCB** or **Thompson sampling** to
  optimise, the **straddle** or exceedance probability to find everything above a threshold.
- Compare strategies with **repeated campaigns** and discovery metrics (best found, regret, **top-k recall**); exploration matters when an
  obvious family hides a better one.
- Batches need **diversity**: kriging believer, local penalisation or Thompson batches; account for **cost** and fix **stopping rules** in
  advance.
- With several objectives, aim for the **Pareto front** and measure it by **hypervolume**.
- **On-the-fly learning** trains a potential during MD, calling the reference method only when a committee disagrees; self-driving labs apply
  the same loop with robots, and must record failures, respect constraints and keep humans in the loop.
:::
