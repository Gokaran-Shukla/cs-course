---
title: "Project: A tiny autodiff engine that trains a neural network"
---

This module took you from the derivative of one function to the algorithm inside every deep-learning
framework. Now build that algorithm yourself. In this project you write a reverse-mode automatic
differentiation engine for scalars in about a hundred lines of Python, check every one of its
derivatives numerically, build a small neural network on top of it, and train the network with
gradient descent until it separates two interleaved half-moons of points perfectly. Nothing in it is
magic: each piece is a lesson of this module (derivatives and gradients, the chain rule and
computational graphs, reverse accumulation, gradient descent with momentum). When you finish you will
understand what `loss.backward()` does in PyTorch better than most people who call it. Build it
yourself first; a reference solution is folded away at the very end.

## What you'll build

Two things, in one file.

**An autodiff engine.** A class `Value` wraps a single number. Arithmetic on `Value`s works like
arithmetic on floats, but every result remembers where it came from. Calling `.backward()` on a final
result fills in `.grad` on every `Value` it depends on:

```text
>>> a, b = Value(2.0), Value(-3.0)
>>> c = (a * b + a ** 2).tanh()
>>> c.backward()
>>> a.grad, b.grad
(0.0706508..., 0.1413016...)    # exactly d c / d a and d c / d b
```

**A neural network trained with it.** A multilayer perceptron (MLP) with two inputs, two hidden layers
of 8 `tanh` neurons and one output, about 100 parameters, all of them `Value`s. You train it on the
**two moons** dataset: 100 points in the plane in two classes shaped like interlocking crescents, which
no straight line can separate. Generate the data with this function, which you should copy into your
project unchanged so that your results can be compared with everyone else's:

```python run
import numpy as np
import matplotlib.pyplot as plt

def make_moons(n=100, noise=0.1, seed=0):
    """Two interleaved half circles; labels +1 (upper moon) and -1 (lower moon)."""
    rng = np.random.default_rng(seed)
    m = n // 2
    t1, t2 = rng.uniform(0, np.pi, m), rng.uniform(0, np.pi, n - m)
    X = np.vstack([np.column_stack([np.cos(t1), np.sin(t1)]),
                   np.column_stack([1 - np.cos(t2), 0.5 - np.sin(t2)])])
    X += noise * rng.normal(size=X.shape)
    y = np.concatenate([np.ones(m), -np.ones(n - m)])
    return X, y

X, y = make_moons()
print("X shape:", X.shape, "  labels:", np.unique(y, return_counts=True))
plt.scatter(X[:, 0], X[:, 1], c=y, cmap="coolwarm", edgecolors="k")
plt.title("The two moons: no straight line separates them")
plt.show()
```

At the end your program prints the loss falling and the accuracy rising, and draws the curved decision
boundary the network has learnt.

## Specification

Your program must:

1. Define a class `Value` with attributes `data` (a float) and `grad` (a float, starting at 0), supporting
   `+`, `-`, `*`, `/`, unary `-`, and `**` with a constant exponent, with a plain number on **either**
   side (`2 * v`, `v + 1`, `1 / v` all work), and the methods `exp()`, `log()`, `tanh()` and `relu()`.
2. Give `Value` a method `backward()` that sets the calling node's `grad` to 1 and fills in the `grad` of
   every node it depends on by reverse accumulation (lesson 3). It must handle a node used more than once,
   visit every node once, and work on graphs at least 10,000 nodes deep (no recursion).
3. Include a function `grad_check(f, xs)` that compares the gradient from your engine with central
   differences (lesson 1) for a function `f` of a list of floats, and use it to test **every** operation.
   All of them must agree to within $10^{-6}$.
4. Define classes `Neuron`, `Layer` and `MLP`, each callable on a list of inputs and each with a method
   `parameters()` returning a flat list of its `Value`s. Hidden layers use `tanh`; the output neuron is
   linear.
5. Train an `MLP` with sizes `[2, 8, 8, 1]` on `make_moons()` with the **logistic loss**
   $\frac1N\sum_i\ln\big(1 + e^{-y_i s_i}\big)$, where $s_i$ is the network's output for point $i$, plus
   $10^{-3}$ times the sum of the squared parameters. Use full-batch gradient descent with momentum
   (lesson 5) and reach **100% training accuracy** within 100 steps.
