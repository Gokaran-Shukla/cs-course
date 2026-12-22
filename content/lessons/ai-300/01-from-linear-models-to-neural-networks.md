---
title: "From linear models to neural networks"
minutes: 80
objectives:
  - "Explain why linear models fail on problems like XOR and how hidden layers with nonlinear activations fix this"
  - "Write the forward pass of a multilayer perceptron in matrix form and count its parameters"
  - "Choose an output layer and loss (linear + squared error, sigmoid + log loss, softmax + cross-entropy) and compute them stably"
  - "Describe what ReLU networks can represent, including the role of width and depth"
  - "Train a small network with finite-difference gradients and explain why that does not scale"
---

Here is a data set that defeats everything linear you met in ai-201. Points in the square $[-1, 1]^2$ are labelled 1 when
$x_1$ and $x_2$ have the same sign and 0 otherwise: the **XOR** pattern. No straight line separates the two classes, so
logistic regression is stuck at a coin flip. In ai-201 you would rescue it by hand, adding the feature $x_1x_2$. But for a
photograph with a million pixels, nobody knows which products, edges or textures to add. The idea of this module is to let
the model *learn its own features*. A **neural network** is just logistic regression applied to features that are themselves
computed by learnable functions, stacked a few layers deep. This lesson builds that model from what you already know; the
next one shows how to train it efficiently.

## A neuron is logistic regression

Run the two fits below. The first uses the raw features; the second adds one hand-made feature.

```python run
import numpy as np

rng = np.random.default_rng(0)
n = 400
X = rng.uniform(-1, 1, size=(n, 2))
y = (X[:, 0] * X[:, 1] > 0).astype(float)          # XOR: 1 when the signs agree

def fit_logistic(F, y, steps=3000, eta=0.5):
    F1 = np.column_stack([np.ones(len(F)), F])     # bias column, as in ai-201
    w = np.zeros(F1.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-F1 @ w))
        w -= eta * F1.T @ (p - y) / len(y)
    return np.mean(((F1 @ w) > 0) == y)

print("features x1, x2           : accuracy", fit_logistic(X, y))
print("features x1, x2, x1 * x2  : accuracy", fit_logistic(np.column_stack([X, X[:, 0] * X[:, 1]]), y))
```

With the right feature the problem becomes linearly separable and the accuracy jumps from about one half to nearly 1.
The lesson is that the hard part of the problem was the **representation**, not the classifier.

Neural-network language renames the pieces of logistic regression. A **neuron** (or **unit**) computes a weighted sum of
its inputs plus a **bias**, $z = \mathbf{w}^\top\mathbf{x} + b$, called its **pre-activation**, and passes it through a fixed
function $\phi$, its **activation function**, to give the **activation** $a = \phi(z)$. Logistic regression is one neuron
with $\phi = \sigma$, the sigmoid. (We now keep the bias $b$ separate from $\mathbf{w}$ instead of using a ones column, because
that is how network code is written.)

A **layer** is many neurons reading the same inputs. Stack their weight vectors as the columns of a matrix
$W \in \mathbb{R}^{d \times h}$ and the biases in $\mathbf{b} \in \mathbb{R}^{h}$, and the whole layer is
$\mathbf{a} = \phi(W^\top\mathbf{x} + \mathbf{b})$, with $\phi$ applied element by element. The $h$ numbers in $\mathbf{a}$
are new features of the input. If we feed them to logistic regression, the features themselves can be fitted by the same
gradient descent that fits the final weights. That is the whole idea.

## Stacking layers needs a nonlinearity

Why not stack linear layers, $\mathbf{x} \mapsto W_2^\top(W_1^\top\mathbf{x} + \mathbf{b}_1) + \mathbf{b}_2$? Because a
composition of affine maps is affine:

$$
W_2^\top(W_1^\top\mathbf{x} + \mathbf{b}_1) + \mathbf{b}_2 = (W_1W_2)^\top\mathbf{x} + (W_2^\top\mathbf{b}_1 + \mathbf{b}_2).
$$

A hundred linear layers are exactly as expressive as one. The activation function between layers is what lets depth buy
anything.

```python run
import numpy as np

rng = np.random.default_rng(1)
W1, b1 = rng.normal(size=(2, 5)), rng.normal(size=5)
W2, b2 = rng.normal(size=(5, 3)), rng.normal(size=3)
X = rng.normal(size=(4, 2))                       # four examples, one per row

two_layers = (X @ W1 + b1) @ W2 + b2
W, b = W1 @ W2, b1 @ W2 + b2                      # the single equivalent layer
print("two linear layers == one linear layer:", np.allclose(two_layers, X @ W + b))

relu = lambda z: np.maximum(z, 0)
with_relu = relu(X @ W1 + b1) @ W2 + b2
print("with a ReLU in between, still equal?  ", np.allclose(with_relu, X @ W + b))
```

