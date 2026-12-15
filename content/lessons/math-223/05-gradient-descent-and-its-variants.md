---
title: "Gradient descent and its variants"
minutes: 85
objectives:
  - "Implement gradient descent and explain why a small enough step always decreases the function"
  - "Find the largest stable step size for a quadratic from its Hessian, and relate the speed of convergence to the condition number"
  - "Use backtracking line search to choose step sizes automatically"
  - "Implement stochastic and mini-batch gradient descent and explain the role of the learning-rate schedule"
  - "Implement momentum and Adam, and explain what problem each one fixes"
---

You can now get the gradient of any loss with respect to millions of parameters for about the cost
of evaluating the loss once. But the gradient only tells you which way is downhill *right here*. A
neural network's loss has no formula you can set to zero and solve; the only practical plan is to take
a step downhill, look again, and repeat, millions of times. How big should each step be? What if the
valley is long and narrow, so that "downhill" points mostly at the valley wall? What if computing the
true gradient means a pass over a billion training examples? The answers to these three questions are
the step size, momentum and stochastic gradients, and together they make up the optimisers, such as
SGD and Adam, that train essentially every model in use today.

## The gradient descent step

Lesson 2 showed that $-\nabla f(\mathbf{x})$ is the direction of steepest descent. **Gradient descent**
moves a small distance that way, over and over:

$$
\mathbf{x}_{k+1} = \mathbf{x}_k - \eta\,\nabla f(\mathbf{x}_k).
$$

The positive number $\eta$ is the **step size**, called the **learning rate** in machine learning.

Why does this work? The linear approximation from lesson 2 says
$f(\mathbf{x} + \mathbf{d}) \approx f(\mathbf{x}) + \nabla f(\mathbf{x})^\top \mathbf{d}$. With
$\mathbf{d} = -\eta\,\nabla f(\mathbf{x})$,

$$
f(\mathbf{x}_{k+1}) \approx f(\mathbf{x}_k) - \eta\,\lVert\nabla f(\mathbf{x}_k)\rVert^2,
$$

which is smaller whenever the gradient is not zero. The approximation is only good for small steps,
so the guarantee needs $\eta$ small enough. If the gradient cannot change too fast, so that
$\lVert\nabla f(\mathbf{x}) - \nabla f(\mathbf{y})\rVert \le L\lVert\mathbf{x} - \mathbf{y}\rVert$ for
some constant $L$ (the function is called **$L$-smooth**), then one can prove

$$
f(\mathbf{x}_{k+1}) \le f(\mathbf{x}_k) - \eta\left(1 - \tfrac{L\eta}{2}\right)\lVert\nabla f(\mathbf{x}_k)\rVert^2 .
$$

Any $\eta < 2/L$ makes the bracket positive, so every step decreases $f$, and $\eta = 1/L$ gives the
largest guaranteed decrease, $\lVert\nabla f\rVert^2/(2L)$. For a function with a Hessian, $L$ is the
largest eigenvalue of the Hessian over the region you care about: the sharpest curvature.

The algorithm stops when the gradient is tiny (a stationary point, lesson 2), when progress stalls, or
after a fixed budget of steps. Here it is on the bowl $f(x, y) = x^2 + 10y^2$:

```python run
import numpy as np

f = lambda p: p[0] ** 2 + 10 * p[1] ** 2
grad = lambda p: np.array([2 * p[0], 20 * p[1]])

p = np.array([10.0, 1.0])
eta = 0.05
for k in range(61):
    if k % 10 == 0:
        print(f"step {k:2d}: x = {p[0]:9.5f}, y = {p[1]:8.5f}, f = {f(p):.3e}")
    p = p - eta * grad(p)
```

The $y$ coordinate vanished after one step, but $x$ shrinks by only 10% per step. The two directions
have very different curvature, and one step size has to serve both. That tension is the central
difficulty of gradient descent.

## Choosing the step size

Quadratics show exactly what happens. In one dimension, $f(x) = \frac{a}{2}x^2$ with $a > 0$ has
$f'(x) = ax$, so

$$
x_{k+1} = x_k - \eta a x_k = (1 - \eta a)\,x_k, \qquad x_k = (1 - \eta a)^k x_0 .
$$

The iteration converges if and only if $|1 - \eta a| < 1$, that is $0 < \eta < 2/a$. For
$\eta < 1/a$ the iterates creep towards 0 from one side; for $1/a < \eta < 2/a$ they overshoot and
oscillate but still shrink; at $\eta = 1/a$ they land on the minimum in one step; above $2/a$ they
oscillate with growing size and **diverge**.

In $n$ dimensions take $f(\mathbf{x}) = \frac12 \mathbf{x}^\top A \mathbf{x}$ with $A$ symmetric and
positive definite. Its gradient is $A\mathbf{x}$ (lesson 2), so $\mathbf{x}_{k+1} = (I - \eta A)\mathbf{x}_k$.
Write $\mathbf{x}$ in the eigenvector basis of $A$ (math-221): each component evolves on its own,
multiplied by $1 - \eta\lambda_i$ per step, where $\lambda_i$ are the eigenvalues. Therefore:

* Gradient descent converges if and only if $\eta < 2/\lambda_{\max}$. The sharpest direction sets the
  speed limit.
* The slowest component shrinks by $\max_i |1 - \eta\lambda_i|$ per step. The best fixed step
  balances the flattest and sharpest directions: $\eta^\star = \frac{2}{\lambda_{\min} + \lambda_{\max}}$,
  giving the factor $\rho = \frac{\kappa - 1}{\kappa + 1}$ per step, where
  $\kappa = \lambda_{\max}/\lambda_{\min}$.

The ratio $\kappa$ is the **condition number** of the problem. When $\kappa$ is large the level sets are
long thin ellipses, $\rho$ is close to 1, and gradient descent needs roughly $\frac{\kappa}{2}\ln\frac1\epsilon$
steps to shrink the error by a factor $\epsilon$. Near a minimum every smooth function looks like a
quadratic with $A$ equal to the Hessian, so this analysis describes the final phase of almost any run.

