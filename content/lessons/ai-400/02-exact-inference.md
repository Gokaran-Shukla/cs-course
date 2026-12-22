---
title: "Exact inference"
minutes: 120
objectives:
  - "Compute marginals and conditionals by variable elimination, and explain why its cost depends on the elimination order and the treewidth"
  - "Run the sum-product and max-product algorithms on chains and trees, including the forward-backward and Viterbi algorithms for hidden Markov models"
  - "Condition and marginalise multivariate Gaussians with the Schur complement"
  - "Derive the expectation-maximisation algorithm as coordinate ascent on a lower bound, and implement it for Gaussian mixtures"
  - "Recognise when exact inference is intractable"
---

A quantum dot under a laser blinks: it switches at random between a bright state and a dark state, and you watch it through a
photon counter that records a noisy number of photons in each millisecond. After 300 milliseconds you want, for every
millisecond, the probability that the dot was bright. The hidden sequence of states has $2^{300} \approx 10^{90}$ possible
values, more than the number of atoms in the observable universe, so summing over them one by one is out of the question.
Yet the answer comes back in a few milliseconds of computer time, *exactly*. The trick is that the model's graph is a chain,
and on a chain (or any tree) the giant sum can be reorganised into a sequence of small ones. This lesson shows how: variable
elimination, message passing, the special magic of Gaussians, and then the expectation-maximisation algorithm, which uses
exact inference as a subroutine to learn models with hidden variables.

## Inference queries and the distributive law

Given a model $p(\mathbf x)$ (lesson 1) and some observed **evidence** $\mathbf x_E = \mathbf e$, the standard **inference queries** are:

| Query | Formula | Example |
|---|---|---|
| **Marginal** | $p(x_i) = \sum_{\mathbf x_{\setminus i}} p(\mathbf x)$ | probability that a wafer has defects |
| **Conditional** (posterior) | $p(x_i \mid \mathbf e) = p(x_i, \mathbf e)/p(\mathbf e)$ | probability of contamination given dim photoluminescence |
| **Evidence** (likelihood) | $p(\mathbf e) = \sum_{\mathbf x_{\setminus E}} p(\mathbf x_{\setminus E}, \mathbf e)$ | how well the model explains the data |
| **MAP** (most probable explanation) | $\arg\max_{\mathbf x_{\setminus E}} p(\mathbf x_{\setminus E} \mid \mathbf e)$ | the single most probable blinking sequence |

Every one is a sum (or a maximum) over exponentially many configurations. Lesson 1 computed them by enumeration, which costs
$O(k^n)$ for $n$ variables with $k$ values each. The entire field of exact inference rests on one line of school algebra, the
**distributive law**:

$$
ab + ac = a(b + c).
$$

The left side costs two multiplications and an addition; the right, one of each. When a factor does not depend on the
variable being summed, pull it out of the sum. Applied systematically, this turns exponential sums into polynomial ones for
models with the right structure.

Take a chain $x_1 \to x_2 \to x_3 \to x_4$ of $k$-valued variables. Its marginal is

$$
p(x_4) = \sum_{x_1}\sum_{x_2}\sum_{x_3} p(x_1)p(x_2 \mid x_1)p(x_3 \mid x_2)p(x_4 \mid x_3)
= \sum_{x_3}p(x_4 \mid x_3)\sum_{x_2}p(x_3 \mid x_2)\underbrace{\sum_{x_1}p(x_2 \mid x_1)p(x_1)}_{m_1(x_2)} .
$$

The innermost sum produces a function of $x_2$ alone, a vector of $k$ numbers called a **message**, at a cost of $k^2$ operations.
Each further step does the same, so a chain of $n$ variables costs $O(nk^2)$ instead of $O(k^n)$.

## Variable elimination

**Variable elimination** generalises this to any graph. Represent the model as a list of **factors** (the conditionals of a
Bayesian network or the potentials of an MRF, each a table over a few variables). To compute a marginal:

1. **Reduce** every factor by the evidence: keep only the slices consistent with the observed values.
2. Choose an **elimination order** for the variables you want to sum out.
3. For each variable $v$ in turn: multiply together all factors that mention $v$, sum $v$ out of the product, and put the
   resulting new factor back in the list.
4. Multiply the remaining factors (they mention only the query variable) and normalise.

The code below implements factors as NumPy arrays with named axes, using `np.einsum` to multiply and sum in one call.

```python run
import numpy as np
from string import ascii_letters

class Factor:
    def __init__(self, vars, table):
        self.vars, self.table = tuple(vars), np.asarray(table, float)

def product_sum(factors, keep):
    """Multiply factors and sum out every variable not in `keep`, in one einsum call."""
    all_vars = sorted({v for f in factors for v in f.vars})
    letter = {v: ascii_letters[i] for i, v in enumerate(all_vars)}
    spec = ",".join("".join(letter[v] for v in f.vars) for f in factors)
    out = tuple(v for v in all_vars if v in keep)
    return Factor(out, np.einsum(spec + "->" + "".join(letter[v] for v in out), *[f.table for f in factors]))

def reduce(f, var, value):
    """Slice a factor at an observed value."""
    if var not in f.vars:
        return f
    i = f.vars.index(var)
    return Factor(f.vars[:i] + f.vars[i + 1:], np.take(f.table, value, axis=i))

def eliminate(factors, order, evidence={}):
    for var, val in evidence.items():
        factors = [reduce(f, var, val) for f in factors]
    largest = 0
    for v in order:
        involved = [f for f in factors if v in f.vars]
        rest = [f for f in factors if v not in f.vars]
        scope = {u for f in involved for u in f.vars} - {v}
        new = product_sum(involved, keep=scope)
        largest = max(largest, len(scope) + 1)       # size of the product formed before summing
        factors = rest + [new]
    result = product_sum(factors, keep={u for f in factors for u in f.vars})
    return result.table / result.table.sum(), largest

# The wafer network of lesson 1: tables indexed [parent values..., own value].
bern = lambda p: [1 - p, p]
pC, pA = Factor("C", bern(0.10)), Factor("A", bern(0.30))
pD = Factor("CAD", [[bern(0.02), bern(0.40)], [bern(0.60), bern(0.90)]])
pM = Factor("DM", [bern(0.05), bern(0.70)])
pL = Factor("DL", [bern(0.10), bern(0.80)])
model = [pC, pA, pD, pM, pL]

post, w = eliminate(model, order=["M", "A", "D"], evidence={"L": 1})
print("P(C | L=1) =", post.round(4), "  largest factor touched", w, "variables")
post, w = eliminate(model, order=["M", "L", "C"], evidence={"D": 1})
print("P(A | D=1) =", post.round(4))
```

