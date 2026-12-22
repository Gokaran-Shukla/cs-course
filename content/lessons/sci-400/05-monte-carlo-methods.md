---
title: "Monte Carlo methods"
minutes: 110
objectives:
  - "Estimate integrals and expectations by Monte Carlo with honest error bars, and explain why the error does not depend on dimension"
  - "Reduce variance with importance sampling, control variates and quasi-Monte Carlo"
  - "Build Metropolis Markov chain samplers, including a vectorised 2D Ising model, and analyse correlated output with autocorrelation times and blocking"
  - "Run Monte Carlo at scale with independent, reproducible random streams"
  - "Propagate input uncertainty through a model and rank inputs with Sobol sensitivity indices"
---

The magnetisation of a ferromagnet vanishes at its Curie temperature. For the 2D Ising model, Onsager found the
answer exactly in 1944; for a real alloy with competing exchange interactions, nobody can. What everyone *can* do is
let a computer flip spins at random, accepting or rejecting each flip with the right probability, and average.
The same idea (estimate an average by sampling) prices options, computes the neutron flux in a reactor, gives the
binding energies of quantum Monte Carlo, simulates radiation damage in steel and tells an engineer how much the
peak temperature of a heat sink might vary given that the conductivity of its alloy is known only to within ten
percent. **Monte Carlo methods** are the most widely used algorithms in computational science on large machines,
partly because they are simple, partly because they work in a thousand dimensions, and partly because they
parallelise almost perfectly. This lesson is about using them well: with error bars you can trust, with the
variance squeezed down, with correlated samples handled correctly, and at scale.

## Monte Carlo integration and the $1/\sqrt N$ law

Write the quantity you want as an expectation, $I = \mathbb E[g(X)] = \int g(\mathbf x)p(\mathbf x)\,d\mathbf x$, draw
independent samples $X_1, \dots, X_N$ from $p$, and average:

$$
\hat I_N = \frac{1}{N}\sum_{i=1}^N g(X_i), \qquad \text{standard error } \;\frac{\sigma}{\sqrt N},\quad \sigma^2 = \text{Var}[g(X)].
$$

The **central limit theorem** says $\hat I_N$ is approximately normal with that standard deviation, so
$\hat I_N \pm 1.96\,s/\sqrt N$ (with $s$ the sample standard deviation) is an approximate 95 percent confidence
interval. Two facts follow, one bad and one wonderful:

- **Slow:** to gain one more correct digit you need **100 times** more samples. Monte Carlo is never the method of
  choice for a smooth integral in one or two dimensions (Gauss quadrature, sci-300 lesson 4, is exponentially
  better there).
- **Dimension-free:** the rate $N^{-1/2}$ does not depend on the dimension $d$. A tensor-product rule with $m$
  points per direction needs $m^d$ evaluations; at $d = 20$ even $m = 2$ means a million. For high-dimensional
  integrals (statistical mechanics, quantum many-body physics, uncertainty quantification) Monte Carlo is often
  the only option.

```python run
import numpy as np
from math import gamma, pi

rng = np.random.default_rng(42)
# Volume of the unit ball in d dimensions = P(point uniform in [-1,1]^d lands in the ball) * 2^d
for d in [2, 5, 10, 20]:
    exact = pi ** (d / 2) / gamma(d / 2 + 1)
    for N in [10**4, 10**6]:
        x = rng.uniform(-1, 1, size=(N, d))
        inside = (np.einsum("ij,ij->i", x, x) <= 1.0).astype(float)
        est = 2**d * inside.mean()
        err = 2**d * inside.std(ddof=1) / np.sqrt(N)
        if inside.sum() == 0:
            print(f"d = {d:2d}, N = {N:>9,d}: no sample landed in the ball   exact {exact:.5f}")
        else:
            print(f"d = {d:2d}, N = {N:>9,d}: {est:.5f} +/- {err:.5f}   exact {exact:.5f}   "
                  f"(off by {abs(est - exact) / err:.1f} standard errors)")
```

The estimates land within a couple of standard errors of the truth, as they should about 95 percent of the time.
But look at $d = 20$: the ball occupies a fraction $2.5 \times 10^{-8}$ of the cube, so almost no samples hit it and
the estimate is simply zero. The rate is dimension-free; the *constant* $\sigma/I$ is
not. Making $\sigma$ small is the art of Monte Carlo.

## Variance reduction

**Importance sampling.** Draw from a different density $q$ that puts more samples where $g p$ is large, and
reweight: $I = \mathbb E_q[g(X)p(X)/q(X)]$. The ideal $q \propto |g|p$ would give zero variance for positive $g$;
in practice you choose a $q$ that roughly follows it. A classic use is a **rare event**: the probability that a
standard normal exceeds 5 is $2.9 \times 10^{-7}$, so plain sampling needs billions of draws to see a few hits,
while sampling from a normal centred at 5 sees them constantly.

