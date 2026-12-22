---
title: "Deep generative models: VAEs and diffusion"
minutes: 130
objectives:
  - "Explain deep latent-variable models and why amortised variational inference is needed to train them"
  - "Derive the variational autoencoder objective and train a VAE in NumPy with hand-written gradients and the reparameterisation trick"
  - "Diagnose VAE behaviour: blurry samples, posterior collapse, the beta trade-off, and the link to probabilistic PCA"
  - "Derive the forward diffusion process, the noise-prediction objective and the reverse sampler, and connect them to score functions and Langevin dynamics"
  - "Compare the main families of generative models and how they are evaluated, including for scientific data"
---

A diffractometer produces thousands of spectra, each a curve of 32 intensities, and each looks like a peak whose position and width
depend on the sample. Nobody told the computer that "position" and "width" exist. Could a model discover, from the spectra alone, that
two numbers suffice to describe them, and then generate new, realistic spectra on demand? Scale the same question up and you get the
models that generate images from text, propose new molecules and predict stable crystal structures. They are **deep generative models**:
probability distributions over complicated data, parameterised by neural networks. This lesson builds the two most important families from
the probabilistic tools of this module. The **variational autoencoder** (VAE) is a latent-variable model (lesson 1) trained by variational
inference (lesson 4) with the reparameterisation trick. The **diffusion model** learns to reverse a gradual noising process, and samples
by a Langevin-like dynamics (lesson 3) driven by a learned gradient of the log density. You will train a VAE in pure NumPy and run a
diffusion sampler, and see what each gets right and wrong.

## Deep latent-variable models

A **deep latent-variable model** generates data in two steps: draw a low-dimensional latent code, then push it through a neural network,
the **decoder** or **generator**:

$$
\mathbf z \sim p(\mathbf z) = \mathcal N(\mathbf 0, I), \qquad \mathbf x \mid \mathbf z \sim p_{\boldsymbol\theta}(\mathbf x \mid \mathbf z) = \mathcal N\big(\mathbf g_{\boldsymbol\theta}(\mathbf z), \sigma_x^2 I\big).
$$

It is the Gaussian mixture of lesson 1 with a continuum of components, one per $\mathbf z$, arranged along a curved low-dimensional surface
(a **manifold**) drawn by $\mathbf g_{\boldsymbol\theta}$. With a linear $\mathbf g$ it is **probabilistic PCA** (Tipping and Bishop, 1999); with a neural
network it can represent spectra, images or molecules.

To fit it by maximum likelihood we need $\log p_{\boldsymbol\theta}(\mathbf x) = \log\int p_{\boldsymbol\theta}(\mathbf x \mid \mathbf z)p(\mathbf z)\,d\mathbf z$, an integral over $\mathbf z$
through a neural network: intractable. EM (lesson 2) would need the posterior $p_{\boldsymbol\theta}(\mathbf z \mid \mathbf x)$, also intractable. MCMC for every
data point at every training step would be far too slow. The way out is variational inference, with one more idea.

## The variational autoencoder

Lesson 4's ELBO, for one data point with an approximate posterior $q(\mathbf z \mid \mathbf x)$, is

$$
\log p_{\boldsymbol\theta}(\mathbf x) \ \ge\ \mathcal L(\boldsymbol\theta, \boldsymbol\phi; \mathbf x) =
\underbrace{\mathbb E_{q_{\boldsymbol\phi}(\mathbf z \mid \mathbf x)}\big[\log p_{\boldsymbol\theta}(\mathbf x \mid \mathbf z)\big]}_{\text{reconstruction}}
- \underbrace{\mathrm{KL}\big(q_{\boldsymbol\phi}(\mathbf z \mid \mathbf x)\,\Vert\,p(\mathbf z)\big)}_{\text{regulariser}} .
$$

Fitting a separate $q$ for each of a million data points would be hopeless. **Amortised inference** trains a second network, the **encoder**
or **inference network**, that maps any $\mathbf x$ to the parameters of its approximate posterior:

$$
q_{\boldsymbol\phi}(\mathbf z \mid \mathbf x) = \mathcal N\big(\boldsymbol\mu_{\boldsymbol\phi}(\mathbf x), \mathrm{diag}(\boldsymbol\sigma^2_{\boldsymbol\phi}(\mathbf x))\big).
$$

The cost of inference is paid once, in training, and afterwards encoding a new point is one forward pass. Encoder and decoder together
look like an **autoencoder** (ai-300) with noise injected in the middle, hence the name (Kingma and Welling, 2014; Rezende, Mohamed and
Wierstra, 2014). Training maximises the average ELBO over the data with respect to *both* $\boldsymbol\theta$ and $\boldsymbol\phi$.

Each term is easy to estimate:

* **KL term**, in closed form for diagonal Gaussians against $\mathcal N(\mathbf 0, I)$ (the formula of lesson 4, summed over dimensions):
  $\mathrm{KL} = \frac12\sum_j\big(\sigma_j^2 + \mu_j^2 - 1 - \log\sigma_j^2\big)$.
* **Reconstruction term**, by one reparameterised sample $\mathbf z = \boldsymbol\mu + \boldsymbol\sigma\odot\boldsymbol\epsilon$: for a Gaussian decoder it is
  $-\frac{1}{2\sigma_x^2}\lVert\mathbf x - \mathbf g_{\boldsymbol\theta}(\mathbf z)\rVert^2$ plus a constant.

So the per-example loss (the negative ELBO) is a squared reconstruction error plus a KL penalty that pulls every code towards the prior.
Because $\mathbf z$ is a differentiable function of $\boldsymbol\phi$ through the reparameterisation, ordinary backpropagation trains both networks
at once.

:::example A VAE that discovers peak position and width
**Problem.** Generate 2,000 noisy spectra of 32 points, each a Gaussian peak with random position (0.25 to 0.75) and width (0.04 to 0.10)
plus noise of standard deviation 0.02. Train a VAE with a two-dimensional latent space, with no access to the positions and widths, and
test whether the latent code has captured them.