6. Print the loss and accuracy every 10 steps, and plot the decision boundary (the curve where the
   output is 0) over the data.

## Leads

**First step.** Before any neural network, get the engine right on a function whose gradient you
already know. Lesson 3's $f(x_1, x_2) = \ln x_1 + x_1x_2 - \sin x_2$ at $(2, 5)$ has gradient
$(5.5, 1.7163)$; start with a `Value` that supports only `+` and `*` and a `backward()`, and test it on
$x_1 x_2 + x_1$ (gradient $(x_2 + 1, x_1)$). Then grow the program one milestone at a time, testing after
each one.

### Milestone 1: nodes that remember

Each operation creates a new `Value` holding its result and, for each input, a pair (input node, local
derivative of the output with respect to that input), evaluated now, at the forward values.

:::hint
This is exactly the `Value` class of lesson 4. For `a * b` the pairs are `(a, b.data)` and
`(b, a.data)`. Store the pairs in a tuple, say `self._parents`. Lifting a plain number to a constant
`Value` in one helper (`o if isinstance(o, Value) else Value(o)`) keeps every operator short, and the
reflected methods `__radd__`, `__rmul__`, `__rsub__` and `__rtruediv__` make `2 * v` and `1 / v` work.
:::

### Milestone 2: the backward pass

Write `backward()`: order the graph so every node comes after its parents, seed the output's `grad`
with 1, and walk the order backwards pushing `node.grad * local` into each parent with `+=`.