Notice the **row convention** in the code: a batch of $n$ examples is a matrix $X \in \mathbb{R}^{n \times d}$, one example
per row, and a layer computes $XW + \mathbf{b}$, with $\mathbf{b}$ broadcast over the rows. That is the convention of NumPy
and PyTorch, and we use it from now on.

The common activation functions:

| Name | $\phi(z)$ | $\phi'(z)$ | Range | Notes |
|---|---|---|---|---|
| **sigmoid** | $1/(1 + e^{-z})$ | $\sigma(z)(1 - \sigma(z))$ | $(0, 1)$ | derivative at most $\tfrac14$; saturates |
| **tanh** | $\tanh z$ | $1 - \tanh^2 z$ | $(-1, 1)$ | zero-centred sigmoid: $\tanh z = 2\sigma(2z) - 1$ |
| **ReLU** | $\max(0, z)$ | $1$ if $z > 0$, else $0$ | $[0, \infty)$ | the default in hidden layers since about 2011 |
| **leaky ReLU** | $\max(\alpha z, z)$, small $\alpha$ | $1$ or $\alpha$ | $\mathbb{R}$ | never has exactly zero slope |
| **GELU** | $z\,\Phi(z)$, $\Phi$ the normal CDF | smooth | $\approx[-0.17, \infty)$ | used in transformers (lesson 6) |

A function **saturates** where it is flat: for large $|z|$ the sigmoid and tanh have derivatives near zero, so gradients
flowing back through them shrink. ReLU does not saturate for positive inputs, is trivially cheap, and became the default
hidden-layer activation once networks got deep. Its weakness is the flat half: a unit whose pre-activation is negative for
every input gets zero gradient and never recovers, a **dead ReLU**.

```python run
import numpy as np

z = np.array([-4.0, -1.0, 0.0, 1.0, 4.0])
sig = 1 / (1 + np.exp(-z))
print("z          :", z)
print("sigmoid    :", sig.round(3), "  slope:", (sig * (1 - sig)).round(3))
print("tanh       :", np.tanh(z).round(3), "  slope:", (1 - np.tanh(z) ** 2).round(3))
print("ReLU       :", np.maximum(z, 0), "  slope:", (z > 0).astype(float))
print("leaky ReLU :", np.where(z > 0, z, 0.01 * z))
```

## The multilayer perceptron

A **multilayer perceptron** (**MLP**, also called a **fully connected** or **feed-forward** network) with $L$ layers maps a
batch $X$ to outputs by alternating affine maps and activations:

$$
H_0 = X,\qquad Z_\ell = H_{\ell-1}W_\ell + \mathbf{b}_\ell,\qquad H_\ell = \phi(Z_\ell)\quad(\ell = 1, \dots, L-1),\qquad \hat Y = Z_L = H_{L-1}W_L + \mathbf{b}_L .
$$

The $H_\ell$ are the **hidden layers** (their values are not given in the data), and their sizes are the **widths**. The last
layer has no activation (or a special one, see below), and its outputs are often called **logits**. Shapes are the first
thing to check in any network: if layer $\ell$ has width $h_\ell$ then $W_\ell \in \mathbb{R}^{h_{\ell-1} \times h_\ell}$,
$\mathbf{b}_\ell \in \mathbb{R}^{h_\ell}$ and $H_\ell \in \mathbb{R}^{n \times h_\ell}$. The number of **parameters** is
$\sum_\ell (h_{\ell-1}h_\ell + h_\ell)$.

```text
 input        hidden 1        hidden 2       output
 x (d=2)  ->  h1 (4 units) -> h2 (4 units) -> logits (3)
          W1: 2x4, b1: 4   W2: 4x4, b2: 4   W3: 4x3, b3: 3     parameters: 12+4 + 16+4 + 12+3 = 51
```

:::example XOR by hand
**Problem.** Find weights for a network with two ReLU hidden units and one linear output that computes XOR exactly on the
inputs $(0,0), (0,1), (1,0), (1,1)$, giving $0, 1, 1, 0$.

**Plan.** XOR is "at least one" minus "both". The sum $s = x_1 + x_2$ is $0$, $1$ or $2$. A ReLU of $s$ counts how many
inputs are on; a ReLU of $s - 1$ is 1 only when both are. Combine them.

**Solution.**

1. Hidden unit 1: $h_1 = \operatorname{relu}(x_1 + x_2)$, giving $0, 1, 1, 2$.
2. Hidden unit 2: $h_2 = \operatorname{relu}(x_1 + x_2 - 1)$, giving $0, 0, 0, 1$.
3. Output: $\hat y = h_1 - 2h_2$, giving $0, 1, 1, 0$.

