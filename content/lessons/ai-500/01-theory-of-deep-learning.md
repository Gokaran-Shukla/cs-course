---
title: "Theory of deep learning"
minutes: 120
objectives:
  - "Explain why classical capacity bounds fail to explain why large neural networks generalise"
  - "Derive the neural tangent kernel of a two-layer network and contrast lazy training with feature learning"
  - "Reproduce double descent with random-feature regression and explain the peak at the interpolation threshold"
  - "Describe the implicit biases of gradient descent (minimum norm, maximum margin, large step sizes) and test them numerically"
  - "Separate established results from open conjectures and name concrete research leads"
---

An image classifier with millions of parameters, trained on the 50,000 images of CIFAR-10, can reach zero training error. So can the same network
trained on the same images with **random labels**: it simply memorises them. Classical learning theory says a model able to
fit anything should generalise badly, because nothing in its fit distinguishes signal from noise. Yet the network trained
on the real labels predicts new images well. Something other than the number of parameters must decide whether a network
generalises, and after a decade of intense work the field has partial answers, sharp toy models and a long list of open
questions. This lesson takes you to that frontier: what is proved, what is observed, and where a new researcher can still
make a dent.

## The generalisation puzzle

Recall the setting from ai-200 and math-420. Data $(x_i, y_i)$, $i = 1, \dots, n$, are drawn independently from a
distribution $\mathcal{D}$. A learning algorithm returns a predictor $f$ with **training loss** $\hat L(f) = \frac1n
\sum_i \ell(f(x_i), y_i)$ and **test loss** (or population loss) $L(f) = \mathbb{E}_{(x,y)\sim\mathcal D}\,\ell(f(x), y)$.
The **generalisation gap** is $L(f) - \hat L(f)$.

Classical bounds control the gap by the **capacity** of the class $\mathcal F$ the algorithm searches. For binary
classification with VC dimension $d_{\mathrm{VC}}$, with probability at least $1 - \delta$, every $f \in \mathcal F$ satisfies
$$
L(f) \le \hat L(f) + O\!\left(\sqrt{\frac{d_{\mathrm{VC}} \log n + \log(1/\delta)}{n}}\right).
$$
For a network with $p$ parameters $d_{\mathrm{VC}}$ is roughly $p \log p$ or larger, so with $p \gg n$ the right-hand side
exceeds 1: the bound is **vacuous**, true but useless.

The decisive experiment is from Zhang, Bengio, Hardt, Recht and Vinyals, *Understanding deep learning requires rethinking
generalization* (2017). They trained standard image networks on CIFAR-10 with the true labels, with labels replaced by
random ones, and with pixels replaced by noise. Every run reached zero training error. Any bound that depends only on the
class $\mathcal F$ (and on $n$) must give the same answer for all three runs, but the test errors were wildly different.
So the explanation has to involve the **data** and the **algorithm**, not just the class.

You can reproduce the logic in a few lines. The model below is a **random-features model**: a fixed random ReLU layer
followed by a linear layer fitted by least squares. With more features than data points it interpolates anything.

```python run
import numpy as np

rng = np.random.default_rng(0)
d, n, p = 10, 200, 3000                        # input dim, training points, features (p >> n)
w_true = rng.normal(size=d) / np.sqrt(d)

def make(m):
    X = rng.normal(size=(m, d))
    return X, np.sign(X @ w_true)               # a simple, learnable rule

X, y = make(n)
Xt, yt = make(5000)
W = rng.normal(size=(d, p)) / np.sqrt(d)        # fixed random first layer
F, Ft = np.maximum(X @ W, 0), np.maximum(Xt @ W, 0)

for name, labels in [("true labels", y), ("random labels", rng.choice([-1.0, 1.0], size=n))]:
    a = np.linalg.pinv(F) @ labels              # minimum-norm interpolating solution
    train_err = np.mean(np.sign(F @ a) != labels)
    test_err = np.mean(np.sign(Ft @ a) != yt)
    print(f"{name:14s} train error {train_err:.2f}   test error {test_err:.2f}   ||a|| = {np.linalg.norm(a):6.2f}")
```

Both fits are perfect on the training set. Only the true-label fit predicts well, and notice the last column: the
random-label fit needed a clearly **larger norm** (about 65% larger here). That is the first clue. Among all the functions that fit the data, the
algorithm picks a particular one, and its "size" in the right measure, not the parameter count, is what tracks
generalisation. Most of modern theory is a search for that right measure.

:::definition Three questions
Deep learning theory is usually split into three questions, after a framing popularised by Bartlett, Montanari and Rakhlin
in *Deep learning: a statistical viewpoint* (2021):

1. **Approximation**: can the class represent a good function? (Mostly answered: yes, universal approximation.)
2. **Optimisation**: why does gradient descent find a global minimum of a non-convex loss?
3. **Generalisation**: why does the minimum it finds predict well on new data?

The deepest results tie 2 and 3 together: *which* minimum the optimiser finds determines how well it generalises.
:::

## Infinite width: the neural tangent kernel

