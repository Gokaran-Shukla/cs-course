---
title: "Probabilistic models and graphical models"
minutes: 110
objectives:
  - "Write a model as a joint distribution and use Bayes' rule to get posteriors and posterior predictive distributions"
  - "Derive the posterior and predictive distribution of Bayesian linear regression and explain why its error bars grow away from the data"
  - "Read and write directed graphical models, count their parameters and sample from them"
  - "Decide conditional independence with d-separation, including explaining away"
  - "Write undirected models such as the Ising model as factor graphs, and recognise latent-variable models"
---

You have measured the electrical resistivity of a metal wire at six temperatures between 300 K and 400 K, and an engineer
asks what it will be at 900 K, inside a furnace. A least-squares line from ai-201 gives one number. But the engineer's real
question is *how sure are you?* Is the answer good to 1%, or could it be off by a factor of two? Six points over a narrow range
pin down the slope only roughly, and a small error in the slope becomes a large error after extrapolating over 500 K. This
module is about models that answer the second question as naturally as the first: **probabilistic models**, in which every
unknown quantity has a probability distribution and learning means updating those distributions with data. This first lesson
sets up the language: joint distributions, Bayes' rule, the posterior predictive distribution, and **graphical models**,
the diagrams that let you build and reason about models with hundreds of variables without drowning in algebra.

## A model is a joint distribution

A **probabilistic model** is a joint probability distribution over every quantity you care about. It helps to sort them
into three kinds:

| Kind | Symbol | Example (resistivity) |
|---|---|---|
| **Observed** data | $\mathcal D = \{(x_n, y_n)\}$ | the six temperatures and resistivities |
| **Parameters** shared by all data | $\boldsymbol\theta$ | the intercept and slope of the line, the noise level |
| **Latent** (hidden) variables, one per data point | $z_n$ | which of two phases a grain belongs to (later in this lesson) |

Once you have written down the joint distribution $p(\mathcal D, \boldsymbol\theta)$, there is nothing left to invent.
Every question becomes a calculation with the two rules of probability you met in math-222, the **sum rule**
$p(a) = \sum_b p(a, b)$ (an integral for continuous $b$) and the **product rule** $p(a, b) = p(a \mid b)\,p(b)$. Combining
them gives **Bayes' rule**:

$$
\underbrace{p(\boldsymbol\theta \mid \mathcal D)}_{\text{posterior}}
= \frac{\overbrace{p(\mathcal D \mid \boldsymbol\theta)}^{\text{likelihood}}\;\overbrace{p(\boldsymbol\theta)}^{\text{prior}}}
{\underbrace{p(\mathcal D)}_{\text{evidence}}},
\qquad p(\mathcal D) = \int p(\mathcal D \mid \boldsymbol\theta)\,p(\boldsymbol\theta)\,d\boldsymbol\theta .
$$

The **prior** says what you believed about $\boldsymbol\theta$ before the data; the **likelihood** says how probable the data
would be for each value of $\boldsymbol\theta$; the **posterior** is your updated belief; the **evidence** (or **marginal
likelihood**) is the normalising constant, and later in this lesson it becomes a score for comparing whole models.

What do you do with a posterior? You predict. The **posterior predictive distribution** of a new observation averages the
model's predictions over every plausible parameter value, weighted by its posterior probability:

$$
p(y_* \mid x_*, \mathcal D) = \int p(y_* \mid x_*, \boldsymbol\theta)\, p(\boldsymbol\theta \mid \mathcal D)\, d\boldsymbol\theta .
$$

This is the crucial difference from the point estimates of ai-201. There are three levels of commitment:

| Approach | What you keep | Prediction |
|---|---|---|
| **Maximum likelihood** (MLE) | $\hat{\boldsymbol\theta} = \arg\max p(\mathcal D \mid \boldsymbol\theta)$ | $p(y_* \mid x_*, \hat{\boldsymbol\theta})$ |
| **Maximum a posteriori** (MAP) | $\hat{\boldsymbol\theta} = \arg\max p(\mathcal D \mid \boldsymbol\theta)p(\boldsymbol\theta)$ | $p(y_* \mid x_*, \hat{\boldsymbol\theta})$ |
| **Fully Bayesian** | the whole posterior $p(\boldsymbol\theta \mid \mathcal D)$ | the integral above |

You met MAP in ai-201 lesson 4: ridge regression is MAP with a Gaussian prior on the weights. MLE and MAP both throw away
the uncertainty in $\boldsymbol\theta$, so their predictions are overconfident, most of all where data are scarce. The fully
Bayesian prediction keeps it. The price is the integral, and the rest of this module is largely about computing such
integrals: exactly when the model allows (lesson 2), by sampling (lesson 3) or by optimisation (lesson 4).

:::example Is the synthesis recipe reliable?
**Problem.** A new recipe for growing a thin film produced the target crystal phase in 3 of 4 attempts. What is the
probability that the next attempt succeeds?

**Plan.** Model each attempt as a coin flip with unknown success probability $\theta$. Use a prior on $\theta$, update it
with the data, then compute the posterior predictive probability of success.

**Solution.**

1. Likelihood. With $k$ successes in $n$ attempts, $p(\mathcal D \mid \theta) \propto \theta^k(1 - \theta)^{n-k}$.
2. Prior. A **Beta distribution** $\mathrm{Beta}(\theta; a, b) \propto \theta^{a-1}(1-\theta)^{b-1}$ has the same form as the
   likelihood. Take $a = b = 1$, the uniform distribution: no preference.
3. Posterior. Multiply: $p(\theta \mid \mathcal D) \propto \theta^{a + k - 1}(1-\theta)^{b + n - k - 1}$, which is
   $\mathrm{Beta}(a + k, b + n - k) = \mathrm{Beta}(4, 2)$. A prior whose posterior stays in the same family is called
   **conjugate** to the likelihood.
4. Predictive. $p(y_* = 1 \mid \mathcal D) = \int \theta\, p(\theta \mid \mathcal D)\, d\theta = \mathbb E[\theta \mid \mathcal D]
   = \frac{a + k}{a + b + n} = \frac{4}{6} \approx 0.67$.