**Plan.** Encoder: $32 \to 64$ (tanh) $\to$ mean and log-variance in 2 dimensions. Decoder: $2 \to 64$ (tanh) $\to 32$. Decoder noise
$\sigma_x = 0.04$. Write the forward pass, the loss and the backward pass by hand (the chain rule, as in ai-300), check the gradient
numerically, and train with Adam on mini-batches of 64. Afterwards, measure how well a nearest-neighbour regression on the latent means
predicts the hidden position and width, and decode samples from the prior.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
grid = np.linspace(0, 1, 32)
pos, width = rng.uniform(0.25, 0.75, 2000), rng.uniform(0.04, 0.10, 2000)
X = np.exp(-0.5 * ((grid - pos[:, None]) / width[:, None]) ** 2) + rng.normal(0, 0.02, (2000, 32))

D, H, Z, sx2 = 32, 64, 2, 0.04**2
def init(rng):
    s = lambda a, b: rng.normal(0, 1 / np.sqrt(a), (a, b))
    return {"W1": s(D, H), "b1": np.zeros(H), "Wm": s(H, Z), "bm": np.zeros(Z), "Wv": 0.1 * s(H, Z), "bv": np.zeros(Z),
            "W2": s(Z, H), "b2": np.zeros(H), "W3": s(H, D), "b3": np.zeros(D)}

def loss_and_grads(P, x, eps):
    B = len(x)
    # forward: encoder, reparameterised sample, decoder
    h1 = np.tanh(x @ P["W1"] + P["b1"])
    mu, lv = h1 @ P["Wm"] + P["bm"], h1 @ P["Wv"] + P["bv"]
    sd = np.exp(0.5 * lv)
    z = mu + sd * eps
    h2 = np.tanh(z @ P["W2"] + P["b2"])
    xh = h2 @ P["W3"] + P["b3"]
    rec = 0.5 * np.sum((x - xh) ** 2) / sx2 / B
    kl = 0.5 * np.sum(np.exp(lv) + mu**2 - 1 - lv) / B
    # backward: the chain rule, layer by layer
    G = {}
    d_xh = (xh - x) / sx2 / B
    G["W3"], G["b3"] = h2.T @ d_xh, d_xh.sum(0)
    d_a2 = (d_xh @ P["W3"].T) * (1 - h2**2)
    G["W2"], G["b2"] = z.T @ d_a2, d_a2.sum(0)
    d_z = d_a2 @ P["W2"].T
    d_mu = d_z + mu / B                                     # through z = mu + sd * eps, plus the KL term
    d_lv = d_z * eps * 0.5 * sd + 0.5 * (np.exp(lv) - 1) / B
    G["Wm"], G["bm"], G["Wv"], G["bv"] = h1.T @ d_mu, d_mu.sum(0), h1.T @ d_lv, d_lv.sum(0)
    d_a1 = (d_mu @ P["Wm"].T + d_lv @ P["Wv"].T) * (1 - h1**2)
    G["W1"], G["b1"] = x.T @ d_a1, d_a1.sum(0)
    return rec, kl, G

# 1. gradient check on one weight, with the noise eps held fixed
P, eps = init(rng), rng.normal(size=(8, Z))
_, _, G = loss_and_grads(P, X[:8], eps)
P["W1"][3, 5] += 1e-6; up = sum(loss_and_grads(P, X[:8], eps)[:2])
P["W1"][3, 5] -= 2e-6; down = sum(loss_and_grads(P, X[:8], eps)[:2]); P["W1"][3, 5] += 1e-6
print(f"gradient check: analytic {G['W1'][3, 5]:.6f}, numerical {(up - down) / 2e-6:.6f}")

# 2. train with Adam
P = init(np.random.default_rng(1))
M = {k: np.zeros_like(v) for k, v in P.items()}; V = {k: np.zeros_like(v) for k, v in P.items()}
for step in range(1, 6001):
    idx = rng.integers(0, len(X), 64)
    rec, kl, G = loss_and_grads(P, X[idx], rng.normal(size=(64, Z)))
    for k in P:
        M[k] = 0.9 * M[k] + 0.1 * G[k]; V[k] = 0.999 * V[k] + 0.001 * G[k] ** 2
        P[k] -= 2e-3 * (M[k] / (1 - 0.9**step)) / (np.sqrt(V[k] / (1 - 0.999**step)) + 1e-8)
    if step % 1500 == 0:
        print(f"step {step}: reconstruction {rec:6.2f}   KL {kl:5.2f}   negative ELBO {rec + kl:6.2f}")

# 3. what did the latent space learn?
mu = np.tanh(X @ P["W1"] + P["b1"]) @ P["Wm"] + P["bm"]
recon = np.tanh(mu @ P["W2"] + P["b2"]) @ P["W3"] + P["b3"]
print("reconstruction rms error:", np.sqrt(np.mean((recon - X) ** 2)).round(4), "(noise level 0.02)")
d = ((mu[:, None, :] - mu[None, :, :]) ** 2).sum(-1); np.fill_diagonal(d, np.inf)
nn = np.argsort(d, axis=1)[:, :10]                          # 10 nearest neighbours in latent space
for name, v in (("position", pos), ("width", width)):
    print(f"{name} predicted from the latent code: R^2 = {1 - np.var(v - v[nn].mean(1)) / np.var(v):.3f}")
