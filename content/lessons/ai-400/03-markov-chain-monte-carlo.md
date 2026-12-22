---
title: "Markov chain Monte Carlo"
minutes: 120
objectives:
  - "Explain why a Markov chain with the right stationary distribution lets you estimate posterior expectations"
  - "Derive and implement the Metropolis-Hastings algorithm and tune its proposal"
  - "Implement Gibbs sampling from full conditionals, including for the two-dimensional Ising model"
  - "Derive Hamiltonian Monte Carlo from Hamiltonian dynamics and the leapfrog integrator, and say when it beats random-walk proposals"
  - "Diagnose chains with trace plots, autocorrelation, effective sample size and R-hat"
---

Hydrogen diffuses through a metal membrane at a rate that follows the Arrhenius law, $D = D_0\,e^{-E_a/k_BT}$. You have eight
measurements of $\ln D$ between 300 K and 650 K, and you need the **activation energy** $E_a$ with an honest uncertainty, because a
reactor design depends on it. One measurement looks wrong: it sits far above the line through the others, perhaps because a
seal leaked. A least-squares fit is dragged towards it. A robust model with heavy-tailed noise would shrug it off, and a physical
prior should insist that $E_a > 0$. But then the posterior is no longer Gaussian, has no closed form, and the integrals of
lesson 1 cannot be done by hand. This lesson shows how to compute them anyway: build a random walk that wanders through parameter
space, spending time in each region in proportion to its posterior probability, and average along the walk. This is **Markov
chain Monte Carlo** (MCMC), invented by physicists at Los Alamos in 1953 to simulate liquids, and now the workhorse of Bayesian
statistics.

## Monte Carlo, and why a Markov chain

Almost every Bayesian quantity is an expectation under the posterior $\pi(\boldsymbol\theta) = p(\boldsymbol\theta \mid \mathcal D)$: a posterior mean
($f(\boldsymbol\theta) = \boldsymbol\theta$), a probability ($f$ an indicator), a predictive density ($f(\boldsymbol\theta) = p(y_* \mid \boldsymbol\theta)$). If you could
draw independent samples $\boldsymbol\theta^{(1)}, \dots, \boldsymbol\theta^{(S)} \sim \pi$, the **Monte Carlo estimate**

$$
\mathbb E_\pi[f] \approx \frac1S\sum_{s=1}^S f(\boldsymbol\theta^{(s)})
$$

would have standard error $\sigma_f/\sqrt S$, *whatever the dimension of $\boldsymbol\theta$*. That dimension-independence is why sampling
beats grids: a grid with 100 points per axis needs $10^{20}$ points in 10 dimensions.

The trouble is drawing the samples. You can evaluate the posterior only up to its normalising constant,
$\tilde\pi(\boldsymbol\theta) = p(\mathcal D \mid \boldsymbol\theta)p(\boldsymbol\theta)$, because the evidence is the very integral you cannot do. Methods
that produce independent samples (rejection sampling, importance sampling) need a proposal distribution close to $\pi$ everywhere,
which in high dimensions you never have.

MCMC gives up independence. It builds a Markov chain (math-420 lesson 4) whose **stationary distribution** is $\pi$, runs it, and
uses the visited states as correlated samples. A sufficient condition for $\pi$ to be stationary is **detailed balance**:

$$
\pi(\boldsymbol\theta)\,P(\boldsymbol\theta \to \boldsymbol\theta') = \pi(\boldsymbol\theta')\,P(\boldsymbol\theta' \to \boldsymbol\theta) \quad \text{for all } \boldsymbol\theta, \boldsymbol\theta'.
$$

Summing both sides over $\boldsymbol\theta$ gives $\sum_{\boldsymbol\theta}\pi(\boldsymbol\theta)P(\boldsymbol\theta \to \boldsymbol\theta') = \pi(\boldsymbol\theta')$, which is stationarity. If the chain
is also **ergodic** (it can reach every region and does not cycle periodically), then the **ergodic theorem** says chain averages
converge to $\mathbb E_\pi[f]$ from any starting point. The price of correlation is a larger error: the standard error becomes
$\sigma_f/\sqrt{S_{\text{eff}}}$, where the **effective sample size** $S_{\text{eff}}$ can be far smaller than $S$. Measuring it is part of
every honest MCMC analysis, and we do so below.

## The Metropolis-Hastings algorithm

From the current state $\boldsymbol\theta$, **Metropolis-Hastings** (MH) proposes $\boldsymbol\theta' \sim q(\boldsymbol\theta' \mid \boldsymbol\theta)$ and accepts it with probability

$$
a(\boldsymbol\theta \to \boldsymbol\theta') = \min\!\left(1,\ \frac{\tilde\pi(\boldsymbol\theta')\,q(\boldsymbol\theta \mid \boldsymbol\theta')}{\tilde\pi(\boldsymbol\theta)\,q(\boldsymbol\theta' \mid \boldsymbol\theta)}\right);
$$

otherwise the chain stays where it is (and the current state is recorded *again*). Only the ratio $\tilde\pi(\boldsymbol\theta')/\tilde\pi(\boldsymbol\theta)$
appears, so the unknown evidence cancels.

**Why it works.** For $\boldsymbol\theta' \ne \boldsymbol\theta$ the transition density is $P(\boldsymbol\theta \to \boldsymbol\theta') = q(\boldsymbol\theta' \mid \boldsymbol\theta)\,a(\boldsymbol\theta \to \boldsymbol\theta')$. Then