The first sharp theory came from taking the width to infinity. Consider a two-layer network with $m$ hidden units in the
so-called **NTK parameterisation**
$$
f(x;\theta) = \frac{1}{\sqrt m}\sum_{j=1}^m a_j\,\sigma(w_j^\top x), \qquad \theta = (a, W),
$$
with all parameters initialised as independent standard normals. Gradient flow on the squared loss moves the parameters by
$\dot\theta = -\sum_i (f(x_i) - y_i)\,\nabla_\theta f(x_i)$, so the **function** moves by
$$
\dot f(x) = \nabla_\theta f(x)^\top \dot\theta = -\sum_{i=1}^n K_\theta(x, x_i)\,\big(f(x_i) - y_i\big),
\qquad K_\theta(x, x') = \nabla_\theta f(x)^\top \nabla_\theta f(x').
$$
$K_\theta$ is the **neural tangent kernel** (NTK). Jacot, Gabriel and Hongler, *Neural Tangent Kernel: Convergence and
Generalization in Neural Networks* (2018), proved that as $m \to \infty$ the kernel at initialisation converges to a fixed
deterministic kernel $K_\infty$, and **stays constant during training**. Training then is kernel regression: the function
evolves linearly, $f_t - y = e^{-tK}(f_0 - y)$ on the training points, and converges to the kernel interpolant. Lee et al.,
*Wide Neural Networks of Any Depth Evolve as Linear Models Under Gradient Descent* (2019), showed the same for deep
networks: a wide network behaves like its first-order Taylor expansion around initialisation.

Why does the kernel stop moving? Each weight changes by $O(1/\sqrt m)$ during training (the gradient of $f$ with respect to
any single weight carries the $1/\sqrt m$ factor), so each hidden unit barely changes, yet $m$ of them together move the
output by $O(1)$. For this two-layer ReLU network you can write the kernel exactly: with $h_j = w_j^\top x$,
$$
K(x, x') = \frac1m\sum_{j=1}^m \Big[\sigma(h_j)\sigma(h_j') + a_j^2\,\mathbb 1[h_j > 0]\,\mathbb 1[h_j' > 0]\; x^\top x'\Big].
$$
The first term comes from the output weights $a$ and the second from the hidden weights $W$.

:::example Watching the kernel freeze
**Problem.** Check numerically that the NTK moves less during training as the width grows, and estimate the rate.

**Plan.** Build the two-layer ReLU network above for widths $m = 10, 100, 1000, 10000$; train each by full-batch gradient
descent on the same 20 points; compare the kernel matrix on the training points before and after.

**Solution.**

1. Write $K$ from the formula (an $n \times n$ matrix).
2. Train for 200 steps with learning rate 0.5 using hand-written gradients.
3. Report the relative change $\|K_{\text{end}} - K_0\|_F / \|K_0\|_F$ and the final training loss.

```python run
import numpy as np

def ntk(X, W, a):
    m = len(a)
    H = X @ W.T                                   # n x m pre-activations
    D = (H > 0).astype(float)
    Ja = np.maximum(H, 0) / np.sqrt(m)            # gradients with respect to a
    return Ja @ Ja.T + ((D * a) @ (D * a).T) * (X @ X.T) / m

def kernel_movement(m, steps=200, lr=0.5):
    r = np.random.default_rng(1)
    X = r.normal(size=(20, 3)); y = np.sin(X[:, 0])
    W = r.normal(size=(m, 3)); a = r.normal(size=m)
    K0 = ntk(X, W, a)
    for _ in range(steps):
        H = X @ W.T
        res = np.maximum(H, 0) @ a / np.sqrt(m) - y
        ga = np.maximum(H, 0).T @ res / np.sqrt(m) / len(y)
        gW = (((H > 0) * a).T * res) @ X / np.sqrt(m) / len(y)
        a -= lr * ga; W -= lr * gW
    loss = np.mean((np.maximum(X @ W.T, 0) @ a / np.sqrt(m) - y) ** 2)
    return np.linalg.norm(ntk(X, W, a) - K0) / np.linalg.norm(K0), loss

for m in [10, 100, 1000, 10000]:
    move, loss = kernel_movement(m)
    print(f"width {m:6d}: relative kernel change {move:.4f}   final train loss {loss:.4f}")
```

**Check.** The relative change falls from about 0.4 at width 10 to about 0.003 at width 10,000, roughly a factor of 5 for
each factor of 10 in width, while the training loss is similar. Wide networks fit the data with an almost frozen kernel.
:::

That sounds like a theory of deep learning, but it is a theory of a regime where **nothing is learned inside the
network**: the features $\sigma(w_j^\top x)$ stay where they were initialised. Chizat, Oyallon and Bach, *On Lazy Training
in Differentiable Programming* (2019), named this **lazy training** and showed it is caused by the scaling, not by width
itself. Real networks learn features (the first layer of an image network learns edge detectors; that is not in the
random initialisation), and NTK predictors usually underperform trained finite networks on hard tasks.

Rescale the output by $1/m$ instead of $1/\sqrt m$ and you get the **mean-field** limit (Mei, Montanari and Nguyen, *A mean
field view of the landscape of two-layer neural networks*, 2018), where the distribution of hidden units moves and features
are learned, at the cost of a nonlinear PDE instead of a linear ODE. Yang and Hu, *Tensor Programs IV: Feature Learning in
Infinite-Width Neural Networks* (2021), classified all such scalings and singled out the **maximal update
parameterisation** ($\mu$P), in which every layer learns features as width grows. A practical payoff, reported in Yang et
al., *Tensor Programs V: Tuning Large Neural Networks via Zero-Shot Hyperparameter Transfer* (2022), is that under $\mu$P the
best learning rate found on a small model transfers to a much larger one. This is one of the rare cases where theory changed
practice at scale.

## Double descent and benign overfitting