# 4. generate new spectra from the prior
new = np.tanh(np.random.default_rng(9).normal(size=(5, Z)) @ P["W2"] + P["b2"]) @ P["W3"] + P["b3"]
print("generated spectra: peak positions", grid[new.argmax(1)].round(2), " peak heights", new.max(1).round(2))
```

1. The numerical and analytic gradients agree to many digits, so the backward pass is right.
2. The negative ELBO falls during training; the KL settles at about 8 nats per spectrum (it measures how much information each code
   carries about its input).
3. Reconstructions are within about 0.03 of the data: close to the noise level, so the model reconstructs the peaks, not the noise.
4. Nearest neighbours in the two-dimensional latent space predict the hidden position almost perfectly and the width very well: the
   VAE has discovered both factors without labels.
5. Codes drawn from the prior decode to single peaks at sensible positions with heights near 1.

**Check.** The latent coordinates need not *be* position and width; any smooth invertible re-parameterisation of them is equally good for the
ELBO, which is why we tested with a nonlinear (nearest-neighbour) predictor rather than a linear fit. Some generated spectra have peak heights
around 0.9: they come from regions of latent space between the training codes, the "holes" that make VAE samples less crisp than the
data.
:::

## What VAEs learn, and where they struggle

**Blurriness.** A Gaussian decoder with a fixed $\sigma_x$ makes the reconstruction term a squared error. When the posterior $q(\mathbf z \mid \mathbf x)$ is
uncertain, the best decoder output is the *average* of the plausible reconstructions, and averages of sharp images are blurry. The size of
$\sigma_x$ sets the exchange rate between reconstruction and KL: small $\sigma_x$ demands detailed reconstructions and allows more information in $\mathbf z$.

**The beta trade-off.** Multiplying the KL term by $\beta$ gives the **$\beta$-VAE** (Higgins and colleagues, 2017). $\beta > 1$ squeezes the code
towards the prior, often producing more **disentangled** latents (one coordinate per factor of variation) at the cost of worse reconstructions;
$\beta < 1$ does the reverse. It is the same rate-distortion trade-off that information theory describes for lossy compression.

**Posterior collapse.** With a very powerful decoder (for example, an autoregressive one that can model $\mathbf x$ on its own), the optimiser can set
$q(\mathbf z \mid \mathbf x) = p(\mathbf z)$ for every $\mathbf x$, making the KL zero, and ignore the latent code entirely. Warning sign: a KL term near zero.
Remedies include annealing $\beta$ from 0 up to 1 during training and "free bits" (no penalty for the first few nats of KL per dimension).

**Tighter bounds.** The **importance-weighted autoencoder** (IWAE; Burda, Grosse and Salakhutdinov, 2016) averages $K$ importance weights
inside the logarithm, $\log\frac1K\sum_k p(\mathbf x, \mathbf z_k)/q(\mathbf z_k \mid \mathbf x)$, a bound that tightens towards $\log p(\mathbf x)$ as $K$ grows. The
same estimator, with large $K$, is how VAE likelihoods are reported.

**Latent spaces for search.** A VAE's continuous latent space can be searched. Gómez-Bombarelli and colleagues (2018) trained a VAE on molecules
written as text strings and ran Bayesian optimisation (lesson 6) in its latent space to find molecules with better predicted properties, a
template now used for materials and proteins too. The catch: much of the latent space decodes to invalid or unrealistic structures, so the
search needs constraints.

:::aside The linear VAE is probabilistic PCA
With a linear decoder $\mathbf g(\mathbf z) = W\mathbf z + \mathbf b$ and Gaussian noise, the model is probabilistic PCA, whose exact posterior is Gaussian with a
covariance that does not depend on $\mathbf x$. A linear Gaussian encoder can then represent the exact posterior, the ELBO is tight at the optimum,
and the VAE recovers the maximum-likelihood principal subspace of ai-201's PCA (Lucas and colleagues, 2019, analysed exactly this case). Every
nonlinear VAE is thus a curved generalisation of PCA with a probabilistic reading. In the linear case one can also see posterior collapse
cleanly: latent directions whose data variance is below the noise level $\sigma_x^2$ are switched off, with KL exactly zero.
:::

## Diffusion models

VAEs compress. **Diffusion models** take a different route: destroy the data with noise, step by step, and learn to undo each step. The idea
comes from non-equilibrium thermodynamics (Sohl-Dickstein and colleagues, 2015); Ho, Jain and Abbeel's **denoising diffusion probabilistic
models** (DDPM, 2020) made it work at scale, and Song and colleagues (2021) unified it with **score-based** models.

**The forward process** is a fixed Markov chain that adds Gaussian noise with a schedule $\beta_1, \dots, \beta_T$ (small, increasing):

$$
q(\mathbf x_t \mid \mathbf x_{t-1}) = \mathcal N\big(\sqrt{1 - \beta_t}\,\mathbf x_{t-1},\ \beta_t I\big).
$$

Write $\alpha_t = 1 - \beta_t$ and $\bar\alpha_t = \prod_{s \le t}\alpha_s$. Composing Gaussian steps gives a Gaussian, and induction on $t$ shows

$$
q(\mathbf x_t \mid \mathbf x_0) = \mathcal N\big(\sqrt{\bar\alpha_t}\,\mathbf x_0,\ (1 - \bar\alpha_t)I\big), \qquad \text{i.e.}\quad
\mathbf x_t = \sqrt{\bar\alpha_t}\,\mathbf x_0 + \sqrt{1 - \bar\alpha_t}\,\boldsymbol\epsilon,\ \ \boldsymbol\epsilon \sim \mathcal N(\mathbf 0, I).
$$

*Inductive step:* if $\mathbf x_{t-1} = \sqrt{\bar\alpha_{t-1}}\mathbf x_0 + \sqrt{1 - \bar\alpha_{t-1}}\boldsymbol\epsilon'$, then
$\mathbf x_t = \sqrt{\alpha_t}\mathbf x_{t-1} + \sqrt{\beta_t}\boldsymbol\epsilon''$ has mean $\sqrt{\bar\alpha_t}\mathbf x_0$ and variance
$\alpha_t(1 - \bar\alpha_{t-1}) + \beta_t = 1 - \bar\alpha_t$. So you can jump to any noise level in one step. With $\bar\alpha_T \approx 0$, $\mathbf x_T$ is
essentially pure noise $\mathcal N(\mathbf 0, I)$, whatever the data.

**The reverse process.** Generation runs the chain backwards, from noise to data, with learned Gaussian steps
$p_{\boldsymbol\theta}(\mathbf x_{t-1} \mid \mathbf x_t) = \mathcal N(\boldsymbol\mu_{\boldsymbol\theta}(\mathbf x_t, t), \sigma_t^2I)$. When $\beta_t$ is small, the true reverse step is
very nearly Gaussian, so this family is adequate. The whole model is a latent-variable model with latents $\mathbf x_{1:T}$ and a *fixed*
encoder $q$, and it is trained by maximising an ELBO. After algebra (all Gaussians), the ELBO becomes a sum over $t$ of KL divergences between
Gaussians, each of which compares $\boldsymbol\mu_{\boldsymbol\theta}$ with the mean of the tractable posterior $q(\mathbf x_{t-1} \mid \mathbf x_t, \mathbf x_0)$.

**The noise-prediction parameterisation.** Ho and colleagues parameterised the mean through a network $\boldsymbol\epsilon_{\boldsymbol\theta}(\mathbf x_t, t)$ that predicts
the noise that was added:

$$
\boldsymbol\mu_{\boldsymbol\theta}(\mathbf x_t, t) = \frac{1}{\sqrt{\alpha_t}}\Big(\mathbf x_t - \frac{\beta_t}{\sqrt{1 - \bar\alpha_t}}\,\boldsymbol\epsilon_{\boldsymbol\theta}(\mathbf x_t, t)\Big).
$$

With this choice each KL term becomes a weighted squared error in $\boldsymbol\epsilon$, and dropping the weights gives the simple loss that works
best in practice:

$$
L_{\text{simple}} = \mathbb E_{t,\ \mathbf x_0,\ \boldsymbol\epsilon}\Big[\big\lVert\boldsymbol\epsilon - \boldsymbol\epsilon_{\boldsymbol\theta}\big(\sqrt{\bar\alpha_t}\mathbf x_0 + \sqrt{1 - \bar\alpha_t}\boldsymbol\epsilon,\ t\big)\big\rVert^2\Big].
$$

Training is therefore plain regression: take a data point, pick a random noise level, add noise, and teach a network to say what noise was added.
No adversary, no encoder, no posterior collapse.

**Sampling** (DDPM ancestral sampling): start from $\mathbf x_T \sim \mathcal N(\mathbf 0, I)$ and for $t = T, \dots, 1$ set

$$
\mathbf x_{t-1} = \frac{1}{\sqrt{\alpha_t}}\Big(\mathbf x_t - \frac{\beta_t}{\sqrt{1 - \bar\alpha_t}}\boldsymbol\epsilon_{\boldsymbol\theta}(\mathbf x_t, t)\Big) + \sqrt{\beta_t}\,\mathbf z_t, \qquad \mathbf z_t \sim \mathcal N(\mathbf 0, I),
$$

with no noise added at the last step.

**Scores and Langevin dynamics.** Why does predicting noise work? The minimiser of the regression loss is the conditional mean
$\mathbb E[\boldsymbol\epsilon \mid \mathbf x_t]$, and **Tweedie's formula** links it to the **score**, the gradient of the log density of the noised data:

$$
\boldsymbol\epsilon^\star(\mathbf x_t, t) = \mathbb E[\boldsymbol\epsilon \mid \mathbf x_t] = -\sqrt{1 - \bar\alpha_t}\;\nabla_{\mathbf x_t}\log q_t(\mathbf x_t).
$$

So the network learns $\nabla\log q_t$ at every noise level, a technique called **denoising score matching** (Vincent, 2011), and each sampling step
moves $\mathbf x$ uphill along the score and adds noise: a discretised **Langevin dynamics**, the MALA-style sampler of lesson 3 without the
Metropolis test, run through a sequence of smoothed versions of the data distribution from very blurred to sharp. The smoothing is what lets
it find all the modes: at high noise the modes merge, so the sampler cannot get trapped, which is exactly what plain Langevin dynamics on the
data distribution cannot avoid.

:::example Sampling a three-phase mixture with the exact score
**Problem.** Data come from a mixture of three isotropic Gaussians in 2D (think of three polymorphs of a material in a two-dimensional descriptor
space), with weights 0.5, 0.3, 0.2. Run the DDPM sampler and check that it reproduces the weights, means and widths.

**Plan.** For this data distribution the noised marginal $q_t$ is also a Gaussian mixture: component $k$ becomes
$\mathcal N(\sqrt{\bar\alpha_t}\mathbf m_k, (\bar\alpha_ts^2 + 1 - \bar\alpha_t)I)$. So the optimal noise predictor, which a perfectly trained network would
learn, is available exactly through Tweedie's formula. Using it isolates the sampler from the training problem. Use $T = 200$ steps with $\beta_t$
rising linearly from $10^{-4}$ to 0.05.

**Solution.**

```python run
import numpy as np