So $W_1 = \begin{pmatrix}1 & 1\\ 1 & 1\end{pmatrix}$, $\mathbf{b}_1 = (0, -1)$, $W_2 = \begin{pmatrix}1\\ -2\end{pmatrix}$, $b_2 = 0$.

```python run
import numpy as np

X = np.array([[0, 0], [0, 1], [1, 0], [1, 1]], dtype=float)
W1 = np.array([[1, 1], [1, 1]], dtype=float); b1 = np.array([0, -1], dtype=float)
W2 = np.array([[1], [-2]], dtype=float);       b2 = np.array([0.0])

H = np.maximum(X @ W1 + b1, 0)
print("hidden features:\n", H)
print("outputs:", (H @ W2 + b2).ravel())
```

**Check.** The outputs are exactly `[0, 1, 1, 0]`. Look at the hidden features: in the $(h_1, h_2)$ plane the four points
are $(0,0)$, $(1,0)$, $(1,0)$, $(2,1)$, and the line $h_1 - 2h_2 = \tfrac12$ separates the classes. The hidden layer has made
the problem linearly separable, which is precisely what the hand-made $x_1x_2$ did in the first section, except that here
the feature is a set of weights that gradient descent could find.
:::

## What can a network represent?

A ReLU is piecewise linear, sums and compositions of piecewise linear functions are piecewise linear, so **every ReLU network
computes a continuous piecewise linear function**. In one dimension a hidden unit $\operatorname{relu}(w x + b)$ is a hinge
at $x = -b/w$, and a weighted sum of $m$ hinges can put a kink in each of $m$ places. That is enough to draw any
piecewise linear curve, and piecewise linear curves approximate any continuous function on an interval as closely as you
like.

This is a special case of the **universal approximation theorem** (Cybenko 1989 for sigmoids; Hornik 1991; Leshno and
colleagues 1993 for any non-polynomial activation): a network with *one* hidden layer and enough units can approximate any
continuous function on a bounded set to any accuracy. The theorem is reassuring but says nothing about how many units are
needed, or whether gradient descent will find the weights.

:::example Approximating a sine with hinges
**Problem.** Build a one-hidden-layer ReLU network that interpolates $f(x) = \sin x$ at $m + 1$ equally spaced knots on
$[0, 2\pi]$, and measure how the maximum error falls as $m$ grows.

**Plan.** Between knots $x_{k}$ and $x_{k+1}$ the interpolant has slope $s_k$. Start with $f(x_0)$, add a hinge
$\operatorname{relu}(x - x_0)$ with weight $s_0$, and at each later knot $x_k$ add $\operatorname{relu}(x - x_k)$ with weight
$s_k - s_{k-1}$, which changes the slope from $s_{k-1}$ to $s_k$ there.

**Solution.**

```python run
import numpy as np

def relu_interpolant(knots, values):
    slopes = np.diff(values) / np.diff(knots)
    W1 = np.ones((1, len(slopes)))                 # every hidden unit computes x - knot
    b1 = -knots[:-1]
    W2 = np.r_[slopes[0], np.diff(slopes)][:, None]
    b2 = np.array([values[0]])
    return W1, b1, W2, b2

xs = np.linspace(0, 2 * np.pi, 2001)[:, None]
for m in [4, 8, 16, 32, 64]:
    knots = np.linspace(0, 2 * np.pi, m + 1)
    W1, b1, W2, b2 = relu_interpolant(knots, np.sin(knots))
    approx = np.maximum(xs @ W1 + b1, 0) @ W2 + b2
    err = np.max(np.abs(approx - np.sin(xs)))
    print(f"{m:3d} hidden units: max error {err:.5f}   theory h^2/8 = {(2 * np.pi / m) ** 2 / 8:.5f}")
```

1. Each hidden unit is $\operatorname{relu}(x - x_k)$, so $W_1$ is all ones and $\mathbf{b}_1$ holds minus the knots.
2. The output weights are the slope changes, so $W_2 = (s_0, s_1 - s_0, \dots)$, and $b_2 = f(x_0)$.

**Check.** Doubling the units divides the error by about 4, matching the classical bound $\frac{h^2}{8}\max|f''|$ for linear
interpolation with spacing $h$ (here $\max|f''| = 1$). Good, but notice the price: the number of units grows like
$1/\sqrt{\text{error}}$ in one dimension, and for a function of $d$ inputs a grid of knots needs about
$(1/\sqrt{\text{error}})^d$ of them. One wide layer is universal and hopelessly inefficient.
:::