The first query is the one lesson 1 estimated by rejection sampling as about 0.25; now it is exact.

**Cost and order.** Each step's cost is exponential in the number of variables in the product it forms. That number depends
on the order: eliminating a variable connects all its neighbours (they now share the new factor), and a bad order creates large
factors early. The smallest achievable "largest factor minus one", over all orders, is the **treewidth** of the graph
(after moralisation for a Bayesian network). Trees have treewidth 1, so they are cheap. An $L \times L$ grid has treewidth $L$, so
exact inference on an $L \times L$ Ising model costs about $2^L$ per step: fine for $L = 20$, hopeless for $L = 1000$. Finding the best
order is itself NP-hard, so in practice greedy heuristics are used, such as **min-degree** (eliminate the variable with fewest
neighbours) or **min-fill** (the one whose elimination adds fewest new edges). And in general, computing marginals of
graphical models is #P-hard; structure is what saves us.

:::example The one-dimensional Ising chain by elimination
**Problem.** Compute the partition function of a ring of $N$ Ising spins with coupling $J$ and field $h$, for $N = 100$, and the
free energy per spin, $f = -\frac{1}{\beta N}\log Z$.

**Plan.** The ring is a single loop of pairwise factors. Write each bond plus half of each site's field as a $2 \times 2$ matrix,
the **transfer matrix** $T_{ss'} = \exp\big(\beta J ss' + \tfrac{\beta h}{2}(s + s')\big)$. Summing out the spins one at a time
around the ring multiplies these matrices, so $Z = \sum_{s_1}(T^N)_{s_1 s_1} = \operatorname{tr} T^N = \lambda_+^N + \lambda_-^N$,
where $\lambda_\pm$ are the eigenvalues of $T$. This is variable elimination, done by physicists since Kramers and Wannier (1941).

**Solution.**

```python run
import itertools
import numpy as np

def transfer_matrix(beta, J, h):
    s = np.array([-1.0, 1.0])
    return np.exp(beta * J * np.outer(s, s) + beta * h / 2 * (s[:, None] + s[None, :]))

def logZ_ring(N, beta, J, h):
    lam = np.linalg.eigvalsh(transfer_matrix(beta, J, h))          # ascending: lam[1] = lambda_plus
    return N * np.log(lam[1]) + np.log1p((lam[0] / lam[1]) ** N)   # log(l+^N + l-^N), safely

def logZ_brute(N, beta, J, h):
    total = 0.0
    for s in itertools.product([-1, 1], repeat=N):
        s = np.array(s)
        total += np.exp(beta * J * np.sum(s * np.roll(s, 1)) + beta * h * s.sum())
    return np.log(total)

beta, J, h = 0.7, 1.0, 0.2
print("N = 12   transfer matrix:", round(logZ_ring(12, beta, J, h), 10),
      "  brute force (4096 states):", round(logZ_brute(12, beta, J, h), 10))
for N in (100, 10_000):
    print(f"N = {N:6d}  free energy per spin = {-logZ_ring(N, beta, J, h) / (beta * N):.8f}")
lam_plus = np.linalg.eigvalsh(transfer_matrix(beta, J, h))[1]
print("N -> infinity:  -log(lambda_+)/beta =", round(-np.log(lam_plus) / beta, 8))
```

1. For $N = 12$ the transfer-matrix answer matches the brute-force sum over $2^{12}$ states to ten digits.
2. For $N = 100$ the brute-force sum would need $10^{30}$ terms; the transfer matrix needs one $2 \times 2$ eigenvalue problem.
3. As $N \to \infty$, $\lambda_-^N$ is negligible and $f \to -\beta^{-1}\log\lambda_+$.

**Check.** The largest eigenvalue has the closed form
$\lambda_+ = e^{\beta J}\cosh\beta h + \sqrt{e^{2\beta J}\sinh^2\beta h + e^{-2\beta J}}$; for $h = 0$ it is $2\cosh\beta J$. Because
$\lambda_+$ is a smooth function of temperature, the one-dimensional chain has no phase transition (Ising's own 1925 result).
The two-dimensional model does have one, and its exact solution by Onsager (1944) needed a much cleverer transfer matrix.
:::

## Message passing on trees: sum-product and max-product

Variable elimination answers one query at a time. If you want the marginal of *every* variable, rerunning it $n$ times repeats
most of the work. On a tree, the intermediate factors are reusable: they are **messages** passed along edges.

On a tree-shaped factor graph, the message from a variable $x$ to a neighbouring factor $f$, and from a factor $f$ to a
variable $x$, are

$$
\mu_{x \to f}(x) = \prod_{g \in \mathrm{ne}(x) \setminus f}\mu_{g \to x}(x), \qquad
\mu_{f \to x}(x) = \sum_{\mathbf x_f \setminus x} f(\mathbf x_f)\prod_{y \in \mathrm{ne}(f)\setminus x}\mu_{y \to f}(y),
$$

and the marginal of any variable is proportional to the product of all its incoming messages,
$p(x) \propto \prod_{f \in \mathrm{ne}(x)}\mu_{f \to x}(x)$. This is the **sum-product algorithm**, also called **belief
propagation**. Start at the leaves, send messages inward to an arbitrary root, then back out: two sweeps compute every marginal
at about twice the cost of one.

Replace every sum by a maximum and you get the **max-product algorithm**, which finds the single most probable configuration
(with back-pointers to recover it). Both are instances of one pattern: any pair of operations in which "multiply" distributes
over "add", such as $(\times, +)$, $(\times, \max)$ or, in log space, $(+, \max)$, gives a valid message-passing algorithm.

### Hidden Markov models

The most important tree of all is the **hidden Markov model** (HMM): a latent chain $z_1 \to z_2 \to \dots \to z_T$ of discrete states
with an observation $x_t$ hanging off each:

$$
p(\mathbf z, \mathbf x) = p(z_1)\prod_{t=2}^T p(z_t \mid z_{t-1})\prod_{t=1}^T p(x_t \mid z_t),
$$

with initial distribution $\pi_k = p(z_1 = k)$, **transition matrix** $A_{jk} = p(z_t = k \mid z_{t-1} = j)$ and **emission
probabilities** $B_k(x_t) = p(x_t \mid z_t = k)$. Sum-product on this chain is the **forward-backward algorithm**:

$$
\alpha_t(k) = p(x_{1:t}, z_t = k) = B_k(x_t)\sum_j \alpha_{t-1}(j)A_{jk}, \qquad
\beta_t(j) = p(x_{t+1:T} \mid z_t = j) = \sum_k A_{jk}B_k(x_{t+1})\beta_{t+1}(k),
$$

starting from $\alpha_1(k) = \pi_k B_k(x_1)$ and $\beta_T = 1$. Then $p(z_t = k \mid \mathbf x) \propto \alpha_t(k)\beta_t(k)$ and
$p(\mathbf x) = \sum_k \alpha_T(k)$. Each step costs $O(K^2)$, the whole thing $O(TK^2)$.

Products of hundreds of probabilities underflow, so in practice you **normalise** each $\alpha_t$ to sum to 1, storing the
normaliser $c_t$; then $\log p(\mathbf x) = \sum_t \log c_t$, and the same $c_t$ rescale the $\beta_t$. Max-product on the chain, in
log space, is the **Viterbi algorithm**:
$\delta_t(k) = \log B_k(x_t) + \max_j[\delta_{t-1}(j) + \log A_{jk}]$, remembering which $j$ achieved each maximum.

:::example Reading a blinking quantum dot
**Problem.** A dot is dark (state 0, mean 3 photons per bin) or bright (state 1, mean 9 photons per bin). It stays dark with
probability 0.95 per bin and bright with probability 0.90. Simulate 300 bins, then recover the hidden states.

**Plan.** Emissions are Poisson: $B_k(x) = e^{-\lambda_k}\lambda_k^x/x!$. Run the scaled forward-backward algorithm for the
posterior marginals and Viterbi for the most probable path, and compare both with the true (simulated) states.

**Solution.**

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(7)
pi = np.array([0.5, 0.5])
A = np.array([[0.95, 0.05], [0.10, 0.90]])
rates = np.array([3.0, 9.0])
T = 300
z = np.zeros(T, int)
z[0] = rng.choice(2, p=pi)
for t in range(1, T):
    z[t] = rng.choice(2, p=A[z[t - 1]])
x = rng.poisson(rates[z])

def forward_backward(pi, A, B):
    """B[t, k] = p(x_t | z_t = k). Returns posterior marginals gamma[t, k] and log p(x)."""
    T, K = B.shape
    alpha, beta, c = np.zeros((T, K)), np.ones((T, K)), np.zeros(T)
    alpha[0] = pi * B[0]
    c[0] = alpha[0].sum(); alpha[0] /= c[0]
    for t in range(1, T):
        alpha[t] = B[t] * (alpha[t - 1] @ A)
        c[t] = alpha[t].sum(); alpha[t] /= c[t]
    for t in range(T - 2, -1, -1):
        beta[t] = A @ (B[t + 1] * beta[t + 1]) / c[t + 1]
    gamma = alpha * beta
    return gamma / gamma.sum(1, keepdims=True), np.log(c).sum()

def viterbi(pi, A, B):
    T, K = B.shape
    logA, logB = np.log(A), np.log(B)
    delta, back = np.log(pi) + logB[0], np.zeros((T, K), int)
    for t in range(1, T):
        scores = delta[:, None] + logA                 # scores[j, k]: come from j, go to k
        back[t] = scores.argmax(0)
        delta = scores.max(0) + logB[t]
    path = [int(delta.argmax())]
    for t in range(T - 1, 0, -1):
        path.append(int(back[t, path[-1]]))
    return np.array(path[::-1])

B = stats.poisson.pmf(x[:, None], rates)               # (T, 2) emission probabilities
gamma, loglik = forward_backward(pi, A, B)
path = viterbi(pi, A, B)
print("log p(x) =", round(loglik, 3))
print("posterior-marginal decoding accuracy:", np.mean(gamma.argmax(1) == z))
print("Viterbi path accuracy:               ", np.mean(path == z))
print("naive threshold (x > 5) accuracy:    ", np.mean((x > 5) == z))
uncertain = np.flatnonzero((gamma[:, 1] > 0.2) & (gamma[:, 1] < 0.8))
print("bins with 0.2 < P(bright) < 0.8:", uncertain[:10], "...")
print("counts there:", x[uncertain[:10]])
```

1. Forward-backward gives $p(z_t = \text{bright} \mid \mathbf x)$ for every bin; choosing the more probable state in each bin is
   about 99% accurate.
2. Viterbi gives the single most probable *sequence*, with similar accuracy here (98%).
3. A threshold on the count alone (at least 6 photons means bright), ignoring time, gets only about 90% right: it cannot use
   the fact that states persist, so every unusually high count in a dark stretch fools it.

**Check.** The uncertain bins mostly have intermediate counts (4 to 7 photons) or sit at switching points, exactly where a human would hesitate. Marginal
decoding maximises the expected number of correct bins; Viterbi maximises the probability of the whole path being right. They can
disagree, and a sequence of individually most probable states may even be impossible under the transition matrix if some
transitions have probability zero.
:::

The same chain structure with continuous Gaussian states and observations gives the **Kalman filter and smoother**, the
forward-backward algorithm of tracking and control; its messages are Gaussians, which is where we go next.

## Gaussians: inference by linear algebra

Discrete variables need tables; continuous variables need integrals. For one family the integrals are closed-form and
inference reduces to linear algebra: the multivariate Gaussian. Partition a Gaussian vector into two blocks,

$$
\begin{pmatrix}\mathbf a\\ \mathbf b\end{pmatrix} \sim \mathcal N\!\left(\begin{pmatrix}\boldsymbol\mu_a\\ \boldsymbol\mu_b\end{pmatrix},
\begin{pmatrix}\Sigma_{aa} & \Sigma_{ab}\\ \Sigma_{ba} & \Sigma_{bb}\end{pmatrix}\right).
$$

**Marginalising** is free: $\mathbf a \sim \mathcal N(\boldsymbol\mu_a, \Sigma_{aa})$; just read off the block. **Conditioning**
needs one linear solve:

$$
\mathbf a \mid \mathbf b \sim \mathcal N\!\big(\boldsymbol\mu_a + \Sigma_{ab}\Sigma_{bb}^{-1}(\mathbf b - \boldsymbol\mu_b),\ \
\Sigma_{aa} - \Sigma_{ab}\Sigma_{bb}^{-1}\Sigma_{ba}\big).
$$

*Why.* Define $\mathbf r = \mathbf a - \Sigma_{ab}\Sigma_{bb}^{-1}\mathbf b$. Its covariance with $\mathbf b$ is
$\Sigma_{ab} - \Sigma_{ab}\Sigma_{bb}^{-1}\Sigma_{bb} = 0$, and uncorrelated jointly Gaussian vectors are independent. So given
$\mathbf b$, $\mathbf a = \mathbf r + \Sigma_{ab}\Sigma_{bb}^{-1}\mathbf b$ has the distribution of $\mathbf r$, shifted. The mean of
$\mathbf r$ is $\boldsymbol\mu_a - \Sigma_{ab}\Sigma_{bb}^{-1}\boldsymbol\mu_b$ and its covariance is
$\Sigma_{aa} - \Sigma_{ab}\Sigma_{bb}^{-1}\Sigma_{ba}$, the **Schur complement** of $\Sigma_{bb}$. Substituting gives the formula.

Three facts to remember: the conditional mean is *linear* in the observation; the conditional covariance does *not depend* on
the observed value; and conditioning never increases variance. Lesson 5 is this formula applied to infinitely many variables:
a Gaussian process is a Gaussian over function values, and prediction is conditioning on the observed ones.

```python run
import numpy as np

# A joint Gaussian model over three properties of a family of alloys (made-up but plausible):
# lattice parameter (angstrom), bulk modulus (GPa), formation energy (eV/atom).
mu = np.array([3.60, 160.0, -0.30])
sd = np.array([0.05, 25.0, 0.08])
corr = np.array([[1.0, -0.8, 0.3],
                 [-0.8, 1.0, -0.5],
                 [0.3, -0.5, 1.0]])
Sigma = corr * np.outer(sd, sd)

def condition(mu, Sigma, obs_idx, obs_val):
    obs_idx = np.asarray(obs_idx)
    rest = np.setdiff1d(np.arange(len(mu)), obs_idx)
    S_ab, S_bb = Sigma[np.ix_(rest, obs_idx)], Sigma[np.ix_(obs_idx, obs_idx)]
    K = np.linalg.solve(S_bb, S_ab.T).T                   # Sigma_ab Sigma_bb^{-1}
    mean = mu[rest] + K @ (obs_val - mu[obs_idx])
    cov = Sigma[np.ix_(rest, rest)] - K @ S_ab.T
    return rest, mean, cov

rest, m, C = condition(mu, Sigma, [0], np.array([3.52]))   # measure a small lattice parameter
print("given a = 3.52:  bulk modulus %.1f +/- %.1f GPa,  formation energy %.3f +/- %.3f eV"
      % (m[0], np.sqrt(C[0, 0]), m[1], np.sqrt(C[1, 1])))
rest, m, C = condition(mu, Sigma, [0, 2], np.array([3.52, -0.45]))
print("also given E_f = -0.45:  bulk modulus %.1f +/- %.1f GPa" % (m[0], np.sqrt(C[0, 0])))
```

A small lattice parameter suggests stiff bonding (a higher bulk modulus) and shrinks its uncertainty from 25 GPa to 15 GPa;
adding the formation energy sharpens it further.

## Learning with hidden variables: expectation-maximisation

So far the parameters were known. Usually they are not, and some variables are never observed. For the two-phase grains of
lesson 1 you know neither the phase means nor which grain belongs to which phase. Maximum likelihood asks for

$$
\hat{\boldsymbol\theta} = \arg\max_{\boldsymbol\theta}\ \log p(\mathbf x \mid \boldsymbol\theta) = \arg\max_{\boldsymbol\theta}\sum_n \log\sum_k \pi_k\,\mathcal N(x_n; \mu_k, \sigma_k^2),
$$

and the log of a sum has no closed-form maximiser. But if you *knew* the labels, the problem would split into fitting one
Gaussian per phase, which is trivial. **Expectation-maximisation** (EM) exploits this.

**The bound.** For any distribution $q(\mathbf z)$ over the latent variables, Jensen's inequality ($\log$ is concave) gives

$$
\log p(\mathbf x \mid \boldsymbol\theta) = \log\sum_{\mathbf z} q(\mathbf z)\frac{p(\mathbf x, \mathbf z \mid \boldsymbol\theta)}{q(\mathbf z)}
\ \ge\ \sum_{\mathbf z} q(\mathbf z)\log\frac{p(\mathbf x, \mathbf z \mid \boldsymbol\theta)}{q(\mathbf z)} =: \mathcal L(q, \boldsymbol\theta).
$$

A short calculation (write $p(\mathbf x, \mathbf z) = p(\mathbf z \mid \mathbf x)p(\mathbf x)$) shows the gap is exactly a KL divergence:

$$
\log p(\mathbf x \mid \boldsymbol\theta) = \mathcal L(q, \boldsymbol\theta) + \mathrm{KL}\big(q(\mathbf z)\,\Vert\,p(\mathbf z \mid \mathbf x, \boldsymbol\theta)\big),
\qquad \mathrm{KL}(q \Vert p) = \sum_{\mathbf z} q\log\frac qp \ge 0 .
$$

**The algorithm.** Maximise $\mathcal L$ by alternating:

* **E-step.** Fix $\boldsymbol\theta^{\text{old}}$; set $q(\mathbf z) = p(\mathbf z \mid \mathbf x, \boldsymbol\theta^{\text{old}})$. This makes the KL
  zero, so the bound touches the log-likelihood. *This is exact inference*: for a mixture, the responsibilities of lesson 1;
  for an HMM, the forward-backward marginals.
* **M-step.** Fix $q$; maximise $\mathcal L(q, \boldsymbol\theta) = \mathbb E_q[\log p(\mathbf x, \mathbf z \mid \boldsymbol\theta)] + \text{const}$
  over $\boldsymbol\theta$. This is a weighted version of complete-data maximum likelihood, usually closed-form.

Each iteration cannot decrease the likelihood:
$\log p(\mathbf x \mid \boldsymbol\theta^{\text{new}}) \ge \mathcal L(q, \boldsymbol\theta^{\text{new}}) \ge \mathcal L(q, \boldsymbol\theta^{\text{old}}) = \log p(\mathbf x \mid \boldsymbol\theta^{\text{old}})$.
That monotonicity is the best debugging test you will ever have for an EM implementation.

**For a Gaussian mixture**, with responsibilities $r_{nk}$ from the E-step and $N_k = \sum_n r_{nk}$, setting derivatives of
$\sum_{n,k} r_{nk}\big[\log\pi_k + \log\mathcal N(x_n; \mu_k, \sigma_k^2)\big]$ to zero (with a Lagrange multiplier for $\sum_k\pi_k = 1$) gives

$$
\pi_k = \frac{N_k}{N}, \qquad \mu_k = \frac{1}{N_k}\sum_n r_{nk}x_n, \qquad \sigma_k^2 = \frac{1}{N_k}\sum_n r_{nk}(x_n - \mu_k)^2 :
$$

the ordinary formulas for a fraction, a mean and a variance, with each point counted fractionally.

:::example Unmixing two crystal phases
**Problem.** From 300 measured lattice parameters (simulated as in lesson 1: phase fractions 0.7 and 0.3, means 4.05 and 4.12
angstrom, standard deviations 0.02 and 0.025), recover the phase fractions, means and widths without knowing any labels.

**Plan.** Initialise the two means at the 25th and 75th percentiles, the widths at the overall standard deviation and the
fractions at one half. Alternate E and M steps, printing the log-likelihood to check it never decreases.

**Solution.**

```python run
import numpy as np
from scipy import stats
from scipy.special import logsumexp

rng = np.random.default_rng(3)
z = rng.choice(2, size=300, p=[0.7, 0.3])
x = rng.normal(np.array([4.05, 4.12])[z], np.array([0.02, 0.025])[z])

def em_gmm_1d(x, pi, mu, sd, iters=200, tol=1e-10):
    history = []
    for it in range(iters):
        # E-step: log of pi_k N(x_n; mu_k, sd_k), normalised in log space for stability
        log_w = np.log(pi) + stats.norm.logpdf(x[:, None], mu, sd)
        log_px = logsumexp(log_w, axis=1)
        r = np.exp(log_w - log_px[:, None])
        history.append(log_px.sum())
        # M-step: weighted fraction, mean and variance per component
        Nk = r.sum(0)
        pi, mu = Nk / len(x), (r * x[:, None]).sum(0) / Nk
        sd = np.sqrt((r * (x[:, None] - mu) ** 2).sum(0) / Nk)
        if it > 0 and history[-1] - history[-2] < tol:
            break
    return pi, mu, sd, np.array(history)

pi, mu, sd, hist = em_gmm_1d(x, np.array([0.5, 0.5]), np.percentile(x, [25, 75]), np.full(2, x.std()))
print("iterations:", len(hist))
print("log-likelihood: first", hist[0].round(2), " after 5", hist[4].round(2), " final", hist[-1].round(2))
print("never decreased:", bool(np.all(np.diff(hist) >= -1e-9)))
print("fractions:", pi.round(3), "  means:", mu.round(4), "  widths:", sd.round(4))
```

1. The log-likelihood climbs quickly in the first few iterations and then creeps up to convergence.
2. It never decreases, as the theory guarantees.
3. The recovered parameters are close to the truth: fractions near 0.7 and 0.3, means near 4.05 and 4.12, widths near 0.02 and 0.025.

**Check.** With 300 grains the standard error of the minority phase's mean is roughly $0.025/\sqrt{90} \approx 0.003$, so recovered
means within a few thousandths of an angstrom of the truth are as good as the data allow.
:::

EM for an HMM, with forward-backward as its E-step, is the **Baum-Welch algorithm**; the M-step re-estimates $A$ from expected
transition counts $\sum_t p(z_{t-1} = j, z_t = k \mid \mathbf x)$. EM is also the template for lesson 4: when the exact posterior in the
E-step is intractable, you restrict $q$ to a simpler family and maximise the same bound. That is variational inference.

## When exact inference is not enough

Exact inference works when the graph has small treewidth (chains, trees, thin grids) or when everything is Gaussian (or, more
generally, conjugate). Outside those islands it fails, and real models usually live outside them:

| Model | Why exact inference fails |
|---|---|
| 2D or 3D Ising model, image MRFs | treewidth grows with the side length of the lattice |
| Bayesian logistic regression, neural network weights | non-conjugate likelihood: the posterior has no closed form |
| Mixture models with priors on all parameters | the posterior over labels and parameters couples everything |
| Topic models, deep latent-variable models | many latent variables, nonlinear links |

There are two broad responses. **Sampling** (lesson 3) draws from the posterior with a Markov chain and estimates any quantity
as an average; it is exact in the limit of infinite computing time. **Variational inference** (lesson 4) replaces the posterior
by the closest member of a tractable family, turning inference into optimisation; it is fast but biased. A third, **loopy belief
propagation**, simply runs sum-product on a graph with cycles and hopes it converges; it often works remarkably well (it decodes
the error-correcting codes in your phone), and its fixed points are those of a variational approximation called the Bethe free
energy, a name that again comes from physics.

:::warning Common mistakes
1. **Underflow in long chains.** Multiplying 300 probabilities gives about $10^{-300}$ or less. Normalise the forward messages at
   every step or work in log space with `logsumexp`; never compute $\prod_t$ directly.
2. **Mixing up $\alpha$ and $\beta$ conventions.** $\alpha_t$ includes the observation $x_t$; $\beta_t$ covers only $x_{t+1:T}$. Getting this
   wrong counts an emission twice or not at all. Test against brute-force enumeration on a tiny problem.
3. **Collapsing mixture components.** If a component's mean lands on one data point and its variance shrinks to zero, the likelihood
   goes to infinity. Add a small floor to variances, or a prior (which turns the M-step into a MAP step).
4. **Trusting one EM run.** EM finds a local maximum, which depends on the initialisation. Run it from several starts (for example,
   k-means initialisations from ai-201) and keep the best likelihood.
5. **Comparing component labels across runs.** The likelihood is unchanged by permuting component labels (**label switching**), so
   "component 1" in one run may be "component 2" in another. Sort components (say, by mean) before comparing.
6. **Inverting covariance matrices.** Use `np.linalg.solve` or a Cholesky factor; explicit inverses lose accuracy when
   covariances are nearly singular.
:::

:::quiz Quick check
- q: "Variable elimination on a chain of n variables, each with k values, costs about"
  options: ['$O(n^2k)$', '$O(k^n)$', '$O(nk^2)$', '$O(nk)$']
  answer: C
  solution: |
    1. Each elimination multiplies a message over one variable by a pairwise factor and sums: a $k \times k$ operation.
    2. There are $n - 1$ such steps, so the cost is $O(nk^2)$: **C**.
    3. B is brute-force enumeration. D would need factors over single variables only; A has the roles of $n$ and $k$ swapped.
- q: "In a scaled forward pass with normalisers c_t, the log-likelihood log p(x_1, ..., x_T) equals"
  options: ['$\sum_t \log c_t$', '$\log c_T$', '$\log\sum_k\alpha_T(k)$ using the scaled $\alpha_T$', '$-\sum_t\log c_t$']
  answer: A
  solution: |
    1. Each $c_t = p(x_t \mid x_{1:t-1})$: the probability of the new observation given the past.
    2. By the chain rule, $p(x_{1:T}) = \prod_t p(x_t \mid x_{1:t-1}) = \prod_t c_t$, so the log is $\sum_t\log c_t$: **A**.
    3. B keeps only the last factor. C is 0, because the scaled $\alpha_T$ sums to 1. D has the wrong sign.
- q: "For a Gaussian vector (a, b), which statements about p(a | b) are true? Select all that apply."
  type: multi
  options: ['Its mean is a linear (affine) function of the observed b', 'Its covariance depends on the observed value of b', 'Its covariance is the Schur complement of the b-block', 'Its variance is never larger than the marginal variance of a']
  answer: [A, C, D]
  solution: |
    1. A is true: the mean is $\mu_a + \Sigma_{ab}\Sigma_{bb}^{-1}(b - \mu_b)$.
    2. B is false: the covariance $\Sigma_{aa} - \Sigma_{ab}\Sigma_{bb}^{-1}\Sigma_{ba}$ does not involve the value of $b$.
    3. C is true: that expression is the Schur complement.
    4. D is true: the subtracted term is positive semidefinite, so variances can only shrink.
- q: "Why does each EM iteration never decrease the log-likelihood?"
  options: ['The M-step is a gradient step with a small enough learning rate', 'The E-step makes the lower bound tight and the M-step cannot lower the bound', 'The KL divergence in the gap is always zero', 'Because the log-likelihood is concave in the parameters']
  answer: B
  solution: |
    1. After the E-step, $\mathcal L(q, \theta^{\text{old}}) = \log p(x \mid \theta^{\text{old}})$.
    2. The M-step maximises $\mathcal L$ over $\theta$, so $\mathcal L(q, \theta^{\text{new}}) \ge \mathcal L(q, \theta^{\text{old}})$, and the bound is below the log-likelihood: **B**.
    3. A is wrong: the M-step is an exact maximisation. C is wrong: the KL is zero only right after the E-step. D is wrong: mixture likelihoods are not concave, which is why EM finds local maxima.
:::

## Exercises

:::exercise [easy] An open Ising chain by elimination
Write `logZ_open_chain(N, beta, J, h)` returning $\log Z$ for an *open* chain of $N$ Ising spins (bonds between neighbours $i, i+1$
only, field on every spin), by eliminating spins one at a time from the left. Keep the message normalised to avoid overflow.

```python starter
import numpy as np

def logZ_open_chain(N, beta, J, h):
    pass
```

```python tests
import itertools
import numpy as np
def brute(N, beta, J, h):
    tot = 0.0
    for s in itertools.product([-1, 1], repeat=N):
        s = np.array(s)
        tot += np.exp(beta * (J * np.sum(s[:-1] * s[1:]) + h * s.sum()))
    return np.log(tot)
for (N, b, J, h) in [(1, 0.5, 1.0, 0.3), (2, 1.0, -1.0, 0.0), (8, 0.7, 1.0, 0.2), (10, 2.0, 0.5, -0.4)]:
    assert abs(logZ_open_chain(N, b, J, h) - brute(N, b, J, h)) < 1e-9, (N, b, J, h)
v = logZ_open_chain(5000, 3.0, 1.0, 0.1)
assert np.isfinite(v), "use normalised messages for long chains"
```

:::solution
```python
import numpy as np

def logZ_open_chain(N, beta, J, h):
    s = np.array([-1.0, 1.0])
    bond = np.exp(beta * J * np.outer(s, s))          # bond[s, s']
    site = np.exp(beta * h * s)
    m, logZ = site.copy(), 0.0                         # message over spin 1
    for _ in range(N - 1):
        m = (m @ bond) * site                          # sum out the previous spin, add the next site
        c = m.sum(); m /= c; logZ += np.log(c)         # normalise and remember the scale
    return logZ + np.log(m.sum())
```
Each step sums one spin out of the product of the current message and one bond factor, then multiplies in the next spin's
field factor: variable elimination along the chain. The running log of the normalisers keeps the result finite for 5,000
spins, where $Z$ itself would overflow.
:::
:::

:::exercise [easy] Conditioning a Gaussian
Write `condition_gaussian(mu, Sigma, obs_idx, obs_val)` returning `(mean, cov)` of the unobserved components (in increasing index
order) given the observed ones.

```python starter
import numpy as np

def condition_gaussian(mu, Sigma, obs_idx, obs_val):
    pass
```

```python tests
import numpy as np
mu = np.array([1.0, 2.0])
S = np.array([[2.0, 1.0], [1.0, 1.0]])
m, C = condition_gaussian(mu, S, [1], np.array([4.0]))
assert np.allclose(m, [3.0]) and np.allclose(C, [[1.0]])
rng = np.random.default_rng(0)
L = rng.normal(size=(4, 4)); S = L @ L.T + 4 * np.eye(4); mu = rng.normal(size=4)
m, C = condition_gaussian(mu, S, [0, 3], np.array([0.5, -1.0]))
P = np.linalg.inv(S)                       # the precision matrix gives the same answer another way
Prr = P[np.ix_([1, 2], [1, 2])]
assert np.allclose(C, np.linalg.inv(Prr))
assert np.allclose(m, mu[[1, 2]] - np.linalg.solve(Prr, P[np.ix_([1, 2], [0, 3])] @ (np.array([0.5, -1.0]) - mu[[0, 3]])))
```

:::solution
```python
import numpy as np

def condition_gaussian(mu, Sigma, obs_idx, obs_val):
    obs_idx = np.asarray(obs_idx)
    rest = np.setdiff1d(np.arange(len(mu)), obs_idx)
    S_ab = Sigma[np.ix_(rest, obs_idx)]
    S_bb = Sigma[np.ix_(obs_idx, obs_idx)]
    K = np.linalg.solve(S_bb, S_ab.T).T
    return mu[rest] + K @ (obs_val - mu[obs_idx]), Sigma[np.ix_(rest, rest)] - K @ S_ab.T
```
In the first test, $\Sigma_{ab}\Sigma_{bb}^{-1} = 1$, so the mean shifts by the full surprise $4 - 2 = 2$ and the variance drops from
2 to $2 - 1 = 1$. The second test checks against the **precision** (inverse covariance) form: the conditional covariance is the
inverse of the precision's block for the unobserved variables, a useful identity in Gaussian graphical models, where zeros in the
precision matrix mark missing edges.
:::
:::

:::exercise [medium] The forward algorithm
Write `hmm_loglik(pi, A, B)` returning $\log p(x_{1:T})$ for an HMM, where `B[t, k]` $= p(x_t \mid z_t = k)$, using the scaled forward
recursion.

```python starter
import numpy as np

def hmm_loglik(pi, A, B):
    pass
```

```python tests
import itertools
import numpy as np
rng = np.random.default_rng(1)
K, T = 3, 6
pi = rng.dirichlet(np.ones(K)); A = rng.dirichlet(np.ones(K), size=K); B = rng.random((T, K))
brute = 0.0
for z in itertools.product(range(K), repeat=T):
    p = pi[z[0]] * B[0, z[0]]
    for t in range(1, T):
        p *= A[z[t - 1], z[t]] * B[t, z[t]]
    brute += p
assert abs(hmm_loglik(pi, A, B) - np.log(brute)) < 1e-10
B_long = rng.random((2000, K)) * 1e-3
assert np.isfinite(hmm_loglik(pi, A, B_long)), "scale the messages"
```

:::hint
$\alpha_1 = \boldsymbol\pi \odot B_1$; $\alpha_t = B_t \odot (\alpha_{t-1}A)$ as a row vector. Divide by the sum at every step and add the
log of that sum to a running total.
:::

:::solution
```python
import numpy as np

def hmm_loglik(pi, A, B):
    alpha = pi * B[0]
    c = alpha.sum(); alpha = alpha / c
    total = np.log(c)
    for t in range(1, len(B)):
        alpha = B[t] * (alpha @ A)
        c = alpha.sum(); alpha = alpha / c
        total += np.log(c)
    return total
```
The brute-force check sums $3^6 = 729$ paths; the forward pass touches $6 \times 3^2$ numbers. With 2,000 steps of probabilities near
$10^{-3}$ the unscaled product would be about $10^{-6000}$, far below the smallest double, while the scaled version stays finite.
:::
:::

:::exercise [medium] Viterbi decoding
Write `viterbi(pi, A, B)` returning the most probable state sequence as a NumPy integer array. Work in log space.

```python starter
import numpy as np

def viterbi(pi, A, B):
    pass
```

```python tests
import itertools
import numpy as np
rng = np.random.default_rng(2)
for trial in range(5):
    K, T = 3, 7
    pi = rng.dirichlet(np.ones(K)); A = rng.dirichlet(np.ones(K), size=K); B = rng.random((T, K))
    best, best_p = None, -1
    for z in itertools.product(range(K), repeat=T):
        p = pi[z[0]] * B[0, z[0]] * np.prod([A[z[t-1], z[t]] * B[t, z[t]] for t in range(1, T)])
        if p > best_p:
            best, best_p = z, p
    assert tuple(viterbi(pi, A, B)) == best, trial
```

:::hint
Keep $\delta_t(k)$, the best log score of any path ending in state $k$ at time $t$, and `back[t, k]`, the previous state on that
best path. Trace back from the best final state.
:::

:::solution
```python
import numpy as np

def viterbi(pi, A, B):
    T, K = B.shape
    logA, logB = np.log(A), np.log(B)
    delta = np.log(pi) + logB[0]
    back = np.zeros((T, K), int)
    for t in range(1, T):
        scores = delta[:, None] + logA          # [previous j, next k]
        back[t] = scores.argmax(axis=0)
        delta = scores.max(axis=0) + logB[t]
    path = [int(delta.argmax())]
    for t in range(T - 1, 0, -1):
        path.append(int(back[t, path[-1]]))
    return np.array(path[::-1])
```
This is the forward algorithm with the sum replaced by a maximum (max-product), plus back-pointers. Because the maximisation
distributes over the chain exactly as the sum does, the same $O(TK^2)$ cost finds the best of $K^T$ paths.
:::
:::

:::exercise [hard] Posterior marginals by forward-backward
Write `posterior_marginals(pi, A, B)` returning a `(T, K)` array whose row $t$ is $p(z_t \mid x_{1:T})$, using scaled forward and
backward passes.

```python starter
import numpy as np

def posterior_marginals(pi, A, B):
    pass
```

```python tests
import itertools
import numpy as np
rng = np.random.default_rng(3)
K, T = 2, 7
pi = rng.dirichlet(np.ones(K)); A = rng.dirichlet(np.ones(K), size=K); B = rng.random((T, K))
G = np.zeros((T, K))
for z in itertools.product(range(K), repeat=T):
    p = pi[z[0]] * B[0, z[0]] * np.prod([A[z[t-1], z[t]] * B[t, z[t]] for t in range(1, T)])
    for t in range(T):
        G[t, z[t]] += p
G /= G.sum(1, keepdims=True)
out = posterior_marginals(pi, A, B)
assert out.shape == (T, K)
assert np.allclose(out, G), np.abs(out - G).max()
out = posterior_marginals(pi, A, rng.random((3000, K)) * 1e-4)
assert np.all(np.isfinite(out)) and np.allclose(out.sum(1), 1)
```

:::hint
Store the forward normalisers $c_t$. Initialise $\beta_T = 1$ and use
$\beta_t = A(B_{t+1} \odot \beta_{t+1})/c_{t+1}$. Then normalise each row of $\alpha \odot \beta$ (with scaled messages the rows already
sum to 1 up to rounding).
:::

:::solution
```python
import numpy as np

def posterior_marginals(pi, A, B):
    T, K = B.shape
    alpha, beta, c = np.zeros((T, K)), np.ones((T, K)), np.zeros(T)
    alpha[0] = pi * B[0]
    c[0] = alpha[0].sum(); alpha[0] /= c[0]
    for t in range(1, T):
        alpha[t] = B[t] * (alpha[t - 1] @ A)
        c[t] = alpha[t].sum(); alpha[t] /= c[t]
    for t in range(T - 2, -1, -1):
        beta[t] = A @ (B[t + 1] * beta[t + 1]) / c[t + 1]
    g = alpha * beta
    return g / g.sum(axis=1, keepdims=True)
```
With scaling, $\hat\alpha_t(k) = p(z_t = k \mid x_{1:t})$ and $\hat\beta_t(k) = p(x_{t+1:T} \mid z_t = k)/p(x_{t+1:T} \mid x_{1:t})$, so their product
is exactly $p(z_t = k \mid x_{1:T})$. The brute-force check sums over all $2^7$ paths, adding each path's probability to the marginal of
every state it visits.
:::
:::

:::exercise [hard] EM for a one-dimensional Gaussian mixture
Write `em_gmm(x, K, iters, seed)` that fits a $K$-component 1D Gaussian mixture by EM and returns `(pi, mu, sd, history)`, where
`history` is the list of log-likelihoods, one per iteration (computed in the E-step). Initialise the means at $K$ distinct
randomly chosen data points, the standard deviations at the data's standard deviation and the weights uniformly. Floor the
standard deviations at `1e-3 * x.std()` to avoid collapse. Return components sorted by mean.

```python starter
import numpy as np

def em_gmm(x, K, iters=300, seed=0):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(10)
z = rng.choice(3, size=1500, p=[0.5, 0.3, 0.2])
x = rng.normal(np.array([-2.0, 1.0, 4.0])[z], np.array([0.5, 0.7, 0.4])[z])
best = max((em_gmm(x, 3, 300, s) for s in range(4)), key=lambda out: out[3][-1])
pi, mu, sd, hist = best
assert np.all(np.diff(hist) > -1e-8), "EM must never decrease the log-likelihood"
assert np.allclose(mu, [-2, 1, 4], atol=0.15), mu
assert np.allclose(pi, [0.5, 0.3, 0.2], atol=0.05), pi
assert np.allclose(sd, [0.5, 0.7, 0.4], atol=0.1), sd
assert np.all(np.diff(mu) > 0), "sort the components by mean"
```

:::hint
Compute the E-step in log space: `log_w = np.log(pi) + scipy.stats.norm.logpdf(x[:, None], mu, sd)`, then
`log_px = scipy.special.logsumexp(log_w, axis=1)`, and the responsibilities are `np.exp(log_w - log_px[:, None])`. The
log-likelihood for the history is `log_px.sum()`.
:::

:::solution
```python
import numpy as np
from scipy import stats
from scipy.special import logsumexp

def em_gmm(x, K, iters=300, seed=0):
    rng = np.random.default_rng(seed)
    mu = rng.choice(x, size=K, replace=False)
    sd = np.full(K, x.std())
    pi = np.full(K, 1.0 / K)
    floor = 1e-3 * x.std()
    history = []
    for _ in range(iters):
        log_w = np.log(pi) + stats.norm.logpdf(x[:, None], mu, sd)
        log_px = logsumexp(log_w, axis=1)
        history.append(log_px.sum())
        r = np.exp(log_w - log_px[:, None])
        Nk = r.sum(axis=0)
        pi = Nk / len(x)
        mu = (r * x[:, None]).sum(axis=0) / Nk
        sd = np.maximum(np.sqrt((r * (x[:, None] - mu) ** 2).sum(axis=0) / Nk), floor)
    order = np.argsort(mu)
    return pi[order], mu[order], sd[order], history
```
The E-step is exact posterior inference over each point's label; the M-step refits fractions, means and widths with fractional
counts. The tests run four random starts and keep the one with the highest final likelihood, the standard defence against local
maxima, then check monotonicity and parameter recovery. Sorting by mean removes the label-switching ambiguity.
:::
:::

:::summary
- Exact inference reorganises exponential sums with the **distributive law**; **variable elimination** sums variables out one at a time, at a cost exponential in the largest factor it creates, which is governed by the **treewidth** and the elimination order.
- The 1D Ising **transfer matrix** is variable elimination on a ring: $Z = \operatorname{tr}T^N = \lambda_+^N + \lambda_-^N$.
- On trees, **sum-product** (belief propagation) computes all marginals in two sweeps; **max-product** finds the most probable configuration. For HMMs these are **forward-backward** and **Viterbi**, both $O(TK^2)$; normalise messages to avoid underflow.
- Gaussians make inference linear algebra: marginalise by taking blocks, condition with the **Schur complement**; the conditional mean is linear in the data and the conditional covariance does not depend on it.
- **EM** maximises the lower bound $\mathcal L(q, \theta) = \log p(\mathbf x \mid \theta) - \mathrm{KL}(q \Vert p(\mathbf z \mid \mathbf x, \theta))$ by alternating exact inference (E) and weighted maximum likelihood (M); the likelihood never decreases, but EM finds local maxima.
- Large treewidth or non-conjugate models make exact inference intractable; MCMC (lesson 3) and variational inference (lesson 4) take over.
:::
