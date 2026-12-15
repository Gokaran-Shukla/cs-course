---
title: "The chain rule and computational graphs"
minutes: 80
objectives:
  - "Apply the chain rule to long compositions and to functions of several variables"
  - "Express the derivative of a composition as a product of Jacobians"
  - "Draw a computational graph for an expression and compute its gradient by summing over paths"
  - "Run backpropagation by hand, accumulating adjoints from the output back to the inputs"
  - "Explain why reverse accumulation is far cheaper than forward accumulation when there are many inputs and one output"
---

A neural network is a long chain of simple functions: multiply by a matrix, add a bias, apply
$\tanh$, multiply by another matrix, and so on, ending in a single number, the loss. To train it
you need the derivative of that number with respect to a weight buried in the first layer, and you
need it for *every* weight, millions of them, at every training step. Writing out a formula is
hopeless and finite differences would need millions of extra passes. Yet frameworks get all of
these derivatives in roughly the time it takes to compute the loss twice. The trick is the
**chain rule**, applied to a **computational graph** in the right order. This lesson is about that
order.

## The chain rule as a product of rates

In lesson 1 you met the one-variable chain rule: if $y = g(x)$ and $z = f(y)$, then

$$
\frac{dz}{dx} = \frac{dz}{dy} \cdot \frac{dy}{dx} = f'(g(x))\, g'(x).
$$

The reason is the linear approximation. A small change $\Delta x$ makes $y$ change by about
$g'(x)\Delta x$, and that change in $y$ makes $z$ change by about $f'(y)$ times as much. Linear
approximations compose by multiplying their slopes.

For a longer chain $x \to v_1 \to v_2 \to \dots \to v_k = z$, the same argument repeats: the
derivative is the **product of the local derivatives** along the chain,

$$
\frac{dz}{dx} = \frac{dv_k}{dv_{k-1}} \cdots \frac{dv_2}{dv_1}\,\frac{dv_1}{dx}.
$$

For $z = e^{\sin(x^2)}$, the chain is $v_1 = x^2$, $v_2 = \sin v_1$, $z = e^{v_2}$, with local
derivatives $2x$, $\cos v_1$ and $e^{v_2}$:

```python run
import math

x = 1.3
v1 = x * x;  v2 = math.sin(v1);  z = math.exp(v2)          # forward: compute the values
local = [2 * x, math.cos(v1), math.exp(v2)]                  # one local derivative per step
dz_dx = local[0] * local[1] * local[2]
h = 1e-6
numeric = (math.exp(math.sin((x + h)**2)) - math.exp(math.sin((x - h)**2))) / (2 * h)
print("chain rule:", dz_dx, "  numerical:", numeric)
```

Notice the two phases: first compute the **values** $v_1, v_2, z$, then use those values in the
local derivatives. Every method in this lesson and the next has that shape.

## The multivariable chain rule

Now let $z = f(x, y)$, where both $x$ and $y$ depend on a time $t$. A small change $\Delta t$ moves
$x$ by about $x'(t)\Delta t$ and $y$ by about $y'(t)\Delta t$, and by the gradient's linear
approximation (lesson 2) the two effects on $z$ **add**:

$$
\frac{dz}{dt} = \frac{\partial f}{\partial x}\frac{dx}{dt} + \frac{\partial f}{\partial y}\frac{dy}{dt}.
$$

One product for each route from $t$ to $z$, then a sum over the routes. For example, a drone flies
the circle $x = \cos t$, $y = \sin t$ over terrain of height $z = x^2 y$. Its rate of climb is

$$
\frac{dz}{dt} = 2xy \cdot (-\sin t) + x^2 \cdot \cos t = -2\cos t \sin^2 t + \cos^3 t.
$$

The general form uses Jacobians. If $\mathbf{G} : \mathbb{R}^n \to \mathbb{R}^m$ and
$\mathbf{F} : \mathbb{R}^m \to \mathbb{R}^p$, the composition $\mathbf{F} \circ \mathbf{G}$ has
Jacobian

$$
J_{\mathbf{F} \circ \mathbf{G}}(\mathbf{x}) = J_{\mathbf{F}}\big(\mathbf{G}(\mathbf{x})\big)\, J_{\mathbf{G}}(\mathbf{x}),
$$

a $(p \times m)(m \times n) = p \times n$ matrix product. This is the chain rule in its cleanest
form: **the Jacobian of a composition is the product of the Jacobians**, just as the composition of
two linear maps is the product of their matrices (math-221). The sum over routes is hidden inside
the matrix multiplication: entry $(i, j)$ of the product is $\sum_k \frac{\partial F_i}{\partial y_k}
\frac{\partial y_k}{\partial x_j}$, one term per intermediate variable $y_k$.

