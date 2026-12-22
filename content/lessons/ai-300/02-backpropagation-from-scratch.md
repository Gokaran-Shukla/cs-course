---
title: "Backpropagation from scratch"
minutes: 95
objectives:
  - "Draw a computational graph and compute every partial derivative by hand with the chain rule, forward then backward"
  - "Explain why reverse-mode differentiation costs a few forward passes, independent of the number of parameters"
  - "Build a small automatic-differentiation engine that backpropagates through any expression"
  - "Derive and implement the matrix backward pass of linear layers, ReLU and softmax cross-entropy"
  - "Verify any gradient with finite differences and the relative error"
---

The disc classifier at the end of the last lesson had 33 parameters and needed 66 loss evaluations per gradient step.
A network that reads $28 \times 28$ images with one hidden layer of 128 units already has 100,000 parameters, so finite differences
would need 200,000 forward passes for every single step. Yet such a network trains in seconds on a laptop. The trick is
**backpropagation**: the chain rule, applied in the right order and with the right bookkeeping, gives *all* the partial derivatives
for roughly the cost of two forward passes. It was popularised for neural networks by Rumelhart, Hinton and Williams in 1986, it is
a special case of **reverse-mode automatic differentiation**, and it is the engine inside every deep-learning library. In this
lesson you derive it, build it twice (once for scalars, once for matrices) and learn to prove your gradients right.

## Computational graphs and the chain rule

Any calculation can be drawn as a **computational graph**: each node is a value, computed from its parent nodes by a simple
operation whose derivative we know. Take one tanh neuron with squared-error loss:

```text
 x1 --*-- w1          z = w1*x1 + w2*x2 + b        a = tanh(z)        L = (a - y)^2
 x2 --*-- w2   ---->  (sum node)          ---->  (tanh node)  ---->  (square node)
        b  ------^
```

The **forward pass** computes the values from inputs to loss. The **backward pass** then computes, for every node $v$, the
**adjoint** $\bar v = \partial L/\partial v$, from the loss back to the inputs. It starts with $\bar L = 1$ and uses one rule.
If $v$ feeds into nodes $u_1, \dots, u_m$, then by the multivariable chain rule

$$
\bar v = \sum_{j=1}^{m} \bar u_j\,\frac{\partial u_j}{\partial v}.
$$

Each node only needs its **local derivative** $\partial u/\partial v$ (for $u = v_1v_2$ it is $v_2$; for $u = \tanh v$ it is
$1 - u^2$) and the adjoint of its output. The sum over $j$ matters when a value is used more than once: contributions **add up**.

:::example Backpropagation by hand
**Problem.** For $\mathbf{x} = (1, 2)$, $\mathbf{w} = (0.5, -1)$, $b = 0.5$ and target $y = 1$, compute $L = (\tanh(\mathbf{w}^\top\mathbf{x} + b) - y)^2$
and its gradient with respect to $w_1, w_2, b$.

**Plan.** Forward pass node by node, keeping every intermediate value; then backward pass, multiplying each adjoint by the local
derivative.

**Solution.**

1. Forward: $z = 0.5 \cdot 1 + (-1) \cdot 2 + 0.5 = -1$; $a = \tanh(-1) = -0.76159$; $L = (a - 1)^2 = 3.10321$.
2. Backward through the square: $\bar a = 2(a - y) = -3.52319$.
3. Through the tanh: $\bar z = \bar a\,(1 - a^2) = -3.52319 \times 0.41997 = -1.47965$.
4. Through the sum: $\partial z/\partial b = 1$, so $\bar b = -1.47965$; $\partial z/\partial w_i = x_i$, so
   $\bar w_1 = -1.47965$ and $\bar w_2 = -2.95930$.

```python run
import numpy as np

x, w, b, y = np.array([1.0, 2.0]), np.array([0.5, -1.0]), 0.5, 1.0
L = lambda w, b: (np.tanh(w @ x + b) - y) ** 2

z = w @ x + b; a = np.tanh(z)
a_bar = 2 * (a - y); z_bar = a_bar * (1 - a ** 2)
print("backprop     : dL/dw =", (z_bar * x).round(5), " dL/db =", round(z_bar, 5))

eps = 1e-6
num_w = [(L(w + eps * e, b) - L(w - eps * e, b)) / (2 * eps) for e in np.eye(2)]
num_b = (L(w, b + eps) - L(w, b - eps)) / (2 * eps)
print("finite diff. : dL/dw =", np.round(num_w, 5), " dL/db =", round(num_b, 5))
```

**Check.** The finite differences agree to every printed digit. Notice that $\bar z$ was computed once and then reused for all
three parameters: that sharing is where the savings come from.
:::

## Why backwards? The cost of a gradient

Think of the network as a chain of functions $\mathbf{x} = \mathbf{v}_0 \to \mathbf{v}_1 \to \dots \to \mathbf{v}_k = L$, with
Jacobians $J_i = \partial\mathbf{v}_i/\partial\mathbf{v}_{i-1}$. The chain rule says the gradient is a product

$$
\frac{\partial L}{\partial\mathbf{x}} = J_k J_{k-1}\cdots J_2 J_1 ,
$$

where $J_k$ is a $1 \times (\text{width})$ row because $L$ is a scalar. Matrix multiplication is associative, so we may
multiply in either order, but the costs differ enormously:

* **Forward mode** multiplies from the right, $J_k(\cdots(J_2J_1))$. The intermediate products are full matrices, one column
  per input. Getting the derivative with respect to $P$ inputs costs about $P$ forward passes, like finite differences
  (but exact).
* **Reverse mode** multiplies from the left, $((J_kJ_{k-1})\cdots)J_1$. Every intermediate product is a single row vector, the
  adjoints. Each step is a **vector-Jacobian product**, which costs about as much as the forward operation itself.

