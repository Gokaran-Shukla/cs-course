---
title: "Automatic differentiation"
minutes: 85
objectives:
  - "Implement forward-mode automatic differentiation with dual numbers and operator overloading"
  - "Differentiate whole programs, including loops and branches, and explain what the result means"
  - "Implement reverse-mode automatic differentiation by recording a tape and running backpropagation over it"
  - "Choose between Jacobian-vector and vector-Jacobian products, and explain the memory cost of reverse mode"
  - "Recognise the pitfalls of automatic differentiation: non-smooth points, value-dependent branches and deep recursion"
---

Here is a function you might really write: it computes a square root by repeating Newton's update
six times inside a `for` loop. What is its derivative with respect to its input? There is no formula
on the page to differentiate, only a loop. Finite differences would give an approximate answer with
the step-size headache of lesson 1. Yet PyTorch, JAX and every other machine-learning framework
would give you the derivative of this function, exact to the last few bits, for about the cost of
running it once more. They do it with **automatic differentiation** (AD): instead of differentiating a
formula, they differentiate the *program*, one arithmetic operation at a time, using the chain rule
from lesson 3. In this lesson you build both kinds of AD yourself, in a few dozen lines of Python
each.

## Dual numbers: carrying the derivative along

Start with a strange number system. A **dual number** is a pair written $a + b\varepsilon$, where
$\varepsilon$ is a new symbol with one rule: $\varepsilon^2 = 0$ (but $\varepsilon \ne 0$). You add
and multiply dual numbers like ordinary algebra, and drop every $\varepsilon^2$:

$$
(a + a'\varepsilon)(b + b'\varepsilon) = ab + (a'b + ab')\varepsilon + a'b'\varepsilon^2 = ab + (a'b + ab')\varepsilon.
$$

Look at the coefficient of $\varepsilon$: it is the product rule. That is not a coincidence. Put
$x + \varepsilon$ into any polynomial and expand: by Taylor's theorem,

$$
f(x + \varepsilon) = f(x) + f'(x)\,\varepsilon + \tfrac12 f''(x)\,\varepsilon^2 + \dots = f(x) + f'(x)\,\varepsilon,
$$

because every higher power of $\varepsilon$ vanishes. So if you compute with dual numbers, the
$\varepsilon$ part of the answer **is the derivative**, computed exactly, with no step size and no
limit. Read a dual number $a + a'\varepsilon$ as the pair (value, derivative). The rules for
the pairs are the derivative rules you already know:

| Operation | Value | Derivative ($\varepsilon$ part) |
|---|---|---|
| $u + v$ | $u + v$ | $u' + v'$ |
| $u - v$ | $u - v$ | $u' - v'$ |
| $u \cdot v$ | $uv$ | $u'v + uv'$ |
| $u / v$ | $u/v$ | $(u'v - uv')/v^2$ |
| $u^n$ ($n$ a constant) | $u^n$ | $n u^{n-1} u'$ |
| $g(u)$ for $g = \sin, \exp, \ln, \dots$ | $g(u)$ | $g'(u)\,u'$ |

The last row is the chain rule. A constant $c$ is the dual number $c + 0\varepsilon$, and the input
variable is $x + 1\varepsilon$, because $\frac{dx}{dx} = 1$. That starting derivative is called the
**seed**.

In Python, **operator overloading** lets a class define what `+`, `*` and friends do, so a dual-number
class can flow through ordinary code unchanged:

```python run
import math

class Dual:
    """The dual number val + der*eps, with eps**2 = 0."""
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):                                    # treat a plain number as a constant
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __truediv__(self, o):
        o = Dual.lift(o); return Dual(self.val / o.val, (self.der * o.val - self.val * o.der) / o.val**2)
    def __rtruediv__(self, o):
        return Dual.lift(o) / self
    def __pow__(self, n):                           # n is a plain number
        return Dual(self.val ** n, n * self.val ** (n - 1) * self.der)
    def __repr__(self):
        return f"Dual(val={self.val:.10g}, der={self.der:.10g})"

def sin(u):
    return Dual(math.sin(u.val), math.cos(u.val) * u.der) if isinstance(u, Dual) else math.sin(u)
def exp(u):
    return Dual(math.exp(u.val), math.exp(u.val) * u.der) if isinstance(u, Dual) else math.exp(u)

def f(x):
    return x**3 * sin(x) + exp(x) / x

print("f(1.5) as a plain number:", f(1.5))
print("f at the dual number 1.5 + eps:", f(Dual(1.5, 1.0)))

import sympy as sp                                  # check against the symbolic derivative
X = sp.symbols('x')
print("SymPy f'(1.5):", sp.diff(X**3 * sp.sin(X) + sp.exp(X) / X, X).subs(X, 1.5).evalf())
```

The same function `f` computed the value when given a float and the value *and* the derivative when
given a `Dual`. Nobody wrote $f'$ down. This is **forward-mode automatic differentiation**, and it is
exactly the forward accumulation of lesson 3: every intermediate value carries its tangent
$\dot v = \frac{\partial v}{\partial x}$ alongside it, and each operation updates the tangent with its
local derivative.

## Differentiating programs, not formulas

Because dual numbers ride along with the computation, AD does not care whether the computation is a
neat formula or a messy program with loops, function calls and `if` statements. Each run executes
some finite sequence of arithmetic operations, the **trace** of lesson 3, and AD differentiates that
sequence.

:::example Differentiating a loop
**Problem.** This function approximates $\sqrt a$ with six steps of Newton's method (lesson 1),
$x \leftarrow \frac12\left(x + \frac{a}{x}\right)$, starting from $x = 1$. Find the derivative of its
output with respect to $a$ at $a = 2$, and compare with the true derivative of $\sqrt a$.

```python
def my_sqrt(a, steps=6):
    x = 1.0
    for _ in range(steps):
        x = (x + a / x) / 2
    return x
```