```python run
import numpy as np

def num_jacobian(F, x, h=1e-6):
    return np.column_stack([(F(x + e) - F(x - e)) / (2 * h) for e in np.eye(len(x)) * h])

G = lambda v: np.array([v[0] * v[1], v[0] + v[1], np.sin(v[1])])     # R^2 -> R^3
F = lambda u: np.array([u[0] + u[1] * u[2], np.exp(u[0])])           # R^3 -> R^2
x = np.array([0.5, -1.2])

product = num_jacobian(F, G(x)) @ num_jacobian(G, x)                 # J_F(G(x)) J_G(x)
direct = num_jacobian(lambda v: F(G(v)), x)
print("J_F J_G =\n", product.round(6))
print("J of the composition =\n", direct.round(6))
```

The two matrices agree. Notice the shapes: $2 \times 3$ times $3 \times 2$.

:::example The gradient of one neuron
**Problem.** A single artificial neuron computes $a = \sigma(wx + b)$ with the **sigmoid**
$\sigma(z) = \frac{1}{1 + e^{-z}}$, and is scored by the squared error $L = (a - y)^2$. For
$x = 2$, $y = 1$, $w = 0.5$, $b = -0.5$, find $\frac{\partial L}{\partial w}$ and
$\frac{\partial L}{\partial b}$.

**Plan.** The chain is $(w, b) \to z = wx + b \to a = \sigma(z) \to L$. A useful fact:
$\sigma'(z) = \sigma(z)\big(1 - \sigma(z)\big)$ (differentiate $(1 + e^{-z})^{-1}$ with the chain rule
and simplify). Compute the values forwards, then multiply local derivatives.

**Solution.**

1. Forward: $z = 0.5 \cdot 2 - 0.5 = 0.5$, $a = \sigma(0.5) \approx 0.62246$,
   $L = (0.62246 - 1)^2 \approx 0.14254$.
2. $\frac{\partial L}{\partial a} = 2(a - y) \approx -0.75508$.
3. $\frac{\partial a}{\partial z} = a(1 - a) \approx 0.23500$, so
   $\frac{\partial L}{\partial z} \approx -0.75508 \times 0.23500 \approx -0.17745$.
4. $\frac{\partial z}{\partial w} = x = 2$ and $\frac{\partial z}{\partial b} = 1$, so
   $\frac{\partial L}{\partial w} \approx -0.35489$ and $\frac{\partial L}{\partial b} \approx -0.17745$.

```python run
import math
sig = lambda z: 1 / (1 + math.exp(-z))
L = lambda w, b: (sig(w * 2 + b) - 1) ** 2

z = 0.5 * 2 - 0.5; a = sig(z)
dL_dz = 2 * (a - 1) * a * (1 - a)
print("chain rule:  dL/dw =", dL_dz * 2, "  dL/db =", dL_dz)
h = 1e-6
print("numerical:   dL/dw =", (L(0.5 + h, -0.5) - L(0.5 - h, -0.5)) / (2 * h),
      "  dL/db =", (L(0.5, -0.5 + h) - L(0.5, -0.5 - h)) / (2 * h))
```

**Check.** The numerical derivatives agree. Both are negative, so increasing $w$ or $b$ would
decrease the loss: the neuron's output 0.62 is below the target 1 and should go up. Notice that
$\frac{\partial L}{\partial z}$ was computed once and **reused** for both parameters. That reuse is the
seed of backpropagation.
:::

## Computational graphs

Any formula a computer evaluates is broken into elementary operations, each with a simple known
derivative. Writing them out one per line, with a name for every intermediate value, gives an
**evaluation trace** (also called a **Wengert list**). Drawing each value as a node, with an arrow from
every input of an operation to its output, gives a **computational graph**: a directed acyclic graph
(DAG) with the inputs as sources and the result as the sink.

Take the function used in the well-known survey *Automatic differentiation in machine learning* by
Baydin, Pearlmutter, Radul and Siskind:

$$
f(x_1, x_2) = \ln x_1 + x_1 x_2 - \sin x_2, \quad \text{at } (x_1, x_2) = (2, 5).
$$

| Node | Operation | Value at $(2, 5)$ | Local partial derivatives |
|---|---|---|---|
| $v_1$ | $\ln x_1$ | $0.6931$ | $\partial v_1/\partial x_1 = 1/x_1 = 0.5$ |
| $v_2$ | $x_1 x_2$ | $10$ | $\partial v_2/\partial x_1 = x_2 = 5$, $\;\partial v_2/\partial x_2 = x_1 = 2$ |
| $v_3$ | $\sin x_2$ | $-0.9589$ | $\partial v_3/\partial x_2 = \cos x_2 = 0.2837$ |
| $v_4$ | $v_1 + v_2$ | $10.6931$ | $\partial v_4/\partial v_1 = 1$, $\;\partial v_4/\partial v_2 = 1$ |
| $f = v_5$ | $v_4 - v_3$ | $11.6521$ | $\partial v_5/\partial v_4 = 1$, $\;\partial v_5/\partial v_3 = -1$ |