```python run
import numpy as np
from scipy import stats

a, b, k, n = 1, 1, 3, 4
post = stats.beta(a + k, b + n - k)
print("MLE of theta:                 ", k / n)
print("posterior mean (= predictive):", round(post.mean(), 4))
print("posterior mode (= MAP):       ", (a + k - 1) / (a + b + n - 2))
lo, hi = post.ppf([0.05, 0.95])
print(f"90% credible interval for theta: [{lo:.3f}, {hi:.3f}]")
# Check the predictive by Monte Carlo: draw theta from the posterior, then an outcome given theta.
rng = np.random.default_rng(0)
theta = post.rvs(size=200_000, random_state=rng)
print("Monte Carlo predictive:       ", round(np.mean(rng.random(theta.size) < theta), 4))
```

**Check.** The maximum likelihood answer, 0.75, treats four attempts as conclusive. The Bayesian answer, $2/3$, is pulled
towards $1/2$ because four attempts are not much evidence, and the 90% **credible interval** (an interval holding 90% of
the posterior probability) runs from about 0.34 to 0.92. That width is the honest answer to "how reliable is the recipe?".
This rule, $(k+1)/(n+2)$, is Laplace's **rule of succession**.
:::

## Bayesian linear regression

Now the resistivity question. Map each input to a feature vector $\boldsymbol\phi(x) \in \mathbb R^M$ (for a straight line,
$\boldsymbol\phi(x) = (1, x)$) and stack the training features as rows of the **design matrix** $\Phi \in \mathbb R^{N \times M}$, as
in ai-201 lesson 2. The model is

$$
\mathbf w \sim \mathcal N(\mathbf 0, \alpha^{-1} I), \qquad
y_n \mid \mathbf w \sim \mathcal N(\mathbf w^\top \boldsymbol\phi(x_n), \beta^{-1}) \text{ independently},
$$

with prior **precision** (inverse variance) $\alpha$ and noise precision $\beta$, both fixed for now.

**Deriving the posterior.** Take logs of likelihood times prior and keep only terms that depend on $\mathbf w$:

$$
\log p(\mathbf w \mid \mathcal D) = -\frac{\beta}{2}\lVert \mathbf y - \Phi\mathbf w\rVert^2 - \frac{\alpha}{2}\mathbf w^\top \mathbf w + \text{const}
= -\frac12 \mathbf w^\top(\alpha I + \beta\Phi^\top\Phi)\mathbf w + \beta\,\mathbf w^\top\Phi^\top\mathbf y + \text{const}.
$$

This is a quadratic in $\mathbf w$, so the posterior is Gaussian. A Gaussian $\mathcal N(\mathbf m, S)$ has log density
$-\frac12\mathbf w^\top S^{-1}\mathbf w + \mathbf w^\top S^{-1}\mathbf m + \text{const}$. Matching the quadratic term and then the
linear term (this is **completing the square**) gives

$$
\boxed{S_N^{-1} = \alpha I + \beta\,\Phi^\top\Phi, \qquad \mathbf m_N = \beta\, S_N \Phi^\top \mathbf y .}
$$

The posterior mean $\mathbf m_N = (\Phi^\top\Phi + \tfrac{\alpha}{\beta}I)^{-1}\Phi^\top\mathbf y$ is exactly ridge regression with
$\lambda = \alpha/\beta$: MAP and the posterior mean coincide for a Gaussian. What is new is $S_N$, the posterior covariance.

**Deriving the predictive.** A new target is $y_* = \mathbf w^\top\boldsymbol\phi_* + \varepsilon$, a linear function of the
Gaussian $\mathbf w$ plus independent Gaussian noise. A linear function of a Gaussian is Gaussian, with mean
$\mathbf m_N^\top \boldsymbol\phi_*$ and variance $\boldsymbol\phi_*^\top S_N \boldsymbol\phi_*$; independent variances add, so

$$
p(y_* \mid x_*, \mathcal D) = \mathcal N\!\big(y_*;\ \mathbf m_N^\top\boldsymbol\phi_*,\ \ \sigma_N^2(x_*)\big), \qquad
\sigma_N^2(x_*) = \underbrace{\beta^{-1}}_{\text{noise}} + \underbrace{\boldsymbol\phi_*^\top S_N\boldsymbol\phi_*}_{\text{parameter uncertainty}} .
$$

The first term is the noise you can never remove. The second is your ignorance about $\mathbf w$; it shrinks as data arrive
and grows where $\boldsymbol\phi_*$ points in directions the data did not constrain, such as far outside the measured range.

:::example How far can you trust the extrapolation?
**Problem.** Resistivities (in micro-ohm centimetres) of a copper-like wire, measured with noise standard deviation about 0.02:

| $T$ (K) | 300 | 320 | 340 | 360 | 380 | 400 |
|---|---|---|---|---|---|---|
| $\rho$ | 1.755 | 1.900 | 2.026 | 2.130 | 2.310 | 2.437 |

Predict $\rho$ at 900 K with an uncertainty.

**Plan.** Rescale temperature to $t = (T - 300)/100$ so the weights have similar sizes (the prior treats them alike). Use
features $(1, t)$, a broad prior $\alpha = 0.1$ (prior standard deviation about 3) and $\beta = 1/0.02^2$. Compute the
posterior and the predictive at $t = 6$. Then repeat with a quadratic feature, to see how the answer depends on the model.

**Solution.**

```python run
import numpy as np

T = np.array([300, 320, 340, 360, 380, 400.0])
rho = np.array([1.755, 1.900, 2.026, 2.130, 2.310, 2.437])
t = (T - 300) / 100

def blr(Phi, y, alpha, beta):
    """Posterior mean and covariance of the weights in Bayesian linear regression."""
    S_inv = alpha * np.eye(Phi.shape[1]) + beta * Phi.T @ Phi
    S = np.linalg.inv(S_inv)
    return beta * S @ Phi.T @ y, S

alpha, beta = 0.1, 1 / 0.02**2
for degree in (1, 2):
    feats = lambda t: np.vander(np.atleast_1d(t), degree + 1, increasing=True)   # columns 1, t, t^2...
    m, S = blr(feats(t), rho, alpha, beta)
    for T_new in (400, 600, 900):
        phi = feats((T_new - 300) / 100)[0]
        mean, var = phi @ m, 1 / beta + phi @ S @ phi
        print(f"degree {degree}  T = {T_new} K:  rho = {mean:.3f} +/- {np.sqrt(var):.3f}")
    print("   weights:", np.round(m, 4), " weight std:", np.round(np.sqrt(np.diag(S)), 4))
```