The textbook picture of the bias-variance trade-off is a U-shaped test error as model size grows: too small underfits,
too large overfits. Belkin, Hsu, Ma and Mandal, *Reconciling modern machine-learning practice and the classical
bias-variance trade-off* (2019), showed that this U is only the left half of a larger curve. Past the **interpolation
threshold**, where the model first has enough capacity to fit the training data exactly, test error falls again. They
named the curve **double descent**. Nakkiran et al., *Deep Double Descent: Where Bigger Models and More Data Hurt* (2020),
found it in deep networks as a function of width, of training time and even of sample size.

Random-features regression makes it exact. Fit $y \approx \sigma(XW)a$ by **minimum-norm least squares**, $a =
F^{+}y$ where $F = \sigma(XW) \in \mathbb R^{n \times p}$ and $F^+$ is the pseudoinverse. For $p < n$ this is ordinary
least squares; for $p > n$ it is the interpolating solution of smallest $\|a\|_2$.

:::example Reproducing double descent
**Problem.** Plot (in numbers) the test error of minimum-norm random-features regression as the number of features $p$
passes the number of training points $n = 40$.

**Plan.** Fix the data; for each $p$, average over 20 draws of the random layer; use the median to resist the huge
outliers near $p = n$.

**Solution.**

```python run
import numpy as np

rng = np.random.default_rng(0)
d, n = 10, 40
w_true = rng.normal(size=d) / np.sqrt(d)
def data(m):
    X = rng.normal(size=(m, d))
    return X, np.tanh(2 * X @ w_true) + 0.1 * rng.normal(size=m)
X, y = data(n); Xt, yt = data(2000)

for p in [5, 10, 20, 30, 36, 40, 44, 50, 80, 160, 640, 2000]:
    errs = []
    for s in range(20):
        W = np.random.default_rng(s).normal(size=(d, p)) / np.sqrt(d)
        F, Ft = np.maximum(X @ W, 0), np.maximum(Xt @ W, 0)
        a = np.linalg.pinv(F) @ y
        errs.append(np.mean((Ft @ a - yt) ** 2))
    bar = "#" * min(60, int(10 * np.median(errs)))
    print(f"p = {p:5d}  median test MSE {np.median(errs):7.3f}  {bar}")
```

1. For small $p$ the error falls as capacity grows: the classical left side.
2. Near $p = n = 40$ it explodes, to roughly 40 times its best value.
3. Past the threshold it falls again and keeps falling: the best model here is the largest one.

**Check, and why.** At $p = n$ the matrix $F$ is square and typically has a tiny smallest singular value
$s_{\min}$. The solution $a = F^{-1}y$ multiplies the noise component of $y$ by $1/s_{\min}$, so the fitted function
oscillates wildly. With $p \gg n$, many interpolants exist, the minimum-norm one spreads the fit over many features, and the
smallest singular value of $F$ grows again. Adding a small ridge penalty $\lambda\|a\|^2$ removes the peak altogether, which
is a good test that the explanation is right (exercise 3).
:::

For linear and random-features models this is now **established mathematics**. Hastie, Montanari, Rosset and Tibshirani,
*Surprises in High-Dimensional Ridgeless Least Squares Interpolation* (2022), and Mei and Montanari, *The generalization error
of random features regression: Precise asymptotics and the double descent curve* (2022), computed the exact test error in the
limit $n, p, d \to \infty$ with fixed ratios. Bartlett, Long, Lugosi and Tsigler, *Benign overfitting in linear regression*
(2020), characterised when an interpolating linear model is still consistent: the data covariance must have a few large
directions that carry the signal and many small directions that soak up the noise harmlessly. They called this **benign
overfitting**. Whether real deep networks overfit benignly for the same reasons is **open**; the theory covers models whose
features are fixed.

## Implicit bias: which minimum does gradient descent find?

An overparameterised loss has a whole manifold of global minima. The optimiser picks one, and different optimisers pick
different ones. This preference, not written in the loss, is the **implicit bias** (or implicit regularisation) of the
algorithm. Four results you should know:

| Setting | What gradient descent converges to | Status |
|---|---|---|
| Underdetermined least squares, started at 0 | the minimum-$\ell_2$-norm interpolant $X^+y$ | theorem (classical) |
| Logistic loss, linearly separable data | the direction of the hard-margin SVM (maximum margin) | theorem: Soudry, Hoffer, Nacson, Gunasekar and Srebro, *The Implicit Bias of Gradient Descent on Separable Data* (2018) |
| Matrix factorisation $UV^\top$, small initialisation | low-rank solutions (close to minimum nuclear norm in some regimes) | conjecture by Gunasekar et al., *Implicit Regularization in Matrix Factorization* (2017); refined, and shown not to be exactly a norm, by Arora, Cohen, Hu and Luo, *Implicit Regularization in Deep Matrix Factorization* (2019) |
| Large step size $\eta$ | minima whose sharpness (top Hessian eigenvalue) is at most about $2/\eta$ | strong empirical evidence; proofs in toy models |

The first row is a two-line proof. Gradient descent on $\frac12\|Xw - y\|^2$ updates $w$ by multiples of $X^\top(\cdot)$, so
starting from $w_0 = 0$ the iterate always lies in the row space of $X$. The only interpolant in the row space is $X^+y$, the
minimum-norm one. Start elsewhere and the component outside the row space never changes: the bias depends on the
initialisation. The second row is subtler: the weights diverge in norm, but their **direction** converges to the max-margin
separator, very slowly, at a rate $O(1/\log t)$. If you train for a million steps you will still see the direction drift,
which is a useful warning about "converged" experiments.