**Control variates.** If $h(X)$ is correlated with $g(X)$ and $\mathbb E[h]$ is known exactly, estimate
$\mathbb E[g - c(h - \mathbb E h)]$ with the best $c = \text{Cov}(g, h)/\text{Var}(h)$. The variance falls by a factor
$1 - \rho^2$, where $\rho$ is the correlation. A cheap approximate model (a coarse grid, a linearised physics) makes
an excellent control variate for an expensive one, which is the idea behind **multilevel Monte Carlo**.

**Quasi-Monte Carlo** (QMC) replaces random points by **low-discrepancy sequences** (Sobol, Halton) that fill space
more evenly. For integrands of bounded variation the error falls like $(\log N)^d/N$, nearly $1/N$, and
**randomised** (scrambled) QMC restores error bars by repeating with independent scramblings.

```python run
import numpy as np
from scipy.stats import norm, qmc

rng = np.random.default_rng(1)
N = 100_000

# 1. Rare event: P(Z > 5) for a standard normal Z
z = rng.standard_normal(N)
plain = (z > 5).mean()
y = rng.normal(5.0, 1.0, N)                        # proposal centred on the rare region
w = norm.pdf(y) / norm.pdf(y, loc=5.0)             # likelihood ratio p/q
vals = (y > 5) * w
print(f"P(Z > 5) exact {norm.sf(5):.4e}  plain MC {plain:.4e}  "
      f"importance sampling {vals.mean():.4e} +/- {vals.std(ddof=1) / np.sqrt(N):.1e}")

# 2. Control variate: E[exp(U)] for U uniform on (0,1), with h(U) = 1 + U (E[h] = 1.5)
u = rng.random(N)
g = np.exp(u); h = 1 + u
c = np.cov(g, h)[0, 1] / h.var(ddof=1)
cv = g - c * (h - 1.5)
print(f"E[e^U] exact {np.e - 1:.6f}  plain {g.mean():.6f} +/- {g.std(ddof=1) / np.sqrt(N):.1e}  "
      f"control variate {cv.mean():.6f} +/- {cv.std(ddof=1) / np.sqrt(N):.1e}")

# 3. Quasi-Monte Carlo in 8 dimensions: E[prod_j (1 + (x_j - 0.5)/2)] = 1 exactly
f = lambda X: np.prod(1 + (X - 0.5) / 2, axis=1)
for m in [10, 14]:
    n = 2**m
    mc = [abs(f(rng.random((n, 8))).mean() - 1) for _ in range(10)]
    qm = [abs(f(qmc.Sobol(8, scramble=True, seed=s).random_base2(m)).mean() - 1) for s in range(10)]
    print(f"n = 2^{m}: typical error  MC {np.mean(mc):.1e}   scrambled Sobol {np.mean(qm):.1e}")
```

Importance sampling turns an event that plain sampling almost never sees into a precise estimate; the control
variate cuts the error by an order of magnitude because $e^u$ and $1 + u$ are strongly correlated; and Sobol points
beat random points by orders of magnitude at the same cost, with the gap growing as $n$ grows.

## Markov chain Monte Carlo