```text
 x1 ──┬──────────────► v1 = ln x1 ──┐
      │                             ├──► v4 = v1 + v2 ──┐
      └──┐                          │                   ├──► v5 = v4 - v3 = f
         ├──► v2 = x1 * x2 ─────────┘                   │
      ┌──┘                                              │
 x2 ──┴──────────────► v3 = sin x2 ─────────────────────┘
```

Label every edge with its local partial derivative. Then the multivariable chain rule says:

:::important The path rule
$\frac{\partial f}{\partial x_i}$ is the **sum, over every path** from $x_i$ to $f$ in the graph, of the
**product of the local derivatives** along that path.
:::

From $x_1$ there are two paths: $x_1 \to v_1 \to v_4 \to v_5$ with product $0.5 \cdot 1 \cdot 1$,
and $x_1 \to v_2 \to v_4 \to v_5$ with product $5 \cdot 1 \cdot 1$. So
$\frac{\partial f}{\partial x_1} = 5.5$. From $x_2$: through $v_2$ gives $2 \cdot 1 \cdot 1$, through
$v_3$ gives $0.2837 \cdot (-1)$, so $\frac{\partial f}{\partial x_2} = 1.7163$. Check by hand:
$\frac{\partial f}{\partial x_1} = \frac{1}{x_1} + x_2 = 5.5$ and $\frac{\partial f}{\partial x_2} =
x_1 - \cos x_2 = 1.7163$.

The path rule is correct, but enumerating paths is a terrible algorithm: in a graph of depth $d$
where each layer connects to the next in two ways, there are $2^d$ paths. The paths share
sub-paths, though, so we can factor the sum, exactly like computing $ab + ac$ as $a(b + c)$. There
are two natural ways to factor it: start from the inputs, or start from the output.

## Backpropagation: accumulating from the output

Define the **adjoint** of a node $v$ as the derivative of the final output with respect to it,

$$
\bar v = \frac{\partial f}{\partial v}.
$$

The adjoint of the output is $\bar f = 1$. If $v$ feeds into nodes $w_1, \dots, w_k$ (its
**children**), every path from $v$ to $f$ goes through exactly one of them, so

$$
\bar v = \sum_{j} \bar w_j \, \frac{\partial w_j}{\partial v}.
$$

That is the whole algorithm, called **reverse accumulation** or, for neural networks,
**backpropagation**:

1. **Forward pass.** Evaluate the graph in order, storing every intermediate value.
2. **Backward pass.** Set $\bar f = 1$ and every other adjoint to 0. Visit the nodes in *reverse*
   order. At each node $w$, for each input $v$ of $w$, add $\bar w \cdot \frac{\partial w}{\partial v}$
   to $\bar v$.
3. The adjoints of the input nodes are the gradient.

When a value feeds into several nodes (it **fans out**), its adjoint receives several contributions,
and they **add**. Forgetting to add (overwriting instead) is the classic backpropagation bug.

:::example Backpropagation by hand
**Problem.** Compute $\nabla f(2, 5)$ for $f = \ln x_1 + x_1 x_2 - \sin x_2$ by reverse accumulation.

**Plan.** Use the stored values from the table, start with $\bar v_5 = 1$, and walk backwards
through the nodes $v_5, v_4, v_3, v_2, v_1$.

**Solution.**

1. $\bar v_5 = 1$.
2. Node $v_5 = v_4 - v_3$: $\bar v_4 \mathrel{+}= 1 \cdot 1 = 1$ and $\bar v_3 \mathrel{+}= 1 \cdot (-1) = -1$.
3. Node $v_4 = v_1 + v_2$: $\bar v_1 \mathrel{+}= 1$, $\bar v_2 \mathrel{+}= 1$.
4. Node $v_3 = \sin x_2$: $\bar x_2 \mathrel{+}= \bar v_3 \cos x_2 = -1 \times 0.2837 = -0.2837$.
5. Node $v_2 = x_1 x_2$: $\bar x_1 \mathrel{+}= \bar v_2 \cdot x_2 = 5$ and
   $\bar x_2 \mathrel{+}= \bar v_2 \cdot x_1 = 2$, so now $\bar x_2 = 1.7163$.
6. Node $v_1 = \ln x_1$: $\bar x_1 \mathrel{+}= \bar v_1 / x_1 = 0.5$, so $\bar x_1 = 5.5$.