w = np.array([0.5, 0.3, 0.2])
means = np.array([[-2.0, 0.0], [2.0, 1.0], [0.0, 3.0]])
s2 = 0.3**2
T = 200
betas = np.linspace(1e-4, 0.05, T)
alphas = 1 - betas
abar = np.cumprod(alphas)
print(f"abar at the last step: {abar[-1]:.4f}  (pure noise is 0)")

def eps_star(x, t):
    """Optimal noise prediction for the noised Gaussian mixture, via Tweedie's formula."""
    v = abar[t] * s2 + 1 - abar[t]
    m = np.sqrt(abar[t]) * means
    logr = np.log(w) - 0.5 * ((x[:, None, :] - m[None]) ** 2).sum(-1) / v
    r = np.exp(logr - logr.max(1, keepdims=True)); r /= r.sum(1, keepdims=True)   # responsibilities
    score = (r[:, :, None] * (m[None] - x[:, None, :])).sum(1) / v
    return -np.sqrt(1 - abar[t]) * score

rng = np.random.default_rng(0)
x = rng.normal(size=(5000, 2))                                   # x_T: pure noise
for t in range(T - 1, -1, -1):
    x = (x - betas[t] / np.sqrt(1 - abar[t]) * eps_star(x, t)) / np.sqrt(alphas[t])
    if t > 0:
        x += np.sqrt(betas[t]) * rng.normal(size=x.shape)

label = np.argmin(((x[:, None] - means[None]) ** 2).sum(-1), axis=1)
print("fraction in each component:", np.bincount(label) / len(x), "  (target 0.5, 0.3, 0.2)")
for k in range(3):
    print(f"component {k}: mean {x[label == k].mean(0).round(3)}, sd {x[label == k].std(0).round(3)}  (target sd 0.3)")