:::hint
The recursive depth-first search of lesson 4 is the clearest first version. Then replace it with an
explicit stack of `(node, expanded)` pairs (lesson 4's hard exercise) so that a chain of 10,000
multiplications does not hit Python's recursion limit. A `seen` set of `id(node)` values guarantees
each node is visited once; without it, a graph with many paths takes exponential time.
:::

### Milestone 3: more operations

Add `-`, `/`, unary minus, constant powers, `exp`, `log`, `tanh` and `relu`.

:::hint
You do not need a new local derivative for every operator. Subtraction is `self + (-other)`, unary
minus is `self * -1`, and division is `self * other ** -1`: built from operations that already know
their derivatives, they are automatically right. Only the primitives need a rule: $\frac{d}{du}u^n =
nu^{n-1}$, $\frac{d}{du}e^u = e^u$, $\frac{d}{du}\ln u = 1/u$, $\frac{d}{du}\tanh u = 1 - \tanh^2u$ and
$\frac{d}{du}\mathrm{relu}(u) = 1$ for $u > 0$, else 0. Reuse the output where you can (`exp`, `tanh`).
:::

### Milestone 4: trust, but verify

Write `grad_check(f, xs)`: wrap each float of `xs` in a `Value`, call `f`, run `backward()`, and compare
each `.grad` with a central difference computed by calling `f` on plain floats.

:::hint
For the central difference you need `f` to work on plain floats as well as on `Value`s. Either write
test functions with operators only (`x * y + x ** 2`), or let your helper wrap the perturbed inputs in
`Value`s too and read `.data`. Use $h = 10^{-6}$ and a relative tolerance: compare
$|g_{\text{AD}} - g_{\text{FD}}|$ with $10^{-6}\max(1, |g_{\text{FD}}|)$. Test each operation alone, then
a few long random compositions, and include a node that is used twice. Avoid testing `relu` exactly at
0, where it has no derivative (lesson 4).
:::

### Milestone 5: neurons, layers, networks

A `Neuron` with $n$ inputs holds $n$ weights and a bias, and computes $\tanh(\mathbf{w}^\top\mathbf{x} + b)$
(or just $\mathbf{w}^\top\mathbf{x} + b$ for the output). A `Layer` is a list of neurons applied to the same
input; an `MLP` is a list of layers applied in turn.

:::hint
Initialise weights randomly, for example uniformly in $[-1/\sqrt n, 1/\sqrt n]$, and biases at 0. If every
weight started equal, every neuron in a layer would compute the same thing and receive the same gradient
forever (the symmetry from lesson 6's convexity example), so randomness is essential. Let a layer with a
single neuron return that neuron's output rather than a one-element list; it makes the loss code simpler.
:::

### Milestone 6: the loss and the training loop

Compute the network output $s_i$ for every point, the logistic loss plus the regulariser, call
`backward()`, and update every parameter's `data` with momentum.

:::hint
Two classic bugs live here. First, **reset every `grad` to 0 before each `backward()`**, or gradients
from earlier steps accumulate (lesson 4). Second, update `p.data`, a float, not `p` itself:
`p = p - lr * p.grad` would create a new node and leave the network unchanged. For the loss, compute
$\ln(1 + e^{-m})$ with $m = y_i s_i$ as `((-m).exp() + 1).log()` when $m > 0$ and as
`(m.exp() + 1).log() - m` otherwise; both are the same function, but each avoids overflow on its side.
A learning rate around 0.5 with momentum 0.9 works on this problem; if the loss jumps around, lower it
(lesson 5).
:::

### Milestone 7: see what it learnt

Evaluate the trained network on a grid of points covering the data and draw the contour where the
output is 0.

:::hint
`np.meshgrid` gives the grid. For each grid point call the model on plain floats wrapped as `Value`s and
keep `.data`; a 60 by 60 grid is 3,600 forward passes, which takes a few seconds. Then
`plt.contourf(xx, yy, Z > 0, alpha=0.3)` shades the two regions and `plt.scatter` adds the data on top.
:::

## How to test

Test the engine before you train anything: a network that will not learn is almost always an engine
bug, and an engine bug is easy to find with a gradient check and very hard to find by staring at a loss
curve.

| Test | What to do | Expected |
|---|---|---|
| A known gradient | gradient of $\ln x_1 + x_1x_2$ at $(2, 5)$, which is $(1/x_1 + x_2,\ x_1)$ | $(5.5,\ 2)$ |
| Reuse of a node | `a = Value(3.0); (a * a).backward()` | `a.grad == 6.0` |
| Constants on the left | gradient of `1 / v` and `2 - v` at `v = 4` | $-1/16$ and $-1$ |
| Every operation | `grad_check` on each operation and on random compositions | all agree to $10^{-6}$ |
| Deep graph | 10,000 multiplications by 1.0001 in a loop | no `RecursionError`; `grad` $= 1.0001^{10000}$ |
| Many paths | 40 levels of `y = y * 1 + y * 1` | finishes instantly; `grad` $= 2^{40}$ |
| Zeroing | call `backward()` twice without resetting the `grad`s | gradients come out too large (doubled or worse): so your training loop must reset them |
| One neuron | compare with lesson 3's worked example ($\partial L/\partial w \approx -0.35489$) | agrees |
| Training | 100 steps on `make_moons()` | loss falls below about 0.1; accuracy 100% |
| Generalisation | evaluate on `make_moons(seed=1)`, a fresh sample | accuracy well above 90% |

The last row matters: 100% on the training data only says the network fits *these* 100 points. A fresh
sample from the same distribution tells you whether it learnt the shape of the moons. Module ai-201
studies this properly.

## Stretch goals

* **Adam.** Replace momentum by Adam (lesson 5) and compare how many steps each needs to reach 100%.
  Try learning rates on a log scale for both before you declare a winner.
* **Mini-batches.** Train with random batches of 16 points instead of all 100. Each step is six times
  cheaper; how many *epochs* do you need now? Add a learning-rate schedule.
* **Count the cost.** Count the nodes created in one forward pass and the multiply-adds in one backward
  pass, and check the claim of lesson 3 that the backward pass costs a small constant times the forward
  pass.
* **Draw the graph.** Write `trace(v)` that returns all nodes and edges of a small expression and draws
  them with NetworkX, labelling each node with its operation, `data` and `grad`.
* **Hessian-vector products.** Compute $H\mathbf{v}$ for the loss without forming $H$, as
  $\big(\nabla L(\mathbf{w} + \epsilon\mathbf{v}) - \nabla L(\mathbf{w} - \epsilon\mathbf{v})\big)/(2\epsilon)$
  using your engine for the gradients, and use it to estimate the sharpest curvature (the largest
  eigenvalue of $H$) by power iteration. Lesson 5 says the stable learning rate is about $2/\lambda_{\max}$:
  test that prediction on your network.

:::challenge Build your own
You now own every idea behind a deep-learning framework. Here are directions to take them further,
from engineering to open research. Each has a concrete first step.

1. **Tensors instead of scalars.** Your engine creates one node per multiplication, which is why it is
   slow. Real frameworks have one node per *array* operation, with VJP rules such as $\bar A = \bar C B^\top$,
   $\bar B = A^\top\bar C$ for $C = AB$ (lesson 4). *Lead:* write a `Tensor` class wrapping a NumPy array with
   `@`, `+` (with broadcasting), `tanh`, `sum` and `mean`; the subtle part is broadcasting, whose VJP sums the
   adjoint over the broadcast axes ("unbroadcasting"). Check each rule with a gradient check, then train
   logistic regression and an MLP on the 8 by 8 handwritten **digits** dataset from scikit-learn (1,797
   images) and compare speed with your scalar engine. Read the source of the small library tinygrad and the
   JAX documentation's "Autodidax" tutorial, which builds JAX's core from scratch.
2. **Forward over reverse.** Make the stretch-goal Hessian-vector product exact: run forward mode (dual
   numbers, lesson 4) *through* your reverse-mode engine, so that each `Value`'s data is itself a dual
   number. *Lead:* read Pearlmutter's paper *Fast Exact Multiplication by the Hessian* (1994), then implement
   a Newton-CG optimiser (conjugate gradients using only $H\mathbf{v}$) and compare it with momentum on a
   small regression problem; watch out for perturbation confusion (lesson 4).
3. **Memory for time: checkpointing.** Reverse mode stores every intermediate value. *Lead:* build a chain
   of 10,000 `tanh` layers, store only every 100th value in the forward pass, and recompute each segment
   during the backward pass; measure peak node count before and after. Then read Chen, Xu, Zhang and
   Guestrin, *Training Deep Nets with Sublinear Memory Cost* (2016), and Griewank and Walther's "revolve"
   schedule in *Evaluating Derivatives*, which is provably optimal for chains.
4. **Differentiating through a simulation.** Write a small physics simulation (a projectile with air drag,
   stepped 200 times with Euler's method) using `Value`s, and use gradient descent on the launch angle and
   speed to hit a target. *Lead:* start with no drag, where you can check the answer by hand. Differentiable
   simulation is an active research area; the paper *DiffTaichi: Differentiable Programming for Physical
   Simulation* (Hu and others, 2020) shows how far it goes.
5. **Implicit differentiation.** Some functions are defined as the solution of an optimisation problem, such
   as the ridge-regression weights $\mathbf{w}^\star(\lambda) = (X^\top X + \lambda I)^{-1}X^\top\mathbf{y}$. You
   can differentiate the solution without differentiating through the solver, using the optimality
   condition (lesson 6): here $\frac{d\mathbf{w}^\star}{d\lambda} = -(X^\top X + \lambda I)^{-1}\mathbf{w}^\star$.
   *Lead:* verify that formula against your engine unrolled through 500 steps of gradient descent, then use
   it to tune $\lambda$ by gradient descent on a validation loss. Read Blondel and others, *Efficient and
   Modular Implicit Differentiation* (2022), and for the continuous-time version of the same idea, Chen,
   Rubanova, Bettencourt and Duvenaud, *Neural Ordinary Differential Equations* (2018).
:::

## Reference solution

Only open this after you have a working engine of your own. Compare the structure with yours rather
than the details; there are many good designs.

:::solution Show a reference solution
```python
import math
import random
import numpy as np
import matplotlib.pyplot as plt

# ---------------------------------------------------------------- the engine
class Value:
    """A scalar node in a computational graph, for reverse-mode autodiff."""
    def __init__(self, data, parents=()):
        self.data = float(data)
        self.grad = 0.0
        self._parents = parents            # pairs (parent node, local derivative)

    @staticmethod
    def lift(o):
        return o if isinstance(o, Value) else Value(o)

    # primitives: each records its local derivatives
    def __add__(self, o):
        o = Value.lift(o)
        return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    def __mul__(self, o):
        o = Value.lift(o)
        return Value(self.data * o.data, ((self, o.data), (o, self.data)))
    def __pow__(self, n):
        assert isinstance(n, (int, float)), "only constant exponents"
        return Value(self.data ** n, ((self, n * self.data ** (n - 1)),))
    def exp(self):
        e = math.exp(self.data)
        return Value(e, ((self, e),))
    def log(self):
        return Value(math.log(self.data), ((self, 1.0 / self.data),))
    def tanh(self):
        t = math.tanh(self.data)
        return Value(t, ((self, 1.0 - t * t),))
    def relu(self):
        return Value(max(self.data, 0.0), ((self, 1.0 if self.data > 0 else 0.0),))

    # everything else is built from the primitives
    def __neg__(self):              return self * -1.0
    def __sub__(self, o):           return self + (-Value.lift(o))
    def __truediv__(self, o):       return self * Value.lift(o) ** -1
    __radd__ = __add__
    __rmul__ = __mul__
    def __rsub__(self, o):          return Value.lift(o) - self
    def __rtruediv__(self, o):      return Value.lift(o) / self

    def backward(self):
        # iterative depth-first search: parents before children, each node once
        order, seen, stack = [], set(), [(self, False)]
        while stack:
            node, expanded = stack.pop()
            if expanded:
                order.append(node)
                continue
            if id(node) in seen:
                continue
            seen.add(id(node))
            stack.append((node, True))
            for p, _ in node._parents:
                if id(p) not in seen:
                    stack.append((p, False))
        self.grad = 1.0
        for node in reversed(order):       # children before parents
            for p, d in node._parents:
                p.grad += node.grad * d    # += : fan-out adds up

    def __repr__(self):
        return f"Value(data={self.data:.6g}, grad={self.grad:.6g})"


def grad_check(f, xs, h=1e-6, tol=1e-6):
    """Compare reverse-mode gradients of f with central differences. Returns the worst error."""
    vs = [Value(x) for x in xs]
    f(vs).backward()
    worst = 0.0
    for i in range(len(xs)):
        up = [Value(x + (h if j == i else 0.0)) for j, x in enumerate(xs)]
        dn = [Value(x - (h if j == i else 0.0)) for j, x in enumerate(xs)]
        fd = (f(up).data - f(dn).data) / (2 * h)
        err = abs(vs[i].grad - fd) / max(1.0, abs(fd))
        worst = max(worst, err)
    assert worst < tol, f"gradient check failed: relative error {worst:.2e}"
    return worst


# ---------------------------------------------------------------- the network
class Neuron:
    def __init__(self, n_in, act=True):
        s = 1 / math.sqrt(n_in)
        self.w = [Value(random.uniform(-s, s)) for _ in range(n_in)]
        self.b = Value(0.0)
        self.act = act
    def __call__(self, x):
        z = self.b
        for wi, xi in zip(self.w, x):
            z = z + wi * xi
        return z.tanh() if self.act else z
    def parameters(self):
        return self.w + [self.b]

class Layer:
    def __init__(self, n_in, n_out, act=True):
        self.neurons = [Neuron(n_in, act) for _ in range(n_out)]
    def __call__(self, x):
        out = [n(x) for n in self.neurons]
        return out[0] if len(out) == 1 else out
    def parameters(self):
        return [p for n in self.neurons for p in n.parameters()]

class MLP:
    def __init__(self, sizes):
        self.layers = [Layer(sizes[i], sizes[i + 1], act=(i < len(sizes) - 2))
                       for i in range(len(sizes) - 1)]
    def __call__(self, x):
        for layer in self.layers:
            x = layer(x)
        return x
    def parameters(self):
        return [p for layer in self.layers for p in layer.parameters()]


# ---------------------------------------------------------------- data, loss, training
def make_moons(n=100, noise=0.1, seed=0):
    rng = np.random.default_rng(seed)
    m = n // 2
    t1, t2 = rng.uniform(0, np.pi, m), rng.uniform(0, np.pi, n - m)
    X = np.vstack([np.column_stack([np.cos(t1), np.sin(t1)]),
                   np.column_stack([1 - np.cos(t2), 0.5 - np.sin(t2)])])
    X += noise * rng.normal(size=X.shape)
    y = np.concatenate([np.ones(m), -np.ones(n - m)])
    return X, y

def logistic(margin):
    """ln(1 + e^(-margin)), computed without overflow."""
    if margin.data > 0:
        return ((-margin).exp() + 1).log()
    return (margin.exp() + 1).log() - margin

def loss_and_accuracy(model, X, y, alpha=1e-3):
    total, correct = Value(0.0), 0
    for xi, yi in zip(X, y):
        s = model([Value(v) for v in xi])
        total = total + logistic(s * float(yi))
        correct += int((s.data > 0) == (yi > 0))
    reg = Value(0.0)
    for p in model.parameters():
        reg = reg + p * p
    return total / len(X) + alpha * reg, correct / len(X)

def accuracy(model, X, y):
    return np.mean([(model([Value(v) for v in xi]).data > 0) == (yi > 0) for xi, yi in zip(X, y)])


if __name__ == "__main__":
    # 1. test the engine
    a = Value(3.0); (a * a).backward(); assert a.grad == 6.0
    x = Value(1.0); z = x
    for _ in range(10000):
        z = z * 1.0001
    z.backward(); assert abs(x.grad / 1.0001 ** 10000 - 1) < 1e-9
    tests = {
        "add/mul": lambda v: v[0] * v[1] + v[0],
        "sub/div": lambda v: (v[0] - v[1]) / (v[1] + 3) + 1 / v[0] - (2 - v[1]),
        "pow":     lambda v: v[0] ** 3 + v[1] ** -2 + v[0] ** 0.5,
        "exp/log": lambda v: (v[0] * v[1]).exp() + (v[0] + v[1] ** 2).log(),
        "tanh":    lambda v: (v[0] * 2 - v[1]).tanh() * v[1],
        "relu":    lambda v: (v[0] - v[1]).relu() + (v[1] - 4).relu(),
        "mixture": lambda v: ((v[0] * v[1]).tanh() + v[0] ** 2 / (1 + (-v[1]).exp())).log(),
    }
    for name, f in tests.items():
        print(f"grad check {name:8s}: worst relative error {grad_check(f, [1.3, 0.7]):.1e}")

    # 2. train
    X, y = make_moons()
    random.seed(0)
    model = MLP([2, 8, 8, 1])
    params = model.parameters()
    velocity = [0.0] * len(params)
    lr, beta = 0.5, 0.9
    for step in range(100):
        loss, acc = loss_and_accuracy(model, X, y)
        for p in params:
            p.grad = 0.0                   # reset before every backward pass
        loss.backward()
        for i, p in enumerate(params):     # heavy-ball momentum, lesson 5
            velocity[i] = beta * velocity[i] + p.grad
            p.data -= lr * velocity[i]
        if step % 10 == 0 or step == 99:
            print(f"step {step:3d}: loss {loss.data:.4f}, accuracy {acc:.2f}")
    Xt, yt = make_moons(seed=1)
    print("accuracy on a fresh sample:", accuracy(model, Xt, yt))

    # 3. the decision boundary
    xx, yy = np.meshgrid(np.linspace(-1.5, 2.5, 60), np.linspace(-1.0, 1.5, 60))
    Z = np.array([model([Value(u), Value(v)]).data for u, v in zip(xx.ravel(), yy.ravel())])
    plt.contourf(xx, yy, Z.reshape(xx.shape) > 0, alpha=0.3, cmap="coolwarm")
    plt.scatter(X[:, 0], X[:, 1], c=y, cmap="coolwarm", edgecolors="k")
    plt.title("Decision boundary learnt by the tiny engine")
    plt.show()
```

How it fits together:

* **Only seven primitives know a derivative** (`+`, `*`, `**`, `exp`, `log`, `tanh`, `relu`). Subtraction,
  negation and division are compositions of them, so their gradients are right for free, and there are
  fewer places for a bug to hide.
* **`backward()` is lesson 3's reverse accumulation** with lesson 4's iterative ordering: an explicit stack
  instead of recursion, a `seen` set so each node is processed once, and `+=` for fan-out.
* **`grad_check` is lesson 1's central difference.** It perturbs one input at a time, uses a relative
  tolerance, and is run on every primitive and on compositions before any training happens.
* **The training loop is lesson 5's heavy-ball method.** Gradients are reset before each backward pass,
  and updates change `p.data`, the float inside each parameter, so the graph is rebuilt from the updated
  parameters on the next step.
* **The loss is convex in the network's output but not in its weights** (lesson 6), so the result depends
  on the random initialisation. With `random.seed(0)` it reaches 100% training accuracy at about step 70,
  with a final loss near 0.074, and also classifies a fresh sample perfectly; try a few seeds and you will
  see differences in the loss curve.
* Training takes several seconds, nearly all of it creating and walking tens of thousands of scalar nodes
  per step. That cost is the motivation for the "Tensors instead of scalars" challenge.
:::