```python run
import math
x1, x2 = 2.0, 5.0
# forward pass: store every value
v1 = math.log(x1); v2 = x1 * x2; v3 = math.sin(x2); v4 = v1 + v2; v5 = v4 - v3
# backward pass: adjoints, visiting nodes in reverse order
b = {name: 0.0 for name in ["x1", "x2", "v1", "v2", "v3", "v4", "v5"]}
b["v5"] = 1.0
b["v4"] += b["v5"] * 1;   b["v3"] += b["v5"] * -1           # v5 = v4 - v3
b["v1"] += b["v4"] * 1;   b["v2"] += b["v4"] * 1            # v4 = v1 + v2
b["x2"] += b["v3"] * math.cos(x2)                            # v3 = sin x2
b["x1"] += b["v2"] * x2;  b["x2"] += b["v2"] * x1            # v2 = x1 * x2
b["x1"] += b["v1"] / x1                                      # v1 = ln x1
print("f =", v5)
print("gradient by backprop:", b["x1"], b["x2"])
print("by hand formulas:   ", 1 / x1 + x2, x1 - math.cos(x2))
```

**Check.** $(5.5, 1.7163)$ matches the hand-derived formulas. Note that $x_1$ and $x_2$ each fan out
to two nodes, and their adjoints collected two contributions each.
:::

The backward pass did one small multiply-add per edge of the graph, about as much work as the
forward pass, and it produced the derivatives with respect to **all** inputs at once. That is why
it scales to networks with billions of parameters.

## Forward or reverse? The order of a matrix product

There is another way to factor the path sum: start at one input and push derivatives *forwards*.
Define the **tangent** $\dot v = \frac{\partial v}{\partial x_1}$ for every node. Then $\dot x_1 = 1$,
$\dot x_2 = 0$, and each node computes $\dot w = \sum_v \frac{\partial w}{\partial v}\dot v$ from its
inputs as soon as it is evaluated. One forward sweep gives $\frac{\partial f}{\partial x_1}$; you need
a second sweep, seeded with $\dot x_2 = 1$, to get $\frac{\partial f}{\partial x_2}$. This is
**forward accumulation**, and lesson 4 implements it with dual numbers.

Both orders compute the same chain-rule product. Write a function as a chain of maps
$\mathbb{R}^{n_0} \to \mathbb{R}^{n_1} \to \dots \to \mathbb{R}^{n_k}$ with Jacobians $J_1, \dots, J_k$, where
$J_i$ is $n_i \times n_{i-1}$. The full Jacobian is

$$
J = J_k \, J_{k-1} \cdots J_2 \, J_1.
$$

Matrix multiplication is associative, so you may multiply in any order, but the cost differs.
Multiplying an $a \times b$ matrix by a $b \times c$ one takes $abc$ multiplications.

* **Forward accumulation** multiplies from the right: $J_2 J_1$ first, then $J_3 (J_2 J_1)$, and so
  on. Every intermediate product has $n_0$ columns, one per input.
* **Reverse accumulation** multiplies from the left: $J_k J_{k-1}$ first, then $(J_k J_{k-1}) J_{k-2}$.
  Every intermediate product has $n_k$ rows, one per output.

For a loss function, $n_k = 1$. Then reverse accumulation only ever multiplies a **row vector** by a
matrix, while forward accumulation multiplies full matrices:

```python run
def chain_cost(dims, mode):
    """Multiplications to form J_k ... J_1 for maps R^dims[0] -> ... -> R^dims[-1]."""
    k = len(dims) - 1
    cost = 0
    if mode == "forward":                  # (J_k (... (J_3 (J_2 J_1))))
        for i in range(2, k + 1):
            cost += dims[i] * dims[i - 1] * dims[0]
    else:                                  # ((((J_k J_{k-1}) J_{k-2}) ...) J_1)
        for i in range(k - 1, 0, -1):
            cost += dims[k] * dims[i] * dims[i - 1]
    return cost

loss_net = [1000, 1000, 1000, 1]          # 1000 inputs, two hidden layers, one output
for mode in ("forward", "reverse"):
    print(f"{mode:8s}: {chain_cost(loss_net, mode):>14,} multiplications")
```

About a billion against two million: reverse accumulation is 500 times cheaper here. Flip the
shapes (one input, a thousand outputs, such as a simulation driven by one parameter) and forward
accumulation wins by the same factor. The rule of thumb:

| Shape of $f : \mathbb{R}^n \to \mathbb{R}^m$ | Cheaper mode | Cost of the full Jacobian |
|---|---|---|
| $n \gg m$, especially $m = 1$ (a loss) | reverse | $m$ backward passes |
| $n \ll m$ | forward | $n$ forward passes |