```

1. The forward schedule ends with $\bar\alpha_T \approx 0.006$, so starting from standard normal noise is justified.
2. After 200 reverse steps the samples fall into the three components in proportions very close to 0.5, 0.3 and 0.2.
3. Each component's mean and standard deviation match the data distribution.

**Check.** The mixture weights are the delicate part: a sampler that follows the score of the *data* density alone, at a single noise level,
would split samples between modes in proportions set by where it started, not by the weights. The sequence of noise levels is what gets the
proportions right. In a real model $\boldsymbol\epsilon^\star$ is replaced by a trained network, usually a U-Net for images or an equivariant graph network
for molecules and crystals, conditioned on $t$ through a sinusoidal embedding; its error is what limits sample quality.
:::

## Choosing and judging a generative model

| Family | Likelihood | Sampling | Strengths | Weaknesses |
|---|---|---|---|---|
| **VAE** | lower bound (ELBO) | one decoder pass, fast | meaningful latent space; amortised inference | blurry samples; posterior collapse |
| **Diffusion** | bound (or exact via an ODE) | hundreds of network passes, slow (distillation helps) | best sample quality; stable training; easy conditioning | slow sampling; no compact latent code |
| **Normalising flow** | exact | one pass | exact density, invertible | architectural constraints on the network |
| **GAN** | none | one pass, fast | sharp samples | unstable adversarial training; mode collapse |
| **Autoregressive** (as in ai-301's transformers) | exact | sequential, one element at a time | state of the art for text and sequences | slow generation of long outputs |

**Evaluation.** Likelihood (or its bound) on held-out data is the principled measure when available, but it correlates poorly with what people
judge as sample quality. For images, the **Fréchet inception distance** (FID) compares statistics of features of real and generated samples. For
scientific generative models the evaluation must be scientific: are generated crystals **valid** (sensible interatomic distances, charge
balance), **novel** (not in the training set), **stable** (low energy above the convex hull according to a DFT check), and **diverse**? Models
such as CDVAE (a VAE with a diffusion decoder), DiffCSP and MatterGen generate crystal structures with diffusion over atom types, fractional
coordinates and lattice parameters, using equivariant networks so that rotating or translating a crystal does not change its probability; module
ai-402 returns to such symmetry constraints.

:::warning Common mistakes
1. **Sampling $\mathbf z$ without the reparameterisation.** Drawing `z = np.random.normal(mu, sd)` inside an autodiff framework cuts the gradient to the
   encoder. Write $\mathbf z = \boldsymbol\mu + \boldsymbol\sigma\odot\boldsymbol\epsilon$ with $\boldsymbol\epsilon$ drawn separately.
2. **Predicting the variance directly.** Have the encoder output $\log\sigma^2$, so that the variance is always positive; clip it to a sensible range early
   in training to avoid overflow in $e^{\log\sigma^2}$.
3. **Ignoring the KL term when debugging.** A tiny KL (near zero) means posterior collapse; a huge one means the codes ignore the prior and samples
   from $\mathcal N(\mathbf 0, I)$ will decode to garbage. Monitor reconstruction and KL separately.
4. **Judging a VAE by reconstructions only.** Good reconstructions say the encoder-decoder pair works; generation quality depends on whether the
   *prior* covers the region where the codes live.
5. **Mismatched diffusion schedules.** The sampler must use exactly the $\beta_t$ and $\bar\alpha_t$ the noise predictor was trained with; an off-by-one in
   $t$ silently degrades samples.
6. **Forgetting to drop the noise at the last step.** Adding $\sqrt{\beta_1}\mathbf z$ after the final denoising step leaves visible noise in the samples.
:::

:::quiz Quick check
- q: "Why does a VAE use an encoder network instead of fitting a separate variational distribution q(z) for each training point?"
  options: ['To make the ELBO an exact likelihood', 'Because the KL term can only be computed for an encoder', 'Because the decoder needs the encoder to be invertible', 'Amortisation: one network predicts the posterior parameters for any input, so cost does not grow with a separate optimisation per point']
  answer: D
  solution: |
    1. Per-point $q_n$ would need its own optimisation for every data point, including new ones at test time.
    2. The encoder **amortises** that cost: a single forward pass gives $\mu(\mathbf x), \sigma(\mathbf x)$ for any $\mathbf x$: **D**.
    3. B is false (the KL is closed-form for any Gaussian $q$); C is false (no invertibility is required); A is false (the ELBO remains a bound).
- q: "In the forward diffusion process with abar_t = product of (1 - beta_s), the distribution of x_t given x_0 is"
  options: ['$\mathcal N(\mathbf x_0, \bar\alpha_t I)$', '$\mathcal N(\sqrt{\bar\alpha_t}\,\mathbf x_0, (1 - \bar\alpha_t)I)$', '$\mathcal N(\bar\alpha_t\mathbf x_0, (1 - \bar\alpha_t)^2 I)$', '$\mathcal N(\mathbf 0, I)$ for every t']
  answer: B
  solution: |
    1. Each step scales by $\sqrt{\alpha_t}$ and adds variance $\beta_t$; composing $t$ steps scales the signal by $\sqrt{\bar\alpha_t}$.
    2. The variance obeys $v_t = \alpha_t v_{t-1} + \beta_t$ with $v_0 = 0$, whose solution is $1 - \bar\alpha_t$: **B**.
    3. A and C have the wrong scaling; D holds only in the limit $\bar\alpha_t \to 0$.
- q: "Which statements about the noise-prediction network of a diffusion model are true? Select all that apply."
  type: multi
  options: ['Its training loss is a squared error between the added noise and its prediction', 'The optimal predictor is proportional to the score of the noised data density', 'It must be trained adversarially against a discriminator', 'Sampling uses it at every one of the reverse steps']
  answer: [A, B, D]
  solution: |
    1. A is true: $L_{\text{simple}} = \mathbb E\lVert\boldsymbol\epsilon - \boldsymbol\epsilon_\theta(\mathbf x_t, t)\rVert^2$.
    2. B is true: by Tweedie's formula $\boldsymbol\epsilon^\star = -\sqrt{1 - \bar\alpha_t}\nabla\log q_t(\mathbf x_t)$.
    3. C is false: that describes GANs; diffusion training is plain regression.
    4. D is true: each reverse step evaluates the network once, which is why sampling is slow.
- q: "A VAE's KL term falls to almost exactly zero early in training and stays there, while reconstructions are mediocre. The most likely diagnosis is"
  options: ['The learning rate is too small to change the encoder', 'The model has perfectly disentangled its latent factors', 'Posterior collapse: the decoder ignores z, and q(z | x) equals the prior', 'The reconstruction term has the wrong sign']
  answer: C
  solution: |
    1. KL near zero means $q(\mathbf z \mid \mathbf x) \approx p(\mathbf z)$ for every $\mathbf x$: the code carries no information about the input.
    2. Then the decoder can only produce an average output, hence mediocre reconstructions: **C**. Remedies: KL annealing, free bits, a weaker decoder.
    3. B would require informative codes (nonzero KL); A would leave the KL at its initial value, not drive it to zero; D would make training diverge.
:::

## Exercises

:::exercise [easy] The VAE's KL term
Write `kl_to_standard_normal(mu, logvar)` returning, for arrays of shape `(B, Z)`, the vector of length `B` of
$\mathrm{KL}\big(\mathcal N(\boldsymbol\mu, \mathrm{diag}(e^{\log\boldsymbol\sigma^2}))\,\Vert\,\mathcal N(\mathbf 0, I)\big)$ for each row.

```python starter
import numpy as np