**Plan.** Call `my_sqrt` with the seed $a = 2 + 1\varepsilon$ and print the dual number after every
iteration. The true derivative is $\frac{d}{da}\sqrt a = \frac{1}{2\sqrt a} = \frac{1}{2\sqrt 2} \approx 0.35355$.

**Solution.**

1. At the start, $x = 1 + 0\varepsilon$: the starting guess does not depend on $a$.
2. Iteration 1: $a/x = 2 + 1\varepsilon$, so $x = \frac12(1 + 2) + \frac12(0 + 1)\varepsilon = 1.5 + 0.5\varepsilon$.
3. Iteration 2: by the quotient rule, $a/x$ has derivative $\frac{1 \cdot 1.5 - 2 \cdot 0.5}{1.5^2} = 0.2222$,
   so $x = 1.41667 + \frac12(0.5 + 0.2222)\varepsilon = 1.41667 + 0.36111\varepsilon$.
4. The code runs the remaining iterations:

```python run
class Dual:
    def __init__(self, val, der=0.0): self.val, self.der = val, der
    @staticmethod
    def lift(o): return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o): o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __truediv__(self, o):
        o = Dual.lift(o); return Dual(self.val / o.val, (self.der * o.val - self.val * o.der) / o.val**2)
    def __rtruediv__(self, o): return Dual.lift(o) / self

def my_sqrt(a, steps=6):
    x = 1.0
    for k in range(steps):
        x = (x + a / x) / 2
        if isinstance(x, Dual):
            print(f"step {k + 1}: value {x.val:.10f}   derivative {x.der:.10f}")
    return x

r = my_sqrt(Dual(2.0, 1.0))
print("true derivative 1/(2 sqrt 2) =", 1 / (2 * 2 ** 0.5))
```

**Check.** After four iterations both the value and the derivative have converged:
$1.4142135624$ and $0.3535533906 = \frac{1}{2\sqrt 2}$. The derivative of the *program* matches the
derivative of the function the program approximates, because the program has converged. Notice that
the derivative converged at the same speed as the value. That is a general and useful fact about
differentiating converged iterations, though not a guarantee for every iteration.
:::

Branches are handled the same way: AD differentiates the branch that actually ran. For

```python
def relu(x):
    return x if x > 0 else 0 * x
```

a dual input with positive value goes down the first branch and gets derivative 1; a negative one
gets derivative 0. That is correct everywhere except at the **kink** $x = 0$, where the true
function has no derivative at all and AD simply reports the derivative of whichever branch the code
took (here 0). Frameworks make the same choice for ReLU. It is harmless in practice because landing
exactly on 0 is rare, but it means AD answers the question "what is the derivative of *this
computation*?", which is not always the question "what is the derivative of the *mathematical
function*?". The warning box at the end shows a case where the two differ badly.

## Many inputs: Jacobian-vector products

For $\mathbf{F} : \mathbb{R}^n \to \mathbb{R}^m$ the seed can be any direction $\mathbf{v} \in \mathbb{R}^n$:
give input $x_j$ the dual number $x_j + v_j \varepsilon$. Every output then comes out as
$F_i(\mathbf{x}) + (J\mathbf{v})_i\,\varepsilon$, so one forward pass computes the
**Jacobian-vector product** (JVP) $J\mathbf{v}$, the directional derivative of every output in the
direction $\mathbf{v}$ (lesson 2). With $\mathbf{v} = \mathbf{e}_j$, a unit vector, you get column $j$
of the Jacobian. A full Jacobian takes $n$ passes, one per column, just like the numerical Jacobian of
lesson 2, but without any truncation error.

```python run
import math
import numpy as np

class Dual:
    def __init__(self, val, der=0.0): self.val, self.der = val, der
    @staticmethod
    def lift(o): return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o): o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __mul__(self, o): o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__

def sin(u): return Dual(math.sin(u.val), math.cos(u.val) * u.der)

def F(x, y):                                   # R^2 -> R^3, the G of lesson 3
    return [x * y, x + y, sin(y)]

x, y = 0.5, -1.2
v = (3.0, 1.0)
jvp = [out.der for out in F(Dual(x, v[0]), Dual(y, v[1]))]
print("J v in one pass:   ", np.round(jvp, 6))

col1 = [out.der for out in F(Dual(x, 1.0), Dual(y, 0.0))]      # seed e1
col2 = [out.der for out in F(Dual(x, 0.0), Dual(y, 1.0))]      # seed e2
J = np.column_stack([col1, col2])
print("Jacobian, column by column:\n", np.round(J, 6))
print("J @ v from the full Jacobian:", np.round(J @ np.array(v), 6))
```

This is the weakness of forward mode for machine learning. A loss with a million parameters is a
function $\mathbb{R}^{10^6} \to \mathbb{R}$, and its gradient is a single row of a Jacobian with a
million columns: forward mode would need a million passes. Lesson 3 showed the cure: accumulate in
reverse.

## Reverse mode: recording a tape

Reverse mode needs the whole forward computation before it can start the backward pass, so it has
to **record** what happened. The record is called a **tape** (or **Wengert list**, or simply the
graph): for every operation, the output node, its input nodes, and the local derivatives of the
output with respect to each input, evaluated at the forward values. Operator overloading builds the
tape as a side effect. Each operation returns a new node that remembers its parents:

```python run
import math

class Value:
    """A scalar that records how it was computed, for reverse-mode AD."""
    def __init__(self, data, parents=()):
        self.data = data
        self.grad = 0.0                 # the adjoint, filled in by backward()
        self.parents = parents          # pairs (parent node, local derivative)
    @staticmethod
    def lift(o):
        return o if isinstance(o, Value) else Value(o)
    def __add__(self, o):
        o = Value.lift(o); return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    __radd__ = __add__
    def __sub__(self, o):
        o = Value.lift(o); return Value(self.data - o.data, ((self, 1.0), (o, -1.0)))
    def __mul__(self, o):
        o = Value.lift(o); return Value(self.data * o.data, ((self, o.data), (o, self.data)))
    __rmul__ = __mul__
    def __repr__(self):
        return f"Value(data={self.data:.6g}, grad={self.grad:.6g})"

    def backward(self):
        # 1. order the nodes so every node comes after all of its parents
        order, seen = [], set()
        def visit(v):
            if id(v) not in seen:
                seen.add(id(v))
                for p, _ in v.parents:
                    visit(p)
                order.append(v)
        visit(self)
        # 2. reverse accumulation: seed the output, push adjoints to the parents
        self.grad = 1.0
        for v in reversed(order):
            for p, d in v.parents:
                p.grad += v.grad * d     # += because a node may have several children

def log(u): return Value(math.log(u.data), ((u, 1 / u.data),))
def sin(u): return Value(math.sin(u.data), ((u, math.cos(u.data)),))

x1, x2 = Value(2.0), Value(5.0)
f = log(x1) + x1 * x2 - sin(x2)          # builds the graph of lesson 3 while computing f
f.backward()
print("f  =", f.data)
print("df/dx1 =", x1.grad, "   expected 1/x1 + x2 =", 1 / 2 + 5)
print("df/dx2 =", x2.grad, "   expected x1 - cos x2 =", 2 - math.cos(5))
```

Compare this with the hand-run backpropagation in lesson 3: the tape is the table of nodes, `visit`
produces a **topological order** (every node after its parents, found by depth-first search), and the
loop in step 2 is the backward pass. The `+=` handles fan-out: `x1` feeds both `log` and `*`, so its
adjoint collects two contributions.

:::example One backward pass, the whole gradient
**Problem.** Let $f(\mathbf{x}) = \sum_{i=1}^{n-1} \sin(x_i)\,x_{i+1}$ with $n = 50$ random inputs.
Compute $\nabla f$ with the `Value` class, compare with the gradient derived by hand, and count how
many passes forward mode would have needed.

**Plan.** Differentiate by hand first: $x_i$ appears in term $i$ as $\sin(x_i)$ and in term $i - 1$
as the factor $x_i$, so $\frac{\partial f}{\partial x_i} = \cos(x_i)\,x_{i+1} + \sin(x_{i-1})$, with the
first term missing for $i = n$ and the second missing for $i = 1$. Then run one forward and one
backward pass.

**Solution.**

1. Wrap each input in a `Value` and evaluate $f$ with an ordinary loop; the tape grows by three
   nodes per term (a `sin`, a product and a sum).
2. Call `backward()` once; every input's `.grad` is now its partial derivative.
3. Compare with the hand formula.

```python run
import math, random

class Value:
    def __init__(self, data, parents=()): self.data, self.grad, self.parents = data, 0.0, parents
    def __add__(self, o):
        o = o if isinstance(o, Value) else Value(o)
        return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    __radd__ = __add__
    def __mul__(self, o):
        o = o if isinstance(o, Value) else Value(o)
        return Value(self.data * o.data, ((self, o.data), (o, self.data)))
    def backward(self):
        order, seen = [], set()
        def visit(v):
            if id(v) not in seen:
                seen.add(id(v))
                for p, _ in v.parents: visit(p)
                order.append(v)
        visit(self)
        self.grad = 1.0
        for v in reversed(order):
            for p, d in v.parents: p.grad += v.grad * d
        return len(order)

def sin(u): return Value(math.sin(u.data), ((u, math.cos(u.data)),))

n = 50
random.seed(1)
x0 = [random.uniform(-2, 2) for _ in range(n)]
xs = [Value(v) for v in x0]
f = 0.0
for i in range(n - 1):
    f = f + sin(xs[i]) * xs[i + 1]
nodes = f.backward()

by_hand = [(math.cos(x0[i]) * x0[i + 1] if i < n - 1 else 0.0) +
           (math.sin(x0[i - 1]) if i > 0 else 0.0) for i in range(n)]
err = max(abs(v.grad - g) for v, g in zip(xs, by_hand))
print("nodes on the tape:", nodes)
print("largest difference from the hand gradient:", err)
print("passes needed: reverse mode 1 forward + 1 backward; forward mode", n)
```

**Check.** All 50 partial derivatives agree with the formula to the last bit. The tape held about
200 nodes (50 inputs, plus a constant 0 and three nodes per term) and the backward pass touched each
edge once, so the gradient cost about as much as evaluating $f$. Forward mode would have needed 50
forward passes, one per input.
:::

## Vector-Jacobian products, cost and memory

Seeding the output adjoint with $\bar f = 1$ was a special case. For $\mathbf{F} : \mathbb{R}^n \to
\mathbb{R}^m$, seed the outputs with any vector $\bar{\mathbf{y}} \in \mathbb{R}^m$; the backward pass
then delivers $\bar{\mathbf{x}}^\top = \bar{\mathbf{y}}^\top J$, the **vector-Jacobian product** (VJP).
Seeding with $\mathbf{e}_i$ gives row $i$ of the Jacobian. So the two modes are duals of each other:

| | Forward mode | Reverse mode |
|---|---|---|
| One pass computes | $J\mathbf{v}$ (a JVP), one column per unit seed | $\bar{\mathbf{y}}^\top J$ (a VJP), one row per unit seed |
| Full Jacobian costs | $n$ passes | $m$ passes |
| Best for | few inputs, many outputs | many inputs, few outputs (a loss) |
| Extra memory | none: tangents travel with values | the whole tape |

The memory column matters. Forward mode can forget each value once it has been used, but reverse mode
must keep every intermediate value until the backward pass reaches it. Training a large network is
often limited by memory for exactly this reason. The standard remedy is **checkpointing** (also called
rematerialisation): store only some intermediate values and recompute the others during the backward
pass, trading time for memory. Griewank and Walther's book *Evaluating Derivatives* analyses the best
trade-off.