With one scalar output and millions of inputs, reverse mode wins by a factor of millions. The general result, sometimes called
the **cheap gradient principle**, is that the full gradient of a scalar function costs a small constant multiple (in practice
2 to 4) of evaluating the function. The price is memory: the backward pass needs the values of the forward pass (the $a$ in
$1 - a^2$), so every intermediate activation is stored until it is used.

:::aside Memory, the real limit
Training memory is dominated by stored activations, which grow with batch size times depth times width. **Gradient
checkpointing** stores only some layers' activations and recomputes the rest during the backward pass, trading about one extra
forward pass for a large saving in memory. Large language models are trained this way.
:::

## A tiny autograd engine

An **automatic differentiation** (**autodiff**) engine records the graph as you compute and runs the backward pass for you.
Here is a complete reverse-mode engine for scalars in about forty lines, in the spirit of Andrej Karpathy's teaching library
micrograd. Each `Value` stores its number, its adjoint `grad`, its parents, and a closure `_backward` that pushes its own
adjoint to its parents.

```python run
import math

class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad = float(data), 0.0
        self._parents, self._backward = parents, lambda: None

    def __repr__(self):
        return f"Value(data={self.data:.5f}, grad={self.grad:.5f})"

    def __add__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data + other.data, (self, other))
        def _backward():
            self.grad += out.grad                    # d(a+b)/da = 1
            other.grad += out.grad
        out._backward = _backward
        return out

    def __mul__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data * other.data, (self, other))
        def _backward():
            self.grad += other.data * out.grad       # d(ab)/da = b
            other.grad += self.data * out.grad
        out._backward = _backward
        return out

    def __pow__(self, k):                            # k is a plain number
        out = Value(self.data ** k, (self,))
        def _backward():
            self.grad += k * self.data ** (k - 1) * out.grad
        out._backward = _backward
        return out

    def tanh(self):
        t = math.tanh(self.data)
        out = Value(t, (self,))
        def _backward():
            self.grad += (1 - t ** 2) * out.grad
        out._backward = _backward
        return out

    __radd__, __rmul__ = __add__, __mul__
    def __neg__(self): return self * -1
    def __sub__(self, other): return self + (-other)

    def backward(self):
        order, seen, stack = [], set(), [(self, False)]
        while stack:                                 # iterative depth-first topological sort
            v, done = stack.pop()
            if done:
                order.append(v)
            elif v not in seen:
                seen.add(v)
                stack.append((v, True))
                stack.extend((p, False) for p in v._parents)
        self.grad = 1.0
        for v in reversed(order):                    # outputs before inputs
            v._backward()

w1, w2, b = Value(0.5), Value(-1.0), Value(0.5)
L = ((w1 * 1.0 + w2 * 2.0 + b).tanh() - 1.0) ** 2
L.backward()
print("L  =", L)
print("w1 =", w1); print("w2 =", w2); print("b  =", b)
```

The numbers match the hand computation. Three details deserve attention.

