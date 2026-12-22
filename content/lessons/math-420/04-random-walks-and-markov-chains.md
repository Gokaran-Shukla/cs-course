---
title: "Random walks and Markov chains"
minutes: 120
objectives:
  - "Compute stationary distributions, total variation distances and hitting times of finite Markov chains"
  - "Analyse random walks on graphs, including reversibility and the commute time identity"
  - "Bound mixing times with the spectral gap and with couplings"
  - "Design a Metropolis-Hastings sampler and prove it has the right stationary distribution"
---

How many times must you riffle-shuffle a deck of 52 cards before every order is about equally
likely? Dave Bayer and Persi Diaconis answered in 1992: about seven, and, remarkably, the deck stays
far from random for five shuffles and then becomes random abruptly. Behind that answer is the theory
of **mixing times** of Markov chains, the same theory that tells a statistician how long to run a
Markov chain Monte Carlo sampler, tells a search engine how fast PageRank's power iteration
converges, and gives randomised algorithms for satisfiability, counting and volume estimation. This
lesson builds that theory: stationary distributions, random walks on graphs, and the two great tools
for bounding how fast a chain forgets where it started, the **spectral gap** (lesson 3's eigenvalues,
again) and **coupling**.

## Markov chains and their limits

A **Markov chain** on a finite state space $\Omega$ is a sequence of random states $X_0, X_1, \dots$
such that the next state depends only on the current one:
$\Pr[X_{t+1} = y \mid X_t = x, X_{t-1}, \dots, X_0] = P(x, y)$. The **transition matrix** $P$ has
non-negative entries and rows summing to 1 (it is **row-stochastic**). If $\mu_t$ is the distribution
of $X_t$, written as a row vector, then $\mu_{t+1} = \mu_t P$ and $\mu_t = \mu_0 P^t$; the entry
$P^t(x, y)$ is the probability of being at $y$ after $t$ steps from $x$.

:::definition Stationarity, irreducibility, aperiodicity
A distribution $\pi$ is **stationary** if $\pi P = \pi$. The chain is **irreducible** if every state can
reach every other: for all $x, y$ there is $t$ with $P^t(x, y) > 0$. The **period** of $x$ is
$\gcd\{t \ge 1 : P^t(x,x) > 0\}$; an irreducible chain whose states have period 1 is **aperiodic**.
:::

To say how close two distributions are, use the **total variation distance**
$$\|\mu - \nu\|_{TV} = \max_{A \subseteq \Omega} |\mu(A) - \nu(A)| = \frac12\sum_{x\in\Omega}|\mu(x) - \nu(x)|.$$
The two expressions agree: the maximum is attained at $A = \{x : \mu(x) > \nu(x)\}$, where
$\mu(A) - \nu(A) = \sum_{x\in A}(\mu(x) - \nu(x))$, and the same amount is missing on the complement
because both distributions sum to 1. Total variation is the largest difference in probability that any
event, any test you could run, can detect.

:::theorem Convergence theorem for finite chains
An irreducible, aperiodic Markov chain on a finite state space has a unique stationary distribution
$\pi$, with $\pi(x) > 0$ for all $x$, and for every starting distribution
$\|\mu_0 P^t - \pi\|_{TV} \to 0$ as $t \to \infty$. Moreover $\pi(x) = 1/\mathbb{E}_x[\tau_x^+]$, where
$\tau_x^+$ is the first return time to $x$.
:::

We will prove the convergence part by coupling in the fourth section. Periodicity really matters: the
walk on a 4-cycle alternates between even and odd vertices forever and never converges. The standard
remedy is the **lazy** chain $\frac12(I + P)$, which stays put with probability $\tfrac12$; it has the
same stationary distribution and is aperiodic.

The **mixing time** is the time needed to get close to $\pi$ from the worst start:
$$d(t) = \max_{x\in\Omega}\|P^t(x,\cdot) - \pi\|_{TV}, \qquad t_{\mathrm{mix}}(\varepsilon) = \min\{t : d(t) \le \varepsilon\},$$
and $t_{\mathrm{mix}} = t_{\mathrm{mix}}(1/4)$ by convention. A standard lemma shows
$d(\ell\, t_{\mathrm{mix}}) \le 2^{-\ell}$, so $t_{\mathrm{mix}}(\varepsilon) \le \lceil\log_2(1/\varepsilon)\rceil\,t_{\mathrm{mix}}$:
once mixed to $1/4$, every further $t_{\mathrm{mix}}$ steps halves the distance.

```python run
import numpy as np

# A three-state "weather" chain: sunny, cloudy, rainy
P = np.array([[0.7, 0.2, 0.1],
              [0.3, 0.4, 0.3],
              [0.2, 0.3, 0.5]])
w, V = np.linalg.eig(P.T)                  # pi is a left eigenvector: pi P = pi
pi = np.real(V[:, np.argmin(np.abs(w - 1))])
pi = pi / pi.sum()
print("stationary distribution:", np.round(pi, 5), " check pi P = pi:", np.allclose(pi @ P, pi))

tv = lambda a, b: 0.5 * np.abs(a - b).sum()
Pt = np.eye(3)
for t in range(1, 11):
    Pt = Pt @ P
    d = max(tv(Pt[x], pi) for x in range(3))
    print(f"t = {t:2d}: d(t) = {d:.2e}")
```

The distance shrinks by a roughly constant factor each step: geometric convergence. The factor is the
second-largest eigenvalue modulus of $P$, as we will prove.

## Random walks on graphs

The **simple random walk** on a graph moves from $u$ to a uniformly random neighbour:
$P(u, v) = A_{uv}/d(u)$, that is $P = D^{-1}A$ (with weights, move along $uv$ with probability
$w_{uv}/d(u)$). It is irreducible exactly when the graph is connected, and aperiodic exactly when the
graph is connected and **not** bipartite.