Real systems differentiate whole arrays at a time rather than scalars, which is far faster. Each
array operation comes with its own VJP rule. For a matrix product $C = AB$ with incoming adjoint
$\bar C$ (same shape as $C$), the rules are $\bar A = \bar C B^\top$ and $\bar B = A^\top \bar C$. You
can derive them from $C_{ik} = \sum_j A_{ij}B_{jk}$ with the path rule, and check them numerically:

```python run
import numpy as np

rng = np.random.default_rng(0)
A, B = rng.normal(size=(3, 4)), rng.normal(size=(4, 2))
Cbar = rng.normal(size=(3, 2))                 # some incoming adjoint
L = lambda A, B: np.sum(Cbar * (A @ B))        # a scalar whose dL/dC is exactly Cbar

Abar, Bbar = Cbar @ B.T, A.T @ Cbar            # the VJP rules
h = 1e-6
numA = np.zeros_like(A)
for i in range(3):
    for j in range(4):
        E = np.zeros_like(A); E[i, j] = h
        numA[i, j] = (L(A + E, B) - L(A - E, B)) / (2 * h)
numB = np.zeros_like(B)
for i in range(4):
    for j in range(2):
        E = np.zeros_like(B); E[i, j] = h
        numB[i, j] = (L(A, B + E) - L(A, B - E)) / (2 * h)
print("largest error in Abar:", np.abs(Abar - numA).max())
print("largest error in Bbar:", np.abs(Bbar - numB).max())
```

Here is how the real frameworks map onto what you have built:

* **PyTorch** records a tape as the program runs (a *dynamic* graph), exactly like the `Value` class;
  `loss.backward()` runs reverse accumulation and stores adjoints in each tensor's `.grad`.
* **JAX** traces a Python function into a graph of array primitives and offers the modes directly:
  `jax.jvp` (forward), `jax.vjp` (reverse) and `jax.grad`, which is a VJP seeded with 1.
* **TensorFlow** records operations inside a `GradientTape` block.

The modes also combine. Applying forward mode to a function that itself computes a gradient by
reverse mode gives a **Hessian-vector product** $H\mathbf{v}$ for a small constant times the cost of
$f$, without ever forming the $n \times n$ Hessian. This "forward-over-reverse" trick powers
second-order optimisers and the analysis of loss landscapes. The last exercise nests forward mode
inside itself to get second derivatives.

:::aside Going deeper: when two derivatives meet
Nesting AD is subtle when the inner function itself takes a derivative: the two layers of
$\varepsilon$ must be kept apart, or the inner derivative can be confused with the outer one. This bug
is called **perturbation confusion**; Siskind and Pearlmutter's paper *Perturbation Confusion and
Referential Transparency* explains it, and systems like JAX avoid it by tagging each level of
differentiation separately.
:::

:::warning Common mistakes
1. **Treating AD as numerical differentiation.** AD has no step size and no truncation error; its
   results are exact up to ordinary floating-point round-off. If AD and a finite difference disagree
   in the third digit, the bug is almost always in the finite difference or in a hand-written rule.
2. **Trusting AD at a value-dependent branch.** AD differentiates the code path taken. The function
   `def g(x): return 0.0 * x if x == 0 else x` equals $x$ everywhere, but AD reports $g'(0) = 0$
   instead of 1. Similarly `abs` and ReLU get an arbitrary one-sided derivative at 0.
3. **Leaving the graph.** Converting a tracked value to a plain number (`float(v)`, `v.data`,
   `.item()` in PyTorch, or a call into `math` or NumPy that does not know about your class) silently
   cuts the tape; everything computed from it gets a zero derivative.
4. **Overwriting adjoints, or forgetting to reset them.** Use `+=` in the backward pass, and set
   every `.grad` back to 0 before the next backward pass. PyTorch *accumulates* gradients across calls
   for the same reason, which is why training loops call `zero_grad()`.
5. **Forgetting the seed.** In forward mode the input must be `Dual(x, 1.0)`; `Dual(x)` is a constant
   and every derivative comes out 0. In reverse mode the output's adjoint must start at 1.