:::example The speed limit of a bowl
**Problem.** For $f(x, y) = x^2 + 10y^2$, starting at $(10, 1)$: what is the largest step size for which
gradient descent converges, what is the best fixed step size, and roughly how many steps does it need
to reduce the error by a factor of $10^6$?

**Plan.** Write $f = \frac12\mathbf{x}^\top A\mathbf{x}$, read off the eigenvalues, apply the formulas,
then run gradient descent at several step sizes to confirm.

**Solution.**

1. $f = \frac12\mathbf{x}^\top A\mathbf{x}$ with $A = \operatorname{diag}(2, 20)$, so $\lambda_{\min} = 2$,
   $\lambda_{\max} = 20$ and $\kappa = 10$.
2. Convergence needs $\eta < 2/20 = 0.1$.
3. The best fixed step is $\eta^\star = 2/(2 + 20) = 1/11 \approx 0.0909$, with factor
   $\rho = 9/11 \approx 0.818$ per step in *both* directions ($1 - 2/11 = 9/11$ and $1 - 20/11 = -9/11$).
4. Reducing the error by $10^6$ needs $\rho^k \le 10^{-6}$, so $k \ge \ln(10^{-6})/\ln(9/11) \approx 68.8$:
   about 69 steps.

```python run
import numpy as np

A = np.diag([2.0, 20.0])
f = lambda p: 0.5 * p @ A @ p
for eta in [0.01, 0.05, 1 / 11, 0.099, 0.101]:
    p = np.array([10.0, 1.0])
    for _ in range(100):
        p = p - eta * (A @ p)
    print(f"eta = {eta:.4f}: after 100 steps f = {f(p):.3e}")

lam = np.linalg.eigvalsh(A)
kappa = lam[-1] / lam[0]
rho = (kappa - 1) / (kappa + 1)
print("limit 2/lambda_max =", 2 / lam[-1], "  best step =", 2 / (lam[0] + lam[-1]))
print("steps for a factor 1e6:", np.log(1e-6) / np.log(rho))
```

**Check.** The best step reaches $f \approx 4 \times 10^{-16}$ in 100 steps. Just below the limit
($\eta = 0.099$) the $y$ component flips sign each step and shrinks by only 1% per step, so $f$ is
still $0.18$; just above it ($\eta = 0.101$) $f$ has grown to over 500. A step that is too small
($0.01$) is safe but slow. The theory predicted all of this from two eigenvalues.
:::

In practice you rarely know $\lambda_{\max}$, and the curvature changes from place to place. A
**line search** picks the step afresh at every iteration. The simplest good one is **backtracking**
with the **Armijo condition**: start with a trial step $t = t_0$, and while the step does not decrease
$f$ by at least a fraction $\alpha$ of what the linear approximation promised,

$$
f(\mathbf{x} - t\,\mathbf{g}) > f(\mathbf{x}) - \alpha\, t\,\lVert\mathbf{g}\rVert^2 ,
$$

shrink it, $t \leftarrow \beta t$. Typical values are $\alpha = 0.3$ and $\beta = 0.5$. Each shrink costs
one extra function evaluation, and the accepted step is never much smaller than $1/L$. You will
implement it in the exercises. Line searches are standard in classical optimisation (SciPy's `minimize`
uses them), but deep learning rarely uses them, because its gradients are noisy, as the next section
explains.

## Stochastic and mini-batch gradient descent

A machine-learning loss is an average over $N$ training examples,

$$
L(\mathbf{w}) = \frac{1}{N}\sum_{i=1}^{N} \ell_i(\mathbf{w}),
$$

where $\ell_i$ measures the error on example $i$. Its gradient is the average of $N$ per-example
gradients, so a single step of gradient descent costs a full pass over the data. When $N$ is a
billion that is absurd, especially early on, when the parameters are bad and a rough direction would
do.

**Stochastic gradient descent** (SGD) replaces the full gradient by the gradient on a small random
**mini-batch** $B$ of examples:

$$
\mathbf{w} \leftarrow \mathbf{w} - \eta\,\frac{1}{|B|}\sum_{i \in B} \nabla \ell_i(\mathbf{w}).
$$

If $B$ is chosen uniformly at random, the mini-batch gradient is an **unbiased estimate** of the true
gradient: its expected value is exactly $\nabla L(\mathbf{w})$ (math-222). Each step is $N/|B|$ times
cheaper; the price is noise. In practice the data is shuffled and cut into consecutive batches, and one
pass through all of it is called an **epoch**.

The noise has a consequence. Near the minimum the true gradient is almost zero, but the mini-batch
gradients are not, so with a fixed $\eta$ the parameters keep jittering in a small cloud around the
minimum. To converge you must shrink the step over time, following a **learning-rate schedule**. Robbins
and Monro showed in 1951 that steps with $\sum_t \eta_t = \infty$ (you can still travel any distance)
and $\sum_t \eta_t^2 < \infty$ (the noise eventually averages out) suffice, for example
$\eta_t = \eta_0/(1 + t)$.

:::example SGD on a regression problem
**Problem.** Fit a linear model $y \approx \mathbf{x}^\top\mathbf{w}$ to 1000 noisy examples by mini-batch
SGD on the mean squared error, and compare with the exact least-squares solution from lesson 2.

**Plan.** The per-example loss $\ell_i = (\mathbf{x}_i^\top\mathbf{w} - y_i)^2$ has gradient
$2(\mathbf{x}_i^\top\mathbf{w} - y_i)\,\mathbf{x}_i$; average it over a batch of 16. Run five epochs with
a constant step, then repeat with a decaying step, and track the gap to the best possible loss.

**Solution.**

1. Generate data from $\mathbf{w}_{\text{true}} = (1, -2, 0.5)$ plus noise, and solve least squares
   exactly with `np.linalg.lstsq` for reference.