:::theorem Stationary distribution of a random walk
On a connected graph with $m$ edges (total weight $m$), $\pi(v) = d(v)/2m$ is stationary, and it is
unique.
:::

:::proof
$(\pi P)(v) = \sum_u \frac{d(u)}{2m}\cdot\frac{A_{uv}}{d(u)} = \frac{1}{2m}\sum_u A_{uv} = \frac{d(v)}{2m} = \pi(v)$.
Uniqueness: the stationary distributions of an irreducible chain form a single point (the convergence
theorem for the lazy walk, which has the same stationary distributions).
:::

So the walk spends time in proportion to degree; on a regular graph, $\pi$ is uniform. The computation
is an instance of a more useful property.

:::definition Reversibility
A chain is **reversible** with respect to $\pi$ if it satisfies **detailed balance**:
$\pi(x)P(x, y) = \pi(y)P(y, x)$ for all $x, y$.
:::

Detailed balance implies stationarity: summing over $x$ gives
$\sum_x\pi(x)P(x,y) = \pi(y)\sum_x P(y,x) = \pi(y)$. Random walks on undirected graphs are reversible,
since $\pi(u)P(u,v) = A_{uv}/2m$ is symmetric in $u$ and $v$. Reversibility says the chain run backwards
in equilibrium looks the same as forwards; it is what makes the spectral theory below work, and it is
the design principle of Metropolis-Hastings.

The **hitting time** $h(x, y) = \mathbb{E}_x[\tau_y]$ is the expected number of steps to reach $y$ from
$x$. **First-step analysis** gives a linear system: $h(y, y) = 0$ and, for $x \ne y$,
$$h(x, y) = 1 + \sum_z P(x, z)\,h(z, y).$$
The **commute time** $\kappa(u, v) = h(u, v) + h(v, u)$ has a beautiful electrical meaning (Chandra,
Raghavan, Ruzzo, Smolensky and Tiwari, 1989): treat each edge as a unit resistor; then
$$\kappa(u, v) = 2m\,R_{\mathrm{eff}}(u, v),$$
where $R_{\mathrm{eff}}$ is the **effective resistance**, computable from the Laplacian pseudoinverse as
$R_{\mathrm{eff}}(u,v) = (e_u - e_v)^\top L^{+}(e_u - e_v)$. Since $R_{\mathrm{eff}}(u, v) \le 1$ along an edge
and the resistances add along a path, summing over a spanning tree's edges gives the **cover time**
bound: a random walk visits every vertex within $2m(n-1)$ steps in expectation, from any start.

:::example Hitting times on a lollipop
**Problem.** The **lollipop graph** is a clique $K_k$ with a path of length $\ell$ attached at one clique
vertex. Compute the hitting times between the far end of the path and a clique vertex in both
directions, check the commute time identity, and confirm one hitting time by simulation.

**Plan.** Solve the first-step linear system with NumPy; compute $R_{\mathrm{eff}}$ with
`numpy.linalg.pinv` of the Laplacian; simulate the walk.

**Solution.**

1. Build the lollipop with $k = 10$, $\ell = 10$: vertices $0..9$ form the clique, $9 - 10 - \dots - 19$ is
   the path, so the far end is 19.
2. For a target $y$, drop row and column $y$ from $I - P$ and solve $(I - P)_{-y}\,h = \mathbf{1}$.
3. Compare $h(0, 19) + h(19, 0)$ with $2m\,R_{\mathrm{eff}}(0, 19)$.

```python run
import numpy as np
import networkx as nx

G = nx.lollipop_graph(10, 10)
n, m = G.number_of_nodes(), G.number_of_edges()
A = nx.to_numpy_array(G)
P = A / A.sum(axis=1, keepdims=True)

def hitting_times(P, y):
    keep = [i for i in range(len(P)) if i != y]
    M = np.eye(len(keep)) - P[np.ix_(keep, keep)]
    h = np.zeros(len(P))
    h[keep] = np.linalg.solve(M, np.ones(len(keep)))
    return h

h_to_end = hitting_times(P, 19)[0]
h_to_clique = hitting_times(P, 0)[19]
Lp = np.linalg.pinv(np.diag(A.sum(1)) - A)
e = np.zeros(n); e[0], e[19] = 1, -1
print(f"h(clique -> end) = {h_to_end:.1f},  h(end -> clique) = {h_to_clique:.1f}")
print(f"commute time = {h_to_end + h_to_clique:.1f},  2 m R_eff = {2 * m * e @ Lp @ e:.1f}")

rng = np.random.default_rng(0)
nbrs = [list(G.neighbors(v)) for v in range(n)]
def walk_time(start, target):
    v, t = start, 0
    while v != target:
        v = nbrs[v][rng.integers(len(nbrs[v]))]
        t += 1
    return t
sims = [walk_time(19, 0) for _ in range(2000)]
print(f"simulated h(end -> clique) = {np.mean(sims):.1f} +- {1.96 * np.std(sims) / np.sqrt(len(sims)):.1f}")
```