The last row is the newest. Cohen, Kaur, Li, Kolter and Talwalkar, *Gradient Descent on Neural Networks Typically Occurs at the
Edge of Stability* (2021), observed that during full-batch training the sharpness first rises (**progressive sharpening**)
until it reaches $2/\eta$, then hovers there while the loss keeps falling non-monotonically. Why $2/\eta$? On a quadratic
$\frac12 \lambda w^2$, gradient descent is $w \leftarrow (1 - \eta\lambda)w$, which diverges when $|1 - \eta\lambda| > 1$, that
is when $\lambda > 2/\eta$. A minimum sharper than $2/\eta$ is unstable for the optimiser, so it cannot settle there.

The smallest model showing this is $f = uv$ fitted to the target 1, with loss $L(u, v) = \frac12(uv - 1)^2$. Every point
of the hyperbola $uv = 1$ is a global minimum, and the Hessian there has top eigenvalue $u^2 + v^2$, so balanced minima
($u = v = 1$, sharpness 2) are flat and unbalanced ones are sharp.

```python run
import numpy as np

def train_uv(u, v, lr, steps=5000):
    for _ in range(steps):
        r = u * v - 1
        u, v = u - lr * r * v, v - lr * r * u
        if abs(u) > 1e6:
            return None
    return u, v

u0, v0 = 0.1, 6.0
for lr in [0.01, 0.05, 0.1, 0.15]:
    out = train_uv(u0, v0, lr)
    if out is None:
        print(f"lr {lr:4.2f}: diverged")
    else:
        u, v = out
        print(f"lr {lr:4.2f}: uv = {u*v:.4f}  sharpness u^2+v^2 = {u*u+v*v:6.2f}   limit 2/lr = {2/lr:6.1f}")
```

With small steps the optimiser slides to the nearest minimum (sharpness 36). With $\eta = 0.1$ that minimum is unstable
($36 > 20$), so the iterates bounce out, a **catapult** in the language of Lewkowycz et al., *The large learning rate phase
of deep learning: the catapult mechanism* (2020), and land at a minimum flatter than 20. With $\eta = 0.15$ no reachable
minimum is stable enough and training diverges. Large learning rates therefore act as a regulariser towards flat minima.

## Bounds that say something: PAC-Bayes and flatness

If capacity bounds are vacuous, can any bound explain deep learning? The most successful family is **PAC-Bayes**. Instead of
one predictor, consider a distribution $Q$ over parameters (a "posterior", for example a Gaussian centred at the trained
weights) and a distribution $P$ fixed before seeing the data (a "prior"). A standard form, due to McAllester (1999) with a
refinement by Maurer (2004), says that for losses in $[0, 1]$, with probability at least $1 - \delta$ over the sample,
simultaneously for all $Q$,
$$
\mathbb E_{\theta\sim Q} L(\theta) \;\le\; \mathbb E_{\theta\sim Q}\hat L(\theta) + \sqrt{\frac{\mathrm{KL}(Q\,\|\,P) +
\ln(2\sqrt n/\delta)}{2n}}.
$$
The complexity term is no longer the parameter count but $\mathrm{KL}(Q\|P)$: how far the data moved you from the prior.
For Gaussians $Q = \mathcal N(\mu, s^2 I)$ and $P = \mathcal N(\mu_0, s_0^2 I)$ in $p$ dimensions,
$$
\mathrm{KL}(Q\|P) = \frac{\|\mu - \mu_0\|^2}{2s_0^2} + \frac p2\left(\frac{s^2}{s_0^2} - 1 - \ln\frac{s^2}{s_0^2}\right).
$$
Two things make this small: weights that ended near their initialisation, and weights that tolerate a lot of noise $s$
without the training loss rising, that is a **flat** minimum. Dziugaite and Roy, *Computing Nonvacuous Generalization Bounds
for Deep (Stochastic) Neural Networks with Many More Parameters than Training Data* (2017), optimised $Q$ directly and
obtained the first non-vacuous bounds for real networks on MNIST. Later work made such bounds tighter by compression
arguments; even so, bounds are typically several times larger than the observed test error, and they bound a randomised
network, not the one you deploy.

Flatness itself is contested. Keskar et al., *On Large-Batch Training for Deep Learning: Generalization Gap and Sharp Minima*
(2017), linked large batches to sharp minima and worse generalisation. Dinh, Pascanu, Bengio and Bengio, *Sharp Minima Can
Generalize For Deep Nets* (2017), replied that for ReLU networks you can rescale layers ($W_1 \to \alpha W_1$, $W_2 \to
W_2/\alpha$) to make any minimum arbitrarily sharp without changing the function, so raw sharpness cannot be the whole story.
Jiang et al., *Fantastic Generalization Measures and Where to Find Them* (2020), tested over 40 measures across thousands of
trained networks and found some sharpness-based measures among the better predictors, while many norm-based bounds
correlated *negatively* with generalisation. Nagarajan and Kolter, *Uniform convergence may be unable to explain
generalization in deep learning* (2019), constructed settings where any bound of the uniform-convergence type must be
vacuous even though the algorithm generalises.

:::aside A field guide to the other theories
- **Effective theory of finite width.** Roberts, Yaida and Hanin, *The Principles of Deep Learning Theory* (2022), expand
  around infinite width in powers of depth/width and compute how features change at first order.
- **Lottery tickets.** Frankle and Carbin, *The Lottery Ticket Hypothesis: Finding Sparse, Trainable Neural Networks* (2019):
  dense networks contain sparse subnetworks that train to the same accuracy from the same initialisation. Why is open.
- **Grokking.** Power et al., *Grokking: Generalization Beyond Overfitting on Small Algorithmic Datasets* (2022): on small
  algorithmic tasks, test accuracy can jump long after the training accuracy reached 100%. Lesson 3 shows how
  interpretability explained one case.