In statistical physics the density is a Boltzmann distribution, $p(\mathbf s) = e^{-\beta E(\mathbf s)}/Z$, over a space
so large ($2^{1024}$ configurations for 1024 Ising spins) that you can neither sample it directly nor compute the
normalisation $Z$. **Markov chain Monte Carlo** (MCMC) builds a random walk whose long-run distribution is $p$, using
only *ratios* $p(\mathbf s')/p(\mathbf s) = e^{-\beta\Delta E}$, in which $Z$ cancels.

The **Metropolis** algorithm (Metropolis, Rosenbluth, Rosenbluth, Teller and Teller, 1953):

1. From the current state $\mathbf s$, propose a small change $\mathbf s'$ (flip one spin, move one atom) with a
   symmetric proposal.
2. Accept it with probability $\min(1, e^{-\beta\Delta E})$; otherwise keep $\mathbf s$ (and count it again).

This satisfies **detailed balance**, $p(\mathbf s)\,T(\mathbf s \to \mathbf s') = p(\mathbf s')\,T(\mathbf s' \to \mathbf s)$, which
makes $p$ stationary; with **ergodicity** (every state reachable) the chain converges to $p$. Averages over the chain,
after discarding an initial **equilibration** (burn-in) segment, estimate thermal averages.

For the Ising model, $E = -J\sum_{\langle ij\rangle} s_i s_j$ on a square lattice, and flipping spin $i$ costs
$\Delta E = 2Js_i\sum_{j \in \text{nn}(i)} s_j$, one of only five values. Spins of one colour of a checkerboard do not
interact with each other, so you can update all of them **at once**: a fully vectorised (and, on a GPU or a
cluster, fully parallel) Metropolis sweep in two half-steps.

:::example The 2D Ising model through its transition
**Problem.** Measure the mean absolute magnetisation per spin $\langle|m|\rangle$ of the 2D Ising model ($J = 1$,
$k_B = 1$) on a $32 \times 32$ periodic lattice at temperatures from 1.5 to 3.5, and compare with Onsager's exact
infinite-lattice result $m = (1 - \sinh^{-4}(2/T))^{1/8}$ below $T_c = 2/\ln(1 + \sqrt2) \approx 2.269$.

**Plan.** Start fully magnetised, run checkerboard sweeps, discard the first 500 sweeps, and average $|m|$ over the
next 4000. Error bars come from the blocking method of the next section; here we just print the averages.

**Solution.**

1. Neighbour sums with `np.roll` in both directions give periodic boundaries.
2. For each colour, compute $\Delta E$, draw uniform numbers, and flip where accepted and on that colour.
3. Record $|m|$ after each sweep.

```python run
import numpy as np

def sweep(s, beta, rng, masks):
    for mask in masks:
        nb = np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)
        dE = 2 * s * nb
        flip = mask & (rng.random(s.shape) < np.exp(-beta * dE))
        s = np.where(flip, -s, s)
    return s

L = 32
I, J = np.indices((L, L))
masks = [(I + J) % 2 == 0, (I + J) % 2 == 1]
rng = np.random.default_rng(2024)
Tc = 2 / np.log(1 + np.sqrt(2))
print(f"T_c = {Tc:.4f}")
for T in [1.5, 2.0, 2.2, 2.3, 2.5, 3.0, 3.5]:
    s = np.ones((L, L), dtype=np.int8)
    ms = []
    for n in range(4500):
        s = sweep(s, 1 / T, rng, masks)
        if n >= 500:
            ms.append(abs(s.mean()))
    exact = (1 - np.sinh(2 / T) ** -4) ** 0.125 if T < Tc else 0.0
    print(f"T = {T:.2f}: <|m|> = {np.mean(ms):.4f}   Onsager (infinite lattice) = {exact:.4f}")
```

**Check.** Well below $T_c$ the simulation matches Onsager's result to about three digits. Near and above $T_c$
the finite lattice keeps a sizeable $\langle|m|\rangle$ where the infinite lattice has none: this is a
**finite-size effect**, and it is physics, not a bug. Locating $T_c$ precisely requires several lattice sizes and
finite-size scaling (for example the crossing of the Binder cumulant), which is a project-sized study.
:::

## Correlated samples: autocorrelation and blocking

Successive MCMC states are **correlated**, so the $N$ samples of a chain contain fewer than $N$ samples' worth of
information. If $\rho(t)$ is the autocorrelation of the measured quantity at lag $t$, the **integrated autocorrelation
time** is $\tau_{\text{int}} = \tfrac12 + \sum_{t \ge 1}\rho(t)$ and

$$
\text{standard error} \approx \sigma\sqrt{\frac{2\tau_{\text{int}}}{N}} ,
$$

so the effective number of independent samples is $N/(2\tau_{\text{int}})$. Ignoring this is the most common error in
published simulation results: the naive $\sigma/\sqrt N$ can be ten or a hundred times too small.

The **blocking** method (Flyvbjerg and Petersen, 1989) estimates the right error without fitting $\rho(t)$: average
consecutive pairs of samples to get a series half as long, recompute the naive standard error, and repeat. Once the
blocks are longer than the correlation time, the blocks are effectively independent and the naive error of the
blocked series stops growing: that **plateau** is the honest error bar.

```python run
import numpy as np

def blocking_errors(x):
    x = np.asarray(x, dtype=float)
    out = []
    while len(x) >= 32:
        out.append(x.std(ddof=1) / np.sqrt(len(x)))
        n = len(x) // 2
        x = 0.5 * (x[0:2 * n:2] + x[1:2 * n:2])
    return out

# Test on an AR(1) process x_t = phi x_{t-1} + noise, whose exact error is known
rng = np.random.default_rng(0)
phi, N = 0.95, 2**18
x = np.empty(N); x[0] = 0.0
eta = rng.standard_normal(N)
for t in range(1, N):
    x[t] = phi * x[t - 1] + eta[t]
var = 1 / (1 - phi**2)
true_err = np.sqrt(var * (1 + phi) / (1 - phi) / N)
for level, e in enumerate(blocking_errors(x)):
    print(f"block size {2**level:6d}: standard error {e:.4f}")
print(f"exact asymptotic error: {true_err:.4f}   naive error: {np.sqrt(var / N):.4f}"
      f"   tau_int = {(1 + phi) / (2 * (1 - phi)):.1f}")
```

The naive error (block size 1) is more than six times too small; the blocked estimates rise and level off at the
exact value once the blocks exceed a few correlation times. In real runs you look for the plateau, and if there is
none, your run is too short.

Near a critical point the autocorrelation time of local-update Metropolis grows like $\tau \propto L^{z}$ with
$z \approx 2.17$ for the 2D Ising model: **critical slowing down**. **Cluster algorithms** (Swendsen-Wang, Wolff)
flip whole correlated clusters at once and reduce $z$ to about 0.25. **Parallel tempering** (replica exchange) runs
copies at many temperatures and swaps them, which helps glassy systems with many local minima. Choosing the right
move set matters far more than micro-optimising a slow one.

## Monte Carlo at scale

Monte Carlo is the archetypal **embarrassingly parallel** workload: run independent chains or independent batches
of samples on every core, and combine the means and variances at the end with one reduction. A million cores give
nearly a million-fold speed-up, provided three things are right.

1. **Independent random streams.** Two processes seeded with `seed = rank` from a poor generator, or with
   timestamps that collide, produce correlated or identical streams, and the error bars become fiction. Use a
   generator designed for parallel use: NumPy's `SeedSequence.spawn` derives statistically independent child seeds
   from one root seed, and **counter-based** generators such as Philox (also used in cuRAND and JAX) make the
   $k$-th random number of stream $s$ a pure function of $(s, k)$, with no shared state at all.
2. **Reproducibility.** Record the root seed and the spawn index of every worker, so any run can be repeated
   exactly, and make results independent of the number of workers by tying streams to *work units* (batches,
   chains), not to ranks.
3. **Equilibration and load balance.** Independent MCMC chains each pay the burn-in cost; with thousands of
   chains, burn-in can dominate. Prefer fewer, longer chains when burn-in is expensive, and use one chain per core
   with periodic checkpoints (sci-301 lesson 7) when it is cheap.

```python run
import numpy as np

root = np.random.SeedSequence(20251)                 # one number to record in your lab notebook
children = root.spawn(8)                             # e.g. one per worker or per batch of work
streams = [np.random.default_rng(c) for c in children]

def worker(rng, n=200_000):
    """Estimate pi/4 and return the sufficient statistics (n, sum, sum of squares)."""
    hits = (rng.random(n) ** 2 + rng.random(n) ** 2 <= 1).astype(float)
    return n, hits.sum(), (hits ** 2).sum()

stats = np.array([worker(g) for g in streams])        # on a cluster: one call per rank
n, s1, s2 = stats.sum(axis=0)                         # ... followed by one reduction
mean = s1 / n
err = np.sqrt((s2 / n - mean**2) / (n - 1))
print(f"pi ~ {4 * mean:.5f} +/- {4 * err:.5f} from {int(n):,} samples in {len(streams)} streams")
print("first numbers of three streams:", [round(g.random(), 6) for g in [np.random.default_rng(c) for c in children[:3]]])
print("same root seed, same streams:  ",
      [round(np.random.default_rng(c).random(), 6) for c in np.random.SeedSequence(20251).spawn(3)])
```

Each worker returns only three numbers, and the combination is exact: sums of $n$, $\sum g$ and $\sum g^2$ can be
added in any order. On a cluster this is a single `MPI_Reduce`, and the communication cost is negligible. That is
why Monte Carlo codes routinely scale to the largest machines, and why on GPUs one thread per walker or per
checkerboard site is the natural design.

## Uncertainty quantification

Every simulation input carries uncertainty: a measured conductivity, a fitted interatomic potential, a boundary
temperature. **Uncertainty quantification** (UQ) asks how that uncertainty propagates to the outputs. The simplest
and most robust method is Monte Carlo: sample the uncertain inputs from their distributions, run the model for
each sample, and study the distribution of the outputs (mean, standard deviation, quantiles, probability of
exceeding a limit). **Sensitivity analysis** then asks which inputs matter: the **first-order Sobol index**
$S_i = \text{Var}(\mathbb E[Y \mid X_i])/\text{Var}(Y)$ is the fraction of the output variance explained by input $X_i$
alone.

:::example How hot does the transistor get?
**Problem.** A pin fin of length $L = 3$ cm and diameter $D = 4$ mm cools a component whose base is at
$\theta_b = 60$ K above ambient. The heat it removes is $Q = \sqrt{hPkA}\,\theta_b\tanh(mL)$ with $m = \sqrt{hP/(kA)}$,
perimeter $P = \pi D$ and cross-section $A = \pi D^2/4$. The alloy's conductivity $k$ is lognormal with median
150 W/(m K) and 10 percent spread; the convection coefficient $h$ is lognormal with median 25 W/(m^2 K) and
30 percent spread (it depends on an airflow nobody controls); and the base excess temperature $\theta_b$ is normal with
mean 60 K and standard deviation 3 K. Find the mean, standard deviation and 5-95 percent range of $Q$, and the
first-order Sobol indices of the three inputs.

**Plan.** The model is cheap, so plain Monte Carlo with $2^{17}$ samples is fine. For Sobol indices use the
**pick-freeze** estimator: draw two independent input matrices $A$ and $B$; for each input $i$ form $AB_i$, which is
$A$ with column $i$ taken from $B$; then $S_i \approx \overline{f(B)\,(f(AB_i) - f(A))}/\text{Var}(Y)$
(Saltelli's 2010 form).

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(7)
D, L = 4e-3, 0.03
P, A = np.pi * D, np.pi * D**2 / 4

def fin_heat(X):
    k, h, theta = X[:, 0], X[:, 1], X[:, 2]
    m = np.sqrt(h * P / (k * A))
    return np.sqrt(h * P * k * A) * theta * np.tanh(m * L)

def sample(n):
    return np.column_stack([150 * np.exp(0.10 * rng.standard_normal(n)),
                            25 * np.exp(0.30 * rng.standard_normal(n)),
                            rng.normal(60, 3, n)])

n = 2**17
XA, XB = sample(n), sample(n)
yA, yB = fin_heat(XA), fin_heat(XB)
q05, q95 = np.percentile(yA, [5, 95])
print(f"Q: mean {yA.mean():.3f} W, std {yA.std(ddof=1):.3f} W, 5-95% range [{q05:.3f}, {q95:.3f}] W")
print(f"nominal-input answer: {fin_heat(np.array([[150, 25, 60]]))[0]:.3f} W")

var = np.var(np.concatenate([yA, yB]))
for i, name in enumerate(["conductivity k", "convection h", "base temperature"]):
    XABi = XA.copy(); XABi[:, i] = XB[:, i]
    Si = np.mean(yB * (fin_heat(XABi) - yA)) / var
    print(f"first-order Sobol index of {name:17s}: {Si:.3f}")
```

**Check.** The standard deviation of $Q$ is nearly a third of its mean, and the mean is about 4 percent higher than the
answer with nominal (median) inputs: for this short fin $Q$ is nearly proportional to $h$, and a lognormal $h$ with
a 30 percent spread has a mean $e^{0.3^2/2} \approx 1.046$ times its median. Plugging "typical" values into a model is
not the same as averaging its output. The indices say where the spread comes from: the convection coefficient
explains most of the variance, the base temperature a little, and the alloy's conductivity almost nothing (this fin
is short enough to be nearly isothermal). The indices add up to nearly 1, so interactions are weak. The engineering
conclusion is clear: measuring the alloy more precisely is a waste of money; controlling the airflow is not.
:::

For expensive models (a 3D finite-element run per sample) plain Monte Carlo is too costly, and UQ uses smarter
tools: **multilevel Monte Carlo** (most samples on coarse grids, a few on fine ones, combined as telescoping control
variates), **surrogate models** (polynomial chaos expansions, Gaussian processes, neural networks) trained on a few
hundred runs, and **Bayesian calibration**, which runs the logic backwards to infer uncertain inputs from
measurements with MCMC. These are active research areas, and the toolkits UQLab, Chaospy, OpenTURNS and Dakota
implement many of them.

:::warning Common mistakes
1. **Naive error bars on correlated data.** Always estimate the autocorrelation time or use blocking; report the
   plateau value.
2. **No equilibration, or a too-short one.** Plot the observable against MC time from several starting states
   (ordered and random); discard data until they agree.
3. **Seeding parallel workers badly.** `seed = rank` with a poor generator, or the same seed everywhere, gives
   correlated streams. Use `SeedSequence.spawn` or a counter-based generator.
4. **Importance weights with heavy tails.** If $q$ has lighter tails than $gp$, the weights have infinite variance
   and the estimator converges erratically while reporting small error bars. The proposal must cover the target.
5. **Breaking detailed balance.** Asymmetric proposals need the Metropolis-Hastings correction $q(\mathbf s \mid \mathbf s')/q(\mathbf s' \mid \mathbf s)$.
   Updating neighbouring spins simultaneously (not on a checkerboard) is also wrong.
6. **Treating finite-size effects as statistical noise.** More samples do not shrink the gap between a $32 \times 32$
   lattice and the thermodynamic limit; only larger lattices and finite-size scaling do.
:::

:::quiz Quick check
- q: "A Monte Carlo estimate with $10^6$ independent samples has standard error $2 \\times 10^{-3}$. How many samples give $2 \\times 10^{-4}$?"
  options: ["$10^7$", "$10^8$", "$10^9$", "$2 \\times 10^6$"]
  answer: B
  solution: |
    1. The standard error scales like $1/\sqrt N$.
    2. Ten times smaller error needs $10^2 = 100$ times more samples: $10^8$, **B**.
    3. A assumes $1/N$ convergence, which is the QMC rate for nice integrands, not plain Monte Carlo.
- q: "A chain of $N = 10^6$ correlated samples has $\\tau_{\\text{int}} = 50$. How many effectively independent samples does it contain?"
  options: ["$10^6$", "$2 \\times 10^4$", "$10^4$", "$1000$"]
  answer: C
  solution: |
    1. The effective sample size is $N/(2\tau_{\text{int}}) = 10^6/100 = 10^4$: **C**.
    2. Equivalently, the true error is $\sqrt{2\tau_{\text{int}}} = 10$ times the naive one.
    3. B forgets the factor 2 in $2\tau_{\text{int}}$.
- q: "Why can all spins of one checkerboard colour be updated simultaneously in a Metropolis Ising simulation?"
  options: ["Because their updates are accepted with probability 1", "Because nearest-neighbour spins have the other colour, so the energy change of each depends only on spins that are not being updated", "Because the lattice is periodic", "Because detailed balance does not apply to vectorised code"]
  answer: B
  solution: |
    1. A spin's $\Delta E$ depends only on its four nearest neighbours, all of the opposite colour.
    2. Updating all same-colour spins together is therefore equivalent to updating them one at a time in any order: **B**.
    3. A, C and D are false; periodicity is irrelevant and detailed balance must still hold.
- q: "Which practices make parallel Monte Carlo results trustworthy and reproducible? Select all that apply."
  type: multi
  options: ["Derive worker streams from one recorded root seed with `SeedSequence.spawn`", "Seed each worker with the current time in seconds", "Combine per-worker counts, sums and sums of squares in one reduction", "Tie random streams to work units rather than to process ranks"]
  answer: [A, C, D]
  solution: |
    1. A gives independent, reproducible streams.
    2. B is wrong: workers started in the same second get identical streams, and the run cannot be repeated.
    3. C is exact and cheap: these sufficient statistics give the global mean and variance.
    4. D makes the result independent of how many processes you run on.
:::

## Exercises

:::exercise [easy] A mean with an error bar
Write `mc_mean(samples)` that returns `(mean, standard_error)` for independent samples, with the standard error
$s/\sqrt N$ using the sample standard deviation with `ddof=1`.

```python starter
import numpy as np

def mc_mean(samples):
    # your code here
    pass
```

```python tests
import numpy as np
m, e = mc_mean([1.0, 2.0, 3.0, 4.0])
assert np.isclose(m, 2.5) and np.isclose(e, np.std([1, 2, 3, 4], ddof=1) / 2)
rng = np.random.default_rng(0)
x = rng.exponential(2.0, 400_000)
m, e = mc_mean(x)
assert abs(m - 2.0) < 4 * e, "the mean of Exp(scale=2) is 2"
assert abs(e - 2.0 / np.sqrt(len(x))) < 1e-4
```

:::solution
```python
import numpy as np

def mc_mean(samples):
    x = np.asarray(samples, dtype=float)
    return x.mean(), x.std(ddof=1) / np.sqrt(len(x))
```
`ddof=1` divides the sum of squared deviations by $N - 1$, giving an unbiased variance estimate. For independent
samples, the error of the mean is $\sigma/\sqrt N$; the test checks that the true value lies within four standard
errors, which happens with probability above 99.99 percent.
:::
:::

:::exercise [easy] Independent streams
Write `make_streams(root_seed, n)` that returns a list of `n` NumPy generators built from
`np.random.SeedSequence(root_seed).spawn(n)`.

```python starter
import numpy as np

def make_streams(root_seed, n):
    # your code here
    pass
```

```python tests
import numpy as np
a = make_streams(123, 4)
b = make_streams(123, 4)
assert len(a) == 4
assert all(x.random() == y.random() for x, y in zip(a, b)), "same root seed must give the same streams"
c = make_streams(123, 4)
first = [g.random(1000) for g in c]
assert all(abs(np.corrcoef(first[i], first[j])[0, 1]) < 0.15 for i in range(4) for j in range(i + 1, 4))
assert len({round(g.random(), 12) for g in make_streams(5, 50)}) == 50, "streams must differ"
```

:::solution
```python
import numpy as np

def make_streams(root_seed, n):
    return [np.random.default_rng(s) for s in np.random.SeedSequence(root_seed).spawn(n)]
```
`SeedSequence` hashes the root entropy together with each child's spawn key, so the children are well separated
even for consecutive or small root seeds. One number (the root seed) plus the stream index reproduces any worker's
random numbers exactly, which you want in your run's metadata.
:::
:::

:::exercise [medium] Blocking analysis
Write `blocking(x)` that returns the list of naive standard errors of the series and of its successively
pair-averaged versions (block sizes 1, 2, 4, ...), stopping when fewer than 32 values remain. If the length is odd,
drop the last value before averaging.

```python starter
import numpy as np

def blocking(x):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
phi, N = 0.9, 2**17
eta = rng.standard_normal(N)
x = np.empty(N); x[0] = 0
for t in range(1, N):
    x[t] = phi * x[t - 1] + eta[t]
errs = blocking(x)
assert len(errs) == 13, f"expected 13 levels, got {len(errs)}"
exact = np.sqrt((1 / (1 - phi**2)) * (1 + phi) / (1 - phi) / N)
assert errs[0] < 0.4 * exact, "the naive error should be far too small"
assert abs(errs[8] - exact) / exact < 0.25, f"plateau {errs[8]} vs exact {exact}"
iid = blocking(rng.standard_normal(4096))
assert max(iid) / min(iid) < 1.6, "independent data has no trend"
```

:::solution
```python
import numpy as np

def blocking(x):
    x = np.asarray(x, dtype=float)
    errs = []
    while len(x) >= 32:
        errs.append(x.std(ddof=1) / np.sqrt(len(x)))
        n = len(x) // 2
        x = 0.5 * (x[0:2 * n:2] + x[1:2 * n:2])
    return errs
```
Averaging pairs does not change the mean, but once blocks are longer than the correlation time the block means are
nearly independent, so their naive standard error becomes correct. For $\phi = 0.9$ the integrated autocorrelation
time is $(1 + \phi)/(2(1 - \phi)) = 9.5$, so block sizes of a few hundred are deep into the plateau. At the last
levels only a few dozen blocks remain and the estimate gets noisy, which is why you read the plateau, not the last
value.
:::
:::

:::exercise [medium] Metropolis in a double well
Write `metropolis(V, beta, n_steps, step, x0=0.0, seed=0)` that samples $p(x) \propto e^{-\beta V(x)}$ with random-walk
Metropolis (proposal $x' = x + \text{step}\cdot\xi$, $\xi$ uniform on $[-1, 1]$) and returns `(samples, acceptance_rate)`,
where `samples` has length `n_steps` and records the state after every step (repeated when a move is rejected).

```python starter
import numpy as np

def metropolis(V, beta, n_steps, step, x0=0.0, seed=0):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.integrate import quad
V = lambda x: (x**2 - 1) ** 2                  # double well with minima at +-1
beta = 3.0
Z = quad(lambda x: np.exp(-beta * V(x)), -4, 4)[0]
x2_exact = quad(lambda x: x**2 * np.exp(-beta * V(x)), -4, 4)[0] / Z
xs, acc = metropolis(V, beta, 200_000, 1.0, seed=1)
assert len(xs) == 200_000
assert 0.2 < acc < 0.9, f"acceptance rate {acc}"
assert abs(np.mean(xs[5000:]**2) - x2_exact) < 0.03, (np.mean(xs[5000:]**2), x2_exact)
assert abs(np.mean(xs[5000:])) < 0.1, "both wells must be visited equally"
```

:::hint
Keep the current energy; for each step draw the proposal, compute $\Delta = V(x') - V(x)$ and accept if
`rng.random() < np.exp(-beta * delta)` (this is automatically true when $\Delta < 0$). Append the current $x$ whether
or not the move was accepted.
:::

:::solution
```python
import numpy as np

def metropolis(V, beta, n_steps, step, x0=0.0, seed=0):
    rng = np.random.default_rng(seed)
    x, Vx = x0, V(x0)
    xs = np.empty(n_steps)
    xi = rng.uniform(-1, 1, n_steps)
    u = rng.random(n_steps)
    accepted = 0
    for t in range(n_steps):
        y = x + step * xi[t]
        Vy = V(y)
        if u[t] < np.exp(-beta * (Vy - Vx)):
            x, Vx = y, Vy
            accepted += 1
        xs[t] = x
    return xs, accepted / n_steps
```
Recording the old state after a rejection is essential: dropping rejected steps biases the averages towards
regions where moves are accepted. The step size trades acceptance against distance moved; with step 1.0 the chain
hops the barrier between the wells often enough at $\beta = 3$. At $\beta = 20$ it would get stuck in one well for
very long times, the situation that parallel tempering was invented for.
:::
:::

:::exercise [hard] Ising energy with a checkerboard sweep
Write `ising_energy_per_site(T, L=16, sweeps=3000, burn=500, seed=0)` that runs checkerboard Metropolis on an
$L \times L$ periodic Ising lattice ($J = 1$) started from all spins up, and returns the average energy per site
$\langle E\rangle/L^2$ over the sweeps after the burn-in, with $E = -\sum_{\langle ij\rangle}s_is_j$ (each bond counted once).

```python starter
import numpy as np

def ising_energy_per_site(T, L=16, sweeps=3000, burn=500, seed=0):
    # your code here
    pass
```

```python tests
import numpy as np
e_low = ising_energy_per_site(1.0)
assert abs(e_low + 2.0) < 0.01, f"near T = 0 the energy per site is -2, got {e_low}"
e2 = ising_energy_per_site(2.0)
assert abs(e2 - (-1.7455)) < 0.02, f"at T = 2.0 the exact infinite-lattice value is about -1.7455, got {e2}"
e5 = ising_energy_per_site(5.0)
assert -0.5 < e5 < -0.35, f"at T = 5 the energy per site is about -0.43, got {e5}"
```

:::hint
The energy is $-\sum_{\text{sites}} s\,(s_{\text{right}} + s_{\text{down}})$: two rolls count each bond exactly once.
Use the `sweep` function from the example (two masks, `np.roll` for the neighbour sum, `np.where` to flip).
:::

:::solution
```python
import numpy as np

def ising_energy_per_site(T, L=16, sweeps=3000, burn=500, seed=0):
    rng = np.random.default_rng(seed)
    beta = 1.0 / T
    s = np.ones((L, L), dtype=np.int64)
    I, J = np.indices((L, L))
    masks = [(I + J) % 2 == 0, (I + J) % 2 == 1]
    energies = []
    for n in range(sweeps):
        for mask in masks:
            nb = np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)
            flip = mask & (rng.random((L, L)) < np.exp(-2.0 * beta * s * nb))
            s = np.where(flip, -s, s)
        if n >= burn:
            E = -np.sum(s * (np.roll(s, 1, 0) + np.roll(s, 1, 1)))
            energies.append(E / L**2)
    return float(np.mean(energies))
```
Each site has two bonds "to the right and below", so $-\sum s(s_{\rightarrow} + s_{\downarrow})$ counts every bond once
and gives $-2$ per site in the ground state. At $T = 2.0$, below $T_c$, a $16 \times 16$ lattice is already close to
Onsager's infinite-lattice energy; near $T_c$ the finite-size corrections would be much larger. At high temperature
the energy approaches 0 like $-2\tanh(\beta)$.
:::
:::

:::exercise [hard] Sobol indices of the Ishigami function
The **Ishigami function** $f = \sin x_1 + 7\sin^2 x_2 + 0.1\,x_3^4\sin x_1$ with $x_i$ uniform on $[-\pi, \pi]$ is the
standard test case for sensitivity analysis; its exact first-order indices are $S_1 \approx 0.3139$, $S_2 \approx 0.4424$,
$S_3 = 0$. Write `first_order_sobol(f, d, n, seed=0)` that estimates all first-order indices of a function of `d`
inputs uniform on $[-\pi, \pi]$ with the pick-freeze estimator from the example. `f` takes an `(n, d)` array.

```python starter
import numpy as np

def first_order_sobol(f, d, n, seed=0):
    # your code here
    pass
```

```python tests
import numpy as np
ishigami = lambda X: np.sin(X[:, 0]) + 7 * np.sin(X[:, 1])**2 + 0.1 * X[:, 2]**4 * np.sin(X[:, 0])
S = first_order_sobol(ishigami, 3, 2**17)
assert len(S) == 3
assert np.allclose(S, [0.3139, 0.4424, 0.0], atol=0.03), S
lin = lambda X: 2 * X[:, 0] + X[:, 1]                  # additive: S = [4/5, 1/5]
assert np.allclose(first_order_sobol(lin, 2, 2**16), [0.8, 0.2], atol=0.03)
```

:::hint
Draw `A` and `B` of shape `(n, d)` uniformly on $[-\pi, \pi]$. Evaluate `yA = f(A)`, `yB = f(B)`, and
`var = np.var(np.concatenate([yA, yB]))`. For each `i`, copy `A`, replace column `i` by `B[:, i]`, and apply the
formula $S_i = \overline{y_B(y_{AB_i} - y_A)}/\text{var}$.
:::

:::solution
```python
import numpy as np

def first_order_sobol(f, d, n, seed=0):
    rng = np.random.default_rng(seed)
    A = rng.uniform(-np.pi, np.pi, (n, d))
    B = rng.uniform(-np.pi, np.pi, (n, d))
    yA, yB = f(A), f(B)
    var = np.var(np.concatenate([yA, yB]))
    S = []
    for i in range(d):
        ABi = A.copy()
        ABi[:, i] = B[:, i]
        S.append(np.mean(yB * (f(ABi) - yA)) / var)
    return np.array(S)
```
$AB_i$ shares only input $i$ with $B$, so $y_B$ and $y_{AB_i}$ are correlated exactly through the part of $f$ that
depends on $x_i$ alone, and the covariance $\text{Cov}(y_B, y_{AB_i}) = \text{Var}(\mathbb E[Y \mid X_i])$. Subtracting $y_A$
(independent of $y_B$) removes the mean without extra bias. The cost is $(d + 2)n$ model runs. For the Ishigami
function $S_3 = 0$ although $x_3$ matters: it acts only through its interaction with $x_1$, which **total-effect**
indices would reveal.
:::
:::

:::summary
- Monte Carlo estimates expectations with error $\sigma/\sqrt N$ in any dimension; report the mean with a standard error from the CLT.
- **Variance reduction** makes $\sigma$ small: importance sampling (essential for rare events), control variates (cheap correlated models, multilevel MC) and (scrambled) **quasi-Monte Carlo**, which approaches $1/N$ for smooth integrands.
- **MCMC** (Metropolis) samples Boltzmann distributions using only energy differences; detailed balance plus ergodicity give the right distribution. Checkerboard updates vectorise and parallelise lattice models.
- Correlated samples need the **integrated autocorrelation time** or **blocking**; naive errors can be ten times too small. Cluster moves and parallel tempering fight critical slowing down and trapping.
- At scale, Monte Carlo is embarrassingly parallel: independent streams from `SeedSequence.spawn` or counter-based generators, one reduction of sufficient statistics, recorded seeds for reproducibility.
- **UQ** propagates input distributions through a model; **Sobol indices** rank the inputs. Expensive models need multilevel MC or surrogates.
:::