1. With a straight line the slope is $0.678 \pm 0.024$ per 100 K. At 400 K, inside the data, the predictive standard deviation
   is about 0.025, barely more than the noise of 0.02.
2. At 900 K the slope's uncertainty is multiplied by $t = 6$, and the standard deviation grows about fivefold: the prediction
   is $5.82 \pm 0.13$.
3. The quadratic model fits the same six points about as well, but its curvature is barely constrained by data spanning only
   100 K. At 900 K it predicts $7.5 \pm 2.5$: a different central value with an uncertainty almost twenty times larger.

**Check.** Both answers are honest *given their model*. The disagreement between them is a warning that the 900 K prediction
depends on an assumption the data cannot test, namely that the curve stays straight. (For a real metal, the Bloch-Grüneisen
law says resistivity is close to linear well above the Debye temperature, which is the physics that justifies the line.)
A least-squares fit would have given you the central values only.
:::

Before trusting a model you can also *score* it. The evidence $p(\mathbf y)$ of Bayesian linear regression is available in
closed form: marginally, $\mathbf y = \Phi\mathbf w + \boldsymbol\varepsilon$ is a sum of Gaussians, so
$\mathbf y \sim \mathcal N(\mathbf 0,\ \alpha^{-1}\Phi\Phi^\top + \beta^{-1}I)$. A model that is too simple cannot explain the data; a model
that is too flexible spreads its probability over many datasets it could have explained, so it gives the observed one less.
The evidence therefore penalises complexity automatically, an effect called the **Bayesian Occam's razor**. You will compute
it in the exercises, and lesson 5 uses the same quantity to tune Gaussian processes.

## Directed graphical models

The resistivity model had two unknowns. Real models have hundreds: a crystal-growth process has furnace settings, impurity
levels, defect densities, several measured properties, and the dependencies between them. Writing one big joint table is
hopeless: $n$ binary variables need $2^n - 1$ numbers. The way out is to say which variables directly influence which.

A **directed graphical model**, or **Bayesian network**, is a directed acyclic graph (DAG) with one node per variable. The
graph declares that the joint distribution factorises into one conditional per node, given its **parents** $\mathrm{pa}(i)$:

$$
p(x_1, \dots, x_n) = \prod_{i=1}^n p\big(x_i \mid x_{\mathrm{pa}(i)}\big).
$$

Each factor is a **conditional probability table** (CPT) for discrete variables, or any conditional density for continuous
ones. Here is a small network for a semiconductor wafer:

```text
   Contamination (C)        Short anneal (A)
             \                  /
              v                v
                  Defects (D)
              /                \
             v                  v
   Low mobility (M)     Dim photoluminescence (L)
```

$$
p(C, A, D, M, L) = p(C)\,p(A)\,p(D \mid C, A)\,p(M \mid D)\,p(L \mid D).
$$

With binary variables this needs $1 + 1 + 4 + 2 + 2 = 10$ numbers instead of $2^5 - 1 = 31$. A node with $k$ binary parents needs
$2^k$ numbers (one probability per parent configuration), so the cost is set by the largest number of parents, not by the
number of variables.

**Plates.** Models with repeated structure use a **plate**, a box meaning "repeat everything inside $N$ times". Bayesian linear
regression is

```text
         alpha                beta
           |                   |
           v                   |
           w ----------+       |
                       v       v
                 +----------------+
                 |  x_n --> y_n   |
                 |            N   |
                 +----------------+
```

meaning $p(\mathbf w)\prod_{n=1}^N p(y_n \mid x_n, \mathbf w, \beta)$. Shaded nodes in printed diagrams mark observed variables;
in text we will simply say which are observed.

**Ancestral sampling.** A DAG gives you a generator for free: sort the nodes so that parents come before children (a
**topological order**), then sample each node from its conditional given the already-sampled parents. This is how you
simulate data from a model, and it is the starting point for checking a model against reality.

```python run
import numpy as np

rng = np.random.default_rng(0)
# Conditional probability tables (probability that the variable is 1).
p_C, p_A = 0.10, 0.30
p_D = {(0, 0): 0.02, (0, 1): 0.40, (1, 0): 0.60, (1, 1): 0.90}   # P(D=1 | C, A)
p_M = {0: 0.05, 1: 0.70}                                         # P(M=1 | D)
p_L = {0: 0.10, 1: 0.80}                                         # P(L=1 | D)

def sample_wafer():
    C = int(rng.random() < p_C)            # roots first
    A = int(rng.random() < p_A)
    D = int(rng.random() < p_D[(C, A)])    # then children, given their sampled parents
    M = int(rng.random() < p_M[D])
    L = int(rng.random() < p_L[D])
    return C, A, D, M, L

wafers = np.array([sample_wafer() for _ in range(100_000)])
print("fraction with defects:      ", wafers[:, 2].mean().round(4))
print("fraction with low mobility: ", wafers[:, 3].mean().round(4))
# A crude conditional estimate by keeping only matching samples ("rejection sampling"):
dim = wafers[:, 4] == 1
print("P(contamination | dim PL) ~ ", wafers[dim, 0].mean().round(4), f"(from {dim.sum()} samples)")
```

Estimating conditionals by throwing away samples that do not match the evidence works, but it wastes most samples when the
evidence is rare. Lesson 2 computes such conditionals exactly.

## Conditional independence and d-separation

The graph is more than bookkeeping: it encodes **conditional independence** statements. $X$ and $Y$ are conditionally
independent given $Z$, written $X \perp Y \mid Z$, if $p(x, y \mid z) = p(x \mid z)\,p(y \mid z)$: once you know $Z$, learning $Y$
tells you nothing more about $X$. Three patterns of three nodes generate everything:

| Pattern | Graph | Marginally | Given the middle node $B$ |
|---|---|---|---|
| **Chain** | $A \to B \to C$ | dependent | independent: $B$ **blocks** the path |
| **Fork** (common cause) | $A \leftarrow B \to C$ | dependent | independent |
| **Collider** (common effect) | $A \to B \leftarrow C$ | **independent** | **dependent** |

The first two match intuition. Low mobility and dim photoluminescence are correlated, because both are caused by defects;
but if you already know the defect density, one tells you nothing new about the other.

The collider is the surprise. Contamination and a short anneal are independent causes. But once you *observe* defects, they
compete to explain them: learning that the anneal was short makes contamination *less* likely. This is **explaining away**,
or **Berkson's paradox**, and it is why conditioning on a common effect (for example, analysing only the wafers that failed
inspection) can manufacture correlations between causes that are independent in the population.

:::example Explaining away, computed
**Problem.** In the wafer network, how likely is contamination given that defects are present? And given defects *and* a
known short anneal?

**Plan.** Use brute-force **enumeration**: build the full joint table from the factorisation, then apply the definition
$p(C \mid \text{evidence}) = p(C, \text{evidence})/p(\text{evidence})$, summing out the other variables.

**Solution.**

```python run
import itertools
import numpy as np

p_C, p_A = 0.10, 0.30
p_D = {(0, 0): 0.02, (0, 1): 0.40, (1, 0): 0.60, (1, 1): 0.90}
p_M = {0: 0.05, 1: 0.70}
p_L = {0: 0.10, 1: 0.80}
bern = lambda p, x: p if x == 1 else 1 - p

joint = {}
for C, A, D, M, L in itertools.product([0, 1], repeat=5):
    joint[(C, A, D, M, L)] = (bern(p_C, C) * bern(p_A, A) * bern(p_D[(C, A)], D)
                              * bern(p_M[D], M) * bern(p_L[D], L))
print("joint sums to", round(sum(joint.values()), 12))

def prob(**ev):
    """Probability of the evidence, e.g. prob(D=1, A=1), by summing the joint."""
    names = "CADML"
    return sum(p for x, p in joint.items() if all(x[names.index(k)] == v for k, v in ev.items()))

print("P(C=1)            =", round(prob(C=1), 4))
print("P(C=1 | D=1)      =", round(prob(C=1, D=1) / prob(D=1), 4))
print("P(C=1 | D=1, A=1) =", round(prob(C=1, D=1, A=1) / prob(D=1, A=1), 4))
print("P(C=1 | D=1, A=0) =", round(prob(C=1, D=1, A=0) / prob(D=1, A=0), 4))
print("P(C=1 | A=1)      =", round(prob(C=1, A=1) / prob(A=1), 4), " (no evidence on D: unchanged)")
```

1. Observing defects raises the probability of contamination from 0.10 to about 0.36.
2. Also learning that the anneal was short lowers it again, to 0.20: the short anneal explains the defects away.
3. Learning instead that the anneal was *normal* raises it to about 0.77: something has to explain the defects.
4. Without evidence on $D$, the anneal tells you nothing about contamination (0.10 either way): $C \perp A$.

**Check.** The four numbers obey the law of total probability:
$P(C \mid D) = P(C \mid D, A{=}1)P(A{=}1 \mid D) + P(C \mid D, A{=}0)P(A{=}0 \mid D)$; you can confirm it with `prob`.
:::

For larger graphs, **d-separation** reads off every independence the graph guarantees. A path between $X$ and $Y$ (ignoring
arrow directions) is **blocked** by a set $Z$ if it contains a node $B$ such that either

1. $B$ is a chain or fork node on the path and $B \in Z$, or
2. $B$ is a collider on the path and neither $B$ nor any of its descendants is in $Z$.

If every path is blocked, $X$ and $Y$ are **d-separated** by $Z$, and then $X \perp Y \mid Z$ holds in *every* distribution that
factorises over the graph. (Observing a descendant of a collider also unblocks it: dim photoluminescence is noisy evidence
of defects, so it too makes $C$ and $A$ dependent.)

An equivalent test that is easy to program: keep only $X$, $Y$, $Z$ and their ancestors; **moralise** the result by joining
("marrying") every pair of parents that share a child and dropping arrow directions; delete $Z$; then $X$ and $Y$ are
d-separated exactly when they are disconnected. You will implement this in the exercises.

One consequence matters for every algorithm in this module. The **Markov blanket** of a node, its parents, its children and
its children's other parents, d-separates it from everything else. So to update one variable given all the others you only
need to look at its blanket. Gibbs sampling (lesson 3) and mean-field variational inference (lesson 4) are built on this.

## Undirected models and factor graphs

Some dependencies have no natural direction. Neighbouring spins in a magnet influence each other symmetrically; neighbouring
pixels in an image are alike because they are neighbours, not because one causes the other. A **Markov random field**
(MRF), or undirected graphical model, assigns a non-negative **potential** $\psi_c$ to each **clique** $c$ (fully connected set
of nodes) and defines

$$
p(\mathbf x) = \frac{1}{Z}\prod_c \psi_c(\mathbf x_c), \qquad Z = \sum_{\mathbf x}\prod_c \psi_c(\mathbf x_c).
$$

The normaliser $Z$ is the **partition function**, a name borrowed from statistical physics with good reason. The **Ising
model** of a magnet has spins $s_i \in \{-1, +1\}$ on a lattice and energy
$E(\mathbf s) = -J\sum_{\langle ij\rangle} s_i s_j - h\sum_i s_i$, the first sum over neighbouring pairs. At inverse temperature $\beta$
the Boltzmann distribution is

$$
p(\mathbf s) = \frac{1}{Z}e^{-\beta E(\mathbf s)} = \frac1Z \prod_{\langle ij\rangle} e^{\beta J s_i s_j}\prod_i e^{\beta h s_i},
$$

an MRF with one potential per bond and one per site. Separation in an MRF is plain graph separation: $X \perp Y \mid Z$ when every
path from $X$ to $Y$ passes through $Z$. For a strictly positive distribution, the **Hammersley-Clifford theorem** says the two
views agree: such a distribution has these graph-separation independences exactly when it factorises over the cliques.