- **Simplicity bias and the spectral bias.** Networks fit low-frequency components of a target first (Rahaman et al., *On the
  Spectral Bias of Neural Networks*, 2019), which in the NTK picture is because the kernel's large eigenvalues correspond to
  smooth functions.
:::

## The frontier: what is settled and what is open

| Claim | Status |
|---|---|
| Parameter counting cannot explain generalisation of large networks | **established** (randomisation tests) |
| Infinitely wide networks in NTK scaling train as kernel machines | **theorem** |
| Practical networks are far from the lazy regime and learn features | **established empirically** |
| Double descent in linear and random-features models | **theorem** (exact asymptotics) |
| Double descent in deep networks | **observed**, sensitive to noise and regularisation; often disappears with tuned weight decay |
| Gradient descent on separable logistic regression finds the max-margin direction | **theorem** |
| Large step sizes drive training to the edge of stability ($\lambda_{\max} \approx 2/\eta$) | **robust observation**; proofs only in simplified models |
| Flat minima generalise better | **contested**: depends on how flatness is measured |
| Non-vacuous bounds for real networks | **achieved** for stochastic or compressed networks; tightness is open |
| A unified theory predicting the test error of a trained transformer | **open** |

Open problems with concrete leads:

1. **Feature learning beyond the lazy regime.** Which functions can a network learn with gradient descent that no kernel can
   learn with the same samples? *Lead:* the staircase and single-index results, starting with Abbe, Boix-Adserà and Misiakiewicz,
   *The merged-staircase property: a necessary and nearly sufficient condition for SGD learning of sparse functions on two-layer
   neural networks* (2022), and Ba et al., *High-dimensional Asymptotics of Feature Learning: How One Gradient Step Improves the
   Representation* (2022). First milestone: reproduce the one-step spike in the first-layer weights for a single-index target
   in numpy.
2. **A theory of the edge of stability.** Why does sharpness rise until it hits $2/\eta$ and why does the loss still fall?
   *Lead:* Damian, Nichani and Lee, *Self-Stabilization: The Implicit Bias of Gradient Descent at the Edge of Stability* (2023).
   Milestone: show the effect in a two-layer network on a 1D regression task and test their predicted dynamics.
3. **Adaptive optimisers.** Almost all implicit-bias theory is for plain gradient descent, but large models are trained with
   Adam. *Lead:* compare the solutions Adam and gradient descent reach on underdetermined least squares (Adam does **not**
   find the minimum-norm interpolant), then read work on sign-based descent and $\ell_\infty$ geometry.
4. **Generalisation measures that predict.** *Lead:* the "Predicting Generalization in Deep Learning" competition data from
   NeurIPS 2020 and the protocol of Jiang et al. (2020). Milestone: a new measure, evaluated with their conditional
   independence test, that beats sharpness.
5. **Theory for transformers.** In-context learning as implicit gradient descent (von Oswald et al., *Transformers learn
   in-context by gradient descent*, 2023) holds for linear attention on regression tasks; extending it to softmax attention
   and realistic data is open.

:::warning Common mistakes
1. **Reading a theorem's regime as a description of practice.** NTK results are about a scaling limit where features do
   not move; quoting them as "why deep learning works" ignores feature learning, which is the point of depth.
2. **Treating double descent as universal.** In deep networks the peak depends on label noise and tuning; with good weight
   decay it can vanish. Always report the regularisation used.
3. **Calling a vacuous bound an explanation.** A bound larger than 1 for 0-1 loss explains nothing. Compute your bound's
   numerical value before citing it.
4. **Comparing sharpness across parameterisations.** Rescaling layers changes sharpness without changing the function;
   use scale-invariant measures or fix the parameterisation.
5. **Declaring convergence too early.** Directions under logistic loss converge as $1/\log t$; equilibrium claims need
   checks at several horizons.
:::

:::quiz Quick check
- q: "Zhang et al. (2017) trained the same network on true and on random labels, and both reached zero training error. What does this rule out?"
  options: ["Any explanation of generalisation based only on the hypothesis class and the sample size", "Any explanation of generalisation at all", "The possibility that networks generalise", "Gradient descent as a training method"]
  answer: A
  solution: |
    1. Both runs use the same class and the same $n$, and both fit perfectly.
    2. A bound depending only on class capacity and $n$ must give both runs the same guarantee.
    3. Their test errors differ hugely, so such a bound cannot explain the difference: **A**.
    4. B and C are too strong (networks clearly do generalise on real labels), and D is unrelated: the experiment used gradient descent in both runs.
- q: "In the NTK parameterisation, why does the kernel stay nearly constant during training of a very wide network?"
  options: ["Each weight moves by about $1/\\sqrt m$ while the output still moves by order 1", "The learning rate is set to zero for the first layer", "ReLU networks have constant gradients", "The loss is convex in the parameters"]
  answer: A
  solution: |
    1. The output has a $1/\sqrt m$ factor, so the gradient for any single weight is $O(1/\sqrt m)$ and so is its change.
    2. Many small changes add up to an $O(1)$ change in the output, but each unit's features barely move, so the kernel built from them barely moves: **A**.
    3. B is false (all weights are trained); C is false (ReLU gradients change with the sign of pre-activations); D is false (the loss is non-convex in parameters, though the linearised model is convex).