6. **Recursing over a deep tape.** A recursive topological sort fails with `RecursionError` on a
   graph thousands of nodes deep (Python's default limit is about 1000 frames). Long loops create
   such graphs easily; one of the exercises fixes this.
7. **Singular local derivatives.** $\sqrt{u}$ at $u = 0$ has infinite slope, so the backward pass
   produces `inf` or `nan` even when the overall function is smooth, for example
   $\sqrt{x^2 + y^2}$ at the origin. Guard such operations or add a tiny constant.
:::

:::quiz Quick check
- q: 'With dual numbers, what is $(3 + 2\varepsilon)(4 - \varepsilon)$?'
  options: ['$12 + 5\varepsilon$', '$12 + 11\varepsilon$', '$12 + 5\varepsilon - 2\varepsilon^2$, which cannot be simplified', '$12 - 2\varepsilon$']
  answer: A
  solution: |
    1. Expand: $3 \cdot 4 + (2 \cdot 4 + 3 \cdot (-1))\varepsilon + 2 \cdot (-1)\varepsilon^2$.
    2. That is $12 + (8 - 3)\varepsilon - 2\varepsilon^2$, and $\varepsilon^2 = 0$, so the result is $12 + 5\varepsilon$: **A**.
    3. B uses $8 + 3$, adding instead of using the sign of $-1$. C forgets the defining rule $\varepsilon^2 = 0$. D multiplies the $\varepsilon$ parts together instead of applying the product rule.
- q: 'You need the full $1000 \times 3$ Jacobian of $\mathbf{F}: \mathbb{R}^3 \to \mathbb{R}^{1000}$. What is the cheapest way?'
  options: ['Reverse mode, 1000 backward passes', 'Forward mode, 3 passes seeded with the unit vectors', 'Reverse mode, 1 backward pass', 'Forward mode, 1000 passes']
  answer: B
  solution: |
    1. Each forward-mode pass gives one column $J\mathbf{e}_j$, and there are 3 columns, so 3 passes: **B**.
    2. A works but costs 1000 backward passes, one per row, each needing the tape.
    3. C is wrong: one reverse pass gives one VJP, a single combination of rows, not the whole matrix.
    4. D confuses the number of outputs with the number of passes forward mode needs.
- q: 'Which statements about reverse-mode AD are true? Select all that apply.'
  type: multi
  options: ['It must store intermediate values from the forward pass', 'One backward pass gives a vector-Jacobian product', 'It approximates derivatives with a small step size', 'A node used twice receives the sum of two contributions to its adjoint']
  answer: [A, B, D]
  solution: |
    1. A is true: local derivatives such as $\cos x$ need the forward value $x$, so the tape keeps it.
    2. B is true: seeding the outputs with $\bar{\mathbf{y}}$ produces $\bar{\mathbf{y}}^\top J$.
    3. C is false: AD applies exact derivative rules to each operation; there is no step size.
    4. D is true: that is fan-out, handled by `+=`.
    5. So the answer is **A, B and D**.
- q: 'A program computes `y = x if x > 1 else x * x`. What does forward-mode AD report as the derivative at `x = 1`?'
  options: ['$1$', '$2$', 'It raises an error', 'The average, $1.5$']
  answer: B
  solution: |
    1. At $x = 1$ the test `x > 1` is false, so the program takes the `else` branch and computes `x * x`.
    2. AD differentiates the branch that ran: $\frac{d}{dx}x^2 = 2x = 2$: **B**.
    3. A is the derivative of the other branch, which did not run. C is wrong: AD never inspects the branch it did not take. D is not something AD ever computes.
    4. Here the true function has a kink at 1 (left slope 2, right slope 1), so no single number is right; AD reports one of the one-sided slopes.
:::

## Exercises

:::exercise [easy] Division for dual numbers
The class below can add, subtract and multiply dual numbers. Complete `__truediv__` (a `Dual` divided
by a `Dual` or a number) and `__rtruediv__` (a number divided by a `Dual`) using the quotient rule.

```python starter
class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __truediv__(self, o):
        # your code here
        pass
    def __rtruediv__(self, o):
        # your code here
        pass
```

```python tests
x = Dual(1.0, 1.0)
y = (x * x + 1) / (x - 3)
assert abs(y.val + 1.0) < 1e-12, f"value should be -1, got {y.val}"
assert abs(y.der + 1.5) < 1e-12, f"derivative should be -1.5, got {y.der}"
z = 1 / Dual(4.0, 1.0)
assert abs(z.val - 0.25) < 1e-12 and abs(z.der + 1 / 16) < 1e-12, "d/dx 1/x = -1/x^2 at 4 is -1/16"
w = Dual(6.0, 1.0) / 2
assert abs(w.val - 3.0) < 1e-12 and abs(w.der - 0.5) < 1e-12, "dividing by a constant"
```

:::solution
```python
class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __truediv__(self, o):
        o = Dual.lift(o)
        return Dual(self.val / o.val, (self.der * o.val - self.val * o.der) / o.val ** 2)
    def __rtruediv__(self, o):
        return Dual.lift(o) / self
```
The quotient rule $(u/v)' = (u'v - uv')/v^2$ becomes the $\varepsilon$ part. `__rtruediv__` is called
for `1 / Dual(...)`, when the left operand is a plain number; lifting it to the constant
$1 + 0\varepsilon$ reuses `__truediv__`. For the test: $f(x) = (x^2 + 1)/(x - 3)$ has
$f'(x) = \frac{2x(x - 3) - (x^2 + 1)}{(x - 3)^2}$, which is $\frac{-4 - 2}{4} = -1.5$ at $x = 1$.
:::
:::

:::exercise [easy] The derivative of any function
Using the `Dual` class and the `sin` function provided, write `derivative(f, x)` that returns the pair
`(f(x), f'(x))` for any Python function `f` built from `+`, `-`, `*`, powers and `sin`, including
functions with loops.

```python starter
import math

class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __pow__(self, n):
        return Dual(self.val ** n, n * self.val ** (n - 1) * self.der)

def sin(u):
    return Dual(math.sin(u.val), math.cos(u.val) * u.der) if isinstance(u, Dual) else math.sin(u)

def derivative(f, x):
    # your code here
    pass
```

```python tests
import math
def horner(x, coeffs=(1, -3, 0, 2)):          # x^3 - 3x^2 + 2, evaluated with a loop
    result = 0
    for a in coeffs:
        result = result * x + a
    return result
v, d = derivative(horner, 2.0)
assert abs(v + 2.0) < 1e-12 and abs(d - 0.0) < 1e-12, f"at 2: value -2, slope 0; got {v}, {d}"
v, d = derivative(horner, -1.0)
assert abs(v + 2.0) < 1e-12 and abs(d - 9.0) < 1e-12, "at -1: slope 3 + 6 = 9"
v, d = derivative(lambda x: x ** 2 * sin(x), 1.0)
assert abs(d - (2 * math.sin(1) + math.cos(1))) < 1e-12, "product rule with sin"
v, d = derivative(lambda x: 7 + 0 * x, 3.0)
assert v == 7.0 and d == 0.0, "a constant function has derivative 0"
v, d = derivative(lambda x: 7.0, 3.0)
assert v == 7.0 and d == 0.0, "a function that ignores x entirely also has derivative 0"
```

:::solution
```python
import math

class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __pow__(self, n):
        return Dual(self.val ** n, n * self.val ** (n - 1) * self.der)

def sin(u):
    return Dual(math.sin(u.val), math.cos(u.val) * u.der) if isinstance(u, Dual) else math.sin(u)

def derivative(f, x):
    y = f(Dual(x, 1.0))                # seed: dx/dx = 1
    if isinstance(y, Dual):
        return y.val, y.der
    return y, 0.0                      # f ignored its input
```
The whole of forward-mode AD is in the seed `Dual(x, 1.0)`: the function runs unchanged and every
operation updates the derivative part. The loop in `horner` is no obstacle, because each pass through
the loop is just more multiplications and additions. The last two checks cover functions whose result
does not depend on the input: `7 + 0 * x` still returns a `Dual` with derivative 0, while a function
that ignores `x` entirely returns a plain number, which the `isinstance` test treats as a constant.
:::
:::

:::exercise [medium] A forward-mode Jacobian
Write `jacobian(F, x)` that returns the Jacobian of `F` at the point `x` (a list of floats) as a NumPy
array of shape `(m, n)`. `F` takes a list of `n` inputs and returns a list of `m` outputs. Use one
forward pass per input with the `Dual` class provided. An output that does not depend on the inputs
may come back as a plain number.

```python starter
import math
import numpy as np

class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__

def sin(u): return Dual(math.sin(u.val), math.cos(u.val) * u.der)
def cos(u): return Dual(math.cos(u.val), -math.sin(u.val) * u.der)

def jacobian(F, x):
    # your code here
    pass
```

```python tests
import math
import numpy as np
J = jacobian(lambda v: [v[0] * v[1], v[0] + v[1], sin(v[1])], [0.5, -1.2])
expected = np.array([[-1.2, 0.5], [1.0, 1.0], [0.0, math.cos(-1.2)]])
assert J.shape == (3, 2), f"shape should be (3, 2), got {J.shape}"
assert np.allclose(J, expected), f"got\n{J}"
polar = lambda v: [v[0] * cos(v[1]), v[0] * sin(v[1])]
Jp = jacobian(polar, [2.0, 0.7])
assert abs(np.linalg.det(Jp) - 2.0) < 1e-12, "the polar map has Jacobian determinant r"
Jc = jacobian(lambda v: [v[0] * 2, 5.0], [1.0])
assert np.allclose(Jc, [[2.0], [0.0]]), "a constant output has a zero row"
```

:::hint
For column `j`, build the inputs `[Dual(x[i], 1.0 if i == j else 0.0) for i in range(n)]`, call `F`,
and read the `.der` of every output (use 0 for an output that is a plain number).
`np.column_stack` puts the columns together.
:::

:::solution
```python
import math
import numpy as np

class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__

def sin(u): return Dual(math.sin(u.val), math.cos(u.val) * u.der)
def cos(u): return Dual(math.cos(u.val), -math.sin(u.val) * u.der)

def jacobian(F, x):
    n = len(x)
    columns = []
    for j in range(n):
        seeded = [Dual(x[i], 1.0 if i == j else 0.0) for i in range(n)]
        outs = F(seeded)
        columns.append([o.der if isinstance(o, Dual) else 0.0 for o in outs])
    return np.column_stack(columns)
```
Seeding input $j$ with tangent 1 and the others with 0 computes $J\mathbf{e}_j$, column $j$ of the
Jacobian, exactly. The cost is $n$ evaluations of `F` however many outputs there are, which is why
forward mode suits functions with few inputs. For the polar map $(r, \theta) \mapsto (r\cos\theta,
r\sin\theta)$ the determinant is $r\cos^2\theta + r\sin^2\theta = r$, a classic check.
:::
:::

:::exercise [medium] More operations for the tape
Extend the reverse-mode `Value` class with division (`a / b` for values or numbers, and a number
divided by a value), constant powers `a ** n`, and the functions `exp(a)` and `tanh(a)`. Each new node
must record its parents together with the local derivatives.

```python starter
import math

class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad, self.parents = data, 0.0, parents
    @staticmethod
    def lift(o):
        return o if isinstance(o, Value) else Value(o)
    def __add__(self, o):
        o = Value.lift(o); return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    __radd__ = __add__
    def __mul__(self, o):
        o = Value.lift(o); return Value(self.data * o.data, ((self, o.data), (o, self.data)))
    __rmul__ = __mul__
    def __pow__(self, n):
        pass          # your code here
    def __truediv__(self, o):
        pass          # your code here
    def __rtruediv__(self, o):
        pass          # your code here
    def backward(self):
        order, seen = [], set()
        def visit(v):
            if id(v) not in seen:
                seen.add(id(v))
                for p, _ in v.parents:
                    visit(p)
                order.append(v)
        visit(self)
        self.grad = 1.0
        for v in reversed(order):
            for p, d in v.parents:
                p.grad += v.grad * d

def exp(u):
    pass              # your code here

def tanh(u):
    pass              # your code here
```

```python tests
import math
def f_plain(a, b):
    return math.tanh(a * b + math.exp(a) / b) + a ** 3 + 2 / b
a, b = Value(0.4), Value(1.7)
out = tanh(a * b + exp(a) / b) + a ** 3 + 2 / b
assert abs(out.data - f_plain(0.4, 1.7)) < 1e-12, "forward value is wrong"
out.backward()
h = 1e-6
da = (f_plain(0.4 + h, 1.7) - f_plain(0.4 - h, 1.7)) / (2 * h)
db = (f_plain(0.4, 1.7 + h) - f_plain(0.4, 1.7 - h)) / (2 * h)
assert abs(a.grad - da) < 1e-7, f"d/da wrong: {a.grad} vs {da}"
assert abs(b.grad - db) < 1e-7, f"d/db wrong: {b.grad} vs {db}"
s = Value(9.0); r = s ** 0.5; r.backward()
assert abs(s.grad - 1 / 6) < 1e-12, "d/ds sqrt(s) at 9 is 1/6"
```

:::hint
Local derivatives: $\frac{\partial}{\partial a}(a/b) = 1/b$ and $\frac{\partial}{\partial b}(a/b) = -a/b^2$;
$\frac{d}{da}a^n = na^{n-1}$; $\frac{d}{du}e^u = e^u$; $\frac{d}{du}\tanh u = 1 - \tanh^2 u$. Compute the
forward value first and reuse it in the local derivative where you can.
:::

:::solution
```python
import math

class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad, self.parents = data, 0.0, parents
    @staticmethod
    def lift(o):
        return o if isinstance(o, Value) else Value(o)
    def __add__(self, o):
        o = Value.lift(o); return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    __radd__ = __add__
    def __mul__(self, o):
        o = Value.lift(o); return Value(self.data * o.data, ((self, o.data), (o, self.data)))
    __rmul__ = __mul__
    def __pow__(self, n):
        return Value(self.data ** n, ((self, n * self.data ** (n - 1)),))
    def __truediv__(self, o):
        o = Value.lift(o)
        return Value(self.data / o.data,
                     ((self, 1 / o.data), (o, -self.data / o.data ** 2)))
    def __rtruediv__(self, o):
        return Value.lift(o) / self
    def backward(self):
        order, seen = [], set()
        def visit(v):
            if id(v) not in seen:
                seen.add(id(v))
                for p, _ in v.parents:
                    visit(p)
                order.append(v)
        visit(self)
        self.grad = 1.0
        for v in reversed(order):
            for p, d in v.parents:
                p.grad += v.grad * d

def exp(u):
    e = math.exp(u.data)
    return Value(e, ((u, e),))

def tanh(u):
    t = math.tanh(u.data)
    return Value(t, ((u, 1 - t * t),))
```
Every primitive does two jobs: compute its output, and record the local derivative with respect to
each input, evaluated now, at the forward values. `exp` and `tanh` reuse their own output ($e^u$ and
$1 - \tanh^2 u$), a common trick that saves work. The backward pass needs no change at all, which is
the point of the design: adding an operation never touches the differentiation algorithm.
:::
:::

:::exercise [hard] A backward pass that never recurses
The recursive topological sort in the lesson crashes on deep graphs, and a naive version without the
`seen` set takes exponential time on graphs with many paths. Write a function `backward(out)` that
fills in `.grad` for every node that `out` depends on, using an **explicit stack** instead of
recursion, visiting each node once. It must work for graphs 20,000 nodes deep.

```python starter
class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad, self.parents = data, 0.0, parents
    def __add__(self, o):
        o = o if isinstance(o, Value) else Value(o)
        return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    def __mul__(self, o):
        o = o if isinstance(o, Value) else Value(o)
        return Value(self.data * o.data, ((self, o.data), (o, self.data)))

def backward(out):
    # your code here
    pass
```

```python tests
import time
x = Value(1.0); y = x
for _ in range(20000):
    y = y * 1.0001                   # a chain 20,000 nodes deep
backward(y)
assert abs(x.grad - 1.0001 ** 20000) < 1e-6 * 1.0001 ** 20000, f"deep chain: got {x.grad}"
a = Value(3.0); b = a * a; backward(b)
assert a.grad == 6.0, "x*x uses x twice: gradient 2x = 6"
x = Value(1.0); y = x
for _ in range(40):                  # 2**40 paths from x to y
    y = y * 1.0 + y * 1.0
t = time.time(); backward(y)
assert time.time() - t < 2.0, "must visit each node once, not each path"
assert x.grad == 2.0 ** 40, f"ladder: got {x.grad}"
u, v = Value(2.0), Value(5.0)
w = u * v + u
backward(w)
assert (u.grad, v.grad) == (6.0, 2.0), "d/du (uv + u) = v + 1, d/dv = u"
```

:::hint
Do a depth-first search with a stack of pairs `(node, expanded)`. Pop a pair; if `expanded` is true,
all its parents are finished, so append the node to `order`. Otherwise, if the node is unseen, mark it
seen, push `(node, True)` back, then push `(parent, False)` for each parent. Reversing `order` gives
a valid order for the backward pass.
:::

:::solution
```python
class Value:
    def __init__(self, data, parents=()):
        self.data, self.grad, self.parents = data, 0.0, parents
    def __add__(self, o):
        o = o if isinstance(o, Value) else Value(o)
        return Value(self.data + o.data, ((self, 1.0), (o, 1.0)))
    def __mul__(self, o):
        o = o if isinstance(o, Value) else Value(o)
        return Value(self.data * o.data, ((self, o.data), (o, self.data)))

def backward(out):
    order, seen = [], set()
    stack = [(out, False)]
    while stack:
        node, expanded = stack.pop()
        if expanded:
            order.append(node)           # all parents are already in order
            continue
        if id(node) in seen:
            continue
        seen.add(id(node))
        stack.append((node, True))       # come back after the parents
        for p, _ in node.parents:
            if id(p) not in seen:
                stack.append((p, False))
    out.grad = 1.0
    for node in reversed(order):         # children before parents
        for p, d in node.parents:
            p.grad += node.grad * d
```
The explicit stack replaces Python's call stack, so depth is limited only by memory. The pair
`(node, True)` is the "post-order" marker: a node is appended only after everything pushed above it,
its parents and their ancestors, has been appended, so `order` lists parents before children, and the
reversed list visits each node only after all of its children have pushed their contributions. The
`seen` set makes the cost proportional to the number of nodes and edges: the ladder has $2^{40}$
paths but only about 160 nodes. Python sets compare by `id`, so equal `data` values in different
nodes are never confused.
:::
:::

:::exercise [hard] Second derivatives by nesting dual numbers
A dual number's parts can themselves be dual numbers. Seed $x$ as
`Dual(Dual(x, 1), Dual(1, 0))`: the outer $\varepsilon$ differentiates once, the inner one again, and
the result's `.der.der` is $f''(x)$. The class and functions below are written so that nesting works.

1. Write `second_derivative(f, x)` returning $f''(x)$.
2. Write `newton_minimise(f, x0, steps=30)` that runs Newton's method for minimisation,
   $x \leftarrow x - f'(x)/f''(x)$ (lesson 1), getting $f'$ and $f''$ from **one** nested evaluation per
   step, and returns the final $x$.

```python starter
import math

class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __pow__(self, n):
        return Dual(self.val ** n, n * self.val ** (n - 1) * self.der)

def sin(u):
    return Dual(sin(u.val), cos(u.val) * u.der) if isinstance(u, Dual) else math.sin(u)
def cos(u):
    return Dual(cos(u.val), -1 * sin(u.val) * u.der) if isinstance(u, Dual) else math.cos(u)
def exp(u):
    return Dual(exp(u.val), exp(u.val) * u.der) if isinstance(u, Dual) else math.exp(u)

def second_derivative(f, x):
    # your code here
    pass

def newton_minimise(f, x0, steps=30):
    # your code here
    pass
```

```python tests
import math
assert abs(second_derivative(lambda x: x ** 3, 2.0) - 12.0) < 1e-12, "(x^3)'' = 6x = 12 at 2"
got = second_derivative(lambda x: sin(x) * exp(x), 0.7)
assert abs(got - 2 * math.cos(0.7) * math.exp(0.7)) < 1e-12, f"(sin x e^x)'' = 2 cos x e^x; got {got}"
assert abs(second_derivative(lambda x: x ** 0.5, 4.0) + 1 / 32) < 1e-12, "(sqrt x)'' = -x^(-3/2)/4"
assert abs(second_derivative(lambda x: 3 * x + 1, 5.0)) < 1e-12, "a line has no curvature"
g = lambda x: x ** 4 - 3 * x ** 2 + x
xm = newton_minimise(g, 1.5)
assert abs(xm - 1.1309011226) < 1e-9, f"local minimum near 1.1309, got {xm}"
xm2 = newton_minimise(g, -1.0)
assert abs(xm2 + 1.3008395659) < 1e-9, f"other minimum near -1.3008, got {xm2}"
```

:::hint
For part 1, `y = f(Dual(Dual(x, 1.0), Dual(1.0, 0.0)))`; then `y.val.val` is $f(x)$, `y.val.der` and
`y.der.val` are both $f'(x)$, and `y.der.der` is $f''(x)$. If some part comes back as a plain number
(for instance when the function ignores part of its input), treat it as a constant whose derivative
is 0. For part 2, do one
nested evaluation per step and use $f'$ and $f''$ from the same result.
:::

:::solution
```python
import math

class Dual:
    def __init__(self, val, der=0.0):
        self.val, self.der = val, der
    @staticmethod
    def lift(o):
        return o if isinstance(o, Dual) else Dual(o)
    def __add__(self, o):
        o = Dual.lift(o); return Dual(self.val + o.val, self.der + o.der)
    __radd__ = __add__
    def __sub__(self, o):
        o = Dual.lift(o); return Dual(self.val - o.val, self.der - o.der)
    def __rsub__(self, o):
        return Dual.lift(o) - self
    def __mul__(self, o):
        o = Dual.lift(o); return Dual(self.val * o.val, self.der * o.val + self.val * o.der)
    __rmul__ = __mul__
    def __pow__(self, n):
        return Dual(self.val ** n, n * self.val ** (n - 1) * self.der)

def sin(u):
    return Dual(sin(u.val), cos(u.val) * u.der) if isinstance(u, Dual) else math.sin(u)
def cos(u):
    return Dual(cos(u.val), -1 * sin(u.val) * u.der) if isinstance(u, Dual) else math.cos(u)
def exp(u):
    return Dual(exp(u.val), exp(u.val) * u.der) if isinstance(u, Dual) else math.exp(u)

def part(d, attr):
    """Read .val or .der, treating a plain number as a constant dual number."""
    return getattr(d, attr) if isinstance(d, Dual) else (d if attr == "val" else 0.0)

def first_and_second(f, x):
    y = f(Dual(Dual(x, 1.0), Dual(1.0, 0.0)))
    outer_der = part(y, "der")                 # the derivative, as a dual number
    return part(outer_der, "val"), part(outer_der, "der")

def second_derivative(f, x):
    return first_and_second(f, x)[1]

def newton_minimise(f, x0, steps=30):
    x = x0
    for _ in range(steps):
        d1, d2 = first_and_second(f, x)
        x = x - d1 / d2
    return x
```
Write the seed as $x + \varepsilon_1 + \varepsilon_2$ with two independent symbols, $\varepsilon_1^2 =
\varepsilon_2^2 = 0$. Taylor's theorem then gives $f(x) + f'(x)(\varepsilon_1 + \varepsilon_2) +
f''(x)\varepsilon_1\varepsilon_2$, because $\frac12(\varepsilon_1 + \varepsilon_2)^2 =
\varepsilon_1\varepsilon_2$. The nested class stores exactly these four coefficients, and the
$\varepsilon_1\varepsilon_2$ coefficient, `.der.der`, is $f''(x)$. The functions `sin`, `cos` and `exp`
call themselves on the parts, so they work at any depth of nesting. Newton's method then converges
quadratically to the local minimum nearest the start: $x \approx 1.1309$ from 1.5 and
$x \approx -1.3008$ from $-1$, where $g'' > 0$. Started near the local maximum at $0.17$ it would
converge there instead, a reminder that Newton's method looks for stationary points, not minima.
:::
:::

:::summary
- **Automatic differentiation** applies the chain rule to every elementary operation of a running program, so it is exact up to round-off, needs no formula, and works through loops, calls and branches.
- **Forward mode** uses **dual numbers** $a + a'\varepsilon$ with $\varepsilon^2 = 0$; operator overloading makes ordinary code carry (value, derivative) pairs. One pass computes a **Jacobian-vector product**.
- **Reverse mode** records a **tape** of operations and local derivatives during the forward pass, then runs backpropagation over it in reverse topological order. One pass computes a **vector-Jacobian product**, so a scalar loss gets its whole gradient in one backward pass.
- A full Jacobian costs $n$ forward passes or $m$ reverse passes: forward for few inputs, reverse for few outputs.
- Reverse mode pays in **memory** (the tape); checkpointing trades recomputation for storage. Array libraries use per-operation VJP rules such as $\bar A = \bar C B^\top$, $\bar B = A^\top \bar C$ for $C = AB$.
- AD differentiates the computation actually performed: beware kinks, value-dependent branches, leaving the graph, and unreset gradients.
:::