**Depth** changes the arithmetic. The tent map $t(x) = 2\operatorname{relu}(x) - 4\operatorname{relu}(x - \tfrac12)$ on
$[0, 1]$ goes up and down once using two units. Composing it $k$ times, $t(t(\cdots t(x)))$, gives a sawtooth with $2^{k}$
linear pieces from only $2k$ units in $k$ layers, while one hidden layer needs a unit per kink, about $2^k$ units. Telgarsky
(2016) turned this into a theorem: some functions computed by deep narrow networks need exponentially many units in a shallow
one. Real data are not sawtooths, but images, speech and text do have compositional structure (edges make textures make
parts make objects), and deep networks reuse intermediate features in the same way. You will build the sawtooth in an exercise.

## Output layers and losses

The last layer and the loss are chosen together, and each pair is a maximum-likelihood fit from ai-201:

| Task | Output layer | Loss | Gradient of the loss w.r.t. the logits (per example) |
|---|---|---|---|
| regression | linear, $\hat y = z$ | squared error $\tfrac12(z - y)^2$ | $z - y$ |
| binary classification | sigmoid, $p = \sigma(z)$ | log loss $\log(1 + e^{z}) - yz$ | $\sigma(z) - y$ |
| $K$ classes | softmax, $p_k = e^{z_k}/\sum_j e^{z_j}$ | cross-entropy $-\log p_y$ | $\mathbf{p} - \mathbf{e}_y$ |

The last column is the same beautiful "prediction minus truth" in every row, which is why these pairings are used (we will
derive the softmax one in the next lesson). For $K$ classes the **cross-entropy** of one example with logits $\mathbf{z}$ and
label $y$ is

$$
\ell(\mathbf{z}, y) = -\log\frac{e^{z_y}}{\sum_j e^{z_j}} = \log\sum_j e^{z_j} - z_y = \operatorname{logsumexp}(\mathbf{z}) - z_y .
$$

Compute it in that last form, never as `np.log(softmax(z))`: the **log-sum-exp** is evaluated stably as
$m + \log\sum_j e^{z_j - m}$ with $m = \max_j z_j$, so nothing overflows and nothing is taken the log of zero.

A useful sanity number: a freshly initialised classifier with small weights outputs nearly equal logits, so its loss should be
about $\log K$ (2.30 for ten classes). If your untrained network starts far above that, something is wrong before training
even begins.

```python run
import numpy as np

def cross_entropy(Z, y):
    m = Z.max(axis=1, keepdims=True)
    lse = m[:, 0] + np.log(np.exp(Z - m).sum(axis=1))
    return np.mean(lse - Z[np.arange(len(y)), y])

rng = np.random.default_rng(0)
Z_small = 0.01 * rng.normal(size=(1000, 10))     # an untrained network's logits
y = rng.integers(0, 10, size=1000)
print("loss at initialisation:", round(cross_entropy(Z_small, y), 4), "  log(10) =", round(np.log(10), 4))

Z_big = np.array([[1000.0, 0.0, -1000.0]])
print("huge logits, no overflow:", cross_entropy(Z_big, np.array([0])), cross_entropy(Z_big, np.array([2])))
```

## Learning the weights: a first, slow attempt

The parameters $\boldsymbol\theta$ (all the $W_\ell$ and $\mathbf{b}_\ell$ flattened into one vector) are fitted by gradient
descent on the average loss, exactly as in ai-201. Two things are new. First, the loss is no longer **convex**: swapping two
hidden units gives the same function, so there are many equivalent minima, and there can be saddle points and poor local
minima too. Gradient descent finds *a* good solution, not *the* solution, and where it ends depends on the starting point.
Second, we need the gradient of a complicated nested function.

The most direct way to get a gradient needs no calculus at all. The **central finite difference**

$$
\frac{\partial L}{\partial\theta_i} \approx \frac{L(\boldsymbol\theta + \varepsilon\mathbf{e}_i) - L(\boldsymbol\theta - \varepsilon\mathbf{e}_i)}{2\varepsilon}
$$

has error of order $\varepsilon^2$ (the $\varepsilon$ terms of the two Taylor expansions cancel). With $\varepsilon = 10^{-5}$
it is accurate to about seven or eight digits. Let us train a network with 8 tanh hidden units on a "disc" problem (label 1
inside a circle) with nothing else:

```python run
import numpy as np

rng = np.random.default_rng(2)
n, H = 200, 8
X = rng.uniform(-1, 1, size=(n, 2))
y = (np.sum(X ** 2, axis=1) < 0.5).astype(float)     # inside the circle of radius ~0.71

def unpack(theta):
    W1 = theta[:2 * H].reshape(2, H); b1 = theta[2 * H:3 * H]
    W2 = theta[3 * H:4 * H];          b2 = theta[4 * H]
    return W1, b1, W2, b2

def logits(theta, X):
    W1, b1, W2, b2 = unpack(theta)
    return np.tanh(X @ W1 + b1) @ W2 + b2

def loss(theta):
    z = logits(theta, X)
    return np.mean(np.logaddexp(0, z) - y * z)

def numerical_grad(f, theta, eps=1e-5):
    g = np.zeros_like(theta)
    for i in range(len(theta)):
        e = np.zeros_like(theta); e[i] = eps
        g[i] = (f(theta + e) - f(theta - e)) / (2 * eps)
    return g

theta = rng.normal(0, 1.0, size=4 * H + 1)            # random start: see the warning below
for step in range(301):
    if step % 75 == 0:
        acc = np.mean((logits(theta, X) > 0) == y)
        print(f"step {step:3d}  loss {loss(theta):.4f}  accuracy {acc:.3f}")
    theta -= 2.0 * numerical_grad(loss, theta)
print("parameters:", theta.size, "  loss evaluations used:", 301 * 2 * theta.size)
```

It works: the eight tanh units bend a boundary around the disc that no linear model could draw. But count the cost. Each step
needed $2P$ evaluations of the loss, where $P = 33$ is the number of parameters. A modest image classifier has $P = 10^{6}$ and a
language model $10^{10}$ or more: two million forward passes per step is absurd. The next lesson shows that the exact gradient
costs about as much as *two or three* forward passes, whatever $P$ is. Finite differences stay with us anyway, as the referee
that checks the fast method.

:::warning Common mistakes
1. **Forgetting the activation.** A network of linear layers is a linear model in disguise. If a deep model does no better
   than logistic regression, check that a nonlinearity sits between every pair of layers (and *not* after the output layer).
2. **Initialising all weights to zero (or all equal).** Every hidden unit then computes the same function, receives the same
   gradient and stays identical forever: a layer of width 100 behaves like width 1. Random initialisation **breaks the
   symmetry**; lesson 3 shows how to choose its scale.
3. **Mixing up shapes.** With examples in rows, a layer is `X @ W + b` with `W` of shape `(inputs, outputs)`. A transposed
   `W` often still "works" when the two widths happen to be equal and silently computes nonsense. Print shapes.
4. **Taking the log of a softmax.** `np.log(softmax(z))` gives `-inf` when a probability underflows to 0, and NaN gradients
   follow. Use log-sum-exp minus the correct logit.
5. **Putting a sigmoid on a regression output**, or a softmax followed by squared error. Pair the output with its matching loss
   from the table; mismatched pairs train slowly because they saturate.
:::

:::quiz Quick check
- q: "A network has three layers $\\mathbf{x} \\mapsto W_3^\\top(W_2^\\top(W_1^\\top\\mathbf{x} + \\mathbf{b}_1) + \\mathbf{b}_2) + \\mathbf{b}_3$ and no activation functions. What can it represent?"
  options: ["Exactly the affine functions, like a single linear layer", "Any polynomial of degree 3", "Any continuous function, given enough width", "Only functions through the origin"]
  answer: A
  solution: |
    1. Each layer is affine, and a composition of affine maps is affine: the product $W_1W_2W_3$ and a combined bias give one equivalent layer.
    2. So the network represents exactly the affine functions: **A**.
    3. B would need products of inputs, which affine maps never create. C is the universal approximation property, which needs a nonlinear activation. D is wrong because the biases allow an offset.
- q: "How many parameters (weights and biases) does an MLP with layer sizes 3, 4, 2 have?"
  options: ["26", "20", "24", "14"]
  answer: A
  solution: |
    1. Layer 1: a $3 \times 4$ weight matrix (12) and 4 biases: 16.
    2. Layer 2: a $4 \times 2$ weight matrix (8) and 2 biases: 10.
    3. Total $16 + 10 = 26$: **A**.
    4. B forgets the biases ($12 + 8$); C and D are miscounts that drop one layer's biases or weights.
- q: "Which statements about ReLU networks are true? Select all that apply."
  type: multi
  options: ["They compute continuous piecewise linear functions", "One hidden layer with enough units can approximate any continuous function on an interval", "Composing layers can create exponentially many linear pieces from linearly many units", "Initialising all weights to zero is fine because the gradient will differ between units"]
  answer: [A, B, C]
  solution: |
    1. A: ReLU is piecewise linear and so are sums and compositions of such functions. True.
    2. B: hinges at enough knots draw any piecewise linear interpolant, which approximates any continuous function on an interval (universal approximation). True.
    3. C: the composed tent map has $2^k$ pieces from $2k$ units. True.
    4. D is false: identical units get identical gradients, so they stay identical. Random initialisation is needed to break the symmetry.