2. Each epoch: shuffle the indices, walk through them 16 at a time, and step with the batch gradient.
3. Print the loss gap after every epoch.

```python run
import numpy as np

rng = np.random.default_rng(0)
N = 1000
X = np.column_stack([np.ones(N), rng.normal(size=N), rng.normal(size=N)])
y = X @ np.array([1.0, -2.0, 0.5]) + 0.3 * rng.normal(size=N)
w_best = np.linalg.lstsq(X, y, rcond=None)[0]
loss = lambda w: np.mean((X @ w - y) ** 2)

def sgd(epochs, eta_of_epoch, batch=16, seed=0):
    r = np.random.default_rng(seed)
    w = np.zeros(3)
    for e in range(epochs):
        perm = r.permutation(N)
        for s in range(0, N, batch):
            idx = perm[s:s + batch]
            g = 2 * X[idx].T @ (X[idx] @ w - y[idx]) / len(idx)
            w = w - eta_of_epoch(e) * g
        print(f"  epoch {e + 1:2d}: loss gap {loss(w) - loss(w_best):.2e}")
    return w

print("least squares:", np.round(w_best, 4))
print("constant step 0.05:")
w1 = sgd(5, lambda e: 0.05)
print("decaying step 0.05 / (1 + e):")
w2 = sgd(12, lambda e: 0.05 / (1 + e))
print("SGD with decay:", np.round(w2, 4))
```

**Check.** With a constant step, SGD gets within about $10^{-3}$ of the best loss in the first epoch
(already a good model), then wanders: the gap goes up and down instead of shrinking. With the decaying
step the gap falls by three orders of magnitude over twelve epochs, with small bumps from the noise, and
the weights approach the least-squares solution. Each epoch costs about
as much as *one* step of full gradient descent, yet the first epoch alone took 63 steps.
:::

Mini-batches also suit hardware: a GPU computes the gradients of 256 examples almost as fast as one.
Batch sizes from 32 to a few thousand are common, and the noise of small batches is often said to
help a network find solutions that generalise well, though why is still an active research question.

## Momentum: building up speed in narrow valleys