$$
\pi(\boldsymbol\theta)q(\boldsymbol\theta' \mid \boldsymbol\theta)a(\boldsymbol\theta \to \boldsymbol\theta') = \min\big(\pi(\boldsymbol\theta)q(\boldsymbol\theta' \mid \boldsymbol\theta),\ \pi(\boldsymbol\theta')q(\boldsymbol\theta \mid \boldsymbol\theta')\big),
$$

which is symmetric in $\boldsymbol\theta$ and $\boldsymbol\theta'$. So detailed balance holds. (Rejections only add probability to staying put, which
detailed balance does not constrain.)

With a symmetric proposal, such as the **random-walk** proposal $\boldsymbol\theta' = \boldsymbol\theta + \sigma\boldsymbol\epsilon$ with $\boldsymbol\epsilon \sim \mathcal N(\mathbf 0, I)$,
the $q$ terms cancel and you get the original **Metropolis** rule: always accept uphill moves, accept downhill moves with probability
$\tilde\pi(\boldsymbol\theta')/\tilde\pi(\boldsymbol\theta)$. Always work with $\log\tilde\pi$: accept if $\log u < \log\tilde\pi(\boldsymbol\theta') - \log\tilde\pi(\boldsymbol\theta)$ with
$u \sim \mathrm{Uniform}(0, 1)$.

**Tuning the step size** $\sigma$ is the main practical skill. Too small, and nearly every proposal is accepted but the chain crawls,
like a diffusing particle. Too large, and proposals land in regions of negligible probability and are rejected, so the chain
sticks. A widely used rule of thumb from the theory of Roberts, Gelman and Gilks (1997): for random-walk Metropolis in many
dimensions, aim for an acceptance rate around 0.23; in one dimension, around 0.44.

:::example A robust Arrhenius fit
**Problem.** Infer $E_a$ (in eV) from these measurements of $\ln D$ (with $D$ in square metres per second), allowing for outliers:

| $T$ (K) | 300 | 350 | 400 | 450 | 500 | 550 | 600 | 650 |
|---|---|---|---|---|---|---|---|---|
| $\ln D$ | −32.091 | −31.056 | −29.007 | −27.657 | −26.727 | −25.614 | −24.884 | −24.137 |

**Plan.** Model $\ln D_n = c - E_a\,u_n + \varepsilon_n$, where $u_n = 1/(k_BT_n) - \bar u$ is the centred inverse thermal energy, so that
the intercept $c$ is $\ln D$ at the mean of $u$ and is nearly uncorrelated with $E_a$. Give the noise a Student-t distribution with 3
degrees of freedom and scale 0.1, which has heavy tails and so tolerates outliers. Priors: $c \sim \mathcal N(-28, 10^2)$ and
$E_a \sim \mathcal N(0.5, 0.5^2)$ restricted to $E_a > 0$. Sample the posterior with random-walk Metropolis and compare with least squares.

**Solution.**

```python run
import numpy as np

kB = 8.617e-5                                     # Boltzmann constant, eV/K
T = np.array([300, 350, 400, 450, 500, 550, 600, 650.0])
y = np.array([-32.091, -31.056, -29.007, -27.657, -26.727, -25.614, -24.884, -24.137])
u = 1 / (kB * T); u = u - u.mean()

def log_post(theta):
    c, Ea = theta
    if Ea <= 0:
        return -np.inf                                        # the prior forbids it
    r = (y - (c - Ea * u)) / 0.1
    log_lik = -2.0 * np.sum(np.log1p(r**2 / 3))               # Student-t, 3 degrees of freedom, up to a constant
    log_prior = -0.5 * ((c + 28) / 10) ** 2 - 0.5 * ((Ea - 0.5) / 0.5) ** 2
    return log_lik + log_prior

def metropolis(log_p, x0, step, n, rng):
    x, lp = np.array(x0, float), log_p(x0)
    out, accepted = np.empty((n, len(x))), 0
    for i in range(n):
        prop = x + step * rng.normal(size=len(x))
        lp_prop = log_p(prop)
        if np.log(rng.random()) < lp_prop - lp:                # Metropolis rule, in log space
            x, lp, accepted = prop, lp_prop, accepted + 1
        out[i] = x                                             # a rejection repeats the current state
    return out, accepted / n

rng = np.random.default_rng(0)
chain, acc = metropolis(log_post, [-28.0, 0.5], step=np.array([0.05, 0.01]), n=30_000, rng=rng)
post = chain[5_000:]                                           # discard burn-in
Ea = post[:, 1]
print(f"acceptance rate {acc:.2f}")
print(f"posterior E_a = {Ea.mean():.3f} eV,  90% interval [{np.percentile(Ea, 5):.3f}, {np.percentile(Ea, 95):.3f}]")
slope = np.polyfit(u, y, 1)[0]
print(f"least squares E_a = {-slope:.3f} eV   (true value used to simulate the data: 0.450)")
```

1. The chain is started at a sensible guess, run for 30,000 steps, and the first 5,000 are discarded as **burn-in**, the stretch
   before the chain has forgotten its starting point.
2. With the step sizes shown, about half of the proposals are accepted, a reasonable rate for two dimensions.
3. The posterior mean of $E_a$ is about 0.44 eV, with a 90% interval of roughly 0.42 to 0.45 that contains the true 0.45. Least
   squares, dragged by the outlier at 300 K (which sits 1.5 above the line, so it flattens the fitted slope), gives about 0.40 eV,
   well outside that interval.

**Check.** The Student-t likelihood treats the 300 K point as a rare large error instead of bending the line to it: its log
density grows only logarithmically in the residual, where the Gaussian's grows quadratically. Rerun with a different seed and
starting point: the posterior summaries should agree to about two decimal places. If they
do not, the chain has not converged, the subject of the next section.
:::

## Is the chain any good? Diagnostics

An MCMC run always produces numbers. Whether they mean anything is a separate question, and you must check.

* **Trace plots.** Plot each parameter against iteration. A good chain looks like a "hairy caterpillar": stationary, rapidly mixing
  noise. Slow drifts, long flat stretches (stuck rejections) or jumps between levels (multiple modes) are warnings.
* **Burn-in.** Discard the start, before the trace settles.
* **Autocorrelation.** The **autocorrelation** at lag $k$, $\rho_k = \mathrm{corr}(f_t, f_{t+k})$, measures memory. The
  **integrated autocorrelation time** $\tau = 1 + 2\sum_{k \ge 1}\rho_k$ is the number of steps per effectively independent sample,
  and the **effective sample size** is $S_{\text{eff}} = S/\tau$. Estimating $\tau$ needs care, because estimated $\rho_k$ at large lags are
  pure noise; a standard fix (Geyer's initial sequence) sums lags only until consecutive pairs $\rho_k + \rho_{k+1}$ turn negative.
* **Several chains.** Run 4 or more chains from dispersed starting points. The **potential scale reduction** $\hat R$ (Gelman and
  Rubin) compares the variance between chains with the variance within them; values above about 1.01 mean the chains have not
  yet agreed.

```python run
import numpy as np

def autocorr(x):
    """Autocorrelation at all lags, via the FFT (O(n log n))."""
    x = np.asarray(x, float) - np.mean(x)
    n = len(x)
    f = np.fft.rfft(x, 2 * n)
    acf = np.fft.irfft(f * np.conj(f))[:n]
    return acf / acf[0]

def ess(x):
    """Effective sample size, summing autocorrelation pairs until they turn negative (Geyer)."""
    rho = autocorr(x)
    tau, k = 1.0, 1
    while k + 1 < len(rho) and rho[k] + rho[k + 1] > 0:
        tau += 2 * (rho[k] + rho[k + 1])
        k += 2
    return len(x) / tau

def rhat(chains):
    """Gelman-Rubin potential scale reduction for an (m, n) array of m chains."""
    m, n = chains.shape
    W = chains.var(axis=1, ddof=1).mean()
    B = n * chains.mean(axis=1).var(ddof=1)
    return np.sqrt(((n - 1) / n * W + B / n) / W)

# Random-walk Metropolis on a standard normal, with three step sizes.
rng = np.random.default_rng(1)
for step in (0.1, 2.4, 20.0):
    chains = np.empty((4, 20_000))
    for c in range(4):
        x, acc = rng.normal() * 5, 0                 # dispersed starts
        for i in range(20_000):
            prop = x + step * rng.normal()
            if np.log(rng.random()) < 0.5 * (x * x - prop * prop):
                x, acc = prop, acc + 1
            chains[c, i] = x
    kept = chains[:, 2_000:]
    print(f"step {step:5}: acceptance {acc / 20_000:.2f}   ESS of 18,000 = {ess(kept[0]):7.0f}"
          f"   R-hat = {rhat(kept):.3f}   mean = {kept.mean():+.3f}")
```

The middle step size gives an acceptance rate near 0.44 and the most effective samples, about 4,000 of 18,000. Both extremes
waste most of their computing: the tiny step accepts almost everything yet gives only about 60 effective samples, and its mean is
the furthest from the true 0. Its $\hat R$ is also the largest, but still below the usual 1.01 alarm, which is why you should
always look at the ESS as well.

## Gibbs sampling

Random-walk proposals ignore the structure of the model. **Gibbs sampling** uses it. Cycle through the variables (or blocks of
variables) and redraw each from its **full conditional**, its distribution given the current values of all the others:

$$
\theta_j \sim \pi(\theta_j \mid \boldsymbol\theta_{-j}).
$$

This is MH with the full conditional as the proposal, and the acceptance probability is always exactly 1 (substitute
$q(\theta_j' \mid \boldsymbol\theta) = \pi(\theta_j' \mid \boldsymbol\theta_{-j})$ into the MH ratio and everything cancels). It needs no tuning, but it needs full
conditionals you can sample. Two things make them easy:

1. **Markov blankets** (lesson 1). The full conditional of a variable depends only on its blanket, so each update is local.
2. **Conjugacy.** In conjugate models each full conditional is a standard distribution. For data $x_n \sim \mathcal N(\mu, 1/\tau)$ with
   priors $\mu \sim \mathcal N(\mu_0, 1/\kappa_0)$ and precision $\tau \sim \mathrm{Gamma}(a_0, b_0)$, the full conditionals are
   $\mu \mid \tau \sim \mathcal N\big(\frac{\kappa_0\mu_0 + \tau\sum_n x_n}{\kappa_0 + N\tau}, \frac{1}{\kappa_0 + N\tau}\big)$ and
   $\tau \mid \mu \sim \mathrm{Gamma}\big(a_0 + \frac N2, b_0 + \frac12\sum_n(x_n - \mu)^2\big)$.

Gibbs sampling's weakness is strong correlation: if two variables are tightly coupled, updating one at a time with the other
held fixed takes tiny steps along the ridge between them. Updating correlated variables together as a **block** cures this.

:::example The two-dimensional Ising model
**Problem.** Estimate the mean absolute magnetisation per spin of the $L \times L$ Ising model ($J = 1$, $h = 0$, periodic boundaries)
as a function of temperature, and locate the phase transition.

**Plan.** The full conditional of one spin depends only on its four neighbours (its Markov blanket). With local field
$h_i = J\sum_{j \in \mathrm{nb}(i)} s_j$, the two values have energies $\mp h_i$, so

$$
p(s_i = +1 \mid \text{rest}) = \frac{e^{\beta h_i}}{e^{\beta h_i} + e^{-\beta h_i}} = \frac{1}{1 + e^{-2\beta h_i}} .
$$

This Gibbs update is called the **heat-bath** algorithm. Colour the lattice like a chessboard: black sites have only white
neighbours, so all black spins can be updated at once, then all white ones (a **checkerboard** sweep). Compare with Onsager's exact
result, $\langle|m|\rangle = (1 - \sinh^{-4}(2/T))^{1/8}$ below $T_c = 2/\ln(1 + \sqrt2) \approx 2.269$ and 0 above, for an infinite lattice.

**Solution.**

```python run
import numpy as np

def heat_bath_sweeps(s, beta, sweeps, rng):
    L = s.shape[0]
    black = (np.add.outer(np.arange(L), np.arange(L)) % 2) == 0
    mags = []
    for _ in range(sweeps):
        for mask in (black, ~black):
            field = np.roll(s, 1, 0) + np.roll(s, -1, 0) + np.roll(s, 1, 1) + np.roll(s, -1, 1)
            p_up = 1 / (1 + np.exp(-2 * beta * field))
            new = np.where(rng.random(s.shape) < p_up, 1, -1)
            s = np.where(mask, new, s)
        mags.append(abs(s.mean()))
    return s, np.array(mags)

def onsager(T):
    Tc = 2 / np.log(1 + np.sqrt(2))
    return (1 - np.sinh(2 / T) ** -4) ** 0.125 if T < Tc else 0.0

rng = np.random.default_rng(0)
L = 32
s = np.ones((L, L), int)                                # start ordered, then warm up step by step
print(" T     <|m|> (MCMC)   exact (infinite lattice)")
for T in (1.5, 2.0, 2.2, 2.3, 2.5, 3.0, 4.0):
    s, _ = heat_bath_sweeps(s, 1 / T, 300, rng)         # burn-in at this temperature
    s, m = heat_bath_sweeps(s, 1 / T, 1500, rng)
    print(f"{T:4.1f}   {m.mean():.3f}          {onsager(T):.3f}")
```

1. At low temperature the spins align and $\langle|m|\rangle$ is close to Onsager's value.
2. Near $T_c$ the magnetisation falls steeply; from about $T = 2.5$ upwards it is small.
3. Each temperature starts from the previous one's final state, which shortens burn-in.

**Check.** On a finite lattice the transition is rounded: above $T_c$, $\langle|m|\rangle$ is not zero but shrinks like $L^{-1}$ or so,
and right at $T_c$ Onsager's curve has an infinite slope the simulation cannot follow. Near $T_c$ the chain also mixes slowly
(**critical slowing down**): clusters of aligned spins are large and single-spin updates take a long time to flip them. Cluster
algorithms such as Swendsen-Wang and Wolff, which flip whole clusters in one move, were invented to fix exactly this.
:::

## Hamiltonian Monte Carlo

Random-walk proposals move a distance of order $\sigma$ per step, and to keep the acceptance rate up in $d$ dimensions $\sigma$ must
shrink like $d^{-1/2}$. Exploring a distribution of width 1 then takes of order $d$ steps (a random walk needs $(\text{distance}/\sigma)^2$
steps). Worse, along a narrow ridge the step must match the narrowest direction. **Hamiltonian Monte Carlo** (HMC), introduced
for lattice field theory by Duane, Kennedy, Pendleton and Roweth (1987), uses gradients to make long, directed moves that are still
accepted with high probability.

**The physics.** Treat $U(\boldsymbol\theta) = -\log\tilde\pi(\boldsymbol\theta)$ as a potential energy and give the parameters fictitious **momenta**
$\mathbf p \sim \mathcal N(\mathbf 0, I)$, with kinetic energy $K(\mathbf p) = \frac12\mathbf p^\top\mathbf p$. The joint density
$\pi(\boldsymbol\theta, \mathbf p) \propto e^{-H(\boldsymbol\theta, \mathbf p)}$, with **Hamiltonian** $H = U + K$, has $\pi(\boldsymbol\theta)$ as its marginal. Hamilton's
equations,

$$
\frac{d\boldsymbol\theta}{dt} = \frac{\partial H}{\partial\mathbf p} = \mathbf p, \qquad \frac{d\mathbf p}{dt} = -\frac{\partial H}{\partial\boldsymbol\theta} = -\nabla U(\boldsymbol\theta),
$$

move a ball across the landscape: it speeds up going downhill into high-probability regions and slows going up. The exact flow
conserves $H$ (so every move would be accepted), preserves volume in phase space (Liouville's theorem) and is time-reversible.
Together these make it leave $\pi(\boldsymbol\theta, \mathbf p)$ invariant.

**The integrator.** We cannot solve the equations exactly, so we use the **leapfrog** scheme with step $\epsilon$:

$$
\mathbf p \leftarrow \mathbf p - \tfrac\epsilon2\nabla U(\boldsymbol\theta), \qquad \boldsymbol\theta \leftarrow \boldsymbol\theta + \epsilon\,\mathbf p, \qquad \mathbf p \leftarrow \mathbf p - \tfrac\epsilon2\nabla U(\boldsymbol\theta),
$$

repeated $L$ times (consecutive half-steps of $\mathbf p$ merge into full steps). Leapfrog is **symplectic**: it preserves volume exactly
and is reversible (negate $\mathbf p$ and run it again to come back), but it conserves $H$ only approximately, with error of order
$\epsilon^2$. A Metropolis test on the change in $H$ corrects that error exactly.

**One HMC iteration:**

1. Draw fresh momentum $\mathbf p \sim \mathcal N(\mathbf 0, I)$.
2. Run $L$ leapfrog steps from $(\boldsymbol\theta, \mathbf p)$ to $(\boldsymbol\theta', \mathbf p')$.
3. Accept $\boldsymbol\theta'$ with probability $\min(1, e^{H(\boldsymbol\theta, \mathbf p) - H(\boldsymbol\theta', \mathbf p')})$.

The proposal (leapfrog then negate momentum) is a deterministic, volume-preserving involution, so the proposal densities cancel in the MH
ratio and only the energy change remains. Because energy errors stay small even for long trajectories, HMC can move a long way and
still be accepted: in $d$ dimensions its cost per independent sample grows only like $d^{1/4}$ in favourable cases, against $d$ for
the random walk.

:::example HMC against a random walk on a narrow ridge
**Problem.** Sample a two-dimensional Gaussian with correlation 0.98 (a long, thin ellipse, like the posterior of an uncentred
Arrhenius fit) and compare random-walk Metropolis with HMC by effective samples per gradient-or-density evaluation.

**Plan.** $U(\boldsymbol\theta) = \frac12\boldsymbol\theta^\top\Sigma^{-1}\boldsymbol\theta$, so $\nabla U = \Sigma^{-1}\boldsymbol\theta$. Give the random walk a step of 0.25, a little more than the standard deviation along the narrow axis, $\sqrt{1 - 0.98} \approx 0.14$;
give HMC $\epsilon = 0.1$ and $L = 20$ steps, so a trajectory has length 2, comparable with the long axis of the ellipse. Measure
the ESS of the first coordinate, whose slow direction is the hard one.

**Solution.**

```python run
import numpy as np

def autocorr(x):
    x = np.asarray(x, float) - np.mean(x); n = len(x)
    f = np.fft.rfft(x, 2 * n); a = np.fft.irfft(f * np.conj(f))[:n]
    return a / a[0]

def ess(x):
    rho, tau, k = autocorr(x), 1.0, 1
    while k + 1 < len(rho) and rho[k] + rho[k + 1] > 0:
        tau += 2 * (rho[k] + rho[k + 1]); k += 2
    return len(x) / tau

rho = 0.98
P = np.linalg.inv(np.array([[1, rho], [rho, 1]]))     # precision matrix
U = lambda th: 0.5 * th @ P @ th
grad_U = lambda th: P @ th
rng = np.random.default_rng(0)

def rw_metropolis(n, step):
    th, out, acc = np.zeros(2), np.empty((n, 2)), 0
    for i in range(n):
        prop = th + step * rng.normal(size=2)
        if np.log(rng.random()) < U(th) - U(prop):
            th, acc = prop, acc + 1
        out[i] = th
    return out, acc / n

def hmc(n, eps, L):
    th, out, acc = np.zeros(2), np.empty((n, 2)), 0
    for i in range(n):
        p = rng.normal(size=2)
        H0 = U(th) + 0.5 * p @ p
        q = th.copy()
        p = p - 0.5 * eps * grad_U(q)                  # half step in momentum
        for step in range(L):
            q = q + eps * p                            # full step in position
            if step < L - 1:
                p = p - eps * grad_U(q)                # full step in momentum
        p = p - 0.5 * eps * grad_U(q)                  # final half step
        if np.log(rng.random()) < H0 - (U(q) + 0.5 * p @ p):
            th, acc = q, acc + 1
        out[i] = th
    return out, acc / n

rw, a_rw = rw_metropolis(100_000, 0.25)
hm, a_hm = hmc(5_000, 0.1, 20)
print(f"random walk: acceptance {a_rw:.2f}, ESS {ess(rw[:, 0]):6.0f} from 100,000 evaluations"
      f"  -> {ess(rw[:, 0]) / 100_000:.4f} per evaluation")
print(f"HMC:         acceptance {a_hm:.2f}, ESS {ess(hm[:, 0]):6.0f} from {5_000 * 20:,} gradients"
      f"   -> {ess(hm[:, 0]) / 100_000:.4f} per gradient")
print("sample correlation (RW, HMC):", np.corrcoef(rw.T)[0, 1].round(3), np.corrcoef(hm.T)[0, 1].round(3))
```

1. The random walk must use a step about the width of the ellipse's narrow axis, so it creeps along the long axis; about half its
   proposals are accepted, yet 100,000 steps give only a few hundred effective samples.
2. HMC's trajectories follow the ridge, and about 95% of them are accepted.
3. Per unit of computation (counting one gradient as about one density evaluation), HMC gives roughly eight times more effective
   samples here, and the gap widens rapidly with dimension.

**Check.** Both samplers reproduce the correlation 0.98. HMC's main failure mode is a step size $\epsilon$ that is too large for the
stiffest direction: the leapfrog becomes unstable (for a Gaussian, once $\epsilon$ exceeds twice the narrowest standard deviation) and
acceptance collapses. Try $\epsilon = 0.3$ to see it.
:::

**Tuning HMC.** The step size is usually adapted during burn-in to reach an acceptance rate around 0.65 to 0.8. The trajectory
length is harder: too short and HMC degenerates into a random walk, too long and it wastes computation by U-turning. The
**No-U-Turn Sampler** (NUTS) of Hoffman and Gelman (2014) builds trajectories until they start to double back, and is the default in
the probabilistic programming systems Stan, PyMC and NumPyro. A **mass matrix** (the covariance of $\mathbf p$) set to an estimate of the
posterior's inverse covariance rescales the problem so that all directions look alike.

## A field guide to samplers

| Sampler | Needs | Strength | Weakness |
|---|---|---|---|
| Random-walk Metropolis | $\log\tilde\pi$ | simplest; works for any target | scales badly with dimension and correlation |
| Gibbs | sampleable full conditionals | no tuning; exploits conjugacy and sparsity | slow on strongly correlated variables |
| HMC / NUTS | $\nabla\log\tilde\pi$ | long moves; the standard for continuous posteriors | needs gradients; struggles with discrete variables and funnels |
| Langevin (MALA) | $\nabla\log\tilde\pi$ | one gradient step plus noise per proposal | between random walk and HMC |
| Parallel tempering | several chains at different temperatures | crosses between separated modes | more chains to run |

The **Langevin** family deserves a note because it returns in lesson 7. The Langevin proposal
$\boldsymbol\theta' = \boldsymbol\theta + \frac{\epsilon^2}{2}\nabla\log\tilde\pi(\boldsymbol\theta) + \epsilon\,\boldsymbol\xi$, with $\boldsymbol\xi \sim \mathcal N(\mathbf 0, I)$, is a discretised
overdamped diffusion whose stationary distribution is $\pi$; with an MH correction it is MALA. Diffusion models generate images by
running exactly this kind of dynamics with a *learned* gradient of the log density.

No sampler handles **multimodality** well by local moves alone: a chain in one mode may never find another separated by a region
of tiny probability, and every diagnostic computed within one chain will look fine. **Parallel tempering** (replica exchange) runs
copies at a ladder of temperatures $\tilde\pi^{1/T}$, where hot copies cross barriers easily, and swaps states between neighbouring
temperatures with an MH test; physicists use it for spin glasses and protein folding.

:::warning Common mistakes
1. **Dropping rejected states.** When a proposal is rejected, the current state must be recorded again. Keeping only accepted
   states biases the sample towards wherever proposals are easy to accept.
2. **Forgetting the Hastings correction.** With an asymmetric proposal (for example, a log-normal step for a positive parameter), the
   ratio $q(\boldsymbol\theta \mid \boldsymbol\theta')/q(\boldsymbol\theta' \mid \boldsymbol\theta)$ is required. Similarly, if you sample a transformed variable such as $\log\sigma$,
   include the Jacobian in the target density.
3. **Judging convergence by acceptance rate.** A good acceptance rate says nothing about whether the chain has explored the whole
   posterior. Use several chains, $\hat R$ and the ESS.
4. **Reporting $S$ instead of $S_{\text{eff}}$.** "10,000 samples" with $\tau = 500$ is 20 independent samples. Report Monte Carlo
   standard errors computed from the ESS.
5. **Thinning to save accuracy.** Keeping every 10th sample reduces storage, not error: it throws information away. Thin only when
   storage or post-processing is the bottleneck.
6. **Comparing densities instead of log densities.** Posterior densities overflow or underflow easily; compute $\log\tilde\pi$ and compare
   its differences with $\log u$.
:::

:::quiz Quick check
- q: "Why can Metropolis-Hastings sample a posterior whose normalising constant (the evidence) is unknown?"
  options: ['The evidence is always 1 for a posterior', 'It estimates the evidence during burn-in', 'Proposals are drawn from the prior, which is normalised', 'The acceptance probability depends only on a ratio of target densities, so the constant cancels']
  answer: D
  solution: |
    1. The acceptance probability involves $\tilde\pi(\theta')/\tilde\pi(\theta)$.
    2. Any constant factor appears in both numerator and denominator and cancels: **D**.
    3. B is false (MH never estimates it); C is false (proposals are usually local moves); A confuses the posterior's total mass, which is 1, with the evidence $p(\mathcal D)$, which is not.
- q: "A random-walk Metropolis chain in 1D has acceptance rate 0.98. What is the most likely problem?"
  options: ['The step size is far too large', 'The step size is far too small, so the chain moves slowly', 'The target is multimodal', 'The chain has converged perfectly']
  answer: B
  solution: |
    1. Tiny steps land almost where the chain already is, where the density is nearly the same, so almost all are accepted.
    2. But each move is tiny, so autocorrelation is huge and the ESS small: **B**.
    3. A would give a low acceptance rate. C cannot be read off the acceptance rate. D is wrong: high acceptance is not evidence of good mixing.
- q: "Which statements about Hamiltonian Monte Carlo are true? Select all that apply."
  type: multi
  options: ['The leapfrog integrator preserves phase-space volume exactly', 'The leapfrog integrator conserves the Hamiltonian exactly', 'A Metropolis test on the energy change corrects the integration error', 'It needs the gradient of the log target density']
  answer: [A, C, D]
  solution: |
    1. A is true: leapfrog is symplectic, so volume is preserved and the Jacobian in the acceptance ratio is 1.
    2. B is false: the energy error is of order $\epsilon^2$; only the exact flow conserves $H$.
    3. C is true: accepting with probability $\min(1, e^{-\Delta H})$ makes the chain exact despite the error.
    4. D is true: each leapfrog step uses $\nabla U = -\nabla\log\tilde\pi$.
- q: "A Gibbs sampler for (x, y) from a bivariate normal with correlation 0.999 mixes very slowly. The best fix is"
  options: ['Discard more burn-in', 'Run the same sampler with a larger step size', 'Sample x and y jointly as one block', 'Thin the chain by a factor of 100']
  answer: C
  solution: |
    1. One-at-a-time updates move parallel to the axes, so along a thin diagonal ridge each move is tiny.
    2. Drawing $(x, y)$ together from their joint conditional (here, the target itself) removes the problem: **C**.
    3. B: Gibbs has no step size. A and D do not change how fast the chain explores; thinning only discards samples.
:::

## Exercises

:::exercise [easy] The Metropolis-Hastings acceptance probability
Write `mh_accept_prob(logp_cur, logp_prop, logq_fwd, logq_back)` returning the MH acceptance probability for a move, given the
log target at the current and proposed states, $\log q(\theta' \mid \theta)$ (forward) and $\log q(\theta \mid \theta')$ (backward). Compute it
in log space and handle `-inf` target values.

```python starter
import numpy as np

def mh_accept_prob(logp_cur, logp_prop, logq_fwd, logq_back):
    pass
```

```python tests
import numpy as np
assert mh_accept_prob(0.0, 1.0, 0.0, 0.0) == 1.0, "uphill with a symmetric proposal: always accept"
assert abs(mh_accept_prob(0.0, -1.0, 0.0, 0.0) - np.exp(-1)) < 1e-12
assert abs(mh_accept_prob(0.0, 0.0, np.log(0.5), np.log(0.25)) - 0.5) < 1e-12, "Hastings correction"
assert mh_accept_prob(-3.0, -np.inf, 0.0, 0.0) == 0.0, "a proposal outside the support is never accepted"
assert mh_accept_prob(-1000.0, -1001.0, 0.0, 0.0) > 0.36, "work with log differences, not raw densities"
```

:::solution
```python
import numpy as np

def mh_accept_prob(logp_cur, logp_prop, logq_fwd, logq_back):
    log_ratio = (logp_prop + logq_back) - (logp_cur + logq_fwd)
    return float(np.exp(min(0.0, log_ratio)))
```
The ratio is $\tilde\pi(\theta')q(\theta \mid \theta')/(\tilde\pi(\theta)q(\theta' \mid \theta))$; capping its log at 0 before exponentiating gives
$\min(1, \cdot)$ without overflow. A `-inf` target makes the log ratio `-inf` and the probability 0. With raw densities,
$e^{-1000}$ underflows to 0 and the ratio would be `nan`.
:::
:::

:::exercise [easy] Energy change of a spin flip
For a periodic $L \times L$ Ising lattice `s` of $\pm 1$ values with energy $E = -J\sum_{\langle ij\rangle}s_is_j - h\sum_i s_i$, write
`delta_E(s, i, j, J, h)` returning $E(\text{after flipping } s_{ij}) - E(\text{before})$ without recomputing the whole energy.

```python starter
import numpy as np

def delta_E(s, i, j, J, h):
    pass
```

```python tests
import numpy as np
def energy(s, J, h):
    return -J * np.sum(s * np.roll(s, 1, 0) + s * np.roll(s, 1, 1)) - h * s.sum()
rng = np.random.default_rng(0)
for _ in range(50):
    L = rng.integers(3, 7)
    s = rng.choice([-1, 1], size=(L, L))
    i, j = rng.integers(0, L, 2)
    J, h = rng.normal(), rng.normal()
    t = s.copy(); t[i, j] *= -1
    assert np.isclose(delta_E(s, i, j, J, h), energy(t, J, h) - energy(s, J, h))
s = np.ones((4, 4), int)
assert delta_E(s, 0, 0, 1.0, 0.0) == 8.0
```

:::solution
```python
import numpy as np

def delta_E(s, i, j, J, h):
    L = s.shape[0]
    nb = s[(i + 1) % L, j] + s[(i - 1) % L, j] + s[i, (j + 1) % L] + s[i, (j - 1) % L]
    return 2 * s[i, j] * (J * nb + h)
```
Only the four bonds touching the site and its own field term change. Each changes sign, so the energy changes by twice their
current contribution: $\Delta E = 2s_{ij}(J\sum_{\text{nb}}s + h)$. This $O(1)$ update is what makes Metropolis simulations of
lattices fast. In a fully aligned lattice, flipping one spin breaks four bonds, costing $8J$.
:::
:::

:::exercise [medium] A random-walk Metropolis sampler
Write `metropolis(log_p, x0, step, n, seed)` for a scalar target: return `(samples, acceptance_rate)` with `samples` a NumPy array
of length `n` that records the current state after every proposal (accepted or not).

```python starter
import numpy as np

def metropolis(log_p, x0, step, n, seed=0):
    pass
```

```python tests
import numpy as np
log_p = lambda x: -0.5 * ((x - 3.0) / 2.0) ** 2
xs, acc = metropolis(log_p, 0.0, 5.0, 60_000, seed=1)
assert xs.shape == (60_000,)
assert 0.3 < acc < 0.6, acc
kept = xs[5_000:]
assert abs(kept.mean() - 3.0) < 0.15, kept.mean()
assert abs(kept.std() - 2.0) < 0.15, kept.std()
# Records repeated states on rejection: count of distinct consecutive values matches acceptances
moves = np.count_nonzero(np.diff(xs))
assert abs(moves / (len(xs) - 1) - acc) < 0.01
# Truncated target: exponential distribution on x > 0
log_e = lambda x: -x if x > 0 else -np.inf
xs, _ = metropolis(log_e, 1.0, 1.5, 60_000, seed=2)
assert xs.min() > 0 and abs(xs[5000:].mean() - 1.0) < 0.1
```

:::solution
```python
import numpy as np

def metropolis(log_p, x0, step, n, seed=0):
    rng = np.random.default_rng(seed)
    x, lp = float(x0), log_p(x0)
    out, acc = np.empty(n), 0
    for i in range(n):
        prop = x + step * rng.normal()
        lp_prop = log_p(prop)
        if np.log(rng.random()) < lp_prop - lp:
            x, lp, acc = prop, lp_prop, acc + 1
        out[i] = x
    return out, acc / n
```
Caching `lp` halves the number of target evaluations. For the $\mathcal N(3, 2^2)$ target a step of 5 (2.5 standard deviations) gives
an acceptance near 0.4, close to the one-dimensional optimum. Returning `-inf` outside the support handles truncation: such
proposals are always rejected.
:::
:::

:::exercise [medium] Gibbs sampling a bivariate normal
For $(x, y)$ standard normal with correlation $\rho$, the full conditionals are $x \mid y \sim \mathcal N(\rho y, 1 - \rho^2)$ and
$y \mid x \sim \mathcal N(\rho x, 1 - \rho^2)$. Write `gibbs_bvn(rho, n, seed)` returning an `(n, 2)` array of samples (one row per full
sweep, starting from $(0, 0)$).

```python starter
import numpy as np

def gibbs_bvn(rho, n, seed=0):
    pass
```

```python tests
import numpy as np
S = gibbs_bvn(0.8, 50_000, seed=0)
assert S.shape == (50_000, 2)
assert abs(np.corrcoef(S.T)[0, 1] - 0.8) < 0.02
assert np.allclose(S.var(0), 1.0, atol=0.05)
# Lag-1 autocorrelation of x is rho^2 for this sampler
x = S[:, 0] - S[:, 0].mean()
lag1 = (x[1:] @ x[:-1]) / (x @ x)
assert abs(lag1 - 0.64) < 0.03, lag1
```

:::solution
```python
import numpy as np

def gibbs_bvn(rho, n, seed=0):
    rng = np.random.default_rng(seed)
    sd = np.sqrt(1 - rho**2)
    x = y = 0.0
    out = np.empty((n, 2))
    for i in range(n):
        x = rho * y + sd * rng.normal()
        y = rho * x + sd * rng.normal()
        out[i] = x, y
    return out
```
These conditionals are the Schur-complement formula of lesson 2. One sweep maps $x_t$ to $x_{t+1} = \rho^2 x_t + \text{noise}$, an
autoregression with coefficient $\rho^2$, so the lag-1 autocorrelation is $\rho^2$ and the autocorrelation time is
$(1 + \rho^2)/(1 - \rho^2)$: 4.6 for $\rho = 0.8$ but about 1,000 for $\rho = 0.999$. That is the correlated-variables weakness of Gibbs
sampling in one formula.
:::
:::

:::exercise [hard] Effective sample size
Write `ess(x)` returning the effective sample size of a 1D chain, using FFT autocorrelations and Geyer's rule: sum consecutive
pairs $\rho_k + \rho_{k+1}$ ($k = 1, 3, 5, \dots$) while the pair sum is positive, with $\tau = 1 + 2\sum(\text{pair sums})$ and
$\mathrm{ESS} = n/\tau$. Test it on an AR(1) process $x_t = \varphi x_{t-1} + \xi_t$, whose true $\tau$ is $(1 + \varphi)/(1 - \varphi)$.

```python starter
import numpy as np

def ess(x):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
for phi in (0.0, 0.5, 0.9):
    n = 200_000
    xi = rng.normal(size=n)
    x = np.empty(n); x[0] = xi[0]
    for t in range(1, n):
        x[t] = phi * x[t - 1] + xi[t]
    tau = (1 + phi) / (1 - phi)
    assert abs(ess(x) - n / tau) / (n / tau) < 0.1, (phi, ess(x), n / tau)
assert ess(np.repeat(rng.normal(size=1000), 10)) < 1500, "a chain that repeats each value 10 times has about 1000 effective samples"
```

:::hint
Autocorrelation by FFT: subtract the mean, zero-pad to length $2n$, take `rfft`, multiply by its conjugate, take `irfft`, keep the
first $n$ values and divide by the lag-0 value. Then loop over $k = 1, 3, 5, \dots$.
:::

:::solution
```python
import numpy as np

def ess(x):
    x = np.asarray(x, float) - np.mean(x)
    n = len(x)
    f = np.fft.rfft(x, 2 * n)
    rho = np.fft.irfft(f * np.conj(f))[:n]
    rho = rho / rho[0]
    tau, k = 1.0, 1
    while k + 1 < n:
        pair = rho[k] + rho[k + 1]
        if pair <= 0:
            break
        tau += 2 * pair
        k += 2
    return n / tau
```
Zero-padding to $2n$ turns the FFT's circular correlation into the ordinary one. Summing all estimated $\rho_k$ would add noise
from thousands of meaningless large lags; Geyer showed that for reversible chains the pair sums are positive and decreasing, so
stopping at the first non-positive pair is a safe, nearly unbiased cut-off. For an AR(1) chain $\rho_k = \varphi^k$, and the formula
gives $\tau = 1 + 2\varphi/(1 - \varphi) = (1 + \varphi)/(1 - \varphi)$.
:::
:::

:::exercise [hard] Hamiltonian Monte Carlo
Write `hmc(log_p, grad_log_p, x0, eps, L, n, seed)` returning `(samples, acceptance_rate)` for a target on $\mathbb R^d$, with unit
mass matrix, `L` leapfrog steps of size `eps` per iteration and one Metropolis test per trajectory.

```python starter
import numpy as np

def hmc(log_p, grad_log_p, x0, eps, L, n, seed=0):
    pass
```

```python tests
import numpy as np
Sigma = np.array([[1.0, 0.9], [0.9, 1.0]])
P = np.linalg.inv(Sigma)
mu = np.array([1.0, -2.0])
log_p = lambda x: -0.5 * (x - mu) @ P @ (x - mu)
grad = lambda x: -P @ (x - mu)
S, acc = hmc(log_p, grad, np.zeros(2), 0.15, 15, 4000, seed=0)
assert S.shape == (4000, 2) and acc > 0.8, acc
kept = S[500:]
assert np.allclose(kept.mean(0), mu, atol=0.1), kept.mean(0)
assert np.allclose(np.cov(kept.T), Sigma, atol=0.12), np.cov(kept.T)
# a heavy-tailed, non-Gaussian target: product of two Student-t(5) densities
lp = lambda x: -3.0 * np.sum(np.log1p(x**2 / 5))
gr = lambda x: -6.0 * x / (5 + x**2)
S, acc = hmc(lp, gr, np.zeros(2), 0.3, 10, 6000, seed=1)
assert abs(np.var(S[500:, 0]) - 5 / 3) < 0.35, np.var(S[500:, 0])
```

:::hint
Per iteration: draw $\mathbf p \sim \mathcal N(0, I)$; record $H_0 = -\log p(\mathbf x) + \frac12\mathbf p^\top\mathbf p$; half step
$\mathbf p \mathrel{+}= \frac\epsilon2\nabla\log p$; then $L$ times: $\mathbf x \mathrel{+}= \epsilon\mathbf p$ and (except after the last
position step) $\mathbf p \mathrel{+}= \epsilon\nabla\log p$; final half step; accept if $\log u < H_0 - H_1$. Note the sign: $\nabla U = -\nabla\log p$.
:::

:::solution
```python
import numpy as np

def hmc(log_p, grad_log_p, x0, eps, L, n, seed=0):
    rng = np.random.default_rng(seed)
    x = np.array(x0, float)
    out, acc = np.empty((n, len(x))), 0
    for i in range(n):
        p = rng.normal(size=len(x))
        H0 = -log_p(x) + 0.5 * p @ p
        q = x.copy()
        p = p + 0.5 * eps * grad_log_p(q)
        for step in range(L):
            q = q + eps * p
            if step < L - 1:
                p = p + eps * grad_log_p(q)
        p = p + 0.5 * eps * grad_log_p(q)
        H1 = -log_p(q) + 0.5 * p @ p
        if np.log(rng.random()) < H0 - H1:
            x, acc = q, acc + 1
        out[i] = x
    return out, acc / n
```
The momentum is resampled every iteration, which is what makes the chain ergodic (without it, the dynamics would stay on one energy
level). The final momentum is not negated before computing $H_1$ because $K$ is symmetric in $\mathbf p$. The second test uses a
heavy-tailed target whose marginal variance is $5/3$, showing HMC is not restricted to Gaussians.
:::
:::

:::summary
- MCMC estimates posterior expectations by averaging along a Markov chain whose stationary distribution is the posterior; **detailed balance** is the usual way to guarantee that, and only the unnormalised density is needed.
- **Metropolis-Hastings** accepts a proposal with probability $\min(1, \tilde\pi(\theta')q(\theta \mid \theta')/\tilde\pi(\theta)q(\theta' \mid \theta))$; tune random-walk steps to acceptance near 0.23 (high dimensions) to 0.44 (one dimension), and record rejected states again.
- Correlated samples are worth fewer independent ones: report the **effective sample size** $S/\tau$, check **trace plots** and **R-hat** across several chains, and discard **burn-in**.
- **Gibbs sampling** draws each variable from its full conditional (acceptance 1), exploiting Markov blankets and conjugacy; the heat-bath Ising sampler is one; it struggles with strongly correlated variables unless they are blocked.
- **Hamiltonian Monte Carlo** adds momenta, simulates Hamiltonian dynamics with the volume-preserving, reversible **leapfrog** integrator, and corrects its energy error with a Metropolis test; it makes long accepted moves and scales far better with dimension. NUTS automates its tuning.
- Local samplers can miss separated modes; parallel tempering and good diagnostics guard against that.
:::