Computing $Z$ is the central difficulty of undirected models. For $n$ binary spins it is a sum of $2^n$ terms:

```python run
import itertools
import numpy as np

def ising_brute_force(L, beta, J=1.0, h=0.0):
    """Partition function, mean energy and mean |magnetisation| per spin of an L x L Ising model
    with periodic boundaries, by summing over all 2^(L*L) states."""
    Z = E_sum = M_sum = 0.0
    for spins in itertools.product([-1, 1], repeat=L * L):
        s = np.array(spins).reshape(L, L)
        E = -J * np.sum(s * np.roll(s, 1, 0) + s * np.roll(s, 1, 1)) - h * s.sum()
        w = np.exp(-beta * E)
        Z, E_sum, M_sum = Z + w, E_sum + w * E, M_sum + w * abs(s.sum())
    return Z, E_sum / Z / L**2, M_sum / Z / L**2

for beta in (0.1, 0.44, 1.0):
    Z, e, m = ising_brute_force(3, beta)
    print(f"beta = {beta:4}:  Z = {Z:12.4g}   energy/spin = {e:7.3f}   <|m|> = {m:.3f}")
print("a 3x3 lattice has", 2**9, "states; a 10x10 lattice has", f"{2**100:.2e}")
```

At high temperature (small $\beta$) the spins are nearly independent and $\langle|m|\rangle$ is small (for nine independent spins it would be about 0.27); at low temperature they
align. A $3 \times 3$ lattice is easy; a $10 \times 10$ one has about $10^{30}$ states, which no computer can enumerate. Lesson 2
shows how structure makes some such sums cheap (a one-dimensional chain is easy), and lessons 3 and 4 handle the rest.

**Factor graphs.** Both kinds of model are products of factors, and a **factor graph** shows exactly that: a bipartite graph
with variable nodes (circles) and factor nodes (squares), each factor joined to the variables it touches. A Bayesian network
becomes a factor graph with one factor per conditional; an MRF, one factor per potential. Inference algorithms are easiest to
state on factor graphs, which is why lesson 2 uses them.

| | Directed (Bayesian network) | Undirected (MRF) |
|---|---|---|
| Factors | conditionals, each normalised | potentials, unnormalised |
| Normaliser | 1, automatically | $Z$, usually hard |
| Sampling | easy (ancestral) | hard (needs MCMC) |
| Natural for | causes and generative stories | symmetric interactions, images, spins |
| Can express | colliders ("explaining away") | cycles of mutual influence, such as a 4-cycle |

## Latent variables and mixture models

Often the most useful variables in a model are ones you never observe. A **latent variable** is a quantity in the model that
is not in the data. Latent variables let a simple model generate complex data.

The standard example is the **Gaussian mixture model** (GMM). Suppose you measure the lattice parameter of 300 grains from a
sample that contains two crystal phases, without knowing which grain is which. Give each grain a latent label
$z_n \in \{1, \dots, K\}$:

$$
z_n \sim \mathrm{Categorical}(\boldsymbol\pi), \qquad x_n \mid z_n = k \sim \mathcal N(\boldsymbol\mu_k, \Sigma_k).
$$

As a plate diagram: $\boldsymbol\pi \to z_n \to x_n \leftarrow (\boldsymbol\mu_k, \Sigma_k)$, with $z_n, x_n$ inside a plate over $n$ and
$\boldsymbol\mu_k, \Sigma_k$ inside a plate over $k$. Summing out $z_n$ gives the marginal density
$p(x_n) = \sum_k \pi_k\,\mathcal N(x_n; \boldsymbol\mu_k, \Sigma_k)$, a bumpy distribution made from simple pieces. Given the
parameters, Bayes' rule gives each grain's posterior over its label, called its **responsibility**:

$$
r_{nk} = p(z_n = k \mid x_n) = \frac{\pi_k\,\mathcal N(x_n; \boldsymbol\mu_k, \Sigma_k)}{\sum_j \pi_j\,\mathcal N(x_n; \boldsymbol\mu_j, \Sigma_j)} .
$$

```python run
import numpy as np
from scipy import stats

rng = np.random.default_rng(3)
pi, mu, sd = np.array([0.7, 0.3]), np.array([4.05, 4.12]), np.array([0.02, 0.025])   # two phases (angstrom)
z = rng.choice(2, size=300, p=pi)                   # latent phase labels: never observed
x = rng.normal(mu[z], sd[z])                        # observed lattice parameters

def responsibilities(x, pi, mu, sd):
    weighted = pi * stats.norm.pdf(x[:, None], mu, sd)      # shape (N, K)
    return weighted / weighted.sum(axis=1, keepdims=True)

r = responsibilities(x, pi, mu, sd)
for xi, ri in zip(x[:5], r[:5]):
    print(f"x = {xi:.4f}   P(phase 1) = {ri[0]:.3f}   P(phase 2) = {ri[1]:.3f}")
print("hard assignments agree with the hidden labels for", np.mean(r.argmax(1) == z).round(3), "of grains")
```