**Check.** The commute time equals $2mR_{\mathrm{eff}}$ (here $m = 55$, and $R_{\mathrm{eff}}$ is the path's 10
units plus the clique's $2/10$). The two hitting times are wildly different: from the end of the stick the
walk reaches the clique in about $\ell^2$ plus a little, but from the clique it is drawn back into the clique
again and again, taking over 1,000 steps. Lollipops with $k \approx 2n/3$ are the graphs with the largest
hitting times, of order $n^3$, matching the cover-time bound $2m(n-1) = O(n^3)$.
:::

## Mixing and the spectral gap

For a reversible chain, $P$ is self-adjoint with respect to the inner product
$\langle f, g\rangle_\pi = \sum_x \pi(x)f(x)g(x)$ (detailed balance is exactly that statement). By the
spectral theorem it has real eigenvalues $1 = \beta_1 \ge \beta_2 \ge \dots \ge \beta_n \ge -1$ and
eigenfunctions $f_1 = \mathbf 1, f_2, \dots, f_n$ orthonormal in $\langle\cdot,\cdot\rangle_\pi$. Define
$\beta_* = \max(|\beta_2|, |\beta_n|)$, the **absolute spectral gap** $\gamma_* = 1 - \beta_*$, and the
**relaxation time** $t_{\mathrm{rel}} = 1/\gamma_*$.

:::theorem Spectral bound on mixing
For a reversible, irreducible, aperiodic chain with $\pi_{\min} = \min_x\pi(x)$,
$$\left|\frac{P^t(x,y)}{\pi(y)} - 1\right| \le \frac{\beta_*^t}{\pi_{\min}}
\quad\text{and hence}\quad
t_{\mathrm{mix}}(\varepsilon) \le t_{\mathrm{rel}}\,\ln\frac{1}{\varepsilon\,\pi_{\min}}.$$
:::

:::proof
The functions $f_j$ form an orthonormal basis of $\ell^2(\pi)$, and the indicator of $y$ expands as
$\delta_y = \sum_j \langle \delta_y, f_j\rangle_\pi f_j = \sum_j \pi(y)f_j(y)\,f_j$. Since $P^t f_j = \beta_j^t f_j$,
$$P^t(x, y) = (P^t\delta_y)(x) = \pi(y)\sum_j \beta_j^t f_j(x)f_j(y),
\qquad\text{so}\qquad \frac{P^t(x,y)}{\pi(y)} - 1 = \sum_{j\ge2}\beta_j^t f_j(x)f_j(y),$$
using $f_1 = \mathbf 1$, $\beta_1 = 1$. By Cauchy-Schwarz the right side is at most
$\beta_*^t\big(\sum_j f_j(x)^2\big)^{1/2}\big(\sum_j f_j(y)^2\big)^{1/2}$. Expanding $\delta_x$ in the basis
shows $\sum_j f_j(x)^2 = 1/\pi(x)$ (Parseval: $\langle\delta_x,\delta_x\rangle_\pi = \pi(x)$). So the bound is
$\beta_*^t/\sqrt{\pi(x)\pi(y)} \le \beta_*^t/\pi_{\min}$. Finally
$\|P^t(x,\cdot) - \pi\|_{TV} = \tfrac12\sum_y \pi(y)\,|P^t(x,y)/\pi(y) - 1| \le \beta_*^t/\pi_{\min}
\le e^{-\gamma_* t}/\pi_{\min}$, which is at most $\varepsilon$ once $t \ge t_{\mathrm{rel}}\ln(1/(\varepsilon\pi_{\min}))$.
:::

A matching lower bound, $t_{\mathrm{mix}}(\varepsilon) \ge (t_{\mathrm{rel}} - 1)\ln\frac{1}{2\varepsilon}$, shows the
relaxation time is the right scale up to the $\ln(1/\pi_{\min})$ factor. For the **lazy walk on a
$d$-regular graph**, $P = \frac12(I + A/d) = I - L/(2d)$, so the eigenvalues are
$1 - \lambda_i(L)/(2d) \in [0, 1]$ and $\gamma_* = \lambda_2(L)/(2d)$. Lesson 3 now pays off:

| Graph ($n$ vertices) | $\lambda_2(L)$ | $t_{\mathrm{rel}}$ of lazy walk | mixing time |
|---|---|---|---|
| Cycle $C_n$ | $\approx 4\pi^2/n^2$ | $\Theta(n^2)$ | $\Theta(n^2)$ |
| Hypercube $Q_d$, $n = 2^d$ | $2$ | $d = \log_2 n$ | $\Theta(d \log d)$ |
| Expander family, fixed $d$ | $\ge c > 0$ | $O(1)$ | $O(\log n)$ |

Expanders mix in logarithmic time, which is why a short random walk on an expander produces nearly
independent samples, a key tool in derandomisation.

```python run
import numpy as np
import networkx as nx

def lazy_walk_tmix(G, eps=0.25):
    A = nx.to_numpy_array(G)
    n = len(A); d = A.sum(1)
    P = 0.5 * (np.eye(n) + A / d[:, None])
    pi = d / d.sum()
    Pt, t = np.eye(n), 0
    while True:
        Pt = Pt @ P; t += 1
        if max(0.5 * np.abs(Pt[x] - pi).sum() for x in range(n)) <= eps:
            break
    beta = np.sort(np.linalg.eigvalsh(np.diag(d ** 0.5) @ P @ np.diag(d ** -0.5)))  # symmetrised P
    t_rel = 1 / (1 - max(abs(beta[0]), abs(beta[-2])))
    return t, t_rel, t_rel * np.log(1 / (eps * pi.min()))

for name, G in [("cycle C_64", nx.cycle_graph(64)), ("hypercube Q_6", nx.hypercube_graph(6)),
                ("random 4-regular, n=64", nx.random_regular_graph(4, 64, seed=0))]:
    t, t_rel, upper = lazy_walk_tmix(G)
    print(f"{name:24s} t_mix = {t:5d}   t_rel = {t_rel:8.1f}   spectral upper bound = {upper:8.1f}")
```

## Coupling

Eigenvalues are hard to compute for chains with exponentially many states, such as shuffles of a deck.
**Coupling** bounds mixing by a probabilistic argument instead.

:::definition Coupling
A **coupling** of distributions $\mu$ and $\nu$ is a pair of random variables $(X, Y)$ on one probability
space with $X \sim \mu$ and $Y \sim \nu$.
:::

:::theorem The coupling inequality
For every coupling $(X, Y)$ of $\mu$ and $\nu$, $\|\mu - \nu\|_{TV} \le \Pr[X \ne Y]$. Moreover some coupling
attains equality.
:::

:::proof
For any event $A$, $\mu(A) - \nu(A) = \Pr[X \in A] - \Pr[Y \in A] \le \Pr[X \in A, Y \notin A] \le \Pr[X \ne Y]$.
Maximise over $A$. For equality, let $X = Y$ with probability $\sum_x\min(\mu(x),\nu(x)) = 1 - \|\mu-\nu\|_{TV}$,
drawn from the normalised overlap, and otherwise draw $X$ and $Y$ from the normalised excesses of $\mu$ over
$\nu$ and of $\nu$ over $\mu$, which have disjoint supports.
:::

To bound mixing, run two copies of the chain, one from $x$ and one from $y$, with **correlated** moves
designed to make them meet, and keep them together afterwards. If $\tau$ is the meeting time, then
$P^t(x,\cdot)$ and $P^t(y,\cdot)$ are coupled by $(X_t, Y_t)$, so
$\|P^t(x, \cdot) - P^t(y, \cdot)\|_{TV} \le \Pr[\tau > t]$, and
$d(t) \le \max_{x,y}\Pr_{x,y}[\tau > t]$ (since $\pi = \sum_y \pi(y)P^t(y,\cdot)$ is an average). This also
proves the convergence theorem: for an irreducible aperiodic chain, two independent copies meet with
probability 1, so $d(t) \to 0$.

:::example The lazy walk on the hypercube
**Problem.** The lazy walk on $\{0,1\}^n$ picks a coordinate $i$ uniformly and sets it to a fresh random bit
(so it flips with probability $\tfrac12$). Bound its mixing time by coupling, and compare with the exact
distance for $n = 50$.

**Plan.** Couple two copies by using the **same** coordinate and the **same** bit in both. Compute the
exact $d(t)$ by **lumping**: from the start $0\cdots0$, the distribution depends only on the Hamming weight,
which is itself a Markov chain on $\{0, \dots, n\}$.

**Solution.**

1. Under the coupling, once coordinate $i$ has been chosen, both copies agree there forever. So they have
   met once every coordinate has been chosen: this is the coupon collector's problem (math-222).
2. $\Pr[\tau > t] \le \sum_i \Pr[i \text{ never chosen}] = n(1 - 1/n)^t \le ne^{-t/n}$. This is at most
   $\varepsilon$ for $t \ge n\ln n + n\ln(1/\varepsilon)$, so $t_{\mathrm{mix}}(\varepsilon) \le n\ln(n/\varepsilon)$.
3. Exact check: the weight chain moves $w \to w - 1$ with probability $w/(2n)$, $w \to w + 1$ with
   probability $(n - w)/(2n)$, and stays otherwise; its stationary law is Binomial$(n, \tfrac12)$. By symmetry
   the total variation distance of the full chain from $0\cdots0$ equals that of the weight chain (both
   distributions are uniform within each weight class), and every start is equally bad because the
   hypercube looks the same from every vertex.

```python run
import numpy as np
from scipy import stats

n = 50
W = np.zeros((n + 1, n + 1))
for w in range(n + 1):
    if w > 0: W[w, w - 1] = w / (2 * n)
    if w < n: W[w, w + 1] = (n - w) / (2 * n)
    W[w, w] = 1 - W[w].sum()
pi = stats.binom.pmf(np.arange(n + 1), n, 0.5)
mu = np.zeros(n + 1); mu[0] = 1
tmix = None
for t in range(1, 6 * n + 1):
    mu = mu @ W
    dist = 0.5 * np.abs(mu - pi).sum()
    if tmix is None and dist <= 0.25:
        tmix = t
    if t in (50, 80, 100, 120, 150, 200, 265):
        print(f"t = {t:3d}: exact d(t) = {dist:.4f}   coupling bound = {min(1, n * (1 - 1 / n) ** t):.4f}")
print("exact t_mix =", tmix, "  (1/2) n ln n =", round(0.5 * n * np.log(n)),
      "  coupling bound n ln(4n) =", round(n * np.log(4 * n)))
```

**Check.** The coupling bound guarantees mixing by $n\ln(4n) \approx 265$ steps; the true mixing time is 120,
which is $\tfrac12 n\ln n \approx 98$ plus a lower-order term of order $n$. The coupling is off by a factor of
about 2, because it waits for every coordinate to be refreshed, whereas the distribution only needs the
*weight* to look binomial. As $n$ grows, the exact curve shows the **cutoff phenomenon**: $d(t)$ stays near 1
and then drops to near 0 within a window of $O(n)$ steps around $\tfrac12 n\ln n$, a vanishing fraction of the
mixing time. (At $n = 50$ the window is still wide; change `n` to 500 to see it sharpen.) This is the abrupt
behaviour Bayer and Diaconis found for riffle shuffles.
:::

## Markov chain Monte Carlo

Turn the theory around: given a target distribution $\pi$ on a huge space, known only up to its
normalising constant ($\pi(x) \propto w(x)$), **design** a chain with stationary distribution $\pi$, run it
past its mixing time, and read off samples. This is **Markov chain Monte Carlo** (MCMC), used in Bayesian
statistics, statistical physics and approximate counting.

:::theorem Metropolis-Hastings
Let $Q$ be a proposal transition matrix and $w > 0$ a weight function. From $x$, propose $y \sim Q(x, \cdot)$
and accept it (move to $y$) with probability
$$a(x, y) = \min\left(1,\ \frac{w(y)\,Q(y, x)}{w(x)\,Q(x, y)}\right),$$
otherwise stay at $x$. The resulting chain is reversible with respect to $\pi = w/\sum w$.
:::

:::proof
For $x \ne y$ the transition probability is $P(x, y) = Q(x, y)\,a(x, y)$. Then
$w(x)P(x,y) = \min\big(w(x)Q(x,y),\ w(y)Q(y,x)\big)$, which is symmetric in $x$ and $y$; dividing by $\sum w$
gives detailed balance. (Diagonal entries satisfy it trivially.) The unknown normalising constant cancels
in the ratio, which is the whole point.
:::

With a symmetric proposal ($Q(x,y) = Q(y,x)$) the acceptance ratio is just $w(y)/w(x)$: always accept moves
uphill, accept downhill moves with probability equal to the weight ratio. Other standard designs are
**Glauber dynamics** (resample one coordinate from its conditional distribution, also called the Gibbs
sampler) and **simulated annealing**, which samples from $w(x)^{1/T}$ while slowly lowering the temperature
$T$ to find a maximum. Correctness of the stationary distribution is easy; the hard and interesting part is
always the mixing time. For example, Jerrum, Sinclair and Vigoda (2004) approximated the permanent of a
non-negative matrix with an MCMC algorithm whose analysis is a long mixing-time proof.

```python run
import numpy as np

# Targets on {0,...,59}: two-bump weights known only up to a constant
x = np.arange(60)
for name, s1, s2 in [("wide bumps", 80, 60), ("narrow bumps", 20, 15)]:
    w = np.exp(-(x - 15) ** 2 / s1) + 0.6 * np.exp(-(x - 42) ** 2 / s2)
    pi = w / w.sum()
    rng = np.random.default_rng(5)
    state, counts, steps = 0, np.zeros(60), 100_000
    proposals = rng.choice([-1, 1], size=steps)
    u = rng.random(steps)
    for t in range(steps):
        y = (state + proposals[t]) % 60          # symmetric proposal on a cycle
        if u[t] < w[y] / w[state]:               # Metropolis acceptance
            state = y
        counts[state] += 1
    emp = counts / steps
    print(f"{name}: TV(sample, target) = {0.5 * np.abs(emp - pi).sum():.3f};"
          f" mass on left bump: target {pi[:30].sum():.3f}, sampled {emp[:30].sum():.3f}")
```

With wide bumps the sampler moves freely between them and the histogram matches the target. With narrow
bumps the valley between them has weight about $10^{-9}$ of the peaks, a local proposal essentially never
crosses, and in 100,000 steps the chain never leaves the left bump: it reports a distribution at total
variation distance 0.34 from the truth, with no warning. The chain is **slow mixing**, its conductance small,
its spectral gap tiny.
Bottlenecks in the state space are bottlenecks in the chain, which is Cheeger's inequality for Markov chains
(Sinclair and Jerrum, 1989).

## Common mistakes

:::warning Mistakes to watch for
1. **Row versus column vectors.** With row-stochastic $P$, distributions evolve as $\mu P$ and $\pi$ is a
   **left** eigenvector, so in NumPy it is an eigenvector of `P.T`. Using `np.linalg.eig(P)` finds the
   right eigenvector $\mathbf 1$ instead.
2. **Forgetting periodicity.** The simple random walk on a bipartite graph never converges. Use the lazy
   walk, or check aperiodicity, before quoting a mixing time.
3. **Using the second eigenvalue instead of the second-largest modulus.** Mixing is governed by
   $\beta_* = \max(|\beta_2|, |\beta_n|)$; an eigenvalue near $-1$ slows convergence as much as one near $+1$.
4. **Confusing hitting times with commute times.** $h(u,v)$ and $h(v,u)$ can differ by orders of
   magnitude (the lollipop); only their sum has the symmetric formula $2mR_{\mathrm{eff}}$.
5. **Getting Metropolis-Hastings wrong with asymmetric proposals.** Dropping the factor
   $Q(y,x)/Q(x,y)$ when the proposal is not symmetric samples from the wrong distribution, silently. So does
   proposing an out-of-range state and *redrawing* instead of rejecting (staying put).
6. **Declaring convergence from a trace plot.** A chain stuck in one mode of a multimodal target looks
   perfectly stationary. Diagnostics can show non-convergence but never prove convergence; only a
   mixing-time bound does.
:::

:::quiz Quick check
- q: "A random walk runs on a connected graph with 10 edges. Vertex $v$ has degree 4. What is $\\pi(v)$?"
  options: ['$1/5$', '$2/5$', '$1/10$', '$4/10$']
  answer: A
  solution: |
    1. For a random walk, $\pi(v) = d(v)/2m$.
    2. Here $2m = 20$, so $\pi(v) = 4/20 = 1/5$: **A**.
    3. C would be the uniform distribution on 10 vertices; B and D forget the factor 2 in $2m$ (each edge has two ends).
- q: "What is $\\|\\mu - \\nu\\|_{TV}$ for $\\mu = (0.5, 0.5, 0)$ and $\\nu = (0.2, 0.4, 0.4)$?"
  options: ["0.4", "0.8", "0.3", "0.6"]
  answer: A
  solution: |
    1. $\frac12\sum|\mu(x) - \nu(x)| = \frac12(0.3 + 0.1 + 0.4) = 0.4$: **A**.
    2. Equivalently, the event $\{x_1, x_2\}$ has probability 1 under $\mu$ and 0.6 under $\nu$, a difference of 0.4.
    3. B forgets the factor $\frac12$; C and D are other partial sums.
- q: "Which statements are true for the lazy random walk on a connected $d$-regular graph? Select all that apply."
  type: multi
  options:
    - "Its stationary distribution is uniform"
    - "Its absolute spectral gap is $\\lambda_2(L)/(2d)$"
    - "It is periodic if the graph is bipartite"
    - "Expander graphs give mixing time $O(\\log n)$"
  answer: [A, B, D]
  solution: |
    1. A: $\pi(v) = d/2m = 1/n$.
    2. B: $P = I - L/(2d)$ has eigenvalues $1 - \lambda_i/(2d) \ge 0$, so $\beta_* = 1 - \lambda_2/(2d)$.
    3. C is false: laziness makes every chain aperiodic, bipartite or not.
    4. D: $t_{\mathrm{rel}} = O(1)$ and $\ln(1/\pi_{\min}) = \ln n$, so $t_{\mathrm{mix}} = O(\log n)$.
- q: "In Metropolis-Hastings with a symmetric proposal, the current state has weight 6 and the proposed state weight 2. What is the probability of accepting?"
  options: ['$1/3$', '$1$', '$3$', '$2/3$']
  answer: A
  solution: |
    1. With a symmetric proposal, $a(x,y) = \min(1, w(y)/w(x)) = \min(1, 2/6) = 1/3$: **A**.
    2. B would apply to an uphill move; C is not a probability; D is $1 - 1/3$, the probability of rejecting.
:::

## Exercises

:::exercise [easy] The stationary distribution
Write `stationary(P)` returning the stationary distribution of an irreducible chain as a 1-D NumPy array,
by solving the linear system $\pi(P - I) = 0$, $\sum_x\pi(x) = 1$ (stack the normalisation as an extra
equation and use least squares, or replace one equation).

```python starter
import numpy as np

def stationary(P):
    pass
```

```python tests
import numpy as np
P = np.array([[0.7, 0.2, 0.1], [0.3, 0.4, 0.3], [0.2, 0.3, 0.5]])
pi = stationary(P)
assert np.allclose(pi @ P, pi) and abs(pi.sum() - 1) < 1e-12
rng = np.random.default_rng(0)
for n in (2, 5, 30):
    P = rng.random((n, n)); P /= P.sum(axis=1, keepdims=True)
    pi = stationary(P)
    assert np.allclose(pi @ P, pi) and np.all(pi > 0) and abs(pi.sum() - 1) < 1e-10
# random walk on a star: pi proportional to degree
A = np.zeros((5, 5)); A[0, 1:] = A[1:, 0] = 1
pi = stationary(A / A.sum(1, keepdims=True))
assert np.allclose(pi, [0.5, 0.125, 0.125, 0.125, 0.125])
```

:::solution
```python
import numpy as np

def stationary(P):
    n = P.shape[0]
    M = np.vstack([(P - np.eye(n)).T, np.ones(n)])   # (P^T - I) pi^T = 0 and 1^T pi^T = 1
    b = np.zeros(n + 1); b[-1] = 1
    pi, *_ = np.linalg.lstsq(M, b, rcond=None)
    return pi
```
$\pi P = \pi$ transposes to $(P^\top - I)\pi^\top = 0$, an $n \times n$ system of rank $n - 1$ for an
irreducible chain, so we append the normalisation row. The stacked system is consistent and has full
column rank, so least squares returns the exact solution. For the star, $\pi(v) = d(v)/2m$ gives
$4/8$ for the centre and $1/8$ for each leaf.
:::
:::

:::exercise [easy] Total variation, two ways
Write `tv(mu, nu)` returning $\frac12\sum|\mu - \nu|$. The tests also compare it with the definition as a
maximum over all events, computed by brute force.

```python starter
import numpy as np

def tv(mu, nu):
    pass
```

```python tests
import itertools
import numpy as np
rng = np.random.default_rng(1)
for trial in range(20):
    k = int(rng.integers(2, 9))
    mu = rng.random(k); mu /= mu.sum()
    nu = rng.random(k); nu /= nu.sum()
    brute = max(abs(sum(mu[list(A)]) - sum(nu[list(A)]))
                for r in range(k + 1) for A in itertools.combinations(range(k), r))
    assert abs(tv(mu, nu) - brute) < 1e-12
assert tv(np.array([1.0, 0.0]), np.array([0.0, 1.0])) == 1.0
```

:::solution
```python
import numpy as np

def tv(mu, nu):
    return 0.5 * float(np.abs(np.asarray(mu) - np.asarray(nu)).sum())
```
The maximising event is $A = \{x : \mu(x) > \nu(x)\}$, where $\mu(A) - \nu(A)$ is the positive part of the
difference; the negative part has the same size because both sum to 1, so the maximum is half the $L^1$
distance. Distributions with disjoint supports are at distance 1, the largest possible.
:::
:::

:::exercise [medium] Hitting times by first-step analysis
Write `hitting_times(P, y)` returning the vector $h(\cdot, y)$ for an irreducible chain. Then check two
classical answers: on the path $0, 1, \dots, n$ the walk from 0 hits $n$ after exactly $n^2$ steps in
expectation, and on the complete graph $K_n$ any hitting time is $n - 1$.

```python starter
import numpy as np

def hitting_times(P, y):
    pass
```

```python tests
import numpy as np
import networkx as nx
for n in (1, 5, 12):
    A = nx.to_numpy_array(nx.path_graph(n + 1))
    h = hitting_times(A / A.sum(1, keepdims=True), n)
    assert abs(h[0] - n ** 2) < 1e-8 and h[n] == 0
for n in (3, 8):
    A = nx.to_numpy_array(nx.complete_graph(n))
    h = hitting_times(A / A.sum(1, keepdims=True), 0)
    assert np.allclose(h[1:], n - 1)
```

:::hint
Set up $h(y) = 0$ and $h(x) - \sum_{z \ne y}P(x,z)h(z) = 1$ for $x \ne y$, i.e. $(I - P)$ restricted to the
states other than $y$. For the path, the answer $h(k, n) = n^2 - k^2$ can be checked by substitution.
:::

:::solution
```python
import numpy as np

def hitting_times(P, y):
    n = P.shape[0]
    keep = [i for i in range(n) if i != y]
    M = np.eye(n - 1) - P[np.ix_(keep, keep)]
    h = np.zeros(n)
    if keep:
        h[keep] = np.linalg.solve(M, np.ones(n - 1))
    return h
```
First-step analysis: from $x \ne y$, one step is taken and the walk continues from the next state. The
restricted matrix $I - P_{-y}$ is invertible for an irreducible chain because the walk leaves the set
$\Omega \setminus\{y\}$ with probability 1. On the path, $h(k) = n^2 - k^2$ satisfies $h(0) = 1 + h(1)$ (from 0
the walk must step to 1) and $h(k) = 1 + \tfrac12(h(k-1) + h(k+1))$, so $h(0) = n^2$: a random walk needs about
$n^2$ steps to travel distance $n$, the diffusive scaling. On $K_n$ each step hits $y$ with probability
$1/(n-1)$, a geometric waiting time with mean $n - 1$.
:::
:::

:::exercise [medium] A Metropolis-Hastings transition matrix
Write `mh_matrix(w, Q)` returning the full Metropolis-Hastings transition matrix for weights `w` (positive
1-D array) and proposal matrix `Q` (row-stochastic, with $Q(x,y) > 0 \iff Q(y,x) > 0$). The rejected
probability stays on the diagonal. The tests check detailed balance and stationarity exactly, including for
an asymmetric proposal.

```python starter
import numpy as np

def mh_matrix(w, Q):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
for n in (3, 6, 20):
    w = rng.random(n) + 0.1
    Q = rng.random((n, n)); Q /= Q.sum(1, keepdims=True)      # asymmetric proposal
    P = mh_matrix(w, Q)
    pi = w / w.sum()
    assert np.allclose(P.sum(1), 1) and P.min() >= 0
    F = pi[:, None] * P
    assert np.allclose(F, F.T), "detailed balance"
    assert np.allclose(pi @ P, pi), "stationarity"
```

:::hint
For $x \ne y$, $P(x,y) = Q(x,y)\min\big(1, \frac{w(y)Q(y,x)}{w(x)Q(x,y)}\big)$ when $Q(x,y) > 0$, and 0 otherwise.
Then set the diagonal so each row sums to 1.
:::

:::solution
```python
import numpy as np

def mh_matrix(w, Q):
    n = len(w)
    P = np.zeros((n, n))
    for x in range(n):
        for y in range(n):
            if x != y and Q[x, y] > 0:
                P[x, y] = Q[x, y] * min(1.0, w[y] * Q[y, x] / (w[x] * Q[x, y]))
        P[x, x] = 1.0 - P[x].sum()
    return P
```
The diagonal collects the original self-proposal $Q(x,x)$ plus all rejected mass. Detailed balance holds
because $w(x)P(x,y) = \min(w(x)Q(x,y), w(y)Q(y,x))$ is symmetric, exactly the proof above; checking the
matrix $F_{xy} = \pi(x)P(x,y)$ for symmetry tests it for every pair at once. Without the Hastings factor
$Q(y,x)/Q(x,y)$, the test with an asymmetric proposal fails.
:::
:::

:::exercise [hard] Papadimitriou's random walk for 2-SAT
Write `two_sat_walk(clauses, n, rng, rounds)` implementing Christos Papadimitriou's algorithm (1991): start
from an arbitrary assignment; repeat up to $2n^2$ times per round: if all clauses hold, return the assignment
(a list `x` with `x[i]` the value of variable `i`, index 0 unused); otherwise pick any unsatisfied clause and
flip one of its two variables chosen at random. Return `None` after `rounds` rounds. Then prove that on a
satisfiable formula one round succeeds with probability at least $\tfrac12$.

```python starter
import random

def two_sat_walk(clauses, n, rng, rounds=20):
    pass
```

```python tests
import random
rng = random.Random(3)
for trial in range(10):
    n = 40
    hidden = [None] + [rng.random() < 0.5 for _ in range(n)]
    clauses = []
    while len(clauses) < 120:
        a, b = rng.sample(range(1, n + 1), 2)
        c = (a * rng.choice((1, -1)), b * rng.choice((1, -1)))
        if any(hidden[abs(l)] == (l > 0) for l in c):      # planted: satisfied by `hidden`
            clauses.append(c)
    x = two_sat_walk(clauses, n, rng)
    assert x is not None and all(any(x[abs(l)] == (l > 0) for l in c) for c in clauses)
unsat = [(1, 2), (1, -2), (-1, 2), (-1, -2)]
assert two_sat_walk(unsat, 2, rng, rounds=5) is None
```

:::hint
Fix a satisfying assignment $S$ and let $Z_t$ be the number of variables on which the current assignment
agrees with $S$. In an unsatisfied clause, $S$ makes at least one of the two literals true, so the current
assignment disagrees with $S$ on at least one of the two variables. What does that say about
$\Pr[Z_{t+1} = Z_t + 1]$? Compare with the walk on the path from the medium exercise, and use Markov's
inequality on the hitting time.
:::

:::solution
```python
import random

def two_sat_walk(clauses, n, rng, rounds=20):
    x = [None] + [False] * n
    for _ in range(rounds):
        for _ in range(2 * n * n):
            bad = [c for c in clauses if not any(x[abs(l)] == (l > 0) for l in c)]
            if not bad:
                return x
            v = abs(rng.choice(rng.choice(bad)))
            x[v] = not x[v]
        if all(any(x[abs(l)] == (l > 0) for l in c) for c in clauses):
            return x
    return None
```
**Proof.** Fix a satisfying $S$ and let $Z_t \in \{0,\dots,n\}$ count agreements with $S$. When the walk
flips a random variable of an unsatisfied clause, at least one of the two variables disagrees with $S$, so
$Z$ increases with probability at least $\tfrac12$ and otherwise decreases by 1. (If $Z$ reaches $n$, the
assignment is $S$ and we stop; we may also stop earlier at another solution.) Compared with the symmetric walk
on the path $0..n$, a walk that moves up with probability at least $\tfrac12$ reaches $n$ no later in
expectation, so the expected time to reach $n$ from any start is at most $n^2$ (the path hitting time). By
Markov's inequality, $\Pr[\text{not done after } 2n^2 \text{ steps}] \le \tfrac12$. Rounds are independent given
their start, so $r$ rounds all fail with probability at most $2^{-r}$: a Monte Carlo algorithm with one-sided
error, since a returned assignment is always checked. For 3-SAT, the same idea with random restarts gives
Uwe Schöning's $O((4/3)^n)$ algorithm (1999).
:::
:::

:::exercise [hard] Mixing time of the lazy cycle
Write `exact_tmix(P, eps=0.25)` returning the exact $t_{\mathrm{mix}}(\varepsilon)$ of a chain by computing $P^t$
until $d(t) \le \varepsilon$, and `spectral_bounds(P, eps=0.25)` returning the pair
$\big((t_{\mathrm{rel}} - 1)\ln\frac1{2\varepsilon},\ t_{\mathrm{rel}}\ln\frac1{\varepsilon\pi_{\min}}\big)$ for a
reversible chain with uniform $\pi$ (so $P$ is symmetric). Check that the exact value lies between the bounds
for lazy cycles, and that it grows like $n^2$.

```python starter
import numpy as np

def exact_tmix(P, eps=0.25):
    pass

def spectral_bounds(P, eps=0.25):
    pass
```

```python tests
import numpy as np
def lazy_cycle(n):
    P = 0.5 * np.eye(n)
    for v in range(n):
        P[v, (v + 1) % n] += 0.25
        P[v, (v - 1) % n] += 0.25
    return P
ts = {}
for n in (8, 16, 24, 32):
    P = lazy_cycle(n)
    t = exact_tmix(P)
    lo, hi = spectral_bounds(P)
    assert lo <= t <= hi, (n, lo, t, hi)
    ts[n] = t
ratio = ts[32] / ts[16]
assert 3.3 < ratio < 4.7, ("t_mix should scale like n^2", ts)
```

:::hint
With uniform $\pi$, $d(t)$ is the largest row of $\tfrac12|P^t - \tfrac1n\mathbf 1\mathbf 1^\top|$ summed along the
row. For the bounds, the eigenvalues of a symmetric $P$ come from `np.linalg.eigvalsh`; $\beta_*$ is the
largest absolute value after removing the eigenvalue 1.
:::

:::solution
```python
import numpy as np

def exact_tmix(P, eps=0.25):
    n = P.shape[0]
    Pt, t = np.eye(n), 0
    while True:
        Pt = Pt @ P
        t += 1
        if 0.5 * np.abs(Pt - 1.0 / n).sum(axis=1).max() <= eps:
            return t

def spectral_bounds(P, eps=0.25):
    n = P.shape[0]
    beta = np.sort(np.linalg.eigvalsh(P))
    beta_star = max(abs(beta[0]), abs(beta[-2]))
    t_rel = 1.0 / (1.0 - beta_star)
    return (t_rel - 1) * np.log(1 / (2 * eps)), t_rel * np.log(n / eps)
```
The lazy cycle has eigenvalues $\tfrac12 + \tfrac12\cos(2\pi k/n) \ge 0$, so $\beta_* = \tfrac12(1 + \cos(2\pi/n))$ and
$t_{\mathrm{rel}} = 2/(1 - \cos(2\pi/n)) \approx n^2/\pi^2$. Both bounds are $\Theta(n^2)$ up to the $\ln n$ factor in
the upper bound, and the exact mixing time sits between them and quadruples when $n$ doubles: a walk needs
about $n^2$ steps to diffuse around a cycle of length $n$. Unlike the hypercube, the cycle shows **no** cutoff:
its distance decays smoothly on the scale $t_{\mathrm{rel}}$.
:::
:::

:::summary
- A finite Markov chain evolves as $\mu_{t+1} = \mu_t P$; an irreducible aperiodic chain converges to its unique **stationary distribution** $\pi$, measured in **total variation** distance.
- The random walk on a graph has $\pi(v) = d(v)/2m$ and is **reversible**: $\pi(x)P(x,y) = \pi(y)P(y,x)$; laziness removes periodicity.
- **Hitting times** solve a linear system from first-step analysis; **commute times** equal $2m\,R_{\mathrm{eff}}$, and the cover time is at most $2m(n-1)$.
- For reversible chains, $t_{\mathrm{mix}}(\varepsilon) \le t_{\mathrm{rel}}\ln(1/(\varepsilon\pi_{\min}))$ with $t_{\mathrm{rel}} = 1/(1-\beta_*)$; for lazy walks on regular graphs, $\gamma_* = \lambda_2(L)/2d$, so expanders mix in $O(\log n)$ and cycles in $\Theta(n^2)$.
- **Coupling**: $\|\mu - \nu\|_{TV} \le \Pr[X \ne Y]$; making two copies of a chain meet bounds $d(t)$, as in the $n\ln n$ bound for the hypercube walk.
- **Metropolis-Hastings** accepts with probability $\min(1, w(y)Q(y,x)/(w(x)Q(x,y)))$ and satisfies detailed balance for $\pi \propto w$; correctness is easy, mixing is the real question.
:::