For a scalar loss, reverse mode delivers the entire gradient for a small constant multiple of the
cost of evaluating $f$ itself, whatever the number of inputs. This result is sometimes called the
**cheap gradient principle** (Baur and Strassen proved a version of it for arithmetic circuits in
1983; Griewank and Walther's book *Evaluating Derivatives* gives the general bound). The price is
memory: the backward pass needs every value from the forward pass, so they must all be stored.

:::warning Common mistakes
1. **Evaluating a local derivative at the wrong point.** In $f(g(x))$, $f'$ is evaluated at $g(x)$,
   not at $x$. In a graph, every local derivative uses the stored forward value of its own inputs.
2. **Overwriting instead of adding adjoints.** A node that fans out receives one contribution per
   child. Use `+=`, and start every adjoint at zero.
3. **Wrong visiting order.** A node's adjoint is complete only after *all* its children have been
   processed. Reverse topological order guarantees that; an arbitrary order does not.
4. **Dropping a route in the multivariable chain rule.** $\frac{dz}{dt}$ needs one term per
   intermediate variable that depends on $t$.
5. **Multiplying Jacobians in the wrong shape order.** $J_{\mathbf{F}\circ\mathbf{G}} = J_{\mathbf{F}}
   J_{\mathbf{G}}$, outer first. Check that the inner dimensions match.
6. **Thinking forward and reverse give different answers.** They compute the same product in a
   different order; only the cost differs (and the round-off, very slightly).
:::

:::quiz Quick check
- q: 'Let $z = x^2 + y$, with $x = 3t$ and $y = t^2$. What is $dz/dt$ at $t = 1$?'
  options: ['$6$', '$18$', '$20$', '$8$']
  answer: C
  solution: |
    1. Routes: through $x$, $\frac{\partial z}{\partial x}\frac{dx}{dt} = 2x \cdot 3$; through $y$, $\frac{\partial z}{\partial y}\frac{dy}{dt} = 1 \cdot 2t$.
    2. At $t = 1$: $x = 3$, so $6 \cdot 3 + 2 = 20$: **C**.
    3. A uses $\partial z/\partial x$ alone; B forgets the route through $y$; D forgets the factor $dx/dt = 3$ and uses $2x + 2t$.
- q: 'In a computational graph, the node $v$ feeds into three other nodes with adjoints $2$, $-1$ and $4$, and local derivatives $\partial w_j / \partial v$ of $1$, $3$ and $0.5$. What is $\bar v$?'
  options: ['$1$', '$5$', '$2$', '$-8$']
  answer: A
  solution: |
    1. $\bar v = \sum_j \bar w_j \frac{\partial w_j}{\partial v} = 2 \cdot 1 + (-1) \cdot 3 + 4 \cdot 0.5$.
    2. That is $2 - 3 + 2 = 1$: **A**.
    3. B adds the adjoints without the local derivatives. C keeps only the last contribution, as if each one overwrote the previous. D multiplies the three adjoints together ($2 \cdot (-1) \cdot 4$) instead of summing adjoint-times-local-derivative products.
- q: 'For $f : \mathbb{R}^{10^6} \to \mathbb{R}$ (a loss with a million parameters), which statement is right?'
  options: ['Forward accumulation gets the gradient in one pass', 'Reverse accumulation gets the gradient in one backward pass, after one forward pass', 'Both need a million passes', 'Neither can compute it exactly']
  answer: B
  solution: |
    1. Reverse accumulation seeds $\bar f = 1$ and produces the adjoints of all inputs in one backward sweep: **B**.
    2. A is wrong: forward accumulation produces the derivative for one input direction per pass, so it needs $10^6$ passes.
    3. C is wrong for reverse mode, and D is wrong: both modes are exact up to floating-point round-off.
- q: 'Which statements are true? Select all that apply.'
  type: multi
  options: ['The Jacobian of $\mathbf{F} \circ \mathbf{G}$ is $J_{\mathbf{F}}(\mathbf{G}(\mathbf{x}))\,J_{\mathbf{G}}(\mathbf{x})$', 'The path rule sums, over paths, the product of local derivatives', 'Backpropagation needs the values computed in the forward pass', 'Reverse accumulation is always cheaper than forward accumulation']
  answer: [A, B, C]
  solution: |
    1. A is the multivariable chain rule in Jacobian form.
    2. B is the path rule.
    3. C is true: local derivatives such as $\cos x_2$ or $a(1 - a)$ need the forward values, which is why backpropagation costs memory.
    4. D is false: with few inputs and many outputs, forward accumulation is cheaper.
    5. So the answer is **A, B and C**.
:::

## Exercises

:::exercise [easy] A three-link chain
Write `dfdx(x)` returning the derivative of $f(x) = e^{\sin(x^2)}$ using the chain rule (no finite
differences).

```python starter
import math

def dfdx(x):
    # your code here
    pass
```

```python tests
import math
f = lambda x: math.exp(math.sin(x * x))
for x in [0.0, 0.7, 1.3, -2.1]:
    num = (f(x + 1e-6) - f(x - 1e-6)) / 2e-6
    assert abs(dfdx(x) - num) < 1e-6, f"wrong at x = {x}: {dfdx(x)} vs {num}"
```

:::solution
```python
import math

def dfdx(x):
    v1 = x * x
    v2 = math.sin(v1)
    return math.exp(v2) * math.cos(v1) * 2 * x
```
The chain is $x \to v_1 = x^2 \to v_2 = \sin v_1 \to e^{v_2}$, with local derivatives $2x$,
$\cos v_1$ and $e^{v_2}$; the derivative is their product, each evaluated at the stored forward value.
:::
:::

:::exercise [easy] The climbing drone
A drone flies $x = \cos t$, $y = \sin t$ over terrain of height $z = x^2 y$. Write `dz_dt(t)` using
the multivariable chain rule: compute the two partial derivatives of $z$ and the two derivatives of
the path, then combine them.

```python starter
import math

def dz_dt(t):
    # your code here
    pass
```

```python tests
import math
z = lambda t: math.cos(t) ** 2 * math.sin(t)
for t in [0.0, 0.5, 2.0, 4.0]:
    num = (z(t + 1e-6) - z(t - 1e-6)) / 2e-6
    assert abs(dz_dt(t) - num) < 1e-7, f"wrong at t = {t}"
assert abs(dz_dt(0.0) - 1.0) < 1e-12, "at t = 0 the climb rate is 1"
```

:::solution
```python
import math

def dz_dt(t):
    x, y = math.cos(t), math.sin(t)
    dz_dx, dz_dy = 2 * x * y, x * x
    dx_dt, dy_dt = -math.sin(t), math.cos(t)
    return dz_dx * dx_dt + dz_dy * dy_dt
```
There are two routes from $t$ to $z$, one through $x$ and one through $y$; each contributes
(partial of $z$) times (rate of that variable), and the contributions add. At $t = 0$ the drone is at
$(1, 0)$ heading north, where the terrain rises at rate $x^2 = 1$.
:::
:::

:::exercise [medium] Gradient of a neuron
A neuron with weight vector $\mathbf{w}$ and bias $b$ computes $a = \sigma(\mathbf{w}^\top \mathbf{x} + b)$
and has loss $L = (a - y)^2$. Write `neuron_grad(w, b, x, y)` that returns the pair
`(dL_dw, dL_db)` where `dL_dw` is a NumPy array.

```python starter
import numpy as np

def neuron_grad(w, b, x, y):
    # your code here
    pass
```

```python tests
import numpy as np
sig = lambda z: 1 / (1 + np.exp(-z))
w = np.array([0.5, -1.0, 2.0]); b = 0.1; x = np.array([1.0, 0.3, -0.4]); y = 1.0
L = lambda w, b: (sig(w @ x + b) - y) ** 2
gw, gb = neuron_grad(w, b, x, y)
num_w = np.array([(L(w + e, b) - L(w - e, b)) / 2e-6 for e in np.eye(3) * 1e-6])
num_b = (L(w, b + 1e-6) - L(w, b - 1e-6)) / 2e-6
assert np.allclose(gw, num_w, atol=1e-8), f"dL/dw wrong: {gw} vs {num_w}"
assert abs(gb - num_b) < 1e-8, "dL/db wrong"
gw1, gb1 = neuron_grad(np.array([0.5]), -0.5, np.array([2.0]), 1.0)
assert abs(gw1[0] + 0.354893834698547) < 1e-9, "the worked example's dL/dw"
```

:::hint
Compute $z$, then $a$, then $\delta = \frac{\partial L}{\partial z} = 2(a - y)\,a(1 - a)$. Since
$z = \mathbf{w}^\top\mathbf{x} + b$, $\nabla_{\mathbf{w}} z = \mathbf{x}$ and $\partial z/\partial b = 1$.
:::

:::solution
```python
import numpy as np

def neuron_grad(w, b, x, y):
    z = w @ x + b
    a = 1 / (1 + np.exp(-z))
    delta = 2 * (a - y) * a * (1 - a)      # dL/dz, computed once
    return delta * x, delta
```
The quantity $\delta = \partial L / \partial z$ is shared: every parameter influences $L$ only through
$z$. So $\nabla_{\mathbf{w}} L = \delta\,\mathbf{x}$ and $\partial L / \partial b = \delta$. In a whole
network each neuron has such a $\delta$, and backpropagation computes them layer by layer, from the
output backwards.
:::
:::

:::exercise [medium] Counting the cost of the chain
Implement `chain_cost(dims, mode)` from the lesson yourself: `dims = [n0, n1, ..., nk]` describes maps
$\mathbb{R}^{n_0} \to \mathbb{R}^{n_1} \to \dots \to \mathbb{R}^{n_k}$ whose Jacobians $J_i$ are
$n_i \times n_{i-1}$. Return the number of scalar multiplications needed to form $J_k \cdots J_1$
when multiplying from the right (`"forward"`) or from the left (`"reverse"`). Multiplying an
$a \times b$ by a $b \times c$ matrix costs $abc$.

```python starter
def chain_cost(dims, mode):
    # your code here
    pass
```

```python tests
assert chain_cost([1000, 1000, 1000, 1], "forward") == 1_001_000_000
assert chain_cost([1000, 1000, 1000, 1], "reverse") == 2_000_000
assert chain_cost([1, 1000, 1000, 1000], "forward") == 2_000_000
assert chain_cost([1, 1000, 1000, 1000], "reverse") == 1_001_000_000
assert chain_cost([3, 4], "forward") == 0 and chain_cost([3, 4], "reverse") == 0, "one Jacobian: nothing to multiply"
assert chain_cost([2, 3, 4], "forward") == chain_cost([2, 3, 4], "reverse") == 24, "two Jacobians: one product"
```

:::hint
Forward: the running product always has shape $n_i \times n_0$; multiplying it on the left by
$J_{i+1}$ ($n_{i+1} \times n_i$) costs $n_{i+1} n_i n_0$. Reverse: the running product has shape
$n_k \times n_i$; multiplying on the right by $J_i$ ($n_i \times n_{i-1}$) costs $n_k n_i n_{i-1}$.
:::

:::solution
```python
def chain_cost(dims, mode):
    k = len(dims) - 1
    cost = 0
    if mode == "forward":
        for i in range(2, k + 1):           # J_i (n_i x n_{i-1}) times product (n_{i-1} x n_0)
            cost += dims[i] * dims[i - 1] * dims[0]
    else:
        for i in range(k - 1, 0, -1):       # product (n_k x n_i) times J_i (n_i x n_{i-1})
            cost += dims[k] * dims[i] * dims[i - 1]
    return cost
```
Forward accumulation drags $n_0$ columns through every product; reverse drags $n_k$ rows. For a loss
($n_k = 1$) the reverse products are vector-times-matrix, which is why backpropagation is cheap.
(Real AD systems never build the Jacobians at all; they apply each step as a function, but the
counting comes out the same.)
:::
:::

:::exercise [hard] Backpropagation through a tiny network
A network with one hidden layer computes $\mathbf{h} = \tanh(W\mathbf{x} + \mathbf{b})$ (elementwise),
$\hat y = \mathbf{v}^\top \mathbf{h} + c$, and loss $L = \tfrac12(\hat y - y)^2$. Write
`backprop(W, b, v, c, x, y)` returning a dict with keys `"W"`, `"b"`, `"v"`, `"c"` holding
$\partial L$ with respect to each parameter (same shapes as the parameters). Use
$\tanh'(u) = 1 - \tanh^2 u$.

```python starter
import numpy as np

def backprop(W, b, v, c, x, y):
    # your code here
    pass
```

```python tests
import numpy as np
rng = np.random.default_rng(3)
W = rng.normal(size=(4, 3)); b = rng.normal(size=4); v = rng.normal(size=4); c = 0.2
x = rng.normal(size=3); y = 0.7
def L(W, b, v, c):
    return 0.5 * (v @ np.tanh(W @ x + b) + c - y) ** 2
g = backprop(W, b, v, c, x, y)
h = 1e-6
numW = np.zeros_like(W)
for i in range(4):
    for j in range(3):
        E = np.zeros_like(W); E[i, j] = h
        numW[i, j] = (L(W + E, b, v, c) - L(W - E, b, v, c)) / (2 * h)
numb = np.array([(L(W, b + e, v, c) - L(W, b - e, v, c)) / (2 * h) for e in np.eye(4) * h])
numv = np.array([(L(W, b, v + e, c) - L(W, b, v - e, c)) / (2 * h) for e in np.eye(4) * h])
numc = (L(W, b, v, c + h) - L(W, b, v, c - h)) / (2 * h)
assert g["W"].shape == W.shape and np.allclose(g["W"], numW, atol=1e-7), "dL/dW wrong"
assert np.allclose(g["b"], numb, atol=1e-7), "dL/db wrong"
assert np.allclose(g["v"], numv, atol=1e-7), "dL/dv wrong"
assert abs(g["c"] - numc) < 1e-7, "dL/dc wrong"
```

:::hint
Forward: $\mathbf{u} = W\mathbf{x} + \mathbf{b}$, $\mathbf{h} = \tanh \mathbf{u}$, $\hat y$, $L$. Backward:
$\bar{\hat y} = \hat y - y$; $\bar c = \bar{\hat y}$; $\bar{\mathbf{v}} = \bar{\hat y}\,\mathbf{h}$;
$\bar{\mathbf{h}} = \bar{\hat y}\,\mathbf{v}$; $\bar{\mathbf{u}} = \bar{\mathbf{h}} \odot (1 - \mathbf{h}^2)$
(elementwise); $\bar{\mathbf{b}} = \bar{\mathbf{u}}$; and $\bar W_{ij} = \bar u_i x_j$, an outer product.
:::

:::solution
```python
import numpy as np

def backprop(W, b, v, c, x, y):
    # forward pass, keeping every intermediate value
    u = W @ x + b
    h = np.tanh(u)
    yhat = v @ h + c
    # backward pass
    g_yhat = yhat - y                  # dL/dyhat for L = (yhat - y)^2 / 2
    g_c = g_yhat
    g_v = g_yhat * h
    g_h = g_yhat * v
    g_u = g_h * (1 - h ** 2)           # through tanh, elementwise
    g_b = g_u
    g_W = np.outer(g_u, x)             # u_i = sum_j W_ij x_j + b_i
    return {"W": g_W, "b": g_b, "v": g_v, "c": g_c}
```
Each line of the backward pass is one node of the graph visited in reverse, multiplying the incoming
adjoint by a local derivative. Since $u_i = \sum_j W_{ij}x_j + b_i$, we get
$\partial u_i / \partial W_{ij} = x_j$, so $\bar W_{ij} = \bar u_i x_j$: the outer product
$\bar{\mathbf{u}}\mathbf{x}^\top$. Note that $\tanh'$ is computed from the stored $\mathbf{h}$, a typical
reuse of forward values. This is backpropagation for one layer; a deep network repeats the
$\bar{\mathbf{h}} \to \bar{\mathbf{u}}$ step once per layer, with $\bar{\mathbf{x}} = W^\top\bar{\mathbf{u}}$
passing the adjoint further back.
:::
:::

:::exercise [hard] Reverse accumulation on any graph
A computational graph has nodes numbered `0 .. n-1` in topological order (every edge goes from a
lower to a higher number). `edges` is a list of triples `(parent, child, d)` where `d` is the local
derivative $\partial\,\text{child} / \partial\,\text{parent}$ already evaluated at the forward values.
Write `adjoints(n, edges, out)` that returns the list of adjoints $\partial\,\text{out} / \partial\,\text{node}$
for every node.

```python starter
def adjoints(n, edges, out):
    # your code here
    pass
```

```python tests
import math
# f = ln x1 + x1 x2 - sin x2 at (2, 5): nodes x1=0, x2=1, v1=2, v2=3, v3=4, v4=5, v5=6
E = [(0, 2, 0.5), (0, 3, 5.0), (1, 3, 2.0), (1, 4, math.cos(5.0)),
     (2, 5, 1.0), (3, 5, 1.0), (5, 6, 1.0), (4, 6, -1.0)]
a = adjoints(7, E, 6)
assert abs(a[0] - 5.5) < 1e-12 and abs(a[1] - (2 - math.cos(5.0))) < 1e-12, f"got {a[:2]}"
assert a[6] == 1.0 and a[4] == -1.0
# a diamond: x -> p, x -> q, p -> y, q -> y ; dy/dx = 2*3 + 4*5 = 26
assert adjoints(4, [(0, 1, 2.0), (0, 2, 4.0), (1, 3, 3.0), (2, 3, 5.0)], 3)[0] == 26.0
# shuffled edge order must not matter
assert adjoints(4, [(2, 3, 5.0), (0, 1, 2.0), (1, 3, 3.0), (0, 2, 4.0)], 3)[0] == 26.0
```

:::hint
Group the edges by their child. Then visit the nodes from `n - 1` down to `0`; when you reach a node
its adjoint is final (all its children have higher numbers), so push
`adj[child] * d` into each parent.
:::

:::solution
```python
def adjoints(n, edges, out):
    into = [[] for _ in range(n)]           # edges grouped by child
    for parent, child, d in edges:
        into[child].append((parent, d))
    adj = [0.0] * n
    adj[out] = 1.0
    for node in range(n - 1, -1, -1):       # reverse topological order
        for parent, d in into[node]:
            adj[parent] += adj[node] * d    # += because of fan-out
    return adj
```
Because nodes are numbered topologically, every child of a node has a larger number, so by the time
the loop reaches a node, all contributions to its adjoint have arrived. Each edge is used exactly
once, so the cost is proportional to the size of the graph, however many paths it has. In the
diamond, the two paths contribute $2 \cdot 3$ and $4 \cdot 5$, and `+=` adds them. This little
function is the heart of every reverse-mode AD system; lesson 4 builds the graph automatically
while the program runs.
:::
:::

:::summary
- The **chain rule** multiplies local derivatives along a chain; with several intermediate variables, it **sums one product per route**.
- In Jacobian form: $J_{\mathbf{F}\circ\mathbf{G}}(\mathbf{x}) = J_{\mathbf{F}}(\mathbf{G}(\mathbf{x}))\,J_{\mathbf{G}}(\mathbf{x})$.
- A **computational graph** breaks a computation into elementary operations; the **path rule** says a partial derivative is the sum over paths of products of edge derivatives.
- **Backpropagation** (reverse accumulation) stores forward values, sets $\bar f = 1$, and visits nodes in reverse order, adding $\bar w \,\partial w/\partial v$ into each input's **adjoint**. Fan-out means adjoints **add**.
- **Forward accumulation** pushes tangents from one input; **reverse** pulls adjoints from one output. They multiply the same Jacobian chain in opposite orders.
- For a scalar loss of many parameters, reverse mode gives the whole gradient for a small constant times the cost of the function, at the price of storing the forward values.
:::