1. **Topological order.** A node's `_backward` may run only after *every* node that uses it has finished adding to its
   `grad`. Sorting the graph so that each node comes after its parents, then walking it in reverse, guarantees this. (A
   recursive sort is shorter, but a long chain of additions would exceed Python's recursion limit.)
2. **Accumulate with `+=`.** In `x * x` the same node is both parents, and both contributions must count:
   $\partial(x^2)/\partial x = x + x$. Writing `=` would silently halve it.
3. **Zero the gradients between steps.** Because gradients accumulate, calling `backward()` twice without resetting `grad` adds
   the second gradient on top of the first. Every library has this behaviour, which is why PyTorch code calls `zero_grad()`.

With this engine we can train any network without deriving a single derivative by hand. Here is a 2-3-1 tanh network learning
XOR, built from nothing but `Value` operations:

```python run
import math, random

class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad = float(data), 0.0
        self._parents, self._backward = parents, lambda: None
    def __add__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data + other.data, (self, other))
        def _backward():
            self.grad += out.grad; other.grad += out.grad
        out._backward = _backward
        return out
    def __mul__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data * other.data, (self, other))
        def _backward():
            self.grad += other.data * out.grad; other.grad += self.data * out.grad
        out._backward = _backward
        return out
    def tanh(self):
        t = math.tanh(self.data)
        out = Value(t, (self,))
        def _backward():
            self.grad += (1 - t ** 2) * out.grad
        out._backward = _backward
        return out
    __radd__, __rmul__ = __add__, __mul__
    def __sub__(self, other): return self + other * -1
    def backward(self):
        order, seen, stack = [], set(), [(self, False)]
        while stack:
            v, done = stack.pop()
            if done: order.append(v)
            elif v not in seen:
                seen.add(v); stack.append((v, True)); stack.extend((p, False) for p in v._parents)
        self.grad = 1.0
        for v in reversed(order): v._backward()

random.seed(0)
H = 3
W1 = [[Value(random.gauss(0, 1)) for _ in range(H)] for _ in range(2)]
b1 = [Value(0) for _ in range(H)]
W2 = [Value(random.gauss(0, 1)) for _ in range(H)]
b2 = Value(0)
params = [w for row in W1 for w in row] + b1 + W2 + [b2]

def net(x):
    h = [(x[0] * W1[0][j] + x[1] * W1[1][j] + b1[j]).tanh() for j in range(H)]
    return sum((h[j] * W2[j] for j in range(H)), b2).tanh()

data = [((0, 0), -1), ((0, 1), 1), ((1, 0), 1), ((1, 1), -1)]     # XOR with targets -1 / +1
for step in range(201):
    loss = sum(((net(x) - t) * (net(x) - t) for x, t in data), Value(0)) * 0.25
    for p in params:
        p.grad = 0.0                                 # zero the gradients first!
    loss.backward()
    for p in params:
        p.data -= 0.5 * p.grad
    if step % 50 == 0:
        print(f"step {step:3d}  loss {loss.data:.4f}")
print("predictions:", [round(net(x).data, 3) for x, _ in data])
```

A scalar engine is wonderful for understanding and hopelessly slow for real work: every multiplication is a Python object.
Real libraries apply exactly the same idea to whole arrays, with one node per *matrix* operation.

## Backpropagation through layers, in matrix form

For an MLP we want the backward pass of three operations on batches: the linear layer, the activation, and the loss. The rule
for keeping matrix calculus sane is: **the gradient of $L$ with respect to an array has the same shape as that array**, and we
write $\bar A$ (or `dA` in code) for it.

**Linear layer.** $Z = XW + \mathbf{b}$ with $X$ of shape $n \times d$, $W$ of shape $d \times h$. In indices,
$Z_{ij} = \sum_k X_{ik}W_{kj} + b_j$. Each $W_{kj}$ affects the column $Z_{\cdot j}$, so

$$
\bar W_{kj} = \sum_i \bar Z_{ij}\,X_{ik} = (X^\top\bar Z)_{kj},\qquad
\bar X_{ik} = \sum_j \bar Z_{ij}\,W_{kj} = (\bar Z W^\top)_{ik},\qquad
\bar b_j = \sum_i \bar Z_{ij}.
$$

So `dW = X.T @ dZ`, `dX = dZ @ W.T`, `db = dZ.sum(axis=0)`. Check the shapes: $(d \times n)(n \times h) = d \times h$, like
$W$. If you forget which side the transpose goes on, the shapes tell you; there is only one arrangement that fits. The bias
gradient is a sum over the batch because the same $\mathbf{b}$ was added to every row (broadcasting forward means summing
backward).

**Element-wise activation.** $H = \phi(Z)$ gives $\bar Z = \bar H \odot \phi'(Z)$, the element-wise product. For ReLU that is
`dZ = dH * (Z > 0)`: the gradient flows through active units and is blocked at inactive ones.

**Softmax cross-entropy.** With $L = \frac1n\sum_i\big(\log\sum_k e^{Z_{ik}} - Z_{i,y_i}\big)$,

$$
\frac{\partial L}{\partial Z_{ik}} = \frac1n\left(\frac{e^{Z_{ik}}}{\sum_j e^{Z_{ij}}} - [k = y_i]\right) = \frac1n\big(P_{ik} - Y_{ik}\big),
$$

where $Y$ is the **one-hot** matrix of labels. Prediction minus truth, as promised in the last lesson; deriving it through the
softmax's own Jacobian would be much messier, which is why libraries fuse softmax and cross-entropy into one operation.

Putting it together, the forward and backward passes of a two-layer ReLU network are mirror images:

```text
forward                              backward
Z1 = X @ W1 + b1                     dZ2 = (P - Y) / n
H1 = relu(Z1)                        dW2 = H1.T @ dZ2,  db2 = dZ2.sum(0)
Z2 = H1 @ W2 + b2                    dH1 = dZ2 @ W2.T
L  = cross_entropy(Z2, y)            dZ1 = dH1 * (Z1 > 0)
                                     dW1 = X.T @ dZ1,   db1 = dZ1.sum(0)
```

## Gradient checking

A backward pass with a bug often still trains, just worse, so the bug can survive for weeks. Always check new gradient code
against finite differences. Compare with the **relative error**

$$
\text{rel}(a, b) = \frac{|a - b|}{\max(|a|, |b|, \tau)}
$$

(with a tiny $\tau$ to avoid dividing by zero), because an absolute error of $10^{-6}$ means nothing without knowing whether
the gradient is $10^{-6}$ or $10^{3}$. In double precision with $\varepsilon \approx 10^{-5}$ and central differences, a correct
gradient gives relative errors around $10^{-7}$ to $10^{-10}$; anything above about $10^{-4}$ is a bug.

:::example Checking a two-layer network
**Problem.** Implement the forward and backward passes of the two-layer ReLU network above and verify every parameter's
gradient.

**Plan.** Write `loss_and_grads(params, X, y)` returning the loss and a dictionary of gradients. For each parameter array,
perturb every entry in turn by $\pm\varepsilon$, recompute the loss, and record the largest relative error.

**Solution.**

```python run
import numpy as np

def loss_and_grads(p, X, y):
    n = len(y)
    Z1 = X @ p["W1"] + p["b1"]; H1 = np.maximum(Z1, 0)
    Z2 = H1 @ p["W2"] + p["b2"]
    m = Z2.max(axis=1, keepdims=True); E = np.exp(Z2 - m); P = E / E.sum(axis=1, keepdims=True)
    loss = np.mean(m[:, 0] + np.log(E.sum(axis=1)) - Z2[np.arange(n), y])
    dZ2 = P.copy(); dZ2[np.arange(n), y] -= 1; dZ2 /= n          # (P - Y) / n
    g = {"W2": H1.T @ dZ2, "b2": dZ2.sum(axis=0)}
    dZ1 = (dZ2 @ p["W2"].T) * (Z1 > 0)
    g["W1"] = X.T @ dZ1; g["b1"] = dZ1.sum(axis=0)
    return loss, g

rng = np.random.default_rng(0)
X, y = rng.normal(size=(8, 3)), rng.integers(0, 4, size=8)
p = {"W1": rng.normal(size=(3, 5)), "b1": rng.normal(size=5), "W2": rng.normal(size=(5, 4)), "b2": rng.normal(size=4)}
_, g = loss_and_grads(p, X, y)

eps = 1e-5
for name, A in p.items():
    worst = 0.0
    for idx in np.ndindex(A.shape):
        old = A[idx]
        A[idx] = old + eps; up, _ = loss_and_grads(p, X, y)
        A[idx] = old - eps; down, _ = loss_and_grads(p, X, y)
        A[idx] = old
        num = (up - down) / (2 * eps)
        worst = max(worst, abs(num - g[name][idx]) / max(abs(num), abs(g[name][idx]), 1e-12))
    print(f"{name}: shape {A.shape}, max relative error {worst:.1e}")
```

**Check.** All errors are tiny, around $10^{-9}$ or smaller. Now break something on purpose. Deleting the line `dZ2 /= n` makes every
analytic gradient 8 times too large, and every error jumps to about $0.9$. Changing `(Z1 > 0)` to `(Z1 >= 0)` changes nothing,
because a pre-activation of exactly $0$ never happens with random data. That second observation is itself a warning: a gradient check only tests the code paths
your data exercise. If a ReLU input lands within $\varepsilon$ of $0$, the finite difference straddles the kink and can disagree
with a correct gradient; a single bad entry among thousands is usually that, not a bug.
:::

## Training a network with backpropagation

With correct gradients, training is a loop of forward, backward, update. Here is a 64-unit ReLU network learning a
three-armed spiral, a classic test that linear models cannot pass, evaluated on fresh points from the same distribution.

```python run
import numpy as np
import matplotlib.pyplot as plt

def spiral(n_per, seed, K=3, noise=0.2):
    rng = np.random.default_rng(seed)
    X, y = [], []
    for k in range(K):
        r = np.linspace(0.05, 1, n_per)
        t = np.linspace(4 * k, 4 * (k + 1), n_per) + rng.normal(0, noise, n_per)
        X.append(np.column_stack([r * np.sin(t), r * np.cos(t)])); y += [k] * n_per
    return np.vstack(X), np.array(y)

def forward(p, X):
    Z1 = X @ p["W1"] + p["b1"]
    return Z1, np.maximum(Z1, 0), np.maximum(Z1, 0) @ p["W2"] + p["b2"]

def loss_and_grads(p, X, y):
    n = len(y)
    Z1, H1, Z2 = forward(p, X)
    m = Z2.max(axis=1, keepdims=True); E = np.exp(Z2 - m); P = E / E.sum(axis=1, keepdims=True)
    loss = np.mean(m[:, 0] + np.log(E.sum(axis=1)) - Z2[np.arange(n), y])
    dZ2 = P.copy(); dZ2[np.arange(n), y] -= 1; dZ2 /= n
    dZ1 = (dZ2 @ p["W2"].T) * (Z1 > 0)
    return loss, {"W1": X.T @ dZ1, "b1": dZ1.sum(0), "W2": H1.T @ dZ2, "b2": dZ2.sum(0)}

X, y = spiral(100, seed=0)
Xt, yt = spiral(100, seed=1)
rng = np.random.default_rng(1)
H = 64
p = {"W1": rng.normal(0, 1.0, (2, H)), "b1": np.zeros(H),
     "W2": rng.normal(0, np.sqrt(2 / H), (H, 3)), "b2": np.zeros(3)}
for step in range(1501):
    loss, g = loss_and_grads(p, X, y)
    for k in p:
        p[k] -= 1.0 * g[k]
    if step % 300 == 0:
        test_acc = np.mean(forward(p, Xt)[2].argmax(1) == yt)
        print(f"step {step:4d}  train loss {loss:.4f}  test accuracy {test_acc:.3f}")

gx, gy = np.meshgrid(np.linspace(-1.1, 1.1, 200), np.linspace(-1.1, 1.1, 200))
regions = forward(p, np.column_stack([gx.ravel(), gy.ravel()]))[2].argmax(1).reshape(gx.shape)
plt.contourf(gx, gy, regions, alpha=0.3, levels=[-0.5, 0.5, 1.5, 2.5], cmap="viridis")
plt.scatter(X[:, 0], X[:, 1], c=y, s=12, cmap="viridis", edgecolors="k", linewidths=0.3)
plt.title("decision regions of a 2-64-3 ReLU network"); plt.gca().set_aspect("equal")
plt.show()
```

Fifteen hundred exact gradient steps take well under a second. With finite differences, each of those steps would have cost
$2 \times 387$ forward passes. The regions follow the spiral arms closely. Test accuracy is high here because the test points come from
the same smooth, noise-light spiral; with noisier labels a network this flexible would start to fit the noise, the
generalisation story of ai-201 that lessons 3 and 7 return to.

:::warning Common mistakes
1. **Forgetting to zero gradients.** Gradients accumulate, so stale gradients from the last step get added to this one. Zero
   them before each `backward()`.
2. **Assigning instead of accumulating.** In a hand-written graph, a value used twice (a shared weight, a residual connection,
   `x * x`) must receive the *sum* of its contributions.
3. **Wrong shape for the bias gradient.** `db` is `dZ.sum(axis=0)`, one number per unit, not `dZ` itself and not the sum over
   units. If broadcasting copied something forward, sum it backward along the same axis.
4. **The batch size twice or not at all.** If the loss is a mean, the $1/n$ appears once, in the loss's own gradient; do not
   divide again in each layer. A gradient check catches this instantly.
5. **Gradient-checking badly.** Use float64, central differences and $\varepsilon \approx 10^{-5}$, compare *relative* errors, and
   turn off randomness (such as dropout, lesson 7) during the check. Single-precision checks give errors around $10^{-2}$
   even for correct code.
6. **Overwriting a cached activation in place.** The backward pass needs the forward values. `Z1 *= mask` or
   `np.maximum(Z1, 0, out=Z1)` overwrites `Z1`. For ReLU the mask `Z1 > 0` happens to survive, but any
   backward rule that needs the pre-activation values (sigmoid, tanh, GELU), and any other array that shares
   `Z1`'s memory, now gets the wrong numbers. Keep the cached array untouched and write results to a new one.
:::

:::quiz Quick check
- q: "A function maps $10^6$ parameters to one scalar loss. Roughly what does its full gradient cost with reverse-mode differentiation, compared with one evaluation of the function?"
  options: ["A small constant multiple, about 2 to 4 evaluations", "About $10^6$ evaluations", "About $2 \\times 10^6$ evaluations", "About $\\sqrt{10^6}$ evaluations"]
  answer: A
  solution: |
    1. Reverse mode propagates one row vector of adjoints backwards, and each vector-Jacobian product costs about as much as the forward operation.
    2. So the gradient costs a small constant multiple of the forward pass, independent of the number of parameters: **A**.
    3. B is forward mode (one pass per input), C is central finite differences ($2P$ evaluations), and D has no basis.
- q: "In $Z = XW + \\mathbf{b}$ with $X$ of shape $32 \\times 100$ and $W$ of shape $100 \\times 10$, what is the gradient with respect to $W$ given `dZ`?"
  options: ["`X.T @ dZ`, shape 100 x 10", "`dZ @ X.T`", "`dZ @ W.T`, shape 32 x 100", "`X @ dZ.T`"]
  answer: A
  solution: |
    1. $\bar W_{kj} = \sum_i \bar Z_{ij}X_{ik}$, which is the $(k, j)$ entry of $X^\top\bar Z$.
    2. Shapes: $(100 \times 32)(32 \times 10) = 100 \times 10$, the shape of $W$, as every gradient must be. So **A**.
    3. C is the gradient with respect to $X$, not $W$. B and D do not even multiply: `dZ` is $32 \times 10$, so in both products the inner dimensions disagree.
- q: "In a scalar autograd engine, why must `_backward` functions use `self.grad += ...` rather than `self.grad = ...`? Select all that apply."
  type: multi
  options: ["A node used by several later nodes must receive the sum of their contributions", "In `x * x` both parents are the same node, and both contributions count", "`+=` makes the backward pass faster", "Gradients from different examples in a summed loss arrive separately and must add up"]
  answer: [A, B, D]
  solution: |
    1. The multivariable chain rule sums over every path from a node to the loss: A is true.
    2. `x * x` has derivative $2x$, one $x$ from each parent slot: B is true.
    3. When the loss sums per-example terms that share the weights, each term contributes to the same weight's gradient: D is true.
    4. C is false: the speed is the same; `+=` is about correctness.
- q: "A gradient check on a ReLU network gives relative errors near $10^{-9}$ for all entries except one, which is 0.3. What is the most likely cause?"
  options: ["A pre-activation lies within $\\varepsilon$ of 0, so the finite difference straddles the ReLU kink", "The backward pass for the whole layer is wrong", "The learning rate is too high", "The network needs more hidden units"]
  answer: A
  solution: |
    1. A bug in a layer's backward formula would corrupt many entries, not exactly one.
    2. Near a kink, $f(\theta + \varepsilon)$ and $f(\theta - \varepsilon)$ lie on different linear pieces, so the central difference averages two slopes and disagrees with the one-sided analytic derivative: **A**.
    3. C and D have nothing to do with gradient checking, which involves no training step.
:::

## Exercises

:::exercise [easy] Partial derivatives by hand
For $f(x, y, z) = (xy + z)^2$, write `grad_f(x, y, z)` returning the tuple $(\partial f/\partial x, \partial f/\partial y, \partial f/\partial z)$,
computed by a forward pass ($q = xy$, $s = q + z$, $f = s^2$) and a backward pass by hand.

```python starter
def grad_f(x, y, z):
    pass
```

```python tests
import numpy as np
f = lambda x, y, z: (x * y + z) ** 2
for (x, y, z) in [(1.0, 2.0, 3.0), (-1.5, 0.5, 2.0), (0.0, 4.0, -1.0)]:
    g = grad_f(x, y, z)
    e = 1e-6
    num = ((f(x + e, y, z) - f(x - e, y, z)) / (2 * e), (f(x, y + e, z) - f(x, y - e, z)) / (2 * e), (f(x, y, z + e) - f(x, y, z - e)) / (2 * e))
    assert np.allclose(g, num, atol=1e-5), f"at {(x, y, z)} expected {num}, got {g}"
assert tuple(grad_f(1.0, 2.0, 3.0)) == (20.0, 10.0, 10.0)
```

:::solution
```python
def grad_f(x, y, z):
    q = x * y
    s = q + z
    s_bar = 2 * s          # d(s^2)/ds
    q_bar = s_bar          # ds/dq = 1
    z_bar = s_bar          # ds/dz = 1
    x_bar = q_bar * y      # dq/dx = y
    y_bar = q_bar * x      # dq/dy = x
    return (x_bar, y_bar, z_bar)
```
At $(1, 2, 3)$: $s = 5$, $\bar s = 10$, so $\bar z = 10$, $\bar x = 10 \cdot 2 = 20$ and $\bar y = 10 \cdot 1 = 10$. The pattern
is always the same: an adjoint arrives from above and is multiplied by the local derivative.
:::
:::

:::exercise [easy] The linear layer's backward pass
Write `linear_backward(X, W, dZ)` returning `(dX, dW, db)` for $Z = XW + \mathbf{b}$.

```python starter
import numpy as np

def linear_backward(X, W, dZ):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
X, W, b = rng.normal(size=(6, 4)), rng.normal(size=(4, 3)), rng.normal(size=3)
C = rng.normal(size=(6, 3))                      # L = sum(C * Z) has dZ = C
dX, dW, db = linear_backward(X, W, C)
assert dX.shape == X.shape and dW.shape == W.shape and db.shape == b.shape, "gradients have the shapes of their arrays"
L = lambda X, W, b: np.sum(C * (X @ W + b))
e = 1e-6
E = np.zeros_like(W); E[2, 1] = e
assert np.isclose(dW[2, 1], (L(X, W + E, b) - L(X, W - E, b)) / (2 * e))
E = np.zeros_like(X); E[5, 0] = e
assert np.isclose(dX[5, 0], (L(X + E, W, b) - L(X - E, W, b)) / (2 * e))
assert np.allclose(db, C.sum(axis=0))
```

:::solution
```python
import numpy as np

def linear_backward(X, W, dZ):
    dX = dZ @ W.T
    dW = X.T @ dZ
    db = dZ.sum(axis=0)
    return dX, dW, db
```
Each formula is the index derivation of the lesson written with matrix products, and each result has the shape of the array
it is the gradient of. The test uses a neat trick: for $L = \sum C \odot Z$, the gradient at $Z$ is exactly $C$, so any
`dZ` can be tested.
:::
:::

:::exercise [medium] More operations for the engine
Extend `Value` with `exp()`, `log()`, `relu()` and division `a / b` (as `a * b**-1`, so you also need `__rtruediv__` for
`2 / a`). The tests build expressions and compare the gradients with finite differences.

```python starter
import math

class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad = float(data), 0.0
        self._parents, self._backward = parents, lambda: None
    def __add__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data + other.data, (self, other))
        def _backward():
            self.grad += out.grad; other.grad += out.grad
        out._backward = _backward
        return out
    def __mul__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data * other.data, (self, other))
        def _backward():
            self.grad += other.data * out.grad; other.grad += self.data * out.grad
        out._backward = _backward
        return out
    def __pow__(self, k):
        out = Value(self.data ** k, (self,))
        def _backward():
            self.grad += k * self.data ** (k - 1) * out.grad
        out._backward = _backward
        return out
    __radd__, __rmul__ = __add__, __mul__
    def __neg__(self): return self * -1
    def __sub__(self, other): return self + (-other)
    def backward(self):
        order, seen, stack = [], set(), [(self, False)]
        while stack:
            v, done = stack.pop()
            if done: order.append(v)
            elif v not in seen:
                seen.add(v); stack.append((v, True)); stack.extend((p, False) for p in v._parents)
        self.grad = 1.0
        for v in reversed(order): v._backward()

    # add exp, log, relu, __truediv__ and __rtruediv__ here
```

```python tests
import math
def check(f, xs):
    vs = [Value(x) for x in xs]
    out = f(*vs); out.backward()
    for i, x in enumerate(xs):
        e = 1e-6
        up = f(*[Value(x + e if j == i else xj) for j, xj in enumerate(xs)]).data
        dn = f(*[Value(x - e if j == i else xj) for j, xj in enumerate(xs)]).data
        num = (up - dn) / (2 * e)
        assert abs(vs[i].grad - num) < 1e-5 * max(1, abs(num)), f"input {i}: grad {vs[i].grad}, numeric {num}"
check(lambda a, b: (a * b).exp() / (a + b), [0.3, 1.2])
check(lambda a: (a * a + 1).log(), [2.0])
check(lambda a, b: 2 / a + b / 3, [1.5, -0.7])
check(lambda a, b: (a - b).relu() * a, [2.0, 0.5])
check(lambda a: (-a).relu() + a.relu(), [-1.3])
x = Value(3.0); y = (x.log() * x).exp(); y.backward()
assert abs(y.data - 27.0) < 1e-9, "exp(x log x) = x^x"
```

:::hint
`exp`: the local derivative is the output itself. `log`: $1/x$. `relu`: `1.0 if self.data > 0 else 0.0`. Division:
`def __truediv__(self, other): return self * other ** -1`; for `__rtruediv__(self, other)` the expression is `other / self`,
that is `self ** -1 * other`.
:::

:::solution
```python
import math

class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad = float(data), 0.0
        self._parents, self._backward = parents, lambda: None
    def __add__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data + other.data, (self, other))
        def _backward():
            self.grad += out.grad; other.grad += out.grad
        out._backward = _backward
        return out
    def __mul__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data * other.data, (self, other))
        def _backward():
            self.grad += other.data * out.grad; other.grad += self.data * out.grad
        out._backward = _backward
        return out
    def __pow__(self, k):
        out = Value(self.data ** k, (self,))
        def _backward():
            self.grad += k * self.data ** (k - 1) * out.grad
        out._backward = _backward
        return out
    __radd__, __rmul__ = __add__, __mul__
    def __neg__(self): return self * -1
    def __sub__(self, other): return self + (-other)
    def backward(self):
        order, seen, stack = [], set(), [(self, False)]
        while stack:
            v, done = stack.pop()
            if done: order.append(v)
            elif v not in seen:
                seen.add(v); stack.append((v, True)); stack.extend((p, False) for p in v._parents)
        self.grad = 1.0
        for v in reversed(order): v._backward()

    def exp(self):
        out = Value(math.exp(self.data), (self,))
        def _backward():
            self.grad += out.data * out.grad
        out._backward = _backward
        return out

    def log(self):
        out = Value(math.log(self.data), (self,))
        def _backward():
            self.grad += out.grad / self.data
        out._backward = _backward
        return out

    def relu(self):
        out = Value(max(self.data, 0.0), (self,))
        def _backward():
            self.grad += (1.0 if self.data > 0 else 0.0) * out.grad
        out._backward = _backward
        return out

    def __truediv__(self, other):
        other = other if isinstance(other, Value) else Value(other)
        return self * other ** -1

    def __rtruediv__(self, other):
        return self ** -1 * other
```
Each new operation needs only its forward value and its local derivative; the engine does the rest. Division needs no backward
code of its own, because it is built from multiplication and powers, which already have one. This is how real libraries are
organised: a few dozen primitive operations with hand-written derivatives, and everything else composed from them.
:::
:::

:::exercise [medium] A gradient checker
Write `grad_check(f, x, g, eps=1e-5)` where `f` maps a NumPy array to a scalar and `g` is a claimed gradient at `x` (same
shape). Return the largest relative error over all entries, $\frac{|n - g|}{\max(|n|, |g|, 10^{-12})}$, using central
differences. Do not leave `x` modified.

```python starter
import numpy as np

def grad_check(f, x, g, eps=1e-5):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(0)
A = rng.normal(size=(4, 4)); A = A + A.T
x = rng.normal(size=4); x0 = x.copy()
f = lambda v: 0.5 * v @ A @ v + np.sin(v).sum()
good = A @ x + np.cos(x)
assert grad_check(f, x, good) < 1e-7, "a correct gradient should pass"
assert np.array_equal(x, x0), "x must be restored"
assert grad_check(f, x, A @ x) > 1e-3, "a gradient missing the cos term should fail"
M = rng.normal(size=(3, 2)); fm = lambda W: np.sum(W ** 3)
assert grad_check(fm, M, 3 * M ** 2) < 1e-7, "must work for matrices too"
```

:::hint
Loop with `for idx in np.ndindex(x.shape)`, save `old = x[idx]`, evaluate at `old + eps` and `old - eps`, then restore.
:::

:::solution
```python
import numpy as np

def grad_check(f, x, g, eps=1e-5):
    worst = 0.0
    for idx in np.ndindex(x.shape):
        old = x[idx]
        x[idx] = old + eps; up = f(x)
        x[idx] = old - eps; down = f(x)
        x[idx] = old
        num = (up - down) / (2 * eps)
        worst = max(worst, abs(num - g[idx]) / max(abs(num), abs(g[idx]), 1e-12))
    return worst
```
Central differences have error $O(\varepsilon^2)$, so with $\varepsilon = 10^{-5}$ the truncation error is about $10^{-10}$ and
the rounding error about $10^{-16}/10^{-5} = 10^{-11}$ relative to $f$: hence relative errors near $10^{-8}$ or below for correct
code. The missing-`cos` gradient is wrong by $O(1)$ and fails clearly.
:::
:::

:::exercise [hard] A three-layer tanh network, forward and backward
Write `loss_and_grads(params, X, y)` for the network $X \to \tanh \to \tanh \to$ softmax cross-entropy, with
`params = {"W1", "b1", "W2", "b2", "W3", "b3"}`. Return `(loss, grads)` with `grads` a dictionary of the same keys.
Remember $\tanh'(z) = 1 - \tanh^2 z$, and use the stored activation.

```python starter
import numpy as np

def loss_and_grads(params, X, y):
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(5)
X, y = rng.normal(size=(10, 3)), rng.integers(0, 3, size=10)
p = {"W1": rng.normal(size=(3, 6)), "b1": rng.normal(size=6), "W2": rng.normal(size=(6, 5)),
     "b2": rng.normal(size=5), "W3": rng.normal(size=(5, 3)), "b3": rng.normal(size=3)}
loss, g = loss_and_grads(p, X, y)
H2 = np.tanh(np.tanh(X @ p["W1"] + p["b1"]) @ p["W2"] + p["b2"]); Z = H2 @ p["W3"] + p["b3"]
ref = np.mean(np.log(np.exp(Z).sum(1)) - Z[np.arange(10), y])
assert np.isclose(loss, ref), "the loss should be the mean cross-entropy"
for k, A in p.items():
    assert g[k].shape == A.shape, f"grads[{k}] has the wrong shape"
    for idx in [tuple(rng.integers(0, s) for s in A.shape) for _ in range(5)]:
        old = A[idx]; e = 1e-5
        A[idx] = old + e; up = loss_and_grads(p, X, y)[0]
        A[idx] = old - e; dn = loss_and_grads(p, X, y)[0]
        A[idx] = old
        num = (up - dn) / (2 * e)
        assert abs(num - g[k][idx]) <= 1e-6 * max(1, abs(num)), f"{k}{idx}: numeric {num}, yours {g[k][idx]}"
```

:::hint
Forward: keep `H1 = tanh(Z1)` and `H2 = tanh(Z2)`. Backward: `dZ3 = (P - Y) / n`, then for each layer going down,
`dW = H_prev.T @ dZ`, `db = dZ.sum(0)`, `dH_prev = dZ @ W.T`, and `dZ_prev = dH_prev * (1 - H_prev ** 2)`.
:::

:::solution
```python
import numpy as np

def loss_and_grads(params, X, y):
    p, n = params, len(y)
    H1 = np.tanh(X @ p["W1"] + p["b1"])
    H2 = np.tanh(H1 @ p["W2"] + p["b2"])
    Z3 = H2 @ p["W3"] + p["b3"]
    m = Z3.max(axis=1, keepdims=True); E = np.exp(Z3 - m); P = E / E.sum(axis=1, keepdims=True)
    loss = np.mean(m[:, 0] + np.log(E.sum(axis=1)) - Z3[np.arange(n), y])

    g = {}
    dZ3 = P.copy(); dZ3[np.arange(n), y] -= 1; dZ3 /= n
    g["W3"], g["b3"] = H2.T @ dZ3, dZ3.sum(axis=0)
    dZ2 = (dZ3 @ p["W3"].T) * (1 - H2 ** 2)
    g["W2"], g["b2"] = H1.T @ dZ2, dZ2.sum(axis=0)
    dZ1 = (dZ2 @ p["W2"].T) * (1 - H1 ** 2)
    g["W1"], g["b1"] = X.T @ dZ1, dZ1.sum(axis=0)
    return loss, g
```
The backward pass is the forward pass read in reverse, one layer at a time, with the same three moves per layer: weight
gradient from the layer's input, bias gradient by summing over the batch, and the adjoint passed down through $W^\top$ and the
activation's derivative. Using the stored `H` for $\tanh'$ avoids recomputing `tanh`, which is why the forward pass must keep it.
:::
:::

:::exercise [hard] An autograd engine for matrices
Scalar `Value`s are slow. Complete this `Tensor` class, whose nodes hold NumPy arrays, by writing the backward closures for
`matmul` (`a @ b`), `add` (where `b` may be a bias vector broadcast over the rows of a matrix `a`), `relu` and `sum`. The
topological sort is given. The tests train nothing; they check gradients against finite differences.

```python starter
import numpy as np

class Tensor:
    def __init__(self, data, parents=()):
        self.data = np.asarray(data, dtype=float)
        self.grad = np.zeros_like(self.data)
        self._parents, self._backward = parents, lambda: None

    def __matmul__(self, other):
        out = Tensor(self.data @ other.data, (self, other))
        def _backward():
            pass   # your code
        out._backward = _backward
        return out

    def __add__(self, other):
        out = Tensor(self.data + other.data, (self, other))
        def _backward():
            pass   # your code: other may have been broadcast
        out._backward = _backward
        return out

    def relu(self):
        out = Tensor(np.maximum(self.data, 0), (self,))
        def _backward():
            pass   # your code
        out._backward = _backward
        return out

    def sum(self):
        out = Tensor(self.data.sum(), (self,))
        def _backward():
            pass   # your code
        out._backward = _backward
        return out

    def backward(self):
        order, seen, stack = [], set(), [(self, False)]
        while stack:
            v, done = stack.pop()
            if done: order.append(v)
            elif v not in seen:
                seen.add(v); stack.append((v, True)); stack.extend((p, False) for p in v._parents)
        self.grad = np.ones_like(self.data)
        for v in reversed(order): v._backward()
```

```python tests
import numpy as np
rng = np.random.default_rng(2)
Xd, W1d, b1d, W2d = rng.normal(size=(5, 3)), rng.normal(size=(3, 4)), rng.normal(size=4), rng.normal(size=(4, 2))
def f(X, W1, b1, W2):
    return ((X @ W1 + b1).relu() @ W2).relu().sum()
ts = [Tensor(a.copy()) for a in (Xd, W1d, b1d, W2d)]
out = f(*ts); out.backward()
ref = np.maximum(np.maximum(Xd @ W1d + b1d, 0) @ W2d, 0).sum()
assert np.isclose(out.data, ref), "forward value"
arrays = [Xd, W1d, b1d, W2d]
for i, A in enumerate(arrays):
    assert ts[i].grad.shape == A.shape, f"gradient {i} has shape {ts[i].grad.shape}, expected {A.shape}"
    for idx in np.ndindex(A.shape):
        e = 1e-6; old = A[idx]
        A[idx] = old + e; up = f(*[Tensor(a) for a in arrays]).data
        A[idx] = old - e; dn = f(*[Tensor(a) for a in arrays]).data
        A[idx] = old
        assert abs((up - dn) / (2 * e) - ts[i].grad[idx]) < 1e-5, f"input {i} entry {idx}"
x = Tensor(rng.normal(size=(2, 2))); y = (x @ x).sum(); y.backward()
assert np.allclose(x.grad, np.ones((2, 2)) @ x.data.T + x.data.T @ np.ones((2, 2))), "x used twice: contributions add"
```

:::hint
`matmul`: `self.grad += out.grad @ other.data.T` and `other.grad += self.data.T @ out.grad`. `add`: `self.grad += out.grad`;
for `other`, if its shape differs from `out`'s, sum `out.grad` over the broadcast axis (`axis=0` for a bias vector). `relu`:
multiply by the mask `self.data > 0`. `sum`: every input entry gets `out.grad` (a scalar array), so add
`out.grad * np.ones_like(self.data)`.
:::

:::solution
```python
import numpy as np

class Tensor:
    def __init__(self, data, parents=()):
        self.data = np.asarray(data, dtype=float)
        self.grad = np.zeros_like(self.data)
        self._parents, self._backward = parents, lambda: None

    def __matmul__(self, other):
        out = Tensor(self.data @ other.data, (self, other))
        def _backward():
            self.grad += out.grad @ other.data.T
            other.grad += self.data.T @ out.grad
        out._backward = _backward
        return out

    def __add__(self, other):
        out = Tensor(self.data + other.data, (self, other))
        def _backward():
            self.grad += out.grad
            g = out.grad
            while g.ndim > other.data.ndim:          # undo broadcasting over leading axes
                g = g.sum(axis=0)
            other.grad += g
        out._backward = _backward
        return out

    def relu(self):
        out = Tensor(np.maximum(self.data, 0), (self,))
        def _backward():
            self.grad += out.grad * (self.data > 0)
        out._backward = _backward
        return out

    def sum(self):
        out = Tensor(self.data.sum(), (self,))
        def _backward():
            self.grad += out.grad * np.ones_like(self.data)
        out._backward = _backward
        return out

    def backward(self):
        order, seen, stack = [], set(), [(self, False)]
        while stack:
            v, done = stack.pop()
            if done: order.append(v)
            elif v not in seen:
                seen.add(v); stack.append((v, True)); stack.extend((p, False) for p in v._parents)
        self.grad = np.ones_like(self.data)
        for v in reversed(order): v._backward()
```
These are the lesson's matrix rules turned into closures: `matmul` sends $\bar Z W^\top$ to the left operand and $X^\top\bar Z$
to the right one, broadcasting forward becomes summing backward, and `+=` handles a tensor used twice (the last test, where the
gradient of $\sum X X$ has one term from each operand slot). Add `tanh`, `exp`, `log` and a fused softmax cross-entropy and you
have the core of the library you will write in the module project.
:::
:::

:::summary
- A **computational graph** records how values are computed. The **backward pass** computes adjoints $\bar v = \partial L/\partial v$
  from the loss down, multiplying by **local derivatives** and **summing** over every use of a value.
- **Reverse mode** multiplies Jacobians from the loss side, so the whole gradient of a scalar costs a few forward passes whatever the
  number of parameters; the price is storing the forward activations.
- An **autodiff engine** needs, per operation, only the forward value and a backward closure; a topological sort runs the closures
  in the right order. Gradients accumulate, so zero them before each backward pass.
- Matrix rules for $Z = XW + \mathbf{b}$: `dW = X.T @ dZ`, `dX = dZ @ W.T`, `db = dZ.sum(0)`. Activations multiply by $\phi'(Z)$;
  softmax cross-entropy gives `(P - Y) / n`. Every gradient has the shape of its array.
- Always **gradient-check** new code: float64, central differences, $\varepsilon \approx 10^{-5}$, relative errors below about $10^{-6}$.
- With exact gradients, a 64-unit network learns a spiral in under a second.
:::