- q: "Why does minimum-norm least squares have a test-error peak when the number of features equals the number of training points?"
  options: ["The feature matrix is nearly singular, so the noise is amplified by 1 over its smallest singular value", "There are too few features to fit the training data", "The pseudoinverse is undefined for square matrices", "Gradient descent does not converge there"]
  answer: A
  solution: |
    1. At $p = n$ the square matrix $F$ typically has a very small singular value.
    2. The solution $F^{-1}y$ multiplies the noise in $y$ by $1/s_{\min}$, producing a huge-norm, wildly oscillating fit: **A**.
    3. B is wrong because at $p = n$ the model can interpolate; C is wrong (the pseudoinverse always exists); D is irrelevant because we solved in closed form.
- q: "Which statements are established theorems, as opposed to observations or conjectures? Select all that apply."
  type: multi
  options: ["Gradient descent from zero on underdetermined least squares converges to the minimum-norm interpolant", "Gradient descent on separable logistic regression converges in direction to the max-margin separator", "Flat minima always generalise better than sharp ones", "Full-batch training of deep networks always settles at sharpness exactly $2/\\eta$"]
  answer: [A, B]
  solution: |
    1. A is a short proof: iterates stay in the row space of $X$, where the only interpolant is $X^+y$.
    2. B is the theorem of Soudry et al. (2018).
    3. C is contested: reparameterisation can change sharpness without changing the function (Dinh et al., 2017).
    4. D is an empirical regularity (the edge of stability), approximate and not proved for deep networks.
    5. So the answer is **A and B**.
:::

## Exercises

:::exercise [easy] Gradient descent finds the minimum-norm solution
Write `gd_least_squares(X, y, lr, steps)` that runs gradient descent on $\frac{1}{2}\|Xw - y\|^2$ starting from $w = 0$ and
returns $w$. On an underdetermined problem it should agree with `np.linalg.pinv(X) @ y`.

```python starter
import numpy as np

def gd_least_squares(X, y, lr, steps):
    w = np.zeros(X.shape[1])
    # your code here
    return w
```

```python tests
import numpy as np
r = np.random.default_rng(0)
X = r.normal(size=(5, 12)); y = r.normal(size=5)
w = gd_least_squares(X, y, lr=0.02, steps=20000)
assert np.allclose(X @ w, y, atol=1e-6), "the solution should interpolate the data"
assert np.allclose(w, np.linalg.pinv(X) @ y, atol=1e-5), "from zero, gradient descent should reach the minimum-norm solution"
```

:::solution
```python
import numpy as np

def gd_least_squares(X, y, lr, steps):
    w = np.zeros(X.shape[1])
    for _ in range(steps):
        w -= lr * X.T @ (X @ w - y)
    return w
```
The gradient is $X^\top(Xw - y)$, which always lies in the row space of $X$. Starting from zero, $w$ never leaves that
space, and the unique interpolant there is $X^+y$, the minimum-norm one. The step size must be below $2/\lambda_{\max}(X^\top X)$
for convergence (here $\lambda_{\max}$ is about 30, so 0.02 is safe).
:::
:::

:::exercise [easy] The stability threshold
Write `max_stable_lr(H)` that returns the largest learning rate for which gradient descent on the quadratic
$\frac12 w^\top H w$ (with $H$ symmetric positive semidefinite) does not diverge, and `is_stable(H, lr)`.

```python starter
import numpy as np

def max_stable_lr(H):
    pass

def is_stable(H, lr):
    pass
```

```python tests
import numpy as np
H = np.diag([1.0, 4.0, 10.0])
assert abs(max_stable_lr(H) - 0.2) < 1e-12, "2 / lambda_max = 2 / 10"
assert is_stable(H, 0.19) and not is_stable(H, 0.21)
R = np.linalg.qr(np.random.default_rng(0).normal(size=(3, 3)))[0]
assert abs(max_stable_lr(R @ H @ R.T) - 0.2) < 1e-9, "the threshold does not depend on the basis"
```

:::solution
```python
import numpy as np

def max_stable_lr(H):
    return 2.0 / np.linalg.eigvalsh(H).max()

def is_stable(H, lr):
    return lr < max_stable_lr(H)
```
In the eigenbasis of $H$, each coordinate evolves as $w_k \leftarrow (1 - \eta\lambda_k)w_k$. All coordinates shrink only
if $|1 - \eta\lambda_k| < 1$ for every $k$, which for positive $\lambda_k$ means $\eta < 2/\lambda_k$; the binding one is the
largest eigenvalue. This is why the edge of stability sits at sharpness $2/\eta$.
:::
:::

:::exercise [medium] Ridge removes the peak
Write `rf_test_mse(p, lam)` that fits random-features regression with ridge penalty `lam` (use `lam = 0` for minimum-norm
least squares), with the data and features generated exactly as in the starter, and returns the test mean squared error.
Then confirm that at the interpolation threshold $p = n$ a small ridge ($\lambda = 0.1$) gives a much smaller error.

```python starter
import numpy as np

def rf_test_mse(p, lam, n=40, d=10, seed=0):
    rng = np.random.default_rng(seed)
    w_true = rng.normal(size=d) / np.sqrt(d)
    X = rng.normal(size=(n, d)); y = np.tanh(2 * X @ w_true) + 0.1 * rng.normal(size=n)
    Xt = rng.normal(size=(2000, d)); yt = np.tanh(2 * Xt @ w_true)
    W = rng.normal(size=(d, p)) / np.sqrt(d)
    F, Ft = np.maximum(X @ W, 0), np.maximum(Xt @ W, 0)
    # fit a (ridge if lam > 0, minimum-norm if lam == 0) and return the test MSE
    pass
```