On an ill-conditioned problem plain gradient descent zigzags: the gradient points mostly across the
narrow valley, so the iterates bounce from wall to wall while creeping along the floor. **Momentum**
(Polyak's **heavy-ball method**, 1964) smooths the path by keeping a running **velocity**:

$$
\mathbf{v}_{k+1} = \beta\,\mathbf{v}_k + \nabla f(\mathbf{x}_k), \qquad \mathbf{x}_{k+1} = \mathbf{x}_k - \eta\,\mathbf{v}_{k+1},
$$

with $\beta$ between 0 and 1, typically 0.9. The velocity is an exponentially weighted sum of past
gradients. Components that flip sign from step to step (the zigzag across the valley) cancel out, and
components that keep pointing the same way (along the floor) add up, up to $1/(1 - \beta)$ times,
so the effective step along the valley grows tenfold for $\beta = 0.9$. With $\beta = 0$ it is
plain gradient descent.

The gain is dramatic on quadratics. With the best choice of $\eta$ and $\beta$, the factor per step
improves from $\frac{\kappa - 1}{\kappa + 1}$ to about $\frac{\sqrt\kappa - 1}{\sqrt\kappa + 1}$, so the
number of steps scales like $\sqrt\kappa$ instead of $\kappa$. For $\kappa = 100$ that is ten times fewer
steps:

```python run
import numpy as np
import matplotlib.pyplot as plt

A = np.diag([1.0, 100.0])                     # condition number 100
grad = lambda p: A @ p

def steps_to_converge(eta, beta, tol=1e-6):
    p, v = np.array([1.0, 1.0]), np.zeros(2)
    for k in range(1, 10000):
        v = beta * v + grad(p)
        p = p - eta * v
        if np.linalg.norm(p) < tol:
            return k

L, mu = 100.0, 1.0
print("gradient descent, eta = 1/L:      ", steps_to_converge(1 / L, 0.0), "steps")
print("gradient descent, best eta:       ", steps_to_converge(2 / (L + mu), 0.0), "steps")
eta = 4 / (L ** 0.5 + mu ** 0.5) ** 2
beta = ((L ** 0.5 - mu ** 0.5) / (L ** 0.5 + mu ** 0.5)) ** 2
print(f"momentum, eta = {eta:.4f}, beta = {beta:.4f}:", steps_to_converge(eta, beta), "steps")
print("momentum, eta = 0.01, beta = 0.9:  ", steps_to_converge(0.01, 0.9), "steps")

# the paths on a milder valley, for a picture
B = np.diag([1.0, 20.0])
def path(beta, eta=0.09, steps=40):
    p, v, pts = np.array([-9.0, 2.0]), np.zeros(2), []
    for _ in range(steps):
        pts.append(p.copy())
        v = beta * v + B @ p
        p = p - eta * v
    return np.array(pts)
xs, ys = np.meshgrid(np.linspace(-10, 2, 200), np.linspace(-2.5, 2.5, 200))
plt.contour(xs, ys, 0.5 * (xs ** 2 + 20 * ys ** 2), levels=15, colors="lightgray")
for beta, label in [(0.0, "gradient descent"), (0.6, "momentum, beta = 0.6")]:
    P = path(beta)
    plt.plot(P[:, 0], P[:, 1], "o-", ms=3, label=label)
plt.legend(); plt.title("Zigzag versus momentum on a narrow valley"); plt.show()
```

The tuned heavy ball needs 95 steps against 709 for the best plain gradient descent; even the untuned
everyday setting $\beta = 0.9$ beats it by a factor of 2.7. In the picture, gradient descent bounces
across the valley while momentum runs along it.

**Nesterov's accelerated gradient** (1983) is a small but important variation: it evaluates the gradient
at the look-ahead point $\mathbf{x}_k - \eta\beta\mathbf{v}_k$ instead of at $\mathbf{x}_k$. For convex
functions this gives a provably optimal rate among methods that only use gradients, and deep-learning
libraries offer it as a switch (`nesterov=True` in PyTorch's SGD).

## Adaptive step sizes: AdaGrad, RMSProp and Adam

Momentum fixes the direction; adaptive methods fix the scale. In a neural network some parameters
receive large gradients and others tiny ones, so no single learning rate suits them all. The adaptive
methods give **each parameter its own step size**, dividing by a running measure of how large that
parameter's gradients have been.

* **AdaGrad** (Duchi, Hazan and Singer, 2011) divides by the square root of the *sum* of all past
  squared gradients. Rarely-updated parameters keep large steps, which suits sparse features, but the
  sum only grows, so the steps eventually become tiny.
* **RMSProp** (proposed by Geoffrey Hinton in his lecture notes) uses an exponential moving *average*
  of squared gradients instead, so old gradients are forgotten.
* **Adam** (Kingma and Ba, *Adam: A Method for Stochastic Optimization*, 2015) combines RMSProp with
  momentum. With $\mathbf{g}_t = \nabla f(\mathbf{x}_{t-1})$ and all operations elementwise, for
  $t = 1, 2, \dots$:

$$
\begin{aligned}
\mathbf{m}_t &= \beta_1 \mathbf{m}_{t-1} + (1 - \beta_1)\,\mathbf{g}_t, &
\mathbf{s}_t &= \beta_2 \mathbf{s}_{t-1} + (1 - \beta_2)\,\mathbf{g}_t^2, \\
\hat{\mathbf{m}}_t &= \frac{\mathbf{m}_t}{1 - \beta_1^t}, &
\hat{\mathbf{s}}_t &= \frac{\mathbf{s}_t}{1 - \beta_2^t}, \\
\mathbf{x}_t &= \mathbf{x}_{t-1} - \eta\,\frac{\hat{\mathbf{m}}_t}{\sqrt{\hat{\mathbf{s}}_t} + \epsilon} .
\end{aligned}
$$

Here $\mathbf{m}$ is the momentum (a moving average of gradients) and $\mathbf{s}$ is the moving average
of squared gradients, both starting at zero. Because they start at zero they are biased towards zero
early on; dividing by $1 - \beta^t$ is the **bias correction** that removes this. The defaults
$\beta_1 = 0.9$, $\beta_2 = 0.999$, $\epsilon = 10^{-8}$ work surprisingly often, leaving only $\eta$ to
tune. Two properties are worth knowing. On the first step $\hat{\mathbf{m}}_1 = \mathbf{g}_1$ and
$\hat{\mathbf{s}}_1 = \mathbf{g}_1^2$, so every parameter moves by almost exactly $\eta$, against the sign
of its gradient. And multiplying the loss by a constant leaves Adam's steps unchanged (apart from
$\epsilon$), so Adam is insensitive to the scale of the gradients, which is much of its appeal.

The famous test function of Rosenbrock, $f(x, y) = (1 - x)^2 + 100(y - x^2)^2$, has its minimum at
$(1, 1)$ at the bottom of a curved, narrow, banana-shaped valley. Here are the three methods from the
classic start $(-1.2, 1)$:

```python run
import numpy as np

f = lambda p: (1 - p[0]) ** 2 + 100 * (p[1] - p[0] ** 2) ** 2
def grad(p):
    x, y = p
    return np.array([-2 * (1 - x) - 400 * x * (y - x * x), 200 * (y - x * x)])

def gd(eta, steps):
    p = np.array([-1.2, 1.0])
    for _ in range(steps):
        p = p - eta * grad(p)
    return p

def momentum(eta, beta, steps):
    p, v = np.array([-1.2, 1.0]), np.zeros(2)
    for _ in range(steps):
        v = beta * v + grad(p)
        p = p - eta * v
    return p

def adam(eta, steps, b1=0.9, b2=0.999, eps=1e-8):
    p, m, s = np.array([-1.2, 1.0]), np.zeros(2), np.zeros(2)
    for t in range(1, steps + 1):
        g = grad(p)
        m = b1 * m + (1 - b1) * g
        s = b2 * s + (1 - b2) * g * g
        p = p - eta * (m / (1 - b1 ** t)) / (np.sqrt(s / (1 - b2 ** t)) + eps)
    return p

for steps in [1000, 5000]:
    for name, p in [("gradient descent (0.001)", gd(0.001, steps)),
                    ("momentum (0.001, 0.9)   ", momentum(0.001, 0.9, steps)),
                    ("Adam (0.01)             ", adam(0.01, steps))]:
        print(f"{steps} steps, {name}: point {np.round(p, 5)}, f = {f(p):.2e}")
```

After 5000 steps plain gradient descent is still crawling along the valley floor ($f \approx 4 \times 10^{-3}$),
while momentum and Adam have essentially arrived. On this small, smooth problem a well-tuned momentum
method is excellent; Adam's real advantage shows on large noisy problems with parameters of very
different scales, where tuning one learning rate per parameter by hand is impossible. No optimiser is
best everywhere, which is why practitioners compare a few.

:::note Practical habits
* **Tune the learning rate first**, on a log scale (1, 0.3, 0.1, 0.03, ...). It matters more than any
  other optimiser setting. If the loss blows up to `nan`, the step is too large.
* **Schedules.** Large models are usually trained with a short **warm-up** (the learning rate rises from
  near 0 over the first few hundred steps) followed by a decay, often a **cosine** curve down to near 0.
* **Gradient clipping** rescales a gradient whose norm exceeds a threshold, to survive the occasional
  enormous gradient.
* **Weight decay** with Adam is best applied directly to the weights rather than added to the gradient,
  the **AdamW** variant of Loshchilov and Hutter's *Decoupled Weight Decay Regularization*.
* **Scale your features.** Standardising inputs to mean 0 and variance 1 lowers the condition number,
  which helps every method above.
:::

:::warning Common mistakes
1. **A step size that is too large.** The loss oscillates or grows, often ending in `nan`. Halve the step
   until it falls. Remember the limit $\eta < 2/\lambda_{\max}$: it is set by the *sharpest* direction.
2. **A step size that is too small.** The loss falls smoothly but painfully slowly; this is easy to
   mistake for "the model cannot learn". Try a larger step before changing anything else.
3. **Judging SGD by a single noisy loss value.** Mini-batch losses jump around; look at a moving average
   or at the loss on a fixed evaluation set.
4. **Forgetting to shuffle.** Batches drawn from sorted data (all examples of class 0, then class 1) give
   badly biased gradients. Shuffle every epoch.
5. **Mixing up momentum conventions.** Some texts write $\mathbf{v} \leftarrow \beta\mathbf{v} - \eta\nabla f$,
   $\mathbf{x} \leftarrow \mathbf{x} + \mathbf{v}$; others put $\eta$ outside as in this lesson. They are
   equivalent for a constant $\eta$, but you cannot copy $\beta$ and $\eta$ from one to the other blindly
   when the step size changes.
6. **Dropping Adam's bias correction.** Without it $\mathbf{m}$ starts 10 times too small and
   $\sqrt{\mathbf{s}}$ about 32 times too small, and the two errors do not cancel: with the default
   settings the early steps come out about 3 times too large on the first step and up to about 6.5 times
   too large around step 12, which can wreck the start of training.
7. **Stopping at a zero gradient and calling it a minimum.** A stationary point can be a saddle (lesson 2).
   Noise in SGD usually knocks the iterates off a saddle, but exact gradient descent started exactly on
   one stays there.
:::

:::quiz Quick check
- q: 'Gradient descent on $f(x) = 3x^2$ uses step size $\eta$. For which $\eta$ does it converge from every starting point?'
  options: ['$0 < \eta < 1/3$', '$0 < \eta < 2/3$', '$0 < \eta < 1/6$', 'Any $\eta > 0$']
  answer: A
  solution: |
    1. $f''(x) = 6$, so in the form $\frac{a}{2}x^2$ we have $a = 6$ and the update is $x \leftarrow (1 - 6\eta)x$.
    2. Convergence needs $|1 - 6\eta| < 1$, that is $0 < \eta < 2/6 = 1/3$: **A**.
    3. B allows, for example, $\eta = 0.5$, which gives the factor $1 - 3 = -2$: the iterates double in size and flip sign every step.
    4. C is too strict: $\eta = 1/6 = 1/a$ is the step that lands on the minimum in one step, but steps between $1/6$ and $1/3$ also converge, by overshooting with shrinking oscillations.
    5. D is wrong: a large enough step always diverges.
- q: 'For $f(\mathbf{x}) = \frac12\mathbf{x}^\top A\mathbf{x}$ with eigenvalues of $A$ equal to $1$ and $100$, which statements are true? Select all that apply.'
  type: multi
  options: ['The condition number is $100$', 'Gradient descent converges for $\eta = 0.015$', 'The best fixed step is $2/101$', 'Gradient descent converges for $\eta = 0.03$']
  answer: [A, B, C]
  solution: |
    1. $\kappa = \lambda_{\max}/\lambda_{\min} = 100/1 = 100$, so A is true.
    2. The limit is $\eta < 2/\lambda_{\max} = 0.02$. B ($0.015$) is below it, so B is true; D ($0.03$) is above it, so D is false: the factor $1 - 0.03 \cdot 100 = -2$ makes that component double in size each step.
    3. The best fixed step is $2/(\lambda_{\min} + \lambda_{\max}) = 2/101$, so C is true.
    4. So the answer is **A, B and C**.
- q: 'Why does SGD with a constant learning rate usually fail to converge exactly to the minimum?'
  options: ['The mini-batch gradient is biased', 'The mini-batch gradient is noisy and does not vanish at the minimum, so the iterates keep jittering', 'SGD only works for convex functions', 'The learning rate is too small']
  answer: B
  solution: |
    1. At the minimum the full gradient is zero, but a random mini-batch gradient generally is not, so a constant step keeps moving the parameters around: **B**. A decaying step size fixes this.
    2. A is wrong: a uniformly random mini-batch gives an *unbiased* estimate of the gradient.
    3. C is wrong: SGD is used on non-convex problems all the time; convexity is about guarantees, not about whether it runs.
    4. D is wrong: a smaller constant step shrinks the jitter but does not remove it.
- q: 'Adam with $\eta = 0.01$ and default settings takes its first step from a point where the gradient is $(500, -0.002)$. Roughly how far does each coordinate move?'
  options: ['$-5$ and $+0.00002$', '$-0.01$ and $+0.01$', '$-0.001$ and $+0.001$', '$0$ and $0$, because of the bias correction']
  answer: B
  solution: |
    1. On the first step the bias-corrected averages are $\hat m_1 = g_1$ and $\hat s_1 = g_1^2$.
    2. So each coordinate moves by $-\eta\,g_1/(|g_1| + \epsilon) \approx -\eta\,\mathrm{sign}(g_1)$: $-0.01$ for the first coordinate and $+0.01$ for the second: **B**.
    3. A is what plain gradient descent with $\eta = 0.01$ would do: it follows the raw gradient, so the first coordinate jumps by 5 and the second barely moves. C is ten times too small; Adam's first step has size about $\eta$ itself. D is wrong: the bias correction is exactly what makes the first step full-sized rather than distorted.
:::

## Exercises

:::exercise [easy] Plain gradient descent
Write `gradient_descent(grad, x0, eta, steps)` that starts at `x0` (a list or array), takes `steps` steps
of gradient descent with step size `eta`, and returns the final point as a NumPy array.

```python starter
import numpy as np

def gradient_descent(grad, x0, eta, steps):
    # your code here
    pass
```

```python tests
import numpy as np
g = lambda p: np.array([2 * p[0], 20 * p[1]])
x = gradient_descent(g, [10.0, 1.0], 1 / 11, 100)
assert isinstance(x, np.ndarray), "return a NumPy array"
assert np.linalg.norm(x) < 1e-7, f"should be near (0, 0), got {x}"
x = gradient_descent(g, [10.0, 1.0], 0.05, 1)
assert np.allclose(x, [9.0, 0.0]), f"one step from (10, 1) with eta 0.05 gives (9, 0), got {x}"
x0 = np.array([3.0, 3.0])
gradient_descent(g, x0, 0.05, 5)
assert np.allclose(x0, [3.0, 3.0]), "do not modify the caller's starting point"
x = gradient_descent(lambda p: 2 * (p - 4), [0.0], 0.25, 60)
assert abs(x[0] - 4.0) < 1e-9, "minimum of (x - 4)^2 is at 4"
```

:::solution
```python
import numpy as np

def gradient_descent(grad, x0, eta, steps):
    x = np.array(x0, dtype=float)       # a fresh copy, as floats
    for _ in range(steps):
        x = x - eta * grad(x)
    return x
```
`np.array(x0, dtype=float)` makes a new float array, so the caller's `x0` is untouched even if it was
already an array (an in-place update such as `x -= ...` on the caller's array would change it), and a
list of integers would not cause integer arithmetic. With $\eta = 1/11$, the best step for this bowl,
100 steps shrink the error by $(9/11)^{100} \approx 2 \times 10^{-9}$.
:::
:::

:::exercise [easy] Step sizes from the Hessian
For $f(\mathbf{x}) = \frac12\mathbf{x}^\top A\mathbf{x}$ with $A$ symmetric positive definite, write
`step_sizes(A)` returning the pair `(limit, best)`: the step size above which gradient descent diverges,
$2/\lambda_{\max}$, and the best fixed step size, $2/(\lambda_{\min} + \lambda_{\max})$.

```python starter
import numpy as np

def step_sizes(A):
    # your code here
    pass
```

```python tests
import numpy as np
lim, best = step_sizes(np.diag([2.0, 20.0]))
assert abs(lim - 0.1) < 1e-12 and abs(best - 1 / 11) < 1e-12, f"got {lim}, {best}"
A = np.array([[4.0, 1.0], [1.0, 3.0]])
lam = np.linalg.eigvalsh(A)
lim, best = step_sizes(A)
assert abs(lim - 2 / lam[-1]) < 1e-12, "use the largest eigenvalue, not the largest entry"
assert abs(best - 2 / (lam[0] + lam[-1])) < 1e-12
lim, best = step_sizes(np.eye(3) * 5)
assert abs(lim - 0.4) < 1e-12 and abs(best - 0.2) < 1e-12, "for a perfectly round bowl best = 1/lambda"
```

:::solution
```python
import numpy as np

def step_sizes(A):
    lam = np.linalg.eigvalsh(A)          # sorted ascending, for symmetric matrices
    return 2 / lam[-1], 2 / (lam[0] + lam[-1])
```
Each eigen-direction is multiplied by $1 - \eta\lambda_i$ per step, so stability needs
$\eta\lambda_{\max} < 2$, and the worst factor $\max(|1 - \eta\lambda_{\min}|, |1 - \eta\lambda_{\max}|)$ is
smallest when the two are equal, at $\eta = 2/(\lambda_{\min} + \lambda_{\max})$. `eigvalsh` is the right
routine for symmetric matrices: faster, and its eigenvalues are real and sorted. For $\begin{pmatrix}4 & 1 \\ 1 & 3\end{pmatrix}$
the largest entry is 4 but $\lambda_{\max} \approx 4.62$, which is why the diagonal alone is not enough.
:::
:::

:::exercise [medium] Backtracking line search
Write `backtracking_gd(f, grad, x0, steps, t0=1.0, alpha=0.3, beta=0.5)`. At every step compute
$\mathbf{g} = \nabla f(\mathbf{x})$, start with $t = t_0$, and while
$f(\mathbf{x} - t\mathbf{g}) > f(\mathbf{x}) - \alpha t \lVert\mathbf{g}\rVert^2$ set $t \leftarrow \beta t$;
then step $\mathbf{x} \leftarrow \mathbf{x} - t\mathbf{g}$. Return the final point and the list of $f$
values (the starting value first, then one per step).

```python starter
import numpy as np

def backtracking_gd(f, grad, x0, steps, t0=1.0, alpha=0.3, beta=0.5):
    # your code here
    pass
```

```python tests
import numpy as np
A = np.diag([1.0, 50.0])
x, hist = backtracking_gd(lambda p: 0.5 * p @ A @ p, lambda p: A @ p, [5.0, 5.0], 500)
assert len(hist) == 501, "start value plus one value per step"
assert all(b <= a for a, b in zip(hist, hist[1:])), "every accepted step must not increase f"
assert np.linalg.norm(x) < 1e-6, f"should reach the minimum at 0, got {x}"
rosen = lambda p: (1 - p[0]) ** 2 + 100 * (p[1] - p[0] ** 2) ** 2
rgrad = lambda p: np.array([-2 * (1 - p[0]) - 400 * p[0] * (p[1] - p[0] ** 2), 200 * (p[1] - p[0] ** 2)])
x, hist = backtracking_gd(rosen, rgrad, [-1.2, 1.0], 1000)
assert np.allclose(x, [1.0, 1.0], atol=1e-6), f"Rosenbrock minimum is (1, 1), got {x}"
```

:::hint
Inside the step loop, keep a `while` loop that halves `t`. Compute `f(x)` and `g @ g` once per step,
outside the inner loop. Append `f(x)` after each step.
:::

:::solution
```python
import numpy as np

def backtracking_gd(f, grad, x0, steps, t0=1.0, alpha=0.3, beta=0.5):
    x = np.array(x0, dtype=float)
    fx = f(x)
    hist = [fx]
    for _ in range(steps):
        g = grad(x)
        gg = g @ g
        t = t0
        while f(x - t * g) > fx - alpha * t * gg:     # Armijo: not enough decrease yet
            t *= beta
        x = x - t * g
        fx = f(x)
        hist.append(fx)
    return x, hist
```
The Armijo test accepts a step only if it achieves at least the fraction $\alpha$ of the decrease that the
linear approximation $f(\mathbf{x}) - t\lVert\mathbf{g}\rVert^2$ promises, so $f$ never goes up. Since
$\mathbf{g} \ne \mathbf{0}$ and the decrease is about $t\lVert\mathbf{g}\rVert^2 > \alpha t\lVert\mathbf{g}\rVert^2$
for small $t$, the inner loop always ends (at a zero gradient the test passes at once with no change).
The method adapts to the local curvature: it takes big steps on flat stretches and small ones where the
function bends sharply, which is why it handles the Rosenbrock valley without any tuning.
:::
:::

:::exercise [medium] Momentum
Write `momentum_gd(grad, x0, eta, beta, steps)` implementing the heavy-ball method of the lesson
($\mathbf{v} \leftarrow \beta\mathbf{v} + \nabla f(\mathbf{x})$, $\mathbf{x} \leftarrow \mathbf{x} - \eta\mathbf{v}$,
starting with $\mathbf{v} = \mathbf{0}$) and returning the final point.

```python starter
import numpy as np

def momentum_gd(grad, x0, eta, beta, steps):
    # your code here
    pass
```

```python tests
import numpy as np
A = np.diag([1.0, 100.0])
g = lambda p: A @ p
x = momentum_gd(g, [1.0, 1.0], 4 / 121, 81 / 121, 100)
assert np.linalg.norm(x) < 1e-6, f"tuned momentum converges in about 95 steps; got {x}"
plain = momentum_gd(g, [1.0, 1.0], 2 / 101, 0.0, 100)
assert np.linalg.norm(plain) > 0.1, "beta = 0 is plain gradient descent, which is still far away"
one = momentum_gd(g, [1.0, 1.0], 0.01, 0.9, 1)
assert np.allclose(one, [0.99, 0.0]), f"the first step equals a gradient step, got {one}"
two = momentum_gd(g, [1.0, 1.0], 0.01, 0.9, 2)
assert np.allclose(two, [0.99 - 0.01 * (0.9 * 1.0 + 0.99), 0.0 - 0.01 * (0.9 * 100.0 + 0.0)]), f"got {two}"
```

:::hint
Keep `v` as an array of zeros with the same shape as `x`. On the second step $\mathbf{v} = 0.9\,\mathbf{g}_1 + \mathbf{g}_2$,
so the momentum carries the first gradient forward even where the new gradient is zero.
:::

:::solution
```python
import numpy as np

def momentum_gd(grad, x0, eta, beta, steps):
    x = np.array(x0, dtype=float)
    v = np.zeros_like(x)
    for _ in range(steps):
        v = beta * v + grad(x)
        x = x - eta * v
    return x
```
The tuned values in the first test are $\eta = 4/(\sqrt{L} + \sqrt{\mu})^2 = 4/121$ and
$\beta = \left(\frac{\sqrt L - \sqrt\mu}{\sqrt L + \sqrt\mu}\right)^2 = 81/121$ for $L = 100$, $\mu = 1$.
The two-step test shows momentum at work: after the first step the steep coordinate sits exactly at 0,
where its gradient is 0, yet the velocity $0.9 \times 100$ carries it to $-0.9$. That overshoot is the
price of momentum; on a long narrow valley the gain along the floor is much larger.
:::
:::

:::exercise [hard] Adam
Write `adam(grad, x0, eta=0.001, b1=0.9, b2=0.999, eps=1e-8, steps=1000)` exactly as in the lesson,
with bias correction, returning the final point.

```python starter
import numpy as np

def adam(grad, x0, eta=0.001, b1=0.9, b2=0.999, eps=1e-8, steps=1000):
    # your code here
    pass
```

```python tests
import numpy as np
q = lambda p: np.array([2 * p[0], 20 * p[1]])
first = adam(q, [1.0, -2.0], eta=0.1, steps=1)
assert np.allclose(first, [0.9, -1.9]), f"the first step moves each coordinate by eta: got {first}"
x = adam(q, [1.0, -2.0], eta=0.1, steps=200)
assert np.allclose(x, [-7.21798648e-06, -5.69026734e-05], atol=1e-10), f"got {x}"
x_scaled = adam(lambda p: 1000 * q(p), [1.0, -2.0], eta=0.1, steps=200)
assert np.allclose(x, x_scaled, atol=1e-9), "Adam should not care about the scale of the gradient"
rg = lambda p: np.array([-2 * (1 - p[0]) - 400 * p[0] * (p[1] - p[0] ** 2), 200 * (p[1] - p[0] ** 2)])
r = adam(rg, [-1.2, 1.0], eta=0.02, steps=3000)
assert np.allclose(r, [1.0, 1.0], atol=2e-3), f"Rosenbrock: got {r}"
```

:::hint
Keep `m` and `s` as zero arrays. Count steps from `t = 1` so that the bias corrections
`1 - b1 ** t` and `1 - b2 ** t` are never zero. All operations are elementwise, including
`np.sqrt`.
:::

:::solution
```python
import numpy as np

def adam(grad, x0, eta=0.001, b1=0.9, b2=0.999, eps=1e-8, steps=1000):
    x = np.array(x0, dtype=float)
    m = np.zeros_like(x)              # moving average of gradients
    s = np.zeros_like(x)              # moving average of squared gradients
    for t in range(1, steps + 1):
        g = grad(x)
        m = b1 * m + (1 - b1) * g
        s = b2 * s + (1 - b2) * g * g
        m_hat = m / (1 - b1 ** t)     # bias corrections
        s_hat = s / (1 - b2 ** t)
        x = x - eta * m_hat / (np.sqrt(s_hat) + eps)
    return x
```
On the first step $\hat{\mathbf{m}} = \mathbf{g}$ and $\sqrt{\hat{\mathbf{s}}} = |\mathbf{g}|$, so each coordinate
moves by $\eta$ against its gradient's sign: from $(1, -2)$ to $(0.9, -1.9)$, even though the second
gradient is ten times larger. Scaling the gradient by 1000 scales $\hat{\mathbf{m}}$ by 1000 and
$\sqrt{\hat{\mathbf{s}}}$ by 1000, so the ratio and the whole trajectory are unchanged (up to $\epsilon$).
That per-parameter normalisation is what makes Adam robust when gradients have wildly different sizes.
:::
:::

:::exercise [hard] Mini-batch SGD for logistic regression
A logistic-regression model predicts $p_i = \sigma(\mathbf{x}_i^\top\mathbf{w})$ for labels $y_i \in \{0, 1\}$.
Its regularised loss is

$$
L(\mathbf{w}) = \frac1N \sum_{i=1}^{N}\Big(\ln\big(1 + e^{z_i}\big) - y_i z_i\Big) + \frac{\lambda}{2}\lVert\mathbf{w}\rVert^2, \qquad z_i = \mathbf{x}_i^\top\mathbf{w},
$$

with gradient $\frac1N X^\top(\mathbf{p} - \mathbf{y}) + \lambda\mathbf{w}$ (on a batch, average over the batch
instead). Write `sgd_logistic(X, y, lam, eta, epochs, batch_size, seed)` that starts at $\mathbf{w} = \mathbf{0}$,
creates `rng = np.random.default_rng(seed)`, and in each epoch $e = 0, 1, \dots$ shuffles the indices with
`rng.permutation(N)`, walks through them `batch_size` at a time, and steps with learning rate
$\eta/(1 + e)$. Return $\mathbf{w}$.

```python starter
import numpy as np

def sgd_logistic(X, y, lam, eta, epochs, batch_size, seed):
    # your code here
    pass
```

```python tests
import numpy as np
from scipy.optimize import minimize
r = np.random.default_rng(0)
N = 400
X = np.column_stack([np.ones(N), r.normal(size=(N, 2))])
y = (r.random(N) < 1 / (1 + np.exp(-(X @ np.array([0.5, 2.0, -1.0]))))).astype(float)
lam = 0.01
def loss(w):
    z = X @ w
    return np.mean(np.logaddexp(0, z) - y * z) + lam / 2 * w @ w
def grad(w):
    return X.T @ (1 / (1 + np.exp(-(X @ w))) - y) / N + lam * w
best = minimize(loss, np.zeros(3), jac=grad, method="BFGS", tol=1e-12).fun
for seed in (0, 1):
    w = sgd_logistic(X, y, lam, 1.0, 30, 16, seed)
    assert w.shape == (3,), "one weight per column of X"
    assert loss(w) - best < 1e-4, f"seed {seed}: loss gap {loss(w) - best:.2e} is too large"
wa = sgd_logistic(X, y, lam, 1.0, 5, N, 0)
wb = sgd_logistic(X, y, lam, 1.0, 5, N, 7)
assert np.allclose(wa, wb), "with one batch of all N examples the seed must not matter"
```

:::hint
Write a small helper `batch_grad(w, Xb, yb)` returning `Xb.T @ (p - yb) / len(yb) + lam * w` with
`p = 1 / (1 + np.exp(-(Xb @ w)))`. The last batch of an epoch may be smaller than `batch_size`, so divide by
`len(yb)`, not by `batch_size`.
:::

:::solution
```python
import numpy as np

def sgd_logistic(X, y, lam, eta, epochs, batch_size, seed):
    rng = np.random.default_rng(seed)
    N = len(y)
    w = np.zeros(X.shape[1])
    for e in range(epochs):
        step = eta / (1 + e)                    # decaying learning rate
        perm = rng.permutation(N)               # shuffle every epoch
        for start in range(0, N, batch_size):
            idx = perm[start:start + batch_size]
            Xb, yb = X[idx], y[idx]
            p = 1 / (1 + np.exp(-(Xb @ w)))
            g = Xb.T @ (p - yb) / len(yb) + lam * w
            w = w - step * g
    return w
```
Each batch gradient is an unbiased estimate of the full gradient, and the schedule $\eta/(1 + e)$
satisfies the Robbins-Monro conditions, so the noise dies away and $\mathbf{w}$ settles at the minimiser:
the loss gap after 30 epochs is below $10^{-6}$. The small $\lambda$ makes the minimiser unique even if the
classes could be separated perfectly (without it, $\lVert\mathbf{w}\rVert$ could grow forever). With a single
batch containing every example, the order of the shuffle no longer matters and SGD becomes ordinary
gradient descent, which the last test checks.
:::
:::

:::summary
- **Gradient descent** steps $\mathbf{x} \leftarrow \mathbf{x} - \eta\nabla f(\mathbf{x})$; for an $L$-smooth function every step with $\eta < 2/L$ decreases $f$.
- On a quadratic each eigen-direction shrinks by $1 - \eta\lambda_i$: it converges iff $\eta < 2/\lambda_{\max}$, the best fixed step is $2/(\lambda_{\min} + \lambda_{\max})$, and the speed depends on the **condition number** $\kappa$, needing about $\kappa$ steps per factor $e$.
- **Backtracking line search** with the Armijo condition chooses a safe step automatically at each iteration.
- **SGD** uses unbiased mini-batch gradients that are far cheaper; with a constant step it jitters near the minimum, so a decaying **learning-rate schedule** is needed for exact convergence.
- **Momentum** averages gradients to damp zigzags; tuned, it needs about $\sqrt\kappa$ steps instead of $\kappa$. **Nesterov** evaluates the gradient at a look-ahead point.
- **Adam** combines momentum with per-parameter scaling by the root mean square of recent gradients, plus bias correction; its first step moves each parameter by about $\eta$ and it ignores the overall gradient scale.
:::