- q: "You build a 10-class classifier and, before any training, the average cross-entropy on a batch is 47.3. What is the most likely explanation?"
  options: ["The initial weights are far too large, giving huge, confident logits", "That is the normal value at initialisation", "The learning rate is too small", "The data set is too small"]
  answer: A
  solution: |
    1. With small random weights the logits are nearly equal, the softmax is nearly uniform, and the loss is about $\log 10 \approx 2.30$.
    2. A loss of 47 means the network is confidently wrong about many examples, which happens when the initial weights (and so the logits) are huge: **A**.
    3. B is wrong because the expected value is 2.30. C and D cannot matter before any training step.
:::

## Exercises

:::exercise [easy] ReLU and leaky ReLU
Write `relu(z)` and `leaky_relu(z, alpha=0.01)` that work element by element on NumPy arrays of any shape, and their
derivatives `relu_grad(z)` and `leaky_relu_grad(z, alpha=0.01)`. Use the convention that the derivative at exactly $0$ is the
left one ($0$ for ReLU, `alpha` for leaky ReLU).

```python starter
import numpy as np

def relu(z):
    pass

def relu_grad(z):
    pass

def leaky_relu(z, alpha=0.01):
    pass

def leaky_relu_grad(z, alpha=0.01):
    pass
```

```python tests
import numpy as np
z = np.array([[-2.0, 0.0], [0.5, 3.0]])
assert np.array_equal(relu(z), [[0, 0], [0.5, 3]]), "relu clips negatives to 0"
assert np.array_equal(relu_grad(z), [[0, 0], [1, 1]]), "relu slope is 1 for z > 0 and 0 otherwise"
assert np.allclose(leaky_relu(z), [[-0.02, 0], [0.5, 3]]), "leaky relu keeps alpha * z for negatives"
assert np.allclose(leaky_relu_grad(z, 0.1), [[0.1, 0.1], [1, 1]]), "leaky slope is alpha for z <= 0"
assert relu(z).shape == z.shape, "shape must be preserved"
```

:::solution
```python
import numpy as np

def relu(z):
    return np.maximum(z, 0)

def relu_grad(z):
    return (z > 0).astype(float)

def leaky_relu(z, alpha=0.01):
    return np.where(z > 0, z, alpha * z)

def leaky_relu_grad(z, alpha=0.01):
    return np.where(z > 0, 1.0, alpha)
```
`np.maximum` and `np.where` act element by element and keep the shape. The derivative is a **mask**: 1 where the unit is
active. At exactly $z = 0$ ReLU is not differentiable; any value in $[0, 1]$ is a valid subgradient, and libraries pick 0.
:::
:::

:::exercise [easy] Counting parameters
Write `param_count(sizes)` that returns the number of weights and biases in an MLP whose layer sizes are `sizes`, for example
`[784, 128, 64, 10]` (input width first, output width last).

```python starter
def param_count(sizes):
    pass
```

```python tests
assert param_count([3, 4, 2]) == 26
assert param_count([784, 128, 64, 10]) == 784*128 + 128 + 128*64 + 64 + 64*10 + 10
assert param_count([5, 1]) == 6, "a single neuron with 5 inputs has 5 weights and a bias"
assert param_count([10]) == 0, "no layers, no parameters"
```

:::solution
```python
def param_count(sizes):
    return sum(a * b + b for a, b in zip(sizes[:-1], sizes[1:]))
```
Each consecutive pair `(a, b)` is one layer with an `a x b` weight matrix and `b` biases. For the MNIST-sized network this is
109,386 parameters, almost all in the first layer: wide inputs are expensive, which is one motivation for the convolutions of
lesson 4.
:::
:::

:::exercise [medium] The forward pass
Write `mlp_forward(X, params, act)` where `params` is a list of `(W, b)` pairs and `act` an activation function. Apply `act`
after every layer except the last, and return the logits. `X` holds one example per row.

```python starter
import numpy as np

def mlp_forward(X, params, act):
    pass
```

```python tests
import numpy as np
X = np.array([[0, 0], [0, 1], [1, 0], [1, 1]], dtype=float)
params = [(np.ones((2, 2)), np.array([0.0, -1.0])), (np.array([[1.0], [-2.0]]), np.array([0.0]))]
out = mlp_forward(X, params, lambda z: np.maximum(z, 0))
assert out.shape == (4, 1), "output should have one row per example"
assert np.allclose(out.ravel(), [0, 1, 1, 0]), "the XOR network from the lesson"
rng = np.random.default_rng(0)
ps = [(rng.normal(size=(3, 5)), rng.normal(size=5)), (rng.normal(size=(5, 4)), rng.normal(size=4)), (rng.normal(size=(4, 2)), rng.normal(size=2))]
Xr = rng.normal(size=(7, 3))
expected = np.tanh(np.tanh(Xr @ ps[0][0] + ps[0][1]) @ ps[1][0] + ps[1][1]) @ ps[2][0] + ps[2][1]
assert np.allclose(mlp_forward(Xr, ps, np.tanh), expected), "no activation after the last layer"
assert np.allclose(mlp_forward(Xr, ps[:1], np.tanh), Xr @ ps[0][0] + ps[0][1]), "one layer = affine map"
```