```python tests
import numpy as np
peak = np.median([rf_test_mse(40, 0.0, seed=s) for s in range(10)])
small = np.median([rf_test_mse(10, 0.0, seed=s) for s in range(10)])
big = np.median([rf_test_mse(2000, 0.0, seed=s) for s in range(10)])
ridge = np.median([rf_test_mse(40, 0.1, seed=s) for s in range(10)])
assert peak > 3 * small and peak > 3 * big, f"expected a peak at p = n: {small:.3f}, {peak:.3f}, {big:.3f}"
assert ridge < peak / 3, f"ridge should tame the peak: {ridge:.3f} vs {peak:.3f}"
```

:::hint
For $\lambda > 0$ solve $(F^\top F + \lambda I)a = F^\top y$ with `np.linalg.solve`. For $\lambda = 0$ use `np.linalg.pinv(F) @ y`.
:::

:::solution
```python
import numpy as np

def rf_test_mse(p, lam, n=40, d=10, seed=0):
    rng = np.random.default_rng(seed)
    w_true = rng.normal(size=d) / np.sqrt(d)
    X = rng.normal(size=(n, d)); y = np.tanh(2 * X @ w_true) + 0.1 * rng.normal(size=n)
    Xt = rng.normal(size=(2000, d)); yt = np.tanh(2 * Xt @ w_true)
    W = rng.normal(size=(d, p)) / np.sqrt(d)
    F, Ft = np.maximum(X @ W, 0), np.maximum(Xt @ W, 0)
    if lam == 0:
        a = np.linalg.pinv(F) @ y
    else:
        a = np.linalg.solve(F.T @ F + lam * np.eye(p), F.T @ y)
    return float(np.mean((Ft @ a - yt) ** 2))
```
The ridge term adds $\lambda$ to every squared singular value, so the noise amplification $s/(s^2 + \lambda)$ is at most
$1/(2\sqrt\lambda)$ instead of $1/s_{\min}$. The peak in double descent is a variance explosion caused by a nearly singular
system, and any regulariser that bounds that amplification removes it. This is one reason double descent is rarely visible
in well-tuned deep networks.
:::
:::

:::exercise [medium] The empirical NTK, checked by finite differences
For $f(x) = \frac{1}{\sqrt m}\sum_j a_j\,\mathrm{ReLU}(w_j^\top x)$, write `ntk(X, W, a)` returning the $n \times n$ matrix
$K_{ik} = \nabla_\theta f(x_i)^\top \nabla_\theta f(x_k)$, where $\theta = (a, W)$.

```python starter
import numpy as np

def f(X, W, a):
    return np.maximum(X @ W.T, 0) @ a / np.sqrt(len(a))

def ntk(X, W, a):
    pass
```

```python tests
import numpy as np
r = np.random.default_rng(0)
X = r.normal(size=(4, 3)); W = r.normal(size=(6, 3)); a = r.normal(size=6)
theta = np.concatenate([a, W.ravel()])
def f_theta(t):
    return f(X, t[6:].reshape(6, 3), t[:6])
eps = 1e-6
J = np.stack([(f_theta(theta + eps * e) - f_theta(theta - eps * e)) / (2 * eps) for e in np.eye(len(theta))], axis=1)
K = ntk(X, W, a)
assert K.shape == (4, 4)
assert np.allclose(K, J @ J.T, atol=1e-5), "kernel should equal J J^T"
assert np.all(np.linalg.eigvalsh(K) > -1e-10), "an NTK is positive semidefinite"
```

:::hint
$\partial f/\partial a_j = \mathrm{ReLU}(h_j)/\sqrt m$ and $\partial f/\partial w_j = a_j\,\mathbb 1[h_j > 0]\,x/\sqrt m$. The
dot product of the second kind of gradient for inputs $x$ and $x'$ factorises into $(\text{scalar}) \times x^\top x'$.
:::

:::solution
```python
import numpy as np

def f(X, W, a):
    return np.maximum(X @ W.T, 0) @ a / np.sqrt(len(a))

def ntk(X, W, a):
    m = len(a)
    H = X @ W.T
    Ja = np.maximum(H, 0) / np.sqrt(m)
    G = (H > 0) * a                       # a_j 1[h_j > 0] for each input and unit
    return Ja @ Ja.T + (G @ G.T) * (X @ X.T) / m
```
Stacking all parameter gradients into the Jacobian $J$ (rows are inputs) gives $K = JJ^\top$, which is why it is positive
semidefinite. Computing it through the formula costs $O(n^2 m)$ instead of building the $n \times (m + md)$ Jacobian. The
finite-difference check is the standard way to catch sign or scaling bugs in any hand-written gradient.
:::
:::

:::exercise [hard] Width and laziness
Using the training loop of the worked example, write `kernel_movement(m)` that returns the relative change of the NTK on
the training points after 200 steps of gradient descent with learning rate 0.5 (same data, seed and initialisation as the
example). Then estimate the exponent $\gamma$ in movement $\propto m^{-\gamma}$ from widths 100 and 10,000.

```python starter
import numpy as np

def kernel_movement(m, steps=200, lr=0.5):
    pass

def movement_exponent():
    # return gamma estimated from widths 100 and 10000
    pass
```

```python tests
mv = [kernel_movement(m) for m in [10, 100, 1000]]
assert mv[0] > mv[1] > mv[2], f"movement should shrink with width: {mv}"
g = movement_exponent()
assert 0.4 < g < 1.2, f"exponent {g:.2f} should be near 1/2 to 1"
```

:::hint
Reuse `ntk` from the previous exercise. The exponent from two widths is
$\gamma = -\log(\text{mv}_2/\text{mv}_1)/\log(m_2/m_1)$.
:::

