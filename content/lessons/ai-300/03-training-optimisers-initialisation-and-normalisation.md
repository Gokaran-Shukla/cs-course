---
title: "Training: optimisers, initialisation and normalisation"
minutes: 100
objectives:
  - "Train with mini-batch SGD and explain the role of the learning rate, batch size and schedule"
  - "Derive and implement momentum and Adam, including Adam's bias correction"
  - "Derive the Xavier and He initialisation scales from variance propagation and show what goes wrong without them"
  - "Implement batch normalisation and layer normalisation, forward and backward"
  - "Diagnose common training failures from loss curves and simple statistics"
---

You now have exact gradients, so training should be easy: step downhill until the loss stops falling. Try it on a ten-layer
network and it often does nothing at all. The loss sits at its starting value, or shoots to infinity in three steps, or falls
for a while and then stalls far from zero. For about two decades this was why deep networks were considered impractical. What
changed was not one big idea but a handful of small, well-understood ones: better **optimisers** that cope with badly shaped
loss surfaces, **initialisation** scaled so that signals neither vanish nor explode, and **normalisation** layers that keep
them that way during training. This lesson derives each one, shows the failure it fixes, and ends with a field guide to
diagnosing a network that will not learn.

## Mini-batch SGD and the learning rate

Computing the gradient on the full training set at every step is wasteful when the set is large: a random sample of a few dozen
examples gives an unbiased estimate of it at a tiny fraction of the cost (you met this in ai-201's stochastic gradient descent).
**Mini-batch SGD** shuffles the data, splits it into **mini-batches** of size $B$, and takes one step per batch:

$$
\boldsymbol\theta \leftarrow \boldsymbol\theta - \eta\,\mathbf{g},\qquad \mathbf{g} = \frac1B\sum_{i \in \text{batch}}\nabla\ell_i(\boldsymbol\theta).
$$

One pass through all the batches is an **epoch**. The noise in $\mathbf{g}$ has variance proportional to $1/B$. Small batches
mean cheap, noisy steps, and the noise is not all bad: it helps escape flat saddle regions and tends to lead to solutions that
generalise well. Large batches use parallel hardware better. Typical values are 32 to 1024.

The **learning rate** $\eta$ is the single most important hyperparameter. On a quadratic bowl with curvatures (Hessian
eigenvalues) $\lambda_{\min} \le \dots \le \lambda_{\max}$, gradient descent multiplies the error along each eigenvector by
$1 - \eta\lambda$ per step. It diverges unless $\eta < 2/\lambda_{\max}$, while progress along the flattest direction runs at
rate $1 - \eta\lambda_{\min}$. With the best safe step, the number of steps grows like the **condition number**
$\kappa = \lambda_{\max}/\lambda_{\min}$. Neural-network losses are not quadratic, but locally they behave like one, with
condition numbers in the thousands or worse.

## Momentum

Picture the loss surface as a long narrow valley. Gradient descent bounces between the steep walls and creeps along the floor.
**Momentum** (Polyak's **heavy ball**) keeps a running **velocity** that averages recent gradients:

$$
\mathbf{v} \leftarrow \beta\mathbf{v} + \mathbf{g},\qquad \boldsymbol\theta \leftarrow \boldsymbol\theta - \eta\mathbf{v},
$$

with $\beta$ typically $0.9$. Across the valley the gradients alternate in sign and cancel in $\mathbf{v}$; along the valley they
agree and accumulate, up to an effective step of $\eta/(1 - \beta)$, ten times $\eta$ for $\beta = 0.9$. On a quadratic with
well-chosen $\eta$ and $\beta$ the number of steps grows like $\sqrt\kappa$ instead of $\kappa$: for $\kappa = 10^4$ that is the
difference between thousands and a hundred steps. (**Nesterov momentum** evaluates the gradient at the look-ahead point
$\boldsymbol\theta - \eta\beta\mathbf{v}$; it is slightly better in theory and a common option in libraries.)

:::example Momentum in a narrow valley
**Problem.** Minimise $f(\mathbf{w}) = \tfrac12(w_1^2 + 100\,w_2^2)$ from $(1, 1)$, with plain gradient descent and with
momentum, each with its best constant settings. How many steps until $\lVert\mathbf{w}\rVert < 10^{-6}$?

**Plan.** The curvatures are $1$ and $100$, so $\kappa = 100$. For gradient descent the best step is
$\eta = 2/(\lambda_{\min} + \lambda_{\max})$. For heavy-ball momentum the classical optimal choice is
$\eta = 4/(\sqrt{\lambda_{\max}} + \sqrt{\lambda_{\min}})^2$ and $\beta = \big((\sqrt\kappa - 1)/(\sqrt\kappa + 1)\big)^2$.

**Solution.**

```python run
import numpy as np

lam = np.array([1.0, 100.0])
grad = lambda w: lam * w

def run(eta, beta=0.0, max_steps=100000):
    w, v = np.array([1.0, 1.0]), np.zeros(2)
    for step in range(1, max_steps + 1):
        v = beta * v + grad(w)
        w = w - eta * v
        if np.linalg.norm(w) < 1e-6:
            return step
    return None

eta_gd = 2 / (lam.min() + lam.max())
kappa = lam.max() / lam.min()
eta_m = 4 / (np.sqrt(lam.max()) + np.sqrt(lam.min())) ** 2
beta_m = ((np.sqrt(kappa) - 1) / (np.sqrt(kappa) + 1)) ** 2
print(f"gradient descent, eta = {eta_gd:.4f}:               {run(eta_gd)} steps")
print(f"momentum, eta = {eta_m:.4f}, beta = {beta_m:.3f}:    {run(eta_m, beta_m)} steps")
print("gradient descent with eta = 0.0201 (just above 2/100):", run(0.0201, max_steps=2000), "(diverges)")
```

1. Gradient descent's error shrinks by $(\kappa - 1)/(\kappa + 1) = 0.98$ per step, so it needs about
   $\ln(10^{6})/0.02 \approx 700$ steps.
2. Momentum's error shrinks by about $(\sqrt\kappa - 1)/(\sqrt\kappa + 1) = 0.82$ per step, so about 70 steps once the
   rate takes hold, plus a short transient at the start.

**Check.** The counts agree with the predicted rates: 709 steps against 95, about seven times fewer, close to the
$\sqrt{100} = 10$ that theory promises for long runs. And a
step size only 0.5% above $2/\lambda_{\max}$ makes plain descent blow up: the learning rate has a cliff edge.
:::

## Adaptive methods: RMSProp and Adam

Momentum fixes direction but uses one learning rate for every parameter. In a network some parameters (say, the weights of a
rare input feature) see tiny gradients and others huge ones. **Adaptive** methods give each parameter its own step size by
dividing by a running estimate of its gradient's magnitude. **RMSProp** (Hinton, 2012, in a lecture course) keeps
$\mathbf{s} \leftarrow \rho\mathbf{s} + (1 - \rho)\mathbf{g}^2$ and steps $-\eta\,\mathbf{g}/(\sqrt{\mathbf{s}} + \epsilon)$, all
operations element by element.

**Adam** (Kingma and Ba, 2015) combines this with momentum. With $\beta_1 = 0.9$, $\beta_2 = 0.999$, $\epsilon = 10^{-8}$ and
step counter $t = 1, 2, \dots$:

$$
\mathbf{m} \leftarrow \beta_1\mathbf{m} + (1 - \beta_1)\mathbf{g},\quad
\mathbf{v} \leftarrow \beta_2\mathbf{v} + (1 - \beta_2)\mathbf{g}^2,\quad
\hat{\mathbf{m}} = \frac{\mathbf{m}}{1 - \beta_1^t},\quad \hat{\mathbf{v}} = \frac{\mathbf{v}}{1 - \beta_2^t},\quad
\boldsymbol\theta \leftarrow \boldsymbol\theta - \eta\frac{\hat{\mathbf{m}}}{\sqrt{\hat{\mathbf{v}}} + \epsilon}.
$$

The **bias correction** deserves a derivation. Starting from $\mathbf{m}_0 = \mathbf{0}$, unrolling gives
$\mathbf{m}_t = (1 - \beta_1)\sum_{s=1}^{t}\beta_1^{t-s}\mathbf{g}_s$. If the gradients have a steady mean $\bar{\mathbf{g}}$,
then $\mathbb{E}[\mathbf{m}_t] = (1 - \beta_1)\bar{\mathbf{g}}\sum_{s=1}^t\beta_1^{t-s} = (1 - \beta_1^t)\,\bar{\mathbf{g}}$. Early on the
average is shrunk towards the zero it started from, by a factor $1 - \beta_1^t$ ($0.1$ at $t = 1$), and dividing by that factor
removes the bias. The same holds for $\mathbf{v}$ with $\beta_2$, where it matters more: $1 - 0.999^t$ is only $0.1$ after about
100 steps, and without correction the first steps would be about $\sqrt{1000} \approx 30$ times too large.

Because the update is a ratio, Adam's step size is roughly $\eta$ per parameter regardless of the gradient's scale: on the very
first step $\hat{\mathbf{m}}/\sqrt{\hat{\mathbf{v}}} = \mathbf{g}/|\mathbf{g}| = \pm 1$. That makes $\eta$ easy to choose
($10^{-3}$ is the famous default, $3 \times 10^{-4}$ common for large models) and is the main reason Adam became the default
optimiser. Well-tuned SGD with momentum still matches or beats it on some vision problems.

:::example Three optimisers on the spiral
**Problem.** Train the same $2$-$64$-$64$-$3$ ReLU network on the three-armed spiral from lesson 2 with mini-batches of 30, using
SGD, SGD with momentum and Adam, from the same initialisation. Compare the full training loss after 5, 20 and 60 epochs.

**Plan.** Write each optimiser as a small class with a `step(params, grads)` method that updates the arrays in place, so the
training loop is identical for all three.

**Solution.**

```python run
import numpy as np

def spiral(n_per, seed, K=3, noise=0.2):
    rng = np.random.default_rng(seed)
    X, y = [], []
    for k in range(K):
        r = np.linspace(0.05, 1, n_per)
        t = np.linspace(4 * k, 4 * (k + 1), n_per) + rng.normal(0, noise, n_per)
        X.append(np.column_stack([r * np.sin(t), r * np.cos(t)])); y += [k] * n_per
    return np.vstack(X), np.array(y)

def init(sizes, rng):
    return [[rng.normal(0, np.sqrt(2 / a), (a, b)), np.zeros(b)] for a, b in zip(sizes[:-1], sizes[1:])]

def loss_and_grads(params, X, y):                     # any depth, ReLU hidden layers, softmax output
    Hs, Zs = [X], []
    for i, (W, b) in enumerate(params):
        Z = Hs[-1] @ W + b; Zs.append(Z)
        if i < len(params) - 1:
            Hs.append(np.maximum(Z, 0))
    n = len(y); m = Z.max(1, keepdims=True); E = np.exp(Z - m); P = E / E.sum(1, keepdims=True)
    loss = np.mean(m[:, 0] + np.log(E.sum(1)) - Z[np.arange(n), y])
    dZ = P; dZ[np.arange(n), y] -= 1; dZ /= n
    grads = [None] * len(params)
    for i in reversed(range(len(params))):
        grads[i] = [Hs[i].T @ dZ, dZ.sum(0)]
        if i > 0:
            dZ = (dZ @ params[i][0].T) * (Zs[i - 1] > 0)
    return loss, grads

class SGD:
    def __init__(self, lr): self.lr = lr
    def step(self, params, grads):
        for p, g in zip(params, grads):
            for a, ga in zip(p, g):
                a -= self.lr * ga

class Momentum:
    def __init__(self, lr, beta=0.9): self.lr, self.beta, self.v = lr, beta, None
    def step(self, params, grads):
        if self.v is None:
            self.v = [[np.zeros_like(a) for a in p] for p in params]
        for p, g, v in zip(params, grads, self.v):
            for a, ga, va in zip(p, g, v):
                va *= self.beta; va += ga
                a -= self.lr * va

class Adam:
    def __init__(self, lr, b1=0.9, b2=0.999, eps=1e-8):
        self.lr, self.b1, self.b2, self.eps, self.t, self.m, self.v = lr, b1, b2, eps, 0, None, None
    def step(self, params, grads):
        if self.m is None:
            self.m = [[np.zeros_like(a) for a in p] for p in params]
            self.v = [[np.zeros_like(a) for a in p] for p in params]
        self.t += 1
        for p, g, m, v in zip(params, grads, self.m, self.v):
            for a, ga, ma, va in zip(p, g, m, v):
                ma *= self.b1; ma += (1 - self.b1) * ga
                va *= self.b2; va += (1 - self.b2) * ga ** 2
                m_hat, v_hat = ma / (1 - self.b1 ** self.t), va / (1 - self.b2 ** self.t)
                a -= self.lr * m_hat / (np.sqrt(v_hat) + self.eps)

X, y = spiral(100, seed=0)
for name, opt in [("SGD      lr=0.05", SGD(0.05)), ("momentum lr=0.05", Momentum(0.05)), ("Adam     lr=0.01", Adam(0.01))]:
    rng = np.random.default_rng(0)
    params = init([2, 64, 64, 3], rng)
    report = []
    for epoch in range(1, 61):
        perm = rng.permutation(len(y))
        for s in range(0, len(y), 30):
            idx = perm[s:s + 30]
            _, grads = loss_and_grads(params, X[idx], y[idx])
            opt.step(params, grads)
        if epoch in (5, 20, 60):
            report.append(f"epoch {epoch}: {loss_and_grads(params, X, y)[0]:.4f}")
    print(name, " | ".join(report))
```

1. The three runs share data, initialisation and batch order; only the update rule changes.
2. The `-=` and `*=` operators modify the arrays in place, so the optimiser updates the network's own parameters.

**Check.** Adam is fastest, momentum close behind, plain SGD far behind. Be careful what you conclude: momentum with
$\eta = 0.05$ and $\beta = 0.9$ takes effective steps of $0.5$, ten times SGD's. Change SGD's rate to $0.5$ and much of the gap
closes. Fair optimiser comparisons tune each method's learning rate separately; many published "X beats Y" claims did not.
:::

**Learning-rate schedules.** A constant $\eta$ is a compromise: large steps make fast early progress, but near a minimum the
gradient noise keeps a large-step optimiser bouncing around it. Schedules lower $\eta$ over time: **step decay** (divide by 10
at fixed epochs), **cosine decay** $\eta_t = \eta_{\min} + \tfrac12(\eta_{\max} - \eta_{\min})(1 + \cos(\pi t/T))$, and for
transformers and large batches a linear **warm-up** from near zero over the first few hundred or thousand steps, because
Adam's early estimates of $\mathbf{v}$ are unreliable and early updates are otherwise destructive. You will write warm-up plus
cosine in an exercise.

## Initialisation: keeping the signal alive

Weights must be random to break symmetry (lesson 1), but at what scale? Run a batch through 20 ReLU layers of width 256 and
watch the root-mean-square (RMS) size of the activations:

```python run
import numpy as np

rng = np.random.default_rng(0)
X = rng.normal(size=(500, 256))
rms = lambda A: np.sqrt(np.mean(A ** 2))
for name, std in [("std 0.01   ", 0.01), ("std 1/sqrt(n)", np.sqrt(1 / 256)),
                  ("He sqrt(2/n)", np.sqrt(2 / 256)), ("std 0.1    ", 0.1)]:
    H, out = X, []
    for layer in range(1, 21):
        H = np.maximum(H @ rng.normal(0, std, (256, 256)), 0)
        if layer in (1, 5, 10, 20):
            out.append(f"{rms(H):.1e}")
    print(name, " RMS after layers 1, 5, 10, 20:", out)
```

With small weights the signal vanishes geometrically (by layer 20 it is $10^{-19}$ of its size, and so is every gradient
that has to flow back through those layers); with slightly large weights it explodes. Only one scale keeps it steady. Here is
where that scale comes from.

Take one unit $z = \sum_{k=1}^{n}w_kh_k$ with $n$ inputs (its **fan-in**), weights drawn independently with mean 0 and
variance $\sigma_w^2$, independent of the inputs. Then

$$
\operatorname{Var}(z) = \sum_{k=1}^n \mathbb{E}[w_k^2]\,\mathbb{E}[h_k^2] = n\,\sigma_w^2\,\mathbb{E}[h^2].
$$

* For a symmetric activation like tanh, near the origin $h \approx z$, so $\mathbb{E}[h^2] \approx \operatorname{Var}(z_{\text{prev}})$
  and the variance is preserved when $\sigma_w^2 = 1/n$. Averaging this forward condition with the matching backward one
  (gradients flow through $W^\top$, whose fan is the output width) gives **Xavier** or **Glorot initialisation** (Glorot and Bengio, 2010):
  $\sigma_w^2 = 2/(n_{\text{in}} + n_{\text{out}})$.
* For ReLU, $z$ is symmetric about 0 and ReLU zeroes half of it, so $\mathbb{E}[\operatorname{relu}(z)^2] = \tfrac12\operatorname{Var}(z)$.
  Preserving $\mathbb{E}[h^2]$ needs $n\sigma_w^2 \cdot \tfrac12 = 1$, so $\sigma_w^2 = 2/n$: **He** or **Kaiming initialisation**
  (He and colleagues, 2015).

Biases start at zero. The same argument, applied to the backward pass, shows that He initialisation also keeps gradient sizes
steady from layer to layer when layers have equal widths (an exercise checks this). Libraries apply these rules by default;
knowing them matters when you build a new layer type or see a deep network that will not start learning.

## Normalisation layers

Good initialisation fixes the scales at step zero, but training changes the weights, and the scales drift. **Batch
normalisation** (Ioffe and Szegedy, 2015) re-standardises each unit inside the network. For a batch of pre-activations
$Z \in \mathbb{R}^{B \times h}$, for each column (unit) $j$:

$$
\mu_j = \frac1B\sum_i Z_{ij},\quad \sigma_j^2 = \frac1B\sum_i (Z_{ij} - \mu_j)^2,\quad
\hat Z_{ij} = \frac{Z_{ij} - \mu_j}{\sqrt{\sigma_j^2 + \epsilon}},\quad Y_{ij} = \gamma_j\hat Z_{ij} + \beta_j .
$$

The learnable **scale** $\gamma$ and **shift** $\beta$ let the network undo the standardisation if that is what it wants, so no
expressive power is lost. Batch norm is usually placed between a linear layer and its activation (the linear layer's bias then
becomes redundant, because $\beta$ does its job).

Two subtleties. First, at test time there may be a single example, so there is no batch to average over. During training the
layer keeps **running averages** of $\mu$ and $\sigma^2$, and in **evaluation mode** it uses those instead; forgetting to switch
modes is a classic bug. Second, each example's output now depends on the other examples in its batch, which acts as mild
regularisation but behaves badly with tiny batches.

**Layer normalisation** (Ba, Kiros and Hinton, 2016) standardises each *example* over its features instead (rows instead of
columns). It needs no batch statistics, behaves identically in training and testing, and is the normalisation used in
recurrent networks and transformers (lesson 6).

The backward pass of batch norm is a good matrix-calculus exercise. With $s_j = \sqrt{\sigma_j^2 + \epsilon}$ and
$\bar{\hat Z} = \bar Y \odot \gamma$, every example influences $\mu_j$ and $\sigma_j$, and collecting those paths gives

$$
\bar\beta_j = \sum_i \bar Y_{ij},\qquad \bar\gamma_j = \sum_i \bar Y_{ij}\hat Z_{ij},\qquad
\bar Z_{ij} = \frac{1}{B s_j}\Big(B\,\bar{\hat Z}_{ij} - \sum_k \bar{\hat Z}_{kj} - \hat Z_{ij}\sum_k \bar{\hat Z}_{kj}\hat Z_{kj}\Big).
$$

The two subtracted terms remove the components of the gradient that would change the batch mean or the batch variance,
which the normalisation would undo anyway. You will implement and gradient-check this in an exercise.

```python run
import numpy as np

def batchnorm_train(Z, gamma, beta, running, momentum=0.1, eps=1e-5):
    mu, var = Z.mean(axis=0), Z.var(axis=0)
    running["mu"] = (1 - momentum) * running["mu"] + momentum * mu
    running["var"] = (1 - momentum) * running["var"] + momentum * var
    return gamma * (Z - mu) / np.sqrt(var + eps) + beta

def batchnorm_eval(Z, gamma, beta, running, eps=1e-5):
    return gamma * (Z - running["mu"]) / np.sqrt(running["var"] + eps) + beta

rng = np.random.default_rng(0)
h = 4
gamma, beta = np.ones(h), np.zeros(h)
running = {"mu": np.zeros(h), "var": np.ones(h)}
for step in range(200):                                    # "training": unit j has mean 5j and std 1 + j
    Z = rng.normal(5 * np.arange(h), 1 + np.arange(h), size=(32, h))
    out = batchnorm_train(Z, gamma, beta, running)
print("one training batch, per-unit mean:", out.mean(0).round(3), " std:", out.std(0).round(3))
print("running mean:", running["mu"].round(2), "  running std:", np.sqrt(running["var"]).round(2))
z_single = np.array([[0.0, 5.0, 10.0, 15.0]])              # one test example at the means
print("eval mode on one example :", batchnorm_eval(z_single, gamma, beta, running).round(3))
print("train mode on one example:", batchnorm_train(z_single, gamma, beta, dict(running)).round(3), " <- meaningless")
```

Why does normalisation help so much? The original paper credited reducing "internal covariate shift" (the changing distribution
of each layer's inputs); later experiments found that explanation incomplete. The better-supported story is that it makes the
loss insensitive to the scale of the weights feeding each normalised unit and smooths the loss surface, so larger learning rates
become safe. In practice it lets very deep networks train quickly and makes them far less sensitive to initialisation.

## Diagnosing training

When a network will not learn, the loss curve and a few statistics usually say why. Here is the same spiral network trained
with four learning rates; the last column is the fraction of first-layer ReLU units that are dead (zero for every training example).

```python run
import numpy as np

def spiral(n_per, seed, K=3, noise=0.2):
    rng = np.random.default_rng(seed)
    X, y = [], []
    for k in range(K):
        r = np.linspace(0.05, 1, n_per)
        t = np.linspace(4 * k, 4 * (k + 1), n_per) + rng.normal(0, noise, n_per)
        X.append(np.column_stack([r * np.sin(t), r * np.cos(t)])); y += [k] * n_per
    return np.vstack(X), np.array(y)

def loss_and_grads(params, X, y):
    Hs, Zs = [X], []
    for i, (W, b) in enumerate(params):
        Z = Hs[-1] @ W + b; Zs.append(Z)
        if i < len(params) - 1:
            Hs.append(np.maximum(Z, 0))
    n = len(y); m = Z.max(1, keepdims=True); E = np.exp(Z - m); P = E / E.sum(1, keepdims=True)
    loss = np.mean(m[:, 0] + np.log(E.sum(1)) - Z[np.arange(n), y])
    dZ = P; dZ[np.arange(n), y] -= 1; dZ /= n
    grads = [None] * len(params)
    for i in reversed(range(len(params))):
        grads[i] = [Hs[i].T @ dZ, dZ.sum(0)]
        if i > 0:
            dZ = (dZ @ params[i][0].T) * (Zs[i - 1] > 0)
    return loss, grads

X, y = spiral(100, seed=0)
print("log 3 =", round(np.log(3), 3), "(the loss of a uniform guess)")
for lr in [0.001, 0.1, 1.0, 10.0]:
    rng = np.random.default_rng(0)
    params = [[rng.normal(0, np.sqrt(2 / a), (a, b)), np.zeros(b)] for a, b in [(2, 64), (64, 64), (64, 3)]]
    history = []
    with np.errstate(all="ignore"):
        for step in range(301):
            loss, grads = loss_and_grads(params, X, y)
            if step % 100 == 0:
                history.append(f"{loss:.3f}")
            for p, g in zip(params, grads):
                p[0] -= lr * g[0]; p[1] -= lr * g[1]
    dead = np.mean(np.maximum(X @ params[0][0] + params[0][1], 0).max(axis=0) == 0)
    print(f"lr {lr:6.3f}: loss at steps 0/100/200/300 = {history}   dead units: {dead:.0%}")
```

Too small a rate crawls; a good rate falls fast; at $\eta = 10$ the first big steps pushed every first-layer unit into the dead
region. From then on the network outputs the same probabilities for every point, so its loss can never fall below
$\log 3 \approx 1.099$; it bounces above that value because the remaining biases are still taking huge steps. The table
collects the common patterns:

| Symptom | Likely causes | What to try |
|---|---|---|
| Loss is NaN or infinite | learning rate too high; log of 0; division by 0 | lower $\eta$; stable log-sum-exp; gradient clipping |
| Loss stuck near $\log K$ from the start | gradients not reaching the weights (bug, vanishing signal, dead units); $\eta$ far too small | gradient check; He init; inspect activation and gradient sizes per layer |
| Loss falls, then plateaus high | $\eta$ too high to settle, or too low to escape; model too small | schedule; larger model; check data and labels |
| Loss very spiky | $\eta$ too high; tiny batches; bad examples | lower $\eta$; warm-up; clip gradients; look at the offending batches |
| Training loss falls, validation loss rises | overfitting | more data or augmentation; weight decay; dropout; early stopping (lesson 7) |
| Train and validation both good, test bad | leakage or distribution shift | re-check splits (ai-201 lesson 8) |

Two habits catch most bugs early. First, **check the initial loss** against $\log K$. Second, **overfit a single small batch**:
a correct network and training loop can drive the loss on, say, 20 examples to nearly zero within a few hundred steps. If it
cannot, the bug is in the model or the loop, not in the data or the hyperparameters. During long runs, log the norm of the
gradient and the ratio of the update size to the weight size per layer (around $10^{-3}$ per step is healthy for SGD-like
methods); a ratio near $10^{-7}$ means that layer is not learning.

**Gradient clipping** rescales the whole gradient when its norm exceeds a threshold $c$, $\mathbf{g} \leftarrow \mathbf{g}\cdot\min(1, c/\lVert\mathbf{g}\rVert)$,
which keeps one bad batch from throwing the weights into a dead or exploding region. It is standard for recurrent networks
(lesson 5) and transformers.

:::warning Common mistakes
1. **Tuning the optimiser before the learning rate.** Most "Adam does not work" and "SGD does not work" stories are wrong learning
   rates. Sweep $\eta$ over powers of 3 or 10 first.
2. **Forgetting Adam's bias correction**, or computing it with the wrong step counter (it must count from 1 and increase every
   step). The first updates become far too large or too small.
3. **Initialising with a fixed small standard deviation** like 0.01 in a deep network. Use He for ReLU and Xavier for tanh; scale
   with the fan-in, not with a magic constant.
4. **Leaving batch norm in training mode at test time** (predictions change with the batch and fail for a single example), or
   in evaluation mode during training (the running statistics are used and never improve).
5. **Comparing optimisers or architectures at one learning rate each.** Tune each, or the comparison measures your guess of $\eta$.
6. **Not shuffling between epochs.** Batches in the same order every epoch, especially sorted by label, give biased gradients.
:::

:::quiz Quick check
- q: "On a quadratic with Hessian eigenvalues from 0.5 to 200, what is the largest constant learning rate for which plain gradient descent does not diverge?"
  options: ["Just under 0.01", "Just under 4", "Just under 0.005", "Any rate works because the function is convex"]
  answer: A
  solution: |
    1. Along the eigenvector with curvature $\lambda$ the error is multiplied by $1 - \eta\lambda$ each step; it stays bounded only if $|1 - \eta\lambda| < 1$, that is $\eta < 2/\lambda$.
    2. The binding constraint is the largest curvature: $\eta < 2/200 = 0.01$: **A**.
    3. B uses the smallest eigenvalue ($2/0.5$), which would blow up along the steep direction. C is $1/\lambda_{\max}$, safe but not the limit. D is false: convexity does not stop overshooting.
- q: "Adam's state after its first step from $\\mathbf{m}_0 = \\mathbf{v}_0 = \\mathbf{0}$, with gradient $g = 0.004$ for one parameter. Ignoring $\\epsilon$, how far does that parameter move with learning rate $\\eta$?"
  options: ["$\\eta$", "$0.004\\,\\eta$", "$0.1\\,\\eta$", "$\\eta/\\sqrt{0.001}$"]
  answer: A
  solution: |
    1. $m_1 = 0.1 \times 0.004$ and $v_1 = 0.001 \times 0.004^2$.
    2. Bias correction divides by $1 - 0.9 = 0.1$ and $1 - 0.999 = 0.001$: $\hat m = 0.004$, $\hat v = 0.004^2$.
    3. The step is $\eta\,\hat m/\sqrt{\hat v} = \eta \times 0.004/0.004 = \eta$: **A**. Adam's first step has size $\eta$ whatever the gradient's scale.
    4. B is plain SGD. C and D are what you get by forgetting one of the two bias corrections ($\hat m$ only, or $\hat v$ only).
- q: "Why is He initialisation's variance $2/n_{\\text{in}}$ rather than $1/n_{\\text{in}}$?"
  options: ["ReLU zeroes half of a symmetric input, halving the mean square of the activations", "ReLU doubles the variance of its input", "Two layers share each weight", "It compensates for the bias term"]
  answer: A
  solution: |
    1. $\mathrm{Var}(z) = n\sigma_w^2\,\mathbb{E}[h^2]$, and for a symmetric $z$, $\mathbb{E}[\mathrm{relu}(z)^2] = \tfrac12\mathrm{Var}(z)$.
    2. To keep $\mathbb{E}[h^2]$ the same from layer to layer we need $n\sigma_w^2 \cdot \tfrac12 = 1$, so $\sigma_w^2 = 2/n$: **A**.
    3. B has the direction wrong. C and D are not part of the argument (biases start at zero).
- q: "Which statements about normalisation layers are true? Select all that apply."
  type: multi
  options: ["Batch norm uses running averages of the mean and variance at test time", "Layer norm normalises each example over its features and needs no batch statistics", "The learnable scale and shift let the network represent the un-normalised activations if it needs to", "Batch norm makes each example's output independent of the other examples in its batch during training"]
  answer: [A, B, C]
  solution: |
    1. A is true: evaluation mode uses the running statistics so that single examples work and predictions are deterministic.
    2. B is true: layer norm standardises rows (examples), which is why transformers and RNNs use it.
    3. C is true: with $\gamma = \sigma$ and $\beta = \mu$ the layer reproduces its input, so no expressive power is lost.
    4. D is false: in training mode the batch mean and variance couple the examples together.
:::

## Exercises

:::exercise [easy] One momentum step
Write `momentum_step(w, g, v, lr, beta)` returning the new `(w, v)` for heavy-ball momentum,
$\mathbf{v} \leftarrow \beta\mathbf{v} + \mathbf{g}$, $\mathbf{w} \leftarrow \mathbf{w} - \eta\mathbf{v}$. Do not modify the inputs.

```python starter
import numpy as np

def momentum_step(w, g, v, lr, beta):
    pass
```

```python tests
import numpy as np
w, g, v = np.array([1.0, 2.0]), np.array([0.5, -1.0]), np.zeros(2)
w1, v1 = momentum_step(w, g, v, 0.1, 0.9)
assert np.allclose(v1, [0.5, -1.0]) and np.allclose(w1, [0.95, 2.1])
w2, v2 = momentum_step(w1, g, v1, 0.1, 0.9)
assert np.allclose(v2, [0.95, -1.9]) and np.allclose(w2, [0.855, 2.29])
assert np.array_equal(w, [1.0, 2.0]) and np.array_equal(v, [0, 0]), "inputs must not be modified"
```

:::solution
```python
import numpy as np

def momentum_step(w, g, v, lr, beta):
    v = beta * v + g
    return w - lr * v, v
```
With a constant gradient the velocity grows $g, 1.9g, 2.71g, \dots$ towards $g/(1 - \beta) = 10g$: momentum accelerates along
directions where the gradient keeps agreeing. Writing `v = beta * v + g` creates a new array, so the caller's arrays are untouched.
:::
:::

:::exercise [easy] Xavier and He
Write `xavier(n_in, n_out, rng)` and `he(n_in, n_out, rng)` returning normal weight matrices of shape `(n_in, n_out)` with
variance $2/(n_{\text{in}} + n_{\text{out}})$ and $2/n_{\text{in}}$ respectively.

```python starter
import numpy as np

def xavier(n_in, n_out, rng):
    pass

def he(n_in, n_out, rng):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
A, B = xavier(400, 100, rng), he(400, 100, rng)
assert A.shape == (400, 100) and B.shape == (400, 100)
assert abs(A.std() - np.sqrt(2 / 500)) < 0.03 * np.sqrt(2 / 500), f"xavier std {A.std():.4f}"
assert abs(B.std() - np.sqrt(2 / 400)) < 0.03 * np.sqrt(2 / 400), f"he std {B.std():.4f}"
assert abs(A.mean()) < 0.003 and abs(B.mean()) < 0.003, "mean should be zero"
```

:::solution
```python
import numpy as np

def xavier(n_in, n_out, rng):
    return rng.normal(0, np.sqrt(2 / (n_in + n_out)), size=(n_in, n_out))

def he(n_in, n_out, rng):
    return rng.normal(0, np.sqrt(2 / n_in), size=(n_in, n_out))
```
`rng.normal` takes the standard deviation, so pass the square root of the variance, a very common slip. Libraries also offer
uniform versions with the same variance: a uniform distribution on $[-a, a]$ has variance $a^2/3$.
:::
:::

:::exercise [medium] Adam, one step at a time
Write `adam_step(w, g, m, v, t, lr=1e-3, b1=0.9, b2=0.999, eps=1e-8)` returning the new `(w, m, v)`, where `t` is the number
of this step, starting at 1. Then use it to minimise $f(x, y) = (x - 3)^2 + 10(y + 1)^2$ from $(0, 0)$ in `minimise()`, which
returns the final point after 3000 steps with `lr=0.05`.

```python starter
import numpy as np

def adam_step(w, g, m, v, t, lr=1e-3, b1=0.9, b2=0.999, eps=1e-8):
    pass

def minimise():
    w = np.zeros(2)
    # your loop here
    return w
```

```python tests
import numpy as np
w1, m1, v1 = adam_step(np.zeros(3), np.array([0.004, -50.0, 1e-6]), np.zeros(3), np.zeros(3), 1, lr=0.01)
assert np.allclose(w1, [-0.01, 0.01, -0.01], atol=1e-4), "the first Adam step has size lr for every parameter"
assert np.allclose(m1, [0.0004, -5.0, 1e-7]) and np.allclose(v1, 0.001 * np.array([0.004, -50, 1e-6]) ** 2)
w = minimise()
assert np.allclose(w, [3, -1], atol=1e-3), f"should reach (3, -1), got {w}"
```

:::hint
Update `m` and `v` first, then correct: `m_hat = m / (1 - b1 ** t)`, `v_hat = v / (1 - b2 ** t)`. In `minimise`, the gradient
of $f$ is $(2(x - 3), 20(y + 1))$, and `t` runs from 1 to 3000.
:::

:::solution
```python
import numpy as np

def adam_step(w, g, m, v, t, lr=1e-3, b1=0.9, b2=0.999, eps=1e-8):
    m = b1 * m + (1 - b1) * g
    v = b2 * v + (1 - b2) * g ** 2
    m_hat = m / (1 - b1 ** t)
    v_hat = v / (1 - b2 ** t)
    return w - lr * m_hat / (np.sqrt(v_hat) + eps), m, v

def minimise():
    w, m, v = np.zeros(2), np.zeros(2), np.zeros(2)
    for t in range(1, 3001):
        g = np.array([2 * (w[0] - 3), 20 * (w[1] + 1)])
        w, m, v = adam_step(w, g, m, v, t, lr=0.05)
    return w
```
The first test shows Adam's defining property: gradients of $0.004$, $-50$ and $10^{-6}$ all produce a step of exactly `lr`
(the third only approximately, because $\epsilon$ is no longer negligible). The second shows that it also converges on a
problem whose two directions have curvatures ten times apart, without any tuning for that.
:::
:::

:::exercise [medium] Warm-up and cosine decay
Write `lr_at(step, total, base, warmup)` for steps $0, 1, \dots, \text{total} - 1$: during the first `warmup` steps the rate rises
linearly as `base * (step + 1) / warmup`; afterwards it follows a cosine from `base` down to 0 at the end,
`0.5 * base * (1 + cos(pi * p))` with `p = (step - warmup) / (total - warmup)`.

```python starter
import math

def lr_at(step, total, base, warmup):
    pass
```

```python tests
import math
assert abs(lr_at(0, 1000, 0.1, 100) - 0.001) < 1e-12, "first warm-up step"
assert abs(lr_at(99, 1000, 0.1, 100) - 0.1) < 1e-12, "end of warm-up reaches the base rate"
assert abs(lr_at(100, 1000, 0.1, 100) - 0.1) < 1e-12, "cosine starts at the base rate"
assert abs(lr_at(550, 1000, 0.1, 100) - 0.05) < 1e-12, "half-way through the cosine is base / 2"
assert lr_at(999, 1000, 0.1, 100) < 1e-5, "nearly zero at the end"
rates = [lr_at(s, 500, 1.0, 50) for s in range(500)]
assert all(a < b for a, b in zip(rates[:49], rates[1:50])), "increasing during warm-up"
assert all(a >= b for a, b in zip(rates[50:], rates[51:])), "non-increasing after warm-up"
assert abs(lr_at(10, 100, 0.3, 0) - 0.15 * (1 + math.cos(math.pi * 0.1))) < 1e-12, "warmup = 0 means cosine only"
```

:::hint
Use `if step < warmup:` for the first branch. With `warmup = 0` that branch never runs, so no division by zero happens.
:::

:::solution
```python
import math

def lr_at(step, total, base, warmup):
    if step < warmup:
        return base * (step + 1) / warmup
    p = (step - warmup) / (total - warmup)
    return 0.5 * base * (1 + math.cos(math.pi * p))
```
At $p = 0$ the cosine factor is $1$ (full rate), at $p = \tfrac12$ it is $\tfrac12$, at $p = 1$ it is $0$. Cosine decay spends
a long time near the base rate and then drops smoothly, which empirically works at least as well as step decay without the
choice of when to step. Warm-up protects the first steps, when Adam's second-moment estimate rests on very few gradients.
:::
:::

:::exercise [medium] Batch norm and layer norm, forward
Write `batchnorm_forward(Z, gamma, beta, eps=1e-5)` (normalise each column over the batch) and
`layernorm_forward(Z, gamma, beta, eps=1e-5)` (normalise each row over the features), both followed by `gamma * Zhat + beta`.
Both return just the output. Use the biased variance ($1/B$), as the lesson does.

```python starter
import numpy as np

def batchnorm_forward(Z, gamma, beta, eps=1e-5):
    pass

def layernorm_forward(Z, gamma, beta, eps=1e-5):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
Z = rng.normal(3, 5, size=(64, 6))
out = batchnorm_forward(Z, np.ones(6), np.zeros(6))
assert np.allclose(out.mean(0), 0, atol=1e-9) and np.allclose(out.std(0), 1, atol=1e-3), "columns standardised"
out = batchnorm_forward(Z, 2 * np.ones(6), np.full(6, 7.0))
assert np.allclose(out.mean(0), 7) and np.allclose(out.std(0), 2, atol=1e-3), "gamma scales, beta shifts"
L = layernorm_forward(Z, np.ones(6), np.zeros(6))
assert np.allclose(L.mean(1), 0, atol=1e-9) and np.allclose(L.std(1), 1, atol=1e-3), "rows standardised"
one = rng.normal(size=(1, 6))
assert np.allclose(layernorm_forward(one, np.ones(6), np.zeros(6)), layernorm_forward(np.vstack([one, Z]), np.ones(6), np.zeros(6))[:1]), "layer norm does not depend on the other examples"
```

:::solution
```python
import numpy as np

def batchnorm_forward(Z, gamma, beta, eps=1e-5):
    mu, var = Z.mean(axis=0), Z.var(axis=0)
    return gamma * (Z - mu) / np.sqrt(var + eps) + beta

def layernorm_forward(Z, gamma, beta, eps=1e-5):
    mu = Z.mean(axis=1, keepdims=True)
    var = Z.var(axis=1, keepdims=True)
    return gamma * (Z - mu) / np.sqrt(var + eps) + beta
```
The two differ only in the axis. For layer norm, `keepdims=True` keeps the statistics as columns of shape `(B, 1)` so that
they broadcast across each row. The last test is the property that makes layer norm suitable for single examples and for
sequences of varying length.
:::
:::

:::exercise [hard] Batch norm backward
Write `batchnorm_backward(dY, Z, gamma, eps=1e-5)` returning `(dZ, dgamma, dbeta)` for the training-mode batch norm of the
previous exercise, using the formulas in the lesson. The tests compare with finite differences.

```python starter
import numpy as np

def batchnorm_backward(dY, Z, gamma, eps=1e-5):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(1)
Z, gamma, beta = rng.normal(2, 3, size=(8, 4)), rng.normal(size=4), rng.normal(size=4)
C = rng.normal(size=(8, 4))
def f(Z, gamma, beta):
    mu, var = Z.mean(0), Z.var(0)
    return np.sum(C * (gamma * (Z - mu) / np.sqrt(var + 1e-5) + beta))
dZ, dg, db = batchnorm_backward(C, Z, gamma)
assert dZ.shape == Z.shape and dg.shape == gamma.shape and db.shape == beta.shape
e = 1e-6
for idx in np.ndindex(Z.shape):
    E = np.zeros_like(Z); E[idx] = e
    num = (f(Z + E, gamma, beta) - f(Z - E, gamma, beta)) / (2 * e)
    assert abs(num - dZ[idx]) < 1e-5 * max(1, abs(num)), f"dZ{idx}: numeric {num}, yours {dZ[idx]}"
for j in range(4):
    E = np.zeros(4); E[j] = e
    assert abs((f(Z, gamma + E, beta) - f(Z, gamma - E, beta)) / (2 * e) - dg[j]) < 1e-5
    assert abs((f(Z, gamma, beta + E) - f(Z, gamma, beta - E)) / (2 * e) - db[j]) < 1e-5
assert np.allclose(dZ.sum(0), 0, atol=1e-9), "shifting a whole column cannot change the output"
```

:::hint
Recompute `mu`, `var`, `s = np.sqrt(var + eps)` and `Zhat = (Z - mu) / s`. Then `dZhat = dY * gamma` and
`dZ = (B * dZhat - dZhat.sum(0) - Zhat * (dZhat * Zhat).sum(0)) / (B * s)`.
:::

:::solution
```python
import numpy as np

def batchnorm_backward(dY, Z, gamma, eps=1e-5):
    B = Z.shape[0]
    mu, var = Z.mean(axis=0), Z.var(axis=0)
    s = np.sqrt(var + eps)
    Zhat = (Z - mu) / s
    dbeta = dY.sum(axis=0)
    dgamma = (dY * Zhat).sum(axis=0)
    dZhat = dY * gamma
    dZ = (B * dZhat - dZhat.sum(axis=0) - Zhat * (dZhat * Zhat).sum(axis=0)) / (B * s)
    return dZ, dgamma, dbeta
```
The last test explains the formula's shape: adding a constant to a whole column changes $\mu_j$ by the same constant and leaves
$\hat Z$ unchanged, so the gradient summed down each column must be zero, which is what subtracting $\sum_k\bar{\hat Z}_{kj}$
enforces. Similarly, scaling a column leaves $\hat Z$ unchanged, which the third term enforces. In a real layer you would keep
`Zhat` and `s` from the forward pass instead of recomputing them.
:::
:::

:::exercise [hard] Signal propagation, forwards and backwards
Write `he_init(sizes, rng)` returning a list of `(W, b)` pairs with He-normal weights and zero biases, and
`propagate(params, X, G)` that runs the ReLU network forward (ReLU after every layer but the last), then backward with
output gradient `G` (the gradient with respect to the last layer's output). Return two lists: `fwd`, the RMS
$\sqrt{\text{mean}(H^2)}$ of each hidden layer's activations $H$, and `bwd`, the RMS of the gradient with respect to each hidden
layer's pre-activations $Z$ (same order as `fwd`, first hidden layer first).

```python starter
import numpy as np

def he_init(sizes, rng):
    pass

def propagate(params, X, G):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(7)
sizes = [256] * 31 + [10]
p = he_init(sizes, rng)
assert len(p) == 31 and p[0][0].shape == (256, 256) and p[-1][0].shape == (256, 10)
assert all(np.all(b == 0) for _, b in p), "biases start at zero"
assert abs(p[3][0].std() - np.sqrt(2 / 256)) < 0.005
X, G = rng.normal(size=(200, 256)), rng.normal(size=(200, 10))
fwd, bwd = propagate(p, X, G)
assert len(fwd) == 30 and len(bwd) == 30, "one entry per hidden layer"
assert max(fwd) / min(fwd) < 3, f"He keeps the forward signal steady: {min(fwd):.2f} to {max(fwd):.2f}"
assert max(bwd) / min(bwd) < 3, f"He keeps gradients steady: {min(bwd):.3f} to {max(bwd):.3f}"
small = [(np.full_like(W, 0.0) + rng.normal(0, 0.01, W.shape), b) for W, b in p]
f2, b2 = propagate(small, X, G)
assert f2[-1] < 1e-20 and b2[0] < 1e-20, "std 0.01 makes both signals vanish"
```

:::hint
Forward: keep every pre-activation `Z` in a list. Backward: start with `dZ = G` at the output; for layer `i` from the last down
to 1, `dZ = (dZ @ W_i.T) * (Z_{i-1} > 0)` is the gradient at hidden layer `i - 1`'s pre-activation. Collect the RMS values and
reverse the list at the end.
:::

:::solution
```python
import numpy as np

def he_init(sizes, rng):
    return [(rng.normal(0, np.sqrt(2 / a), (a, b)), np.zeros(b)) for a, b in zip(sizes[:-1], sizes[1:])]

def propagate(params, X, G):
    H, Zs, fwd = X, [], []
    for i, (W, b) in enumerate(params):
        Z = H @ W + b
        Zs.append(Z)
        if i < len(params) - 1:
            H = np.maximum(Z, 0)
            fwd.append(np.sqrt(np.mean(H ** 2)))
    dZ, bwd = G, []
    for i in range(len(params) - 1, 0, -1):
        dZ = (dZ @ params[i][0].T) * (Zs[i - 1] > 0)
        bwd.append(np.sqrt(np.mean(dZ ** 2)))
    return fwd, bwd[::-1]
```
Backwards, $\bar Z_{\ell-1} = (\bar Z_\ell W_\ell^\top) \odot \mathbb{1}[Z_{\ell-1} > 0]$. Each entry sums $n_{\text{out}}$ terms with weight
variance $2/n_{\text{in}}$, and the mask keeps half of them, so the mean square is multiplied by $n_{\text{out}} \cdot \tfrac{2}{n_{\text{in}}} \cdot \tfrac12 = 1$
when the widths are equal. That is why one initialisation rule keeps *both* the forward signal and the gradients steady
through 30 layers, while a fixed standard deviation of 0.01 shrinks each by about a factor of 100 per layer.
:::
:::

:::summary
- **Mini-batch SGD** trades exact gradients for cheap, noisy ones; the **learning rate** matters most and has a cliff edge at about $2/\lambda_{\max}$.
- **Momentum** averages gradients into a velocity, cancelling oscillations and accelerating along valleys: steps scale like $\sqrt\kappa$ instead of $\kappa$.
- **Adam** combines momentum with per-parameter scaling by the RMS gradient; **bias correction** divides by $1 - \beta^t$ to undo the zero start. Its first step has size $\eta$ whatever the gradient's scale.
- **Schedules** (warm-up, cosine or step decay) lower $\eta$ over training; **gradient clipping** guards against single bad steps.
- **Initialisation** preserves signal size: Xavier $2/(n_{\text{in}} + n_{\text{out}})$ for tanh, He $2/n_{\text{in}}$ for ReLU. Wrong scales make signals and gradients vanish or explode geometrically with depth.
- **Batch norm** standardises each unit over the batch (running averages at test time); **layer norm** standardises each example. Both make training faster and more robust.
- Diagnose with the initial loss ($\approx\log K$), a single-batch overfit test, learning-rate sweeps, and per-layer activation, gradient and update sizes.
:::