def kl_to_standard_normal(mu, logvar):
    pass
```

```python tests
import numpy as np
assert np.allclose(kl_to_standard_normal(np.zeros((3, 4)), np.zeros((3, 4))), 0)
mu = np.array([[1.0, 0.0], [0.0, 0.0]]); lv = np.array([[0.0, 0.0], [np.log(4.0), 0.0]])
assert np.allclose(kl_to_standard_normal(mu, lv), [0.5, 0.5 * (4 - 1 - np.log(4))])
rng = np.random.default_rng(0)
m, s = 0.7, 1.3
z = rng.normal(m, s, 1_000_000)
mc = np.mean(-0.5 * ((z - m) / s) ** 2 - np.log(s) + 0.5 * z**2)
assert abs(kl_to_standard_normal(np.array([[m]]), np.array([[2 * np.log(s)]]))[0] - mc) < 5e-3
```

:::solution
```python
import numpy as np

def kl_to_standard_normal(mu, logvar):
    return 0.5 * np.sum(np.exp(logvar) + mu**2 - 1 - logvar, axis=1)
```
This is lesson 4's Gaussian KL with $m_2 = 0$, $s_2 = 1$, summed over independent latent dimensions. The Monte Carlo test evaluates
$\mathbb E_q[\log q - \log p]$ directly by sampling.
:::
:::

:::exercise [easy] Jumping to any noise level
Write `noise_schedule(T, beta_start, beta_end)` returning `(betas, alphas, abar)` for a linear schedule, and `q_sample(x0, t, abar, eps)` returning
$\mathbf x_t = \sqrt{\bar\alpha_t}\mathbf x_0 + \sqrt{1 - \bar\alpha_t}\boldsymbol\epsilon$ (with `t` an integer index into `abar`).

```python starter
import numpy as np

def noise_schedule(T, beta_start, beta_end):
    pass

def q_sample(x0, t, abar, eps):
    pass
```

```python tests
import numpy as np
betas, alphas, abar = noise_schedule(1000, 1e-4, 0.02)
assert betas.shape == (1000,) and np.allclose(alphas, 1 - betas)
assert np.isclose(abar[0], 1 - 1e-4) and abar[-1] < 1e-4
rng = np.random.default_rng(0)
x0 = np.full(200_000, 3.0)
xt = q_sample(x0, 300, abar, rng.normal(size=x0.shape))
assert abs(xt.mean() - 3 * np.sqrt(abar[300])) < 0.01 and abs(xt.var() - (1 - abar[300])) < 0.01
# step-by-step forward noising gives the same distribution
x = np.full(200_000, 3.0)
for t in range(301):
    x = np.sqrt(alphas[t]) * x + np.sqrt(betas[t]) * rng.normal(size=x.shape)
assert abs(x.mean() - xt.mean()) < 0.01 and abs(x.var() - xt.var()) < 0.01
```

:::solution
```python
import numpy as np

def noise_schedule(T, beta_start, beta_end):
    betas = np.linspace(beta_start, beta_end, T)
    alphas = 1.0 - betas
    return betas, alphas, np.cumprod(alphas)

def q_sample(x0, t, abar, eps):
    return np.sqrt(abar[t]) * x0 + np.sqrt(1 - abar[t]) * eps
```
The last test runs the 301 individual noising steps and compares with the one-shot formula: same mean and variance, as the induction in the lesson
proves. Training diffusion models depends on this shortcut: each training example picks a random $t$ and jumps straight there.
:::
:::

:::exercise [medium] One reverse step
Write `ddpm_step(x_t, eps_hat, t, betas, abar, z)` returning $\mathbf x_{t-1}$ by the DDPM update, adding $\sqrt{\beta_t}\,\mathbf z$ only when `t > 0`.

```python starter
import numpy as np

def ddpm_step(x_t, eps_hat, t, betas, abar, z):
    pass
```

```python tests
import numpy as np
betas = np.linspace(1e-4, 0.05, 200); abar = np.cumprod(1 - betas)
x, e, z = np.array([1.0, -2.0]), np.array([0.5, 0.1]), np.array([0.3, -0.7])
t = 50
expect = (x - betas[t] / np.sqrt(1 - abar[t]) * e) / np.sqrt(1 - betas[t]) + np.sqrt(betas[t]) * z
assert np.allclose(ddpm_step(x, e, t, betas, abar, z), expect)
assert np.allclose(ddpm_step(x, e, 0, betas, abar, z), (x - betas[0] / np.sqrt(1 - abar[0]) * e) / np.sqrt(1 - betas[0])), "no noise at the last step"
# For data that are exactly zero, the optimal eps_hat is x_t / sqrt(1 - abar_t), and the whole chain must return 0
rng = np.random.default_rng(0)
x = rng.normal(size=1000)
for t in range(199, -1, -1):
    x = ddpm_step(x, x / np.sqrt(1 - abar[t]), t, betas, abar, rng.normal(size=1000))