:::hint
Loop over `params` with `enumerate`; apply `act` only when the index is not the last one.
:::

:::solution
```python
import numpy as np

def mlp_forward(X, params, act):
    H = X
    for i, (W, b) in enumerate(params):
        H = H @ W + b
        if i < len(params) - 1:
            H = act(H)
    return H
```
Each layer is `H @ W + b`, the bias broadcasting over rows. The last layer is left linear because its outputs are logits that
the loss (or a sigmoid or softmax inside it) interprets.
:::
:::

:::exercise [medium] Stable softmax and cross-entropy
Write `softmax(Z)` (row by row) and `cross_entropy(Z, y)`, the mean of $\operatorname{logsumexp}(\mathbf{z}_i) - z_{i, y_i}$
over rows, both stable for logits as large as $\pm 10^4$.

```python starter
import numpy as np

def softmax(Z):
    pass

def cross_entropy(Z, y):
    pass
```

```python tests
import numpy as np
Z = np.array([[1.0, 2.0, 3.0], [1e4, 0.0, -1e4]])
P = softmax(Z)
assert np.allclose(P.sum(axis=1), 1), "rows sum to 1"
assert np.all(np.isfinite(P)), "no overflow"
assert np.allclose(P[0], np.exp([1, 2, 3]) / np.exp([1, 2, 3]).sum())
assert abs(cross_entropy(Z, np.array([2, 0])) - (np.log(np.exp([1, 2, 3]).sum()) - 3) / 2) < 1e-9
assert np.isclose(cross_entropy(np.array([[1e4, 0.0]]), np.array([1])), 1e4), "a confident wrong answer costs ~1e4"
assert np.isclose(cross_entropy(np.zeros((5, 7)), np.arange(5)), np.log(7)), "uniform logits give log K"
```

:::hint
Subtract the row maximum (`Z.max(axis=1, keepdims=True)`) before `np.exp`. Shifting all logits of a row by a constant
changes neither the softmax nor the cross-entropy.
:::

:::solution
```python
import numpy as np

def softmax(Z):
    E = np.exp(Z - Z.max(axis=1, keepdims=True))
    return E / E.sum(axis=1, keepdims=True)

def cross_entropy(Z, y):
    m = Z.max(axis=1, keepdims=True)
    lse = m[:, 0] + np.log(np.exp(Z - m).sum(axis=1))
    return np.mean(lse - Z[np.arange(len(y)), y])
```
After the shift the largest exponent is $e^0 = 1$, so nothing overflows and the sum inside the log is at least 1, so the log
never sees 0. `Z[np.arange(n), y]` picks the correct-class logit of every row in one step (fancy indexing).
:::
:::

:::exercise [hard] Depth makes sawtooths
Using only `np.maximum(., 0)`, additions and multiplications by constants, write `tent(x)` computing
$t(x) = 2\operatorname{relu}(x) - 4\operatorname{relu}(x - \tfrac12)$ (a 2-unit layer), `sawtooth(x, k)` that applies `tent`
$k$ times, and `count_pieces(f_values, x)` that counts the linear pieces of a sampled piecewise linear function by counting
where the slope changes. On $[0, 1]$, `sawtooth(., k)` should have $2^k$ pieces.

```python starter
import numpy as np

def tent(x):
    pass

def sawtooth(x, k):
    pass

def count_pieces(f_values, x):
    pass
```

```python tests
import numpy as np
x = np.linspace(0, 1, 2 ** 12 + 1)          # grid that contains every kink exactly
assert np.allclose(tent(np.array([0, 0.25, 0.5, 0.75, 1])), [0, 0.5, 1, 0.5, 0]), "tent goes up then down"
for k in range(1, 7):
    f = sawtooth(x, k)
    assert f.min() >= -1e-12 and f.max() <= 1 + 1e-12, "values stay in [0, 1]"
    assert count_pieces(f, x) == 2 ** k, f"k = {k}: expected {2**k} pieces, got {count_pieces(f, x)}"
assert count_pieces(2 * x + 1, x) == 1, "a straight line is one piece"
```

:::hint
`count_pieces`: compute slopes `np.diff(f) / np.diff(x)`, then count how many times consecutive slopes differ by more than a
small tolerance (say `1e-6`); the number of pieces is that count plus one.
:::