:::solution
```python
import numpy as np

def ntk(X, W, a):
    m = len(a)
    H = X @ W.T
    Ja = np.maximum(H, 0) / np.sqrt(m)
    G = (H > 0) * a
    return Ja @ Ja.T + (G @ G.T) * (X @ X.T) / m

def kernel_movement(m, steps=200, lr=0.5):
    r = np.random.default_rng(1)
    X = r.normal(size=(20, 3)); y = np.sin(X[:, 0])
    W = r.normal(size=(m, 3)); a = r.normal(size=m)
    K0 = ntk(X, W, a)
    for _ in range(steps):
        H = X @ W.T
        res = np.maximum(H, 0) @ a / np.sqrt(m) - y
        ga = np.maximum(H, 0).T @ res / np.sqrt(m) / len(y)
        gW = (((H > 0) * a).T * res) @ X / np.sqrt(m) / len(y)
        a = a - lr * ga
        W = W - lr * gW
    return float(np.linalg.norm(ntk(X, W, a) - K0) / np.linalg.norm(K0))

def movement_exponent():
    m1, m2 = 100, 10000
    return -np.log(kernel_movement(m2) / kernel_movement(m1)) / np.log(m2 / m1)
```
The estimate comes out around 0.7. Naive counting predicts $1/2$: each weight moves by $O(1/\sqrt m)$, so the kernel built
from them changes by $O(1/\sqrt m)$. The measured exponent is a little larger because the hidden-weight part of the kernel
changes only when a pre-activation crosses zero, and fewer units cross as each moves less. Either way the conclusion is the
same: at large width the network trains as a kernel machine and learns no features, which is why the NTK limit describes
very wide networks well and practical networks poorly.
:::
:::

:::exercise [hard] Large steps find flat minima
Write `train_uv(u, v, lr, steps=5000)` for gradient descent on $L(u, v) = \frac12(uv - 1)^2$, returning `(u, v)`, or `None`
if $|u|$ exceeds $10^6$. Then write `sharpness(u, v)` returning the largest eigenvalue of the Hessian of $L$ at $(u, v)$
(computed from the $2 \times 2$ Hessian, not from the formula $u^2 + v^2$, which holds only at minima).

```python starter
import numpy as np

def train_uv(u, v, lr, steps=5000):
    pass

def sharpness(u, v):
    pass
```

```python tests
import numpy as np
u, v = train_uv(0.1, 6.0, 0.01)
assert abs(u * v - 1) < 1e-6, "small steps should converge"
assert sharpness(u, v) > 30, "small steps keep the nearby sharp minimum"
u, v = train_uv(0.1, 6.0, 0.1)
assert abs(u * v - 1) < 1e-6, "lr = 0.1 should still converge"
assert sharpness(u, v) < 2 / 0.1, "the minimum found must be stable: sharpness below 2/lr"
assert train_uv(0.1, 6.0, 0.15) is None, "too large a step diverges here"
assert abs(sharpness(1.0, 1.0) - 2.0) < 1e-9
```

:::hint
$\partial L/\partial u = (uv - 1)v$ and $\partial L/\partial v = (uv - 1)u$. Differentiating again gives the Hessian
$\begin{pmatrix} v^2 & 2uv - 1 \\ 2uv - 1 & u^2\end{pmatrix}$. Update both coordinates simultaneously.
:::

:::solution
```python
import numpy as np

def train_uv(u, v, lr, steps=5000):
    for _ in range(steps):
        r = u * v - 1
        u, v = u - lr * r * v, v - lr * r * u
        if abs(u) > 1e6:
            return None
    return u, v

def sharpness(u, v):
    H = np.array([[v * v, 2 * u * v - 1], [2 * u * v - 1, u * u]])
    return float(np.linalg.eigvalsh(H).max())
```
At a minimum ($uv = 1$) the Hessian is $\begin{pmatrix} v^2 & 1 \\ 1 & u^2 \end{pmatrix}$, with eigenvalues $0$ and
$u^2 + v^2$. Starting from $(0.1, 6)$, the closest minimum has sharpness about 36. With $\eta = 0.01$ that is stable
($36 < 200$) and gradient descent goes there. With $\eta = 0.1$ it is not ($36 > 20$); the iterates oscillate across the
valley, the oscillation transfers weight between $u$ and $v$, and they settle where sharpness is below 20. This "catapult"
is the simplest picture of why large learning rates bias training towards flat minima; whether flatness then causes better
generalisation is the contested part.
:::
:::

:::summary
- **Capacity bounds are vacuous** for networks with $p \gg n$; the randomisation experiment shows generalisation depends on
  the data and the algorithm, not just the class.
- In the **NTK** scaling, infinitely wide networks train as kernel regression with a frozen kernel (**lazy training**);
  practical networks learn features, captured by mean-field and $\mu$P scalings.
- **Double descent**: test error peaks at the interpolation threshold (a near-singular system amplifies noise) and falls
  again; exact for linear and random-features models, regularisation removes the peak.
- **Implicit bias** picks among the many global minima: minimum norm for least squares, max margin for separable logistic
  regression, low rank for factorisations, and flat minima (sharpness $\lesssim 2/\eta$) for large step sizes.
- **PAC-Bayes** replaces parameter counts by $\mathrm{KL}(Q\|P)$ and gives non-vacuous bounds for stochastic networks;
  flatness as an explanation is contested because sharpness is not reparameterisation-invariant.
- Open: feature learning theory, the edge of stability, adaptive optimisers, predictive generalisation measures, and theory
  for transformers.
:::