assert np.max(np.abs(x)) < 0.05, np.max(np.abs(x))
```

:::solution
```python
import numpy as np

def ddpm_step(x_t, eps_hat, t, betas, abar, z):
    mean = (x_t - betas[t] / np.sqrt(1 - abar[t]) * eps_hat) / np.sqrt(1 - betas[t])
    return mean + np.sqrt(betas[t]) * z if t > 0 else mean
```
If every data point is 0, then $\mathbf x_t = \sqrt{1 - \bar\alpha_t}\boldsymbol\epsilon$ and the noise is known exactly from $\mathbf x_t$. The sampler then removes it
step by step and ends very near 0; the small residual comes from the noise injected at late steps, of size about $\sqrt{\beta_1}$, which is why the
final step adds none.
:::
:::

:::exercise [medium] The score of a Gaussian mixture
Write `gmm_score(x, w, means, var)` returning $\nabla_{\mathbf x}\log p(\mathbf x)$ for rows of `x` (shape `(N, d)`), where $p$ is a mixture of isotropic
Gaussians with weights `w` (shape `(K,)`), means `means` (shape `(K, d)`) and common variance `var`. Compute responsibilities stably.

```python starter
import numpy as np

def gmm_score(x, w, means, var):
    pass
```

```python tests
import numpy as np
from scipy.special import logsumexp
w = np.array([0.6, 0.4]); means = np.array([[0.0, 0.0], [3.0, -1.0]]); var = 0.5
logp = lambda x: logsumexp(np.log(w) - 0.5 * ((x[:, None] - means[None]) ** 2).sum(-1) / var, axis=1)
rng = np.random.default_rng(0)
x = rng.normal(size=(20, 2)) * 2
s = gmm_score(x, w, means, var)
h = 1e-6
num = np.stack([(logp(x + h * np.eye(2)[i]) - logp(x - h * np.eye(2)[i])) / (2 * h) for i in range(2)], axis=1)
assert np.allclose(s, num, atol=1e-5)
far = gmm_score(np.array([[300.0, -100.0]]), w, means, var)
assert np.all(np.isfinite(far)), "use log-space responsibilities"
```

:::solution
```python
import numpy as np

def gmm_score(x, w, means, var):
    diff = means[None, :, :] - x[:, None, :]                    # (N, K, d)
    logr = np.log(w) - 0.5 * np.sum(diff**2, axis=-1) / var       # unnormalised log responsibilities
    logr -= logr.max(axis=1, keepdims=True)
    r = np.exp(logr)
    r /= r.sum(axis=1, keepdims=True)
    return np.sum(r[:, :, None] * diff, axis=1) / var
```
The score of a mixture is the responsibility-weighted average of the component scores $(\mathbf m_k - \mathbf x)/\sigma^2$: each component pulls
$\mathbf x$ towards its mean, with a strength set by how much it "owns" $\mathbf x$. Subtracting the maximum before exponentiating keeps far-away points finite.
This is the formula inside the worked example's `eps_star`, with the variance of the noised components.
:::
:::

:::exercise [hard] Learning a denoiser by regression
For one-dimensional Gaussian data $x_0 \sim \mathcal N(m, s^2)$, the optimal noise predictor at level $t$ is linear: $\epsilon^\star(x_t) = a\,x_t + b$ with
$a = \sqrt{1 - \bar\alpha_t}/v$, $b = -a\sqrt{\bar\alpha_t}\,m$ and $v = \bar\alpha_ts^2 + 1 - \bar\alpha_t$. Write `fit_linear_denoiser(x0, abar_t, seed)` that
draws one $\epsilon$ per data point, forms $x_t$, and fits $(a, b)$ by least squares regression of $\epsilon$ on $x_t$, returning `(a, b)`. Then write
`optimal_denoiser(m, s, abar_t)` returning the exact `(a, b)`.

```python starter
import numpy as np

def fit_linear_denoiser(x0, abar_t, seed=0):
    pass

def optimal_denoiser(m, s, abar_t):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
x0 = rng.normal(2.0, 0.5, 400_000)
for ab in (0.9, 0.5, 0.05):
    a_fit, b_fit = fit_linear_denoiser(x0, ab, seed=2)
    a, b = optimal_denoiser(2.0, 0.5, ab)
    assert abs(a_fit - a) < 0.01 and abs(b_fit - b) < 0.02, (ab, a_fit, a, b_fit, b)
a, b = optimal_denoiser(0.0, 1.0, 0.3)
assert np.isclose(a, np.sqrt(0.7)) and np.isclose(b, 0.0), "unit-variance data: x_t is standard normal"
```

:::hint
$x_t$ and $\epsilon$ are jointly Gaussian; the best linear (here also best overall) predictor of $\epsilon$ from $x_t$ has slope
$\mathrm{cov}(\epsilon, x_t)/\mathrm{var}(x_t) = \sqrt{1 - \bar\alpha_t}/v$. For the fit, `np.polyfit(xt, eps, 1)` returns the slope and intercept.
:::

:::solution
```python
import numpy as np

def fit_linear_denoiser(x0, abar_t, seed=0):
    eps = np.random.default_rng(seed).normal(size=len(x0))
    xt = np.sqrt(abar_t) * x0 + np.sqrt(1 - abar_t) * eps
    a, b = np.polyfit(xt, eps, 1)
    return a, b

def optimal_denoiser(m, s, abar_t):
    v = abar_t * s**2 + 1 - abar_t
    a = np.sqrt(1 - abar_t) / v
    return a, -a * np.sqrt(abar_t) * m