Here we cheated by using the true parameters. In practice they are unknown too, and learning them while the labels are
hidden is the job of the expectation-maximisation algorithm of lesson 2. Other latent-variable models you will meet:
**hidden Markov models** (a latent chain $z_1 \to z_2 \to \dots$ with an observation hanging off each state; lesson 2),
**factor analysis** and **probabilistic PCA** (continuous latent vectors, a probabilistic version of ai-201's PCA), and the
deep latent-variable models of lesson 7, where a neural network maps a latent vector to an image or a spectrum.

:::warning Common mistakes
1. **Confusing the posterior with the predictive.** The posterior is about parameters; the predictive is about new data and
   includes the noise term $\beta^{-1}$. An error bar on the fitted line is not an error bar on the next measurement.
2. **Reading arrows as causation.** A Bayesian network encodes a factorisation and independences. $A \to B$ and $B \to A$ describe
   the same two-variable distributions. Causal interpretations need extra assumptions.
3. **Forgetting that colliders work backwards.** "No path, so independent" is wrong if you condition on a collider or one of
   its descendants: conditioning *creates* dependence there.
4. **Treating MAP as Bayesian.** MAP adds a prior but still predicts with a single parameter value; it reports no parameter
   uncertainty, and the mode can be a poor summary of a skewed or multimodal posterior.
5. **Using a "flat" prior without thinking about units.** "Uninformative" depends on the scale: a prior variance of 1 is broad
   for weights of order 0.01 and narrow for weights of order 1000. Rescale inputs, as in the resistivity example, so that one
   prior suits every weight.
6. **Multiplying many small probabilities.** Joint probabilities of many variables underflow to zero in floating point. Work
   with log probabilities and the log-sum-exp trick whenever you sum them.
:::

:::quiz Quick check
- q: "In Bayesian linear regression, what happens to the predictive variance at a new input as the number of training points grows without limit?"
  options: ['It goes to zero', 'It approaches the noise variance $\beta^{-1}$', 'It grows without bound', 'It stays equal to the prior variance']
  answer: B
  solution: |
    1. The predictive variance is $\beta^{-1} + \boldsymbol\phi_*^\top S_N\boldsymbol\phi_*$.
    2. As $N$ grows, $S_N^{-1} = \alpha I + \beta\Phi^\top\Phi$ grows, so $S_N$ and the parameter term shrink to zero.
    3. The noise term $\beta^{-1}$ never changes, so the variance tends to $\beta^{-1}$: **B**. A forgets the noise; C and D ignore the data.
- q: "In the network A → B ← C, which statement is true?"
  options: ['A and C are dependent, but independent given B', 'A and C are independent, but can be dependent given B', 'A and C are dependent whatever is observed', 'A and C are independent whatever is observed']
  answer: B
  solution: |
    1. B is a collider. With nothing observed, the path A → B ← C is blocked at the collider, so A and C are independent.
    2. Observing B (or a descendant of B) unblocks the collider; the causes then compete to explain B ("explaining away").
    3. So **B** is right. A describes a chain or fork; C and D ignore the role of observing the collider.
- q: "How many numbers are needed to specify a Bayesian network over 6 binary variables in which every node except the first has exactly two parents (the first has none)?"
  options: ['12', '63', '21', '64']
  answer: C
  solution: |
    1. A binary node with $k$ binary parents needs one probability per parent configuration: $2^k$ numbers.
    2. The root needs $2^0 = 1$; each of the other five needs $2^2 = 4$, giving $1 + 5 \times 4 = 21$: **C**.
    3. B, 63, is the full joint table $2^6 - 1$. A counts two per node; D is $2^6$.
- q: "Which statements about Markov random fields are true? Select all that apply."
  type: multi
  options: ['Their potentials need not be normalised probabilities', 'The partition function Z is a sum over all joint states and is often intractable', 'Ancestral sampling draws exact samples from them', 'The Ising model is an MRF with one potential per bond and one per site']
  answer: [A, B, D]
  solution: |
    1. A is true: potentials are any non-negative functions; the normaliser $Z$ fixes the total.
    2. B is true: $Z$ sums over exponentially many states, which is why inference in MRFs is hard.
    3. C is false: there is no topological order of conditionals to sample from; MRFs usually need MCMC.
    4. D is true: $e^{-\beta E}$ factorises into $e^{\beta J s_i s_j}$ per bond and $e^{\beta h s_i}$ per site.
:::

## Exercises

:::exercise [easy] Counting parameters
A Bayesian network over binary variables is given as a dictionary mapping each node to the list of its parents. Write
`count_params(parents)` returning the number of free parameters (one probability per parent configuration per node), and
`full_table(parents)` returning the number for an unstructured joint table over the same variables.

```python starter
def count_params(parents):
    pass

def full_table(parents):
    pass
```

```python tests
wafer = {"C": [], "A": [], "D": ["C", "A"], "M": ["D"], "L": ["D"]}
assert count_params(wafer) == 10, count_params(wafer)
assert full_table(wafer) == 31
chain = {f"x{i}": ([f"x{i-1}"] if i else []) for i in range(20)}
assert count_params(chain) == 1 + 19 * 2
assert full_table(chain) == 2**20 - 1
assert count_params({"a": []}) == 1
```

:::solution
```python
def count_params(parents):
    return sum(2 ** len(p) for p in parents.values())

def full_table(parents):
    return 2 ** len(parents) - 1
```
Each binary node needs $P(x_i = 1 \mid \text{parents})$ for every one of the $2^{|\mathrm{pa}(i)|}$ parent configurations; the
probability of 0 follows. The full table needs one number per joint state, minus one because they sum to 1. A chain of 20
variables needs 39 numbers instead of about a million: this saving is the point of graphical models.
:::
:::

:::exercise [easy] Beta-Bernoulli updating
Write `beta_update(a, b, outcomes)` that takes a $\mathrm{Beta}(a, b)$ prior and a list of 0/1 outcomes and returns a tuple
`(a_post, b_post, p_next)`: the posterior parameters and the posterior predictive probability that the next outcome is 1.

```python starter
def beta_update(a, b, outcomes):
    pass
```

```python tests
assert beta_update(1, 1, [1, 1, 1, 0]) == (4, 2, 4 / 6)
a, b, p = beta_update(2, 2, [])
assert (a, b) == (2, 2) and abs(p - 0.5) < 1e-12, "no data: posterior = prior"
a, b, p = beta_update(0.5, 0.5, [0] * 10)
assert (a, b) == (0.5, 10.5) and abs(p - 0.5 / 11) < 1e-12
# Sequential updating equals batch updating
a1, b1, _ = beta_update(1, 1, [1, 0])
assert beta_update(a1, b1, [1, 1])[:2] == beta_update(1, 1, [1, 0, 1, 1])[:2]
```

:::solution
```python
def beta_update(a, b, outcomes):
    k = sum(outcomes)
    n = len(outcomes)
    a_post, b_post = a + k, b + n - k
    return a_post, b_post, a_post / (a_post + b_post)
```
Successes add to $a$ and failures to $b$; the predictive probability is the posterior mean $a'/(a' + b')$. The last test shows
a general property of Bayesian updating: today's posterior is tomorrow's prior, and the order of the data does not matter
when they are exchangeable.
:::
:::

:::exercise [medium] Bayesian linear regression from scratch
Write `blr_predict(Phi, y, alpha, beta, Phi_new)` returning `(mean, var)`: arrays of the posterior predictive means and
variances (including noise) at the rows of `Phi_new`. Avoid forming an explicit inverse if you can: use `np.linalg.solve` or a
Cholesky factorisation.

```python starter
import numpy as np

def blr_predict(Phi, y, alpha, beta, Phi_new):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
x = rng.uniform(-1, 1, 30)
Phi = np.column_stack([np.ones(30), x])
y = 0.5 - 2 * x + rng.normal(0, 0.1, 30)
Pn = np.column_stack([np.ones(3), [-1.0, 0.0, 3.0]])
mean, var = blr_predict(Phi, y, 1e-3, 100.0, Pn)
assert mean.shape == (3,) and var.shape == (3,)
S = np.linalg.inv(1e-3 * np.eye(2) + 100 * Phi.T @ Phi)
m = 100 * S @ Phi.T @ y
assert np.allclose(mean, Pn @ m)
assert np.allclose(var, 0.01 + np.einsum("ij,jk,ik->i", Pn, S, Pn))
assert var[2] > var[1], "uncertainty must grow away from the data"
mean0, var0 = blr_predict(Phi[:0], y[:0], 2.0, 100.0, Pn)
assert np.allclose(mean0, 0) and np.allclose(var0, 0.01 + (1 + Pn[:, 1]**2) / 2), "no data: prior predictive"
```

:::hint
$S_N^{-1} = \alpha I + \beta\Phi^\top\Phi$. Solve $S_N^{-1}\mathbf m = \beta\Phi^\top\mathbf y$ for the mean, and
$S_N^{-1}V = \Phi_{\text{new}}^\top$ for $V = S_N\Phi_{\text{new}}^\top$; then the parameter variances are the column-wise
sums of $\Phi_{\text{new}}^\top \odot V$.
:::

:::solution
```python
import numpy as np

def blr_predict(Phi, y, alpha, beta, Phi_new):
    M = Phi.shape[1]
    A = alpha * np.eye(M) + beta * Phi.T @ Phi          # posterior precision S_N^{-1}
    m = np.linalg.solve(A, beta * Phi.T @ y)            # posterior mean
    V = np.linalg.solve(A, Phi_new.T)                   # S_N phi for every new point, as columns
    mean = Phi_new @ m
    var = 1.0 / beta + np.sum(Phi_new.T * V, axis=0)    # phi^T S_N phi, one per point
    return mean, var
```
Solving linear systems is cheaper and more accurate than inverting. With no data the posterior is the prior, so the mean is
0 and the parameter variance is $\boldsymbol\phi^\top\boldsymbol\phi/\alpha$; the last test checks that edge case.
:::
:::

:::exercise [medium] Explaining away on a smaller network
Two independent causes, a faulty sensor ($F$, prior 0.05) and a real overheating event ($H$, prior 0.02), can each trigger an
alarm $A$: $P(A{=}1 \mid F, H)$ is 0.001, 0.95, 0.90, 0.99 for $(F, H) = (0,0), (0,1), (1,0), (1,1)$. Write
`overheating_probs()` returning the tuple $\big(P(H{=}1 \mid A{=}1),\ P(H{=}1 \mid A{=}1, F{=}1)\big)$.

```python starter
def overheating_probs():
    pass
```

```python tests
p1, p2 = overheating_probs()
assert abs(p1 - 0.29717) < 1e-4, p1
assert abs(p2 - 0.02196) < 1e-4, p2
assert p2 < p1, "a known faulty sensor explains the alarm away"
```

:::hint
Enumerate the four $(F, H)$ combinations with $A = 1$, computing $P(F)P(H)P(A{=}1 \mid F, H)$ for each, then normalise over the
cases that match the evidence.
:::

:::solution
```python
def overheating_probs():
    pF, pH = 0.05, 0.02
    pA = {(0, 0): 0.001, (0, 1): 0.95, (1, 0): 0.90, (1, 1): 0.99}
    w = {}
    for f in (0, 1):
        for h in (0, 1):
            w[(f, h)] = (pF if f else 1 - pF) * (pH if h else 1 - pH) * pA[(f, h)]
    p_h_given_a = (w[(0, 1)] + w[(1, 1)]) / sum(w.values())
    p_h_given_af = w[(1, 1)] / (w[(1, 0)] + w[(1, 1)])
    return p_h_given_a, p_h_given_af
```
An alarm on its own makes overheating fairly likely (about 0.30, up from 0.02). Knowing that the sensor is faulty explains the
alarm, so the probability of overheating falls back to about 0.022, barely above its prior. $F$ and $H$ are independent until
you condition on their common effect.
:::
:::

:::exercise [hard] Choosing a model by its evidence
Write `log_evidence(Phi, y, alpha, beta)` returning $\log p(\mathbf y)$ for Bayesian linear regression, using
$\mathbf y \sim \mathcal N(\mathbf 0, \alpha^{-1}\Phi\Phi^\top + \beta^{-1}I)$. Then write `best_degree(x, y, alpha, beta, max_degree)`
returning the polynomial degree $d \in \{0, \dots, \text{max\_degree}\}$ (features $1, x, \dots, x^d$) with the highest evidence.

```python starter
import numpy as np

def log_evidence(Phi, y, alpha, beta):
    pass

def best_degree(x, y, alpha, beta, max_degree):
    pass
```

```python tests
import numpy as np
from scipy import stats
rng = np.random.default_rng(1)
x = np.linspace(-1, 1, 25)
y = 1 - 2 * x + 3 * x**2 + rng.normal(0, 0.1, x.size)
Phi = np.vander(x, 3, increasing=True)
ref = stats.multivariate_normal(np.zeros(25), Phi @ Phi.T / 0.5 + np.eye(25) / 100).logpdf(y)
assert abs(log_evidence(Phi, y, 0.5, 100.0) - ref) < 1e-6
assert best_degree(x, y, 0.5, 100.0, 8) == 2, best_degree(x, y, 0.5, 100.0, 8)
y_lin = 0.3 + 0.8 * x + rng.normal(0, 0.1, x.size)
assert best_degree(x, y_lin, 0.5, 100.0, 8) == 1
```

:::hint
Factor the $N \times N$ covariance $C$ with `np.linalg.cholesky`, $C = LL^\top$. Then $\log|C| = 2\sum_i \log L_{ii}$ and
$\mathbf y^\top C^{-1}\mathbf y = \lVert L^{-1}\mathbf y\rVert^2$, using `scipy.linalg.solve_triangular`. The log density is
$-\frac12\mathbf y^\top C^{-1}\mathbf y - \frac12\log|C| - \frac N2\log 2\pi$.
:::

:::solution
```python
import numpy as np
from scipy.linalg import solve_triangular

def log_evidence(Phi, y, alpha, beta):
    N = len(y)
    C = Phi @ Phi.T / alpha + np.eye(N) / beta
    L = np.linalg.cholesky(C)
    v = solve_triangular(L, y, lower=True)
    return -0.5 * v @ v - np.sum(np.log(np.diag(L))) - 0.5 * N * np.log(2 * np.pi)

def best_degree(x, y, alpha, beta, max_degree):
    scores = [log_evidence(np.vander(x, d + 1, increasing=True), y, alpha, beta)
              for d in range(max_degree + 1)]
    return int(np.argmax(scores))
```
The evidence rises steeply until the model can fit the data, then falls slowly: each extra degree adds a weight whose prior
spreads probability over functions the data rule out, and the determinant term charges for that. No validation set is needed:
the Bayesian Occam's razor is built into the marginal likelihood. (It is only as good as the prior, though: a very broad prior
makes every extra parameter look expensive.)
:::
:::