:::solution
```python
import numpy as np

def tent(x):
    return 2 * np.maximum(x, 0) - 4 * np.maximum(x - 0.5, 0)

def sawtooth(x, k):
    for _ in range(k):
        x = tent(x)
    return x

def count_pieces(f_values, x):
    slopes = np.diff(f_values) / np.diff(x)
    changes = np.abs(np.diff(slopes)) > 1e-6
    return int(changes.sum()) + 1
```
On $[0, 1]$ the tent maps both halves onto the whole of $[0, 1]$, once going up and once going down. Composing therefore
doubles the number of pieces at every layer: $k$ layers of 2 units give $2^k$ pieces. A single hidden layer would need one unit
per kink, $2^k - 1$ units, to draw the same function. This is the simplest example of **depth efficiency**.
:::
:::

:::exercise [hard] Symmetry breaking
Write `train_numeric(params, X, y, steps, eta)` that trains a one-hidden-layer tanh network for binary classification
(`params = [W1, b1, W2, b2]` with `W2` a vector) by gradient descent on the mean log loss, using central finite differences for
every parameter entry. Return the trained list. Then the tests check two facts: training from a random start lowers the loss,
and training from a start where all hidden units are identical leaves them identical.

```python starter
import numpy as np

def train_numeric(params, X, y, steps, eta, eps=1e-5):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
X = rng.uniform(-1, 1, size=(60, 2)); y = (X[:, 0] * X[:, 1] > 0).astype(float)
def L(p):
    z = np.tanh(X @ p[0] + p[1]) @ p[2] + p[3]
    return np.mean(np.logaddexp(0, z) - y * z)
p0 = [rng.normal(size=(2, 4)), rng.normal(size=4), rng.normal(size=4), np.array(0.0)]
p1 = train_numeric([q.copy() for q in p0], X, y, 150, 1.0)
assert L(p1) < 0.7 * L(p0), f"loss should fall clearly: {L(p0):.3f} -> {L(p1):.3f}"
same = [np.tile([[0.3], [-0.2]], (1, 4)), np.full(4, 0.1), np.full(4, 0.5), np.array(0.0)]
p2 = train_numeric(same, X, y, 50, 1.0)
assert np.allclose(p2[0], p2[0][:, :1], atol=1e-8), "identical hidden units must stay identical"
assert np.allclose(p2[2], p2[2][0], atol=1e-8)
```

:::hint
Write the loss as a function of the list. To perturb one entry, loop over the list and over `np.ndindex(p.shape)` (which also
works for the 0-dimensional bias), add `eps`, evaluate, subtract `2 * eps`, evaluate, restore. Compute the whole gradient
before changing any parameter.
:::

:::solution
```python
import numpy as np

def train_numeric(params, X, y, steps, eta, eps=1e-5):
    params = [np.array(p, dtype=float) for p in params]
    def loss():
        W1, b1, W2, b2 = params
        z = np.tanh(X @ W1 + b1) @ W2 + b2
        return np.mean(np.logaddexp(0, z) - y * z)
    for _ in range(steps):
        grads = [np.zeros_like(p) for p in params]
        for p, g in zip(params, grads):
            for idx in np.ndindex(p.shape):
                old = p[idx]
                p[idx] = old + eps; up = loss()
                p[idx] = old - eps; down = loss()
                p[idx] = old
                g[idx] = (up - down) / (2 * eps)
        for p, g in zip(params, grads):
            p -= eta * g
    return params
```
When every hidden unit has the same incoming weights, the same bias and the same outgoing weight, swapping any two of them
leaves the loss unchanged, so the loss is symmetric in them and their gradients are equal. Equal gradients from equal values
give equal values after the step, forever. Gradient descent can never make the units different; only a random start can.
:::
:::

:::summary
- A **neuron** is logistic regression: a weighted sum plus bias passed through an **activation function**. A **layer** of
  neurons computes $\phi(XW + \mathbf{b})$, a set of learned features.
- Without a nonlinearity, stacked layers collapse to one affine map. ReLU is the default hidden activation; sigmoid and tanh
  **saturate**.
- An **MLP** alternates affine maps and activations; check shapes ($W_\ell$ is $h_{\ell-1} \times h_\ell$) and count
  parameters $\sum(h_{\ell-1}h_\ell + h_\ell)$.
- ReLU networks are piecewise linear. One wide hidden layer is a **universal approximator** but can be very inefficient;
  **depth** can create exponentially many pieces from few units.
- Pair outputs with losses: linear + squared error, sigmoid + log loss, softmax + cross-entropy (computed with log-sum-exp).
  All three give "prediction minus truth" as the gradient at the logits, and an untrained $K$-class net should have loss near $\log K$.
- Training is non-convex gradient descent from a **random** start (to break symmetry). Finite differences give gradients
  but cost $2P$ forward passes; backpropagation (next lesson) costs a few.
:::