```
This is diffusion training in miniature: regress the added noise on the noisy input, and the regression recovers the conditional mean
$\mathbb E[\epsilon \mid x_t]$, which by Tweedie's formula is $-\sqrt{1 - \bar\alpha_t}$ times the score of $\mathcal N(\sqrt{\bar\alpha_t}m, v)$, namely
$-(x_t - \sqrt{\bar\alpha_t}m)/v$. For non-Gaussian data the optimal predictor is nonlinear, and a neural network takes the place of the straight line.
:::
:::

:::exercise [hard] A linear VAE's gradient
A linear VAE has encoder $\boldsymbol\mu = A\mathbf x + \mathbf a$, log-variance $\boldsymbol\ell$ (a learned vector, the same for every input), and decoder
$\hat{\mathbf x} = W\mathbf z + \mathbf b$ with $\mathbf z = \boldsymbol\mu + e^{\boldsymbol\ell/2}\odot\boldsymbol\epsilon$. For one data point $\mathbf x$ and one fixed $\boldsymbol\epsilon$, the loss is
$L = \frac{1}{2\sigma_x^2}\lVert\mathbf x - \hat{\mathbf x}\rVert^2 + \frac12\sum_j(e^{\ell_j} + \mu_j^2 - 1 - \ell_j)$. Write `linear_vae_grads(A, a, ell, W, b, x, eps, sx2)` returning
`(L, dA, da, dell, dW, db)`.

```python starter
import numpy as np

def linear_vae_grads(A, a, ell, W, b, x, eps, sx2):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
D, Z = 5, 2
A, a, ell = rng.normal(size=(Z, D)), rng.normal(size=Z), rng.normal(size=Z) * 0.3
W, b = rng.normal(size=(D, Z)), rng.normal(size=D)
x, eps, sx2 = rng.normal(size=D), rng.normal(size=Z), 0.3
out = linear_vae_grads(A, a, ell, W, b, x, eps, sx2)
params = [A, a, ell, W, b]
for p, g in zip(params, out[1:]):
    assert g.shape == p.shape
    num = np.zeros_like(p)
    for idx in np.ndindex(p.shape):
        old = p[idx]
        p[idx] = old + 1e-6; up = linear_vae_grads(A, a, ell, W, b, x, eps, sx2)[0]
        p[idx] = old - 1e-6; dn = linear_vae_grads(A, a, ell, W, b, x, eps, sx2)[0]
        p[idx] = old
        num[idx] = (up - dn) / 2e-6
    assert np.allclose(g, num, atol=1e-5), (g, num)
```

:::hint
Work backwards. $\partial L/\partial\hat{\mathbf x} = (\hat{\mathbf x} - \mathbf x)/\sigma_x^2 =: \mathbf r$. Then $dW = \mathbf r\mathbf z^\top$, $d\mathbf b = \mathbf r$, and
$\partial L/\partial\mathbf z = W^\top\mathbf r$. Through $\mathbf z$: $\partial\mathbf z/\partial\boldsymbol\mu = 1$ and $\partial z_j/\partial\ell_j = \frac12e^{\ell_j/2}\epsilon_j$. Add the KL gradients
$\boldsymbol\mu$ (for $\boldsymbol\mu$) and $\frac12(e^{\boldsymbol\ell} - 1)$ (for $\boldsymbol\ell$). Finally $dA = (\partial L/\partial\boldsymbol\mu)\mathbf x^\top$ and $d\mathbf a = \partial L/\partial\boldsymbol\mu$.
:::

:::solution
```python
import numpy as np

def linear_vae_grads(A, a, ell, W, b, x, eps, sx2):
    mu = A @ x + a
    sd = np.exp(0.5 * ell)
    z = mu + sd * eps
    xh = W @ z + b
    L = 0.5 * np.sum((x - xh) ** 2) / sx2 + 0.5 * np.sum(np.exp(ell) + mu**2 - 1 - ell)
    r = (xh - x) / sx2
    dW, db = np.outer(r, z), r
    dz = W.T @ r
    dmu = dz + mu
    dell = dz * 0.5 * sd * eps + 0.5 * (np.exp(ell) - 1)
    dA, da = np.outer(dmu, x), dmu
    return L, dA, da, dell, dW, db
```
The gradient flows from the reconstruction error back through the decoder to $\mathbf z$, and from $\mathbf z$ to the encoder's mean and log-variance through the
reparameterisation, exactly as in the worked example's `loss_and_grads` minus the tanh layers. The KL term adds its own direct gradients. The finite-difference
test is the habit to keep: every hand-written backward pass should be checked this way once.
:::
:::

:::summary
- A **deep latent-variable model** draws $\mathbf z \sim \mathcal N(\mathbf 0, I)$ and decodes it with a neural network; its likelihood and posterior are intractable.
- The **VAE** trains decoder and **encoder** (amortised inference) together by maximising the ELBO: reconstruction minus $\mathrm{KL}(q(\mathbf z \mid \mathbf x)\Vert p(\mathbf z))$, with the KL in closed form and the reconstruction estimated by the **reparameterisation trick**.
- VAEs learn meaningful low-dimensional codes (peak position and width, from unlabelled spectra) but give blurry samples, can suffer **posterior collapse**, and trade reconstruction against regularisation through $\beta$; the linear VAE is probabilistic PCA.
- **Diffusion models** noise data by a fixed Gaussian chain with $q(\mathbf x_t \mid \mathbf x_0) = \mathcal N(\sqrt{\bar\alpha_t}\mathbf x_0, (1 - \bar\alpha_t)I)$, train a network to predict the added noise (plain regression), and sample by reversing the chain step by step.
- The optimal noise predictor is $-\sqrt{1 - \bar\alpha_t}$ times the **score** of the noised data (Tweedie's formula), so sampling is annealed Langevin dynamics; the sequence of noise levels is what lets it find every mode with the right weight.
- VAEs, diffusion models, flows, GANs and autoregressive models trade likelihood, speed and sample quality differently; scientific generative models must be judged by validity, novelty, stability and diversity, not only by likelihood.
:::