:::exercise [hard] A d-separation tester
Write `d_separated(edges, X, Y, Z)` where `edges` is a list of `(parent, child)` pairs of a DAG and `X`, `Y`, `Z` are sets of
node names; return `True` if $X$ and $Y$ are d-separated given $Z$. Use the ancestral moral graph test from the lesson.

```python starter
def d_separated(edges, X, Y, Z):
    pass
```

```python tests
wafer = [("C", "D"), ("A", "D"), ("D", "M"), ("D", "L")]
assert d_separated(wafer, {"C"}, {"A"}, set()), "independent causes"
assert not d_separated(wafer, {"C"}, {"A"}, {"D"}), "explaining away"
assert not d_separated(wafer, {"C"}, {"A"}, {"L"}), "a descendant of the collider also unblocks it"
assert not d_separated(wafer, {"M"}, {"L"}, set()), "common cause"
assert d_separated(wafer, {"M"}, {"L"}, {"D"})
assert d_separated(wafer, {"C"}, {"M"}, {"D"}), "chain blocked"
assert not d_separated(wafer, {"C"}, {"M"}, {"A"})
chain = [("a", "b"), ("b", "c"), ("c", "d")]
assert d_separated(chain, {"a"}, {"d"}, {"c"}) and not d_separated(chain, {"a"}, {"d"}, set())
```

:::hint
Step 1: collect the ancestors of $X \cup Y \cup Z$ (including themselves) by walking parent links. Step 2: build an undirected
adjacency over those nodes: each edge whose two ends are both kept, plus an edge between every pair of parents of each kept
node. Step 3: remove $Z$ and search (breadth-first) from $X$; report d-separated if no node of $Y$ is reached.
:::

:::solution
```python
from collections import deque
from itertools import combinations

def d_separated(edges, X, Y, Z):
    parents = {}
    for p, c in edges:
        parents.setdefault(c, set()).add(p)
    # 1. ancestral set of X, Y and Z
    keep, stack = set(), list(X | Y | Z)
    while stack:
        v = stack.pop()
        if v not in keep:
            keep.add(v)
            stack.extend(parents.get(v, ()))
    # 2. moralise: undirected edges plus "marriages" between co-parents
    adj = {v: set() for v in keep}
    for v in keep:
        ps = parents.get(v, set()) & keep
        for p in ps:
            adj[v].add(p); adj[p].add(v)
        for p, q in combinations(ps, 2):
            adj[p].add(q); adj[q].add(p)
    # 3. delete Z and search from X
    seen, queue = set(X), deque(X)
    while queue:
        v = queue.popleft()
        if v in Y:
            return False
        for w in adj[v] - Z - seen:
            seen.add(w); queue.append(w)
    return True
```
Restricting to ancestors removes colliders that are neither observed nor have observed descendants (they cannot unblock a
path). Marrying co-parents adds exactly the dependence that conditioning on their common child creates. After that, plain graph
separation in the undirected graph is the answer: this is the theorem of Lauritzen and colleagues that makes the test work.
:::
:::

:::summary
- A **probabilistic model** is a joint distribution over observed data, parameters and latent variables; Bayes' rule turns prior and likelihood into a **posterior**, and the **posterior predictive** averages predictions over it.
- MLE and MAP keep one parameter value; the fully Bayesian prediction keeps the whole posterior and reports honest uncertainty, largest where data are scarce.
- **Bayesian linear regression** has posterior $\mathcal N(\mathbf m_N, S_N)$ with $S_N^{-1} = \alpha I + \beta\Phi^\top\Phi$, $\mathbf m_N = \beta S_N\Phi^\top\mathbf y$, and predictive variance $\beta^{-1} + \boldsymbol\phi^\top S_N\boldsymbol\phi$; its **evidence** scores whole models.
- A **Bayesian network** factorises the joint as $\prod_i p(x_i \mid \mathrm{pa}(i))$, needs parameters only per local family, and can be sampled ancestrally.
- **d-separation** reads conditional independences off the graph; chains and forks block when observed, **colliders** block unless observed (explaining away).
- **Markov random fields** use unnormalised potentials and a partition function $Z$; the **Ising model** is one, and computing $Z$ is the hard part.
- **Latent-variable models** such as Gaussian mixtures build complex distributions from simple parts; inferring the latents and learning the parameters is the subject of the next lessons.
:::
